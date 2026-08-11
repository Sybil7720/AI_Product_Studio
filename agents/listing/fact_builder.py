import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

from agents.design_brief_agent import _product_root
from agents.export.export_agent import json_fingerprint
from agents.export.package_builder import load_package_manifest
from agents.export.package_metadata_builder import load_package_metadata, package_metadata_is_current
from agents.utils import parse_front_matter


SCHEMA_VERSION = "2.0"
UNKNOWN_VALUES = {
    "", "null", "unknown", "n/a", "na", "none", "placeholder", "todo", "tbd",
    "example", "sample", "please input product information",
}
FIELD_ALIASES = {
    "product_name": ("product_name", "name"),
    "product_name_cn": ("product_name_cn", "name_cn"),
    "product_name_en": ("product_name_en", "name_en"),
    "product_name_jp": ("product_name_jp", "name_jp"),
    "brand": ("brand",),
    "category": ("category",),
    "material": ("material", "materials"),
    "dimension": ("size", "dimension", "dimensions"),
    "compatibility": ("vehicle", "vehicles", "compatibility", "fitment", "models"),
    "installation": ("installation", "installation_method", "mounting", "assembly"),
    "package_contents": ("package_contents", "package_includes", "included_items"),
}
PROFILE_FIELDS = {
    "brand": ("brand",),
    "category": ("category",),
    "material": ("materials", "material"),
    "feature": ("features",),
    "dimension": ("dimensions", "dimension", "size"),
    "compatibility": ("compatibility", "vehicle", "vehicles"),
    "installation": ("installation", "installation_method"),
    "package_contents": ("package_contents", "package_includes"),
}
CLAIM_TYPES = {
    "product_name": "identity", "product_name_cn": "identity",
    "product_name_en": "identity", "product_name_jp": "identity",
    "brand": "brand", "category": "category", "material": "material",
    "feature": "feature", "dimension": "dimension",
    "compatibility": "compatibility", "installation": "installation",
    "package_contents": "package_content", "image_asset": "asset",
}
FORBIDDEN_CLAIMS = [
    {"category": "unsupported_quality", "terms": [
        "premium", "professional", "best seller", "hot sale", "high quality",
        "ultra durable", "long lasting", "strong", "powerful", "fast", "easy",
        "quick", "perfect", "universal", "military grade",
    ]},
    {"category": "material_authenticity", "terms": [
        "genuine carbon fiber", "real carbon fiber", "carbon fiber material",
        "真碳纤维", "纯碳纤维",
    ]},
]


def _atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def listing_paths(product, platform="1688"):
    root = _product_root(product) / "listing"
    return {
        "root": root,
        "fact": root / "shared" / "fact_envelope.json",
        "draft": root / platform / "listing_draft.json",
        "validation": root / platform / "listing_validation.json",
        "approval": root / platform / "listing_approval.json",
    }


def _relative(path):
    root = Path.cwd().resolve()
    return Path(path).resolve().relative_to(root).as_posix()


def _load_json(path, default=None):
    if not path.exists():
        return {} if default is None else default
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return data


def _values(value):
    values = value if isinstance(value, list) else [value]
    result = []
    for item in values:
        if isinstance(item, bool) or not isinstance(item, (str, int, float)):
            continue
        text = str(item).strip()
        normalized = " ".join(text.casefold().split()).strip(" .:-_")
        if normalized and normalized not in UNKNOWN_VALUES:
            result.append(item if isinstance(item, (int, float)) else text)
    return result


def _fact_id(product, field, value, source):
    normalized = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    payload = "\n".join((product, field, normalized.casefold(), source)).encode("utf-8")
    return "fact_" + hashlib.sha256(payload).hexdigest()[:20]


def _append_fact(facts, product, field, value, source, source_path, level, confidence):
    for clean in _values(value):
        identity = (field, json.dumps(clean, ensure_ascii=False, sort_keys=True).casefold())
        if any((item["field"], json.dumps(item["value"], ensure_ascii=False, sort_keys=True).casefold()) == identity for item in facts):
            continue
        facts.append({
            "fact_id": _fact_id(product, field, clean, source),
            "field": field,
            "value": clean,
            "source": source,
            "source_path": source_path,
            "source_level": level,
            "confidence": confidence,
            "claim_type": CLAIM_TYPES.get(field, field),
        })


def _spec_facts(root, product, facts):
    spec_path = root / "spec.md"
    if not spec_path.exists():
        return
    front_matter, _ = parse_front_matter(spec_path.read_text(encoding="utf-8"))
    if not isinstance(front_matter, dict):
        return
    source_path = _relative(spec_path)
    for field, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            if alias in front_matter:
                _append_fact(
                    facts, product, field, front_matter.get(alias),
                    f"spec.front_matter.{alias}", source_path, 1, "high",
                )


def _profile_facts(root, product, facts):
    profile_path = root / "vision" / "product_profile.json"
    profile = _load_json(profile_path, {})
    if not profile:
        return
    source_path = _relative(profile_path)
    identity = profile.get("product_identity")
    if isinstance(identity, dict):
        for key in ("name_cn", "name_en", "name_jp", "brand"):
            field = f"product_{key}" if key.startswith("name_") else key
            _append_fact(facts, product, field, identity.get(key), f"product_profile.product_identity.{key}", source_path, 2, "high")
    for field, aliases in PROFILE_FIELDS.items():
        for alias in aliases:
            if alias in profile:
                _append_fact(facts, product, field, profile.get(alias), f"product_profile.{alias}", source_path, 2, "high")


def _brief_facts(root, product, facts):
    brief_path = root / "design" / "design_brief.json"
    brief = _load_json(brief_path, {})
    source_path = _relative(brief_path) if brief else ""
    for item in brief.get("selling_points", []) if isinstance(brief.get("selling_points"), list) else []:
        if not isinstance(item, dict) or not item.get("source") or not item.get("confidence"):
            continue
        _append_fact(
            facts, product, "feature", item.get("text"),
            f"design_brief.selling_points:{item.get('source')}", source_path, 3,
            item.get("confidence") if item.get("confidence") in {"high", "medium", "low", "unknown"} else "unknown",
        )


def _metadata_facts(product, metadata, metadata_path, facts):
    source_path = _relative(metadata_path)
    mapping = {
        "product_name": "product_name", "product_name_cn": "product_name_cn",
        "product_name_en": "product_name_en", "product_name_jp": "product_name_jp",
        "brand": "brand", "category": "category", "materials": "material",
    }
    for key, field in mapping.items():
        record = metadata.get("fields", {}).get(key, {})
        if isinstance(record, dict) and record.get("status") == "verified":
            value = record.get("value")
            if key == "materials" and isinstance(value, list):
                value = [item.get("value") for item in value if isinstance(item, dict)]
            _append_fact(facts, product, field, value, f"package_metadata.fields.{key}", source_path, 4, "high")
    image_field = metadata.get("platform_fields", {}).get("1688", {}).get("image_assets", {})
    if isinstance(image_field, dict) and image_field.get("status") == "verified":
        _append_fact(facts, product, "image_asset", image_field.get("value"), "package_metadata.platform_fields.1688.image_assets", source_path, 4, "high")


def _allowed_claim(fact):
    claim = {
        "fact_id": fact["fact_id"],
        "claim_type": fact["claim_type"],
        "value": fact["value"],
        "allowed_transformation": "exact_or_conservative_paraphrase",
        "forbidden_extensions": [],
    }
    kind = fact["claim_type"]
    value = str(fact["value"]).casefold()
    if kind == "material":
        claim["forbidden_extensions"] = ["premium", "high strength", "military grade", "genuine", "real"]
        if any(marker in value for marker in ("pattern", "texture", "纹理", "finish", "look")):
            claim["allowed_transformation"] = "describe_as_pattern_or_finish_only"
    elif kind == "installation":
        claim["forbidden_extensions"] = ["easy", "quick", "10 seconds", "tool-free"]
    elif kind == "compatibility":
        claim["forbidden_extensions"] = ["universal", "perfect fit", "all models"]
    elif kind == "feature" and "usb" in value:
        claim["forbidden_extensions"] = ["fast charging", "voltage", "long battery life", "charger included"]
    return claim


def load_fact_envelope(product):
    return _load_json(listing_paths(product)["fact"], {})


def fact_envelope_fingerprint(envelope):
    payload = {key: value for key, value in envelope.items() if key != "created_at"}
    return json_fingerprint(payload)


def get_verified_facts(product):
    return list(load_fact_envelope(product).get("verified_facts", []))


def build_fact_envelope(product, now=None):
    root = _product_root(product)
    metadata_path = root / "design" / "exports" / "1688" / "package_metadata.json"
    metadata = load_package_metadata(product, "1688")
    if not metadata:
        raise FileNotFoundError(f"Missing Package Metadata: {metadata_path}")
    package = load_package_manifest(product, "1688")
    if not package_metadata_is_current(metadata, package):
        raise ValueError("Package Metadata is stale or its Package Manifest is unavailable")
    facts = []
    _spec_facts(root, product, facts)
    _profile_facts(root, product, facts)
    _brief_facts(root, product, facts)
    _metadata_facts(product, metadata, metadata_path, facts)
    facts.sort(key=lambda item: (item["source_level"], item["field"], str(item["value"]), item["fact_id"]))
    present = {item["field"] for item in facts}
    required = {"product_name", "category", "image_asset"}
    unknown = sorted((required | {"brand", "package_contents"}) - present)
    result = {
        "schema_version": SCHEMA_VERSION,
        "product": product,
        "created_at": now or datetime.now().isoformat(),
        "source_package_metadata": {
            "path": _relative(metadata_path),
            "fingerprint": json_fingerprint(metadata),
        },
        "verified_facts": facts,
        "allowed_claims": [_allowed_claim(item) for item in facts if item["claim_type"] != "asset"],
        "forbidden_claims": FORBIDDEN_CLAIMS,
        "unknown_fields": unknown,
        "status": "ready" if required.issubset(present) else "incomplete",
    }
    _atomic_write(listing_paths(product)["fact"], result)
    return result
