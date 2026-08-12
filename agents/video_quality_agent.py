import json
from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product



def check_video_quality(product):


    video_dir = (

        PRODUCT_ROOT

        /

        product

        /

        "generated"

        /

        "videos"

    )


    results = []


    for video in video_dir.glob("*"):


        if video.suffix != ".mp4":

            continue



        size = video.stat().st_size



        status = (
            "success"
            if size > 0
            else
            "failed"
        )


        results.append(

            {

                "file":
                str(video),


                "exists":
                video.exists(),


                "size":
                size,


                "status":
                status

            }

        )



    report = {


        "product":
        product,


        "videos":
        results,


        "total":
        len(results),


        "passed":
        all(

            item["status"] == "success"

            for item in results

        )

    }



    output = (

        PRODUCT_ROOT

        /

        product

        /

        "generated"

        /

        "video_quality_report.json"

    )


    with open(

        output,

        "w",

        encoding="utf-8"

    ) as f:


        json.dump(

            report,

            f,

            indent=4,

            ensure_ascii=False

        )



    return output





def main():


    print("="*60)

    print(
        "Video Quality Agent V0.1"
    )

    print("="*60)



    report = check_video_quality(get_product())


    print()

    print(
        "✅ Video quality report:"
    )


    print(
        report
    )




if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
