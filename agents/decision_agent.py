import json

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product
from .research_evidence import product_evidence, result_data_status, result_items


def _load(path, default):
    if not path.is_file():
        return default
    value = json.loads(path.read_text(encoding="utf-8"))
    return value


def build_decision(product, profile, market, search_payload):
    evidence = product_evidence(product, profile)
    search_items = result_items(search_payload)
    search_status = result_data_status(search_items)
    observed_market = market.get("data_status") == "observed" and search_status == "observed"
    advantages = []
    if evidence["features"]:
        advantages.append("Explicit product features are available for validation")
    if observed_market and search_items:
        advantages.append("Observed competitor listings are available")
    risks = []
    if not observed_market:
        risks.append("Insufficient real market evidence")
    if not evidence["features"]:
        risks.append("Product features require verification")
    if evidence["compatibility"]:
        risks.append("Explicit compatibility must be verified before publication")
    status = "insufficient_evidence" if not observed_market else "requires_human_review"
    return {
        "product": product,
        "category": evidence["category"],
        "status": status,
        "decision": "UNKNOWN",
        "score": None,
        "dimensions": {"market": None, "competition": None, "margin": None, "content": None},
        "market_data": {
            "data_status": market.get("data_status", "insufficient_evidence"),
            "competitor_count": market.get("competitor_count") if observed_market else None,
            "average_price": market.get("price_analysis", {}).get("average") if observed_market else None,
        },
        "advantages": advantages,
        "risk": risks,
        "evidence": {
            "materials": evidence["materials"],
            "features": evidence["features"],
            "compatibility": evidence["compatibility"],
            "installation": evidence["installation"],
        },
    }


def analyze(product):
    root = PRODUCT_ROOT / product
    profile = _load(root / "vision" / "product_profile.json", {})
    market = _load(root / "market" / "market_report.json", {})
    search = _load(root / "competitor" / "search_results.json", [])
    result = build_decision(product, profile, market, search)
    output = root / "decision.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    report = [
        "# AI Product Decision Report", "", f"Product: {product}",
        f"Status: {result['status']}", "Decision: UNKNOWN", "Score: Unknown", "",
        "## Advantages", *(f"- {item}" for item in result["advantages"]), "",
        "## Risks", *(f"- {item}" for item in result["risk"]),
    ]
    (root / "decision_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    return result


def main():
    analyze(get_product())


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
