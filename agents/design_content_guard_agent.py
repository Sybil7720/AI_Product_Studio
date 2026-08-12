import argparse
import json
from datetime import datetime
from pathlib import Path

from .paths import PRODUCT_ROOT
from .vision_provider.gemini_vision import analyze_with_prompt


SCHEMA_VERSION = "2.0"
CONTAMINATION_FIELDS = (
    "unsupported_claims",
    "foreign_product_terms",
    "brand_or_model_leakage",
    "reference_text_leakage",
)


def _load_json(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return data


def _write_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def _inside(path, root, label):
    resolved = path.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"{label} is outside the current product") from exc
    return resolved


def _strings(value):
    if value == "unknown":
        return ["unknown"]
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _approved_claims(task, brief):
    if task.get("image_type") == "hero":
        return []
    brief_points = {
        (str(item.get("text", "")).strip(), str(item.get("source", "")).strip())
        for item in brief.get("selling_points", [])
        if isinstance(item, dict) and item.get("text") and item.get("source")
    }
    approved = []
    for item in task.get("selling_points", []):
        if not isinstance(item, dict):
            continue
        pair = (str(item.get("text", "")).strip(), str(item.get("source", "")).strip())
        if pair in brief_points and pair[0] and pair[0] not in approved:
            approved.append(pair[0])
    return approved


def _prompt(profile, task, brief, metadata, approved_claims):
    evidence = {
        "product_identity": profile.get("product_identity", {}),
        "category": profile.get("category", "unknown"),
        "approved_claims": approved_claims,
        "task_evidence": task.get("evidence", []),
        "brief_evidence": brief.get("evidence", []),
        "image_type": metadata.get("image_type", task.get("image_type", "unknown")),
    }
    return f"""
You are auditing visible text and semantic claims in one generated ecommerce image.
Use ONLY the evidence below. Product identity, category, and approved claims are the
only factual copy sources. Template and Reference images are never factual or copy
evidence. Do not legalize a claim merely because it is visible in the generated image.

EVIDENCE:
{json.dumps(evidence, ensure_ascii=False)}

Read all reliably visible text. Use "unknown" for text that cannot be read reliably;
do not guess. Classify unsupported specifications, quantities, voltages, functions,
installation or compatibility claims, marketing phrases, foreign product/category
terms, brands/models not supported by identity, and apparent reference/template copy.
For this known test image, pay close attention to any vehicle, automotive-interior,
installation, or unrelated brand semantics, but decide from the current category and
evidence rather than from a permanent blacklist.

Return ONLY one JSON object:
{{
  "detected_text": [],
  "allowed_claims": {json.dumps(approved_claims, ensure_ascii=False)},
  "unsupported_claims": [],
  "foreign_product_terms": [],
  "brand_or_model_leakage": [],
  "reference_text_leakage": [],
  "notes": []
}}
""".strip()


def _classify(raw):
    fields = {key: _strings(raw.get(key)) for key in CONTAMINATION_FIELDS}
    detected = _strings(raw.get("detected_text"))
    notes = _strings(raw.get("notes"))
    has_contamination = any(fields.values())
    has_unknown = "unknown" in detected or any("unknown" in values for values in fields.values())
    if has_contamination and not all(values == ["unknown"] for values in fields.values() if values):
        status = "failed"
    elif has_unknown or any("uncertain" in note.lower() or "cannot" in note.lower() for note in notes):
        status = "warning"
    else:
        status = "pass"
    contaminated_categories = sum(bool(values and values != ["unknown"]) for values in fields.values())
    score = max(0, 100 - contaminated_categories * 25 - (10 if has_unknown else 0))
    return status, score, detected, fields, notes


def validate_content(product, generated_image, analyzer=analyze_with_prompt):
    product_root = (PRODUCT_ROOT / product).resolve()
    design_root = (product_root / "design").resolve()
    generated_root = (design_root / "generated").resolve()
    image_path = Path(generated_image)
    if not image_path.is_absolute():
        image_path = generated_root / image_path
    image_path = _inside(image_path, generated_root, "Generated image")
    if not image_path.is_file():
        raise FileNotFoundError(f"Missing generated image: {image_path}")

    metadata_path = image_path.with_suffix(".json")
    metadata = _load_json(metadata_path)
    if metadata.get("product") != product:
        raise ValueError("Generation metadata belongs to another product")
    profile = _load_json(product_root / "vision" / "product_profile.json")
    plan = _load_json(design_root / "generation_plan.json")
    brief = _load_json(design_root / "design_brief.json")
    task = next(
        (item for item in plan.get("tasks", []) if item.get("task_id") == metadata.get("task_id")),
        None,
    )
    if task is None:
        raise ValueError("Generation task is not present in the current product plan")
    if plan.get("product") != product or brief.get("product") != product:
        raise ValueError("Content evidence belongs to another product")

    allowed = _approved_claims(task, brief)
    raw = analyzer(image_path, _prompt(profile, task, brief, metadata, allowed))
    if not isinstance(raw, dict) or "raw_response" in raw:
        raise ValueError("Content analyzer did not return structured JSON")
    status, score, detected, fields, notes = _classify(raw)
    report = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "generated_image": str(image_path),
        "validated_at": datetime.now().isoformat(),
        "content_status": status,
        "score": score,
        "detected_text": detected,
        "allowed_claims": allowed,
        **fields,
        "notes": notes,
        "scoring_rule": "100 - 25 per non-empty contamination category - 10 when text is unknown",
    }
    report_path = generated_root / f"{image_path.stem}_content.json"
    _write_json(report_path, report)

    metadata["content_status"] = status
    metadata["content_score"] = score
    metadata["content_report"] = str(report_path)
    metadata["content_validation"] = {
        "validated_at": report["validated_at"],
        "detected_text": detected,
        **fields,
        "notes": notes,
    }
    _write_json(metadata_path, metadata)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("generated_image")
    args = parser.parse_args()
    print(json.dumps(validate_content(args.product, args.generated_image), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
