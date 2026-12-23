from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    secret_key: str = "dev-insecure-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    database_url: str = (
        "mysql+pymysql://root:password@localhost:3306/shetkari_awaaz?charset=utf8mb4"
    )

    llm_provider: str = "gemini"
    llm_model: str = "gemini-3.5-flash-lite"
    llm_api_key: str = ""

    # Groq (final answer framing + Whisper STT + optional English TTS)
    groq_api_key: str = ""
    groq_chat_model: str = "qwen/qwen3.8-27b"
    groq_chat_fallback_model: str = "openai/gpt-oss-120b"
    groq_stt_model: str = "whisper-large-v3-turbo"
    groq_stt_fallback_model: str = "whisper-large-v3"
    groq_tts_model: str = "canopylabs/orpheus-v1-english"
    groq_tts_voice: str = "autumn"
    groq_tts_enabled: bool = False

    tavily_api_key: str = ""
    tavily_search_depth: str = "basic"
    tavily_max_results: int = 5

    frontend_url: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional local demo superuser (keep disabled in production)
    demo_superuser_enabled: bool = False
    demo_superuser_name: str = "Demo Superuser"
    demo_superuser_email: str = "admin@shetkari.com"
    demo_superuser_password: str = "Admin@12345"


settings = Settings()
