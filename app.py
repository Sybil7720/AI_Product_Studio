import streamlit as st
from pathlib import Path
import json
import time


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





def get_latest_task():


    if not TASK_ROOT.exists():

        return {}



    tasks = list(

        TASK_ROOT.glob(
            "*.json"
        )

    )


    if not tasks:

        return {}



    latest = max(

        tasks,

        key=lambda x:x.stat().st_mtime

    )


    return load_json(
        latest
    )





# ==========================================
# Sidebar
# ==========================================


st.sidebar.title(
    "🚀 AI Product Studio"
)



st.sidebar.divider()



products = get_products()



if products:


    product = st.sidebar.selectbox(

        "📦 Product",

        products

    )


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



task = get_latest_task()



if task:


    progress = task.get(

        "progress",

        0

    )


    st.progress(

        progress / 100

    )



    c1,c2,c3 = st.columns(3)



    with c1:

        st.metric(

            "Progress",

            f"{progress}%"

        )



    with c2:

        st.metric(

            "Current Agent",

            task.get(

                "current_agent",

                "-"

            )

        )



    with c3:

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
                    if duration
                    else ""
                )

            )



        elif status == "running":


            st.info(

                f"🔄 {name}"

            )



        elif status == "failed":


            st.error(

                f"❌ {name}"

            )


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