import os
import base64

from pathlib import Path

from openai import OpenAI

from ..paths import load_project_dotenv

load_project_dotenv()



def generate_image(
    prompt,
    output_path
):

    client = OpenAI(
        api_key=os.getenv(
            "OPENAI_API_KEY"
        )
    )

    result = client.images.generate(
        model="gpt-image-1",
        prompt=prompt,
        size="1024x1024"
    )

    image_base64 = result.data[0].b64_json

    image_bytes = base64.b64decode(
        image_base64
    )

    with open(
        output_path,
        "wb"
    ) as f:
        f.write(image_bytes)

    return output_path