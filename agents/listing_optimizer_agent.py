from .utils import (
    load_product_file,
    save_output
)

from .product_context import get_product, set_product



def analyze_listing():


    product = get_product()


    score = load_product_file(
        "score.md"
    )


    competitor = load_product_file(
        "competitor/report.md"
    )


    amazon_title = load_product_file(
        "output/platform/amazon/title.md"
    )


    amazon_description = load_product_file(
        "output/platform/amazon/description.md"
    )


    result = {}


    result["review"] = f"""
# Listing Review


Product:

{product}


## Current Situation


Amazon Title:

{amazon_title}


Description:

{amazon_description}



## Market Analysis


Competitor Reference:

{competitor}



## Product Score


{score}


"""


    result["improvement"] = """

# Listing Improvement Suggestions


## Title Optimization


Current:

Focus mainly on product name.


Improve:

Add:

- Vehicle compatibility
- Core benefit
- User scenario
- Search keywords



## Bullet Point Optimization


Need stronger structure:


1.
Problem


2.
Solution


3.
Material


4.
Installation


5.
User benefit



## Image Improvement


Add:

- Before / After comparison
- Installation demonstration
- Real vehicle scene


"""


    result["strategy"] = """

# Conversion Strategy


Primary Buyer:

Car owners who want affordable interior upgrades.


Purchase Motivation:


1.
Improve vehicle appearance


2.
Personal customization


3.
Low-cost modification


Conversion Focus:


Small price.
Large visual improvement.


"""


    return result



def main():


    print("=" * 60)
    print("Listing Optimization Agent V0.1")
    print("=" * 60)


    product = get_product()
    content = analyze_listing()


    save_output(
        f"products/{product}/output/optimization/listing_review.md",
        content["review"]
    )


    save_output(
        f"products/{product}/output/optimization/improvement.md",
        content["improvement"]
    )


    save_output(
        f"products/{product}/output/optimization/conversion_strategy.md",
        content["strategy"]
    )


    print(
        "✅ Listing optimization generated"
    )



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
