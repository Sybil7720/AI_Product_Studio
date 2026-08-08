import json
import math
from datetime import datetime

from .product_context import get_product, set_product
from .reference_image_agent import SCHEMA_VERSION, _load_json, _reference_dir, _write_json


CATEGORY_LIMIT = 5
TOP_OVERALL_LIMIT = 12
VISUAL_CATEGORIES = (
    "hero", "detail", "material", "installation", "lifestyle", "premium_style"
)
NEGATIVE_QUALITY_FLAGS = {
    "blurry", "low_resolution", "watermark", "excessive_text",
    "cropped_product", "unclear_product",
}


def _rank_scores(ranked):
    scores = {}
    for category in ("same", "similar", "design", "premium"):
        for item in ranked.get(category, []):
            reference_id = item.get("reference_id")
            score = item.get("rank_score")
            if reference_id and isinstance(score, (int, float)):
                scores[reference_id] = max(scores.get(reference_id, 0), score)
    return scores


def score_reference(reference, analysis, rank_score=0):
    score = min(max(float(rank_score), 0), 100) * 0.2
    score += {"same": 25, "similar": 15, "design": 10}.get(reference.get("match_type"), 0)
    if reference.get("local_image") and reference.get("image_download_status") == "success":
        score += 15
    rating = reference.get("rating")
    reviews = reference.get("reviews")
    if isinstance(rating, (int, float)):
        score += min(max(rating, 0), 5) / 5 * 6
    if isinstance(reviews, int) and reviews >= 0:
        score += min(math.log10(reviews + 1) * 2, 6)
    if analysis:
        score += 12
        clarity = str(analysis.get("layout", {}).get("composition_clarity", "")).lower()
        prominence = str(
            analysis.get("product_presentation", {}).get("product_prominence", "")
        ).lower()
        if clarity in {"high", "clear", "strong"} or "clear" in clarity:
            score += 5
        if prominence in {"high", "prominent", "strong"} or "prominent" in prominence:
            score += 5
        score += min(len(analysis.get("useful_for", [])), 3) * 3
        flags = {str(item).lower() for item in analysis.get("quality_flags", [])}
        score -= min(len(flags & NEGATIVE_QUALITY_FLAGS) * 5, 20)
    return round(max(score, 0), 2)


def _selected_item(reference, analysis, score):
    return {
        **reference,
        "intelligence_score": score,
        "useful_for": analysis.get("useful_for", []),
        "visual_summary": analysis.get("visual_summary", "unknown"),
        "design_style": analysis.get("design_style", []),
        "quality_flags": analysis.get("quality_flags", []),
    }


def select_reference_intelligence(product):
    reference_dir = _reference_dir(product)
    references_path = reference_dir / "references.json"
    index_path = reference_dir / "image_index.json"
    analysis_path = reference_dir / "visual_analysis.json"
    for path in (references_path, index_path, analysis_path):
        if not path.exists():
            raise FileNotFoundError(f"Missing Reference Intelligence input: {path}")

    references = _load_json(references_path).get("references", [])
    ranked = _load_json(reference_dir / "ranked.json")
    image_index = _load_json(index_path).get("images", [])
    visual_data = _load_json(analysis_path)
    analyses = {
        item.get("reference_id"): item for item in visual_data.get("analyses", [])
        if item.get("reference_id")
    }
    masters = {
        item.get("reference_id") for item in image_index
        if item.get("status") == "success" and not item.get("duplicate_of")
    }
    rank_scores = _rank_scores(ranked)
    scored = []
    for reference in references:
        reference_id = reference.get("reference_id")
        if reference_id not in masters or reference_id not in analyses:
            continue
        analysis = analyses[reference_id]
        score = score_reference(reference, analysis, rank_scores.get(reference_id, 0))
        scored.append(_selected_item(reference, analysis, score))
    scored.sort(key=lambda item: (-item["intelligence_score"], item.get("reference_id", "")))

    status_path = reference_dir / "intelligence_status.json"
    status = _load_json(status_path, {"schema_version": SCHEMA_VERSION})
    if not scored:
        status.update(
            {
                "schema_version": SCHEMA_VERSION,
                "updated_at": datetime.now().isoformat(),
                "selected": 0,
                "status": "failed",
                "error": "No successfully analyzed references; existing selection preserved",
            }
        )
        _write_json(status_path, status)
        raise RuntimeError("No analyzed references available; existing selection preserved")

    selected = {
        "same_product": [item for item in scored if item.get("match_type") == "same"][:CATEGORY_LIMIT],
        "hero": [],
        "detail": [],
        "material": [],
        "installation": [],
        "lifestyle": [],
        "premium_style": [],
        "top_overall": scored[:TOP_OVERALL_LIMIT],
    }
    memberships = {
        item.get("reference_id"): 1 if item.get("match_type") == "same" and item in selected["same_product"] else 0
        for item in scored
    }
    for category in VISUAL_CATEGORIES:
        for item in scored:
            reference_id = item.get("reference_id")
            if category not in item.get("useful_for", []) or memberships[reference_id] >= 3:
                continue
            selected[category].append(item)
            memberships[reference_id] += 1
            if len(selected[category]) >= CATEGORY_LIMIT:
                break

    data = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "scoring_method": "transparent_reference_intelligence_v1",
        **selected,
    }
    _write_json(reference_dir / "selected_references.json", data)
    unique_selected = {
        item.get("reference_id") for category in selected.values() for item in category
    }
    status.update(
        {
            "schema_version": SCHEMA_VERSION,
            "updated_at": datetime.now().isoformat(),
            "selected": len(unique_selected),
            "status": "completed_with_errors"
            if status.get("download_failed", 0) or status.get("analysis_failed", 0)
            else "completed",
            "error": "",
        }
    )
    _write_json(status_path, status)
    return data


def main():
    product = get_product()
    select_reference_intelligence(product)
    print(_reference_dir(product) / "selected_references.json")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
