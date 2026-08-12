from .product_context import get_product
from .vision_provider.provider_loader import get_provider
from pathlib import Path
from .paths import PRODUCT_ROOT
import json


def run():

    product = get_product()

    print("=" * 60)
    print("Vision Agent V0.1")
    print("=" * 60)


    provider = get_provider()


    image_path = (
        PRODUCT_ROOT
        / product
        / "generated"
        / "images"
        / "main_image.png"
    )


    result = provider(
        str(image_path)
    )


    output_dir = (
        PRODUCT_ROOT
        / product
        / "vision"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )


    output = (
        output_dir
        /
        "vision_analysis.json"
    )


    with open(
        output,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            result,
            f,
            ensure_ascii=False,
            indent=2
        )


    print(
        "Vision analysis created:"
    )

    print(output)



if __name__ == "__main__":

    import sys

    if len(sys.argv) > 1:

        from .product_context import set_product

        set_product(
            sys.argv[1]
        )

    run()
