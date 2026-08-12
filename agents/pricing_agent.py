import json

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product
from .utils import save_output


def build_pricing(product, market=None, supplier=None):
    market = market if isinstance(market, dict) else {}
    supplier = supplier if isinstance(supplier, dict) else {}
    real_market = market.get("data_status") == "observed"
    costs = {
        key: value for key, value in supplier.items()
        if key in {"supplier_cost", "shipping", "fees"}
        and isinstance(value, (int, float)) and not isinstance(value, bool)
    }
    return {
        "product": product,
        "data_status": "evidence_available" if real_market or costs else "insufficient_evidence",
        "cost": costs or "unknown",
        "market_price_reference": market.get("price_analysis") if real_market else "unknown",
        "recommended_price": "requires_manual_input",
        "notes": ["Mock prices are reference-only and are not pricing recommendations"]
        if market.get("data_status") == "mock" else [],
    }


def main():
    product = get_product()
    root = PRODUCT_ROOT / product
    market_path = root / "market" / "market_report.json"
    supplier_path = root / "spec" / "supplier_cost.json"
    market = json.loads(market_path.read_text(encoding="utf-8")) if market_path.is_file() else {}
    supplier = json.loads(supplier_path.read_text(encoding="utf-8")) if supplier_path.is_file() else {}
    result = build_pricing(product, market, supplier)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    save_output(f"products/{product}/output/pricing/cost_analysis.md", text)
    save_output(f"products/{product}/output/pricing/pricing_strategy.md", text)
    save_output(f"products/{product}/output/pricing/profit_estimate.md", text)
    print("Pricing evidence summary generated")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
