import argparse
import json
import os
from datetime import datetime
from pathlib import Path

from agents.design_brief_agent import _product_root
from agents.export.export_agent import (
    PROJECT_ROOT,
    SCHEMA_VERSION,
    _export_paths,
    _load_json,
    _relative,
    _sha256,
    json_fingerprint,
    load_export_manifest,
    load_export_profile,
    make_export_id,
)


IMAGE_PURPOSES = {
    "hero": "main_product_image",
    "feature": "selling_point_visual",
    "detail": "product_detail",
    "material": "material_visual",
    "installation": "installation_guide",
    "lifestyle": "usage_scene",
    "dimension": "size_reference",
    "compatibility": "compatibility_visual",
    "package_contents": "package_contents",
    "comparison": "comparison_visual",
}


def _atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _text_list(value):
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, list):
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]
    return []


def _first(primary, fallback):
    if isinstance(primary, list):
        return primary or fallback
    return primary if primary not in (None, "") else fallback


def _product_identity(product):
    root = _product_root(product)
    profile = _load_json(root / "vision" / "product_profile.json", {})
    brief = _load_json(root / "design" / "design_brief.json", {})
    profile_identity = profile.get("product_identity")
    profile_identity = profile_identity if isinstance(profile_identity, dict) else {}
    brief_context = brief.get("product_context")
    brief_context = brief_context if isinstance(brief_context, dict) else {}
    name_cn = _text(_first(profile_identity.get("name_cn"), brief_context.get("name_cn")))
    name_en = _text(_first(profile_identity.get("name_en"), brief_context.get("name_en")))
    name_jp = _text(_first(profile_identity.get("name_jp"), brief_context.get("name_jp")))
    materials = _text_list(profile.get("materials"))
    if not materials:
        materials = _text_list(profile.get("material"))
    if not materials:
        materials = _text_list(brief_context.get("materials"))
    explicit_brand = _first(profile.get("brand"), profile_identity.get("brand"))
    return {
        "name": name_cn or name_en or name_jp,
        "name_cn": name_cn,
        "name_en": name_en,
        "name_jp": name_jp,
        "category": _text(_first(profile.get("category"), brief_context.get("category"))),
        "brand": _text(explicit_brand),
        "materials": materials,
    }


def _package_path(product, platform):
    profile = load_export_profile(platform)
    export_dir, export_manifest_path = _export_paths(product, profile)
    return export_dir / "package_manifest.json", export_manifest_path, profile


def load_package_manifest(product, platform="1688"):
    package_path, _, _ = _package_path(product, platform)
    return _load_json(package_path, {})


def _base_result(product, platform, profile, export_manifest_path, export_manifest, now):
    delivery_fingerprint = export_manifest.get("source_delivery_fingerprint", "")
    export_id = export_manifest.get("export_id") or make_export_id(
        platform, product, delivery_fingerprint, profile.get("profile_version", "")
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "platform": platform,
        "product": product,
        "export_id": export_id,
        "created_at": now,
        "status": "incomplete",
        "source_delivery": {
            "manifest": export_manifest.get("source_delivery_manifest", ""),
            "fingerprint": delivery_fingerprint,
        },
        "source_export": {
            "manifest": _relative(export_manifest_path),
            "profile_version": export_manifest.get(
                "profile_version", profile.get("profile_version", "")
            ),
            "fingerprint": json_fingerprint(export_manifest) if export_manifest else "",
        },
        "product_identity": _product_identity(product),
        "assets": [],
        "validation_errors": [],
        "warnings": list(export_manifest.get("warnings", [])),
    }


def build_package_manifest(product, platform="1688", now=None):
    package_path, export_manifest_path, profile = _package_path(product, platform)
    export_manifest = load_export_manifest(product, platform)
    timestamp = now or datetime.now().isoformat()
    result = _base_result(
        product, platform, profile, export_manifest_path, export_manifest, timestamp
    )
    if export_manifest.get("status") != "ready":
        errors = list(export_manifest.get("validation_errors", []))
        result["validation_errors"] = errors or ["export manifest is not ready"]
        result["status"] = "incomplete"
        return result
    if not result["source_delivery"]["fingerprint"]:
        result["validation_errors"].append("source delivery fingerprint is missing")

    export_root = export_manifest_path.parent.resolve()
    for item in export_manifest.get("files", []):
        image_type = item.get("image_type", "")
        errors = []
        export_value = item.get("export_path", "")
        export_path = (PROJECT_ROOT / export_value).resolve() if export_value else export_root
        try:
            export_path.relative_to(export_root)
        except ValueError:
            errors.append("export asset is outside the platform package directory")
        if item.get("status") != "success":
            errors.append("export asset status is not success")
        if not export_path.is_file():
            errors.append("export asset does not exist")
        source_hash = item.get("source_sha256", "")
        export_hash = item.get("export_sha256", "")
        if not source_hash or not export_hash:
            errors.append("asset SHA-256 is missing")
        elif source_hash != export_hash:
            errors.append("source and export SHA-256 do not match")
        if export_path.is_file() and export_hash and _sha256(export_path) != export_hash:
            errors.append("export asset SHA-256 does not match the file")
        purpose = IMAGE_PURPOSES.get(image_type)
        if not purpose:
            purpose = "supporting_visual"
            result["warnings"].append(f"unknown image purpose mapping: {image_type}")
        if errors:
            result["validation_errors"].extend(
                f"{image_type or 'unknown image'}: {error}" for error in errors
            )
            continue
        result["assets"].append({
            "type": "image",
            "image_type": image_type,
            "purpose": purpose,
            "path": export_path.name,
            "export_path": _relative(export_path),
            "source_master": item.get("source_master", ""),
            "sha256": export_hash,
            "status": "success",
        })
    if result["validation_errors"]:
        result["status"] = "failed"
        _atomic_write(package_path, result)
    else:
        result["status"] = "ready"
        _atomic_write(package_path, result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("--platform", default="1688")
    args = parser.parse_args()
    print(json.dumps(
        build_package_manifest(args.product, args.platform), ensure_ascii=False, indent=2
    ))


if __name__ == "__main__":
    main()
