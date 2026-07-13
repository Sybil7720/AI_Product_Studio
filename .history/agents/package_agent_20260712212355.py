from pathlib import Path
from .product_context import get_product


def main():

    print("=" * 60)
    print("Package Agent V0.1")
    print("=" * 60)

    product = get_product()

    root = Path(f"products/{product}")
    package = root / "package"

    package.mkdir(parents=True, exist_ok=True)

    folders = [
        "amazon",
        "1688",
        "images",
        "video"
    ]

    for folder in folders:
        (package / folder).mkdir(parents=True, exist_ok=True)

    files = {
        "research.md": root / "research.md",
        "amazon/listing.md": Path("output/amazon/listing.md"),
        "1688/selling_points.md": Path("output/1688/selling_points.md"),
        "images/main_image_prompt.md": Path("output/images/main_image_prompt.md"),
        "video/script.md": Path("output/video/script.md"),
    }

    for target_name, source in files.items():
        if source.exists():
            target = package / target_name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                source.read_text(encoding="utf-8"),
                encoding="utf-8"
            )

    print()
    print("✅ Product package created")
    print(package)


if __name__ == "__main__":
    main()