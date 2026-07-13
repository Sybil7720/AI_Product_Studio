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
        output_path = Path("output")


    mapping = {

        "amazon": [
            "amazon/listing.md"
        ],

        "1688": [
            "1688/title.md",
            "1688/selling_points.md"
        ],

        "images": [
            "images/main_image_prompt.md",
            "images/detail_image_prompt.md",
            "images/scene_image_prompt.md",
            "images/international_prompt.md"
        ],

        "video": [
            "video/script.md",
            "video/storyboard.md",
            "video/ai_video_prompt.md"
        ]

    }
        for folder, files in mapping.items():

        target_folder = (
            package_path
            / folder
        )


        target_folder.mkdir(
            parents=True,
            exist_ok=True
        )


        for file in files:

            source = (
                output_path
                / file
            )


            if source.exists():

                shutil.copy(
                    source,
                    target_folder
                )

                print(
                    f"Copied: {file}"
                )

            else:

                print(
                    f"Missing: {file}"
                )

if __name__ == "__main__":
    main()