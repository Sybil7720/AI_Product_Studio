import json

from .content_evidence import build_content_evidence
from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product


def analyze_product(product, evidence=None):
    evidence = evidence or build_content_evidence(product)
    return {
        "product": product,
        "positioning": {"category": evidence["category"], "angle": None},
        "selling_points": list(evidence["facts"]),
        "customer_profile": [],
        "pricing_strategy": {"status": "requires_manual_input", "recommended_range": None},
        "market_status": evidence["source_status"]["market"],
        "market_opportunity": None,
        "competitive_advantages": [],
        "missing_fields": evidence["missing_fields"],
        "decision": dict(evidence["decision"]),
    }


def save_strategy(product, strategy):
    output = PRODUCT_ROOT / product / "intelligence" / "strategy.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(strategy, ensure_ascii=False, indent=2), encoding="utf-8")
    return output


def main():
    product = get_product()
    print("Intelligence strategy generated:", save_strategy(product, analyze_product(product)))


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1: set_product(sys.argv[1])
    main()
