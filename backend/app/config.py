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

    # Options: "local_hf" (4 local HF models), "mock" (fast offline tests), "gemini", "openai"
    llm_provider: str = "local_hf"

    # Hardware profile:
    #   "auto" -> uses "lite" on <=12 GB RAM laptops (e.g., 8 GB i5 VivoBook), "full" on >=16 GB RAM
    #   "lite" -> 4 ultra-compact INT8 quantized HF models (~1.0-1.2 GB RAM total)
    #   "full" -> 4 larger FP32/FP16 HF models (~3.8 GB RAM total)
    model_profile: str = "auto"

    # Full Profile Models (16 GB+ RAM / GPU)
    hf_classifier_model: str = "valhalla/distilbart-mnli-12-3"
    hf_emotion_model: str = "j-hartmann/emotion-english-distilroberta-base"
    hf_embedding_model: str = "BAAI/bge-small-en-v1.5"
    hf_llm_model: str = "Qwen/Qwen2.5-0.5B-Instruct"

    # Lite Profile Models (8 GB RAM / Intel i5 CPU + INT8 dynamic quantization, ~950 MB total RAM)
    hf_lite_classifier_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    hf_lite_emotion_model: str = "j-hartmann/emotion-english-distilroberta-base"
    hf_lite_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    hf_lite_llm_model: str = "HuggingFaceTB/SmolLM2-135M-Instruct"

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

    def resolve_profile(self) -> str:
        choice = self.model_profile.strip().lower()
        if choice in ("lite", "full"):
            return choice
        try:
            import psutil

            total_gb = psutil.virtual_memory().total / (1024**3)
            return "lite" if total_gb <= 12.5 else "full"
        except Exception:
            return "lite"

    def active_hf_models(self) -> dict[str, str]:
        if self.resolve_profile() == "lite":
            return {
                "classifier": self.hf_lite_classifier_model,
                "emotion": self.hf_lite_emotion_model,
                "embedder": self.hf_lite_embedding_model,
                "llm": self.hf_lite_llm_model,
            }
        return {
            "classifier": self.hf_classifier_model,
            "emotion": self.hf_emotion_model,
            "embedder": self.hf_embedding_model,
            "llm": self.hf_llm_model,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
