import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import streamlit as st

from agents.design_template_agent import learn_template, load_template_records
from agents.pipeline_modes import select_agents
from agents.product_creator import create_product
from agents.reference_query_agent import generate_queries
from agents.reference_image_agent import download_reference_images
from agents.reference_intelligence_agent import select_reference_intelligence
from agents.reference_search_agent import search_references
from agents.reference_visual_agent import analyze_reference_visuals
from agents.registry_loader import load_agents
from agents.task_manager import create_task, finish_task


st.set_page_config(
    page_title="AI Product Studio",
    page_icon="🚀",
    layout="wide",
)

PRODUCT_ROOT = Path("products")
TASK_ROOT = Path("tasks")
PROJECT_ROOT = Path(__file__).resolve().parent
RUNNING_STATUS = "running"
FINISHED_STATUSES = {"completed", "completed_with_errors"}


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


def get_products():
    if not PRODUCT_ROOT.exists():
        return []
    return sorted(path.name for path in PRODUCT_ROOT.iterdir() if path.is_dir())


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
        finish_task(task_id, success=False, error=str(exc))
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
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")


def product_image(base):
    preferred = base / "input" / "product.jpg"
    if preferred.exists():
        return preferred
    images = sorted((base / "images").glob("*")) if (base / "images").exists() else []
    return images[0] if images else None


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
                st.json(competitors)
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
                st.json(image_strategy)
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

    release_path = Path("release") / f"{base.name}_AI_Package"
    package_exists = (base / "package").exists() and any((base / "package").rglob("*"))
    export_exists = release_path.exists() and any(release_path.rglob("*"))
    with st.container(horizontal=True):
        st.metric("Package", "Ready" if package_exists else "Not generated", border=True)
        st.metric("Export", "Ready" if export_exists else "Not generated", border=True)


def show_design_template(record):
    profile = record.get("profile", {})
    error = record.get("error", {})
    source_path = record.get("source_path")

    with st.container(border=True):
        image_column, details_column = st.columns([1, 2], vertical_alignment="top")
        with image_column:
            if source_path and Path(source_path).exists():
                st.image(source_path, width="stretch")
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
            st.subheader(identity.get("name") or "Untitled template")
            tags = identity.get("style_tags", [])
            st.write("**Style tags:**", ", ".join(tags) if tags else "unknown")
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
            with st.expander("View Design Profile JSON"):
                st.json(profile)


def render_design_studio():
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
                    st.error(failure)

    st.subheader("Design Template Library")
    records = load_template_records()
    if not records:
        st.info("Upload a template to create the first Design Memory entry.")
        return
    for record in reversed(records):
        show_design_template(record)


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
                with st.expander("View visual analysis JSON"):
                    st.json(analysis)


def render_references_workspace(product):
    base = PRODUCT_ROOT / product
    profile = load_json(base / "vision" / "product_profile.json")
    identity = profile.get("product_identity", {})
    reference_dir = base / "references"

    st.title("🔎 References")
    st.caption("Product image search, Shopping discovery, and deterministic ranking")

    with st.container(border=True):
        st.subheader(identity.get("name_en") or product)
        st.write("**中文：**", identity.get("name_cn") or "-")
        st.write("**English:**", identity.get("name_en") or "-")
        st.write("**日本語：**", identity.get("name_jp") or "-")
        st.caption(profile.get("category") or "Category unavailable")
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
                st.error(f"Reference Library failed: {exc}")
            else:
                st.success("Reference Library is ready.")

    queries_data = load_json(reference_dir / "search_queries.json")
    references_data = load_json(reference_dir / "references.json")
    ranked_data = load_json(reference_dir / "ranked.json")
    provider_status = load_json(reference_dir / "provider_status.json")
    intelligence_status = load_json(reference_dir / "intelligence_status.json")
    selected_data = load_json(reference_dir / "selected_references.json")
    visual_data = load_json(reference_dir / "visual_analysis.json")

    if not queries_data:
        st.info("Build the Reference Library to create queries and ranked results.")
        return

    if provider_status:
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

    st.subheader("Reference Intelligence")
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
            st.error(f"Reference Intelligence failed: {exc}")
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
            st.error(intelligence_status.get("error") or "Reference Intelligence failed.")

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

    with st.expander("View references.json"):
        st.json(references_data)
    with st.expander("View ranked.json"):
        st.json(ranked_data)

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
        with st.expander("View visual_analysis.json"):
            st.json(visual_data)
        with st.expander("View selected_references.json"):
            st.json(selected_data)


# Sidebar: persistent product workflow entry points.
st.sidebar.title("AI Product Studio")
workspace = st.sidebar.segmented_control(
    "Workspace",
    ["Product Studio", "References", "Design Studio"],
    default="Product Studio",
    key="workspace",
)
st.sidebar.caption("Research → decision → production")

if workspace == "Design Studio":
    render_design_studio()
    st.stop()

if workspace == "References":
    reference_products = get_products()
    if not reference_products:
        st.sidebar.info("Create a product before building references.")
        st.stop()
    selected_reference_product = st.session_state.get("selected_product")
    if selected_reference_product not in reference_products:
        selected_reference_product = reference_products[0]
    if st.session_state.get("reference_product_selector") not in reference_products:
        st.session_state["reference_product_selector"] = selected_reference_product
    reference_product = st.sidebar.selectbox(
        "Reference product",
        reference_products,
        key="reference_product_selector",
    )
    st.session_state["selected_product"] = reference_product
    render_references_workspace(reference_product)
    st.stop()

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
        st.session_state["selected_product"] = created_product
        st.session_state["product_selector"] = created_product
        st.rerun()

st.sidebar.divider()
st.sidebar.subheader("Product library")
products = get_products()
if not products:
    st.sidebar.info("Create the first product to begin.")
    st.title("AI Product Studio")
    st.info("Upload a product image in the sidebar.")
    st.stop()

selected_product = st.session_state.get("selected_product")
if selected_product not in products:
    selected_product = products[0]
if st.session_state.get("product_selector") not in products:
    st.session_state["product_selector"] = selected_product

product = st.sidebar.selectbox("Product", products, key="product_selector")
st.session_state["selected_product"] = product
st.sidebar.caption(f"Current: {product}")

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

    full_label = "Full Production running…" if full_running else "Run Full Production"
    if st.button(
        full_label,
        disabled=not bool(research_complete) or bool(full_running),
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
