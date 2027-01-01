"""Cuánto puede durar El Niño costero, leído de los documentos del ENFEN: la copia que publicó el sitio el 1 de enero de 2027 (Informe Técnico N.° 22 con el comunicado 23), el
comunicado 23 entero y las tres páginas que hacen falta del Informe Técnico N.° 23. Las cifras esperadas se copiaron del PDF a mano."""

import gzip
import json
from copy import deepcopy
from datetime import date
from pathlib import Path

import pytest

from enso.cadenas import datos_duracion as d
from enso.cadenas.refresco import FuenteCambio
from tools import cadenas_enfen

ENFEN = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "cadenas" / "enfen-duracion.json.gz").read_bytes()))
ICEN = Path(__file__).parent / "fixtures" / "sources" / "igp-icen.txt"
ENLACE = "https://enfen.imarpe.gob.pe/download/informe-tecnico-enfen-ano-12-n23-al-29-de-diciembre-2026/?wpdmdl=2258"
K = ("extraordinaria", "fuerte", "moderada", "debil", "neutra", "fria")


def _callado(que):
    raise AssertionError(f"no había nada que avisar: {que}")


@pytest.fixture
def copia():
    return deepcopy(ENFEN["copia"])


@pytest.fixture(scope="module")
def del_pdf():
    return cadenas_enfen.como_el_sitio(ENFEN["comunicado"], ENFEN["informe"], ENLACE, date(2027, 1, 1))


def test_la_tabla_de_la_costa_sale_del_informe_mes_por_mes(del_pdf):
    suya = d.del_sitio(del_pdf, _callado)
    assert [(m["mes"], *(m[k] for k in K)) for m in suya["meses"]] == [
        ("2027-01", 100, 0, 0, 0, 0, 0), ("2027-02", 60, 40, 0, 0, 0, 0), ("2027-03", 48, 50, 2, 0, 0, 0), ("2027-04", 36, 38, 17, 8, 1, 0), ("2027-05", 33, 35, 19, 9, 3, 1),
        ("2027-06", 18, 23, 24, 16, 10, 9), ("2027-07", 7, 16, 20, 23, 20, 14), ("2027-08", 1, 8, 15, 25, 29, 22), ("2027-09", 0, 5, 10, 23, 27, 35)]
    assert (suya["numero"], suya["fecha"], suya["vence"], suya["pagina"]) == (23, "2026-12-29", "2027-02-02", 34) and suya["titulo"].startswith("Tabla 7.")
    assert suya["fuente"] == {"institucion": "ENFEN, Informe Técnico N.° 23 de 2026", "url": ENLACE}


def test_cuando_acaba_sale_del_comunicado_con_sus_palabras(del_pdf):
    suya = d.del_sitio(del_pdf, _callado)
    assert suya["termina"] == ["2027-07", "2027-08"] and suya["proximo"] == "2027-01-15"
    assert suya["comunicado"] == {"numero": "23-2026", "fecha": "2026-12-30",
                                  "cita": "Por ahora, se espera que partir de abril su magnitud varíe de extraordinaria a fuerte, finalizando el evento entre julio y agosto de 2027."}


@pytest.mark.parametrize("cita, meses", [
    # Así lo escribieron los comunicados 17 a 22 de 2026.
    ("El Niño Costero se prolongaría hasta el otoño de 2027.", None),
    ("Es más probable que se mantenga con una magnitud de extraordinaria hasta enero de 2027, para luego disminuir a fuerte hasta inicios del otoño de 2027.", None),
    ("El Niño costero (región Niño 1+2), mantendría una magnitud extraordinaria hasta febrero de 2027 (Figura 2); luego, su magnitud tendería a disminuir gradualmente hasta junio de 2027.", None),
    ("Se mantendría con una magnitud extraordinaria hasta febrero de 2027 (Figura 2) debilitándose progresivamente hasta julio de 2027.", None),
    ("El Niño costero (región Niño 1+2) se extendería hasta julio de 2027, con una magnitud extraordinaria hasta febrero del mismo año, para luego cambiar a fuerte hasta mayo (Figura 2).", ["2027-07", "2027-07"]),
    ("Se espera que el evento disminuya a una magnitud fuerte entre abril y mayo, finalizando entre julio y agosto de 2027 (Figura 2).", ["2027-07", "2027-08"]),
    # Otras maneras de decirlo.
    ("El evento culminaría a fines de diciembre de 2027.", ["2027-12", "2027-12"]),
    ("El evento finalizaría entre diciembre y enero de 2028.", ["2027-12", "2028-01"]),
    ("El evento finalizaría entre diciembre de 2027 y enero de 2028.", ["2027-12", "2028-01"]),
    ("El evento finalizaría entre diciembre de 2026 y febrero de 2028.", ["2026-12", "2028-02"]),
    ("El evento, con el mar aprox. 2 °C más caliente, finalizaría en julio de 2027.", ["2027-07", "2027-07"]),
    ("El Niño costero se extendería, por lo pronto, hasta setiembre de 2027.", ["2027-09", "2027-09"]),
    ("El evento no finalizaría en marzo de 2027.", None),
    ("Finalizando el verano en marzo de 2027, las lluvias bajarían.", None),
    ("El evento finalizaría en julio.", None), ("", None)])
def test_solo_cuenta_el_mes_en_que_dice_que_acaba(cita, meses):
    sale = d.termina(cita)
    assert (sale and sale["meses"]) == meses
    assert meses is None or (sale["cita"] in cita.replace(" (Figura 2)", "") and sale["cita"].endswith("."))


def test_la_cita_es_solo_la_oracion_que_lo_dice():
    assert d.termina("El Niño en la región Niño 1+2 seguirá. El mar subió 5.2 grados. Finalizando en julio de 2027. Lo demás sigue.")["cita"] == "Finalizando en julio de 2027."


def test_el_informe_atrasado_del_sitio_se_usa_y_se_avisa(copia):
    avisos = []
    suya = d.del_sitio(copia, avisos.append)
    assert (suya["numero"], suya["comunicado"]["numero"], suya["meses"][0]["mes"], suya["termina"]) == (22, "23-2026", "2026-12", ["2027-07", "2027-08"])
    assert avisos == ["el ENFEN ya publicó el comunicado 23-2026 y el sitio sigue con el Informe Técnico N.° 22"]


def test_si_no_dice_cuando_acaba_la_tabla_sale_igual_y_se_avisa(del_pdf):
    mudo, avisos = deepcopy(del_pdf), []
    mudo["data"]["latest"]["outlook"] = [{"region": "nino34", "quote": "El Niño en el Pacífico central finalizaría en mayo de 2027."}]
    suya = d.del_sitio(mudo, avisos.append)
    assert suya["termina"] is None and suya["comunicado"]["cita"] is None and len(suya["meses"]) == 9 and "no dice en qué mes" in avisos[0] and len(avisos) == 1


def _con_la_del_centro(tablas):
    costa, centro = (next(t for t in tablas if t["region"] == r) for r in ("nino12", "nino34"))
    costa.update(categories=centro["categories"], evidence=centro["evidence"])


@pytest.mark.parametrize("rompe", [
    _con_la_del_centro,
    lambda ts: next(t for t in ts if t["region"] == "nino12")["evidence"].update(quote="Tabla 6. Probabilidades en el Pacífico central (región Niño 3.4)"),
    lambda ts: next(t for t in ts if t["region"] == "nino12")["evidence"].update(quote="Tabla 7. Regiones Niño 1+2 y Niño 3.4"),
    lambda ts: next(t for t in ts if t["region"] == "nino12")["evidence"].update(quote="Tabla 7. Probabilidades mensuales"),
    lambda ts: next(t for t in ts if t["region"] == "nino12")["categories"].update(calida_muy_fuerte=[0] * 9),
    lambda ts: next(t for t in ts if t["region"] == "nino12")["categories"].pop("fria_debil")])
def test_la_tabla_del_pacifico_central_no_entra_en_el_lugar_de_la_de_la_costa(del_pdf, rompe):
    otra = deepcopy(del_pdf)
    rompe(otra["data"]["informe"]["probabilities"])
    with pytest.raises(FuenteCambio, match="no es la de la costa"):
        d.del_sitio(otra, _callado)


@pytest.mark.parametrize("rompe, dice", [
    (lambda x: x["informe"].update(probabilities=[t for t in x["informe"]["probabilities"] if t["region"] == "nino34"]), "no trae la tabla de la costa"),
    (lambda x: x["informe"].update(probabilities=None), "no trae la tabla de la costa"), (lambda x: x.update(informe=None), "ya no trae"), (lambda x: x.pop("latest"), "ya no trae")])
def test_si_falta_algo_se_detiene_y_dice_que(copia, rompe, dice):
    rompe(copia["data"])
    with pytest.raises(FuenteCambio, match=dice):
        d.del_sitio(copia, lambda _: None)


def test_vale_la_tabla_mas_nueva_y_lo_ultimo_que_dijo_el_comunicado(copia, del_pdf):
    """El sitio va por el informe 22 y el que vino con el código es el 23. Después sale el comunicado 24 y el sitio todavía no tiene su informe."""
    aparte = d.del_sitio(del_pdf, _callado)
    assert d.arma(copia, [aparte], lambda _: None)["duracion"] == [{**aparte}]
    copia["data"]["latest"].update(id="24-2027", issued="2027-01-15", next_issue="2027-01-29", outlook=[{"region": "nino12", "quote": "El Niño costero se extendería hasta setiembre de 2027."}])
    (sale,) = d.arma(copia, [aparte], lambda _: None)["duracion"]
    assert (sale["numero"], sale["meses"]) == (23, aparte["meses"])
    assert (sale["comunicado"]["numero"], sale["termina"], sale["proximo"]) == ("24-2027", ["2027-09", "2027-09"], "2027-01-29")


def test_el_informe_nuevo_del_sitio_reemplaza_al_que_vino_con_el_codigo(copia, del_pdf):
    (sale,) = d.arma(del_pdf, [d.del_sitio(copia, lambda _: None)], _callado)["duracion"]
    assert sale["numero"] == 23


def test_los_caminos_guardados_con_un_programa_anterior_no_se_quedan(copia, del_pdf):
    (sale,) = d.arma(copia, [{**d.del_sitio(del_pdf, _callado), "caminos": []}], lambda _: None)["duracion"]
    assert sale["numero"] == 23 and len(sale["caminos"]) == 3


def test_los_caminos_llevan_el_indice_del_igp_y_acaban_en_su_ultimo_mes_calido():
    """Cálido es un ICEN de más de 0,5: en 1998, hasta agosto (0,87; setiembre, 0,49), y en 1983, hasta noviembre (0,70; diciembre, 0,24)."""
    filas = [x.split() for x in ICEN.read_text(encoding="latin-1").splitlines() if x[:1].isdigit()]
    icen = {ano: [float(v) for a, _, v, *_ in filas if a == ano] for ano in ("1998", "1983", "2015")}
    de_1998, de_1983, largo = d.CAMINOS
    assert {**de_1998, "caro": None} == {"id": "1998", "termina": "2027-08", "mar": icen["1998"], "caro": None} and de_1983 == {"id": "1983", "termina": "2027-11", "mar": icen["1983"]}
    assert largo == {"id": "largo", "termina": None, "anos": [{"ano": 1983}, {"ano": 2015, "desde": "2027-09"}], "mar": [*icen["1983"][:8], *icen["2015"][8:]]}


def test_lo_que_costo_la_comida_en_1998_va_con_sus_dos_frases_y_dice_lo_que_dicen_sus_cifras():
    """El mercado mayorista de Lima. «8 o 9 de doce» de abril a junio, «ya eran cuatro» en setiembre y la papa a más del doble: las tres cuentas están en el mismo cuadro."""
    caro = d.CAMINOS[0]["caro"]
    abril_a_junio, setiembre, noviembre = caro["cuantas"][3:6], 8, 10
    assert caro["de"] == 12 and set(abril_a_junio) == {8, 9} and caro["cuantas"][setiembre] == 4 and max(caro["cuantas"]) == max(abril_a_junio)
    assert caro["alimentos"]["papa"][setiembre] > 100 and abs(caro["alimentos"]["papa"][noviembre]) < 5
    assert len(caro["frases"]) == 2 and "2023 fue distinto" in caro["frases"][1] and [c for c in d.CAMINOS[1:] if "caro" in c] == []


def test_el_que_viene_con_el_codigo_es_el_del_pdf(del_pdf):
    """Se rehace con ``tools/cadenas_enfen.py``: si alguien lo corrige a mano, deja de ser lo que dice el informe. De uno más nuevo que el 23 no hay aquí con qué compararlo."""
    (viene,) = json.loads(cadenas_enfen.SALE.read_text(encoding="utf-8"))["duracion"]
    assert viene["fecha"] > "2026-12-29" or viene == d.del_sitio(del_pdf, _callado)
