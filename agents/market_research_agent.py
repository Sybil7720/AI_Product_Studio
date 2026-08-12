import json

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product
from .research_evidence import result_data_status, result_items
from .utils import save_output


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def build_market_report(product, payload):
    items = result_items(payload)
    status = result_data_status(items)
    prices = [_number(item.get("price")) for item in items]
    prices = [value for value in prices if value is not None]
    brands = sorted({str(item.get("brand")).strip() for item in items if item.get("brand")})
    reviews = [_number(item.get("reviews")) for item in items]
    reviews = [int(value) for value in reviews if value is not None]
    observed = status == "observed"
    report = {
        "product": product,
        "data_status": status,
        "competitor_count": len(items) if observed else None,
        "price_analysis": {
            "average": round(sum(prices) / len(prices), 2) if observed and prices else None,
            "lowest": min(prices) if observed and prices else None,
            "highest": max(prices) if observed and prices else None,
        },
        "brands": brands if observed else [],
        "review_signal": {"total_reviews": sum(reviews) if observed and reviews else None},
        "market_opportunity": {
            "score": None,
            "reason": [] if observed else ["insufficient real market evidence"],
        },
    }
    return report


def main():
    product = get_product()
    source = PRODUCT_ROOT / product / "competitor" / "search_results.json"
    payload = json.loads(source.read_text(encoding="utf-8")) if source.is_file() else []
    market = build_market_report(product, payload)
    output_dir = PRODUCT_ROOT / product / "market"
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "market_report.json"
    json_path.write_text(json.dumps(market, ensure_ascii=False, indent=2), encoding="utf-8")
    price = market["price_analysis"]
    md = f"""# Market Research Report

Product: {product}
Data status: {market['data_status']}
Competitor count: {market['competitor_count'] if market['competitor_count'] is not None else 'Unknown'}
Average price: {price['average'] if price['average'] is not None else 'Unknown'}
Price range: {price['lowest'] if price['lowest'] is not None else 'Unknown'} - {price['highest'] if price['highest'] is not None else 'Unknown'}
Total reviews: {market['review_signal']['total_reviews'] if market['review_signal']['total_reviews'] is not None else 'Unknown'}
Opportunity score: Unknown / insufficient evidence
"""
    save_output(str(output_dir / "market_report.md"), md)
    print("Market research generated:", json_path)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
