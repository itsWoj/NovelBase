from flask import Flask, render_template, request
from requests.exceptions import RequestException

from scrapers.novelphoenix import novel_search


app = Flask(__name__)

@app.route("/")
def index():
    title = request.args.get("q", "").strip()
    novel = None
    error = None
    if title:
        try:
            novel = novel_search(title)
        except RequestException:
            app.logger.exception("NovelPhoenix search failed")
            error = "NovelPhoenix search is temporarily unavailable. Please try again."

    return render_template("index.html", title=title, novel=novel, error=error)
