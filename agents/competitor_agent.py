import json

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product
from .research_evidence import result_data_status, result_items
from .utils import save_output


def build_competitor_report(product, payload):
    items = result_items(payload)
    status = result_data_status(items)
    lines = [
        "# Competitor Analysis Report", "", f"Product: {product}", "",
        f"Data status: {status}", "",
    ]
    if status == "mock":
        lines.extend(["Mock results are deterministic placeholders, not market evidence.", ""])
    if not items:
        lines.append("No competitor evidence is available.")
    for index, item in enumerate(items, 1):
        lines.extend([
            f"## Result {index}",
            f"- Title: {item.get('title') or 'Unknown'}",
            f"- Platform: {item.get('platform') or 'Unknown'}",
            f"- Brand: {item.get('brand') or 'Unknown'}",
            f"- Price: {item.get('price') if item.get('price') is not None else 'Unknown'}",
            f"- Rating: {item.get('rating') if item.get('rating') is not None else 'Unknown'}",
            f"- Reviews: {item.get('reviews') if item.get('reviews') is not None else 'Unknown'}",
            "",
        ])
    lines.extend([
        "## Evidence boundary", "",
        "Materials, compatibility, installation, demand, and opportunity are not inferred from missing result fields.",
    ])
    return "\n".join(lines) + "\n"


def main():
    product = get_product()
    path = PRODUCT_ROOT / product / "competitor" / "search_results.json"
    if not path.is_file():
        raise FileNotFoundError(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    output = f"products/{product}/competitor/report.md"
    save_output(output, build_competitor_report(product, payload))
    print("Competitor report generated:", output)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
