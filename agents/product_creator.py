from pathlib import Path
import shutil
import re
import time



PRODUCT_ROOT = Path(
    "products"
)



def slugify(name):

    name = name.lower()


    name = re.sub(
        r"[^a-z0-9]+",
        "_",
        name
    )


    name = name.strip("_")


    if not name:

        name = "new_product"


    return name



def create_product(

    image_file,

    product_name=None

):


    if product_name:

        slug = slugify(
            product_name
        )

    else:

        slug = (
            "product_"
            +
            str(
                int(
                    time.time()
                )
            )
        )



    product_dir = (

        PRODUCT_ROOT
        /
        slug

    )


    # 防止覆盖

    counter = 1

    original = product_dir


    while product_dir.exists():

        product_dir = Path(
            str(original)
            +
            "_"
            +
            str(counter)
        )

        counter += 1



    # 创建目录

    folders = [

        "input",

        "images",

        "vision",

        "market",

        "competitor",

        "generated",

        "package"

    ]


    for folder in folders:

        (
            product_dir
            /
            folder
        ).mkdir(
            parents=True,
            exist_ok=True
        )



    # 保存上传图片

    image_path = (

        product_dir
        /
        "input"
        /
        "product.jpg"

    )


    with open(
        image_path,
        "wb"
    ) as f:

        f.write(
            image_file.getbuffer()
        )



    # 同步到 images

    shutil.copy(

        image_path,

        product_dir
        /
        "images"
        /
        "product.jpg"

    )



    print(
        "Created product:",
        slug
    )


    return slug