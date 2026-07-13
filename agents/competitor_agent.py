from pathlib import Path

from .product_context import get_product
from .utils import save_output


def main():

    print("=" * 60)
    print("Competitor Agent V0.1")
    print("=" * 60)


    product_name = get_product()


    print(
        f"Analyzing competitors: {product_name}"
    )


    report = f"""
# Competitor Analysis Report


Product:

{product_name}



## Market Overview


Category:

Automotive Interior Modification



## Competitor Analysis


### Competitor 1


Strength:

- Strong brand recognition
- Large number of reviews
- Mature listing


Weakness:

- Generic design
- Limited customization



### Competitor 2


Strength:

- Low price
- Many variants


Weakness:

- Weak product presentation
- Poor visual content



## Opportunity


Recommended differentiation:


1. Better product images

2. Installation demonstration

3. Before / After comparison

4. Highlight material quality



## Content Strategy


Suitable formats:


- TikTok short video

- Amazon A+ images

- Installation tutorial

- Comparison video


"""


    output_path = (
        f"products/{product_name}/competitor/report.md"
    )


    save_output(
        output_path,
        report
    )


    print(
        "✅ Competitor report generated"
    )


    print(
        output_path
    )


if __name__ == "__main__":
    main()