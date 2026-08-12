"""Small deterministic evidence adapter for the legacy Research pipeline."""

import json

from .paths import PRODUCT_ROOT


EMPTY_MARKERS = {
    "", "unknown", "unknown product", "none", "null", "n/a", "na",
    "placeholder", "please input product information", "synthetic material",
}


def _clean_scalar(value):
    if value is None or isinstance(value, (dict, list, tuple, set)):
        return ""
    text = str(value).strip()
    return "" if text.casefold() in EMPTY_MARKERS else text


def clean_list(value):
    values = value if isinstance(value, (list, tuple, set)) else [value]
    result = []
    for item in values:
        text = _clean_scalar(item)
        if text and text not in result:
            result.append(text)
    return result


def _load_json(path):
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def product_evidence(product, profile=None):
    profile = profile if isinstance(profile, dict) else _load_json(
        PRODUCT_ROOT / product / "vision" / "product_profile.json"
    )
    identity = profile.get("product_identity", {})
    identity = identity if isinstance(identity, dict) else {}
    analysis = profile.get("vision_analysis", {})
    analysis = analysis if isinstance(analysis, dict) else {}
    keywords = profile.get("search_keywords", {})
    keywords = keywords if isinstance(keywords, dict) else {}

    def combined(*keys):
        values = []
        for key in keys:
            values.extend(clean_list(profile.get(key)))
            values.extend(clean_list(analysis.get(key)))
        return clean_list(values)

    names = {
        key: _clean_scalar(identity.get(key) or profile.get(key) or analysis.get(key))
        for key in ("name_cn", "name_en", "name_jp")
    }
    safe_keywords = {
        key: clean_list(value) for key, value in keywords.items() if clean_list(value)
    }
    return {
        "product": product,
        "identity": names,
        "name": names["name_en"] or names["name_cn"] or names["name_jp"],
        "category": _clean_scalar(profile.get("category") or analysis.get("category")),
        "materials": combined("materials", "material"),
        "features": combined("features", "explicit_features"),
        "compatibility": combined("compatibility", "fitment", "models"),
        "installation": combined("installation", "installation_steps", "mounting"),
        "dimensions": combined("dimensions", "size"),
        "package_contents": combined("package_contents", "accessories"),
        "search_keywords": safe_keywords,
    }


def result_items(payload):
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        values = payload.get("results") or payload.get("references") or []
        return [item for item in values if isinstance(item, dict)]
    return []


def result_data_status(items):
    if not items:
        return "insufficient_evidence"
    return "mock" if all(item.get("data_status") == "mock" for item in items) else "observed"
