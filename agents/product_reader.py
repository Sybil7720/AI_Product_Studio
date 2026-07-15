from pathlib import Path
import json


PRODUCTS_PATH = Path(
    "products"
)


TEXT_EXTENSIONS = [
    ".md",
    ".txt",
    ".json"
]



IGNORE_FILES = [
    ".DS_Store"
]



def get_products():

    """
    获取产品列表
    """

    if not PRODUCTS_PATH.exists():
        return []


    products = []


    for item in PRODUCTS_PATH.iterdir():

        if item.is_dir():

            if item.name.startswith("."):
                continue

            products.append(
                item.name
            )


    return sorted(products)




# Dashboard兼容

def list_products():

    return get_products()





def get_product_path(product):

    return (
        PRODUCTS_PATH
        /
        product
    )





def scan_product_assets(product):

    """
    扫描产品文件
    """

    base = get_product_path(
        product
    )


    assets = []


    if not base.exists():

        return []



    for file in base.rglob("*"):


        if not file.is_file():

            continue



        if file.name in IGNORE_FILES:

            continue



        if file.name.startswith("."):

            continue



        if file.suffix.lower() not in TEXT_EXTENSIONS:

            continue



        assets.append(

            {
                "name":file.name,

                "path":str(
                    file.relative_to(base)
                )

            }

        )


    return sorted(
        assets,
        key=lambda x:x["path"]
    )






def get_product_info(product):

    """
    产品基础信息
    """


    assets = scan_product_assets(
        product
    )


    return {

        "product":product,

        "asset_count":len(assets),

        "assets":assets

    }





def read_product(product):

    """
    Dashboard产品详情使用
    """


    return get_product_info(
        product
    )





def read_asset(
    product,
    asset_path
):


    path = (

        get_product_path(product)

        /

        asset_path

    )


    if not path.exists():

        return None



    if path.suffix.lower() not in TEXT_EXTENSIONS:

        return None



    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:


        return f.read()






if __name__ == "__main__":


    print(
        "Products:"
    )


    print(
        get_products()
    )


    product = (
        "bmw_gear_shift_cover"
    )


    print()


    print(
        "Assets:"
    )


    assets = scan_product_assets(
        product
    )


    for item in assets:

        print(
            "-",
            item["path"]
        )


    print()

    print(
        "Total:",
        len(assets)
    )