import copy
import pytest
from agents.export.export_agent import build_export
from agents.export.package_builder import build_package_manifest
from agents.export.package_metadata_builder import build_package_metadata
from agents.listing.approval_manager import approve_listing, get_approval_state
from agents.listing.draft_agent import build_listing_draft, load_listing_draft, save_listing_edits
from agents.listing.fact_builder import build_fact_envelope, listing_paths
from agents.listing.rewrite_agent import apply_listing_rewrite, generate_listing_rewrite
from agents.listing.validator import validate_listing_draft
from tests.test_delivery_export import _ready_product

def _listing(product, root):
    _ready_product(product, root)
    assert build_export(product, now="2026-01-01T00:00:03")["status"] == "ready"
    assert build_package_manifest(product, now="2026-01-01T00:00:04")["status"] == "ready"
    build_package_metadata(product, now="2026-01-01T00:00:05")
    envelope = build_fact_envelope(product, now="2026-01-01T00:00:06")
    draft = build_listing_draft(product, now="2026-01-01T00:00:07")
    return envelope, draft

def test_listing_provenance_validation_approval_and_stale(product_factory):
    product, root = product_factory("listing")
    envelope, draft = _listing(product, root)
    fact_ids = {fact["fact_id"] for fact in envelope["verified_facts"]}
    assert draft["title"]["source_fact_ids"]
    assert set(draft["title"]["source_fact_ids"]).issubset(fact_ids)
    assert validate_listing_draft(product, now="validate")["status"] == "pass"
    assert approve_listing(product, now="approve")["status"] == "approved"
    edited = copy.deepcopy(draft["selling_points"])
    edited[0]["generated_text"] += " 测试编辑"
    save_listing_edits(product, draft["title"]["generated_text"], edited, now="edit")
    assert get_approval_state(product)["stale"] is True

@pytest.mark.parametrize("scenario", ["unsupported_claim", "material_escalation", "compatibility_expansion", "number_injection"])
def test_rewrite_claim_escalations_fail_closed(product_factory, scenario):
    product, root = product_factory(f"rewrite_{scenario}")
    _listing(product, root)
    result = generate_listing_rewrite(product, provider_name="mock", scenario=scenario, now="fixed")
    assert result.get("validation", {}).get("status") != "pass"
    assert load_listing_draft(product)["origin"] == "deterministic"

@pytest.mark.parametrize("scenario", ["malformed_json", "missing_point", "extra_point", "duplicate_point", "unknown_point", "empty_text"])
def test_bad_rewrite_contract_preserves_success(product_factory, scenario):
    product, root = product_factory(f"contract_{scenario}")
    _listing(product, root)
    good = generate_listing_rewrite(product, provider_name="mock", scenario="success", now="first")
    path = listing_paths(product)["root"] / "1688" / "listing_ai_rewrite.json"
    before = path.read_bytes()
    failed = generate_listing_rewrite(product, provider_name="mock", scenario=scenario, now="second")
    assert failed["status"] == "failed"
    assert path.read_bytes() == before
    assert good["rewrite_fingerprint"]

def test_apply_requires_fresh_validation(product_factory):
    product, root = product_factory("apply")
    _, original = _listing(product, root)
    rewrite = generate_listing_rewrite(product, provider_name="mock", scenario="success", now="rewrite")
    assert rewrite["validation"]["status"] == "pass"
    applied = apply_listing_rewrite(product, now="apply")
    assert applied["draft_fingerprint"] != original["draft_fingerprint"]
    with pytest.raises(ValueError):
        approve_listing(product)
