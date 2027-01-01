"""Las emergencias del INDECI: cuándo se supo cada una, qué entra en cada semana, y el catálogo de verdad contra lo que se sabe de marzo de 2023."""
from __future__ import annotations

import csv
import gzip
import io
import json
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache

import pytest

from enso.cadenas import datos_emergencias as d
from enso.cadenas.datos_base import lee as lee_series
from tools import cadenas_emergencias as t

COLUMNAS = ["Origen", "IdFuente", "Date", "DangerType", "Ubigeo", "HectareasCultivo", "FuentesAdicionales"]
COATA, CUSCO, BARRANCA = "210107", "080101", "150201"
REPORTE = "https://portal.indeci.gob.pe/emergencias/reporte-preliminar-n-844-{}-coen-indeci-1815-horas-lluvias-intensas/"
LUNES = date(2026, 3, 2)


def _catalogo(filas):
    """(código, fecha, peligro, distrito, hectáreas, reporte) → las líneas del archivo."""
    texto = io.StringIO()
    salida = csv.DictWriter(texto, COLUMNAS)
    salida.writeheader()
    salida.writerows(dict(zip(COLUMNAS, ("sinpad", *f))) for f in filas)
    return texto.getvalue().splitlines()


def _vecinas(hasta, dia, cuantas=120):
    """Las emergencias que ya se habían registrado antes del código ``hasta``, todas de ``dia``."""
    return [(hasta - k, dia, "Vientos fuertes", CUSCO, "", "") for k in range(1, cuantas + 1)]


def _una(*filas, codigo=1000):
    return next(e for e in d.lee(_catalogo(filas)) if e.codigo == codigo)


# --- El día en que se supo ---------------------------------------------------------------------------------------------------

def test_una_emergencia_anotada_tarde_se_supo_cuando_iban_los_demas_codigos():
    e = _una(*_vecinas(1000, date(2026, 3, 20)), (1000, LUNES, "Lluvias intensas", BARRANCA, "", ""))
    assert (e.fecha, e.registrada) == (LUNES, date(2026, 3, 20))


@pytest.mark.parametrize("escrita", ["4-3-2026", "04-03-2026", "04-032026"])
def test_si_un_reporte_la_nombro_antes_vale_el_dia_del_reporte(escrita):
    e = _una(*_vecinas(1000, date(2026, 3, 20)), (1000, LUNES, "Lluvias intensas", BARRANCA, "", REPORTE.format(escrita)))
    assert e.registrada == date(2026, 3, 4)


@pytest.mark.parametrize("escrita", ["1-3-2026", "31-02-2026", "30-3-2026"])
def test_un_reporte_de_antes_de_la_emergencia_con_fecha_imposible_o_posterior_al_registro_no_la_mueve(escrita):
    e = _una(*_vecinas(1000, date(2026, 3, 20)), (1000, LUNES, "Lluvias intensas", BARRANCA, "", REPORTE.format(escrita)))
    assert e.registrada == date(2026, 3, 20)


def test_cuatro_fechas_mal_escritas_entre_cien_no_atrasan_a_las_demas():
    malas = [(1000 - k, date(2026, 12, 2), "Vientos fuertes", CUSCO, "", "") for k in range(1, 5)]
    e = _una(*_vecinas(996, LUNES), *malas, (1000, LUNES, "Lluvias intensas", BARRANCA, "", ""))
    assert e.registrada == LUNES


def test_solo_miran_los_cien_codigos_de_antes():
    """Treinta fechas de diciembre mal puestas hace más de cien códigos ya no cuentan, ni las de los códigos que vienen."""
    viejas, nuevas = _vecinas(901, date(2026, 12, 1), 30), _vecinas(1050, date(2026, 3, 30), 49)
    e = _una(*viejas, *_vecinas(1000, LUNES, 99), (1000, date(2026, 2, 20), "Lluvias intensas", BARRANCA, "", ""), *nuevas)
    assert e.registrada == LUNES


def test_nada_se_supo_antes_de_que_pasara():
    e = _una(*_vecinas(1000, date(2026, 2, 1)), (1000, LUNES, "Lluvias intensas", BARRANCA, "", ""))
    assert e.registrada == LUNES


# --- Las semanas ------------------------------------------------------------------------------------------------------------

def _e(fecha, registrada=None, tipo="lluvia", lugar=BARRANCA, hectareas=None):
    return d.Emergencia(1, fecha, registrada or fecha, tipo, lugar, hectareas)


def _valores(filas, serie, semana):
    return {f.lugar: f.valor for f in filas if f.serie == serie and f.fecha == semana}


def test_a_tiempo_es_hasta_el_martes_siguiente_y_se_puede_leer_el_miercoles():
    domingo, martes = LUNES + timedelta(days=6), LUNES + timedelta(days=8)
    filas = list(d.semanas([_e(domingo, martes), _e(LUNES, martes + timedelta(days=1)), _e(LUNES, lugar=CUSCO)]))
    sabidas, todas = _valores(filas, "emergencia.lluvia", LUNES), _valores(filas, "emergencia-final.lluvia", LUNES)
    assert (sabidas["15"], sabidas["08"], sabidas["PE"]) == (1, 1, 2)
    assert (todas["15"], todas["08"], todas["PE"]) == (2, 1, 3)
    assert {f.publicado for f in filas if f.serie == "emergencia.lluvia" and f.fecha == LUNES} == {date(2026, 3, 11)}
    assert {f.publicado for f in filas if f.serie == "emergencia-final.lluvia"} == {date(2026, 10, 27)}


def test_donde_no_se_registro_nada_sale_un_cero_en_los_25_departamentos_y_el_pais():
    valores = _valores(list(d.semanas([_e(LUNES)])), "emergencia.huaico", LUNES)
    assert len(valores) == 26 and set(valores.values()) == {0}


def test_solo_salen_semanas_que_el_catalogo_vio_completas():
    filas = list(d.semanas([_e(LUNES)]))
    for serie, primera in (("emergencia.lluvia", "2021-01-04"), ("emergencia-final.lluvia", "2019-01-07")):
        dias = sorted({str(f.fecha) for f in filas if f.serie == serie})
        assert (dias[0], dias[-1]) == (primera, "2026-10-12"), "la del 19 de octubre se sabía el 28, y el catálogo se cosechó el 27"


# --- Las hectáreas ----------------------------------------------------------------------------------------------------------

@lru_cache
def _area():
    return d.areas(json.loads(gzip.decompress(t.LIMITES.read_bytes())))


def test_el_tamanio_de_los_distritos_suma_el_del_peru():
    """1 285 216 km², según el INEI."""
    assert sum(_area().values()) / 100 == pytest.approx(1_285_216, rel=0.002)


def test_un_distrito_con_otro_dentro_no_cuenta_el_hueco():
    """Un cuadrado de un grado sobre el Ecuador, con un hueco de medio grado de lado: tres cuartas partes de 12 317 km²."""
    lados = [[0, -50, 100, -50, 100, 50, 0, 50], [25, -25, 75, -25, 75, 25, 25, 25]]
    assert d.areas({"scale": 100, "districts": {"x": {"polys": [lados]}}})["x"] / 100 == pytest.approx(12_317 * 0.75, rel=0.001)


def test_un_distrito_no_pierde_mas_cultivo_que_su_propio_tamanio():
    """La sequía de Coata, del 7 de julio de 2023: 12 421 hectáreas en un distrito de 10 000."""
    filas = list(d.hectareas([_e(LUNES, tipo="sequia", lugar=COATA, hectareas=12421.25), _e(LUNES, tipo="sequia", lugar=COATA, hectareas=900)], _area()))
    assert _valores(filas, "cultivo-danado.sequia", LUNES)["21"] == 900


def test_lo_que_quema_un_incendio_no_cuenta_como_cultivo():
    quemado = _e(LUNES, tipo="incendio", hectareas=50)
    assert not [f for f in d.hectareas([quemado], _area()) if "incendio" in f.serie]
    assert not d.creible(quemado, _area()), "en la lista sale marcada"


def test_una_emergencia_sin_hectareas_no_es_un_cero():
    """Barranca trae 7 en una de dos; Cusco tuvo una y nadie las anotó; en los demás no hubo ninguna."""
    valores = _valores(list(d.hectareas([_e(LUNES, hectareas=7), _e(LUNES), _e(LUNES, lugar=CUSCO)], _area())), "cultivo-danado.lluvia", LUNES)
    assert valores["15"] == 7 and "08" not in valores
    assert len(valores) == 24 and sum(valores.values()) == 7


def test_las_hectareas_terminan_con_la_evaluacion_de_danios():
    assert max(str(f.fecha) for f in d.hectareas([_e(LUNES, hectareas=1)], _area())) == "2026-04-27"


# --- Lo que cambia en la fuente ----------------------------------------------------------------------------------------------

def test_un_peligro_con_otro_nombre_detiene_la_lectura_y_lo_nombra():
    with pytest.raises(ValueError, match="«Aluvion»"):
        list(d.lee(_catalogo([(1, LUNES, "Aluvion", CUSCO, "", "")])))


def test_el_oleaje_y_las_otras_fuentes_del_catalogo_no_entran():
    lineas = _catalogo([(1, LUNES, "Oleaje anomalo", CUSCO, "", ""), (2, LUNES, "Inundacion pluvial", CUSCO, "3.5", "")])
    otra = lineas[-1].replace("sinpad,2", "prensa,nota-7")
    assert [(e.codigo, e.tipo, e.hectareas) for e in d.lee([*lineas, otra])] == [(2, "inundacion", 3.5)]


# --- El seguro agrícola: dos filas de verdad ----------------------------------------------------------------------------------

SEGURO = ("campania_agricola;departamento;superficie_asegurada;hectareas_indemnizadas\n"
          "2009-2010;Cajamarca;70,218.00;0\n2022-2023;Lima ;47,698.68;1,133.27").splitlines()


def test_el_seguro_sale_por_campania_con_sus_comas_y_sus_espacios():
    filas = {(f.serie, f.lugar, str(f.fecha)): f.valor for f in d.seguro(SEGURO)}
    assert filas == {("seguro-agricola.indemnizadas", "06", "2009-08-01"): 0, ("seguro-agricola.aseguradas", "06", "2009-08-01"): 70218,
                     ("seguro-agricola.indemnizadas", "15", "2022-08-01"): 1133.27, ("seguro-agricola.aseguradas", "15", "2022-08-01"): 47698.68}


def test_un_departamento_que_no_existe_en_el_seguro_se_dice():
    with pytest.raises(ValueError, match="«Lima Provincias»"):
        list(d.seguro([SEGURO[0], "2022-2023;Lima Provincias;1;1"]))


# --- El catálogo de verdad ---------------------------------------------------------------------------------------------------

def test_rehacer_todo_con_el_catalogo_del_observatorio(tmp_path, capsys):
    """El ciclón Yaku, de marzo de 2023, fue lo que más cultivo dañó en la región de Lima: la semana del 6 tiene que salir primera en hectáreas."""
    (tmp_path / "sac.csv").write_text("\n".join(SEGURO), encoding="utf-8")
    assert t.main(["--sale", str(tmp_path), "--seguro", str(tmp_path / "sac.csv")]) == 0, capsys.readouterr().err
    perdido = Counter()
    for f in lee_series(tmp_path / "cultivo-danado.csv.gz"):
        if f.lugar == "15" and f.serie.split(".")[1] in ("lluvia", "huaico", "inundacion"):
            perdido[str(f.fecha)] += f.valor
    assert perdido.most_common(1)[0][0] == "2023-03-06"
    with gzip.open(tmp_path / "emergencias-lista.csv.gz", "rt", encoding="utf-8") as f:
        lista = list(csv.DictReader(f))
    desde_2021 = [x for x in lista if x["fecha"] >= "2021"]
    a_tiempo = sum(date.fromisoformat(x["registrada"]) < d.lunes(date.fromisoformat(x["fecha"])) + d.SABIDO for x in desde_2021)
    assert a_tiempo / len(desde_2021) > 0.99, "si no, la cuenta «a tiempo» se queda corta"


def test_si_falta_el_archivo_del_seguro_lo_dice_y_sale_con_error(tmp_path, capsys):
    assert t.main(["--sale", str(tmp_path), "--seguro", str(tmp_path / "no-esta.csv")]) == 1
    assert "no-esta.csv" in capsys.readouterr().err
