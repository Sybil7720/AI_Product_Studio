import argparse
import json
import re
from datetime import datetime

from agents.export.export_agent import json_fingerprint
from agents.export.package_metadata_builder import load_package_metadata

from .copy_quality import load_copy_policy, safe_phrase_for_fact
from .draft_agent import draft_fingerprint, load_listing_draft
from .fact_builder import (
    _atomic_write,
    fact_envelope_fingerprint,
    listing_paths,
    load_fact_envelope,
)


SCHEMA_VERSION = "2.0"
UNSUPPORTED_MODIFIERS = (
    "premium", "professional", "best seller", "hot sale", "high quality",
    "ultra durable", "long lasting", "strong", "powerful", "fast", "easy",
    "quick", "perfect", "universal", "military grade", "爆款", "热销",
    "durable", "high performance", "高品质", "强劲", "快速", "快充",
    "完美", "通用", "全系", "易安装", "轻松安装", "快速安装", "无需工具",
    "耐用", "高性能", "高端", "强力", "便捷", "轻松", "精准", "专业",
    "升级", "优质", "精选", "best", "upgrade",
)
MATERIAL_MISREPRESENTATIONS = (
    "real carbon fiber", "genuine carbon fiber", "carbon fiber material",
    "真碳纤维", "纯碳纤维",
)
NUMBER_PATTERN = re.compile(r"(?<![\w])\d+(?:[.,×xX*]\d+)*", re.UNICODE)


def _all_copy(draft):
    yield "title", draft.get("title", {}).get("generated_text", ""), draft.get("title", {}).get("source_fact_ids", [])
    for index, item in enumerate(draft.get("selling_points", [])):
        yield f"selling_points[{index}]", item.get("generated_text", ""), item.get("source_fact_ids", [])


def _numbers(text):
    return {match.group(0).casefold().replace(" ", "") for match in NUMBER_PATTERN.finditer(str(text))}


def _field_result(field, status, messages=None):
    return {"field": field, "status": status, "messages": messages or []}


def _normalized_copy(value):
    return re.sub(r"[\s,，。;；:：、·_\-/]+", "", str(value)).casefold()


def _copy_is_entailed(field, text, cited_facts, policy):
    normalized = _normalized_copy(text)
    if field.startswith("selling_points") and cited_facts and all(
        fact.get("claim_type") == "compatibility" for fact in cited_facts
    ):
        expected = "适用于 " + "、".join(
            str(fact.get("value", "")).strip() for fact in cited_facts
        )
        return normalized == _normalized_copy(expected)
    allowed = []
    for fact in cited_facts:
        exact = str(fact.get("value", ""))
        safe, _, _ = safe_phrase_for_fact(fact, policy)
        allowed.extend((exact, safe))
        if fact.get("claim_type") == "material":
            allowed.append(safe.removesuffix(" 材质"))
    if field.startswith("selling_points"):
        return normalized in {_normalized_copy(item) for item in allowed if item}
    residue = normalized
    for item in sorted({_normalized_copy(item) for item in allowed if item}, key=len, reverse=True):
        residue = residue.replace(item, "")
    return not residue


def validate_listing_document(draft, envelope, metadata, policy, now=None):
    """Validate one draft-like document without reading or writing product files."""
    if not isinstance(draft, dict) or not draft:
        raise ValueError("Listing document is required")
    if not isinstance(envelope, dict):
        raise ValueError("Listing Fact Envelope is required")
    if not isinstance(metadata, dict):
        raise ValueError("Package Metadata is required")
    if not isinstance(policy, dict):
        raise ValueError("Copy Policy is required")
    product = draft.get("product", "")
    platform = draft.get("platform", "1688")
    errors = []
    warnings = []
    field_results = []
    facts = {item.get("fact_id"): item for item in envelope.get("verified_facts", [])}
    fact_text = " ".join(str(item.get("value", "")) for item in facts.values())
    allowed_numbers = _numbers(fact_text)
    verified_brand = {
        str(item.get("value", "")).casefold()
        for item in facts.values() if item.get("field") == "brand"
    }

    current_draft_fingerprint = draft_fingerprint(draft)
    if draft.get("draft_fingerprint") != current_draft_fingerprint:
        errors.append("stored Draft fingerprint does not match current Draft content")
    if draft.get("source_fact_envelope", {}).get("fingerprint") != fact_envelope_fingerprint(envelope):
        errors.append("Listing Fact Envelope changed; rebuild Draft")
    if draft.get("source_package_metadata", {}).get("fingerprint") != json_fingerprint(metadata):
        errors.append("Package Metadata changed; Draft is stale")
    if draft.get("copy_policy", {}).get("fingerprint") != json_fingerprint(policy):
        errors.append("Copy Policy changed; rebuild Draft")

    point_ids = [item.get("point_id") for item in draft.get("selling_points", [])]
    if any(not point_id for point_id in point_ids):
        errors.append("every Selling Point requires a stable point_id")
    if len(point_ids) != len(set(point_ids)):
        errors.append("Selling Point IDs must be unique")

    for field, text, source_ids in _all_copy(draft):
        messages = []
        missing = [fact_id for fact_id in source_ids if fact_id not in facts]
        if not source_ids:
            messages.append("copy has no Fact provenance")
        if missing:
            messages.append(f"unknown fact IDs: {', '.join(missing)}")
        cited_facts = [facts[fact_id] for fact_id in source_ids if fact_id in facts]
        if cited_facts and not _copy_is_entailed(field, text, cited_facts, policy):
            messages.append("copy contains content not entailed by its cited Facts")
        leaked_numbers = sorted(_numbers(text) - allowed_numbers)
        if leaked_numbers:
            messages.append(f"unsupported numbers: {', '.join(leaked_numbers)}")
        lowered = str(text).casefold()
        modifiers = sorted({term for term in UNSUPPORTED_MODIFIERS if term in lowered})
        if modifiers:
            messages.append(f"unsupported modifiers: {', '.join(modifiers)}")
        material_claims = sorted({term for term in MATERIAL_MISREPRESENTATIONS if term in lowered})
        if material_claims:
            messages.append(f"material misrepresentation: {', '.join(material_claims)}")
        if not verified_brand:
            # Deterministic protection: capitalized Latin tokens must already occur in a cited Fact.
            cited_text = " ".join(str(facts[item]["value"]) for item in source_ids if item in facts).casefold()
            candidates = set(re.findall(r"\b[A-Z][A-Za-z0-9-]{2,}\b", str(text)))
            leaked = sorted(item for item in candidates if item.casefold() not in cited_text and item not in {"USB", "ABS"})
            if leaked:
                messages.append(f"unverified brand/model terms: {', '.join(leaked)}")
        if messages:
            errors.extend(f"{field}: {message}" for message in messages)
            field_results.append(_field_result(field, "failed", messages))
        else:
            field_results.append(_field_result(field, "pass"))

    metadata_assets = set(
        metadata.get("platform_fields", {}).get(platform, {}).get("image_assets", {}).get("value", [])
    )
    draft_assets = {item.get("path") for item in draft.get("image_assets", []) if item.get("path")}
    if draft_assets != metadata_assets:
        errors.append("image_assets do not exactly match current Package Metadata")
        field_results.append(_field_result("image_assets", "failed", ["asset provenance mismatch"]))
    else:
        field_results.append(_field_result("image_assets", "pass"))

    title = str(draft.get("title", {}).get("generated_text", "")).strip()
    if not title:
        errors.append("title is required")
    status = "failed" if errors else "warning" if warnings else "pass"
    result = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "platform": platform,
        "created_at": now or datetime.now().isoformat(),
        "draft_fingerprint": current_draft_fingerprint,
        "status": status,
        "errors": errors,
        "warnings": warnings,
        "field_results": field_results,
    }
    return result


def validate_listing_draft(product, platform="1688", now=None):
    draft = load_listing_draft(product, platform)
    envelope = load_fact_envelope(product)
    metadata = load_package_metadata(product, platform)
    if not draft:
        raise FileNotFoundError("No Listing Draft exists")
    _, policy = load_copy_policy(platform)
    result = validate_listing_document(draft, envelope, metadata, policy, now=now)
    _atomic_write(listing_paths(product, platform)["validation"], result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("--platform", default="1688")
    args = parser.parse_args()
    print(json.dumps(validate_listing_draft(args.product, args.platform), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
