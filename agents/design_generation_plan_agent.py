import json
import re
from datetime import datetime
from pathlib import Path

from .design_brief_agent import (
    MODE_POLICIES,
    _product_root,
    build_design_brief,
    save_design_brief,
)
from .product_context import get_product, set_product


SCHEMA_VERSION = "2.0"
MAX_REFERENCES_PER_TASK = 3
MAX_IMAGE_TASKS = 7
IMAGE_TYPE_ORDER = (
    "hero", "feature", "detail", "material", "dimension", "package_contents",
    "installation", "lifestyle", "compatibility", "comparison",
)
ECOMMERCE_PRIORITY = {
    image_type: priority for priority, image_type in enumerate(IMAGE_TYPE_ORDER)
}
INSTALLATION_TERMS = {
    "install", "installation", "mount", "mounted", "assemble", "assembly",
    "adhesive", "attach", "plug-in", "wall-mounted",
}
INSTALLATION_TERMS.update({"mounting", "adhesive", "clip", "clips", "screw", "screws"})
STRUCTURAL_TERMS = {
    "nozzle", "nozzles", "button", "buttons", "port", "ports", "connector",
    "cable", "filter", "filters", "brush", "attachment", "attachments", "handle",
    "interface", "interfaces", "opening", "openings", "seam", "texture", "surface",
}
LOW_INFORMATION_MATERIALS = {
    "plastic", "synthetic material", "synthetic", "mixed material", "unknown",
    "generic material",
}
CATEGORY_USAGE = (
    ({"vacuum", "cleaner", "cleaners"}, "generic cleaning environment supported by product category"),
    ({"automotive", "vehicle", "car"}, "generic vehicle environment supported by product category"),
    ({"kitchen", "cookware"}, "generic kitchen environment supported by product category"),
    ({"furniture", "home"}, "generic home environment supported by product category"),
    ({"pet", "pets"}, "generic pet-care environment supported by product category"),
)
EXECUTABLE_PREFERENCE_SIGNALS = {
    "Clean composition",
    "Product focus",
    "Too busy",
    "Too empty",
    "Product too small",
    "Product too large",
    "Template inheritance too weak",
    "Reference influence too strong",
}
INSUFFICIENT_DIRECTION_SIGNALS = {"Layout", "Color", "Typography", "Style mismatch", "Other"}


def _tokens(values):
    text = " ".join(str(value).lower() for value in values)
    return set(re.findall(r"[a-z0-9-]+", text))


def _reference_evidence(brief, image_type):
    references = brief.get("references", {})
    details = references.get("visual_summaries", {})
    ids = list(references.get(image_type, []))
    if image_type in {"feature", "comparison"}:
        ids.extend(
            reference_id for reference_id, item in details.items()
            if image_type in item.get("useful_for", [])
        )
    result = []
    for reference_id in dict.fromkeys(ids):
        result.append({
            "value": reference_id,
            "source": f"selected_references.useful_for.{image_type}",
            "source_level": 4,
            "confidence": "low",
            "role": "visual_expression_only",
        })
    return result


def _specific_materials(brief):
    materials = brief.get("product_evidence", {}).get("materials", [])
    bases = [item for item in materials if item.get("kind") == "base_material"]
    level_one = [item for item in bases if item.get("source_level") == 1]
    if level_one:
        bases = level_one
    bases = [
        item for item in bases
        if str(item.get("value", "")).strip().lower() not in LOW_INFORMATION_MATERIALS
    ]
    finishes = [
        item for item in materials
        if item.get("kind") == "finish"
        and str(item.get("safe_value", "")).strip()
        and not str(item.get("safe_value", "")).strip().lower().startswith(("unknown", "generic"))
    ]
    return bases + finishes


def _numeric_dimensions(brief):
    return [
        item for item in brief.get("product_evidence", {}).get("dimensions", [])
        if re.search(r"\d", str(item.get("value", "")))
        and (
            re.search(r"(?:mm|cm|m|in|inch|inches|ft)\b", str(item.get("value", "")), re.I)
            or len(re.findall(r"\d+(?:\.\d+)?", str(item.get("value", "")))) >= 2
        )
    ]


def _category_usage(brief):
    category = brief.get("product_context", {}).get("category", "")
    tokens = _tokens([category])
    for required, reason in CATEGORY_USAGE:
        if tokens & required:
            return {
                "value": reason,
                "source": "product_profile.category",
                "source_level": 2,
                "confidence": "medium",
            }
    return None


def _entry(image_type, applicable, evidence, reason):
    if not applicable:
        confidence = "high" if reason.startswith("no ") else "low"
    else:
        level = min((item.get("source_level", 4) for item in evidence), default=4)
        confidence = "high" if level <= 1 or image_type == "hero" else "medium" if level <= 3 else "low"
    return {
        "image_type": image_type,
        "applicable": applicable,
        "confidence": confidence,
        "evidence": evidence,
        "reason": reason,
        "selected_for_plan": False,
        "selection_reason": "not applicable" if not applicable else "pending deterministic selection",
    }


def _applicability_matrix(brief):
    context = brief.get("product_context", {})
    product_evidence = brief.get("product_evidence", {})
    selling_points = brief.get("selling_points", [])
    source = Path(brief.get("source_image", ""))
    if not source.is_absolute():
        source = source.resolve()
    source_evidence = [{
        "value": str(source), "source": "design_brief.source_image",
        "source_level": 3, "confidence": "high",
    }] if source.is_file() else []
    feature_evidence = [
        {
            "value": point.get("text", ""), "source": point.get("source", ""),
            "source_level": 2, "confidence": point.get("confidence", "medium"),
        }
        for point in selling_points if point.get("text")
    ]
    structural = list(product_evidence.get("visible_details", []))
    structural.extend(
        item for item in feature_evidence if _tokens([item.get("value", "")]) & STRUCTURAL_TERMS
    )
    detail_references = _reference_evidence(brief, "detail")
    materials = _specific_materials(brief)
    usage = list(product_evidence.get("usage_contexts", []))
    category_usage = _category_usage(brief)
    if category_usage:
        usage.append(category_usage)
    lifestyle_references = _reference_evidence(brief, "lifestyle")
    installation = list(product_evidence.get("installation", []))
    dimensions = _numeric_dimensions(brief)
    compatibility = list(product_evidence.get("compatibility", []))
    package_contents = list(product_evidence.get("package_contents", []))
    comparison = [
        item for item in feature_evidence
        if re.search(
            r"\b(before\s*(?:/|and|&|-)?\s*after|compared\s+(?:with|to)|versus|vs\.?)",
            str(item["value"]), re.I,
        )
    ]
    matrix = [
        _entry("hero", bool(source_evidence), source_evidence,
               "source product image exists" if source_evidence else "no source product image"),
        _entry("feature", bool(feature_evidence), feature_evidence,
               "evidence-backed selling points are available" if feature_evidence else "no evidence-backed feature or selling point"),
        _entry("detail", bool(structural or detail_references), structural + detail_references,
               "visible/structural evidence or detail visual reference is available"
               if structural or detail_references else "no visible structural detail, close-up feature, or detail reference"),
        _entry("material", bool(materials), materials,
               "specific material evidence is available" if materials else "no specific material evidence beyond low-information material labels"),
        _entry("dimension", bool(dimensions), dimensions,
               "explicit numeric dimensions are available" if dimensions else "no explicit numeric dimension evidence"),
        _entry("package_contents", bool(package_contents), package_contents,
               "structured package contents are available" if package_contents else "no structured package contents evidence"),
        _entry("installation", bool(installation), installation,
               "verified installation requirement or method is available" if installation else "no verified installation requirement or method"),
        _entry("lifestyle", bool(usage), usage + lifestyle_references,
               "product facts support a conservative usage environment"
               if usage else "no explicit or category-supported usage context"),
        _entry("compatibility", bool(compatibility), compatibility,
               "explicit compatibility or fitment evidence is available" if compatibility else "no explicit compatibility or fitment evidence"),
        _entry("comparison", bool(comparison), comparison + _reference_evidence(brief, "comparison"),
               "verified before/after or documented comparison evidence is available"
               if comparison else "no verified comparison evidence"),
    ]
    applicable = [item for item in matrix if item["applicable"]]
    ranked = sorted(
        applicable,
        key=lambda item: (
            0 if item["image_type"] == "hero" else 1,
            min((e.get("source_level", 4) for e in item["evidence"]), default=4),
            ECOMMERCE_PRIORITY[item["image_type"]],
        ),
    )
    selected_types = {item["image_type"] for item in ranked[:MAX_IMAGE_TASKS]}
    for item in applicable:
        item["selected_for_plan"] = item["image_type"] in selected_types
        item["selection_reason"] = (
            "selected by evidence strength and ecommerce usefulness"
            if item["selected_for_plan"]
            else f"not selected because the deterministic {MAX_IMAGE_TASKS}-task limit was reached"
        )
    by_type = {item["image_type"]: item for item in matrix}
    return [by_type[image_type] for image_type in IMAGE_TYPE_ORDER]


def _reference_ids(brief, image_type):
    references = brief.get("references", {})
    details = references.get("visual_summaries", {})
    fallback = False
    if image_type in {"feature", "comparison"}:
        direct = [
            reference_id
            for reference_id, item in details.items()
            if image_type in item.get("useful_for", [])
        ]
    else:
        direct = references.get(image_type, [])
    if image_type in {"dimension", "compatibility", "package_contents"}:
        return [], False
    if not direct:
        direct = references.get("top_overall", [])
        fallback = True
    return direct[:MAX_REFERENCES_PER_TASK], fallback


def _mode_directions(brief, image_type, reference_ids):
    mode = brief["design_mode"]
    template = brief["template"]
    layout = template.get("layout", {})
    colors = template.get("color_system", {})
    typography = template.get("typography", {})
    rendering = template.get("product_rendering", {})
    summaries = brief["references"].get("visual_summaries", {})
    reference_summary = "; ".join(
        summaries.get(reference_id, {}).get("visual_summary", "unknown")
        for reference_id in reference_ids
    ) or "no category-specific reference summary"

    if mode == "template_strict":
        return {
            "composition": layout.get("summary") or layout.get("layout_grid", "unknown"),
            "product_placement": layout.get("product_position", "unknown"),
            "background": colors.get("background", "unknown"),
            "lighting": rendering.get("lighting", "unknown"),
            "color_direction": {
                "primary": colors.get("primary_color", "unknown"),
                "accent": colors.get("accent_color", "unknown"),
                "palette": colors.get("palette", []),
            },
            "typography_direction": typography.get("summary", "unknown"),
            "text_hierarchy": typography.get("headline_hierarchy", "unknown"),
            "template_rules": template.get("reusable_rules", [])[:5],
            "reference_role": f"presentation support only: {reference_summary}",
        }
    if mode == "template_inspired":
        return {
            "composition": f"Adapt the template visual rhythm for a {image_type} image; {reference_summary}",
            "product_placement": "adapt template placement to keep the current product clearly dominant",
            "background": f"use template background language with content-aware adaptation: {colors.get('background', 'unknown')}",
            "lighting": f"blend template rendering with reference presentation: {rendering.get('lighting', 'unknown')}",
            "color_direction": {
                "primary": colors.get("primary_color", "unknown"),
                "accent": colors.get("accent_color", "unknown"),
                "palette": colors.get("palette", [])[:4],
            },
            "typography_direction": f"retain template character but allow rearrangement: {typography.get('character', 'unknown')}",
            "text_hierarchy": "adapt headline and supporting text to the verified selling points",
            "template_rules": template.get("reusable_rules", [])[:3],
            "reference_role": f"balanced composition input: {reference_summary}",
        }
    return {
        "composition": f"Synthesize multiple selected references for the {image_type} composition: {reference_summary}",
        "product_placement": "follow recurring reference presentation patterns without copying a single source",
        "background": "derive scene structure from references; use template colors only as brand constraints",
        "lighting": "follow the clearest multi-reference product-lighting pattern while preserving real appearance",
        "color_direction": {
            "brand_primary": colors.get("primary_color", "unknown"),
            "brand_accent": colors.get("accent_color", "unknown"),
        },
        "typography_direction": f"use template typography only as a brand cue: {typography.get('character', 'unknown')}",
        "text_hierarchy": "reference-led information placement with concise verified copy",
        "template_rules": template.get("reusable_rules", [])[:2],
        "reference_role": f"primary multi-source composition evidence: {reference_summary}",
    }


def _task_selling_points(brief, image_type, applicability=None):
    points = brief.get("selling_points", [])
    if image_type == "hero":
        return points[:1]
    if image_type in {"feature", "detail"}:
        return points[:3]
    if image_type == "material":
        return [
            {
                "text": item.get("safe_value") or str(item.get("value", "")),
                "source": item.get("source", "product_evidence.materials"),
                "confidence": item.get("confidence", "medium"),
            }
            for item in (applicability or {}).get("evidence", [])[:3]
        ]
    if image_type in {"dimension", "compatibility", "package_contents", "installation"}:
        return [
            {
                "text": str(item.get("value", "")),
                "source": item.get("source", f"product_evidence.{image_type}"),
                "confidence": item.get("confidence", "medium"),
            }
            for item in (applicability or {}).get("evidence", [])[:3]
            if item.get("source_level", 4) < 4
        ]
    return points[:2]


def _purpose(image_type):
    return {
        "hero": "Present the real product clearly as the primary ecommerce image.",
        "feature": "Visualize verified product features without unsupported claims.",
        "detail": "Show visible product construction and feature details.",
        "material": "Show only materials explicitly recorded in verified product evidence.",
        "installation": "Explain the verified installation or mounting process.",
        "lifestyle": "Place the unchanged product in a relevant usage context.",
        "comparison": "Show only a verified before/after state or documented comparison.",
        "dimension": "Present explicit product dimensions without visual estimation.",
        "compatibility": "Present only explicitly documented compatibility or fitment.",
        "package_contents": "Show only the explicitly documented current-product package contents.",
    }[image_type]


def _decision(signal, task_id, image_type, mode):
    base = {
        "signal": signal["value"],
        "source": signal["source"],
        "count": signal["count"],
        "support": signal["support"],
        "task_id": task_id,
    }
    value = signal["value"]
    if value in INSUFFICIENT_DIRECTION_SIGNALS:
        return None, {**base, "reason": "insufficient directional information"}
    if value not in EXECUTABLE_PREFERENCE_SIGNALS:
        return None, {**base, "reason": "no safe planning mapping exists for this signal"}
    if value == "Too empty" and mode == "template_strict":
        return None, {
            **base,
            "target": "composition",
            "reason": "template_strict layout and negative-space rules have higher priority",
        }
    if value == "Template inheritance too weak" and mode == "template_strict":
        return None, {
            **base,
            "target": "typography_direction",
            "reason": "template_strict already enforces the selected template at higher priority",
        }
    if value == "Reference influence too strong" and mode == "template_strict":
        return None, {
            **base,
            "target": "composition",
            "reason": "template_strict already limits references to a supporting role",
        }

    mappings = {
        "Clean composition": (
            "composition", "reduce secondary decorative elements and visual noise",
            "compatible with the task purpose without changing product or content evidence",
        ),
        "Product focus": (
            "product_placement",
            "slightly improve product visibility without changing the task purpose"
            if image_type == "lifestyle"
            else "increase product prominence within the existing composition",
            "preserves the lifestyle scene objective" if image_type == "lifestyle"
            else "compatible with the current task purpose",
        ),
        "Too busy": (
            "background", "reduce background and supporting-element density",
            "reduces visual noise without changing product facts",
        ),
        "Too empty": (
            "background", "add a small number of supporting visual elements",
            "current mode permits a soft density adjustment",
        ),
        "Product too small": (
            "product_placement", "moderately increase product visual prominence",
            "changes framing only and preserves real product proportions",
        ),
        "Product too large": (
            "composition", "increase breathing room around the product",
            "changes surrounding space only and preserves real product proportions",
        ),
        "Template inheritance too weak": (
            "typography_direction", "strengthen template spacing, accent, and typography character",
            "applies template visual cues without changing the selected mode or template",
        ),
        "Reference influence too strong": (
            "composition",
            "reduce single-reference copying, emphasize multi-reference synthesis, and remove unnecessary decoration",
            "preserves reference_driven priority" if mode == "reference_driven"
            else "reduces direct reference dominance without changing selected references",
        ),
    }
    target, effect, reason = mappings[value]
    return {**base, "target": target, "effect": effect, "reason": reason}, None


def _preference_decisions(brief, task_id, image_type):
    context = brief.get("preference_context")
    if not context:
        return [], []
    applied = []
    ignored = []
    for signal in context.get("signals", []):
        base = {
            "signal": signal.get("value", ""),
            "source": signal.get("source", ""),
            "count": signal.get("count", 0),
            "support": signal.get("support", 0),
            "task_id": task_id,
        }
        if signal.get("source") in {
            "preferred.design_modes", "preferred.templates", "preferred.image_types"
        }:
            ignored.append({**base, "reason": "explicit user selection has higher priority"})
            continue
        if not context.get("eligible"):
            ignored.append({**base, "reason": "trend_status is early_signal; preferences are observed but not applied"})
            continue
        if signal.get("support", 0) < 2:
            ignored.append({**base, "reason": "support is below the minimum application threshold of 2"})
            continue
        adjustment, rejection = _decision(signal, task_id, image_type, brief["design_mode"])
        if adjustment:
            applied.append(adjustment)
        else:
            ignored.append(rejection)
    return applied, ignored


def _apply_adjustments(directions, adjustments):
    updated = dict(directions)
    for adjustment in adjustments:
        target = adjustment["target"]
        if target not in updated:
            continue
        updated[target] = f"{updated[target]}; preference hint: {adjustment['effect']}"
    return updated


def build_generation_plan(brief):
    fidelity = brief.get("product_fidelity", {})
    template = brief.get("template", {})
    ratio = template.get("layout", {}).get("canvas_ratio", "unknown")
    tasks = []
    all_adjustments = []
    all_ignored = []
    matrix = _applicability_matrix(brief)
    selected_matrix = [
        item for item in matrix if item["applicable"] and item["selected_for_plan"]
    ]
    for priority, applicability in enumerate(selected_matrix, start=1):
        image_type = applicability["image_type"]
        task_id = f"{brief['product']}_{image_type}_{priority:02d}"
        reference_ids, fallback = _reference_ids(brief, image_type)
        directions = _mode_directions(brief, image_type, reference_ids)
        adjustments, ignored = _preference_decisions(brief, task_id, image_type)
        directions = _apply_adjustments(directions, adjustments)
        for index, adjustment in enumerate(adjustments, start=1):
            adjustment["adjustment_id"] = f"{task_id}_preference_{index:02d}"
        all_adjustments.extend(adjustments)
        all_ignored.extend(ignored)
        selling_points = _task_selling_points(brief, image_type, applicability)
        reference_only_detail = (
            image_type == "detail"
            and applicability["evidence"]
            and all(item.get("source_level", 4) == 4 for item in applicability["evidence"])
        )
        operation = "edit"
        fidelity_text = (
            "Preserve the exact product shape, proportions, visible logo or markings, "
            "materials, colors, and visible features from the source product image."
        )
        prompt = (
            f"Create an ecommerce {image_type} image for "
            f"{brief['product_context'].get('name_en') or brief['product']}. "
            f"Purpose: {_purpose(image_type)} Composition: {directions['composition']} "
            f"Product placement: {directions['product_placement']}. "
            f"Background: {directions['background']}. Lighting: {directions['lighting']}. "
            f"Use only these verified points: {[item['text'] for item in selling_points]}. "
            f"{fidelity_text}"
        )
        evidence = [
            {"field": "source_product_image", "source": "design_brief.source_image"},
            {"field": "selling_points", "source": [item["source"] for item in selling_points]},
            {
                "field": "image_type_applicability",
                "source": [item.get("source", "") for item in applicability["evidence"]],
                "confidence": applicability["confidence"],
            },
            {
                "field": "reference_ids_used",
                "source": "selected_references.top_overall fallback"
                if fallback
                else f"selected_references.{image_type}",
                "fallback": fallback,
            },
        ]
        tasks.append(
            {
                "task_id": task_id,
                "image_type": image_type,
                "operation": operation,
                "operation_reason": "Product fidelity requires editing from the current real product image.",
                "purpose": _purpose(image_type),
                "priority": priority,
                "canvas_ratio": ratio if ratio != "unknown" else "1:1",
                "source_product_image": brief.get("source_image", ""),
                "composition": directions["composition"],
                "product_placement": directions["product_placement"],
                "background": directions["background"],
                "lighting": directions["lighting"],
                "color_direction": directions["color_direction"],
                "typography_direction": directions["typography_direction"],
                "text_hierarchy": directions["text_hierarchy"],
                "selling_points": selling_points,
                "template_rules_used": directions["template_rules"],
                "reference_ids_used": reference_ids,
                "reference_fallback_used": fallback,
                "generation_prompt": prompt,
                "edit_instructions": [
                    "Use the current product image as the edit source.",
                    fidelity_text,
                    "Change only background, layout, lighting treatment, supporting graphics, and verified text.",
                    *(
                        [
                            "Show only visible details from the current product source image.",
                            "Do not name or invent unseen structures.",
                        ]
                        if reference_only_detail else []
                    ),
                    directions["reference_role"],
                    *[f"Preference hint: {item['effect']}" for item in adjustments],
                ],
                "negative_constraints": [
                    *brief.get("product_fidelity", {}).get("forbidden_changes", []),
                    *template.get("avoid_rules", []),
                    "no unsupported claims or invented product functions",
                    "no literal copying of a single reference image",
                ],
                "product_fidelity": fidelity,
                "evidence": evidence,
                **(
                    {"preference_adjustment_ids": [item["adjustment_id"] for item in adjustments]}
                    if adjustments else {}
                ),
            }
        )
    plan = {
        "schema_version": SCHEMA_VERSION,
        "product": brief["product"],
        "created_at": datetime.now().isoformat(),
        "design_mode": brief["design_mode"],
        "mode_policy": MODE_POLICIES[brief["design_mode"]],
        "planning_only": True,
        "operation_policy": {
            "default": "edit",
            "edit": "required whenever the real product must remain visually identical",
            "generate": "allowed only for auxiliary backgrounds or scenes that do not depict a redesigned product",
        },
        "image_set_strategy": {
            "max_tasks": MAX_IMAGE_TASKS,
            "applicable": [item for item in matrix if item["applicable"]],
            "excluded": [item for item in matrix if not item["applicable"]],
            "not_selected_due_to_limit": [
                item for item in matrix
                if item["applicable"] and not item["selected_for_plan"]
            ],
        },
        "tasks": tasks,
    }
    preference_context = brief.get("preference_context")
    if preference_context:
        plan["preference_context"] = {
            "status": preference_context.get("status", "early_signal"),
            "sample_size": preference_context.get("sample_size", 0),
            "minimum_samples": preference_context.get("minimum_samples", 3),
            "applied": bool(all_adjustments),
            "signals": preference_context.get("signals", []),
            "ignored_signals": all_ignored,
            "adjustments": all_adjustments,
        }
    return plan


def save_generation_plan(product, plan):
    design_dir = _product_root(product) / "design"
    design_dir.mkdir(parents=True, exist_ok=True)
    output = design_dir / "generation_plan.json"
    temporary = design_dir / ".generation_plan.json.tmp"
    temporary.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(output)
    return output


def build_design_foundation(product, template_id, design_mode):
    brief = build_design_brief(product, template_id, design_mode)
    plan = build_generation_plan(brief)
    design_dir = _product_root(product) / "design"
    brief_path = design_dir / "design_brief.json"
    plan_path = design_dir / "generation_plan.json"
    old_brief = brief_path.read_bytes() if brief_path.exists() else None
    old_plan = plan_path.read_bytes() if plan_path.exists() else None
    try:
        save_design_brief(product, brief)
        save_generation_plan(product, plan)
    except Exception:
        if old_brief is not None:
            brief_path.write_bytes(old_brief)
        else:
            brief_path.unlink(missing_ok=True)
        if old_plan is not None:
            plan_path.write_bytes(old_plan)
        else:
            plan_path.unlink(missing_ok=True)
        raise
    return brief, plan


def main():
    product = get_product()
    path = _product_root(product) / "design" / "design_brief.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing Design Brief: {path}")
    brief = json.loads(path.read_text(encoding="utf-8"))
    save_generation_plan(product, build_generation_plan(brief))
    print(_product_root(product) / "design" / "generation_plan.json")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
