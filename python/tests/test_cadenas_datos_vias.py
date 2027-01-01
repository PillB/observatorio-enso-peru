"""Vías: cuatro fuentes que cambian de forma. Los boletines y el cuadro son pedazos de los publicados, en ``fixtures/cadenas``."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from enso.cadenas import datos_coe as coe
from enso.cadenas import datos_crisis as crisis
from enso.cadenas import datos_peajes as peajes
from enso.cadenas import datos_protestas as prot
from enso.cadenas import datos_vias as v
from enso.cadenas.datos_base import Fila

AQUI = Path(__file__).parent / "fixtures" / "cadenas"
LUNES = date(2026, 3, 2)
DIA = timedelta(days=1)


def _boletin(nombre):
    return (AQUI / f"coen-{nombre}.txt").read_text(encoding="utf-8")


# --- El boletín del COEN -------------------------------------------------------------------------------------------------

def test_boletin_de_2020_el_estado_sale_del_titulo():
    assert v.avisos(_boletin("2020-nacional")) == [v.Aviso("06", "0606", "restringido", "3ND", 85), v.Aviso("05", "0508", "restringido", "1SL", 354),
                                                  v.Aviso("06", "0606", "restringido", "3ND", 22)]


def test_boletin_de_2023_tres_vias_cortadas_y_la_ruta_partida_en_dos_renglones():
    texto = _boletin("2023-04-nacional")
    assert [(a.departamento, a.provincia, a.estado, a.ruta) for a in v.avisos(texto)] == [
        ("01", "0103", "interrumpido", "5N"), ("09", "0904", "interrumpido", "28D"), ("10", "1011", "interrumpido", "3N")]
    assert v.miro(texto) == ("PE",)


def test_boletin_de_un_solo_departamento_cada_via_dice_su_estado_y_no_se_sabe_de_los_demas():
    texto = _boletin("2024-02-huanuco")
    assert [(a.provincia, a.estado, a.km) for a in v.avisos(texto)] == [("1006", "interrumpido", 101), ("1001", "interrumpido", 92), ("1007", "restringido", 208),
                                                                       ("1009", "restringido", 167)]
    assert v.miro(texto) == ("10",)


def test_un_titulo_con_dos_estados_no_alcanza_para_la_via_que_no_dice_el_suyo():
    texto = "✓ Situación de las carreteras a nivel nacional\n  Vías que se encuentran interrumpidas y restringidas\n  ❖ Departamento de Ica, provincia de Pisco, tramo A - B, Km 10+000\n"
    assert [a.estado for a in v.avisos(texto)] == [""]
    assert v.miro("Nada de carreteras en este boletín") == ()


def test_sin_cortes_el_boletin_nacional_igual_miro_el_pais_y_una_entrega_de_ayuda_no_es_una_via():
    texto = "✓ Situación de las carreteras a nivel nacional\n  ❖ Departamento de Ica, provincia de Pisco: entregan frazadas a 20 familias\n"
    assert v.miro(texto) == ("PE",) and v.avisos(texto) == []


# --- El cuadro del COE del MTC ---------------------------------------------------------------------------------------------

@pytest.fixture
def palabras():
    return json.loads((AQUI / "coe-mtc-2026-04-16.json").read_text(encoding="utf-8"))


def test_el_cuadro_del_mtc_distingue_interrumpida_de_restringida_por_su_columna(palabras):
    """Áncash trae «1 10 11» y Apurímac «8 8»: el 8 es de restringidas, no de interrumpidas."""
    c = coe.cuadro(palabras)
    assert c.corte == date(2026, 4, 16)
    assert {d for d, e in c.vias.items() if e["interrumpido"]} == {"01", "02", "10", "12", "13"} and c.vias["12"]["interrumpido"] == 2
    assert c.vias["03"] == {"interrumpido": 0, "restringido": 8, "normal": 0} and c.vias["17"]["restringido"] == 1, "«MadredeDios» viene pegado"
    assert "23" not in c.vias, "Tacna no sale en el cuadro"


@pytest.mark.parametrize("de,a,que", [("41", "40", "no suma su total"), ("193", "194", "la columna «total»"), ("RESTRINGIDO", "OTRA", "no están en su orden"), ("2026", "20", "fecha")])
def test_un_cuadro_que_no_cuadra_no_se_usa_y_dice_donde(palabras, de, a, que):
    k = next(i for i, p in enumerate(palabras) if p[0] == de)
    todas = [[a if p[0] == de and (de != "41" or i == k) else p[0], *p[1:]] for i, p in enumerate(palabras)]
    with pytest.raises(coe.NoCuadra, match=que):
        coe.cuadro(todas)


def test_un_cuadro_que_perdio_la_fila_de_un_departamento_tampoco(palabras):
    y = next(p[3] for p in palabras if p[0] == "Ucayali")
    with pytest.raises(coe.NoCuadra, match="«restringido» suma 185 y el cuadro dice 187"):
        coe.cuadro([p for p in palabras if p[3] != y])


# --- Las protestas de la Defensoría -----------------------------------------------------------------------------------------

AGOSTO = date(2026, 8, 1), date(2026, 8, 31)


@pytest.mark.parametrize("medida,cierra", [("Bloqueo de vías (carreteras o vías de acceso)", True), ("Bloqueo de la carretera Panamericana Sur", True), ("Toma de carretera", True),
                                           ("Bloqueo del río Marañón", False), ("Bloqueo de la vía férrea", False), ("Bloqueo de ingreso a la entidad", False),
                                           ("Bloqueo de acceso al campamento", False), ("Marcha", False), ("Plantones (concentraciones o mítines)", False)])
def test_solo_cuenta_lo_que_cierra_una_via_de_tierra(medida, cierra):
    assert prot.es_bloqueo(medida) is cierra


@pytest.mark.parametrize("texto,sitios", [("Huánuco, Huánuco, Huánuco", ("10", "1001")), ("Lampa, Puno", ("21", "2107")), ("Chancay, Huaral, Lima Provincias", ("15", "1506")),
                                          ("Chumbivilcas y Espinar, Cusco", ("08", "0807", "0808")), ("Puno", ("21",)), ("Nasca, Ica", ("11", "1103")), ("A nivel nacional", ())])
def test_el_lugar_de_una_protesta(texto, sitios):
    assert prot.lugares(texto) == sitios


def _hecho(fecha, medida="Bloqueo de vías", lugar="Lampa, Puno"):
    return ["115", "7", "", fecha, "", medida, "Pobladores", lugar, "Exigen algo", ""]


def test_las_filas_del_cuadro_y_una_fecha_con_el_mes_mal_escrito():
    filas = [["114", "N°", "Fecha", "Medida", "Actores", "Lugar", "Demanda"], _hecho("2/08/2026"), _hecho("3.09.2026"), _hecho("41/08/2026")]
    assert [p.fecha for p in prot.protestas(filas, *AGOSTO)] == [date(2026, 8, 2), date(2026, 8, 3)], "el reporte es de agosto: el mes de la segunda es un error de tipeo"


def test_cada_dia_tiene_cifra_por_departamento_y_la_provincia_solo_cuando_hubo():
    hechos = prot.protestas([_hecho("2/08/2026"), _hecho("2/08/2026", lugar="Juli, Chucuito, Puno"), _hecho("2/08/2026", "Marcha")], *AGOSTO)
    filas = list(prot.bloqueos(hechos, *AGOSTO, date(2026, 9, 15)))
    hay = {(f.lugar, f.fecha.day): f.valor for f in filas}
    assert (hay["PE", 2], hay["21", 2], hay["2107", 2], hay["21", 3], hay["08", 2]) == (2, 2, 1, 0, 0) and ("2107", 3) not in hay
    assert len(filas) == 31 * 26 + 2 and {f.publicado for f in filas} == {date(2026, 9, 15)}


# --- Los peajes ------------------------------------------------------------------------------------------------------------

def _mtc(*filas):
    return "\n".join(["DEPARTAMENTO;NOMBRE_PEAJE;VEH_PESADOS_TOTAL;ANIO;MES", *filas]).encode("latin-1")


def _ositran(*filas):
    return "\n".join(["﻿ANIO;MES;PEAJE;TIPO_VEHICULO;CANTIDAD", *filas]).encode()


def test_los_camiones_de_un_peaje_y_sus_ceros_que_no_son_ceros():
    """El mes en que cambió de administrador el peaje sale dos veces y se suma; el mes en 0 es que no cobró."""
    crudo = _mtc("Arequipa;Camaná;24\u00a0730;2023;01", "Arequipa;Camaná;0;2023;02", "Arequipa;Camaná;10;2023;03", "Arequipa;Camaná;5;2023;03", ";;;;")
    assert {(f.serie, f.lugar, f.fecha): (f.valor, f.publicado) for f in peajes.series(crudo, _ositran())} == {
        ("trafico.pesados.camana", "04", date(2023, 1, 1)): (24730, date(2023, 6, 9)), ("trafico.pesados.camana", "04", date(2023, 3, 1)): (15, date(2023, 6, 9))}


@pytest.mark.parametrize("cuanto,sigue", [(101, True), (110, False)])
def test_ositran_sigue_al_mtc_solo_si_en_el_ultimo_anio_dijeron_lo_mismo(cuanto, sigue):
    mtc = _mtc(*(f"Ica;Jahuay-Chincha;100;2025;{m}" for m in range(1, 13)))
    ositran = _ositran(*(f"2025;{m};Jahuay;PESADO;{cuanto}" for m in range(1, 13)), "2026;1;Jahuay;PESADO;70", "2026;1;Jahuay;PESADO;30", "2026;1;Jahuay;LIGERO;9")
    hay = list(peajes.series(mtc, ositran))
    assert [f.valor for f in hay if f.fecha.year == 2026] == ([100] if sigue else []) and {f.valor for f in hay if f.fecha.year == 2025} == {100}


# --- Las semanas de crisis ---------------------------------------------------------------------------------------------------

def _dias(serie, lugar, valores, desde=LUNES):
    return [Fila(serie, lugar, desde + n * DIA, x, desde + 40 * DIA) for n, x in enumerate(valores) if x is not None]


def test_semana_de_bloqueo_son_tres_dias_y_no_tres_bloqueos():
    assert list(crisis.bloqueos(_dias("via.bloqueos", "21", [9, 9, 0, 0, 0, 0, 0]))) == []
    assert [(s.semana, s.lugar, s.publicado) for s in crisis.bloqueos(_dias("via.bloqueos", "21", [1, 0, 1, 0, 0, 0, 1]))] == [(LUNES, "21", LUNES + 40 * DIA)]


def test_una_sola_via_cortada_toda_la_semana_no_es_crisis_y_tres_a_la_vez_si():
    una, tres = _dias("via.interrumpidas.mimp", "10", [1] * 7), _dias("via.interrumpidas.mimp", "12", [0, 3, None, 0])
    pais = _dias("via.interrumpidas.mimp", "PE", [1, 4])
    assert [(s.lugar, s.fuente) for s in crisis.cortadas(una + tres + pais)] == [("12", "mtc-mimp")]
    assert crisis.vistas(una + pais) == {LUNES} and crisis.vistas(una) == set()


def test_lluvia_fuera_de_lo_usual_se_juzga_con_el_umbral_de_antes_de_2019():
    """Cien semanas de 1 a 100 mm. El umbral es 100: la de 100 no lo pasa, la de 101 sí, y una de 500 en 2026 no mueve el umbral de las demás."""
    antes = [Fila("lluvia.semana.imerg", "2001", date(2015, 1, 5) + 7 * n * DIA, n + 1.0, date(2017, 1, 1)) for n in range(100)]
    ahora = [Fila("lluvia.semana.imerg", "2001", LUNES + 7 * n * DIA, x, LUNES + 20 * DIA) for n, x in enumerate((100.0, 101.0, 500.0))]
    assert [s.semana for s in crisis.lluvias(antes + ahora, "lluvia.semana.imerg")] == [LUNES + 7 * DIA, LUNES + 14 * DIA]


def _semana(n, lugar="21", causa="bloqueo"):
    return crisis.Semana(LUNES + 7 * n * DIA, lugar, causa, "defensoria", LUNES + 90 * DIA)


def test_los_episodios_juntan_hasta_con_una_semana_en_medio_y_el_pais_pide_cuatro_departamentos():
    hay = [(e.desde, e.hasta) for e in crisis.episodios([_semana(0), _semana(2), _semana(5)])]
    assert hay == [(LUNES, LUNES + 20 * DIA), (LUNES + 35 * DIA, LUNES + 41 * DIA)]
    assert list(crisis.del_pais(_semana(0, d) for d in ("21", "08", "04", "21"))) == [] and [s.lugar for s in crisis.del_pais(_semana(0, d) for d in ("21", "08", "04", "15"))] == ["PE"]
