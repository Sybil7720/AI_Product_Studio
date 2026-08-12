import json
from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product
from .utils import save_output



def load_json(path):

    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)




def main():

    print("=" * 60)
    print("Competitor Agent V1.5")
    print("=" * 60)



    product = get_product()



    print(
        "Analyzing competitors:",
        product
    )



    result_file = (

        PRODUCT_ROOT
        /
        product
        /
        "competitor"
        /
        "search_results.json"

    )


    if not result_file.exists():

        raise FileNotFoundError(
            result_file
        )



    competitors = load_json(
        result_file
    )



    report = f"""

# Competitor Analysis Report


## Product

{product}



## Competitor Products


"""



    prices = []



    for index, item in enumerate(
        competitors,
        1
    ):


        report += f"""

### Competitor {index}


Title:

{item.get('title')}


Platform:

{item.get('platform')}


Brand:

{item.get('brand')}


Price:

{item.get('price')}


Rating:

{item.get('rating')}


Reviews:

{item.get('reviews')}


"""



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




    if prices:

        avg = round(
            sum(prices) / len(prices),
            2
        )

    else:

        avg = "Unknown"



    report += f"""

## Market Analysis


Average competitor price:

${avg}



## Opportunity


Potential advantages:


1. Better product images


2. More detailed installation guide


3. Highlight carbon fiber material


4. Provide vehicle compatibility information


5. Create before/after transformation content



## Recommended Marketing


- Amazon A+ Content

- TikTok installation video

- Google Shopping ads

- Comparison images


"""



    output = (

        f"products/{product}/competitor/report.md"

    )


    save_output(
        output,
        report
    )



    print()

    print(
        "✅ Competitor report generated"
    )

    print(output)

if __name__=="__main__":

    import sys

    if len(sys.argv)>1:

        from .product_context import set_product

        set_product(
            sys.argv[1]
        )

    main()
