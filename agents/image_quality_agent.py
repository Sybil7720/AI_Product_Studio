import json
from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product


def check_image(
    path
):

    result = {

        "file": str(path),

        "exists": False,

        "size": 0,

        "status": "failed"

    }


    if not path.exists():

        return result



    result["exists"] = True


    size = path.stat().st_size


    result["size"] = size



    if size > 100:

        result["status"] = "success"



    return result




def analyze_images(product):


    image_folder = (

        PRODUCT_ROOT

        /

        product

        /

        "generated"

        /

        "images"

    )


    results = []


    for image in image_folder.glob("*"):


        if image.suffix.lower() in [

            ".png",

            ".jpg",

            ".jpeg"

        ]:

            results.append(

                check_image(image)

            )


    return results





def main():


    print("=" * 60)

    print(
        "Image Quality Agent V0.1"
    )

    print("=" * 60)



    product = get_product()


    results = analyze_images(
        product
    )


    report = {

        "product": product,

        "images": results,

        "total": len(results),

        "passed":

            all(
                x["status"]=="success"
                for x in results
            )

    }



    output = (

        PRODUCT_ROOT

        /

        product

        /

        "generated"

        /

        "image_quality_report.json"

    )


    with open(

        output,

        "w",

        encoding="utf-8"

    ) as f:


        json.dump(

            report,

            f,

            ensure_ascii=False,

            indent=4

        )



    print()

    print(
        "✅ Quality report:"
    )

    print(output)




if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
