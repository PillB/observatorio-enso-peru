"""Dengue por distrito: lo que se guarda, lo que se rechaza, el cambio de año y la comprobación de lo pronosticado.

La muestra y de dónde salen sus cifras: ``dengue_muestra.py``. Cada prueba dice qué cambio del código la hace fallar.
"""

from __future__ import annotations

import contextlib
import copy
import itertools
import json
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import pytest

from dengue_muestra import AHORA, CODIGOS, SALA, anio, crudo, leida
from enso.tablero import den_aciertos, den_archivo, den_lista, den_modelo as dm, den_sala, dengue
from enso.tablero.den_lista import ventana
from enso.tablero.ext_salud import fechas_se


@pytest.fixture(scope="module")
def lectura():
    return leida()


@pytest.fixture
def sala():
    return copy.deepcopy(SALA)


def ese_dia(m) -> datetime:
    """Las siete de la noche en Lima del día del corte."""
    return datetime(m.corte.year, m.corte.month, m.corte.day, 23, tzinfo=timezone.utc) + timedelta(hours=1)


# --- Sellar y comprobar -----------------------------------------------------------------------------------------------------

def test_la_primera_lista_de_la_semana_no_se_reescribe(lectura, tmp_path):
    """Falla si la corrida del día siguiente, con más datos, reemplaza lo que se dijo primero."""
    dengue.arma(lectura, tmp_path, AHORA)
    sello = (tmp_path / "emitidos/2026-50.json").read_text()
    luego = lectura._replace(corte=date(2026, 12, 28), casos={c: [n + n // 4 for n in v] for c, v in lectura.casos.items()})
    dengue.arma(luego, tmp_path, ese_dia(luego))
    assert (tmp_path / "emitidos/2026-50.json").read_text() == sello
    assert [p.name for p in (tmp_path / "emitidos").iterdir()] == ["2026-50.json"]


def test_lo_sellado_es_lo_publicado_y_los_dos_mapas(lectura, tmp_path):
    """Lo que se comprobará en febrero es la lista que se vio en diciembre, contra dos mapas del mismo tamaño. Falla si se sella
    otra lista, si un mapa se arma con otras semanas o si el de los brotes no deja fuera a los que ya tenían casos."""
    doc = dengue.arma(lectura, tmp_path, AHORA)
    d = json.loads((tmp_path / "emitidos/2026-50.json").read_text())
    assert d["listas"]["modelo"] == [f["codigo"] for f in doc["alto"]] and d["inicios"]["modelo"] == [f["codigo"] for f in doc["entra"]]
    falta = [1, 1, 0.955, 0.72]

    def casos(c, desde):
        return round(sum(n / f for n, f in list(zip(lectura.casos.get(c, [0] * 51)[46:50], falta))[desde:]), 9)
    for mapa, desde in (("mapa", 0), ("mapaDos", 2)):
        orden = sorted(CODIGOS, key=lambda c: (-casos(c, desde), c))
        assert set(d["listas"][mapa]) == set(orden[:50]), mapa
        assert d["inicios"][mapa] == [c for c in orden if casos(c, 0) < 10][:len(doc["entra"])], mapa


HOY = date(2026, 12, 24)


def test_lo_sellado_dice_que_distritos_ya_tenian_casos(lectura, tmp_path):
    """Falla si falta uno: lo que le pase contaría como un brote que empieza, y que la lista no encontró."""
    doc = dengue.arma(lectura, tmp_path, AHORA)
    d = json.loads((tmp_path / "emitidos/2026-50.json").read_text())
    assert d["conCasos"] == sorted(f["codigo"] for f in doc["alto"] + doc["otros"])


def _sello(**cambios) -> dict:
    return {"semana": [2026, 40], "modelo": dm.ficha()["id"], "listas": {"modelo": ["a", "b"], "mapa": ["b"], "mapaDos": ["c"]},
            "inicios": {"modelo": ["c", "d"], "mapa": ["d"], "mapaDos": []}, "conCasos": ["a"],
            "esperado": {"a": 100.0, "b": 40.0, "c": 3.0}, **cambios}


def test_la_comprobacion_de_un_caso_hecho_a_mano():
    """``a`` ya tenía casos: no cuenta como brote que empieza. Falla si se cuenta, si el umbral de 30 se mueve o si el tope se mide
    con más distritos que los dos de la lista."""
    p = den_aciertos.comprueba(_sello(), {"a": 100, "b": 300, "c": 30, "d": 29})
    assert (p.casos, p.captados) == (459, {"modelo": 400, "mapa": 300, "mapaDos": 30, "tope": 400})
    assert (p.inicios, p.encontrados, p.marcados) == (2, {"modelo": 1, "mapa": 0, "mapaDos": 0}, 2)  # empezaron b y c; el modelo tenía a c
    assert (p.dentro, p.con_rango) == (1, 1)  # 100 cabe en su rango; b no tenía casos y no se le dio uno


def test_se_comprueba_dos_semanas_despues_de_que_termina():
    """El periodo de la SE 40 es de la SE 42 a la 45, que terminó el 14 de noviembre. Falla si se compara con casos a medio llegar."""
    casos = {"a": [0] * 41 + [10, 20, 30, 4] + [50] * 6}
    assert den_aciertos.ocurrido(_sello(), {2026: anio(date(2026, 11, 27), 47, casos)}) is None
    assert den_aciertos.ocurrido(_sello(), {2026: anio(date(2026, 11, 28), 47, casos)}) == {"a": 62}  # el 4 está tapado y cuenta 2


def test_un_periodo_que_cruza_el_anio_suma_los_dos():
    viejo, nuevo = anio(date(2027, 1, 11), 52, {"a": [0] * 51 + [7]}), anio(date(2027, 2, 8), 5, {"a": [11, 12, 13, 90, 90]})
    d = _sello(semana=[2026, 50])
    assert den_aciertos.ocurrido(d, {2026: viejo}) is None
    assert den_aciertos.ocurrido(d, {2026: viejo._replace(corte=date(2027, 1, 18)), 2027: nuevo}) == {"a": 43}


def prueba(**cambios) -> den_aciertos.Prueba:
    """Una semana comprobada: el modelo captó 600 de 1 000 casos y encontró 10 de 20 brotes; el mejor de los mapas, lo mismo."""
    p = {"semana": [2026, 40], "modelo": dm.ficha()["id"], "casos": 1000, "captados": {"modelo": 600, "mapa": 600, "mapaDos": 500, "tope": 800},
         "inicios": 20, "encontrados": {"modelo": 10, "mapa": 9, "mapaDos": 10}, "marcados": 40, "dentro": 8, "con_rango": 10}
    return den_aciertos.Prueba(**{**p, **cambios})


def registro(*pruebas) -> den_aciertos.Registro:
    return den_aciertos.Registro(list(pruebas), [], [])


def test_el_resumen_de_lo_comprobado_hecho_a_mano():
    """Dos semanas de distinto tamaño. Falla si se promedian los porcentajes, si el modelo se mide con el tope o si los brotes se
    dividen entre los casos."""
    otra = prueba(casos=3000, captados={"modelo": 3000, "mapa": 0, "mapaDos": 1000, "tope": 3000}, inicios=5,
                  encontrados={"modelo": 0, "mapa": 5, "mapaDos": 0}, marcados=8, dentro=0, con_rango=6)
    r = den_aciertos.resumen(registro(prueba(), otra), HOY)
    assert r["alto50"] == {"modelo": 0.9, "mapa": 0.15, "mapaDos": 0.375, "tope": 0.95}
    assert (r["inicios"], r["marcados"], r["entra"]) == (25, 48, {"modelo": 0.4, "mapa": 0.56, "mapaDos": 0.4})
    assert (r["dentroDelRango"], r["conRango"]) == (0.5, 16) and [u["encontrados"]["modelo"] for u in r["ultimas"]] == [10, 0]


def test_se_muestran_las_ocho_ultimas_semanas_comprobadas():
    """Falla si se muestran las ocho primeras, que dejarían de cambiar, o si el total deja de contar las demás."""
    r = den_aciertos.resumen(registro(*[prueba(semana=[2026, s]) for s in range(30, 41)]), HOY)
    assert [u["semana"][1] for u in r["ultimas"]] == list(range(33, 41)) and (r["comprobadas"], r["inicios"]) == (11, 220)


def _codigos(*pruebas) -> list[str]:
    return [a["codigo"] for a in den_aciertos.juzga(registro(*pruebas))]


def con_modelo(captados: int, encontrados: int = 10) -> den_aciertos.Prueba:
    p = prueba()
    return p._replace(captados={**p.captados, "modelo": captados}, encontrados={**p.encontrados, "modelo": encontrados})


@pytest.mark.parametrize("semanas, captados, encontrados, avisos", [
    (6, 600, 10, 0), (5, 100, 0, 0), (6, 579, 10, 1), (6, 581, 10, 0), (6, 600, 8, 1), (6, 100, 0, 2)])
def test_se_avisa_si_un_mapa_de_casos_acierta_mas(semanas, captados, encontrados, avisos):
    """Desde seis semanas y contra el mejor de los dos mapas, en casos y en brotes. Falla si solo se mira una de las dos cosas."""
    assert _codigos(*[con_modelo(captados, encontrados)] * semanas) == ["den-peor-que-el-mapa"] * avisos


def test_se_juzga_lo_de_ahora_y_no_lo_de_antes():
    """Falla si cuarenta semanas buenas tapan doce malas, o si se culpa al modelo nuevo de lo que hizo el anterior."""
    bien, mal = con_modelo(800, 20), con_modelo(100)
    assert _codigos(*[bien] * 40, *[mal] * 12) == ["den-peor-que-el-mapa"]
    assert _codigos(*[mal._replace(modelo="el-de-antes")] * 12, *[bien] * 6) == []
    apenas = con_modelo(579)  # pierde por 2,1 puntos: una sola semana buena entre doce lo compensa
    assert _codigos(bien, *[apenas] * 12) == ["den-peor-que-el-mapa"] and _codigos(bien, *[apenas] * 11) == []


def test_con_pocos_brotes_no_se_juzga_si_los_encuentra():
    """Falla si una racha de pocos brotes, donde uno o dos cambian todo, abre una incidencia."""
    pocos = prueba(inicios=13, encontrados={"modelo": 0, "mapa": 5, "mapaDos": 5})
    assert _codigos(*[pocos] * 6) == [] and _codigos(*[pocos] * 7) == ["den-peor-que-el-mapa"]


@pytest.mark.parametrize("dentro, avisos", [(6, ["den-fuera-de-rango"]), (7, [])])
def test_se_avisa_si_el_rango_no_se_cumple(dentro, avisos):
    """Se esperan casi 80 de cada 100 dentro. Falla si 60 pasan callados o si 70 abren una incidencia."""
    assert _codigos(*[prueba(dentro=dentro)] * 6) == avisos


def test_una_lista_que_ya_no_se_puede_comprobar_se_cuenta(lectura):
    """Si falta el cierre del año, sus listas quedarían pendientes para siempre y en silencio. Falla si no se dicen perdidas."""
    lista = _sello()  # su periodo terminó el 14 de noviembre de 2026
    docs, sin = [lista, _sello(semana=[2026, 50])], {2027: anio(date(2027, 2, 12), 5)}
    antes, despues = (den_aciertos.revisa(docs, sin, date(2027, 2, d)) for d in (12, 13))
    assert (len(antes.pendientes), len(antes.perdidas)) == (2, 0) and (len(despues.pendientes), despues.perdidas) == (1, [lista])
    r = den_aciertos.resumen(despues, date(2027, 2, 6))
    assert (r["emitidas"], r["comprobadas"], r["perdidas"], r["proximaComprobacion"]) == (2, 0, 1, "2027-02-06")
    assert den_aciertos.resumen(despues, date(2027, 2, 7))["proximaComprobacion"] is None  # ese día pasó y sigue sin datos


def test_lo_comprobado_hace_dos_anios_se_sigue_contando(lectura, tmp_path):
    """Cada día se vuelve a contar todo con el archivo. Falla si solo se leen dos años: en 2028, lo comprobado de 2026 saldría como
    perdido."""
    dengue.arma(lectura, tmp_path, AHORA)
    lista = json.loads((tmp_path / "emitidos/2026-50.json").read_text())
    den_archivo.escribe(tmp_path / "emitidos/2026-40.json", {**lista, "semana": [2026, 40]})
    en_2028 = lectura._replace(corte=date(2028, 6, 1), anio=2028, casos={c: n[:21] for c, n in lectura.casos.items()}, pais=lectura.pais[:21])
    vivo = dengue.arma(en_2028, tmp_path, datetime(2028, 6, 2, tzinfo=timezone.utc))["acierto"]["vivo"]
    assert (vivo["comprobadas"], vivo["perdidas"], vivo["ultimas"][0]["semana"]) == (1, 1, [2026, 40])  # la SE 50 llega a 2027, que no está


def test_noviembre_de_2026_con_lo_que_se_sabia(lectura):
    """Desde la SE 45 y contra lo que pasó en las SE 47 a 50, cuando el brote entró a media Lima. Es una prueba con datos ya
    corregidos, no como se veían ese día. Falla si el modelo deja de mejorar al mapa de casos justo cuando hace falta."""
    v = ventana({2026: anio(date(2026, 12, 24), 45, {c: n[:45] for c, n in lectura.casos.items()})}, CODIGOS)
    assert v.semana == (2026, 45)
    filas = den_lista.pronostico(v)
    y = {c: sum(n[46:50]) for c, n in lectura.casos.items()}
    p = den_aciertos.comprueba(den_aciertos.emitido(v, filas, date(2026, 11, 20), "x"), y)
    assert p.captados["modelo"] > 1.08 * p.captados["mapa"]
    lima = [f for f in filas if f.distrito.codigo.startswith("1501")]
    assert sum(f.esperado.casos for f in lima) > 3 * sum(f.rasgos.ult4 for f in lima)


# --- Una lectura que no es creíble ------------------------------------------------------------------------------------------

def otro_dia(m, corte: date):
    """La misma lectura en otro corte. En el Cercado de Lima llegan casos de la semana 1: sin nada nuevo sería la misma tabla con otra fecha."""
    casos = {**m.casos, "150101": [30 + corte.toordinal() % 100, *m.casos["150101"][1:]]}
    return m._replace(corte=corte, casos=casos)


def otra(m, dia: int, semanas=None, factor=1.0):
    """Otro corte de diciembre, con esas semanas (o todas) multiplicadas en el total del país."""
    pais = [int(n * factor) if semanas is None or s in semanas else n for s, n in enumerate(m.pais, 1)]
    return otro_dia(m, date(2026, 12, dia))._replace(pais=pais)


def foto(carpeta) -> dict:
    return {p.name: p.read_text() for p in carpeta.rglob("*.json") if p.name != "pendiente.json"}


@pytest.mark.parametrize("semanas, factor, dia, codigos", [
    (None, 0.79, 28, None), (None, 0.9, 28, ["den-total-baja"]), (None, 0.98, 28, []), (None, 1, 23, None),
    ([50], 1.75, 28, []), ([50], 2, 28, None), ([48], 1.25, 28, []), ([48], 2, 28, None), ([39], 3, 28, None), ([10], 3, 28, []),
    (range(1, 39), 1.25, 28, []), (range(1, 39), 1.35, 28, None)])
def test_una_lectura_que_no_es_creible_no_toca_nada(lectura, tmp_path, semanas, factor, dia, codigos):
    """Contra el corte anterior. La SE 50 puede crecer porque sus casos siguen llegando; la SE 48 ya no. Falla si un salto en
    cualquiera de las doce semanas que mira el modelo pasa, si se rechaza lo que explica el atraso o si el archivo se escribe antes de comparar."""
    dengue.arma(lectura, tmp_path, AHORA)
    antes, nueva = foto(tmp_path), otra(lectura, dia, semanas, factor)
    if codigos is None:
        with pytest.raises(den_archivo.Rechazada):
            dengue.arma(nueva, tmp_path, ese_dia(nueva))
        assert foto(tmp_path) == antes
    else:
        assert [a["codigo"] for a in dengue.arma(nueva, tmp_path, ese_dia(nueva))["avisos"]] == codigos


@pytest.mark.parametrize("ahora, cambia", [(113, False), (114, True)])
def test_con_pocos_casos_en_el_pais_un_salto_no_es_una_falla(ahora, cambia):
    """Una semana de hace meses que tenía 10 casos: pasar a 113 se cree (1,3 veces y 100 más). Falla si el margen se mueve."""
    m = den_sala.Lectura(date(2026, 12, 24), 2026, {}, [ahora] + [0] * 50, [])
    assert bool(den_archivo.cambio(m, "2026-12-23", {"total": 10, "semanas": {"1": 10}})[0]) == cambia


def test_una_lectura_con_menos_semanas_que_la_anterior_se_rechaza(lectura, tmp_path):
    """Falla si tumba la corrida con un error del programa: la incidencia diría que la falla no es de la fuente."""
    dengue.arma(lectura, tmp_path, AHORA)
    corta = lectura._replace(corte=date(2026, 12, 25), pais=lectura.pais[:49], casos={c: n[:49] for c, n in lectura.casos.items()})
    with pytest.raises(den_archivo.Rechazada, match="trae 49 semanas terminadas de 2026 y el corte del 2026-12-24 ya tenía 50"):
        dengue.arma(corta, tmp_path, ese_dia(corta))


def test_un_corte_mas_viejo_se_rechaza_aunque_se_haya_perdido_el_anio_guardado(lectura, tmp_path):
    """Queda ``cortes.json`` y falta ``casos/2026.json``. Falla si entonces entra lo de ayer, o una tabla a la que le falta una semana."""
    dengue.arma(lectura, tmp_path, AHORA)
    (tmp_path / "casos/2026.json").unlink()
    with pytest.raises(den_archivo.Rechazada, match="de 2026 ya hay uno más nuevo, del 2026-12-24"):
        dengue.arma(otra(lectura, 23), tmp_path, AHORA)
    with pytest.raises(den_archivo.Rechazada, match="trae 49 semanas"):
        dengue.arma(lectura._replace(pais=lectura.pais[:49]), tmp_path, AHORA)


def test_un_corte_que_todavia_no_llega_se_rechaza(lectura, tmp_path):
    """En Lima todavía es 24. Falla si entra: hasta ese día, todas las lecturas buenas serían «más viejas» y se rechazarían."""
    with pytest.raises(den_archivo.Rechazada, match="todavía no llega"):
        dengue.arma(lectura._replace(corte=date(2026, 12, 25)), tmp_path, datetime(2026, 12, 25, 4, 59, tzinfo=timezone.utc))
    assert foto(tmp_path) == {} and dengue.arma(lectura, tmp_path, AHORA)["corte"] == "2026-12-24"


# --- Un distrito que cambia de un corte a otro -------------------------------------------------------------------------------

def con_distrito(m, dia: int, codigo: str, semanas: dict[int, int]):
    """Otro corte de diciembre, con otros casos en esas semanas de un distrito."""
    casos = {**m.casos, codigo: [semanas.get(s, n) for s, n in enumerate(m.casos.get(codigo, [0] * 51), 1)]}
    return otro_dia(m._replace(casos=casos), date(2026, 12, dia))


def dichos(m, carpeta) -> list[tuple[str, str]]:
    avisos = dengue.arma(m, carpeta, ese_dia(m))["avisos"]
    return [(a["codigo"], a["texto"].partition(":")[0]) for a in avisos if a["codigo"] in ("den-salto", "den-borrado")]


def test_una_carga_repartida_en_varias_semanas_se_avisa_siete_dias(lectura, tmp_path):
    """1 200 casos falsos en Tacna, repartidos en dos semanas viejas: la última no salta y el total del país casi no cambia. Falla si
    nadie lo dice, si el aviso se calla en la segunda corrida del día, que ya compara con el corte cambiado, o si no se calla nunca."""
    dengue.arma(lectura, tmp_path, AHORA)
    falso, tacna = con_distrito(lectura, 25, "230101", {47: 600, 48: 600}), [("den-salto", "Tacna, Tacna")]
    assert [dichos(otro_dia(falso, date(2026, 12, d)), tmp_path) for d in (25, 25, 28, 31)] == [tacna] * 4
    assert dichos(otro_dia(falso, date(2027, 1, 1)), tmp_path) == []


def test_un_distrito_que_desaparece_se_avisa(lectura, tmp_path):
    """Chiclayo pasa a cero. Falla si un borrado se toma por el fin del brote: saldría de la lista sin que nadie lo note."""
    dengue.arma(lectura, tmp_path, AHORA)
    sin = lectura._replace(corte=date(2026, 12, 25), casos={c: n for c, n in lectura.casos.items() if c != "140101"})
    assert dichos(sin, tmp_path) == [("den-borrado", "Chiclayo, Lambayeque")]


@pytest.mark.parametrize("antes, ahora, avisa", [(100, 200, True), (100, 199, False), (99, 198, False), (0, 100, True), (0, 99, False), (200, 100, True),
                                                 (1000, 1999, False), (1000, 2000, True), (1999, 1000, False)])
def test_desde_cuanto_se_avisa_el_cambio_de_un_distrito(lectura, antes, ahora, avisa):
    """El doble o la mitad, y 100 casos o más de diferencia, en semanas a las que ya no les llegan casos."""
    def solo(n):
        return {"230101": [0] * 44 + [n] + [0] * 6}
    guardado = {"corte": "2026-12-24", "semanas": 50, "casos": solo(antes)}
    m = lectura._replace(corte=date(2026, 12, 25), casos=solo(ahora))
    assert len(den_archivo.por_distrito(m, guardado)) == avisa


@pytest.mark.parametrize("casos, ultimas, codigo", [(500, [0] * 4, "den-borrado"), (500, [1100] * 4, "den-salto"), (40, [0] * 4, "den-borrado"),
                                                    (40, [0, 40, 40, 40], None)])
def test_un_cambio_en_las_cuatro_ultimas_semanas_se_avisa_aunque_las_doce_no_cambien_tanto(lectura, casos, ultimas, codigo):
    """Un distrito con los mismos casos cada semana. Borrarle las cuatro últimas le quita un tercio de los de doce semanas, pero lo saca de
    la lista: son las que más pesan. Falla si solo se suman las doce, o si a uno chico, que en dos semanas no llega a los 200, no se le ve."""
    def solo(semanas):
        return {"230101": [0] * 36 + [casos] * 8 + semanas}  # SE 37 a 48, a las que ya no les llegan casos
    avisos = den_archivo.por_distrito(lectura._replace(corte=date(2027, 1, 1), casos=solo(ultimas)),
                                      {"corte": "2026-12-31", "semanas": 48, "casos": solo([casos] * 4)})
    assert [a["codigo"] for a in avisos] == [codigo] * bool(codigo)


def test_un_distrito_borrado_se_nombra_aunque_baje_el_total_del_pais(lectura, tmp_path):
    """El distrito con más casos pasa a cero y el país baja más de 3 %. Falla si ese aviso tapa cuál fue el distrito."""
    dengue.arma(lectura, tmp_path, AHORA)
    mayor = max(lectura.casos, key=lambda c: sum(lectura.casos[c][38:50]))
    sin = con_distrito(lectura, 25, mayor, dict.fromkeys(range(1, 52), 0))
    sin = sin._replace(pais=[sum(v[s] for v in sin.casos.values()) for s in range(51)])
    assert [a["codigo"] for a in dengue.arma(sin, tmp_path, ese_dia(sin))["avisos"]] == ["den-total-baja", "den-borrado"]


@pytest.mark.parametrize("cuantos, mas", [(10, []), (12, ["2 más."])])
def test_si_cambian_muchos_distritos_se_nombran_los_diez_mayores(lectura, cuantos, mas):
    """Falla si una corrección de todo el país llena el documento de avisos: con 140, la incidencia pasó del tamaño que GitHub admite."""
    codigos = [f"1501{n:02d}" for n in range(1, cuantos + 1)]
    antes = {c: [0] * 40 + [200 + 10 * i] * 8 for i, c in enumerate(codigos)}
    ahora = {c: [0] * 40 + [900 if c == codigos[-1] else 0] * 8 for c in codigos}  # el que más cambió sube; los otros bajan
    avisos = den_archivo.por_distrito(lectura._replace(corte=date(2027, 1, 1), casos=ahora),
                                      {"corte": "2026-12-31", "semanas": 48, "casos": antes})
    assert [a["texto"].partition(",")[0] for a in avisos[:10]] == [den_lista.lugar(c)["nombre"] for c in codigos[::-1][:10]]
    assert [a["texto"].partition("entre el corte del 31/12/2026 y el del 01/01/2027: ")[2] for a in avisos[10:]] == mas


def test_el_que_mas_cambio_en_doce_semanas_se_nombra_primero(lectura):
    """El primer distrito pierde 600 casos por semana en siete semanas y 60 en las cuatro últimas; el otro, 150 en las cuatro. Falla si
    se ordenan solo por las últimas: con más de diez, el mayor quedaría entre los que no se nombran."""
    antes = {"150101": [0] * 36 + [600] * 7 + [0] + [60] * 4, "150102": [0] * 44 + [150] * 4}
    avisos = den_archivo.por_distrito(lectura._replace(corte=date(2027, 1, 1), casos={c: [0] * 48 for c in antes}),
                                      {"corte": "2026-12-31", "semanas": 48, "casos": antes})
    assert [a["texto"].partition(",")[0] for a in avisos] == [den_lista.lugar(c)["nombre"] for c in antes]


@pytest.mark.parametrize("cerradas, antes, ahora, codigo", [
    (1, 200, 0, "den-borrado"), (1, 199, 0, None), (1, 500, 1000, "den-salto"), (1, 499, 998, None), (3, 199, 0, None), (3, 200, 100, None),
    (3, 499, 998, None), (4, 100, 0, "den-borrado"), (4, 99, 0, None), (4, 100, 200, "den-salto"), (0, 0, 0, None)])
def test_con_pocas_semanas_del_anio_se_pide_mas_diferencia(lectura, cerradas, antes, ahora, codigo):
    """En enero, los casos que llegan tarde bastan para duplicar a un distrito. Falla si con ellos se llena de avisos falsos, o si por
    eso deja de compararse: un distrito borrado saldría de la lista sin que nadie lo note hasta febrero. Los casos van en la primera
    semana, así que con tres o cuatro no los ve el tramo de las dos últimas."""
    def solo(n):
        return {"230101": ([n] + [0] * cerradas)[:cerradas]}
    corte = fechas_se(2027, max(cerradas, 1))[1] + timedelta(days=20 if cerradas else -3)
    m = den_sala.Lectura(corte + timedelta(days=1), 2027, solo(ahora), [9000] * cerradas, [])
    avisos = den_archivo.por_distrito(m, {"corte": corte.isoformat(), "semanas": cerradas, "casos": solo(antes)})
    assert [a["codigo"] for a in avisos] == [codigo] * bool(codigo)


@pytest.mark.parametrize("ultimas, codigo", [([320, 300, 0, 0], "den-borrado"), ([320, 300, 600, 600], "den-salto"), ([320, 0, 300, 300], None)])
def test_un_cambio_en_las_dos_ultimas_semanas_se_avisa(lectura, ultimas, codigo):
    """Son las que más pesan. Las cuatro últimas pasan de 1 220 a 620 o a 1 820: ni la mitad ni el doble. Falla si solo se miran las cuatro
    o las doce."""
    def solo(semanas):
        return {"230101": [0] * 36 + [300] * 8 + semanas}
    avisos = den_archivo.por_distrito(lectura._replace(corte=date(2027, 1, 1), casos=solo(ultimas)),
                                      {"corte": "2026-12-31", "semanas": 48, "casos": solo([320, 300, 300, 300])})
    assert [a["codigo"] for a in avisos] == [codigo] * bool(codigo)


def test_los_casos_que_faltaban_por_llegar_no_son_un_salto(lectura):
    """La SE 50 tenía 72 % de sus casos el jueves 24 y tiene 93 % el martes 29. Pasar de 140 a 285 es más del doble en bruto y no lo
    es corregido. Falla si se comparan los números como llegan: habría un aviso falso cada semana."""
    m = lectura._replace(corte=date(2026, 12, 29), casos={"230101": [0] * 49 + [285, 0]})
    assert den_archivo.por_distrito(m, {"corte": "2026-12-24", "semanas": 50, "casos": {"230101": [0] * 49 + [140]}}) == []


def acepta(m, carpeta) -> bool:
    try:
        dengue.arma(m, carpeta, ese_dia(m))
    except den_archivo.Rechazada:
        return False
    return True


def test_una_correccion_grande_del_cdc_se_acepta_cuando_tres_cortes_la_repiten(lectura, tmp_path):
    """Falla si una corrección de verdad se rechaza para siempre, si leer dos veces el mismo día cuenta dos veces o si, una vez
    aceptada, se vuelve a dudar de ella."""
    dengue.arma(lectura, tmp_path, AHORA)
    assert [acepta(otra(lectura, d, None, 0.6), tmp_path) for d in (25, 25, 28)] == [False] * 3
    tercera = otra(con_distrito(lectura, 29, "230101", {40: 600}), 29, None, 0.6)
    avisos = dengue.arma(tercera, tmp_path, ese_dia(tercera))["avisos"]
    assert [a["codigo"] for a in avisos] == ["den-cambio-grande", "den-salto"] and "bajaron de" in avisos[0]["texto"]
    assert not (tmp_path / "pendiente.json").exists() and acepta(otra(lectura, 30, None, 0.6), tmp_path)


def test_una_correccion_se_acepta_aunque_a_las_dos_ultimas_semanas_les_lleguen_casos(lectura, tmp_path):
    """Falla si se pide que repitan también esas dos: con lo que les falta por llegar, nunca lo harían y la corrección no se aceptaría."""
    dengue.arma(lectura, tmp_path, AHORA)
    cortes = [otra(lectura, 28 + i, None, 0.6) for i in range(3)]
    crecen = [m._replace(pais=[*m.pais[:49], *(int(n * (1 + 0.3 * i)) for n in m.pais[49:])]) for i, m in enumerate(cortes)]
    assert [acepta(m, tmp_path) for m in crecen] == [False, False, True]


def test_un_salto_que_dura_un_dia_no_entra_y_su_correccion_si(lectura, tmp_path):
    """Falla si la cifra errada llega al archivo: al día siguiente la buena parecería una caída y se rechazaría."""
    dengue.arma(lectura, tmp_path, AHORA)
    assert not acepta(otra(lectura, 28, [50], 3), tmp_path) and (tmp_path / "pendiente.json").exists()
    assert acepta(otra(lectura, 29), tmp_path) and not (tmp_path / "pendiente.json").exists()


def test_tres_lecturas_raras_y_distintas_no_se_confirman_entre_si(lectura, tmp_path):
    """Falla si basta con que fallen tres veces: tienen que decir lo mismo."""
    dengue.arma(lectura, tmp_path, AHORA)
    assert [acepta(otra(lectura, d, None, f), tmp_path) for d, f in ((25, 0.5), (28, 0.6), (29, 0.7), (30, 0.5))] == [False] * 4


# --- Casos en otra semana o en otro distrito ---------------------------------------------------------------------------------

def _lugares(casos: dict, n: int) -> dict:
    """Cada distrito con los casos del que está ``n`` lugares más allá en la lista."""
    codigos = sorted(casos)
    return dict(zip(codigos, [casos[c] for c in codigos[n:] + codigos[:n]]))


#: Cambios que dejan casi igual el total del país: (qué se hace con los casos, con qué motivo se rechazan).
MUDANZAS = [(lambda c: {k: v[:1] + v[:-1] for k, v in c.items()}, "vienen corridas"), (lambda c: {k: v[1:] + v[-1:] for k, v in c.items()}, "vienen corridas"),
            (lambda c: _lugares(c, 1), r"cambiaron en un \d+ %")]


@pytest.mark.parametrize("muda, motivo", MUDANZAS)
def test_los_casos_en_otra_semana_o_en_otro_distrito_no_entran(lectura, tmp_path, muda, motivo):
    """Con el total del país intacto, que es lo único que se comparaba. Falla si la lista sale con los casos de otra semana o de otro lugar."""
    dengue.arma(lectura, tmp_path, AHORA)
    antes, nueva = foto(tmp_path), otra(lectura, 28)._replace(casos=muda(lectura.casos))
    with pytest.raises(den_archivo.Rechazada, match=motivo):
        dengue.arma(nueva, tmp_path, ese_dia(nueva))
    assert foto(tmp_path) == antes


def par(antes: dict, ahora: dict, cortes=(date(2026, 12, 24), date(2026, 12, 28)), semanas=(51, 51)) -> den_archivo._Par:
    a, b = (den_lista.Anio(d, n, c, []) for d, n, c in zip(cortes, semanas, (antes, ahora)))
    return den_archivo._par(2026, a, b)


@pytest.mark.parametrize("factor", [0.8, 1.25])
def test_que_suban_o_bajen_todos_no_es_estar_en_otra_semana(lectura, factor):
    """Con el brote creciendo, un quinto menos se parece a la semana de antes. Falla si por eso se rechaza un descarte de casos."""
    assert den_archivo.desencaja(par(lectura.casos, {c: [int(n * factor) for n in v] for c, v in lectura.casos.items()})) is None


@pytest.mark.parametrize("antes, ahora", [([880, 640], [880, 1150]), ([640], [1150]), ([1000, 1000], [1000, 1000])])
def test_una_semana_que_recibe_muchos_casos_o_ninguno_no_es_otra(antes, ahora):
    """La sala estuvo doce días sin leerse a mediados de enero. La última semana pasó de 640 casos a 1150, y la anterior tenía 880: comparada como
    llegó se parece más a la de al lado. O siguió igual, y entonces se parece más si se corrige el atraso. Falla si se mira de una sola forma."""
    a, b = (den_lista.Anio(d, n, {"150101": v + [3] * 50}, []) for d, n, v in ((date(2027, 1, 20), 2, antes), (date(2027, 2, 1), 4, ahora)))
    assert den_archivo.desencaja(den_archivo._par(2027, a, b)._replace(semanas=range(1, len(antes) + 1))) is None


def test_una_semana_que_antes_no_tenia_ningun_caso_se_compara_igual():
    """Falla si se divide entre cero: la corrida acabaría en un error del programa."""
    antes = {"150101": [100] * 45 + [0] + [100] * 5}
    assert den_archivo.desencaja(par(antes, {"150101": [100] * 45 + [8] + [100] * 5})) is None


@pytest.mark.parametrize("k", [1, -1])
def test_con_dos_semanas_del_anio_ya_se_ve_si_vienen_corridas(lectura, k):
    """En enero, y la tercera recién empieza. Falla si hay que esperar a tener cuatro semanas en común para notarlo, si solo se mira hacia un lado
    o si se compara también con la que corre, que no se parece a ninguna."""
    antes = {c: [*v[45:47], v[47] // 10] for c, v in lectura.casos.items()}
    ahora = {c: [*v[45 - k:47 - k], v[47] // 10] for c, v in lectura.casos.items()}
    p = den_archivo._par(2027, *(den_lista.Anio(date(2027, 1, d), 3, c, []) for d, c in ((21, antes), (22, ahora))))
    assert len(p.semanas) == 2 and den_archivo.desencaja(p).startswith("las semanas vienen corridas")
    assert den_archivo.desencaja(p._replace(ahora=p.ahora._replace(casos=antes))) is None


@pytest.mark.parametrize("de, a, motivo", [(1300, 700, None), (1310, 690, "31 %"), (700, 1300, None), (690, 1310, "31 %")])
def test_desde_cuanto_se_duda_de_que_los_casos_sean_de_esos_distritos(de, a, motivo):
    """Mil casos por semana en cada uno de dos distritos, y luego pasan del uno al otro. Falla si el límite de 30 % se mueve."""
    antes, ahora = {"150101": [1000] * 51, "200101": [1000] * 51}, {"150101": [de] * 51, "200101": [a] * 51}
    que = den_archivo.desencaja(par(antes, ahora, (date(2026, 12, 24),) * 2))
    assert que == (motivo and f"los casos por distrito y semana cambiaron en un {motivo}")


@pytest.mark.parametrize("semanas, casos, duda", [(4, 25, True), (3, 1000, False), (4, 24, False)])
def test_con_pocas_semanas_o_pocos_casos_no_se_duda_de_los_distritos(semanas, casos, duda):
    """Todo pasa de un distrito a otro. Falla si a mediados de enero, con tres semanas del año o con menos de 100 casos, la lista se detiene por
    una diferencia que puede ser de los que recién llegan."""
    p = par({"150101": [casos] * semanas}, {"200101": [casos] * semanas}, semanas=(semanas, semanas))
    assert (den_archivo.desencaja(p) is not None) == duda


@pytest.mark.parametrize("cuarta, corridas", [(900, True), (2700, False)])
def test_corridas_son_mas_de_la_mitad_de_las_semanas(cuarta, corridas):
    """Cuatro semanas tienen otra al lado, y tres o dos de ellas encajan ahí. Falla si basta con la mitad: una carga mal hecha en dos semanas no las corre todas."""
    p = par({"150101": [100, 300, 900, 2700, 500]}, {"150101": [40, 100, 300, cuarta, 500]}, semanas=(5, 5))
    assert p.corridas(1) == corridas and not p.corridas(-1)


@pytest.mark.parametrize("casos, duda", [(100, True), (99, False)])
def test_con_pocos_casos_no_se_dice_que_vienen_corridas(casos, duda):
    """Los de la segunda semana aparecen en la primera. Falla si con una semana y unos pocos casos, que se pueden parecer por azar, se rechaza."""
    p = par({"150101": [5, casos]}, {"150101": [casos, 300]}, semanas=(2, 2))
    assert (den_archivo.desencaja(p) or "").startswith("las semanas vienen corridas") == duda


def test_se_cuentan_los_distritos_nuevos_y_las_casillas_tapadas():
    """Lo de antes tenía 30 casillas de 1 a 4 casos y 40 de 5, 260 por semana contando 2 en cada tapada. Ahora esas 30 no traen ninguno, y hay un
    distrito más con 20: cambian 80 de 260. Falla si una tapada cuenta como cero, o si un distrito que antes no tenía casos no se mira."""
    antes = {f"15{i:04}": [3 if i < 30 else 5] * 51 for i in range(70)}
    ahora = {**{f"15{i:04}": [5] * 51 for i in range(30, 70)}, "200101": [20] * 51}
    assert den_archivo.desencaja(par(antes, ahora, (date(2026, 12, 24),) * 2)) == "los casos por distrito y semana cambiaron en un 31 %"


def test_solo_se_comparan_las_doce_ultimas_semanas(lectura):
    """Falla si una corrección de hace cuatro meses detiene la lista, o si se miran menos de las que usa el modelo."""
    vieja, dentro = ({**lectura.casos, "150101": [n + 90_000 * (s == cual) for s, n in enumerate(lectura.casos["150101"], 1)]} for cual in (38, 39))
    assert den_archivo.desencaja(par(lectura.casos, vieja)) is None and den_archivo.desencaja(par(lectura.casos, dentro)).endswith("%")


def test_tres_tablas_revueltas_de_tres_formas_no_se_confirman(lectura, tmp_path):
    """Los totales del país son los mismos en las tres. Falla si basta con eso para creerlas: la lista saldría con los casos de otros distritos, y
    la lectura buena del día siguiente se rechazaría."""
    dengue.arma(lectura, tmp_path, AHORA)
    revueltas = [otra(lectura, 28 + i)._replace(casos=_lugares(lectura.casos, n)) for i, n in enumerate((1, 3, 5))]
    assert [acepta(m, tmp_path) for m in revueltas] == [False] * 3 and acepta(otra(lectura, 31), tmp_path)


def con_uno_mas(casos: dict, dia: int) -> dict:
    """Los mismos casos y uno o dos más en Lima, distintos cada día."""
    return {**casos, "150101": [30 + dia, *casos["150101"][1:]]}


def test_la_misma_correccion_en_tres_cortes_se_acepta(lectura, tmp_path):
    """El CDC corrige de verdad a qué distrito va cada caso. Falla si la corrección se rechaza para siempre."""
    dengue.arma(lectura, tmp_path, AHORA)
    casos = _lugares(lectura.casos, 1)
    cortes = [otra(lectura, d)._replace(casos=con_uno_mas(casos, d)) for d in (28, 29, 30)]
    assert [acepta(m, tmp_path) for m in cortes] == [False, False, True]


def test_la_misma_tabla_con_tres_fechas_no_se_confirma_sola(lectura, tmp_path):
    """La fuente se congeló en una tabla mala y solo cambia la fecha. Falla si cada fecha cuenta como otro corte que la repite."""
    dengue.arma(lectura, tmp_path, AHORA)
    casos = _lugares(lectura.casos, 1)
    fijas = [otra(lectura, d)._replace(casos=casos) for d in (28, 29, 30, 31)]
    assert [acepta(m, tmp_path) for m in fijas] == [False] * 4
    assert [acepta(otro_dia(m, date(2027, 1, d))._replace(casos=con_uno_mas(casos, d)), tmp_path) for m, d in ((fijas[0], 1), (fijas[0], 2))] == [False, True]


def test_lo_que_espera_no_trae_ningun_numero_por_distrito(lectura, tmp_path):
    """La rama es pública y su historia no se borra. Si la fuente se equivoca y publica acumulados, la resta de dos semanas da las casillas de 1 a 4
    que la lectura buena tapa. Falla si el archivo vuelve a llevar casos por distrito."""
    dengue.arma(lectura, tmp_path, AHORA)
    acumulados = {c: list(itertools.accumulate(v)) for c, v in lectura.casos.items()}
    assert not acepta(otra(lectura, 28)._replace(casos=acumulados), tmp_path)
    d = json.loads((tmp_path / "pendiente.json").read_text())
    assert set(d) == {"anio", "total", "semanas", "primeros", "huella", "cortes"} and set(d["primeros"]) <= set(CODIGOS) and len(d["primeros"]) == 50
    assert d["primeros"] == sorted(d["primeros"])  # el orden también diría cuál tiene más


def _dudosa(primeros, casos: int = 900) -> dict:
    return {"anio": 2026, "semanas": {"40": casos, "49": 900, "50": 900}, "primeros": [str(n) for n in primeros], "cortes": ["2026-12-28"]}


@pytest.mark.parametrize("comunes, repite", [(35, True), (34, False)])
def test_cuantos_distritos_comparten_dos_lecturas_que_dicen_lo_mismo(comunes, repite):
    """Siete de cada diez de los 50 primeros. Falla si el límite se mueve."""
    assert den_archivo._se_repite(_dudosa(range(50)), _dudosa(range(50 - comunes, 100 - comunes)), "2026-12-29") == repite


@pytest.mark.parametrize("una, otra_, repite", [(9500, 10_000, True), (9480, 10_000, False), (20, 30, True), (20, 32, False)])
def test_cuanto_se_parecen_los_totales_de_dos_lecturas_que_dicen_lo_mismo(una, otra_, repite):
    """El 5 % y diez casos más, en cada semana vieja. Falla si uno de los dos se mueve: con pocos casos, unos cuantos ya son más del 5 %."""
    assert den_archivo._se_repite(_dudosa(range(50), una), _dudosa(range(50), otra_), "2026-12-29") == repite


def test_los_distritos_con_mas_casos_tienen_diez_o_mas():
    """Falla si entra uno con menos: con casi nada, cuál es primero depende del azar, y dos lecturas iguales no se parecerían."""
    m = den_sala.Lectura(date(2026, 12, 28), 2026, {"150101": [5, 5], "150102": [9, 0], "150103": [3] * 2}, [13, 8], [])
    assert den_archivo._con_mas_casos(m, [1, 2]) == ["150101"]


@pytest.mark.parametrize("dias", [(18, 19, 20), (14, 15, 18)])
def test_en_enero_una_correccion_tambien_se_acepta_a_los_tres_cortes(tmp_path, dias):
    """Con una o dos semanas cerradas, que siguen creciendo cada día lo que dice la tabla de atraso. Falla si se comparan como llegan: nunca serían
    iguales, y la corrección esperaría hasta fines de mes."""
    def lee_(dia, factor):
        corte = date(2027, 1, dia)
        partes = [den_lista.completa(d) if (d := den_lista.dias((2027, s), corte)) >= 4 else 0.2 for s in (1, 2, 3)]
        casos = {c: [int(factor * (300 + 40 * i + 10 * s) * p) for s, p in enumerate(partes)] for i, c in enumerate(CODIGOS[:30])}
        return den_sala.Lectura(corte, 2027, casos, [sum(v) for v in zip(*casos.values())], [])
    den_archivo.archiva(tmp_path, lee_(13, 1), cortes := {}, [])
    def acepta_(dia):
        try:
            return bool(den_archivo.compara(lee_(dia, 0.5), cortes, tmp_path))
        except den_archivo.Rechazada:
            return False
    assert [acepta_(d) for d in dias] == [False, False, True]


def test_una_espera_guardada_con_la_forma_de_antes_no_rompe_la_corrida(lectura, tmp_path):
    """No traía los distritos. Falla si la lectura dudosa siguiente sale como un error del programa, o si se confirma con ella."""
    dengue.arma(lectura, tmp_path, AHORA)
    assert not acepta(otra(lectura, 28, None, 0.6), tmp_path)
    guardada = json.loads((tmp_path / "pendiente.json").read_text())
    vieja = {k: guardada[k] for k in ("anio", "total", "semanas")}
    (tmp_path / "pendiente.json").write_text(json.dumps({**vieja, "cortes": ["2026-12-26", "2026-12-28"]}))
    with pytest.raises(den_archivo.Rechazada, match="van 1$"):
        dengue.arma(otra(lectura, 29, None, 0.6), tmp_path, ese_dia(otra(lectura, 29)))


def test_la_misma_tabla_con_otra_fecha_se_queda_con_la_suya(lectura, tmp_path):
    """La página cambió la fecha del corte y no los casos. Falla si se toma por una lectura nueva: la lista bajaría, porque daría por llegados
    casos que siguen faltando. Con un solo caso más, aunque sea de la semana que corre, ya es otra."""
    ayer = dengue.arma(lectura, tmp_path, AHORA)
    igual = lectura._replace(corte=date(2026, 12, 30))
    hoy = dengue.arma(igual, tmp_path, ese_dia(igual))
    assert [hoy[k] == ayer[k] for k in ("corte", "pais", "alto", "entra", "otros")] == [True] * 5
    assert [(a["codigo"], "30/12/2026" in a["texto"]) for a in hoy["avisos"]] == [("den-corte-repetido", True)]
    corre_ = {**lectura.casos, "150101": [*lectura.casos["150101"][:50], lectura.casos["150101"][50] + 1]}
    assert dengue.arma(igual._replace(casos=corre_), tmp_path, ese_dia(igual))["corte"] == "2026-12-30"


def test_la_segunda_corrida_del_dia_dice_lo_mismo_que_la_primera(lectura, tmp_path):
    """La misma lectura, con la misma fecha. Falla si sale que la sala repitió su tabla: todos los días habría un aviso falso."""
    primera, segunda = (dengue.arma(lectura, tmp_path, AHORA) for _ in range(2))
    assert primera == segunda and segunda["avisos"] == []


def test_la_misma_tabla_se_busca_entre_los_cortes_de_su_anio(lectura):
    """En enero la sala mostró un día el año nuevo y al siguiente volvió a la tabla de diciembre. Falla si se compara con la de 2027."""
    m = lectura._replace(corte=date(2027, 1, 6))
    cortes = {"2027-01-04": {"anio": 2026, "huella": den_archivo._huella(lectura)}, "2027-01-05": {"anio": 2027, "huella": "otra"}}
    assert den_archivo.sin_novedad(m, cortes)[0].corte == date(2027, 1, 4)


def test_a_comienzos_de_enero_tambien_se_nota_la_misma_tabla_con_otra_fecha(lectura, tmp_path):
    """El 8 de enero ninguna semana del año había terminado. Falla si por eso no hay con qué comparar: el 14, la primera entraría a medias."""
    dengue.arma(lectura, tmp_path, AHORA)
    for dia in (8, 14):
        doc = dengue.arma(de_2027(lectura, date(2027, 1, dia), 1), tmp_path, datetime(2027, 1, dia, 23, tzinfo=timezone.utc))
    assert doc["corte"] == "2027-01-08" and "den-corte-repetido" in [a["codigo"] for a in doc["avisos"]]


def sin_lugar(m, lugar: str):
    return m._replace(casos=_sin_el(lugar, m.casos))


def ausentes_de(m, carpeta) -> list[str]:
    return [a["texto"].partition(":")[0] for a in dengue.arma(m, carpeta, ese_dia(m))["avisos"] if a["codigo"] == "den-borrado"]


@pytest.mark.parametrize("lugar, nombre", [("24", "Tumbes"), ("20", "Piura"), ("2006", "Provincia de Sullana, Piura")])
def test_un_lugar_que_deja_de_traer_casos_se_avisa_hasta_que_vuelve(lectura, tmp_path, lugar, nombre):
    """Lo guardado, desde el primer día, ya tampoco los trae. Falla si el aviso se calla a la semana con el departamento todavía en blanco, si salen
    además sus provincias o sus distritos, si cambia de texto (la incidencia sumaría un comentario cada día) o si sigue cuando los casos vuelven."""
    dengue.arma(lectura, tmp_path, AHORA)
    dias = [sin_lugar(otro_dia(lectura, d), lugar) for d in (date(2026, 12, 28), date(2026, 12, 29), date(2027, 1, 5))]
    assert [ausentes_de(m, tmp_path) for m in dias] == [[nombre]] * 3
    assert "desde el corte del 28/12/2026 trae menos" in dengue.arma(dias[2], tmp_path, ese_dia(dias[2]))["avisos"][0]["texto"]
    assert ausentes_de(otro_dia(lectura, date(2027, 1, 6)), tmp_path) == []


@pytest.mark.parametrize("vuelve", [True, False])
def test_lo_que_faltaba_en_diciembre_se_sigue_diciendo_en_enero(lectura, tmp_path, vuelve):
    """La tabla del año nuevo empieza de cero. Falla si el cambio de año borra el aviso, si al comenzar, sin ninguna semana cerrada, se da por vuelto
    o si se compara el total de una semana con el de doce."""
    dengue.arma(lectura, tmp_path, AHORA)
    assert ausentes_de(sin_lugar(otro_dia(lectura, date(2026, 12, 28)), "20"), tmp_path) == ["Piura"]
    assert ausentes_de(sin_lugar(de_2027(lectura, date(2027, 1, 6), 1), "20"), tmp_path) == ["Piura"]
    enero = de_2027(lectura, date(2027, 1, 14), 2)
    assert ausentes_de(enero if vuelve else sin_lugar(enero, "20"), tmp_path) == ["Piura"] * (not vuelve)


def al(m, lugar: str, entre: int):
    """La misma lectura con una de cada ``entre`` partes de los casos de ese lugar."""
    return m._replace(casos={c: [n // entre for n in v] if c.startswith(lugar) else v for c, v in m.casos.items()})


@pytest.mark.parametrize("lugar", ["02", "11", "12", "13", "20", "24", "25"])
def test_un_departamento_que_trae_la_quinta_parte_se_avisa_todas_las_corridas(lectura, tmp_path, lugar):
    """El robot corre dos veces al día y guarda la tabla mala. Falla si el aviso sale en la primera y se pierde en la segunda: la incidencia se cerraría
    sola. Pasó cuando se comparaban promedios: con el brote creciendo, un quinto de lo de ahora le gana al promedio del año."""
    dengue.arma(lectura, tmp_path, AHORA)
    dias = [date(2026, 12, 28), date(2026, 12, 28), date(2026, 12, 29), date(2027, 1, 3), date(2027, 1, 8)]
    assert [ausentes_de(al(otro_dia(lectura, d), lugar, 5), tmp_path) for d in dias] == [[den_sala.nombra(lugar)]] * 5
    assert ausentes_de(otro_dia(lectura, date(2027, 1, 9)), tmp_path) == []


def test_si_un_lugar_que_falta_pierde_tambien_lo_que_le_quedaba_el_aviso_no_cambia(lectura, tmp_path):
    """Primero la quinta parte, después nada, después otra vez la quinta parte. Falla si desde el segundo día se compara con lo que quedaba: diría otra
    fecha, y con un quinto se daría por vuelto."""
    dengue.arma(lectura, tmp_path, AHORA)
    dias = [al(otro_dia(lectura, date(2026, 12, 28 + i)), "20", n) for i, n in enumerate((5, 10 ** 6, 5))]
    vistos = [[a["texto"] for a in dengue.arma(m, tmp_path, ese_dia(m))["avisos"] if a["codigo"] == "den-borrado"] for m in dias]
    assert len(vistos[0]) == 1 and vistos[0] == vistos[1] == vistos[2]


def test_un_departamento_que_falta_no_sale_en_dos_avisos(lectura, tmp_path):
    """Al lado de diciembre, un enero en blanco también parece que dejó de notificar. Falla si salen los dos avisos, que dicen lo mismo con otra fecha."""
    dengue.arma(lectura, tmp_path, AHORA)
    enero = sin_lugar(de_2027(lectura, date(2027, 1, 14), 2), "20")
    assert [a["codigo"] for a in dengue.arma(enero, tmp_path, ese_dia(enero))["avisos"] if "Piura" in a["texto"].partition(":")[0]] == ["den-borrado"]


def test_si_falta_la_provincia_que_tiene_casi_todos_se_dice_todos_los_dias(lectura, tmp_path):
    """Sin Trujillo, La Libertad queda en menos de la cuarta parte. Falla si se compara un departamento con lo que tenía otro tramo."""
    dengue.arma(lectura, tmp_path, AHORA)
    assert [ausentes_de(sin_lugar(otro_dia(lectura, date(2026, 12, d)), "1301"), tmp_path) for d in (28, 28, 29, 30)] == [["La Libertad"]] * 4


def test_una_provincia_que_no_vuelve_con_su_departamento_se_sigue_diciendo(lectura, tmp_path):
    """Falta Sullana, después toda Piura, y Piura vuelve sin Sullana. Falla si al decir solo el departamento se olvida la provincia."""
    dengue.arma(lectura, tmp_path, AHORA)
    faltas = [ausentes_de(sin_lugar(otro_dia(lectura, date(2026, 12, 28 + i)), x), tmp_path) for i, x in enumerate(("2006", "20", "2006", "2006"))]
    sullana = ["Provincia de Sullana, Piura"]
    assert faltas == [sullana, ["Piura"], sullana, sullana]


def test_un_lugar_que_vuelve_completo_despues_del_brote_deja_de_decirse(tmp_path):
    """Tacna tuvo su brote a comienzos de año y ahora trae 10 por semana: es la vigésima parte de su promedio. Falla si por eso, con todos sus casos,
    sigue saliendo ochenta y cuatro días."""
    con = den_sala.Lectura(date(2026, 12, 24), 2026, {"230101": [600] * 20 + [10] * 30, "150101": [900] * 50}, [1500] * 20 + [910] * 30, [])
    den_archivo.archiva(tmp_path, con, cortes := {}, [])
    sin = con._replace(corte=date(2026, 12, 28), casos=_sin_el("23", con.casos))
    assert list(den_archivo.ausentes(sin, cortes, tmp_path)) == ["23", "2301"]
    den_archivo.archiva(tmp_path, sin, cortes, [], den_archivo.ausentes(sin, cortes, tmp_path))
    assert den_archivo.ausentes(con._replace(corte=date(2026, 12, 29)), cortes, tmp_path) == {}


def test_el_dia_en_que_vuelve_sus_distritos_no_crecieron(lectura, tmp_path):
    """Falla si once distritos de Piura salen con el doble de casos, y siete días, cuando lo que pasó es que la fuente los había perdido."""
    dengue.arma(lectura, tmp_path, AHORA)
    dengue.arma(sin_lugar(otra(lectura, 28), "20"), tmp_path, ese_dia(otra(lectura, 28)))
    assert [a["codigo"] for a in dengue.arma(otra(lectura, 29), tmp_path, ese_dia(otra(lectura, 29)))["avisos"]] == []


TRAIA = {"desde": "2026-12-28", "antes": "2026-12-27", "anio": 2026, "semanas": {str(s): 90 for s in range(39, 51)}}


def test_el_que_ya_faltaba_no_empieza_a_faltar_otra_vez(tmp_path):
    """Al cerrar el año, el Observatorio trajo los casos de Piura que la sala ya no traía, y en enero sigue en blanco. Falla si el aviso cambia de fecha:
    la incidencia lo comentaría como si fuera otro."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 10), 2026, {"200101": [90] * 52, "150101": [900] * 52}, [990] * 52, []), {}, [])
    antes = {"20": TRAIA, "2001": TRAIA}
    enero = den_sala.Lectura(date(2027, 1, 14), 2027, {"150101": [900]}, [900], [])
    assert den_archivo.ausentes(enero, {"2027-01-08": {"anio": 2027, "faltan": antes}}, tmp_path) == antes
    assert den_archivo.ausentes(enero, {}, tmp_path)["20"]["desde"] == "2027-01-14"


def test_el_que_alguien_ya_comprobo_no_se_dice_y_se_sigue_sabiendo(lectura, tmp_path):
    """Faltan Piura y Tumbes, y alguien marca Piura en ``comprobados.json`` con la fecha del aviso. Falla si se dice igual; si salen en su lugar sus provincias o la semana en silencio, si se calla Tumbes, o si se olvida que faltaba: el día en que vuelva, sus once
    distritos saldrían como si hubieran crecido al doble."""
    dengue.arma(lectura, tmp_path, AHORA)
    dias = [sin_lugar(sin_lugar(otra(lectura, d), "20"), "24") for d in (28, 29)]
    assert ausentes_de(dias[0], tmp_path) == ["Piura", "Tumbes"]
    (tmp_path / "comprobados.json").write_text('{"20": "2026-12-28"}')
    doc = dengue.arma(dias[1], tmp_path, ese_dia(dias[1]) + timedelta(days=1))
    assert [(a["codigo"], a["texto"].partition(":")[0]) for a in doc["avisos"]] == [("den-borrado", "Tumbes")]
    assert {"20", "2006", "24"} <= set(json.loads((tmp_path / "cortes.json").read_text())["2026-12-29"]["faltan"])
    vuelven = dengue.arma(otra(lectura, 30), tmp_path, ese_dia(otra(lectura, 30)))
    assert not {"den-salto", "den-borrado"} & {a["codigo"] for a in vuelven["avisos"]}


JUEVES = den_sala.Lectura(date(2027, 1, 14), 2027, {}, [990], [])
FALTAN = {"20": {"desde": "2027-01-08"}, "2001": {"desde": "2027-01-08"}, "2006": {"desde": "2027-01-12"}, "24": {"desde": "2027-01-08"}}


@pytest.mark.parametrize("marcas, dice", [
    ({"20": "2027-01-08"}, ["Tumbes"]), ({"20": "2027-01-07"}, ["Piura", "Tumbes"]), ({"20": "2027-01-09"}, ["Piura", "Tumbes"]), ({"2006": "2027-01-12"}, ["Piura", "Tumbes"]),
    ({"2001": "2027-01-08", "2006": "2027-01-12"}, ["Piura", "Tumbes"]),
    ({"24": "2027-01-08", "21": "2027-01-08"}, ["Piura"]), ({"20": "2027-01-08", "24": "2027-01-08"}, [])])
def test_la_marca_calla_solo_lo_que_faltaba_cuando_se_anoto(tmp_path, capsys, marcas, dice):
    """Piura y Tumbes faltan desde el 8, y Sullana, que es de Piura, se notó recién el 12. Falla si la marca de una provincia calla a su departamento, si la del
    departamento no cubre a la que se notó después, o si vale con otra fecha que la del aviso: con una posterior, si vuelve y se pierde otra vez antes de ese día, nadie lo sabría."""
    (tmp_path / "comprobados.json").write_text(json.dumps(marcas))
    callados = den_archivo.comprobados(tmp_path, date(2027, 1, 14), FALTAN)
    avisos = den_archivo.avisa_ausentes(JUEVES, {c: {**x, "antes": "2027-01-01", "anio": 2027} for c, x in FALTAN.items()}, callados)
    assert [a["texto"].partition(":")[0] for a in avisos] == dice
    lineas = capsys.readouterr().out.splitlines()
    assert [linea.partition(", anotado con")[0] for linea in lineas] == [f"::notice::den-comprobado: {den_sala.nombra(c)}" for c in marcas]
    assert [linea.endswith("no se avisa que falta") for linea in lineas] == [c in callados for c in marcas]


def test_la_corrida_dice_por_que_una_marca_no_calla_nada(tmp_path, capsys):
    """Falla si quien puso la fecha de hoy en vez de la del aviso no encuentra cuál era, o si no se distingue del que no falta."""
    (tmp_path / "comprobados.json").write_text('{"20": "2027-01-14", "21": "2027-01-08"}')
    assert den_archivo.comprobados(tmp_path, date(2027, 1, 14), FALTAN) == set()
    assert capsys.readouterr().out.splitlines() == [
        "::notice::den-comprobado: Piura, anotado con el corte del 14/01/2027: no calla nada: falta desde otro corte, el del 08/01/2027",
        "::notice::den-comprobado: Puno, anotado con el corte del 08/01/2027: no calla nada: ese lugar no falta"]


def test_si_volvio_y_se_pierde_otra_vez_se_dice_aunque_este_comprobado(lectura, tmp_path):
    """Alguien anotó a Tumbes el 28. Vuelve el 29 y el 30 se pierde de nuevo. Falla si la marca sigue callando: nadie lo sabría en doce semanas."""
    dengue.arma(lectura, tmp_path, AHORA)
    (tmp_path / "comprobados.json").write_text('{"24": "2026-12-28"}')
    dias = [(28, "24"), (29, "99"), (30, "24"), (31, "24")]
    assert [ausentes_de(sin_lugar(otra(lectura, d), x), tmp_path) for d, x in dias] == [[], [], ["Tumbes"], ["Tumbes"]]


@pytest.mark.parametrize("escrito, vale", [
    ('{"20": "2027-01-08"}', ["20", "2001", "2006"]), ('{"2006": "2027-01-12"}', ["2006"]), ("{}", []), (None, []), ('{"a":' * 90_000, None),
    ('{"20": "2027-01-15"}', None), ('{"20": "14/01/2027"}', None), ('{"99": "2027-01-14"}', None), ('{"200601": "2027-01-14"}', None), ('{"20": 14}', None),
    ('["20"]', None), ('{"20": "2027-01-14"', None), ('{"": "2027-01-14"}', None)])
def test_si_la_marca_esta_mal_escrita_no_se_usa_y_se_dice(tmp_path, capsys, escrito, vale):
    """Es el único archivo que se escribe a mano. Falla si un error de escritura detiene la lista o se calla, o si una fecha que no llega vale para siempre."""
    if escrito is not None:
        (tmp_path / "comprobados.json").write_text(escrito)
    assert den_archivo.comprobados(tmp_path, date(2027, 1, 14), FALTAN) == set(vale or [])
    assert ("::warning::den-comprobados-ilegible" in capsys.readouterr().err) == (vale is None)


DICIEMBRE = {"200101": [90] * 51, "200601": [90] * 51, "150101": [900] * 51}


@pytest.mark.parametrize("cuando", ["la version anterior", "el cierre"])
def test_en_enero_se_dice_aunque_el_primer_corte_no_lo_dijera(tmp_path, cuando):
    """El corte del 14 quedó guardado sin decir que falta Piura: porque lo guardó una versión que no lo miraba, o porque diciembre tampoco la traía
    hasta que el Observatorio cerró el año. Falla si de que no esté dicho se saca que alguien lo quitó."""
    diciembre = _sin_el("20", DICIEMBRE) if cuando == "el cierre" else DICIEMBRE
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 1), 2026, diciembre, [900] * 51, []), {}, [])
    jueves = den_sala.Lectura(date(2027, 1, 14), 2027, {"150101": [900]}, [900], [])
    den_archivo.archiva(tmp_path, jueves, cortes := {}, [])
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 15), 2026, DICIEMBRE, [1080] * 51, []), {}, [])
    den_archivo.escribe(tmp_path / "cortes.json", cortes)
    assert list(den_archivo.ausentes(jueves._replace(corte=date(2027, 1, 16)), cortes, tmp_path)) == ["20", "2001", "2006"]


@pytest.mark.parametrize("dia_2026, lo_dijo", [(15, 2027), (12, 2026)])
def test_un_dia_de_la_tabla_vieja_en_enero_no_borra_lo_que_falta(tmp_path, dia_2026, lo_dijo):
    """La sala ya mostraba 2027 y un día vuelve a la tabla de 2026. El 15, con lo que faltaba en 2027 ya dicho; o el 12, y ahí se ve que falta, cuando 2027
    aún no tenía una semana que mirar. Falla si se toma lo dicho en el último corte, sea del año que sea, o solo lo del año: se callaría Sullana."""
    falta = {"2006": {"desde": "2027-01-12", "antes": "2027-01-01", "anio": 2026, "semanas": {str(s): 90 for s in range(40, 52)}}}
    cortes = {"2027-01-11": {"anio": 2027}, f"2027-01-{dia_2026}": {"anio": 2026, "faltan": falta if lo_dijo == 2026 else {}}}
    cortes |= {"2027-01-14": {"anio": 2027, "faltan": falta}} if lo_dijo == 2027 else {}
    m = den_sala.Lectura(date(2027, 1, 16), 2027, {"200101": [90], "150101": [900]}, [990], [])
    assert den_archivo.ausentes(m, cortes, tmp_path) == falta


def test_lo_que_ya_se_dijo_este_anio_no_cambia_por_la_tabla_vieja(tmp_path):
    """Sin una semana que mirar, los dos cortes dicen que falta Sullana, con otra fecha: Piura volvió un día, en la tabla de 2026, y se perdió de nuevo. Falla
    si gana la de 2026: la incidencia lo comentaría como si fuera otro."""
    otro = {**TRAIA, "desde": "2027-01-12", "antes": "2027-01-11"}
    cortes = {"2027-01-11": {"anio": 2027, "faltan": {"2006": TRAIA}}, "2027-01-12": {"anio": 2026, "faltan": {"2006": otro}}}
    m = den_sala.Lectura(date(2027, 1, 14), 2027, {"150101": [900]}, [900], [])
    assert den_archivo.ausentes(m, cortes, tmp_path) == {"2006": TRAIA}


@pytest.mark.parametrize("volvio", ["2027-01-28", "2027-01-13"])
def test_el_que_ya_volvio_este_anio_no_falta_por_lo_de_diciembre(tmp_path, volvio):
    """Faltaba en diciembre, volvió en enero y en febrero tiene menos casos que en su brote. Falla si con 2027 ya mirado, aunque sea una semana, se sigue
    leyendo lo de 2026."""
    cortes = {"2026-12-31": {"anio": 2026, "faltan": {"20": TRAIA}}, volvio: {"anio": 2027}}
    m = den_sala.Lectura(date(2027, 2, 11), 2027, {"200101": [50, 20, 10, 10], "150101": [900] * 4}, [990] * 4, [])
    assert den_archivo._sigue(m, "20", TRAIA) and den_archivo.ausentes(m, cortes, tmp_path) == {}


@pytest.mark.parametrize("piura, lima, falta", [(25, 450, False), (25, 900, True), (60, 900, False), (60, 2000, True), (30, 0, True), (35, 0, False)])
def test_en_enero_se_mira_tambien_lo_que_cambiaron_los_demas(tmp_path, piura, lima, falta):
    """Piura traía 90 por semana y Lima 900. A cinco días de cerrada, a la primera de enero le han llegado tres de cada cuatro casos. Si a todo el país le llegó
    la mitad, 25 en Piura son los que tocaban; si el brote crece en todas partes, 60 no. Falla si se mira solo a Piura: por los feriados seguiría saliendo, y
    con el brote creciendo un tercio pasaría por todo. Si no hay con quién comparar, se mira solo a ella."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 20), 2026, {"150101": [900] * 52}, [900] * 52, []), {}, [])
    cortes = {"2026-12-31": {"anio": 2026, "faltan": {"20": {**TRAIA, "antes": "2027-01-20"}}}}
    m = den_sala.Lectura(date(2027, 1, 14), 2027, {"200101": [piura], "150101": [lima]}, [piura + lima], [])
    assert ("20" in den_archivo.ausentes(m, cortes, tmp_path)) == falta


def test_lo_que_falta_por_llegar_no_es_que_el_pais_haya_bajado():
    """Lima traía 900 por semana. A los cinco días de cerrada la primera de enero han llegado 648, que son los que tocan. Falla si se comparan como llegaron:
    parecería que el país bajó más de la cuarta parte, y a Piura se le pediría menos."""
    guardado = {"corte": "2027-01-30", "semanas": 52, "casos": {"150101": [900] * 52}, "pais": []}
    m = den_sala.Lectura(date(2027, 1, 14), 2027, {"150101": [round(900 * den_lista.completa(5))]}, [900], [])
    assert den_lista.completa(5) < 0.8 and den_archivo._los_demas(m, TRAIA, guardado, ["20"]) == pytest.approx(1, abs=0.01)


def test_los_que_tambien_faltan_no_cuentan_entre_los_demas(tmp_path):
    """Faltan Lima y Piura, y Piura trae un quinto; Áncash sigue igual. Falla si los demás bajan porque falta Lima: a Piura se le pediría la
    mitad, y se daría por vuelta."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 20), 2026, {"150101": [900] * 52, "020101": [90] * 52}, [990] * 52, []), {}, [])
    lima = {**TRAIA, "semanas": dict.fromkeys(TRAIA["semanas"], 900)}
    cortes = {"2026-12-31": {"anio": 2026, "faltan": {"15": lima, "20": TRAIA, "2001": TRAIA}}}
    m = den_sala.Lectura(date(2027, 1, 14), 2027, {"200101": [18], "020101": [70]}, [88], [])
    assert {"15", "20", "2001"} <= set(den_archivo.ausentes(m, cortes, tmp_path))


@pytest.mark.parametrize("semanas_2026, anio, sale", [(52, 2027, 2.0), (47, 2027, 1.0), (30, 2027, 1.0), (52, 2026, 1.0)])
def test_si_el_archivo_no_trae_esas_semanas_no_se_mira_a_los_demas(semanas_2026, anio, sale):
    """Alguien devolvió ``casos/2026.json`` a una versión de hace meses, como dice ``docs/operaciones.md``. Falla si buscar las semanas que ya no están detiene la
    corrida, o si dentro de un mismo año se compara con el anterior."""
    guardado = {"corte": "2027-01-20" if semanas_2026 == 52 else "2026-07-30", "semanas": semanas_2026, "casos": {"150101": [900] * semanas_2026}, "pais": []}
    m = den_sala.Lectura(date(anio, 12, 31), anio, {"150101": [1800] * 4}, [1800] * 4, [])
    assert den_archivo._los_demas(m, TRAIA, guardado, ["20"]) == sale


def _en_enero_2027(tmp_path, diciembre, enero, faltan_, ayer=None):
    """Los que faltan el 14 de enero: ``diciembre``, lo que cada distrito traía por semana al terminar 2026; ``ayer``, los que faltaban en el corte del 13."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 20), 2026, {c: [n] * 52 for c, n in diciembre.items()}, [sum(diciembre.values())] * 52, []), {}, [])
    cortes = {"2026-12-31": {"anio": 2026, "faltan": faltan_}} | ({"2027-01-13": {"anio": 2027, "faltan": ayer}} if ayer is not None else {})
    return den_archivo.ausentes(den_sala.Lectura(date(2027, 1, 14), 2027, {c: [n] for c, n in enero.items()}, [sum(enero.values())], []), cortes, tmp_path)


def test_que_un_departamento_grande_traiga_poco_no_da_por_vuelto_a_otro(tmp_path):
    """Piura trae un quinto, y Lima la cuarta parte sin que nadie lo sepa; Áncash e Ica siguen igual. Falla si se mira la suma del país, que baja a la tercera
    parte: a Piura se le pedirían 12 casos y trae 13."""
    diciembre, enero = {"150101": 900, "020101": 90, "110101": 90, "200101": 90}, {"150101": 162, "020101": 65, "110101": 65, "200101": 13}
    assert "20" in _en_enero_2027(tmp_path, diciembre, enero, {"20": {**TRAIA, "antes": "2027-01-20"}})


def test_el_que_falta_por_primera_vez_no_sirve_para_comparar_a_otro(tmp_path):
    """Piura trae un quinto desde diciembre, y así quedó guardada; en la primera lectura de enero tampoco viene Lima, y los casos de Áncash bajaron. Falla si
    Lima cuenta entre los demás: a Piura se le pediría la mitad de lo que toca, y no volvería a salir."""
    enero = {"020101": 45, "200101": 13}
    assert {"15", "20"} <= set(_en_enero_2027(tmp_path, {"150101": 900, "020101": 90, "200101": 18}, enero, {"20": {**TRAIA, "antes": "2027-01-20"}}))


def test_al_que_le_falta_una_provincia_tampoco_sirve_para_comparar_a_otro(tmp_path):
    """Piura trae un quinto, y a Lima le faltan la provincia de Lima y casi toda Huaura. Falla si solo se deja fuera al departamento que falta entero: el resto
    de Lima bajaría lo que se le pide a Piura."""
    diciembre, enero = {"150101": 900, "150801": 500, "020101": 90, "200101": 90}, {"150801": 100, "020101": 45, "200101": 13}
    assert {"1501", "20"} <= set(_en_enero_2027(tmp_path, diciembre, enero, {"20": {**TRAIA, "antes": "2027-01-20"}}))


def test_el_que_faltaba_en_diciembre_y_volvio_no_sirve_para_comparar_a_otro(tmp_path):
    """A Lima y a Piura les faltaba algo al terminar el año, y lo guardado de Lima es un quinto. Lima vuelve el 13 y Piura el 14, completa. Falla si Lima cuenta
    entre los demás: parecería que los demás crecieron el triple, y Piura saldría doce semanas."""
    antes = {**TRAIA, "antes": "2027-01-20"}
    enero = {"150101": 648, "020101": 65, "200101": 65}
    assert _en_enero_2027(tmp_path, {"150101": 180, "020101": 90, "200101": 90}, enero, {"15": antes, "20": antes}, {"20": antes}) == {}


@pytest.mark.parametrize("tacna, sale", [([10, 10, 10, 10], 0.5), ([10, 10, 10, 9], 1.0)])
def test_un_departamento_con_pocos_casos_no_dice_cuanto_cambiaron_los_demas(tacna, sale):
    """Lima sigue igual y Tacna no trae ninguno: con 40 casos en las cuatro semanas cuenta, con 39 no. Falla si se mueve el límite: con dos o tres casos por
    semana, el doble o ninguno es lo de siempre."""
    guardado = {"corte": "2027-01-30", "semanas": 50, "casos": {"150101": [900] * 50, "230101": [90] * 46 + tacna}, "pais": []}
    m = den_sala.Lectura(date(2027, 12, 31), 2027, {"150101": [900] * 4}, [900] * 4, [])
    assert den_archivo._los_demas(m, TRAIA, guardado, ["20"]) == sale


@pytest.mark.parametrize("lima", ["15", "1501"])
def test_el_que_se_perdio_en_enero_tampoco_sirve_para_comparar_a_otro(tmp_path, lima):
    """Lima, o solo su provincia, y Piura faltan desde la primera lectura de enero, cuando ya van cinco semanas, y Piura trae un quinto. Áncash baja a tres
    cuartos. Falla si cuentan los que ya se dicen, o si Piura se compara consigo misma: su quinta parte sería lo normal."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 20), 2026, {"150101": [900] * 52, "020101": [88] * 52, "200101": [90] * 52}, [1078] * 52, []), {}, [])
    cortes = {"2027-02-10": {"anio": 2027, "faltan": {lima: {**TRAIA, "desde": "2027-01-14"}, "20": {**TRAIA, "desde": "2027-01-14"}}}}
    m = den_sala.Lectura(date(2027, 2, 11), 2027, {"200101": [18] * 5, "020101": [66] * 5}, [84] * 5, [])
    assert list(den_archivo.ausentes(m, cortes, tmp_path)) == [lima, "20"]


def test_el_que_se_pierde_en_esta_lectura_tampoco_sirve_para_comparar_a_otro(tmp_path):
    """Piura trae un quinto desde diciembre, los casos de Áncash bajaron a la mitad, y Lima, que ayer estaba, hoy no viene. Falla si Lima cuenta: a Piura se le
    pediría la mitad de lo que toca, y no volvería a salir."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 20), 2026, {"150101": [900] * 52, "020101": [90] * 52, "200101": [90] * 52}, [1080] * 52, []), {}, [])
    ayer = den_sala.Lectura(date(2027, 2, 10), 2027, {"150101": [900] * 5, "020101": [45] * 5, "200101": [18] * 5}, [963] * 5, [])
    den_archivo.archiva(tmp_path, ayer, cortes := {}, [], {"20": {**TRAIA, "desde": "2027-01-14"}})
    hoy = ayer._replace(corte=date(2027, 2, 11), casos={c: v for c, v in ayer.casos.items() if c != "150101"})
    assert list(den_archivo.ausentes(hoy, cortes, tmp_path)) == ["15", "1501", "20"]


def test_si_en_los_demas_no_hay_ningun_caso_se_mira_solo_a_ese_lugar(tmp_path):
    """Tres departamentos con 12 casos por semana no traen ninguno en la primera de enero, y eso no se nota. Falla si a Piura, que trae 5 de 65, se le pide la
    mitad de nada: se daría por vuelta."""
    pocos = ("020101", "110101", "230101")
    enero = {"200101": 5, **dict.fromkeys(pocos, 0)}
    assert "20" in _en_enero_2027(tmp_path, {"200101": 90, **dict.fromkeys(pocos, 12)}, enero, {"20": {**TRAIA, "antes": "2027-01-20"}})


def test_un_departamento_con_muchas_provincias_cuenta_una_vez():
    """En Lima y en Ica los casos se duplicaron; en Áncash, que tiene cuatro provincias en la tabla, no. Falla si cada provincia cuenta como un departamento: el
    del medio sería otro."""
    guardado = {"corte": "2027-01-30", "semanas": 50, "casos": {c: [90] * 50 for c in ("150101", "110101", "020101", "020201", "020301", "021801")}, "pais": []}
    m = den_sala.Lectura(date(2027, 12, 31), 2027, {c: [180 if c[:2] != "02" else 90] * 4 for c in guardado["casos"]}, [720] * 4, [])
    assert den_archivo._los_demas(m, TRAIA, guardado, ["20"]) == 2


@pytest.mark.parametrize("corte, anio, dice", [
    (date(2027, 1, 14), 2027, "trae menos de la mitad de los casos que se esperaban en la primera semana de 2027, o en todas las que van. Lo esperado sale de los que traía "
                              "hasta el corte del 27/12/2026 y de cuánto subieron o bajaron desde entonces los casos en los demás departamentos."),
    (date(2027, 1, 12), 2027, "no trae los casos que traía hasta el del 27/12/2026, y todavía no hay una semana de 2027 con que saber si volvieron."),
    (date(2027, 1, 12), 2026, "trae menos de la mitad de los casos que traía hasta el del 27/12/2026.")])
def test_en_enero_el_aviso_dice_con_que_se_compara(tmp_path, corte, anio, dice):
    """Piura trae lo mismo que en diciembre, y en los demás departamentos los casos se triplicaron. Falla si el aviso dice que trae menos de la mitad de los que
    traía: quien lo compruebe en la página verá que no es verdad. Y sin una semana cerrada, si dice que se comparó."""
    faltan_ = _en_enero_2027(tmp_path, {"150101": 900, "020101": 90, "200101": 90}, {"150101": 1944, "020101": 194, "200101": 65}, {"20": {**TRAIA, "antes": "2026-12-27"}})
    [enero] = den_archivo.avisa_ausentes(den_sala.Lectura(corte, anio, {}, [0], []), faltan_)
    assert enero["texto"] == f"Piura: desde el corte del 28/12/2026 {dice} Puede faltar en la fuente: compruébelo, no lo tome como una mejora."


def test_en_enero_se_dice_el_ultimo_corte_que_lo_traia(tmp_path):
    """El 14 de enero Piura vino entera y el 21 no trae nada: falta frente al 14 y también al paso de diciembre. Falla si el aviso dice que se la vio por
    última vez en diciembre."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 1), 2026, DICIEMBRE, [1080] * 51, []), {}, [])
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 14), 2027, {"200101": [90], "150101": [900]}, [990], []), cortes := {}, [])
    faltan_ = den_archivo.ausentes(den_sala.Lectura(date(2027, 1, 21), 2027, {"150101": [900] * 2}, [900] * 2, []), cortes, tmp_path)
    assert {c: x["antes"] for c, x in faltan_.items()} == {"20": "2027-01-14", "2001": "2027-01-14", "2006": "2027-01-01"}


@pytest.mark.parametrize("tenia, sigue", [(0, False), (1, True)])
def test_al_que_no_se_le_espera_ninguno_ya_no_se_le_echa_de_menos(tenia, sigue):
    """Tuvo sus casos a comienzos de año y ninguno en las cuatro últimas semanas: en enero, no traer ninguno es lo normal. Falla si se sigue diciendo doce
    semanas, o si se deja de decir del que sí tenía."""
    antes = {**TRAIA, "semanas": {str(s): 90 if s < 11 else tenia for s in range(1, 51)}}
    m = den_sala.Lectura(date(2027, 1, 14), 2027, {"150101": [900]}, [900], [])
    assert den_archivo._sigue(m, "20", antes) == sigue


@pytest.mark.parametrize("dia", [29, 22, 21, 20, 10])
def test_si_la_sala_retrocede_con_un_lugar_en_falta_se_rechaza_y_no_tropieza(lectura, tmp_path, dia):
    """El 30 estaba entero, el 31 falta Piura y la página muestra un corte de antes, con todas sus columnas. Falla si buscar las semanas que a ese corte
    todavía no se le miran acaba en un error del programa: el robot se detendría sin decir por qué."""
    dengue.arma(m := otra(lectura, 30), tmp_path, ese_dia(m))
    dengue.arma(m := sin_lugar(otra(lectura, 31), "20"), tmp_path, ese_dia(m))
    viejo = sin_lugar(otra(lectura, dia), "20")
    with pytest.raises(den_archivo.Rechazada, match=f"trae el corte del 2026-12-{dia}"):
        dengue.arma(viejo, tmp_path, datetime(2027, 1, 1, tzinfo=timezone.utc))


def test_el_que_pierde_todo_el_anio_no_vuelve_sin_sus_doce_ultimas(tmp_path):
    """Tuvo casi todos sus casos en verano. Un día no trae ninguno del año y al otro trae los de verano, sin los de las doce últimas semanas. Falla si se
    guarda solo que perdió los del año: con los de verano pasaría de la mitad, y lo que falta es justo lo que mira el modelo."""
    verano, ultimas = [900] * 20 + [0] * 18, [10] * 12
    con = den_sala.Lectura(date(2026, 12, 28), 2026, {"200101": verano + ultimas, "150101": [900] * 50}, [900] * 50, [])
    den_archivo.archiva(tmp_path, con, cortes := {}, [])
    dicen = []
    for dia, trae in ((29, [0] * 50), (30, verano + [0] * 12), (31, verano + ultimas)):
        m = con._replace(corte=date(2026, 12, dia), casos={**con.casos, "200101": trae})
        dicen.append(faltan_ := den_archivo.ausentes(m, cortes, tmp_path))
        den_archivo.archiva(tmp_path, m, cortes, [], faltan_)
    assert [list(d) for d in dicen] == [["20", "2001"], ["20", "2001"], []]


def test_el_que_no_se_pudo_mirar_con_la_semana_recien_cerrada_sale_cuando_se_puede(tmp_path):
    """El lunes 11 de enero la primera semana llevaba dos días cerrada y todavía no se usaba. Falla si el jueves se cree que ya se había visto: no saldría
    nunca."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 1), 2026, {"200101": [90] * 51, "150101": [900] * 51}, [990] * 51, []), {}, [])
    lunes, jueves = (den_sala.Lectura(date(2027, 1, d), 2027, {"150101": [900, 90]}, [900, 90], []) for d in (11, 14))
    assert den_archivo.ausentes(lunes, cortes := {}, tmp_path) == {}
    den_archivo.archiva(tmp_path, lunes, cortes, [])
    assert list(den_archivo.ausentes(jueves, cortes, tmp_path)) == ["20", "2001"]


@pytest.mark.parametrize("corte, tenia, trae, falta", [
    ((2027, 1, 14), 20, [0], True), ((2027, 1, 14), 19, [0], False), ((2027, 1, 14), 20, [1], False), ((2027, 1, 21), 20, [1, 0], False), ((2027, 1, 28), 7, [0, 0, 0], True),
    ((2027, 1, 28), 6, [0, 0, 0], False), ((2027, 2, 4), 20, [0, 0, 0, 0], False)])
def test_en_enero_falta_el_que_terminaba_el_anio_con_casos_y_no_trae_ninguno(tmp_path, corte, tenia, trae, falta):
    """Ningún corte del año lo trajo, y comparar con el anterior no lo ve. Falla si se calla, si se mueve el límite de veinte casos esperados al paso de
    las cuatro últimas semanas, si basta con que haya bajado, o si se sigue comparando con diciembre cuando el año ya se compara solo."""
    diciembre = {"200101": [600] * 46 + [2 * tenia, 0, 2 * tenia, 0, 600], "150101": [900] * 51}  # la 51 terminó tres días antes del corte
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2026, 12, 29), 2026, diciembre, [900] * 51, []), {}, [])
    enero = den_sala.Lectura(date(*corte), 2027, {"200101": trae, "150101": [900] * len(trae)}, [900] * len(trae), [])
    assert list(den_archivo.ausentes(enero, {}, tmp_path)) == ["20", "2001"] * falta


#: Lo que ha llegado a los cinco días de cerrada la semana, que es cuando se lee la primera de enero.
A_CINCO_DIAS = den_lista.completa(5)


def _llegan(**de_cada_uno: int) -> dict[str, int]:
    """De esos casos en la primera semana de enero, los que ya han llegado el día 14."""
    return {c[1:]: round(n * A_CINCO_DIAS) for c, n in de_cada_uno.items()}


@pytest.mark.parametrize("piura, falta", [(200, True), (295, True), (305, False), (600, False)])
def test_en_enero_se_nota_un_tercio_aunque_el_brote_crezca(tmp_path, piura, falta):
    """Piura traía 300 por semana y en los demás los casos se duplicaron: tocaban 600. Un tercio son 200, más de la mitad de lo que traía. Falla si se mira
    solo a Piura, si no se cuenta lo que falta por llegar o si se mueve el límite de la mitad."""
    enero = _llegan(_150101=1800, _020101=180, _110101=180, _200101=piura)
    assert list(_en_enero_2027(tmp_path, {"150101": 900, "020101": 90, "110101": 90, "200101": 300}, enero, {})) == ["20", "2001"] * falta


@pytest.mark.parametrize("tenia, lima, falta", [(39, 900, False), (41, 900, True), (30, 1800, True), (60, 450, False)])
def test_en_enero_un_lugar_con_pocos_casos_no_se_mira(tmp_path, tenia, lima, falta):
    """Trae 10 cuando tocaban 39 o 41, y los demás siguen igual. Falla si se mueve el límite de cuarenta: con menos, la cuarta parte es una semana cualquiera. Y
    si se mira cuántos traía y no cuántos tocan: en los dos últimos, Lima dobla sus casos o los baja a la mitad."""
    enero = _llegan(_150101=lima, _200101=10)
    assert list(_en_enero_2027(tmp_path, {"150101": 900, "200101": tenia}, enero, {})) == ["20", "2001"] * falta


def test_en_enero_se_nota_una_provincia_que_trae_un_tercio(tmp_path):
    """Sullana trae 30 de sus 90 casos y el resto de Piura los 300 que tocan. Falla si solo se miran los departamentos: el suyo trae casi todo."""
    enero = _llegan(_150101=900, _200101=300, _200601=30)
    assert list(_en_enero_2027(tmp_path, {"150101": 900, "200101": 300, "200601": 90}, enero, {})) == ["2006"]


@pytest.mark.parametrize("dia, trae, falta", [
    (date(2027, 1, 28), [100, 300, 300], True), (date(2027, 1, 28), [300, 100, 100], False), (date(2027, 2, 4), [100] * 4, False), (date(2027, 1, 12), [100], False)])
def test_en_enero_se_mira_la_primera_semana_y_solo_las_tres_primeras(tmp_path, dia, trae, falta):
    """Tocaban 300. Falla si se mira otra semana o el promedio, que dos completas taparían; si con cuatro se sigue comparando con diciembre, cuando el año
    ya se compara con el corte anterior; o si se usa una semana que no lleva cuatro días cerrada."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 20), 2026, {"150101": [900] * 52, "200101": [300] * 52}, [1200] * 52, []), {}, [])
    m = den_sala.Lectura(dia, 2027, {"150101": [900] * len(trae), "200101": trae}, [1200] * len(trae), [])
    assert list(den_archivo.ausentes(m, {}, tmp_path)) == ["20", "2001"] * falta


@pytest.mark.parametrize("ultimas, enero, falta", [([50, 100, 200, 400], 150, True), ([400, 200, 100, 50], 30, False)])
def test_en_enero_se_compara_con_la_ultima_semana_de_diciembre_y_la_fecha_no_cambia(tmp_path, ultimas, enero, falta):
    """Los demás siguen igual. Subía hasta 400 y trae 150, o bajaba hasta 50 y trae 30. Falla si se compara con el promedio de las cuatro, 187: el primero no se
    diría y el segundo sí. Y si al día siguiente, porque ese promedio ya lo daría por vuelto, el aviso cambia de fecha."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 20), 2026, {"150101": [900] * 52, "200101": [90] * 48 + ultimas}, [990] * 52, []), cortes := {}, [])
    m = den_sala.Lectura(date(2027, 1, 14), 2027, {c: [n] for c, n in _llegan(_150101=900, _200101=enero).items()}, [990], [])
    faltan_ = den_archivo.ausentes(m, cortes, tmp_path)
    assert list(faltan_) == ["20", "2001"] * falta
    den_archivo.archiva(tmp_path, m, cortes, [], faltan_)
    assert den_archivo.ausentes(m._replace(corte=date(2027, 1, 15)), cortes, tmp_path) == faltan_


@pytest.mark.parametrize("lima, dichos", [(0, {}), (90, {"15": {**TRAIA, "antes": "2027-01-20"}})])
def test_en_enero_no_se_compara_con_el_que_falta_ni_consigo_mismo(tmp_path, lima, dichos):
    """En Áncash los casos se duplicaron, y a Piura le tocaban 180: trae 62. Lima no trae ninguno, o ya se decía que falta. Falla si Lima cuenta entre los demás, o
    si cuenta Piura: le tocarían 121 o menos, y 62 pasarían."""
    enero = _llegan(_150101=lima, _020101=180, _200101=62)
    assert "20" in _en_enero_2027(tmp_path, {"150101": 900, "020101": 90, "200101": 90}, enero, dichos)


def test_la_misma_lectura_de_enero_otra_vez_dice_lo_mismo(tmp_path):
    """El robot corre dos veces al día. A Áncash le llega el 30 %; Piura, con su brote de bajada, trae el 48 % de lo de diciembre, e Ica y Lima, el 90 y el 120.
    Falla si en la segunda corrida Áncash, que ya se dijo, sale de la cuenta: el del medio subiría de 90 a 105 %, y saldría Piura, a la que no le falta nada."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 20), 2026, {c: [100] * 52 for c in ("020101", "110101", "150101", "200101")}, [400] * 52, []), cortes := {}, [])
    m = den_sala.Lectura(date(2027, 1, 14), 2027, {c: [n] for c, n in _llegan(_020101=30, _110101=90, _150101=120, _200101=48).items()}, [288], [])
    una = den_archivo.ausentes(m, cortes, tmp_path)
    den_archivo.archiva(tmp_path, m, cortes, [], una)
    assert list(una) == ["02", "0201"] and den_archivo.ausentes(m, cortes, tmp_path) == una


def test_el_que_vuelve_ya_sirve_para_comparar_en_esa_misma_lectura(tmp_path):
    """Lima y Piura faltan desde enero. Lima vuelve con el 60 % de lo de diciembre y Piura trae el 52; Áncash, el 100, e Ica, el 120. Sin Lima, el del medio es
    110 y a Piura le falta más de la mitad; con ella, 100, y ya no. Falla si Lima cuenta recién en la corrida siguiente: con la misma lectura, el aviso de Piura
    saldría en una y en la otra no."""
    dic = {c: [90] * 52 for c in ("020101", "110101", "150101", "200101")}
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 20), 2026, dic, [360] * 52, []), {}, [])
    antes = {**TRAIA, "desde": "2027-01-14", "antes": "2027-01-20"}
    cortes = {"2027-02-10": {"anio": 2027, "faltan": {"15": antes, "20": antes}}}
    m = den_sala.Lectura(date(2027, 2, 11), 2027, {"020101": [90] * 5, "110101": [108] * 5, "150101": [54] * 5, "200101": [47] * 5}, [299] * 5, [])
    assert den_archivo.ausentes(m, cortes, tmp_path) == {}
    assert list(den_archivo.ausentes(m._replace(casos={**m.casos, "150101": [18] * 5}), cortes, tmp_path)) == ["15", "20"]


def test_las_tablas_de_dos_anios_con_la_misma_fecha_se_recuerdan_las_dos(tmp_path):
    """Piura faltaba el 6 de enero. El 8 la sala muestra la tabla de 2026, con Piura entera, y luego, en dos corridas, la de 2027 con esa misma fecha, y así tres veces.
    Falla si de la primera no queda nada: en la corrida siguiente Piura faltaría otra vez. O si la segunda se guarda dentro de sí misma y el archivo crece."""
    viejo = den_sala.Lectura(date(2027, 1, 8), 2026, DICIEMBRE, [1080] * 51, [])
    nuevo = den_sala.Lectura(date(2027, 1, 8), 2027, {"150101": [900]}, [900], [])
    cortes = {"2027-01-06": {"anio": 2026, "faltan": {"20": TRAIA}}}
    for m in (viejo, nuevo, nuevo) * 3:
        den_archivo.archiva(tmp_path, m, cortes, [], den_archivo.ausentes(m, cortes, tmp_path))
    assert den_archivo.ausentes(nuevo, cortes, tmp_path) == {}
    assert (cortes["2027-01-08"]["anio"], cortes["2027-01-08"]["otro"]["anio"]) == (2027, 2026) and "otro" not in cortes["2027-01-08"]["otro"]


def test_la_tabla_del_anio_que_quedo_en_segundo_lugar_tambien_sirve_para_comparar(tmp_path):
    """El 14 la sala muestra 2027 y luego, con la misma fecha, 2026. Falla si al día siguiente se acepta una tabla de 2027 con nueve veces los casos, si no se
    nota que trae los mismos con otra fecha, o si se pierde el aviso que nació con la primera."""
    nuevo = den_sala.Lectura(date(2027, 1, 14), 2027, {"150101": [900], "200101": [90]}, [990], [])
    den_archivo.archiva(tmp_path, nuevo, cortes := {}, [suyo := {"codigo": "den-salto", "texto": "de 2027"}])
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 14), 2026, DICIEMBRE, [1080] * 51, []), cortes, [])
    otro_dia = nuevo._replace(corte=date(2027, 1, 15))
    assert [a["codigo"] for a in den_archivo.sin_novedad(otro_dia, cortes)[1]] == ["den-corte-repetido"]
    assert den_archivo.recuerda(cortes, otro_dia.corte, []) == [suyo]
    with pytest.raises(den_archivo.Rechazada):
        den_archivo.compara(otro_dia._replace(casos={c: [9 * n for n in v] for c, v in nuevo.casos.items()}, pais=[8910]), cortes, tmp_path)


@pytest.mark.parametrize("dia, desde", [(14, "2026-10-28"), (21, "2027-01-21")])
def test_en_enero_tampoco_se_dice_mas_de_doce_semanas_desde_el_mismo_corte(tmp_path, dia, desde):
    """Piura falta desde el 28 de octubre, el año se cerró con todos sus casos y en enero sigue sin traer ninguno. Falla si a los 84 días se la sigue diciendo
    con la fecha de octubre, o si se calla: frente a la tabla cerrada, falta desde ese corte."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 13), 2026, {"150101": [900] * 52, "200101": [90] * 52}, [990] * 52, []), {}, [])
    cortes = {"2026-12-31": {"anio": 2026, "faltan": {"20": {**TRAIA, "desde": "2026-10-28"}}}}
    semanas = (dia - 7) // 7
    m = den_sala.Lectura(date(2027, 1, dia), 2027, {"150101": [900] * semanas}, [900] * semanas, [])
    assert den_archivo.ausentes(m, cortes, tmp_path)["20"]["desde"] == desde


@pytest.mark.parametrize("tocan, trae, falta", [(40, 19, True), (40, 20, False), (39, 19, False)])
def test_los_limites_de_enero_son_exactos(monkeypatch, tmp_path, tocan, trae, falta):
    """Falla si 40 casos esperados no bastan para mirarlo, o si se avisa de uno que trae la mitad justa."""
    monkeypatch.setattr(den_archivo, "completa", lambda _: 1.0)
    assert list(_en_enero_2027(tmp_path, {"150101": 900, "200101": tocan}, {"150101": 900, "200101": trae}, {})) == ["20", "2001"] * falta


def test_si_no_hay_con_quien_comparar_se_mira_solo_a_ese_lugar(tmp_path):
    """En la tabla no hay otro departamento. Falla si, sin nadie con quien comparar, no se espera ningún caso."""
    assert list(_en_enero_2027(tmp_path, {"200101": 90}, _llegan(_200101=30), {})) == ["20", "2001"]


def test_una_primera_semana_vacia_en_todo_el_pais_no_dice_que_falten_todos(tmp_path):
    """Falla si salen los veinticinco departamentos: es la semana la que falta, y ya tiene su aviso."""
    den_archivo.archiva(tmp_path, den_sala.Lectura(date(2027, 1, 20), 2026, {"150101": [900] * 52, "200101": [90] * 52}, [990] * 52, []), {}, [])
    assert den_archivo.ausentes(den_sala.Lectura(date(2027, 1, 21), 2027, {"150101": [0, 900], "200101": [0, 90]}, [0, 990], []), {}, tmp_path) == {}


@pytest.mark.parametrize("trae, dia, sigue", [(449, 27, True), (450, 27, False), (0, 27, True), (0, 28, False)])
def test_hasta_cuando_se_dice_que_un_lugar_falta(trae, dia, sigue):
    """Tenía 900 casos por semana y dejó de traerlos el 5 de octubre: hasta que en esas mismas semanas traiga la mitad, o doce semanas. Falla si se mueve
    un límite, o si cuentan los casos de otras semanas."""
    antes = {**TRAIA, "desde": "2026-10-05", "antes": "2026-10-04", "semanas": {str(s): 900 for s in range(20, 32)}}
    m = den_sala.Lectura(date(2026, 12, dia), 2026, {"200101": [4000] * 19 + [trae] * 12 + [4000] * 19, "150101": [900] * 50}, [900] * 50, [])
    assert den_archivo._sigue(m, "20", antes) == sigue


@pytest.mark.parametrize("semanas, trae, sigue", [(1, 44, True), (1, 45, False), (4, 44, True), (4, 45, False), (0, 0, True)])
def test_en_el_anio_siguiente_se_mira_al_paso_de_las_cuatro_ultimas(monkeypatch, semanas, trae, sigue):
    """Traía 400 y en las cuatro últimas, 90 en promedio. Falla si se espera lo de hace dos meses, si una semana se compara con doce, si se mira la que corre, o si
    sin ninguna cerrada se da por vuelto."""
    monkeypatch.setattr(den_archivo, "completa", lambda _: 1.0)
    antes = {**TRAIA, "semanas": {str(s): {47: 60}.get(s, 100) if s > 46 else 400 for s in range(39, 51)}}
    m = den_sala.Lectura(date(2027, 1, 6) + timedelta(weeks=semanas), 2027, {"200101": [trae] * semanas + [900]}, [trae] * semanas + [900], [])
    assert den_archivo._sigue(m, "20", antes) == sigue


def test_lo_que_faltaba_por_llegar_no_es_que_haya_vuelto():
    """Dos semanas recién cerradas: el jueves traían 50 de los 90 que tendrían, y tres semanas después traen 44, todos los que va a haber. Falla si se
    comparan como llegaron: 44 parece casi todo lo de antes, y es menos de la mitad."""
    jueves, parte = date(2026, 12, 24), den_lista.completa(den_lista.dias((2026, 50), date(2026, 12, 24)))
    antes = {**TRAIA, "antes": jueves.isoformat(), "semanas": {"50": round(90 * parte)}}
    m = den_sala.Lectura(date(2027, 1, 20), 2026, {"200101": [0] * 49 + [44]}, [44] * 50, [])
    assert round(90 * parte) < 88 and den_archivo._sigue(m, "20", antes)


def test_lo_que_falta_por_llegar_no_cuenta_como_falta():
    """La primera semana de enero, a cinco días de cerrada, trae 40 de los 100 que tocaban: le faltan llegar otros quince. Falla si se compara lo que hay
    con lo que habría al final: el aviso seguiría una semana de más."""
    antes = {**TRAIA, "semanas": {str(s): 100 for s in range(39, 51)}, "antes": "2027-01-20"}
    m = den_sala.Lectura(date(2027, 1, 14), 2027, {"200101": [40, 0]}, [40, 0], [])
    assert den_lista.completa(5) < 0.8 and not den_archivo._sigue(m, "20", antes)
    assert den_archivo._sigue(m._replace(casos={"200101": [35, 0]}), "20", antes)


def test_si_volvio_se_mira_en_las_semanas_que_la_lectura_trae():
    """Falla si se cuentan los casos que tocaban en semanas que no están: faltaría cualquiera."""
    m = den_sala.Lectura(date(2026, 12, 29), 2026, {"200101": [90] * 40}, [90] * 40, [])
    semanas, tocan = den_archivo._tocaban(m, TRAIA)
    assert semanas == [39, 40] and 180 <= tocan < 190


def test_si_la_sala_vuelve_con_menos_semanas_se_rechaza_y_no_tropieza(lectura, tmp_path):
    """Con Piura en falta, la página muestra otra vez una tabla de octubre. Falla si buscar sus semanas acaba en un error del programa."""
    dengue.arma(lectura, tmp_path, AHORA)
    dengue.arma(sin_lugar(otra(lectura, 28), "20"), tmp_path, ese_dia(otra(lectura, 28)))
    corta = otra(lectura, 29)._replace(casos={c: v[:40] for c, v in lectura.casos.items()}, pais=lectura.pais[:40])
    with pytest.raises(den_archivo.Rechazada, match="trae 40 semanas terminadas"):
        dengue.arma(corta, tmp_path, ese_dia(corta))


@pytest.mark.parametrize("tenia, trae", [
    ({"220101": [13] + [0] * 49}, {}), ({"220101": [900] * 38 + [100] * 12}, {"220101": [900] * 38 + [10] * 12}), ({f"22010{i}": [2] * 50 for i in range(1, 6)}, {})])
def test_se_recuerda_en_que_semanas_falta_un_lugar(tmp_path, tenia, trae):
    """Uno tuvo 13 casos en enero y ninguno desde entonces, y un día no trae ni esos: si solo se miran las doce últimas, tenía cero, y al segundo día se
    daría por vuelto. Otro pierde los de las doce últimas y conserva los de antes: si se mira todo el año, tampoco se nota. Y el tercero tiene todas sus
    casillas tapadas: falla si por eso se guarda que no tenía ninguno."""
    con = den_sala.Lectura(date(2026, 12, 28), 2026, {**tenia, "150101": [900] * 50}, [913] + [900] * 49, [])
    den_archivo.archiva(tmp_path, con, cortes := {}, [])
    vistos = []
    for dia in (29, 30):
        m = con._replace(corte=date(2026, 12, dia), casos={**trae, "150101": [900] * 50})
        vistos.append(faltan_ := den_archivo.ausentes(m, cortes, tmp_path))
        den_archivo.archiva(tmp_path, m, cortes, [], faltan_)
    assert [[c for c in v if len(c) == 2] for v in vistos] == [["22"], ["22"]] and vistos[0] == vistos[1]


def _sin_el(lugar: str, casos: dict) -> dict:
    return {c: v for c, v in casos.items() if not c.startswith(lugar)}


# --- Una semana que no puede ser ----------------------------------------------------------------------------------------------

def con_semana(m, s: int, de: Optional[int]):
    """La semana ``s`` sin ningún caso, o con los de la semana ``de``."""
    casos = {c: [*v[:s - 1], v[de - 1] if de else 0, *v[s:]] for c, v in m.casos.items()}
    return m._replace(casos=casos, pais=[*m.pais[:s - 1], m.pais[de - 1] if de else 0, *m.pais[s:]])


@pytest.mark.parametrize("de, dice", [(None, "no trae ningún caso en el país"), (49, "trae los mismos casos que la anterior en todos los distritos")])
def test_la_ultima_semana_que_se_usa_no_puede_venir_vacia_ni_repetida(lectura, tmp_path, de, dice):
    """Es la que más pesa y no tiene otra al lado para estimarla. Falla si entra, también en la primera lectura del año, que no tiene con qué
    compararse; o si se rechaza por la que corre, que un lunes puede no tener ninguno."""
    for _ in range(3):  # tampoco por repetirse
        with pytest.raises(den_archivo.Rechazada, match=f"la semana 50 de 2026, la última que se usa, {dice}"):
            dengue.arma(con_semana(lectura, 50, de), tmp_path, AHORA)
    assert dengue.arma(con_semana(lectura, 51, de and 50), tmp_path, AHORA)["corte"] == "2026-12-24"


def test_una_semana_vacia_que_nunca_se_leyo_bien_se_estima_desde_el_primer_dia(lectura, tmp_path):
    """La sala estuvo un mes sin responder y volvió con la 48 vacía. Falla si se busca esa semana en el corte guardado, que no la tenía: sería un error
    del programa y no habría lista."""
    noviembre = lectura._replace(corte=date(2026, 11, 26), casos={c: v[:46] for c, v in lectura.casos.items()}, pais=lectura.pais[:46])
    dengue.arma(noviembre, tmp_path, ese_dia(noviembre))
    avisos = dengue.arma(con_semana(lectura, 48, None), tmp_path, AHORA)["avisos"]
    assert "La SE 48 de 2026 no trae ningún caso en el país: se estimó con las de los lados." in [a["texto"] for a in avisos]


@pytest.mark.parametrize("cual, espera", [(50, True), (40, True), (39, False)])
def test_que_semanas_vacias_se_esperan(cual, espera):
    """Entre la última que el corte guardado tenía y la primera de las doce que usa el modelo. Falla si una de hace cuatro meses detiene la lista tres
    cortes, o si la última guardada no se mira."""
    m, guardado = (_plano(date(2027, 1, 4), 51, cual), den_archivo._anio_tapado(date(2026, 12, 27), 50, _plano(date(2026, 12, 27), 50).casos))
    assert den_archivo._otra_rara(m, {**guardado, "pais": [900] * 50}) == (f"la semana {cual} de 2026 no trae ningún caso en el país" if espera else None)


def _plano(corte: date, semanas: int, vacia: int = 0) -> den_sala.Lectura:
    casos = [900 * (s != vacia) for s in range(1, semanas + 1)]
    return den_sala.Lectura(corte, 2026, {"150101": casos}, casos, [])


def test_si_la_ultima_semana_se_queda_vacia_la_lista_vuelve_a_los_diez_dias(lectura, tmp_path):
    """La 50 no se llena nunca. El 30 de diciembre la 51 ya entra al cálculo, y la vacía se estima después de tres cortes. Falla si la lista queda detenida
    mientras esa semana siga entre las doce."""
    dengue.arma(lectura, tmp_path, AHORA)
    cortes = [con_semana(otro_dia(lectura, x), 50, None) for x in (date(2026, 12, 28), *(date(2026, 12, 30) + timedelta(days=n) for n in range(3)))]
    assert [acepta(m, tmp_path) for m in cortes] == [False, False, False, True]


@pytest.mark.parametrize("de, dice", [(None, "no trae ningún caso en el país"), (46, "trae los mismos casos que la anterior en todos los distritos")])
def test_otra_semana_vacia_o_repetida_espera_a_tres_cortes_y_se_estima(lectura, tmp_path, de, dice):
    """La fuente puede tardar en corregirla, o no hacerlo nunca. Falla si la lista se queda sin salir once semanas, si se usa como si no hubiera
    dengue, o si cuando la corrigen vuelve a esperar."""
    dengue.arma(lectura, tmp_path, AHORA)
    malas = [con_semana(otra(lectura, d), 47, de) for d in (28, 29, 30, 31)]
    with pytest.raises(den_archivo.Rechazada, match=f"la semana 47 de 2026 {dice}. Se acepta si 3 cortes"):
        dengue.arma(malas[0], tmp_path, ese_dia(malas[0]))
    assert [acepta(m, tmp_path) for m in malas[1:3]] == [False, True]
    avisos = dengue.arma(malas[3], tmp_path, ese_dia(malas[3]))["avisos"]
    assert f"La SE 47 de 2026 {dice}: se estimó con las de los lados." in [a["texto"] for a in avisos]
    buena = otro_dia(lectura, date(2027, 1, 2))
    assert "den-semana-hueco" not in [a["codigo"] for a in dengue.arma(buena, tmp_path, ese_dia(buena))["avisos"]]


# --- El cambio de año ----------------------------------------------------------------------------------------------------------

def de_2027(m, corte: date, semanas: int) -> den_sala.Lectura:
    """La sala ya pasó a 2027: solo trae ese año, y cada semana los casos que tuvo la SE 50, la última que se leyó, más uno por semana donde los hubo."""
    casos = {c: [n[49] and n[49] + s for s in range(semanas)] for c, n in m.casos.items()}
    return den_sala.Lectura(corte, 2027, casos, [sum(v) for v in zip(*casos.values())], [])


def test_enero_con_la_sala_ya_en_2027(lectura, tmp_path):
    """Del 5 al 13 de enero la última semana cerrada pasa de diciembre a enero. Falla si la lista se detiene, si el total del país
    mezcla los dos años o si el archivo de 2026 se pisa con el de 2027."""
    dengue.arma(lectura, tmp_path, AHORA)
    de_2026 = (tmp_path / "casos/2026.json").read_text()
    doc = dengue.arma(de_2027(lectura, date(2027, 1, 5), 1), tmp_path, datetime(2027, 1, 6, tzinfo=timezone.utc))
    assert (doc["semana"]["anio"], doc["semana"]["semana"], doc["pais"]["ultimas4"]) == (2026, 50, sum(lectura.pais[46:50]))
    assert [(a["codigo"], "terminaron hasta el 19/12/2026" in a["texto"]) for a in doc["avisos"]] == [("den-semana-vieja", True)]
    doc = dengue.arma(de_2027(lectura, date(2027, 1, 13), 2), tmp_path, datetime(2027, 1, 14, tzinfo=timezone.utc))
    assert (doc["semana"]["anio"], doc["semana"]["semana"]) == (2027, 1) and doc["pais"]["ultimas4"] is None
    assert [a["codigo"] for a in doc["avisos"]] == ["den-semana-hueco"] * 2 + ["den-sin-proyeccion"]  # faltan la 51 y la 52
    assert (tmp_path / "casos/2026.json").read_text() == de_2026 and (tmp_path / "casos/2027.json").exists()


@pytest.mark.parametrize("hoy, avisa", [(date(2027, 2, 6), False), (date(2027, 2, 7), True), (date(2027, 6, 30), True), (date(2027, 7, 1), False)])
def test_un_anio_que_no_se_pudo_cerrar_se_avisa(lectura, tmp_path, hoy, avisa):
    """2026 terminó el 2 de enero. Falla si el aviso sale antes de que se pueda cerrar, si no sale o si no se calla nunca."""
    dengue.arma(lectura, tmp_path, AHORA)
    assert [a["codigo"] for a in dengue._aviso_de_cierre(tmp_path, 2026, hoy)] == ["den-anio-sin-cerrar"] * avisa


def test_en_febrero_el_anio_sin_cerrar_llega_al_documento(lectura, tmp_path):
    """Falla si el aviso se calcula y no se publica: sin él no se abre la incidencia y las listas de diciembre se pierden."""
    dengue.arma(lectura, tmp_path, AHORA)
    doc = dengue.arma(de_2027(lectura, date(2027, 2, 10), 6), tmp_path, datetime(2027, 2, 11, tzinfo=timezone.utc))
    assert [a["codigo"] for a in doc["avisos"]] == ["den-semana-hueco"] * 2 + ["den-anio-sin-cerrar"]
    assert doc["acierto"]["vivo"]["proximaComprobacion"] == "2027-03-27"  # la de diciembre se debía comprobar el 6 y no hay con qué


def _guardado(carpeta) -> dict:
    return json.loads((carpeta / "casos/2026.json").read_text())


def _anio_del_observatorio(lectura, factor=1.0) -> dict[str, list[int]]:
    """Todo 2026 como lo daría el Observatorio en enero: la lectura de diciembre más una semana 52 que la sala no llegó a mostrar."""
    return {c: [int(x * factor) for x in n] + [0 if not n[49] else n[49] + 1] for c, n in lectura.casos.items()}


def test_una_semana_que_no_habia_terminado_no_queda_cerrada(lectura, tmp_path):
    """El Observatorio rellena con ceros lo que aún no tiene. Falla si esos ceros se guardan como semanas sin casos."""
    dengue.arma(lectura, tmp_path, AHORA)
    assert den_archivo.cierra(tmp_path, 2026, date(2026, 12, 29), _anio_del_observatorio(lectura))
    assert _guardado(tmp_path)["semanas"] == 50 and den_archivo.sin_cerrar(tmp_path, 2026)


def test_cerrar_el_anio_completa_diciembre_y_apaga_el_aviso(lectura, tmp_path):
    """Falla si se guarda un conteo de 1 a 4, si el año sigue contando como abierto o si lo cerrado con una fecha más vieja pisa
    lo nuevo."""
    dengue.arma(lectura, tmp_path, AHORA)
    casos = {**_anio_del_observatorio(lectura), "150122": [3] * 52}
    assert den_archivo.cierra(tmp_path, 2026, date(2027, 1, 20), casos) and not den_archivo.sin_cerrar(tmp_path, 2026)
    d = _guardado(tmp_path)
    assert (d["semanas"], d["corte"], d["casos"]["150122"]) == (52, "2027-01-20", [None] * 52)
    assert d["pais"][51] == sum(v[51] for v in casos.values()) and dengue._aviso_de_cierre(tmp_path, 2026, date(2027, 3, 1)) == []
    assert not den_archivo.cierra(tmp_path, 2026, date(2027, 1, 19), casos)


def test_un_corte_de_diciembre_no_vuelve_a_abrir_un_anio_cerrado(lectura, tmp_path):
    """El Observatorio ya cerró 2026 y la sala sigue mostrando su corte de diciembre. Falla si lo viejo pisa lo cerrado o si la corrida
    se cae: la incidencia diría que la falla no es de la fuente."""
    dengue.arma(lectura, tmp_path, AHORA)
    assert den_archivo.cierra(tmp_path, 2026, date(2027, 1, 20), _anio_del_observatorio(lectura))
    antes, otra = foto(tmp_path), lectura._replace(corte=date(2026, 12, 31))
    with pytest.raises(den_archivo.Rechazada, match="de 2026 ya hay uno más nuevo, del 2027-01-20"):
        dengue.arma(otra, tmp_path, datetime(2027, 1, 21, 17, tzinfo=timezone.utc))
    with pytest.raises(den_archivo.Rechazada, match="trae 51 semanas terminadas de 2026 y el corte del 2027-01-20 ya tenía 52"):
        dengue.arma(otro_dia(lectura, date(2027, 1, 20)), tmp_path, datetime(2027, 1, 21, 17, tzinfo=timezone.utc))
    assert foto(tmp_path) == antes


def test_las_tres_ultimas_semanas_no_deciden_si_el_observatorio_cuadra(tmp_path):
    """El 2 de enero les faltaba casi todo. Falla si por ellas se rechaza el año completo: es justo lo que el cierre viene a traer."""
    den_archivo.escribe(tmp_path / "casos/2026.json", {"corte": "2027-01-06", "semanas": 52, "casos": {}, "pais": [100] * 49 + [10] * 3})
    assert den_archivo.cierra(tmp_path, 2026, date(2027, 1, 20), {"150101": [100] * 49 + [2000] * 3})


@pytest.mark.parametrize("dano, motivo", [
    *MUDANZAS, (lambda c: {k: v for k, v in c.items() if k[:2] != "20"}, "al Observatorio le faltan casi todos los casos de Piura")])
def test_un_observatorio_con_los_casos_en_otro_lugar_no_cierra_el_anio(lectura, tmp_path, dano, motivo):
    """El total del país se parece. Falla si diciembre queda guardado con las semanas corridas, con los distritos cambiados o sin Piura: con él
    se arman las listas de enero y se comprueban las de antes."""
    dengue.arma(lectura, tmp_path, AHORA)
    antes = foto(tmp_path)
    with pytest.raises(den_archivo.Rechazada, match=motivo):
        den_archivo.cierra(tmp_path, 2026, date(2027, 1, 20), dano(_anio_del_observatorio(lectura)))
    assert foto(tmp_path) == antes


@pytest.mark.parametrize("piura, tacna, tenia_tacna, faltan", [(30, 5, 39, []), (29, 5, 39, ["20", "2001"]), (30, 0, 39, ["23"]), (30, 5, 40, ["23", "2301"])])
def test_desde_cuanto_falta_un_departamento(piura, tacna, tenia_tacna, faltan):
    """Falla si se mueve uno de los dos límites, si se mide la caída de uno con pocos casos o si se miran semanas de hace más de tres meses."""
    antes = {"200101": [900] * 38 + [10] * 12, "230101": [0] * 45 + [tenia_tacna] + [0] * 4}  # Piura, 120 casos en doce semanas; Tacna, uno solo
    ahora = {"200104": [0] * 40 + [piura] + [0] * 9, "230101": [0] * 45 + [tacna] + [0] * 4}
    assert den_archivo.faltan(par(antes, ahora, (date(2027, 2, 1),) * 2, (50, 50))).keys() == set(faltan)


@pytest.mark.parametrize("tenia, falta", [(10, True), (9, False)])
def test_un_departamento_que_pierde_todos_los_casos_del_anio(tenia, falta):
    """Aunque sean de hace meses. Falla si solo se miran las doce últimas semanas, si se cambia el mínimo o si basta con que casi no traiga."""
    antes, fechas = {"150101": [50] * 50, "210101": [tenia] + [0] * 49, "080101": [20] + [0] * 49}, (date(2027, 2, 1),) * 2
    ahora = {"150101": [50] * 50, "210101": [0] * 50, "080101": [5] + [0] * 49}
    assert den_archivo.faltan(par(antes, ahora, fechas, (50, 50))) == ({"21": range(1, 51)} if falta else {})


@pytest.mark.parametrize("semana, cierra", [(50, True), (49, False)])
def test_a_las_tres_ultimas_semanas_del_anio_les_pueden_llegar_muchos_casos(lectura, tmp_path, semana, cierra):
    """Los feriados de diciembre: el libro trae ocho veces los casos que la sala alcanzó a mostrar. Falla si por esas tres se rechaza el año bueno, o
    si no se mira la anterior, que ya estaba completa."""
    dengue.arma(lectura, tmp_path, AHORA)
    casos = {c: [n * (8 if s == semana else 1) for s, n in enumerate(v, 1)] for c, v in _anio_del_observatorio(lectura).items()}
    with contextlib.nullcontext() if cierra else pytest.raises(den_archivo.Rechazada):
        assert den_archivo.cierra(tmp_path, 2026, date(2027, 1, 20), casos)


@pytest.mark.parametrize("dano, motivo", [(lambda c: {k: [int(x * 0.7) for x in v] for k, v in c.items()}, "y el archivo tenía"),
                                          (lambda c: {k: [*v[:30], 0, *v[31:]] for k, v in c.items()}, "cero casos en el país en la semana 31")])
def test_un_observatorio_que_no_cuadra_no_cierra_el_anio(lectura, tmp_path, dano, motivo):
    """Falla si un libro a medias reemplaza lo que ya se tenía."""
    dengue.arma(lectura, tmp_path, AHORA)
    antes = foto(tmp_path)
    with pytest.raises(den_archivo.Rechazada, match=motivo):
        den_archivo.cierra(tmp_path, 2026, date(2027, 1, 20), dano(_anio_del_observatorio(lectura)))
    assert foto(tmp_path) == antes


# --- La corrida -------------------------------------------------------------------------------------------------------------

def corre(tmp_path, sala: dict, capsys) -> tuple[int, str]:
    (tmp_path / "sala.json").write_bytes(crudo(sala))
    codigo = dengue.main(["--archivo", str(tmp_path / "a"), "--salida", str(tmp_path / "s"), "--sala", str(tmp_path / "sala.json")])
    c = capsys.readouterr()
    return codigo, c.out + c.err


def test_el_archivo_no_guarda_la_semana_que_corre(lectura, tmp_path):
    """Al corte del jueves 24 la SE 51 no ha terminado. Falla si se guarda: con pocos distritos, el total del país descubre las
    casillas tapadas. Y a comienzos de enero, sin ninguna semana cerrada, la lectura del día siguiente se acepta."""
    dengue.arma(lectura, tmp_path, AHORA)
    casos, cortes = (json.loads((tmp_path / n).read_text()) for n in ("casos/2026.json", "cortes.json"))
    assert casos["semanas"] == len(casos["pais"]) == 50 and {len(v) for v in casos["casos"].values()} == {50}
    assert list(cortes["2026-12-24"]["semanas"])[-1] == "50" and cortes["2026-12-24"]["total"] == sum(lectura.pais[:50])
    enero = lectura._replace(corte=date(2027, 1, 5), anio=2027, pais=[40], casos={"200101": [40]})
    den_archivo.archiva(tmp_path, enero, cortes, [])
    assert cortes["2027-01-05"]["total"] == 0 and den_archivo.compara(enero._replace(corte=date(2027, 1, 6)), cortes, tmp_path) == []


def test_una_semana_esta_cerrada_al_dia_siguiente_de_terminar(lectura):
    """La SE 50 terminó el sábado 19. Falla si la lectura de ese mismo día la da por terminada."""
    assert [len(den_archivo.cerradas(lectura._replace(corte=date(2026, 12, d)))) for d in (19, 20)] == [49, 50]


def test_la_corrida_escribe_los_dos_documentos_y_dice_que_hizo(tmp_path, capsys):
    codigo, dicho = corre(tmp_path, SALA, capsys)
    lista, resumen = (json.loads((tmp_path / "s" / n).read_text()) for n in ("lista.json", "resumen.json"))
    assert codigo == 0 and "SE 50: 50 con más casos" in dicho and "0 de 1 semanas comprobadas" in dicho
    assert all(resumen[k]["codigos"] == [f["codigo"] for f in lista[k]] for k in ("alto", "entra"))
    assert (lista["periodo"], resumen["corte"]) == ({"desde": "2026-12-27", "hasta": "2027-01-23"}, "2026-12-24")


def test_el_resumen_es_corto_y_lleva_los_avisos(tmp_path, capsys):
    """Los avisos del resumen abren la incidencia. Falla si se quedan solo en la lista larga."""
    corre(tmp_path, SALA, capsys)
    assert (tmp_path / "s/resumen.json").stat().st_size < 4000
    viejo = den_sala.aviso("den-modelo-viejo", "Toca reajustarlo.")
    lista = json.loads((tmp_path / "s/lista.json").read_text())
    assert dengue.resumen({**lista, "avisos": [viejo]})["avisos"] == [viejo]


def test_lo_que_se_juzga_del_modelo_llega_al_documento(lectura, tmp_path, monkeypatch):
    """Falla si se calcula y no se publica: nadie sabría que el mapa acierta más."""
    peor = den_sala.aviso("den-peor-que-el-mapa", "Use el mapa.")
    monkeypatch.setattr(den_aciertos, "juzga", lambda _registro: [peor])
    assert dengue.arma(lectura, tmp_path, AHORA)["avisos"] == [peor]


def test_con_la_sala_caida_quedan_los_documentos_de_ayer(tmp_path, sala, capsys):
    """Falla si una lectura dañada sale con código 0 o borra lo publicado."""
    corre(tmp_path, SALA, capsys)
    antes = (tmp_path / "s/lista.json").read_text()
    del sala["tablas"]["TODOS"]["datos"]["20"]
    codigo, dicho = corre(tmp_path, sala, capsys)
    assert codigo == 2 and "::error::den-sala-caida: las semanas" in dicho
    assert (tmp_path / "s/lista.json").read_text() == antes


@pytest.mark.parametrize("dano, codigo", [
    (lambda s: s.update(corte="2026-12-23"), "den-lectura-rechazada"),
    (lambda s: s.update(tablas={}), "den-sala-caida")])
def test_cada_falla_sale_con_su_codigo_en_un_solo_renglon(tmp_path, sala, capsys, dano, codigo):
    """Falla si dos fallas que se resuelven distinto salen iguales, o si el motivo trae un salto de línea."""
    corre(tmp_path, SALA, capsys)
    dano(sala)
    rc, dicho = corre(tmp_path, sala, capsys)
    assert rc == 2 and dicho.startswith(f"::error::{codigo}: ") and dicho.count("\n") == 1


@pytest.mark.parametrize("corte, avisa", [(date(2027, 1, 5), False), (date(2027, 1, 6), True)])
def test_un_corte_nuevo_con_semanas_viejas_se_avisa(corte, avisa):
    """La SE 51 terminó el 26 de diciembre: el 6 de enero ya debería entrar la 52, y la sala no la muestra. Falla si la fecha del corte
    hace pasar por nueva una lista hecha con casos de diciembre, o si el aviso sale todas las semanas."""
    assert [a["codigo"] for a in dengue._aviso_de_semana((2026, 51), corte)] == ["den-semana-vieja"] * avisa


@pytest.mark.parametrize("hoy, repetida, codigos", [(date(2026, 12, 29), False, []), (date(2026, 12, 30), False, ["den-corte-viejo"]), (date(2026, 12, 30), True, []),
                                                    (date(2028, 2, 1), False, ["den-corte-viejo", "den-modelo-viejo"])])
def test_un_corte_o_un_modelo_viejo_se_avisa(hoy, repetida, codigos):
    """Falla también si, cuando la sala cambió de fecha y no de casos, la página dice a la vez que hay un corte nuevo y que no lo hay."""
    assert [a["codigo"] for a in dengue._avisos_de_fecha(date(2026, 12, 24), hoy, repetida)] == codigos
