import os
from flask import Flask, render_template, request
from requests.exceptions import RequestException
from scrapers import Blocked, ParseChanged, TITLE, search

app = Flask(__name__)
app.config["SOURCE"] = os.environ.get("NOVELFINDER_SOURCE", "novelphoenix")
LIMIT = 200


@app.route("/")
def index():
    values = request.args.getlist("q")
    raw = values[0] if values else ""
    title = raw.strip()
    novel = error = None
    status = 200
    if len(values) > 1 or len(raw) > LIMIT or not raw.isprintable():
        title = ""
        error = f"Enter one title of up to {LIMIT} printable characters."
        status = 400
    elif title:
        try:
            novel = search(app.config.get("SOURCE"), title)
        except Blocked:
            error, status = "This source is disabled.", 403
        except ParseChanged:
            error, status = "The source page format changed.", 502
        except RequestException:
            app.logger.error("Source request failed")
            error, status = "Search is temporarily unavailable. Please try again.", 503

    live = app.config.get("SOURCE") == "novelphoenix"
    return render_template(
        "index.html",
        title=title,
        novel=novel,
        error=error,
        live=live,
        example="Return of the Runebound Professor" if live else TITLE,
        limit=LIMIT,
    ), status
