import json
from pathlib import Path



def create_video_tasks(product):


    source = Path(
        "output/video/ai_video_prompt.md"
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



    output = Path(
        "products"
    ) / product / "generated"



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



    path = create_video_tasks(
        "bmw_gear_shift_cover"
    )


    print(
        "✅ Video tasks generated:"
    )


    print(
        path
    )



if __name__ == "__main__":

    main()