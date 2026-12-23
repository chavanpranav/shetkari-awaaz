import asyncio
import io
import logging
import re

import edge_tts
from gtts import gTTS

from app.config import settings
from app.llm.router import get_groq_client

logger = logging.getLogger(__name__)

# Normalized ISO code -> (English name, primary Edge Neural voice, fallback Edge voice)
LANGUAGE_MAP: dict[str, tuple[str, str, str]] = {
    "en": ("English", "en-IN-NeerjaNeural", "en-IN-PrabhatNeural"),
    "hi": ("Hindi", "hi-IN-SwaraNeural", "hi-IN-MadhurNeural"),
    "mr": ("Marathi", "mr-IN-ManoharNeural", "mr-IN-AarohiNeural"),
    "gu": ("Gujarati", "gu-IN-DhwaniNeural", "gu-IN-NiranjanNeural"),
    "pa": ("Punjabi", "pa-IN-OjasNeural", "hi-IN-SwaraNeural"),
    "bn": ("Bengali", "bn-IN-TanishaaNeural", "bn-IN-BashkarNeural"),
    "ta": ("Tamil", "ta-IN-PallaviNeural", "ta-IN-ValluvarNeural"),
    "te": ("Telugu", "te-IN-ShrutiNeural", "te-IN-MohanNeural"),
    "kn": ("Kannada", "kn-IN-SapnaNeural", "kn-IN-GaganNeural"),
    "ml": ("Malayalam", "ml-IN-SobhanaNeural", "ml-IN-MidhunNeural"),
    "ur": ("Urdu", "ur-IN-GulNeural", "ur-IN-SalmanNeural"),
}

_WHISPER_LANG_ALIASES: dict[str, str] = {
    "english": "en",
    "hindi": "hi",
    "marathi": "mr",
    "gujarati": "gu",
    "punjabi": "pa",
    "bengali": "bn",
    "tamil": "ta",
    "telugu": "te",
    "kannada": "kn",
    "malayalam": "ml",
    "urdu": "ur",
}

_MARATHI_HINTS = re.compile(
    r"(आहे|नाही|काय|किती|मध्ये|कांदा|कांद्याचा|बटाटा|बटाट्याचा|सोयाबीन|बाजारभाव|दर\s*काय|कसा|असतो|सांगा)"
)


def normalize_language_code(raw: str | None, transcript: str = "") -> str:
    code = (raw or "").strip().lower()
    if code in LANGUAGE_MAP:
        return code
    if code in _WHISPER_LANG_ALIASES:
        code = _WHISPER_LANG_ALIASES[code]
    elif "-" in code and code.split("-")[0] in LANGUAGE_MAP:
        code = code.split("-")[0]
    else:
        code = "en"

    # Whisper auto-detect sometimes tags Marathi Devanagari speech as Hindi.
    if code == "hi" and transcript and _MARATHI_HINTS.search(transcript):
        return "mr"
    return code


def get_language_name(code: str) -> str:
    return LANGUAGE_MAP.get(code, LANGUAGE_MAP["en"])[0]


def clean_for_speech(text: str) -> str:
    cleaned = re.sub(r"https?://\S+", "", text or "")
    cleaned = re.sub(r"[*_`#>]+", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _transcribe_with_groq(
    audio_bytes: bytes,
    filename: str,
    language_hint: str | None,
    model_name: str,
) -> tuple[str, str]:
    client = get_groq_client()
    kwargs: dict = {
        "file": (filename or "recording.webm", audio_bytes),
        "model": model_name,
        "response_format": "verbose_json",
    }
    if language_hint and language_hint in LANGUAGE_MAP:
        kwargs["language"] = language_hint

    result = client.audio.transcriptions.create(**kwargs)
    transcript = (getattr(result, "text", "") or "").strip()
    detected_raw = getattr(result, "language", None) or language_hint
    lang = normalize_language_code(
        language_hint if language_hint in LANGUAGE_MAP else detected_raw,
        transcript=transcript,
    )
    return transcript, lang


def _transcribe_with_gemini(
    audio_bytes: bytes,
    mime_type: str,
    language_hint: str | None,
) -> tuple[str, str]:
    from google import genai
    from google.genai import types

    if not settings.llm_api_key.strip():
        raise RuntimeError("Gemini API key not configured for STT fallback.")

    client = genai.Client(api_key=settings.llm_api_key)
    lang_note = (
        f" The speaker may be using {get_language_name(language_hint)}."
        if language_hint in LANGUAGE_MAP
        else ""
    )
    response = client.models.generate_content(
        model=settings.llm_model,
        contents=[
            types.Part.from_bytes(data=audio_bytes, mime_type=mime_type or "audio/webm"),
            f"Transcribe this audio accurately in its original script (e.g. Devanagari for Hindi/Marathi). Output ONLY the transcription text.{lang_note}",
        ],
    )
    transcript = (response.text or "").strip()
    lang = normalize_language_code(language_hint, transcript=transcript)
    return transcript, lang


def transcribe_audio(
    audio_bytes: bytes,
    filename: str,
    mime_type: str,
    language_hint: str | None = None,
) -> tuple[str, str, str]:
    """
    STT model router:
      1. Groq whisper-large-v3-turbo (fast multilingual)
      2. Groq whisper-large-v3 (high-accuracy fallback)
      3. Gemini multimodal audio transcription fallback
    Returns: (transcript, normalized_language_code, model_used)
    """
    hint = (language_hint or "").strip().lower()
    if hint in ("", "auto"):
        hint = None

    attempts: list[tuple[str, callable]] = []
    if settings.groq_api_key.strip():
        attempts.append(
            (
                f"groq:{settings.groq_stt_model}",
                lambda: _transcribe_with_groq(audio_bytes, filename, hint, settings.groq_stt_model),
            )
        )
        if settings.groq_stt_fallback_model and settings.groq_stt_fallback_model != settings.groq_stt_model:
            attempts.append(
                (
                    f"groq:{settings.groq_stt_fallback_model}",
                    lambda: _transcribe_with_groq(
                        audio_bytes, filename, hint, settings.groq_stt_fallback_model
                    ),
                )
            )
    if settings.llm_api_key.strip() and settings.llm_provider.strip().lower() == "gemini":
        attempts.append(
            (
                f"gemini:{settings.llm_model}",
                lambda: _transcribe_with_gemini(audio_bytes, mime_type, hint),
            )
        )

    last_error: Exception | None = None
    for model_label, runner in attempts:
        try:
            transcript, detected_lang = runner()
            if transcript:
                return transcript, detected_lang, model_label
        except Exception as exc:
            logger.warning("STT failed on %s: %s", model_label, exc)
            last_error = exc

    if last_error is not None:
        raise last_error
    raise RuntimeError("Could not transcribe audio. Please speak clearly and try again.")


def _synthesize_with_groq_orpheus(text: str) -> tuple[bytes, str]:
    client = get_groq_client()
    response = client.audio.speech.create(
        model=settings.groq_tts_model,
        voice=settings.groq_tts_voice,
        input=text,
        response_format="wav",
    )
    return response.read(), "audio/wav"


async def _synthesize_edge_async(text: str, voice: str) -> bytes:
    comm = edge_tts.Communicate(text, voice)
    buf = io.BytesIO()
    async for chunk in comm.stream():
        if chunk.get("type") == "audio":
            buf.write(chunk["data"])
    data = buf.getvalue()
    if not data:
        raise RuntimeError(f"Edge TTS returned empty audio for {voice}.")
    return data


def _synthesize_with_edge(text: str, voice: str) -> tuple[bytes, str]:
    audio = asyncio.run(_synthesize_edge_async(text, voice))
    return audio, "audio/mpeg"


def _synthesize_with_gtts(text: str, lang_code: str) -> tuple[bytes, str]:
    gtts_lang = lang_code if lang_code in LANGUAGE_MAP else "en"
    buf = io.BytesIO()
    gTTS(text=text, lang=gtts_lang).write_to_fp(buf)
    data = buf.getvalue()
    if not data:
        raise RuntimeError("gTTS returned empty audio.")
    return data, "audio/mpeg"


def synthesize_speech(text: str, language_code: str) -> tuple[bytes, str, str]:
    """
    Multilingual TTS model router:
      1. Groq Orpheus (English only, when GROQ_TTS_ENABLED=true after accepting terms)
      2. Edge Neural TTS (native Indian voices for Marathi, Hindi, English, Gujarati, etc.)
      3. gTTS universal HTTP fallback (supports all Indian languages including Punjabi)
    Returns: (audio_bytes, mime_type, model_used)
    """
    spoken = clean_for_speech(text)
    if not spoken:
        spoken = "Sorry, I could not generate a response."

    code = language_code if language_code in LANGUAGE_MAP else "en"
    _, primary_voice, fallback_voice = LANGUAGE_MAP[code]

    # 1. Groq Orpheus for English if explicitly enabled (requires Groq terms acceptance).
    if code == "en" and settings.groq_tts_enabled and settings.groq_api_key.strip():
        try:
            audio, mime = _synthesize_with_groq_orpheus(spoken)
            return audio, mime, f"groq:{settings.groq_tts_model}"
        except Exception as exc:
            logger.warning("Groq TTS failed, falling back: %s", exc)

    # 2. Edge Neural TTS (primary + alternate Indian voice).
    for voice in (primary_voice, fallback_voice):
        try:
            audio, mime = _synthesize_with_edge(spoken, voice)
            return audio, mime, f"edge-tts:{voice}"
        except Exception as exc:
            logger.warning("Edge TTS failed for %s: %s", voice, exc)

    # 3. Reliable HTTP fallback for all Indian languages.
    audio, mime = _synthesize_with_gtts(spoken, code)
    return audio, mime, f"gtts:{code}"
