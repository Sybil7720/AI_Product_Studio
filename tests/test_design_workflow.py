import json
from pathlib import Path

from PIL import Image

from agents.design_delivery_agent import (
    detect_plan_drift, get_delivery_state, select_final_image,
)
from agents.design_brief_agent import build_design_brief
from agents.design_generation_plan_agent import build_generation_plan
from agents.design_shortlist_agent import build_shortlist


def _write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def _candidate(root, product, index, *, fidelity="pass", content="pass", rating=""):
    generated = root / "design" / "generated"
    generated.mkdir(parents=True, exist_ok=True)
    image = generated / f"hero_v{index:03d}.png"
    Image.new("RGB", (32, 32), (index * 20, 40, 80)).save(image)
    relative = image.relative_to(root.parent.parent).as_posix()
    metadata = {
        "test_fixture": True, "product": product, "task_id": "hero_01",
        "image_type": "hero", "version": f"v{index:03d}",
        "generation_batch_id": "batch_fixture", "candidate_index": index,
        "generation_status": "success", "status": "success", "output_image": relative,
        "provider": "mock", "model": "fixture", "user_rating": rating,
        "fidelity_status": fidelity, "content_status": content,
    }
    _write_json(image.with_suffix(".json"), metadata)
    fidelity_doc = {"test_fixture": True, "fidelity_status": fidelity, "fidelity_pass": fidelity != "failed", "score": 90 if fidelity == "pass" else 70, "added_components": [], "missing_components": [], "duplicated_components": [], "altered_components": [], "shape_preserved": True, "proportions_preserved": True, "visible_components_preserved": True}
    content_doc = {"test_fixture": True, "content_status": content, "score": 90 if content == "pass" else 70, "unsupported_claims": [], "foreign_product_terms": [], "brand_or_model_leakage": [], "reference_text_leakage": []}
    if fidelity == "failed":
        fidelity_doc["added_components"] = ["fixture extra component"]
    if content == "failed":
        content_doc["unsupported_claims"] = ["fixture unsupported claim"]
    _write_json(generated / f"hero_v{index:03d}_fidelity.json", fidelity_doc)
    _write_json(generated / f"hero_v{index:03d}_content.json", content_doc)
    return relative


def test_brief_and_adaptive_plan_are_evidence_based(product_factory, template_factory):
    product, root = product_factory("brief")
    template_id, template_root = template_factory()
    source = root / "originals" / "product.png"
    source.parent.mkdir(parents=True)
    Image.new("RGB", (24, 24), "white").save(source)
    _write_json(root / "vision" / "product_profile.json", {
        "product": product, "source_image": source.relative_to(root.parent.parent).as_posix(),
        "product_identity": {"name_en": "Fixture Vacuum"}, "category": "handheld vacuum",
        "materials": ["plastic"], "features": ["cordless", "USB charging"],
    })
    _write_json(root / "references" / "selected_references.json", {"product": product, "hero": [], "detail": [], "material": [], "installation": [], "lifestyle": [], "premium_style": [], "top_overall": []})
    _write_json(template_root / "analysis" / "design_profile.json", {"schema_version": "2.0", "template_id": template_id, "template_identity": {"name": "Fixture Template"}, "layout": {"canvas_ratio": "1:1"}, "color_system": {}, "typography": {}, "product_rendering": {}, "reusable_rules": ["clean spacing"], "avoid_rules": []})
    brief = build_design_brief(product, template_id, "template_inspired", preferences={"schema_version": "2.0", "trend_status": "early_signal", "sample_size": 0, "minimum_samples": 3, "preferred": {"user_tags": [], "design_modes": [], "templates": [], "image_types": []}, "avoid": {"user_tags": []}})
    plan = build_generation_plan(brief)
    runtime_brief = build_design_brief(product, template_id, "template_inspired")
    runtime_plan = build_generation_plan(runtime_brief)
    types = [task["image_type"] for task in plan["tasks"]]
    assert types[:2] == ["hero", "feature"]
    assert "installation" not in types and "comparison" not in types
    assert all(task["operation"] == "edit" for task in plan["tasks"])
    assert all(task["product_fidelity"] == brief["product_fidelity"] for task in plan["tasks"])
    assert all(all(point["source"] == "product_profile.features" for point in task["selling_points"]) for task in plan["tasks"])
    for field in ("tasks", "image_set_strategy", "design_mode", "mode_policy"):
        assert runtime_plan[field] == plan[field]
    assert "preference_context" not in runtime_plan


def test_shortlist_guard_states_selection_and_stale(product_factory):
    product, root = product_factory("design")
    plan = {"schema_version": "2.0", "product": product, "design_mode": "template_inspired", "tasks": [{"task_id": "hero_01", "image_type": "hero", "purpose": "hero", "product_fidelity": {"preserve_shape": True}}]}
    _write_json(root / "design" / "generation_plan.json", plan)
    passed = _candidate(root, product, 1, fidelity="pass", content="pass")
    _candidate(root, product, 2, fidelity="warning", content="warning")
    _candidate(root, product, 3, fidelity="failed", content="pass")
    _candidate(root, product, 4, fidelity="pass", content="failed")
    shortlist = build_shortlist(product, now="2026-01-01T00:00:00")
    batch = shortlist["batches"][0]
    statuses = {item["candidate_index"]: item["shortlist_status"] for item in batch["candidates"]}
    assert statuses == {1: "shortlisted", 2: "shortlisted", 3: "disqualified", 4: "disqualified"}
    assert len(batch["shortlisted"]) == 2
    selected = select_final_image(product, passed, now="2026-01-01T00:00:01")
    assert selected["selection_method"] == "human"
    state = get_delivery_state(product)
    assert state["completeness"]["selection_complete"] is True
    plan["tasks"][0]["purpose"] = "changed fixture purpose"
    _write_json(root / "design" / "generation_plan.json", plan)
    assert detect_plan_drift(product)["drift"] is True


def test_user_reject_excludes_candidate(product_factory):
    product, root = product_factory("reject")
    _write_json(root / "design" / "generation_plan.json", {"product": product, "tasks": [{"task_id": "hero_01", "image_type": "hero"}]})
    _candidate(root, product, 1, rating="reject")
    batch = build_shortlist(product, now="fixed")["batches"][0]
    assert batch["candidates"][0]["shortlist_status"] == "user_rejected"
    assert batch["recommended_candidate"] == ""
