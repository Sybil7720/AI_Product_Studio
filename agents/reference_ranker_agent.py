import json
import math
from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product


SCHEMA_VERSION = "2.0"
MATCH_SCORES = {"same": 40.0, "similar": 30.0, "design": 20.0}


def load_references(product):
    path = PRODUCT_ROOT / product / "references" / "references.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing references: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def score_reference(reference):
    score = MATCH_SCORES.get(reference.get("match_type"), 0.0)
    rating = reference.get("rating")
    reviews = reference.get("reviews")
    if isinstance(rating, (int, float)):
        score += min(max(rating, 0), 5) * 4
    if isinstance(reviews, int) and reviews >= 0:
        score += min(math.log10(reviews + 1) * 5, 20)
    if isinstance(reference.get("price"), (int, float)) and reference.get("currency"):
        score += 5
    if reference.get("image_url") or reference.get("thumbnail_url"):
        score += 10
    if reference.get("brand"):
        score += 5
    return round(score, 2)


def rank_references(product):
    source = load_references(product)
    ranked = []
    for reference in source.get("references", []):
        item = dict(reference)
        item["rank_score"] = score_reference(item)
        ranked.append(item)

    def ordered(items):
        return sorted(items, key=lambda item: (-item["rank_score"], item["reference_id"]))

    premium = [
        item
        for item in ranked
        if item.get("brand")
        and isinstance(item.get("price"), (int, float))
        and isinstance(item.get("rating"), (int, float))
        and item["rating"] >= 4.5
        and (item.get("image_url") or item.get("thumbnail_url"))
    ]
    data = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "ranking_method": "deterministic_rules_v1",
        "same": ordered([item for item in ranked if item.get("match_type") == "same"]),
        "similar": ordered([item for item in ranked if item.get("match_type") == "similar"]),
        "design": ordered([item for item in ranked if item.get("match_type") == "design"]),
        "premium": ordered(premium),
    }
    output_dir = PRODUCT_ROOT / product / "references"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "images").mkdir(parents=True, exist_ok=True)
    (output_dir / "ranked.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return data


def main():
    product = get_product()
    rank_references(product)
    print(PRODUCT_ROOT / product / "references" / "ranked.json")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
