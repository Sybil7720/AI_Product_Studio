import subprocess
import sys
from pathlib import Path

from .task_manager import (
    update_task,
    finish_task
)



def run_pipeline(
    product,
    task_id
):


    try:


        update_task(

            task_id,

            {
                "status":"running",
                "message":
                "Pipeline started"
            }

        )


        subprocess.run(

            [

                sys.executable,

                "-m",

                "agents.pipeline",

                product

            ],

            check=True

        )


        update_task(

            task_id,

            {

                "status":
                "completed",

                "progress":
                100

            }

        )


        finish_task(

            task_id,

            True

        )


    except Exception as e:


        update_task(

            task_id,

            {

                "status":
                "failed",

                "error":
                str(e)

            }

        )


        finish_task(

            task_id,

            False

        )