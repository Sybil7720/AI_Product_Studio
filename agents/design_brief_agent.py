import json
import re
from datetime import datetime
from pathlib import Path

from .paths import DESIGN_ROOT, PRODUCT_ROOT
from .product_context import get_product, set_product
from .utils import parse_front_matter


SCHEMA_VERSION = "2.0"
DESIGN_MODES = {"template_strict", "template_inspired", "reference_driven"}
REFERENCE_CATEGORIES = (
    "hero", "detail", "material", "installation", "lifestyle", "premium_style"
)
MODE_POLICIES = {
    "template_strict": {
        "template_weight": "highest",
        "reference_weight": "supporting",
        "layout_policy": "inherit_template_grid_hierarchy_spacing_and_product_placement",
        "reference_policy": "use_references_for_product_presentation_without_replacing_template_structure",
    },
    "template_inspired": {
        "template_weight": "balanced",
        "reference_weight": "balanced",
        "layout_policy": "retain_template_visual_language_but_adapt_layout_to_product_content",
        "reference_policy": "blend_multiple_references_with_template_rules",
    },
    "reference_driven": {
        "template_weight": "brand_constraint",
        "reference_weight": "highest",
        "layout_policy": "derive_composition_from_selected_references_while_retaining_template_brand_cues",
        "reference_policy": "synthesize_multiple_references_and_never_copy_one_reference_literally",
    },
}
PREFERENCES_PATH = DESIGN_ROOT / "memory" / "design_preferences.json"
PREFERENCE_SOURCES = (
    ("preferred", "user_tags"),
    ("avoid", "user_tags"),
    ("preferred", "design_modes"),
    ("preferred", "templates"),
    ("preferred", "image_types"),
)
PRODUCT_EVIDENCE_FIELDS = (
    "materials", "dimensions", "installation", "compatibility",
    "package_contents", "usage_contexts", "visible_details",
)
SPEC_ALIASES = {
    "materials": ("material", "materials"),
    "dimensions": ("size", "dimension", "dimensions"),
    "installation": ("installation", "installation_method", "mounting", "assembly"),
    "compatibility": ("vehicle", "vehicles", "compatibility", "fitment", "models"),
    "package_contents": ("package_contents", "package_includes", "included_items"),
    "usage_contexts": ("usage", "scene", "usage_context", "use_case", "use_cases"),
    "visible_details": ("visible_details", "visible_components", "accessories", "interfaces"),
}
PROFILE_ALIASES = {
    key: aliases for key, aliases in SPEC_ALIASES.items() if key != "materials"
}
FINISH_MARKERS = ("pattern", "texture", "finish", "look", "appearance")


def _load_json(path):
    if not path.exists():
        raise FileNotFoundError(f"Missing required design input: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid JSON object: {path}")
    return data


def _product_root(product):
    products_root = PRODUCT_ROOT
    root = (products_root / product).resolve()
    try:
        root.relative_to(products_root)
    except ValueError as exc:
        raise ValueError("Invalid product path") from exc
    return root


def _template_profile(template_id):
    template_root = DESIGN_ROOT / "templates"
    profile_path = (template_root / template_id / "analysis" / "design_profile.json").resolve()
    try:
        profile_path.relative_to(template_root)
    except ValueError as exc:
        raise ValueError("Invalid template path") from exc
    profile = _load_json(profile_path)
    if profile.get("template_id") != template_id:
        raise ValueError("Template ID does not match Design Profile")
    return profile_path, profile


def _text_list(values):
    result = []
    for value in values if isinstance(values, list) else []:
        if isinstance(value, str) and value.strip() and value.strip().lower() != "unknown":
            result.append(value.strip())
    return result


def _values(value):
    if isinstance(value, bool):
        return []
    if isinstance(value, str) and value.strip().lower() in {"unknown", "none", "n/a", "null"}:
        return []
    if isinstance(value, (str, int, float)) and str(value).strip():
        return [value]
    if isinstance(value, list):
        result = []
        for item in value:
            if isinstance(item, bool) or not isinstance(item, (str, int, float)):
                continue
            if not str(item).strip() or str(item).strip().lower() in {"unknown", "none", "n/a", "null"}:
                continue
            result.append(item)
        return result
    return []


def _safe_finish(value):
    parts = re.split(r"\s*/\s*|\s+with\s+", str(value), flags=re.IGNORECASE)
    selected = next(
        (part for part in parts if any(marker in part.lower() for marker in FINISH_MARKERS)),
        str(value),
    )
    selected = re.sub(r"\b(real|genuine|authentic)\b", "", selected, flags=re.IGNORECASE)
    selected = re.sub(r"\bdesign\b", "", selected, flags=re.IGNORECASE)
    return " ".join(selected.split()).strip(" -/")


def _evidence(value, source, level, confidence, **extra):
    return {
        "value": value,
        "source": str(source),
        "source_level": level,
        "confidence": confidence,
        **extra,
    }


def _append_unique(collection, item):
    key = json.dumps(item, ensure_ascii=False, sort_keys=True)
    if key not in {json.dumps(existing, ensure_ascii=False, sort_keys=True) for existing in collection}:
        collection.append(item)


def _product_evidence(root, profile, profile_path):
    evidence = {key: [] for key in PRODUCT_EVIDENCE_FIELDS}
    spec_path = root / "spec.md"
    spec = {}
    if spec_path.exists():
        parsed, _ = parse_front_matter(spec_path.read_text(encoding="utf-8"))
        spec = parsed if isinstance(parsed, dict) else {}
    for field, aliases in SPEC_ALIASES.items():
        for alias in aliases:
            for value in _values(spec.get(alias)):
                extra = {"kind": "base_material"} if field == "materials" else {}
                _append_unique(
                    evidence[field],
                    _evidence(value, f"{spec_path}#front_matter.{alias}", 1, "high", **extra),
                )

    for value in _text_list(profile.get("materials")):
        lower = value.lower()
        if " with " in lower and any(marker in lower for marker in FINISH_MARKERS):
            base, finish = re.split(r"\s+with\s+", value, maxsplit=1, flags=re.IGNORECASE)
            _append_unique(
                evidence["materials"],
                _evidence(base, f"{profile_path}#materials", 2, "medium", kind="base_material"),
            )
            _append_unique(
                evidence["materials"],
                _evidence(
                    finish, f"{profile_path}#materials", 2, "medium",
                    kind="finish", safe_value=_safe_finish(finish),
                ),
            )
        elif any(marker in lower for marker in FINISH_MARKERS):
            _append_unique(
                evidence["materials"],
                _evidence(
                    value, f"{profile_path}#materials", 2, "medium",
                    kind="finish", safe_value=_safe_finish(value),
                ),
            )
        else:
            _append_unique(
                evidence["materials"],
                _evidence(value, f"{profile_path}#materials", 2, "medium", kind="base_material"),
            )

    for feature in _text_list(profile.get("features")):
        if any(marker in feature.lower() for marker in FINISH_MARKERS):
            _append_unique(
                evidence["materials"],
                _evidence(
                    feature, f"{profile_path}#features", 2, "medium",
                    kind="finish", safe_value=_safe_finish(feature),
                ),
            )
        if _tokens_for_evidence(feature) & {
            "install", "installation", "mount", "mounted", "mounting",
            "adhesive", "clip", "clips", "screw", "screws", "assembly", "assemble",
        }:
            _append_unique(
                evidence["installation"],
                _evidence(feature, f"{profile_path}#features", 2, "medium"),
            )

    for field, aliases in PROFILE_ALIASES.items():
        for alias in aliases:
            for value in _values(profile.get(alias)):
                _append_unique(
                    evidence[field],
                    _evidence(value, f"{profile_path}#{alias}", 2, "medium"),
                )
    return evidence


def _tokens_for_evidence(value):
    return set(re.findall(r"[a-z0-9-]+", str(value).lower()))


def _preference_context(preferences=None):
    if preferences is None:
        if not PREFERENCES_PATH.exists():
            return None
        preferences = _load_json(PREFERENCES_PATH)
    if preferences.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported Design Preferences schema_version")
    status = preferences.get("trend_status", "early_signal")
    if status not in {"early_signal", "established"}:
        raise ValueError(f"Invalid Design Preferences trend_status: {status}")
    sample_size = preferences.get("sample_size", 0)
    minimum_samples = preferences.get("minimum_samples", 3)
    if not isinstance(sample_size, int) or sample_size < 0:
        raise ValueError("Design Preferences sample_size must be a non-negative integer")
    if not isinstance(minimum_samples, int) or minimum_samples < 1:
        raise ValueError("Design Preferences minimum_samples must be a positive integer")
    signals = []
    for group, key in PREFERENCE_SOURCES:
        values = preferences.get(group, {}).get(key, [])
        if not isinstance(values, list):
            raise ValueError(f"Design Preferences {group}.{key} must be a list")
        for item in values:
            if not isinstance(item, dict):
                raise ValueError(f"Invalid Design Preference signal in {group}.{key}")
            value = str(item.get("value", "")).strip()
            count = item.get("count", 0)
            support = item.get("support", 0)
            if not value or not isinstance(count, int) or count < 0:
                raise ValueError(f"Invalid Design Preference count in {group}.{key}")
            if not isinstance(support, int) or support < 0:
                raise ValueError(f"Invalid Design Preference support in {group}.{key}")
            signals.append(
                {
                    "value": value,
                    "source": f"{group}.{key}",
                    "count": count,
                    "support": support,
                }
            )
    if not signals:
        return None
    signals.sort(
        key=lambda item: (
            item["source"], -item["support"], -item["count"], item["value"].casefold()
        )
    )
    return {
        "status": status,
        "sample_size": sample_size,
        "minimum_samples": minimum_samples,
        "source": str(PREFERENCES_PATH),
        "eligible": status == "established" and sample_size >= minimum_samples,
        "signals": signals,
    }


def _selling_points(profile, strategy):
    points = []
    seen = set()
    for value in _text_list(profile.get("features")):
        key = value.lower()
        if key not in seen:
            seen.add(key)
            points.append(
                {
                    "text": value,
                    "source": "product_profile.features",
                    "confidence": "high",
                }
            )

    # Existing strategy generation is category-specific. Only accept a strategy
    # differentiation when it exactly restates an already verified feature.
    if strategy.get("product") == profile.get("product"):
        verified = {item["text"].lower() for item in points}
        for value in _text_list(strategy.get("differentiation")):
            if value.lower() in verified:
                continue
            if value.lower() in {item.lower() for item in _text_list(profile.get("features"))}:
                points.append(
                    {
                        "text": value,
                        "source": "intelligence.strategy.differentiation",
                        "confidence": "medium",
                    }
                )
    return points


def _reference_context(selected):
    category_ids = {}
    details = {}
    selected_ids = []
    for category in REFERENCE_CATEGORIES:
        ids = []
        for item in selected.get(category, []):
            reference_id = item.get("reference_id")
            if not reference_id:
                continue
            ids.append(reference_id)
            if reference_id not in selected_ids:
                selected_ids.append(reference_id)
            details[reference_id] = {
                "title": item.get("title", ""),
                "match_type": item.get("match_type", ""),
                "useful_for": item.get("useful_for", []),
                "visual_summary": item.get("visual_summary", "unknown"),
                "intelligence_score": item.get("intelligence_score"),
                "local_image": item.get("local_image", ""),
            }
        category_ids[category] = ids
    top_ids = []
    for item in selected.get("top_overall", []):
        reference_id = item.get("reference_id")
        if not reference_id:
            continue
        top_ids.append(reference_id)
        if reference_id not in selected_ids:
            selected_ids.append(reference_id)
        details.setdefault(
            reference_id,
            {
                "title": item.get("title", ""),
                "match_type": item.get("match_type", ""),
                "useful_for": item.get("useful_for", []),
                "visual_summary": item.get("visual_summary", "unknown"),
                "intelligence_score": item.get("intelligence_score"),
                "local_image": item.get("local_image", ""),
            },
        )
    return {
        "selected_reference_ids": selected_ids,
        **category_ids,
        "top_overall": top_ids,
        "visual_summaries": details,
    }


def build_design_brief(product, template_id, design_mode, preferences=None):
    if design_mode not in DESIGN_MODES:
        raise ValueError(f"Unsupported design mode: {design_mode}")
    root = _product_root(product)
    profile_path = root / "vision" / "product_profile.json"
    selected_path = root / "references" / "selected_references.json"
    profile = _load_json(profile_path)
    selected = _load_json(selected_path)
    if profile.get("product") != product or selected.get("product") != product:
        raise ValueError("Design inputs do not belong to the current product")
    template_path, template = _template_profile(template_id)
    strategy_path = root / "intelligence" / "strategy.json"
    strategy = _load_json(strategy_path) if strategy_path.exists() else {}
    identity = profile.get("product_identity", {})
    source_image = profile.get("source_image", "")
    source_path = Path(source_image)
    if not source_path.is_absolute():
        source_path = source_path.resolve()
    try:
        source_path.relative_to(root)
    except ValueError as exc:
        raise ValueError("Product source image is outside the current product directory") from exc
    if not source_path.is_file():
        raise FileNotFoundError(f"Missing source product image: {source_path}")
    selling_points = _selling_points(profile, strategy)
    references = _reference_context(selected)
    product_evidence = _product_evidence(root, profile, profile_path)
    mode_policy = MODE_POLICIES[design_mode]

    evidence = [
        {"field": "product_context", "source": str(profile_path)},
        {"field": "template", "source": str(template_path)},
        {"field": "references", "source": str(selected_path)},
    ]
    if strategy:
        evidence.append({"field": "strategy_checked", "source": str(strategy_path)})

    brief = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "created_at": datetime.now().isoformat(),
        "product_context": {
            "name_cn": identity.get("name_cn", ""),
            "name_en": identity.get("name_en", ""),
            "name_jp": identity.get("name_jp", ""),
            "category": profile.get("category", "unknown"),
            "materials": _text_list(profile.get("materials")),
            "features": _text_list(profile.get("features")),
        },
        "source_image": source_image,
        "product_evidence": product_evidence,
        "design_mode": design_mode,
        "mode_policy": mode_policy,
        "template": {
            "template_id": template_id,
            "template_name": template.get("template_identity", {}).get("name", "unknown"),
            "profile_path": str(template_path),
            "layout": template.get("layout", {}),
            "color_system": template.get("color_system", {}),
            "typography": template.get("typography", {}),
            "product_rendering": template.get("product_rendering", {}),
            "reusable_rules": template.get("reusable_rules", []),
            "avoid_rules": template.get("avoid_rules", []),
        },
        "references": references,
        "selling_points": selling_points,
        "product_fidelity": {
            "preserve_shape": True,
            "preserve_proportions": True,
            "preserve_logo": True,
            "preserve_material": True,
            "preserve_color": True,
            "preserve_visible_features": True,
            "forbidden_changes": [
                "do not redesign the product body",
                "do not add or remove visible components",
                "do not alter logos or markings when visible",
                "do not invent materials, colors, controls, accessories, or functions",
            ],
        },
        "evidence": evidence,
        "constraints": [
            "Use only product claims supported by product_profile.json.",
            "Do not copy a single reference image literally.",
            "Do not infer hidden product features or performance claims.",
        ],
    }
    preference_context = _preference_context(preferences)
    if preference_context:
        brief["preference_context"] = preference_context
        brief["evidence"].append(
            {"field": "preference_context", "source": preference_context["source"]}
        )
    return brief


def save_design_brief(product, brief):
    design_dir = _product_root(product) / "design"
    design_dir.mkdir(parents=True, exist_ok=True)
    output = design_dir / "design_brief.json"
    temporary = design_dir / ".design_brief.json.tmp"
    temporary.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(output)
    return output


def create_design_brief(product, template_id, design_mode):
    brief = build_design_brief(product, template_id, design_mode)
    save_design_brief(product, brief)
    return brief


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("product", nargs="?", default=get_product())
    parser.add_argument("--template-id", required=True)
    parser.add_argument("--mode", choices=sorted(DESIGN_MODES), default="template_inspired")
    args = parser.parse_args()
    set_product(args.product)
    create_design_brief(args.product, args.template_id, args.mode)
    print(_product_root(args.product) / "design" / "design_brief.json")


if __name__ == "__main__":
    main()
