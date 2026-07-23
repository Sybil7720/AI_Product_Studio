import requests
from pathlib import Path


API_URL = (
    "https://api-inference.huggingface.co/models/"
    "black-forest-labs/FLUX.1-schnell"
)


def generate_image(
    prompt,
    output_path
):

    print("Generating Flux image...")
    print(prompt[:100])


    output_path = Path(
        output_path
    )


    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )


    response = requests.post(
        API_URL,
        json={
            "inputs": prompt
        },
        timeout=120
    )


    if response.status_code != 200:

        raise Exception(
            response.text
        )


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