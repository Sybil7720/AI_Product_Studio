import re

from .content_evidence import build_content_evidence, fact_lines, legacy_header
from .product_context import get_product, set_product
from .utils import save_output


def generate_xhs_content(evidence=None):
    product = get_product(); evidence = evidence or build_content_evidence(product)
    name = evidence["identity"].get("name_cn") or evidence["name"] or "未知产品"
    facts = fact_lines(evidence, "zh"); header = legacy_header()
    tags = ["#" + re.sub(r"[^A-Za-z0-9\u4e00-\u9fff]+", "", value) for value in (name, evidence["category"]) if value]
    return {
        "title": f"{header}\n\n{name}\n",
        "note": f"{header}\n\n产品：{name}\n" + ("\n".join(facts) or "暂无可验证卖点") + "\n",
        "hashtags": f"{header}\n\n" + "\n".join(tags) + "\n",
        "comments": f"{header}\n\n仅回答已验证的产品事实；其他问题需要人工确认。\n",
    }


def main():
    product = get_product(); content = generate_xhs_content()
    for filename, key in (("title.md", "title"), ("note.md", "note"), ("hashtags.md", "hashtags"), ("comments.md", "comments")):
        save_output(f"products/{product}/output/platform/xiaohongshu/{filename}", content[key])
    print("Legacy Xiaohongshu content generated; human review required")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1: set_product(sys.argv[1])
    main()
