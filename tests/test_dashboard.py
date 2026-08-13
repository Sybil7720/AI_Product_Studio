import hashlib
import importlib
import io
import json
import sys
from PIL import Image
from streamlit.testing.v1 import AppTest
from agents.paths import DESIGN_ROOT, PRODUCT_ROOT, REPOSITORY_ROOT, RUNTIME_ROOT, TASK_ROOT


def _write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def _app(product, workspace="Home", step=None):
    app = AppTest.from_file(str(REPOSITORY_ROOT / "app.py"), default_timeout=30)
    app.session_state["current_product"] = product
    app.session_state["workspace"] = workspace
    if step:
        app.session_state["design_step"] = step
    return app.run()

def _snapshot():
    result = {}
    for root in (PRODUCT_ROOT, TASK_ROOT, RUNTIME_ROOT, DESIGN_ROOT / "memory"):
        for path in root.rglob("*") if root.exists() else []:
            if path.is_file(): result[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result

def test_workspaces_progressive_disclosure_and_no_writes(product_factory):
    product, _ = product_factory("dashboard")
    before = _snapshot()
    app = AppTest.from_file(str(REPOSITORY_ROOT / "app.py"), default_timeout=30)
    app.session_state["current_product"] = product
    app = app.run()
    assert not app.exception
    workspace = app.segmented_control(key="workspace")
    assert list(workspace.options) == ["Home", "Product", "References", "Design", "Publish"]
    app.selectbox(key="current_product").set_value(product).run()
    assert not app.exception
    for name in workspace.options:
        app.segmented_control(key="workspace").set_value(name).run()
        assert not app.exception
        assert app.selectbox(key="current_product").value == product
    app.segmented_control(key="workspace").set_value("Design").run()
    assert list(app.segmented_control(key="design_step").options) == ["1 Template", "2 Plan", "3 Generate", "4 Review", "5 Finalize"]
    assert any("Optional Video" in item.label for item in app.expander)
    app.segmented_control(key="workspace").set_value("Publish").run()
    assert [tab.label for tab in app.tabs] == ["Assets", "Export", "Listing"]
    assert _snapshot() == before

def test_developer_mode_zero_key_startup(product_factory):
    product, _ = product_factory("developer")
    app = AppTest.from_file(str(REPOSITORY_ROOT / "app.py"), default_timeout=30)
    app.session_state["current_product"] = product
    app = app.run()
    assert not app.exception
    app.toggle(key="developer_mode").set_value(True).run()
    assert not app.exception


def test_product_discovery_rejects_cli_options_and_preserves_valid_dirs(monkeypatch, tmp_path):
    import app as dashboard

    for name in ("--collect-only", "-q", "valid_product", "test_product"):
        (tmp_path / name).mkdir()
    monkeypatch.setattr(dashboard, "PRODUCT_ROOT", tmp_path)

    assert dashboard.get_products() == ["test_product", "valid_product"]


def test_no_product_first_run_and_invalid_session_are_safe(monkeypatch, tmp_path):
    import agents.paths as paths

    monkeypatch.setattr(paths, "PRODUCT_ROOT", tmp_path)
    before = _snapshot()
    for workspace in ("Home", "Product", "References", "Design", "Publish"):
        app = AppTest.from_file(str(REPOSITORY_ROOT / "app.py"), default_timeout=30)
        app.session_state["workspace"] = workspace
        app.session_state["current_product"] = "--collect-only"
        app = app.run()
        assert not app.exception
        assert len(app.selectbox) == 0
        assert any("No product selected" in item.value for item in app.info)
        assert all(button.key != "research_--collect-only" for button in app.button)
        assert all(button.key != "full_--collect-only" for button in app.button)
    assert _snapshot() == before


def test_recent_recovery_ignores_newer_invalid_product(monkeypatch, tmp_path):
    import agents.paths as paths

    valid = tmp_path / "valid_product"
    invalid = tmp_path / "--collect-only"
    valid.mkdir()
    invalid.mkdir()
    (invalid / "newest.txt").write_text("runtime pollution", encoding="utf-8")
    monkeypatch.setattr(paths, "PRODUCT_ROOT", tmp_path)

    app = AppTest.from_file(str(REPOSITORY_ROOT / "app.py"), default_timeout=30)
    app.session_state["current_product"] = "--collect-only"
    app = app.run()
    assert not app.exception
    assert app.selectbox(key="current_product").value == "valid_product"


def test_legacy_registry_runner_import_has_no_execution_side_effect(monkeypatch):
    calls = []
    monkeypatch.setattr("subprocess.run", lambda *args, **kwargs: calls.append((args, kwargs)))
    sys.modules.pop("agents.test_registry_agents", None)
    module = importlib.import_module("agents.test_registry_agents")
    assert calls == []
    assert module.main(["--collect-only"]) == 2
    assert calls == []


def test_created_product_becomes_current_product(monkeypatch, tmp_path):
    import agents.paths as paths
    import agents.product_creator as creator

    class Upload:
        buffer = io.BytesIO()
        Image.new("RGB", (8, 8), "white").save(buffer, format="JPEG")

        def getbuffer(self):
            return self.buffer.getbuffer()

    monkeypatch.setattr(paths, "PRODUCT_ROOT", tmp_path)
    monkeypatch.setattr(creator, "PRODUCT_ROOT", tmp_path)
    product = creator.create_product(Upload(), "Legitimate Product")

    app = AppTest.from_file(str(REPOSITORY_ROOT / "app.py"), default_timeout=30)
    app.session_state["current_product"] = product
    app = app.run()
    assert not app.exception
    assert app.selectbox(key="current_product").value == product


def test_early_workspace_progressive_disclosure(product_factory):
    product, root = product_factory("early_states")
    image = root / "input" / "product.jpg"
    image.parent.mkdir(parents=True)
    Image.new("RGB", (12, 12), "white").save(image)

    home = _app(product, "Home")
    assert not home.exception
    assert home.button(key=f"home_research_{product}")
    assert not any(item.label in {"Generated candidates", "Export", "Package", "Listing"} for item in home.metric)

    product_page = _app(product, "Product")
    assert not product_page.exception
    assert product_page.button(key=f"research_{product}")
    assert not any(item.value == "Research decision" for item in product_page.subheader)
    assert all(item.key != f"full_{product}" for item in product_page.button)

    references = _app(product, "References")
    assert not references.exception
    assert references.button(key=f"references_product_{product}")
    assert not any(item.value == "Request preview" for item in references.markdown)


def test_design_and_publish_upstream_gates(product_factory):
    product, root = product_factory("workspace_gates")
    _write_json(root / "vision" / "product_profile.json", {
        "product_identity": {"name_en": "Gate Fixture"}, "category": "fixture",
    })

    generate = _app(product, "Design", "3 Generate")
    assert not generate.exception
    assert any("Build a Generation Plan" in item.value for item in generate.info)
    assert all(item.label != "Generate Selected" for item in generate.button)

    review = _app(product, "Design", "4 Review")
    assert not review.exception
    assert any("Generate candidates" in item.value for item in review.info)
    assert all("Keep" not in item.label and "Reject" not in item.label for item in review.button)

    finalize = _app(product, "Design", "5 Finalize")
    assert not finalize.exception
    assert any("Guard validation" in item.value for item in finalize.info)
    assert all("Select for Final Set" not in item.label for item in finalize.button)

    publish = _app(product, "Publish")
    assert not publish.exception
    assert [tab.label for tab in publish.tabs] == ["Assets", "Export", "Listing"]
    assert publish.button(key=f"go_design_plan_{product}")
    assert all(item.key != f"build_1688_export_package_{product}" for item in publish.button)
    assert all("Approve" not in item.label for item in publish.button)


def test_reference_request_preview_disclosure(product_factory):
    product, root = product_factory("reference_preview")
    _write_json(root / "vision" / "product_profile.json", {
        "product_identity": {"name_en": "Reference Fixture"}, "category": "fixture",
    })
    app = _app(product, "References")
    assert not app.exception
    metric_labels = {item.label for item in app.metric}
    assert {"Operation", "Provider", "Request budget"}.issubset(metric_labels)
    assert any(item.label == "Advanced request details" for item in app.expander)
    assert all(item.label not in {"Model", "Maximum network requests", "Auto Apply", "Auto Approve"} for item in app.metric)


def test_template_presentation_helpers_are_safe(monkeypatch, tmp_path):
    import app as dashboard

    valid = {
        "template_id": "template_valid123456789",
        "source_path": str(tmp_path / "clean_source.png"),
        "profile": {"template_identity": {"name": "Clean Minimal Product", "style_tags": ["minimal"]}},
        "memory": {}, "error": {},
    }
    status_name = {
        "template_id": "template_status123456789",
        "source_path": str(tmp_path / "source_name.png"),
        "profile": {"template_identity": {"name": "success", "style_tags": ["clean"]}},
        "memory": {"template_name": "Memory Template"}, "error": {},
    }
    source_fallback = {
        "template_id": "template_source123456789",
        "source_path": str(tmp_path / "Source Filename.webp"),
        "profile": {"template_identity": {"name": "unknown"}},
        "memory": {}, "error": {},
    }
    id_fallback = {
        "template_id": "template_abcdef1234567890", "source_path": None,
        "profile": {"template_identity": {"name": "pending"}},
        "memory": {}, "error": {},
    }

    assert dashboard.safe_template_label(valid) == "Clean Minimal Product"
    assert dashboard.safe_template_label(status_name) == "Memory Template"
    assert dashboard.safe_template_label(source_fallback) == "Source Filename"
    assert dashboard.safe_template_label(id_fallback) == "Template abcdef123456"
    assert dashboard.template_analysis_status(valid) == "Ready"
    assert dashboard.template_analysis_status({**valid, "error": {"error": "fixture"}}) == "Ready with warning"
    assert dashboard.template_analysis_status({**valid, "profile": {}, "error": {"error": "fixture"}}) == "Failed"

    duplicate = {**valid, "template_id": "template_other123456789"}
    labels = dashboard.template_display_labels([valid, duplicate])
    assert labels[valid["template_id"]] == "Clean Minimal Product · valid123"
    assert labels[duplicate["template_id"]] == "Clean Minimal Product · other123"


def test_template_preview_resolution_and_design_card(product_factory, template_factory):
    import app as dashboard

    product, _ = product_factory("template_card")
    template_id, root = template_factory()
    source = root / "originals" / "source.png"
    preview = root / "preview" / "preview.png"
    source.parent.mkdir(parents=True)
    preview.parent.mkdir(parents=True)
    Image.new("RGB", (16, 16), "white").save(source)
    Image.new("RGB", (16, 16), "gray").save(preview)
    profile = {
        "schema_version": "2.0", "template_id": template_id,
        "template_identity": {"name": "success", "style_tags": ["minimal", "clean"]},
        "layout": {"summary": "centered hero"},
    }
    _write_json(root / "analysis" / "design_profile.json", profile)
    record = {"template_id": template_id, "source_path": str(source), "profile": profile, "memory": {}, "error": {}}
    assert dashboard.resolve_template_preview(record) == preview
    preview.unlink()
    assert dashboard.resolve_template_preview(record) == source
    source.unlink()
    assert dashboard.resolve_template_preview(record) is None

    # Recreate the source so the Design Template card can render its safe fallback.
    Image.new("RGB", (16, 16), "white").save(source)
    app = AppTest.from_file(str(REPOSITORY_ROOT / "app.py"), default_timeout=30)
    app.session_state["current_product"] = product
    app.session_state["workspace"] = "Design"
    app.session_state["design_step"] = "1 Template"
    app.session_state["design_selected_template"] = template_id
    app = app.run()
    assert not app.exception
    assert list(app.segmented_control(key="design_step").options) == ["1 Template", "2 Plan", "3 Generate", "4 Review", "5 Finalize"]
    assert app.selectbox(key="design_template_step_select").value == template_id
    assert any("Template name:" in item.value and "success" not in item.value for item in app.markdown)
    assert any("Analysis status:" in item.value for item in app.markdown)
    assert any("minimal, clean" in item.value for item in app.caption)
