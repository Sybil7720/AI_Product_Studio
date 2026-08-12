"""Explicit per-process product context for Pipeline Agents."""

import os


class ProductContextError(RuntimeError):
    """Raised when an Agent is invoked without an explicit product context."""


CURRENT_PRODUCT = None


def _validated(name):
    value = str(name or "").strip()
    if not value:
        raise ProductContextError(
            "Product context is required. Pass product_name explicitly or set AI_PRODUCT."
        )
    return value


def set_product(name):
    global CURRENT_PRODUCT
    CURRENT_PRODUCT = _validated(name)
    os.environ["AI_PRODUCT"] = CURRENT_PRODUCT
    return CURRENT_PRODUCT


def clear_product_context():
    """Clear both supported context sources, primarily for isolated execution/tests."""
    global CURRENT_PRODUCT
    CURRENT_PRODUCT = None
    os.environ.pop("AI_PRODUCT", None)


def get_product():
    if CURRENT_PRODUCT:
        return _validated(CURRENT_PRODUCT)
    env_product = os.environ.get("AI_PRODUCT")
    if env_product:
        return _validated(env_product)
    raise ProductContextError(
        "Product context is required. Pass product_name explicitly or set AI_PRODUCT."
    )
