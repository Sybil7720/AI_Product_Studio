import hashlib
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
