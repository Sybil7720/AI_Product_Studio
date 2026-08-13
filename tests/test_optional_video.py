import hashlib
import json
from unittest.mock import patch

from agents.video_execution_agent import execute_video_task, load_video_outputs, rate_video
from agents.paths import REPOSITORY_ROOT


def _setup(root, product, prompt):
    plan = root / "output" / "video"
    plan.mkdir(parents=True)
    (plan / "video_strategy.md").write_text("VIDEO PLAN STATUS: ready_for_manual_review", encoding="utf-8")
    (plan / "ai_video_prompt.md").write_text("VIDEO PLAN STATUS: ready_for_manual_review\n" + prompt, encoding="utf-8")
    tasks = root / "generated" / "video_tasks.json"
    tasks.parent.mkdir(parents=True)
    tasks.write_text(json.dumps({"product": product, "videos": [{"name": "product_video", "type": "feature_video", "prompt": prompt}]}), encoding="utf-8")


def test_mock_video_versions_ratings_and_isolation(product_factory):
    product_a, root_a = product_factory("video_a")
    product_b, root_b = product_factory("video_b")
    _setup(root_a, product_a, "Feature: cordless")
    _setup(root_b, product_b, "Feature: adjustable strap")
    one = execute_video_task(product_a, "product_video", provider_name="mock")
    first_path = REPOSITORY_ROOT / one["output"]
    digest = hashlib.sha256(first_path.read_bytes()).hexdigest()
    two = execute_video_task(product_a, "product_video", provider_name="mock")
    other = execute_video_task(product_b, "product_video", provider_name="mock")
    assert (one["version"], two["version"]) == ("v001", "v002")
    assert hashlib.sha256(first_path.read_bytes()).hexdigest() == digest
    assert one["output_kind"] == "mock" and one["quality_status"] == "not_evaluated"
    assert one["request_count"] == 0 and one["retry_count"] == 0
    metadata = f"{two['video_type']}_{two['version']}.json"
    assert rate_video(product_a, metadata, "keep")["user_rating"] == "keep"
    assert rate_video(product_a, metadata, "reject")["user_rating"] == "reject"
    assert product_a in one["output"] and product_b not in one["output"]
    assert product_b in other["output"] and product_a not in other["output"]
    assert len(load_video_outputs(product_a)) == 2


def test_failed_video_is_fail_closed_and_preserves_old_version(product_factory):
    product, root = product_factory("video_failure")
    _setup(root, product, "Feature: explicit")
    successful = execute_video_task(product, "product_video", provider_name="mock")
    old_path = REPOSITORY_ROOT / successful["output"]
    old = old_path.read_bytes()

    def fail(*_args, **_kwargs):
        raise RuntimeError("Authorization: Bearer synthetic-secret /Users/person/private raw response")

    with patch("agents.video_execution_agent.get_provider", return_value=fail):
        failed = execute_video_task(product, "product_video", provider_name="mock")
    assert failed["status"] == "failed"
    assert "synthetic-secret" not in failed["error"] and "/Users" not in failed["error"]
    assert failed["output"] == ""
    assert old_path.read_bytes() == old
