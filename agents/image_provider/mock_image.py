from pathlib import Path
from PIL import Image, ImageDraw


def generate_image(
    prompt,
    output_path
):

    print(
        "Generating Mock PNG image..."
    )


    output_path = Path(
        output_path
    )


    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )


    # create fake ecommerce image

    img = Image.new(
        "RGB",
        (1024,1024),
        "white"
    )


    draw = ImageDraw.Draw(
        img
    )


    draw.text(
        (100,450),
        "AI PRODUCT IMAGE\n\n"
        + prompt[:80],
        fill="black"
    )


    img.save(
        output_path,
        "PNG"
    )


    print(
        "Created mock png:",
        output_path
    )


    return output_path