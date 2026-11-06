"""Local-only demo forms with explicitly supplied database connections."""

from contextlib import contextmanager
from hmac import compare_digest
from ipaddress import ip_address
import re
import secrets
from urllib.parse import urlsplit

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template,
                   request, session, url_for)
from itsdangerous import BadData, URLSafeTimedSerializer
from mysql.connector import Error as SQLError
from pymongo import timeout
from pymongo.errors import PyMongoError
from bson import Int64

from .demo_movies import CommitUnconfirmed, DemoConflict, DemoMovies, INT64_MAX, NotOwned, StaleRevision
from .demo_sync import DemoSync

demo = Blueprint("demo", __name__, url_prefix="/demo-movies")
DB_ERRORS = (SQLError, PyMongoError)
SANDBOX_SCHEMA = "demo_crud_verify"


def _restricted(factory, account, schema=SANDBOX_SCHEMA):
    @contextmanager
    def connect():
        with factory() as cn:
            with cn.cursor() as cur:
                cur.execute("SELECT CURRENT_USER(), DATABASE()")
                if cur.fetchone() != (account + "@localhost", schema):
                    raise SQLError("Demo connection rejected.")
            cn.rollback()
            yield cn
    return connect


def configure_demo(app, writer, worker, database, *, catalogue=None):
    schema = SANDBOX_SCHEMA if catalogue is None else "movie_demo"
    if database.name != schema:
        raise ValueError("A dedicated demo database is required.")
    app.extensions["demo_services"] = (
        DemoMovies(_restricted(writer, "movie_demo_writer", schema)),
        DemoSync(_restricted(worker, "movie_demo_sync", schema), database, catalogue=catalogue))
    if not app.secret_key:
        app.secret_key = secrets.token_bytes(32)
    app.config.update(SESSION_COOKIE_NAME="inf2003_demo_session", SESSION_COOKIE_SAMESITE="Lax")


@demo.before_request
def protect():
    enabled = current_app.config["DEMO_WRITES_ENABLED"] is True
    if not enabled or "demo_services" not in current_app.extensions:
        return render_template("demo/disabled.html"), 403 if request.method == "POST" else 200
    try:
        local = ip_address(request.remote_addr or "").is_loopback
    except ValueError:
        local = False
    if (not local or urlsplit(request.host_url).hostname not in {"localhost", "127.0.0.1", "::1"}
            or "Forwarded" in request.headers or any(k.startswith("X-Forwarded-") for k in request.headers.keys())):
        abort(403)
    g.movies, g.sync = current_app.extensions["demo_services"]
    if request.method == "POST":
        request.max_content_length = 16384
        token = session.get("demo_csrf")
        supplied = request.form.get("csrf", "")
        if not token or not supplied.isascii() or not compare_digest(token, supplied):
            return message("Form expired", "Reload the page before submitting this form.", 403)
    elif "demo_csrf" not in session:
        session["demo_csrf"] = secrets.token_urlsafe(32)


@demo.after_request
def private(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


def message(heading, notice, status, movie_id=None):
    return render_template("demo/message.html", heading=heading, notice=notice, movie_id=movie_id), status


@demo.errorhandler(SQLError)
@demo.errorhandler(PyMongoError)
def unavailable(exc):
    return message("Demo service unavailable", "The database request could not be completed. Reload the movie list to check its current state.", 503)


@demo.errorhandler(NotOwned)
def missing(exc):
    return message("Demo movie unavailable", "This ID has no active demonstration movie.", 404)


@demo.errorhandler(CommitUnconfirmed)
def uncertain(exc):
    return message("Commit could not be confirmed", f"Check movie {exc.movie_id} before submitting another change.", 503, exc.movie_id)


def _number(text, label):
    if not re.fullmatch(r"[1-9][0-9]{0,18}", text) or int(text) > INT64_MAX:
        raise ValueError(f"Enter a positive whole number for {label}.")
    return int(text)


def _state(movie_id):
    if not 0 < movie_id <= INT64_MAX:
        abort(404)
    row = g.sync.state(movie_id)
    if row is None:
        raise NotOwned()
    return row


@demo.get("")
def index():
    try:
        after = _number(request.args["after"], "continuation ID") if "after" in request.args else 0
    except ValueError as exc:
        return message("Invalid page", str(exc), 400)
    rows = g.sync.list_states(after)
    return render_template("demo/index.html", rows=rows[:20], more=len(rows) > 20)


def _ticket():
    return URLSafeTimedSerializer(current_app.secret_key, salt="demo-create")


def _values():
    budget = request.form.get("budget", "")
    return {"title": request.form.get("title", ""), "release_date": request.form.get("release_date") or None,
            "budget": _number(budget, "budget") if budget else None,
            "vote_average": request.form.get("vote_average") or None}


def _sync(movie_id):
    try:
        status = g.sync.sync_one(movie_id)["status"]
    except DB_ERRORS:
        status = "unavailable"
    if status not in ("applied", "already applied"):
        flash("Synchronisation needs attention. Check the current revision and retry.", "warning")
        return False
    return True


def _detail_redirect(movie_id):
    return redirect(url_for("demo.detail", movie_id=movie_id), code=303)


@demo.route("/new", methods=["GET", "POST"])
def create():
    if request.method == "GET":
        reservation = _ticket().dumps([session["demo_csrf"], g.movies.allocate_id()])
        return render_template("demo/form.html", values={}, reservation=reservation)
    reservation = request.form.get("reservation", "")
    try:
        csrf, movie_id = _ticket().loads(reservation, max_age=3600)
        if csrf != session["demo_csrf"]:
            raise BadData("session mismatch")
    except BadData:
        return message("Create form expired", "Open a new create form from the demo movie list.", 403)
    try:
        values = _values()
        with timeout(3):
            if g.sync.imports.find_one({"_id": Int64(movie_id)}, {"_id": 1}) is not None:
                return message("ID unavailable", "Open a new create form to reserve another ID.", 409)
        g.movies.create(values, reserved_id=movie_id)
    except ValueError as exc:
        return render_template("demo/form.html", values=request.form, reservation=reservation, error=str(exc)), 400
    except DemoConflict:
        return message("Create form already used or ID unavailable",
                       "Check the demo movie list before starting another movie.", 409)
    flash("Movie created in MySQL.", "success")
    _sync(movie_id)
    return _detail_redirect(movie_id)


@demo.get("/<int:movie_id>")
def detail(movie_id):
    row = _state(movie_id)
    profile = None
    issue = None
    if not row["is_deleted"] and row["revision"] == row["synced_revision"]:
        try:
            profile = g.sync.visible_profile(row)
            if profile is None:
                issue = "MongoDB profile needs verification."
        except PyMongoError:
            issue = "MongoDB profile is currently unavailable."
    return render_template("demo/detail.html", row=row, profile=profile, issue=issue)


@demo.route("/<int:movie_id>/edit", methods=["GET", "POST"])
def edit(movie_id):
    row = _state(movie_id)
    if row["is_deleted"]:
        raise NotOwned()
    if request.method == "GET":
        return render_template("demo/form.html", values=row, row=row)
    try:
        revision = _number(request.form.get("revision", ""), "revision")
        g.movies.update(movie_id, revision, _values())
    except ValueError as exc:
        # Preserve the submitted revision, including on a validation error.
        return render_template("demo/form.html", values=request.form, row=row, error=str(exc)), 400
    except StaleRevision:
        return message("Stale edit form", "Another operation changed this movie. Reload its current revision before editing again.", 409, movie_id)
    except DemoConflict:
        return message("Edit blocked", "A database constraint prevented this change.", 409, movie_id)
    flash("Changes saved in MySQL.", "success")
    _sync(movie_id)
    return _detail_redirect(movie_id)


@demo.route("/<int:movie_id>/delete", methods=["GET", "POST"])
def delete(movie_id):
    row = _state(movie_id)
    if row["is_deleted"]:
        raise NotOwned()
    if request.method == "GET":
        return render_template("demo/delete.html", row=row)
    if request.form.get("confirm") != "delete":
        return render_template("demo/delete.html", row=row, revision=request.form.get("revision", ""), error="Confirm deletion to continue."), 400
    try:
        g.movies.delete(movie_id, _number(request.form.get("revision", ""), "revision"))
    except ValueError as exc:
        return message("Invalid revision", str(exc), 400, movie_id)
    except StaleRevision:
        return message("Stale deletion form", "This movie has changed. Reload it before confirming deletion.", 409, movie_id)
    except DemoConflict:
        return message("Deletion blocked", "A database constraint prevented deletion. Check existing movie relationships.", 409, movie_id)
    flash("Demo movie deleted in MySQL.", "success")
    _sync(movie_id)
    return _detail_redirect(movie_id)


@demo.post("/<int:movie_id>/reconcile")
def retry(movie_id):
    _state(movie_id)
    if _sync(movie_id):
        flash("Synchronisation acknowledged.", "success")
    return _detail_redirect(movie_id)
