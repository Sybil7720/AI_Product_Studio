import sys
import subprocess
import time
import json
from pathlib import Path
from datetime import datetime


from .product_context import set_product
from .registry_loader import load_agents

from .state_manager import (
    init_state,
    update_agent_status,
    finish_state
)

from .runtime_logger import (
    log_start,
    log_success,
    log_error
)

from .metrics_manager import (
    update_agent_time
)



# ==========================================
# Task Runtime
# ==========================================


TASK_DIR = Path(
    "tasks"
)


TASK_DIR.mkdir(
    exist_ok=True
)



current_task = None



def create_task(product, agents):

    global current_task


    task_id = (

        "task_"

        +

        datetime.now()
        .strftime("%Y%m%d_%H%M%S")

    )


    task = {

        "task_id": task_id,

        "product": product,

        "status": "running",

        "progress": 0,

        "current_agent": "",

        "start_time":
            datetime.now()
            .isoformat(),

        "agents": [

            {

                "name": agent,

                "status": "waiting",

                "duration": None

            }

            for agent in agents

        ]

    }


    path = TASK_DIR / f"{task_id}.json"


    path.write_text(

        json.dumps(
            task,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"

    )


    current_task = path


    return task_id





def update_task(agent, status, duration=None):


    if not current_task:

        return



    task = json.loads(

        current_task.read_text(
            encoding="utf-8"
        )

    )


    for item in task["agents"]:


        if item["name"] == agent:


            item["status"] = status


            if duration:

                item["duration"] = duration



    completed = sum(

        1

        for x in task["agents"]

        if x["status"] in
        [
            "success",
            "failed"
        ]

    )



    total = len(
        task["agents"]
    )


    task["progress"] = int(

        completed

        /

        total

        *

        100

    )



    task["current_agent"] = agent



    current_task.write_text(

        json.dumps(
            task,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"

    )





# ==========================================
# Run Agent
# ==========================================


def run_agent(agent, product):


    print("\n")
    print("=" * 60)
    print(
        f"Running {agent}"
    )
    print("=" * 60)



    start=time.time()


    log_start(agent)


    update_agent_status(
        agent,
        "running"
    )


    update_task(
        agent,
        "running"
    )



    try:


        subprocess.run(

            [

                sys.executable,

                "-m",

                f"agents.{agent}",

                product

            ],

            check=True

        )



        duration = round(

            time.time()
            -
            start,

            2

        )


        update_agent_time(

            agent,

            duration

        )


        update_agent_status(

            agent,

            "success"

        )


        update_task(

            agent,

            "success",

            duration

        )



        log_success(

            agent,

            duration

        )


        return True



    except Exception as e:



        duration = round(

            time.time()
            -
            start,

            2

        )


        update_agent_status(

            agent,

            "failed"

        )


        update_task(

            agent,

            "failed",

            duration

        )


        log_error(

            agent,

            str(e)

        )


        print(
            "\n⚠️ Agent failed:"
        )

        print(
            agent
        )


        print(
            "Reason:"
        )

        print(
            str(e)
        )


        print(
            "Skipping and continuing pipeline..."
        )


        return False





# ==========================================
# Main
# ==========================================


def main():


    if len(sys.argv) < 2:


        print(
            "Usage:"
        )

        print(
            "python -m agents.pipeline product_name"
        )

        return



    product = sys.argv[1]



    set_product(product)



    print(
        f"\nCurrent product: {product}"
    )



    print("""
========================================
AI Product Pipeline V1.6
========================================
""")



    agents = load_agents()



    create_task(

        product,

        agents

    )



    init_state(

        product,

        agents

    )



    results={}



    for agent in agents:


        result = run_agent(

            agent,

            product

        )


        results[agent]=result




    print("""
========================================
Pipeline Summary
========================================
""")



    for agent,status in results.items():


        if status:


            print(
                "✅",
                agent
            )

        else:


            print(
                "⚠️",
                agent,
                "failed"
            )



    finish_state()



    if current_task:


        task=json.loads(

            current_task.read_text(
                encoding="utf-8"
            )

        )


        task["status"]="completed"


        task["end_time"]=datetime.now().isoformat()



        current_task.write_text(

            json.dumps(
                task,
                indent=4,
                ensure_ascii=False
            ),

            encoding="utf-8"

        )



    print("""
========================================
✅ Product package generated
========================================
""")




if __name__=="__main__":

    main()