import argparse
import json
import tempfile
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from .paths import PRODUCT_ROOT
from .vision_provider.gemini_vision import analyze_with_prompt


SCHEMA_VERSION = "2.0"
TRISTATE_FIELDS = (
    "shape_preserved",
    "proportions_preserved",
    "color_preserved",
    "logo_preserved",
    "visible_components_preserved",
)
DIFFERENCE_FIELDS = (
    "added_components",
    "missing_components",
    "duplicated_components",
    "altered_components",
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


def _fit_panel(image, size):
    image = ImageOps.exif_transpose(image).convert("RGB")
    contained = ImageOps.contain(image, size)
    panel = Image.new("RGB", size, "white")
    panel.paste(contained, ((size[0] - contained.width) // 2, (size[1] - contained.height) // 2))
    return panel


def _comparison_canvas(source_image, generated_image, output_path):
    panel_size = (1024, 1024)
    header = 72
    canvas = Image.new("RGB", (panel_size[0] * 2, panel_size[1] + header), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 24), "PRODUCT SOURCE — IDENTITY TRUTH", fill="black")
    draw.text((panel_size[0] + 24, 24), "GENERATED OUTPUT — VALIDATE", fill="black")
    with Image.open(source_image) as source:
        canvas.paste(_fit_panel(source, panel_size), (0, header))
    with Image.open(generated_image) as generated:
        canvas.paste(_fit_panel(generated, panel_size), (panel_size[0], header))
    draw.line((panel_size[0], 0, panel_size[0], canvas.height), fill="black", width=4)
    canvas.save(output_path, format="JPEG", quality=92)


def _prompt(profile, metadata):
    context = {
        "product_identity": profile.get("product_identity", {}),
        "category": profile.get("category", "unknown"),
        "materials": profile.get("materials", profile.get("material", [])),
        "factual_features": profile.get("features", []),
        "generation_task": {
            "image_type": metadata.get("image_type", "unknown"),
            "operation": metadata.get("operation", "unknown"),
        },
    }
    return f"""
You are validating product fidelity in a side-by-side comparison image.
LEFT is PRODUCT SOURCE and is the only source of truth for product anatomy.
RIGHT is GENERATED OUTPUT.

Compare only visible evidence. Do not infer hidden parts, real fonts, functions, or
components. If an item cannot be reliably judged, return the string "unknown".
A factual feature is not permission for the generated image to add a physical object.
Pay special attention to duplicated cables and to added white filter-like components.

Auxiliary context (not anatomy evidence):
{json.dumps(context, ensure_ascii=False)}

Return ONLY one JSON object with exactly these fields:
{{
  "fidelity_pass": true,
  "score": 0,
  "shape_preserved": true,
  "proportions_preserved": true,
  "color_preserved": true,
  "logo_preserved": "unknown",
  "visible_components_preserved": true,
  "added_components": [],
  "missing_components": [],
  "duplicated_components": [],
  "altered_components": [],
  "notes": []
}}

Use booleans only when visually supported. Lists must name the visible difference
concisely. The score is advisory only; do not invent precision.
""".strip()


def _tristate(value):
    if value is True or value is False:
        return value
    return "unknown"


def _strings(value):
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _classify(result):
    differences = {key: _strings(result.get(key)) for key in DIFFERENCE_FIELDS}
    states = {key: _tristate(result.get(key)) for key in TRISTATE_FIELDS}
    critical_false = any(states[key] is False for key in (
        "shape_preserved", "proportions_preserved", "visible_components_preserved"
    ))
    has_differences = any(differences.values())
    unknown_count = sum(value == "unknown" for value in states.values())
    if has_differences or critical_false:
        status = "failed"
    elif unknown_count or result.get("fidelity_pass") is not True:
        status = "warning"
    else:
        status = "pass"

    # Transparent coarse score: start at 100, deduct 20 for each failed preservation
    # field, 15 for each non-empty difference category, and 5 for each unknown field.
    false_count = sum(value is False for value in states.values())
    difference_categories = sum(bool(value) for value in differences.values())
    score = max(0, 100 - false_count * 20 - difference_categories * 15 - unknown_count * 5)
    return status, score, states, differences


def validate_fidelity(product, generated_image, analyzer=analyze_with_prompt):
    product_root = (PRODUCT_ROOT / product).resolve()
    generated_root = (product_root / "design" / "generated").resolve()
    generated_path = Path(generated_image)
    if not generated_path.is_absolute():
        generated_path = generated_root / generated_path
    generated_path = _inside(generated_path, generated_root, "Generated image")
    if not generated_path.is_file():
        raise FileNotFoundError(f"Missing generated image: {generated_path}")

    metadata_path = generated_path.with_suffix(".json")
    metadata = _load_json(metadata_path)
    if metadata.get("product") != product:
        raise ValueError("Generation metadata belongs to another product")
    source_path = Path(metadata.get("source_product_image", ""))
    if not source_path.is_absolute():
        source_path = Path.cwd() / source_path
    source_path = _inside(source_path, product_root, "Product source image")
    if not source_path.is_file():
        raise FileNotFoundError(f"Missing product source image: {source_path}")
    profile_path = product_root / "vision" / "product_profile.json"
    profile = _load_json(profile_path)

    temporary_name = None
    try:
        with tempfile.NamedTemporaryFile(prefix="design_fidelity_", suffix=".jpg", delete=False) as handle:
            temporary_name = handle.name
        _comparison_canvas(source_path, generated_path, temporary_name)
        raw = analyzer(temporary_name, _prompt(profile, metadata))
        if not isinstance(raw, dict) or "raw_response" in raw:
            raise ValueError("Fidelity analyzer did not return structured JSON")
    finally:
        if temporary_name:
            Path(temporary_name).unlink(missing_ok=True)

    status, score, states, differences = _classify(raw)
    report = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "generated_image": str(generated_path),
        "source_product_image": str(source_path),
        "validated_at": datetime.now().isoformat(),
        "fidelity_status": status,
        "fidelity_pass": status == "pass",
        "score": score,
        **states,
        **differences,
        "notes": _strings(raw.get("notes")),
        "scoring_rule": "100 - 20 per false preservation field - 15 per non-empty difference category - 5 per unknown field",
    }
    report_path = generated_root / f"{generated_path.stem}_fidelity.json"
    _write_json(report_path, report)

    metadata["fidelity_status"] = status
    metadata["fidelity_score"] = score
    metadata["fidelity_report"] = str(report_path)
    metadata["fidelity_validation"] = {
        "validated_at": report["validated_at"],
        "added_components": report["added_components"],
        "missing_components": report["missing_components"],
        "duplicated_components": report["duplicated_components"],
        "altered_components": report["altered_components"],
        "notes": report["notes"],
    }
    _write_json(metadata_path, metadata)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("generated_image")
    args = parser.parse_args()
    print(json.dumps(validate_fidelity(args.product, args.generated_image), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
