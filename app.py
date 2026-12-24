"""KasaneSearch: a vintage-style Flask frontend for a local SearXNG instance."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

# Load project-local environment overrides before importing config.py.
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

from flask import (
    Flask, abort, redirect, render_template, request, send_from_directory, session, url_for,
)

from config import BASE_DIR, load_settings, save_settings
from database import SearchCache
from query_parser import parse_query
from search_client import DATE_RANGE_LABELS, SAFESEARCH_LEVELS, SearchProviderError, SearxngClient
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = os.environ.get("KASANESEARCH_SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    MAX_CONTENT_LENGTH=64 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

SEARXNG_URL = os.environ.get("SEARXNG_URL", "http://127.0.0.1:8080").rstrip("/")
REQUEST_TIMEOUT = float(os.environ.get("KASANESEARCH_REQUEST_TIMEOUT", "18"))
DATABASE_PATH = os.environ.get("KASANESEARCH_DATABASE", str(BASE_DIR / "data" / "kasanesearch.sqlite3"))

client = SearxngClient(SEARXNG_URL, timeout=REQUEST_TIMEOUT)
upSince = datetime.now()

# Flask endpoint names differ from the public category slugs. Keep the
# mapping in one place so dispatch and pagination use registered routes.
CATEGORY_ENDPOINTS = {
    "web": "web_results",
    "images": "image_results",
    "videos": "video_results",
    "audio": "audio_results",
}


def get_cache() -> SearchCache:
    settings = load_settings()
    return SearchCache(DATABASE_PATH, settings["cache_ttl_seconds"])


def is_loopback_request() -> bool:
    """Settings are editable only from the same machine by default."""
    remote = request.remote_addr or ""
    return remote in {"127.0.0.1", "::1", "localhost", "172.0.0.1"}


def safe_category(value: str) -> str:
    return value if value in {"web", "images", "videos", "audio"} else "web"


@app.after_request
def add_compatibility_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    return response


@app.route("/")
def home():
    settings = load_settings()
    return render_template(
        "home.html", settings=settings, category="web",
        safesearch=settings["default_safesearch"], raw_query=""
    )


@app.route("/favicon.ico")
def favicon():
    return send_from_directory("static", "favicon.ico")


@app.route("/search", methods=["GET"])
def dispatch_search():
    query = (request.args.get("q") or "").strip()
    category = safe_category(request.args.get("category", "web"))
    safesearch = request.args.get("safesearch", "")
    date_range = request.args.get("date_range", "")
    if date_range not in DATE_RANGE_LABELS:
        date_range = ""
    return redirect(url_for(
        CATEGORY_ENDPOINTS[category],
        q=query,
        safesearch=safesearch or None,
        date_range=date_range if category == "images" else None,
    ))


def render_search(category: str):
    settings = load_settings()
    raw_query = (request.args.get("q") or "").strip()
    if len(raw_query) > 300:
        raw_query = raw_query[:300]

    safesearch = request.args.get("safesearch", settings["default_safesearch"]).lower()
    if safesearch not in SAFESEARCH_LEVELS:
        safesearch = settings["default_safesearch"]

    # Date-posted filtering is intentionally limited to image searches.
    date_range = request.args.get("date_range", "") if category == "images" else ""
    if date_range not in DATE_RANGE_LABELS:
        date_range = ""
    try:
        page = max(1, min(int(request.args.get("page", "1")), 100))
    except ValueError:
        page = 1

    parsed = parse_query(raw_query, settings["default_prefix"])
    if not parsed.search_query:
        return redirect(url_for("home"))
    cache = get_cache()
    key = client.cache_key(parsed.search_query, category, safesearch, page, date_range)
    cached = cache.get(key)
    provider_error = None
    if cached is not None:
        payload = cached
        from_cache = True
    else:
        try:
            payload = client.search(
                parsed.search_query,
                category,
                safesearch=safesearch,
                page=page,
                limit=settings["results_per_page"],
                date_range=date_range,
            )
            cache.put(key, payload)
            from_cache = False
        except SearchProviderError as exc:
            payload = {"results": [], "number_of_results": 0, "suggestions": []}
            provider_error = str(exc)
            from_cache = False

    paging_args = {
        "q": raw_query,
        "safesearch": safesearch,
        "date_range": date_range or None,
    }
    previous_url = url_for(CATEGORY_ENDPOINTS[category], page=page - 1, **paging_args) if page > 1 else None
    next_url = url_for(CATEGORY_ENDPOINTS[category], page=page + 1, **paging_args) if len(payload.get("results", [])) >= settings["results_per_page"] else None

    return render_template(
        "results.html",
        settings=settings,
        category=category,
        categories=[("web", "Web"), ("images", "Images"), ("videos", "Videos"), ("audio", "Audio")],
        raw_query=raw_query,
        query=parsed.search_query,
        exact_phrase=parsed.exact_phrase,
        terms=parsed.terms,
        safesearch=safesearch,
        date_range=date_range,
        date_range_label=DATE_RANGE_LABELS.get(date_range, "Any time"),
        date_range_labels=DATE_RANGE_LABELS,
        page=page,
        results=payload.get("results", []),
        number_of_results=payload.get("number_of_results", 0),
        suggestions=payload.get("suggestions", []),
        engine_failures=payload.get("engine_failures", []),
        provider_error=provider_error,
        from_cache=from_cache,
        previous_url=previous_url,
        next_url=next_url,
    )


@app.route("/web")
def web_results():
    return render_search("web")


@app.route("/images")
def image_results():
    return render_search("images")


@app.route("/videos")
def video_results():
    return render_search("videos")


@app.route("/audio")
def audio_results():
    return render_search("audio")


@app.route("/settings", methods=["GET", "POST"])
def settings_page():
    if request.method == "POST":
        if not is_loopback_request():
            abort(403)
        submitted_token = request.form.get("csrf_token", "")
        if not secrets.compare_digest(submitted_token, session.get("csrf_token", "")):
            abort(400)
        settings = load_settings()
        settings["site_name"] = request.form.get("site_name", settings["site_name"])
        settings["tagline"] = request.form.get("tagline", settings["tagline"])
        settings["default_prefix"] = request.form.get("default_prefix", settings["default_prefix"])
        settings["default_safesearch"] = request.form.get(
            "default_safesearch", settings["default_safesearch"]
        )
        settings["results_per_page"] = request.form.get(
            "results_per_page", settings["results_per_page"]
        )
        settings["show_result_engine"] = request.form.get("show_result_engine") == "1"
        cleaned = save_settings(settings)
        return render_template(
            "settings.html", settings=cleaned, saved=True, local_access=True,
            csrf_token=session.get("csrf_token", "")
        )

    settings = load_settings()
    csrf_token = session.setdefault("csrf_token", secrets.token_urlsafe(32))
    return render_template(
        "settings.html", settings=settings, saved=False, local_access=is_loopback_request(),
        csrf_token=csrf_token
    )


@app.route("/about")
def about():
    return render_template("about.html", settings=load_settings())


@app.route("/health")
def health():
    return {"status": "ok", "application": "KasaneSearch", "upSince": upSince}



if __name__ == "__main__":
    host = os.environ.get("KASANESEARCH_HOST", "127.0.0.1")
    port = int(os.environ.get("KASANESEARCH_PORT", "80"))
    debug = os.environ.get("KASANESEARCH_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug)
