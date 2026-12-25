"""El recolector no pide nada a la red local del equipo donde corre."""

from __future__ import annotations

import http.server
import threading

import httpx
import pytest

from enso.red_publica import is_public, only_public


@pytest.mark.parametrize("address,public", [
    ("200.48.225.130", True), ("8.8.8.8", True), ("2606:4700::1111", True), ("64:ff9b::808:808", True), ("::ffff:8.8.8.8", True),
    ("127.0.0.1", False), ("10.0.0.5", False), ("192.168.1.1", False), ("172.16.0.1", False), ("169.254.169.254", False),
    ("100.64.0.1", False), ("0.0.0.0", False), ("224.0.0.1", False), ("::1", False), ("fe80::1%en0", False), ("fd00::1", False),
    ("::ffff:192.168.1.1", False), ("64:ff9b::a00:5", False), ("", False), ("router", False)])
def test_what_counts_as_the_internet(address, public):
    assert is_public(address) is public


@pytest.fixture
def local_server():
    """Un servidor en este equipo, que anota si le llegó algún pedido."""
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"router")

        def log_message(self, *a):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1], seen
    server.shutdown()
    server.server_close()


@pytest.fixture(autouse=True)
def _no_proxy(monkeypatch):
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)


def test_a_public_name_that_points_to_the_local_network_gets_nothing(local_server, monkeypatch):
    """El nombre parece de internet; la dirección, no. Se corta antes de mandar el pedido."""
    import socket

    port, seen = local_server
    real = socket.getaddrinfo
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **kw: real("127.0.0.1" if host == "avisos.example.pe" else host, *a, **kw))
    url = f"http://avisos.example.pe:{port}/admin"
    with httpx.Client() as plain:
        assert plain.get(url).text == "router"  # sin la protección, llega
    seen.clear()
    with only_public(httpx.Client()) as client, pytest.raises(httpx.ConnectError, match="red local"):
        client.get(url)
    assert seen == []


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "LOCALHOST.", "impresora.local", "[::1]", "192.168.1.1"])
def test_a_local_address_in_the_url_is_refused_also_through_a_proxy(host):
    """Con un proxy el nombre lo resuelve otro: lo que ya dice la URL se mira antes."""
    asked = []
    transport = httpx.MockTransport(lambda r: asked.append(r.url) or httpx.Response(200))
    with only_public(httpx.Client(transport=transport)) as client:
        with pytest.raises(httpx.ConnectError, match="red local"):
            client.get(f"http://{host}/")
        assert client.get("https://www.senamhi.gob.pe/").status_code == 200
    assert [u.host for u in asked] == ["www.senamhi.gob.pe"]


def test_a_redirect_to_the_local_network_is_not_followed():
    asked = []

    def reply(request):
        asked.append(str(request.url))
        return httpx.Response(302, headers={"Location": "http://192.168.1.1/"})

    with only_public(httpx.Client(transport=httpx.MockTransport(reply), follow_redirects=True)) as client, pytest.raises(httpx.ConnectError):
        client.get("https://www.senamhi.gob.pe/")
    assert asked == ["https://www.senamhi.gob.pe/"]


def test_every_client_that_asks_for_a_source_from_the_collector_is_protected():
    """Las páginas ajenas se piden con ``httpx.Client`` en estos dos programas: ninguno se crea sin la protección."""
    from pathlib import Path

    tools = Path(__file__).resolve().parents[1] / "tools"
    for name in ("peru_collector.py", "collector_check.py"):
        text = (tools / name).read_text(encoding="utf-8")
        assert text.count("httpx.Client(timeout") == text.count("only_public(httpx.Client(timeout") > 0, name
