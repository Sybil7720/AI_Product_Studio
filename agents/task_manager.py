import json
from datetime import datetime
from pathlib import Path

from .paths import TASK_ROOT


SCHEMA_VERSION = "1.7"

RUNNING = TASK_ROOT / "running"
COMPLETED = TASK_ROOT / "completed"
FAILED = TASK_ROOT / "failed"

TASK_DIRECTORIES = (RUNNING, COMPLETED, FAILED)


for folder in TASK_DIRECTORIES:
    folder.mkdir(parents=True, exist_ok=True)


def _now():
    return datetime.now().isoformat()


def _task_path(task_id, directories=TASK_DIRECTORIES):
    for directory in directories:
        path = directory / f"{task_id}.json"
        if path.exists():
            return path
    return None


def load_task(task_id):
    path = _task_path(task_id)
    if path is None:
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _save_task(path, task):
    path.write_text(
        json.dumps(task, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )


def create_task(product, agents=None, mode="full"):
    task_id = "task_" + datetime.now().strftime("%Y%m%d_%H%M%S%f")
    created_at = _now()
    task = {
        "schema_version": SCHEMA_VERSION,
        "task_id": task_id,
        "product": product,
        "mode": mode,
        "status": "running",
        "progress": 0,
        "current_agent": None,
        "created_at": created_at,
        "started_at": created_at,
        "ended_at": None,
        "message": None,
        "error": None,
        "agents": [
            {
                "name": agent,
                "status": "waiting",
                "duration": None,
                "error": None,
            }
            for agent in (agents or [])
        ],
    }
    _save_task(RUNNING / f"{task_id}.json", task)
    return task_id


def update_task(task_id, data):
    path = _task_path(task_id, (RUNNING,))
    if path is None:
        return None
    task = json.loads(path.read_text(encoding="utf-8"))
    task.update(data)
    _save_task(path, task)
    return task


def update_agent(task_id, agent, status, duration=None, error=None):
    path = _task_path(task_id, (RUNNING,))
    if path is None:
        return None
    task = json.loads(path.read_text(encoding="utf-8"))

    for item in task["agents"]:
        if item["name"] == agent:
            item["status"] = status
            if duration is not None:
                item["duration"] = duration
            if error is not None:
                item["error"] = error
            break

    finished = sum(
        1
        for item in task["agents"]
        if item["status"] in ("success", "failed")
    )
    total = len(task["agents"])
    task["progress"] = int(finished / total * 100) if total else 0
    task["current_agent"] = agent
    _save_task(path, task)
    return task


def finish_task(task_id, success=True, error=None):
    source = _task_path(task_id, (RUNNING,))
    if source is None:
        return None
    task = json.loads(source.read_text(encoding="utf-8"))

    if success:
        has_agent_failures = any(
            item["status"] == "failed" for item in task.get("agents", [])
        )
        task["status"] = (
            "completed_with_errors" if has_agent_failures else "completed"
        )
        target_dir = COMPLETED
    else:
        task["status"] = "failed"
        target_dir = FAILED

    task["ended_at"] = _now()
    task["error"] = error
    if task.get("agents"):
        finished = sum(
            1
            for item in task["agents"]
            if item["status"] in ("success", "failed")
        )
        task["progress"] = int(finished / len(task["agents"]) * 100)

    _save_task(source, task)
    target = target_dir / source.name
    source.rename(target)
    return task
