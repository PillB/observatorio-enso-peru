"""El servidor de las pruebas de navegador (``sitio_local.py``): que lo de mentira llegue solo a quien lo pidió y lo demás salga del sitio."""

from __future__ import annotations

import http.client
import json
import socket
from types import SimpleNamespace

import pytest
import sitio_local


class _Contexto(SimpleNamespace):
    """Lo que ``responde`` usa de un contexto de Playwright."""

    def set_extra_http_headers(self, cabeceras):
        self.cabeceras = cabeceras

    def on(self, evento, hace):
        assert evento == "close"
        self.cierra = hace


@pytest.fixture
def conexion(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/a.js").write_text("export const a = 1;", encoding="utf-8")
    (tmp_path / "dato.json").write_text('{"de": "el sitio"}', encoding="utf-8")
    with sitio_local.sirve(tmp_path) as url:
        c = http.client.HTTPConnection(url.removeprefix("http://"), timeout=10)
        yield c
        c.close()


def _pide(c, camino, cabeceras=None, metodo="GET", cuerpo=None):
    c.request(metodo, camino, body=cuerpo, headers=cabeceras or {})
    r = c.getresponse()
    return r.status, dict(r.getheaders()), r.read()


def test_cada_contexto_recibe_lo_suyo_y_al_cerrarse_vuelve_el_sitio(conexion):
    uno, otro = _Contexto(), _Contexto()
    sitio_local.responde(uno, lambda r: r.fulfill(json={"de": "uno"}))
    sitio_local.responde(otro, lambda r: r.fulfill(status=503, headers={"Date": "Mon, 04 Jan 2027 12:10:00 GMT"}, body="<h1>Error</h1>"))
    assert json.loads(_pide(conexion, "/dato.json", uno.cabeceras)[2]) == {"de": "uno"}
    codigo, cabeceras, cuerpo = _pide(conexion, "/dato.json", otro.cabeceras)
    assert (codigo, cabeceras["Date"], cuerpo) == (503, "Mon, 04 Jan 2027 12:10:00 GMT", b"<h1>Error</h1>")
    assert json.loads(_pide(conexion, "/dato.json")[2]) == {"de": "el sitio"}
    uno.cierra()
    assert json.loads(_pide(conexion, "/dato.json", uno.cabeceras)[2]) == {"de": "el sitio"}


def test_lo_que_nadie_contesta_sale_del_sitio_y_un_envio_no_descuadra_la_conexion(conexion):
    ctx, vistos = _Contexto(), []

    def atiende(ruta):
        vistos.append((ruta.request.method, ruta.request.url.split("/", 3)[3]))
        ruta.fulfill(json={}) if ruta.request.method == "POST" else ruta.fallback()

    sitio_local.responde(ctx, atiende)
    assert _pide(conexion, "/api/login", ctx.cabeceras, "POST", b'{"clave": "x"}')[0] == 200
    assert json.loads(_pide(conexion, "/dato.json", ctx.cabeceras)[2]) == {"de": "el sitio"}  # por la misma conexión
    assert vistos == [("POST", "api/login"), ("GET", "dato.json")]


def test_solo_el_programa_queda_guardado_en_el_navegador(conexion):
    """Un dato guardado escondería que la página no lo volvió a pedir."""
    ctx = _Contexto()
    sitio_local.responde(ctx, lambda r: r.fulfill(json=1) if "/api/" in r.request.url else r.fallback())
    assert "max-age" in _pide(conexion, "/assets/a.js", ctx.cabeceras)[1]["Cache-Control"]
    assert "Cache-Control" not in _pide(conexion, "/dato.json", ctx.cabeceras)[1]
    assert _pide(conexion, "/api/x", ctx.cabeceras)[1]["Cache-Control"] == "no-store"


def test_el_servidor_solo_escucha_en_esta_maquina(tmp_path):
    with sitio_local.sirve(tmp_path) as url:
        assert url.startswith("http://127.0.0.1:")
    with pytest.raises(OSError):  # y al terminar suelta el puerto
        socket.create_connection(("127.0.0.1", int(url.rsplit(":", 1)[1])), timeout=1).close()
