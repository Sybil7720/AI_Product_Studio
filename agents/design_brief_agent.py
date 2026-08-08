import json
from datetime import datetime
from pathlib import Path

from .product_context import get_product, set_product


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


def _load_json(path):
    if not path.exists():
        raise FileNotFoundError(f"Missing required design input: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid JSON object: {path}")
    return data


def _product_root(product):
    products_root = Path("products").resolve()
    root = (products_root / product).resolve()
    try:
        root.relative_to(products_root)
    except ValueError as exc:
        raise ValueError("Invalid product path") from exc
    return root


def _template_profile(template_id):
    template_root = Path("designs/templates").resolve()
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


def build_design_brief(product, template_id, design_mode):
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
    mode_policy = MODE_POLICIES[design_mode]

    evidence = [
        {"field": "product_context", "source": str(profile_path)},
        {"field": "template", "source": str(template_path)},
        {"field": "references", "source": str(selected_path)},
    ]
    if strategy:
        evidence.append({"field": "strategy_checked", "source": str(strategy_path)})

    return {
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
