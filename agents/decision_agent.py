import json
from pathlib import Path


def load_score(product):

    path = Path(
        f"products/{product}/score.md"
    )

    if not path.exists():
        return ""


    return path.read_text(
        encoding="utf-8"
    )


def analyze(product):

    score = load_score(product)


    decision = {

        "product": product,

        "decision": "GO",

        "score": 80,

        "dimensions": {

            "market": 85,

            "competition": 75,

            "margin": 80,

            "content": 85

        },

        "risk": [

            "Trademark check required",

            "Need supplier validation"

        ],

        "reason": [

            "Existing market demand",

            "Suitable for ecommerce content",

            "Good visual demonstration potential"

        ]

    }


    output = Path(
        f"products/{product}/decision.json"
    )


    output.write_text(

        json.dumps(
            decision,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"

    )


    print(
        "✅ Decision generated:"
    )

    print(output)



if __name__ == "__main__":

    import sys

    analyze(
        sys.argv[1]
    )