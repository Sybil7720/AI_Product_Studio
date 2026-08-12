"""Deterministic, evidence-based planning for the legacy video artifact paths."""

from .content_evidence import build_content_evidence
from .product_context import get_product, set_product
from .utils import save_output


def _scene(scene_type, values):
    return {
        "type": scene_type,
        "facts": list(values),
        "status": "evidence_backed",
    }


def build_video_plan(product, evidence=None):
    evidence = evidence or build_content_evidence(product)
    scenes = []
    if evidence["materials"]:
        scenes.append(_scene("material", evidence["materials"]))
    if evidence["features"]:
        scenes.append(_scene("feature", evidence["features"]))
    if evidence["installation"]:
        scenes.append(_scene("installation", evidence["installation"]))
    if evidence["compatibility"]:
        scenes.append(_scene("compatibility", evidence["compatibility"]))
    if evidence["dimensions"]:
        scenes.append(_scene("dimension", evidence["dimensions"]))
    if evidence["package_contents"]:
        scenes.append(_scene("package_contents", evidence["package_contents"]))

    status = "ready_for_manual_review" if scenes else "insufficient_evidence"
    return {
        "product": product,
        "name": evidence["name"],
        "category": evidence["category"],
        "status": status,
        "platform": "requires_manual_input",
        "duration": "requires_manual_input",
        "source_status": dict(evidence["source_status"]),
        "safe_phrases": list(evidence["safe_phrases"]),
        "scenes": scenes,
        "missing_fields": list(evidence["missing_fields"]),
    }


def render_video_plan(plan):
    facts = "\n".join(f"- {value}" for value in plan["safe_phrases"]) or "- None"
    if plan["scenes"]:
        scene_lines = []
        for index, scene in enumerate(plan["scenes"], 1):
            scene_lines.append(f"## Scene {index}: {scene['type']}")
            scene_lines.extend(f"- {value}" for value in scene["facts"])
        storyboard = "\n".join(scene_lines)
    else:
        storyboard = "No evidence-backed scenes available. Storyboard requires manual input."

    strategy = f"""# Video Strategy

VIDEO PLAN STATUS: {plan['status']}

Product: {plan['name'] or 'unknown'}
Category: {plan['category'] or 'unknown'}
Platform: {plan['platform']}
Duration: {plan['duration']}

Verified facts:
{facts}

No audience, use case, performance, benefit, or visual style is inferred.
"""
    storyboard_text = f"""# Video Storyboard

VIDEO PLAN STATUS: {plan['status']}

{storyboard}
"""
    prompt = f"""VIDEO PLAN STATUS: {plan['status']}

Create a video only after manual platform, duration, composition, and style review.
Use only these verified facts:
{facts}

Evidence-backed scene outline:
{storyboard}

Do not add product facts, audiences, scenarios, performance claims, installation difficulty, or marketing claims.
"""
    return {"strategy": strategy, "storyboard": storyboard_text, "ai_prompt": prompt}


def generate_video(product, evidence=None):
    return render_video_plan(build_video_plan(product, evidence))


def main():
    product = get_product()
    video = generate_video(product)
    save_output(f"products/{product}/output/video/video_strategy.md", video["strategy"])
    save_output(f"products/{product}/output/video/storyboard.md", video["storyboard"])
    save_output(f"products/{product}/output/video/ai_video_prompt.md", video["ai_prompt"])
    print("Evidence-based video plan generated; manual review required")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
