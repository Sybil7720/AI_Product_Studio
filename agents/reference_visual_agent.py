import json
from datetime import datetime
from pathlib import Path


from .product_context import get_product, set_product
from .reference_image_agent import SCHEMA_VERSION, _load_json, _reference_dir, _write_json
from .vision_provider.gemini_vision import analyze_with_prompt
from .error_utils import safe_stored_error

from .paths import load_project_dotenv

load_project_dotenv()

MAX_GEMINI_ANALYSES = 15
USEFUL_FOR = {
    "hero", "detail", "material", "installation", "comparison", "lifestyle",
    "feature", "premium_style",
}
CONFIDENCE_LEVELS = {"high", "medium", "low", "unknown"}

VISUAL_ANALYSIS_PROMPT = """
You are analyzing an ecommerce reference image for reusable visual-design value.
Return ONLY valid JSON, without Markdown or commentary.

Analyze visible composition and presentation, not product identity. Use "unknown"
when evidence is insufficient. Never infer CTR, sales, conversion performance,
specific font family names, hidden materials, or other facts not visible.

Required JSON structure:
{
  "visual_type": [],
  "layout": {
    "composition": "unknown",
    "product_position": "unknown",
    "product_scale": "unknown",
    "composition_clarity": "unknown",
    "negative_space": "unknown"
  },
  "product_presentation": {
    "view_angle": "unknown",
    "product_prominence": "unknown",
    "crop": "unknown",
    "context": "unknown"
  },
  "background": {
    "type": "unknown",
    "color": "unknown",
    "treatment": "unknown"
  },
  "lighting": {
    "style": "unknown",
    "direction": "unknown",
    "contrast": "unknown",
    "shadow": "unknown"
  },
  "text_usage": {
    "amount": "unknown",
    "hierarchy": "unknown",
    "placement": "unknown"
  },
  "selling_point_visualization": {
    "method": [],
    "summary": "unknown"
  },
  "design_style": [],
  "useful_for": [],
  "quality_flags": [],
  "visual_summary": "unknown",
  "confidence": {
    "layout": "unknown",
    "product_presentation": "unknown",
    "background": "unknown",
    "lighting": "unknown",
    "text_usage": "unknown"
  }
}

useful_for may contain only: hero, detail, material, installation, comparison,
lifestyle, feature, premium_style. quality_flags should contain only visible
issues such as blurry, low_resolution, watermark, excessive_text, cropped_product,
unclear_product, or none.
"""


def _dict(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    return value if isinstance(value, list) else []


def _text(value):
    return value.strip() if isinstance(value, str) and value.strip() else "unknown"


def _confidence(value):
    value = value.lower() if isinstance(value, str) else "unknown"
    return value if value in CONFIDENCE_LEVELS else "unknown"


def normalize_visual_analysis(raw, reference_id):
    if not isinstance(raw, dict) or raw.get("raw_response"):
        raise ValueError("Gemini did not return structured visual analysis")
    layout = _dict(raw.get("layout"))
    presentation = _dict(raw.get("product_presentation"))
    background = _dict(raw.get("background"))
    lighting = _dict(raw.get("lighting"))
    text_usage = _dict(raw.get("text_usage"))
    selling = _dict(raw.get("selling_point_visualization"))
    confidence = _dict(raw.get("confidence"))
    return {
        "reference_id": reference_id,
        "visual_type": [_text(item) for item in _list(raw.get("visual_type"))],
        "layout": {
            "composition": _text(layout.get("composition")),
            "product_position": _text(layout.get("product_position")),
            "product_scale": _text(layout.get("product_scale")),
            "composition_clarity": _text(layout.get("composition_clarity")),
            "negative_space": _text(layout.get("negative_space")),
        },
        "product_presentation": {
            "view_angle": _text(presentation.get("view_angle")),
            "product_prominence": _text(presentation.get("product_prominence")),
            "crop": _text(presentation.get("crop")),
            "context": _text(presentation.get("context")),
        },
        "background": {
            "type": _text(background.get("type")),
            "color": _text(background.get("color")),
            "treatment": _text(background.get("treatment")),
        },
        "lighting": {
            "style": _text(lighting.get("style")),
            "direction": _text(lighting.get("direction")),
            "contrast": _text(lighting.get("contrast")),
            "shadow": _text(lighting.get("shadow")),
        },
        "text_usage": {
            "amount": _text(text_usage.get("amount")),
            "hierarchy": _text(text_usage.get("hierarchy")),
            "placement": _text(text_usage.get("placement")),
        },
        "selling_point_visualization": {
            "method": [_text(item) for item in _list(selling.get("method"))],
            "summary": _text(selling.get("summary")),
        },
        "design_style": [_text(item) for item in _list(raw.get("design_style"))],
        "useful_for": [
            item for item in _list(raw.get("useful_for")) if item in USEFUL_FOR
        ],
        "quality_flags": [_text(item) for item in _list(raw.get("quality_flags"))],
        "visual_summary": _text(raw.get("visual_summary")),
        "confidence": {
            key: _confidence(confidence.get(key))
            for key in ("layout", "product_presentation", "background", "lighting", "text_usage")
        },
    }


def analyze_reference_visuals(product, limit=MAX_GEMINI_ANALYSES, analyzer=None):
    reference_dir = _reference_dir(product)
    index_path = reference_dir / "image_index.json"
    if not index_path.exists():
        raise FileNotFoundError(f"Missing image index: {index_path}")
    index = _load_json(index_path)
    candidates = [
        item for item in index.get("images", [])
        if item.get("status") == "success"
        and not item.get("duplicate_of")
        and item.get("local_image")
    ][: min(max(int(limit), 0), MAX_GEMINI_ANALYSES)]
    analyze = analyzer or analyze_with_prompt
    analyses = []
    failures = []
    for item in candidates:
        reference_id = item.get("reference_id")
        try:
            raw = analyze(Path(item["local_image"]), VISUAL_ANALYSIS_PROMPT)
            analyses.append(normalize_visual_analysis(raw, reference_id))
        except Exception as exc:
            failures.append({"reference_id": reference_id, "error": safe_stored_error(exc, provider="gemini")})

    data = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "analyses": analyses,
        "failures": failures,
    }
    _write_json(reference_dir / "visual_analysis.json", data)
    status_path = reference_dir / "intelligence_status.json"
    status = _load_json(status_path, {"schema_version": SCHEMA_VERSION})
    status.update(
        {
            "schema_version": SCHEMA_VERSION,
            "updated_at": datetime.now().isoformat(),
            "gemini_candidates": len(candidates),
            "analyzed": len(analyses),
            "analysis_failed": len(failures),
            "status": "analyzed" if analyses else "failed",
        }
    )
    _write_json(status_path, status)
    return data


def main():
    product = get_product()
    analyze_reference_visuals(product)
    print(_reference_dir(product) / "visual_analysis.json")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
