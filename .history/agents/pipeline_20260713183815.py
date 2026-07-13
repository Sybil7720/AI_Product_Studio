import sys
from .product_context import set_product
import subprocess
import sys


def run_agent(name):

    print("\n" + "=" * 60)
    print(f"Running {name}")
    print("=" * 60)


    subprocess.run(
        [
            sys.executable,
            "-m",
            f"agents.{name}"
        ]
    )



def main():

    DEFAULT_PRODUCT = "bmw_gear_shift_cover"

    product = DEFAULT_PRODUCT

    if len(sys.argv) > 1:
        product = sys.argv[1]


    set_product(product)

    print(
        f"\nCurrent product: {product}"
    )
    print("""
========================================
AI Product Pipeline V1.0
========================================
""")


    agents = [

"product_init_agent",

"research_agent",

"competitor_agent",

"image_analysis_agent",

"product_score_agent",

"market_research_agent",

"memory_agent",

"intelligence_agent",

"amazon_agent",

"tiktok_agent",

"xiaohongshu_agent",

"listing_optimizer_agent",

"image_agent",

"video_agent",

"package_agent",

"export_agent"

]


    for agent in agents:
        run_agent(agent)


    print("""
========================================
✅ Product package generated
========================================
""")


if __name__ == "__main__":
    main()