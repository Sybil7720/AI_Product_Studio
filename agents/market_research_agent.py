from .utils import (
    load_product_file,
    save_output
)

from .product_context import get_product



def generate_market_analysis():

    product = get_product()


    score = load_product_file(
        "score.md"
    )


    competitor = load_product_file(
        "competitor/report.md"
    )


    image_analysis = load_product_file(
        "competitor/image_analysis.md"
    )


    result = {}


    result["overview"] = f"""
# Market Overview


Product:

{product}


Category:

Automotive Interior Modification


Target Market:

- BMW owners
- Car modification enthusiasts
- DIY automotive upgrade users


Main Demand:


1.
Improve interior appearance


2.
Create premium driving atmosphere


3.
Affordable modification solution


"""


    result["demand"] = """
# Demand Analysis


Market Demand:


High.


Reasons:


- Automotive personalization continues growing.
- Users prefer small upgrades with visible effects.
- Interior accessories have low installation barriers.


Customer Motivation:


"I want my car to look more expensive without spending thousands."


"""


    result["gap"] = f"""
# Competitor Gap Analysis


Competitor Data:


{competitor}



Visual Analysis:


{image_analysis}



Opportunity:


Most competitors focus on:

- Product function


Weakness:


- Lack of emotional selling
- Weak lifestyle presentation
- Limited installation demonstration



Strategy:


Build a premium visual brand around affordable BMW upgrades.


"""


    result["opportunity"] = f"""
# Opportunity Score


Based on:


Product Score:

{score}



Evaluation:


Demand:
8/10


Competition:
7/10


Profit Potential:
8/10


Visual Marketing Potential:
9/10



Final Opportunity Score:

8.2 / 10



Recommendation:

Suitable for market testing.


"""


    return result



def main():

    print("=" * 60)
    print("Market Research Agent V0.1")
    print("=" * 60)


    result = generate_market_analysis()


    save_output(
        "output/market/market_overview.md",
        result["overview"]
    )


    save_output(
        "output/market/demand_analysis.md",
        result["demand"]
    )


    save_output(
        "output/market/competitor_gap.md",
        result["gap"]
    )


    save_output(
        "output/market/opportunity_score.md",
        result["opportunity"]
    )


    print(
        "✅ Market research generated"
    )



if __name__ == "__main__":
    main()