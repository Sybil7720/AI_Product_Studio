import os
import json
from pathlib import Path

from ..paths import load_project_dotenv


def _load_gemini_sdk():
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        dependency = getattr(exc, "name", None) or "google-genai"
        raise RuntimeError(
            f"Provider unavailable. Missing dependency: {dependency}. "
            "Install project dependencies or use a non-Gemini feature."
        ) from None
    return genai, types



def clean_json(text):

    text = text.strip()

    if text.startswith("```"):

        text = (
            text
            .replace("```json", "")
            .replace("```", "")
            .strip()
        )

    return text


def analyze_with_prompt(image_path, prompt):

    load_project_dotenv()
    genai, types = _load_gemini_sdk()

    api_key = os.getenv(
        "GEMINI_API_KEY"
    )

    if not api_key:

        raise ValueError(
            "GEMINI_API_KEY missing"
        )

    client = genai.Client(
        api_key=api_key
    )

    image_file = Path(
        image_path
    )

    mime_type = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp"
    }.get(
        image_file.suffix.lower(),
        "image/jpeg"
    )

    with open(
        image_file,
        "rb"
    ) as f:

        image_bytes = f.read()

    response = client.models.generate_content(
        model="gemini-flash-latest",
        contents=[
            types.Part.from_bytes(
                data=image_bytes,
                mime_type=mime_type
            ),
            prompt
        ]
    )

    text = clean_json(
        response.text
    )

    try:

        return json.loads(
            text
        )

    except Exception:

        return {
            "raw_response": text
        }



def analyze_image(image_path):


    print(
        "Analyzing image with Gemini Vision..."
    )


    prompt = """

You are an ecommerce product research expert.

Analyze this product image.

Return ONLY JSON.

Need:

- Chinese product name
- English product name
- Japanese product name
- Category
- Material
- Features
- Customer
- Search keywords

Keywords should include:

Google Shopping
Amazon US
Amazon Japan
eBay
1688


Format:

{
"name_cn":"",
"name_en":"",
"name_jp":"",
"category":"",
"material":[],
"features":[],
"customer":[],
"keywords":{
"google":[],
"amazon_us":[],
"amazon_jp":[],
"ebay":[],
"1688":[]
}
}

"""



    result = analyze_with_prompt(
        image_path,
        prompt
    )



    result["source"] = str(
        image_path
    )


    return result
