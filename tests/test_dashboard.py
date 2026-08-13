import hashlib
import importlib
import io
import sys
from PIL import Image
from streamlit.testing.v1 import AppTest
from agents.paths import DESIGN_ROOT, PRODUCT_ROOT, REPOSITORY_ROOT, RUNTIME_ROOT, TASK_ROOT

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
    assert any("OPTIONAL VIDEO" in item.value for item in app.subheader)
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
