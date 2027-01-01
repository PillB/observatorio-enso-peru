"""Lo último medido en el campo, la pesca y la industria, en la copia del BCRP: su respuesta del 1 de enero de 2027. Lo que se espera se copió a mano del informe del INEI de diciembre
(«Producción nacional», cuadro 1, octubre y los doce meses: economía total 1,58 y 2,99; agropecuario −9,66 y 0,06; pesca −28,71 y −23,67), que es de donde lo toma el BCRP. Lo de la
industria, −5,2, lo sacó aparte Validación."""

import json
from copy import deepcopy
from datetime import date
from pathlib import Path

import httpx
import pytest

pytest.importorskip("numpy")

from enso.cadenas import datos_ultimos as u  # noqa: E402
from enso.cadenas import documento  # noqa: E402
from enso.cadenas.refresco import FuenteCambio  # noqa: E402
from enso.tablero.alimentos_refresco import Falla  # noqa: E402
from enso.tablero.ext_base import FuenteCaida  # noqa: E402
from tools import cadenas_refresca as t  # noqa: E402

CUERPO = json.loads((Path(__file__).parent / "fixtures" / "cadenas" / "bcrp-produccion.json").read_text(encoding="utf-8"))
HOY, TODAS = date(2027, 1, 1), [*u.CAJAS]
ESPERADO = {"comida": (0.1, -9.7), "pesca": (-23.7, -28.7), "industria": (-5.2, -12.9), "pbi": (3.0, 1.6)}
#: En qué lugar respondió el BCRP cada una: el cambio de cada mes y el índice.
PESCA, INDICE_PESCA = 2, 6


@pytest.fixture
def doc():
    return deepcopy(CUERPO)


def _por_caja(doc):
    return {x["caja"]: x for x in u.arma(doc)["ultimos"]}


def _cifras(doc):
    return {k: (x["valor"], x["delMes"]) for k, x in _por_caja(doc).items()}


def test_cada_caja_lleva_lo_suyo_aunque_el_bcrp_cambie_el_orden(doc):
    """Se pidió campo, pesca, industria y país, primero el índice; el BCRP respondió al revés."""
    assert [s["name"].rsplit(" - ", 1)[-1] for s in doc["config"]["series"]] == ["PBI", "Procesadores Recursos Primarios", "Pesca", "Agropecuario"] * 2
    assert _cifras(doc) == ESPERADO
    doc["config"]["series"].reverse()
    for p in doc["periods"]:
        p["values"].reverse()
    assert _cifras(doc) == ESPERADO


def test_dice_de_cuando_es_cada_cifra_y_donde_se_mira(doc):
    assert _por_caja(doc)["pesca"] == {
        "caja": "pesca", "valor": -23.7, "unidad": "% en doce meses, contra los doce anteriores", "mes": "2026-10", "delMes": -28.7, "que": "La pesca",
        "dice": "En los doce meses hasta octubre de 2026, la pesca produjo 23,7 % menos que en los doce anteriores. En octubre solo, 28,7 % menos que un año antes.",
        "quien": "Banco Central de Reserva (BCRP)", "serie": "PN01758AM", "url": "https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/resultados/PN01758AM/html", "vence": "2027-01-31"}


@pytest.mark.parametrize("valor, dice", [(0.06, "casi lo mismo que"), (-0.449, "casi lo mismo que"), (-0.46, "0,5 % menos que"), (0.5, "0,5 % más que"), (12.96, "13,0 % más que")])
def test_menos_de_medio_punto_no_es_un_cambio(valor, dice):
    assert u.cuanto(valor) == dice


# --- El mes que llega y el que falta ------------------------------------------------------------------------------------------

def _sigue(doc, **cambios):
    """Noviembre, con ese cambio contra un año antes en cada una, y su índice. Lo que no se da no llegó."""
    series = [s["name"] for s in doc["config"]["series"]]
    antes = next(p["values"] for p in doc["periods"] if p["name"] == "Nov.2025")
    suyo = {c.nombre: cambios.get(k) for k, c in u.CAJAS.items()}
    llega = {g + " - " + n: (v if g == u.CAMBIO else float(antes[series.index(f"{u.INDICE} - {n}")]) * (1 + v / 100)) for n, v in suyo.items() if v is not None for g in (u.CAMBIO, u.INDICE)}
    doc["periods"].insert(0, {"name": "Nov.2026", "values": [str(llega.get(s, u.SIN_DATO)) for s in series]})


def test_un_mes_sin_dato_no_es_un_cero_y_cada_serie_va_con_el_suyo(doc):
    """Cuando salga noviembre, una serie puede llegar antes que otra. Los doce meses se corren con él."""
    _sigue(doc, comida=-7.25, pbi=2.04)
    assert {k: (x["mes"], x["delMes"], x["vence"]) for k, x in _por_caja(doc).items()} == {
        "comida": ("2026-11", -7.2, "2027-02-28"), "pesca": ("2026-10", -28.7, "2027-01-31"), "industria": ("2026-10", -12.9, "2027-01-31"), "pbi": ("2026-11", 2.0, "2027-02-28")}
    assert _cifras(doc)["comida"][0] == -0.5 and _cifras(doc)["pesca"] == ESPERADO["pesca"]


def test_si_llega_el_indice_y_no_su_cambio_se_espera_al_mes_completo(doc):
    _sigue(doc, pesca=3.0)
    doc["periods"][0]["values"][PESCA] = u.SIN_DATO
    assert _por_caja(doc)["pesca"]["mes"] == "2026-10"


def _vacia(doc, i, cuales=None):
    for p in doc["periods"]:
        if cuales is None or p["name"] in cuales:
            p["values"][i] = u.SIN_DATO


def _pone(d, mes, i, valor):
    next(p for p in d["periods"] if p["name"] == mes)["values"][i] = valor


@pytest.mark.parametrize("rompe, dice", [
    (lambda d: d["config"]["series"][PESCA].update(name=f"{u.CAMBIO} - Construcción"), "se pidió"),
    (lambda d: d["config"]["series"][PESCA].update(name="Producto bruto interno y demanda interna (variación acumulada) - Pesca"), "se pidió"),
    (lambda d: d["config"]["series"].pop(), "se pidió"), (lambda d: _vacia(d, PESCA), "ningún mes de «Pesca»"), (lambda d: _vacia(d, INDICE_PESCA), "ningún mes de «Pesca»"),
    (lambda d: _vacia(d, INDICE_PESCA, ["Ene.2026", "Mar.2026"]), r"«Pesca» \(PN01758AM\) le falta 2026-01, 2026-03$"), (lambda d: _vacia(d, INDICE_PESCA, ["Nov.2024"]), "le falta 2024-11$"),
    (lambda d: _pone(d, "Oct.2026", PESCA, "-28.8"), "da -28.8 en «Pesca» de 2026-10 .* da -28.7$"), (lambda d: _pone(d, "Ene.2026", INDICE_PESCA, "9.1"), "en «Pesca» de 2026-01"),
    (lambda d: d["periods"][-1].update(name="T4.2026"), "no se entiende")])
def test_si_el_bcrp_cambia_algo_se_detiene_y_dice_que(doc, rompe, dice):
    rompe(doc)
    with pytest.raises(FuenteCambio, match=dice):
        u.arma(doc)


# --- La ronda -----------------------------------------------------------------------------------------------------------------

def _solo(doc, *cuales):
    """Como responde el BCRP si se le piden menos."""
    sirven = [i for i, s in enumerate(doc["config"]["series"]) if s["name"].split(" - ", 1)[1] in {u.CAJAS[k].nombre for k in cuales}]
    return {"config": {"series": [doc["config"]["series"][i] for i in sirven]}, "periods": [{"name": p["name"], "values": [p["values"][i] for i in sirven]} for p in doc["periods"]]}


def _red(cuerpo, codigo=200):
    pedidos = []

    def responde(pedido):
        pedidos.append(str(pedido.url))
        return httpx.Response(codigo, json=cuerpo)
    return httpx.Client(transport=httpx.MockTransport(responde)), pedidos


def test_la_industria_sale_sola_del_banco_y_pide_solo_lo_suyo(doc):
    """El INEI no publica sus doce meses. Se piden treinta meses antes: los veinticuatro que hacen falta, aunque el último sea de hace cuatro. Y una sola vez en cada ronda: el 1 de enero de
    2027, al segundo pedido igual el BCRP respondió con su revisión contra programas."""
    red, pedidos = _red(_solo(doc, "industria"))
    f = t._industria(red, HOY)
    assert f.marca()
    sale = f.lee()
    assert pedidos == ["https://estadisticas.bcrp.gob.pe/estadisticas/series/api/PN01763AM-PN01721AM/json/2024-7/2027-12"]
    assert [(x["caja"], x["valor"]) for x in sale["ultimos"]] == [("industria", -5.2)] and (f.id, f.hasta(sale)) == ("ultimos-industria", "2026-10-01")


def test_la_marca_cambia_cuando_cambia_lo_que_se_lee(doc):
    antes = t._industria(_red(_solo(doc, "industria"))[0], HOY).marca()
    assert antes == t._industria(_red(_solo(doc, "industria"))[0], HOY).marca()
    _sigue(doc, industria=4.0)
    assert antes != t._industria(_red(_solo(doc, "industria"))[0], HOY).marca()


def test_si_el_mes_que_tocaba_no_sale_lo_dice(doc):
    assert t._del_banco(_red(doc)[0], date(2027, 1, 31), TODAS)
    with pytest.raises(FuenteCaida, match="no da el mes que sigue") as e:
        t._del_banco(_red(doc)[0], date(2027, 2, 1), TODAS)
    assert e.value.tecnico.startswith("Todo el campo: el último es 2026-10; La pesca")
    with pytest.raises(Falla, match="HTTP 503"):
        t._del_banco(_red(doc, 503)[0], HOY, TODAS)


def test_esta_al_dia_cuando_lo_estan_todas():
    assert t._desde_cuando({"ultimos": [{"mes": "2026-11"}, {"mes": "2026-10"}]}) == "2026-10-01"


def test_entra_al_documento_y_se_cae_sola_al_vencer(doc):
    base = documento.une({"ultimos": [{"caja": "pesca", "valor": 1.0}], **dict.fromkeys(set(documento.MISMO) - {"ultimos"}, [])}, u.arma(doc), "ultimos")
    assert [x["valor"] for x in base["ultimos"] if x["caja"] == "pesca"] == [-23.7], "la de un mes antes no se queda al lado"
    quedan = [len(documento.vigente({**base, "datosHasta": "2026-12-27", "generado": f"2027-02-01T{hora}:00Z"})["ultimos"]) for hora in ("04:59", "05:00")]
    assert quedan == [4, 0], "el 31 de enero termina en Lima a las cinco de la mañana del 1, hora universal"
