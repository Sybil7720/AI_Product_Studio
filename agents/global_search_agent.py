import json
from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product



def load_product_profile(product):

    file = (
        PRODUCT_ROOT
        /
        product
        /
        "vision"
        /
        "product_profile.json"
    )


    if not file.exists():

        raise FileNotFoundError(
            f"Missing product profile: {file}"
        )


    with open(
        file,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)




def generate_search_plan(profile):


    product = profile.get(
        "product",
        "unknown"
    )


    vision = profile.get(
        "vision_analysis",
        {}
    )


    category = profile.get(
        "category",
        ""
    )


    materials = profile.get(
        "material",
        []
    )


    features = profile.get(
        "visual_features",
        []
    )



    name = vision.get(
        "object",
        product
    )



    plan = {


        "product":

        product,


        "detected_name":

        name,


        "category":

        category,



        "search_keywords":

        {


            "google":

            [

                f"{name} {category}",

                f"{name} buy online",

                f"{name} review"

            ],



            "amazon_us":

            [

                name,

                f"{name} automotive accessories",

                f"{name} interior upgrade"

            ],



            "amazon_jp":

            [

                f"{name} 車用品",

                f"{name} カバー",

                f"{name} アクセサリー"

            ],



            "ebay":

            [

                name,

                f"{name} replacement",

                f"{name} car modification"

            ],



            "1688":

            [

                "汽车改装",

                "车内饰升级",

                "碳纤维汽车配件"

            ]

        },



        "analysis_tags":

        {

            "materials":

            materials,


            "features":

            features

        }


    }


    return plan




def save_plan(
    product,
    data
):


    output_dir = (

        PRODUCT_ROOT
        /
        product
        /
        "research"

    )


    output_dir.mkdir(

        parents=True,

        exist_ok=True

    )



    output = (

        output_dir
        /
        "competitor_search_plan.json"

    )


    with open(

        output,

        "w",

        encoding="utf-8"

    ) as f:


        json.dump(

            data,

            f,

            ensure_ascii=False,

            indent=2

        )


    return output




def main():


    product = get_product()


    print("=" * 60)

    print(
        "Global Search Agent V1.0"
    )

    print("=" * 60)



    profile = load_product_profile(
        product
    )



    plan = generate_search_plan(
        profile
    )



    output = save_plan(

        product,

        plan

    )


    print(
        "✅ Search plan generated:"
    )

    print(output)




if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
