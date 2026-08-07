import json
import os
from datetime import datetime
from pathlib import Path

from .product_context import get_product, set_product
from .reference_provider.provider_loader import get_provider


SCHEMA_VERSION = "2.0"
PLATFORMS = {
    "amazon_us": "Amazon US",
    "amazon_jp": "Amazon JP",
    "google": "Google",
    "ebay": "eBay",
    "1688": "1688",
}
INTENT_SEARCHES = {
    "same_product": ("Google", "same", "product"),
    "similar_product": ("eBay", "similar", "product"),
    "design_reference": ("Google", "design", "visual"),
}


def load_queries(product):
    path = Path("products") / product / "references" / "search_queries.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing reference queries: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def save_provider_status(product, provider, status, error=""):
    output_dir = Path("products") / product / "references"
    output_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "provider": provider,
        "request_time": datetime.now().isoformat(),
        "status": status,
        "error": error,
    }
    (output_dir / "provider_status.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return data


def _normalized(reference, query, platform, match_type, source_type):
    return {
        "reference_id": str(reference.get("reference_id", "")),
        "title": str(reference.get("title", "")),
        "platform": platform,
        "brand": str(reference.get("brand", "")),
        "price": reference.get("price") if isinstance(reference.get("price"), (int, float)) else None,
        "currency": str(reference.get("currency", "")),
        "rating": reference.get("rating") if isinstance(reference.get("rating"), (int, float)) else None,
        "reviews": reference.get("reviews") if isinstance(reference.get("reviews"), int) else None,
        "url": str(reference.get("url", "")),
        "image_url": str(reference.get("image_url", "")),
        "thumbnail_url": str(reference.get("thumbnail_url", "")),
        "country": str(reference.get("country", "")),
        "matched_query": query,
        "match_type": match_type,
        "source_type": source_type,
    }


def search_references(product):
    query_plan = load_queries(product)
    queries = query_plan.get("queries", {})
    provider_name = os.getenv("REFERENCE_PROVIDER", "mock").lower()
    try:
        provider = get_provider()
    except Exception as exc:
        save_provider_status(product, provider_name, "failed", str(exc))
        raise
    references = []

    try:
        for key, (platform, match_type, source_type) in INTENT_SEARCHES.items():
            values = queries.get(key, [])
            if values:
                for item in provider(values[0], platform=platform, top_k=2):
                    references.append(_normalized(item, values[0], platform, match_type, source_type))

        for key, platform in PLATFORMS.items():
            values = queries.get(key, [])
            if values:
                for item in provider(values[0], platform=platform, top_k=1):
                    references.append(_normalized(item, values[0], platform, "same", "listing"))
    except Exception as exc:
        save_provider_status(product, provider_name, "failed", str(exc))
        raise

    unique = {item["reference_id"]: item for item in references}
    data = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "provider": provider_name,
        "references": sorted(unique.values(), key=lambda item: item["reference_id"]),
    }
    output_dir = Path("products") / product / "references"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "images").mkdir(parents=True, exist_ok=True)
    (output_dir / "references.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    save_provider_status(product, provider_name, "success")
    return data


def main():
    product = get_product()
    search_references(product)
    print(Path("products") / product / "references" / "references.json")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
