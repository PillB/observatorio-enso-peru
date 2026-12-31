"""El documento de «Cómo se conecta»: de días a semanas, lo que falta y la revisión de la página. Cifras inventadas, cuentas a mano."""
from __future__ import annotations

import csv
import gzip
import json
import shutil
from datetime import date, datetime, timedelta, timezone

import pytest

pytest.importorskip("numpy")

from enso.cadenas import documento as d  # noqa: E402
from enso.cadenas import origenes as o  # noqa: E402

AHORA = datetime(2026, 12, 31, 15, tzinfo=timezone.utc)
LUNES = date(2026, 12, 21)


def _escribe(ruta, filas):
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["serie", "lugar", "fecha", "valor", "publicado"])
        w.writerows(filas)


@pytest.fixture
def carpeta(tmp_path):
    """Seis semanas, hasta el martes 29. Llegan 10 t al día en la primera, 20 en las de en medio y 8 en la última entera; el precio va de 2 a 5 y a 3 soles."""
    ingreso, precio, dia = [], [], LUNES - timedelta(days=28)
    segunda = dia + timedelta(days=7)
    while dia <= date(2026, 12, 29):
        for clave in d.ALIMENTOS:
            ingreso.append([f"ingreso.{clave}", "lima-mayor", dia, 8 if dia >= LUNES else 20 if dia >= segunda else 10, dia])
            precio.append([f"precio-mayor.{clave}", "lima-mayor", dia, 3 if dia >= LUNES else 5 if dia >= segunda else 2, dia])
        dia += timedelta(days=1)
    _escribe(tmp_path / "siea-ingreso.csv.gz", ingreso)
    _escribe(tmp_path / "siea-precio-lima.csv.gz", precio)
    _escribe(tmp_path / o.ARCHIVO, [["origen" + s[len("ingreso"):], lugar, *lo] for s, _, *lo in ingreso for lugar in ("15", "1502")])
    return tmp_path


def _por(lista, clave, valor):
    return next(x for x in lista if x[clave] == valor)


def test_la_semana_va_de_lunes_a_domingo():
    assert [d.lunes(date(2026, 12, n)) for n in (20, 21, 27, 28)] == [date(2026, 12, 14), LUNES, LUNES, date(2026, 12, 28)]


def _entera(dia, valor=10.0):
    return {dia + timedelta(days=n): valor for n in range(7)}


def test_a_la_pantalla_no_van_toneladas_completadas():
    """Una semana entera antes, para que la regla sepa cuánto pesa cada día: con seis de siete, los modelos la completan a 70 y la pantalla no."""
    antes, hueco = _entera(LUNES - d.SEMANA), LUNES + timedelta(days=2)
    seis = {**antes, **{k: v for k, v in _entera(LUNES).items() if k != hueco}}
    assert d.semanas({**antes, **_entera(LUNES)}, "ingreso", 7) == {LUNES - d.SEMANA: 70.0, LUNES: 70.0}
    assert d.semanas(seis, "ingreso")[LUNES] == pytest.approx(70.0)
    assert d.semanas(seis, "ingreso", 7)[LUNES] is None
    assert d.semanas({**seis, hueco: 0.0}, "ingreso", 7)[LUNES] == 60.0, "un cero reportado sí cuenta"


def test_el_precio_es_el_de_los_modelos():
    """De lunes a sábado y con tres días o más: el domingo la fuente repite el sábado."""
    assert d.semanas({**_entera(LUNES, 2.0), LUNES + timedelta(days=6): 90.0}, "precio-mayor") == {LUNES: 2.0}
    dos = {LUNES: 2.0, LUNES + timedelta(days=1): 2.0}
    assert d.semanas(dos, "precio-mayor") == {LUNES: None}


def test_una_semana_entera_sin_reportar_sale_como_hueco_y_no_desaparece():
    lejos = {**_entera(LUNES, 1.0), **_entera(LUNES + 2 * d.SEMANA, 1.0)}
    assert d.semanas(lejos, "ingreso", 7) == {LUNES: 7.0, LUNES + d.SEMANA: None, LUNES + 2 * d.SEMANA: 7.0}


def test_lo_usual_mira_la_misma_epoca_y_pide_tres_anios():
    """364 días atrás es el mismo día de la semana. Tres años con 1, 2 y 9: del precio, la mediana, 2; de las toneladas, el promedio, 4."""
    abasto, precio = d.MEDIDAS["abasto"], d.MEDIDAS["precio"]
    hace = {LUNES - timedelta(days=364 * n): v for n, v in ((1, 1.0), (2, 2.0), (3, 9.0))}
    assert d.usual({LUNES: 50.0, **hace}, LUNES, precio) == {"valor": 2.0, "como": "mediana de la misma época en los 3 años anteriores"}
    assert d.usual({LUNES: 50.0, **hace}, LUNES, abasto) == {"valor": 4.0, "como": "promedio de la misma época en los 3 años anteriores"}
    assert d.usual({**hace, LUNES - timedelta(days=364) + d.SEMANA: None}, LUNES, abasto)["valor"] == 4.0, "una semana sin dato no cuenta"
    del hace[LUNES - timedelta(days=364 * 3)]
    assert d.usual({LUNES: 50.0, **hace}, LUNES, precio) is None
    fuera = {LUNES - timedelta(days=364 * n) + 3 * d.SEMANA: 7.0 for n in (1, 2, 3)}
    assert d.usual(fuera, LUNES, precio) is None, "tres semanas al lado ya es otra época"


@pytest.mark.parametrize("corte, ultima", [(date(2026, 12, 27), "2026-12-27"), (date(2026, 12, 26), "2026-12-20")])
def test_una_semana_a_medias_no_entra(carpeta, corte, ultima):
    doc = d.arma(carpeta, corte, AHORA)
    assert doc["datosHasta"] == ultima
    assert _por(doc["nodos"], "id", "abasto-papa")["serie"][-1][0] == ultima


def test_el_cambio_de_cuatro_semanas_queda_entero_sin_explicar(carpeta):
    """De 70 a 56 toneladas es −20 %; de 2 a 3 soles, +50 %."""
    doc = d.arma(carpeta, date(2026, 12, 27), AHORA)
    papa = _por(doc["aportes"], "nodo", "abasto-papa")
    assert (papa["desde"], papa["hasta"], papa["total"], papa["sinExplicar"], papa["partes"]) == ("2026-11-29", "2026-12-27", -20.0, -20.0, [])
    assert _por(doc["aportes"], "nodo", "precio-limon")["total"] == 50.0
    assert _por(doc["nodos"], "id", "abasto-papa")["hoy"] == {"valor": 56.0, "fecha": "2026-12-27"}, "las toneladas se suman"
    assert _por(doc["nodos"], "id", "precio-papa")["hoy"] == {"valor": 3.0, "fecha": "2026-12-27"}


def test_lo_que_no_se_mide_se_nombra_y_no_trae_cifra(carpeta):
    doc = d.arma(carpeta, date(2026, 12, 27), AHORA)
    for ident in ("lluvia", "vias", "diesel"):
        nodo = _por(doc["nodos"], "id", ident)
        assert nodo["hoy"]["valor"] is None and nodo["hoy"]["motivo"] and nodo["fuente"] is None, "ni cifra ni una fuente que no la dio"
    assert {e["evidencia"] for e in doc["enlaces"]} == {"sin-dato"} and doc["pronosticos"] == [] and doc["examen"] is None


def test_un_alimento_que_la_fuente_deja_de_dar_es_un_error_con_su_nombre(carpeta):
    ruta = carpeta / "siea-ingreso.csv.gz"
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        filas = [x for x in list(csv.reader(f))[1:] if x[0] != "ingreso.limon"]
    _escribe(ruta, filas)
    with pytest.raises(ValueError, match="siea-ingreso.csv.gz no trae ingreso.limon"):
        d.arma(carpeta, date(2026, 12, 27), AHORA)


@pytest.mark.skipif(not shutil.which("node"), reason="la revisión de la página corre en Node")
def test_lo_que_arma_pasa_la_revision_de_la_pagina_y_lo_danado_no(carpeta, tmp_path):
    ruta, doc = tmp_path / "salida.json", d.arma(carpeta, date(2026, 12, 27), AHORA)
    ruta.write_text(json.dumps(doc), encoding="utf-8")
    assert d.revisa(ruta) == ""
    doc["aportes"][0]["sinExplicar"] = 0
    ruta.write_text(json.dumps(doc), encoding="utf-8")
    assert d.revisa(ruta).startswith("K6: los aportes a «abasto-papa» suman 0.00")


def test_lo_que_entrega_un_equipo_ocupa_su_lugar_y_deja_lo_demas(carpeta, tmp_path):
    doc, partes = d.arma(carpeta, date(2026, 12, 27), AHORA), tmp_path / "partes"
    partes.mkdir()
    medido = {"de": "lluvia", "a": "abasto-papa", "evidencia": "asociacion"}
    (partes / "efectos.json").write_text(json.dumps({"enlaces": [medido]}), encoding="utf-8")
    (partes / "pronosticos.json").write_text(json.dumps({"pronosticos": [{"nodo": "precio-papa"}], "examen": {"mejora": 7}}), encoding="utf-8")
    sale = d.con_partes(doc, partes)
    assert [e for e in sale["enlaces"] if (e["de"], e["a"]) == ("lluvia", "abasto-papa")] == [medido]
    assert len(sale["enlaces"]) == len(doc["enlaces"]) == 20 and sale["nodos"] == doc["nodos"]
    assert sale["pronosticos"] == [{"nodo": "precio-papa"}] and sale["examen"] == {"mejora": 7}
    assert doc["pronosticos"] == [] and doc["examen"] is None, "el de partida no cambia"


@pytest.mark.parametrize("parte, dice", [({"enlace": []}, "enlace, que no es"), ({"pronosticos": [{"nodo": "a"}, {"nodo": "a"}]}, "repite algo en «pronosticos»")])
def test_una_entrega_que_no_se_entiende_dice_de_quien_es(carpeta, parte, dice):
    with pytest.raises(ValueError, match=f"efectos.json (trae|repite).*{dice.split('repite ')[-1]}"):
        d.une(d.arma(carpeta, date(2026, 12, 27), AHORA), parte, "efectos.json")


def test_el_documento_dice_de_donde_salieron_las_toneladas(carpeta):
    papa = _por(d.arma(carpeta, date(2026, 12, 27), AHORA)["origenes"], "nodo", "abasto-papa")
    assert [(x["nombre"], x["serie"]) for x in papa["departamentos"]] == [("Lima", [70, 140, 140, 140, 56])]
    assert [x["nombre"] for x in papa["provincias"]] == ["Barranca"] and papa["semanas"][-1] == "2026-12-27"


def test_el_precio_trae_tambien_su_ultimo_dia_suelto(carpeta):
    """La fixture llega al martes 29. Lo de después del corte no entra."""
    doc = d.arma(carpeta, date(2026, 12, 28), AHORA)
    assert _por(doc["nodos"], "id", "precio-papa")["reciente"] == {"valor": 3, "fecha": "2026-12-28"}
    assert "reciente" not in _por(doc["nodos"], "id", "abasto-papa"), "las toneladas de un día no se comparan con las de una semana"
    assert d.ultimo_dia({LUNES: 1.234, LUNES + timedelta(days=1): 9.0}, LUNES, 2) == {"valor": 1.23, "fecha": "2026-12-21"}
