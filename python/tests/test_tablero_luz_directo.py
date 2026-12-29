"""Los cortes de luz pedidos a OSINERGMIN. La respuesta es un recorte de la del 28 de diciembre de 2026: cuatro cortes en nueve filas."""

import csv
import io
import json
from types import SimpleNamespace

import httpx
import pytest

from enso.tablero import ext_luz, ext_luz_directo, externo
from enso.fetch import FetchError
from enso.tablero.ext_base import FuenteCaida
from tests.test_tablero_externo import FIXTURES, contexto

CUERPO = (FIXTURES / "osinergmin.json").read_bytes()


def _filas(cuerpo: bytes = CUERPO) -> dict:
    return {f["registro"]: f for f in csv.DictReader(io.StringIO(ext_luz_directo.a_csv(cuerpo).decode()))}


def _con(**cambio) -> bytes:
    d = json.loads(CUERPO)
    d["d"][0].update(cambio)
    return json.dumps(d).encode()


def _cliente(estado: int = 200, cuerpo: bytes = CUERPO):
    def responde(pedido: httpx.Request) -> httpx.Response:
        assert json.loads(pedido.content) == {"numRegistros": 30, "pIDEmpresa": "000"}
        return httpx.Response(estado, content=cuerpo)
    return SimpleNamespace(client=httpx.Client(transport=httpx.MockTransport(responde)), deadline=None, max_seconds=30,
                           get=lambda urls, archive: SimpleNamespace(body=f"respaldo de {urls[0]}".encode()))


def test_una_fila_por_corte_con_todos_sus_lugares():
    filas = _filas()
    assert len(filas) == 4
    varios = filas["20266312"]
    assert (varios["ubigeos"], varios["usuarios"]) == ("010701; 010702", "14386"), "los usuarios son del corte entero: no se suman"
    assert (varios["inicio"], varios["fin"], varios["causa"]) == ("2026-12-27 13:50:00", "2026-12-27 14:00:00", "Otros suministradores")
    assert (filas["20266313"]["fin"], filas["20266313"]["lugares"]) == ("", "OLMOS")


def test_el_mismo_corte_anotado_dos_veces_cuenta_una():
    filas = _filas()
    assert (filas["20266063"]["repetido_de"], filas["20266062"]["repetido_de"]) == ("20266062", "")


def test_de_dos_repetidos_vale_el_que_trae_la_hora_de_fin():
    d = json.loads(CUERPO)
    for f in d["d"]:
        if f["Reg_cod"] == "20266062":
            f["Fec_fin"] = " "
        if f["Reg_cod"] == "20266063":
            f["Fec_fin"] = "20/12/2026 19:00:00"
    filas = _filas(json.dumps(d).encode())
    assert (filas["20266062"]["repetido_de"], filas["20266063"]["repetido_de"]) == ("20266063", "")


@pytest.mark.parametrize("cuerpo, dice", [
    (b"<html>", "no son cortes"), (b'{"d":[]}', "ningún corte"), (_con(Mot_motivo="SABOTAJE"), "valor nuevo en Mot_motivo"),
    (_con(Mot_causa="SOLAR"), "valor nuevo en Mot_causa"), (_con(Fec_ini="2026-12-28"), "formato de Fec_ini"), (_con(Sis_ubigeo="990101"), "ubigeo"), (_con(Sis_ubigeo="149901"), "ubigeo"),
    (_con(Afec_usuarios="5,000"), "no se lee"), (json.dumps({"d": [{"Reg_cod": "1"}]}).encode(), "ya no trae")])
def test_lo_que_cambia_de_forma_no_pasa_callado(cuerpo, dice):
    with pytest.raises(FuenteCaida, match=dice):
        ext_luz_directo.a_csv(cuerpo)


def test_un_ubigeo_que_solo_dice_el_departamento_vale():
    assert "140000" in " ".join(f["ubigeos"] for f in _filas(_con(Sis_ubigeo="140000")).values())


def test_primero_la_fuente_y_si_falla_el_archivo_del_flujo():
    assert ext_luz_directo.dialogo(_cliente(), ext_luz.CSV) == ext_luz_directo.a_csv(CUERPO)
    for caido, porque in ((_cliente(503), "HTTP 503"), (_cliente(200, _con(Mot_causa="SOLAR\nX")), "valor nuevo en Mot_causa")):
        tabla, avisos = ext_luz_directo.separa(ext_luz_directo.dialogo(caido, ext_luz.CSV))
        assert tabla == f"respaldo de {ext_luz.CSV}".encode()
        assert [c for c, _ in avisos] == ["tablero-luz-por-copia"] and porque in avisos[0][1]
    assert externo.DIALOGOS[ext_luz.CLAVE] is ext_luz_directo.dialogo


def test_el_pedido_no_gasta_el_tiempo_de_las_demas_fuentes():
    plazos, cliente = [], _cliente()
    cliente.client = httpx.Client(transport=httpx.MockTransport(lambda p: plazos.append(p.extensions["timeout"]["connect"]) or httpx.Response(200, content=CUERPO)))
    cliente.max_seconds = 90
    ext_luz_directo.dialogo(cliente, "x")
    assert len(plazos) == 1 and round(plazos[0], 6) <= 20


def test_si_tampoco_hay_copia_dice_por_que_fallo_la_fuente():
    def sin_copia(urls, archive):
        raise FetchError(urls[0], [])
    cliente = _cliente(503)
    cliente.get = sin_copia
    with pytest.raises(FuenteCaida, match="tampoco") as cae:
        ext_luz_directo.dialogo(cliente, ext_luz.CSV)
    assert "HTTP 503" in cae.value.tecnico


@pytest.mark.parametrize("cuerpo, codigos", [(b"", []), (b"# por copia: no respondi\xc3\xb3 (HTTP 503)\n", ["tablero-luz-por-copia"])])
def test_el_reporte_de_la_corrida_dice_que_se_uso_la_copia(cuerpo, codigos):
    ctx = contexto("2026-12-29T00:00:00Z", estado={})
    ctx.pedir = lambda clave, url: cuerpo + ext_luz_directo.a_csv(CUERPO)
    lectura = ext_luz.cortes_de_luz(ctx)
    assert [c for c, _ in lectura.avisos] == codigos and lectura.indicadores[0]["valor"] == 1


def test_el_lector_de_siempre_entiende_esta_tabla():
    cortes, ultimo = ext_luz.tabla(ext_luz_directo.a_csv(CUERPO))
    assert len(cortes) == 3 and ultimo.isoformat() == "2026-12-28T20:12:18+00:00"
