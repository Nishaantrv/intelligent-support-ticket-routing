from typing import Any, Literal
from app.config import get_settings


def get_llm(tier: Literal["fast", "pro"] = "fast") -> tuple[Any | None, str]:
    """
    Return (chat_model, active_provider_name).
    Falls back cleanly to ("mock") when no API key is configured or LLM_PROVIDER=mock.
    """
    settings = get_settings()
    provider = settings.llm_provider.strip().lower()

    if provider == "gemini" and settings.google_api_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            model_name = settings.gemini_pro_model if tier == "pro" else settings.gemini_fast_model
            llm = ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=settings.google_api_key,
                temperature=0.1,
            )
            return llm, f"gemini:{model_name}"
        except Exception:
            return None, "mock"

    if provider == "openai" and settings.openai_api_key:
        try:
            from langchain_openai import ChatOpenAI

            llm = ChatOpenAI(
                model=settings.openai_model,
                api_key=settings.openai_api_key,
                temperature=0.1,
            )
            return llm, f"openai:{settings.openai_model}"
        except Exception:
            return None, "mock"

    return None, "mock"
