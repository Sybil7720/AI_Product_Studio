import os


LENS_TYPES = ("exact_matches", "visual_matches", "products")
MAX_LENS_REQUESTS = 3
MAX_SHOPPING_QUERIES = 3
MAX_RESULTS_PER_QUERY = 10


def _require_api_key():
    api_key = os.getenv("SERPAPI_API_KEY")
    if not api_key:
        raise ValueError("SERPAPI_API_KEY missing")
    return api_key


def search_lens(image_url, search_type, top_k=10):
    _require_api_key()
    if search_type not in LENS_TYPES:
        raise ValueError(f"Unsupported Google Lens type: {search_type}")
    if not image_url or image_url.startswith("mock://"):
        raise ValueError("Google Lens requires a public image URL")
    top_k = min(max(int(top_k), 0), MAX_RESULTS_PER_QUERY)
    raise NotImplementedError(
        f"SerpAPI Google Lens HTTP calls are disabled in Phase 1 ({search_type}, top_k={top_k})"
    )


def search_shopping(query, top_k=10):
    _require_api_key()
    if not query:
        raise ValueError("Google Shopping query is required")
    top_k = min(max(int(top_k), 0), MAX_RESULTS_PER_QUERY)
    raise NotImplementedError(
        f"SerpAPI Google Shopping HTTP calls are disabled in Phase 1 (top_k={top_k})"
    )


def search(query, platform=None, top_k=10):
    return search_shopping(query, top_k=top_k)
