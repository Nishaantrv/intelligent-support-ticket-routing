from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: str = "mock"  # "mock" | "gemini" | "openai"
    google_api_key: str = ""
    gemini_fast_model: str = "gemini-2.5-flash"
    gemini_pro_model: str = "gemini-2.5-pro"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    auto_resolve_confidence_threshold: float = 0.85
    hitl_confidence_threshold: float = 0.70

    database_url: str = f"sqlite:///{(ROOT_DIR / 'data' / 'support_tickets.db').as_posix()}"
    chroma_persist_dir: str = str(ROOT_DIR / "data" / "chroma_db")
    kb_articles_dir: str = str(ROOT_DIR / "data" / "kb_articles")

    api_base_url: str = "http://127.0.0.1:8000"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
