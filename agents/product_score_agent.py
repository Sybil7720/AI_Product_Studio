from pathlib import Path
import yaml

from .product_context import get_product, set_product
from .utils import load_spec, parse_front_matter, save_output


def main():

    print("=" * 60)
    print("Product Score Agent V0.1")
    print("=" * 60)


    product_name = get_product()


    print(
        f"Analyzing product: {product_name}"
    )


    content = load_spec()


    product, markdown = parse_front_matter(
        content
    )


    score = {}


    # 市场潜力
    score["market_potential"] = 4


    # 竞争程度
    score["competition"] = 3


    # 利润空间
    score["profit_margin"] = 4


    # 内容传播潜力
    score["content_potential"] = 5


    total = (
        score["market_potential"]
        +
        score["competition"]
        +
        score["profit_margin"]
        +
        score["content_potential"]
    )


    final_score = total * 5


    report = f"""
# Product Score Report


## Product

{product_name}


## Score


Market Potential:
{'★' * score["market_potential"]}


Competition:
{'★' * score["competition"]}


Profit Margin:
{'★' * score["profit_margin"]}


Content Potential:
{'★' * score["content_potential"]}



## Final Score


{final_score}/100



## Recommendation


"""

    if final_score >= 80:

        report += """
Recommended:

Suitable for testing.

Focus on:
- Short video marketing
- Product differentiation
- Fast validation
"""


    elif final_score >= 60:

        report += """
Medium potential.

Need further market research.
"""


    else:

        report += """
Low potential.

Consider improving product positioning.
"""


    output_path = (
        f"products/{product_name}/score.md"
    )


    save_output(
        output_path,
        report
    )


    print(
        "✅ Product score generated"
    )


    print(
        output_path
    )


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
