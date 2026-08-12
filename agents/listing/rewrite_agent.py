"""Optional, evidence-bound Listing Rewrite workflow."""

import hashlib
import json
from copy import deepcopy
from datetime import datetime

from agents.export.export_agent import json_fingerprint
from agents.export.package_metadata_builder import load_package_metadata
from agents.error_utils import safe_stored_error

from .copy_quality import build_title_fragments, load_copy_policy
from .draft_agent import draft_fingerprint, load_listing_draft
from .fact_builder import (
    _atomic_write,
    _load_json,
    fact_envelope_fingerprint,
    listing_paths,
    load_fact_envelope,
)
from .providers import load_rewrite_provider
from .validator import validate_listing_document


SCHEMA_VERSION = "2.0"


def _rewrite_paths(product, platform="1688"):
    root = listing_paths(product, platform)["root"] / platform
    return {
        "rewrite": root / "listing_ai_rewrite.json",
        "status": root / "listing_ai_rewrite_status.json",
    }


def _now(value=None):
    return value or datetime.now().isoformat()


def _minimal_fact(fact):
    return {
        "fact_id": fact.get("fact_id", ""),
        "value": fact.get("value", ""),
        "claim_type": fact.get("claim_type", ""),
    }


def build_rewrite_input(product, platform="1688"):
    draft = load_listing_draft(product, platform)
    envelope = load_fact_envelope(product)
    metadata = load_package_metadata(product, platform)
    if not draft:
        raise FileNotFoundError("No Listing Draft exists")
    if not envelope:
        raise FileNotFoundError("No Listing Fact Envelope exists")

    _, policy = load_copy_policy(platform)
    facts = {
        item.get("fact_id"): item
        for item in envelope.get("verified_facts", [])
        if item.get("fact_id")
    }
    title_source_ids = list(draft.get("title", {}).get("source_fact_ids", []))
    title_result = build_title_fragments(list(facts.values()), policy)
    selected_fragments = []
    for item in title_result.get("fragments", []):
        fact = item.get("fact", {})
        fact_id = fact.get("fact_id")
        if fact_id in title_source_ids:
            selected_fragments.append({
                "fragment_id": "title_fragment_" + hashlib.sha256(
                    str(fact_id).encode("utf-8")
                ).hexdigest()[:12],
                "text": item.get("text", ""),
                "source_fact_ids": [fact_id],
            })
    if set(title_source_ids) != {
        fact_id for item in selected_fragments for fact_id in item["source_fact_ids"]
    }:
        raise ValueError("Could not deterministically reconstruct Title fragments")

    point_facts = {}
    points = []
    for item in draft.get("selling_points", []):
        point_id = item.get("point_id", "")
        source_ids = list(item.get("source_fact_ids", []))
        if not point_id or not source_ids or any(fact_id not in facts for fact_id in source_ids):
            raise ValueError("Draft Selling Point provenance is incomplete")
        points.append({"point_id": point_id, "current_text": item.get("generated_text", "")})
        point_facts[point_id] = [_minimal_fact(facts[fact_id]) for fact_id in source_ids]

    return {
        "schema_version": SCHEMA_VERSION,
        "platform": platform,
        "language": draft.get("copy_policy", {}).get("primary_language", "zh-CN"),
        "constraints": {
            "preserve_all_points": True,
            "allow_new_facts": False,
            "allow_claim_expansion": False,
            "allow_brand_or_model_expansion": False,
        },
        "source": {
            "draft_fingerprint": draft_fingerprint(draft),
            "fact_envelope_fingerprint": fact_envelope_fingerprint(envelope),
            "package_metadata_fingerprint": json_fingerprint(metadata),
            "copy_policy_fingerprint": json_fingerprint(policy),
        },
        "title": {
            "current_text": draft.get("title", {}).get("generated_text", ""),
            "fragments": selected_fragments,
        },
        "selling_points": points,
        "bound_facts": {
            "title": [_minimal_fact(facts[fact_id]) for fact_id in title_source_ids],
            "points": point_facts,
        },
    }


def _strict_output(value, input_envelope):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError("Rewrite Provider returned malformed JSON") from exc
    if not isinstance(value, dict) or set(value) != {"schema_version", "title", "selling_points"}:
        raise ValueError("Rewrite output has an invalid top-level schema")
    if value.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Rewrite output schema_version must be 2.0")
    title = value.get("title")
    if not isinstance(title, dict) or set(title) != {"rewritten_text"}:
        raise ValueError("Rewrite Title has an invalid schema")
    if not isinstance(title.get("rewritten_text"), str) or not title["rewritten_text"].strip():
        raise ValueError("Rewrite Title must be a non-empty string")
    points = value.get("selling_points")
    if not isinstance(points, list):
        raise ValueError("Rewrite selling_points must be a list")
    expected = [item["point_id"] for item in input_envelope.get("selling_points", [])]
    received = []
    for item in points:
        if not isinstance(item, dict) or set(item) != {"point_id", "rewritten_text"}:
            raise ValueError("Rewrite Selling Point has an invalid schema")
        if not isinstance(item.get("point_id"), str) or not item["point_id"]:
            raise ValueError("Rewrite Selling Point requires point_id")
        if not isinstance(item.get("rewritten_text"), str) or not item["rewritten_text"].strip():
            raise ValueError("Rewrite Selling Point text must be non-empty")
        received.append(item["point_id"])
    if len(received) != len(set(received)):
        raise ValueError("Rewrite output contains duplicate point_id")
    unknown = sorted(set(received) - set(expected))
    missing = sorted(set(expected) - set(received))
    if unknown:
        raise ValueError(f"Rewrite output contains unknown point_id: {', '.join(unknown)}")
    if missing:
        raise ValueError(f"Rewrite output is missing point_id: {', '.join(missing)}")
    if received != expected:
        raise ValueError("Rewrite Selling Point order must match the deterministic Draft")
    return value


def _candidate_document(draft, output):
    candidate = deepcopy(draft)
    candidate["title"] = dict(candidate.get("title", {}))
    candidate["title"].update({
        "generated_text": output["title"]["rewritten_text"].strip(),
        "transformation_type": "ai_rewrite",
        "status": "draft",
    })
    original = {item["point_id"]: item for item in draft.get("selling_points", [])}
    points = []
    for item in output["selling_points"]:
        base = dict(original[item["point_id"]])
        base.update({
            "generated_text": item["rewritten_text"].strip(),
            "transformation_type": "ai_rewrite",
            "validation_status": "pending",
        })
        points.append(base)
    candidate["selling_points"] = points
    candidate["origin"] = "ai_rewrite"
    candidate["draft_fingerprint"] = draft_fingerprint(candidate)
    return candidate


def _rewrite_fingerprint(artifact):
    return json_fingerprint({
        "provider": artifact.get("provider", ""),
        "model": artifact.get("model", ""),
        "source": artifact.get("source", {}),
        "title": artifact.get("title", {}),
        "selling_points": artifact.get("selling_points", []),
    })


def load_listing_rewrite(product, platform="1688"):
    return _load_json(_rewrite_paths(product, platform)["rewrite"], {})


def load_listing_rewrite_status(product, platform="1688"):
    return _load_json(_rewrite_paths(product, platform)["status"], {})


def _current_source(product, platform):
    draft = load_listing_draft(product, platform)
    envelope = load_fact_envelope(product)
    metadata = load_package_metadata(product, platform)
    _, policy = load_copy_policy(platform)
    return {
        "draft_fingerprint": draft_fingerprint(draft) if draft else "",
        "fact_envelope_fingerprint": fact_envelope_fingerprint(envelope) if envelope else "",
        "package_metadata_fingerprint": json_fingerprint(metadata) if metadata else "",
        "copy_policy_fingerprint": json_fingerprint(policy),
    }


def get_rewrite_state(product, platform="1688"):
    artifact = load_listing_rewrite(product, platform)
    status = load_listing_rewrite_status(product, platform)
    stale = bool(artifact and artifact.get("source", {}) != _current_source(product, platform))
    result = dict(artifact)
    result["stale"] = stale
    result["status_record"] = status
    return result


def generate_listing_rewrite(
    product,
    platform="1688",
    provider_name=None,
    provider=None,
    scenario="success",
    now=None,
):
    requested_at = _now(now)
    input_envelope = build_rewrite_input(product, platform)
    selected_provider = provider or load_rewrite_provider(provider_name, scenario=scenario)
    provider_label = getattr(selected_provider, "provider_name", provider_name or "injected")
    model_label = getattr(selected_provider, "model", "")
    status_path = _rewrite_paths(product, platform)["status"]
    try:
        provider_result = (
            selected_provider(input_envelope)
            if callable(selected_provider) and not hasattr(selected_provider, "rewrite")
            else selected_provider.rewrite(input_envelope)
        )
        if not isinstance(provider_result, dict):
            raise ValueError("Rewrite Provider returned an invalid result envelope")
        output = _strict_output(provider_result.get("output"), input_envelope)
        draft = load_listing_draft(product, platform)
        envelope = load_fact_envelope(product)
        metadata = load_package_metadata(product, platform)
        _, policy = load_copy_policy(platform)
        candidate = _candidate_document(draft, output)
        validation = validate_listing_document(
            candidate, envelope, metadata, policy, now=requested_at
        )
        artifact = {
            "schema_version": SCHEMA_VERSION,
            "product": product,
            "platform": platform,
            "created_at": requested_at,
            "provider": str(provider_result.get("provider", provider_label)),
            "model": str(provider_result.get("model", model_label)),
            "source": dict(input_envelope["source"]),
            "title": {
                "rewritten_text": output["title"]["rewritten_text"].strip(),
                "source_fact_ids": list(draft.get("title", {}).get("source_fact_ids", [])),
            },
            "selling_points": candidate["selling_points"],
            "validation": validation,
            "stale": False,
        }
        artifact["rewrite_fingerprint"] = _rewrite_fingerprint(artifact)
        _atomic_write(_rewrite_paths(product, platform)["rewrite"], artifact)
        status = {
            "schema_version": SCHEMA_VERSION,
            "product": product,
            "platform": platform,
            "requested_at": requested_at,
            "status": "success",
            "provider": artifact["provider"],
            "model": artifact["model"],
            "application_requests": 1,
            "error": "",
            "usage": provider_result.get("usage", {}) if isinstance(provider_result.get("usage", {}), dict) else {},
            "request_id": str(provider_result.get("request_id", "")),
            "latency_ms": provider_result.get("latency_ms"),
        }
        _atomic_write(status_path, status)
        return artifact
    except Exception as exc:
        status = {
            "schema_version": SCHEMA_VERSION,
            "product": product,
            "platform": platform,
            "requested_at": requested_at,
            "status": "failed",
            "provider": str(provider_label),
            "model": str(model_label),
            "application_requests": 1,
            "error": safe_stored_error(exc, provider=str(provider_label)),
            "usage": {},
            "request_id": "",
            "latency_ms": None,
        }
        _atomic_write(status_path, status)
        return status


def apply_listing_rewrite(product, platform="1688", now=None):
    state = get_rewrite_state(product, platform)
    if not state or not state.get("rewrite_fingerprint"):
        raise FileNotFoundError("No successful Listing Rewrite exists")
    if state.get("stale"):
        raise ValueError("Listing Rewrite is stale")
    if state.get("validation", {}).get("status") != "pass":
        raise ValueError("Only a PASS Listing Rewrite can be applied")
    draft = load_listing_draft(product, platform)
    if not draft:
        raise FileNotFoundError("No canonical Listing Draft exists")
    applied = deepcopy(draft)
    applied["title"] = dict(applied.get("title", {}))
    applied["title"].update({
        "generated_text": state["title"]["rewritten_text"],
        "transformation_type": "ai_rewrite",
        "status": "draft",
    })
    rewrite_points = {item["point_id"]: item for item in state.get("selling_points", [])}
    updated = []
    for item in applied.get("selling_points", []):
        rewritten = rewrite_points.get(item.get("point_id"))
        if not rewritten:
            raise ValueError("Rewrite provenance no longer matches canonical Draft")
        base = dict(item)
        base.update({
            "generated_text": rewritten["generated_text"],
            "transformation_type": "ai_rewrite",
            "validation_status": "pending",
        })
        updated.append(base)
    applied["selling_points"] = updated
    applied["created_at"] = _now(now)
    applied["status"] = "needs_review"
    applied["origin"] = "ai_rewrite"
    applied["source_ai_rewrite_fingerprint"] = state["rewrite_fingerprint"]
    applied["derived_from_ai_rewrite_fingerprint"] = state["rewrite_fingerprint"]
    applied["draft_fingerprint"] = draft_fingerprint(applied)
    _atomic_write(listing_paths(product, platform)["draft"], applied)
    return applied
