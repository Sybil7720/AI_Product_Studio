from .content_evidence import build_content_evidence, fact_lines, legacy_header
from .product_context import get_product, set_product
from .utils import load_product_file, save_output


def analyze_listing(evidence=None, current_title=None, current_description=None):
    product = get_product(); evidence = evidence or build_content_evidence(product)
    title = current_title if current_title is not None else load_product_file("output/platform/amazon/title.md")
    description = current_description if current_description is not None else load_product_file("output/platform/amazon/description.md")
    facts = fact_lines(evidence); header = legacy_header()
    review = f"""{header}

# Legacy Evidence Coverage Review

Product: {evidence['name'] or 'Unknown product'}

Current title:
{title}

Current description:
{description}

Evidence-covered fields:
{chr(10).join(f'- {item}' for item in facts) if facts else '- None'}

Missing evidence:
{chr(10).join(f'- {item}' for item in evidence['missing_fields']) if evidence['missing_fields'] else '- None'}

Source market status: {evidence['source_status']['market']}

Unsupported claims:
- This Legacy reviewer does not certify free-form existing copy.
- Run the Modern Listing Validator for claim-level validation.
"""
    boundary = f"""{header}

Legacy optimization only.
Does not replace Modern Listing Validator.
No new product claim is proposed.
"""
    return {"review": review, "improvement": boundary, "strategy": boundary}


def main():
    product = get_product(); content = analyze_listing()
    for filename, key in (("listing_review.md", "review"), ("improvement.md", "improvement"), ("conversion_strategy.md", "strategy")):
        save_output(f"products/{product}/output/optimization/{filename}", content[key])
    print("Legacy Listing evidence review generated")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1: set_product(sys.argv[1])
    main()
