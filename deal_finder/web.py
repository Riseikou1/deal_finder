from http import HTTPStatus
import json
from pathlib import Path
import re
from threading import BoundedSemaphore

from .models import clean_text
from .recommendations import SearchSettings, SearchUnavailable, recommend


STATIC = Path(__file__).resolve().parent / "static"
ASSET_NAME = re.compile(r"(?:media/)?[a-zA-Z0-9][a-zA-Z0-9.-]*")
MIME_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".txt": "text/plain; charset=utf-8",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
}
MAX_BODY_BYTES = 4096
SEARCH_SLOTS = BoundedSemaphore(4)
SETTINGS = SearchSettings.load()
HEADERS = [
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
    ("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
]


def send(start_response, status, data, content_type, *, head=False, headers=(), cache="no-store"):
    start_response(
        f"{status.value} {status.phrase}",
        HEADERS + [
            ("Content-Type", content_type),
            ("Content-Length", str(len(data))),
            ("Cache-Control", cache),
            *headers,
        ],
    )
    return [] if head else [data]


def send_json(start_response, status, data, *, head=False, headers=()):
    return send(start_response, status, json.dumps(data).encode(),
                "application/json; charset=utf-8", head=head, headers=headers)


def handle_search(environ, start_response):
    if environ["REQUEST_METHOD"] != "POST":
        return send_json(start_response, HTTPStatus.METHOD_NOT_ALLOWED, {"error": "Use POST for searches."},
                         head=environ["REQUEST_METHOD"] == "HEAD", headers=[("Allow", "POST")])
    if environ.get("CONTENT_TYPE", "").partition(";")[0].strip().lower() != "application/json":
        return send_json(start_response, HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Send a JSON shopping query."})

    try:
        length = int(environ.get("CONTENT_LENGTH") or "0")
    except ValueError:
        length = 0
    if length > MAX_BODY_BYTES:
        return send_json(start_response, HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "The search is too long."})
    try:
        payload = json.loads(environ["wsgi.input"].read(length)) if length > 0 else {}
        raw_query = payload.get("query") if isinstance(payload, dict) else None
        query = clean_text(raw_query) if isinstance(raw_query, str) else ""
    except ValueError:
        query = ""
    if not 3 <= len(query) <= 360:
        return send_json(start_response, HTTPStatus.BAD_REQUEST,
                         {"error": "Describe what you’re shopping for in 3 to 360 characters."})

    if not SEARCH_SLOTS.acquire(blocking=False):
        return send_json(start_response, HTTPStatus.SERVICE_UNAVAILABLE,
                         {"error": "Product search is busy. Try again in a moment."})
    try:
        products = recommend(query, SETTINGS)
    except SearchUnavailable as error:
        return send_json(start_response, HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(error)})
    finally:
        SEARCH_SLOTS.release()
    return send_json(start_response, HTTPStatus.OK, {"recommendations": products})


def application(environ, start_response):
    method = environ["REQUEST_METHOD"]
    path = environ["PATH_INFO"]
    if path == "/api/recommend":
        return handle_search(environ, start_response)
    if method not in {"GET", "HEAD"}:
        return send_json(start_response, HTTPStatus.METHOD_NOT_ALLOWED, {"error": "Method not allowed."},
                         headers=[("Allow", "GET, HEAD")])

    head = method == "HEAD"
    if path == "/":
        return send(start_response, HTTPStatus.OK, (STATIC / "index.html").read_bytes(),
                    "text/html; charset=utf-8", head=head)
    if path.startswith("/assets/"):
        name = path.removeprefix("/assets/")
        file = STATIC / name
        if ASSET_NAME.fullmatch(name) and file.suffix in MIME_TYPES and file.is_file():
            return send(start_response, HTTPStatus.OK, file.read_bytes(), MIME_TYPES[file.suffix],
                        head=head, cache="public, max-age=300")
    return send_json(start_response, HTTPStatus.NOT_FOUND, {"error": "Page not found."}, head=head)
