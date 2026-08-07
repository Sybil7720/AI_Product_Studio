from .utils import (
    load_product_file,
    save_output
)

from .product_context import get_product, set_product



def generate_pricing():

    product = get_product()


    score = load_product_file(
        "score.md"
    )


    market = load_product_file(
        "market/opportunity_score.md"
    )


    result = {}


    result["cost"] = f"""
# Cost Analysis


Product:

{product}



Estimated Cost Structure:


Product Cost:

¥15 - ¥25


Packaging:

¥2 - ¥5


International Shipping:

¥15 - ¥30


Platform Fee:

10% - 20%



Estimated Total Cost:

¥35 - ¥55



Note:

Actual cost should be updated from supplier quotation.


"""



    result["strategy"] = f"""
# Pricing Strategy


Market Reference:


{market}



Recommended Pricing:


## 1688 Wholesale


Target:

¥35 - ¥60



## Amazon


Suggested Price:

$19.99 - $29.99



## Independent Store


Suggested Price:

$24.99 - $39.99



## TikTok Shop


Suggested Price:

$18.99 - $26.99



Pricing Position:


Affordable premium.


Strategy:


Do not compete only by price.

Sell:

"BMW interior upgrade experience."


"""



    result["profit"] = """
# Profit Estimate


Example:


Selling Price:

$24.99


Estimated Cost:

$7


Gross Margin:

Approximately 70%+



Recommendation:


Suitable for:


✓ Small batch testing

✓ Content marketing

✓ Social media advertising



Risk:


Need to verify:

- Actual sourcing cost
- Shipping cost
- Return rate


"""


    return result



def main():


    print("=" * 60)
    print("Pricing Agent V0.1")
    print("=" * 60)


    product = get_product()
    result = generate_pricing()



    save_output(
        f"products/{product}/output/pricing/cost_analysis.md",
        result["cost"]
    )


    save_output(
        f"products/{product}/output/pricing/pricing_strategy.md",
        result["strategy"]
    )


    save_output(
        f"products/{product}/output/pricing/profit_estimate.md",
        result["profit"]
    )


    print(
        "✅ Pricing analysis generated"
    )



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
