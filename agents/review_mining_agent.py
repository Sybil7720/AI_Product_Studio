from .utils import (
    load_product_file,
    save_output
)

from .product_context import get_product, set_product



def analyze_reviews():

    product = get_product()


    competitor = load_product_file(
        "competitor/report.md"
    )


    score = load_product_file(
        "score.md"
    )


    result = {}


    result["pain_points"] = f"""
# Customer Pain Points


Product:

{product}



Based on competitor analysis:


Common Customer Problems:


## 1. Installation Difficulty


Users dislike complicated modification.


Opportunity:

Provide simple DIY installation.



## 2. Poor Visual Upgrade


Some accessories do not create obvious improvement.


Opportunity:

Show before / after transformation.



## 3. Low Quality Feeling


Customers worry about cheap materials.


Opportunity:

Emphasize:

- Material
- Texture
- Fitment



## 4. Compatibility Concern


Customers worry about wrong model.


Opportunity:

Clearly show compatible BMW models.


"""


    result["improvement"] = """
# Product Improvement Direction


## Design


Improve:

- More precise fit
- Better surface texture
- More premium appearance



## Marketing


Need:


Before:

"Carbon fiber cover"


After:

"Affordable BMW interior transformation"


## Content


Add:

- Installation video
- Real customer scene
- Comparison images


"""


    result["ideas"] = """
# New Product Ideas


Based on customer needs:


## Product Line Expansion


1.

BMW interior carbon fiber package


2.

Steering wheel trim


3.

Door handle cover


4.

Center console decoration


5.

Ambient light upgrade kit



Strategy:


Create BMW affordable modification ecosystem.


"""


    return result



def main():

    print("=" * 60)
    print("Review Mining Agent V0.1")
    print("=" * 60)


    product = get_product()
    result = analyze_reviews()


    save_output(
        f"products/{product}/output/review/customer_pain_points.md",
        result["pain_points"]
    )


    save_output(
        f"products/{product}/output/review/improvement_direction.md",
        result["improvement"]
    )


    save_output(
        f"products/{product}/output/review/new_product_ideas.md",
        result["ideas"]
    )


    print(
        "✅ Review analysis generated"
    )



if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
