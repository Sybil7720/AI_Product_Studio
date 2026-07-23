import json
from pathlib import Path

from .utils import (
    load_spec,
    load_product_file
)


def extract_product_name(spec):

    if not spec:
        return "unknown_product"


    for line in spec.splitlines():

        if line.startswith("product_name:"):

            name = (
                line.split(":")[1]
                .strip()
                .lower()
            )


            if "bmw" in name:

                return "bmw_gear_shift_cover"


    return "unknown_product"



def load_json(path):

    if not path.exists():

        return {}


    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)



def generate_image_strategy(product):


    base = (
        Path("products")
        /
        product
    )


    strategy_path = (
        base
        /
        "intelligence"
        /
        "strategy.json"
    )


    strategy = load_json(
        strategy_path
    )


    positioning = (
        strategy
        .get(
            "positioning",
            {}
        )
    )


    image_strategy = {


        "product": product,


        "visual_direction": {


            "style":
                "premium automotive ecommerce",


            "theme":
                positioning.get(
                    "angle",
                    "premium upgrade"
                ),


            "tone":
                "luxury sport modification"

        },


        "main_image": {


            "purpose":
                "First impression conversion",


            "scene":
                "clean premium automotive studio",


            "camera":
                "45 degree product photography",


            "focus":
                [
                    "carbon fiber texture",
                    "premium finish",
                    "installation result"
                ]

        },



        "detail_images": [

            {
                "type":
                    "material",

                "content":
                    "ABS material and carbon fiber texture macro"
            },


            {
                "type":
                    "installation",

                "content":
                    "adhesive installation process"
            },


            {
                "type":
                    "compatibility",

                "content":
                    "BMW model compatibility display"
            }


        ],



        "scene_images": [

            "BMW interior driving scene",

            "sport modification atmosphere",

            "night ambient lighting"

        ],



        "generator_prompt":

            (
                "Premium automotive accessory product photo, "
                "BMW interior modification style, "
                "carbon fiber texture, "
                "luxury sport atmosphere, "
                "professional ecommerce photography"
            )

    }


    return image_strategy




def save_strategy(
    product,
    data
):


    folder = (
        Path("products")
        /
        product
        /
        "intelligence"
    )


    folder.mkdir(
        parents=True,
        exist_ok=True
    )


    path = (
        folder
        /
        "image_strategy.json"
    )


    with open(
        path,
        "w",
        encoding="utf-8"
    ) as f:


        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=4
        )


    return path




def main():

    print("=" * 60)

    print(
        "Image Agent V0.3"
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



    result = generate_image_strategy(
        product
    )


    path = save_strategy(
        product,
        result
    )


    print(
        "\n✅ Image strategy generated:"
    )


    print(
        path
    )




if __name__ == "__main__":
    main()