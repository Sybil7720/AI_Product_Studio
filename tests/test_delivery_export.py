import json

from PIL import Image

from agents.design_delivery_agent import acknowledge_current_plan, rebuild_delivery_manifest, select_final_image
from agents.export.export_agent import build_export
from agents.export.package_builder import build_package_manifest
from agents.export.package_metadata_builder import build_package_metadata


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def _ready_product(product, root):
    _write(root / "vision" / "product_profile.json", {"product_identity": {"name_cn": "测试产品", "name_en": "Test Product"}, "category": "test category", "materials": ["ABS", "carbon fiber pattern"], "features": ["cordless", "USB charging", "multiple cleaning nozzles"], "compatibility": ["Model A"]})
    plan = {"schema_version": "2.0", "product": product, "design_mode": "template_inspired", "tasks": [{"task_id": "hero_01", "image_type": "hero", "purpose": "main"}], "image_set_strategy": {"applicable": [{"image_type": "hero", "applicable": True, "selected_for_plan": True}]}}
    _write(root / "design" / "generation_plan.json", plan)
    generated = root / "design" / "generated"
    generated.mkdir(parents=True)
    image = generated / "hero_v001.png"
    Image.new("RGB", (48, 48), "navy").save(image)
    relative = image.relative_to(root.parent.parent).as_posix()
    _write(image.with_suffix(".json"), {"test_fixture": True, "product": product, "task_id": "hero_01", "image_type": "hero", "version": "v001", "generation_batch_id": "batch_delivery", "candidate_index": 1, "generation_status": "success", "output_image": relative, "provider": "mock", "model": "fixture", "fidelity_status": "pass", "content_status": "pass"})
    _write(generated / "hero_v001_fidelity.json", {"test_fixture": True, "fidelity_status": "pass", "fidelity_pass": True, "score": 95, "shape_preserved": True, "proportions_preserved": True, "visible_components_preserved": True, "added_components": [], "missing_components": [], "duplicated_components": [], "altered_components": []})
    _write(generated / "hero_v001_content.json", {"test_fixture": True, "content_status": "pass", "score": 95, "unsupported_claims": [], "foreign_product_terms": [], "brand_or_model_leakage": [], "reference_text_leakage": []})
    select_final_image(product, relative, now="2026-01-01T00:00:00")
    acknowledge_current_plan(product, now="2026-01-01T00:00:01")
    return rebuild_delivery_manifest(product, now="2026-01-01T00:00:02")


def test_delivery_export_package_and_metadata(product_factory):
    product, root = product_factory("export")
    delivery = _ready_product(product, root)
    assert delivery["status"] == "ready"
    export = build_export(product, now="2026-01-01T00:00:03")
    package = build_package_manifest(product, now="2026-01-01T00:00:04")
    metadata = build_package_metadata(product, now="2026-01-01T00:00:05")
    assert export["status"] == "ready"
    assert package["status"] == "ready"
    assert package["source_delivery"]["fingerprint"] == export["source_delivery_fingerprint"]
    assert package["assets"][0]["purpose"] == "main_product_image"
    assert metadata["status"] == "incomplete"
    assert metadata["fields"]["materials"]["value"][0]["value"] == "ABS"
    again = build_export(product, now="different")
    assert again["export_id"] == export["export_id"]


def test_missing_delivery_does_not_create_package(product_factory):
    product, root = product_factory("missing_delivery")
    result = build_export(product, now="fixed")
    assert result["status"] != "ready"
    package = build_package_manifest(product, now="fixed")
    assert package["status"] == "incomplete"
    assert not (root / "exports" / "1688" / "package_manifest.json").exists()
