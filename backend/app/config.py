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

    # Default to real local Hugging Face multi-model AI ensemble!
    # Options: "local_hf" (4 local HF models), "mock" (fast offline tests), "gemini", "openai"
    llm_provider: str = "local_hf"

    # Real Local Hugging Face Models (downloaded & cached locally on first load)
    hf_classifier_model: str = "valhalla/distilbart-mnli-12-3"
    hf_emotion_model: str = "j-hartmann/emotion-english-distilroberta-base"
    hf_embedding_model: str = "BAAI/bge-small-en-v1.5"
    hf_llm_model: str = "Qwen/Qwen2.5-0.5B-Instruct"

    # Optional Cloud LLM overrides
    google_api_key: str = ""
    gemini_fast_model: str = "gemini-2.5-flash"
    gemini_pro_model: str = "gemini-2.5-pro"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Thresholds & Guardrails
    auto_resolve_confidence_threshold: float = 0.80
    hitl_confidence_threshold: float = 0.65

    # Storage
    database_url: str = f"sqlite:///{(ROOT_DIR / 'data' / 'support_tickets.db').as_posix()}"
    chroma_persist_dir: str = str(ROOT_DIR / "data" / "chroma_db")
    kb_articles_dir: str = str(ROOT_DIR / "data" / "kb_articles")

    api_base_url: str = "http://127.0.0.1:8000"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
