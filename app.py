import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import streamlit as st

from agents.error_utils import safe_error_message, sanitize_text
from agents.design_template_agent import learn_template, load_design_memory, load_template_records
from agents.design_generation_plan_agent import build_design_foundation
from agents.design_image_execution_agent import (
    execute_selected_tasks,
)
from agents.design_shortlist_agent import build_shortlist, load_shortlist
from agents.design_delivery_agent import (
    acknowledge_current_plan,
    get_delivery_state,
    get_eligible_candidates,
    remove_final_selection,
    select_final_image,
)
from agents.design_validation_retry_agent import (
    get_retry_plan,
    retry_batch_missing_validations,
    retry_missing_validations,
    retry_validation,
)
from agents.design_feedback_agent import (
    LIKED_ASPECTS,
    PREFERENCE_REASONS,
    QUALITY_REASONS,
    load_feedback_memory,
    load_preferences,
    record_feedback,
)
from agents.export import build_export, load_export_manifest
from agents.export.export_agent import json_fingerprint
from agents.export.package_builder import build_package_manifest, load_package_manifest
from agents.export.package_metadata_builder import (
    build_package_metadata,
    load_package_metadata,
    package_metadata_is_current,
)
from agents.listing import (
    approve_listing,
    apply_listing_rewrite,
    build_fact_envelope,
    build_listing_draft,
    generate_listing_rewrite,
    get_approval_state,
    get_rewrite_state,
    load_fact_envelope,
    load_listing_draft,
    reject_listing,
    save_listing_edits,
    validate_listing_draft,
)
from agents.pipeline_modes import select_agents
from agents.paths import (
    DESIGN_ROOT, PRODUCT_ROOT, RELEASE_ROOT, REPOSITORY_ROOT, TASK_ROOT,
)
from agents.product_creator import create_product
from agents.reference_query_agent import generate_queries
from agents.reference_image_agent import download_reference_images
from agents.reference_intelligence_agent import select_reference_intelligence
from agents.reference_search_agent import search_references
from agents.reference_visual_agent import analyze_reference_visuals
from agents.registry_loader import load_agents
from agents.task_manager import create_task, finish_task
from agents.video_execution_agent import (
    execute_video_task,
    list_eligible_tasks,
    load_video_outputs,
    rate_video,
)
from agents.video_execution_provider import provider_availability


st.set_page_config(
    page_title="AI Product Studio",
    page_icon="🚀",
    layout="wide",
)

PROJECT_ROOT = REPOSITORY_ROOT
RUNNING_STATUS = "running"
FINISHED_STATUSES = {"completed", "completed_with_errors"}
WORKSPACES = ["Home", "Product", "References", "Design", "Publish"]
UI_STATUS_COLORS = {
    "Success": "green",
    "Warning": "orange",
    "Needs action": "blue",
    "Running": "violet",
    "Blocked": "yellow",
    "Failed": "red",
}
TEMPLATE_STATUS_NAMES = {
    "success", "failed", "error", "pending", "running", "completed", "unknown",
}


def ui_error(prefix, error):
    """Render a sanitized error; Developer Mode adds redacted technical detail."""
    st.error(f"{prefix}: {safe_error_message(error, developer=developer_mode())}")


def load_json(path):
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def load_text(path, default="No data yet."):
    if not path.exists():
        return default
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return default


def first_text(paths, default="No data yet."):
    for path in paths:
        if path.exists():
            return load_text(path, default)
    return default


def is_dashboard_product_name(name):
    """Return whether a directory name is eligible for Dashboard selection."""
    value = str(name or "").strip()
    return bool(value and value not in {".", ".."} and not value.startswith("-"))


def get_products():
    if not PRODUCT_ROOT.exists():
        return []
    return sorted(
        path.name
        for path in PRODUCT_ROOT.iterdir()
        if path.is_dir() and is_dashboard_product_name(path.name)
    )


def normalize_task(task):
    if not task:
        return {}
    if task.get("schema_version") == "1.7":
        return task

    raw_agents = task.get("agents", [])
    if isinstance(raw_agents, dict):
        raw_agents = [
            {"name": name, **(value if isinstance(value, dict) else {})}
            for name, value in raw_agents.items()
        ]

    return {
        "schema_version": "legacy",
        "task_id": task.get("task_id"),
        "product": task.get("product"),
        "mode": task.get("mode", "full"),
        "status": task.get("status", "unknown"),
        "progress": task.get("progress", 0),
        "current_agent": task.get("current_agent"),
        "created_at": task.get("created", task.get("start_time")),
        "started_at": task.get("start_time", task.get("created")),
        "ended_at": task.get("end_time"),
        "message": task.get("message"),
        "error": task.get("error"),
        "agents": [
            {
                "name": agent.get("name"),
                "status": agent.get("status", "waiting"),
                "duration": agent.get("duration", agent.get("time")),
                "error": agent.get("error"),
            }
            for agent in raw_agents
            if isinstance(agent, dict)
        ],
    }


def get_tasks(product=None, mode=None):
    if not TASK_ROOT.exists():
        return []

    tasks = []
    for path in TASK_ROOT.rglob("*.json"):
        task = normalize_task(load_json(path))
        if not task:
            continue
        if product is not None and task.get("product") != product:
            continue
        if mode is not None and task.get("mode", "full") != mode:
            continue
        task = dict(task)
        task["_mtime"] = path.stat().st_mtime
        tasks.append(task)
    return sorted(tasks, key=lambda item: item["_mtime"], reverse=True)


def latest_task(product, mode=None):
    tasks = get_tasks(product, mode)
    return tasks[0] if tasks else {}


def running_task(product, mode):
    return next(
        (
            task
            for task in get_tasks(product, mode)
            if task.get("status") == RUNNING_STATUS
        ),
        {},
    )


def completed_research_task(product):
    return next(
        (
            task
            for task in get_tasks(product, "research")
            if task.get("status") in FINISHED_STATUSES
        ),
        {},
    )


def start_pipeline_task(product, mode):
    existing = running_task(product, mode)
    if existing:
        return existing.get("task_id"), False, "A task in this mode is already running."

    task_agents = select_agents(load_agents(), mode)
    task_id = create_task(product, task_agents, mode=mode)
    try:
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "agents.pipeline_worker",
                product,
                task_id,
            ],
            cwd=PROJECT_ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception as exc:
        finish_task(task_id, success=False, error=safe_error_message(exc))
        return task_id, False, f"Could not start pipeline: {exc}"
    return task_id, True, None


def parse_time(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def task_duration(task):
    start = parse_time(task.get("started_at") or task.get("created_at"))
    end = parse_time(task.get("ended_at"))
    if not start:
        return "-"
    seconds = max(0, int(((end or datetime.now()) - start).total_seconds()))
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes}m {seconds}s" if minutes else f"{seconds}s"


def show_status(status, error=None):
    if status == "completed":
        st.success("Completed successfully")
    elif status == "completed_with_errors":
        st.warning("Completed with Agent errors")
    elif status == "failed":
        st.error(f"Failed: {error or 'Unknown error'}")
    elif status == "running":
        st.info("Pipeline is running in the background")


def show_task_monitor(task):
    if not task:
        st.info("No task exists for this product yet.")
        return

    status = task.get("status", "unknown")
    progress = task.get("progress", 0) or 0
    show_status(status, task.get("error"))
    st.progress(min(max(progress, 0), 100) / 100)

    with st.container(horizontal=True):
        st.metric("Task ID", task.get("task_id", "-"), border=True)
        st.metric("Mode", task.get("mode", "full"), border=True)
        st.metric("Status", status, border=True)
        st.metric("Progress", f"{progress}%", border=True)
        st.metric("Current Agent", task.get("current_agent") or "-", border=True)
        st.metric("Duration", task_duration(task), border=True)

    rows = []
    for agent in task.get("agents", []):
        rows.append(
            {
                "Agent": agent.get("name", "-"),
                "Status": agent.get("status", "waiting"),
                "Duration (s)": agent.get("duration"),
                "Error": agent.get("error") or "",
            }
        )
    if rows and developer_mode():
        with st.expander("Advanced Agent details"):
            st.dataframe(rows, hide_index=True, width="stretch")


def product_image(base):
    preferred = base / "input" / "product.jpg"
    if preferred.exists():
        return preferred
    images = sorted((base / "images").glob("*")) if (base / "images").exists() else []
    return images[0] if images else None


def ui_status(raw_status):
    """Map subsystem status vocabulary to one stable presentation vocabulary."""
    normalized = str(raw_status or "unknown").strip().casefold().replace("-", "_")
    if normalized in {"completed", "ready", "success", "pass", "approved"}:
        return "Success"
    if normalized in {"completed_with_errors", "warning"}:
        return "Warning"
    if normalized == "running" or normalized == "waiting":
        return "Running"
    if normalized in {"stale", "validation_failed", "disqualified"}:
        return "Blocked"
    if normalized == "failed":
        return "Failed"
    return "Needs action"


def _stage(raw_status, reason):
    return {
        "raw_status": raw_status,
        "ui_status": ui_status(raw_status),
        "reason": reason,
    }


def _lifecycle_from_facts(facts):
    """Build lifecycle presentation from already-read facts; deterministic and pure."""
    research_status = facts.get("research_status", "not_run")
    if facts.get("running_task"):
        research_stage = _stage("running", "A product task is running.")
    elif research_status == "completed_with_errors":
        research_stage = _stage(research_status, "Research finished with isolated Agent errors.")
    elif research_status in {"completed", "failed"}:
        research_stage = _stage(research_status, f"Latest Research task is {research_status}.")
    else:
        research_stage = _stage("not_run", "Research has not completed for this product.")

    if facts.get("references_ready"):
        reference_stage = _stage("ready", "Reference results and deterministic ranking are available.")
    elif facts.get("reference_failed"):
        reference_stage = _stage("failed", "The latest Reference build failed without a usable library.")
    else:
        reference_stage = _stage("not_built", "Build the Reference Library.")

    if facts.get("brief_ready") and facts.get("plan_ready"):
        design_stage = _stage("ready", "The current Design Brief and Generation Plan are available.")
    else:
        design_stage = _stage("not_built", "A current Design Brief and Generation Plan are required.")

    if facts.get("machine_ready"):
        validate_stage = _stage("pass", "All planned image types have an eligible candidate.")
    elif facts.get("guard_missing"):
        validate_stage = _stage("validation_failed", "Generated candidates still need Guard validation.")
    elif facts.get("has_candidates"):
        validate_stage = _stage("validation_failed", "No complete machine-ready image set is available.")
    else:
        validate_stage = _stage("not_run", "Generate candidates before image validation can complete.")

    if facts.get("delivery_ready"):
        deliver_stage = _stage("ready", "The canonical Delivery Manifest is ready.")
    elif facts.get("plan_drift"):
        deliver_stage = _stage("stale", "Final Selection has not acknowledged the current Plan.")
    else:
        deliver_stage = _stage("incomplete", "Final Selection and Delivery are incomplete.")

    if facts.get("publish_ready"):
        publish_stage = _stage("ready", "Export assets and the approved Listing are current.")
    elif facts.get("listing_stale") or facts.get("package_stale"):
        publish_stage = _stage("stale", "A saved Publish artifact belongs to an older upstream snapshot.")
    elif facts.get("listing_validation_status") == "failed":
        publish_stage = _stage("failed", "The current Listing did not pass deterministic validation.")
    else:
        publish_stage = _stage("incomplete", "Export and/or approved Listing work remains.")

    setup_ready = facts.get("source_image") and facts.get("profile_ready")
    return {
        "setup": _stage(
            "ready" if setup_ready else "incomplete",
            "Source image and Product Profile are available."
            if setup_ready else "A source image and valid Product Profile are required.",
        ),
        "research": research_stage,
        "references": reference_stage,
        "design": design_stage,
        "validate": validate_stage,
        "deliver": deliver_stage,
        "publish": publish_stage,
    }


def next_recommended_action(state):
    """Return exactly one deterministic navigation recommendation."""
    facts = state.get("facts", state)
    if facts.get("running_task"):
        return {"title": "Monitor running task", "reason": "A product task is currently running.", "workspace": "Product"}
    if not facts.get("source_image"):
        return {"title": "Complete product setup", "reason": "The current product has no readable source image.", "workspace": "Product"}
    if not facts.get("profile_ready") and facts.get("research_status") == "failed":
        return {"title": "Review Research failure", "reason": "Research failed before producing a valid Product Profile.", "workspace": "Product"}
    if not facts.get("profile_ready"):
        return {"title": "Run Research", "reason": "A Product Profile is required for downstream work.", "workspace": "Product"}
    if not facts.get("references_ready"):
        return {"title": "Build Reference Library", "reason": "No usable Reference Library and ranking exist yet.", "workspace": "References"}
    if not facts.get("selected_references_ready"):
        return {"title": "Build Reference Intelligence", "reason": "References exist but no selected visual library is available.", "workspace": "References"}
    if not facts.get("usable_template"):
        return {"title": "Upload and analyze a Design Template", "reason": "Planning requires a reusable Design Profile.", "workspace": "Design"}
    if not facts.get("brief_ready") or not facts.get("plan_ready"):
        return {"title": "Build Design Plan", "reason": "Build the current Brief and evidence-based Generation Plan.", "workspace": "Design"}
    if facts.get("plan_has_tasks") and not facts.get("has_candidates"):
        return {"title": "Generate candidates", "reason": "The Plan has image tasks but no generated candidates.", "workspace": "Design"}
    if facts.get("guard_missing"):
        return {"title": "Run missing validations", "reason": "One or more candidates are missing Fidelity or Content validation.", "workspace": "Design"}
    if facts.get("plan_drift"):
        return {"title": "Review and acknowledge current Plan", "reason": "The Final Image Set belongs to an older Plan snapshot.", "workspace": "Publish"}
    if facts.get("machine_ready") and not facts.get("selection_complete"):
        return {"title": "Select final images", "reason": "Machine-ready candidates require explicit human Final Selection.", "workspace": "Publish"}
    if not facts.get("delivery_ready"):
        return {"title": "Complete Final Image Set", "reason": "Delivery is not ready for the current Plan.", "workspace": "Publish"}
    if not facts.get("package_ready") or facts.get("package_stale"):
        return {"title": "Build Export Package", "reason": "The platform Export Package is missing or stale.", "workspace": "Publish"}
    if not facts.get("package_metadata_ready"):
        return {"title": "Complete Package Metadata", "reason": "Platform metadata still requires preparation or manual fields.", "workspace": "Publish"}
    if not facts.get("listing_draft_ready"):
        return {"title": "Build Listing Draft", "reason": "No current deterministic Listing Draft exists.", "workspace": "Publish"}
    if facts.get("listing_validation_status") != "pass" or facts.get("listing_stale"):
        return {"title": "Review and validate Listing", "reason": "The Listing must pass validation against current facts.", "workspace": "Publish"}
    if not facts.get("approval_ready"):
        return {"title": "Review and approve Listing", "reason": "A current human approval is still required.", "workspace": "Publish"}
    return {"title": "Product package ready", "reason": "Export assets and the approved Listing are current.", "workspace": "Publish"}


def derive_product_lifecycle(product):
    """Read existing artifacts and derive workflow state without persisting anything."""
    base = PRODUCT_ROOT / product
    source = product_image(base)
    profile = load_json(base / "vision" / "product_profile.json")
    research_tasks = get_tasks(product, "research")
    active = next((item for item in get_tasks(product) if item.get("status") == "running"), {})
    latest_research = research_tasks[0] if research_tasks else {}
    reference_dir = base / "references"
    references = load_json(reference_dir / "references.json")
    ranked_path = reference_dir / "ranked.json"
    provider_status = load_json(reference_dir / "provider_status.json")
    selected_references = load_json(reference_dir / "selected_references.json")
    brief = load_json(base / "design" / "design_brief.json")
    plan = load_json(base / "design" / "generation_plan.json")
    generated_dir = base / "design" / "generated"
    metadata_paths = sorted(
        path for path in generated_dir.glob("*_v*.json")
        if not path.name.endswith(("_fidelity.json", "_content.json"))
    )
    metadata = [load_json(path) for path in metadata_paths]
    successful = [item for item in metadata if item.get("generation_status", item.get("status")) == "success"]
    guard_missing = any(
        item.get("fidelity_status", "not_run") in {"not_run", "validation_failed", ""}
        or item.get("content_status", "not_run") in {"not_run", "validation_failed", ""}
        for item in successful
    )
    try:
        delivery_state = get_delivery_state(product)
    except (OSError, ValueError, json.JSONDecodeError):
        delivery_state = {}
    completeness = delivery_state.get("completeness", {})
    delivery_manifest = load_json(base / "design" / "delivery" / "delivery_manifest.json")
    try:
        export_manifest = load_export_manifest(product, "1688")
        package_manifest = load_package_manifest(product, "1688")
        package_metadata = load_package_metadata(product, "1688")
    except (OSError, ValueError, json.JSONDecodeError):
        export_manifest, package_manifest, package_metadata = {}, {}, {}
    package_current = bool(
        package_manifest
        and package_manifest.get("export_id") == export_manifest.get("export_id")
        and package_manifest.get("source_delivery", {}).get("fingerprint")
        == export_manifest.get("source_delivery_fingerprint")
        and package_manifest.get("source_export", {}).get("fingerprint") == json_fingerprint(export_manifest)
    )
    metadata_current = package_metadata_is_current(package_metadata, package_manifest)
    listing_root = base / "listing" / "1688"
    listing_draft = load_listing_draft(product, "1688")
    listing_validation = load_json(listing_root / "listing_validation.json")
    try:
        approval = get_approval_state(product, "1688")
    except (OSError, ValueError, json.JSONDecodeError):
        approval = {"status": "pending", "stale": False, "draft_stale": False}
    design_memory = load_design_memory()
    indexed_templates = any(
        item.get("profile_path") and Path(item["profile_path"]).is_file()
        for item in design_memory.get("templates", [])
        if isinstance(item, dict)
    )
    local_template_profiles = any(
        path.is_file()
        for path in (DESIGN_ROOT / "templates").glob(
            "template_*/analysis/design_profile.json"
        )
    )
    facts = {
        "source_image": str(source) if source else "",
        "profile_ready": bool(profile),
        "running_task": active,
        "research_status": latest_research.get("status", "not_run"),
        "references_ready": bool(references.get("references")) and ranked_path.is_file(),
        "reference_failed": provider_status.get("status") == "failed" and not references.get("references"),
        "selected_references_ready": bool(selected_references.get("top_overall")),
        "usable_template": indexed_templates or local_template_profiles,
        "brief_ready": bool(brief),
        "plan_ready": bool(plan),
        "plan_has_tasks": bool(plan.get("tasks")),
        "has_candidates": bool(metadata),
        "guard_missing": guard_missing,
        "machine_ready": completeness.get("machine_ready") is True,
        "selection_complete": completeness.get("selection_complete") is True,
        "plan_drift": delivery_state.get("plan_drift", {}).get("drift") is True,
        "delivery_ready": (
            delivery_manifest.get("status") == "ready"
            and delivery_manifest.get("completeness", {}).get("delivery_ready") is True
        ),
        "export_ready": export_manifest.get("status") == "ready",
        "package_ready": package_current and package_manifest.get("status") == "ready",
        "package_stale": bool(package_manifest) and not package_current,
        "package_metadata_ready": metadata_current and package_metadata.get("status") == "ready",
        "listing_draft_ready": bool(listing_draft),
        "listing_validation_status": listing_validation.get("status", "not_run"),
        "listing_stale": bool(approval.get("stale") or approval.get("draft_stale")),
        "approval_ready": approval.get("status") == "approved" and not approval.get("stale") and not approval.get("draft_stale"),
    }
    facts["publish_ready"] = bool(
        facts["package_ready"]
        and facts["listing_validation_status"] == "pass"
        and facts["approval_ready"]
    )
    return {
        "product": product,
        "profile": profile,
        "facts": facts,
        "stages": _lifecycle_from_facts(facts),
        "next_action": next_recommended_action(facts),
        "recent_task": active or (get_tasks(product)[0] if get_tasks(product) else {}),
        "delivery": delivery_state,
        "export_status": export_manifest.get("status", "not_built"),
        "package_status": package_manifest.get("status", "not_built") if package_current else "stale" if package_manifest else "not_built",
        "listing_validation": listing_validation,
        "approval": approval,
    }


def developer_mode():
    return bool(st.session_state.get("developer_mode", False))


def render_status_badge(status, *, help_text=None):
    st.badge(
        status,
        color=UI_STATUS_COLORS.get(status, "blue"),
        help=help_text,
    )


def render_request_preview(
    provider, model, operation, application_requests,
    maximum_network_requests, image_requests=0, retry_policy="None",
    auto_apply=False, auto_approve=False,
):
    with st.container(border=True):
        st.markdown("**Request preview**")
        with st.container(horizontal=True):
            st.metric("Operation", operation, border=True)
            st.metric("Provider", provider, border=True)
            st.metric("Request budget", application_requests, border=True)
        with st.expander("Advanced request details"):
            rows = (
                ("Model", model),
                ("Maximum network requests", maximum_network_requests),
                ("Image requests", image_requests), ("Retry policy", retry_policy),
                ("Auto Apply", "Yes" if auto_apply else "No"),
                ("Auto Approve", "Yes" if auto_approve else "No"),
            )
            st.dataframe(
                [{"Field": key, "Value": str(value)} for key, value in rows],
                hide_index=True,
            )


def render_actionable_error(
    what_happened, preserved, next_step, *, details="", severity="error"
):
    if severity == "warning":
        st.warning(what_happened)
    else:
        st.error(what_happened)
    st.caption(f"Preserved: {preserved}")
    st.caption(f"Next: {next_step}")
    if details and developer_mode():
        with st.expander("Advanced error details"):
            st.code(str(details))


def show_advanced_json(label, value):
    if developer_mode():
        with st.expander(label):
            st.json(value)


def _set_workspace(workspace):
    st.session_state["workspace"] = workspace


def _set_design_step(step):
    st.session_state["workspace"] = "Design"
    st.session_state["design_step"] = step


def render_home(product):
    st.title("Product command center")
    state = derive_product_lifecycle(product)
    profile = state.get("profile", {})
    identity = profile.get("product_identity", {})
    base = PRODUCT_ROOT / product
    facts = state["facts"]
    with st.container(border=True):
        image_column, detail_column = st.columns([1, 3], vertical_alignment="center")
        with image_column:
            source = product_image(base)
            if source:
                st.image(source, width="stretch")
        with detail_column:
            st.subheader(identity.get("name_en") or identity.get("name_cn") or product)
            st.write(identity.get("name_cn") or "Product identity pending Research")
            st.caption(profile.get("category") or "Category pending Research")

    if not facts.get("source_image"):
        st.warning("Product setup is incomplete. Add a readable source image before Research.")
        st.button(
            "Complete Setup", type="primary", on_click=_set_workspace,
            args=("Product",), key=f"home_setup_{product}",
        )
        return

    if not facts.get("profile_ready") and not facts.get("running_task"):
        st.success("Setup ready")
        st.info("Research has not completed for this product.")
        st.button(
            "Run Research", type="primary", on_click=_set_workspace,
            args=("Product",), key=f"home_research_{product}",
        )
        return

    st.subheader("Lifecycle")
    labels = (
        ("setup", "Setup"), ("research", "Research"),
        ("references", "References"), ("design", "Design"),
        ("validate", "Validate"), ("deliver", "Deliver"),
        ("publish", "Publish"),
    )
    with st.container(horizontal=True):
        for key, label in labels:
            stage = state["stages"][key]
            with st.container(border=True):
                st.markdown(f"**{label}**")
                render_status_badge(stage["ui_status"], help_text=stage["reason"])

    action = state["next_action"]
    with st.container(border=True):
        st.subheader("Next recommended action")
        st.markdown(f"### {action['title']}")
        st.write(action["reason"])
        st.caption(f"Target workspace: {action['workspace']}")
        st.button(
            f"Go to {action['workspace']}",
            type="primary",
            icon=":material/arrow_forward:",
            on_click=_set_workspace,
            args=(action["workspace"],),
            key=f"home_next_{product}_{action['workspace']}",
        )

    recent = state.get("recent_task", {})
    if recent:
        with st.container(border=True):
            st.subheader("Current task" if recent.get("status") == "running" else "Recent result")
            with st.container(horizontal=True):
                st.metric("Mode", recent.get("mode", "-"), border=True)
                st.metric("Status", recent.get("status", "unknown"), border=True)
                st.metric("Progress", f"{recent.get('progress', 0)}%", border=True)
                st.metric("Current Agent", recent.get("current_agent") or "-", border=True)
            render_status_badge(ui_status(recent.get("status")))
            if developer_mode():
                show_task_monitor(recent)

    blockers = [
        (label, state["stages"][key]) for key, label in labels
        if state["stages"][key]["ui_status"] in {"Warning", "Blocked", "Failed"}
    ]
    if blockers:
        severity = {"Failed": 0, "Blocked": 1, "Warning": 2}
        label, blocker = min(
            blockers,
            key=lambda item: severity[item[1]["ui_status"]],
        )
        render_actionable_error(
            f"{label}: {blocker['reason']}",
            "Existing successful product artifacts remain on disk.",
            action["title"],
            severity="warning" if blocker["ui_status"] == "Warning" else "error",
        )
    downstream = []
    if facts.get("has_candidates"):
        downstream.append(("Generated candidates", len(list((base / "design" / "generated").glob("*_v*.png")))))
    if facts.get("export_ready"):
        downstream.append(("Export", state.get("export_status", "ready").upper()))
    if facts.get("package_ready"):
        downstream.append(("Package", state.get("package_status", "ready").upper()))
    if facts.get("listing_draft_ready"):
        downstream.append(("Listing", state.get("listing_validation", {}).get("status", "not_run").upper()))
    if downstream:
        with st.container(horizontal=True):
            for label, value in downstream:
                st.metric(label, value, border=True)


def show_research_results(base, profile, decision):
    market = load_json(base / "market" / "market_report.json")
    competitors = load_json(base / "competitor" / "search_results.json")
    identity = profile.get("product_identity", {})

    overview_left, overview_right = st.columns([1, 2], vertical_alignment="top")
    with overview_left:
        image = product_image(base)
        if image:
            st.image(image, width="stretch")
        else:
            st.info("No product image found.")
    with overview_right:
        st.markdown(f"**中文：** {identity.get('name_cn', '-')}")
        st.markdown(f"**English:** {identity.get('name_en', '-')}")
        st.markdown(f"**日本語：** {identity.get('name_jp', '-')}")
        st.markdown(f"**Category:** {profile.get('category', '-')}")

    price = market.get("price_analysis", {})
    with st.container(horizontal=True):
        st.metric("Market opportunity", market.get("market_opportunity", {}).get("score", "-"), border=True)
        st.metric("Competitors", market.get("competitor_count", "-"), border=True)
        st.metric("Average price", price.get("average", "-"), border=True)
        st.metric("Total reviews", market.get("review_signal", {}).get("total_reviews", "-"), border=True)

    research_left, research_right = st.columns(2)
    with research_left:
        with st.container(border=True):
            st.subheader("Competitor data")
            if competitors:
                competitor_rows = competitors.get("results", competitors.get("competitors", []))
                if isinstance(competitor_rows, list):
                    st.write(f"{len(competitor_rows)} competitor records available.")
                else:
                    st.write("Competitor research is available.")
                show_advanced_json("Advanced competitor JSON", competitors)
            else:
                st.markdown(load_text(base / "competitor" / "report.md"))
    with research_right:
        with st.container(border=True):
            st.subheader("Pricing")
            st.markdown(
                first_text(
                    [
                        base / "output" / "pricing" / "pricing_strategy.md",
                        base / "package" / "pricing" / "pricing_strategy.md",
                    ]
                )
            )

    with st.expander("Research report"):
        st.markdown(load_text(base / "research.md"))


def show_production_results(base):
    amazon = base / "output" / "platform" / "amazon"
    tiktok = base / "output" / "platform" / "tiktok"
    xiaohongshu = base / "output" / "platform" / "xiaohongshu"

    platform_left, platform_right = st.columns(2)
    with platform_left:
        with st.container(border=True):
            st.subheader("Amazon listing")
            for label, name in (
                ("Title", "title.md"),
                ("Bullet points", "bullet_points.md"),
                ("Description", "description.md"),
                ("Keywords", "keywords.md"),
            ):
                st.markdown(f"**{label}**")
                st.markdown(first_text([amazon / name, base / "package" / "amazon" / "listing.md"]))
    with platform_right:
        with st.container(border=True):
            st.subheader("TikTok")
            for name in ("hooks.md", "script.md", "caption.md", "hashtags.md"):
                path = tiktok / name
                if path.exists():
                    st.markdown(load_text(path))
            st.subheader("Xiaohongshu")
            for name in ("title.md", "note.md", "hashtags.md", "comments.md"):
                path = xiaohongshu / name
                if path.exists():
                    st.markdown(load_text(path))

    strategy_left, strategy_right = st.columns(2)
    with strategy_left:
        with st.container(border=True):
            st.subheader("Image strategy")
            image_strategy = load_json(base / "intelligence" / "image_strategy.json")
            if image_strategy:
                st.write(image_strategy.get("summary") or "Image strategy is available.")
                show_advanced_json("Advanced image strategy JSON", image_strategy)
            else:
                st.markdown(first_text([base / "package" / "images" / "visual_strategy.md"]))
            generated_images = sorted((base / "generated" / "images").glob("*"))
            if generated_images:
                st.image(generated_images, width="stretch")
    with strategy_right:
        with st.container(border=True):
            st.subheader("Video strategy")
            st.markdown(
                first_text(
                    [
                        base / "output" / "video" / "video_strategy.md",
                        base / "package" / "video" / "video_strategy.md",
                    ]
                )
            )
            videos = sorted((base / "generated" / "videos").glob("*"))
            for video in videos:
                st.video(video)

    release_path = RELEASE_ROOT / f"{base.name}_AI_Package"
    package_exists = (base / "package").exists() and any((base / "package").rglob("*"))
    export_exists = release_path.exists() and any(release_path.rglob("*"))
    with st.container(horizontal=True):
        st.metric("Package", "Ready" if package_exists else "Not generated", border=True)
        st.metric("Export", "Ready" if export_exists else "Not generated", border=True)


def safe_template_label(record):
    """Return a deterministic presentation label without changing template data."""
    profile = record.get("profile", {}) if isinstance(record, dict) else {}
    identity = profile.get("template_identity", {}) if isinstance(profile, dict) else {}
    memory = record.get("memory", {}) if isinstance(record, dict) else {}
    candidates = (
        identity.get("name"),
        memory.get("template_name") if isinstance(memory, dict) else None,
        Path(record["source_path"]).stem if record.get("source_path") else None,
    )
    for candidate in candidates:
        value = str(candidate or "").strip()
        if value and value.casefold() not in TEMPLATE_STATUS_NAMES:
            return value
    template_id = str(record.get("template_id") or "template").strip()
    suffix = template_id.removeprefix("template_")[:12]
    return f"Template {suffix}" if suffix else "Template"


def template_analysis_status(record):
    """Present analysis state separately from template identity."""
    profile = record.get("profile", {}) if isinstance(record, dict) else {}
    error = record.get("error", {}) if isinstance(record, dict) else {}
    if error and not profile:
        return "Failed"
    if error:
        return "Ready with warning"
    raw = str(profile.get("status") or "").strip().casefold() if profile else ""
    if raw in {"failed", "error"}:
        return "Failed"
    if raw in {"pending", "running"}:
        return raw.title()
    return "Ready" if profile else "Not analyzed"


def resolve_template_preview(record):
    """Prefer an existing preview, then the existing original source."""
    template_id = str(record.get("template_id") or "")
    preview_dir = DESIGN_ROOT / "templates" / template_id / "preview"
    previews = sorted(
        path for path in preview_dir.glob("preview.*")
        if path.is_file() and path.suffix.casefold() in {".jpg", ".jpeg", ".png", ".webp"}
    )
    if previews:
        return previews[0]
    source = Path(record.get("source_path") or "")
    return source if record.get("source_path") and source.is_file() else None


def template_display_labels(records):
    """Disambiguate duplicate visible names with a stable template-ID suffix."""
    base = {record["template_id"]: safe_template_label(record) for record in records}
    counts = {}
    for label in base.values():
        counts[label.casefold()] = counts.get(label.casefold(), 0) + 1
    return {
        template_id: (
            f"{label} · {template_id.removeprefix('template_')[:8]}"
            if counts[label.casefold()] > 1 else label
        )
        for template_id, label in base.items()
    }


def show_design_template(record):
    profile = record.get("profile", {})
    error = record.get("error", {})
    preview_path = resolve_template_preview(record)

    with st.container(border=True):
        image_column, details_column = st.columns([1, 2], vertical_alignment="top")
        with image_column:
            with st.container(border=True):
                if preview_path:
                    st.image(preview_path, width="stretch")
                    st.caption("Template preview")
                else:
                    st.info("Preview unavailable")
            st.caption(record.get("template_id", "-"))
        with details_column:
            if error and not profile:
                st.error(f"Analysis failed: {error.get('error', 'Unknown error')}")
                return
            if error:
                st.warning(
                    "Latest analysis failed; showing the last successful profile: "
                    f"{error.get('error', 'Unknown error')}"
                )

            identity = profile.get("template_identity", {})
            colors = profile.get("color_system", {})
            st.subheader(safe_template_label(record))
            st.write("**Analysis status:**", template_analysis_status(record))
            tags = identity.get("style_tags", [])
            st.write("**Style tags:**", ", ".join(tags) if tags else "Not provided")
            palette = colors.get("palette", [])
            st.write("**Color palette:**", ", ".join(map(str, palette)) if palette else "unknown")
            st.write("**Layout:**", profile.get("layout", {}).get("summary", "unknown"))
            st.write("**Typography:**", profile.get("typography", {}).get("summary", "unknown"))
            st.write(
                "**Product rendering:**",
                profile.get("product_rendering", {}).get("summary", "unknown"),
            )
            st.markdown("**Reusable rules**")
            rules = profile.get("reusable_rules", [])
            if rules:
                for rule in rules:
                    st.markdown(f"- {rule}")
            else:
                st.write("unknown")
            st.write("**Confidence:**", profile.get("confidence", {}))

        if profile:
            show_advanced_json("Advanced Design Profile JSON", profile)


def show_generation_plan(plan, summary_only=False):
    st.info("Planning only — no image has been generated yet.")
    image_set = plan.get("image_set_strategy")
    if image_set:
        st.subheader("Recommended Image Set")
        order = {
            name: index for index, name in enumerate((
                "hero", "feature", "detail", "material", "dimension",
                "package_contents", "installation", "lifestyle",
                "compatibility", "comparison",
            ))
        }
        entries = image_set.get("applicable", []) + image_set.get("excluded", [])
        entries.sort(key=lambda item: order.get(item.get("image_type"), 99))
        for item in entries:
            if not item.get("applicable"):
                marker = "❌ excluded"
            elif item.get("selected_for_plan"):
                marker = "✅ applicable + selected"
            else:
                marker = "🟡 applicable but not selected due to limit"
            with st.container(border=True):
                st.markdown(f"**{item.get('image_type', 'image').replace('_', ' ').title()} — {marker}**")
                st.caption(
                    f"Confidence: {item.get('confidence', 'unknown')} · "
                    f"{item.get('reason', '')}"
                )
                st.write("**Selection:**", item.get("selection_reason", ""))
                with st.expander("Evidence"):
                    st.json(item.get("evidence", []))
    preference_context = plan.get("preference_context")
    if preference_context:
        st.subheader("Preference context")
        with st.container(horizontal=True):
            st.metric("Trend status", preference_context.get("status", "-"), border=True)
            st.metric("Sample size", preference_context.get("sample_size", 0), border=True)
            st.metric("Applied", "Yes" if preference_context.get("applied") else "No", border=True)
        if preference_context.get("status") == "early_signal":
            st.info("Preferences observed but not applied yet.")
        show_advanced_json(
            "Advanced applied signals and task adjustments",
            preference_context.get("adjustments", []),
        )
        show_advanced_json(
            "Advanced ignored preference signals",
            preference_context.get("ignored_signals", []),
        )
    if summary_only:
        show_advanced_json("Advanced Generation Plan JSON", plan)
        return
    tasks = plan.get("tasks", [])
    if not tasks:
        st.warning("No applicable image tasks were planned from the available evidence.")
        return
    for task in tasks:
        with st.container(border=True):
            with st.container(horizontal=True):
                st.metric("Image type", task.get("image_type", "-"), border=True)
                st.metric("Operation", str(task.get("operation", "-")).title(), border=True)
                st.metric("Priority", task.get("priority", "-"), border=True)
                st.metric("Ratio", task.get("canvas_ratio", "-"), border=True)
            st.write("**Purpose:**", task.get("purpose", "-"))
            st.write("**Composition:**", task.get("composition", "-"))
            st.write("**Selling points:**")
            points = task.get("selling_points", [])
            if points:
                for point in points:
                    st.markdown(
                        f"- {point.get('text', 'unknown')} "
                        f"(`{point.get('source', 'unknown')}`)"
                    )
            else:
                st.write("No verified selling points assigned.")
            st.write("**Template rules:**", task.get("template_rules_used", []))
            st.write("**References:**", task.get("reference_ids_used", []))
            task_adjustments = task.get("preference_adjustment_ids", [])
            if task_adjustments:
                st.write("**Preference adjustments:**", task_adjustments)
            if task.get("reference_fallback_used"):
                st.caption("Category references unavailable; Top Overall fallback was used.")
            if developer_mode():
                with st.expander("Advanced prompt and constraints"):
                    st.write("**Generation prompt**")
                    st.write(task.get("generation_prompt", ""))
                    st.write("**Edit instructions**")
                    st.write(task.get("edit_instructions", []))
                    st.write("**Negative constraints**")
                    st.write(task.get("negative_constraints", []))


def _show_generated_candidate(
    product, generated_dir, metadata_path, shortlist_candidate, recommended,
    final_selected=False,
):
    metadata = load_json(metadata_path)
    output = Path(metadata.get("output_image", ""))
    with st.container(border=True):
        st.badge("GENERATED")
        if recommended:
            st.badge("RECOMMENDED FOR HUMAN REVIEW", color="green")
        if final_selected:
            st.badge("FINAL SELECTED", color="blue")
        if metadata.get("user_rating") == "keep":
            st.badge("USER KEEP", color="blue")
        st.write(
            f"**{str(metadata.get('image_type', 'image')).replace('_', ' ').title()} · "
            f"Candidate #{metadata.get('candidate_index', 1)} · {metadata.get('version', '-')}**"
        )
        if metadata.get("status") == "success" and output.is_file():
            st.image(output, width="stretch")
        elif metadata.get("status") == "failed":
            st.error(sanitize_text(metadata.get("generation_error") or metadata.get("error") or "Image generation failed."))
        fidelity_path = generated_dir / f"{output.stem}_fidelity.json" if output.name else None
        content_path = generated_dir / f"{output.stem}_content.json" if output.name else None
        fidelity = load_json(fidelity_path) if fidelity_path else {}
        content = load_json(content_path) if content_path else {}
        fidelity_status = metadata.get("fidelity_status", fidelity.get("fidelity_status", "not_run"))
        content_status = metadata.get("content_status", content.get("content_status", "not_run"))
        with st.container(horizontal=True):
            st.badge(
                f"Fidelity {str(fidelity_status).upper()}",
                color="green" if fidelity_status == "pass" else "orange" if fidelity_status == "warning" else "red" if fidelity_status == "failed" else "gray",
            )
            st.badge(
                f"Content {str(content_status).upper()}",
                color="green" if content_status == "pass" else "orange" if content_status == "warning" else "red" if content_status == "failed" else "gray",
            )
        if fidelity_status == "warning":
            st.warning("Fidelity warning: " + "; ".join(map(str, fidelity.get("notes", []) or ["Some product details could not be verified."])))
        elif fidelity_status == "failed":
            for field, label in (("added_components", "Added"), ("missing_components", "Missing"), ("duplicated_components", "Duplicated"), ("altered_components", "Altered")):
                if fidelity.get(field):
                    st.error(f"{label} components: {', '.join(map(str, fidelity[field]))}")
        if content_status == "warning":
            st.warning("Content warning: " + "; ".join(map(str, content.get("notes", []) or ["Some visible text could not be verified."])))
        elif content_status == "failed":
            for field, label in (("unsupported_claims", "Unsupported claims"), ("foreign_product_terms", "Foreign product terms"), ("brand_or_model_leakage", "Brand/model leakage"), ("reference_text_leakage", "Reference text leakage")):
                if content.get(field):
                    st.error(f"{label}: {', '.join(map(str, content[field]))}")
        retry_plan = None
        if metadata.get("generation_status", metadata.get("status")) == "success" and output.is_file():
            try:
                retry_plan = get_retry_plan(product, image_path=output)
            except (OSError, ValueError, json.JSONDecodeError):
                retry_plan = None
        retry_states = {}
        if retry_plan:
            retry_states = {
                item["guard"]: item
                for item in retry_plan.get("items", []) + retry_plan.get("blocked_items", [])
            }
        for guard in ("fidelity", "content"):
            validation = metadata.get(f"{guard}_validation")
            validation = validation if isinstance(validation, dict) else {}
            state = retry_states.get(guard, {})
            attempts = validation.get("attempts", state.get("attempts", 0))
            last_at = validation.get("last_attempt_at", validation.get("validated_at", ""))
            last_error = validation.get("last_error", metadata.get(f"{guard}_error", ""))
            guard_status = fidelity_status if guard == "fidelity" else content_status
            if guard_status not in {"pass", "warning", "failed"} or last_error:
                st.caption(
                    f"{guard.title()} attempts: {attempts} · "
                    f"Last validation: {last_at or '-'}"
                )
                if last_error:
                    st.caption(f"Last validation error: {last_error}")
        actual_failures = []
        if fidelity_status == "failed" and any(
            fidelity.get(field) for field in (
                "added_components", "missing_components",
                "duplicated_components", "altered_components",
            )
        ):
            actual_failures.append("Fidelity")
        if content_status == "failed" and any(
            content.get(field) for field in (
                "unsupported_claims", "foreign_product_terms",
                "brand_or_model_leakage", "reference_text_leakage",
            )
        ):
            actual_failures.append("Content")
        if actual_failures:
            st.error(
                "Actual quality failure — regenerate or review, not validation retry: "
                + ", ".join(actual_failures)
            )
        if shortlist_candidate:
            st.write("**Shortlist status:**", shortlist_candidate.get("shortlist_status", "-"))
            st.write("**Shortlist score:**", shortlist_candidate.get("shortlist_score", "-"))
            st.write("**Reasons:**", shortlist_candidate.get("reasons", []))
        if metadata.get("user_rating"):
            st.caption(f"Current rating: {metadata['user_rating']}")
        if developer_mode():
            with st.expander("Advanced candidate details"):
                st.write("**Provider / Model:**", metadata.get("provider", "-"), metadata.get("model", "-"))
                st.write("**Template:**", metadata.get("template_id") or "-")
                st.write("**Reference IDs:**", metadata.get("reference_ids", []))
                st.write("**Prompt:**", metadata.get("generation_prompt", ""))
                st.json(metadata)
                if fidelity:
                    st.markdown("**Fidelity sidecar**")
                    st.json(fidelity)
                if content:
                    st.markdown("**Content sidecar**")
                    st.json(content)
        eligible_guards = {
            item.get("guard") for item in (retry_plan or {}).get("items", [])
        }
        if eligible_guards:
            st.warning("Validation unavailable")
            st.caption(
                "This retry will make "
                f"{int('fidelity' in eligible_guards)} Fidelity requests and "
                f"{int('content' in eligible_guards)} Content requests. "
                "No image will be generated."
            )
            with st.container(horizontal=True):
                if "fidelity" in eligible_guards and st.button(
                    "Retry Fidelity", key=f"retry_fidelity_{product}_{metadata_path.name}",
                    icon=":material/fact_check:",
                ):
                    retry_validation(product, output, "fidelity")
                    st.rerun()
                if "content" in eligible_guards and st.button(
                    "Retry Content", key=f"retry_content_{product}_{metadata_path.name}",
                    icon=":material/policy:",
                ):
                    retry_validation(product, output, "content")
                    st.rerun()
                if st.button(
                    "Retry Missing Validations",
                    key=f"retry_missing_{product}_{metadata_path.name}",
                    icon=":material/refresh:",
                ):
                    retry_missing_validations(product, output)
                    st.rerun()
        if metadata.get("status") == "success":
            with st.expander("👍 Keep feedback"):
                with st.form(f"keep_feedback_{product}_{metadata_path.name}"):
                    liked = st.multiselect("Liked aspects", sorted(LIKED_ASPECTS), key=f"liked_{product}_{metadata_path.name}")
                    keep_note = st.text_area("Optional note", key=f"keep_note_{product}_{metadata_path.name}")
                    save_keep = st.form_submit_button("Save Keep Feedback")
                if save_keep:
                    try:
                        record_feedback(product, output, "keep", liked_aspects=liked, note=keep_note)
                        build_shortlist(product)
                        st.rerun()
                    except Exception as exc:
                        ui_error("Could not save Keep feedback", exc)
            with st.expander("👎 Reject feedback"):
                with st.form(f"reject_feedback_{product}_{metadata_path.name}"):
                    quality_reasons = st.multiselect("Quality reasons", sorted(QUALITY_REASONS), key=f"quality_reasons_{product}_{metadata_path.name}")
                    preference_reasons = st.multiselect("Preference reasons", sorted(PREFERENCE_REASONS), key=f"preference_reasons_{product}_{metadata_path.name}")
                    reject_note = st.text_area("Optional note", key=f"reject_note_{product}_{metadata_path.name}")
                    save_reject = st.form_submit_button("Save Reject Feedback")
                if save_reject:
                    try:
                        record_feedback(product, output, "reject", quality_reasons=quality_reasons, preference_reasons=preference_reasons, note=reject_note)
                        build_shortlist(product)
                        st.rerun()
                    except Exception as exc:
                        ui_error("Could not save Reject feedback", exc)


def show_generated_design_images(product):
    generated_dir = PRODUCT_ROOT / product / "design" / "generated"
    metadata_files = sorted(
        (path for path in generated_dir.glob("*_v*.json") if not path.name.endswith(("_fidelity.json", "_content.json"))),
        reverse=True,
    )
    if not metadata_files:
        st.info("No Design Studio images have been generated yet.")
        return
    shortlist = load_shortlist(product)
    shortlist_groups = {
        (item.get("generation_batch_id"), item.get("task_id")): item
        for item in shortlist.get("batches", [])
    }
    try:
        delivery_state = get_delivery_state(product)
    except (OSError, ValueError, json.JSONDecodeError):
        delivery_state = {}
    final_images = {
        item.get("selected_candidate", {}).get("image")
        for item in delivery_state.get("types", [])
        if item.get("selected")
    }
    batched = {}
    legacy = []
    for path in metadata_files:
        metadata = load_json(path)
        batch_id = metadata.get("generation_batch_id")
        if batch_id:
            batched.setdefault((metadata.get("task_id", ""), batch_id), []).append(path)
        else:
            legacy.append(path)
    st.subheader("Generated results")
    rendered_batch_retry = set()
    for (task_id, batch_id), paths in sorted(batched.items(), reverse=True):
        st.markdown(f"### Task `{task_id}`")
        st.caption(f"Generation batch: {batch_id}")
        if batch_id not in rendered_batch_retry:
            rendered_batch_retry.add(batch_id)
            try:
                batch_retry_plan = get_retry_plan(product, batch_id=batch_id)
            except (OSError, ValueError, json.JSONDecodeError):
                batch_retry_plan = {}
            if batch_retry_plan.get("total_requests"):
                st.info(
                    "This retry will make "
                    f"{batch_retry_plan.get('fidelity_requests', 0)} Fidelity requests and "
                    f"{batch_retry_plan.get('content_requests', 0)} Content requests. "
                    "No image will be generated."
                )
                if st.button(
                    "Retry All Missing Validations",
                    key=f"retry_batch_{product}_{batch_id}",
                    icon=":material/refresh:",
                ):
                    retry_batch_missing_validations(product, batch_id)
                    st.rerun()
        group = shortlist_groups.get((batch_id, task_id), {})
        by_metadata = {
            Path(item.get("metadata", "")).name: item for item in group.get("candidates", [])
        }
        recommended = group.get("recommended_candidate", "")
        paths.sort(key=lambda path: load_json(path).get("candidate_index", 1))
        columns = st.columns(min(3, len(paths)))
        for column, path in zip(columns, paths):
            candidate = by_metadata.get(path.name, {})
            with column:
                _show_generated_candidate(
                    product, generated_dir, path, candidate,
                    bool(candidate and candidate.get("image") == recommended),
                    load_json(path).get("output_image") in final_images,
                )
    if legacy and developer_mode():
        st.markdown("### Legacy outputs")
        st.caption("Created before multi-candidate batches; history is preserved without migration.")
        for path in legacy:
            _show_generated_candidate(
                product, generated_dir, path, {}, False,
                load_json(path).get("output_image") in final_images,
            )


def show_final_image_set(product, allow_selection=True):
    st.subheader("Final Image Set")
    st.caption(
        "Keep / Reject records feedback. Final Select is a separate, explicit canonical delivery decision."
    )
    try:
        state = get_delivery_state(product)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        ui_error("Final Image Set is unavailable", exc)
        return
    completeness = state.get("completeness", {})
    with st.container(horizontal=True):
        st.metric("Planned", completeness.get("planned_count", 0), border=True)
        st.metric(
            "Machine ready",
            f"{completeness.get('machine_ready_count', 0)}/{completeness.get('planned_count', 0)}",
            border=True,
        )
        st.metric("Final selected", completeness.get("selected_count", 0), border=True)
        st.metric(
            "Delivery ready",
            "Yes" if completeness.get("delivery_ready") else "No",
            border=True,
        )
        st.metric("Plan drift", "Yes" if state.get("plan_drift", {}).get("drift") else "No", border=True)
        st.metric("Needs review", "Yes" if completeness.get("needs_review") else "No", border=True)
    missing_types = [
        item.get("image_type", "image")
        for item in state.get("types", []) if not item.get("selected_valid")
    ]
    if missing_types:
        st.warning("Missing planned types: " + ", ".join(missing_types))
    delivery_manifest = load_json(
        PRODUCT_ROOT / product / "design" / "delivery" / "delivery_manifest.json"
    )
    if delivery_manifest:
        show_advanced_json("Advanced Delivery Manifest JSON", delivery_manifest)

    drift = state.get("plan_drift", {})
    if drift.get("drift"):
        st.warning(
            "The current Generation Plan has not been reviewed and acknowledged for this Final Image Set."
        )
    if drift.get("stale_image_types"):
        st.warning("Selections affected by task changes: " + ", ".join(drift["stale_image_types"]))
    if state.get("orphaned_selections"):
        st.warning("Selections no longer present in the current Plan are retained as orphaned history.")
    if allow_selection and st.button(
        "Review and acknowledge current Plan",
        key=f"ack_delivery_plan_{product}",
        icon=":material/fact_check:",
        disabled=not bool(state.get("plan_fingerprint")),
    ):
        try:
            acknowledge_current_plan(product)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            ui_error("Could not acknowledge the Plan", exc)
        else:
            st.success("Current Plan acknowledged. Final selections were not changed.")
            st.rerun()

    rows = state.get("types", [])
    if not rows:
        st.info("Build a Generation Plan before assembling a Final Image Set.")
        return
    for row in rows:
        image_type = row.get("image_type", "image")
        if row.get("selected") and row.get("selected_valid"):
            status_label = "Selected"
        elif row.get("selected"):
            status_label = "Invalid selection / Needs review"
        elif row.get("eligible"):
            status_label = "Eligible candidate available"
        else:
            status_label = "Missing"
        with st.expander(f"{image_type.replace('_', ' ').title()} — {status_label}"):
            selected = row.get("selected_candidate", {})
            if selected:
                with st.container(border=True):
                    st.markdown("**Current Final Selection**")
                    selected_path = PROJECT_ROOT / selected.get("image", "")
                    if selected_path.is_file():
                        st.image(selected_path, width=320)
                    st.write("**Version:**", selected.get("version") or "-")
                    st.write("**Fidelity / Content:**", (
                        f"{selected.get('fidelity', {}).get('fidelity_status', 'unknown')} / "
                        f"{selected.get('content', {}).get('content_status', 'unknown')}"
                    ))
                    if not selected.get("eligible"):
                        st.error("This selection is no longer eligible.")
                        st.write(selected.get("eligibility_reasons", []))
                    if allow_selection and st.button(
                        "Remove from Final Set",
                        key=f"remove_final_{product}_{image_type}",
                        icon=":material/remove_circle:",
                    ):
                        try:
                            remove_final_selection(product, image_type)
                        except (OSError, ValueError, json.JSONDecodeError) as exc:
                            ui_error("Could not remove selection", exc)
                        else:
                            st.rerun()
            if not allow_selection:
                continue
            try:
                eligible = get_eligible_candidates(product, image_type)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                ui_error("Could not load eligible alternatives", exc)
                continue
            if not eligible:
                st.warning("No candidate currently satisfies both Guards and user-rating rules.")
                continue
            st.markdown("**Eligible alternatives**")
            option_by_path = {item["image"]: item for item in eligible}
            chosen = st.selectbox(
                f"Choose {image_type.replace('_', ' ')} candidate",
                list(option_by_path),
                format_func=lambda path: (
                    f"{option_by_path[path].get('version') or Path(path).stem}"
                    f"{' · Keep' if option_by_path[path].get('user_rating') == 'keep' else ''}"
                    f"{' · Recommended' if option_by_path[path].get('shortlist_recommended') else ''}"
                    f"{' · Legacy' if option_by_path[path].get('legacy') else ''}"
                ),
                key=f"final_candidate_{product}_{image_type}",
            )
            candidate = option_by_path[chosen]
            candidate_path = PROJECT_ROOT / chosen
            if candidate_path.is_file():
                st.image(candidate_path, width=280)
            st.caption(
                f"Fidelity {candidate.get('fidelity', {}).get('fidelity_status', 'unknown')} · "
                f"Content {candidate.get('content', {}).get('content_status', 'unknown')} · "
                f"Shortlist score {candidate.get('shortlist_score') if candidate.get('shortlist_score') is not None else '-'}"
            )
            action = "Replace Final Selection" if row.get("selected") else "Select for Final Set"
            if st.button(
                action,
                key=f"select_final_{product}_{image_type}_{Path(chosen).name}",
                type="primary",
                icon=":material/check_circle:",
            ):
                try:
                    select_final_image(product, chosen)
                except (OSError, ValueError, json.JSONDecodeError) as exc:
                    ui_error("Could not save Final Selection", exc)
                else:
                    st.rerun()


def show_export_center(product):
    st.subheader("Export Package")
    st.caption(
        "Export packages Final Image Set masters for a platform. It never changes Final Selection or Delivery."
    )
    try:
        delivery = load_json(
            PRODUCT_ROOT / product / "design" / "delivery" / "delivery_manifest.json"
        )
        export_manifest = load_export_manifest(product, "1688")
        package_manifest = load_package_manifest(product, "1688")
        package_metadata = load_package_metadata(product, "1688")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        ui_error("Export Center is unavailable", exc)
        return
    delivery_ready = (
        delivery.get("status") == "ready"
        and delivery.get("completeness", {}).get("delivery_ready") is True
    )
    export_status = export_manifest.get("status", "not_built")
    package_current = bool(
        package_manifest
        and package_manifest.get("export_id") == export_manifest.get("export_id")
        and package_manifest.get("source_delivery", {}).get("fingerprint")
        == export_manifest.get("source_delivery_fingerprint")
        and package_manifest.get("source_export", {}).get("fingerprint")
        == json_fingerprint(export_manifest)
    )
    if package_current:
        package_status = package_manifest.get("status", "not_built")
    elif export_status == "incomplete":
        package_status = "incomplete"
    elif package_manifest:
        package_status = "stale"
    else:
        package_status = "not_built"
    package_assets = package_manifest.get("assets", []) if package_current else []
    package_warnings = (
        package_manifest.get("warnings", [])
        if package_current else export_manifest.get("warnings", [])
    )
    with st.container(horizontal=True):
        st.metric("Platform", "1688", border=True)
        st.metric("Delivery", "READY" if delivery_ready else "INCOMPLETE", border=True)
        st.metric("Export", export_status.upper(), border=True)
        st.metric("Package", package_status.upper(), border=True)
        st.metric("Assets", len(package_assets), border=True)
        st.metric("Warnings", len(package_warnings), border=True)
    if st.button(
        "Build 1688 Export Package",
        key=f"build_1688_export_package_{product}",
        type="primary",
        icon=":material/package_2:",
    ):
        try:
            export_manifest = build_export(product, "1688")
            package_result = build_package_manifest(product, "1688")
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            ui_error("1688 Export Package failed", exc)
        else:
            if package_result.get("status") == "ready":
                st.success("1688 Export Package is ready.")
            elif package_result.get("status") == "incomplete":
                st.warning("1688 Export Package is incomplete. No Package Manifest was created.")
            else:
                st.error("1688 Export Package validation failed. Upstream assets were not changed.")
            st.rerun()
    if package_manifest and not package_current:
        st.warning("The saved Package belongs to an older Export/Delivery snapshot and is not current.")
    if not package_current:
        show_advanced_json("Advanced 1688 Export Manifest", export_manifest)
        st.info("No current 1688 Package Manifest is available.")
        return
    with st.container(border=True):
        st.markdown("**1688 Package Result**")
        st.write("**Status:**", package_manifest.get("status", "unknown").upper())
        st.write("**Assets:**", len(package_assets))
        st.write("**Warnings:**", package_warnings)
        if developer_mode():
            st.write(
                "**Source Delivery:**",
                package_manifest.get("source_delivery", {}).get("fingerprint", "")[:16] or "-",
            )
        st.write("**Created:**", package_manifest.get("created_at", "-") or "-")
        if package_assets:
            st.dataframe(
                [
                    {
                        "Type": item.get("image_type"),
                        "Purpose": item.get("purpose"),
                        "Status": item.get("status"),
                        "Path": item.get("path"),
                    }
                    for item in package_assets
                ],
                hide_index=True,
                width="stretch",
            )
        show_advanced_json("Advanced 1688 Package Manifest", package_manifest)
        show_advanced_json("Advanced 1688 Export Manifest", export_manifest)

    st.markdown("### Package Metadata")
    metadata_current = package_metadata_is_current(package_metadata, package_manifest)
    metadata_status = (
        package_metadata.get("status", "not_built") if metadata_current
        else "stale" if package_metadata else "not_built"
    )
    metadata_fields = package_metadata.get("fields", {}) if metadata_current else {}
    platform_metadata = (
        package_metadata.get("platform_fields", {}).get("1688", {})
        if metadata_current else {}
    )
    verified_count = sum(
        field.get("status") == "verified" for field in metadata_fields.values()
        if isinstance(field, dict)
    )
    manual_count = sum(
        field.get("status") == "requires_manual_input"
        for field in platform_metadata.values() if isinstance(field, dict)
    )
    metadata_warnings = package_metadata.get("warnings", []) if metadata_current else []
    with st.container(horizontal=True):
        st.metric("Metadata status", metadata_status.upper(), border=True)
        st.metric("Verified fields", verified_count, border=True)
        st.metric("Manual fields", manual_count, border=True)
        st.metric("Metadata warnings", len(metadata_warnings), border=True)
    if st.button(
        "Build Package Metadata",
        key=f"build_1688_package_metadata_{product}",
        icon=":material/data_object:",
    ):
        try:
            metadata_result = build_package_metadata(product, "1688")
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            ui_error("Package Metadata failed", exc)
        else:
            if metadata_result.get("status") == "failed":
                st.error("Package Metadata validation failed. Package and upstream assets were unchanged.")
            elif metadata_result.get("status") == "incomplete":
                st.warning("Package Metadata was built and still requires manual fields.")
            else:
                st.success("Package Metadata is ready.")
            st.rerun()
    if package_metadata and not metadata_current:
        st.warning("The saved Package Metadata belongs to an older Package snapshot.")
    if not metadata_current:
        st.info("No current Package Metadata is available.")
        return

    def display_value(value):
        if isinstance(value, (list, dict)):
            return json.dumps(value, ensure_ascii=False)
        return value or ""

    metadata_rows = []
    for label, field in (
        ("Product Name", metadata_fields.get("product_name", {})),
        ("Category", metadata_fields.get("category", {})),
        ("Material", metadata_fields.get("materials", {})),
        ("Brand", metadata_fields.get("brand", {})),
        ("Title", platform_metadata.get("title", {})),
    ):
        metadata_rows.append({
            "Field": label,
            "Value": display_value(field.get("value")),
            "Status": field.get("status", "empty"),
            "Source": field.get("source") or field.get("reason") or "-",
        })
    st.dataframe(metadata_rows, hide_index=True, width="stretch")
    if developer_mode():
        st.write("**Source Package:**", package_metadata.get("source_package_fingerprint", "")[:16] or "-")
    if package_metadata.get("validation_errors"):
        st.warning(package_metadata["validation_errors"])
    show_advanced_json("Advanced Package Metadata JSON", package_metadata)


def _show_feedback_trend(label, items):
    st.write(f"**{label}:**")
    if not items:
        st.caption("No stable trend yet.")
        return
    for item in items:
        st.markdown(f"- {item.get('value', '-')} — {item.get('count', 0)} feedback")


def _listing_legacy_outputs(product):
    base = PRODUCT_ROOT / product
    candidates = {
        "Amazon title": base / "output" / "platform" / "amazon" / "title.md",
        "Amazon bullets": base / "output" / "platform" / "amazon" / "bullets.md",
        "Listing optimization": base / "output" / "listing_optimization.json",
        "Intelligence strategy": base / "intelligence" / "strategy.json",
        "Ads creative": base / "output" / "ads" / "ads_creative.json",
    }
    return [(label, path) for label, path in candidates.items() if path.is_file()]


def render_listing_studio(product):
    st.title("Listing Studio")
    st.caption(
        "Verified facts → deterministic draft → deterministic validation → human approval"
    )
    envelope = load_fact_envelope(product)
    draft = load_listing_draft(product, "1688")
    validation = load_json(PRODUCT_ROOT / product / "listing" / "1688" / "listing_validation.json")
    approval = get_approval_state(product, "1688")
    rewrite = get_rewrite_state(product, "1688")

    with st.container(horizontal=True):
        st.metric("Product", product, border=True)
        st.metric("Facts", len(envelope.get("verified_facts", [])), border=True)
        st.metric("Draft", draft.get("status", "not built").upper(), border=True)
        st.metric("Validation", validation.get("status", "not run").upper(), border=True)
        approval_label = "STALE" if approval.get("stale") else approval.get("status", "pending").upper()
        st.metric("Approval", approval_label, border=True)

    st.subheader("Verified facts")
    if envelope:
        st.dataframe(
            [
                {
                    "Fact": item.get("value"),
                    "Field": item.get("field"),
                    "Source": item.get("source"),
                    "Confidence": item.get("confidence"),
                    "Claim type": item.get("claim_type"),
                }
                for item in envelope.get("verified_facts", [])
            ],
            hide_index=True,
            width="stretch",
        )
        st.write("**Unknown fields:**", envelope.get("unknown_fields", []))
        show_advanced_json("Advanced Fact Envelope JSON", envelope)
    else:
        st.info("Build a Fact Envelope from the current Package Metadata first.")

    manual_draft = draft.get("origin") == "human_edit"
    overwrite_manual = False
    if manual_draft:
        st.warning("This Draft contains saved human edits. Rebuilding will replace them.")
        overwrite_manual = st.checkbox(
            "I understand this will replace my manually edited draft.",
            key=f"listing_overwrite_manual_{product}",
        )
    st.subheader("Next listing action")
    if not envelope:
        if st.button(
            "Build Fact Envelope",
            key=f"listing_facts_{product}",
            type="primary",
            width="stretch",
            icon=":material/fact_check:",
        ):
            try:
                build_fact_envelope(product)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                ui_error("Fact Envelope failed", exc)
            else:
                st.rerun()
    elif not draft:
        if st.button(
            "Build 1688 Draft",
            key=f"listing_draft_{product}",
            type="primary",
            width="stretch",
            disabled=not bool(envelope) or (manual_draft and not overwrite_manual),
            icon=":material/edit_document:",
        ):
            try:
                build_listing_draft(
                    product,
                    "1688",
                    overwrite_manual=overwrite_manual,
                )
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                ui_error("Listing Draft failed", exc)
            else:
                st.rerun()
    elif not validation or validation.get("status") not in {"pass", "failed"}:
        if st.button(
            "Validate Draft",
            key=f"listing_validate_{product}",
            type="primary",
            width="stretch",
            disabled=not bool(draft),
            icon=":material/policy:",
        ):
            try:
                validate_listing_draft(product, "1688")
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                ui_error("Listing validation failed", exc)
            else:
                st.rerun()
    else:
        st.success("Deterministic Listing validation is current.")
    if developer_mode():
        with st.expander("Developer rebuild controls"):
            st.caption("Rebuild actions may replace current deterministic artifacts.")
            with st.container(horizontal=True):
                if st.button("Rebuild Fact Envelope", key=f"listing_facts_rebuild_{product}"):
                    build_fact_envelope(product)
                    st.rerun()
                if st.button(
                    "Rebuild 1688 Draft", key=f"listing_draft_rebuild_{product}",
                    disabled=manual_draft and not overwrite_manual,
                ):
                    build_listing_draft(product, "1688", overwrite_manual=overwrite_manual)
                    st.rerun()
                if st.button("Revalidate Draft", key=f"listing_validate_rebuild_{product}"):
                    validate_listing_draft(product, "1688")
                    st.rerun()

    st.subheader("1688 Draft")
    if draft:
        quality = draft.get("draft_quality", {})
        metrics = quality.get("metrics", {})
        st.write("**Draft origin:**", draft.get("origin", "deterministic"))
        if draft.get("manual_edited_at"):
            st.write("**Manual edited:**", draft["manual_edited_at"])
        st.markdown("#### Draft quality")
        with st.container(horizontal=True):
            st.metric("Quality", quality.get("status", "unknown").upper(), border=True)
            st.metric("Title facts", metrics.get("title_fact_count", 0), border=True)
            st.metric("Selling points", metrics.get("selling_point_count", 0), border=True)
            st.metric("Low-information skipped", metrics.get("low_information_fact_skipped", 0), border=True)
            st.metric("Duplicates removed", metrics.get("duplicates_removed", 0), border=True)
            st.metric(
                "Compatibility omitted",
                metrics.get("compatibility_items_omitted_from_title", 0)
                + metrics.get("compatibility_items_omitted_from_selling_points", 0),
                border=True,
            )
        if quality.get("warnings"):
            st.warning(quality["warnings"])

        editable_facts = {
            item.get("fact_id"): item
            for item in envelope.get("verified_facts", [])
            if item.get("fact_id") and item.get("claim_type") != "asset"
        }
        point_edits = []
        with st.form(f"listing_edit_{product}", border=True):
            edited_title = st.text_input(
                "Title",
                value=draft.get("title", {}).get("generated_text", ""),
            )
            st.markdown("**Structured Selling Points**")
            for index, item in enumerate(draft.get("selling_points", []), start=1):
                point_id = item.get("point_id", f"legacy_point_{index}")
                with st.container(border=True):
                    text_value = st.text_input(
                        f"Selling point {index}",
                        value=item.get("generated_text", ""),
                        key=f"listing_point_text_{product}_{point_id}",
                    )
                    source_ids = st.multiselect(
                        f"Supporting Facts for point {index}",
                        list(editable_facts),
                        default=[
                            fact_id for fact_id in item.get("source_fact_ids", [])
                            if fact_id in editable_facts
                        ],
                        format_func=lambda fact_id: (
                            f"{editable_facts[fact_id].get('field')}: "
                            f"{editable_facts[fact_id].get('value')}"
                        ),
                        key=f"listing_point_facts_{product}_{point_id}",
                    )
                    order = st.number_input(
                        f"Order for point {index}",
                        min_value=1,
                        max_value=max(1, len(draft.get("selling_points", [])) + 1),
                        value=index,
                        step=1,
                        key=f"listing_point_order_{product}_{point_id}",
                    )
                    remove = st.checkbox(
                        f"Remove selling point {index}",
                        key=f"listing_point_remove_{product}_{point_id}",
                    )
                point_edits.append((order, remove, {
                    **item,
                    "point_id": point_id,
                    "generated_text": text_value,
                    "source_fact_ids": source_ids,
                }))
            st.markdown("**Optional new Selling Point**")
            new_point_text = st.text_input(
                "New Selling Point text",
                key=f"listing_new_point_text_{product}",
            )
            new_point_facts = st.multiselect(
                "Supporting Facts for new Selling Point",
                list(editable_facts),
                format_func=lambda fact_id: (
                    f"{editable_facts[fact_id].get('field')}: "
                    f"{editable_facts[fact_id].get('value')}"
                ),
                key=f"listing_new_point_facts_{product}",
            )
            save_edits = st.form_submit_button(
                "Save human edits",
                icon=":material/save:",
            )
        if save_edits:
            try:
                structured_points = [
                    item for _, remove, item in sorted(
                        point_edits, key=lambda record: (record[0], record[2].get("point_id", ""))
                    ) if not remove
                ]
                if new_point_text.strip():
                    structured_points.append({
                        "generated_text": new_point_text,
                        "source_fact_ids": new_point_facts,
                        "transformation_type": "human_edit",
                        "validation_status": "pending",
                        "prohibited_extensions": [],
                    })
                save_listing_edits(
                    product,
                    edited_title,
                    structured_points,
                    "1688",
                )
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                ui_error("Could not save Listing edits", exc)
            else:
                st.rerun()
        st.write("**Material:**", draft.get("material", {}).get("value") or "-")
        st.write("**Category:**", draft.get("category", {}).get("value") or "-")
        st.write("**Image assets:**", [item.get("path") for item in draft.get("image_assets", [])])
        for index, item in enumerate(draft.get("selling_points", []), start=1):
            with st.expander(f"Selling point {index}: {item.get('generated_text', '')}"):
                st.write("**Point ID:**", item.get("point_id", "-"))
                st.write("**Source facts:**", item.get("source_fact_ids", []))
                st.write(
                    "**Supporting values:**",
                    [
                        editable_facts[fact_id].get("value")
                        for fact_id in item.get("source_fact_ids", [])
                        if fact_id in editable_facts
                    ],
                )
                st.write("**Transformation:**", item.get("transformation_type", "-"))
                st.write("**Validation:**", item.get("validation_status", "pending"))
        show_advanced_json("Advanced Listing Draft JSON", draft)
    else:
        st.info("No current 1688 Listing Draft.")

    st.subheader("AI Rewrite")
    st.caption(
        "OPTIONAL REWRITE — Dashboard defaults to Mock. The deterministic Draft remains canonical until you explicitly apply a PASS candidate."
    )
    rewrite_status = rewrite.get("status_record", {})
    with st.container(horizontal=True):
        st.metric("Provider", rewrite_status.get("provider") or rewrite.get("provider", "mock"), border=True)
        st.metric("Model", rewrite_status.get("model") or rewrite.get("model", "mock-rewrite-v1"), border=True)
        st.metric("Rewrite status", rewrite_status.get("status", "not generated").upper(), border=True)
        st.metric("Application requests", rewrite_status.get("application_requests", 0), border=True)
        st.metric("Current", "STALE" if rewrite.get("stale") else "CURRENT" if rewrite.get("rewrite_fingerprint") else "N/A", border=True)

    mock_scenario = st.selectbox(
        "Mock scenario",
        [
            "success", "unsupported_claim", "material_escalation",
            "compatibility_expansion", "number_injection", "malformed_json",
            "missing_point", "extra_point", "duplicate_point", "unknown_point",
            "empty_text", "provider_exception", "timeout",
        ],
        key=f"listing_rewrite_scenario_{product}",
        help="Test-only deterministic scenarios. No external model is called.",
    )
    render_request_preview(
        "mock",
        "mock-rewrite-v1",
        "Generate optional Listing Rewrite candidate",
        1,
        0,
        retry_policy="No retry",
        auto_apply=False,
        auto_approve=False,
    )
    if st.button(
        "Generate AI Rewrite",
        key=f"listing_generate_rewrite_{product}",
        disabled=not bool(draft),
        icon=":material/auto_fix_high:",
    ):
        try:
            result = generate_listing_rewrite(
                product, "1688", provider_name="mock", scenario=mock_scenario
            )
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            ui_error("Listing Rewrite failed", exc)
        else:
            if result.get("status") == "failed":
                st.error(f"Listing Rewrite failed: {result.get('error', 'unknown error')}")
            st.rerun()

    if rewrite_status.get("status") == "failed":
        st.error(f"Latest Rewrite request failed: {rewrite_status.get('error', 'unknown error')}")
    if rewrite.get("rewrite_fingerprint"):
        if rewrite.get("stale"):
            st.warning("This Rewrite is stale because its Draft, Facts, Package Metadata, or Copy Policy changed.")
        rewrite_validation = rewrite.get("validation", {})
        validation_status = rewrite_validation.get("status", "unknown")
        if validation_status == "pass":
            st.success("Rewrite Validation PASS")
        elif validation_status == "warning":
            st.warning("Rewrite Validation WARNING")
        else:
            st.error("Rewrite Validation FAILED")
        if developer_mode():
            st.write("**Source Draft fingerprint:**", rewrite.get("source", {}).get("draft_fingerprint", ""))

        comparison_rows = [{
            "Field": "Title",
            "Deterministic/current": draft.get("title", {}).get("generated_text", ""),
            "Rewrite": rewrite.get("title", {}).get("rewritten_text", ""),
        }]
        current_points = {
            item.get("point_id"): item.get("generated_text", "")
            for item in draft.get("selling_points", [])
        }
        comparison_rows.extend({
            "Field": item.get("point_id", "Selling Point"),
            "Deterministic/current": current_points.get(item.get("point_id"), ""),
            "Rewrite": item.get("generated_text", ""),
        } for item in rewrite.get("selling_points", []))
        st.dataframe(comparison_rows, hide_index=True, width="stretch")
        if rewrite_validation.get("errors"):
            st.write("**Rewrite errors:**", rewrite_validation["errors"])
        if rewrite_validation.get("warnings"):
            st.write("**Rewrite warnings:**", rewrite_validation["warnings"])
        if st.button(
            "Use AI Rewrite",
            key=f"listing_apply_rewrite_{product}",
            disabled=rewrite.get("stale", True) or validation_status != "pass",
            icon=":material/publish:",
        ):
            try:
                apply_listing_rewrite(product, "1688")
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                ui_error("Could not apply Listing Rewrite", exc)
            else:
                st.success("AI Rewrite applied. Revalidate the canonical Draft before approval.")
                st.rerun()
        show_advanced_json("Advanced AI Rewrite JSON", rewrite)
    else:
        st.info("No successful AI Rewrite candidate. Generate is always explicit and never runs on refresh.")

    st.subheader("Validation and human approval")
    if validation:
        if validation.get("status") == "pass":
            st.success("Validation PASS")
        elif validation.get("status") == "warning":
            st.warning("Validation WARNING — approval remains disabled.")
        else:
            st.error("Validation FAILED")
        if validation.get("errors"):
            st.write("**Errors:**", validation["errors"])
        if validation.get("warnings"):
            st.write("**Warnings:**", validation["warnings"])
        st.dataframe(validation.get("field_results", []), hide_index=True, width="stretch")
    else:
        st.info("Validate the current Draft before approval.")
    if approval.get("stale"):
        st.warning("The saved human decision is stale and does not apply to the current Draft.")
    elif approval.get("draft_stale"):
        st.warning("The Draft source data changed. Rebuild and validate before approval.")
    else:
        st.write("**Human decision:**", approval.get("status", "pending").upper())
    approval_note = st.text_input("Approval or rejection note", key=f"listing_note_{product}")
    with st.container(horizontal=True):
        if st.button(
            "Approve Listing",
            key=f"listing_approve_{product}",
            type="primary",
            disabled=validation.get("status") != "pass" or approval.get("draft_stale", False),
            icon=":material/verified:",
        ):
            try:
                approve_listing(product, "1688", approval_note)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                ui_error("Approval failed", exc)
            else:
                st.rerun()
        if st.button(
            "Reject Listing",
            key=f"listing_reject_{product}",
            disabled=not bool(draft),
            icon=":material/cancel:",
        ):
            try:
                reject_listing(product, "1688", approval_note)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                ui_error("Rejection failed", exc)
            else:
                st.rerun()
    show_advanced_json("Advanced Listing Validation JSON", validation)
    show_advanced_json("Advanced Listing Approval JSON", approval)

    if developer_mode():
        st.subheader("Legacy Listing")
        st.warning("LEGACY / UNVERIFIED — never used as facts, current Draft, or approval input.")
        legacy = _listing_legacy_outputs(product)
        if not legacy:
            st.caption("No Legacy Listing outputs found for this product.")
        for label, path in legacy:
            with st.expander(f"LEGACY / UNVERIFIED · {label}"):
                if path.suffix == ".json":
                    st.json(load_json(path))
                else:
                    st.text(load_text(path, ""))


def show_design_feedback():
    memory = load_feedback_memory()
    preferences = load_preferences()
    entries = memory.get("feedback", [])
    st.subheader("Design Feedback")
    with st.container(horizontal=True):
        st.metric("Total feedback", preferences.get("sample_size", len(entries)), border=True)
        st.metric("Keep", preferences.get("keep_count", 0), border=True)
        st.metric("Reject", preferences.get("reject_count", 0), border=True)
        st.metric("Trend status", preferences.get("trend_status", "early_signal"), border=True)
        st.metric("Minimum samples", preferences.get("minimum_samples", 3), border=True)
    if preferences.get("trend_status", "early_signal") == "early_signal":
        st.warning("Early signal — not enough feedback to infer stable preferences.")
    preferred = preferences.get("preferred", {})
    avoid = preferences.get("avoid", {})
    with st.container(border=True):
        _show_feedback_trend("Preferred design modes", preferred.get("design_modes", []))
        _show_feedback_trend("Preferred templates", preferred.get("templates", []))
        _show_feedback_trend("Preferred image types", preferred.get("image_types", []))
        _show_feedback_trend("Liked tags", preferred.get("user_tags", []))
        _show_feedback_trend("Avoid tags", avoid.get("user_tags", []))
    st.write("**Recent feedback**")
    if not entries:
        st.info("No Design Feedback has been recorded yet.")
        return
    for entry in sorted(entries, key=lambda item: item.get("updated_at", ""), reverse=True)[:10]:
        with st.container(border=True):
            image_path = PROJECT_ROOT / entry.get("image_path", "")
            if image_path.is_file():
                st.image(image_path, width=240)
            st.write(
                f"**{entry.get('image_type', 'image').title()} {entry.get('version', '')}** "
                f"— {entry.get('user_rating', '-').upper()}"
            )
            preferences_entry = entry.get("user_preferences", {})
            st.write("**Liked:**", preferences_entry.get("liked", []))
            st.write("**Disliked:**", preferences_entry.get("disliked", []))
            st.write("**Note:**", preferences_entry.get("note") or "-")
            quality = entry.get("quality_failures", {})
            st.write(
                "**Machine Quality Failures:**",
                {
                    "fidelity": quality.get("fidelity", {}).get("status", "unknown"),
                    "content": quality.get("content", {}).get("status", "unknown"),
                    "user_reported": quality.get("user_reported", []),
                },
            )
            show_advanced_json("Advanced Feedback JSON", entry)


def _render_design_studio_legacy(design_product):
    st.title("🎨 Design Studio")
    st.caption("Image → Gemini structural analysis → Design Profile → Design Memory")

    with st.container(border=True):
        st.subheader("Upload templates")
        with st.form("design_template_form"):
            template_files = st.file_uploader(
                "Design template images",
                type=["jpg", "jpeg", "png", "webp"],
                accept_multiple_files=True,
                key="design_template_files",
            )
            template_name = st.text_input(
                "Template name (optional)",
                key="design_template_name",
            )
            analyze_clicked = st.form_submit_button(
                "Analyze & Learn Template",
                type="primary",
                width="stretch",
            )

        if analyze_clicked:
            if not template_files:
                st.error("Upload at least one template image.")
            else:
                successes = 0
                failures = []
                progress = st.progress(0)
                for index, template_file in enumerate(template_files, start=1):
                    if template_name:
                        current_name = (
                            template_name
                            if len(template_files) == 1
                            else f"{template_name} {index}"
                        )
                    else:
                        current_name = Path(template_file.name).stem
                    try:
                        learn_template(
                            template_file.getvalue(),
                            template_file.name,
                            current_name,
                        )
                        successes += 1
                    except Exception as exc:
                        failures.append(f"{template_file.name}: {exc}")
                    progress.progress(index / len(template_files))

                if successes:
                    st.success(f"Learned {successes} template(s).")
                for failure in failures:
                    st.error(sanitize_text(failure))

    records = load_template_records()
    valid_records = [record for record in records if record.get("profile")]

    st.subheader("Design generation foundation")
    st.caption("Product + Design Profile + Selected References → Brief → Generation Plan")
    if not design_product:
        st.info("Create a product before building a Design Brief.")
    elif not valid_records:
        st.warning("Upload and analyze a Design Template before building a Design Brief.")
    else:
        st.write("**Current product:**", design_product)
        existing_brief = load_json(
            PRODUCT_ROOT / design_product / "design" / "design_brief.json"
        )
        template_ids = [record["template_id"] for record in valid_records]
        current_template = existing_brief.get("template", {}).get("template_id")
        if current_template not in template_ids:
            current_template = template_ids[0]
        if st.session_state.get("design_generation_template") not in template_ids:
            st.session_state["design_generation_template"] = current_template
        record_by_id = {record["template_id"]: record for record in valid_records}
        template_id = st.selectbox(
            "Design Template",
            template_ids,
            format_func=lambda value: (
                record_by_id[value].get("profile", {})
                .get("template_identity", {})
                .get("name", value)
            ),
            key="design_generation_template",
        )
        selected_record = record_by_id[template_id]
        preview_path = selected_record.get("source_path")
        if preview_path and Path(preview_path).is_file():
            st.image(preview_path, width=320)

        design_modes = ["template_strict", "template_inspired", "reference_driven"]
        current_mode = existing_brief.get("design_mode")
        if current_mode not in design_modes:
            current_mode = "template_inspired"
        if st.session_state.get("design_generation_mode") not in design_modes:
            st.session_state["design_generation_mode"] = current_mode
        design_mode = st.selectbox(
            "Design Mode",
            design_modes,
            key="design_generation_mode",
        )

        selected_references = load_json(
            PRODUCT_ROOT / design_product / "references" / "selected_references.json"
        )
        st.markdown("**System-recommended references**")
        recommended = selected_references.get("top_overall", [])[:5]
        if recommended:
            for reference in recommended:
                st.markdown(
                    f"- `{reference.get('reference_id', '-')}` — "
                    f"{reference.get('title') or 'Untitled'} "
                    f"({reference.get('intelligence_score', '-')})"
                )
        else:
            st.warning("Build Reference Intelligence for this product before creating a plan.")

        if st.button(
            "Build Design Brief",
            type="primary",
            width="stretch",
            disabled=not bool(recommended),
            key=f"build_design_brief_{design_product}",
        ):
            try:
                build_design_foundation(design_product, template_id, design_mode)
            except Exception as exc:
                ui_error("Design foundation failed", exc)
            else:
                st.success("Design Brief and Generation Plan are ready.")
                st.rerun()

        current_brief = load_json(
            PRODUCT_ROOT / design_product / "design" / "design_brief.json"
        )
        current_plan = load_json(
            PRODUCT_ROOT / design_product / "design" / "generation_plan.json"
        )
        if current_brief:
            show_advanced_json("Advanced Design Brief JSON", current_brief)
        if current_plan:
            st.subheader("Preview Generation Plan")
            show_generation_plan(current_plan)
            st.subheader("Generate images")
            tasks = current_plan.get("tasks", [])
            task_ids = [task.get("task_id") for task in tasks if task.get("task_id")]
            task_by_id = {task["task_id"]: task for task in tasks if task.get("task_id")}
            defaults = [
                task["task_id"] for task in tasks
                if task.get("image_type") in {"hero", "feature"}
            ][:2]
            if any(
                task_id not in task_ids
                for task_id in st.session_state.get("design_image_tasks", [])
            ):
                st.session_state["design_image_tasks"] = defaults
            selected_tasks = st.multiselect(
                "Image tasks — maximum 2 per run",
                task_ids,
                default=defaults,
                format_func=lambda value: (
                    f"{task_by_id[value].get('image_type', 'image').title()} — {value}"
                ),
                key="design_image_tasks",
            )
            provider_options = ["mock", "gemini"]
            configured_provider = os.getenv("DESIGN_IMAGE_PROVIDER", "mock").lower()
            provider_index = (
                provider_options.index(configured_provider)
                if configured_provider in provider_options
                else 0
            )
            design_provider = st.selectbox(
                "Design Image Provider",
                provider_options,
                index=provider_index,
                key="design_image_provider",
            )
            image_size = st.selectbox(
                "Resolution",
                ["1K", "2K"],
                key="design_image_size",
            )
            candidate_count = st.segmented_control(
                "Candidates per task",
                [1, 2, 3],
                default=2,
                key="design_candidate_count",
            )
            total_requested_images = len(selected_tasks) * int(candidate_count or 2)
            st.info(f"You are about to generate {total_requested_images} images.")
            render_request_preview(
                design_provider,
                os.getenv("DESIGN_IMAGE_MODEL", "gemini-3.1-flash-image")
                if design_provider == "gemini" else "mock-design-image-v1",
                "Generate Design Image candidates",
                total_requested_images,
                total_requested_images,
                image_requests=total_requested_images,
                retry_policy="At most 1 retry for 429/503 per image",
            )
            high_cost_required = design_provider == "gemini" and total_requested_images > 4
            confirm_high_cost = False
            if high_cost_required:
                st.warning("Gemini requests above 4 images require explicit confirmation.")
                confirm_high_cost = st.checkbox(
                    f"I confirm this {total_requested_images}-image Gemini request",
                    key=f"confirm_design_cost_{design_product}",
                )
            if len(selected_tasks) > 2:
                st.warning("Select at most two image tasks per run.")
            for task_id in selected_tasks:
                task = task_by_id[task_id]
                with st.expander(f"Inputs for {task.get('image_type', 'image').title()}"):
                    source = Path(task.get("source_product_image", ""))
                    st.markdown("**PRODUCT IMAGE — identity source**")
                    if source.is_file():
                        st.image(source, width=240)
                    st.markdown("**TEMPLATE — design language only**")
                    template_record = record_by_id.get(
                        current_brief.get("template", {}).get("template_id")
                    )
                    template_source = template_record.get("source_path") if template_record else None
                    if template_source and Path(template_source).is_file():
                        st.image(template_source, width=240)
                    else:
                        st.caption("Template source unavailable; mode fallback rules apply.")
                    st.markdown("**REFERENCES — composition and presentation only**")
                    details = current_brief.get("references", {}).get("visual_summaries", {})
                    for reference_id in task.get("reference_ids_used", [])[:3]:
                        reference = details.get(reference_id, {})
                        local_image = Path(reference.get("local_image", ""))
                        st.write(reference_id)
                        if local_image.is_file():
                            st.image(local_image, width=180)
                    st.markdown("↓ **Generated result**")
            if st.button(
                "Generate Selected",
                type="primary",
                width="stretch",
                disabled=(
                    not selected_tasks or len(selected_tasks) > 2
                    or (high_cost_required and not confirm_high_cost)
                ),
                key=f"generate_design_images_{design_product}",
            ):
                with st.spinner("Generating selected Design Studio images…"):
                    results = execute_selected_tasks(
                        design_product,
                        selected_tasks,
                        provider_name=design_provider,
                        image_size=image_size,
                        candidate_count=int(candidate_count or 2),
                        confirm_high_cost=confirm_high_cost,
                    )
                successes = sum(item.get("generation_status", item.get("status")) == "success" for item in results)
                failures = len(results) - successes
                if successes:
                    st.success(f"Generated {successes} image(s).")
                if failures:
                    st.warning(f"{failures} image task(s) failed; successful outputs were preserved.")
                st.rerun()
            show_generated_design_images(design_product)
            show_design_feedback()

    st.subheader("Design Template Library")
    if not records:
        st.info("Upload a template to create the first Design Memory entry.")
    for record in reversed(records):
        show_design_template(record)


DESIGN_STEPS = ["1 Template", "2 Plan", "3 Generate", "4 Review", "5 Finalize"]


def _design_template_step(records):
    st.subheader("Choose a design language")
    valid_records = [record for record in records if record.get("profile")]
    if valid_records:
        record_by_id = {record["template_id"]: record for record in valid_records}
        display_labels = template_display_labels(valid_records)
        template_ids = list(record_by_id)
        selected = st.session_state.get("design_selected_template")
        if selected not in template_ids:
            selected = template_ids[0]
        selected = st.selectbox(
            "Design Template", template_ids, index=template_ids.index(selected),
            format_func=lambda value: display_labels[value],
            key="design_template_step_select",
        )
        st.session_state["design_selected_template"] = selected
        record = record_by_id[selected]
        preview = resolve_template_preview(record)
        with st.container(border=True):
            if preview:
                st.image(preview, width=360)
                st.caption("Template preview")
            else:
                st.info("Preview unavailable")
        profile = record.get("profile", {})
        identity = profile.get("template_identity", {})
        st.write("**Template name:**", safe_template_label(record))
        st.write("**Analysis status:**", template_analysis_status(record))
        st.caption(
            f"Style: {', '.join(identity.get('style_tags', [])) or 'Not provided'} · "
            f"Layout: {profile.get('layout', {}).get('summary') or 'Not provided'}"
        )
        st.button(
            "Continue to Plan", type="primary", on_click=_set_design_step,
            args=("2 Plan",), key="design_template_continue",
        )
        show_advanced_json("Advanced selected Design Profile", profile)
    else:
        st.warning("Analyze a Design Template before planning images.")

    with st.expander("Upload and learn new templates"):
        with st.form("design_template_form_progressive"):
            files = st.file_uploader(
                "Template images", type=["jpg", "jpeg", "png", "webp"],
                accept_multiple_files=True, key="design_template_files_progressive",
            )
            name = st.text_input("Template name (optional)", key="design_template_name_progressive")
            analyze = st.form_submit_button("Analyze & Learn Template", type="primary")
        if analyze:
            if not files:
                st.error("Upload at least one template image.")
            else:
                failures = []
                for index, file in enumerate(files, 1):
                    template_name = name if len(files) == 1 else f"{name} {index}" if name else Path(file.name).stem
                    try:
                        learn_template(file.getvalue(), file.name, template_name)
                    except Exception as exc:
                        failures.append(f"{file.name}: {exc}")
                if failures:
                    for failure in failures:
                        st.error(sanitize_text(failure))
                if len(failures) < len(files):
                    st.success(f"Learned {len(files) - len(failures)} template(s).")
                    st.rerun()
    with st.expander("Template Library"):
        if not records:
            st.info("No learned templates yet.")
        for record in reversed(records):
            show_design_template(record)


def _design_plan_step(product, records):
    st.subheader("Build the evidence-based image plan")
    valid = {record["template_id"]: record for record in records if record.get("profile")}
    brief_path = PRODUCT_ROOT / product / "design" / "design_brief.json"
    plan_path = PRODUCT_ROOT / product / "design" / "generation_plan.json"
    brief = load_json(brief_path)
    plan = load_json(plan_path)
    template_id = st.session_state.get("design_selected_template") or brief.get("template", {}).get("template_id")
    if template_id not in valid and valid:
        template_id = next(iter(valid))
    modes = ["template_strict", "template_inspired", "reference_driven"]
    current_mode = brief.get("design_mode", "template_inspired")
    if current_mode not in modes:
        current_mode = "template_inspired"
    mode = st.selectbox("Design Mode", modes, index=modes.index(current_mode), key="design_plan_mode")
    references = load_json(PRODUCT_ROOT / product / "references" / "selected_references.json")
    recommended = references.get("top_overall", [])[:5]
    st.write("**Template:**", template_id or "Not selected")
    st.write("**Recommended references:**", [item.get("reference_id") for item in recommended] or "Not available")
    if st.button(
        "Rebuild Plan" if plan else "Build Plan", type="primary", width="stretch",
        disabled=not bool(template_id and recommended), key=f"build_design_brief_progressive_{product}",
    ):
        try:
            build_design_foundation(product, template_id, mode)
        except Exception as exc:
            ui_error("Design foundation failed", exc)
        else:
            st.success("Design Brief and Generation Plan are ready.")
            st.rerun()
    if not recommended:
        st.info("Build Reference Intelligence before creating a Plan.")
    if plan:
        st.success(f"Plan ready · {len(plan.get('tasks', []))} applicable image task(s)")
        show_generation_plan(plan, summary_only=True)
        st.button(
            "Generate Candidates", type="primary", on_click=_set_design_step,
            args=("3 Generate",), key=f"design_plan_generate_{product}",
        )
    if brief:
        show_advanced_json("Advanced Design Brief JSON", brief)


def _design_generate_step(product, records):
    st.subheader("Generate selected candidates")
    design_dir = PRODUCT_ROOT / product / "design"
    plan = load_json(design_dir / "generation_plan.json")
    brief = load_json(design_dir / "design_brief.json")
    tasks = plan.get("tasks", [])
    if not tasks:
        st.info("Build a Generation Plan first.")
        return
    task_by_id = {task["task_id"]: task for task in tasks if task.get("task_id")}
    defaults = [task["task_id"] for task in tasks if task.get("image_type") in {"hero", "feature"}][:2]
    selected = st.multiselect(
        "Image tasks — maximum 2 per run", list(task_by_id), default=defaults,
        format_func=lambda value: f"{task_by_id[value].get('image_type', 'image').title()} — {value}",
        key="design_image_tasks_progressive",
    )
    provider = st.selectbox("Provider", ["mock", "gemini"], key="design_image_provider_progressive")
    size = st.selectbox("Resolution", ["1K", "2K"], key="design_image_size_progressive")
    count = st.segmented_control("Candidates per task", [1, 2, 3], default=2, key="design_candidate_count_progressive") or 2
    total = len(selected) * int(count)
    st.info(f"You are about to generate {total} image(s).")
    render_request_preview(
        provider, os.getenv("DESIGN_IMAGE_MODEL", "gemini-3.1-flash-image") if provider == "gemini" else "mock-design-image-v1",
        "Generate Design Image candidates", total, total, image_requests=total,
        retry_policy="At most 1 retry for 429/503 per image",
    )
    confirm = False
    if provider == "gemini" and total > 4:
        st.warning("Gemini requests above 4 images require explicit confirmation.")
        confirm = st.checkbox(f"I confirm this {total}-image Gemini request", key=f"confirm_design_cost_progressive_{product}")
    if len(selected) > 2:
        st.warning("Select at most two image tasks per run.")
    if st.button(
        "Generate Selected", type="primary", width="stretch",
        disabled=not selected or len(selected) > 2 or (provider == "gemini" and total > 4 and not confirm),
        key=f"generate_design_images_progressive_{product}",
    ):
        with st.spinner("Generating selected candidates…"):
            results = execute_selected_tasks(
                product, selected, provider_name=provider, image_size=size,
                candidate_count=int(count), confirm_high_cost=confirm,
            )
        successes = sum(item.get("generation_status", item.get("status")) == "success" for item in results)
        if successes:
            st.success(f"Generated {successes} image(s).")
        if successes < len(results):
            st.warning(f"{len(results) - successes} candidate(s) failed; successful outputs were preserved.")
        st.rerun()
    st.caption("Candidate review, Guard details, Keep / Reject, and retry controls are in step 4 Review.")
    show_advanced_json("Advanced Generation Plan JSON", plan)
    show_advanced_json("Advanced Design Brief JSON", brief)


def show_optional_video(product):
    st.divider()
    st.subheader("OPTIONAL VIDEO")
    st.caption(
        "Explicit, independent video execution. It is not part of Full Production, "
        "Delivery, Export, or Listing."
    )
    base = PRODUCT_ROOT / product
    strategy = load_text(base / "output" / "video" / "video_strategy.md", "")
    tasks = list_eligible_tasks(product)
    status = "insufficient_evidence" if "VIDEO PLAN STATUS: insufficient_evidence" in strategy else (
        "ready_for_manual_review" if tasks else "not_built"
    )
    st.write("**Video Plan status:**", status)
    if not tasks:
        st.info("No eligible evidence-backed video task is available. Run Full planning or add product evidence first.")
    else:
        task_by_id = {item["task_id"]: item for item in tasks}
        task_id = st.selectbox(
            "Video task", list(task_by_id),
            format_func=lambda value: f"{task_by_id[value].get('type', 'video')} — {value}",
            key=f"optional_video_task_{product}",
        )
        provider_label = st.selectbox(
            "Video provider", ["Mock", "Replicate — real gate pending"],
            key=f"optional_video_provider_{product}",
        )
        provider = "replicate" if provider_label.startswith("Replicate") else "mock"
        availability = provider_availability(provider, check_runtime=False)
        model = availability.get("model") or (
            "Configure VIDEO_GENERATION_MODEL" if provider == "replicate" else "mock-video-v1"
        )
        render_request_preview(
            provider, model, f"Generate optional video task: {task_id}", 1,
            0 if provider == "mock" else 1, image_requests=0,
            retry_policy="0 retries", auto_apply=False, auto_approve=False,
        )
        st.caption("Expected outputs: 1 video + 1 metadata sidecar")
        st.caption("Maximum download requests: 0 for Mock; 1 for Replicate")
        if provider == "replicate":
            st.warning(
                "External paid provider may incur charges. Real execution is unavailable: "
                "the installed SDK does not expose a proven bounded generation timeout."
            )
        confirm = st.checkbox(
            "I confirm this explicit 1-video request",
            key=f"optional_video_confirm_{product}_{task_id}_{provider}",
        )
        if st.button(
            "Generate optional video", type="primary", width="stretch",
            disabled=not confirm or provider == "replicate",
            key=f"optional_video_generate_{product}_{task_id}_{provider}",
        ):
            try:
                result = execute_video_task(product, task_id, provider_name=provider)
            except Exception as exc:
                ui_error("Optional video generation failed", exc)
            else:
                if result.get("status") == "success":
                    st.success("Mock workflow output created." if result.get("output_kind") == "mock" else "Video generated.")
                else:
                    st.error(result.get("error") or "Optional video generation failed.")
                st.rerun()

    outputs = load_video_outputs(product)
    if outputs:
        st.markdown("**Generated outputs**")
    for item in outputs:
        with st.container(border=True):
            kind = item.get("output_kind", "unknown")
            st.badge("MOCK OUTPUT" if kind == "mock" else "REAL OUTPUT")
            with st.container(horizontal=True):
                st.metric("Type", item.get("video_type", "video"), border=True)
                st.metric("Version", item.get("version", "-"), border=True)
                st.metric("Provider", item.get("provider", "-"), border=True)
                st.metric("Quality", item.get("quality_status", "not_evaluated"), border=True)
            output = item.get("output")
            if kind == "real" and output and (REPOSITORY_ROOT / output).is_file():
                st.video(REPOSITORY_ROOT / output)
            elif kind == "mock":
                st.caption("Placeholder output for workflow testing; visual quality was not evaluated.")
            st.write("**User rating:**", item.get("user_rating") or "Not rated")
            left, right = st.columns(2)
            metadata_name = f"{item.get('video_type')}_{item.get('version')}.json"
            if left.button("👍 Keep", key=f"keep_video_{product}_{metadata_name}"):
                rate_video(product, metadata_name, "keep")
                st.rerun()
            if right.button("👎 Reject", key=f"reject_video_{product}_{metadata_name}"):
                rate_video(product, metadata_name, "reject")
                st.rerun()
            show_advanced_json("Advanced Video Metadata JSON", item)


def render_design_studio(design_product):
    st.title("🎨 Design Studio")
    st.caption("Template → Plan → Generate → Review → Finalize")
    if not design_product:
        st.info("Create or select a product to begin.")
        return
    records = load_template_records()
    state = derive_product_lifecycle(design_product)
    facts = state["facts"]
    step = st.segmented_control(
        "Design workflow", DESIGN_STEPS,
        default=None if "design_step" in st.session_state else "1 Template",
        key="design_step",
    ) or "1 Template"
    st.caption(f"Current product: {design_product}")
    if step == "1 Template":
        _design_template_step(records)
    elif step == "2 Plan":
        if not facts.get("usable_template"):
            st.info("Analyze a Design Template before building a Plan.")
            st.button("Go to Template", on_click=_set_design_step, args=("1 Template",))
        else:
            _design_plan_step(design_product, records)
    elif step == "3 Generate":
        if not facts.get("plan_ready"):
            st.info("Build a Generation Plan before generating candidates.")
            st.button("Go to Plan", on_click=_set_design_step, args=("2 Plan",))
        else:
            _design_generate_step(design_product, records)
            if facts.get("has_candidates"):
                st.button(
                    "Go to Review", type="primary", on_click=_set_design_step,
                    args=("4 Review",), key=f"design_generate_review_{design_product}",
                )
    elif step == "4 Review":
        if not facts.get("has_candidates"):
            st.info("Generate candidates before Review.")
            st.button("Go to Generate", on_click=_set_design_step, args=("3 Generate",))
        else:
            st.subheader("Review generated candidates")
            st.caption("Machine Guards inform the decision; only you can Keep or Reject a candidate.")
            show_generated_design_images(design_product)
            if facts.get("machine_ready"):
                st.button(
                    "Go to Finalize", type="primary", on_click=_set_design_step,
                    args=("5 Finalize",), key=f"design_review_finalize_{design_product}",
                )
            with st.expander("Design Feedback trends"):
                show_design_feedback()
    else:
        if not facts.get("machine_ready"):
            st.info("Complete candidate Review and Guard validation before Finalize.")
            st.button("Go to Review", on_click=_set_design_step, args=("4 Review",))
        else:
            show_final_image_set(design_product, allow_selection=True)
    if list_eligible_tasks(design_product):
        show_optional_video(design_product)
    else:
        with st.expander("Optional Video"):
            st.caption("No evidence-backed video task is available. Optional Video is not required.")


def show_reference_cards(references):
    if not references:
        st.info("No references in this category yet.")
        return
    for reference in references:
        with st.container(border=True):
            st.subheader(reference.get("title") or "Untitled reference")
            st.badge(reference.get("platform") or "Unknown source")
            remote_image = reference.get("thumbnail_url") or reference.get("image_url")
            if remote_image and str(remote_image).startswith(("https://", "http://")):
                try:
                    st.image(remote_image, width=240)
                except Exception:
                    st.caption("Remote preview unavailable.")
            with st.container(horizontal=True):
                st.metric("Platform", reference.get("platform") or "-", border=True)
                st.metric("Match", reference.get("match_type") or "-", border=True)
                st.metric("Rank score", reference.get("rank_score", "-"), border=True)
                price = reference.get("price")
                currency = reference.get("currency") or ""
                st.metric("Price", f"{price} {currency}" if price is not None else "-", border=True)
            st.write("**Brand:**", reference.get("brand") or "-")
            st.write("**Rating:**", reference.get("rating") if reference.get("rating") is not None else "-")
            st.write("**Reviews:**", reference.get("reviews") if reference.get("reviews") is not None else "-")
            if reference.get("url"):
                st.link_button("Open source", reference["url"])


def show_intelligence_cards(references, visual_by_id, category_key):
    if not references:
        st.info("No selected references in this category yet.")
        return
    for reference in references:
        with st.container(border=True):
            st.subheader(reference.get("title") or "Untitled reference")
            image = reference.get("local_image")
            if image and Path(image).is_file():
                st.image(image, width=300)
            else:
                remote = reference.get("image_url") or reference.get("thumbnail_url")
                if remote and str(remote).startswith(("https://", "http://")):
                    try:
                        st.image(remote, width=300)
                    except Exception:
                        st.caption("Reference preview unavailable.")
            with st.container(horizontal=True):
                st.metric("Source", reference.get("platform") or "-", border=True)
                st.metric("Match", reference.get("match_type") or "-", border=True)
                st.metric(
                    "Intelligence score",
                    reference.get("intelligence_score", "-"),
                    border=True,
                )
            useful_for = reference.get("useful_for", [])
            st.write("**Useful for:**", ", ".join(useful_for) if useful_for else "-")
            st.write("**Visual summary:**", reference.get("visual_summary") or "unknown")
            if reference.get("url"):
                st.link_button(
                    "Open source",
                    reference["url"],
                    key=f"intelligence_link_{category_key}_{reference.get('reference_id')}",
                )
            analysis = visual_by_id.get(reference.get("reference_id"))
            if analysis:
                show_advanced_json("Advanced visual analysis JSON", analysis)


def render_references_workspace(product):
    base = PRODUCT_ROOT / product
    profile = load_json(base / "vision" / "product_profile.json")
    identity = profile.get("product_identity", {})
    reference_dir = base / "references"

    st.title("🔎 References")
    st.caption("Product image search, Shopping discovery, and deterministic ranking")

    if not profile:
        st.info("Complete Product Research before building References.")
        st.button(
            "Go to Product", type="primary", on_click=_set_workspace,
            args=("Product",), key=f"references_product_{product}",
        )
        return

    state = derive_product_lifecycle(product)
    facts = state["facts"]
    if facts.get("running_task"):
        st.subheader("Reference prerequisite in progress")
        show_task_monitor(facts["running_task"])
        return

    with st.container(border=True):
        st.subheader(identity.get("name_en") or product)
        st.write("**中文：**", identity.get("name_cn") or "-")
        st.write("**English:**", identity.get("name_en") or "-")
        st.write("**日本語：**", identity.get("name_jp") or "-")
        st.caption(profile.get("category") or "Category unavailable")
        reference_provider = os.getenv("REFERENCE_PROVIDER", "mock").lower()
        render_request_preview(
            reference_provider,
            "SerpAPI Google Lens + Shopping" if reference_provider == "serpapi" else "mock-reference-v1",
            "Build Reference Library",
            7 if reference_provider == "serpapi" else 1,
            7 if reference_provider == "serpapi" else 0,
            retry_policy="No automatic provider fallback",
        )
        if st.button(
            "Build Reference Library",
            type="primary",
            width="stretch",
            disabled=not bool(profile),
            key=f"build_references_{product}",
        ):
            try:
                with st.spinner("Building multilingual queries…"):
                    generate_queries(product)
                with st.spinner("Uploading the product image and searching references…"):
                    search_references(product)
            except Exception as exc:
                ui_error("Reference Library failed", exc)
            else:
                st.success("Reference Library is ready.")

    queries_data = load_json(reference_dir / "search_queries.json")
    references_data = load_json(reference_dir / "references.json")
    ranked_data = load_json(reference_dir / "ranked.json")
    provider_status = load_json(reference_dir / "provider_status.json")
    intelligence_status = load_json(reference_dir / "intelligence_status.json")
    selected_data = load_json(reference_dir / "selected_references.json")
    visual_data = load_json(reference_dir / "visual_analysis.json")

    if provider_status.get("status") == "failed" and not references_data.get("references"):
        render_actionable_error(
            "Reference Library failed without usable new results.",
            "Existing Product Profile and any prior successful Reference files remain on disk.",
            "Retry Build Reference Library.",
            details=provider_status.get("error", ""),
        )
        return

    if not queries_data:
        st.info("Build the Reference Library to create queries and ranked results.")
        return

    if provider_status and developer_mode():
        st.subheader("Provider status")
        with st.container(horizontal=True):
            st.metric("Provider", provider_status.get("provider") or "-", border=True)
            st.metric("Status", provider_status.get("status") or "-", border=True)
            st.metric(
                "References",
                provider_status.get("counts", {}).get("after_dedup", len(references_data.get("references", []))),
                border=True,
            )
            st.metric(
                "Before dedup",
                provider_status.get("counts", {}).get("before_dedup", "-"),
                border=True,
            )
        for key, label in (("hosting", "Cloudinary"), ("lens", "Google Lens"), ("shopping", "Google Shopping")):
            stage = provider_status.get(key, {})
            with st.expander(f"{label}: {stage.get('status', 'unknown')}"):
                st.write("**Requests:**", stage.get("requests", 0))
                if key == "hosting" and stage.get("url"):
                    st.write("**HTTPS image URL:**", stage["url"])
                if stage.get("counts"):
                    st.json(stage["counts"])
                if stage.get("queries"):
                    st.json(stage["queries"])
                if stage.get("error"):
                    st.warning(stage["error"])
        if provider_status.get("error"):
            st.warning(provider_status["error"])

    library_ready = bool(references_data.get("references")) and bool(ranked_data)
    if not library_ready:
        st.warning("Reference search is incomplete. Retry the Reference Library build.")
        return

    st.subheader("Reference Intelligence")
    render_request_preview(
        "Gemini Vision",
        os.getenv("GEMINI_MODEL", "configured Gemini Vision model"),
        "Download and analyze selected Reference images",
        15,
        15,
        retry_policy="Single-image failure isolation; no unlimited retry",
    )
    if st.button(
        "Build Reference Intelligence",
        type="secondary",
        width="stretch",
        disabled=not bool(references_data.get("references")),
        key=f"build_reference_intelligence_{product}",
    ):
        try:
            with st.spinner("Downloading up to 30 ranked reference images…"):
                download_reference_images(product)
            with st.spinner("Analyzing up to 15 unique images with Gemini…"):
                analyze_reference_visuals(product)
            with st.spinner("Selecting high-value visual references…"):
                select_reference_intelligence(product)
        except Exception as exc:
            ui_error("Reference Intelligence failed", exc)
        else:
            st.success("Reference Intelligence is ready.")
        st.rerun()

    if intelligence_status:
        with st.container(horizontal=True):
            st.metric("Candidates", intelligence_status.get("candidates", 0), border=True)
            st.metric("Downloaded", intelligence_status.get("downloaded", 0), border=True)
            st.metric("Duplicates", intelligence_status.get("exact_duplicates", 0), border=True)
            st.metric("Gemini analyzed", intelligence_status.get("analyzed", 0), border=True)
            st.metric("Selected", intelligence_status.get("selected", 0), border=True)
        status_value = intelligence_status.get("status")
        if status_value == "completed":
            st.success("Reference Intelligence completed.")
        elif status_value == "completed_with_errors":
            st.warning("Reference Intelligence completed with isolated image errors.")
        elif status_value == "failed":
            st.error(sanitize_text(intelligence_status.get("error") or "Reference Intelligence failed."))

    st.subheader("Search queries")
    query_groups = queries_data.get("queries", {})
    for key, label in (
        ("same_product", "Same product"),
        ("similar_product", "Similar product"),
        ("design_reference", "Design reference"),
        ("amazon_us", "Amazon US"),
        ("amazon_jp", "Amazon JP"),
        ("google", "Google"),
        ("ebay", "eBay"),
        ("1688", "1688"),
    ):
        with st.expander(label):
            values = query_groups.get(key, [])
            if values:
                for value in values:
                    st.markdown(f"- {value}")
            else:
                st.write("No queries")

    st.subheader("Ranked reference library")
    same_tab, similar_tab, design_tab, premium_tab = st.tabs(
        ["Same Product", "Similar", "Design References", "Premium"]
    )
    with same_tab:
        show_reference_cards(ranked_data.get("same", []))
    with similar_tab:
        show_reference_cards(ranked_data.get("similar", []))
    with design_tab:
        show_reference_cards(ranked_data.get("design", []))
    with premium_tab:
        show_reference_cards(ranked_data.get("premium", []))

    show_advanced_json("Advanced references.json", references_data)
    show_advanced_json("Advanced ranked.json", ranked_data)

    if selected_data:
        st.subheader("Selected visual reference library")
        visual_by_id = {
            item.get("reference_id"): item
            for item in visual_data.get("analyses", [])
            if item.get("reference_id")
        }
        category_tabs = st.tabs(
            [
                "Top Overall", "Same Product", "Hero", "Detail", "Material",
                "Installation", "Lifestyle", "Premium Style",
            ]
        )
        category_keys = (
            "top_overall", "same_product", "hero", "detail", "material",
            "installation", "lifestyle", "premium_style",
        )
        for tab, key in zip(category_tabs, category_keys):
            with tab:
                show_intelligence_cards(selected_data.get(key, []), visual_by_id, key)
        show_advanced_json("Advanced visual_analysis.json", visual_data)
        show_advanced_json("Advanced selected_references.json", selected_data)
        st.button(
            "Go to Design", type="primary", on_click=_set_workspace,
            args=("Design",), key=f"references_design_{product}",
        )


def _navigate_to_design_finalize():
    st.session_state["workspace"] = "Design"
    st.session_state["design_step"] = "5 Finalize"


def render_publish_workspace(product):
    st.title("Publish")
    st.caption("Canonical assets → platform package → deterministic Listing → human approval")
    state = derive_product_lifecycle(product)
    facts = state["facts"]
    assets_tab, export_tab, listing_tab = st.tabs(["Assets", "Export", "Listing"])
    with assets_tab:
        st.caption("Read-only delivery view. Final Selection is managed in Design → Finalize.")
        if not facts.get("plan_ready"):
            st.info("Build a Design Plan before preparing Publish assets.")
            st.button(
                "Go to Design Plan", key=f"go_design_plan_{product}",
                on_click=_set_design_step, args=("2 Plan",),
            )
        elif not facts.get("delivery_ready"):
            st.info("Complete the Final Image Set in Design before Export.")
            st.button(
                "Go to Design Finalize", key=f"go_design_finalize_{product}",
                on_click=_navigate_to_design_finalize,
            )
            show_final_image_set(product, allow_selection=False)
        else:
            show_final_image_set(product, allow_selection=False)
    with export_tab:
        if not facts.get("delivery_ready"):
            st.info("Export becomes available after Delivery is ready.")
        else:
            show_export_center(product)
    with listing_tab:
        if not facts.get("package_metadata_ready") and not facts.get("listing_draft_ready"):
            st.info("Build the Export Package and Package Metadata before Listing.")
        else:
            render_listing_studio(product)


def _most_recent_product(product_names):
    activity = {name: 0 for name in product_names}
    for name in product_names:
        root = PRODUCT_ROOT / name
        try:
            timestamps = [root.stat().st_mtime]
            timestamps.extend(
                path.stat().st_mtime for path in root.rglob("*") if path.is_file()
            )
            activity[name] = max(timestamps, default=0)
        except OSError:
            pass
    for task in get_tasks():
        name = task.get("product")
        if name in activity:
            activity[name] = max(activity[name], task.get("_mtime", 0))
    return max(product_names, key=lambda name: (activity[name], name))


# Sidebar: one navigation and product context shared by every workspace.
st.sidebar.title("AI Product Studio")
workspace = st.sidebar.segmented_control(
    "Workspace",
    WORKSPACES,
    default=None if "workspace" in st.session_state else "Home",
    key="workspace",
)
st.sidebar.caption("Setup → Research → References → Design → Publish")
st.sidebar.toggle("Developer Mode", key="developer_mode", value=False)

if workspace == "Product":
    st.sidebar.divider()
    st.sidebar.subheader("New product")
    with st.sidebar.form("new_product_form"):
        uploaded_file = st.file_uploader(
            "Product image",
            type=["jpg", "jpeg", "png", "webp"],
        )
        new_product_name = st.text_input("Product name (optional)")
        create_product_clicked = st.form_submit_button(
            "Create product",
            type="primary",
            width="stretch",
        )
    if create_product_clicked:
        if uploaded_file is None:
            st.sidebar.error("Upload a jpg, jpeg, png, or webp image.")
        else:
            created_product = create_product(uploaded_file, new_product_name or None)
            st.session_state["current_product"] = created_product
            st.rerun()

st.sidebar.divider()
st.sidebar.subheader("Current product")
products = get_products()
if not products:
    st.session_state.pop("current_product", None)
    st.session_state.pop("selected_product", None)
    st.sidebar.info("No product selected")
    st.title("AI Product Studio")
    if workspace == "Home":
        st.subheader("Create your first product")
        st.info("No product selected. Go to Product and upload a product image to begin.")
        st.button(
            "Go to Product",
            type="primary",
            on_click=_set_workspace,
            args=("Product",),
            icon=":material/add_box:",
        )
    elif workspace == "Product":
        st.info("No product selected. Use the New product form in the sidebar to begin.")
    else:
        st.info("No product selected. Create or select a product first.")
        st.button(
            "Go to Product",
            type="primary",
            on_click=_set_workspace,
            args=("Product",),
            icon=":material/add_box:",
            key=f"no_product_{workspace}",
        )
    st.stop()

selected_product = st.session_state.get("current_product")
if selected_product not in products:
    selected_product = _most_recent_product(products)
    st.session_state["current_product"] = selected_product
product = st.sidebar.selectbox("Product", products, key="current_product")
st.session_state["selected_product"] = product
st.sidebar.caption(f"Current: {product}")

if workspace == "Home":
    render_home(product)
    st.stop()
if workspace == "References":
    render_references_workspace(product)
    st.stop()
if workspace == "Design":
    render_design_studio(product)
    st.stop()
if workspace == "Publish":
    render_publish_workspace(product)
    st.stop()

base = PRODUCT_ROOT / product
profile = load_json(base / "vision" / "product_profile.json")
decision = load_json(base / "decision.json")
identity = profile.get("product_identity", {})
product_tasks = get_tasks(product)
current_task = product_tasks[0] if product_tasks else {}
research_running = running_task(product, "research")
full_running = running_task(product, "full")
research_complete = completed_research_task(product)


st.title("AI Product Studio")
st.caption("Turn a product image into a research decision and production package.")

# Product overview and primary workflow actions.
with st.container(border=True):
    overview_image, overview_details, overview_action = st.columns(
        [1, 2, 1],
        vertical_alignment="center",
    )
    with overview_image:
        image = product_image(base)
        if image:
            st.image(image, width="stretch")
    with overview_details:
        st.subheader(identity.get("name_en") or product)
        st.write(identity.get("name_cn") or "Research has not identified a Chinese name yet.")
        st.write(identity.get("name_jp") or "Research has not identified a Japanese name yet.")
        st.caption(profile.get("category") or "Category pending Research")
    with overview_action:
        research_label = "Research running…" if research_running else (
            "Run research again" if research_complete else "Run research"
        )
        if st.button(
            research_label,
            type="primary",
            disabled=bool(research_running),
            width="stretch",
            key=f"research_{product}",
        ):
            task_id, started, error = start_pipeline_task(product, "research")
            if error:
                st.error(error)
            if started:
                st.session_state["active_task_id"] = task_id
            st.rerun()


if research_running:
    st.subheader("Research in progress")
    show_task_monitor(research_running)
    st.info("Research is running in the background. Duplicate Research actions are disabled.")
    st.stop()

latest_research = next(iter(get_tasks(product, "research")), {})
if latest_research.get("status") == "failed" and not research_complete:
    render_actionable_error(
        "Research did not complete.",
        "The product image and any previously successful artifacts remain on disk.",
        "Retry Research when the issue is resolved.",
        details=latest_research.get("error", ""),
    )
    st.stop()

if not research_complete:
    if profile:
        st.info("Setup is ready. Run Research to create a current decision and downstream evidence.")
    else:
        st.info("Run Research to identify the product and create the Product Profile.")
    st.stop()


# Research decision card controls the production gate.
with st.container(border=True):
    st.subheader("Research decision")
    decision_status = decision.get("decision", "Pending")
    decision_score = decision.get("score", "-")
    dimensions = decision.get("dimensions", {})
    with st.container(horizontal=True):
        st.metric("Decision", decision_status, border=True)
        st.metric("Score", decision_score, border=True)
        st.metric("Market", dimensions.get("market", "-"), border=True)
        st.metric("Competition", dimensions.get("competition", "-"), border=True)
        st.metric("Margin", dimensions.get("margin", "-"), border=True)

    advantages, risks = st.columns(2)
    with advantages:
        st.markdown("**Advantages**")
        for item in decision.get("advantages", []):
            st.markdown(f"- {item}")
    with risks:
        st.markdown("**Risks**")
        for item in decision.get("risks", decision.get("risk", [])):
            st.markdown(f"- {item}")

    if research_complete.get("status") == "completed_with_errors":
        st.warning("Research completed with Agent errors. Review the results before Full Production.")
    elif not research_complete:
        st.info("Full Production becomes available after Research finishes.")

    st.button(
        "Go to References", type="primary", on_click=_set_workspace,
        args=("References",), key=f"product_references_{product}",
    )
    with st.expander("Optional / Advanced — Full Production"):
        full_label = "Full Production running…" if full_running else "Run Full Production"
        st.caption("Not required for References, Design, or Publish.")
        if st.button(
            full_label,
            disabled=bool(full_running),
            width="stretch",
            key=f"full_{product}",
        ):
            task_id, started, error = start_pipeline_task(product, "full")
            if error:
                st.error(error)
            if started:
                st.session_state["active_task_id"] = task_id
            st.rerun()


research_tab, production_tab, history_tab = st.tabs(
    ["Research", "Production", "Task history"]
)

with research_tab:
    st.subheader("Research results")
    if research_complete or profile or decision:
        show_research_results(base, profile, decision)
    else:
        st.info("Run Research to generate product, market, competitor, pricing, and decision results.")

with production_tab:
    st.subheader("Full production results")
    full_complete = next(
        (
            task
            for task in get_tasks(product, "full")
            if task.get("status") in FINISHED_STATUSES
        ),
        {},
    )
    if full_complete or full_running:
        if full_complete:
            show_status(full_complete.get("status"), full_complete.get("error"))
        show_production_results(base)
    else:
        st.info("Full Production results will appear here after Research is complete and Full is run.")

with history_tab:
    st.subheader("Task monitor")
    show_task_monitor(current_task)
    if product_tasks:
        st.subheader("Task history")
        history_rows = [
            {
                "Task ID": task.get("task_id", "-"),
                "Mode": task.get("mode", "full"),
                "Status": task.get("status", "unknown"),
                "Progress": f"{task.get('progress', 0)}%",
                "Created": task.get("created_at") or "-",
                "Duration": task_duration(task),
            }
            for task in product_tasks
        ]
        st.dataframe(history_rows, hide_index=True, width="stretch")


if current_task.get("status") == RUNNING_STATUS:
    time.sleep(2)
    st.rerun()
