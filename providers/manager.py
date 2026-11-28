"""Provider construction and supported-provider metadata."""

from config import GEMINI_MODEL, LLM_PROVIDER, MODEL, OPENAI_MODEL
from providers.gemini import GeminiProvider
from providers.ollama import OllamaProvider
from providers.openai import OpenAIProvider


PROVIDERS = ("ollama", "gemini", "openai")


def create_provider(name: str | None = None, model: str | None = None):
    selected = (name or LLM_PROVIDER).strip().lower()
    if selected == "ollama":
        return OllamaProvider(model or MODEL)
    if selected == "gemini":
        return GeminiProvider(model=model or GEMINI_MODEL)
    if selected == "openai":
        return OpenAIProvider(model=model or OPENAI_MODEL)
    raise ValueError(f"Unsupported provider '{selected}'. Choose from: {', '.join(PROVIDERS)}.")
