"""La copia nocturna de la API de interoperabilidad del SENAMHI (``enso.senamhi_copia``) y la clave que la abre.

Los cuerpos son los ejemplos de la guía oficial (``api-guia-20261223.json``) y, para los ríos, el ejemplo de
``/hydrological-warnings/active`` de la guía 1.4.0 (servicios.senamhi.gob.pe/api/management/catalog, 29-12-2026). La clave es
inventada."""

from __future__ import annotations

import json
import os
import stat

import httpx
import pytest

from conftest import FIX
from enso import reach, senamhi_copia as C
from enso.reach import Robots
from tools import collector_kit, collector_service as svc, peru_collector as pc, senamhi_clave as K

from test_relay import _peru_only

GUIA = json.loads((FIX.parent / "senamhi" / "api-guia-20261223.json").read_text(encoding="utf-8"))
CLAVE = "claveinventada0123456789"
API = "https://interoperabilidad.senamhi.gob.pe/api"
SOBRE = {"status": True, "message": None, "trace": None, "data": []}
RIOS = {**SOBRE, "data": [
    {"id": 70913, "number": 1787, "level": {"code": 2, "name": "Moderada"}, "station": {"code": "47E2E456"}},
    {"id": 70914, "number": 1788, "level": {"code": 3, "name": "Fuerte"}, "station": {"code": "240111"}}]}


@pytest.fixture(autouse=True)
def _sin_esperas(monkeypatch):
    """``Robots.pace`` espera de verdad un segundo entre pedidos."""
    monkeypatch.setattr(reach.time, "sleep", lambda s: None)


def _servidor(cambios: dict | None = None, robots: str = ""):
    """La API de la guía. Sin la cabecera, y sin robots.txt, contesta como la de verdad (29-12-2026)."""
    pedidos: list[httpx.Request] = []
    cuerpos = {"/weather-warnings/active": GUIA["ww-active"], "/weather-warnings/issued": GUIA["ww-issued"],
               "/hydrological-warnings/active": RIOS, **(cambios or {})}

    def responde(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            assert "apikey" not in req.headers
            return httpx.Response(200, text=robots) if robots else httpx.Response(404, json={"error_msg": "404 Route Not Found"})
        pedidos.append(req)
        if req.headers.get("apikey") != CLAVE:
            return httpx.Response(401, json={"message": "Missing API key in request"})
        r = cuerpos.get(str(req.url).removeprefix(API), SOBRE)
        return r if isinstance(r, httpx.Response) else httpx.Response(200, json=r)
    return httpx.Client(transport=httpx.MockTransport(responde), follow_redirects=True), pedidos


def _copia(cambios=None, clave=CLAVE, **kw):
    cliente, pedidos = _servidor(cambios)
    return C.copia(cliente, Robots(cliente), clave, espera=lambda s: None, **kw), [str(p.url).removeprefix(API) for p in pedidos]


@pytest.mark.parametrize("clave", ["", "  ", None])
def test_sin_clave_no_se_pide_nada(clave):
    assert _copia(clave=clave) == ([], [])


def test_con_clave_guarda_cada_ruta_y_el_detalle_de_cada_rio_en_aviso():
    got, pedidos = _copia()
    assert pedidos == ["/weather-warnings/active", "/weather-warnings/issued", "/hydrological-warnings/active",
                       "/hydrological-warnings?days=2", "/short-term-warnings/active", "/short-term-warnings/issued",
                       "/variables/LLUVIA/stations", "/climate-forecasts/scales",
                       "/hydrological-warnings/70913", "/hydrological-warnings/70914"]
    assert all(r["class"] == "ok" and r["status"] == 200 and r["body"] for r in got)
    assert json.loads(got[0]["body"]) == GUIA["ww-active"]


@pytest.mark.parametrize("codigo", [401, 403, 429])
def test_si_la_cuenta_no_tiene_paso_no_se_gastan_mas_consultas_ni_se_guarda_la_respuesta(codigo):
    """El 403 de la guía («IP de origen no autorizada») puede traer la dirección del equipo, y ``data-peru`` es pública."""
    negada = httpx.Response(codigo, json={"message": "IP de origen no autorizada: 203.0.113.7"})
    got, pedidos = _copia({"/weather-warnings/active": negada})
    assert pedidos == ["/weather-warnings/active"]
    assert got[0]["status"] == codigo and got[0]["body"] == b"" and "203.0.113.7" not in str(got)


def test_un_error_del_servicio_no_impide_leer_lo_demas():
    got, pedidos = _copia({"/weather-warnings/issued": httpx.Response(500, json={"status": False})})
    assert len(pedidos) == 10 and [r["url"].removeprefix(API) for r in got if not r["body"]] == ["/weather-warnings/issued"]


def test_la_clave_no_viaja_a_otro_servidor():
    otro = httpx.Response(302, headers={"location": "https://otro.example/x"})
    cliente, pedidos = _servidor({"/weather-warnings/active": otro})
    got = C.copia(cliente, Robots(cliente), CLAVE, espera=lambda s: None)
    assert {p.url.host for p in pedidos} == {"interoperabilidad.senamhi.gob.pe"} and got[0]["body"] == b""


@pytest.mark.parametrize("location", ["https:a.example/y", "https://xn--zz.example/y"])
def test_un_location_que_httpx_no_puede_armar_no_corta_la_corrida(location):
    """Los dos casos de ``test_a_location_httpx_cannot_build_is_a_server_error``: no son ``httpx.HTTPError``."""
    got, pedidos = _copia({"/weather-warnings/active": httpx.Response(302, headers={"location": location})})
    assert got[0]["error"] == "RemoteProtocolError" and got[0]["body"] == b"" and len(pedidos) == 10


def test_espera_lo_que_pide_el_servidor_y_una_verificacion_lo_detiene(monkeypatch):
    esperas: list[float] = []
    monkeypatch.setattr(reach.time, "sleep", esperas.append)
    cliente, _ = _servidor(robots="User-agent: *\nCrawl-delay: 4\n")
    C.copia(cliente, Robots(cliente), CLAVE, espera=lambda s: None)
    assert max(esperas) > 3
    cliente, pedidos = _servidor(robots="<html><title>Just a moment...</title><script src='/cdn-cgi/challenge-platform/x'></script></html>")
    got = C.copia(cliente, Robots(cliente), CLAVE, espera=lambda s: None)
    assert pedidos == [] and got and not any(r["body"] for r in got)


@pytest.mark.parametrize("cuerpo", [{**SOBRE, "message": f"cuenta {CLAVE}"}, {"status": False, "data": None}, {"status": True}])
def test_no_se_guarda_lo_que_repite_la_clave_ni_lo_que_no_es_el_sobre(cuerpo):
    got, _ = _copia({"/weather-warnings/active": cuerpo})
    assert got[0]["body"] == b"" and got[0]["class"] == "parse_error" and CLAVE not in str(got)


def test_no_pasa_de_una_consulta_por_segundo_ni_de_cuarenta_rios():
    rios = {**SOBRE, "data": [{"id": n} for n in range(300)]}
    pausas: list[float] = []
    cliente, pedidos = _servidor({"/hydrological-warnings/active": rios})
    C.copia(cliente, Robots(cliente), CLAVE, espera=pausas.append)
    assert len(pedidos) == len(pausas) == 48 and min(pausas) >= 1.0


def test_se_detiene_al_acabarse_el_plazo_y_con_el_servidor_caido():
    assert _copia(queda=lambda: 0.0)[1] == []

    def caido(req):
        raise httpx.ConnectTimeout("x", request=req)
    cliente = httpx.Client(transport=httpx.MockTransport(caido))
    got = C.copia(cliente, Robots(cliente), CLAVE, espera=lambda s: None)
    assert [(r["status"], r["error"]) for r in got] == [(None, "ConnectTimeout")] * 2


@pytest.fixture
def recolector(tmp_path, monkeypatch):
    """El recolector entero con la red del Perú de las demás pruebas y la API del SENAMHI."""
    real, (api, _) = httpx.Client, _servidor()

    def red(req):
        return api._transport.handle_request(req) if req.url.host == "interoperabilidad.senamhi.gob.pe" else _peru_only(req)
    monkeypatch.setattr(pc.httpx, "Client", lambda **kw: real(**{**kw, "transport": httpx.MockTransport(red)}))
    monkeypatch.setattr(pc.time, "sleep", lambda s: None)
    monkeypatch.setenv("ENSO_REGISTRY_FILE", str(tmp_path / "sin-registro.json"))
    monkeypatch.setenv("ENSO_PERU_PROBES", "0")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("SENAMHI_API_KEY", raising=False)
    return tmp_path


def test_el_recolector_sube_las_respuestas_y_nunca_la_clave(recolector, monkeypatch, capsys):
    monkeypatch.setenv("SENAMHI_API_KEY", CLAVE)
    idx = pc.collect(recolector / "snap")
    assert idx["summary"]["senamhi-api"] == "10/10"
    publicado = b"".join(p.read_bytes() for p in (recolector / "snap").rglob("*") if p.is_file())
    assert CLAVE.encode() not in publicado and CLAVE not in capsys.readouterr().out
    guardado = next(e for e in idx["entries"] if e["url"] == API + "/hydrological-warnings/active")
    assert json.loads((recolector / "snap" / guardado["file"]).read_text(encoding="utf-8")) == RIOS


def test_el_recolector_sin_clave_queda_como_antes(recolector):
    idx = pc.collect(recolector / "snap")
    assert "senamhi-api" not in idx["summary"] and not [e for e in idx["entries"] if "interoperabilidad" in e["url"]]


def test_el_registro_del_equipo_tapa_la_clave(tmp_path, monkeypatch):
    monkeypatch.setenv("SENAMHI_API_KEY", CLAVE)
    with svc.logging_to_file(tmp_path) as path:
        print(f"apikey: {CLAVE}")
    assert CLAVE not in path.read_text(encoding="utf-8")


def _guarda_con(monkeypatch, tmp_path, cambios=None, clave=CLAVE):
    cliente, pedidos = _servidor(cambios)
    env = tmp_path / ".env"
    env.write_text("GITHUB_TOKEN=abc\nSENAMHI_API_KEY=vieja\nENSO_COLLECT_AT=21:00\n", encoding="utf-8")
    monkeypatch.setattr(K, "paths", lambda: {"env": env})
    monkeypatch.setattr(K.getpass, "getpass", lambda texto: clave)
    monkeypatch.setattr(K.httpx, "Client", lambda **kw: cliente)
    return K.main([]), env, pedidos


def test_la_clave_se_guarda_solo_si_el_senamhi_la_acepta(monkeypatch, tmp_path, capsys):
    codigo, env, pedidos = _guarda_con(monkeypatch, tmp_path)
    assert codigo == 0 and len(pedidos) == 1
    assert svc.read_env_file(env) == {"GITHUB_TOKEN": "abc", "ENSO_COLLECT_AT": "21:00", "SENAMHI_API_KEY": CLAVE}
    assert CLAVE not in capsys.readouterr().out
    if os.name != "nt":
        assert stat.S_IMODE(env.stat().st_mode) == 0o600


def test_con_la_direccion_sin_registrar_dice_que_pedir_y_no_toca_el_archivo(monkeypatch, tmp_path, capsys):
    codigo, env, _ = _guarda_con(monkeypatch, tmp_path, {"/weather-warnings/active": httpx.Response(403, json={})})
    assert codigo == 1 and svc.read_env_file(env)["SENAMHI_API_KEY"] == "vieja"
    assert "dirección de internet de este equipo no está registrada" in capsys.readouterr().out


def test_quitar_la_clave_deja_lo_demas(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text(f"GITHUB_TOKEN=abc\nSENAMHI_API_KEY={CLAVE}\n", encoding="utf-8")
    monkeypatch.setattr(K, "paths", lambda: {"env": env})
    assert K.main(["--quitar"]) == 0 and svc.read_env_file(env) == {"GITHUB_TOKEN": "abc"}


def test_el_kit_lleva_el_programa_de_la_clave():
    assert "python/tools/senamhi_clave.py" in collector_kit.kit_files()
