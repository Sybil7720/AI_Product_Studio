import json

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product
from .utils import save_output


def build_review_summary(product, reviews=None):
    reviews = [item for item in (reviews or []) if isinstance(item, dict)]
    return {
        "product": product,
        "reviews_available": bool(reviews),
        "review_count": len(reviews),
        "pain_points": [],
        "preferences": [],
        "improvement_ideas": [],
        "data_status": "review_evidence_available" if reviews else "insufficient_evidence",
    }


def main():
    product = get_product()
    review_path = PRODUCT_ROOT / product / "research" / "customer_reviews.json"
    reviews = json.loads(review_path.read_text(encoding="utf-8")) if review_path.is_file() else []
    summary = build_review_summary(product, reviews)
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    save_output(f"products/{product}/output/review/customer_pain_points.md", text)
    save_output(f"products/{product}/output/review/improvement_direction.md", text)
    save_output(f"products/{product}/output/review/new_product_ideas.md", text)
    print("Review evidence summary generated")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
