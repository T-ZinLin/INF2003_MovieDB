"""Read-only homepage, movie search/profiles and explicit connection checks."""

import mysql.connector
from flask import Blueprint, make_response, render_template, request, url_for
from pymongo.errors import InvalidName, PyMongoError

from .db import DatabaseConfigurationError, check_mongodb, check_mysql
from .movies import MAX_PREFIX_LENGTH, RESULT_LIMIT, InvalidSearch, search_movies
from .profiles import InvalidMovieId, get_movie_profile
from .filters import filter_movies, list_genres, validate_filters
from .rankings import RANKING_LABELS, ranked_movies
from .analytics import YEAR_LIMIT, association_rows, company_rows, financial_rows, genre_year_rows
from .presentation import financial_summary

main = Blueprint("main", __name__)


@main.get("/")
def index():
    return render_template("index.html")


@main.get("/movies")
def movies():
    prefix = request.args.get("q", "")
    matches = []
    error = None
    status = 200
    try:
        matches = search_movies(prefix)
    except InvalidSearch as exc:
        error, status = str(exc), 400
        prefix = ""  # Do not reflect an unbounded query string into the form.
    except DatabaseConfigurationError:
        error, status = "Movie search is not configured. Check the database connection status.", 503
    except mysql.connector.Error as exc:
        if exc.errno == 3024 or isinstance(exc, mysql.connector.errors.ReadTimeoutError):
            error = "The search took too long. Try a longer title prefix or try again later."
        else:
            error = "Movie search is temporarily unavailable. Check the database connection status and try again."
        status = 503
    response = make_response(render_template(
        "movies.html", prefix=prefix, matches=matches, error=error,
        searched=bool(prefix.strip()), result_limit=RESULT_LIMIT,
        max_prefix_length=MAX_PREFIX_LENGTH, status_code=status,
        profile_context={"q": prefix},
    ), status)
    response.headers["Cache-Control"] = "no-store"
    return response


@main.get("/movies/filter")
def movie_filters():
    genre_id = request.args.get("genre_id", "")
    release_start = request.args.get("release_start", "")
    release_end = request.args.get("release_end", "")
    genres, matches, selected = [], [], None
    error, status = None, 200
    try:
        identity, _, _ = validate_filters(genre_id, release_start, release_end)
        genres = list_genres()
        if identity is not None:
            selected = next((genre for genre in genres if genre["genre_id"] == identity), None)
            if selected is None:
                raise InvalidSearch("Choose a valid genre from the list.")
            matches = filter_movies(genre_id, release_start, release_end)
    except InvalidSearch as exc:
        error, status = str(exc), 400
        genre_id, release_start, release_end = "", "", ""
    except DatabaseConfigurationError:
        error, status = "Movie filtering is not configured. Check the database connection status.", 503
    except mysql.connector.Error as exc:
        if exc.errno == 3024 or isinstance(exc, mysql.connector.errors.ReadTimeoutError):
            error = "Filtering took too long. Try a narrower date range or try again later."
        else:
            error = "Movie filtering is temporarily unavailable. Check the database connection status and try again."
        status = 503
    context = {"genre_id": genre_id, "release_start": release_start, "release_end": release_end}
    response = make_response(render_template(
        "movie_filters.html", genres=genres, matches=matches, selected=selected,
        error=error, status_code=status, result_limit=RESULT_LIMIT,
        profile_context=context, **context,
    ), status)
    response.headers["Cache-Control"] = "no-store"
    return response


@main.get("/rankings")
def rankings():
    ranking = request.args.get("ranking", "top-rated")
    matches, error, status = [], None, 200
    try:
        matches = ranked_movies(ranking)
    except InvalidSearch as exc:
        error, status = str(exc), 400
    except DatabaseConfigurationError:
        error, status = "Movie rankings are not configured. Check the database connection status.", 503
    except mysql.connector.Error:
        error, status = "Movie rankings are temporarily unavailable. Try again later.", 503
    response = make_response(render_template(
        "rankings.html", ranking=ranking, labels=RANKING_LABELS, matches=matches,
        result_limit=RESULT_LIMIT, error=error, status_code=status,
    ), status)
    response.headers["Cache-Control"] = "no-store"
    return response


@main.get("/analytics/reports")
def analytics_index():
    return render_template("analytics_index.html")


@main.route("/analytics", defaults={"family": "genre"}, methods=["GET", "POST"])
@main.route("/analytics/<any(company,financial,country,language):family>", methods=["GET", "POST"])
def analytics(family):
    submitted = request.method == "POST"
    genre = request.form.get("genre", "") if submitted else "Action"
    default_start = "2018" if family == "financial" else "2010"
    start = request.form.get("year_start", "") if submitted else default_start
    end = request.form.get("year_end_exclusive", "") if submitted else "2021"
    genres, rows = [], []
    error, status = None, 200
    try:
        if family == "genre":
            genres = list_genres()
            if submitted:
                rows = genre_year_rows(genre, start, end, genres)
        elif family in ("country", "language"):
            if submitted:
                rows = association_rows(family)
        elif submitted:
            rows = company_rows() if family == "company" else financial_rows(start, end)
    except InvalidSearch as exc:
        error, status = str(exc), 400
    except DatabaseConfigurationError:
        error, status = "Analytics is not configured. Check the database connection status.", 503
    except mysql.connector.Error as exc:
        if exc.errno == 3024 or isinstance(exc, mysql.connector.errors.ReadTimeoutError):
            error = "The query reached its time limit. Please try again later."
        else:
            error = "Analytics is temporarily unavailable. Check the database connection status."
        status = 503
    template = "analytics_comparisons.html"
    if family in ("country", "language"):
        template = "analytics_associations.html"
        name = "country_name" if family == "country" else "spoken_language_name"
        chart = {"labels": [r[name] for r in rows], "counts": [r["movie_count"] for r in rows]}
    elif family == "company":
        chart = {"companies": [r["company_name"] for r in rows], "counts": [r["movie_count"] for r in rows]}
    elif family == "financial":
        chart = {"years": [r["release_year"] for r in rows],
                 "budgetTotals": [str(r["total_reported_budget"]) if r["total_reported_budget"] is not None else None for r in rows],
                 "revenueTotals": [str(r["total_reported_revenue"]) if r["total_reported_revenue"] is not None else None for r in rows]}
    else:
        template = "analytics.html"
        chart = {"years": [r["release_year"] for r in rows], "counts": [r["movie_count"] for r in rows]}
    response = make_response(render_template(
        template,
        family=family, genres=genres, genre=genre, start=start if len(start) <= 4 else "",
        end=end if len(end) <= 5 else "", year_limit=YEAR_LIMIT, submitted=submitted,
        rows=rows, chart=chart, error=error, status_code=status,
        financial_summary=financial_summary(rows) if family == "financial" else None,
    ), status)
    response.headers["Cache-Control"] = "no-store"
    return response


@main.get("/movies/<movie_id>")
def movie_profile(movie_id):
    # Retain only the bounded search prefix, never a user-controlled return URL.
    prefix = request.args.get("q", "")
    if len(prefix) > MAX_PREFIX_LENGTH:
        prefix = ""
    back_url = url_for("main.movies", q=prefix)
    back_label = "search results" if prefix else "search"
    ranking = request.args.get("ranking")
    if ranking in RANKING_LABELS:
        back_url = url_for("main.rankings", ranking=ranking)
        back_label = RANKING_LABELS[ranking]
    elif request.args.get("genre_id"):
        context = {key: request.args.get(key, "")
                   for key in ("genre_id", "release_start", "release_end")}
        try:
            validate_filters(**context)
        except InvalidSearch:
            pass  # Invalid return context never affects the profile lookup.
        else:
            back_url = url_for("main.movie_filters", **context)
            back_label = "filter results"
    movie = None
    status, heading, message = 200, None, None
    try:
        movie = get_movie_profile(movie_id)
        if movie is None:
            status, heading = 404, "Movie profile not found"
            message = "This movie is unavailable or outside the catalogue's vote and release-date limits."
    except InvalidMovieId:
        status, heading = 400, "Invalid movie ID"
        message = "Use a positive TMDB movie ID from 1 to 9223372036854775807, without leading zeros."
    except (DatabaseConfigurationError, PyMongoError, InvalidName):
        status, heading = 503, "Movie profile unavailable"
        message = "The movie profile service is temporarily unavailable. Try again later or check the database connection status."
    template = "movie_profile.html" if status == 200 else "profile_error.html"
    response = make_response(render_template(
        template, movie=movie, prefix=prefix, heading=heading,
        message=message, status_code=status, back_url=back_url, back_label=back_label,
    ), status)
    response.headers["Cache-Control"] = "no-store"
    return response


@main.get("/health")
def health():
    checks = [check_mysql(), check_mongodb()]
    healthy = all(check["status"] == "ok" for check in checks)
    response = make_response(render_template("health.html", checks=checks), 200 if healthy else 503)
    response.headers["Cache-Control"] = "no-store"
    return response
