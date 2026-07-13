import json

from .utils import (
    load_spec,
    save_output,
    load_product_file
)


def analyze_product(product):

    brain_content = load_product_file(
        "brain/product_memory.json"
    )


    if brain_content:

        brain = json.loads(
            brain_content
        )

    else:

        brain = {}


    result = {}


    core = brain.get(
        "core_strategy",
        {}
    )


    result["customer_problem"] = (
        core.get(
            "positioning",
            "Product positioning"
        )
    )


    result["buyer_angle"] = (
        "Based on product brain "
        "customer motivation analysis"
    )


    result["selling_points"] = [
        item
        for item in core.get(
            "selling_angles",
            []
        )
    ]


    if not result["selling_points"]:

        result["selling_points"] = [
            "Premium product design",
            "Easy installation",
            "Better user experience"
        ]


    product_name = (
        brain.get(
            "product",
            "product"
        )
    )


    result["1688_title"] = (
        f"{product_name} "
        "高品质升级配件"
    )


    result["amazon_title"] = (
        f"Premium {product_name} "
        "Accessory"
    )


    result["video_script"] = [

        "0-3秒 展示用户痛点",

        "3-7秒 展示产品解决方案",

        "7-10秒 展示最终效果"

    ]


    return result



def main():

    print("=" * 60)
    print("Product Intelligence Agent V0.3")
    print("=" * 60)


    product = load_spec()


    result = analyze_product(
        product
    )


    save_output(
        "output/1688/selling_points.md",
        "\n".join(
            result["selling_points"]
        )
    )


    save_output(
        "output/1688/title.md",
        result["1688_title"]
    )


    save_output(
        "output/amazon/listing.md",
        result["amazon_title"]
    )


    save_output(
        "output/video/script.md",
        "\n".join(
            result["video_script"]
        )
    )


    print(
        "\n✅ Product intelligence generated"
    )



if __name__ == "__main__":
    main()