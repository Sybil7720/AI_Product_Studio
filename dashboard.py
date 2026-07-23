from flask import Flask, render_template

from pathlib import Path
import json


from agents.product_reader import (
    list_products,
    read_product
)


from dashboard_stats import (
    load_runtime_stats,
    load_agent_ranking
)

from dashboard_decision import load_decision
from dashboard_intelligence import load_intelligence

LOG_PATH = Path(
    "logs/pipeline.log"
)


RELEASE_PATH = Path(
    "release"
)


RUNTIME = Path(
    "runtime"
)




app = Flask(

    __name__,

    template_folder=
    "dashboard/templates"

)





def load_json(filename):


    path = RUNTIME / filename


    if not path.exists():

        return {}



    with open(

        path,

        "r",

        encoding="utf-8"

    ) as f:

        return json.load(f)







def load_logs():

    if not LOG_PATH.exists():

        return []


    with open(

        LOG_PATH,

        "r",

        encoding="utf-8"

    ) as f:

        lines=f.readlines()


    return lines[-20:]






def load_release():

    if not RELEASE_PATH.exists():

        return []


    return [

        x.name

        for x in RELEASE_PATH.iterdir()

    ]







@app.route("/")
def index():

    execution = load_json(
        "execution.json"
    )

    metrics = load_json(
        "metrics.json"
    )


    decision = load_decision(
        execution.get("product")
    )
    
    intelligence = load_intelligence(
        execution.get("product")
    )

    
    return render_template(
        "index.html",
        execution=execution,
        metrics=metrics,
        logs=load_logs(),
        products=list_products(),
        releases=load_release(),
        stats=load_runtime_stats(),
        ranking=load_agent_ranking(),
        decision=decision,
        intelligence=intelligence
    )

    



@app.route(
    "/product/<product>"
)
def product_page(product):


    data = read_product(
        product
    )


    return render_template(

        "product.html",

        product=product,

        data=data

    )







if __name__ == "__main__":


    app.run(

        host="0.0.0.0",

        port=8000,

        debug=True,

        use_reloader=False

    )