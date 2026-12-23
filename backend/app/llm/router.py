import logging

from groq import Groq
from langchain_core.language_models.chat_models import BaseChatModel

from app.config import settings

logger = logging.getLogger(__name__)


class ModelConfigurationError(RuntimeError):
    pass


def get_groq_client() -> Groq:
    if not settings.groq_api_key.strip():
        raise ModelConfigurationError("GROQ_API_KEY is not configured in .env.")
    return Groq(api_key=settings.groq_api_key, timeout=30)


def _build_gemini_model() -> BaseChatModel:
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=settings.llm_model,
        google_api_key=settings.llm_api_key,
        timeout=30,
    )


def _build_openai_model() -> BaseChatModel:
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        temperature=0,
        timeout=30,
    )


def _build_groq_model(model_name: str, temperature: float = 0.0) -> BaseChatModel:
    from langchain_groq import ChatGroq

    return ChatGroq(
        model=model_name,
        api_key=settings.groq_api_key,
        temperature=temperature,
        timeout=30,
    )


def get_guardrail_candidates() -> list[tuple[str, BaseChatModel]]:
    """
    Model routing for Step 1 (guardrail + follow-up resolution + multi-query builder):
      Primary: configured LLM_PROVIDER/LLM_MODEL (Gemini 3.5 Flash Lite)
      Fallback: Groq chat model (qwen/qwen3.8-27b)
    """
    candidates: list[tuple[str, BaseChatModel]] = []
    provider = settings.llm_provider.strip().lower()

    if settings.llm_api_key.strip():
        if provider == "gemini":
            candidates.append((f"gemini:{settings.llm_model}", _build_gemini_model()))
        elif provider == "openai":
            candidates.append((f"openai:{settings.llm_model}", _build_openai_model()))
        elif provider == "groq":
            candidates.append((f"groq:{settings.llm_model}", _build_groq_model(settings.llm_model)))

    if settings.groq_api_key.strip():
        name = f"groq:{settings.groq_chat_model}"
        if all(label != name for label, _ in candidates):
            candidates.append((name, _build_groq_model(settings.groq_chat_model)))

    if not candidates:
        raise ModelConfigurationError("No LLM_API_KEY or GROQ_API_KEY configured in .env.")
    return candidates


def get_final_answer_candidates() -> list[tuple[str, BaseChatModel]]:
    """
    Model routing for Step 3 (grounded final answer framing in user's language):
      Primary: Groq qwen/qwen3.8-27b (fast, fluent Hindi/Marathi/English/Indic)
      Fallback 1: Groq openai/gpt-oss-120b
      Fallback 2: Gemini (LLM_MODEL)
    """
    candidates: list[tuple[str, BaseChatModel]] = []

    if settings.groq_api_key.strip():
        candidates.append(
            (f"groq:{settings.groq_chat_model}", _build_groq_model(settings.groq_chat_model, temperature=0.1))
        )
        if settings.groq_chat_fallback_model and settings.groq_chat_fallback_model != settings.groq_chat_model:
            candidates.append(
                (
                    f"groq:{settings.groq_chat_fallback_model}",
                    _build_groq_model(settings.groq_chat_fallback_model, temperature=0.1),
                )
            )

    if settings.llm_api_key.strip():
        provider = settings.llm_provider.strip().lower()
        if provider == "gemini":
            candidates.append((f"gemini:{settings.llm_model}", _build_gemini_model()))
        elif provider == "openai":
            candidates.append((f"openai:{settings.llm_model}", _build_openai_model()))

    if not candidates:
        raise ModelConfigurationError("No GROQ_API_KEY or LLM_API_KEY configured in .env.")
    return candidates
