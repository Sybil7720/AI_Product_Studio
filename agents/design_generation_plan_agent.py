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
INSTALLATION_TERMS = {
    "install", "installation", "mount", "mounted", "assemble", "assembly",
    "adhesive", "attach", "plug-in", "wall-mounted",
}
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


def _applicable_types(brief):
    context = brief.get("product_context", {})
    features = context.get("features", [])
    materials = context.get("materials", [])
    references = brief.get("references", {})
    image_types = ["hero"]
    if features:
        image_types.append("feature")
        image_types.append("detail")
    elif references.get("detail"):
        image_types.append("detail")
    if materials:
        image_types.append("material")
    if _tokens(features) & INSTALLATION_TERMS or references.get("installation"):
        image_types.append("installation")
    if references.get("lifestyle"):
        image_types.append("lifestyle")
    return image_types


def _reference_ids(brief, image_type):
    references = brief.get("references", {})
    details = references.get("visual_summaries", {})
    fallback = False
    if image_type == "feature":
        direct = [
            reference_id
            for reference_id, item in details.items()
            if "feature" in item.get("useful_for", [])
        ]
    else:
        direct = references.get(image_type, [])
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


def _task_selling_points(brief, image_type):
    points = brief.get("selling_points", [])
    if image_type == "hero":
        return points[:1]
    if image_type in {"feature", "detail"}:
        return points[:3]
    if image_type == "material":
        return [
            {
                "text": material,
                "source": "product_profile.materials",
                "confidence": "high",
            }
            for material in brief.get("product_context", {}).get("materials", [])[:3]
        ]
    return points[:2]


def _purpose(image_type):
    return {
        "hero": "Present the real product clearly as the primary ecommerce image.",
        "feature": "Visualize verified product features without unsupported claims.",
        "detail": "Show visible product construction and feature details.",
        "material": "Show only materials explicitly recorded in the Product Profile.",
        "installation": "Explain the verified installation or mounting process.",
        "lifestyle": "Place the unchanged product in a relevant usage context.",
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
    for priority, image_type in enumerate(_applicable_types(brief), start=1):
        task_id = f"{brief['product']}_{image_type}_{priority:02d}"
        reference_ids, fallback = _reference_ids(brief, image_type)
        directions = _mode_directions(brief, image_type, reference_ids)
        adjustments, ignored = _preference_decisions(brief, task_id, image_type)
        directions = _apply_adjustments(directions, adjustments)
        for index, adjustment in enumerate(adjustments, start=1):
            adjustment["adjustment_id"] = f"{task_id}_preference_{index:02d}"
        all_adjustments.extend(adjustments)
        all_ignored.extend(ignored)
        selling_points = _task_selling_points(brief, image_type)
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
