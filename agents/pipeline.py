import subprocess
import sys
import time

from .metrics_manager import update_agent_time
from .pipeline_modes import VALID_MODES, select_agents
from .product_context import set_product
from .registry_loader import load_agents
from .runtime_logger import log_error, log_start, log_success
from .state_manager import finish_state, init_state, update_agent_status
from .task_manager import (
    create_task,
    finish_task,
    load_task,
    update_agent,
    update_task,
)


def run_agent(agent, product, task_id):
    print("\n")
    print("=" * 60)
    print(f"Running {agent}")
    print("=" * 60)

    start = time.time()
    log_start(agent)
    update_agent_status(agent, "running")
    update_agent(task_id, agent, "running")

    try:
        subprocess.run(
            [sys.executable, "-m", f"agents.{agent}", product],
            check=True,
        )
        duration = round(time.time() - start, 2)
        update_agent_time(agent, duration)
        update_agent_status(agent, "success")
        update_agent(task_id, agent, "success", duration=duration)
        log_success(agent, duration)
        return True
    except Exception as exc:
        duration = round(time.time() - start, 2)
        error = str(exc)
        update_agent_status(agent, "failed")
        update_agent(
            task_id,
            agent,
            "failed",
            duration=duration,
            error=error,
        )
        log_error(agent, error)
        print("\n⚠️ Agent failed:")
        print(agent)
        print("Reason:")
        print(error)
        print("Skipping and continuing pipeline...")
        return False


def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("python -m agents.pipeline product_name [task_id|research|full]")
        return 1

    product = sys.argv[1]
    argument = sys.argv[2] if len(sys.argv) > 2 else None
    managed_task_id = None if argument in VALID_MODES else argument
    set_product(product)

    print(f"\nCurrent product: {product}")
    print("\n========================================")
    print("AI Product Pipeline V1.8")
    print("========================================\n")

    registered_agents = load_agents()
    task = load_task(managed_task_id) if managed_task_id else None
    mode = argument if argument in VALID_MODES else (task or {}).get("mode", "full")
    agents = select_agents(registered_agents, mode)
    task_id = managed_task_id or create_task(product, agents, mode=mode)
    task = load_task(task_id)
    if task is not None and not task.get("agents"):
        update_task(
            task_id,
            {
                "agents": [
                    {
                        "name": agent,
                        "status": "waiting",
                        "duration": None,
                        "error": None,
                    }
                    for agent in agents
                ]
            },
        )
    update_task(
        task_id,
        {
            "status": "running",
            "mode": mode,
            "message": f"{mode.title()} pipeline started",
        },
    )
    init_state(product, agents)

    results = {}
    for agent in agents:
        results[agent] = run_agent(agent, product, task_id)

    print("\n========================================")
    print("Pipeline Summary")
    print("========================================\n")
    for agent, status in results.items():
        if status:
            print("✅", agent)
        else:
            print("⚠️", agent, "failed")

    finish_state()

    # Worker-managed tasks are finalized by pipeline_worker. Direct CLI runs
    # finalize the task they create here.
    if managed_task_id is None:
        finish_task(task_id, success=True)

    print("\n========================================")
    print("✅ Product pipeline finished")
    print("========================================\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
