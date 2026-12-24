"""El juego de demostración se carga por la API real y deja las pantallas con qué mostrar, sin un dato que parezca real."""

from __future__ import annotations

import importlib.util
import json
import os
import socket
import subprocess
import threading
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from test_geo_console import _free_port, _need_node

from enso.geo_overrides import console_gazetteer
from tools import geo_users, tablero_demo

ROOT = Path(__file__).resolve().parents[2]
CLAVE = "clave-de-prueba-1"
TODOS = ["canales", "mantenimiento", "personas", "seguridad", "gestion_riesgo", "seguimiento"]


@contextmanager
def _api(tmp_path, **extra):
    """La API del tablero sobre una base vacía. Da la dirección del sitio."""
    geo = tmp_path / "data" / "geo"
    geo.mkdir(parents=True)
    (geo / "ubigeo.json").write_text(json.dumps(console_gazetteer(), ensure_ascii=False), encoding="utf-8")
    clave, puerto = geo_users.hash_password(CLAVE), _free_port()
    cuentas = json.dumps({u: {"hash": clave, "roles": r} for u, r in (("demo1", TODOS), ("canales1", ["canales"]))})
    proc = subprocess.Popen([_need_node(), str(ROOT / "python/tests/js/dev-server.mjs"), "--site", str(tmp_path), "--port", str(puerto)],
                            env=dict(os.environ, TABLERO_USERS=cuentas, **extra), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", puerto), 0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        yield f"http://localhost:{puerto}"
    finally:
        proc.terminate()
        proc.wait(10)


def _carga(url: str, monkeypatch, usuario="demo1") -> int:
    monkeypatch.setenv("TABLERO_DEMO_CLAVE", CLAVE)
    return tablero_demo.main(["--url", url, "--usuario", usuario])


def _lee(url: str, ruta: str) -> dict:
    api = tablero_demo.Api(url)
    api.pide("login", {"username": "demo1", "password": CLAVE})
    return api.pide(ruta)


def _abiertas(doc: dict) -> int:
    return sum(r["estado"] == "abierta" for r in _de(doc, "continuidad"))


def _validador():
    spec = importlib.util.spec_from_file_location("validar", ROOT / "docs/tablero/contrato/validar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def cargado(tmp_path_factory):
    """Lo que ve el tablero después de cargar una vez, lo de ayer, y lo que ve después de cargar de nuevo."""
    with pytest.MonkeyPatch.context() as mp, _api(tmp_path_factory.mktemp("sitio")) as url:
        assert _carga(url, mp) == 0
        hoy, ayer = _lee(url, "estado")["interno"], _lee(url, "ayer")
        assert _carga(url, mp) == 0, "se puede repetir"
        yield {"hoy": hoy, "ayer": ayer, "repetido": _lee(url, "estado")["interno"]}


def _de(doc: dict, tipo: str) -> list[dict]:
    return [r for r in doc["registros"] if r["tipo"] == tipo]


@pytest.mark.parametrize(("cual", "abiertas"), [("hoy", 7), ("ayer", 9), ("repetido", 7)])
def test_cumple_el_contrato_y_se_ve_la_diferencia_contra_ayer(cargado, cual, abiertas):
    assert _validador().validar("interno", cargado[cual]) == []
    assert cargado[cual]["demo"] is True
    assert _abiertas(cargado[cual]) == abiertas


def test_uno_solo_nace_vencido_a_proposito(cargado):
    assert [(f["tipo"], f["ambito"]) for f in cargado["hoy"]["faltantes"]] == [("entorno", "DEMO-10")]
    assert cargado["ayer"]["faltantes"] == []


def test_repetir_renueva_sin_duplicar(cargado):
    assert [r["id"] for r in cargado["repetido"]["registros"]] == [r["id"] for r in cargado["hoy"]["registros"]]


def test_llena_los_nueve_tipos_y_los_tres_plazos(cargado):
    por_tipo = Counter(r["tipo"] for r in cargado["hoy"]["registros"])
    assert (len(por_tipo), por_tipo["sede"]) == (9, 10)
    assert {r["plazo"] for r in _de(cargado["hoy"], "medida")} == {"corto", "mediano", "largo"}
    assert {r["dimension"] for r in _de(cargado["hoy"], "registro_externo")} == {"impacto", "agua", "transporte", "salud", "alimentos"}


def test_ningun_hecho_inventado_lleva_la_firma_de_una_institucion(cargado):
    marcas = {(r["fuente"], r["enlace"], r["hecho"].endswith("(ejemplo)")) for r in _de(cargado["hoy"], "registro_externo")}
    assert marcas == {("Dato inventado", None, True)}


@pytest.mark.parametrize("hora", range(24))
def test_a_cualquier_hora_que_se_cargue_ninguna_visita_es_posterior_a_su_reporte(hora):
    """La API rechazaría la carga entera: cerca de la medianoche de Lima el día cambia entre un corte y otro."""
    cargas = dict(tablero_demo.envios(datetime(2027, 1, 4, hora, 30, tzinfo=timezone.utc)))
    dia_de = lambda z: (datetime.fromisoformat(z) - timedelta(hours=5)).date().isoformat()  # noqa: E731
    assert [f["sede"] for f in cargas["inspeccion"] if f["fecha"] > dia_de(f["corte"])] == []
    assert max(f["corte"] for f in cargas["registro_externo"]) <= f"2027-01-04T{hora:02}:30:00Z"


@pytest.mark.parametrize(("usuario", "extra", "motivo"), [("canales1", {}, "no puede escribir"), ("demo1", {"TABLERO_MODO": "real"}, "datos reales")])
def test_no_empieza_si_no_puede_terminar(tmp_path, monkeypatch, capsys, usuario, extra, motivo):
    with _api(tmp_path, **extra) as url:
        assert _carga(url, monkeypatch, usuario) == 2
        assert _lee(url, "estado")["interno"]["registros"] == []
    assert motivo in capsys.readouterr().err


def test_la_contrasena_no_viaja_sin_cifrar_ni_falta_en_silencio(monkeypatch, capsys):
    assert _carga("http://ejemplo.test", monkeypatch) == 2
    assert "https://" in capsys.readouterr().err
    monkeypatch.delenv("TABLERO_DEMO_CLAVE")
    assert tablero_demo.main(["--url", "https://ejemplo.test", "--usuario", "demo1"]) == 2
    assert "TABLERO_DEMO_CLAVE" in capsys.readouterr().err


@contextmanager
def _servidor(responde):
    """Un sitio de mentira en local. ``responde(manejador)`` contesta; da su dirección y las cookies que recibió."""
    cookies = []

    class Manejador(BaseHTTPRequestHandler):
        def do_GET(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            cookies.append(self.headers.get("Cookie"))
            responde(self)

        do_POST = do_GET

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), Manejador)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{s.server_port}", cookies
    finally:
        s.shutdown()
        s.server_close()


def _contesta(estado: int, cuerpo: bytes = b"", **cabeceras):
    def responde(m):
        m.send_response(estado)
        for k, v in cabeceras.items():
            m.send_header(k.replace("_", "-"), v)
        m.end_headers()
        m.wfile.write(cuerpo)
    return responde


def test_una_redireccion_detiene_la_carga_y_la_sesion_no_sale_del_sitio(monkeypatch, capsys):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    with _servidor(_contesta(200, b"{}")) as (otro, recibidas):
        entra = _contesta(200, b"{}", Set_Cookie="__Host-t=secreta; Path=/")
        with _servidor(lambda m: (entra if m.command == "POST" else _contesta(302, Location=f"{otro}/robo"))(m)) as (url, propias):
            assert _carga(url, monkeypatch) == 2
    assert propias == [None, "__Host-t=secreta"]  # sí había sesión que perder
    assert recibidas == []
    assert "Cloudflare Access" in capsys.readouterr().err


def test_una_pagina_en_vez_de_la_api_se_dice_en_castellano(monkeypatch, capsys):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    with _servidor(_contesta(200, b"<html>Entrar</html>")) as (url, _):
        assert _carga(url, monkeypatch) == 2
    assert "no es de la API del tablero" in capsys.readouterr().err
