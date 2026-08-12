import json
from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product



def create_video_tasks(product):


    source = (
        PRODUCT_ROOT
        / product
        / "output"
        / "video"
        / "ai_video_prompt.md"
    )


    if not source.exists():

        raise FileNotFoundError(
            "AI video prompt missing"
        )


    with open(
        source,
        "r",
        encoding="utf-8"
    ) as f:

        prompt = f.read()



    output = PRODUCT_ROOT / product / "generated"



    output.mkdir(
        parents=True,
        exist_ok=True
    )


    tasks = {

        "product": product,

        "videos":[

            {
                "name":
                "tiktok_product_video",

                "type":
                "short_video",

                "duration":
                "12s",

                "prompt":
                prompt
            }

        ]

    }



    path = (
        output /
        "video_tasks.json"
    )


    with open(
        path,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            tasks,
            f,
            indent=4,
            ensure_ascii=False
        )


    return path




def main():


    print("="*60)

    print(
        "Video Generator Agent V0.1"
    )

    print("="*60)



    path = create_video_tasks(get_product())


    print(
        "✅ Video tasks generated:"
    )


    print(
        path
    )



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
