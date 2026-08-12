"""Explicit, versioned execution for product-neutral optional video tasks."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

from .error_utils import safe_stored_error
from .paths import PRODUCT_ROOT, REPOSITORY_ROOT
from .video_execution_provider import get_provider, provider_availability


SCHEMA_VERSION = "2.0"


def _relative(path):
    return str(Path(path).resolve().relative_to(REPOSITORY_ROOT.resolve()))


def _load_json(path, default=None):
    if not path.is_file():
        return {} if default is None else default
    value = json.loads(path.read_text(encoding="utf-8"))
    return value


def _write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def _slug(value):
    clean = "".join(char.lower() if char.isalnum() else "_" for char in str(value or "video"))
    return "_".join(part for part in clean.split("_") if part) or "video"


def _paths(product):
    root = PRODUCT_ROOT / product
    return root, root / "generated" / "video_tasks.json", root / "video" / "generated"


def load_video_tasks(product):
    _, path, _ = _paths(product)
    data = _load_json(path)
    return data if data.get("product") == product else {}


def list_eligible_tasks(product):
    data = load_video_tasks(product)
    result = []
    for item in data.get("videos", []):
        if not isinstance(item, dict) or not item.get("name") or not str(item.get("prompt", "")).strip():
            continue
        result.append({**item, "task_id": item.get("task_id") or item["name"]})
    return result


def _next_version(output_dir, video_type):
    prefix = f"{_slug(video_type)}_v"
    versions = []
    for path in output_dir.glob(f"{prefix}[0-9][0-9][0-9].json"):
        try:
            versions.append(int(path.stem.rsplit("_v", 1)[1]))
        except (ValueError, IndexError):
            pass
    return f"v{max(versions, default=0) + 1:03d}"


def _plan_fingerprint(product):
    root, _, _ = _paths(product)
    paths = [root / "output" / "video" / "video_strategy.md", root / "output" / "video" / "ai_video_prompt.md"]
    payload = b"".join(path.read_bytes() for path in paths if path.is_file())
    return hashlib.sha256(payload).hexdigest() if payload else ""


def execute_video_task(product, task_id, *, provider_name="mock", timeout_seconds=120):
    tasks = {item["task_id"]: item for item in list_eligible_tasks(product)}
    if task_id not in tasks:
        raise ValueError("Unknown or ineligible video task")
    availability = provider_availability(provider_name, check_runtime=True)
    if not availability.get("available"):
        raise RuntimeError(f"Video provider unavailable: {availability.get('status', 'unavailable')}")
    task = tasks[task_id]
    _, source_tasks, output_dir = _paths(product)
    video_type = _slug(task.get("type") or task_id)
    version = _next_version(output_dir, video_type)
    stem = f"{video_type}_{version}"
    output = output_dir / f"{stem}.mp4"
    metadata_path = output_dir / f"{stem}.json"
    now = datetime.now().isoformat()
    metadata = {
        "schema_version": SCHEMA_VERSION, "product": product,
        "video_type": video_type, "task_id": task_id, "version": version,
        "provider": provider_name, "model": availability.get("model", ""),
        "output_kind": "mock" if provider_name == "mock" else "real",
        "status": "running", "output": "", "request_count": 0,
        "download_request_count": 0, "retry_count": 0, "request_id": "",
        "source_plan": _relative(source_tasks),
        "source_plan_fingerprint": _plan_fingerprint(product),
        "source_status": "ready_for_manual_review",
        "quality_status": "not_evaluated", "duration_verified": False,
        "user_rating": "", "rated_at": "", "created_at": now, "error": "",
    }
    _write_json(metadata_path, metadata)
    try:
        result = get_provider(provider_name)(task["prompt"], output, timeout_seconds=timeout_seconds)
        metadata.update({key: result.get(key, metadata.get(key)) for key in (
            "provider", "model", "output_kind", "status", "request_count",
            "download_request_count", "retry_count", "request_id", "error",
        )})
        if result.get("status") == "success" and output.is_file() and output.stat().st_size > 0:
            metadata["output"] = _relative(output)
            metadata["quality_status"] = "not_evaluated" if result.get("output_kind") == "mock" else "technical_pass"
        else:
            metadata["status"] = "failed"
            output.unlink(missing_ok=True)
    except Exception as exc:
        metadata["status"] = "failed"
        metadata["error"] = safe_stored_error(exc, provider=provider_name)
        output.unlink(missing_ok=True)
    _write_json(metadata_path, metadata)
    rebuild_generation_status(product)
    return metadata


def load_video_outputs(product):
    _, _, output_dir = _paths(product)
    outputs = []
    for path in sorted(output_dir.glob("*_v[0-9][0-9][0-9].json"), reverse=True):
        data = _load_json(path)
        if data.get("product") == product:
            outputs.append(data)
    return outputs


def rebuild_generation_status(product):
    _, _, output_dir = _paths(product)
    outputs = load_video_outputs(product)
    status = {
        "schema_version": SCHEMA_VERSION, "product": product,
        "status": "completed_with_errors" if any(item.get("status") == "failed" for item in outputs) else "completed" if outputs else "not_started",
        "outputs": [{"task_id": item.get("task_id"), "version": item.get("version"), "status": item.get("status"), "metadata": item.get("output", "").rsplit(".", 1)[0] + ".json" if item.get("output") else ""} for item in outputs],
        "updated_at": datetime.now().isoformat(),
    }
    _write_json(output_dir / "generation_status.json", status)
    return status


def rate_video(product, metadata_name, rating):
    if rating not in {"keep", "reject"}:
        raise ValueError("Rating must be keep or reject")
    _, _, output_dir = _paths(product)
    path = output_dir / Path(metadata_name).name
    data = _load_json(path)
    if not data or data.get("product") != product or path.parent != output_dir:
        raise ValueError("Video metadata does not belong to the current product")
    data["user_rating"] = rating
    data["rated_at"] = datetime.now().isoformat()
    _write_json(path, data)
    return data
