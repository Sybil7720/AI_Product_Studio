import argparse
import json
from datetime import datetime
from pathlib import Path

from agents.export.export_agent import json_fingerprint

from .fact_builder import (
    _atomic_write,
    _load_json,
    _relative,
    fact_envelope_fingerprint,
    listing_paths,
    load_fact_envelope,
)
from .copy_quality import (
    build_draft_quality,
    build_selling_point_candidates,
    build_title_fragments,
    load_copy_policy,
    make_point_id,
)


SCHEMA_VERSION = "2.0"
PROFILE_ROOT = Path(__file__).resolve().parent / "profiles"


def _profile(platform):
    path = PROFILE_ROOT / f"{platform}.json"
    data = _load_json(path, {})
    if data.get("platform") != platform:
        raise ValueError(f"Unavailable Listing Profile: {platform}")
    return data


def draft_fingerprint(draft):
    payload = {key: value for key, value in draft.items() if key not in {"created_at", "draft_fingerprint"}}
    return json_fingerprint(payload)


def load_listing_draft(product, platform="1688"):
    return _load_json(listing_paths(product, platform)["draft"], {})


def _facts_by_field(envelope):
    result = {}
    for fact in envelope.get("verified_facts", []):
        result.setdefault(fact.get("field"), []).append(fact)
    return result


def _text(value):
    return str(value).strip() if value not in (None, "") else ""


def _field_record(facts, transformation="exact"):
    if not facts:
        return {"value": "", "source_fact_ids": [], "transformation_type": transformation, "status": "empty"}
    return {
        "value": [_text(item["value"]) for item in facts] if len(facts) > 1 else _text(facts[0]["value"]),
        "source_fact_ids": [item["fact_id"] for item in facts],
        "transformation_type": transformation,
        "status": "draft",
    }


def build_listing_draft(product, platform="1688", now=None, overwrite_manual=False):
    profile = _profile(platform)
    existing = load_listing_draft(product, platform)
    if existing.get("origin") == "human_edit" and not overwrite_manual:
        raise ValueError("Existing human-edited Draft requires explicit overwrite confirmation")
    envelope = load_fact_envelope(product)
    if not envelope:
        raise FileNotFoundError("Build Listing Fact Envelope first")
    facts = list(envelope.get("verified_facts", []))
    fields = _facts_by_field(envelope)
    _, policy = load_copy_policy(platform)
    title_result = build_title_fragments(facts, policy)
    if not title_result["fragments"]:
        raise ValueError("No verified product name is available")
    title_facts = [item["fact"] for item in title_result["fragments"]]
    title = {
        "generated_text": " ".join(item["text"] for item in title_result["fragments"]),
        "source_fact_ids": [item["fact_id"] for item in title_facts],
        "transformation_type": "deterministic_composition",
        "status": "draft",
    }
    selling_result = build_selling_point_candidates(facts, policy)
    selling_points = selling_result["selling_points"]
    image_facts = fields.get("image_asset", [])
    image_assets = [{"path": _text(item["value"]), "source_fact_ids": [item["fact_id"]]} for item in image_facts]
    metadata_source = envelope.get("source_package_metadata", {})
    result = {
        "schema_version": SCHEMA_VERSION,
        "platform": platform,
        "product": product,
        "created_at": now or datetime.now().isoformat(),
        "source_fact_envelope": {
            "path": _relative(listing_paths(product, platform)["fact"]),
            "fingerprint": fact_envelope_fingerprint(envelope),
        },
        "source_package_metadata": dict(metadata_source),
        "copy_policy": {
            "platform": platform,
            "profile_version": profile.get("profile_version", ""),
            "primary_language": profile.get("primary_language", ""),
            "fingerprint": json_fingerprint(policy),
        },
        "status": "needs_review",
        "origin": "deterministic",
        "title": title,
        "selling_points": selling_points,
        "material": _field_record(fields.get("material", []), "exact"),
        "category": _field_record(fields.get("category", []), "exact"),
        "compatibility": _field_record(fields.get("compatibility", []), "exact"),
        "image_assets": image_assets,
        "warnings": list(envelope.get("unknown_fields", [])),
    }
    result["draft_quality"] = build_draft_quality(
        title_result, selling_result, title, selling_points
    )
    result["draft_fingerprint"] = draft_fingerprint(result)
    _atomic_write(listing_paths(product, platform)["draft"], result)
    return result


def save_listing_edits(product, title, selling_points, platform="1688", now=None):
    draft = load_listing_draft(product, platform)
    if not draft:
        raise FileNotFoundError("No Listing Draft exists")
    title = str(title).strip()
    if not title:
        raise ValueError("Title cannot be empty")
    draft["title"]["generated_text"] = title
    envelope = load_fact_envelope(product)
    valid_fact_ids = {
        fact.get("fact_id") for fact in envelope.get("verified_facts", [])
        if fact.get("claim_type") != "asset"
    }
    existing = {item.get("point_id"): item for item in draft.get("selling_points", [])}
    updated = []
    seen_point_ids = set()
    for item in selling_points:
        if not isinstance(item, dict):
            raise ValueError("Selling Point edits must preserve structured provenance")
        clean = str(item.get("generated_text", "")).strip()
        if not clean:
            continue
        source_ids = list(dict.fromkeys(item.get("source_fact_ids", [])))
        if not source_ids:
            raise ValueError("Every Selling Point requires explicit supporting Facts")
        unknown = [fact_id for fact_id in source_ids if fact_id not in valid_fact_ids]
        if unknown:
            raise ValueError(f"Unknown supporting Fact IDs: {', '.join(unknown)}")
        point_id = item.get("point_id") or make_point_id(source_ids, "human")
        if point_id in seen_point_ids:
            raise ValueError("Duplicate Selling Point ID")
        seen_point_ids.add(point_id)
        previous = existing.get(point_id, {})
        base = dict(previous)
        base.update({
            "point_id": point_id,
            "generated_text": clean,
            "source_fact_ids": source_ids,
            "transformation_type": (
                previous.get("transformation_type", "human_edit")
                if previous.get("generated_text") == clean and previous.get("source_fact_ids") == source_ids
                else "human_edit"
            ),
            "validation_status": "pending",
            "prohibited_extensions": item.get(
                "prohibited_extensions", previous.get("prohibited_extensions", [])
            ),
        })
        updated.append(base)
    draft["selling_points"] = updated
    draft["created_at"] = now or datetime.now().isoformat()
    draft["status"] = "needs_review"
    draft["origin"] = "human_edit"
    draft["manual_edited_at"] = draft["created_at"]
    draft["title"]["transformation_type"] = "human_edit"
    quality = dict(draft.get("draft_quality", {}))
    quality["status"] = "warning"
    quality["warnings"] = sorted(set(
        list(quality.get("warnings", [])) + ["manual edits require deterministic validation"]
    ))
    metrics = dict(quality.get("metrics", {}))
    metrics["selling_point_count"] = len(updated)
    quality["metrics"] = metrics
    draft["draft_quality"] = quality
    draft["draft_fingerprint"] = draft_fingerprint(draft)
    _atomic_write(listing_paths(product, platform)["draft"], draft)
    return draft


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("--platform", default="1688")
    parser.add_argument("--overwrite-manual", action="store_true")
    args = parser.parse_args()
    print(json.dumps(
        build_listing_draft(args.product, args.platform, overwrite_manual=args.overwrite_manual),
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
