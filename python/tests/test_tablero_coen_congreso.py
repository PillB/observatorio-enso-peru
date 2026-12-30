"""``emergencias-noviembre.json`` contra lo que dice cada reporte del Congreso, archivado aparte con sus frases y leído aquí con otra regla."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from enso.geo import key
from enso.tablero import ext_coen_noviembre as noviembre
from enso.tablero.ext_base import _gaz

REPORTES = json.loads((Path(__file__).parent / "fixtures" / "sources" / "congreso-emergencias-2026.json").read_text(encoding="utf-8"))["reportes"]
HECHOS = noviembre.datos()["hechos"]
PERSONAS = {"fallec": "fallecidos", "desapa": "desaparecidos", "herida": "heridos", "damnif": "damnificados", "afecta": "afectados"}
HUAICOS, LLUVIAS = re.compile(r"huaico|desliz|derrumbe"), re.compile(r"lluvia|inundaci")
#: Como los escribe el reporte → como los escribe el INEI.
OTRO_NOMBRE = {"san miguel de faique": "san miguel de el faique", "lurigancho-chosica": "lurigancho"}


def _lee(frase: str) -> Counter:
    """Las cifras de una frase: «3 personas afectadas, 2 damnificadas; 1 vivienda destruida»."""
    van: Counter = Counter()
    for trozo in re.findall(r"\d+ +(?:persona|vivienda)[^;.]*", frase.replace("1 familia afectada,", "")):
        casas = "vivienda" in trozo[:14]
        for n, que in re.findall(r"(\d+) +(?:(?:personas?|viviendas?) +)?([a-z]{6})", trozo):
            clave = ("viviendas-destruidas" if que == "destru" else None) if casas else PERSONAS.get(que)
            van[clave] += int(n)
    del van[None]
    return +van


def _grupo(peligro: str) -> str | None:
    dicho = peligro.lower()
    return "huaicos" if HUAICOS.search(dicho) else "lluvias" if LLUVIAS.search(dicho) else None


def _distrito(texto: str) -> str:
    primero = key(texto.split(",")[0])
    return OTRO_NOMBRE.get(primero, primero)


def _del_congreso() -> dict[tuple, Counter]:
    """(grupo, distrito, fecha, si es una inundación) → lo que dice el último reporte que la nombra con alguna cifra. Una inundación y unas lluvias
    del mismo día y distrito son dos: en Tambo Grande, el 22 de noviembre, fueron dos asentamientos humanos distintos."""
    ultimo: dict[tuple, tuple[str, Counter]] = {}
    for r in REPORTES:
        for fecha, peligro, distrito, frase in r["filas"]:
            grupo, cifras = _grupo(peligro), _lee(frase)
            if grupo and cifras and fecha >= "2026-11-01":
                quien = (grupo, _distrito(distrito), fecha, "inunda" in peligro.lower())
                antes = ultimo.get(quien)
                ultimo[quien] = (r["reporte"], cifras + antes[1] if antes and antes[0] == r["reporte"] else cifras)
    return {k: c for k, (_, c) in ultimo.items()}


def _del_archivo() -> dict[tuple, Counter]:
    nombre = {h["distrito"]: key(_gaz().dists[h["distrito"]]["name"]) for h in HECHOS if h["distrito"]}
    return {(h["grupo"], nombre.get(h["distrito"], "carhua"), h["ocurrio"], "inunda" in h["peligro"]): Counter(h["cifras"]) for h in HECHOS if h["cifras"]}


def test_los_fallecidos_de_cada_reporte_suman_los_de_su_portada():
    """La portada la escribe el Congreso aparte: si una ficha se hubiera leído mal o faltara, aquí no cuadraría."""
    for r in REPORTES:
        assert sum(_lee(frase)["fallecidos"] for *_, frase in r["filas"]) == _lee(r["portada"])["fallecidos"], r["reporte"]


def test_cada_reporte_de_la_temporada_esta_archivado():
    dias = [r["reporte"] for r in REPORTES]
    assert len(dias) == len(set(dias)) == 36 and (dias[0], dias[-1]) == ("2026-11-02", noviembre.datos()["hasta"])
    assert {h["reporte"] for h in HECHOS} <= set(dias) and not set(dias) & set(noviembre.datos()["sinReporte"])


def test_las_tormentas_electricas_aparte_son_las_que_traen_personas():
    suyas = {(_distrito(d), f): _lee(frase) for r in REPORTES for f, p, d, frase in r["filas"] if "tormenta" in p.lower() and _lee(frase)}
    assert suyas == {(key(_gaz().dists[h["distrito"]]["name"]), h["ocurrio"]): Counter(h["cifras"]) for h in noviembre.datos()["aparte"]}


def test_el_archivo_trae_las_emergencias_y_las_cifras_de_los_reportes_ni_una_mas():
    assert _del_archivo() == _del_congreso()
