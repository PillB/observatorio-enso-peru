"""Lo que se dijo contra lo que pasó. La primera lista de cada semana se sella y no se vuelve a escribir.

``emitidos/AAAA-SS.json`` guarda, para todo el país, los casos esperados y la probabilidad de cada distrito, y con qué se
compara: el mapa de casos de ese mismo día (los distritos con más casos en cuatro y en dos semanas). Dos semanas después de
que termina el periodo, ``comprueba`` cuenta cuántos casos captó cada lista y cuántos de los brotes que empezaron encontró.

Se sella la primera lista de la semana, que es la que menos datos tuvo: el acierto que se publica es el del peor día.

Los dos mapas cuentan 2 por cada casilla tapada, como el modelo. Con los conteos completos de la sala, un mapa acierta algo más:
en la prueba hacia atrás, 2,4 puntos más de los brotes que empezaron para el de dos semanas y 1,2 para el de cuatro.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple, Optional

from . import den_modelo as dm
from .den_lista import LISTA, P_MINIMA, TAPADO, Anio, Fila, Ventana, dias, mas_casos, periodo, puede_empezar, rango, tapa
from .den_sala import aviso
from .ext_salud import se_de

ESQUEMA = "dengue-emitido/1"
#: Días desde el fin del periodo hasta que sus casos ya casi no cambian.
ESPERA_DIAS = 14
#: Con cuántas semanas comprobadas se empieza a juzgar al modelo y cuántas, las últimas, se miran.
PARA_JUZGAR, MIRADAS = 6, 12
#: Si 90 días después del periodo falta una de sus semanas, la lista ya no se podrá comprobar.
SIN_REMEDIO = 90


def _codigos(filas: list[Fila]) -> list[str]:
    return [f.distrito.codigo for f in filas]


def _mapa(filas: list[Fila], clave, n: int) -> list[str]:
    return _codigos(sorted(filas, key=lambda f: (-clave(f), f.distrito.codigo))[:n])


def _listas(modelo: list[Fila], todos: list[Fila]) -> dict:
    """La del modelo y, del mismo tamaño, las que daría un mapa de casos de cuatro y de dos semanas."""
    n = len(modelo)
    return {"modelo": _codigos(modelo), "mapa": _mapa(todos, lambda f: f.rasgos.ult4, n), "mapaDos": _mapa(todos, lambda f: f.rasgos.ult2, n)}


def emitido(v: Ventana, filas: list[Fila], corte: date, ahora: str, proyeccion: Optional[dict] = None) -> dict:
    """El pronóstico completo de una semana. Sin conteos por distrito: solo lo esperado y el orden. ``proyeccion``: la del país, si la hubo."""
    con_casos, pocos = mas_casos(filas), puede_empezar(filas)
    return {
        "schema": ESQUEMA, "emitidoEn": ahora, "corte": corte.isoformat(), "semana": list(v.semana), "modelo": dm.ficha()["id"],
        "pais": proyeccion and {k: proyeccion[k] for k in ("esperado", "rango")},
        "listas": _listas(con_casos[:LISTA], filas), "inicios": _listas([f for f in pocos if f.esperado.p_brote >= P_MINIMA], pocos),
        "conCasos": sorted(_codigos(con_casos)),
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
            n = tapa(casos[s[1] - 1])
            out[codigo] = out.get(codigo, 0) + (TAPADO if n is None else n)
    return out


class Prueba(NamedTuple):
    semana: list
    modelo: str
    casos: float
    #: lista → casos que captaron sus distritos, 50 o menos; ``tope`` es lo más que se podía con ese número.
    captados: dict[str, float]
    inicios: int
    #: lista → cuántos de los brotes que empezaron estaban en ella, y cuántos distritos marcó.
    encontrados: dict[str, int]
    marcados: int
    dentro: int
    con_rango: int
    #: Si los casos del país cayeron en el rango de su proyección; ``None`` si esa semana no la hubo.
    pais: Optional[bool] = None


def _del_pais(dicho: Optional[dict], hubo: float) -> Optional[bool]:
    return None if not dicho else dicho["rango"][0] <= hubo <= dicho["rango"][1]


def _proyecciones(pruebas: list[Prueba]) -> dict:
    con = [p.pais for p in pruebas if p.pais is not None]
    return {"comprobadas": len(con), "dentro": sum(con)}


def comprueba(doc: dict, y: dict[str, float]) -> Prueba:
    empezaron = {c for c, n in y.items() if n >= dm.BROTE} - set(doc["conCasos"])
    con_rango = {c: rango(mu) for c, mu in doc["esperado"].items() if mu >= dm.BROTE and c in doc["conCasos"]}
    captados = {k: sum(y.get(c, 0) for c in v) for k, v in doc["listas"].items()}
    return Prueba(
        doc["semana"], doc["modelo"], sum(y.values()), {**captados, "tope": sum(sorted(y.values(), reverse=True)[:len(doc["listas"]["modelo"])])}, len(empezaron),
        {k: len(empezaron & set(v)) for k, v in doc["inicios"].items()}, len(doc["inicios"]["modelo"]),
        sum(lo <= y.get(c, 0) <= hi for c, (lo, hi) in con_rango.items()), len(con_rango),
        _del_pais(doc.get("pais"), sum(y.values())))


def _parte(a: float, b: float) -> Optional[float]:
    return round(a / b, 3) if b else None


def _una(p: Prueba) -> dict:
    return {"semana": p.semana, "casos": round(p.casos), "alto50": {k: _parte(n, p.casos) for k, n in p.captados.items()},
            "marcados": p.marcados, "inicios": p.inicios, "encontrados": p.encontrados}


def suma(pruebas: list[Prueba]) -> dict:
    """Varias semanas comprobadas como si fueran una."""
    def total(valor) -> float:
        return sum(valor(p) for p in pruebas)
    casos, inicios = total(lambda p: p.casos), total(lambda p: p.inicios)
    return {
        "alto50": {k: _parte(total(lambda p: p.captados[k]), casos) for k in ("modelo", "mapa", "mapaDos", "tope")},
        "marcados": total(lambda p: p.marcados), "inicios": inicios,
        "entra": {k: _parte(total(lambda p: p.encontrados[k]), inicios) for k in ("modelo", "mapa", "mapaDos")},
        "conRango": total(lambda p: p.con_rango), "dentroDelRango": _parte(total(lambda p: p.dentro), total(lambda p: p.con_rango))}


class Registro(NamedTuple):
    pruebas: list[Prueba]
    #: Las listas que todavía se pueden comprobar, de la más vieja a la más nueva.
    pendientes: list[dict]
    #: Las que ya no: su periodo terminó hace mucho y falta alguna de sus semanas.
    perdidas: list[dict]


def _fin(doc: dict) -> date:
    return periodo(tuple(doc["semana"]))[1]


def revisa(docs: list[dict], anios: dict[int, Anio], hoy: date) -> Registro:
    pares = [(d, ocurrido(d, anios)) for d in docs]
    faltan = [d for d, y in pares if y is None]
    perdidas = [d for d in faltan if (hoy - _fin(d)).days > SIN_REMEDIO]
    return Registro([comprueba(d, y) for d, y in pares if y is not None], [d for d in faltan if d not in perdidas], perdidas)


def resumen(r: Registro, hoy: date) -> dict:
    """Las semanas ya comprobadas, juntas y las ocho últimas una por una, y desde cuándo habrá la próxima. La que ya debió
    comprobarse y espera datos no tiene fecha: no se promete un día que pasó."""
    fechas = [_fin(d) + timedelta(days=ESPERA_DIAS) for d in r.pendientes]
    proxima = next((f.isoformat() for f in fechas if f >= hoy), None)
    return {"emitidas": len(r.pruebas) + len(r.pendientes) + len(r.perdidas), "comprobadas": len(r.pruebas), "perdidas": len(r.perdidas),
            "proximaComprobacion": proxima, "pais": _proyecciones(r.pruebas), **suma(r.pruebas), "ultimas": [_una(p) for p in r.pruebas[-8:]]}


#: Cuánto puede perder contra el mejor de los dos mapas antes de avisar, y con cuántos brotes. Con menos, casi siempre es azar:
#: en la prueba hacia atrás, con los mapas que aquí se guardan, no habría sonado en ninguno de 74 tramos de doce semanas por los casos
#: ni en 20 por los brotes; con seis semanas, en 0 de 75 y en 1 de 14.
HOLGURA = {"alto50": 0.02, "entra": 0.05}
#: Son unos 30 brotes: las listas de cuatro semanas seguidas comparten periodo y, de 2021 a 2026, cada brote se habría contado 2,5 veces
#: en promedio.
BROTES_MINIMOS = 80


def _pierde(s: dict, medida: str) -> bool:
    m = s[medida]
    if m["modelo"] is None or (medida == "entra" and s["inicios"] < BROTES_MINIMOS):
        return False
    return m["modelo"] < max(m["mapa"], m["mapaDos"]) - HOLGURA[medida]


def _juzga_pais(pruebas: list[Prueba]) -> list[dict]:
    s = _proyecciones(pruebas)
    if s["comprobadas"] < PARA_JUZGAR or s["dentro"] >= 0.65 * s["comprobadas"]:
        return []
    return [aviso("den-proyeccion-fuera", f"La proyección de casos del país acertó su rango {s['dentro']} de las últimas {s['comprobadas']} veces. "
                  "Es mejor guiarse por los casos ya notificados.")]


def juzga(r: Registro) -> list[dict]:
    """Avisa si el modelo que se usa hoy pierde contra el mapa de casos o su rango no se cumple. Mira solo sus últimas semanas:
    ni un modelo ya cambiado ni un buen año pasado tapan lo de ahora."""
    propias, del_pais = [p for p in r.pruebas if p.modelo == dm.ficha()["id"]][-MIRADAS:], _juzga_pais(r.pruebas[-MIRADAS:])
    if len(propias) < PARA_JUZGAR:
        return del_pais
    s, avisos = suma(propias), del_pais
    for medida, que in (("alto50", "casos"), ("entra", "brotes que empezaron")):
        if _pierde(s, medida):
            avisos.append(aviso("den-peor-que-el-mapa", f"En las últimas {len(propias)} semanas comprobadas, esta lista encontró menos {que} que un "
                                "mapa de casos. Use el mapa hasta que se reajuste el modelo."))
    if s["dentroDelRango"] is not None and s["dentroDelRango"] < 0.65:
        avisos.append(aviso("den-fuera-de-rango", f"Lo ocurrido cayó dentro del rango {round(100 * s['dentroDelRango'])} de cada 100 veces, "
                            "y se esperaban casi 80. Tome los números con más reserva."))
    return avisos
