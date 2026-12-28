"""El recolector no pide nada a la red local del equipo donde corre."""

from __future__ import annotations

import http.server
import socket
import threading

import httpx
import pytest

from enso import red_publica
from enso.red_publica import is_public, only_public


@pytest.mark.parametrize("address,public", [
    ("200.48.225.130", True), ("8.8.8.8", True), ("2606:4700::1111", True), ("64:ff9b::808:808", True), ("::ffff:8.8.8.8", True),
    ("127.0.0.1", False), ("10.0.0.5", False), ("192.168.1.1", False), ("172.16.0.1", False), ("169.254.169.254", False),
    ("100.64.0.1", False), ("0.0.0.0", False), ("224.0.0.1", False), ("::1", False), ("fe80::1%en0", False), ("fd00::1", False),
    ("::ffff:192.168.1.1", False), ("::192.168.1.1", False), ("::ffff:0:192.168.1.1", False), ("4000::1", False), ("fec0::1", False), ("2002:c0a8:101::1", False), ("2002:808:808::1", True), ("64:ff9b::a00:5", False), ("", False), ("router", False)])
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


def _resolve(monkeypatch, *addresses):
    """Todo nombre lleva a estas direcciones; una dirección escrita se queda como está."""
    real = socket.getaddrinfo

    def found(host, port, *a, **kw):
        if not host.endswith(".example.pe"):
            return real(host, port, *a, **kw)
        return [(socket.AF_INET6 if ":" in x else socket.AF_INET, socket.SOCK_STREAM, 6, "", (x, port)) for x in addresses]

    monkeypatch.setattr(socket, "getaddrinfo", found)


def test_a_public_name_that_points_to_the_local_network_gets_nothing(local_server, monkeypatch):
    """El nombre parece de internet; la dirección, no. No se abre ni la conexión."""
    port, seen = local_server
    _resolve(monkeypatch, "127.0.0.1")
    url = f"http://avisos.example.pe:{port}/admin"
    opened, real = [], socket.create_connection
    monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: opened.append(a[0]) or real(("127.0.0.1", port), *a[1:], **kw))
    with httpx.Client() as plain:
        assert plain.get(url).text == "router" and len(opened) == 1  # sin la protección, llega
    seen.clear(), opened.clear()
    with only_public(httpx.Client()) as client, pytest.raises(httpx.ConnectError):
        client.get(url)
    assert seen == opened == []


def _fails(why: Exception):
    def fail(*a, **kw):
        raise why

    return fail


def _error(url: str) -> str:
    with only_public(httpx.Client(timeout=5)) as client, pytest.raises(httpx.ConnectError) as got:
        client.get(url)
    return str(got.value)


def test_the_answer_does_not_say_which_ports_of_the_local_network_are_open(local_server, monkeypatch):
    """Los errores se publican con los datos: uno distinto para cada caso dibujaría la red de esa persona."""
    port, _ = local_server
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        closed = free.getsockname()[1]
        _resolve(monkeypatch, "127.0.0.1")
        assert _error(f"http://avisos.example.pe:{port}/") == _error(f"http://avisos.example.pe:{closed}/")


def test_the_answer_does_not_say_which_names_the_local_network_knows(monkeypatch, capsys):
    """El router contesta por su propio nombre de fábrica: si ese error fuera otro que el de un nombre que no existe, lo
    publicado diría de qué marca es. La causa queda en el registro del equipo."""
    from tools import peru_collector

    monkeypatch.setattr(peru_collector.time, "sleep", lambda s: None)
    got = []
    for name in ("router-de-marca.example.pe", "no-existe.example.pe"):
        if name.startswith("router"):
            _resolve(monkeypatch, "192.168.1.1")
        else:
            monkeypatch.setattr(socket, "getaddrinfo", _fails(socket.gaierror("Name or service not known")))
        with only_public(httpx.Client()) as client:
            r = peru_collector.fetch(client, f"http://{name}/")
        got.append((r["class"], r["error"]))
    assert got[0] == got[1] and got[0][0] == "dns"
    said = capsys.readouterr().err
    assert "router-de-marca.example.pe es de una red local" in said and "Name or service not known" in said


@pytest.fixture
def outside(local_server, monkeypatch):
    """Toda conexión a internet la contesta el servidor de prueba, y el equipo sale con las direcciones de ``own``."""
    port, asked, own = local_server[0], [], {"8.8.8.8": "10.0.0.2"}
    real = socket.create_connection
    monkeypatch.setattr(socket, "create_connection", lambda address, *a, **kw: asked.append(address[0]) or real(("127.0.0.1", port), *a, **kw))
    monkeypatch.setattr(red_publica, "_own_address", lambda address: own.get(address, ""))
    return asked, own


def test_the_connection_goes_to_the_address_that_was_checked(outside, monkeypatch):
    """El nombre se consulta una vez: si se consultara otra al conectar, podría contestar distinto."""
    asked, _ = outside
    _resolve(monkeypatch, "192.168.1.1", "8.8.8.8")
    with only_public(httpx.Client()) as client:
        assert client.get("http://avisos.example.pe/").text == "router"
    assert asked == ["8.8.8.8"]


@pytest.mark.parametrize("why", [OSError("sin ruta"), TimeoutError("sin respuesta")])
def test_the_next_address_is_tried_when_the_first_does_not_answer(outside, monkeypatch, why):
    asked, _ = outside
    answer = socket.create_connection
    _resolve(monkeypatch, "2606:4700::1111", "8.8.8.8")

    def flaky(address, *a, **kw):
        if ":" in address[0]:
            raise why
        return answer(address, *a, **kw)

    monkeypatch.setattr(socket, "create_connection", flaky)
    with only_public(httpx.Client()) as client:
        assert client.get("http://avisos.example.pe/").status_code == 200
    assert asked == ["8.8.8.8"]
    _resolve(monkeypatch, "2606:4700::1111")
    with only_public(httpx.Client()) as client, pytest.raises(httpx.TransportError, match=str(why)):
        client.get("http://avisos.example.pe/")


@pytest.mark.parametrize("address,own,reached", [
    ("190.40.1.2", "190.40.1.2", False), ("190.40.1.3", "190.40.1.2", True),
    ("2800:200:1:2::1", "2800:200:1:2::50", False), ("2800:200:1:3::1", "2800:200:1:2::50", False),
    ("2800:200:1:100::1", "2800:200:1:2::50", True), ("2800:200:1:2::1", "", True)])
def test_a_public_address_of_this_computer_or_its_network_is_also_local(outside, monkeypatch, address, own, reached):
    """En IPv6 los equipos de la casa tienen direcciones de internet: son de la misma si comparten los primeros 56 bits, aunque
    estén en otra de sus redes. Un vecino en una IPv4 de internet no se reconoce (T108)."""
    asked, known = outside
    known[address] = own
    _resolve(monkeypatch, address)
    if reached:
        with only_public(httpx.Client()) as client:
            assert client.get("http://avisos.example.pe/").status_code == 200
    else:
        assert _error("http://avisos.example.pe/") == red_publica._NO_ADDRESS
    assert asked == ([address] if reached else [])


def test_the_own_address_is_known_without_sending_anything():
    assert red_publica._own_address("127.0.0.1") == "127.0.0.1"
    assert red_publica._own_address("no es una dirección") == ""


@pytest.mark.parametrize("why", [socket.gaierror("no existe"), UnicodeError("label too long")])
def test_a_name_that_does_not_resolve_is_a_connection_error(monkeypatch, why):
    """Quien llama espera los errores de httpx: otro pararía la recolección entera."""
    monkeypatch.setattr(socket, "getaddrinfo", _fails(why))
    assert _error("http://avisos.example.pe/") == red_publica._NO_ADDRESS


def test_a_client_that_cannot_be_protected_is_refused():
    """Antes salía sin protección y sin decirlo."""
    class Other(httpx.BaseTransport):
        def handle_request(self, request):
            return httpx.Response(200)

    with httpx.Client(transport=Other()) as client, pytest.raises(RuntimeError, match="a qué red se conecta"):
        only_public(client)


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "LOCALHOST.", "impresora.local", "[::1]", "192.168.1.1", "router", "router.",
                                  "0xc0a80101", "0xc0.0xa8.1.1", "192.168.257"])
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


def test_every_client_that_asks_from_the_kit_is_protected():
    """Las páginas ajenas se piden con ``httpx.Client``: en el kit ninguno se crea sin la protección, salvo los que solo
    hablan con la API de GitHub y los de ``enso`` que usa el sitio en Actions y el recolector no llama."""
    import re

    from tools import collector_kit

    bare, loose = set(), []
    for rel, path in collector_kit.kit_files().items():
        if not rel.endswith(".py") or rel.endswith("/red_publica.py"):
            continue
        text = path.read_text(encoding="utf-8")
        if re.search(r"(?<!only_public\()httpx\.Client\(", text):
            bare.add(rel.removeprefix("python/"))
        loose += [f"{rel}: {m.group(1)}" for m in re.finditer(r"httpx\.(?:get|post|stream)\((.{0,40})", text)
                  if not m.group(1).startswith('f"https://api.github.com/')]
    assert bare == {"tools/collector_service.py", "enso/fetch.py", "enso/sourcefeed.py", "enso/tablero/ext_envio.py", "enso/tablero/pro_red.py"}
    assert loose == []


def test_the_probe_of_the_registry_does_not_reach_the_local_network(local_server):
    from tools.probe_sources import probe

    port, seen = local_server
    url = f"http://127.0.0.1:{port}/estado"
    got = probe([url], "prueba", timeout=5, expect={})[url]
    assert seen == [] and got["http"] is None and got["class"] != "ok"
