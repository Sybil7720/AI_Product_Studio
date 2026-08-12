from pathlib import Path

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product


def main():

    print("=" * 60)
    print("Product Init Agent V0.1")
    print("=" * 60)


    product_name = get_product()


    product_path = (
        PRODUCT_ROOT
        / product_name
    )


    product_path.mkdir(
        parents=True,
        exist_ok=True
    )


    spec = (
        product_path
        / "spec.md"
    )


    if not spec.exists():

        spec.write_text(
f"""---
product_name: {product_name}

brand:

material:

category:

---

# Product Description


Please input product information.

""",
            encoding="utf-8"
        )


        print(
            "Created spec.md"
        )

    else:

        print(
            "spec.md already exists"
        )


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
