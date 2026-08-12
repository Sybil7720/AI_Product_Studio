"""Load the isolated Listing Rewrite provider."""

import os


from ...paths import load_project_dotenv

from .mock_rewrite import MockRewriteProvider


class ProviderUnavailableError(RuntimeError):
    """Safe feature-level error for an optional provider dependency."""


def load_rewrite_provider(provider_name=None, scenario="success"):
    load_project_dotenv()
    selected = str(
        provider_name or os.getenv("LISTING_REWRITE_PROVIDER", "mock")
    ).strip().casefold()
    if selected == "mock":
        return MockRewriteProvider(
            scenario=scenario,
            model=os.getenv("LISTING_REWRITE_MODEL", "mock-rewrite-v1") or "mock-rewrite-v1",
        )
    if selected == "openai":
        try:
            from .openai_rewrite import OpenAIRewriteProvider
        except ImportError as exc:
            dependency = getattr(exc, "name", None) or "openai"
            raise ProviderUnavailableError(
                f"Provider unavailable. Missing dependency: {dependency}. "
                "Install project dependencies or switch to Mock provider."
            ) from None

        return OpenAIRewriteProvider()
    raise ValueError(
        f"Unsupported Listing Rewrite Provider: {selected}"
    )
