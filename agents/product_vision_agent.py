import json
from pathlib import Path

from .paths import PRODUCT_ROOT, repository_relative

from .product_context import get_product, set_product
from .vision_provider.provider_loader import get_provider



def find_product_image(product):


    base_dir = PRODUCT_ROOT / product



    search_dirs = [

        base_dir / "input",

        base_dir / "images",

        base_dir / "generated" / "images"

    ]



    extensions = [

        "*.jpg",
        "*.jpeg",
        "*.png",
        "*.webp"

    ]



    images = []



    for directory in search_dirs:


        if not directory.exists():

            continue


        for ext in extensions:

            images.extend(
                directory.glob(ext)
            )



    if not images:

        raise FileNotFoundError(

            f"No product image found in {base_dir}"

        )



    return images[0]




def analyze_product(product):


    print("=" * 60)
    print("Product Vision Agent V0.4")
    print("=" * 60)



    vision = get_provider()



    image_path = find_product_image(
        product
    )



    print(
        "Analyzing:",
        image_path
    )



    image_result = vision(
        str(image_path)
    )



    print(
        "Vision result received"
    )



    output_dir = (

        PRODUCT_ROOT
        /
        product
        /
        "vision"

    )


    output_dir.mkdir(

        parents=True,

        exist_ok=True

    )



    profile = {


        "product":

        product,



        "source_image":

        repository_relative(image_path),



        "vision_analysis":

        image_result,



        "product_identity":

        {


            "name_cn":

            image_result.get(

                "name_cn",

                ""

            ),



            "name_en":

            image_result.get(

                "name_en",

                ""

            ),



            "name_jp":

            image_result.get(

                "name_jp",

                ""

            )

        },



        "category":

        image_result.get(

            "category",

            ""

        ),



        "materials":

        image_result.get(

            "material",

            []

        ),



        "features":

        image_result.get(

            "features",

            []

        ),



        "customers":

        image_result.get(

            "customer",

            []

        ),



        "search_keywords":

        image_result.get(

            "keywords",

            {}

        )

    }



    output_file = (

        output_dir
        /
        "product_profile.json"

    )



    with open(

        output_file,

        "w",

        encoding="utf-8"

    ) as f:


        json.dump(

            profile,

            f,

            ensure_ascii=False,

            indent=2

        )



    print()

    print(
        "✅ Product profile created:"
    )

    print(
        output_file
    )




def main():


    product = get_product()



    analyze_product(
        product
    )




if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
