import streamlit as st
from pathlib import Path
import json
import os


# ==================================================
# Config
# ==================================================

BASE_DIR = Path("products")


st.set_page_config(
    page_title="AI Product Studio",
    page_icon="🚀",
    layout="wide"
)


# ==================================================
# Utils
# ==================================================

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
        return "No data"

    return path.read_text(
        encoding="utf-8"
    )



def get_products():

    if not BASE_DIR.exists():
        return []

    return [

        x.name

        for x in BASE_DIR.iterdir()

        if x.is_dir()

    ]



def product_path(product):

    return BASE_DIR / product



# ==================================================
# Sidebar
# ==================================================

st.sidebar.title(
    "🚀 AI Product Studio"
)


st.sidebar.divider()


st.sidebar.subheader(
    "📦 Product Library"
)



products = get_products()


if products:

    selected_product = st.sidebar.selectbox(

        "Select Product",

        products

    )


else:

    selected_product = None



st.sidebar.divider()


st.sidebar.subheader(
    "➕ New Product"
)


uploaded = st.sidebar.file_uploader(

    "Upload Product Image",

    type=[
        "png",
        "jpg",
        "jpeg"
    ]

)



new_name = st.sidebar.text_input(

    "Product Name",

    value=""

)



if st.sidebar.button(
    "🚀 Start AI Analysis"
):

    st.sidebar.success(
        "Product pipeline started"
    )



if not selected_product:

    st.warning(
        "No product selected"
    )

    st.stop()



PRODUCT_DIR = product_path(
    selected_product
)



# ==================================================
# Load Data
# ==================================================


profile = load_json(

    PRODUCT_DIR /

    "vision" /

    "product_profile.json"

)



vision = profile.get(
    "vision_analysis",
    {}
)



identity = profile.get(
    "product_identity",
    {}
)



decision = load_json(

    PRODUCT_DIR /

    "decision.json"

)



market = load_json(

    PRODUCT_DIR /

    "market" /

    "market_report.json"

)



score_text = load_text(

    PRODUCT_DIR /

    "score.md"

)



amazon_text = load_text(

    PRODUCT_DIR /

    "package" /

    "amazon" /

    "listing.md"

)



title1688 = load_text(

    PRODUCT_DIR /

    "package" /

    "1688" /

    "title.md"

)



selling1688 = load_text(

    PRODUCT_DIR /

    "package" /

    "1688" /

    "selling_points.md"

)



image_strategy = load_text(

    PRODUCT_DIR /

    "package" /

    "images" /

    "visual_strategy.md"

)



video_strategy = load_text(

    PRODUCT_DIR /

    "package" /

    "video" /

    "video_strategy.md"

)



# ==================================================
# Header
# ==================================================


st.title(
    "🚀 AI Product Studio Dashboard"
)


st.caption(
    "AI-powered product research · market intelligence · ecommerce decision system"
)



# ==================================================
# Product Overview
# ==================================================


col1, col2 = st.columns(
    [
        1,
        2
    ]
)



with col1:


    st.subheader(
        "Product Image"
    )


    images = list(

        (
            PRODUCT_DIR /
            "images"

        ).glob("*")

    )


    if images:

        st.image(
            images[0],
            width=350
        )

    else:

        st.info(
            "No image"
        )




with col2:


    st.subheader(
        "🧠 AI Product Identity"
    )


    st.write(

        "🇨🇳 中文：",

        identity.get(
            "name_cn",
            "-"
        )

    )


    st.write(

        "🇺🇸 English:",

        identity.get(
            "name_en",
            "-"
        )

    )


    st.write(

        "🇯🇵 日本語:",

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



st.divider()



# ==================================================
# Business Evaluation
# ==================================================


st.header(
    "🏆 AI Business Evaluation"
)



c1,c2,c3,c4 = st.columns(4)



with c1:

    st.metric(

        "AI Score",

        decision.get(
            "score",
            "-"
        )

    )


with c2:

    st.metric(

        "Market",

        decision
        .get(
            "dimensions",
            {}
        )
        .get(
            "market",
            "-"
        )

    )


with c3:

    st.metric(

        "Competition",

        decision
        .get(
            "dimensions",
            {}
        )
        .get(
            "competition",
            "-"
        )

    )



with c4:

    st.metric(

        "Content",

        decision
        .get(
            "dimensions",
            {}
        )
        .get(
            "content",
            "-"
        )

    )



colA,colB = st.columns(2)



with colA:


    st.subheader(
        "✅ Opportunity"
    )


    for item in decision.get(
        "reason",
        []
    ):

        st.write(
            "•",
            item
        )




with colB:


    st.subheader(
        "⚠️ Risk"
    )


    for item in decision.get(
        "risk",
        []
    ):

        st.write(
            "•",
            item
        )



st.divider()



# ==================================================
# Tabs
# ==================================================


tabs = st.tabs(

    [
        "🧠 Vision",
        "🌎 Market",
        "🏆 Decision",
        "🛒 Amazon",
        "🇨🇳 1688",
        "🎨 Images",
        "🎬 Video",
        "⚙️ Pipeline"
    ]

)



with tabs[0]:

    st.header(
        "Product Understanding"
    )


    st.json(
        vision
    )



with tabs[1]:

    st.header(
        "Market Research"
    )

    st.json(
        market
    )



with tabs[2]:

    st.header(
        "Decision Report"
    )

    st.markdown(
        score_text
    )



with tabs[3]:

    st.header(
        "Amazon Listing"
    )

    st.markdown(
        amazon_text
    )



with tabs[4]:

    st.header(
        "1688 Content"
    )

    st.subheader(
        "Title"
    )

    st.markdown(
        title1688
    )


    st.subheader(
        "Selling Points"
    )

    st.markdown(
        selling1688
    )



with tabs[5]:

    st.header(
        "Image Strategy"
    )

    st.markdown(
        image_strategy
    )



with tabs[6]:

    st.header(
        "Video Strategy"
    )

    st.markdown(
        video_strategy
    )



with tabs[7]:

    st.header(
        "Agent Pipeline"
    )


    agents = [

        (
            "Vision Agent",
            "vision/product_profile.json"
        ),

        (
            "Market Agent",
            "market/market_report.json"
        ),

        (
            "Decision Agent",
            "decision.json"
        ),

        (
            "Amazon Agent",
            "package/amazon/listing.md"
        ),

        (
            "Image Agent",
            "package/images"
        ),

    ]


    for name,path in agents:


        if (
            PRODUCT_DIR / path
        ).exists():

            st.success(
                "✅ " + name
            )

        else:

            st.warning(
                "⏳ " + name
            )



# ==================================================
# Footer
# ==================================================


st.divider()


st.caption(
    "AI Product Studio V1.5"
)