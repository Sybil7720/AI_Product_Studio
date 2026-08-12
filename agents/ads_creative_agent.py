from .content_evidence import build_content_evidence, fact_lines, legacy_header
from .product_context import get_product, set_product
from .utils import save_output


def generate_ads_strategy(evidence=None):
    product = get_product(); evidence = evidence or build_content_evidence(product)
    name = evidence["name"] or "Unknown product"; facts = fact_lines(evidence)
    header = legacy_header()
    evidence_block = "\n".join(f"- {item}" for item in facts) or "- No verified advertising claims available"
    skeleton = f"{header}\n\nProduct: {name}\n\nVerified facts:\n{evidence_block}\n\nAdvertising hook: requires_manual_input\n"
    return {
        "hooks": skeleton,
        "tiktok": skeleton + "Channel format: short-form video\n",
        "amazon": skeleton + "Channel format: marketplace advertising\n",
        "angles": skeleton + "Creative angle: requires_manual_input\n",
    }


def main():
    product = get_product(); result = generate_ads_strategy()
    for filename, key in (("hooks.md", "hooks"), ("tiktok_ads.md", "tiktok"), ("amazon_ads.md", "amazon"), ("creative_angles.md", "angles")):
        save_output(f"products/{product}/output/ads/{filename}", result[key])
    print("Legacy advertising skeleton generated; human review required")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1: set_product(sys.argv[1])
    main()
