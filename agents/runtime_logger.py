import datetime
from pathlib import Path

from .paths import LOG_ROOT

LOG_PATH = LOG_ROOT / "pipeline.log"


def write_log(message):

    LOG_PATH.parent.mkdir(
        exist_ok=True
    )


    timestamp = datetime.datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )


    with open(
        LOG_PATH,
        "a",
        encoding="utf-8"
    ) as f:

        f.write(
            f"[{timestamp}] {message}\n"
        )



def log_start(agent):

    write_log(
        f"START {agent}"
    )



def log_success(agent, duration):

    write_log(
        f"SUCCESS {agent} | {duration}s"
    )



def log_error(agent, error):

    write_log(
        f"ERROR {agent} | {error}"
    )



if __name__ == "__main__":

    write_log(
        "Runtime Logger initialized"
    )

    print(
        "Runtime Logger Ready"
    )
