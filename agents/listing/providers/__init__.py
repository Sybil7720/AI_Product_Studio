"""Provider boundary for optional Listing Rewrite candidates."""

from .base import RewriteProvider, RewriteProviderResult
from .provider_loader import ProviderUnavailableError, load_rewrite_provider


def __getattr__(name):
    """Preserve public OpenAI exports without loading the optional SDK at startup."""
    if name in {"OpenAIRewriteError", "OpenAIRewriteProvider"}:
        try:
            from .openai_rewrite import OpenAIRewriteError, OpenAIRewriteProvider
        except ImportError as exc:
            dependency = getattr(exc, "name", None) or "openai"
            raise ProviderUnavailableError(
                f"Provider unavailable. Missing dependency: {dependency}. "
                "Install project dependencies or switch to Mock provider."
            ) from None
        return {
            "OpenAIRewriteError": OpenAIRewriteError,
            "OpenAIRewriteProvider": OpenAIRewriteProvider,
        }[name]
    raise AttributeError(name)

__all__ = [
    "OpenAIRewriteError",
    "OpenAIRewriteProvider",
    "ProviderUnavailableError",
    "RewriteProvider",
    "RewriteProviderResult",
    "load_rewrite_provider",
]
