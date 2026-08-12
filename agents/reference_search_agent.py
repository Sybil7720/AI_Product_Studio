import json
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


from .error_utils import safe_stored_error
from .paths import PRODUCT_ROOT, load_project_dotenv
from .product_context import get_product, set_product
from .reference_provider.provider_loader import get_provider


load_project_dotenv()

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
TRACKING_QUERY_KEYS = {
    "gclid", "fbclid", "ref", "ref_", "tag", "utm_campaign", "utm_content",
    "utm_medium", "utm_source", "utm_term",
}


def load_queries(product):
    path = PRODUCT_ROOT / product / "references" / "search_queries.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing reference queries: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _empty_stage(requests=0):
    return {"status": "failed", "requests": requests, "error": ""}


def save_provider_status(product, provider, status, error="", **details):
    output_dir = PRODUCT_ROOT / product / "references"
    output_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "provider": provider,
        "request_time": datetime.now().isoformat(),
        "status": status,
        "error": error,
        **details,
    }
    (output_dir / "provider_status.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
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


def _valid_reference(item):
    return bool(item.get("title") or item.get("url") or item.get("image_url"))


def _normalized_url(value):
    if not value:
        return ""
    try:
        parts = urlsplit(value)
        query = [
            (key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
            if key.lower() not in TRACKING_QUERY_KEYS and not key.lower().startswith("utm_")
        ]
        path = re.sub(r"/+$", "", parts.path) or "/"
        return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, urlencode(query), ""))
    except ValueError:
        return value.strip()


def _deduplicate(references):
    unique = []
    seen_urls = set()
    seen_titles = set()
    for item in references:
        url_key = _normalized_url(item.get("url", ""))
        title_key = (" ".join(item.get("title", "").lower().split()), item.get("platform", "").lower())
        if url_key and url_key in seen_urls:
            continue
        if title_key[0] and title_key in seen_titles:
            continue
        if url_key:
            seen_urls.add(url_key)
        if title_key[0]:
            seen_titles.add(title_key)
        unique.append(item)
    return unique


def _write_and_rank(product, provider_name, references):
    from .reference_ranker_agent import rank_references

    output_dir = PRODUCT_ROOT / product / "references"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "images").mkdir(parents=True, exist_ok=True)
    references_path = output_dir / "references.json"
    ranked_path = output_dir / "ranked.json"
    old_references = references_path.read_bytes() if references_path.exists() else None
    old_ranked = ranked_path.read_bytes() if ranked_path.exists() else None
    data = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "provider": provider_name,
        "references": references,
    }
    try:
        references_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        rank_references(product)
    except Exception:
        if old_references is None:
            references_path.unlink(missing_ok=True)
        else:
            references_path.write_bytes(old_references)
        if old_ranked is None:
            ranked_path.unlink(missing_ok=True)
        else:
            ranked_path.write_bytes(old_ranked)
        raise
    return data


def _search_mock(product, query_plan):
    provider = get_provider()
    references = []
    queries = query_plan.get("queries", {})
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
    unique = _deduplicate([item for item in references if _valid_reference(item)])
    data = _write_and_rank(product, "mock", unique)
    save_provider_status(
        product, "mock", "completed", hosting={"status": "success", "requests": 0, "error": ""},
        lens={"status": "success", "requests": 0, "error": ""},
        shopping={"status": "success", "requests": 0, "error": ""},
        counts={"before_dedup": len(references), "after_dedup": len(unique)},
    )
    return data


def _source_image(product):
    product_root = (PRODUCT_ROOT / product).resolve()
    profile_path = product_root / "vision" / "product_profile.json"
    if not profile_path.exists():
        raise FileNotFoundError(f"Missing product profile: {profile_path}")
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    raw = profile.get("source_image")
    if not raw:
        raise ValueError("product_profile.json source_image is missing")
    image_path = Path(raw)
    if not image_path.is_absolute():
        image_path = image_path.resolve()
    try:
        image_path.relative_to(product_root)
    except ValueError as exc:
        raise ValueError("source_image is outside the current product directory") from exc
    if not image_path.is_file():
        raise FileNotFoundError(f"Source image not found: {image_path}")
    return image_path


def _shopping_queries(queries):
    selected = []
    for key in ("same_product", "similar_product"):
        values = queries.get(key, [])
        if values:
            selected.append((key, values[0]))
    fallback = queries.get("google", []) or queries.get("design_reference", [])
    if fallback:
        selected.append(("google" if queries.get("google") else "design_reference", fallback[0]))
    return selected[:3]


def _search_serpapi(product, query_plan):
    from .image_hosting_provider.provider_loader import get_provider as get_hosting_provider
    from .reference_provider.serpapi_reference import LENS_TYPES, search_lens, search_shopping

    hosting = _empty_stage(0)
    lens = _empty_stage(0)
    shopping = _empty_stage(0)
    references = []
    errors = []

    try:
        image_path = _source_image(product)
        upload = get_hosting_provider()(image_path)
        hosting.update(status=upload.get("status", "failed"), requests=1, error=upload.get("error", ""), url=upload.get("url", ""))
    except Exception as exc:
        hosting.update(status="failed", requests=0, error=safe_stored_error(exc, provider="cloudinary"))
    if hosting["status"] != "success":
        errors.append(f"hosting: {hosting['error'] or 'upload failed'}")
        lens["error"] = "Skipped because image hosting failed"
        shopping["error"] = "Skipped because image hosting failed"
        save_provider_status(
            product,
            "serpapi",
            "failed",
            "; ".join(errors),
            hosting=hosting,
            lens=lens,
            shopping=shopping,
            counts={"before_dedup": 0, "after_dedup": 0, "external_requests": hosting["requests"]},
        )
        raise RuntimeError("Image hosting failed; SerpAPI requests were not started")
    else:
        lens_errors = []
        lens_counts = {}
        for search_type in LENS_TYPES[:3]:
            lens["requests"] += 1
            try:
                items = search_lens(hosting["url"], search_type, top_k=10)
                references.extend(items)
                lens_counts[search_type] = len(items)
            except Exception as exc:
                lens_counts[search_type] = 0
                lens_errors.append(f"{search_type}: {safe_stored_error(exc, provider='serpapi')}")
        lens["counts"] = lens_counts
        lens["error"] = "; ".join(lens_errors)
        lens["status"] = "success" if not lens_errors else ("partial" if lens["requests"] > len(lens_errors) else "failed")
        if lens_errors:
            errors.append(f"lens: {lens['error']}")

    shopping_errors = []
    shopping_results = []
    for intent, query in _shopping_queries(query_plan.get("queries", {})):
        shopping["requests"] += 1
        try:
            items = search_shopping(query, top_k=10)
            match_type = "same" if intent == "same_product" else ("design" if intent == "design_reference" else "similar")
            for item in items:
                item["match_type"] = match_type
            references.extend(items)
            shopping_results.append({"query": query, "results": len(items)})
        except Exception as exc:
            shopping_errors.append(f"{query}: {safe_stored_error(exc, provider='serpapi')}")
            shopping_results.append({"query": query, "results": 0})
    shopping["queries"] = shopping_results
    shopping["error"] = "; ".join(shopping_errors)
    if shopping["requests"] == 0:
        shopping["status"] = "failed"
        shopping["error"] = "No eligible Shopping queries"
    else:
        shopping["status"] = "success" if not shopping_errors else ("partial" if shopping["requests"] > len(shopping_errors) else "failed")
    if shopping["status"] != "success":
        errors.append(f"shopping: {shopping['error']}")

    valid = [item for item in references if _valid_reference(item)]
    unique = _deduplicate(valid)
    counts = {
        "before_dedup": len(valid),
        "after_dedup": len(unique),
        "external_requests": hosting["requests"] + lens["requests"] + shopping["requests"],
    }
    successful_stages = sum(stage["status"] in {"success", "partial"} for stage in (lens, shopping))
    final_status = "completed" if not errors and unique else ("completed_with_errors" if unique or successful_stages else "failed")
    if unique:
        data = _write_and_rank(product, "serpapi", unique)
    else:
        data = None
        if not errors:
            errors.append("No valid references returned")
        final_status = "failed"
    save_provider_status(
        product, "serpapi", final_status, "; ".join(errors),
        hosting=hosting, lens=lens, shopping=shopping, counts=counts,
    )
    if data is None:
        raise RuntimeError("Real reference search returned no valid references; existing Library preserved")
    return data


def search_references(product):
    query_plan = load_queries(product)
    provider_name = os.getenv("REFERENCE_PROVIDER", "mock").lower()
    if provider_name == "mock":
        return _search_mock(product, query_plan)
    if provider_name == "serpapi":
        return _search_serpapi(product, query_plan)
    save_provider_status(product, provider_name, "failed", f"Unknown reference provider: {provider_name}")
    raise ValueError(f"Unknown reference provider: {provider_name}")


def main():
    product = get_product()
    search_references(product)
    print(PRODUCT_ROOT / product / "references" / "references.json")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
