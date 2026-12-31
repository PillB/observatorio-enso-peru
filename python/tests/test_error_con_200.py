"""Un mensaje de error con HTTP 200 no es un dato: no se guarda ni tapa la copia buena (``enso.error_con_200``).

El 29 de diciembre de 2026 las cinco capas del GEOSINPAD respondieron 200 con un error, y el recolector del Perú las dio por buenas."""

from __future__ import annotations

import json
import subprocess
import time

import httpx
import pytest
from test_relay import _branch_file, _collect, _no_backoff, _no_registry, _peru_only  # noqa: F401 (fijaciones)

from enso import error_con_200, registry, senamhi_copia
from enso.reach import judge
from tools import peru_collector as pc
from tools import probe_sources

ARCGIS = b'{"error":{"code":400,"extendedCode":-2147467261,"message":"Unable to complete operation.","details":[]}}'
OGC = (b'<?xml version="1.0" encoding="UTF-8"?><!-- aviso --><ServiceExceptionReport version="1.2.0" xmlns="http://www.opengis.net/ogc">'
       b'<ServiceException code="InvalidParameterValue" locator="typeName"><![CDATA[\n Feature type unknown ]]></ServiceException>'
       b'</ServiceExceptionReport>')
OWS = (b'<ows:ExceptionReport xmlns:ows="http://www.opengis.net/ows/1.1"><ows:Exception exceptionCode="NoApplicableCode">'
       b'<ows:ExceptionText>java.lang.OutOfMemoryError</ows:ExceptionText></ows:Exception></ows:ExceptionReport>')
CAPA = b'{"type":"FeatureCollection","totalFeatures":1,"features":[{"type":"Feature","properties":{"NIVEL":"NARANJA"}}]}'
VACIA = b'{"type":"FeatureCollection","totalFeatures":0,"features":[]}'
GEOSINPAD = "https://geosinpad.indeci.gob.pe/indeci/rest/services/SENAMHI/MapServer/5/query?where=1%3D1&f=geojson"
REGISTRO = {"schema": "enso-source-registry/1", "generated_at": "2026-12-30T00:00:00+00:00", "sources": [
    {"id": "lluvias", "group": "senamhi", "url": GEOSINPAD, "expect": "json", "channels": ["peru-server"]}]}


@pytest.mark.parametrize("cuerpo, dice", [
    (ARCGIS, "400: Unable to complete operation."),
    (b'{"status":"error","messages":["Could not access any server machines."],"code":500}', "500: Could not access any server machines."),
    (b'{"version":"1.0.0","exceptions":[{"code":"noApplicableCode","text":"Unknown layer"}]}', "Unknown layer"),
    (b'{"draw":1,"data":[],"error":"SQLSTATE[HY000]"}', "SQLSTATE[HY000]"),
    (b'{"status":false,"message":"Sin servicio","data":null}', "Sin servicio"),
    (b'{"success":false,"error":{"__type":"Not Found Error"}}', "sin explicar"),
    (b'{"error":{}, "success":false}', "sin explicar"),
    (OGC, "Feature type unknown"), (OWS, "java.lang.OutOfMemoryError")])
def test_un_error_con_200_no_sirve_y_se_dice_cual_es(cuerpo, dice):
    for espera in ("json", "text", None):
        clase, _, motivo = judge(200, cuerpo, "", espera)
        assert clase == "empty" and motivo.startswith("el servidor respondió un error con HTTP 200: ") and dice in motivo


@pytest.mark.parametrize("cuerpo, espera", [
    (CAPA, "json"), (VACIA, "json"), (b"[]", "json"), (b'{"error":null,"features":[]}', "json"), (b'{"error":false,"data":[]}', "json"),
    (b'{"status":true,"message":"","data":[]}', "json"), (b'{"status":0,"data":[]}', None), (b"\xef\xbb\xbf" + VACIA, None),
    (b'{"features":[{"properties":{"error":"en un campo"}}]}', "json"),
    (b'<wfs:WFS_Capabilities><Exception><Format/></Exception></wfs:WFS_Capabilities>\n<!-- fin -->', "text"), (b"<capa/>", "text")])
def test_una_capa_sin_avisos_es_un_dato_y_se_guarda(cuerpo, espera):
    assert judge(200, cuerpo, "", espera)[0] == "ok"


@pytest.mark.parametrize("cuerpo, espera, motivo", [
    (CAPA[:-20], "json", "JSON inválido"), (CAPA[:-20], None, "JSON inválido"), (CAPA[:60] + OGC, None, "JSON inválido"),
    (b"<xsd:schema><xsd:import/>", "text", "XML cortado: falta el final")])
def test_un_cuerpo_cortado_no_sirve(cuerpo, espera, motivo):
    assert judge(200, cuerpo, "", espera)[::2] == ("empty", motivo)


def test_el_mensaje_del_servidor_se_publica_corto_y_sin_etiquetas():
    largo = json.dumps({"error": {"message": "<b>mal</b>\n" + "x" * 900}}).encode()
    motivo = judge(200, largo, "", "json")[2]
    assert "<" not in motivo and "\n" not in motivo and "mal x" in motivo and len(motivo) < 200


def test_un_xml_lleno_de_instrucciones_no_deja_colgada_la_corrida():
    antes = time.monotonic()
    judge(200, b"<?a?><!-- b -->" * 500, "", "text")
    assert time.monotonic() - antes < 2


NIVELES = 200_000


@pytest.mark.parametrize("cuerpo", [b"[" * NIVELES, b"[" * NIVELES + b"]" * NIVELES, b'{"items":' * NIVELES, b'{"error":' + b"[" * NIVELES],
                         ids=["cortado", "entero", "objetos", "dentro del error"])
def test_miles_de_niveles_no_detienen_la_corrida(cuerpo):
    for espera in ("json", "feed", None):
        clase, _, motivo = judge(200, cuerpo, "application/json", espera)
        assert clase == "empty" and motivo
    assert judge(200, cuerpo, "", "text")[0] == "ok"  # donde se espera texto puede llegar un JSON por línea (T984)
    assert pc.feature_counts(cuerpo) == {}
    with pytest.raises(ValueError):
        senamhi_copia._datos(cuerpo)


@pytest.mark.parametrize("niveles", [50, 900, 3000])
def test_un_error_muy_anidado_que_si_se_puede_leer_tampoco(niveles):
    dentro = b"[" * niveles + b"]" * niveles
    for cuerpo in (b'{"error":' + dentro + b"}", b'{"error":{"code":' + dentro + b',"message":' + dentro + b"}}"):
        assert judge(200, cuerpo, "", "json")[0] == "empty"


def _noche(tmp_path, monkeypatch, nombre: str, cuerpo: bytes) -> dict:
    """Una corrida entera, subida a la rama: el GEOSINPAD y el GeoServer del SENAMHI responden ``cuerpo`` con un 200."""
    def peru(req):
        if str(req.url) in (GEOSINPAD, pc.IDESEP_FEATURES):
            return httpx.Response(200, content=cuerpo, headers={"content-type": "application/json"})
        return _peru_only(req)

    idx = _collect(tmp_path, monkeypatch, peru, REGISTRO, name=nombre)
    (tmp_path / nombre / pc.HEARTBEAT).write_text(json.dumps(pc.heartbeat(idx, "ok")), encoding="utf-8")
    pc.push(tmp_path / nombre, "tok")
    return idx


@pytest.fixture
def rama(tmp_path, monkeypatch):
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    monkeypatch.setenv("ENSO_RELAY_REMOTE", str(bare))
    return bare


def _capas(rama) -> dict[str, dict]:
    return {e["url"]: e for e in json.loads(_branch_file(rama, "index.json"))["entries"] if e["url"] in (GEOSINPAD, pc.IDESEP_FEATURES)}


MALOS = [(ARCGIS, "Unable to complete operation."), (OGC, "Feature type unknown"), (CAPA[:-20], "JSON inválido")]


@pytest.mark.parametrize("malo, dice", MALOS)
def test_una_noche_de_errores_deja_la_copia_buena_con_su_fecha(tmp_path, monkeypatch, rama, malo, dice):
    buena = {e["url"]: e["fetched_at"] for e in _noche(tmp_path, monkeypatch, "noche1", CAPA)["entries"]}
    _noche(tmp_path, monkeypatch, "noche2", malo)
    capas = _capas(rama)
    assert len(capas) == 2
    for url, e in capas.items():
        assert (e["carried"], e["fetched_at"], _branch_file(rama, e["file"])) == (True, buena[url], CAPA)
        assert e["last_attempt"]["class"] == "empty" and dice in e["last_attempt"]["error"]


@pytest.mark.parametrize("malo, dice", MALOS)
def test_el_latido_dice_cual_fallo_y_por_que_y_no_cuenta_como_respuesta(tmp_path, monkeypatch, rama, malo, dice):
    _noche(tmp_path, monkeypatch, "noche1", malo)
    fallas = {f["url"]: f.get("error", "") for f in json.loads(_branch_file(rama, pc.HEARTBEAT))["failures"]}
    medido = probe_sources.from_peru_index(json.loads(_branch_file(rama, "index.json")))
    for url in (GEOSINPAD, pc.IDESEP_FEATURES):
        assert dice in fallas[url]
        assert medido[url]["class"] == "empty" and "empty" in registry.CLASSES


def test_una_capa_que_se_queda_sin_avisos_si_reemplaza_a_la_anterior(tmp_path, monkeypatch, rama):
    _noche(tmp_path, monkeypatch, "noche1", CAPA)
    _noche(tmp_path, monkeypatch, "noche2", VACIA)
    for e in _capas(rama).values():
        assert not e.get("carried") and e["features"] == 0 and _branch_file(rama, e["file"]) == VACIA


def test_un_error_que_guardo_un_equipo_sin_actualizar_no_se_conserva_como_copia_buena(tmp_path, monkeypatch, rama):
    with monkeypatch.context() as antes:  # el programa de antes: nada le parecía un error
        antes.setattr(error_con_200, "lee", lambda cuerpo, formato: ("", ""))
        _noche(tmp_path, antes, "noche1", ARCGIS)
    assert all(_branch_file(rama, e["file"]) == ARCGIS for e in _capas(rama).values())
    _noche(tmp_path, monkeypatch, "noche2", ARCGIS)
    assert all("file" not in e and not e.get("carried") for e in _capas(rama).values())
