import hashlib
import json
import re
import unicodedata
from pathlib import Path


PROFILE_ROOT = Path(__file__).resolve().parent / "profiles"
CJK_PATTERN = re.compile(r"[\u3400-\u9fff]")
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def load_copy_policy(platform="1688"):
    path = PROFILE_ROOT / f"{platform}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("platform") != platform:
        raise ValueError(f"Invalid Listing Profile: {platform}")
    policy = data.get("copy_policy")
    if not isinstance(policy, dict):
        raise ValueError(f"Listing Profile has no Copy Policy: {platform}")
    return data, policy


def normalize_copy(value):
    normalized = unicodedata.normalize("NFKC", str(value)).casefold()
    return "".join(character for character in normalized if character.isalnum())


def _latin_tokens(value):
    normalized = unicodedata.normalize("NFKC", str(value)).casefold()
    return set(TOKEN_PATTERN.findall(normalized))


def _cjk_characters(value):
    return [character for character in unicodedata.normalize("NFKC", str(value)) if CJK_PATTERN.match(character)]


def _has_cjk(value):
    return bool(_cjk_characters(value))


def _bigrams(characters):
    return {"".join(characters[index:index + 2]) for index in range(len(characters) - 1)}


def is_semantic_duplicate(left, right, policy=None):
    first = normalize_copy(left)
    second = normalize_copy(right)
    if not first or not second:
        return False
    if first == second:
        return True
    if not any(character.isdigit() for character in first + second) and (
        first in second or second in first
    ):
        return True
    aliases = (policy or {}).get("canonical_aliases", [])
    for group in aliases if isinstance(aliases, list) else []:
        normalized_group = {normalize_copy(item) for item in group if str(item).strip()}
        if first in normalized_group and second in normalized_group:
            return True
    left_tokens = _latin_tokens(left)
    right_tokens = _latin_tokens(right)
    if left_tokens and right_tokens:
        overlap = len(left_tokens & right_tokens) / min(len(left_tokens), len(right_tokens))
        if overlap >= 0.8:
            return True
    left_cjk = _cjk_characters(left)
    right_cjk = _cjk_characters(right)
    if len(left_cjk) >= 2 and len(right_cjk) >= 2:
        character_overlap = len(set(left_cjk) & set(right_cjk)) / min(len(set(left_cjk)), len(set(right_cjk)))
        common_bigram = bool(_bigrams(left_cjk) & _bigrams(right_cjk))
        if common_bigram and character_overlap >= 0.5:
            return True
    return False


def is_finish_fact(fact):
    value = str(fact.get("value", "")).casefold()
    return fact.get("claim_type") == "material" and any(
        marker in value for marker in ("pattern", "texture", "finish", "look", "纹理", "表面")
    )


def is_low_information_fact(fact, policy):
    configured = {
        normalize_copy(value) for value in policy.get("low_information_values", [])
    }
    return normalize_copy(fact.get("value", "")) in configured


def safe_phrase_for_fact(fact, policy):
    value = str(fact.get("value", "")).strip()
    phrase_map = policy.get("phrase_map", {})
    mapped = phrase_map.get(normalize_copy(value), {})
    if isinstance(mapped, str):
        mapped = {"text": mapped}
    if isinstance(mapped, dict) and mapped.get("text"):
        return mapped["text"], mapped, False
    claim_type = fact.get("claim_type")
    if claim_type == "material":
        return (value if value.endswith("材质") else f"{value} 材质"), {}, True
    if claim_type == "compatibility":
        return f"适用于 {value}", {}, True
    if claim_type == "dimension":
        return f"尺寸 {value}", {}, True
    if claim_type == "package_content":
        return value, {}, True
    return value, {}, True


def evaluate_fact_for_copy(fact, policy):
    claim_type = fact.get("claim_type", "")
    low_information = is_low_information_fact(fact, policy)
    title_priorities = policy.get("title", {}).get("field_priority", {})
    point_priorities = policy.get("selling_points", {}).get("field_priority", {})
    _, mapping, _ = safe_phrase_for_fact(fact, policy)
    title_eligible = claim_type in {"identity", "brand", "category", "material", "compatibility"}
    selling_eligible = claim_type in {
        "feature", "installation", "compatibility", "package_content", "dimension"
    }
    if claim_type == "feature":
        title_eligible = bool(mapping.get("title_eligible", False))
    if low_information:
        title_eligible = False
        selling_eligible = False
    title_priority = int(mapping.get("title_priority", title_priorities.get(claim_type, 0)))
    selling_priority = int(
        mapping.get("selling_point_priority", point_priorities.get(claim_type, 0))
    )
    return {
        "fact_id": fact.get("fact_id", ""),
        "title_eligible": title_eligible,
        "selling_point_eligible": selling_eligible,
        "title_priority": title_priority,
        "selling_point_priority": selling_priority,
        "low_information": low_information,
        "reason": "generic low-information fact" if low_information else "eligible by Copy Policy",
    }


def make_point_id(fact_ids, kind="fact"):
    identity = "\n".join([kind] + sorted(str(item) for item in fact_ids)).encode("utf-8")
    return "point_" + hashlib.sha256(identity).hexdigest()[:16]


def _sorted_facts(facts, priority_by_id):
    return sorted(
        facts,
        key=lambda fact: (
            -priority_by_id.get(fact.get("fact_id"), 0),
            fact.get("source_level", 99),
            normalize_copy(fact.get("value", "")),
            fact.get("fact_id", ""),
        ),
    )


def _select_name(facts):
    for field in ("product_name_cn", "product_name", "product_name_en"):
        matches = [fact for fact in facts if fact.get("field") == field]
        if matches:
            return sorted(matches, key=lambda fact: (fact.get("source_level", 99), fact.get("fact_id", "")))[0]
    return None


def build_title_fragments(facts, policy):
    evaluations = {fact["fact_id"]: evaluate_fact_for_copy(fact, policy) for fact in facts}
    selected = []
    duplicates_removed = 0
    name = _select_name(facts)
    if name:
        selected.append({"fact": name, "text": str(name.get("value", "")).strip()})
    max_fragments = int(policy.get("title", {}).get("max_fragments", 3))
    max_compatibility = int(policy.get("title", {}).get("max_compatibility_items", 2))
    compatibility_used = 0
    candidates = [
        fact for fact in facts
        if fact is not name
        and fact.get("claim_type") != "identity"
        and evaluations[fact["fact_id"]]["title_eligible"]
    ]
    priorities = {fact_id: item["title_priority"] for fact_id, item in evaluations.items()}
    candidates = _sorted_facts(candidates, priorities)
    finish_values = [fact for fact in candidates if is_finish_fact(fact)]
    for fact in candidates:
        if len(selected) >= max_fragments:
            break
        if fact.get("claim_type") == "compatibility":
            if compatibility_used >= max_compatibility:
                continue
            compatibility_used += 1
            text = str(fact.get("value", "")).strip()
        else:
            text, _, _ = safe_phrase_for_fact(fact, policy)
            if fact.get("claim_type") == "material":
                text = text.removesuffix(" 材质")
                if not is_finish_fact(fact) and any(
                    normalize_copy(fact.get("value")) in normalize_copy(item.get("value"))
                    for item in finish_values
                ):
                    duplicates_removed += 1
                    continue
        if fact.get("claim_type") == "category" and selected and is_semantic_duplicate(selected[0]["text"], text, policy):
            duplicates_removed += 1
            continue
        if (
            fact.get("claim_type") == "category"
            and selected
            and _has_cjk(selected[0]["text"])
            and not _has_cjk(text)
        ):
            duplicates_removed += 1
            continue
        if any(is_semantic_duplicate(item["text"], text, policy) for item in selected):
            duplicates_removed += 1
            continue
        selected.append({"fact": fact, "text": text})
    all_compatibility = [fact for fact in facts if fact.get("claim_type") == "compatibility"]
    compatibility_in_title = sum(item["fact"].get("claim_type") == "compatibility" for item in selected)
    return {
        "fragments": selected,
        "duplicates_removed": duplicates_removed,
        "compatibility_items_omitted": max(0, len(all_compatibility) - compatibility_in_title),
        "low_information_fact_ids": sorted(
            fact_id for fact_id, item in evaluations.items() if item["low_information"]
        ),
    }


def aggregate_compatibility(facts, policy):
    maximum = int(
        policy.get("selling_points", {}).get("max_compatibility_items_per_point", 3)
    )
    selected = facts[:maximum]
    if not selected:
        return None, 0
    return {
        "point_id": make_point_id([fact["fact_id"] for fact in selected], "compatibility"),
        "generated_text": "适用于 " + "、".join(str(fact.get("value", "")).strip() for fact in selected),
        "source_fact_ids": [fact["fact_id"] for fact in selected],
        "transformation_type": "deterministic_compatibility_aggregation",
        "validation_status": "pending",
        "prohibited_extensions": ["universal", "perfect fit", "all models", "全系", "通用", "完美适配"],
    }, max(0, len(facts) - len(selected))


def build_selling_point_candidates(facts, policy):
    evaluations = {fact["fact_id"]: evaluate_fact_for_copy(fact, policy) for fact in facts}
    eligible = [fact for fact in facts if evaluations[fact["fact_id"]]["selling_point_eligible"]]
    priorities = {fact_id: item["selling_point_priority"] for fact_id, item in evaluations.items()}
    compatibility = _sorted_facts(
        [fact for fact in eligible if fact.get("claim_type") == "compatibility"], priorities
    )
    ordinary = _sorted_facts(
        [fact for fact in eligible if fact.get("claim_type") != "compatibility"], priorities
    )
    candidates = []
    warnings = []
    for fact in ordinary:
        text, mapping, missing_mapping = safe_phrase_for_fact(fact, policy)
        if missing_mapping and fact.get("claim_type") in {"feature", "installation", "package_content"}:
            warnings.append(f"phrase mapping unavailable; exact fact text used: {fact.get('value')}")
        candidates.append({
            "point_id": make_point_id([fact["fact_id"]]),
            "generated_text": text,
            "source_fact_ids": [fact["fact_id"]],
            "transformation_type": "safe_phrase_mapping" if mapping else "exact_fact_copy",
            "validation_status": "pending",
            "prohibited_extensions": mapping.get("prohibited_extensions", []),
            "_priority": priorities.get(fact["fact_id"], 0),
            "_source_level": fact.get("source_level", 99),
        })
    aggregated, omitted = aggregate_compatibility(compatibility, policy)
    if aggregated:
        aggregated["_priority"] = max(priorities.get(fact["fact_id"], 0) for fact in compatibility)
        aggregated["_source_level"] = min(fact.get("source_level", 99) for fact in compatibility)
        candidates.append(aggregated)
    candidates.sort(key=lambda item: (
        -item["_priority"], item["_source_level"], normalize_copy(item["generated_text"]), item["point_id"]
    ))
    selected = []
    duplicates_removed = 0
    for candidate in candidates:
        if any(is_semantic_duplicate(candidate["generated_text"], item["generated_text"], policy) for item in selected):
            duplicates_removed += 1
            continue
        selected.append(candidate)
    maximum = int(policy.get("selling_points", {}).get("max_items", 5))
    selected = selected[:maximum]
    for item in selected:
        item.pop("_priority", None)
        item.pop("_source_level", None)
    return {
        "selling_points": selected,
        "duplicates_removed": duplicates_removed,
        "compatibility_items_omitted": omitted,
        "warnings": sorted(set(warnings)),
    }


def build_draft_quality(title_result, selling_result, title, selling_points):
    warnings = list(selling_result.get("warnings", []))
    low_count = len(title_result.get("low_information_fact_ids", []))
    duplicate_count = title_result.get("duplicates_removed", 0) + selling_result.get("duplicates_removed", 0)
    if len(title_result.get("fragments", [])) == 1:
        warnings.append("title contains only product name")
    if not selling_points:
        warnings.append("no eligible selling points")
    if title_result.get("compatibility_items_omitted", 0) or selling_result.get("compatibility_items_omitted", 0):
        warnings.append("compatibility truncated")
    if duplicate_count:
        warnings.append("repeated or overlapping copy removed")
    if low_count:
        warnings.append("low-information facts skipped")
    return {
        "status": "warning" if warnings else "good",
        "warnings": sorted(set(warnings)),
        "metrics": {
            "title_fact_count": len(title.get("source_fact_ids", [])),
            "selling_point_count": len(selling_points),
            "low_information_fact_skipped": low_count,
            "duplicates_removed": duplicate_count,
            "compatibility_items_omitted_from_title": title_result.get("compatibility_items_omitted", 0),
            "compatibility_items_omitted_from_selling_points": selling_result.get("compatibility_items_omitted", 0),
        },
    }
