from pathlib import Path


PRODUCT_PATH = Path(
    "products"
)


def load_products():

    if not PRODUCT_PATH.exists():
        return []


    products = []


    for item in PRODUCT_PATH.iterdir():

        if item.is_dir():

            products.append(
                item.name
            )


    return sorted(products)