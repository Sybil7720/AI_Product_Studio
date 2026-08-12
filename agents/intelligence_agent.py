import json
from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product

from .utils import (
    load_product_file
)




def load_json_file(path):

    if not path.exists():

        return {}


    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)




def analyze_product(product):

    print(
        "DEBUG PRODUCT =",
        product
    )


    base = (
        PRODUCT_ROOT
        /
        product
    )



    # product brain

    brain_path = (
        base
        /
        "brain"
        /
        "product_memory.json"
    )


    brain = load_json_file(
        brain_path
    )



    # decision

    decision_path = (
        base
        /
        "decision.json"
    )


    decision = load_json_file(
        decision_path
    )



    strategy = {

        "product": product,


        "positioning": {

            "category":
                "Automotive modification accessory",

            "angle":
                "Affordable premium interior upgrade"

        },



        "customer_profile": {

            "primary":
                "Car owners interested in customization",

            "age":
                "25-45",

            "motivation": [

                "Improve vehicle appearance",

                "Personalize interior",

                "Low cost modification"

            ]

        },



        "pricing_strategy": {

            "recommended_range":
                "$19.99-$29.99",

            "logic":
                "Impulse upgrade purchase with premium perception"

        },



        "launch_strategy": [

            "Amazon SEO optimization",

            "TikTok before-after videos",

            "Automotive enthusiast communities"

        ],



        "differentiation": [

            "Easy installation",

            "Premium carbon fiber appearance",

            "Vehicle-specific design"

        ],



        "risk_control": [

            "Trademark compliance check",

            "Vehicle compatibility verification",

            "Supplier quality validation"

        ],



        "decision": {

            "result":
                decision.get(
                    "decision",
                    "UNKNOWN"
                ),


            "score":
                decision.get(
                    "score",
                    0
                )

        }

    }



    return strategy





def save_strategy(
    product,
    strategy
):


    output_dir = (

        PRODUCT_ROOT
        /
        product
        /
        "intelligence"

    )


    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )


    output = (
        output_dir
        /
        "strategy.json"
    )


    with open(
        output,
        "w",
        encoding="utf-8"
    ) as f:


        json.dump(

            strategy,

            f,

            ensure_ascii=False,

            indent=4

        )


    return output





def main():


    print("=" * 60)

    print(
        "Product Intelligence Agent V1.0"
    )

    print("=" * 60)



    product = get_product()



    print(
        "Current Product:",
        product
    )



    strategy = analyze_product(
        product
    )



    output = save_strategy(
        product,
        strategy
    )



    print()

    print(
        "✅ Intelligence strategy generated:"
    )

    print(
        output
    )





if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
