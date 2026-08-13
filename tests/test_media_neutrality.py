import json
import sys

from agents.pipeline_modes import FULL_EXCLUDED_AGENTS, select_agents
from agents.registry_loader import load_agents
from agents.video_agent import build_video_plan, generate_video


def _evidence(product, name=None, category=None, **values):
    fields = ("materials", "features", "compatibility", "installation", "dimensions", "package_contents")
    facts = []
    for field in fields:
        for value in values.get(field, []):
            facts.append({"kind": field, "value": value, "source": f"fixture.{field}"})
    populated = {field: values.get(field, []) for field in fields}
    return {"product": product, "name": name, "category": category, "identity": {"name_en": name or ""}, "facts": facts, "safe_phrases": [item["value"] for item in facts], "source_status": {"market": "mock"}, "missing_fields": [field for field, items in populated.items() if not items], **populated}


def test_full_selection_excludes_legacy_media(monkeypatch):
    monkeypatch.setenv("IMAGE_PROVIDER", "replicate")
    monkeypatch.setenv("VIDEO_PROVIDER", "replicate")
    monkeypatch.setenv("VIDEO_GENERATION_PROVIDER", "replicate")
    before = set(sys.modules)
    registered = load_agents()
    full = select_agents(registered, "full")
    assert len(registered) == 30
    assert len(full) == 24
    assert not FULL_EXCLUDED_AGENTS.intersection(full)
    for stage in ("image_agent", "image_generator_agent", "image_api_agent", "image_quality_agent", "video_api_agent", "video_quality_agent"):
        assert stage not in full
    newly_imported = set(sys.modules) - before
    assert not [name for name in newly_imported if "replicate" in name.casefold()]


def test_video_planning_is_evidence_only():
    automotive = _evidence("auto", "BMW gear shift cover", "automotive trim", materials=["ABS", "carbon fiber pattern"], compatibility=["BMW 1 Series"], installation=["adhesive"])
    vacuum = _evidence("vacuum", "handheld vacuum", "portable vacuum", features=["cordless", "USB charging"])
    pet = _evidence("pet", "pet travel bag", "pet supplies", features=["adjustable strap"])
    forbidden = {"vacuum": ["bmw", "automotive", "carbon fiber", "installation", "strong suction", "car cleaning"], "pet": ["bmw", "automotive", "carbon fiber", "waterproof", "safe", "premium"]}
    for evidence in (automotive, vacuum, pet):
        plan = build_video_plan(evidence["product"], evidence)
        assert plan == build_video_plan(evidence["product"], evidence)
        assert generate_video(evidence["product"], evidence) == generate_video(evidence["product"], evidence)
        text = json.dumps({"name": plan["name"], "category": plan["category"], "scenes": plan["scenes"]}, ensure_ascii=False).casefold()
        assert not [term for term in forbidden.get(evidence["product"], []) if term in text]
    auto_text = json.dumps(build_video_plan("auto", automotive), ensure_ascii=False)
    for fact in ("BMW", "ABS", "carbon fiber pattern", "adhesive"):
        assert fact in auto_text
    empty = build_video_plan("empty", _evidence("empty"))
    assert empty["scenes"] == []
    assert empty["platform"] == "requires_manual_input"
    assert empty["duration"] == "requires_manual_input"
