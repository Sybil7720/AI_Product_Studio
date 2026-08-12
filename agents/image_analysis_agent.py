from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product
from .utils import save_output


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


def build_inventory_report(product, image_names):
    inventory = "\n".join(f"- {name}" for name in image_names) or "- None"
    availability = "available" if image_names else "unavailable"
    return f"""# Product Image Inventory

Product: {product}

Image data status: {availability}
Image count: {len(image_names)}

## Files

{inventory}

## Analysis boundary

No visual facts were inferred. Layout, materials, scenes, installation, compatibility,
quality, and styling require an explicit visual-analysis provider.
"""


def main():
    product = get_product()
    directory = PRODUCT_ROOT / product / "images"
    names = sorted(
        path.name for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    ) if directory.is_dir() else []
    output = f"products/{product}/competitor/image_analysis.md"
    save_output(output, build_inventory_report(product, names))
    print("Image inventory generated:", output)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
