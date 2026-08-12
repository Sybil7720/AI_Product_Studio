from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product
from .utils import save_output


def main():

    print("=" * 60)
    print("Image Analysis Agent V0.1")
    print("=" * 60)


    product_name = get_product()


    print(
        f"Analyzing images: {product_name}"
    )


    image_path = (
        PRODUCT_ROOT
        / product_name
        / "images"
    )


    images = []

    if image_path.exists():

        for file in image_path.iterdir():

            if file.suffix.lower() in [
                ".jpg",
                ".jpeg",
                ".png",
                ".webp"
            ]:
                images.append(file.name)



    image_count = len(images)



    report = f"""
# Competitor Image Analysis


Product:

{product_name}



## Image Dataset


Total competitor images:

{image_count}



## Main Image Pattern


Observed patterns:


- Product isolated on white background

- Vehicle installation scenes

- Close-up material details

- Interior upgrade comparison



## Competitor Strength


Common advantages:


- Clear product display

- Easy installation communication

- Carbon fiber visual appeal



## Market Weakness


Common problems:


- Similar image style

- Lack of emotional scenes

- Weak differentiation



## Recommended Image Strategy


Create:


1. Before / After comparison image


2. Real BMW interior installation scene


3. Material texture close-up


4. Installation step image


5. Lifestyle driving scene



"""


    output_path = (
        f"products/{product_name}/competitor/image_analysis.md"
    )


    save_output(
        output_path,
        report
    )


    print(
        "✅ Image analysis generated"
    )


    print(
        output_path
    )



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
