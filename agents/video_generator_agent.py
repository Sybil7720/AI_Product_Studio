"""Package a reviewed, product-neutral video plan without calling a Provider."""

import json

from .paths import PRODUCT_ROOT
from .product_context import get_product, set_product


PLAN_MARKER = "VIDEO PLAN STATUS:"


def load_video_plan(product):
    root = PRODUCT_ROOT / product / "output" / "video"
    prompt_path = root / "ai_video_prompt.md"
    strategy_path = root / "video_strategy.md"
    if not prompt_path.is_file() or not strategy_path.is_file():
        raise FileNotFoundError("Evidence-based video plan is missing")
    prompt = prompt_path.read_text(encoding="utf-8")
    strategy = strategy_path.read_text(encoding="utf-8")
    if PLAN_MARKER not in prompt or PLAN_MARKER not in strategy:
        raise ValueError("Legacy or unvalidated video plan cannot be packaged")
    return prompt, strategy


def create_video_tasks(product):
    prompt, strategy = load_video_plan(product)
    insufficient = f"{PLAN_MARKER} insufficient_evidence" in strategy
    tasks = {
        "product": product,
        "videos": [] if insufficient else [{
            "name": "product_video",
            "type": "video",
            "duration": "requires_manual_input",
            "prompt": prompt,
        }],
    }
    output = PRODUCT_ROOT / product / "generated" / "video_tasks.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(tasks, indent=2, ensure_ascii=False), encoding="utf-8")
    return output


def main():
    path = create_video_tasks(get_product())
    print("Evidence-based video tasks packaged; Provider not called:", path)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        set_product(sys.argv[1])
    main()
