import streamlit as st
import json
from pathlib import Path
import subprocess

from agents.product_creator import create_product


# ==================================
# Config
# ==================================

st.set_page_config(
    page_title="AI Product Studio",
    page_icon="🚀",
    layout="wide"
)



PRODUCT_DIR = Path("products")



# ==================================
# Utils
# ==================================

def load_json(path):

    if not path.exists():
        return {}

    try:
        return json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )

    except Exception:

        return {}



def load_text(path):

    if not path.exists():

        return "No report generated."

    return path.read_text(
        encoding="utf-8"
    )



def get_products():

    products = []


    if not PRODUCT_DIR.exists():

        return products



    for p in PRODUCT_DIR.iterdir():

        if not isinstance(p, Path):

            continue


        profile = (
            p /
            "vision" /
            "product_profile.json"
        )


        if profile.exists():

            products.append(
                p.name
            )


    return sorted(products)



# ==================================
# Sidebar
# ==================================

st.sidebar.title(
    "🚀 AI Product Studio"
)
st.sidebar.divider()

st.sidebar.subheader(
    "➕ New Product"
)


uploaded_file = st.sidebar.file_uploader(

    "Upload Product Image",

    type=[
        "jpg",
        "jpeg",
        "png",
        "webp"
    ]

)


new_name = st.sidebar.text_input(

    "Product Name (Optional)"

)



run_pipeline = st.sidebar.button(

    "🚀 Start AI Analysis"

)



if run_pipeline:


    if uploaded_file is None:

        st.sidebar.error(
            "Please upload image"
        )

        st.stop()



    with st.spinner(
        "Creating product..."
    ):


        new_product = create_product(

            uploaded_file,

            new_name

        )



    st.sidebar.success(

        f"Created: {new_product}"

    )


    with st.spinner(

        "Running AI Pipeline..."

    ):


        result = subprocess.run(

            [

                "python3",

                "-m",

                "agents.pipeline",

                new_product

            ],

            capture_output=True,

            text=True

        )



    if result.returncode == 0:


        st.sidebar.success(

            "Pipeline Completed 🎉"

        )


        st.session_state[
            "selected_product"
        ] = new_product



        st.rerun()



    else:


        st.sidebar.error(

            "Pipeline Failed"

        )


        st.code(

            result.stderr

        )


products = get_products()



if not products:

    st.warning(
        "No analyzed products found."
    )

    st.stop()



default_index = 0


if "selected_product" in st.session_state:

    if (
        st.session_state["selected_product"]
        in products
    ):

        default_index = products.index(
            st.session_state["selected_product"]
        )



product = st.sidebar.selectbox(

    "Select Product",

    products,

    index=default_index

)



base = PRODUCT_DIR / product



st.sidebar.divider()


st.sidebar.caption(
    "Current Product"
)


st.sidebar.success(
    product
)



# ==================================
# Load Data
# ==================================

profile = load_json(

    base /
    "vision" /
    "product_profile.json"

)



decision = load_json(

    base /
    "decision.json"

)
product_name = (
    profile
    .get("product_identity", {})
    .get("name_cn", "-")
)


st.info(product_name)



market = load_json(

    base /
    "market" /
    "market_report.json"

)



strategy = load_json(

    base /
    "intelligence" /
    "strategy.json"

)



# ==================================
# Header
# ==================================

st.title(
    "🚀 AI Product Studio Dashboard"
)


st.caption(

    "AI Product Research · Market Intelligence · Business Decision System"

)



# ==================================
# Product Header
# ==================================


image_col, info_col = st.columns(
    [1,2]
)



with image_col:


    st.subheader(
        "Product Image"
    )


    images = list(

        (
            base /
            "images"
        ).glob("*")

    )


    if images:

        st.image(

            images[0],

            width=280

        )

    else:

        st.info(
            "No image found"
        )



with info_col:


    st.subheader(
        "AI Product Identity"
    )


    identity = profile.get(

        "product_identity",

        {}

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



# ==================================
# Score Card
# ==================================


st.divider()


st.subheader(
    "🏆 AI Business Evaluation"
)



score = decision.get(
    "score",
    0
)



decision_status = decision.get(

    "decision",

    "-"

)



c1,c2,c3,c4 = st.columns(4)



with c1:

    st.metric(

        "AI Score",

        f"{score}/100"

    )



with c2:

    if decision_status == "GO":

        st.success(
            "🟢 GO"
        )

    else:

        st.error(
            decision_status
        )



with c3:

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



with c4:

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



# ==================================
# Recommendation
# ==================================

reason_col,risk_col = st.columns(2)



with reason_col:


    st.subheader(
        "✅ Opportunity"
    )


    for r in decision.get(
        "reason",
        []
    ):

        st.write(
            "•",
            r
        )



with risk_col:


    st.subheader(
        "⚠ Risk"
    )


    for r in decision.get(
        "risk",
        []
    ):

        st.write(
            "•",
            r
        )



# ==================================
# Pipeline Status
# ==================================

st.divider()


st.subheader(
    "⚙ Pipeline Status"
)



agents = [

    (
        "Vision Analysis",

        base /
        "vision" /
        "product_profile.json"

    ),

    (
        "Market Research",

        base /
        "market" /
        "market_report.json"

    ),

    (
        "Competitor Analysis",

        base /
        "competitor" /
        "report.md"

    ),

    (
        "Decision",

        base /
        "decision.json"

    ),

    (
        "Amazon Listing",

        base /
        "package" /
        "amazon" /
        "listing.md"

    ),

    (
        "Image Strategy",

        base /
        "package" /
        "images"

    ),

]



for name,path in agents:


    if path.exists():

        st.write(
            "✅",
            name
        )

    else:

        st.write(
            "⏳",
            name
        )



# ==================================
# Tabs
# ==================================

st.divider()



tab1,tab2,tab3,tab4,tab5 = st.tabs(

    [

        "🧠 Vision",

        "🌍 Market",

        "🏆 Decision",

        "🛒 Amazon",

        "🎨 Content"

    ]

)



# ==================================
# Vision
# ==================================

with tab1:


    st.header(
        "Product Understanding"
    )


    st.json(

        profile.get(
            "vision_analysis",
            {}
        )

    )



# ==================================
# Market
# ==================================

with tab2:


    st.header(
        "Market Research"
    )


    if market:

        st.json(
            market
        )

    else:

        st.info(
            "No market report"
        )



# ==================================
# Decision
# ==================================

with tab3:


    st.header(
        "Business Decision"
    )


    st.json(
        decision
    )


    report = load_text(

        base /
        "decision_report.md"

    )


    st.markdown(
        report
    )



# ==================================
# Amazon
# ==================================

with tab4:


    st.header(
        "Amazon Listing"
    )


    st.markdown(

        load_text(

            base /
            "package" /
            "amazon" /
            "listing.md"

        )

    )



# ==================================
# Content
# ==================================

with tab5:


    st.header(
        "Content Strategy"
    )


    files=[

        base /
        "package" /
        "images" /
        "visual_strategy.md",


        base /
        "package" /
        "video" /
        "script.md"

    ]



    for f in files:


        st.subheader(
            f.name
        )


        st.markdown(
            load_text(f)
        )



# ==================================
# Footer
# ==================================

st.divider()


st.caption(
    "AI Product Studio V1.1"
)