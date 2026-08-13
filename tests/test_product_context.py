import pytest

from agents.product_context import (
    ProductContextError, clear_product_context, get_product, set_product,
)


def test_context_is_explicit_and_isolated(monkeypatch):
    monkeypatch.delenv("AI_PRODUCT", raising=False)
    clear_product_context()
    with pytest.raises(ProductContextError):
        get_product()
    set_product("product_a")
    assert get_product() == "product_a"
    clear_product_context()
    with pytest.raises(ProductContextError):
        get_product()
    set_product("product_b")
    assert get_product() == "product_b"
    clear_product_context()


def test_ai_product_compatibility_without_directory_fallback(monkeypatch):
    clear_product_context()
    monkeypatch.setenv("AI_PRODUCT", "environment_product")
    assert get_product() == "environment_product"
    monkeypatch.delenv("AI_PRODUCT")
    with pytest.raises(ProductContextError):
        get_product()

