import json
from datetime import datetime

from agents.export.export_agent import json_fingerprint
from agents.export.package_metadata_builder import load_package_metadata

from .draft_agent import draft_fingerprint, load_listing_draft
from .fact_builder import (
    _atomic_write,
    _load_json,
    fact_envelope_fingerprint,
    listing_paths,
    load_fact_envelope,
)


SCHEMA_VERSION = "2.0"


def _load_validation(product, platform):
    return _load_json(listing_paths(product, platform)["validation"], {})


def _draft_sources_stale(product, platform, draft):
    envelope = load_fact_envelope(product)
    metadata = load_package_metadata(product, platform)
    return bool(
        not draft
        or draft.get("source_fact_envelope", {}).get("fingerprint")
        != fact_envelope_fingerprint(envelope)
        or draft.get("source_package_metadata", {}).get("fingerprint")
        != json_fingerprint(metadata)
    )


def get_approval_state(product, platform="1688"):
    approval = _load_json(listing_paths(product, platform)["approval"], {})
    draft = load_listing_draft(product, platform)
    source_stale = _draft_sources_stale(product, platform, draft) if draft else False
    if not approval:
        return {"status": "pending", "stale": False, "draft_stale": source_stale}
    validation = _load_validation(product, platform)
    current_fingerprint = draft_fingerprint(draft) if draft else ""
    result = dict(approval)
    result["draft_stale"] = source_stale
    result["stale"] = bool(
        not current_fingerprint
        or approval.get("draft_fingerprint") != current_fingerprint
        or validation.get("draft_fingerprint") != current_fingerprint
        or validation.get("status") != "pass"
        or source_stale
    )
    return result


def approve_listing(product, platform="1688", note="", now=None):
    draft = load_listing_draft(product, platform)
    validation = _load_validation(product, platform)
    if not draft:
        raise FileNotFoundError("No Listing Draft exists")
    fingerprint = draft_fingerprint(draft)
    if _draft_sources_stale(product, platform, draft):
        raise ValueError("Draft sources changed; rebuild and validate before approval")
    if validation.get("status") != "pass" or validation.get("draft_fingerprint") != fingerprint:
        raise ValueError("Only the current Draft with PASS validation can be approved")
    result = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "platform": platform,
        "status": "approved",
        "draft_fingerprint": fingerprint,
        "approved_at": now or datetime.now().isoformat(),
        "approved_by": "human",
        "note": str(note).strip(),
    }
    _atomic_write(listing_paths(product, platform)["approval"], result)
    return result


def reject_listing(product, platform="1688", note="", now=None):
    draft = load_listing_draft(product, platform)
    if not draft:
        raise FileNotFoundError("No Listing Draft exists")
    result = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "platform": platform,
        "status": "rejected",
        "draft_fingerprint": draft_fingerprint(draft),
        "rejected_at": now or datetime.now().isoformat(),
        "rejected_by": "human",
        "note": str(note).strip(),
    }
    _atomic_write(listing_paths(product, platform)["approval"], result)
    return result
