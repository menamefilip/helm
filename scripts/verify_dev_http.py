#!/usr/bin/env python3
"""GET-only Helm Dev HTTP smoke with a strict local origin and no redirects."""

import json
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class RejectRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def validate_base_url(base_url: str) -> str:
    parsed = urlsplit(base_url)
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("HTTP smoke requires the fixed Dev origin http://127.0.0.1:8791") from exc
    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or port != 8791
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("HTTP smoke requires the fixed Dev origin http://127.0.0.1:8791")
    return "http://127.0.0.1:8791"


def open_get(url: str):
    """Open one GET without following redirects."""
    opener = build_opener(ProxyHandler({}), RejectRedirectHandler())
    return opener.open(Request(url, method="GET"), timeout=8)


def verify(base_url: str) -> None:
    base = validate_base_url(base_url)
    checks = ("/health", "/", "/app.js", "/assets/helm-logo.png")
    for path in checks:
        try:
            response = open_get(base + path)
        except HTTPError as exc:
            if 300 <= exc.code < 400:
                raise RuntimeError(f"{path}: redirect refused (HTTP {exc.code})") from exc
            raise
        with response:
            payload = response.read()
            content_type = response.headers.get_content_type()
            if response.status != 200:
                raise RuntimeError(f"{path}: HTTP {response.status}")
            if path == "/health":
                health = json.loads(payload)
                if health.get("status") != "ok" or health.get("env") != "dev":
                    raise RuntimeError(f"/health did not identify a healthy Dev service: {health!r}")
            if path == "/assets/helm-logo.png" and content_type != "image/png":
                raise RuntimeError(f"logo returned unexpected content type: {content_type}")
            print(f"{path}: HTTP {response.status}, {content_type}, {len(payload)} bytes")


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage: verify_dev_http.py http://127.0.0.1:8791", file=sys.stderr)
        return 2
    try:
        verify(args[0])
    except Exception as exc:
        print(f"Dev HTTP smoke failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
