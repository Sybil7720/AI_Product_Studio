"""Deterministic product-neutral Search mock for offline pipeline testing."""

import hashlib

from ..product_context import get_product


def search(keyword, platform=None):
    query = " ".join(str(keyword or "").split())
    product = get_product()
    token = hashlib.sha256(f"{product}|{platform}|{query}".encode()).hexdigest()[:10]
    label = query or "Current product"
    return [
        {
            "title": f"Mock reference for {label}",
            "platform": platform or "Mock Search",
            "price": None,
            "brand": "",
            "rating": None,
            "reviews": None,
            "url": f"mock://search/{token}",
            "data_status": "mock",
            "source_type": "mock_result",
            "matched_query": query,
        },
        {
            "title": f"Mock alternative for {label}",
            "platform": platform or "Mock Search",
            "price": None,
            "brand": "",
            "rating": None,
            "reviews": None,
            "url": f"mock://search/{token}-alternative",
            "data_status": "mock",
            "source_type": "mock_result",
            "matched_query": query,
        },
    ]
