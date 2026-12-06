from flask import Flask, request, render_template, url_for, redirect
from markupsafe import escape


app = Flask(__name__)

@app.route("/")
def index():
    query = request.args.get('q' ,'')
    return render_template("index.html", query=query)