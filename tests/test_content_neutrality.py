import json

from agents.ads_creative_agent import generate_ads_strategy
from agents.amazon_agent import generate_amazon_content
from agents.content_evidence import build_content_evidence
from agents.intelligence_agent import analyze_product
from agents.listing_optimizer_agent import analyze_listing
from agents.memory_agent import build_memory
from agents.product_context import clear_product_context, set_product
from agents.tiktok_agent import generate_tiktok_content
from agents.xiaohongshu_agent import generate_xhs_content


FIXTURES = {
    "automotive": {"product_identity": {"name_en": "BMW gear shift cover"}, "category": "automotive interior trim", "materials": ["ABS", "carbon fiber pattern"], "installation": ["adhesive"], "compatibility": ["BMW 1 Series"]},
    "vacuum": {"product_identity": {"name_en": "handheld vacuum"}, "category": "portable vacuum", "features": ["cordless", "USB charging", "multiple cleaning nozzles"]},
    "pet": {"product_identity": {"name_en": "pet travel bag"}, "category": "pet supplies", "features": ["adjustable shoulder strap"]},
}


def _payload(product, profile):
    evidence = build_content_evidence(product, profile=profile, market={"data_status": "mock", "results": [{"data_status": "mock"}]}, decision={"status": "insufficient_evidence", "decision": "UNKNOWN", "score": None})
    set_product(product)
    return {"evidence": evidence, "intelligence": analyze_product(product, evidence), "memory": build_memory(product, evidence), "amazon": generate_amazon_content(evidence), "tiktok": generate_tiktok_content(evidence), "xhs": generate_xhs_content(evidence), "ads": generate_ads_strategy(evidence), "optimizer": analyze_listing(evidence, "Existing title", "Existing description")}


def test_content_agents_are_evidence_based_and_stateless():
    forbidden = {
        "automotive": ["premium", "luxury", "perfect fit", "easy installation", "tool-free", "durable"],
        "vacuum": ["bmw", "automotive", "carbon fiber", "car owner", "strong suction", "fast charging", "20w", "premium", "durable"],
        "pet": ["bmw", "automotive", "carbon fiber", "waterproof", "comfortable", "safe", "durable", "premium"],
    }
    for product, profile in FIXTURES.items():
        one = _payload(product, profile)
        assert one == _payload(product, profile)
        text = json.dumps({k: v for k, v in one.items() if k != "evidence"}, ensure_ascii=False).casefold()
        assert not [term for term in forbidden[product] if term in text]
        assert one["evidence"]["source_status"]["market"] == "mock"
        assert one["intelligence"]["market_opportunity"] is None
        assert one["intelligence"]["competitive_advantages"] == []
        assert one["intelligence"]["pricing_strategy"]["recommended_range"] is None
    clear_product_context()


def test_empty_content_evidence_does_not_invent_claims():
    empty = _payload("empty", {})
    assert empty["evidence"]["facts"] == []
    assert empty["intelligence"]["selling_points"] == []
    assert empty["intelligence"]["customer_profile"] == []
    assert empty["intelligence"]["market_opportunity"] is None
    clear_product_context()

