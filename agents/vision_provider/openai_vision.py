import os
import json
import base64
from typing import Dict, Any

from openai import OpenAI



def encode_image(
    image_path: str
) -> str:


    with open(
        image_path,
        "rb"
    ) as image_file:


        encoded = base64.b64encode(
            image_file.read()
        )


    return encoded.decode(
        "utf-8"
    )





def analyze_image(
    image_path: str
) -> Dict[str, Any]:


    print(
        "Analyzing image with OpenAI Vision..."
    )


    api_key = os.getenv(
        "OPENAI_API_KEY"
    )


    if not api_key:

        raise ValueError(
            "OPENAI_API_KEY not found"
        )



    client = OpenAI(
        api_key=api_key
    )



    image_base64 = encode_image(
        image_path
    )



    prompt = """

You are an expert ecommerce product researcher.

Analyze this product image.

Return ONLY valid JSON.

Identify:

- Chinese product name
- English product name
- Japanese product name
- Category
- Materials
- Features
- Customer type
- Search keywords for:
  Google
  Amazon US
  Amazon Japan
  eBay
  1688


Return format:

{
"name_cn":"",
"name_en":"",
"name_jp":"",
"category":"",
"materials":[],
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



    response = client.chat.completions.create(

        model="gpt-4.1-mini",


        messages=[

            {

                "role":
                "system",

                "content":
                "You are a professional ecommerce product analyst."

            },


            {

                "role":
                "user",

                "content":[


                    {

                        "type":
                        "text",

                        "text":
                        prompt

                    },


                    {

                        "type":
                        "image_url",

                        "image_url":{

                            "url":
                            f"data:image/jpeg;base64,{image_base64}"

                        }

                    }


                ]

            }

        ],


        temperature=0.2

    )



    content = (
        response
        .choices[0]
        .message
        .content
    )



    if not content:

        return {

            "error":
            "No response from OpenAI",

            "source":
            image_path

        }



    try:

        result = json.loads(
            content
        )


    except Exception:


        result = {

            "raw_analysis":
            content

        }



    result["source"] = image_path


    return result