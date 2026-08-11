import argparse
import json
from datetime import datetime
from pathlib import Path

from agents.export.export_agent import json_fingerprint

from .fact_builder import (
    _atomic_write,
    _load_json,
    _relative,
    fact_envelope_fingerprint,
    listing_paths,
    load_fact_envelope,
)


SCHEMA_VERSION = "2.0"
PROFILE_ROOT = Path(__file__).resolve().parent / "profiles"


def _profile(platform):
    path = PROFILE_ROOT / f"{platform}.json"
    data = _load_json(path, {})
    if data.get("platform") != platform:
        raise ValueError(f"Unavailable Listing Profile: {platform}")
    return data


def draft_fingerprint(draft):
    payload = {key: value for key, value in draft.items() if key not in {"created_at", "draft_fingerprint"}}
    return json_fingerprint(payload)


def load_listing_draft(product, platform="1688"):
    return _load_json(listing_paths(product, platform)["draft"], {})


def _facts_by_field(envelope):
    result = {}
    for fact in envelope.get("verified_facts", []):
        result.setdefault(fact.get("field"), []).append(fact)
    return result


def _first(fields, *names):
    for name in names:
        if fields.get(name):
            return fields[name][0]
    return None


def _text(value):
    return str(value).strip() if value not in (None, "") else ""


def _is_finish(value):
    lowered = _text(value).casefold()
    return any(marker in lowered for marker in ("pattern", "texture", "finish", "look", "纹理"))


def _safe_copy(fact):
    value = _text(fact.get("value"))
    claim_type = fact.get("claim_type")
    lowered = value.casefold()
    if claim_type == "material":
        if _is_finish(value):
            return value.replace("Carbon Fiber Pattern", "碳纤维纹理").replace("carbon fiber pattern", "碳纤维纹理")
        return value if value.endswith("材质") else f"{value} 材质"
    if claim_type == "feature":
        if "usb charging" in lowered:
            return "支持 USB 充电"
        if "cordless" in lowered:
            return "无线使用"
        if "multiple cleaning nozzles" in lowered:
            return "多个清洁吸头"
        return value
    if claim_type == "installation":
        if "adhesive" in lowered or "背胶" in value:
            return "背胶粘贴安装"
        return value
    if claim_type == "compatibility":
        return f"适用于 {value}"
    if claim_type == "dimension":
        return f"尺寸 {value}"
    return value


def _field_record(facts, transformation="exact"):
    if not facts:
        return {"value": "", "source_fact_ids": [], "transformation_type": transformation, "status": "empty"}
    return {
        "value": [_text(item["value"]) for item in facts] if len(facts) > 1 else _text(facts[0]["value"]),
        "source_fact_ids": [item["fact_id"] for item in facts],
        "transformation_type": transformation,
        "status": "draft",
    }


def build_listing_draft(product, platform="1688", now=None):
    profile = _profile(platform)
    envelope = load_fact_envelope(product)
    if not envelope:
        raise FileNotFoundError("Build Listing Fact Envelope first")
    fields = _facts_by_field(envelope)
    name = _first(fields, "product_name_cn", "product_name_en", "product_name_jp", "product_name")
    if not name:
        raise ValueError("No verified product name is available")
    title_facts = [name]
    materials = fields.get("material", [])
    if materials:
        title_facts.extend(materials[:2])
    category = _first(fields, "category")
    if category and _text(category["value"]).casefold() not in _text(name["value"]).casefold():
        title_facts.append(category)
    title_parts = []
    for fact in title_facts:
        part = _safe_copy(fact).removesuffix(" 材质") if fact.get("claim_type") == "material" else _safe_copy(fact)
        if part and part.casefold() not in {item.casefold() for item in title_parts}:
            title_parts.append(part)
    title = {
        "generated_text": " ".join(title_parts),
        "source_fact_ids": [item["fact_id"] for item in title_facts],
        "transformation_type": "deterministic_composition",
        "status": "draft",
    }
    candidates = []
    for field in ("feature", "installation", "compatibility", "dimension"):
        candidates.extend(fields.get(field, []))
    selling_points = []
    max_items = profile.get("fields", {}).get("selling_points", {}).get("max_items", 5)
    claims = {item.get("fact_id"): item for item in envelope.get("allowed_claims", [])}
    for fact in candidates[:max_items]:
        allowed = claims.get(fact["fact_id"], {})
        selling_points.append({
            "generated_text": _safe_copy(fact),
            "source_fact_ids": [fact["fact_id"]],
            "transformation_type": "conservative_paraphrase",
            "validation_status": "pending",
            "prohibited_extensions": allowed.get("forbidden_extensions", []),
        })
    image_facts = fields.get("image_asset", [])
    image_assets = [{"path": _text(item["value"]), "source_fact_ids": [item["fact_id"]]} for item in image_facts]
    metadata_source = envelope.get("source_package_metadata", {})
    result = {
        "schema_version": SCHEMA_VERSION,
        "platform": platform,
        "product": product,
        "created_at": now or datetime.now().isoformat(),
        "source_fact_envelope": {
            "path": _relative(listing_paths(product, platform)["fact"]),
            "fingerprint": fact_envelope_fingerprint(envelope),
        },
        "source_package_metadata": dict(metadata_source),
        "status": "needs_review",
        "title": title,
        "selling_points": selling_points,
        "material": _field_record(materials, "exact"),
        "category": _field_record(fields.get("category", []), "exact"),
        "image_assets": image_assets,
        "warnings": list(envelope.get("unknown_fields", [])),
    }
    result["draft_fingerprint"] = draft_fingerprint(result)
    _atomic_write(listing_paths(product, platform)["draft"], result)
    return result


def save_listing_edits(product, title, selling_points, platform="1688", now=None):
    draft = load_listing_draft(product, platform)
    if not draft:
        raise FileNotFoundError("No Listing Draft exists")
    title = str(title).strip()
    if not title:
        raise ValueError("Title cannot be empty")
    draft["title"]["generated_text"] = title
    existing = draft.get("selling_points", [])
    updated = []
    for index, text in enumerate(selling_points):
        clean = str(text).strip()
        if not clean:
            continue
        base = dict(existing[index]) if index < len(existing) else {
            "source_fact_ids": [], "transformation_type": "human_edit",
            "prohibited_extensions": [],
        }
        base.update({"generated_text": clean, "validation_status": "pending"})
        updated.append(base)
    draft["selling_points"] = updated
    draft["created_at"] = now or datetime.now().isoformat()
    draft["status"] = "needs_review"
    draft["draft_fingerprint"] = draft_fingerprint(draft)
    _atomic_write(listing_paths(product, platform)["draft"], draft)
    return draft


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("product")
    parser.add_argument("--platform", default="1688")
    args = parser.parse_args()
    print(json.dumps(build_listing_draft(args.product, args.platform), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
