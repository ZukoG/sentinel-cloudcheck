import base64
import hashlib
import json
import re

import handler

from grader import grade_headers


def _get_page():
    return handler.lambda_handler({"routeKey": "GET /"}, None)


def _inline(tag, html):
    """Return the contents of the page's only <tag> block."""
    blocks = re.findall(rf"<{tag}>(.*?)</{tag}>", html, re.DOTALL)
    assert len(blocks) == 1
    return blocks[0]


def test_root_returns_the_html_page():
    response = _get_page()

    assert response["statusCode"] == 200
    assert response["headers"]["Content-Type"] == "text/html; charset=utf-8"
    assert response["body"].startswith("<!doctype html>")


def test_style_and_script_are_inlined():
    html = _get_page()["body"]

    assert "{{" not in html
    assert ":root" in _inline("style", html)
    assert 'fetch("/scan"' in _inline("script", html)


def test_csp_hashes_match_the_inlined_style_and_script():
    """A wrong hash would make browsers silently block the page's own code."""
    response = _get_page()
    policy = response["headers"]["Content-Security-Policy"]

    for tag in ("style", "script"):
        content = _inline(tag, response["body"]).encode("utf-8")
        digest = base64.b64encode(hashlib.sha256(content).digest()).decode()
        assert f"{tag}-src 'sha256-{digest}'" in policy

    assert "unsafe-inline" not in policy


def test_page_uses_nothing_the_csp_would_block():
    html = _get_page()["body"]
    markup = re.sub(r"<(style|script)>.*?</\1>", "", html, flags=re.DOTALL)

    assert not re.search(r"\s(style|on\w+)=", markup)
    assert "http://" not in markup
    assert "src=" not in markup


def test_page_passes_its_own_checks():
    result = grade_headers(_get_page()["headers"])

    assert result["score"] == 100
    assert result["grade"] == "A"


def test_scan_route_still_reaches_the_scanner():
    response = handler.lambda_handler(
        {"routeKey": "POST /scan", "body": json.dumps({"url": "ftp://example.com"})},
        None,
    )

    assert response["statusCode"] == 400
    assert json.loads(response["body"]) == {
        "error": "URL scheme must be http or https",
    }
