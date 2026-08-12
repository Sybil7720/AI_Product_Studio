import json
from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product


SCHEMA_VERSION = "2.0"


def _unique(values):
    result = []
    seen = set()
    for value in values:
        if not isinstance(value, str):
            continue
        value = " ".join(value.split())
        if value and value.lower() not in seen:
            seen.add(value.lower())
            result.append(value)
    return result


def load_product_profile(product):
    path = PRODUCT_ROOT / product / "vision" / "product_profile.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing product profile: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def build_queries(profile):
    product = profile.get("product", "")
    identity = profile.get("product_identity", {})
    names = {
        "name_cn": identity.get("name_cn") or "",
        "name_en": identity.get("name_en") or "",
        "name_jp": identity.get("name_jp") or "",
    }
    name_values = _unique([*names.values(), product])
    primary_name = names["name_en"] or names["name_cn"] or names["name_jp"] or product
    category = profile.get("category") or ""
    materials = _unique(profile.get("materials", []))
    features = _unique(profile.get("features", []))
    keywords = profile.get("search_keywords", {})

    same_product = _unique(
        name_values
        + [f'"{name}" exact product' for name in name_values]
        + list(keywords.get("google", []))[:2]
    )
    similar_product = _unique(
        [
            f"{primary_name} similar alternatives",
            f"{category} comparable products" if category else "",
            f"{' '.join(materials[:2])} {category}" if materials else "",
            f"{primary_name} {' '.join(features[:2])}" if features else "",
        ]
    )
    design_reference = _unique(
        [
            f"{primary_name} ecommerce product image design",
            f"{category} product photography layout" if category else "",
            f"{primary_name} listing infographic design",
        ]
    )

    platform_fallbacks = {
        "amazon_us": [f"{primary_name} Amazon US"],
        "amazon_jp": [f"{names['name_jp'] or primary_name} Amazon Japan"],
        "google": [f"{primary_name} product"],
        "ebay": [f"{primary_name} eBay"],
        "1688": [f"{names['name_cn'] or primary_name} 1688"],
    }
    platform_queries = {
        key: _unique(list(keywords.get(key, [])) + fallback)
        for key, fallback in platform_fallbacks.items()
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "identity": names,
        "context": {
            "category": category,
            "materials": materials,
            "features": features,
        },
        "queries": {
            "same_product": same_product,
            "similar_product": similar_product,
            "design_reference": design_reference,
            **platform_queries,
        },
    }


def generate_queries(product):
    profile = load_product_profile(product)
    data = build_queries(profile)
    output_dir = PRODUCT_ROOT / product / "references"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "images").mkdir(parents=True, exist_ok=True)
    output = output_dir / "search_queries.json"
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def main():
    product = get_product()
    generate_queries(product)
    print(PRODUCT_ROOT / product / "references" / "search_queries.json")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
