import argparse
import hashlib
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

from agents.design_brief_agent import _product_root


SCHEMA_VERSION = "2.0"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROFILE_ROOT = Path(__file__).resolve().parent / "profiles"
PLATFORM_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


def _load_json(path, default=None):
    if not path.exists():
        return {} if default is None else default
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return data


def _relative(path):
    path = Path(path)
    absolute = path.resolve() if path.is_absolute() else (PROJECT_ROOT / path).resolve()
    try:
        return absolute.relative_to(PROJECT_ROOT).as_posix()
    except ValueError as exc:
        raise ValueError("Export paths must remain inside the project") from exc


def _absolute(path):
    path = Path(path)
    return path.resolve() if path.is_absolute() else (PROJECT_ROOT / path).resolve()


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_fingerprint(data):
    payload = json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def make_export_id(platform, product, source_delivery_fingerprint, profile_version):
    identity = "\n".join((
        str(platform), str(product), str(source_delivery_fingerprint), str(profile_version),
    )).encode("utf-8")
    return "export_" + hashlib.sha256(identity).hexdigest()[:16]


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


def _atomic_copy(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(f".{destination.name}.{os.getpid()}.tmp")
    try:
        shutil.copyfile(source, temporary)
        if _sha256(source) != _sha256(temporary):
            raise OSError("Copied file SHA-256 does not match its source master")
        os.replace(temporary, destination)
    finally:
        if temporary.exists():
            temporary.unlink()


def load_export_profile(platform="1688"):
    if not PLATFORM_PATTERN.fullmatch(platform):
        raise ValueError("Invalid export platform")
    path = PROFILE_ROOT / f"{platform}.json"
    profile = _load_json(path)
    if not profile or profile.get("platform") != platform:
        raise ValueError(f"Invalid or unavailable export profile: {platform}")
    return profile


def _export_paths(product, profile):
    product_root = _product_root(product)
    configured = profile.get("output", {}).get("directory", "")
    relative = configured.format(product=product).strip("/")
    export_dir = (PROJECT_ROOT / relative).resolve()
    expected_root = (product_root / "design" / "exports").resolve()
    try:
        export_dir.relative_to(expected_root)
    except ValueError as exc:
        raise ValueError("Export profile output must remain in the current product") from exc
    manifest_name = profile.get("output", {}).get("manifest_name", "export_manifest.json")
    if Path(manifest_name).name != manifest_name:
        raise ValueError("Invalid export manifest filename")
    return export_dir, export_dir / manifest_name


def load_export_manifest(product, platform="1688"):
    profile = load_export_profile(platform)
    _, manifest_path = _export_paths(product, profile)
    return _load_json(manifest_path, {})


def _planned_image_types(delivery):
    strategy = delivery.get("set_strategy")
    if not isinstance(strategy, dict):
        return set()
    return {
        item.get("image_type")
        for item in strategy.get("applicable", [])
        if item.get("image_type") and item.get("applicable")
        and item.get("selected_for_plan", True)
    }


def _validate_image(item, product):
    errors = []
    source_value = item.get("source_image", "")
    if not source_value:
        return None, ["source master path is missing"]
    try:
        source = _absolute(source_value)
        source.relative_to((_product_root(product) / "design" / "generated").resolve())
    except ValueError:
        return None, ["source master is outside the current product generated directory"]
    if item.get("eligible") is not True:
        errors.append("selected image is not eligible")
    technical = item.get("technical") if isinstance(item.get("technical"), dict) else {}
    if technical.get("readable") is not True:
        errors.append("technical metadata is not readable")
    if not source.is_file():
        errors.append("source master does not exist")
        return source, errors
    expected_hash = technical.get("sha256", "")
    if not expected_hash:
        errors.append("source SHA-256 is missing")
    else:
        actual_hash = _sha256(source)
        if actual_hash != expected_hash:
            errors.append("source SHA-256 mismatch")
    return source, errors


def _empty_manifest(product, platform, profile, delivery_path, delivery, now):
    delivery_fingerprint = json_fingerprint(delivery) if delivery else ""
    return {
        "schema_version": SCHEMA_VERSION,
        "platform": platform,
        "profile_version": profile.get("profile_version", ""),
        "product": product,
        "export_id": make_export_id(
            platform, product, delivery_fingerprint, profile.get("profile_version", "")
        ),
        "created_at": now,
        "source_delivery_manifest": _relative(delivery_path),
        "source_delivery_fingerprint": delivery_fingerprint,
        "status": "incomplete",
        "files": [],
        "missing_required": [],
        "missing_recommended": [],
        "validation_errors": [],
        "warnings": [],
    }


def build_export(product, platform="1688", now=None):
    profile = load_export_profile(platform)
    product_root = _product_root(product)
    delivery_path = product_root / "design" / "delivery" / "delivery_manifest.json"
    delivery = _load_json(delivery_path, {})
    export_dir, export_manifest_path = _export_paths(product, profile)
    timestamp = now or datetime.now().isoformat()
    result = _empty_manifest(product, platform, profile, delivery_path, delivery, timestamp)
    selected_by_type = {
        item.get("image_type"): item
        for item in delivery.get("images", []) if item.get("image_type")
    }
    required = list(profile.get("required_images", []))
    recommended = list(profile.get("recommended_images", []))
    planned_types = _planned_image_types(delivery)
    relevant_recommended = (
        [name for name in recommended if name in planned_types]
        if planned_types else recommended
    )
    result["missing_required"] = [name for name in required if name not in selected_by_type]
    result["missing_recommended"] = [
        name for name in relevant_recommended if name not in selected_by_type
    ]

    delivery_ready = (
        delivery.get("status") == profile.get("input_requirements", {}).get("delivery_status", "ready")
        and delivery.get("completeness", {}).get("delivery_ready") is True
    )
    validated = {}
    invalid_by_type = {}
    for image_type, item in selected_by_type.items():
        source, errors = _validate_image(item, product)
        if errors:
            invalid_by_type[image_type] = errors
        else:
            validated[image_type] = (item, source)
    for image_type in required:
        if image_type in invalid_by_type and image_type not in result["missing_required"]:
            result["missing_required"].append(image_type)
    for image_type in relevant_recommended:
        if image_type in invalid_by_type and image_type not in result["missing_recommended"]:
            result["missing_recommended"].append(image_type)

    if not delivery_ready:
        result["validation_errors"].append("delivery manifest is not ready")
    result["validation_errors"].extend(
        f"missing required image: {image_type}"
        for image_type in result["missing_required"]
    )
    result["warnings"].extend(
        f"missing recommended image: {image_type}"
        for image_type in result["missing_recommended"]
    )

    if not delivery_ready or result["missing_required"]:
        result["status"] = "incomplete"
        _atomic_write(export_manifest_path, result)
        return result

    order = list(profile.get("recommended_order", []))
    order_index = {name: index for index, name in enumerate(order)}
    export_items = sorted(
        validated.items(), key=lambda pair: (order_index.get(pair[0], len(order)), pair[0])
    )
    filename_pattern = profile.get("output", {}).get(
        "filename_pattern", "{order:02d}_{image_type}_{version}.{ext}"
    )
    files = []
    copy_failed = False
    for sequence, (image_type, (item, source)) in enumerate(export_items, 1):
        extension = source.suffix.lower().lstrip(".") or "png"
        filename = filename_pattern.format(
            order=sequence,
            image_type=image_type,
            version=item.get("version", ""),
            ext=extension,
        )
        if Path(filename).name != filename:
            raise ValueError("Invalid export filename generated by profile")
        destination = export_dir / filename
        record = {
            "image_type": image_type,
            "order": sequence,
            "source_master": _relative(source),
            "source_sha256": item.get("technical", {}).get("sha256", ""),
            "export_path": _relative(destination),
            "export_sha256": "",
            "operation": "copy",
            "status": "failed",
            "error": "",
        }
        try:
            _atomic_copy(source, destination)
            record["export_sha256"] = _sha256(destination)
            record["status"] = "success"
        except OSError as exc:
            copy_failed = True
            record["error"] = str(exc)
            result["validation_errors"].append(
                f"export copy failed for {image_type}: {exc}"
            )
        files.append(record)
    result["files"] = files
    result["status"] = "failed" if copy_failed else "ready"
    _atomic_write(export_manifest_path, result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("--platform", default="1688")
    args = parser.parse_args()
    print(json.dumps(build_export(args.product, args.platform), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
