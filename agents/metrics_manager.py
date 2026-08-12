import json
from pathlib import Path

from .paths import RUNTIME_ROOT

METRICS_PATH = RUNTIME_ROOT / "metrics.json"


def update_agent_time(agent, duration):

    METRICS_PATH.parent.mkdir(
        exist_ok=True
    )


    if METRICS_PATH.exists():

        with open(
            METRICS_PATH,
            "r",
            encoding="utf-8"
        ) as f:

            metrics = json.load(f)

    else:

        metrics = {}


    metrics[agent] = {
        "time": duration
    }


    with open(
        METRICS_PATH,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            metrics,
            f,
            indent=4,
            ensure_ascii=False
        )
