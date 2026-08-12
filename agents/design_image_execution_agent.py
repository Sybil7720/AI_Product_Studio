import argparse
import hashlib
import io
import json
import re
import secrets
import time
from datetime import datetime
from pathlib import Path

from PIL import Image

from .design_brief_agent import _product_root
from .design_image_provider.provider_loader import get_provider
from .design_fidelity_agent import validate_fidelity
from .design_content_guard_agent import validate_content
from .design_shortlist_agent import build_shortlist
from .error_utils import safe_stored_error
from .product_context import get_product, set_product
from .paths import DESIGN_ROOT


SCHEMA_VERSION = "2.0"
MAX_TASKS_PER_RUN = 2
MAX_CANDIDATES = 3
MAX_GEMINI_IMAGES_WITHOUT_CONFIRMATION = 4
MAX_REFERENCES = 3
IMAGE_SIZES = {"1K", "2K"}
ASPECT_RATIOS = {
    "1:1", "1:4", "1:8", "2:3", "3:2", "3:4", "4:1", "4:3",
    "4:5", "5:4", "8:1", "9:16", "16:9", "21:9",
}


def _load_json(path):
    if not path.exists():
        raise FileNotFoundError(f"Missing Design Image input: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid JSON object: {path}")
    return data


def _write_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def _safe_type(value):
    value = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(value or "image")).strip("_").lower()
    return value or "image"


def _next_version(generated_dir, image_type):
    prefix = _safe_type(image_type)
    versions = []
    for path in generated_dir.glob(f"{prefix}_v*.*"):
        match = re.fullmatch(rf"{re.escape(prefix)}_v(\d{{3}})\.(?:png|json)", path.name)
        if match:
            versions.append(int(match.group(1)))
    return max(versions, default=0) + 1


def _template_image(template_id):
    directory = DESIGN_ROOT / "templates" / template_id / "originals"
    if not directory.is_dir():
        return None
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            return path.resolve()
    return None


def _product_image(product_root, task):
    path = Path(task.get("source_product_image", ""))
    if not path.is_absolute():
        path = path.resolve()
    try:
        path.relative_to(product_root)
    except ValueError as exc:
        raise ValueError("Source product image is outside the current product") from exc
    if not path.is_file():
        raise FileNotFoundError(f"Missing source product image: {path}")
    return path


def _reference_images(product_root, brief, task):
    details = brief.get("references", {}).get("visual_summaries", {})
    reference_root = (product_root / "references").resolve()
    loaded = []
    used_ids = []
    skipped_ids = []
    for reference_id in task.get("reference_ids_used", [])[:MAX_REFERENCES]:
        raw = details.get(reference_id, {}).get("local_image", "")
        path = Path(raw) if raw else None
        if path and not path.is_absolute():
            path = path.resolve()
        try:
            if not path:
                raise ValueError("missing path")
            path.relative_to(reference_root)
            if not path.is_file():
                raise FileNotFoundError(path)
        except (ValueError, FileNotFoundError):
            skipped_ids.append(reference_id)
            continue
        loaded.append(path)
        used_ids.append(reference_id)
    return loaded, used_ids, skipped_ids


def _retryable(exc):
    code = getattr(exc, "code", None)
    if code in {429, 503}:
        return True
    text = str(exc).upper()
    return text.startswith("429 ") or text.startswith("503 ")


def _png_bytes(image_bytes, mime_type):
    if mime_type == "image/png" and image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return image_bytes
    with Image.open(io.BytesIO(image_bytes)) as image:
        output = io.BytesIO()
        image.convert("RGBA" if "A" in image.getbands() else "RGB").save(output, format="PNG")
        return output.getvalue()


def _status_path(product_root):
    return product_root / "design" / "generation_status.json"


def _update_status(product_root, product, task_id, status, **values):
    path = _status_path(product_root)
    current = _load_json(path) if path.exists() else {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "tasks": {},
    }
    current.setdefault("tasks", {})[task_id] = {
        **current.get("tasks", {}).get(task_id, {}),
        "status": status,
        **values,
    }
    current["updated_at"] = datetime.now().isoformat()
    _write_json(path, current)
    return current


def _base_metadata(
    product, task, brief, version, image_size, provider_name,
    generation_batch_id="", candidate_index=1, candidate_count=1,
):
    return {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "task_id": task.get("task_id", ""),
        "image_type": task.get("image_type", ""),
        "version": version,
        "design_mode": brief.get("design_mode", ""),
        "operation": task.get("operation", "edit"),
        "provider": provider_name,
        "model": "",
        "provider_mime_type": "",
        "output_mime_type": "image/png",
        "image_size": image_size,
        "aspect_ratio": task.get("canvas_ratio") if task.get("canvas_ratio") in ASPECT_RATIOS else "1:1",
        "created_at": datetime.now().isoformat(),
        "source_product_image": task.get("source_product_image", ""),
        "template_id": brief.get("template", {}).get("template_id", ""),
        "template_fallback_used": False,
        "reference_ids": [],
        "skipped_reference_ids": [],
        "generation_prompt": task.get("generation_prompt", ""),
        "edit_instructions": task.get("edit_instructions", []),
        "negative_constraints": task.get("negative_constraints", []),
        "input_image_count": 0,
        "input_roles": [],
        "output_image": "",
        "status": "waiting",
        "error": "",
        "generation_status": "waiting",
        "generation_error": "",
        "fidelity_status": "not_run",
        "fidelity_error": "",
        "content_status": "not_run",
        "content_error": "",
        "generation_batch_id": generation_batch_id,
        "candidate_index": candidate_index,
        "candidate_count": candidate_count,
        "preference_adjustment_ids": task.get("preference_adjustment_ids", []),
        "user_rating": "",
    }


def execute_task(
    product, task, brief, provider_name=None, image_size="1K", provider=None,
    sleep=time.sleep, generation_batch_id="", candidate_index=1, candidate_count=1,
):
    if image_size not in IMAGE_SIZES:
        raise ValueError(f"Unsupported image size: {image_size}")
    product_root = _product_root(product)
    design_dir = product_root / "design"
    generated_dir = design_dir / "generated"
    generated_dir.mkdir(parents=True, exist_ok=True)
    image_type = _safe_type(task.get("image_type"))
    version_number = _next_version(generated_dir, image_type)
    version = f"v{version_number:03d}"
    image_path = generated_dir / f"{image_type}_{version}.png"
    metadata_path = generated_dir / f"{image_type}_{version}.json"
    resolved_provider_name, create_image = (
        (provider_name or "injected", provider) if provider else get_provider(provider_name)
    )
    metadata = _base_metadata(
        product, task, brief, version, image_size, resolved_provider_name,
        generation_batch_id, candidate_index, candidate_count,
    )
    started_at = datetime.now().isoformat()
    metadata["status"] = "running"
    metadata["generation_status"] = "running"
    _write_json(metadata_path, metadata)
    _update_status(
        product_root, product, task["task_id"], "running",
        started_at=started_at, ended_at="", output="", error="",
    )
    attempts = 0
    try:
        product_image = _product_image(product_root, task)
        template_id = brief.get("template", {}).get("template_id", "")
        template_image = _template_image(template_id)
        if template_image is None:
            if brief.get("design_mode") == "template_strict":
                raise FileNotFoundError("Template image is required for template_strict mode")
            metadata["template_fallback_used"] = True
        reference_images, used_ids, skipped_ids = _reference_images(product_root, brief, task)
        metadata["reference_ids"] = used_ids
        metadata["skipped_reference_ids"] = skipped_ids
        roles = ["product"]
        if template_image:
            roles.append("template")
        roles.extend(["reference"] * len(reference_images))
        metadata["input_roles"] = roles
        metadata["input_image_count"] = len(roles)

        while True:
            try:
                result = create_image(
                    operation=task.get("operation", "edit"),
                    task=task,
                    product_image=product_image,
                    template_image=template_image,
                    reference_images=reference_images,
                    image_size=image_size,
                    aspect_ratio=metadata["aspect_ratio"],
                )
                break
            except Exception as exc:
                if attempts == 0 and _retryable(exc):
                    attempts += 1
                    sleep(2)
                    continue
                raise
        image_bytes = result.get("image_bytes")
        if not isinstance(image_bytes, bytes) or not image_bytes:
            raise RuntimeError("Design Image Provider returned no image bytes")
        provider_mime_type = result.get("mime_type", "")
        image_bytes = _png_bytes(image_bytes, provider_mime_type)
        temporary_image = image_path.with_suffix(".png.tmp")
        temporary_image.write_bytes(image_bytes)
        temporary_image.replace(image_path)
        metadata.update(
            {
                "provider": result.get("provider", resolved_provider_name),
                "model": result.get("model", ""),
                "provider_mime_type": provider_mime_type,
                "output_mime_type": "image/png",
                "output_image": str(image_path),
                "status": "success",
                "error": "",
                "generation_status": "success",
                "generation_error": "",
                "retry_count": attempts,
            }
        )
        _write_json(metadata_path, metadata)
        _update_status(
            product_root, product, task["task_id"], "success",
            started_at=started_at, ended_at=datetime.now().isoformat(),
            output=str(image_path), error="",
        )
    except Exception as exc:
        metadata.update(
            {
                "status": "failed",
                "error": safe_stored_error(exc, provider=resolved_provider_name),
                "generation_status": "failed",
                "generation_error": safe_stored_error(exc, provider=resolved_provider_name),
                "output_image": "",
                "retry_count": attempts,
            }
        )
        _write_json(metadata_path, metadata)
        _update_status(
            product_root, product, task["task_id"], "failed",
            started_at=started_at, ended_at=datetime.now().isoformat(),
            output="", error=safe_stored_error(exc, provider=resolved_provider_name),
        )
    return metadata


def _new_batch_id(product, task_ids):
    seed = "|".join(
        [product, *task_ids, datetime.now().isoformat(), secrets.token_hex(8)]
    )
    return "batch_" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:24]


def _batch_status(product_root, product, batch_id, data):
    path = _status_path(product_root)
    current = _load_json(path) if path.exists() else {
        "schema_version": SCHEMA_VERSION, "product": product, "tasks": {},
    }
    current.setdefault("batches", {})[batch_id] = data
    current["updated_at"] = datetime.now().isoformat()
    _write_json(path, current)


def _guard_candidate(product, metadata, fidelity_validator, content_validator):
    if metadata.get("generation_status") != "success":
        return metadata
    image_path = metadata.get("output_image", "")
    metadata_path = Path(image_path).with_suffix(".json")
    stem = Path(image_path).stem
    generated_dir = Path(image_path).parent
    guard_specs = (
        ("fidelity", fidelity_validator, "fidelity_status", "fidelity_score"),
        ("content", content_validator, "content_status", "content_score"),
    )
    for name, validator, status_key, score_key in guard_specs:
        try:
            report = validator(product, image_path)
            if not isinstance(report, dict):
                raise ValueError(f"{name.title()} validator returned no structured report")
            report_path = generated_dir / f"{stem}_{name}.json"
            if not report_path.exists():
                _write_json(report_path, report)
            metadata = _load_json(metadata_path)
            report_status = report.get(status_key, report.get("status", "warning"))
            metadata[status_key] = report_status
            metadata[score_key] = report.get("score")
            metadata[f"{name}_report"] = str(report_path)
            metadata[f"{name}_error"] = ""
            _write_json(metadata_path, metadata)
        except Exception as exc:
            metadata = _load_json(metadata_path)
            metadata[status_key] = "validation_failed"
            metadata[f"{name}_error"] = safe_stored_error(exc, provider="gemini")
            _write_json(metadata_path, metadata)
    return _load_json(metadata_path)


def execute_selected_tasks(
    product, task_ids, provider_name=None, image_size="1K", provider=None,
    sleep=time.sleep, candidate_count=2, generation_batch_id=None,
    confirm_high_cost=False, fidelity_validator=validate_fidelity,
    content_validator=validate_content, shortlist_builder=build_shortlist,
):
    if not task_ids:
        raise ValueError("Select at least one Design Image task")
    if len(task_ids) > MAX_TASKS_PER_RUN:
        raise ValueError(f"At most {MAX_TASKS_PER_RUN} tasks may run at once")
    if candidate_count not in {1, 2, 3}:
        raise ValueError("candidate_count must be 1, 2, or 3")
    resolved_provider_name = provider_name
    if not resolved_provider_name:
        resolved_provider_name = "injected" if provider else get_provider()[0]
    total_images = len(task_ids) * candidate_count
    if (
        resolved_provider_name == "gemini"
        and total_images > MAX_GEMINI_IMAGES_WITHOUT_CONFIRMATION
        and not confirm_high_cost
    ):
        raise ValueError(
            f"Gemini request would generate {total_images} images; confirm_high_cost=True is required"
        )
    product_root = _product_root(product)
    plan = _load_json(product_root / "design" / "generation_plan.json")
    brief = _load_json(product_root / "design" / "design_brief.json")
    if plan.get("product") != product or brief.get("product") != product:
        raise ValueError("Design execution inputs do not belong to the current product")
    by_id = {task.get("task_id"): task for task in plan.get("tasks", [])}
    unknown = [task_id for task_id in task_ids if task_id not in by_id]
    if unknown:
        raise ValueError(f"Unknown Design Image task(s): {unknown}")
    batch_id = generation_batch_id or _new_batch_id(product, task_ids)
    batch = {
        "started_at": datetime.now().isoformat(),
        "ended_at": "",
        "requested_candidates": candidate_count,
        "total_requested_images": total_images,
        "provider": resolved_provider_name,
        "status": "running",
        "tasks": {
            task_id: {"status": "waiting", "candidates": []} for task_id in task_ids
        },
    }
    _batch_status(product_root, product, batch_id, batch)
    for task_id in task_ids:
        _update_status(
            product_root, product, task_id, "waiting",
            started_at="", ended_at="", output="", error="",
        )
    results = []
    for task_id in task_ids:
        batch["tasks"][task_id]["status"] = "running"
        _batch_status(product_root, product, batch_id, batch)
        for candidate_index in range(1, candidate_count + 1):
            metadata = execute_task(
                product, by_id[task_id], brief, provider_name, image_size, provider, sleep,
                batch_id, candidate_index, candidate_count,
            )
            metadata = _guard_candidate(
                product, metadata, fidelity_validator, content_validator
            )
            results.append(metadata)
            batch["tasks"][task_id]["candidates"].append(
                {
                    "candidate_index": candidate_index,
                    "version": metadata.get("version", ""),
                    "generation_status": metadata.get("generation_status", "failed"),
                    "fidelity_status": metadata.get("fidelity_status", "not_run"),
                    "content_status": metadata.get("content_status", "not_run"),
                    "output": metadata.get("output_image", ""),
                    "generation_error": metadata.get("generation_error", ""),
                    "fidelity_error": metadata.get("fidelity_error", ""),
                    "content_error": metadata.get("content_error", ""),
                }
            )
            _batch_status(product_root, product, batch_id, batch)
        candidates = batch["tasks"][task_id]["candidates"]
        if all(item["generation_status"] == "failed" for item in candidates):
            task_status = "failed"
        elif any(
            item["generation_status"] == "failed"
            or item["fidelity_status"] in {"failed", "validation_failed"}
            or item["content_status"] in {"failed", "validation_failed"}
            for item in candidates
        ):
            task_status = "completed_with_errors"
        else:
            task_status = "completed"
        batch["tasks"][task_id]["status"] = task_status
    statuses = [item["status"] for item in batch["tasks"].values()]
    batch["status"] = (
        "failed" if all(value == "failed" for value in statuses)
        else "completed_with_errors" if any(value != "completed" for value in statuses)
        else "completed"
    )
    batch["ended_at"] = datetime.now().isoformat()
    try:
        shortlist_builder(product)
        batch["shortlist_status"] = "success"
        batch["shortlist_error"] = ""
    except Exception as exc:
        batch["shortlist_status"] = "failed"
        batch["shortlist_error"] = safe_stored_error(exc)
    _batch_status(product_root, product, batch_id, batch)
    return results


def update_user_rating(product, metadata_file, rating):
    if rating not in {"keep", "reject"}:
        raise ValueError("Rating must be keep or reject")
    generated_dir = (_product_root(product) / "design" / "generated").resolve()
    path = (generated_dir / metadata_file).resolve()
    try:
        path.relative_to(generated_dir)
    except ValueError as exc:
        raise ValueError("Invalid Design Image metadata path") from exc
    metadata = _load_json(path)
    if metadata.get("product") != product:
        raise ValueError("Metadata belongs to another product")
    metadata["user_rating"] = rating
    metadata["rated_at"] = datetime.now().isoformat()
    _write_json(path, metadata)
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product", nargs="?", default=get_product())
    parser.add_argument("task_id")
    parser.add_argument("--provider", choices=["mock", "gemini"])
    parser.add_argument("--image-size", choices=sorted(IMAGE_SIZES), default="1K")
    parser.add_argument("--candidate-count", type=int, choices=[1, 2, 3], default=2)
    parser.add_argument("--confirm-high-cost", action="store_true")
    args = parser.parse_args()
    set_product(args.product)
    results = execute_selected_tasks(
        args.product, [args.task_id], args.provider, args.image_size,
        candidate_count=args.candidate_count,
        confirm_high_cost=args.confirm_high_cost,
    )
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
