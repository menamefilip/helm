from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.error import HTTPError

import pytest

from scripts.verify_dev_http import open_get, validate_base_url


def test_http_get_rejects_redirect_without_contacting_target():
    requests = []

    class RedirectHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            if self.path == "/start":
                self.send_response(302)
                self.send_header("Location", "/target")
                self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()

        def log_message(self, format, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), RedirectHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/start"
        with pytest.raises(HTTPError) as error:
            open_get(url)
        assert error.value.code == 302
        assert requests == ["/start"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_smoke_base_url_rejects_non_dev_origin():
    with pytest.raises(ValueError):
        validate_base_url("http://127.0.0.1:8790")
