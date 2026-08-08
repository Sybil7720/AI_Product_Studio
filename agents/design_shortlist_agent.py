import argparse
import json
from datetime import datetime
from pathlib import Path

from .design_brief_agent import _product_root


SCHEMA_VERSION = "2.0"
FIDELITY_DIFFERENCES = (
    "added_components", "missing_components", "duplicated_components", "altered_components"
)
CONTENT_DIFFERENCES = (
    "unsupported_claims", "foreign_product_terms",
    "brand_or_model_leakage", "reference_text_leakage",
)


def _load_json(path, default=None):
    if not path.exists():
        return {} if default is None else default
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return data


def _write_json(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def _metadata_files(generated_dir):
    return sorted(
        path for path in generated_dir.glob("*_v*.json")
        if not path.name.endswith(("_fidelity.json", "_content.json"))
    )


def _hard_reasons(metadata, fidelity, content):
    reasons = []
    if metadata.get("generation_status", metadata.get("status")) != "success":
        reasons.append("generation failed")
        return reasons
    if metadata.get("fidelity_status") == "validation_failed" or not fidelity:
        reasons.append("fidelity safety validation unavailable")
    else:
        for field in FIDELITY_DIFFERENCES:
            if fidelity.get(field):
                reasons.append(f"actual fidelity failure: {field}")
    if metadata.get("content_status") == "validation_failed" or not content:
        reasons.append("content safety validation unavailable")
    else:
        for field in CONTENT_DIFFERENCES:
            if content.get(field):
                reasons.append(f"actual content failure: {field}")
    return reasons


def _candidate(metadata_path, metadata):
    generated_dir = metadata_path.parent
    stem = metadata_path.stem
    fidelity = _load_json(generated_dir / f"{stem}_fidelity.json")
    content = _load_json(generated_dir / f"{stem}_content.json")
    reasons = _hard_reasons(metadata, fidelity, content)
    rating = metadata.get("user_rating", "")
    if rating == "reject":
        shortlist_status = "user_rejected"
        reasons.append("excluded by explicit user reject")
    elif reasons:
        shortlist_status = "disqualified"
    else:
        shortlist_status = "shortlisted"
    fidelity_status = metadata.get("fidelity_status", fidelity.get("fidelity_status", "not_run"))
    content_status = metadata.get("content_status", content.get("content_status", "not_run"))
    fidelity_score = metadata.get("fidelity_score", fidelity.get("score"))
    content_score = metadata.get("content_score", content.get("score"))
    fidelity_score = fidelity_score if isinstance(fidelity_score, (int, float)) else 0
    content_score = content_score if isinstance(content_score, (int, float)) else 0
    pass_count = int(fidelity_status == "pass") + int(content_status == "pass")
    shortlist_score = fidelity_score + content_score + pass_count * 2
    if metadata.get("preference_adjustment_ids"):
        reasons.append("generated from preference-adjusted plan; no ranking bonus applied")
    return {
        "image": metadata.get("output_image", ""),
        "version": metadata.get("version", ""),
        "candidate_index": metadata.get("candidate_index", 1),
        "generation_status": metadata.get("generation_status", metadata.get("status", "failed")),
        "fidelity_status": fidelity_status,
        "fidelity_score": fidelity_score,
        "content_status": content_status,
        "content_score": content_score,
        "shortlist_status": shortlist_status,
        "shortlist_score": shortlist_score,
        "score_note": "transparent ordering score; not a probability or quality percentage",
        "reasons": reasons,
        "user_rating": rating,
        "metadata": str(metadata_path),
        "_pass_count": pass_count,
    }


def _rank_key(candidate):
    return (
        0 if candidate["shortlist_status"] == "shortlisted" else 1,
        -candidate["fidelity_score"],
        -candidate["content_score"],
        -candidate["_pass_count"],
        candidate["candidate_index"],
        candidate["image"],
    )


def build_shortlist(product, now=None):
    design_dir = _product_root(product) / "design"
    generated_dir = design_dir / "generated"
    grouped = {}
    for metadata_path in _metadata_files(generated_dir):
        metadata = _load_json(metadata_path)
        batch_id = metadata.get("generation_batch_id")
        task_id = metadata.get("task_id")
        if not batch_id or not task_id:
            continue
        grouped.setdefault((batch_id, task_id), []).append(_candidate(metadata_path, metadata))
    batches = []
    for (batch_id, task_id), candidates in sorted(grouped.items()):
        candidates.sort(key=_rank_key)
        shortlisted = [item["image"] for item in candidates if item["shortlist_status"] == "shortlisted"]
        recommended = shortlisted[0] if shortlisted else ""
        clean_candidates = []
        for item in candidates:
            item = dict(item)
            item.pop("_pass_count", None)
            clean_candidates.append(item)
        batches.append(
            {
                "generation_batch_id": batch_id,
                "task_id": task_id,
                "candidates": clean_candidates,
                "shortlisted": shortlisted,
                "recommended_candidate": recommended,
                "recommendation_note": "recommended for human review; never an automatic Keep",
            }
        )
    result = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "updated_at": now or datetime.now().isoformat(),
        "batches": batches,
    }
    _write_json(design_dir / "shortlist.json", result)
    return result


def load_shortlist(product):
    return _load_json(_product_root(product) / "design" / "shortlist.json", {
        "schema_version": SCHEMA_VERSION, "product": product, "batches": []
    })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    args = parser.parse_args()
    print(json.dumps(build_shortlist(args.product), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
