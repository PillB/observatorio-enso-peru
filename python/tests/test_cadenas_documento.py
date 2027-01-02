"""El documento de «Cómo se conecta»: de días a semanas, lo que falta y la revisión de la página. Cifras inventadas, cuentas a mano."""
from __future__ import annotations

import csv
import gzip
import json
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

pytest.importorskip("numpy")

from enso.cadenas import calor  # noqa: E402
from enso.cadenas import documento as d  # noqa: E402
from enso.cadenas import crecimiento, datos_duracion, efectos_enlaces, inflacion  # noqa: E402
from enso.cadenas import origenes as o  # noqa: E402
from enso.cadenas import pronostico_canasta as canasta  # noqa: E402
from enso.cadenas import pronostico_canasta_sello as sello  # noqa: E402
from tools import cadenas_enfen  # noqa: E402

AHORA = datetime(2026, 12, 31, 15, tzinfo=timezone.utc)
LUNES = date(2026, 12, 21)
#: Con seis semanas de historia no se sabe qué es lo usual.
NADIE_SABE = [[f"2027-01-{n:02}", None] for n in (3, 10, 17, 24)]


def _escribe(ruta, filas):
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["serie", "lugar", "fecha", "valor", "publicado"])
        w.writerows(filas)


def _escalon(dia, segunda, primera, medio, ultima):
    return ultima if dia >= LUNES else medio if dia >= segunda else primera


VARIEDADES = {v for v in [*(v for v, _ in d.VARIEDAD.values()), *d.MAYOR_DE.values()] if "." in v}


def _puesto(dia):
    """Lo que se paga en dos ciudades: el archivo de la fuente las trae todas."""
    return [[f"precio-consumidor.{v}", lugar, dia, pagan + (dia >= LUNES), dia] for v, _ in d.DE_CONSUMO.values() for lugar, pagan in (("15", 6), ("08", 1))]


@pytest.fixture
def carpeta(tmp_path):
    """Seis semanas, hasta el martes 29. Llegan 10 t al día en la primera, 20 en las de en medio y 8 en la última entera; el precio va de 2 a 5 y a 3 soles."""
    ingreso, precio, puesto, dia = [], [], [], LUNES - timedelta(days=28)
    segunda = dia + timedelta(days=7)
    while dia <= date(2026, 12, 29):
        for clave in d.ALIMENTOS:
            ingreso.append([f"ingreso.{clave}", "lima-mayor", dia, _escalon(dia, segunda, 10, 20, 8), dia])
            precio.append([f"precio-mayor.{clave}", "lima-mayor", dia, _escalon(dia, segunda, 2, 5, 3), dia])
        precio += [[f"precio-mayor.{v}", "lima-mayor", dia, 1.5 + (dia >= LUNES) + 3 * (v == "papa.papa-yungay"), dia] for v in VARIEDADES]
        puesto += _puesto(dia)
        dia += timedelta(days=1)
    _escribe(tmp_path / "siea-ingreso.csv.gz", ingreso)
    _escribe(tmp_path / "siea-precio-lima.csv.gz", precio)
    _escribe(tmp_path / "siea-precio-ciudad.csv.gz", puesto)
    _escribe(tmp_path / inflacion.ARCHIVO, [[inflacion.SERIE, "15", "2026-11-01", 100, "2026-12-01"]])
    _escribe(tmp_path / o.ARCHIVO, [["origen" + s[len("ingreso"):], lugar, *lo] for s, _, *lo in ingreso for lugar in ("15", "1502")])
    _clima(tmp_path, [(lugar, LUNES + n * d.SEMANA, 20.0 + n) for lugar in calor.VALLES for n in (-1, 0, 1)])
    return tmp_path


def _clima(carpeta, noches, hectareas=(1, 1, 1, 1)):
    """``noches``: provincia, lunes y °C. La máxima va también, en otra serie, para que confundirlas se note."""
    _escribe(carpeta / calor.TEMPERATURA, [[serie, lugar, lunes, grados + mas, lunes] for lugar, lunes, grados in noches
                                           for serie, mas in ((calor.SERIE, 0), (calor.SERIE.replace("minima", "maxima"), 10))])
    with open(carpeta / calor.HECTAREAS, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["lugar", "alimento", "hectareas_2012"], ["1507", "papa", 9000],
                                 *([lugar, "papa", n] for lugar, n in zip(calor.VALLES, hectareas, strict=True)), ["1501", "cinco", 9000]])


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
    assert d.usual({LUNES: 50.0, **hace}, LUNES, precio) == {"valor": 2.0, "como": "mediana de la misma época en los 3 años anteriores", "anos": [2023, 2025]}
    assert d.usual({LUNES: 50.0, **hace}, LUNES, abasto) == {"valor": 4.0, "como": "promedio de la semana de Navidad en los 3 años anteriores", "anos": [2023, 2025]}
    assert d.usual({**hace, LUNES - timedelta(days=364) + d.SEMANA: None}, LUNES, abasto)["valor"] == 4.0, "una semana sin dato no cuenta"
    del hace[LUNES - timedelta(days=364 * 3)]
    assert d.usual({LUNES: 50.0, **hace}, LUNES, precio) is None
    fuera = {LUNES - timedelta(days=364 * n) + 3 * d.SEMANA: 7.0 for n in (1, 2, 3)}
    assert d.usual(fuera, LUNES, precio) is None, "tres semanas al lado ya es otra época"


def test_lo_usual_de_un_precio_va_en_soles_de_la_semana_que_se_mira_y_lo_de_las_toneladas_no_cambia(carpeta, monkeypatch):
    """Cada año atrás, un sol valía el doble: 1, 2 y 9 soles de hace uno, dos y tres años son 2, 8 y 72 de hoy."""
    def lleva(v, desde, hasta):
        return v * 2 ** ((hasta - desde).days // 364)
    hace = {LUNES: 50.0} | {LUNES - timedelta(days=364 * n): v for n, v in ((1, 1.0), (2, 2.0), (3, 9.0))}
    como = "mediana de la misma época en los 3 años anteriores, descontada la inflación"
    lleva = d.Lleva(lleva, lambda semana: ", descontada la inflación")
    assert d.usual(hace, LUNES, d.MEDIDAS["precio"], lleva) == (normal := {"valor": 8.0, "como": como, "anos": [2023, 2025]})
    sale = d.nodo("precio-papa", d.MEDIDAS["precio"], "Papa", hace, lleva)
    assert sale["normal"] == normal and sale["usuales"][-1] == ["2026-12-27", 8.0] and sale["serie"][-1] == ["2026-12-27", 50.0]


def test_en_soles_de_la_semana_van_todos_los_precios_y_nada_mas(carpeta, monkeypatch):
    con, de_verdad = {}, d.nodo
    monkeypatch.setattr(d, "nodo", lambda ident, *x: con.update({ident: x[3:]}) or de_verdad(ident, *x))
    d.arma(carpeta, date(2026, 12, 27), AHORA)
    dicen = {(ident.split("-")[0], *(lleva.dice(LUNES) for lleva in x)) for ident, x in con.items()}
    assert dicen == {("precio", ", descontada la inflación"), ("consumo", ", descontada la inflación"), ("abasto", ""), ("calor",)}


def test_lo_usual_de_las_toneladas_va_al_tamanio_de_hoy_en_el_total_y_en_cada_lugar():
    """Si lo que llega creció 10 %, lo usual sube 10 % en la tarjeta, en su línea y en cada departamento: con dos varas, los lugares no sumarían el total."""
    crece = {LUNES: 1.1}
    hace = {LUNES - timedelta(days=364 * n): 100.0 for n in range(1, 4)}
    sale = d.nodo("abasto-papa", d.MEDIDAS["abasto"], "Papa", {**hace, LUNES: 50.0}, d.al_tamanio_de_hoy(crece))
    assert sale["normal"] == {"valor": 110, "como": "promedio de la semana de Navidad en los 3 años anteriores, más 10 %, porque a Lima llega cada año más comida", "anos": [2023, 2025]}
    de = {c: dict(hace) for c in ("15", "1501")}
    assert sale["usuales"][-1][1] == 110 and [x["usual"][-1] for x in o.arma("papa", de, {**hace, LUNES: 0.0}, crece)["departamentos"]] == [110]


@pytest.mark.parametrize(("crece", "dice"), [({LUNES: 0.95}, ", menos 5 %, porque a Lima llega cada año menos comida"), ({LUNES: 1.004}, ""), ({}, "")])
def test_cuanto_crecio_se_dice_solo_si_mueve_la_cifra(crece, dice):
    assert d.al_tamanio_de_hoy(crece).dice(LUNES) == dice


def test_el_documento_usa_el_crecimiento_de_todos_los_alimentos(carpeta, monkeypatch):
    monkeypatch.setattr(crecimiento, "carga", lambda de: {LUNES: 2.0} if de == carpeta else {})
    vistas = []
    monkeypatch.setattr(d.origenes, "arma", lambda clave, de, total, crece: vistas.append(crece) or {"nodo": clave, "departamentos": []})
    d._abasto(carpeta, date(2026, 12, 27))
    assert vistas == [{LUNES: 2.0}] * 5


def test_el_mayorista_y_el_puesto_van_dia_por_dia_y_de_la_misma_variedad(carpeta):
    """En el mayorista la pantalla muestra papa blanca; aquí, yungay en los dos lados. Nueve semanas hasta el corte, y lo que sigue no."""
    doc = d.arma(carpeta, date(2026, 12, 28), AHORA)
    v = _por(doc["nodos"], "id", "consumo-papa")["visitas"]
    assert (v["variedad"], v["mayor"][-1], v["puesto"][-1]) == ("Papa yungay", ["2026-12-28", 5.5], ["2026-12-28", 7])
    assert "visitas" not in _por(doc["nodos"], "id", "precio-papa")
    serie = {date(2026, 12, 28) - timedelta(days=n): 1.234 for n in (-1, 0, 62, 63)}
    assert d.visitas(serie, {}, "Una", date(2026, 12, 28)) == {"variedad": "Una", "mayor": [["2026-10-27", 1.23], ["2026-12-28", 1.23]], "puesto": []}
    assert {c: (d.DE_CONSUMO[c][0], v) for c, v in d.MAYOR_DE.items()} == efectos_enlaces.PAREJAS, "las mismas con que se midió"


def test_el_promedio_de_los_cinco_es_de_las_variedades_medidas_y_pide_las_cinco(carpeta):
    """Al por mayor, la última semana: yungay 5,5 (y no la blanca, 2,5, ni el índice, 3), limón y cebolla 2,5, zanahoria y tomate 3. Son 3,3. En el puesto, 7."""
    nodos = d.arma(carpeta, date(2026, 12, 27), AHORA)["nodos"]
    dicen = {cual: _por(nodos, "id", f"{cual}-cinco") for cual in ("precio", "consumo")}
    assert {c: (n["hoy"], n["grupo"], n["lugar"]) for c, n in dicen.items()} == {
        "precio": ({"valor": 3.3, "fecha": "2026-12-27"}, "precio", "lima-mayor"), "consumo": ({"valor": 7, "fecha": "2026-12-27"}, "consumo", "15")}
    assert dicen["consumo"]["nombre"] == "Promedio de los cinco alimentos, precio al consumidor en Lima"
    otra = LUNES - d.SEMANA
    assert d.promedio([{LUNES: 1.0, otra: 2.0}, {LUNES: 4.0}]) == {otra: None, LUNES: 2.5} and d.promedio([{LUNES: None}, {LUNES: 4.0}]) == {LUNES: None}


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


def _calla(carpeta, desde, cuales=""):
    """La fuente deja de publicar ese día: todo lo suyo, o solo las series que terminan en ``cuales``."""
    for ruta in carpeta.glob("siea-*.csv.gz"):
        with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
            filas = list(csv.reader(f))[1:]
        _escribe(ruta, [x for x in filas if x[2] < desde or not x[0].endswith(cuales)])


@pytest.mark.skipif(not shutil.which("node"), reason="la revisión de la página corre en Node")
def test_si_la_fuente_calla_un_martes_la_pagina_sigue_y_dice_el_ultimo_dia_que_se_supo(carpeta, tmp_path):
    """Pasa casi todos los eneros, y todos los lunes en la mañana. Las semanas terminan en la última entera, para las toneladas y su precio; lo de después va por día."""
    _calla(carpeta, "2026-12-22")
    doc, ruta = d.arma(carpeta, date(2026, 12, 27), AHORA), tmp_path / "salida.json"
    llega, papa = (_por(doc["nodos"], "id", f"{x}-papa") for x in ("abasto", "precio"))
    assert (llega["hoy"], papa["hoy"]) == ({"valor": 140.0, "fecha": "2026-12-20"}, {"valor": 5.0, "fecha": "2026-12-20"})
    assert doc["origenes"][0]["semanas"][-1] == "2026-12-20" and doc["datosHasta"] == "2026-12-27", "un pronóstico hecho con el precio de ese lunes es de datos que la página tiene"
    assert (papa["reciente"]["fecha"], papa["reciente"]["valor"]) == ("2026-12-21", 2.5)
    ruta.write_text(json.dumps(doc), encoding="utf-8")
    assert d.revisa(ruta) == ""


@pytest.mark.parametrize("serie, corte, hasta", [
    ("2026-12-20", date(2026, 12, 27), "2026-12-27"), ("2026-12-20", date(2026, 12, 26), "2026-12-20"),
    ("2026-12-06", date(2026, 12, 26), "2026-12-20"),  # dos semanas sin cerrar: el precio del martes dice que la del 20 ya pasó
    ("2026-12-06", date(2026, 12, 27), "2026-12-27")])
def test_los_datos_llegan_hasta_el_domingo_de_la_semana_del_ultimo_precio(serie, corte, hasta):
    """Faltan las toneladas y calla el puesto: el pronóstico se hizo con el precio de ese martes."""
    assert d._ultimo_domingo([{"serie": [[serie, 1]], "reciente": {"fecha": "2026-12-22"}}, {"serie": [["2026-12-06", 1]]}], corte) == hasta


def test_de_un_alimento_sin_una_semana_entera_se_dice_de_que_semana_es_el_hueco():
    assert d.entera({LUNES: None, LUNES - d.SEMANA: None}) == LUNES
    sale = d.nodo("abasto-papa", d.MEDIDAS["abasto"], "Papa", {LUNES: None})["hoy"]
    assert sale == {"valor": None, "fecha": "2026-12-27", "motivo": "la última semana vino con días sin reportar"}


@pytest.mark.skipif(not shutil.which("node"), reason="la revisión de la página corre en Node")
@pytest.mark.parametrize("calla, hay", [("2026-12-21", False), ("2026-12-22", True)])
def test_si_solo_calla_la_variedad_su_precio_grande_no_va_y_su_pronostico_tampoco(carpeta, tmp_path, calla, hay):
    """La papa se sigue vendiendo en otras variedades, así que su índice sigue. Un precio de hace dos semanas en letra grande se lee como el de hoy."""
    _calla(carpeta, calla, d.VARIEDAD["papa"][0])
    doc, ruta = d.arma(carpeta, date(2026, 12, 27), AHORA), tmp_path / "salida.json"
    assert ("reciente" in _por(doc["nodos"], "id", "precio-papa")) is hay and "reciente" in _por(doc["nodos"], "id", "precio-limon")
    sale = {n: d.contrasta({**doc, "pronosticos": [{"nodo": n, "publicable": True, "corte": "2026-12-27", "semanas": []}]})["pronosticos"][0] for n in ("precio-papa", "precio-limon", "abasto-papa")}
    assert sale["precio-papa"]["publicable"] is hay and sale["precio-limon"]["publicable"] and sale["abasto-papa"]["publicable"], "de unas toneladas nunca hay día suelto"
    ruta.write_text(json.dumps(doc), encoding="utf-8")
    assert d.revisa(ruta) == ""


PAPA_27 = {"nodo": "abasto-papa", "corte": "2026-12-27", "semanas": [{"fecha": "2027-01-03"}]}


def test_lo_que_entrega_un_equipo_ocupa_su_lugar_y_deja_lo_demas(carpeta, tmp_path):
    doc, partes = d.arma(carpeta, date(2026, 12, 27), AHORA), tmp_path / "partes"
    partes.mkdir()
    medido = {"de": "lluvia", "a": "abasto-papa", "evidencia": "asociacion"}
    (partes / "efectos.json").write_text(json.dumps({"enlaces": [medido]}), encoding="utf-8")
    (partes / "pronosticos.json").write_text(json.dumps({"pronosticos": [PAPA_27], "examen": {"mejora": 7}}), encoding="utf-8")
    sale = d.con_partes(doc, partes)
    assert [e for e in sale["enlaces"] if (e["de"], e["a"]) == ("lluvia", "abasto-papa")] == [medido]
    assert len(sale["enlaces"]) == len(doc["enlaces"]) == 25 and sale["nodos"] == doc["nodos"]
    assert sale["pronosticos"] == [PAPA_27] and sale["examen"] == {"mejora": 7}
    assert doc["pronosticos"] == [] and doc["examen"] is None, "el de partida no cambia"


def test_lo_que_ya_paso_se_pone_al_unir_lo_de_los_equipos(carpeta, tmp_path):
    doc, partes = d.arma(carpeta, date(2026, 12, 29), AHORA), tmp_path / "partes"
    partes.mkdir()
    simple = {"nodo": "precio-papa", "corte": "2026-12-27", "semanas": [{"fecha": "2027-01-03", "p05": 2, "p10": 2.1, "p90": 2.8, "p95": 2.9}]}
    (partes / "pronosticos.json").write_text(json.dumps({"pronosticos": [simple]}), encoding="utf-8")
    assert d.con_partes(doc, partes)["pronosticos"][0]["paso"] == {"fecha": "2026-12-29", "valor": 3, "dentro": False, "dentro90": False}


def test_la_subida_y_la_bajada_de_un_mismo_precio_son_dos_vinculos():
    alza, baja = ({"de": "a", "a": "b", "sentido": s} for s in ("alza", "baja"))
    vacio = {"examen": None, **{lista: [] for lista in d.MISMO}}
    assert d.une(vacio, {"enlaces": [alza, baja]}, "efectos.json")["enlaces"] == [alza, baja]


@pytest.mark.parametrize("parte, dice", [({"enlace": []}, "enlace, que no es"), ({"pronosticos": [{"nodo": "a"}, {"nodo": "a"}]}, "repite algo en «pronosticos»")])
def test_una_entrega_que_no_se_entiende_dice_de_quien_es(carpeta, parte, dice):
    with pytest.raises(ValueError, match=f"efectos.json (trae|repite).*{dice.split('repite ')[-1]}"):
        d.une(d.arma(carpeta, date(2026, 12, 27), AHORA), parte, "efectos.json")


def test_el_documento_dice_de_donde_salieron_las_toneladas(carpeta):
    papa = _por(d.arma(carpeta, date(2026, 12, 27), AHORA)["origenes"], "nodo", "abasto-papa")
    assert [(x["nombre"], x["serie"]) for x in papa["departamentos"]] == [("Lima", [70, 140, 140, 140, 56])]
    assert [x["nombre"] for x in papa["provincias"]] == ["Barranca"] and papa["semanas"][-1] == "2026-12-27"


def test_el_ultimo_dia_dice_la_variedad_y_cuanto_costaba_cuatro_semanas_antes(carpeta):
    """La fixture llega al martes 29 y lo de después del corte no entra. La papa blanca vale 2,50 y costaba 1,50; la serie de la papa, que nadie paga, va en 3."""
    doc = d.arma(carpeta, date(2026, 12, 28), AHORA)
    assert _por(doc["nodos"], "id", "precio-papa")["reciente"] == {
        "fecha": "2026-12-28", "valor": 2.5, "variedad": "Papa blanca", "indice": 3, "antes": {"fecha": "2026-11-30", "valor": 1.5}, "normal": None, "usualesQueVienen": NADIE_SABE}
    zanahoria = _por(doc["nodos"], "id", "precio-zanahoria")["reciente"]
    assert (zanahoria["valor"], zanahoria["indice"], zanahoria["antes"]["valor"]) == (3, 3, 5)


def test_lo_usual_del_ultimo_dia_es_de_la_variedad_que_se_nombra_y_no_del_indice(carpeta, monkeypatch):
    vistas = []
    monkeypatch.setattr(d, "_de_ese_dia", lambda serie, dia, m, _: vistas.append((m.grupo, serie[LUNES], dia)) or {"valor": 1.0, "como": "x"})
    doc = d.arma(carpeta, date(2026, 12, 28), AHORA)
    assert vistas[0] == ("precio", 2.5, date(2026, 12, 28)) and _por(doc["nodos"], "id", "precio-papa")["reciente"]["normal"] == {"valor": 1.0, "como": "x"}
    assert "reciente" not in _por(doc["nodos"], "id", "abasto-papa"), "las toneladas de un día no se comparan con las de una semana"


def test_lo_que_se_paga_en_el_puesto_es_el_de_lima_y_de_la_variedad_que_se_sigue(carpeta):
    """El mismo archivo trae cada ciudad: en el Cusco la papa va a 1 y 2 soles, y en Lima a 6 y 7. Aquí no hay índice: la serie es la de esa variedad."""
    doc = d.arma(carpeta, date(2026, 12, 28), AHORA)
    papa = _por(doc["nodos"], "id", "consumo-papa")
    assert papa["reciente"] == {"fecha": "2026-12-28", "valor": 7, "variedad": "Papa yungay", "indice": 7, "antes": {"fecha": "2026-11-30", "valor": 6}, "normal": None, "usualesQueVienen": NADIE_SABE}
    assert (papa["grupo"], papa["lugar"], papa["hoy"]["valor"]) == ("consumo", "15", 7) and _por(doc["nodos"], "id", "precio-papa")["lugar"] == "lima-mayor"
    assert _por(doc["aportes"], "nodo", "consumo-papa")["total"] == 16.7
    assert {(e["de"], e["a"], e["evidencia"]) for e in doc["enlaces"] if e["a"].startswith("consumo")} == {(f"precio-{c}", f"consumo-{c}", "sin-dato") for c in d.ALIMENTOS}


def test_lo_usual_del_ultimo_dia_es_de_su_semana_y_no_de_la_anterior():
    """El limón: en lo usual hasta el domingo 27 y cuatro veces más el miércoles 30. Con la semana del 21 al lado, la pantalla diría que no pasó nada."""
    una = d.MEDIDAS["precio"]
    epoca = {n: LUNES + d.SEMANA - timedelta(days=364 * n) for n in (1, 2, 3)}
    serie = {dia + timedelta(days=k): 1.2042 * n for n, dia in epoca.items() for k in range(7)} | {epoca[3] - 3 * d.SEMANA + timedelta(days=k): 99.0 for k in range(7)}
    sale = d._de_ese_dia({**serie, date(2026, 12, 30): 5.0}, date(2026, 12, 30), una, d.Lleva(lambda v, desde, hasta: v * 10, lambda semana: ", descontada la inflación"))
    assert sale == {"valor": 24.08, "como": "mediana de la misma época en los 3 años anteriores, descontada la inflación", "anos": [2023, 2025]}, "el miércoles 30 es de 2026, aunque su semana termine en enero"
    assert d._de_ese_dia({date(2026, 12, 30): 5.0}, date(2026, 12, 30), una, d.TAL_CUAL) is None


def test_sin_precio_ese_dia_vale_el_anterior_y_se_dice_de_que_dia_es():
    serie = {LUNES - timedelta(days=30): 1.0, LUNES: 1.234, LUNES + timedelta(days=1): 9.0}
    sale = d.reciente(serie, serie, "Una", LUNES)
    assert (sale["valor"], sale["fecha"], sale["antes"]) == (1.23, "2026-12-21", {"fecha": "2026-11-21", "valor": 1.0})
    salto = d.reciente({**serie, LUNES + timedelta(days=1): 9.0}, {LUNES - timedelta(days=30): 1.0, LUNES: 1.234}, "Una", LUNES + timedelta(days=1))
    assert (salto["fecha"], salto["indice"]) == ("2026-12-21", 1.23), "el índice es el de ese mismo día, aunque ya haya otro"
    with pytest.raises(ValueError, match="«Una» no trae ningún precio hasta el 2026-11-23"):
        d.reciente(serie, {LUNES: 1.0}, "Una", LUNES)


def test_lo_usual_va_semana_a_semana(tmp_path):
    """Tres años con 1, 2 y 9 en la época de la última semana: 4. Diez semanas antes no hay años con qué comparar."""
    hace = {LUNES - timedelta(days=364 * n): v for n, v in ((1, 1.0), (2, 2.0), (3, 9.0))}
    sale = d.nodo("abasto-papa", d.MEDIDAS["abasto"], "Papa", {**hace, LUNES - 10 * d.SEMANA: 7.0, LUNES: 50.0})["usuales"]
    assert sale[-1] == ["2026-12-27", 4] and sale[-2] == ["2026-10-18", None]


def test_lo_usual_de_las_semanas_que_vienen_es_el_de_su_epoca():
    """El limón sube cada enero: lo usual de dentro de tres semanas no es el de hoy."""
    enero = {LUNES + 3 * d.SEMANA - timedelta(days=364 * n): 9.0 for n in (1, 2, 3)}
    hoy = {LUNES - timedelta(days=364 * n): 2.0 for n in (1, 2, 3)}
    sale = d.nodo("precio-limon", d.MEDIDAS["precio"], "Limón", {**hoy, **enero, LUNES: 5.0})
    assert sale["usuales"][-1] == ["2026-12-27", 2.0] and sale["usualesQueVienen"] == [["2027-01-03", 5.5], ["2027-01-10", 5.5], ["2027-01-17", 9.0], ["2027-01-24", 9.0]]
    assert "usualesQueVienen" not in d.nodo("abasto-limon", d.MEDIDAS["abasto"], "Limón", {**hoy, LUNES: 5.0}), "de las toneladas no se dice"


PRECIO, TRES_ANIOS = d.MEDIDAS["precio"], 154


def _tres_anios_a_un_sol(*despues, desde=date(2022, 1, 3)):
    """A un sol tres años, justos para que lo usual se pueda decir desde la primera semana que sigue, y luego lo que se pida, semana por semana."""
    return {desde + d.SEMANA * n: 1.0 for n in range(-TRES_ANIOS, 0)} | {desde + d.SEMANA * n: v for n, v in enumerate(despues)}


def test_un_precio_suele_quedar_entre_las_veces_que_dejan_una_semana_de_cada_diez_a_cada_lado(monkeypatch):
    """De 1,00 a 1,49 veces lo usual: el corte de 10 cae en 1,049 y el de 90 en 1,441. La última, al triple, es la que se mira y no fija su propia vara."""
    monkeypatch.setattr(o, "CASOS", 50)
    serie = _tres_anios_a_un_sol(*(1 + n / 100 for n in range(50)), 3.0)
    assert d.suele(serie, PRECIO, d.TAL_CUAL) == [1.05, 1.44]
    assert d.suele(serie, PRECIO, d.Lleva(lambda v, desde, hasta: v * 2, lambda semana: "")) == [0.52, 0.72], "contra lo usual con la inflación puesta"


def test_con_una_semana_menos_de_las_que_hacen_falta_no_se_dice_entre_que_y_que(monkeypatch):
    monkeypatch.setattr(o, "CASOS", 11)
    assert d.suele(_tres_anios_a_un_sol(*[2.0] * 12), PRECIO, d.TAL_CUAL) == [2.0, 2.0]
    assert d.suele(_tres_anios_a_un_sol(*[2.0] * 11), PRECIO, d.TAL_CUAL) is None, "la que se mira no cuenta"
    assert d.suele(_tres_anios_a_un_sol(*[2.0] * 4, None, *[2.0] * 7), PRECIO, d.TAL_CUAL) is None, "una semana sin precio no es un caso"


def test_lo_corriente_de_un_precio_termina_donde_empieza_la_emergencia(monkeypatch):
    monkeypatch.setattr(o, "CASOS", 10)
    serie = _tres_anios_a_un_sol(*[2.0] * 10, *[9.0] * 30, desde=o.CALMA - d.SEMANA * 10)
    assert d.suele(serie, PRECIO, d.TAL_CUAL) == [2.0, 2.0]


def test_los_diez_precios_dicen_entre_que_y_que_se_mueven_y_las_toneladas_no(carpeta, monkeypatch):
    """Cada uno con su serie semanal: con seis semanas de historia no se puede decir de ninguno, y va null."""
    assert {n["id"]: n["suele"] for n in d.arma(carpeta, date(2026, 12, 28), AHORA)["nodos"] if "suele" in n} == {f"{g}-{c}": None for g in d.PRECIOS for c in (*d.ALIMENTOS, "cinco")}
    monkeypatch.setattr(d, "suele", lambda serie, m, lleva: [m.grupo, serie[LUNES], lleva.dice(LUNES)])
    nodos = d.arma(carpeta, date(2026, 12, 28), AHORA)["nodos"]
    assert _por(nodos, "id", "precio-papa")["suele"] == ["precio", 3, ", descontada la inflación"] and _por(nodos, "id", "consumo-limon")["suele"][:2] == ["consumo", 7]


def test_en_navidad_las_toneladas_se_comparan_con_navidades_y_los_precios_con_la_epoca():
    """En cada Navidad llegan 50 t y en las semanas de al lado, 100. Sin apartarlas, lo usual de la Navidad sería 80 o 90 y toda Navidad parecería una emergencia."""
    hace = {s: 50.0 if o.fiesta(s) == "Navidad" else 100.0 for s in o.vecinas(LUNES)}
    toneladas = d.usual(hace, LUNES, d.MEDIDAS["abasto"])
    assert toneladas["valor"] == 50 and toneladas["como"] == "promedio de la semana de Navidad en los 5 años anteriores"
    assert d.usual(hace, LUNES, d.MEDIDAS["precio"]) == {"valor": 100.0, "como": "mediana de la misma época en los 5 años anteriores", "anos": [2021, 2025]}


def test_la_semana_que_termina_en_enero_es_del_anio_nuevo():
    hace = {LUNES + d.SEMANA - timedelta(days=364 * n): 2.0 for n in (1, 2, 3)}
    assert d.usual(hace, LUNES + d.SEMANA, d.MEDIDAS["precio"])["anos"] == [2024, 2026]


def test_lo_usual_de_las_que_vienen_va_tambien_en_la_variedad_del_precio_grande(carpeta, monkeypatch):
    """El kilo que se muestra es de papa blanca, que suele costar 4: los 2 de todas las papas juntas no son su precio."""
    def dias(ruta, series, lugar):
        return {s: {LUNES + timedelta(days=k - 364 * n): 2.0 + 2 * ("." in s.split(".", 1)[1]) for n in range(4) for k in range(-35, 7)} for s in series}
    monkeypatch.setattr(d, "dias", dias)
    papa = _por(d._precio(carpeta, date(2026, 12, 27), "precio", d.TAL_CUAL, {})[0], "id", "precio-papa")
    assert papa["usualesQueVienen"][0] == ["2027-01-03", 2.0] and papa["reciente"]["usualesQueVienen"][0] == ["2027-01-03", 4.0]
    assert [f for f, _ in papa["reciente"]["usualesQueVienen"]] == ["2027-01-03", "2027-01-10", "2027-01-17", "2027-01-24"]


def test_un_dia_suelto_se_compara_con_ese_mismo_dia_de_las_cinco_semanas_anteriores(carpeta, monkeypatch):
    """Un lunes de 9 t después de lunes de 1 a 5 t y martes de 100. El domingo 27 ya está en su semana; y con cuatro lunes no se dice nada."""
    por_dia = {LUNES + timedelta(days=7 - 7 * n): float(n) for n in range(1, 6)} | {LUNES + timedelta(days=8 - 7 * n): 100.0 for n in range(1, 6)}
    lunes, martes = LUNES + d.SEMANA, LUNES + timedelta(days=8)
    por_dia |= {lunes: 9.0, martes: 50.0} | {lunes - timedelta(days=1 + 7 * n): 3.0 for n in range(6)}
    assert d.sueltos(por_dia, lunes - timedelta(days=1), lunes) == [{"fecha": "2026-12-28", "valor": 9, "desde": 1, "hasta": 5}]
    assert [x["desde"] for x in d.sueltos(por_dia, lunes - timedelta(days=1), martes)] == [1, 100]
    del por_dia[lunes - 5 * d.SEMANA]
    assert d.sueltos(por_dia, lunes - timedelta(days=1), lunes) == []
    monkeypatch.setattr(d, "IGUALES", 1)  # con una sola semana de vara también los días de la semana cerrada tendrían con qué compararse
    suyos = _por(d.arma(carpeta, date(2026, 12, 29), AHORA)["nodos"], "id", "abasto-papa")["sueltos"]
    assert [x["fecha"] for x in suyos] == ["2026-12-28", "2026-12-29"]


@pytest.mark.parametrize("lima, hay", [(11, True), (10, True), (9, False)])
def test_el_calor_de_los_valles_solo_se_pregunta_de_lo_que_sale_de_ahi(lima, hay):
    origen = {"departamentos": [{"lugar": "15", "usual": [lima, None]}, {"lugar": "20", "usual": [0, 100 - lima]}]}
    assert ("calor>abasto-limon" in [e["id"] for e in d.pendientes("limon", "Limón", origen)]) is hay


# --- El calor en los valles de la región Lima ------------------------------------------------------------------------------

def test_las_noches_pesan_por_hectareas_y_no_mezclan_la_maxima_ni_la_sierra(tmp_path):
    """Un valle con siete hectáreas a 25 °C y tres con una a 20: 23,5 °C. Oyón (1507), a 3 °C, y Huaura (1508), que mezcla valle y altura, no cuentan."""
    _clima(tmp_path, [("1501", LUNES, 20.0), ("1502", LUNES, 25.0), ("1505", LUNES, 20.0), ("1506", LUNES, 20.0), ("1508", LUNES, 14.0), ("1507", LUNES, 3.0)],
           hectareas=(1, 7, 1, 1))
    assert calor.noches(tmp_path) == {LUNES: pytest.approx(23.5)}


def test_la_semana_en_que_falta_un_valle_no_sale(tmp_path):
    antes = LUNES - d.SEMANA
    _clima(tmp_path, [(v, antes, 20.0) for v in calor.VALLES] + [(v, LUNES, 30.0) for v in calor.VALLES[1:]])
    assert list(calor.noches(tmp_path)) == [antes]


def test_sin_los_valles_o_sin_sus_hectareas_falla_con_el_nombre(tmp_path):
    _clima(tmp_path, [("1507", LUNES, 3.0)])
    with pytest.raises(ValueError, match=f"no trae {calor.SERIE}"):
        calor.noches(tmp_path)
    (tmp_path / calor.HECTAREAS).write_text("lugar,alimento,hectareas_2012\n1501,papa,3\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no trae la papa de 1502, 1505, 1506"):
        calor.noches(tmp_path)


def test_el_nodo_del_calor_llega_hasta_la_ultima_semana_entera_y_dice_que_es_estimado(carpeta):
    assert _por(d.arma(carpeta, date(2026, 12, 27), AHORA)["nodos"], "id", "calor")["hoy"] == {"valor": 20.0, "fecha": "2026-12-27"}
    nodo = _por(d.arma(carpeta, date(2026, 12, 27), AHORA)["nodos"], "id", "calor")
    assert nodo["fuente"]["institucion"].startswith("Estimado con datos de SENAMHI") and nodo["lugar"] == "valles-de-lima"
    assert calor.hasta({LUNES: 1.0}, date(2026, 12, 26)) == {} and calor.hasta({LUNES: 1.0}, date(2026, 12, 27)) == {LUNES: 1.0}


# --- Lo que pasó después de hacerse un pronóstico --------------------------------------------------------------------------

@pytest.mark.parametrize("indice, dentro, dentro90", [(4.0, True, True), (3.0, True, True), (4.01, False, True), (2.99, False, True), (5.0, False, True), (2.0, False, True), (5.01, False, False), (1.99, False, False)])
def test_lo_que_ya_paso_va_al_lado_del_pronostico_tambien_si_lo_desmiente(indice, dentro, dentro90):
    """El miércoles 30 cae en la primera semana, de 2 a 5 soles, y se dibuja de 3 a 4; la segunda, de 0 a 99, no tiene que salvarlo. Fuera de lo que se dibuja no
    es fuera de todo: eso pasa 2 de cada 10 veces y el pronóstico sigue."""
    semanas = [{"fecha": "2027-01-03", "p05": 2.0, "p10": 3.0, "p90": 4.0, "p95": 5.0}, {"fecha": "2027-01-10", "p05": 0.0, "p10": 0.0, "p90": 99.0, "p95": 99.0}]
    doc = {"nodos": [{"id": "precio", "reciente": {"fecha": "2026-12-30", "valor": 77, "indice": indice}}, {"id": "abasto", "serie": [["2026-12-20", 1], ["2026-12-27", 3], ["2027-01-03", None]]}],
           "pronosticos": [{"nodo": "precio", "corte": "2026-12-27", "semanas": semanas}, {"nodo": "abasto", "corte": "2026-12-27", "semanas": semanas}]}
    precio, abasto = d.contrasta(doc)["pronosticos"]
    assert precio["paso"] == {"fecha": "2026-12-30", "valor": indice, "dentro": dentro, "dentro90": dentro90}
    assert precio.get("publicable") is (None if dentro90 else False) and ("se salió de su rango" in precio.get("motivo", "")) is not dentro90
    assert "paso" not in abasto and "paso" not in doc["pronosticos"][0], "el de partida no cambia"
    doc["nodos"][1]["serie"][-1] = ["2027-01-03", indice]
    assert d.contrasta(doc)["pronosticos"][1]["paso"] == {"fecha": "2027-01-03", "valor": indice, "dentro": dentro, "dentro90": dentro90}, "las toneladas, con su semana siguiente"
    doc["pronosticos"][0]["corte"] = "2026-12-30"
    assert "paso" not in d.contrasta(doc)["pronosticos"][0], "lo que el pronóstico ya sabía no lo prueba"


def _punto(km, desde="2026-12-26", via="PE-1S", lugar="0402", que="huaico"):
    return {"via": via, "lugar": lugar, "km": km, "desde": desde, "que": que}


def test_puntos_seguidos_de_una_via_son_un_solo_cierre():
    """El caso del 31 de diciembre entre Atico y Ocoña, en desorden como llega. El kilómetro es texto: 1111 va después de 709."""
    salen = d.cierres([_punto("782"), _punto("736", "2026-12-28"), _punto("709", "2026-12-25", lugar="0403"), _punto("1111", "2026-12-29", que="colapso de puente")])
    assert salen == [{"via": "PE-1S", "lugar": "0403", "km": "709", "hasta": "782", "desde": "2026-12-25", "que": "3 puntos dañados", "puntos": 3},
                     {**_punto("1111", "2026-12-29", que="colapso de puente"), "puntos": 1}]


@pytest.mark.parametrize(("dicen", "sale"), [
    (["entre Atico y Ocoña, en La Planchada", "entre Atico y Ocoña"], "entre Atico y Ocoña"), (["entre Atico y Ocoña", "entre Chala y Atico"], None), (["entre Atico y Ocoña", None], None), ([None, None], None)])
def test_el_tramo_dice_entre_que_lugares_esta_solo_si_todos_sus_puntos_coinciden(dicen, sale):
    puntos = [{**_punto(km), **({"entre": x} if x else {})} for km, x in zip(("709", "736"), dicen, strict=True)]
    assert d.cierres(puntos)[0].get("entre") == sale


@pytest.mark.parametrize(("otro", "cuantos"), [(_punto("750"), 1), (_punto("751"), 2), (_punto("700", via="PE-1N"), 2), (_punto(None), 2)])
def test_cincuenta_kilometros_otra_via_o_sin_kilometro(otro, cuantos):
    assert len(d.cierres([_punto("700"), otro])) == cuantos


@pytest.mark.parametrize(("son", "sale"), [((True, True), True), ((True, None), None), ((None, None), None)])
def test_un_tramo_es_de_una_protesta_solo_si_lo_son_todos_sus_puntos(son, sale):
    puntos = [{**_punto(km), **({"protesta": x} if x else {})} for km, x in zip(("709", "736"), son, strict=True)]
    assert d.cierres(puntos)[0].get("protesta") is sale


def test_los_limites_de_los_cultivos_entran_como_una_parte_y_sin_ella_no_estan(carpeta, tmp_path):
    doc = d.arma(carpeta, date(2026, 12, 27), AHORA)
    assert "limites" not in d.con_partes(doc, tmp_path)
    (tmp_path / "limites.json").write_text(json.dumps({"limites": [{"regla": "papa-noche", "hasta": "2026-12-27"}]}), encoding="utf-8")
    assert d.con_partes(doc, tmp_path)["limites"] == [{"regla": "papa-noche", "hasta": "2026-12-27"}]


def test_lo_que_caduco_no_llega_a_la_pagina_y_lo_demas_si():
    """De una temperatura de hace 14 días la revisión de la página todavía pasa; de 15, rechaza el documento entero. Y de un pronóstico cuya última semana ya cerró."""
    def con(pronosticos, limites):
        return {"datosHasta": "2026-12-27", "pronosticos": [{"semanas": [{"fecha": "2026-12-06"}, {"fecha": f}]} for f in pronosticos], "limites": [{"hasta": f} for f in limites]}
    assert d.vigente(con(["2026-12-27", "2027-01-03"], ["2026-12-13", "2026-12-12", "2026-12-27", None])) == con(["2027-01-03"], ["2026-12-13", "2026-12-27", None])
    for lista in ("sustitutos", "caras"):
        assert d.vigente({**con([], []), lista: [{"hasta": "2026-12-12"}, {"hasta": "2026-12-13"}]})[lista] == [{"hasta": "2026-12-13"}]


@pytest.mark.parametrize("generado, publicable, queda", [("2027-01-13T04:59:00Z", True, True), ("2027-01-13T05:00:00Z", True, False), ("2027-01-05T15:00:00Z", False, False)])
def test_la_probabilidad_de_subir_caduca_el_martes_y_el_pronostico_sigue(generado, publicable, queda):
    """La medianoche es la de Lima. Y si lo que pasó desmintió al pronóstico, tampoco va su probabilidad."""
    p = {"nodo": "consumo-limon", "publicable": publicable, "semanas": [{"fecha": "2027-01-10"}, {"fecha": "2027-01-31"}]}
    sale = d.vigente({"datosHasta": "2027-01-10", "generado": generado, "pronosticos": [{**p, "alza": {"vale": "2027-01-12"}}]})["pronosticos"]
    assert sale == [{**p, "alza": {"vale": "2027-01-12"}} if queda else p]


@pytest.mark.parametrize(("generado", "sale"), [("2028-02-05T12:00:00Z", True), ("2028-02-06T04:59:00Z", True), ("2028-02-06T05:01:00Z", False)])
def test_la_cuenta_de_cada_enero_se_va_sola_a_los_400_dias_y_no_se_lleva_la_pagina(carpeta, tmp_path, generado, sale):
    """Viene con el código: si nadie la rehace, la revisión de la página rechazaría el documento entero. El día 400 es el 5 de febrero de 2028, en Lima."""
    (tmp_path / "menos-llega.json").write_text(json.dumps({"menosLlega": {"hecha": "2027-01-01", "frase": "una"}}), encoding="utf-8")
    doc = d.con_partes({**d.arma(carpeta, date(2026, 12, 27), AHORA), "generado": generado}, tmp_path)
    assert ("menosLlega" in doc) == sale and doc["examen"] is None and len(doc["nodos"]) > 10


def test_al_unir_lo_de_los_equipos_cada_origen_dice_cuanto_mando(carpeta, tmp_path):
    """En la fixture todo sale de Barranca, y no hay tres años para decir cuánto suele."""
    (tmp_path / "caminos.json").write_text(json.dumps({"caminos": [{"nodo": "abasto-papa", "fecha": "2026-12-27", "origenes": [{"lugar": "1502", "parte": 11}]}]}), encoding="utf-8")
    assert d.con_partes(d.arma(carpeta, date(2026, 12, 27), AHORA), tmp_path)["caminos"][0]["origenes"] == [{"lugar": "1502", "parte": 11, "ahora": 100.0}]


def test_al_unir_lo_de_los_equipos_los_puntos_ya_van_como_cierres(carpeta, tmp_path):
    doc, partes = d.arma(carpeta, date(2026, 12, 27), AHORA), tmp_path / "partes"
    partes.mkdir()
    suelto = {"lugar": "otros", "nombre": "Otros", "parte": 40}
    (partes / "caminos.json").write_text(json.dumps({"caminos": [{"nodo": "abasto-papa", "fecha": "2026-12-27", "origenes": [
        {"lugar": "0401", "nombre": "Arequipa", "parte": 60, "desvio": "abierto", "cortes": [_punto("709"), _punto("736")], "restringida": [_punto("900"), _punto("901")]}, suelto]}]}), encoding="utf-8")
    de_arequipa, otros = d.con_partes(doc, partes)["caminos"][0]["origenes"]
    assert [(c["km"], c["hasta"], c["puntos"]) for c in de_arequipa["cortes"]] == [("709", "736", 2)] and len(de_arequipa["restringida"]) == 1 and otros == suelto
    assert "ahora" not in de_arequipa, "no mandó papa en las últimas semanas"


@pytest.mark.parametrize("origen, dia, sale", [
    ({"cortes": ["uno"], "desvio": "abierto"}, "2026-12-13", True), ({"cortes": ["uno"], "desvio": "abierto"}, "2026-12-12", False), ({"cortes": ["uno"], "desvio": "abierto"}, "2026-12-30", True),
    ({"cortes": [], "desvio": "abierto"}, "2026-12-27", False), ({"cortes": ["uno"], "desvio": "cortado"}, "2026-12-27", False), ({}, "2026-12-27", False)])
def test_la_vuelta_solo_se_cuenta_donde_hay_que_darla_y_con_el_diesel_de_estos_dias(origen, dia, sale):
    viaje = {"pct": {"juntos": 138}, "hoy": {"fecha": dia, "valor": 21.1}}
    origenes = [{"lugar": "0401", **origen}, {"lugar": "1001", "cortes": ["otro"], "desvio": "abierto"}]
    doc = d._con_viaje({"datosHasta": "2026-12-27", "viajes": [{"lugar": "0401", **viaje}], "caminos": [{"nodo": "abasto-papa", "origenes": origenes}]})
    assert doc == {"datosHasta": "2026-12-27", "caminos": [{"nodo": "abasto-papa", "origenes": [{**origenes[0], **({"viaje": viaje} if sale else {})}, origenes[1]]}]}


def test_cada_origen_dice_lo_mismo_que_la_tabla_en_sus_cuatro_semanas():
    """Arequipa mandó 20 de las 100 toneladas de las últimas cuatro semanas: 76 son de otros y 4 vinieron sin lugar. En esas suele mandar 3 de las 120 de los departamentos.
    Lo de antes no cuenta, y ``parte``, que es de las semanas de alrededor del reporte, no se toca."""
    def lugar(codigo, serie, usual):
        return {"lugar": codigo, "serie": serie, "usual": usual}
    papa = {"nodo": "abasto-papa", "departamentos": [lugar("04", [900, 5, 5, None, 12], [800, 1, 1, 1, 2]), lugar("10", [0, 19, 19, 19, 17], [0, 30, 30, 30, 25])],
            "sinLugar": [900, 1, 1, None, 2], "provincias": [lugar("0401", [900, 5, 5, None, 10], [800, 1, 1, 1, 0])]}
    suyos = [{"lugar": "0401", "parte": 4}, {"lugar": "1001", "parte": 90}, {"lugar": "otros", "parte": 6}]
    doc = {"origenes": [papa], "caminos": [{"nodo": "abasto-papa", "origenes": suyos}, {"nodo": "abasto-limon", "origenes": suyos}]}
    sale = d._con_lo_que_pesan(doc)["caminos"]
    assert sale[0]["origenes"] == [{"lugar": "0401", "parte": 4, "ahora": 20.0, "suele": 2.5}, *suyos[1:]] and sale[1] == doc["caminos"][1]
    sin_llegar, sin_usual = ({**papa, "departamentos": [lugar("04", *de)], "sinLugar": [1, 0, 0, 0, 0]} for de in (([9, 0, 0, 0, 0], [9, 1, 1, 1, 1]), ([9, 20, 20, 20, 20], [None] * 5)))
    assert d._pesan(sin_llegar) == {"0401": {"suele": 75.0}}, "cuatro semanas sin nada no se reparten"
    assert d._pesan(sin_usual) == {"0401": {"ahora": 25.0}}, "sin tres años no se sabe cuánto suele"


@pytest.fixture
def con_basicos(carpeta, tmp_path):
    """Los 19 del lunes 28 de diciembre, con la firma que viene con el código. Huánuco calla."""
    firma, cambio = sello.firma_de(sello.FIRMA), {"p05": -3.11, "p10": -2.1, "p25": 0.0, "p50": 3.0, "p75": 5.0, "p90": 8.9, "p95": 11.0}
    calla = {"10": (None, "su último precio es del 18")}
    salen = [sello.a_la_pantalla(x, *calla.get(x, (cambio, "")), firma, date(2026, 12, 28)) for x in canasta.pesos()]
    (tmp_path / "canasta.json").write_text(json.dumps({"basicos": salen}), encoding="utf-8")
    return d.con_partes(d.arma(carpeta, date(2026, 12, 27), AHORA), tmp_path)


def test_lo_basico_por_departamento_pasa_la_revision_de_la_pagina(con_basicos, tmp_path):
    (tmp_path / "salida.json").write_text(json.dumps(con_basicos), encoding="utf-8")
    assert d.revisa(tmp_path / "salida.json") == "" and len(con_basicos["basicos"]) == 19
    assert [x["nombre"] for x in con_basicos["basicos"] if not x["publicable"]] == ["Huánuco"]


@pytest.mark.parametrize(("generado", "quedan"), [("2027-01-06T04:59:00Z", 19), ("2027-01-06T05:00:00Z", 0)])
def test_las_proximas_cuatro_semanas_lo_son_hasta_el_martes_que_sigue(con_basicos, generado, quedan):
    """A más tardar ese martes, en Lima, hay otro sello."""
    assert len(d.vigente({**con_basicos, "generado": generado})["basicos"]) == quedan


@pytest.fixture(scope="module")
def dura():
    """Del Informe Técnico N.° 23 del ENFEN: de enero a setiembre de 2027, con datos al 29 de diciembre."""
    suyo = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "cadenas" / "enfen-duracion.json.gz").read_bytes()))
    return datos_duracion.del_sitio(cadenas_enfen.como_el_sitio(suyo["comunicado"], suyo["informe"], "https://enfen.imarpe.gob.pe/informe-23", date(2027, 1, 1)), lambda _: None)


@pytest.mark.parametrize(("generado", "primero", "quedan"), [
    ("2027-01-01T05:00:00Z", "2027-01", 9), ("2027-02-01T04:59:00Z", "2027-01", 9), ("2027-02-01T05:00:00Z", "2027-02", 8), ("2027-02-03T04:59:00Z", "2027-02", 8)])
def test_cuanto_dura_el_nino_sale_sin_los_meses_que_ya_pasaron_y_la_pagina_lo_acepta(carpeta, tmp_path, dura, generado, primero, quedan):
    """A las 04:59 de Londres en Lima es todavía el mes anterior, o el 2 de febrero, el último día que vale."""
    (tmp_path / "duracion.json").write_text(json.dumps({"duracion": [dura]}), encoding="utf-8")
    doc = d.con_partes({**d.arma(carpeta, date(2026, 12, 27), AHORA), "generado": generado}, tmp_path)
    (sale,) = doc["duracion"]
    assert (sale["meses"][0]["mes"], len(sale["meses"])) == (primero, quedan) and {**sale, "meses": dura["meses"]} == dura
    (tmp_path / "salida").write_text(json.dumps(doc), encoding="utf-8")
    assert d.revisa(tmp_path / "salida") == ""


def test_sin_un_informe_nuevo_en_cinco_semanas_o_sin_meses_por_venir_no_se_dice_cuanto_dura(dura):
    def quedan(generado, **cambia):
        return d.vigente({"generado": generado, "datosHasta": "2026-12-27", "nodos": [], "pronosticos": [], "duracion": [{**dura, **cambia}]})["duracion"]
    assert len(quedan("2027-02-03T04:59:00Z")) == 1 and quedan("2027-02-03T05:00:00Z") == []
    assert quedan("2027-10-01T05:00:00Z", vence="2027-10-20") == [] and "duracion" not in d.vigente({"generado": "2027-01-01T05:00:00Z", "datosHasta": "2026-12-27", "nodos": [], "pronosticos": []})


@pytest.mark.parametrize(("generado", "caminos"), [("2028-01-01T04:59:00Z", ["1998", "1983", "largo"]), ("2028-01-01T05:00:00Z", [])])
def test_en_enero_de_2028_la_tabla_del_enfen_sigue_y_los_tres_caminos_se_van(dura, generado, caminos):
    """Son de 2027: «termina en agosto» hablaría de un mes que ya pasó. A las 04:59 de Londres en Lima es todavía 2027."""
    meses = [{**dura["meses"][-1], "mes": mes} for mes in ("2027-12", "2028-01", "2028-02")]
    (sale,) = d.vigente({"generado": generado, "datosHasta": "2027-12-26", "nodos": [], "pronosticos": [], "duracion": [{**dura, "vence": "2028-01-31", "meses": meses}]})["duracion"]
    assert [c["id"] for c in sale["caminos"]] == caminos and sale["meses"][-1]["mes"] == "2028-02"


@pytest.mark.parametrize("cambia, quedan", [
    ({}, 1), ({"duracion": []}, 0), ({"duracion": None}, 0), ({"generado": "2027-12-20T12:00:01Z", "meses": ["2028-01"]}, 0), ({"datosHasta": "2027-12-30"}, 1), ({"datosHasta": "2027-12-31"}, 0), ({"generado": "2028-01-01T04:59:00Z"}, 1), ({"generado": "2028-01-01T05:00:00Z"}, 0)])
def test_el_calendario_de_siembras_calla_sin_una_tabla_del_enfen_de_ese_ano_y_el_1_de_enero_que_sigue(dura, cambia, quedan):
    """Su última temperatura es del 16 de diciembre de 2027: el 30 va, el 31 no. El año cambia a la medianoche de Lima. Con la tabla vencida tampoco va: aquí ``vence`` se corre para mirar lo demás."""
    tabla = {**dura, "vence": "2028-01-20", "meses": [{"mes": m} for m in cambia.get("meses", ["2027-12", "2028-01"])]}
    doc = {"generado": "2027-12-20T12:00:00Z", "datosHasta": "2027-12-19", "nodos": [], "pronosticos": [], "duracion": [tabla], "calendario": [{"ano": 2027, "hasta": "2027-12-16"}], **cambia}
    assert len(d.vigente({k: v for k, v in doc.items() if v is not None and k != "meses"})["calendario"]) == quedan
    assert d.vigente({**doc, "duracion": [{**tabla, "vence": "2027-12-19"}]})["calendario"] == []


@pytest.mark.parametrize("meses, generado, sale", [(["2027-12"], "2027-12-20T12:00:00Z", True), ([], "2027-12-20T12:00:00Z", False), (["2027-12", "2028-01"], "2028-01-01T05:00:00Z", False)])
def test_el_limon_que_solo_trae_aquellas_cosechas_sale_al_lado_de_la_tabla_aunque_los_demas_callen(dura, meses, generado, sale):
    """No dice nada de este año: no trae ``ano`` ni ``hasta``. El 2 de enero de 2027 esa falta tumbó la parte entera, y la página salió sin la papa, el tomate ni la cebolla."""
    limon, papa = {"alimento": "limon", "entonces": {"anos": []}}, {"alimento": "papa", "ano": 2027, "hasta": "2027-10-01"}
    tabla = {**dura, "vence": "2028-01-20", "meses": [{"mes": m} for m in meses]}
    doc = {"generado": generado, "datosHasta": "2027-12-19", "nodos": [], "pronosticos": [], "duracion": [tabla], "calendario": [papa, limon]}
    assert d.vigente(doc)["calendario"] == ([limon] if sale else [])


@pytest.mark.parametrize(("generado", "sigue"), [("2027-04-01T04:59:00Z", True), ("2027-04-01T05:00:00Z", False)])
def test_que_los_tres_anos_se_quedan_cortos_se_dice_solo_hasta_marzo(dura, generado, sigue):
    suyo = {"ano": 2027, "hasta": "2027-03-28", "piso": "Hasta marzo, …"}
    (sale,) = d.vigente({"generado": generado, "datosHasta": "2027-03-28", "nodos": [], "pronosticos": [], "duracion": [{**dura, "vence": "2027-04-20"}], "calendario": [suyo]})["calendario"]
    assert sale == {k: v for k, v in suyo.items() if sigue or k != "piso"}


#: Las cajas de la cadena que no esperan nada de 2027 desde el primer día: su frase habla de lo que ya pasó o de lo de afuera.
SIN_2027 = {"caminos", "salud", "combustible"}


@pytest.mark.parametrize(("generado", "dicen", "calladas"), [
    ("2027-01-02T04:59:00Z", 11, set()), ("2027-01-16T04:59:00Z", 11, set()), ("2027-01-16T05:00:00Z", 8, {"mar", "calor", "lluvia"}),
    ("2027-02-02T05:00:00Z", 6, {"mar", "calor", "lluvia", "precios"}), ("2027-04-01T04:59:00Z", 6, {"mar", "calor", "lluvia", "precios"}), ("2027-04-01T05:00:00Z", 0, set())])
def test_la_cadena_de_el_nino_pasa_la_revision_cada_dia_que_algo_vence(carpeta, tmp_path, generado, dicen, calladas):
    """La parte de verdad, con firma. El ENFEN publica el 15 de enero y el INEI el 1 de febrero: al día siguiente su caja queda con lo que ya pasó. La pobreza no tiene con qué compararse y se va entera. El 1 de abril, ninguna."""
    (x,) = json.loads((d.REPO / "python/enso/data/cadenas/partes/arrastre.json").read_text(encoding="utf-8"))["arrastre"]
    partes = tmp_path / "partes"
    partes.mkdir()
    (partes / "arrastre.json").write_text(json.dumps({"arrastre": [{**x, "firma": "revisión aparte"}]}), encoding="utf-8")
    doc = d.con_partes({**d.arma(carpeta, date(2026, 12, 27), AHORA), "generado": generado}, partes)
    cajas = [c for sale in doc["arrastre"] for c in sale["cajas"]]
    assert sum("esperado" in c for c in cajas) == dicen and {c["id"] for c in cajas if "esperado" not in c} == (calladas | SIN_2027 if dicen else set())
    (tmp_path / "salida").write_text(json.dumps(doc), encoding="utf-8")
    assert d.revisa(tmp_path / "salida") == ""


def test_la_revision_mira_la_cadena_que_sale_del_publicador(carpeta, tmp_path):
    """Lo de arriba no dice nada si la revisión no llega a la cadena: con una cifra sin quién la dijo, la rechaza."""
    parte = json.loads((d.REPO / "python/enso/data/cadenas/partes/arrastre.json").read_text(encoding="utf-8"))
    parte["arrastre"][0].update(firma="revisión aparte")
    parte["arrastre"][0]["cajas"][0]["esperado"]["quien"] = ""
    (tmp_path / "salida").write_text(json.dumps({**d.arma(carpeta, date(2026, 12, 27), AHORA), "generado": "2027-01-02T04:59:00Z", **parte}), encoding="utf-8")
    assert d.revisa(tmp_path / "salida").startswith("K25: la caja «mar»")


@pytest.mark.parametrize(("generado", "con_cadena", "hechos", "en_caja"), [
    ("2027-01-02T04:59:00Z", True, 8, 8), ("2027-01-02T04:59:00Z", False, 8, 0), ("2027-03-01T04:59:00Z", True, 8, 8), ("2027-03-01T05:00:00Z", True, 6, 6),
    ("2027-04-01T04:59:00Z", True, 6, 6), ("2027-04-01T05:00:00Z", True, 0, 0)])
def test_como_se_adaptan_pasa_la_revision_con_la_cadena_y_sin_ella(carpeta, tmp_path, generado, con_cadena, hechos, en_caja):
    """Las dos partes de verdad, con firma y en la misma carpeta. Si la cadena no sale, los hechos quedan sin su caja. El 1 de marzo se van los dos que hablan de lo sembrado, y el 1 de abril no queda ninguno."""
    partes = tmp_path / "partes"
    partes.mkdir()
    for nombre, firma in (("arrastre", "revisión aparte" if con_cadena else None), ("adaptacion", "revisión aparte")):
        (x,) = json.loads((d.REPO / f"python/enso/data/cadenas/partes/{nombre}.json").read_text(encoding="utf-8"))[nombre]
        (partes / f"{nombre}.json").write_text(json.dumps({nombre: [{**x, "firma": firma}]}), encoding="utf-8")
    doc = d.con_partes({**d.arma(carpeta, date(2026, 12, 27), AHORA), "generado": generado}, partes)
    salen = [h for x in doc["adaptacion"] for h in x["hechos"]]
    assert (len(salen), sum("caja" in h for h in salen)) == (hechos, en_caja)
    (tmp_path / "salida").write_text(json.dumps(doc), encoding="utf-8")
    assert d.revisa(tmp_path / "salida") == ""


@pytest.mark.parametrize(("generado", "renglones"), [("2027-01-02T04:59:00Z", 8), ("2027-05-01T04:59:00Z", 8), ("2027-05-01T05:00:00Z", 0)])
def test_cuanto_tarda_en_volver_pasa_la_revision_hasta_su_ultimo_dia(carpeta, tmp_path, generado, renglones):
    """La parte de verdad, con firma: la página la acepta entera, y el 1 de mayo en Lima no sale."""
    partes = tmp_path / "partes"
    partes.mkdir()
    (x,) = json.loads((d.REPO / "python/enso/data/cadenas/partes/vuelta.json").read_text(encoding="utf-8"))["vuelta"]
    (partes / "vuelta.json").write_text(json.dumps({"vuelta": [{**x, "firma": "revisión aparte"}]}), encoding="utf-8")
    doc = d.con_partes({**d.arma(carpeta, date(2026, 12, 27), AHORA), "generado": generado}, partes)
    assert sum(len(v["renglones"]) for v in doc["vuelta"]) == renglones
    (tmp_path / "salida").write_text(json.dumps(doc), encoding="utf-8")
    assert d.revisa(tmp_path / "salida") == ""


@pytest.mark.parametrize(("generado", "sale"), [("2027-01-02T04:59:00Z", 1), ("2027-12-01T05:00:00Z", 0)])
def test_la_aceituna_de_otros_anos_pasa_la_revision(carpeta, tmp_path, generado, sale):
    """La parte de verdad, con firma: la página la acepta, y desde el 1 de diciembre en Lima no sale."""
    partes = tmp_path / "partes"
    partes.mkdir()
    (x,) = json.loads((d.REPO / "python/enso/data/cadenas/partes/aceituna.json").read_text(encoding="utf-8"))["aceituna"]
    (partes / "aceituna.json").write_text(json.dumps({"aceituna": [{**x, "firma": "revisión aparte"}]}), encoding="utf-8")
    doc = d.con_partes({**d.arma(carpeta, date(2026, 12, 27), AHORA), "generado": generado}, partes)
    assert len(doc["aceituna"]) == sale
    (tmp_path / "salida").write_text(json.dumps(doc), encoding="utf-8")
    assert d.revisa(tmp_path / "salida") == ""


@pytest.mark.parametrize(("generado", "hasta", "precio", "sale"), [
    ("2027-01-06T04:59:00Z", "2027-01-05", "2026-12-29", 1), ("2027-01-06T05:00:00Z", "2027-01-05", "2026-12-29", 0),
    ("2027-01-02T15:00:00Z", "2027-01-05", "2026-12-27", 0), ("2027-01-02T15:00:00Z", "2027-01-05", None, 0)])
def test_un_aviso_vale_hasta_la_medianoche_de_lima_y_solo_si_la_pagina_ya_muestra_ese_precio(generado, hasta, precio, sale):
    """A las 04:59 de Londres en Lima es todavía el 5. Con un precio del 27, decir que saltó el 28 sería hablar de algo que la página no muestra."""
    nodo = {"id": "precio-papa", "reciente": precio and {"fecha": precio}}
    doc = {"generado": generado, "datosHasta": "2026-12-27", "nodos": [nodo], "pronosticos": [], "avisos": [{"hasta": hasta, "nodo": "precio-papa", "salto": {"fecha": "2026-12-28"}}]}
    assert len(d.vigente(doc)["avisos"]) == sale
