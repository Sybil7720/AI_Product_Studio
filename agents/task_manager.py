import json
import time
from pathlib import Path
from datetime import datetime


TASK_ROOT = Path(
    "tasks"
)


RUNNING = TASK_ROOT / "running"
COMPLETED = TASK_ROOT / "completed"
FAILED = TASK_ROOT / "failed"


for folder in [
    RUNNING,
    COMPLETED,
    FAILED
]:
    folder.mkdir(
        parents=True,
        exist_ok=True
    )



def create_task(product):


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

        "created":

            datetime.now()
            .isoformat(),

        "progress":0

    }



    path = RUNNING / f"{task_id}.json"


    path.write_text(

        json.dumps(
            task,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"

    )


    return task_id




def update_task(
    task_id,
    data
):


    path = RUNNING / f"{task_id}.json"


    if not path.exists():

        return



    task=json.loads(

        path.read_text(
            encoding="utf-8"
        )

    )


    task.update(data)



    path.write_text(

        json.dumps(
            task,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"

    )




def finish_task(
    task_id,
    success=True
):


    source = RUNNING / f"{task_id}.json"


    if not source.exists():

        return



    target_dir = (

        COMPLETED
        if success
        else FAILED

    )


    target = target_dir / source.name


    source.rename(
        target
    )