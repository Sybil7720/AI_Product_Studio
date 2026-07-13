from .utils import (
    load_product_file,
    save_output
)

from .product_context import get_product


def generate_amazon_content():


    brain = load_product_file(
        "brain/product_memory.json"
    )


    competitor = load_product_file(
        "competitor/report.md"
    )


    product = get_product()


    result = {}


    result["title"] = f"""
{product.replace("_"," ").title()}
Premium Automotive Interior Accessory
Carbon Fiber Style Upgrade Trim
Easy Installation For Car Modification
"""


    result["bullet_points"] = """

1. Premium Interior Upgrade
Transform your vehicle interior with a sporty carbon fiber style design.


2. Easy Installation
Designed for quick installation without professional tools.


3. High Quality Material
Made with durable material for long-lasting performance.


4. Perfect Fit Design
Designed according to vehicle interior structure.


5. Enhance Driving Experience
Create a more premium and personalized cabin atmosphere.

"""


    result["description"] = f"""
Upgrade your vehicle interior with this premium automotive accessory.

Product:
{product}


Features:

- Sporty carbon fiber appearance
- Easy installation
- Premium interior styling
- Improved driving atmosphere


Suitable for car enthusiasts looking for affordable interior upgrades.

"""


    result["keywords"] = """

carbon fiber interior accessory,
car interior decoration,
automotive trim,
vehicle modification,
car accessories,
premium interior upgrade

"""


    return result



def main():

    print("=" * 60)
    print("Amazon Agent V0.1")
    print("=" * 60)


    content = generate_amazon_content()


    save_output(
        "output/platform/amazon/title.md",
        content["title"]
    )


    save_output(
        "output/platform/amazon/bullet_points.md",
        content["bullet_points"]
    )


    save_output(
        "output/platform/amazon/description.md",
        content["description"]
    )


    save_output(
        "output/platform/amazon/keywords.md",
        content["keywords"]
    )


    print(
        "✅ Amazon content generated"
    )


if __name__ == "__main__":
    main()