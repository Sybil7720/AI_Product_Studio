import json
import re
from pathlib import Path

from .utils import (
    load_spec,
    load_product_file
)



def extract_product_name(spec):

    """
    Extract product folder name
    from spec.md
    """

    if not spec:

        return "unknown_product"


    match = re.search(
        r"product_name:\s*(.+)",
        spec
    )


    if match:

        name = (
            match.group(1)
            .strip()
            .lower()
        )

        if "bmw" in name:

            return "bmw_gear_shift_cover"


    return "unknown_product"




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
        Path("products")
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

        Path("products")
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



    spec = load_spec()



    product = extract_product_name(
        spec
    )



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

    main()