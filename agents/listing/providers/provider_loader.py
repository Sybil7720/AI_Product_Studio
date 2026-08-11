"""Load the isolated Listing Rewrite provider."""

import os

from dotenv import load_dotenv

from .mock_rewrite import MockRewriteProvider


def load_rewrite_provider(provider_name=None, scenario="success"):
    load_dotenv()
    selected = str(
        provider_name or os.getenv("LISTING_REWRITE_PROVIDER", "mock")
    ).strip().casefold()
    if selected == "mock":
        return MockRewriteProvider(
            scenario=scenario,
            model=os.getenv("LISTING_REWRITE_MODEL", "mock-rewrite-v1") or "mock-rewrite-v1",
        )
    if selected == "openai":
        from .openai_rewrite import OpenAIRewriteProvider

        return OpenAIRewriteProvider()
    raise ValueError(
        f"Unsupported Listing Rewrite Provider: {selected}"
    )
