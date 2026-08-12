import hashlib
import os

import requests

from ..error_utils import safe_stored_error
from ..paths import load_project_dotenv

load_project_dotenv()


LENS_TYPES = ("exact_matches", "visual_matches", "products")
MAX_LENS_REQUESTS = 3
MAX_SHOPPING_QUERIES = 3
MAX_RESULTS_PER_QUERY = 10
SERPAPI_ENDPOINT = "https://serpapi.com/search.json"


def _require_api_key():
    api_key = os.getenv("SERPAPI_API_KEY")
    if not api_key:
        raise ValueError("SERPAPI_API_KEY missing")
    return api_key


def _request(params):
    params = dict(params)
    params["api_key"] = _require_api_key()
    try:
        response = requests.get(
            SERPAPI_ENDPOINT,
            params=params,
            headers={"Accept": "application/json", "User-Agent": "AI-Product-Studio/2.0"},
            timeout=45,
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"SerpAPI network request failed: {exc.__class__.__name__}") from exc
    if not response.ok:
        raise RuntimeError(f"SerpAPI HTTP error: {response.status_code}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("SerpAPI returned invalid JSON") from exc
    if payload.get("error"):
        raise RuntimeError(safe_stored_error(RuntimeError(payload["error"]), provider="serpapi"))
    return payload


def _number(value, integer=False):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value) if integer else value
    return None


def _price(item):
    extracted = item.get("extracted_price")
    if isinstance(extracted, (int, float)) and not isinstance(extracted, bool):
        return extracted
    price = item.get("price")
    if isinstance(price, (int, float)) and not isinstance(price, bool):
        return price
    return None


def _reference_id(item, source, index):
    value = item.get("link") or item.get("product_link") or item.get("title") or str(index)
    return "ref_" + hashlib.sha256(f"{source}|{value}".encode("utf-8")).hexdigest()[:20]


def _normalize(item, source, match_type, matched_query, index):
    url = item.get("canonical_url") or item.get("link") or item.get("product_link") or ""
    thumbnail = item.get("thumbnail") or item.get("image") or ""
    source_name = "Google Lens" if source.startswith("lens_") else "Google Shopping"
    return {
        "reference_id": _reference_id(item, source, index),
        "title": str(item.get("title") or ""),
        "platform": source_name,
        "brand": str(item.get("brand") or ""),
        "price": _price(item),
        "currency": str(item.get("currency") or ""),
        "rating": _number(item.get("rating")),
        "reviews": _number(item.get("reviews"), integer=True),
        "url": str(url),
        "image_url": str(item.get("image") or thumbnail),
        "thumbnail_url": str(thumbnail),
        "country": str(item.get("country") or ""),
        "matched_query": str(matched_query or ""),
        "match_type": match_type,
        "source_type": (
            "visual" if source == "lens_visual_matches"
            else "product" if source.startswith("lens_")
            else "listing"
        ),
    }


def search_lens(image_url, search_type, top_k=10):
    _require_api_key()
    if search_type not in LENS_TYPES:
        raise ValueError(f"Unsupported Google Lens type: {search_type}")
    if not image_url or image_url.startswith("mock://"):
        raise ValueError("Google Lens requires a public image URL")
    top_k = min(max(int(top_k), 0), MAX_RESULTS_PER_QUERY)
    payload = _request(
        {"engine": "google_lens", "url": image_url, "type": search_type}
    )
    items = payload.get(search_type, [])
    if not isinstance(items, list):
        items = []
    def mapped_type(item):
        if search_type == "exact_matches":
            return "same"
        if search_type == "products" and (
            item.get("is_exact_match") is True
            or str(item.get("match_type", "")).lower() in {"exact", "same"}
        ):
            return "same"
        return "similar"

    return [
        _normalize(item, f"lens_{search_type}", mapped_type(item), "", index)
        for index, item in enumerate(items[:top_k])
        if isinstance(item, dict)
    ]


def search_shopping(query, top_k=10):
    _require_api_key()
    if not query:
        raise ValueError("Google Shopping query is required")
    top_k = min(max(int(top_k), 0), MAX_RESULTS_PER_QUERY)
    payload = _request({"engine": "google_shopping", "q": query})
    items = payload.get("shopping_results", [])
    if not isinstance(items, list):
        items = []
    return [
        _normalize(item, "shopping", "similar", query, index)
        for index, item in enumerate(items[:top_k])
        if isinstance(item, dict)
    ]


def search(query, platform=None, top_k=10):
    return search_shopping(query, top_k=top_k)
