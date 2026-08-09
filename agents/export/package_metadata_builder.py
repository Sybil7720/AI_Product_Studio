import argparse
import json
import os
from datetime import datetime
from pathlib import Path

from agents.design_brief_agent import _product_root
from agents.export.export_agent import (
    SCHEMA_VERSION,
    _export_paths,
    _load_json,
    _relative,
    json_fingerprint,
    load_export_manifest,
    load_export_profile,
)
from agents.export.package_builder import load_package_manifest


GENERIC_MATERIALS = {
    "unknown", "plastic", "plastics", "synthetic", "synthetic material",
    "generic synthetic material",
}
FINISH_MARKERS = ("pattern", "texture", "finish", "coating")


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


def _field(value, source=None, source_level=None, status=None, reason=""):
    if status is None:
        status = "verified" if value not in (None, "", []) else "empty"
    result = {"value": value, "status": status, "source": source, "source_level": source_level}
    if reason:
        result["reason"] = reason
    return result


def _pick(profile_value, profile_source, brief_value, brief_source):
    primary = _text(profile_value)
    if primary:
        return primary, profile_source, 1
    fallback = _text(brief_value)
    if fallback:
        return fallback, brief_source, 2
    return "", None, None


def _material_kind(value):
    lowered = value.casefold()
    return "finish" if any(marker in lowered for marker in FINISH_MARKERS) else "base_material"


def _verified_materials(profile, brief_context):
    raw = _text_list(profile.get("materials")) or _text_list(profile.get("material"))
    source = "product_profile.materials" if profile.get("materials") else "product_profile.material"
    level = 1
    if not raw:
        raw = _text_list(brief_context.get("materials"))
        source = "design_brief.product_context.materials" if raw else None
        level = 2 if raw else None
    verified = []
    omitted = []
    for value in raw:
        if value.casefold().strip() in GENERIC_MATERIALS:
            omitted.append(value)
            continue
        verified.append({"value": value, "kind": _material_kind(value)})
    return verified, source if verified else None, level if verified else None, omitted


def _identity_fields(product):
    root = _product_root(product)
    profile = _load_json(root / "vision" / "product_profile.json", {})
    brief = _load_json(root / "design" / "design_brief.json", {})
    identity = profile.get("product_identity")
    identity = identity if isinstance(identity, dict) else {}
    context = brief.get("product_context")
    context = context if isinstance(context, dict) else {}
    values = {}
    for suffix in ("cn", "en", "jp"):
        key = f"name_{suffix}"
        values[key] = _pick(
            identity.get(key), f"product_profile.product_identity.{key}",
            context.get(key), f"design_brief.product_context.{key}",
        )
    product_name = next((values[key] for key in ("name_cn", "name_en", "name_jp") if values[key][0]), ("", None, None))
    category = _pick(
        profile.get("category"), "product_profile.category",
        context.get("category"), "design_brief.product_context.category",
    )
    brand = _pick(
        profile.get("brand") or identity.get("brand"),
        "product_profile.brand" if profile.get("brand") else "product_profile.product_identity.brand",
        "", "",
    )
    materials, material_source, material_level, omitted = _verified_materials(profile, context)
    fields = {
        "product_name": _field(*product_name),
        "product_name_cn": _field(*values["name_cn"]),
        "product_name_en": _field(*values["name_en"]),
        "product_name_jp": _field(*values["name_jp"]),
        "category": _field(*category),
        "brand": _field(
            brand[0], brand[1], brand[2],
            reason="" if brand[0] else "no verified brand field",
        ),
        "materials": _field(materials, material_source, material_level),
    }
    warnings = []
    if not brand[0]:
        warnings.append("no verified brand")
    warnings.extend(f"unverified generic material omitted: {value}" for value in omitted)
    return fields, warnings


def _provenance(fields):
    result = {}
    for key, field in fields.items():
        item = {
            "value": field.get("value"),
            "source": field.get("source"),
            "source_level": field.get("source_level"),
        }
        if field.get("reason"):
            item["reason"] = field["reason"]
        result[key] = item
    return result


def _metadata_paths(product, platform):
    profile = load_export_profile(platform)
    export_dir, _ = _export_paths(product, profile)
    return export_dir / "package_metadata.json", export_dir / "package_manifest.json", profile


def load_package_metadata(product, platform="1688"):
    metadata_path, _, _ = _metadata_paths(product, platform)
    return _load_json(metadata_path, {})


def package_metadata_is_current(metadata, package_manifest):
    return bool(
        metadata and package_manifest
        and metadata.get("source_package_fingerprint") == json_fingerprint(package_manifest)
    )


def build_package_metadata(product, platform="1688", now=None):
    metadata_path, package_path, _ = _metadata_paths(product, platform)
    package = load_package_manifest(product, platform)
    export_manifest = load_export_manifest(product, platform)
    timestamp = now or datetime.now().isoformat()
    failed = {
        "schema_version": SCHEMA_VERSION,
        "platform": platform,
        "product": product,
        "created_at": timestamp,
        "source_package_manifest": _relative(package_path),
        "source_package_fingerprint": json_fingerprint(package) if package else "",
        "status": "failed",
        "fields": {},
        "field_provenance": {},
        "images": [],
        "platform_fields": {platform: {}},
        "validation_errors": [],
        "warnings": [],
    }
    if package.get("status") != "ready":
        failed["validation_errors"].append("package manifest is missing or not ready")
        return failed
    expected_export_fingerprint = package.get("source_export", {}).get("fingerprint", "")
    if not export_manifest or expected_export_fingerprint != json_fingerprint(export_manifest):
        failed["validation_errors"].append("source package fingerprint does not match current Export Manifest")
        return failed
    if package.get("source_delivery", {}).get("fingerprint") != export_manifest.get("source_delivery_fingerprint"):
        failed["validation_errors"].append("source package Delivery fingerprint mismatch")
        return failed

    fields, warnings = _identity_fields(product)
    images = [
        {
            "image_type": asset.get("image_type", ""),
            "purpose": asset.get("purpose", ""),
            "path": asset.get("export_path") or asset.get("path", ""),
            "source_package_asset": asset.get("path", ""),
            "provenance": "package_manifest",
        }
        for asset in package.get("assets", []) if asset.get("type") == "image"
    ]
    title = _field(
        "", None, None, status="requires_manual_input",
        reason="no verified platform title; manual input required",
    )
    platform_fields = {
        platform: {
            "title": title,
            "category": dict(fields["category"]),
            "material": dict(fields["materials"]),
            "image_assets": _field(
                [item["path"] for item in images],
                "package_manifest.assets", 1,
                status="verified" if images else "empty",
            ),
        }
    }
    validation_errors = []
    if fields["category"]["status"] != "verified":
        validation_errors.append("category requires verified input")
    if fields["product_name"]["status"] != "verified":
        validation_errors.append("product name requires verified input")
    validation_errors.append("1688 title requires manual input")
    result = {
        **failed,
        "source_package_fingerprint": json_fingerprint(package),
        "status": "incomplete" if validation_errors else "ready",
        "fields": fields,
        "field_provenance": _provenance(fields),
        "images": images,
        "platform_fields": platform_fields,
        "validation_errors": validation_errors,
        "warnings": list(package.get("warnings", [])) + warnings,
    }
    _atomic_write(metadata_path, result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("--platform", default="1688")
    args = parser.parse_args()
    print(json.dumps(
        build_package_metadata(args.product, args.platform), ensure_ascii=False, indent=2
    ))


if __name__ == "__main__":
    main()
