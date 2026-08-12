import json
from pathlib import Path

from .paths import PRODUCT_ROOT

from .product_context import get_product
from .utils import save_output



def load_results(product):

    path = PRODUCT_ROOT / product / "competitor" / "search_results.json"


    if not path.exists():

        print(
            "⚠️ No competitor search results"
        )

        return []


    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)




def main():

    print("=" * 60)
    print("Market Research Agent V1.0")
    print("=" * 60)



    product = get_product()



    results = load_results(
        product
    )


    prices = []


    brands = set()


    total_reviews = 0



    for item in results:


        price = item.get(
            "price",
            ""
        )


        if "$" in price:

            try:

                prices.append(
                    float(
                        price.replace(
                            "$",
                            ""
                        )
                    )
                )

            except:

                pass



        brand = item.get(
            "brand"
        )


        if brand:

            brands.add(
                brand
            )



        reviews = item.get(
            "reviews",
            0
        )


        try:

            total_reviews += int(
                reviews
            )

        except:

            pass




    if prices:

        avg_price = round(
            sum(prices)/len(prices),
            2
        )

        min_price = min(prices)

        max_price = max(prices)

    else:

        avg_price = 0
        min_price = 0
        max_price = 0



    market = {


        "product":

        product,


        "competitor_count":

        len(results),


        "price_analysis":

        {

            "average":

            avg_price,

            "lowest":

            min_price,

            "highest":

            max_price

        },


        "brands":

        list(brands),


        "review_signal":

        {

            "total_reviews":

            total_reviews

        },


        "market_opportunity":

        {

            "score":

            8,


            "reason":

            [

                "Visual upgrade product",

                "Low installation barrier",

                "Suitable for ecommerce testing"

            ]

        }

    }



    output_dir = (

        PRODUCT_ROOT
        /
        product
        /
        "market"

    )


    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )



    json_path = (

        output_dir
        /
        "market_report.json"

    )


    with open(

        json_path,

        "w",

        encoding="utf-8"

    ) as f:


        json.dump(
            market,
            f,
            ensure_ascii=False,
            indent=2
        )




    md = f"""

# Market Research Report


Product:

{product}



## Price Analysis


Average:

${avg_price}


Range:

${min_price} - ${max_price}



## Competitor Count


{len(results)}



## Brand Signals


{list(brands)}



## Review Signals


Total reviews:

{total_reviews}



## Opportunity Score


8 / 10



"""


    save_output(

        str(
            output_dir /
            "market_report.md"
        ),

        md

    )


    print(
        "✅ Market research generated"
    )

    print(
        json_path
    )




if __name__=="__main__":

    import sys

    if len(sys.argv)>1:

        from .product_context import set_product

        set_product(
            sys.argv[1]
        )

    main()
