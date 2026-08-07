import json
from pathlib import Path
from .product_context import get_product, set_product

from .image_provider.provider_loader import get_provider



def load_tasks(product):

    path = (
        Path("products")
        /
        product
        /
        "generated"
        /
        "image_tasks.json"
    )


    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)




def generate_images(product):


    image_generator = get_provider()


    data = load_tasks(
        product
    )
    results = []


    output = (
        Path("products")
        /
        product
        /
        "generated"
        /
        "images"
    )


    output.mkdir(
        parents=True,
        exist_ok=True
    )


    for item in data["images"]:


        filename = (
            item["name"]
            +
            ".png"
        )


        image_path = (
            output
            /
            filename
        )


        print(
            "Generating:",
            filename
        )


        result = image_generator(
            item["prompt"],
            image_path
        )


        results.append(
            {
                "name": item["name"],
                "status": 
                    "success" if result else "failed"
           }
        )

        if result:

          status = "success"

        else:

          status = "failed"

    status_file = (
         Path("products")
         /
         product
         /
         "generated"
         /
         "image_status.json"
    )


    with open(
         status_file,
         "w",
         encoding="utf-8"
    ) as f:

         json.dump(
             {
                 "product": product,
                 "images": results
            },
            f,
            ensure_ascii=False,
            indent=4
       )
    return output




def main():

    print("=" * 60)

    print(
        "Image API Agent V0.3"
    )

    print("=" * 60)



    product = get_product()


    output = generate_images(
        product
    )


    print(
        "\n✅ Generated images:"
    )


    print(
        output
    )



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
