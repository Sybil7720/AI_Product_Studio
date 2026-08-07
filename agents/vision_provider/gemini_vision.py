import os
import json
from pathlib import Path

from google import genai
from google.genai import types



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



def analyze_image(image_path):


    print(
        "Analyzing image with Gemini Vision..."
    )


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


    with open(
        image_file,
        "rb"
    ) as f:

        image_bytes = f.read()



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



    model = os.getenv(
        "GEMINI_MODEL",
        "mini-2.0-flash-001"
    )



    response = client.models.generate_content(
    model="gemini-flash-latest",
    contents=[
        types.Part.from_bytes(
            data=image_bytes,
            mime_type="image/jpeg"
        ),
        prompt
    ]
)



    text = response.text



    text = clean_json(
        text
    )



    try:

        result = json.loads(
            text
        )


    except Exception:

        result = {

            "raw_response":

            text

        }



    result["source"] = str(
        image_path
    )


    return result