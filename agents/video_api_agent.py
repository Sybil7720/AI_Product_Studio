import json

from pathlib import Path

from .video_provider.provider_loader import (
    get_provider
)



def load_tasks(product):


    path = (

        Path("products")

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

        Path("products")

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



    output = generate_videos(

        "bmw_gear_shift_cover"

    )


    print()

    print(
        "✅ Generated videos:"
    )


    print(
        output
    )





if __name__ == "__main__":

    main()