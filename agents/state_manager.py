import json
from pathlib import Path
from datetime import datetime

from .paths import RUNTIME_ROOT

STATE_PATH = RUNTIME_ROOT / "execution.json"



def save_state(data):

    STATE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        STATE_PATH,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=4
        )



def load_state():

    if not STATE_PATH.exists():

        return None


    with open(
        STATE_PATH,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)



def init_state(product, agents):

    state = {

        "product": product,

        "status": "running",

        "current_agent": None,

        "completed": 0,

        "total": len(agents),

        "start_time":
            datetime.now()
            .strftime("%Y-%m-%d %H:%M:%S"),

        "agents": {}

    }


    for agent in agents:

        state["agents"][agent] = {

            "status": "waiting",

            "time": None

        }


    save_state(state)



def update_agent_status(agent, status):

    state = load_state()

    if state is None:

        return


    if agent not in state["agents"]:

        return


    old_status = (
        state["agents"][agent]["status"]
    )


    state["agents"][agent]["status"] = status


    # 只统计第一次成功
    if (
        status == "success"
        and old_status != "success"
    ):

        state["completed"] += 1


    state["current_agent"] = agent


    save_state(state)



def update_agent(
    agent,
    status,
    duration=None
):

    state = load_state()

    if state is None:

        return


    if agent not in state["agents"]:

        return


    old_status = (
        state["agents"][agent]["status"]
    )


    state["agents"][agent]["status"] = status


    if duration is not None:

        state["agents"][agent]["time"] = duration


    if (
        status == "success"
        and old_status != "success"
    ):

        state["completed"] += 1


    state["current_agent"] = agent


    save_state(state)



def finish_state():

    state = load_state()

    if state is None:

        return


    state["status"] = "completed"

    state["current_agent"] = None


    state["end_time"] = (
        datetime.now()
        .strftime("%Y-%m-%d %H:%M:%S")
    )


    save_state(state)
