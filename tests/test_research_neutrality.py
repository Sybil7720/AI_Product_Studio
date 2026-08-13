import json
from copy import deepcopy

from agents.competitor_agent import build_competitor_report
from agents.decision_agent import build_decision
from agents.market_research_agent import build_market_report
from agents.pricing_agent import build_pricing
from agents.product_context import clear_product_context, set_product
from agents.research_agent import build_research_report, build_search_plan
from agents.research_evidence import product_evidence
from agents.review_mining_agent import build_review_summary
from agents.search_provider.mock_search import search


PROFILES = {
    "automotive": {"product_identity": {"name_en": "BMW Gear Shift Cover"}, "category": "automotive interior trim", "materials": ["ABS", "carbon fiber pattern"], "features": ["adhesive installation"], "compatibility": ["BMW 1 Series"], "installation": ["adhesive installation"], "search_keywords": {"google": ["BMW gear shift cover"]}},
    "vacuum": {"product_identity": {"name_en": "Cordless Handheld Vacuum Cleaner"}, "category": "handheld vacuum cleaner", "materials": ["plastic"], "features": ["cordless", "USB charging", "multiple cleaning nozzles"], "compatibility": [], "installation": [], "search_keywords": {"google": ["cordless handheld vacuum cleaner"]}},
    "pet": {"product_identity": {"name_en": "Pet Walking Harness"}, "category": "pet walking harness", "materials": ["polyester webbing"], "features": ["adjustable straps"], "compatibility": [], "installation": [], "search_keywords": {"google": ["pet walking harness"]}},
}


def _outputs(product, profile):
    evidence = product_evidence(product, profile)
    plan = build_search_plan(product, evidence)
    set_product(product)
    results = search(plan["search_keywords"]["google"][0], "Google")
    market = build_market_report(product, results)
    return {
        "evidence": evidence, "plan": plan, "research": build_research_report(evidence),
        "results": results, "competitor": build_competitor_report(product, results),
        "market": market, "reviews": build_review_summary(product),
        "pricing": build_pricing(product, market),
        "decision": build_decision(product, profile, market, results),
    }


def test_three_category_neutrality_and_determinism():
    forbidden = {
        "vacuum": ["bmw", "automotive", "carbon fiber", "vehicle compatibility", "adhesive installation"],
        "pet": ["bmw", "automotive", "carbon fiber", "car modification", "vehicle installation"],
    }
    outputs = {}
    for name, profile in PROFILES.items():
        first = _outputs(name, deepcopy(profile))
        second = _outputs(name, deepcopy(profile))
        assert first == second
        text = json.dumps(first, ensure_ascii=False).casefold()
        assert not [term for term in forbidden.get(name, []) if term in text]
        assert first["market"]["data_status"] == "mock"
        outputs[name] = first
    automotive = json.dumps(outputs["automotive"], ensure_ascii=False)
    for fact in ("BMW", "ABS", "carbon fiber pattern", "adhesive installation"):
        assert fact in automotive
    clear_product_context()


def test_missing_evidence_stays_conservative():
    values = _outputs("missing", {"product_identity": {"name_en": "Simple Product"}})
    assert values["reviews"]["pain_points"] == []
    assert values["pricing"]["cost"] == "unknown"
    assert values["pricing"]["recommended_price"] == "requires_manual_input"
    assert values["market"]["market_opportunity"]["score"] is None
    assert values["decision"]["score"] is None
    for field in ("materials", "compatibility", "installation"):
        assert not values["evidence"][field]
    clear_product_context()

