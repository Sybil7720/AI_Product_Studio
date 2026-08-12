from .content_evidence import build_content_evidence, fact_lines, legacy_header
from .product_context import get_product, set_product
from .utils import save_output


def generate_amazon_content(evidence=None):
    product = get_product()
    evidence = evidence or build_content_evidence(product)
    name = evidence["name"] or "Unknown product"
    title_parts = [name]
    if evidence["materials"]:
        title_parts.append(", ".join(evidence["materials"]))
    facts = fact_lines(evidence)
    header = legacy_header()
    return {
        "title": f"{header}\n\n{' - '.join(title_parts)}\n",
        "bullet_points": f"{header}\n\n" + ("\n".join(f"- {item}" for item in facts) or "No verified selling points available") + "\n",
        "description": f"{header}\n\nProduct: {name}\nCategory: {evidence['category'] or 'Unknown'}\n" + "\n".join(facts) + "\n",
        "keywords": f"{header}\n\n" + "\n".join(filter(None, [name, evidence["category"], *evidence["materials"]])) + "\n",
    }


def main():
    product = get_product(); content = generate_amazon_content()
    for filename, key in (("title.md", "title"), ("bullet_points.md", "bullet_points"), ("description.md", "description"), ("keywords.md", "keywords")):
        save_output(f"products/{product}/output/platform/amazon/{filename}", content[key])
    print("Legacy Amazon content generated; human review required")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1: set_product(sys.argv[1])
    main()
