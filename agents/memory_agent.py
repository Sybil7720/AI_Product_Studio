import json
from pathlib import Path

from .paths import PRODUCT_ROOT

from .product_context import get_product, set_product
from .utils import load_product_file


def build_memory(product_name):

    memory = {}


    memory["product"] = product_name


    # 产品研究

    research = load_product_file(
        "research.md"
    )

    memory["research_summary"] = research[:1000]


    # 竞品分析

    competitor = load_product_file(
        "competitor/report.md"
    )

    memory["competitor_analysis"] = competitor[:1000]


    # 产品评分

    score = load_product_file(
        "score.md"
    )

    memory["product_score"] = score[:1000]


    # 差异化策略

    differentiation = load_product_file(
        "strategy/differentiation.md"
    )

    memory["differentiation"] = differentiation[:1000]


    # 固定产品认知

    memory["core_strategy"] = {

        "positioning":
        "Premium automotive interior upgrade accessory",

        "target_customer":
        [
            "BMW owners",
            "car modification enthusiasts",
            "automotive lifestyle users"
        ],


        "selling_angles":
        [
            "easy installation",
            "premium interior upgrade",
            "carbon fiber sport style"
        ],


        "visual_style":
        [
            "luxury automotive",
            "sporty",
            "high-end photography"
        ]

    }


    return memory



def save_memory(memory):

    product = get_product()


    output = (
        PRODUCT_ROOT
        / product
        / "brain"
        / "product_memory.json"
    )


    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )


    with open(
        output,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            memory,
            f,
            ensure_ascii=False,
            indent=4
        )


    return output



def main():

    print("=" * 60)
    print("Product Memory Agent V0.1")
    print("=" * 60)


    product = get_product()


    memory = build_memory(
        product
    )


    path = save_memory(
        memory
    )


    print(
        "✅ Product brain created"
    )

    print(path)



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
