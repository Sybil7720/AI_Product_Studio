import json

from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product

from .video_provider.provider_loader import (
    get_provider
)



def load_tasks(product):


    path = (

        PRODUCT_ROOT

        /

        product

        /

        "generated"

        /

        "video_tasks.json"

    )


    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)




def generate_videos(product):


    video_generator = get_provider()


    data = load_tasks(
        product
    )


    output = (

        PRODUCT_ROOT

        /

        product

        /

        "generated"

        /

        "videos"

    )


    output.mkdir(
        parents=True,
        exist_ok=True
    )


    for item in data["videos"]:


        filename = (

            item["name"]

            +

            ".mp4"

        )


        path = (

            output

            /

            filename

        )


        video_generator(

            item["prompt"],

            path

        )


    return output





def main():


    print("="*60)

    print(
        "Video API Agent V0.1"
    )

    print("="*60)



    output = generate_videos(get_product())


    print()

    print(
        "✅ Generated videos:"
    )


    print(
        output
    )





if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
