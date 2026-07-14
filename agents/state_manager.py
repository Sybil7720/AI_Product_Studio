import json
from pathlib import Path
from datetime import datetime


STATE_PATH = (
    Path("runtime")
    / "execution.json"
)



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

    if not STATE_PATH.exists():
        return


    with open(
        STATE_PATH,
        "r",
        encoding="utf-8"
    ) as f:

        state = json.load(f)


    if agent in state["agents"]:

        state["agents"][agent]["status"] = status


    with open(
        STATE_PATH,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            state,
            f,
            indent=4,
            ensure_ascii=False
        )

def update_agent(
    agent,
    status,
    duration=None
):

    if not STATE_PATH.exists():

        return


    with open(
        STATE_PATH,
        "r",
        encoding="utf-8"
    ) as f:

        state = json.load(f)


    state["current_agent"] = agent


    state["agents"][agent]["status"] = status


    if duration:

        state["agents"][agent]["time"] = duration


    if status == "success":

        state["completed"] += 1


    save_state(state)

def finish_state():

    if not STATE_PATH.exists():

        return


    with open(
        STATE_PATH,
        "r",
        encoding="utf-8"
     ) as f:

        state = json.load(f)


    state["status"] = "completed"


    state["end_time"] = (
        datetime.now()
        .strftime("%Y-%m-%d %H:%M:%S")
    )


    save_state(state)