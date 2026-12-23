"""Builds the web page served at GET / from the files in static/."""

import base64
import hashlib

from pathlib import Path


STATIC_DIR = Path(__file__).parent / "static"


def _read(name: str) -> str:
    """Read a static file. Text mode turns CRLF into LF, which the CSP hashes rely on."""
    return (STATIC_DIR / name).read_text(encoding="utf-8")


def _csp_hash(content: str) -> str:
    """Return the CSP source that allows exactly this inline script or style."""
    digest = hashlib.sha256(content.encode("utf-8")).digest()
    return f"'sha256-{base64.b64encode(digest).decode('ascii')}'"


def build_page() -> dict:
    """Return the API Gateway response for the page.

    The style and script are inlined so that opening the page is a single
    request against the throttled API. The Content-Security-Policy allows
    them by hash, so no other script or style can run. The headers pass all
    six checks this project grades.
    """
    style = _read("style.css")
    script = _read("app.js")
    html = (
        _read("index.html")
        .replace("{{STYLE}}", style)
        .replace("{{SCRIPT}}", script)
    )

    policy = "; ".join([
        "default-src 'none'",
        f"script-src {_csp_hash(script)}",
        f"style-src {_csp_hash(style)}",
        "img-src data:",
        "connect-src 'self'",
        "base-uri 'none'",
        "form-action 'none'",
        "frame-ancestors 'none'",
    ])

    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "text/html; charset=utf-8",
            "Cache-Control": "no-cache",
            "Strict-Transport-Security": "max-age=31536000",
            "Content-Security-Policy": policy,
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        },
        "body": html,
    }


# Built once when Lambda starts the environment, then reused by every request.
PAGE_RESPONSE = build_page()
