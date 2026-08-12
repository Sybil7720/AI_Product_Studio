import json

from .content_evidence import build_content_evidence
from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product


def build_memory(product, evidence=None):
    evidence = evidence or build_content_evidence(product)
    return {
        "product": product,
        "verified_evidence": {key: evidence[key] for key in (
            "identity", "category", "materials", "features", "compatibility",
            "installation", "dimensions", "package_contents",
        )},
        "source_status": dict(evidence["source_status"]),
        "decision": dict(evidence["decision"]),
        "missing_fields": list(evidence["missing_fields"]),
        "research_summary": {
            "summary": "",
            "source": "research_pipeline",
            "data_status": evidence["source_status"]["market"],
            "verified": False,
        },
        "core_strategy": {"selling_angles": [], "target_customer": [], "visual_style": []},
    }


def save_memory(memory):
    product = get_product()
    output = PRODUCT_ROOT / product / "brain" / "product_memory.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(memory, ensure_ascii=False, indent=2), encoding="utf-8")
    return output


def main():
    product = get_product()
    print("Product memory created:", save_memory(build_memory(product)))


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1: set_product(sys.argv[1])
    main()
