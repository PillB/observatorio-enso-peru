"""La lista ``limites`` del documento: cuánto aguanta cada cultivo, dónde se está pasando, y cuándo se vería en la cosecha.

Se arma en cada ronda con la temperatura recién leída. Solo cuenta semanas con sus siete días: ``hasta`` es el domingo de la última, y no hay cifras a medias.
**No dice cuánto se pierde.** Con 2023 escondido, la cuenta no acertó qué meses caen más ni cuántos kilos faltan en Lima (``docs/tablero/cadenas/cultivos-2023.md``). La pantalla no puede mostrar lo que no recibe.
"""

from __future__ import annotations

import csv
import gzip
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, Iterator, Mapping, NamedTuple, Sequence

from enso.cadenas import cultivos_casos as casos
from enso.cadenas import cultivos_diario as diario
from enso.cadenas import cultivos_frescas as fres
from enso.cadenas import cultivos_limites as lim
from enso.cadenas import cultivos_rinde as rinde
from enso.cadenas.calor import FUENTE
from enso.cadenas.cultivos_siembras import siguiente
from enso.cadenas.datos_base import UBIGEO

TEMPERATURA = ("clima-temperatura-estimada.csv.gz", "clima-temperatura-estimada-alimento.csv.gz")
USUAL, CALENDARIO = "clima-usual.csv", "cultivos-calendario.csv"
#: Lo sembrado hace más de ocho meses ya se cosechó.
MESES_ATRAS = 8
#: Medio año: la campaña de la papa de la costa entera, de la siembra a la cosecha.
ATRAS = 26


class Leido(NamedTuple):
    semanal: lim.Semanal
    normales: lim.Usuales
    siembra: lim.Siembras
    salio: dict[str, str]
    """Lunes → el día en que se pudo conocer."""


def filas(carpeta: Path, *nombres: str) -> Iterator[dict[str, str]]:
    for nombre in nombres:
        with gzip.open(carpeta / nombre, "rt", encoding="utf-8", newline="") as f:
            yield from csv.DictReader(f)


def cuatro(vienen: Iterable[Mapping[str, str]]) -> Iterator[tuple[str, str, str, float]]:
    return ((x["serie"], x["lugar"], x["fecha"], float(x["valor"])) for x in vienen)


def _por_mes(ruta: Path, claves: tuple[str, ...], que: str) -> dict[tuple, dict[int, float]]:
    sale: dict[tuple, dict[int, float]] = defaultdict(dict)
    with open(ruta, encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            sale[tuple(x[k] for k in claves)][int(x["mes"])] = float(x[que])
    return dict(sale)


def _de_antes(vienen: Iterable[Mapping[str, str]], inicio: Path) -> Iterator[dict[str, str]]:
    """Un lugar que entró a la tabla cuando la ronda ya andaba trae solo sus últimas semanas. Las de antes de su primera están en ``inicio``, el archivo que va con el código."""
    primera: dict[tuple[str, str], str] = {}
    for x in vienen:
        primera[x["serie"], x["lugar"]] = min(x["fecha"], primera.get((x["serie"], x["lugar"]), x["fecha"]))
    for f in diario.lee_inicio(inicio):
        if f.fecha.isoformat() < primera.get((f.serie, f.lugar), ""):
            yield {k: str(v) for k, v in f._asdict().items()}


def lee(carpeta: Path, corte: date = date.max, inicio: Path | None = None) -> Leido:
    """Lo que se sabe hasta el día ``corte``: una semana entra cuando pasó su domingo. Con ``inicio``, un lugar recién sumado trae también su historia."""
    ultimo = (corte - timedelta(days=6)).isoformat()
    vienen = [*filas(carpeta, *TEMPERATURA)]
    estimada = [x for x in (*(_de_antes(vienen, inicio) if inicio else ()), *vienen) if x["fecha"] <= ultimo]
    return Leido(lim.semanal(cuatro(estimada)), _por_mes(carpeta / USUAL, ("variable", "campos", "lugar"), "valor"),
                 _por_mes(carpeta / CALENDARIO, ("alimento", "lugar"), "hectareas"), {x["fecha"]: x["publicado"] for x in estimada})


def nombres_de_provincias() -> dict[str, str]:
    return {p["ubigeo"]: p["name"] for p in json.loads(UBIGEO.read_text("utf-8"))["provinces"]}


def _ahora(a: lim.Ahora, nombre: str, historia: tuple[list, list], etapas: list) -> dict:
    return {"serie": historia[0], "usuales": historia[1], "etapas": etapas, "lugar": a.lugar, "nombre": nombre, "altura": a.altura, "campos": a.campos, "valor": a.valor, "usual": a.usual, "sobre": a.sobre, "estado": a.estado,
            "usualPasa": a.usual_pasa, "seguidas": a.semanas_seguidas, "enEtapa": a.en_etapa_pct, "cuenta": a.cuenta}


def _cosecha(c: lim.Cosecha, nombre: str) -> dict:
    return {"lugar": c.lugar, "nombre": nombre, "siembra": c.siembra, "cosecha": c.cosecha, "desde": c.vista_desde, "hasta": c.vista_hasta, "parte": c.parte_pct, "valor": c.valor, "usual": c.usual, "sobre": c.sobre,
            "completa": c.completa}


def _regla(x: Mapping[str, str], r: lim.Regla) -> dict:
    return {"regla": r.regla, "alimento": r.alimento, "etapa": x["etapa"], "variable": r.variable, "limite": r.limite, "unidad": x["unidad"],
            "quePasa": x["que_pasa"], "enElPeru": x["en_el_peru"], "cuidado": x["cuidado"], "confianza": x["confianza"],
            "estudio": {"cita": x["estudio"], "lugar": x["lugar_del_estudio"], "url": x["enlace"]}}


#: En ``en_el_peru``, dónde va lo que dice la última cosecha del MIDAGRI.
RINDE = "{rinde}"


def _con_rinde(carpeta: Path, regla: dict) -> dict:
    """Lo que se cosechó en 2023 y la última vez, al lado de lo de 2017."""
    if RINDE not in regla["enElPeru"]:
        return regla
    return {**regla, "enElPeru": regla["enElPeru"].replace(RINDE, rinde.dice(carpeta)).replace("  ", " ").strip()}


def _medida(x: Leido, r: lim.Regla, ultimo: date, nombres: Mapping[str, str]) -> dict:
    """Lo que dice la temperatura de esa regla. Sin lugares no hay de quién ni hasta cuándo decirlo."""
    lunes = [ultimo - i * lim.SEMANA for i in reversed(range(ATRAS))]
    lugares = [_ahora(a, nombres[a.lugar], lim.historia(x.semanal, x.normales, r, a.lugar, lunes), lim.etapas(r, x.siembra, a.lugar, lunes)) for a in lim.ahora(x.semanal, x.normales, x.siembra, [r])]
    domingos = [(d + timedelta(days=6)).isoformat() for d in lunes] if lugares else []
    return {"fuente": FUENTE if lugares else None, "hasta": domingos[-1] if lugares else None, "semanas": lim.SEMANAS, "semanas26": domingos, "lugares": lugares}


def _cosechas(x: Leido, r: lim.Regla, hasta: date, nombres: Mapping[str, str]) -> list[dict]:
    return [_cosecha(c, nombres[c.lugar]) for c in lim.cosechas(x.semanal, x.normales, x.siembra, [r], siguiente(f"{hasta:%Y-%m}", -MESES_ATRAS))]


def _frescas(x: Leido, r: lim.Regla, ultimo: date, candidatas: Mapping[str, list[fres.Candidata]], nombres: Mapping[str, str]) -> dict:
    """Solo de una regla con un límite que se mide cada semana y de un alimento cuyo origen dice el mercado."""
    if r.regla not in candidatas:
        return {}
    return fres.arma(r, candidatas[r.regla], x.semanal, [ultimo - i * lim.SEMANA for i in reversed(range(ATRAS))], nombres)


def al_dia(x: Leido, rs: Sequence[lim.Regla]) -> tuple[date, list[lim.Regla], list[str]]:
    """(El lunes de la última semana, cada regla solo con los lugares que la tienen con sus tres de antes, los lugares que no.) Es la última que tiene al menos la mitad: uno que calla no
    detiene a los demás, y uno que se adelanta tampoco."""
    pares = [(r, lugar) for r in rs if r.se_calcula for lugar in r.lugares]
    for lunes in sorted(map(date.fromisoformat, x.salio), reverse=True):
        callan = {(r.regla, lugar) for r, lugar in pares if not lim.tiene(x.semanal, r, lugar, lunes)}
        if 2 * len(callan) <= len(pares):
            return lunes, [_sin(r, callan) for r in rs], sorted({lugar for _, lugar in callan})
    raise ValueError("ninguna semana tiene temperatura de la mitad de los lugares")


def _sin(r: lim.Regla, callan: set[tuple[str, str]]) -> lim.Regla:
    return r._replace(lugares={lugar: altura for lugar, altura in r.lugares.items() if (r.regla, lugar) not in callan})


def hasta(x: Leido, lunes: date) -> Leido:
    return x._replace(semanal={k: {d: v for d, v in serie.items() if d <= lunes} for k, serie in x.semanal.items()}, salio={d: p for d, p in x.salio.items() if d <= lunes.isoformat()})


def arma(carpeta: Path, corte: date, ruta: Path = lim.REGLAS) -> list[dict]:
    return arma_con_los_que_hay(carpeta, corte, ruta)[0]


def arma_con_los_que_hay(carpeta: Path, corte: date, ruta: Path = lim.REGLAS) -> tuple[list[dict], list[str]]:
    """Una entrada por regla, y los lugares que se quedaron fuera por no tener sus últimas semanas. ``serie``, ``usuales`` y ``etapas`` de cada lugar son ``valor``, ``usual`` y
    ``enEtapa`` en cada domingo de ``semanas26``, el último el de hoy. ``lugares`` y ``cosechas`` vacías: esa regla no se puede mirar cada semana, o es de algo que aquí no se mide."""
    x, nombres, salen = lee(carpeta, corte, diario.FIJOS / diario.INICIO), nombres_de_provincias(), []
    if not x.salio:
        raise ValueError(f"ninguna semana de temperatura hasta el {corte}")
    ultimo, reglas, callan = al_dia(x, lim.reglas(ruta))
    x = hasta(x, ultimo)
    antes, candidatas = casos.lee(), fres.lee(diario.FIJOS / fres.TABLA)
    with open(ruta, encoding="utf-8", newline="") as f:
        textos = list(csv.DictReader(f))
    for texto, r in zip(textos, reglas, strict=True):
        regla, tres = _con_rinde(carpeta, _regla(texto, r)), casos.arma(r, x, antes, (corte, ultimo), nombres)
        salen.append({**regla, **_medida(x, r, ultimo, nombres), "cosechas": _cosechas(x, r, ultimo + timedelta(days=6), nombres), **_frescas(x, r, ultimo, candidatas, nombres), **({"casos": tres} if tres else {})})
    return salen, [nombres[lugar] for lugar in callan]
