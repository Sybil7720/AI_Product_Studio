import argparse
import json
from datetime import datetime
from pathlib import Path

from .design_brief_agent import _product_root
from .design_content_guard_agent import validate_content
from .design_fidelity_agent import validate_fidelity
from .design_shortlist_agent import build_shortlist


SCHEMA_VERSION = "2.0"
GUARDS = {"fidelity", "content"}
UNAVAILABLE_STATUSES = {"validation_failed", "not_run", "missing", ""}
DIFFERENCE_FIELDS = {
    "fidelity": (
        "added_components", "missing_components",
        "duplicated_components", "altered_components",
    ),
    "content": (
        "unsupported_claims", "foreign_product_terms",
        "brand_or_model_leakage", "reference_text_leakage",
    ),
}


def _load_json(path, default=None):
    if not path.exists():
        return {} if default is None else default
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return data


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def _write_bytes(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


def _generated_root(product):
    return (_product_root(product) / "design" / "generated").resolve()


def _resolve_image(product, image_path):
    generated_root = _generated_root(product)
    path = Path(image_path)
    if not path.is_absolute():
        path = path.resolve() if path.exists() else generated_root / path
    path = path.resolve()
    try:
        path.relative_to(generated_root)
    except ValueError as exc:
        raise ValueError("Generated image is outside the current product") from exc
    return path


def _paths(product, image_path, guard):
    if guard not in GUARDS:
        raise ValueError("guard must be fidelity or content")
    image = _resolve_image(product, image_path)
    return image, image.with_suffix(".json"), image.parent / f"{image.stem}_{guard}.json"


def _valid_sidecar(path, guard):
    report = _load_json(path)
    return report if report.get(f"{guard}_status") in {"pass", "warning", "failed"} else {}


def _actual_failure(metadata, report, guard):
    if metadata.get(f"{guard}_status") != "failed":
        return False
    return any(report.get(field) for field in DIFFERENCE_FIELDS[guard])


def _attempts(metadata, report_path, guard):
    validation = metadata.get(f"{guard}_validation")
    if isinstance(validation, dict) and isinstance(validation.get("attempts"), int):
        return validation["attempts"]
    status = metadata.get(f"{guard}_status", "not_run")
    has_history = (
        status not in {"", "not_run"}
        or bool(metadata.get(f"{guard}_report"))
        or bool(metadata.get(f"{guard}_error"))
        or report_path.exists()
    )
    return 1 if has_history else 0


def _eligibility(product, image_path, guard):
    image, metadata_path, report_path = _paths(product, image_path, guard)
    metadata = _load_json(metadata_path)
    report = _valid_sidecar(report_path, guard)
    reason = ""
    eligible = True
    if metadata.get("product") != product:
        eligible, reason = False, "metadata belongs to another product"
    elif metadata.get("generation_status", metadata.get("status")) != "success":
        eligible, reason = False, "generation did not succeed"
    elif not image.is_file():
        eligible, reason = False, "generated image is missing"
    elif _actual_failure(metadata, report, guard):
        eligible, reason = False, "actual quality failure; regenerate or review"
    else:
        status = metadata.get(f"{guard}_status", "not_run")
        if status not in UNAVAILABLE_STATUSES and report:
            eligible, reason = False, "validation is already available"
    return {
        "guard": guard,
        "eligible": eligible,
        "reason": reason,
        "image": str(image),
        "metadata": str(metadata_path),
        "sidecar": str(report_path),
        "status": metadata.get(f"{guard}_status", "not_run"),
        "attempts": _attempts(metadata, report_path, guard),
    }


def _metadata_files(product, batch_id=None):
    generated_root = _generated_root(product)
    files = sorted(
        path for path in generated_root.glob("*_v*.json")
        if not path.name.endswith(("_fidelity.json", "_content.json"))
    )
    if batch_id is None:
        return files
    return [path for path in files if _load_json(path).get("generation_batch_id") == batch_id]


def get_retry_plan(product, image_path=None, batch_id=None):
    if bool(image_path) == bool(batch_id):
        raise ValueError("Provide exactly one of image_path or batch_id")
    missing_outputs = []
    if image_path:
        images = [_resolve_image(product, image_path)]
    else:
        images = []
        for metadata_path in _metadata_files(product, batch_id):
            metadata = _load_json(metadata_path)
            output = metadata.get("output_image", "")
            if output:
                images.append(Path(output))
            else:
                for guard in ("fidelity", "content"):
                    missing_outputs.append({
                        "guard": guard,
                        "eligible": False,
                        "reason": "generation did not succeed",
                        "image": "",
                        "metadata": str(metadata_path),
                        "sidecar": "",
                        "status": metadata.get(f"{guard}_status", "not_run"),
                        "attempts": 0,
                    })
    items = []
    blocked = list(missing_outputs)
    for image in images:
        for guard in ("fidelity", "content"):
            state = _eligibility(product, image, guard)
            (items if state["eligible"] else blocked).append(state)
    fidelity_requests = sum(item["guard"] == "fidelity" for item in items)
    content_requests = sum(item["guard"] == "content" for item in items)
    return {
        "product": product,
        "batch_id": batch_id or "",
        "fidelity_requests": fidelity_requests,
        "content_requests": content_requests,
        "total_requests": fidelity_requests + content_requests,
        "image_requests": 0,
        "items": items,
        "blocked_items": blocked,
    }


def _retry_once(product, image_path, guard, validator):
    state = _eligibility(product, image_path, guard)
    if not state["eligible"]:
        return {**state, "result": "skipped"}
    image = Path(state["image"])
    metadata_path = Path(state["metadata"])
    sidecar_path = Path(state["sidecar"])
    before_metadata = _load_json(metadata_path)
    before_sidecar = sidecar_path.read_bytes() if sidecar_path.exists() else None
    prior_report = _valid_sidecar(sidecar_path, guard)
    attempts = state["attempts"] + 1
    attempted_at = datetime.now().isoformat()
    try:
        report = validator(product, image)
        if not isinstance(report, dict) or report.get(f"{guard}_status") not in {
            "pass", "warning", "failed",
        }:
            raise ValueError(f"{guard.title()} validator returned no valid report")
        if not _valid_sidecar(sidecar_path, guard):
            _write_json(sidecar_path, report)
        metadata = _load_json(metadata_path)
        validation = metadata.get(f"{guard}_validation")
        validation = dict(validation) if isinstance(validation, dict) else {}
        validation.update({
            "status": report[f"{guard}_status"],
            "attempts": attempts,
            "last_attempt_at": attempted_at,
            "last_error": "",
        })
        metadata[f"{guard}_validation"] = validation
        metadata[f"{guard}_status"] = report[f"{guard}_status"]
        metadata[f"{guard}_score"] = report.get("score")
        metadata[f"{guard}_report"] = str(sidecar_path)
        metadata[f"{guard}_error"] = ""
        _write_json(metadata_path, metadata)
        return {**state, "result": "success", "status": report[f"{guard}_status"], "attempts": attempts}
    except Exception as exc:
        if before_sidecar is None:
            sidecar_path.unlink(missing_ok=True)
        elif not sidecar_path.exists() or sidecar_path.read_bytes() != before_sidecar:
            _write_bytes(sidecar_path, before_sidecar)
        metadata = _load_json(metadata_path) if metadata_path.exists() else dict(before_metadata)
        if prior_report:
            for key in (
                f"{guard}_status", f"{guard}_score", f"{guard}_report",
                f"{guard}_validation",
            ):
                if key in before_metadata:
                    metadata[key] = before_metadata[key]
        else:
            metadata[f"{guard}_status"] = "validation_failed"
        validation = metadata.get(f"{guard}_validation")
        validation = dict(validation) if isinstance(validation, dict) else {}
        validation.update({
            "status": metadata.get(f"{guard}_status", "validation_failed"),
            "attempts": attempts,
            "last_attempt_at": attempted_at,
            "last_error": str(exc),
        })
        metadata[f"{guard}_validation"] = validation
        metadata[f"{guard}_error"] = str(exc)
        _write_json(metadata_path, metadata)
        return {**state, "result": "failed", "error": str(exc), "attempts": attempts}


def _validation_at(metadata, guard):
    value = metadata.get(f"{guard}_validation")
    return value.get("last_attempt_at", "") if isinstance(value, dict) else ""


def _sync_generation_status(product, batch_ids):
    status_path = _product_root(product) / "design" / "generation_status.json"
    status = _load_json(status_path, {
        "schema_version": SCHEMA_VERSION, "product": product, "tasks": {}, "batches": {},
    })
    batches = status.setdefault("batches", {})
    for batch_id in batch_ids:
        batch = batches.get(batch_id)
        if not isinstance(batch, dict):
            continue
        metadata_by_key = {}
        for path in _metadata_files(product, batch_id):
            metadata = _load_json(path)
            metadata_by_key[(metadata.get("task_id"), metadata.get("candidate_index"))] = metadata
        for task_id, task in batch.get("tasks", {}).items():
            candidates = task.get("candidates", [])
            for candidate in candidates:
                metadata = metadata_by_key.get((task_id, candidate.get("candidate_index")))
                if not metadata:
                    continue
                fidelity_validation = metadata.get("fidelity_validation") or {}
                content_validation = metadata.get("content_validation") or {}
                image_path = Path(metadata.get("output_image", ""))
                candidate.update({
                    "fidelity_status": metadata.get("fidelity_status", "not_run"),
                    "content_status": metadata.get("content_status", "not_run"),
                    "fidelity_error": metadata.get("fidelity_error", ""),
                    "content_error": metadata.get("content_error", ""),
                    "fidelity_attempts": fidelity_validation.get(
                        "attempts", _attempts(
                            metadata, image_path.parent / f"{image_path.stem}_fidelity.json",
                            "fidelity",
                        ),
                    ),
                    "content_attempts": content_validation.get(
                        "attempts", _attempts(
                            metadata, image_path.parent / f"{image_path.stem}_content.json",
                            "content",
                        ),
                    ),
                    "last_validation_at": max(
                        _validation_at(metadata, "fidelity"),
                        _validation_at(metadata, "content"),
                    ),
                })
            if candidates and all(item.get("generation_status") == "failed" for item in candidates):
                task["status"] = "failed"
            elif any(
                item.get("generation_status") == "failed"
                or item.get("fidelity_status") in {"failed", "validation_failed", "not_run"}
                or item.get("content_status") in {"failed", "validation_failed", "not_run"}
                for item in candidates
            ):
                task["status"] = "completed_with_errors"
            else:
                task["status"] = "completed"
        task_statuses = [item.get("status") for item in batch.get("tasks", {}).values()]
        batch["status"] = (
            "failed" if task_statuses and all(value == "failed" for value in task_statuses)
            else "completed_with_errors" if any(value != "completed" for value in task_statuses)
            else "completed"
        )
    status["updated_at"] = datetime.now().isoformat()
    _write_json(status_path, status)


def _run_plan(product, plan, validators, shortlist_builder, sync_status=True):
    results = []
    for item in plan["items"]:
        results.append(_retry_once(product, item["image"], item["guard"], validators[item["guard"]]))
    batch_ids = {
        _load_json(Path(item["metadata"])).get("generation_batch_id")
        for item in plan["items"]
    }
    batch_ids.discard(None)
    batch_ids.discard("")
    if sync_status and batch_ids:
        _sync_generation_status(product, batch_ids)
    shortlist_builder(product)
    return {**plan, "results": results}


def retry_validation(
    product, image_path, guard, validator=None, shortlist_builder=build_shortlist,
):
    if guard not in GUARDS:
        raise ValueError("guard must be fidelity or content")
    plan = get_retry_plan(product, image_path=image_path)
    plan["items"] = [item for item in plan["items"] if item["guard"] == guard]
    plan["fidelity_requests"] = sum(item["guard"] == "fidelity" for item in plan["items"])
    plan["content_requests"] = sum(item["guard"] == "content" for item in plan["items"])
    plan["total_requests"] = len(plan["items"])
    validators = {
        "fidelity": validator or validate_fidelity,
        "content": validator or validate_content,
    }
    return _run_plan(product, plan, validators, shortlist_builder)


def retry_missing_validations(
    product, image_path, fidelity_validator=validate_fidelity,
    content_validator=validate_content, shortlist_builder=build_shortlist,
):
    plan = get_retry_plan(product, image_path=image_path)
    return _run_plan(product, plan, {
        "fidelity": fidelity_validator, "content": content_validator,
    }, shortlist_builder)


def retry_batch_missing_validations(
    product, batch_id, fidelity_validator=validate_fidelity,
    content_validator=validate_content, shortlist_builder=build_shortlist,
):
    plan = get_retry_plan(product, batch_id=batch_id)
    return _run_plan(product, plan, {
        "fidelity": fidelity_validator, "content": content_validator,
    }, shortlist_builder)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("--image")
    parser.add_argument("--batch-id")
    parser.add_argument("--guard", choices=sorted(GUARDS))
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    if args.plan:
        result = get_retry_plan(args.product, args.image, args.batch_id)
    elif args.guard:
        if not args.image:
            parser.error("--guard requires --image")
        result = retry_validation(args.product, args.image, args.guard)
    elif args.batch_id:
        result = retry_batch_missing_validations(args.product, args.batch_id)
    elif args.image:
        result = retry_missing_validations(args.product, args.image)
    else:
        parser.error("provide --image or --batch-id")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
