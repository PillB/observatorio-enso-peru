"""Siembras por región y mes: lectura de los cuadros del MIDAGRI, primera cifra, cifra de cierre y ceros en duda. Todo con datos inventados."""
from __future__ import annotations

import csv
import gzip

import pytest

pytest.importorskip("numpy")

from enso.cadenas import cultivos as prog  # noqa: E402
from enso.cadenas import cultivos_boletin as bol  # noqa: E402
from enso.cadenas import cultivos_siembras as siem  # noqa: E402
from enso.cadenas.cultivos_boletin import Acumulado  # noqa: E402
from enso.cadenas.cultivos_siembras import Cifra  # noqa: E402

TITULO = {
    "siembra": "C.13  PERÚ: SUPERFICIE SEMBRADA DE PRINCIPALES CULTIVOS TRANSITORIOS, POR REGIÓN",
    "cosecha": "C.16  PERÚ: SUPERFICIE COSECHADA DE PRINCIPALES CULTIVOS TRANSITORIOS POR REGIÓN",
    "produccion": "C.18  PERÚ: PRODUCCIÓN DE PRINCIPALES CULTIVOS POR REGIÓN, ENERO-OCTUBRE",
}


def _cuadro(variable, antes, ahora):
    """Como en el Excel: la columna Región se repite, cada región ocupa dos filas y solo la primera lleva su nombre. Los totales son 999."""
    filas = [[TITULO[variable]], [None], ["Región", "Campaña Agrícola", "Ago-Oct", "Papa", "Zana- horia", "Región", "Campaña Agrícola", "Maíz amiláceo"], [None]]
    for nombre, lugar in (("Total Nacional", "PE"), ("Junín", "12"), ("Lima", "15-region"), ("Lima Metropolitana", "1501")):
        for orden, hoy in enumerate((antes, ahora)):
            papa, zanahoria, maiz = hoy[lugar]
            filas.append([None if orden else nombre, "25/26p", 999, papa, zanahoria, None if orden else nombre, "24/25p", maiz])
        filas.append([None] * 8)
    return filas + [["P Preliminar"], ["Junín", "no es dato", 999, 5555, 5555]]


ANTES = {"PE": (30, 9, 0), "12": (20, 5, 0), "15-region": (9, 4, 0), "1501": (1, 0, 0)}
AHORA = {"PE": (24, 8, 7), "12": (21, 6, 7), "15-region": (3, 2, 0), "1501": (0, None, 0)}


LIBRO = [("c-14", [["SUPERFICIE SEMBRADA DE PRINCIPALES CULTIVOS POR REGIÓN, SEGÚN MES"]])] + [(v, _cuadro(v, ANTES, AHORA)) for v in TITULO]


@pytest.mark.parametrize("clave,valor,porque", [
    (("siembra", "papa", "15-region", 2026, 3, "2026-10"), 3, "la segunda fila de cada región es la de hoy"),
    (("siembra", "papa", "15-region", 2025, 3, "2026-10"), 9, "y la primera, la de un año antes"),
    (("siembra", "papa", "1501", 2026, 3, "2026-10"), 0, "un cero es un dato"),
    (("siembra", "zanahoria", "1501", 2026, 3, "2026-10"), None, "y un hueco no"),
    (("siembra", "zanahoria", "12", 2026, 3, "2026-10"), 6, "«Zana- horia» viene partida por el ancho de la columna"),
    (("siembra", "maiz-amilaceo-y-choclo", "12", 2026, 3, "2026-10"), 7, "en siembras esa columna lleva también el choclo"),
    (("produccion", "maiz-amilaceo", "12", 2026, 10, "2026-10"), 7, "y en producción no; el año empieza en enero")])
def test_boletin_lee_cada_celda_en_su_sitio(clave, valor, porque):
    assert {a[:6]: a.valor for a in bol.boletin("2026-10", LIBRO)}.get(clave) == valor, porque


def test_boletin_no_toma_totales_ni_pies_y_avisa_si_falta_un_cuadro():
    assert not {999, 5555} & {a.valor for a in bol.boletin("2026-10", LIBRO)}
    with pytest.raises(ValueError, match="cosecha"):
        bol.boletin("2026-10", LIBRO[:2])


@pytest.mark.parametrize("variable,edicion,inicio,meses", [
    ("siembra", "2026-08", 2026, 1), ("siembra", "2026-12", 2026, 5), ("siembra", "2027-01", 2026, 6), ("siembra", "2026-07", 2025, 12),
    ("cosecha", "2026-07", 2026, 7)])
def test_ciclo_y_mes_son_ida_y_vuelta(variable, edicion, inicio, meses):
    assert bol.ciclo(variable, edicion) == (inicio, meses) and siem.mes_de(variable, inicio, meses) == edicion


def test_anuario_pone_la_siembra_de_agosto_en_el_anio_anterior():
    libro = [("tomate", [
        ["Cuadro 321   Perú: Superficie sembrada mensual de Tomate, según región. Campaña agrícola: 2022/2023 (ha)"],
        ["Región", "Total", "Ago", "Set", "Ene"], ["Nacional", 60, 10, 20, 30], ["San Martín", 6, 1, None, 3], ["Fuente: MIDAGRI"],
        ["Cuadro N° 322   Perú: Superficie cosechada mensual de Tomate,  según región. Año: 2023 (ha)"], ["Región", "Total", "Ago"], ["Ica", 7, 7],
        ["Cuadro 324  Perú: Rendimiento promedio mensual de Tomate, según región. 2023 (kg/ha)"], ["Región", "Promedio", "Ago"], ["Ica", 9, 88]])]
    assert bol.anuario(2023, libro) == {
        ("siembra", "tomate", "PE", "2022-08"): 10, ("siembra", "tomate", "PE", "2022-09"): 20, ("siembra", "tomate", "PE", "2023-01"): 30,
        ("siembra", "tomate", "22", "2022-08"): 1, ("siembra", "tomate", "22", "2023-01"): 3, ("cosecha", "tomate", "11", "2023-08"): 7}


def _campana(inicio, valores, alimento="papa", lugar="12", vuelta=0):
    """Acumulados de una campaña, cada uno en su boletín (o en el de un año después)."""
    return [Acumulado("siembra", alimento, lugar, inicio, k, siem.siguiente(f"{inicio}-08", k - 1 + 12 * vuelta), v) for k, v in enumerate(valores, 1)]


def test_el_mes_es_lo_que_crece_el_acumulado():
    todos = [a for lugar in ("10", "12", "15") for a in _campana(2022, [10, 25, 25, 65], lugar=lugar)] + _campana(2022, [12, 30], vuelta=1)
    todos += _campana(2022, [10, 25, 24, 65], lugar="20")
    mes = siem.por_mes(todos)
    de = lambda vuelta, lugar: {k[3]: c.valor for k, c in mes[vuelta].items() if k[2] == lugar}
    assert de(0, "12") == {"2022-08": 10, "2022-09": 15, "2022-10": 0, "2022-11": 40}
    assert de(1, "12") == {"2022-08": 12, "2022-09": 18}
    assert de(0, "20") == {"2022-08": 10, "2022-09": 15, "2022-11": 41}, "una resta negativa no es una siembra"
    assert mes[0]["siembra", "papa", "12", "2022-09"].publicado == "2022-12-14" and mes[1]["siembra", "papa", "12", "2022-09"].publicado == "2023-12-14"


def test_una_edicion_que_trae_solo_el_mes_se_descarta_con_su_copia():
    """Pasó en diciembre de 2019: el cuadro trajo 16 091 ha de papa en vez de 260 000, y el de enero lo repitió."""
    malas = [a for lugar in ("10", "12", "15") for a in _campana(2019, [100, 200, 300, 400, 20, 20, 450, 470], lugar=lugar)]
    assert siem.descartadas(malas) == {("siembra", "2019-12"), ("siembra", "2020-01")}
    meses = {k[3] for k in siem.por_mes(malas)[0]}
    assert meses == {"2019-08", "2019-09", "2019-10", "2019-11", "2020-03"}, "ni los meses malos ni el que necesita restarles"
    una = malas[:8] + [a for lugar in ("12", "15") for a in _campana(2019, [100, 200, 300, 400, 410, 420, 450, 470], lugar=lugar)]
    assert siem.descartadas(una) == set(), "si baja una sola región, es una corrección"


def test_cada_cifra_lleva_la_fecha_en_que_se_supo():
    assert siem.publicado("2026-10") == "2026-12-31" and siem.publicado("2023-10") == "2024-01-14"
    assert all(44 <= (siem.date.fromisoformat(v) - siem.date.fromisoformat(siem.siguiente(k) + "-01")).days + 1 <= 108 for k, v in siem.SUBIDO.items())


def test_el_anuario_manda_sobre_el_boletin_y_suma_como_el():
    choclo, amilaceo = ("siembra", "choclo", "12", "2022-09"), ("siembra", "maiz-amilaceo", "12", "2022-09")
    junto = ("siembra", "maiz-amilaceo-y-choclo", "12", "2022-09")
    sale = siem.cierre({junto: Cifra(99, "x"), ("siembra", "papa", "12", "2024-09"): Cifra(5, "y")}, {choclo: 30.0, amilaceo: 41.0})
    assert sale[junto].valor == 71 and sale[choclo].valor == 30 and sale["siembra", "papa", "12", "2024-09"] == Cifra(5, "y")
    assert siem.cierre({}, {("siembra", "papa", "12", "2017-09"): 1.0})["siembra", "papa", "12", "2017-09"].publicado == siem.SUBIDO_ANUARIO


def test_solo_una_edicion_posterior_dice_si_un_cero_era_falta_de_informe():
    clave = lambda y, lugar="12": ("siembra", "papa", lugar, f"{y}-09")
    ultima = {clave(y): Cifra(v, "") for y, v in ((2017, 100), (2018, 90), (2019, 110), (2020, 60), (2021, 9), (2022, 30))}
    primera = {clave(y): Cifra(v, "") for y, v in ((2020, 0), (2021, 5), (2022, 9), (2023, 2), (2019, 12))}
    sale = {d.mes[:4]: (d.usual, d.veredicto) for d in siem.en_duda(primera, ultima)}
    assert sale == {"2020": (90, "no reporto"), "2021": (90, "sigue casi en nada"), "2022": (90, "reporto en parte"), "2023": (75, "sin confirmar")}
    pocas = {clave(y, "11"): Cifra(15, "") for y in range(2017, 2022)}
    assert siem.en_duda({clave(2023, "11"): Cifra(0, "")}, pocas) == [], "donde lo usual son 15 ha, un cero no llama la atención"
    dos = {clave(y, "10"): Cifra(900, "") for y in (2021, 2022)}
    assert siem.en_duda({clave(2023, "10"): Cifra(0, "")}, dos) == [], "con dos años no se sabe qué es lo usual"
    assert len(siem.en_duda({clave(2023, "10"): Cifra(0, "")}, {**dos, clave(2020, "10"): Cifra(900, "")})) == 1


def test_un_cero_se_contrasta_con_lo_que_ese_departamento_mando_a_lima():
    """Sembrado en agosto, se vende de noviembre a enero."""
    duda = lambda alimento, lugar: siem.Duda(alimento, lugar, "2022-08", 90, 0, 0, "sigue casi en nada")
    nivel = {2019: 80.0, 2020: 100.0, 2021: 130.0}
    t = {("papa", "12", siem.siguiente(f"{y}-10", k)): v for y, v in nivel.items() for k in range(4)}
    t |= {("papa", "12", "2022-10"): 999, ("papa", "12", "2022-11"): 60, ("papa", "12", "2022-12"): 90, ("papa", "12", "2023-01"): 120, ("papa", "12", "2023-02"): 999}
    poco = {("ajo", *k[1:]): v / 10 for k, v in t.items()}
    assert [d.llego_pct for d in siem.con_lo_que_llego([duda("papa", "12"), duda("papa", "10"), duda("ajo", "12")], t | poco)] == [90, None, None]


def test_lima_suma_la_region_y_la_capital_y_sin_una_no_se_dice():
    k = lambda lugar, mes: ("siembra", "papa", lugar, mes)
    sale = siem.departamento({k("15-region", "2026-08"): Cifra(7, "2026-10-01"), k("1501", "2026-08"): Cifra(2, "2026-10-05"), k("15-region", "2026-09"): Cifra(4, "")})
    assert sale == {k("15", "2026-08"): Cifra(9, "2026-10-05"), k("1501", "2026-08"): Cifra(2, "2026-10-05")}


def test_compara_con_los_mismos_meses_de_otras_campanas():
    primera = {("siembra", "papa", "12", f"{y}-{m:02d}"): Cifra(v, "") for y, v in ((2022, 10), (2023, 20), (2024, 60), (2025, 15)) for m in (8, 9)}
    primera["siembra", "papa", "12", "2025-10"] = Cifra(500, "")
    dudas = [siem.Duda("papa", "12", mes, 90, 0, None, "sin confirmar") for mes in ("2025-07", "2025-09", "2025-10")]
    (c,) = siem.compara(primera, dudas, "2025-08", "2025-09")
    assert (c.hectareas, c.usual, c.menor, c.mayor, c.campanas, c.en_duda, c.cambio) == (30, 40, 20, 120, 3, 1, pytest.approx(-25))
    assert siem.compara(primera, [], "2025-08", "2025-10") == [], "octubre solo está este año"


def _escribe(ruta, hoy):
    libro = pytest.importorskip("openpyxl").Workbook()
    for variable in TITULO:
        hoja = libro.create_sheet(variable)
        for fila in _cuadro(variable, ANTES, hoy):
            hoja.append(fila)
    libro.save(ruta)


def _lee(ruta):
    with gzip.open(ruta, "rt") as f:
        return {(r["serie"], r["lugar"], r["fecha"]): (r["valor"], r["publicado"]) for r in csv.DictReader(f)}


@pytest.fixture(scope="module")
def salida(tmp_path_factory):
    entra, sale = tmp_path_factory.mktemp("entra"), tmp_path_factory.mktemp("sale")
    (entra / "boletines").mkdir()
    _escribe(entra / "boletines" / "2026-08.xlsx", {**AHORA, "12": (8, 1, 0)})
    _escribe(entra / "boletines" / "2026-09.xlsx", {**AHORA, "12": (20, 5, 0)})
    with gzip.open(entra / "siea-origen.csv.gz", "wt") as f:
        f.write("serie,lugar,fecha,valor,publicado\norigen.papa,12,2026-11-03,40,x\norigen.papa,12,2026-11-27,2,x\norigen.papa.resto,12,2026-11-27,7,x\n")
    assert prog._toneladas(entra / "siea-origen.csv.gz") == {}, "un mes que va por el día 27 no se cuenta"
    with gzip.open(entra / "siea-origen.csv.gz", "at") as f:
        f.write("origen.papa,12,2026-11-30,3,x\norigen.papa,1201,2026-11-30,3,x\n")
    assert prog._toneladas(entra / "siea-origen.csv.gz") == {("papa", "12", "2026-11"): 45}
    assert prog.main(["siembras", str(entra), str(sale)]) == 0
    return sale


def test_el_programa_va_del_excel_al_formato_comun(salida):
    filas = _lee(salida / "cultivos-siembras.csv.gz")
    assert filas["siembra.papa", "12", "2026-08-01"] == ("8", "2026-10-24") and filas["siembra.papa", "12", "2026-09-01"] == ("12", "2026-11-27")
    assert filas["siembra-cierre.papa", "12", "2025-08-01"] == ("20", "2026-10-24"), "de hace un año solo hay la cifra de ahora"
    assert ("siembra.papa", "15-region", "2026-08-01") not in filas, "Lima sale sumada, con su código"


def test_sin_el_boletin_de_julio_no_se_sabe_la_cosecha_de_agosto(salida):
    filas = _lee(salida / "cultivos-cosechas.csv.gz")
    assert filas["produccion.papa", "12", "2026-09-01"][0] == "12" and {f[2][5:7] for f in filas} == {"09"}


def test_la_papa_de_las_tres_regiones_va_aparte_para_la_ronda(salida):
    """De ahí sigue ``cultivos_cosecha``. Junín no entra, ni las siembras."""
    todas, papa = _lee(salida / "cultivos-cosechas.csv.gz"), _lee(salida / "midagri-papa.csv.gz")
    assert papa == {k: v for k, v in todas.items() if k[0].split(".")[1] == "papa" and k[1] in ("15", "11", "04")} and ("cosecha.papa", "15", "2026-09-01") in papa
