import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

from .paths import DESIGN_ROOT
from .vision_provider.gemini_vision import analyze_with_prompt
from .error_utils import safe_stored_error


SCHEMA_VERSION = "2.0"
TEMPLATE_ROOT = DESIGN_ROOT / "templates"
MEMORY_ROOT = DESIGN_ROOT / "memory"
OUTPUT_ROOT = DESIGN_ROOT / "outputs"
MEMORY_PATH = MEMORY_ROOT / "design_memory.json"
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
CONFIDENCE_LEVELS = {"high", "medium", "low", "unknown"}


DESIGN_ANALYSIS_PROMPT = """
You are an ecommerce design-system analyst.

Analyze the uploaded ecommerce design template as a reusable visual system.
Return ONLY valid JSON. Do not include Markdown or commentary.

Use only visible evidence. When something cannot be judged reliably, use
"unknown". Never invent a specific font family, CTR, conversion rate, brand,
product category, or performance claim.

Required JSON structure:
{
  "template_identity": {
    "name": "unknown",
    "template_type": "unknown",
    "style_tags": [],
    "category_tags": []
  },
  "visual_style": {
    "style": "unknown",
    "mood": "unknown",
    "visual_density": "unknown"
  },
  "layout": {
    "canvas_ratio": "unknown",
    "layout_grid": "unknown",
    "product_position": "unknown",
    "product_scale": "unknown",
    "text_regions": [],
    "negative_space": "unknown",
    "summary": "unknown"
  },
  "color_system": {
    "palette": [],
    "background": "unknown",
    "primary_color": "unknown",
    "accent_color": "unknown"
  },
  "typography": {
    "character": "unknown",
    "headline_hierarchy": "unknown",
    "body_hierarchy": "unknown",
    "summary": "unknown"
  },
  "product_rendering": {
    "lighting": "unknown",
    "shadow": "unknown",
    "reflection": "unknown",
    "background_treatment": "unknown",
    "summary": "unknown"
  },
  "graphic_elements": {
    "icons": [],
    "badges": [],
    "arrows": [],
    "separators": [],
    "other": []
  },
  "content_structure": [
    {
      "order": 1,
      "module": "unknown",
      "purpose": "unknown"
    }
  ],
  "reusable_rules": [],
  "avoid_rules": [],
  "confidence": {
    "layout": "unknown",
    "color_system": "unknown",
    "typography": "unknown",
    "product_rendering": "unknown"
  }
}
"""


def ensure_design_directories():
    for directory in (TEMPLATE_ROOT, MEMORY_ROOT, OUTPUT_ROOT):
        directory.mkdir(parents=True, exist_ok=True)


def template_id_for_bytes(image_bytes):
    return "template_" + hashlib.sha256(image_bytes).hexdigest()


def _dict(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    return value if isinstance(value, list) else []


def _text(value):
    return value if isinstance(value, str) and value.strip() else "unknown"


def _confidence(value):
    value = value.lower() if isinstance(value, str) else "unknown"
    return value if value in CONFIDENCE_LEVELS else "unknown"


def normalize_design_profile(raw_profile, template_id, source_path, template_name=None):
    if not isinstance(raw_profile, dict) or raw_profile.get("raw_response"):
        raise ValueError("Gemini did not return a structured Design Profile")

    identity = _dict(raw_profile.get("template_identity"))
    visual_style = _dict(raw_profile.get("visual_style"))
    layout = _dict(raw_profile.get("layout"))
    color_system = _dict(raw_profile.get("color_system"))
    typography = _dict(raw_profile.get("typography"))
    product_rendering = _dict(raw_profile.get("product_rendering"))
    graphic_elements = _dict(raw_profile.get("graphic_elements"))
    confidence = _dict(raw_profile.get("confidence"))

    return {
        "schema_version": SCHEMA_VERSION,
        "template_id": template_id,
        "source_image": str(source_path),
        "template_identity": {
            "name": template_name or _text(identity.get("name")),
            "template_type": _text(identity.get("template_type")),
            "style_tags": _list(identity.get("style_tags")),
            "category_tags": _list(identity.get("category_tags")),
        },
        "visual_style": {
            "style": _text(visual_style.get("style")),
            "mood": _text(visual_style.get("mood")),
            "visual_density": _text(visual_style.get("visual_density")),
        },
        "layout": {
            "canvas_ratio": _text(layout.get("canvas_ratio")),
            "layout_grid": _text(layout.get("layout_grid")),
            "product_position": _text(layout.get("product_position")),
            "product_scale": _text(layout.get("product_scale")),
            "text_regions": _list(layout.get("text_regions")),
            "negative_space": _text(layout.get("negative_space")),
            "summary": _text(layout.get("summary")),
        },
        "color_system": {
            "palette": _list(color_system.get("palette")),
            "background": _text(color_system.get("background")),
            "primary_color": _text(color_system.get("primary_color")),
            "accent_color": _text(color_system.get("accent_color")),
        },
        "typography": {
            "character": _text(typography.get("character")),
            "headline_hierarchy": _text(typography.get("headline_hierarchy")),
            "body_hierarchy": _text(typography.get("body_hierarchy")),
            "summary": _text(typography.get("summary")),
        },
        "product_rendering": {
            "lighting": _text(product_rendering.get("lighting")),
            "shadow": _text(product_rendering.get("shadow")),
            "reflection": _text(product_rendering.get("reflection")),
            "background_treatment": _text(product_rendering.get("background_treatment")),
            "summary": _text(product_rendering.get("summary")),
        },
        "graphic_elements": {
            "icons": _list(graphic_elements.get("icons")),
            "badges": _list(graphic_elements.get("badges")),
            "arrows": _list(graphic_elements.get("arrows")),
            "separators": _list(graphic_elements.get("separators")),
            "other": _list(graphic_elements.get("other")),
        },
        "content_structure": _list(raw_profile.get("content_structure")),
        "reusable_rules": _list(raw_profile.get("reusable_rules")),
        "avoid_rules": _list(raw_profile.get("avoid_rules")),
        "confidence": {
            "layout": _confidence(confidence.get("layout")),
            "color_system": _confidence(confidence.get("color_system")),
            "typography": _confidence(confidence.get("typography")),
            "product_rendering": _confidence(confidence.get("product_rendering")),
        },
    }


def load_design_memory():
    ensure_design_directories()
    if not MEMORY_PATH.exists():
        return {"schema_version": SCHEMA_VERSION, "templates": []}
    try:
        memory = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"schema_version": SCHEMA_VERSION, "templates": []}
    if not isinstance(memory.get("templates"), list):
        memory["templates"] = []
    memory["schema_version"] = SCHEMA_VERSION
    return memory


def update_design_memory(profile):
    memory = load_design_memory()
    identity = profile["template_identity"]
    entry = {
        "template_id": profile["template_id"],
        "template_name": identity["name"],
        "style_tags": identity["style_tags"],
        "category_tags": identity["category_tags"],
        "profile_path": str(
            TEMPLATE_ROOT / profile["template_id"] / "analysis" / "design_profile.json"
        ),
        "source_path": profile["source_image"],
        "updated_at": datetime.now().isoformat(),
    }
    entries = [
        item
        for item in memory["templates"]
        if item.get("template_id") != profile["template_id"]
    ]
    entries.append(entry)
    memory["templates"] = sorted(entries, key=lambda item: item["template_id"])
    MEMORY_PATH.write_text(
        json.dumps(memory, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return entry


def learn_template(image_bytes, filename, template_name=None, analyzer=None):
    ensure_design_directories()
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported template image type: {suffix or 'unknown'}")

    template_id = template_id_for_bytes(image_bytes)
    template_dir = TEMPLATE_ROOT / template_id
    originals = template_dir / "originals"
    analysis = template_dir / "analysis"
    preview = template_dir / "preview"
    for directory in (originals, analysis, preview):
        directory.mkdir(parents=True, exist_ok=True)

    source_path = originals / f"source{suffix}"
    source_path.write_bytes(image_bytes)
    shutil.copyfile(source_path, preview / f"preview{suffix}")

    error_path = analysis / "error.json"
    try:
        raw_profile = (analyzer or analyze_with_prompt)(
            source_path,
            DESIGN_ANALYSIS_PROMPT,
        )
        profile = normalize_design_profile(
            raw_profile,
            template_id,
            source_path,
            template_name,
        )
        profile_path = analysis / "design_profile.json"
        profile_path.write_text(
            json.dumps(profile, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        if error_path.exists():
            error_path.unlink()
        update_design_memory(profile)
        return profile
    except Exception as exc:
        error_path.write_text(
            json.dumps(
                {
                    "template_id": template_id,
                    "source_image": str(source_path),
                    "status": "failed",
                    "error": safe_stored_error(exc, provider="gemini"),
                    "updated_at": datetime.now().isoformat(),
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        raise


def load_template_records():
    ensure_design_directories()
    memory = load_design_memory()
    indexed = {item.get("template_id"): item for item in memory["templates"]}
    records = []
    for template_dir in sorted(TEMPLATE_ROOT.glob("template_*")):
        template_id = template_dir.name
        profile = {}
        error = {}
        profile_path = template_dir / "analysis" / "design_profile.json"
        error_path = template_dir / "analysis" / "error.json"
        if profile_path.exists():
            profile = json.loads(profile_path.read_text(encoding="utf-8"))
        if error_path.exists():
            error = json.loads(error_path.read_text(encoding="utf-8"))
        sources = sorted((template_dir / "originals").glob("*"))
        records.append(
            {
                "template_id": template_id,
                "source_path": str(sources[0]) if sources else None,
                "profile": profile,
                "memory": indexed.get(template_id, {}),
                "error": error,
            }
        )
    return records
