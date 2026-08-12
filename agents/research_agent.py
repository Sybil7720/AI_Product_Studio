import json
from pathlib import Path

from .paths import PRODUCT_ROOT


from .utils import (
    load_spec,
    parse_front_matter,
    save_research
)


from .template_engine import (
    load_template,
    render_template
)


from .product_context import get_product, set_product



def load_product_profile(product):


    path = (

        PRODUCT_ROOT
        /
        product
        /
        "vision"
        /
        "product_profile.json"

    )


    if not path.exists():

        raise FileNotFoundError(

            f"Product profile not found: {path}"

        )


    with open(

        path,

        "r",

        encoding="utf-8"

    ) as f:

        return json.load(f)




def save_search_plan(product, data):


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


    print("=" * 60)

    print("Research Agent V1.0")

    print("=" * 60)



    product_name = get_product()



    print(
        "Current product:",
        product_name
    )



    # 读取 Gemini Vision 产品画像

    profile = load_product_profile(

        product_name

    )



    identity = profile.get(

        "product_identity",

        {}

    )



    keywords = profile.get(

        "search_keywords",

        {}

    )



    category = profile.get(

        "category",

        ""

    )



    materials = profile.get(

        "materials",

        []

    )



    features = profile.get(

        "features",

        []

    )



    # 创建搜索计划


    search_plan = {


        "product":

        product_name,


        "product_identity":

        identity,


        "category":

        category,


        "materials":

        materials,


        "features":

        features,


        "search_keywords":

        keywords,


        "research_targets":

        [

            "Competitor products",

            "Market price",

            "Customer reviews",

            "Brand analysis",

            "Sales signals",

            "Product images"

        ]


    }



    plan_path = save_search_plan(

        product_name,

        search_plan

    )


    print()

    print(

        "✅ Competitor search plan created:"

    )

    print(

        plan_path

    )



    # 继续生成 research.md


    content = load_spec()



    product, markdown = parse_front_matter(

        content

    )



    product.update({


        "product_name":

        identity.get(

            "name_en",

            product_name

        ),


        "category":

        category,


        "keywords":

        ", ".join(

            keywords.get(

                "google",

                []

            )

        ),



        "product_position":

        f"""

{identity.get('name_en','Product')}

belongs to:

{category}

Target market:
Automotive modification and interior accessories.

""",


        "selling_points":

        "\n".join(

            [

                "- " + x

                for x in features

            ]

        ),


        "main_image":

        "Premium product hero image with automotive interior scene",


        "scene_image":

        "Real vehicle installation scenario",


        "detail_image":

        "Material texture and installation details",


        "video_plan":

        """

0-3s:
Show original vehicle interior

3-7s:
Installation process

7-10s:
Final upgraded appearance

"""

    })



    template = load_template(

        "research_template.md"

    )



    report = render_template(

        template,

        product

    )



    path = save_research(

        product_name,

        report

    )


    print()

    print(

        "✅ Research report generated:"

    )

    print(

        path

    )




if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
