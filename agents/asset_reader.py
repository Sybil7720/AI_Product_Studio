from pathlib import Path


PRODUCT_PATH = Path(
    "products"
)


# 可展示文本类型
TEXT_EXTENSIONS = [
    ".md",
    ".txt",
    ".json"
]


# 不需要展示的隐藏文件
IGNORE_FILES = [
    ".DS_Store",
]


def get_product_path(product):

    return (
        PRODUCT_PATH
        /
        product
    )



def get_asset_list(product):

    """
    获取产品所有可展示资产
    """

    base = get_product_path(product)


    assets = []


    if not base.exists():

        return assets



    for file in base.rglob("*"):


        # 跳过隐藏文件

        if file.name.startswith("."):

            continue



        # 只处理文件

        if not file.is_file():

            continue



        # 只展示文本资产

        if file.suffix.lower() not in TEXT_EXTENSIONS:

            continue



        assets.append(

            str(
                file.relative_to(base)
            )

        )



    return sorted(
        assets
    )




def read_asset(product, file):

    """
    读取指定资产内容
    """


    path = (

        get_product_path(product)

        /

        file

    )



    if not path.exists():

        return (
            "Asset not found"
        )



    # 防止读取图片等异常文件

    if path.suffix.lower() not in TEXT_EXTENSIONS:

        return (
            "Unsupported asset type"
        )



    try:


        with open(

            path,

            "r",

            encoding="utf-8"

        ) as f:


            return f.read()



    except Exception as e:


        return (

            f"Read error: {e}"

        )




def get_asset_info(product):

    """
    返回产品资产信息
    """

    assets = get_asset_list(
        product
    )


    return {

        "product": product,

        "count": len(assets),

        "files": assets

    }




if __name__ == "__main__":


    product = (
        "bmw_gear_shift_cover"
    )


    print(
        "Product Assets:"
    )


    result = get_asset_list(
        product
    )


    for item in result:

        print(
            "-",
            item
        )


    print()


    print(
        "Total:",
        len(result)
    )