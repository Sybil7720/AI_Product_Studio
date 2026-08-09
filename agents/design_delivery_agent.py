import argparse
import hashlib
import json
import mimetypes
import os
from datetime import datetime
from pathlib import Path

from PIL import Image

from .design_brief_agent import _product_root


SCHEMA_VERSION = "2.0"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIDELITY_DIFFERENCES = (
    "added_components", "missing_components", "duplicated_components", "altered_components",
)
CONTENT_DIFFERENCES = (
    "unsupported_claims", "foreign_product_terms",
    "brand_or_model_leakage", "reference_text_leakage",
)
CRITICAL_FIDELITY = (
    "shape_preserved", "proportions_preserved", "visible_components_preserved",
)


def _load_json(path, default=None):
    if not path.exists():
        return {} if default is None else default
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return data


def _project_relative(path):
    path = Path(path)
    if not path.is_absolute():
        path = (PROJECT_ROOT / path).resolve()
    else:
        path = path.resolve()
    try:
        return path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError as exc:
        raise ValueError("Delivery paths must remain inside the project") from exc


def _absolute(path):
    path = Path(path)
    return path.resolve() if path.is_absolute() else (PROJECT_ROOT / path).resolve()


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


def _normalized(value):
    if isinstance(value, dict):
        return {
            key: _normalized(item) for key, item in sorted(value.items())
            if key not in {"created_at", "updated_at"}
        }
    if isinstance(value, list):
        return [_normalized(item) for item in value]
    return value


def _plan_meaning(plan):
    return {
        "product": plan.get("product"),
        "design_mode": plan.get("design_mode"),
        "image_set_strategy": plan.get("image_set_strategy"),
        "tasks": plan.get("tasks", []),
    }


def _plan_fingerprint(plan):
    payload = json.dumps(
        _normalized(_plan_meaning(plan)), ensure_ascii=False,
        sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _planned_tasks(plan):
    tasks = [task for task in plan.get("tasks", []) if task.get("image_type")]
    strategy = plan.get("image_set_strategy")
    if not isinstance(strategy, dict):
        return tasks
    selected = {
        item.get("image_type") for item in strategy.get("applicable", [])
        if item.get("applicable") and item.get("selected_for_plan", True)
    }
    if not selected:
        return tasks
    return [task for task in tasks if task.get("image_type") in selected]


def _metadata_files(product):
    generated = _product_root(product) / "design" / "generated"
    return sorted(
        path for path in generated.glob("*_v*.json")
        if not path.name.endswith(("_fidelity.json", "_content.json"))
    )


def _feedback_ratings():
    memory = _load_json(PROJECT_ROOT / "designs" / "memory" / "design_feedback.json", {})
    return {
        item.get("image_path"): item.get("user_rating", "")
        for item in memory.get("feedback", []) if item.get("image_path")
    }


def _shortlist_lookup(product):
    shortlist = _load_json(_product_root(product) / "design" / "shortlist.json", {})
    lookup = {}
    recommended = set()
    for batch in shortlist.get("batches", []):
        recommended_image = batch.get("recommended_candidate")
        if recommended_image:
            try:
                recommended.add(_project_relative(recommended_image))
            except ValueError:
                pass
        for item in batch.get("candidates", []):
            image = item.get("image")
            if image:
                try:
                    lookup[_project_relative(image)] = item
                except ValueError:
                    pass
    return lookup, recommended


def _candidate(product, metadata_path, feedback_ratings, shortlist_lookup, recommended):
    metadata = _load_json(metadata_path)
    output_value = metadata.get("output_image", "")
    output = _absolute(output_value) if output_value else metadata_path.with_suffix(".png")
    image_path = _project_relative(output)
    fidelity_path = output.parent / f"{output.stem}_fidelity.json"
    content_path = output.parent / f"{output.stem}_content.json"
    fidelity = _load_json(fidelity_path, {})
    content = _load_json(content_path, {})
    reasons = []
    generated_dir = (_product_root(product) / "design" / "generated").resolve()
    try:
        output.resolve().relative_to(generated_dir)
    except ValueError:
        reasons.append("image outside current product generated directory")
    generation_status = metadata.get("generation_status", metadata.get("status", "failed"))
    if generation_status != "success":
        reasons.append("generation failed")
    if not output.is_file():
        reasons.append("image missing")
    fidelity_valid = fidelity.get("fidelity_status") in {"pass", "failed", "warning"}
    content_valid = content.get("content_status") in {"pass", "failed", "warning"}
    if not fidelity_valid:
        reasons.append("fidelity validation unavailable")
    else:
        if fidelity.get("fidelity_status") == "failed" or fidelity.get("fidelity_pass") is False:
            reasons.append("fidelity failed")
        for field in FIDELITY_DIFFERENCES:
            if fidelity.get(field):
                reasons.append(f"fidelity hard difference: {field}")
        for field in CRITICAL_FIDELITY:
            if fidelity.get(field) is False:
                reasons.append(f"critical structure not preserved: {field}")
    if not content_valid:
        reasons.append("content validation unavailable")
    else:
        if content.get("content_status") == "failed":
            reasons.append("content failed")
        for field in CONTENT_DIFFERENCES:
            if content.get(field):
                reasons.append(f"content hard pollution: {field}")
    rating = str(metadata.get("user_rating", "") or "").lower()
    feedback_rating = str(feedback_ratings.get(image_path, "") or "").lower()
    rating_conflict = bool(rating and feedback_rating and rating != feedback_rating)
    if rating == "reject" or feedback_rating == "reject":
        reasons.append("explicit user reject")
    if rating_conflict:
        reasons.append("rating conflict requiring review")
    shortlist = shortlist_lookup.get(image_path, {})
    eligible = not reasons
    return {
        "product": product,
        "image_type": metadata.get("image_type", output.stem.split("_v", 1)[0]),
        "task_id": metadata.get("task_id", ""),
        "image": image_path,
        "metadata": _project_relative(metadata_path),
        "version": metadata.get("version", ""),
        "generation_status": generation_status,
        "generated": generation_status == "success" and output.is_file(),
        "validated": fidelity_valid and content_valid,
        "eligible": eligible,
        "eligibility_reasons": reasons,
        "legacy": not bool(metadata.get("generation_batch_id")),
        "generation_batch_id": metadata.get("generation_batch_id"),
        "candidate_index": metadata.get("candidate_index"),
        "provider": metadata.get("provider", ""),
        "model": metadata.get("model", ""),
        "template_id": metadata.get("template_id", ""),
        "design_mode": metadata.get("design_mode", ""),
        "reference_ids": metadata.get("reference_ids", []),
        "user_rating": rating,
        "feedback_rating": feedback_rating,
        "rating_conflict": rating_conflict,
        "fidelity": fidelity,
        "fidelity_report": _project_relative(fidelity_path),
        "content": content,
        "content_report": _project_relative(content_path),
        "shortlist_score": shortlist.get("shortlist_score"),
        "shortlist_recommended": image_path in recommended,
    }


def _all_candidates(product):
    feedback = _feedback_ratings()
    shortlist, recommended = _shortlist_lookup(product)
    candidates = []
    for path in _metadata_files(product):
        try:
            candidates.append(_candidate(product, path, feedback, shortlist, recommended))
        except (OSError, ValueError, json.JSONDecodeError):
            continue
    return candidates


def _candidate_order(candidate, selected_image="", eligible_keep_count=0):
    if candidate["image"] == selected_image:
        tier = 0
    elif candidate["eligible"] and candidate["user_rating"] == "keep" and eligible_keep_count == 1:
        tier = 1
    elif candidate["eligible"] and candidate["shortlist_recommended"] and not candidate["legacy"]:
        tier = 2
    elif candidate["eligible"] and not candidate["legacy"]:
        tier = 3
    elif candidate["eligible"]:
        tier = 4
    else:
        tier = 5
    return (
        tier,
        -(candidate.get("shortlist_score") or 0),
        candidate.get("candidate_index") or 999,
        candidate["image"],
    )


def _selection_path(product):
    return _product_root(product) / "design" / "delivery" / "final_selection.json"


def _manifest_path(product):
    return _product_root(product) / "design" / "delivery" / "delivery_manifest.json"


def _empty_selection(product):
    return {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "created_at": "",
        "updated_at": "",
        "acknowledged_plan_fingerprint": "",
        "selections": {},
    }


def _load_selection(product):
    selection = _load_json(_selection_path(product), _empty_selection(product))
    selection.setdefault("selections", {})
    return selection


def detect_plan_drift(product):
    plan = _load_json(_product_root(product) / "design" / "generation_plan.json", {})
    current = _plan_fingerprint(plan) if plan else ""
    selection = _load_selection(product)
    acknowledged = selection.get("acknowledged_plan_fingerprint", "")
    selected = selection.get("selections", {})
    tasks = {task.get("image_type"): task for task in _planned_tasks(plan)}
    stale = []
    for image_type, item in selected.items():
        task = tasks.get(image_type)
        if not task:
            continue
        selected_task = item.get("task_snapshot", {})
        current_task = _normalized(task)
        if selected_task and selected_task != current_task:
            stale.append(image_type)
    return {
        "current_fingerprint": current,
        "acknowledged_fingerprint": acknowledged,
        "drift": bool(current and current != acknowledged),
        "stale_image_types": sorted(stale),
    }


def get_eligible_candidates(product, image_type):
    selection = _load_selection(product).get("selections", {}).get(image_type, {})
    selected_image = selection.get("image", "")
    candidates = [item for item in _all_candidates(product) if item["image_type"] == image_type]
    eligible_keep_count = sum(
        item["eligible"] and item["user_rating"] == "keep" for item in candidates
    )
    candidates.sort(key=lambda item: _candidate_order(item, selected_image, eligible_keep_count))
    return [item for item in candidates if item["eligible"]]


def _resolve_candidate(product, image):
    relative = _project_relative(image)
    for candidate in _all_candidates(product):
        if candidate["image"] == relative:
            return candidate
    raise ValueError("Generated image metadata was not found for this product")


def select_final_image(product, image, now=None):
    candidate = _resolve_candidate(product, image)
    if not candidate["eligible"]:
        raise ValueError("Only currently eligible candidates can be selected")
    plan = _load_json(_product_root(product) / "design" / "generation_plan.json", {})
    task = next(
        (item for item in _planned_tasks(plan) if item.get("image_type") == candidate["image_type"]),
        None,
    )
    if task is None:
        raise ValueError("Candidate image type is not part of the current plan")
    timestamp = now or datetime.now().isoformat()
    selection = _load_selection(product)
    if not selection.get("created_at"):
        selection["created_at"] = timestamp
    selection["updated_at"] = timestamp
    selection["selections"][candidate["image_type"]] = {
        "image_type": candidate["image_type"],
        "image": candidate["image"],
        "metadata": candidate["metadata"],
        "selected_at": timestamp,
        "selection_method": "human",
        "selected_under_plan_fingerprint": _plan_fingerprint(plan),
        "task_snapshot": _normalized(task),
    }
    _atomic_write(_selection_path(product), selection)
    rebuild_delivery_manifest(product)
    return selection["selections"][candidate["image_type"]]


def remove_final_selection(product, image_type, now=None):
    selection = _load_selection(product)
    selection.get("selections", {}).pop(image_type, None)
    selection["updated_at"] = now or datetime.now().isoformat()
    _atomic_write(_selection_path(product), selection)
    rebuild_delivery_manifest(product)
    return selection


def acknowledge_current_plan(product, now=None):
    plan = _load_json(_product_root(product) / "design" / "generation_plan.json", {})
    if not plan:
        raise ValueError("Generation Plan is unavailable")
    selection = _load_selection(product)
    timestamp = now or datetime.now().isoformat()
    if not selection.get("created_at"):
        selection["created_at"] = timestamp
    selection["updated_at"] = timestamp
    selection["acknowledged_plan_fingerprint"] = _plan_fingerprint(plan)
    _atomic_write(_selection_path(product), selection)
    rebuild_delivery_manifest(product)
    return selection


def _technical_snapshot(candidate):
    path = _absolute(candidate["image"])
    snapshot = {
        "width": None, "height": None, "mime_type": "", "format": "",
        "file_size": None, "sha256": "", "readable": False,
    }
    if not path.is_file():
        return snapshot
    try:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with Image.open(path) as image:
            image_format = image.format or ""
            width, height = image.size
        snapshot.update({
            "width": width,
            "height": height,
            "mime_type": Image.MIME.get(image_format) or mimetypes.guess_type(path.name)[0] or "",
            "format": image_format,
            "file_size": path.stat().st_size,
            "sha256": digest,
            "readable": True,
        })
    except (OSError, ValueError):
        pass
    return snapshot


def get_delivery_state(product):
    design = _product_root(product) / "design"
    plan_path = design / "generation_plan.json"
    plan = _load_json(plan_path, {})
    selection = _load_selection(product)
    drift = detect_plan_drift(product)
    candidates = _all_candidates(product)
    planned_tasks = _planned_tasks(plan)
    planned_types = [task["image_type"] for task in planned_tasks]
    selected = selection.get("selections", {})
    rows = []
    selected_candidates = {}
    for image_type in planned_types:
        type_candidates = [item for item in candidates if item["image_type"] == image_type]
        selected_record = selected.get(image_type)
        selected_candidate = next(
            (item for item in type_candidates if selected_record and item["image"] == selected_record.get("image")),
            None,
        )
        if selected_candidate:
            selected_candidates[image_type] = selected_candidate
        generated = any(item["generated"] for item in type_candidates)
        validated = any(item["validated"] for item in type_candidates)
        eligible = any(item["eligible"] for item in type_candidates)
        selected_valid = bool(selected_candidate and selected_candidate["eligible"])
        rows.append({
            "image_type": image_type,
            "task_id": next(
                (task.get("task_id", "") for task in planned_tasks if task["image_type"] == image_type), ""
            ),
            "planned": True,
            "generated": generated,
            "validated": validated,
            "eligible": eligible,
            "selected": bool(selected_record),
            "selected_valid": selected_valid,
            "missing": not eligible,
            "selection": selected_record or {},
            "selected_candidate": selected_candidate or {},
            "candidate_count": len(type_candidates),
            "eligible_count": sum(item["eligible"] for item in type_candidates),
        })
    orphaned = [
        item for image_type, item in selected.items() if image_type not in planned_types
    ]
    machine_ready = bool(rows) and all(item["eligible"] for item in rows)
    selection_complete = bool(rows) and all(item["selected"] for item in rows)
    all_selected_valid = bool(rows) and all(item["selected_valid"] for item in rows)
    selected_technical = {
        image_type: _technical_snapshot(candidate)
        for image_type, candidate in selected_candidates.items()
    }
    technical_ready = selection_complete and all(
        selected_technical.get(image_type, {}).get("readable") for image_type in planned_types
    )
    rating_conflict = any(item["rating_conflict"] for item in selected_candidates.values())
    needs_review = bool(
        drift["drift"] or drift["stale_image_types"] or orphaned or rating_conflict
        or any(item["selected"] and not item["selected_valid"] for item in rows)
    )
    delivery_ready = bool(
        machine_ready and selection_complete and all_selected_valid and technical_ready
        and not drift["drift"] and not drift["stale_image_types"]
        and not orphaned and not rating_conflict
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "source_plan": _project_relative(plan_path),
        "plan_fingerprint": drift["current_fingerprint"],
        "acknowledged_plan_fingerprint": drift["acknowledged_fingerprint"],
        "plan_drift": drift,
        "image_set_strategy": plan.get("image_set_strategy", {}),
        "planned_types": planned_types,
        "completeness": {
            "planned_count": len(rows),
            "machine_ready_count": sum(item["eligible"] for item in rows),
            "selected_count": sum(item["selected"] for item in rows),
            "machine_ready": machine_ready,
            "selection_complete": selection_complete,
            "delivery_ready": delivery_ready,
            "needs_review": needs_review,
            "missing_types": [item["image_type"] for item in rows if item["missing"]],
            "invalid_selection_types": [
                item["image_type"] for item in rows if item["selected"] and not item["selected_valid"]
            ],
            "technical_ready": technical_ready,
        },
        "types": rows,
        "orphaned_selections": orphaned,
        "all_candidates": candidates,
    }


def rebuild_delivery_manifest(product, now=None):
    state = get_delivery_state(product)
    selection = _load_selection(product)
    images = []
    for row in state["types"]:
        candidate = row.get("selected_candidate")
        record = row.get("selection")
        if not candidate or not record:
            continue
        technical = _technical_snapshot(candidate)
        images.append({
            "image_type": candidate["image_type"],
            "task_id": candidate["task_id"],
            "source_image": candidate["image"],
            "source_metadata": candidate["metadata"],
            "version": candidate["version"],
            "selection_method": record.get("selection_method", "human"),
            "selected_at": record.get("selected_at", ""),
            "eligible": candidate["eligible"],
            "eligibility_reasons": candidate["eligibility_reasons"],
            "legacy": candidate["legacy"],
            "generation_batch_id": candidate["generation_batch_id"],
            "candidate_index": candidate["candidate_index"],
            "provider": candidate["provider"],
            "model": candidate["model"],
            "template_id": candidate["template_id"],
            "design_mode": candidate["design_mode"],
            "fidelity": {
                "status": candidate["fidelity"].get("fidelity_status", "unknown"),
                "score": candidate["fidelity"].get("score"),
                "hard_differences": {
                    field: candidate["fidelity"].get(field, []) for field in FIDELITY_DIFFERENCES
                },
                "report": candidate["fidelity_report"],
            },
            "content": {
                "status": candidate["content"].get("content_status", "unknown"),
                "score": candidate["content"].get("score"),
                "hard_pollution": {
                    field: candidate["content"].get(field, []) for field in CONTENT_DIFFERENCES
                },
                "report": candidate["content_report"],
            },
            "user_rating": candidate["user_rating"],
            "feedback_rating": candidate["feedback_rating"],
            "shortlist_score": candidate["shortlist_score"],
            "reference_ids": candidate["reference_ids"],
            "technical": technical,
        })
    timestamp = now or datetime.now().isoformat()
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "created_at": timestamp,
        "updated_at": timestamp,
        "status": (
            "ready" if state["completeness"]["delivery_ready"]
            else "needs_review" if state["completeness"]["needs_review"]
            else "incomplete"
        ),
        "source_plan": {
            "path": state["source_plan"],
            "fingerprint": state["plan_fingerprint"],
            "acknowledged_fingerprint": state["acknowledged_plan_fingerprint"],
            "drift": state["plan_drift"],
        },
        "selection_source": {
            "path": _project_relative(_selection_path(product)),
            "fingerprint": hashlib.sha256(json.dumps(
                _normalized(selection), ensure_ascii=False,
                sort_keys=True, separators=(",", ":"),
            ).encode("utf-8")).hexdigest(),
        },
        "set_strategy": state["image_set_strategy"],
        "completeness": state["completeness"],
        "images": images,
        "orphaned_selections": state["orphaned_selections"],
    }
    _atomic_write(_manifest_path(product), manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    result = rebuild_delivery_manifest(args.product) if args.rebuild else get_delivery_state(args.product)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
