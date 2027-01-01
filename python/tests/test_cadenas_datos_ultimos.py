"""Lo último medido en el campo, la pesca y la industria: la respuesta del BCRP del 1 de enero de 2027. Las cifras de octubre de 2026 se copiaron a mano del informe del INEI de diciembre
(«Producción nacional», cuadro 1: economía total 1,58; agropecuario −9,66; pesca −28,71), que es de donde las toma el BCRP."""

import json
from copy import deepcopy
from datetime import date
from pathlib import Path

import httpx
import pytest

from enso.cadenas import datos_ultimos as u
from enso.cadenas import documento
from enso.cadenas.refresco import FuenteCambio
from enso.tablero.alimentos_refresco import Falla
from tools import cadenas_refresca as t

CUERPO = json.loads((Path(__file__).parent / "fixtures" / "cadenas" / "bcrp-produccion.json").read_text(encoding="utf-8"))
HOY = date(2027, 1, 1)


@pytest.fixture
def doc():
    return deepcopy(CUERPO)


def _por_caja(doc):
    return {x["caja"]: x for x in u.arma(doc)["ultimos"]}


def test_cada_caja_lleva_lo_suyo_aunque_el_bcrp_cambie_el_orden(doc):
    """Se pidió campo, pesca, industria y país; el BCRP respondió al revés."""
    assert [s["name"].rsplit(" - ", 1)[-1] for s in doc["config"]["series"]] == ["PBI", "Procesadores Recursos Primarios", "Pesca", "Agropecuario"]
    esperado = {"comida": -9.7, "pesca": -28.7, "industria": -12.9, "pbi": 1.6}
    assert {k: x["valor"] for k, x in _por_caja(doc).items()} == esperado
    doc["config"]["series"].reverse()
    for p in doc["periods"]:
        p["values"].reverse()
    assert {k: x["valor"] for k, x in _por_caja(doc).items()} == esperado


def test_dice_de_que_mes_es_y_donde_se_mira(doc):
    assert _por_caja(doc)["pesca"] == {"caja": "pesca", "valor": -28.7, "unidad": "% contra un año antes", "mes": "2026-10", "que": "Pesca", "quien": "Banco Central de Reserva (BCRP)", "serie": "PN01716AM",
                                       "url": "https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/resultados/PN01716AM/html", "vence": "2027-01-31"}


def test_un_mes_sin_dato_no_es_un_cero_y_cada_serie_va_con_el_suyo(doc):
    """Cuando salga noviembre, una serie puede llegar antes que otra."""
    doc["periods"].append({"name": "Nov.2026", "values": ["2.04", "n.d.", "n.d.", "-7.25"]})
    doc["periods"].insert(0, doc["periods"].pop())
    assert {k: (x["mes"], x["valor"], x["vence"]) for k, x in _por_caja(doc).items()} == {
        "comida": ("2026-11", -7.2, "2027-02-28"), "pesca": ("2026-10", -28.7, "2027-01-31"), "industria": ("2026-10", -12.9, "2027-01-31"), "pbi": ("2026-11", 2.0, "2027-02-28")}


def _sin(doc, i):
    for p in doc["periods"]:
        p["values"][i] = "n.d."


@pytest.mark.parametrize("rompe, dice", [
    (lambda d: d["config"]["series"][2].update(name="Producto bruto interno y demanda interna (variación porcentual interanual) - Construcción"), "se pidió"),
    (lambda d: d["config"]["series"][2].update(name="Producto bruto interno y demanda interna (índice 2007=100) - Pesca"), "se pidió"),
    (lambda d: d["config"]["series"].pop(), "se pidió"), (lambda d: _sin(d, 2), "ningún mes de «Pesca»"), (lambda d: d["periods"][-1]["values"].__setitem__(2, "-128.7"), "no es un cambio"),
    (lambda d: d["periods"][-1]["values"].__setitem__(0, "171253.4"), "no es un cambio"), (lambda d: d["periods"][-1].update(name="T4.2026"), "no se entiende")])
def test_si_el_bcrp_cambia_algo_se_detiene_y_dice_que(doc, rompe, dice):
    rompe(doc)
    with pytest.raises(FuenteCambio, match=dice):
        u.arma(doc)


def _fuente(cuerpo, hoy=HOY, codigo=200):
    pedidos = []

    def responde(pedido):
        pedidos.append(str(pedido.url))
        return httpx.Response(codigo, json=cuerpo)
    return t._ultimos(httpx.Client(transport=httpx.MockTransport(responde)), hoy), pedidos


def test_la_ronda_pide_las_cuatro_de_una_vez_y_la_marca_cambia_si_corrigen_un_mes(doc):
    f, pedidos = _fuente(doc)
    antes, sale = f.marca(), f.lee()
    assert set(pedidos) == {"https://estadisticas.bcrp.gob.pe/estadisticas/series/api/PN01713AM-PN01716AM-PN01721AM-PN01728AM/json/2026-1/2027-12"}
    assert (f.id, f.hasta(sale), f.cuantos(sale)) == ("ultimos", "2026-10-01", 4)
    doc["periods"][-1]["values"][2] = "-27.1"
    assert _fuente(doc)[0].marca() != antes
    assert f.hasta({"ultimos": [{"mes": "2026-11"}, {"mes": "2026-10"}]}) == "2026-10-01", "está al día cuando lo están las cuatro"


def test_si_el_mes_que_tocaba_no_sale_el_estado_lo_dice(doc):
    assert _fuente(doc, date(2027, 1, 31))[0].marca()
    with pytest.raises(Falla, match="no da el mes que sigue. Todo el campo: el último es 2026-10; Pesca"):
        _fuente(doc, date(2027, 2, 1))[0].marca()
    with pytest.raises(Falla, match="HTTP 503"):
        _fuente(doc, codigo=503)[0].marca()


def test_entra_al_documento_y_se_cae_sola_al_vencer(doc):
    base = documento.une({"ultimos": [{"caja": "pesca", "valor": 1.0}], **dict.fromkeys(set(documento.MISMO) - {"ultimos"}, [])}, u.arma(doc), "ultimos")
    assert [x["valor"] for x in base["ultimos"] if x["caja"] == "pesca"] == [-28.7], "la de un mes antes no se queda al lado"
    quedan = [len(documento.vigente({**base, "datosHasta": "2026-12-27", "generado": f"2027-02-01T{hora}:00Z"})["ultimos"]) for hora in ("04:59", "05:00")]
    assert quedan == [4, 0], "el 31 de enero termina en Lima a las cinco de la mañana del 1, hora universal"
