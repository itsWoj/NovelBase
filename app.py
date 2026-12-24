import os
from io import BytesIO
import exports
import secrets
from pathlib import Path

import click
from flask.cli import with_appcontext
from flask import (
    Flask,
    current_app,
    render_template,
    request,
    session,
    abort,
    redirect,
    send_file,
    url_for,
)
from requests.exceptions import RequestException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from itsdangerous import URLSafeTimedSerializer, BadData

import acquisition as aq
import library
from catalog import describe
from scrapers import Blocked, ParseChanged, TITLE, search, SOURCES

LIMIT = 200


def database():
    return current_app.extensions["library"]


def policy(source):
    if current_app.config["SOURCE"] == "fixture" and source != "fixture":
        raise Blocked
    with database().connect() as conn:
        return library.rights(conn, source)


def signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="edition-v1")


def csrf():
    return session.setdefault("csrf", secrets.token_hex(24))


def index():
    values = request.args.getlist("q")
    raw = values[0] if values else ""
    source = request.args.get("source", current_app.config["SOURCE"])
    live = source == "novelphoenix"
    title = raw.strip()
    novel = token = None
    if (
        len(values) > 1
        or len(request.args.getlist("source")) > 1
        or len(raw) > LIMIT
        or not raw.isprintable()
    ):
        return error("Enter one title of up to 200 printable characters.", 400)
    if title:
        policy(source)
        hit = search(source, title)
        if hit:
            novel = describe(policy(source), hit)
            token = signer().dumps([source, hit])
    return render_template(
        "index.html",
        title=title,
        novel=novel,
        token=token,
        live=live,
        source=source,
        example="Return of the Runebound Professor" if live else TITLE,
        limit=LIMIT,
    )


def preview(token):
    try:
        source, hit = signer().loads(token, max_age=1800)
    except BadData:
        abort(400)
    return describe(policy(source), hit)


def detail(token):
    return render_template("detail.html", novel=preview(token), token=token)


def check_form():
    if not session.get("csrf") or not secrets.compare_digest(
        session["csrf"].encode(), request.form.get("csrf", "").encode()
    ):
        abort(403)


def add():
    check_form()
    item = preview(request.form.get("token", ""))
    item_id = library.save(database(), item)
    return redirect(url_for("saved", item_id=item_id), 303)


def shelf():
    entries = list(library.items(database()))
    if current_app.config["SOURCE"] == "fixture":
        entries = [(i, n if n and n.source == "fixture" else None) for i, n in entries]
    return render_template("library.html", entries=entries)


def saved(item_id):
    rows = list(library.items(database(), item_id))
    if not rows:
        abort(404)
    novel = rows[0][1]
    policy(novel.source)
    context = {"item_id": item_id}
    if novel.chapters:
        try:
            cat, acquired, progress = aq.overview(database(), item_id)
            with database().connect() as c:
                allowed = (
                    aq.sql(
                        c,
                        "SELECT export_epub FROM rights_records WHERE source='fixture'",
                    ).scalar()
                    == 1
                )
                published = aq.sql(
                    c,
                    "SELECT version,manifest,version < manifest_version AS stale FROM exports JOIN library_items ON item=id WHERE item=:i AND catalog=:v",
                    i=item_id,
                    v=cat.version,
                ).first()
            context = dict(
                allowed=allowed,
                published=published,
                gaps=[pos for pos, key, _ in cat.rows if key not in acquired],
                cat=cat,
                acquired=acquired,
                progress=progress,
                item_id=item_id,
                request_key=secrets.token_hex(16),
            )
        except Blocked:
            context["restricted"] = True
    return render_template("detail.html", novel=novel, token=None, **context)


def book(item_id):
    if request.method == "POST":
        check_form()
        try:
            exports.publish(database(), item_id, request.form.get("partial") == "yes")
        except aq.Invalid as exc:
            return render_template(
                "error.html", message=str(exc), retry=item_id
            ), exc.status
        return redirect(url_for("saved", item_id=item_id, _anchor="book"), 303)
    response = send_file(
        BytesIO(exports.download(database(), item_id)),
        mimetype="application/epub+zip",
        as_attachment=True,
        download_name=f"novelfinder-{item_id}.epub",
    )
    response.headers["Cache-Control"] = "private, no-store"
    return response


def remove(item_id):
    check_form()
    if request.form.get("confirm") != "yes":
        raise aq.Invalid("Confirm removal first.")
    exports.remove(database(), item_id)
    return redirect(url_for("shelf"), 303)


def start_job(item_id):
    check_form()
    fields = ("first", "last", "version", "key")
    if any(len(request.form.getlist(f)) != 1 for f in fields):
        raise aq.Invalid("Submit one complete range.")
    aq.enqueue(database(), item_id, *(request.form[f] for f in fields))
    return redirect(url_for("saved", item_id=item_id, _anchor="acquisition"), 303)


def job_status(job_id):
    with database().connect() as conn:
        job = aq.lookup(conn, job_id)
        aq.catalog(conn, job.item)
        progress = aq.summary(conn, job)
    return (
        render_template("progress.html", progress=progress),
        200,
        {"Cache-Control": "no-store"},
    )


def cancel_job(job_id):
    check_form()
    with database().connect() as conn:
        item = aq.lookup(conn, job_id).item
    aq.cancel(database(), job_id)
    return redirect(url_for("saved", item_id=item, _anchor="acquisition"), 303)


def error(message, status):
    return render_template("error.html", message=message), status


def unavailable(exc):
    current_app.logger.error("Source or library request failed: %s", type(exc).__name__)
    return error("Search or library is temporarily unavailable. Please try again.", 503)


@click.command("source")
@with_appcontext
@click.argument("name", type=click.Choice(list(SOURCES)))
@click.argument("state", type=click.Choice(["on", "off"]))
def source_state(name, state):
    with database().begin() as conn:
        conn.execute(
            text("UPDATE sources SET enabled=:enabled WHERE id=:name"),
            dict(enabled=state == "on", name=name),
        )
        if state == "off":
            active = (
                aq.sql(
                    conn,
                    """SELECT j.id FROM jobs j JOIN library_items l ON j.item=l.id
                JOIN editions e ON e.id=l.edition WHERE e.source=:name AND j.state IN ('running','queued')""",
                    name=name,
                )
                .scalars()
                .all()
            )
            for job in active:
                aq.stop(conn, job, "blocked")
    click.echo(f"{name}: {state}")


def create_app(config=None):
    application = Flask(__name__)
    application.config.update(
        SOURCE=os.environ.get("NOVELFINDER_SOURCE", "novelphoenix"),
        DATABASE=os.environ.get(
            "NOVELFINDER_DB", str(Path(application.instance_path) / "library.sqlite")
        ),
        SECRET_KEY=secrets.token_bytes(32),
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=65536,
    )
    application.config.update(config or {})
    path = application.config["DATABASE"]
    Path(path).parent.mkdir(exist_ok=True, parents=True)
    application.extensions["library"] = library.connect(path)
    application.jinja_env.globals["csrf"] = csrf
    application.add_url_rule("/", view_func=index)
    application.add_url_rule("/search", view_func=index, endpoint="search_page")
    application.add_url_rule("/editions/<token>", view_func=detail)
    application.add_url_rule("/library", methods=["POST"], view_func=add)
    application.add_url_rule("/library", view_func=shelf)
    application.add_url_rule("/library/<int:item_id>", view_func=saved)
    application.add_url_rule(
        "/library/<int:item_id>/jobs", methods=["POST"], view_func=start_job
    )
    application.add_url_rule(
        "/jobs/<int:job_id>/cancel", methods=["POST"], view_func=cancel_job
    )
    application.add_url_rule("/jobs/<int:job_id>", view_func=job_status)
    application.register_error_handler(aq.Invalid, lambda e: error(str(e), e.status))
    application.register_error_handler(
        403, lambda e: error("Form expired. Refresh and try again.", 403)
    )
    application.add_url_rule(
        "/library/<int:item_id>/epub", methods=["GET", "POST"], view_func=book
    )
    application.add_url_rule(
        "/library/<int:item_id>/remove", methods=["POST"], view_func=remove
    )
    application.cli.add_command(source_state)
    application.register_error_handler(
        Blocked, lambda e: error("This source is disabled.", 403)
    )
    application.register_error_handler(
        ParseChanged, lambda e: error("The source page format changed.", 502)
    )
    application.register_error_handler(
        400, lambda e: error("Invalid or expired result. Search again.", 400)
    )
    application.register_error_handler(
        404, lambda e: error("Library item or page not found.", 404)
    )
    application.register_error_handler(RequestException, unavailable)
    application.register_error_handler(SQLAlchemyError, unavailable)
    return application
