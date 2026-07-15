from agents.product_reader import (
    get_product_info,
    read_asset
)


from pathlib import Path
import json



def load_product_detail(product):


    info = get_product_info(
        product
    )


    brain_path = (
        Path("products")
        /
        product
        /
        "brain"
        /
        "product_memory.json"
    )


    brain = {}


    if brain_path.exists():

        with open(
            brain_path,
            "r",
            encoding="utf-8"
        ) as f:

            brain = json.load(f)



    return {

        "info": info,

        "brain": brain

    }