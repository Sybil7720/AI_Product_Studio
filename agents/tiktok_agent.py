import re

from .content_evidence import build_content_evidence, fact_lines, legacy_header
from .product_context import get_product, set_product
from .utils import save_output


def _tag(value):
    return "#" + re.sub(r"[^A-Za-z0-9\u4e00-\u9fff]+", "", str(value))


def generate_tiktok_content(evidence=None):
    product = get_product(); evidence = evidence or build_content_evidence(product)
    name = evidence["name"] or "Unknown product"; facts = fact_lines(evidence)
    header = legacy_header()
    hooks = [f"Product: {name}"] + facts[:2]
    tags = [_tag(value) for value in (name, evidence["category"]) if value]
    return {
        "hooks": f"{header}\n\n" + "\n".join(hooks) + "\n",
        "script": f"{header}\n\nProduct: {name}\n" + ("\n".join(facts) or "No verified script claims available") + "\n",
        "caption": f"{header}\n\n{name}\n" + "\n".join(facts) + "\n",
        "hashtags": f"{header}\n\n" + "\n".join(tags) + "\n",
    }


def main():
    product = get_product(); content = generate_tiktok_content()
    for filename, key in (("hooks.md", "hooks"), ("script.md", "script"), ("caption.md", "caption"), ("hashtags.md", "hashtags")):
        save_output(f"products/{product}/output/platform/tiktok/{filename}", content[key])
    print("Legacy TikTok content generated; human review required")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1: set_product(sys.argv[1])
    main()
