"""Deterministic, product-scoped evidence adapter for legacy content Agents."""

import json

from .paths import PRODUCT_ROOT
from .research_evidence import clean_list, product_evidence
from .utils import parse_front_matter


SPEC_ALIASES = {
    "materials": ("materials", "material"),
    "features": ("features", "explicit_features"),
    "compatibility": ("compatibility", "fitment", "models"),
    "installation": ("installation", "installation_steps", "mounting"),
    "dimensions": ("dimensions", "size"),
    "package_contents": ("package_contents", "accessories"),
}


def _load(path, default=None):
    if not path.is_file():
        return {} if default is None else default
    value = json.loads(path.read_text(encoding="utf-8"))
    return value


def _spec_evidence(root):
    path = root / "spec.md"
    if not path.is_file():
        return {}
    parsed, _ = parse_front_matter(path.read_text(encoding="utf-8"))
    return parsed if isinstance(parsed, dict) else {}


def build_content_evidence(product, profile=None, market=None, decision=None):
    root = PRODUCT_ROOT / product
    profile = profile if isinstance(profile, dict) else _load(root / "vision" / "product_profile.json")
    market = market if isinstance(market, dict) else _load(root / "market" / "market_report.json")
    decision = decision if isinstance(decision, dict) else _load(root / "decision.json")
    facts = product_evidence(product, profile)
    spec = _spec_evidence(root)
    spec_values = {}
    for field, aliases in SPEC_ALIASES.items():
        explicit = []
        for alias in aliases:
            explicit.extend(clean_list(spec.get(alias)))
        spec_values[field] = clean_list(explicit)
        facts[field] = clean_list([*explicit, *facts[field]])
    market_status = str(market.get("data_status") or "unknown")
    if market_status not in {"mock", "observed", "insufficient_evidence", "unknown"}:
        market_status = "unknown"
    missing = [
        key for key in ("name", "category", "materials", "features", "compatibility", "installation")
        if not facts.get(key)
    ]
    fact_records = []
    for kind in ("materials", "features", "compatibility", "installation", "dimensions", "package_contents"):
        for value in facts[kind]:
            source = f"spec.front_matter.{kind}" if value in spec_values[kind] else f"product_profile.{kind}"
            fact_records.append({"kind": kind, "value": value, "source": source})
    evidence = {
        "product": product,
        "identity": facts["identity"],
        "name": facts["name"] or None,
        "category": facts["category"] or None,
        "materials": facts["materials"],
        "features": facts["features"],
        "compatibility": facts["compatibility"],
        "installation": facts["installation"],
        "dimensions": facts["dimensions"],
        "package_contents": facts["package_contents"],
        "facts": fact_records,
        "source_status": {
            "product_profile": "observed" if profile else "insufficient_evidence",
            "structured_spec": "observed" if spec else "insufficient_evidence",
            "market": market_status,
            "decision": str(decision.get("status") or "unknown"),
        },
        "decision": {
            "status": str(decision.get("status") or "unknown"),
            "result": decision.get("decision") or "UNKNOWN",
            "score": decision.get("score"),
        },
        "decision_status": str(decision.get("status") or "unknown"),
        "missing_fields": missing,
        "pricing": "requires_manual_input",
        "customer_profile": [],
        "market_opportunity": None,
        "competitive_advantages": [],
    }
    evidence["safe_phrases"] = fact_lines(evidence)
    return evidence


def fact_lines(evidence, language="en"):
    labels = {
        "en": {"materials": "Material", "features": "Feature", "compatibility": "Compatibility", "installation": "Installation", "dimensions": "Dimensions", "package_contents": "Package contents"},
        "zh": {"materials": "材质", "features": "特征", "compatibility": "适配", "installation": "安装", "dimensions": "尺寸", "package_contents": "包装内容"},
    }[language]
    return [f"{labels[item['kind']]}: {item['value']}" for item in evidence.get("facts", [])]


def legacy_header():
    return "UNVERIFIED LEGACY CONTENT\nRequires human review"
