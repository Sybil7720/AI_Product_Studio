import json

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product
from .research_evidence import product_evidence
from .utils import save_research


def load_product_profile(product):
    path = PRODUCT_ROOT / product / "vision" / "product_profile.json"
    if not path.is_file():
        raise FileNotFoundError(f"Product profile not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def build_search_plan(product, evidence):
    keywords = evidence["search_keywords"]
    if not keywords.get("google"):
        base = " ".join(filter(None, (evidence["name"], evidence["category"]))).strip()
        keywords = {**keywords, "google": [base] if base else []}
    targets = ["competitor products", "observable listing prices", "customer review availability"]
    if evidence["materials"]:
        targets.append("documented material claims")
    if evidence["compatibility"]:
        targets.append("documented compatibility")
    if evidence["installation"]:
        targets.append("documented installation requirements")
    return {
        "product": product,
        "product_identity": evidence["identity"],
        "category": evidence["category"],
        "materials": evidence["materials"],
        "features": evidence["features"],
        "compatibility": evidence["compatibility"],
        "installation": evidence["installation"],
        "search_keywords": keywords,
        "research_targets": targets,
        "data_status": "research_plan",
    }


def build_research_report(evidence):
    def lines(values):
        return "\n".join(f"- {item}" for item in values) if values else "- Unknown / insufficient evidence"
    name = evidence["name"] or "Unknown product"
    return f"""# {name} Product Research Report

## Evidence status

This report is a deterministic research plan. Market claims require Search evidence.

## Product identity

- Category: {evidence['category'] or 'Unknown'}
- Chinese name: {evidence['identity']['name_cn'] or 'Unknown'}
- English name: {evidence['identity']['name_en'] or 'Unknown'}
- Japanese name: {evidence['identity']['name_jp'] or 'Unknown'}

## Explicit materials

{lines(evidence['materials'])}

## Explicit features

{lines(evidence['features'])}

## Explicit compatibility

{lines(evidence['compatibility'])}

## Explicit installation evidence

{lines(evidence['installation'])}

## Research boundary

No market size, demand, audience, pricing, or performance claim is asserted without evidence.
"""


def main():
    product = get_product()
    evidence = product_evidence(product, load_product_profile(product))
    plan = build_search_plan(product, evidence)
    output_dir = PRODUCT_ROOT / product / "research"
    output_dir.mkdir(parents=True, exist_ok=True)
    plan_path = output_dir / "competitor_search_plan.json"
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = save_research(product, build_research_report(evidence))
    print("Research plan created:", plan_path)
    print("Research report generated:", report_path)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
