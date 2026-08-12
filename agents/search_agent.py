import json
from pathlib import Path

from .paths import PRODUCT_ROOT

from .product_context import get_product, set_product
from .search_provider.provider_loader import get_provider



def load_search_plan(product):


    path = (

        PRODUCT_ROOT
        /
        product
        /
        "research"
        /
        "competitor_search_plan.json"

    )


    with open(

        path,

        "r",

        encoding="utf-8"

    ) as f:

        return json.load(f)




def main():


    print("=" * 60)

    print("Search Agent V1.0")

    print("=" * 60)



    product = get_product()


    provider = get_provider()



    plan = load_search_plan(

        product

    )



    keywords = plan.get(

        "search_keywords",

        {}

    )



    results = []



    for keyword in keywords.get(

        "google",

        []

    )[:3]:


        data = provider(

            keyword,

            "Google"

        )


        results.extend(

            data

        )



    output_dir = (

        PRODUCT_ROOT
        /
        product
        /
        "competitor"

    )


    output_dir.mkdir(

        parents=True,

        exist_ok=True

    )


    output = (

        output_dir
        /
        "search_results.json"

    )


    with open(

        output,

        "w",

        encoding="utf-8"

    ) as f:


        json.dump(

            results,

            f,

            ensure_ascii=False,

            indent=2

        )


    print()

    print(

        "✅ Search results saved:"

    )

    print(output)



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
