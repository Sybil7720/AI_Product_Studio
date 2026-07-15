import json
from pathlib import Path


LOG_PATH = Path(
    "logs/pipeline.log"
)


METRICS_PATH = Path(
    "runtime/metrics.json"
)



def load_runtime_stats():

    stats = {

        "total":0,
        "success":0,
        "failed":0

    }


    if not LOG_PATH.exists():

        return stats


    with open(
        LOG_PATH,
        "r",
        encoding="utf-8"
    ) as f:

        logs = f.readlines()


    for line in logs:

        if "START" in line:

            stats["total"] += 1


        if "SUCCESS" in line:

            stats["success"] += 1


        if "FAILED" in line:

            stats["failed"] += 1


    return stats





def load_agent_ranking():

    if not METRICS_PATH.exists():

        return []


    with open(
        METRICS_PATH,
        "r",
        encoding="utf-8"
    ) as f:

        metrics=json.load(f)


    ranking=[]


    for name,data in metrics.items():

        ranking.append(

            {
                "name":name,
                "time":data["time"]
            }

        )


    ranking.sort(

        key=lambda x:x["time"],

        reverse=True

    )


    return ranking