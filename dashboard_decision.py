import json
from pathlib import Path


def load_decision(product):

    path = (
        Path("products")
        / product
        / "decision.json"
    )


    if not path.exists():

        return {
            "decision": "N/A",
            "score": 0,
            "dimensions": {},
            "risk": [],
            "reason": []
        }


    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)