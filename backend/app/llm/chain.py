import logging
from collections.abc import Sequence
from dataclasses import dataclass

from app.llm.prompts import build_grounding_messages, build_guardrail_messages
from app.llm.router import get_final_answer_candidates, get_guardrail_candidates
from app.llm.search import search_crop_prices
from app.llm.voice import get_language_name, synthesize_speech, transcribe_audio
from app.schemas import AssistantPricePayload, QueryValidation, SourceItem

logger = logging.getLogger(__name__)


@dataclass
class VoiceTurnResult:
    user_transcript: str
    assistant_text: str
    session_label: str | None
    language_code: str
    metadata: dict
    assistant_audio: bytes
    assistant_audio_mime: str


def _filter_verified_sources(
    candidate_sources: list[SourceItem],
    search_results: list[dict],
) -> list[dict]:
    """Keep only URLs that actually came from Tavily results."""
    allowed_by_url = {item["url"]: item["title"] for item in search_results}
    verified: list[dict] = []
    seen: set[str] = set()
    for src in candidate_sources:
        url = src.url.strip()
        if url in allowed_by_url and url not in seen:
            verified.append({"title": src.title.strip() or allowed_by_url[url], "url": url})
            seen.add(url)
    return verified


def _invoke_with_routing(candidates, schema, messages):
    last_error: Exception | None = None
    for model_label, llm in candidates:
        try:
            runnable = llm.with_structured_output(schema)
            output = runnable.invoke(messages)
            if output is not None:
                return output, model_label
        except Exception as exc:
            logger.warning("Model %s failed for %s: %s", model_label, schema.__name__, exc)
            last_error = exc
    if last_error is not None:
        raise last_error
    raise RuntimeError(f"All routed models failed for {schema.__name__}.")


def _no_data_reply(language_code: str, crop: str | None, region: str | None) -> str:
    crop_label = crop or "this crop"
    region_label = region or "this location"
    if language_code == "hi":
        return f"माफ कीजिए, {region_label} या आसपास की मंडी में {crop_label} का ताजा भाव नहीं मिला।"
    if language_code == "mr":
        return f"माफ करा, {region_label} किंवा जवळच्या बाजारपेठेत {crop_label} चा सध्याचा भाव मिळाला नाही."
    return (
        f"Sorry, I could not find a current price for {crop_label} in {region_label} "
        "or nearby markets. Please try naming a nearby district or mandi."
    )


def _rejected_fallback_reply(language_code: str) -> str:
    if language_code == "hi":
        return "मैं केवल फसलों के ताजा मंडी भाव बताती हूँ। कृपया किसी फसल और जगह का नाम बोलें।"
    if language_code == "mr":
        return "मी फक्त शेती पिकांचे ताजे बाजारभाव सांगते. कृपया पीक आणि ठिकाणाचे नाव सांगा."
    return "I only provide live market prices for farmer-yielded crops. Please say a crop name and a location."


def run_crop_price_voice_chat(
    history: Sequence[tuple[str, str]],
    audio_bytes: bytes,
    filename: str,
    mime_type: str,
    language_hint: str | None = None,
) -> VoiceTurnResult:
    """
    End-to-end multilingual voice-only pipeline with explicit model routing:
      1. STT: Groq Whisper v3 Turbo -> Whisper v3 -> Gemini audio fallback
      2. Guardrail + Query Builder: Gemini -> Groq fallback
      3. Web Search: Versatile multi-query Tavily search
      4. Final Answer Framing: Groq (qwen3.8-27b) -> Groq gpt-oss-120b -> Gemini fallback
      5. TTS: Groq Orpheus (English if enabled) -> Edge Neural Indian voices -> gTTS fallback
    """
    # 1. Speech-to-Text
    transcript, lang_code, stt_model = transcribe_audio(
        audio_bytes=audio_bytes,
        filename=filename,
        mime_type=mime_type,
        language_hint=language_hint,
    )
    lang_name = get_language_name(lang_code)

    # 2. Prompt-only guardrail & multi-query extraction
    validation_messages = build_guardrail_messages(history, transcript, language_name=lang_name)
    validation, guardrail_model = _invoke_with_routing(
        get_guardrail_candidates(),
        QueryValidation,
        validation_messages,
    )

    if not validation.is_valid_query or not (validation.search_query or validation.search_queries):
        reply_text = (validation.reply_if_invalid or _rejected_fallback_reply(lang_code)).strip()
        tts_audio, tts_mime, tts_model = synthesize_speech(reply_text, lang_code)
        return VoiceTurnResult(
            user_transcript=transcript,
            assistant_text=reply_text,
            session_label=None,
            language_code=lang_code,
            metadata={
                "type": "rejected",
                "data_found": False,
                "language": lang_code,
                "language_name": lang_name,
                "models": {
                    "stt": stt_model,
                    "guardrail": guardrail_model,
                    "answer": guardrail_model,
                    "tts": tts_model,
                },
            },
            assistant_audio=tts_audio,
            assistant_audio_mime=tts_mime,
        )

    session_label = (
        f"{validation.crop} - {validation.region}"
        if validation.crop and validation.region
        else validation.crop or validation.region
    )

    # 3. Versatile multi-query Tavily web search
    primary_query = validation.search_query or validation.search_queries[0]
    fallback_queries = list(validation.search_queries)
    if validation.crop and validation.fallback_region:
        fallback_queries.append(
            f"{validation.crop} mandi wholesale market price today {validation.fallback_region}"
        )
    search_results = search_crop_prices(query=primary_query, fallback_queries=fallback_queries)

    if not search_results:
        reply_text = _no_data_reply(lang_code, validation.crop, validation.region)
        tts_audio, tts_mime, tts_model = synthesize_speech(reply_text, lang_code)
        return VoiceTurnResult(
            user_transcript=transcript,
            assistant_text=reply_text,
            session_label=session_label,
            language_code=lang_code,
            metadata={
                "type": "no_data",
                "data_found": False,
                "crop": validation.crop,
                "region": validation.region,
                "language": lang_code,
                "language_name": lang_name,
                "sources": [],
                "models": {
                    "stt": stt_model,
                    "guardrail": guardrail_model,
                    "answer": "template",
                    "tts": tts_model,
                },
            },
            assistant_audio=tts_audio,
            assistant_audio_mime=tts_mime,
        )

    # 4. Final Answer Framing via Groq (with fallback routing)
    grounding_messages = build_grounding_messages(
        crop=validation.crop or "",
        region=validation.region or "",
        fallback_region=validation.fallback_region,
        user_message=transcript,
        search_results=search_results,
        language_name=lang_name,
    )
    extracted, answer_model = _invoke_with_routing(
        get_final_answer_candidates(),
        AssistantPricePayload,
        grounding_messages,
    )

    reply_text = (extracted.reply_text or _no_data_reply(lang_code, validation.crop, validation.region)).strip()
    verified_sources = _filter_verified_sources(extracted.sources, search_results)

    # 5. Text-to-Speech in the user's language
    tts_audio, tts_mime, tts_model = synthesize_speech(reply_text, lang_code)

    metadata = {
        "type": "price" if extracted.data_found else "no_data",
        "data_found": extracted.data_found,
        "market_scope": extracted.market_scope if extracted.data_found else None,
        "crop": extracted.crop or validation.crop,
        "region": extracted.region or validation.region,
        "price_min": extracted.price_min if extracted.data_found else None,
        "price_max": extracted.price_max if extracted.data_found else None,
        "modal_price": extracted.modal_price if extracted.data_found else None,
        "currency": extracted.currency if extracted.data_found else None,
        "unit": extracted.unit if extracted.data_found else None,
        "as_of_date": extracted.as_of_date,
        "sources": verified_sources,
        "language": lang_code,
        "language_name": lang_name,
        "models": {
            "stt": stt_model,
            "guardrail": guardrail_model,
            "answer": answer_model,
            "tts": tts_model,
        },
    }
    return VoiceTurnResult(
        user_transcript=transcript,
        assistant_text=reply_text,
        session_label=session_label,
        language_code=lang_code,
        metadata=metadata,
        assistant_audio=tts_audio,
        assistant_audio_mime=tts_mime,
    )
