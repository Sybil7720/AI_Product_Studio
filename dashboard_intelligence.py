import json
from pathlib import Path


def load_intelligence(product):

    path = (
        Path("products")
        / product
        / "intelligence"
        / "strategy.json"
    )


    if not path.exists():

        return {}


    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)