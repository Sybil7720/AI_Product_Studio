import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

from agents.design_brief_agent import build_design_brief, save_design_brief
from agents.design_delivery_agent import acknowledge_current_plan, rebuild_delivery_manifest, select_final_image
from agents.design_generation_plan_agent import build_generation_plan, save_generation_plan
from agents.design_image_execution_agent import execute_selected_tasks
from agents.design_shortlist_agent import build_shortlist
from agents.export.export_agent import build_export
from agents.export.package_builder import build_package_manifest
from agents.export.package_metadata_builder import build_package_metadata
from agents.listing.approval_manager import approve_listing
from agents.listing.draft_agent import build_listing_draft
from agents.listing.fact_builder import build_fact_envelope
from agents.listing.validator import validate_listing_draft
from agents.paths import DESIGN_ROOT, REPOSITORY_ROOT
from agents.pipeline_modes import FULL_EXCLUDED_AGENTS, select_agents
from agents.registry_loader import load_agents
from agents.video_execution_agent import execute_video_task
from agents.video_execution_provider import provider_availability


FIXTURE_ROOT = REPOSITORY_ROOT / "tests" / "fixtures" / "smoke_product"


def _json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def _tracked_hashes():
    files = subprocess.run(
        ["git", "ls-files"], cwd=REPOSITORY_ROOT, text=True,
        capture_output=True, check=True,
    ).stdout.splitlines()
    return {
        name: hashlib.sha256((REPOSITORY_ROOT / name).read_bytes()).hexdigest()
        for name in files if (REPOSITORY_ROOT / name).is_file()
    }


def test_fresh_snapshot_structure_and_release_hygiene(tmp_path):
    names = set(subprocess.run(
        ["git", "ls-files"], cwd=REPOSITORY_ROOT,
        text=True, capture_output=True, check=True,
    ).stdout.splitlines())
    assert {"requirements.txt", "requirements-dev.txt", ".env.example", "README.md", "app.py"}.issubset(names)
    for name in ("design_memory", "design_feedback", "design_preferences"):
        assert f"designs/memory/{name}.example.json" in names
        assert f"designs/memory/{name}.json" not in names
    assert not any(name == ".env" or name.endswith("/.env") for name in names)
    assert not any(name.endswith(".DS_Store") or name.endswith(".save") for name in names)
    assert not any(name.startswith("runtime/") or name.startswith("tasks/") for name in names)
    assert not (REPOSITORY_ROOT / "AI_Product_Studio  requirements.txt").exists()


def test_tracked_snapshot_has_no_release_junk_secrets_or_local_paths():
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=REPOSITORY_ROOT,
        text=True, capture_output=True, check=True,
    ).stdout.splitlines()
    findings = []
    patterns = {
        "absolute_local_path": re.compile(r"/Users/[^\s\"']+"),
        "credential_like_token": re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
        "authorization_literal": re.compile(r"Authorization:\s*Bearer\s+[A-Za-z0-9_-]{12,}"),
    }
    for relative in tracked:
        if relative.startswith(("products/", "release/", "tests/")):
            continue
        path = REPOSITORY_ROOT / relative
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for category, pattern in patterns.items():
            if pattern.search(text):
                findings.append((relative, category))
    assert findings == []


def test_optional_sdk_unavailable_is_feature_level(monkeypatch):
    import builtins
    import importlib.util
    from agents.vision_provider import gemini_vision
    from agents.listing.providers import provider_loader as listing_loader

    original_import = builtins.__import__
    def missing_optional(name, *args, **kwargs):
        if name.startswith("google"):
            raise ImportError("synthetic missing google-genai", name="google")
        if "openai_rewrite" in name:
            raise ImportError("synthetic missing openai", name="openai")
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", missing_optional)
    with patch.dict(sys.modules, {"agents.listing.providers.openai_rewrite": None}):
        with pytest.raises(RuntimeError, match="Provider unavailable"):
            gemini_vision._load_gemini_sdk()
        with pytest.raises(listing_loader.ProviderUnavailableError, match="Missing dependency"):
            listing_loader.load_rewrite_provider("openai")
    original_find_spec = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None if name == "replicate" else original_find_spec(name))
    assert provider_availability("replicate")["dependency_available"] is False


def test_zero_key_dashboard_full_selection_and_optional_video(product_factory):
    product, _ = product_factory("release_dashboard")
    app = AppTest.from_file(str(REPOSITORY_ROOT / "app.py"), default_timeout=30)
    app.session_state["current_product"] = product
    app = app.run()
    assert not app.exception
    assert list(app.segmented_control(key="workspace").options) == ["Home", "Product", "References", "Design", "Publish"]
    registered = load_agents()
    full = select_agents(registered, "full")
    assert len(full) == 24
    assert not FULL_EXCLUDED_AGENTS.intersection(full)
    replicate = provider_availability("replicate", check_runtime=True)
    assert replicate["available"] is False and replicate["timeout_bounded"] is False
    assert provider_availability("invalid")["status"] == "unsupported"


def test_mock_product_to_publish_smoke(product_factory, template_factory):
    before = _tracked_hashes()
    product, root = product_factory("release_e2e")
    source = root / "originals" / "product.svg"
    source.parent.mkdir(parents=True)
    shutil.copyfile(FIXTURE_ROOT / "product.svg", source)
    profile = json.loads((FIXTURE_ROOT / "product_profile.json").read_text(encoding="utf-8"))
    profile["product"] = product
    profile["source_image"] = source.relative_to(REPOSITORY_ROOT).as_posix()
    _json(root / "vision" / "product_profile.json", profile)
    shutil.copyfile(FIXTURE_ROOT / "spec.md", root / "spec.md")
    _json(root / "references" / "selected_references.json", {"product": product, "hero": [], "detail": [], "material": [], "installation": [], "lifestyle": [], "premium_style": [], "top_overall": []})

    template_id, template_root = template_factory()
    originals = template_root / "originals"
    originals.mkdir(parents=True)
    shutil.copyfile(FIXTURE_ROOT / "product.svg", originals / "template.svg")
    _json(template_root / "analysis" / "design_profile.json", {"schema_version": "2.0", "template_id": template_id, "template_identity": {"name": "Smoke Template"}, "layout": {"canvas_ratio": "1:1"}, "color_system": {}, "typography": {}, "product_rendering": {}, "reusable_rules": ["clean spacing"], "avoid_rules": []})
    brief = build_design_brief(product, template_id, "template_inspired", preferences={"schema_version": "2.0", "trend_status": "early_signal", "sample_size": 0, "minimum_samples": 3, "preferred": {"user_tags": [], "design_modes": [], "templates": [], "image_types": []}, "avoid": {"user_tags": []}})
    save_design_brief(product, brief)
    plan = build_generation_plan(brief)
    assert {"hero", "feature"}.issubset({task["image_type"] for task in plan["tasks"]})
    hero = next(task for task in plan["tasks"] if task["image_type"] == "hero")
    plan["tasks"] = [hero]
    plan["image_set_strategy"]["applicable"] = [
        item for item in plan["image_set_strategy"]["applicable"]
        if item["image_type"] == "hero"
    ]
    save_generation_plan(product, plan)

    calls = {"fidelity": 0}
    def fidelity_fixture(_product, _image):
        calls["fidelity"] += 1
        failed = calls["fidelity"] == 2
        return {"test_fixture": True, "fidelity_status": "failed" if failed else "pass", "fidelity_pass": not failed, "score": 60 if failed else 100, "shape_preserved": True, "proportions_preserved": True, "visible_components_preserved": True, "added_components": ["synthetic fixture difference"] if failed else [], "missing_components": [], "duplicated_components": [], "altered_components": []}
    def content_fixture(_product, _image):
        return {"test_fixture": True, "content_status": "pass", "score": 100, "unsupported_claims": [], "foreign_product_terms": [], "brand_or_model_leakage": [], "reference_text_leakage": []}

    from agents.design_image_provider.mock_design_image import create_image
    results = execute_selected_tasks(product, [hero["task_id"]], provider_name="mock", provider=create_image, candidate_count=2, generation_batch_id="batch_release_smoke", fidelity_validator=fidelity_fixture, content_validator=content_fixture)
    assert len(results) == 2
    shortlist = build_shortlist(product, now="fixed")
    batch = shortlist["batches"][0]
    assert len(batch["shortlisted"]) == 1
    assert any(item["shortlist_status"] == "disqualified" for item in batch["candidates"])
    select_final_image(product, batch["shortlisted"][0], now="selected")
    acknowledge_current_plan(product, now="acknowledged")
    delivery = rebuild_delivery_manifest(product, now="delivery")
    assert delivery["status"] == "ready"
    assert build_export(product, now="export")["status"] == "ready"
    assert build_package_manifest(product, now="package")["status"] == "ready"
    build_package_metadata(product, now="metadata")
    envelope = build_fact_envelope(product, now="facts")
    assert envelope["status"] == "ready"
    draft = build_listing_draft(product, now="draft")
    assert draft["origin"] == "deterministic"
    assert validate_listing_draft(product, now="validation")["status"] == "pass"
    assert approve_listing(product, note="explicit smoke fixture approval", now="approval")["status"] == "approved"

    video_dir = root / "output" / "video"
    video_dir.mkdir(parents=True)
    (video_dir / "video_strategy.md").write_text("VIDEO PLAN STATUS: ready_for_manual_review", encoding="utf-8")
    (video_dir / "ai_video_prompt.md").write_text("VIDEO PLAN STATUS: ready_for_manual_review\nFeature: cordless", encoding="utf-8")
    _json(root / "generated" / "video_tasks.json", {"product": product, "videos": [{"name": "product_video", "type": "feature_video", "prompt": "Feature: cordless"}]})
    video = execute_video_task(product, "product_video", provider_name="mock")
    assert video["output_kind"] == "mock" and video["request_count"] == 0
    assert _tracked_hashes() == before
