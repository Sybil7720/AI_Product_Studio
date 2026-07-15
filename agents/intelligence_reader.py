from pathlib import Path
import json



PRODUCTS = Path(
    "products"
)


RELEASE = Path(
    "release"
)




def read_text(path):

    if not path.exists():
        return ""


    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return f.read()






def find_release_package(product):


    name = (
        product +
        "_AI_Package"
    )


    path = RELEASE / name


    if path.exists():

        return path


    return None






def read_memory(product):


    path = (
        PRODUCTS
        /
        product
        /
        "brain"
        /
        "product_memory.json"
    )


    if not path.exists():

        return {}



    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)






def read_intelligence(product):


    product_path = (
        PRODUCTS /
        product
    )


    release_path = find_release_package(
        product
    )



    data = {

        "product":product,

        "score":
            read_text(
                product_path /
                "score.md"
            ),


        "research":
            read_text(
                product_path /
                "research.md"
            ),


        "memory":
            read_memory(
                product
            ),


        "positioning":"",

        "customer_profile":"",

        "differentiation":""

    }



    if release_path:


        strategy = (
            release_path /
            "06_Strategy"
        )


        data["positioning"] = read_text(
            strategy /
            "positioning.md"
        )


        data["customer_profile"] = read_text(
            strategy /
            "customer_profile.md"
        )


        data["differentiation"] = read_text(
            strategy /
            "differentiation.md"
        )


    return data






if __name__ == "__main__":


    result = read_intelligence(
        "bmw_gear_shift_cover"
    )


    print(
        json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        )
    )