import json
from pathlib import Path
from .product_context import get_product, set_product



def load_json(path):

    if not path.exists():

        return {}


    return json.loads(

        path.read_text(
            encoding="utf-8"
        )

    )



def analyze(product):


    base = Path(
        f"products/{product}"
    )


    vision = load_json(

        base /
        "vision" /
        "product_profile.json"

    )


    market = load_json(

        base /
        "market" /
        "market_report.json"

    )


    competitors = load_json(

        base /
        "competitor" /
        "search_results.json"

    )


    category = vision.get(
        "category",
        ""
    )


    features = vision.get(
        "features",
        []
    )



    competitor_count = len(
        competitors
    )



    price = market.get(

        "price_analysis",

        {}

    )


    avg_price = price.get(

        "average",

        0

    )



    # ----------------
    # scoring
    # ----------------


    market_score = 70


    if competitor_count > 0:

        market_score += 10



    if avg_price >= 20:

        market_score += 5



    competition_score = 80


    if competitor_count > 20:

        competition_score -= 20



    margin_score = 75


    if avg_price >= 25:

        margin_score += 10



    content_score = 80


    visual_words = [

        "carbon",

        "fiber",

        "texture",

        "design",

        "upgrade"

    ]


    feature_text = " ".join(

        features

    ).lower()



    for word in visual_words:

        if word in feature_text:

            content_score += 2



    content_score = min(

        content_score,

        95

    )



    total = round(

        (

            market_score +

            competition_score +

            margin_score +

            content_score

        )

        /

        4

    )



    if total >= 80:

        decision = "GO"


    elif total >= 60:

        decision = "TEST"


    else:

        decision = "NO"



    result = {


        "product":

        product,


        "category":

        category,


        "decision":

        decision,


        "score":

        total,


        "dimensions":

        {

            "market":

            market_score,


            "competition":

            competition_score,


            "margin":

            margin_score,


            "content":

            content_score

        },


        "market_data":

        {

            "competitor_count":

            competitor_count,


            "average_price":

            avg_price

        },


        "advantages":

        [

            "Clear visual upgrade",

            "Easy ecommerce demonstration",

            "Suitable for content marketing"

        ],


        "risk":

        [

            "Vehicle compatibility required",

            "Need supplier validation",

            "Need trademark check"

        ]

    }



    output = (

        base /
        "decision.json"

    )


    output.write_text(

        json.dumps(

            result,

            indent=4,

            ensure_ascii=False

        ),

        encoding="utf-8"

    )




    # Markdown report


    report = f"""

# AI Product Decision Report


## Product

{product}



## Decision

{decision}



## Score

{total}/100



## Dimensions


Market:

{market_score}



Competition:

{competition_score}



Margin:

{margin_score}



Content:

{content_score}



## Market


Competitors:

{competitor_count}


Average price:

${avg_price}



## Advantages


- Clear visual upgrade

- Easy installation

- Suitable for ecommerce content



## Risks


- Vehicle compatibility

- Supplier verification

- Trademark check



"""


    report_path = (

        base /
        "decision_report.md"

    )


    report_path.write_text(

        report,

        encoding="utf-8"

    )



    print(
        "✅ Decision generated:"
    )

    print(output)

    print(report_path)




def main():
    analyze(get_product())


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
