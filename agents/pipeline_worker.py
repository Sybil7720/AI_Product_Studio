import subprocess
import sys

from .task_manager import finish_task, update_task


def run_pipeline(product, task_id):
    try:
        update_task(
            task_id,
            {"status": "running", "message": "Pipeline started"},
        )
        subprocess.run(
            [sys.executable, "-m", "agents.pipeline", product, task_id],
            check=True,
        )
        finish_task(task_id, success=True)
    except Exception as exc:
        finish_task(task_id, success=False, error=str(exc))


def main():
    if len(sys.argv) != 3:
        print("Usage: python -m agents.pipeline_worker product_name task_id")
        return 1

    run_pipeline(sys.argv[1], sys.argv[2])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
