import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path


SCHEMA_VERSION = "2.0"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
PRODUCT_ROOT = PROJECT_ROOT / "products"
MEMORY_ROOT = PROJECT_ROOT / "designs" / "memory"
FEEDBACK_PATH = MEMORY_ROOT / "design_feedback.json"
PREFERENCES_PATH = MEMORY_ROOT / "design_preferences.json"
MINIMUM_SAMPLES = 3

QUALITY_REASONS = {
    "Product fidelity",
    "Wrong text / unsupported claim",
}
PREFERENCE_REASONS = {
    "Layout",
    "Color",
    "Typography",
    "Product too small",
    "Product too large",
    "Too busy",
    "Too empty",
    "Style mismatch",
    "Reference influence too strong",
    "Template inheritance too weak",
    "Other",
}
LIKED_ASPECTS = {
    "Layout",
    "Color",
    "Product focus",
    "Typography",
    "Clean composition",
    "Template match",
    "Reference usage",
    "Other",
}


def _load_json(path, default):
    if not path.exists():
        return default
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return data


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def _inside(path, root, label):
    resolved = path.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"{label} is outside the allowed directory") from exc
    return resolved


def _clean_choices(values, allowed, label):
    values = list(dict.fromkeys(str(value).strip() for value in (values or []) if str(value).strip()))
    invalid = sorted(set(values) - allowed)
    if invalid:
        raise ValueError(f"Unknown {label}: {invalid}")
    return values


def _quality_failures(generated_dir, stem, user_reported):
    fidelity = _load_json(generated_dir / f"{stem}_fidelity.json", {})
    content = _load_json(generated_dir / f"{stem}_content.json", {})
    return {
        "fidelity": {
            "status": fidelity.get("fidelity_status", "unknown"),
            "score": fidelity.get("score"),
            "added_components": fidelity.get("added_components", []),
            "missing_components": fidelity.get("missing_components", []),
            "duplicated_components": fidelity.get("duplicated_components", []),
            "altered_components": fidelity.get("altered_components", []),
        },
        "content": {
            "status": content.get("content_status", "unknown"),
            "score": content.get("score"),
            "unsupported_claims": content.get("unsupported_claims", []),
            "foreign_product_terms": content.get("foreign_product_terms", []),
            "brand_or_model_leakage": content.get("brand_or_model_leakage", []),
            "reference_text_leakage": content.get("reference_text_leakage", []),
        },
        "user_reported": user_reported,
    }


def _trend(counter):
    return [
        {"value": value, "count": count, "support": count}
        for value, count in sorted(counter.items(), key=lambda item: (-item[1], item[0].casefold()))
    ]


def rebuild_preferences(feedback_memory=None, updated_at=None):
    memory = feedback_memory or _load_json(
        FEEDBACK_PATH, {"schema_version": SCHEMA_VERSION, "feedback": []}
    )
    entries = [entry for entry in memory.get("feedback", []) if entry.get("user_rating") in {"keep", "reject"}]
    keep = [entry for entry in entries if entry["user_rating"] == "keep"]
    reject = [entry for entry in entries if entry["user_rating"] == "reject"]
    stable = len(entries) >= MINIMUM_SAMPLES
    modes = Counter(entry.get("design_mode") for entry in keep if entry.get("design_mode"))
    templates = Counter(entry.get("template_id") for entry in keep if entry.get("template_id"))
    image_types = Counter(entry.get("image_type") for entry in keep if entry.get("image_type"))
    liked = Counter(
        tag for entry in keep for tag in entry.get("user_preferences", {}).get("liked", [])
    )
    disliked = Counter(
        tag for entry in reject for tag in entry.get("user_preferences", {}).get("disliked", [])
    )
    result = {
        "schema_version": SCHEMA_VERSION,
        "updated_at": updated_at or datetime.now().isoformat(),
        "sample_size": len(entries),
        "keep_count": len(keep),
        "reject_count": len(reject),
        "trend_status": "established" if stable else "early_signal",
        "minimum_samples": MINIMUM_SAMPLES,
        "preferred": {
            "design_modes": _trend(modes) if stable else [],
            "templates": _trend(templates) if stable else [],
            "image_types": _trend(image_types) if stable else [],
            "user_tags": _trend(liked) if stable else [],
        },
        "avoid": {"user_tags": _trend(disliked) if stable else []},
    }
    _write_json(PREFERENCES_PATH, result)
    return result


def record_feedback(
    product,
    image_path,
    rating,
    quality_reasons=None,
    preference_reasons=None,
    liked_aspects=None,
    note="",
):
    if rating not in {"keep", "reject"}:
        raise ValueError("Rating must be keep or reject")
    quality_reasons = _clean_choices(quality_reasons, QUALITY_REASONS, "quality reason")
    preference_reasons = _clean_choices(preference_reasons, PREFERENCE_REASONS, "preference reason")
    liked_aspects = _clean_choices(liked_aspects, LIKED_ASPECTS, "liked aspect")
    if rating == "keep":
        quality_reasons = []
        preference_reasons = []
    else:
        liked_aspects = []

    product_root = _inside(PRODUCT_ROOT / product, PRODUCT_ROOT, "Product")
    generated_dir = (product_root / "design" / "generated").resolve()
    image = Path(image_path)
    if not image.is_absolute():
        image = PROJECT_ROOT / image if image.parts[:1] == ("products",) else generated_dir / image
    image = _inside(image, generated_dir, "Generated image")
    if not image.is_file():
        raise FileNotFoundError(f"Missing generated image: {image}")
    metadata_path = image.with_suffix(".json")
    metadata = _load_json(metadata_path, {})
    if metadata.get("product") != product:
        raise ValueError("Generation metadata belongs to another product")

    plan = _load_json(product_root / "design" / "generation_plan.json", {})
    brief = _load_json(product_root / "design" / "design_brief.json", {})
    if plan.get("product") != product or brief.get("product") != product:
        raise ValueError("Design evidence belongs to another product")
    task = next(
        (item for item in plan.get("tasks", []) if item.get("task_id") == metadata.get("task_id")),
        None,
    )
    if task is None:
        raise ValueError("Generation task is not present in the current product plan")

    relative_image = image.relative_to(PROJECT_ROOT).as_posix()
    feedback_id = "feedback_" + hashlib.sha256(
        f"{product}:{relative_image}".encode("utf-8")
    ).hexdigest()
    memory = _load_json(FEEDBACK_PATH, {"schema_version": SCHEMA_VERSION, "feedback": []})
    existing = next(
        (entry for entry in memory.get("feedback", []) if entry.get("feedback_id") == feedback_id),
        None,
    )
    now = datetime.now().isoformat()
    quality = _quality_failures(generated_dir, image.stem, quality_reasons)
    entry = {
        "feedback_id": feedback_id,
        "created_at": existing.get("created_at", now) if existing else now,
        "updated_at": now,
        "product": product,
        "image_path": relative_image,
        "image_type": metadata.get("image_type", task.get("image_type", "")),
        "version": metadata.get("version", ""),
        "user_rating": rating,
        "template_id": metadata.get("template_id", brief.get("template", {}).get("template_id", "")),
        "design_mode": metadata.get("design_mode", brief.get("design_mode", "")),
        "provider": metadata.get("provider", ""),
        "model": metadata.get("model", ""),
        "reference_ids": metadata.get("reference_ids", task.get("reference_ids_used", [])),
        "selling_points": task.get("selling_points", []),
        "visual_context": {
            "composition": task.get("composition", ""),
            "product_placement": task.get("product_placement", ""),
            "background": task.get("background", ""),
            "lighting": task.get("lighting", ""),
            "color_direction": task.get("color_direction", {}),
            "typography_direction": task.get("typography_direction", ""),
            "text_hierarchy": task.get("text_hierarchy", ""),
            "template_rules": task.get("template_rules_used", []),
        },
        "quality_failures": quality,
        "user_preferences": {
            "liked": liked_aspects,
            "disliked": preference_reasons,
            "note": str(note or "").strip(),
        },
        "rejection_reason": quality_reasons + preference_reasons if rating == "reject" else [],
    }
    feedback = [item for item in memory.get("feedback", []) if item.get("feedback_id") != feedback_id]
    feedback.append(entry)
    feedback.sort(key=lambda item: (item.get("created_at", ""), item.get("feedback_id", "")))
    updated_memory = {"schema_version": SCHEMA_VERSION, "feedback": feedback}

    # Prepare and atomically replace each file. Existing files remain valid if a later
    # write fails; every individual JSON file is never partially written.
    _write_json(FEEDBACK_PATH, updated_memory)
    preferences = rebuild_preferences(updated_memory, updated_at=now)
    metadata["user_rating"] = rating
    metadata["rated_at"] = now
    _write_json(metadata_path, metadata)
    return entry, preferences


def load_feedback_memory():
    return _load_json(FEEDBACK_PATH, {"schema_version": SCHEMA_VERSION, "feedback": []})


def load_preferences():
    return _load_json(PREFERENCES_PATH, {})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("image_path")
    parser.add_argument("--rating", required=True, choices=["keep", "reject"])
    parser.add_argument("--quality-reason", action="append", default=[])
    parser.add_argument("--preference-reason", action="append", default=[])
    parser.add_argument("--liked", action="append", default=[])
    parser.add_argument("--note", default="")
    args = parser.parse_args()
    entry, preferences = record_feedback(
        args.product,
        args.image_path,
        args.rating,
        args.quality_reason,
        args.preference_reason,
        args.liked,
        args.note,
    )
    print(json.dumps({"feedback": entry, "preferences": preferences}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
