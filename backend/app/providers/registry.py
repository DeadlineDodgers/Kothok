"""Provider bundle factory selecting fakes or configured adapters."""

from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.providers.base import LLM, STT, TTS, Embedder, Reranker
from app.providers.fakes import FakeEmbedder, FakeLLM, FakeReranker, FakeSTT, FakeTTS


@dataclass(frozen=True, slots=True)
class ProviderBundle:
    """Resolved provider instances for the current runtime environment."""

    llm: LLM
    embedder: Embedder
    reranker: Reranker
    stt: STT
    tts: TTS


def get_providers(settings: Settings | None = None) -> ProviderBundle:
    """Return configured providers; uses fakes until real adapters are wired in F11-4."""
    _ = settings or get_settings()
    return ProviderBundle(
        llm=FakeLLM(),
        embedder=FakeEmbedder(),
        reranker=FakeReranker(),
        stt=FakeSTT(),
        tts=FakeTTS(),
    )
