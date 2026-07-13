from pathlib import Path
import shutil

from .product_context import get_product

def main():

    print("=" * 60)
    print("Package Agent V0.1")
    print("=" * 60)


    product_name = get_product()


    product_path = (
        Path("products")
        / product_name
    )


    package_path = (
        product_path
        / "package"
    )


    package_path.mkdir(
        parents=True,
        exist_ok=True
    )


    print(f"Packaging product: {product_name}")

if __name__ == "__main__":
    main()