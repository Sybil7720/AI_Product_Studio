from pathlib import Path
from datetime import datetime


LOG_PATH = (
    Path("logs")
    / "pipeline.log"
)



def write_log(message):

    LOG_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )


    timestamp = (
        datetime.now()
        .strftime("%Y-%m-%d %H:%M:%S")
    )


    line = (
        f"[{timestamp}] {message}\n"
    )


    with open(
        LOG_PATH,
        "a",
        encoding="utf-8"
    ) as f:

        f.write(line)


import time
START_TIMES = {}
def start_timer(agent):

    START_TIMES[agent] = time.time()



def end_timer(agent):

    if agent in START_TIMES:

        return round(
            time.time() - START_TIMES[agent],
            2
        )

    return 0

def agent_start(agent):

    start_timer(agent)

    write_log(
        f"START {agent}"
    )



def agent_success(agent):

   duration = end_timer(agent)
   write_log(
        f"SUCCESS {agent} | {duration}s"
    )



def agent_failed(agent, error):

    write_log(
        f"FAILED {agent}: {error}"
    )



if __name__ == "__main__":

    write_log(
        "Runtime Logger initialized"
    )

    print(
        "Runtime Logger Ready"
    )