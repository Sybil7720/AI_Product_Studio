import streamlit as st
from pathlib import Path
import json
import subprocess
import sys
import time

from agents.product_creator import create_product
from agents.pipeline_modes import select_agents
from agents.registry_loader import load_agents
from agents.task_manager import create_task, finish_task, load_task


# ==========================================
# Config
# ==========================================


st.set_page_config(

    page_title="AI Product Studio",

    page_icon="🚀",

    layout="wide"

)



PRODUCT_ROOT = Path(
    "products"
)


TASK_ROOT = Path(
    "tasks"
)



# ==========================================
# Utils
# ==========================================


def load_json(path):

    if not path.exists():

        return {}

    try:

        return json.loads(

            path.read_text(
                encoding="utf-8"
            )

        )

    except:

        return {}





def load_text(path):

    if not path.exists():

        return "No data"

    return path.read_text(
        encoding="utf-8"
    )





def get_products():


    if not PRODUCT_ROOT.exists():

        return []


    return sorted(

        [

            x.name

            for x in PRODUCT_ROOT.iterdir()

            if x.is_dir()

        ]

    )





def normalize_task(task):


    if not task:

        return {}


    if task.get("schema_version") == "1.7":

        return task


    normalized = {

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

        "agents": []

    }


    for agent in task.get("agents", []):

        normalized["agents"].append(

            {

                "name": agent.get("name"),

                "status": agent.get("status", "waiting"),

                "duration": agent.get("duration"),

                "error": agent.get("error")

            }

        )


    return normalized




def get_latest_task(product=None):


    if not TASK_ROOT.exists():

        return {}



    tasks = list(TASK_ROOT.rglob("*.json"))


    if not tasks:

        return {}



    matching_tasks = []


    for path in tasks:

        task = normalize_task(load_json(path))

        if task and (product is None or task.get("product") == product):

            matching_tasks.append((path, task))


    if not matching_tasks:

        return {}


    latest_path, latest_task = max(

        matching_tasks,

        key=lambda item:item[0].stat().st_mtime

    )


    return latest_task





# ==========================================
# Sidebar
# ==========================================


st.sidebar.title(
    "🚀 AI Product Studio"
)



st.sidebar.divider()



st.sidebar.subheader(
    "➕ New Product"
)


with st.sidebar.form("new_product_form"):

    uploaded_file = st.file_uploader(
        "Upload product image",
        type=["jpg", "jpeg", "png", "webp"]
    )

    new_product_name = st.text_input(
        "Product name (optional)"
    )

    analysis_mode = st.segmented_control(
        "Analysis mode",
        ["Research", "Full"],
        default="Research"
    )

    start_analysis = st.form_submit_button(
        "🚀 Start AI Analysis"
    )


if start_analysis:

    if uploaded_file is None:

        st.sidebar.error("Please upload a product image")

    else:

        new_product = create_product(
            uploaded_file,
            new_product_name or None
        )

        mode = analysis_mode.lower()
        task_agents = select_agents(load_agents(), mode)

        task_id = create_task(
            new_product,
            task_agents,
            mode=mode
        )

        try:

            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "agents.pipeline_worker",
                    new_product,
                    task_id
                ],
                cwd=Path(__file__).resolve().parent,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )

        except Exception as exc:

            finish_task(task_id, success=False, error=str(exc))
            st.sidebar.error(f"Could not start pipeline: {exc}")

        else:

            st.session_state["selected_product"] = new_product
            st.session_state["active_task_id"] = task_id
            st.rerun()


st.sidebar.divider()


st.sidebar.subheader(
    "📦 Product Library"
)


products = get_products()



if products:


    default_index = 0

    selected_product = st.session_state.get("selected_product")

    if selected_product in products:

        default_index = products.index(selected_product)


    product = st.sidebar.selectbox(

        "📦 Product",

        products,

        index=default_index

    )


    st.session_state["selected_product"] = product


else:

    st.sidebar.warning(
        "No products"
    )

    st.stop()



base = PRODUCT_ROOT / product



st.sidebar.divider()


st.sidebar.info(

    f"""
Current:

{product}

"""

)



# ==========================================
# Load Product Data
# ==========================================


profile = load_json(

    base /
    "vision" /
    "product_profile.json"

)



decision = load_json(

    base /
    "decision.json"

)



identity = profile.get(

    "product_identity",

    {}

)



# ==========================================
# Header
# ==========================================


st.title(
    "🚀 AI Product Studio Dashboard"
)


st.caption(

    "AI Research · Market Intelligence · Ecommerce Factory"

)



# ==========================================
# Live Pipeline
# ==========================================


st.header(
    "⚙️ Live Pipeline"
)



active_task_id = st.session_state.get("active_task_id")


task = load_task(active_task_id) if active_task_id else None


if not task or task.get("product") != product:

    task = get_latest_task(product)


task = normalize_task(task)



if task:


    progress = task.get(

        "progress",

        0

    )


    st.progress(

        progress / 100

    )



    task_status = task.get("status", "unknown")


    if task_status == "completed":

        st.success("Analysis completed successfully")


    elif task_status == "completed_with_errors":

        st.warning("Analysis completed with Agent errors")


    elif task_status == "failed":

        st.error(f"Analysis failed: {task.get('error') or 'Unknown error'}")


    c1,c2,c3,c4,c5,c6 = st.columns(6)



    with c1:

        st.metric(

            "Task ID",

            task.get("task_id", "-")

        )


    with c2:

        st.metric(

            "Product",

            task.get("product", "-")

        )


    with c3:

        st.metric(

            "Mode",

            task.get("mode", "full")

        )


    with c4:

        st.metric(

            "Progress",

            f"{progress}%"

        )



    with c5:

        st.metric(

            "Current Agent",

            task.get(

                "current_agent",

                "-"

            )

        )



    with c6:

        st.metric(

            "Status",

            task.get(

                "status",

                "-"

            )

        )



    st.divider()



    for agent in task.get(

        "agents",

        []

    ):


        name = agent.get(
            "name"
        )


        status = agent.get(
            "status"
        )


        duration = agent.get(
            "duration"
        )



        if status == "success":


            st.success(

                f"✅ {name}  "

                +

                (
                    f"{duration}s"
                    if duration is not None
                    else ""
                )

            )



        elif status == "running":


            st.info(

                f"🔄 {name}"

                +

                (
                    f"  {duration}s"
                    if duration is not None
                    else ""
                )

            )



        elif status == "failed":


            st.error(

                f"❌ {name}  "

                +

                (
                    f"{duration}s"
                    if duration is not None
                    else ""
                )

            )


            if agent.get("error"):

                st.caption(agent["error"])


        else:


            st.write(

                f"⏳ {name}"

            )


else:


    st.info(

        "No running task"

    )



st.divider()



# ==========================================
# Product Overview
# ==========================================


col1,col2 = st.columns(

    [
        1,
        2

    ]

)



with col1:


    st.subheader(

        "Product Image"

    )


    imgs=list(

        (

            base /
            "images"

        ).glob("*")

    )


    if imgs:

        st.image(

            imgs[0],

            width=300

        )



with col2:


    st.subheader(

        "🧠 AI Identity"

    )


    st.write(

        "🇨🇳",

        identity.get(

            "name_cn",

            "-"

        )

    )


    st.write(

        "🇺🇸",

        identity.get(

            "name_en",

            "-"

        )

    )


    st.write(

        "🇯🇵",

        identity.get(

            "name_jp",

            "-"

        )

    )


    st.write(

        "Category:",

        profile.get(

            "category",

            "-"

        )

    )



# ==========================================
# Score
# ==========================================


st.divider()


st.header(

    "🏆 Business Evaluation"

)



a,b,c,d = st.columns(4)



with a:

    st.metric(

        "Score",

        decision.get(

            "score",

            "-"

        )

    )


with b:

    st.metric(

        "Decision",

        decision.get(

            "decision",

            "-"

        )

    )



with c:

    st.metric(

        "Market",

        decision.get(

            "dimensions",

            {}

        ).get(

            "market",

            "-"

        )

    )



with d:

    st.metric(

        "Content",

        decision.get(

            "dimensions",

            {}

        ).get(

            "content",

            "-"

        )

    )



# ==========================================
# Tabs
# ==========================================


tabs = st.tabs(

    [

        "🧠 Vision",

        "🌎 Market",

        "🏆 Decision",

        "🛒 Amazon",

        "🇨🇳 1688",

        "🎨 Image",

        "🎬 Video"

    ]

)



with tabs[0]:

    st.json(

        profile.get(

            "vision_analysis",

            {}

        )

    )



with tabs[1]:

    st.json(

        load_json(

            base /
            "market" /
            "market_report.json"

        )

    )



with tabs[2]:

    st.json(

        decision

    )



with tabs[3]:

    st.markdown(

        load_text(

            base /
            "package" /
            "amazon" /
            "listing.md"

        )

    )



with tabs[4]:

    st.markdown(

        load_text(

            base /
            "package" /
            "1688" /
            "selling_points.md"

        )

    )



with tabs[5]:

    st.markdown(

        load_text(

            base /
            "package" /
            "images" /
            "visual_strategy.md"

        )

    )



with tabs[6]:

    st.markdown(

        load_text(

            base /
            "package" /
            "video" /
            "video_strategy.md"

        )

    )



# ==========================================
# Auto Refresh
# ==========================================


if task.get(

    "status"

) == "running":


    time.sleep(2)


    st.rerun()
