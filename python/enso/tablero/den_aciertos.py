"""Lo que se dijo contra lo que pasó. La primera lista de cada semana se sella y no se vuelve a escribir.

``emitidos/AAAA-SS.json`` guarda, para todo el país, los casos esperados y la probabilidad de cada distrito, y con qué se
compara: el mapa de casos de ese mismo día (los distritos con más casos en cuatro y en dos semanas). Dos semanas después de
que termina el periodo, ``comprueba`` cuenta cuántos casos captó cada lista y cuántos de los brotes que empezaron encontró.

Se sella la primera lista de la semana, que es la que menos datos tuvo: el acierto que se publica es el del peor día.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple, Optional

from . import den_modelo as dm
from .den_lista import TAPADO, Anio, Fila, Ventana, dias, periodo, puede_empezar, mas_casos, rango
from .den_sala import aviso
from .ext_salud import se_de

ESQUEMA = "dengue-emitido/1"
#: Días desde el fin del periodo hasta que sus casos ya casi no cambian.
ESPERA_DIAS = 14
LISTAS = (20, 50)
#: Con cuántas semanas comprobadas se empieza a juzgar al modelo.
PARA_JUZGAR = 6


def _primeros(filas: list[Fila], clave) -> list[str]:
    orden = sorted(filas, key=lambda f: (-clave(f), f.distrito.codigo))
    return [f.distrito.codigo for f in orden[:max(LISTAS)]]


def _codigos(filas: list[Fila]) -> list[str]:
    return [f.distrito.codigo for f in filas[:max(LISTAS)]]


def emitido(v: Ventana, filas: list[Fila], corte: date, ahora: str) -> dict:
    """El pronóstico completo de una semana. Sin conteos por distrito: solo lo esperado y el orden."""
    pocos = [f for f in filas if f.rasgos.ult4 < dm.POCOS]
    return {
        "schema": ESQUEMA, "emitidoEn": ahora, "corte": corte.isoformat(), "semana": list(v.semana), "modelo": dm.ficha()["id"],
        "listas": {"modelo": _codigos(mas_casos(filas)), "mapa": _primeros(filas, lambda f: f.rasgos.ult4),
                   "mapaDos": _primeros(filas, lambda f: f.rasgos.ult2)},
        "inicios": {"modelo": _codigos(puede_empezar(filas)), "mapa": _primeros(pocos, lambda f: f.rasgos.ult4),
                    "mapaDos": _primeros(pocos, lambda f: f.rasgos.ult2)},
        "conCasos": sorted(f.distrito.codigo for f in filas if f.rasgos.ult4 >= dm.POCOS),
        "esperado": {f.distrito.codigo: round(f.esperado.casos, 1) for f in filas if f.esperado.casos >= 0.5},
        "pBrote": {f.distrito.codigo: round(f.esperado.p_brote, 3) for f in filas if f.esperado.p_brote >= 0.01}}


def sella(carpeta: Path, doc: dict) -> bool:
    """Lo guarda si es el primero de su semana. Devuelve si lo guardó."""
    anio, semana = doc["semana"]
    destino = carpeta / f"{anio}-{semana:02d}.json"
    if destino.exists():
        return False
    carpeta.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return True


def sellados(carpeta: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(carpeta.glob("[0-9]*-[0-9]*.json"))]


# --- Comprobar -----------------------------------------------------------------------------------------------------------

def _semanas(doc: dict) -> list[tuple[int, int]]:
    desde, _ = periodo(tuple(doc["semana"]))
    return [se_de(desde + timedelta(weeks=i)) for i in range(4)]


def ocurrido(doc: dict, anios: dict[int, Anio]) -> Optional[dict[str, float]]:
    """Los casos del periodo por distrito, o ``None`` si todavía llegan o falta alguna de sus semanas."""
    out: dict[str, float] = {}
    for s in _semanas(doc):
        a = anios.get(s[0])
        if a is None or s[1] > a.semanas or dias(s, a.corte) < ESPERA_DIAS:
            return None
        for codigo, casos in a.casos.items():
            n = casos[s[1] - 1]
            out[codigo] = out.get(codigo, 0) + (TAPADO if n is None else n)
    return out


class Prueba(NamedTuple):
    semana: list
    casos: float
    #: lista → casos que captaron sus 50 distritos; ``tope`` es lo más que se podía.
    captados: dict[str, float]
    inicios: int
    encontrados: dict[str, int]
    dentro: int
    con_rango: int


def comprueba(doc: dict, y: dict[str, float]) -> Prueba:
    empezaron = {c for c, n in y.items() if n >= dm.BROTE} - set(doc["conCasos"])
    con_rango = {c: rango(mu) for c, mu in doc["esperado"].items() if mu >= dm.BROTE}
    captados = {k: sum(y.get(c, 0) for c in v[:50]) for k, v in doc["listas"].items()}
    return Prueba(
        doc["semana"], sum(y.values()), {**captados, "tope": sum(sorted(y.values(), reverse=True)[:50])}, len(empezaron),
        {k: len(empezaron & set(v[:50])) for k, v in doc["inicios"].items()},
        sum(lo <= y.get(c, 0) <= hi for c, (lo, hi) in con_rango.items()), len(con_rango))


def _parte(a: float, b: float) -> Optional[float]:
    return round(a / b, 3) if b else None


def _una(p: Prueba) -> dict:
    return {"semana": p.semana, "casos": round(p.casos), "alto50": {k: _parte(n, p.casos) for k, n in p.captados.items()},
            "inicios": p.inicios, "encontrados": p.encontrados}


def _proxima(pendientes: list[dict]) -> Optional[str]:
    if not pendientes:
        return None
    return (periodo(tuple(pendientes[0]["semana"]))[1] + timedelta(days=ESPERA_DIAS)).isoformat()


def resumen(docs: list[dict], anios: dict[int, Anio]) -> dict:
    """Las semanas ya comprobadas, juntas y las ocho últimas una por una, y desde cuándo habrá la primera."""
    pares = [(d, ocurrido(d, anios)) for d in docs]
    pruebas = [comprueba(d, y) for d, y in pares if y is not None]

    def total(valor) -> float:
        return sum(valor(p) for p in pruebas)
    casos, inicios = total(lambda p: p.casos), total(lambda p: p.inicios)
    return {
        "emitidas": len(docs), "comprobadas": len(pruebas), "proximaComprobacion": _proxima([d for d, y in pares if y is None]),
        "alto50": {k: _parte(total(lambda p: p.captados[k]), casos) for k in ("modelo", "mapa", "mapaDos", "tope")},
        "inicios": inicios, "entra50": {k: _parte(total(lambda p: p.encontrados[k]), inicios) for k in ("modelo", "mapa", "mapaDos")},
        "dentroDelRango": _parte(total(lambda p: p.dentro), total(lambda p: p.con_rango)), "ultimas": [_una(p) for p in pruebas[-8:]]}


def juzga(r: dict) -> list[dict]:
    """Avisa si, con seis semanas comprobadas o más, el modelo no mejora al mapa de casos o su rango no se cumple."""
    if r["comprobadas"] < PARA_JUZGAR:
        return []
    avisos = []
    if r["alto50"]["modelo"] < r["alto50"]["mapa"]:
        avisos.append(aviso("den-peor-que-el-mapa", f"En {r['comprobadas']} semanas comprobadas, esta lista captó menos casos que el mapa "
                            "de casos. Use el mapa hasta que se reajuste el modelo."))
    if r["dentroDelRango"] is not None and r["dentroDelRango"] < 0.65:
        avisos.append(aviso("den-fuera-de-rango", f"Lo ocurrido cayó dentro del rango {round(100 * r['dentroDelRango'])} de cada 100 veces, "
                            "y se esperaban 80. Tome los números con más reserva."))
    return avisos
