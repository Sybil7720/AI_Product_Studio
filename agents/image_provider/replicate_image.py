import replicate
import requests
from pathlib import Path


def generate_image(
    prompt,
    output_path
):

    print(
        "Generating Replicate image..."
    )


    output_path = Path(
        output_path
    )


    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )


    model = (
        "black-forest-labs/flux-schnell"
    )


    try:

        result = replicate.run(
            model,
            input={
                "prompt": prompt,
                "num_outputs": 1,
                "aspect_ratio": "1:1"
            }
        )


    except Exception as e:

        print(
            "Replicate generation failed:"
        )

        print(e)

        return None



    print(
        "Replicate result:",
        result
    )


    if isinstance(result, list):

        image_url = result[0]

    else:

        image_url = result



    image_url = str(
        image_url
    )


    print(
        "IMAGE URL:",
        image_url
    )


    try:

        response = requests.get(
            image_url,
            timeout=120
        )


    except Exception as e:

        print(
            "Download failed:"
        )

        print(e)

        return None



    if response.status_code != 200:

        print(
            "Download status:",
            response.status_code
        )

        return None



    content_type = response.headers.get(
        "content-type",
        ""
    )


    print(
        "CONTENT TYPE:",
        content_type
    )


    if not content_type.startswith(
        "image"
    ):

        print(
            "Not image response"
        )

        return None



    with open(
        output_path,
        "wb"
    ) as f:

        f.write(
            response.content
        )


    print(
        "Created:",
        output_path
    )


    return output_path