import json
from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product


def load_image_strategy(product):

    path = (
        PRODUCT_ROOT
        /
        product
        /
        "intelligence"
        /
        "image_strategy.json"
    )


    if not path.exists():

        raise FileNotFoundError(
            "image_strategy.json not found"
        )


    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)




def create_image_tasks(product):


    strategy = load_image_strategy(
        product
    )


    tasks = {


        "product":
            product,


        "images":[


            {

                "name":
                    "main_image",


                "type":
                    "ecommerce_main",


                "prompt":
                    (
                        strategy
                        .get(
                            "generator_prompt",
                            ""
                        )
                    )

            },


            {


                "name":
                    "detail_material",


                "type":
                    "detail",


                "prompt":
                    (
                        "Product material close up, "
                        "ABS plastic, carbon fiber texture, "
                        "premium automotive accessory"
                    )

            },


            {

                "name":
                    "installation_scene",


                "type":
                    "lifestyle",


                "prompt":
                    (
                        "BMW interior installation scene, "
                        "realistic automotive photography, "
                        "luxury sport atmosphere"
                    )

            }


        ]

    }


    return tasks




def save_tasks(
    product,
    tasks
):


    folder = (
        PRODUCT_ROOT
        /
        product
        /
        "generated"
    )


    folder.mkdir(
        parents=True,
        exist_ok=True
    )


    path = (
        folder
        /
        "image_tasks.json"
    )


    with open(
        path,
        "w",
        encoding="utf-8"
    ) as f:


        json.dump(
            tasks,
            f,
            ensure_ascii=False,
            indent=4
        )


    return path




def main():


    print("=" * 60)

    print(
        "Image Generator Agent V0.1"
    )

    print("=" * 60)



    product = get_product()



    tasks = create_image_tasks(
        product
    )



    path = save_tasks(
        product,
        tasks
    )



    print(
        "✅ Image tasks generated:"
    )


    print(
        path
    )




if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
