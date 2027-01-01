"""Cuánto se pasa cada cultivo de lo que aguanta, provincia por provincia, y cuándo se vería en la cosecha.

Las reglas están en ``cultivos_limites.csv`` y salen de estudios (``cultivos_limites_estudios.csv``), no de nuestras toneladas. Cada una dice el
límite, en qué etapa cuenta, cuánto se pierde y dónde se probó. Una regla sin cifra de pérdida dice si se pasó, nunca cuánto cuesta.

La temperatura es una estimación: en una semana falla unos 0,9 °C. A menos de eso del límite, el estado es «en el límite» y no «pasa».
"""

from __future__ import annotations

import csv
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean
from typing import Iterable, Iterator, Mapping, NamedTuple, Sequence

from enso.cadenas.cultivos_siembras import siguiente

AQUI = Path(__file__).resolve().parent
REGLAS = AQUI / "cultivos_limites.csv"
#: Lo que falla la temperatura estimada en una semana de un año que no vio, en la costa.
ERROR = 0.9
#: La etapa más corta dura cuatro semanas: con cuatro se juzga, y así una semana rara no cambia el estado.
SEMANAS = 4
SEMANA = timedelta(days=7)
#: Con menos del 2 % de lo que se siembra en un año en esa etapa, no hay qué dañar.
POCOS = 2.0
#: «usual» es la normal de 1991 a 2020, la misma que usa el SENAMHI.
USUAL = (1991, 2020)
#: Qué dice ``lugares`` de cada provincia, y en qué columna de la tabla está.
ALTURAS = {"costa": "costa", "valle": "valle", "costa y sierra": "mezcla"}
Semanal = Mapping[tuple[str, str, str], Mapping[date, float]]
"""(variable, alimento o «campo», provincia) → lunes → °C."""
Usuales = Mapping[tuple[str, str, str], Mapping[int, float]]
"""Lo mismo → mes → °C de un año normal."""
Siembras = Mapping[tuple[str, str], Mapping[int, float]]
"""(alimento, departamento) → mes → hectáreas."""


class Regla(NamedTuple):
    regla: str
    alimento: str
    variable: str
    limite: float | None
    pierde: tuple[float, float, float] | None
    """% por cada grado: lo central, lo menos y lo más."""
    probado: float | None
    """Hasta qué temperatura llegan los estudios. Más arriba la pérdida no se estira: es «al menos» la de ahí."""
    desde: int
    hasta: int
    """Semanas después de sembrar entre las que cuenta."""
    siembra: tuple[int, ...]
    """Los meses en que siembra la costa, donde el MIDAGRI da la región junta: en Lima, la papa de octubre y noviembre es de la sierra."""
    meses: tuple[int, ...]
    """Para un árbol, que no se siembra cada año: los meses en que cuenta."""
    cosecha: int | None
    """Meses de la siembra a la cosecha, si se midió."""
    lugares: dict[str, str]
    """provincia → «costa»; «valle» si también siembra en la sierra y aquí cuenta solo lo de abajo; o «costa y sierra» si todo va junto."""

    @property
    def se_calcula(self) -> bool:
        return self.limite is not None and self.variable in ("minima", "media", "maxima")


def _numero(texto: str) -> float | None:
    return float(texto) if texto else None


def _enteros(texto: str) -> tuple[int, ...]:
    return tuple(map(int, texto.split()))


def _pierde(f: Mapping[str, str]) -> tuple[float, float, float] | None:
    centro = _numero(f["pierde_pct"])
    return None if centro is None else (centro, _numero(f["pierde_menos"]) or centro, _numero(f["pierde_mas"]) or centro)


def _regla(x: Mapping[str, str]) -> Regla:
    cosecha = _numero(x["cosecha_meses"])
    lugares = {p: altura for altura, columna in ALTURAS.items() for p in x[columna].split()}
    return Regla(x["regla"], x["alimento"], x["variable"], _numero(x["limite"]), _pierde(x), _numero(x["probado_hasta"]), int(x["desde_sem"] or 0),
                 int(x["hasta_sem"] or 0), _enteros(x["siembra"]), _enteros(x["meses"]), cosecha and int(cosecha), lugares)


def reglas(ruta: Path = REGLAS) -> list[Regla]:
    with open(ruta, encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
    if sin := [x["regla"] for x in filas if not (x["estudio"] and x["enlace"].startswith("https://"))]:
        raise ValueError(f"reglas sin estudio o sin enlace: {', '.join(sin)}")
    return [_regla(x) for x in filas]


def semanal(filas: Iterable[tuple[str, str, str, float]]) -> dict[tuple[str, str, str], dict[date, float]]:
    """De ``serie, lugar, fecha, valor`` a lo que usa este archivo. ``temperatura.minima.estimada-papa`` es la de donde hay papa;
    sin alimento es la de toda la tierra de cultivo de la provincia. La media es la mitad de la máxima más la mínima."""
    sale: dict[tuple[str, str, str], dict[date, float]] = defaultdict(dict)
    for serie, lugar, fecha, valor in filas:
        _, variable, resto = serie.split(".")
        if variable != "media":
            sale[variable, resto.partition("-")[2] or "campo", lugar][date.fromisoformat(fecha)] = valor
    for (variable, alimento, lugar), altas in list(sale.items()):
        if variable == "maxima":
            bajas = sale.get(("minima", alimento, lugar), {})
            sale["media", alimento, lugar] = {d: (v + bajas[d]) / 2 for d, v in altas.items() if d in bajas}
    return dict(sale)


def campos_de(r: Regla, lugar: str) -> tuple[str, ...]:
    """De qué campos sirve la temperatura, de mejor a peor. Donde la regla mira solo el valle no hay segunda: el promedio de la provincia mezcla alturas."""
    return (f"{r.alimento}-valle",) if r.lugares[lugar] == "valle" else (r.alimento, "campo")


def serie_de(t: Semanal, r: Regla, lugar: str) -> tuple[str, Mapping[date, float]]:
    """La de los campos de ese alimento si existe; si no, la de toda la tierra de cultivo, y lo dice."""
    for campos in campos_de(r, lugar):
        if x := t.get((r.variable, campos, lugar)):
            return campos, x
    raise ValueError(f"{r.regla}: no hay temperatura {r.variable} de la provincia {lugar}")


def usual(x: Mapping[date, float]) -> dict[int, float]:
    """mes → °C de 1991 a 2020."""
    meses: dict[int, list[float]] = defaultdict(list)
    for d, v in x.items():
        if USUAL[0] <= d.year <= USUAL[1]:
            meses[d.month].append(v)
    return {m: fmean(v) for m, v in meses.items()}


def usuales(historia: Semanal) -> dict[tuple[str, str, str], dict[int, float]]:
    return {clave: u for clave, x in historia.items() if (u := usual(x))}


def estado(sobre: float) -> str:
    return "pasa" if sobre > ERROR else "dentro" if sobre < -ERROR else "en el límite"


def perdida(r: Regla, sobre: float) -> tuple[float, float, float] | None:
    """% de la cosecha de lo que está en esa etapa: central, lo menos y lo más. Debajo del límite es 0. No baja de -100."""
    tope = sobre if r.probado is None else min(sobre, r.probado - r.limite)
    return r.pierde and tuple(max(-100.0, p * tope) if tope > 0 else 0.0 for p in r.pierde)


def contra_lo_usual(r: Regla, valor: float, lo_usual: float) -> tuple[float, float, float] | None:
    """Lo mismo, en % de la cosecha de un año normal. Donde lo usual ya pasa el límite, esa parte no es nueva y se descuenta.
    Con noches más frescas que lo usual es 0: la regla dice cuánto quita el calor, y nadie probó que un año fresco dé más."""
    if not (hoy := perdida(r, valor - r.limite)):
        return None
    return tuple(min(0.0, 100 * (100 + h) / (100 + u) - 100) for h, u in zip(hoy, perdida(r, lo_usual - r.limite)))


def _al_menos(r: Regla, valor: float) -> bool:
    return r.probado is not None and valor > r.probado


def sembrado_en(r: Regla, siembra: Siembras, lugar: str) -> dict[int, float]:
    """mes → hectáreas en la región de esa provincia, solo de los meses en que siembra donde vale la regla."""
    return {m: ha for m, ha in siembra.get((r.alimento, lugar[:2]), {}).items() if not r.siembra or m in r.siembra}


def _sembrado(siembra: Mapping[int, float], desde: date, hasta: date) -> float:
    """Hectáreas sembradas entre dos días, si cada mes se siembra parejo."""
    dias = (desde + timedelta(days=i) for i in range((hasta - desde).days))
    return sum(siembra.get(d.month, 0.0) / monthrange(d.year, d.month)[1] for d in dias)


def en_etapa(r: Regla, siembra: Mapping[int, float], lunes: date) -> float | None:
    """% de lo que se siembra en un año que está en esa etapa esa semana. Sin siembras por mes, no se sabe."""
    if r.meses:
        return 100.0 if lunes.month in r.meses else 0.0
    if not (total := sum(siembra.values())):
        return None
    jueves = lunes + timedelta(days=3)
    return 100 * _sembrado(siembra, jueves - r.hasta * SEMANA, jueves - r.desde * SEMANA) / total


def racha(x: Mapping[date, float], limite: float, ultima: date) -> int:
    """Semanas seguidas por encima del límite, hasta la última. Una semana que falta corta la cuenta."""
    n = 0
    while x.get(ultima - n * SEMANA, limite) > limite:
        n += 1
    return n


class Ahora(NamedTuple):
    regla: str
    alimento: str
    lugar: str
    altura: str
    campos: str
    semana: str
    valor: float
    usual: float
    limite: float
    sobre: float
    estado: str
    usual_pasa: bool
    """Un año normal también pasa el límite en estas fechas."""
    semanas_seguidas: int
    en_etapa_pct: float | None
    cuenta: bool
    """Se pasa el límite y hay campos en esa etapa. Pasarlo fuera de etapa no daña nada: no va a la pantalla."""
    pierde_pct: float | None
    pierde_menos: float | None
    pierde_mas: float | None
    al_menos: bool


def _redondea(x: Sequence[float] | None, cuantos: int) -> tuple[float | None, ...]:
    return tuple(round(v, 1) for v in x) if x else (None,) * cuantos


def _cuatro(ultima: date) -> list[date]:
    return [ultima - i * SEMANA for i in range(SEMANAS)]


def _promedio(x: Mapping[date, float], ultima: date) -> float | None:
    """De las cuatro semanas que terminan en esa. Con una que falte no hay promedio: serían tres que dicen ser cuatro."""
    valores = [x.get(d) for d in _cuatro(ultima)]
    return None if None in valores else fmean(valores)


def tiene(t: Semanal, r: Regla, lugar: str, ultima: date) -> bool:
    """¿Están esa semana y las tres de antes? Sin una no hay promedio que mostrar."""
    campos = next((c for c in (r.alimento, "campo") if t.get((r.variable, c, lugar))), None)
    return campos is not None and _promedio(t[r.variable, campos, lugar], ultima) is not None


def _lo_usual(normal: Mapping[int, float], ultima: date) -> float:
    return fmean(normal[d.month] for d in _cuatro(ultima))


def historia(t: Semanal, normales: Usuales, r: Regla, lugar: str, semanas: Iterable[date]) -> tuple[list[float | None], list[float]]:
    """Lo mismo que ``valor`` y ``usual`` de hoy, en cada semana de la lista (sus lunes). Donde falta una de las cuatro, ``None``."""
    campos, x = serie_de(t, r, lugar)
    normal, semanas = normales[r.variable, campos, lugar], list(semanas)
    return ([None if (v := _promedio(x, d)) is None else round(v, 1) for d in semanas], [round(_lo_usual(normal, d), 1) for d in semanas])


def etapas(r: Regla, siembra: Siembras, lugar: str, semanas: Iterable[date]) -> list[float | None]:
    """Lo mismo que ``en_etapa_pct`` de hoy, en cada semana de la lista."""
    suyas = sembrado_en(r, siembra, lugar)
    return [None if (v := en_etapa(r, suyas, d)) is None else round(v, 1) for d in semanas]


def _ahora(t: Semanal, normales: Usuales, siembra: Siembras, r: Regla, lugar: str) -> Ahora:
    campos, x = serie_de(t, r, lugar)
    ultima = max(x)
    if (valor := _promedio(x, ultima)) is None:
        raise ValueError(f"{r.regla}, {lugar}: faltan las semanas {', '.join(d.isoformat() for d in _cuatro(ultima) if d not in x)}")
    lo_usual = _lo_usual(normales[r.variable, campos, lugar], ultima)
    sobre, [cuantos] = valor - r.limite, etapas(r, siembra, lugar, [ultima])
    return Ahora(r.regla, r.alimento, lugar, r.lugares[lugar], campos, ultima.isoformat(), round(valor, 1), round(lo_usual, 1), r.limite, round(sobre, 1),
                 estado(sobre), lo_usual > r.limite, racha(x, r.limite, ultima), cuantos,
                 estado(sobre) == "pasa" and (cuantos or 0) >= POCOS, *_redondea(contra_lo_usual(r, valor, lo_usual), 3), _al_menos(r, valor))


def ahora(t: Semanal, normales: Usuales, siembra: Siembras, rs: Iterable[Regla]) -> list[Ahora]:
    return [_ahora(t, normales, siembra, r, lugar) for r in rs if r.se_calcula for lugar in r.lugares]


def distancia(t: Semanal, rs: Iterable[Regla]) -> Iterator[tuple[str, str, str, float]]:
    """``distancia.<regla>``, provincia, lunes, °C sobre el límite (negativo si está debajo). Todas las semanas, esté o no en etapa."""
    for r in rs:
        if r.se_calcula:
            for lugar in r.lugares:
                for d, v in sorted(serie_de(t, r, lugar)[1].items()):
                    yield f"distancia.{r.regla}", lugar, d.isoformat(), round(v - r.limite, 2)


class Cosecha(NamedTuple):
    regla: str
    alimento: str
    lugar: str
    altura: str
    siembra: str
    etapa_desde: str
    etapa_hasta: str
    cosecha: str
    parte_pct: float
    valor: float
    usual: float
    limite: float
    sobre: float
    completa: bool
    pierde_pct: float
    pierde_menos: float
    pierde_mas: float
    al_menos: bool
    vista_desde: str
    """Primer y último día de las semanas que entran en ``valor``. La etapa puede ser más larga: lo que falta no pasó todavía, o no se leyó."""
    vista_hasta: str


def _etapa(r: Regla, mes: str) -> tuple[date, date]:
    """De lo que se siembra ese mes, contado desde el día 15."""
    siembra = date.fromisoformat(f"{mes}-15")
    return siembra + r.desde * SEMANA, siembra + r.hasta * SEMANA


def semanas_de(r: Regla, mes: str) -> list[date]:
    """Los lunes de las semanas en que lo sembrado ese mes está en la etapa que el calor daña."""
    desde, _ = _etapa(r, mes)
    return [desde - timedelta(days=desde.weekday()) + i * SEMANA for i in range(r.hasta - r.desde + 1)]


def _siembra(t: Semanal, normales: Usuales, siembra: Mapping[int, float], r: Regla, lugar: str, mes: str) -> Cosecha | None:
    m = int(mes[5:])
    campos, x = serie_de(t, r, lugar)
    desde, hasta = _etapa(r, mes)
    lunes = semanas_de(r, mes)
    vistas = [d for d in lunes if d in x]
    if not vistas or not siembra.get(m):
        return None
    normal = normales[r.variable, campos, lugar]
    valor, lo_usual = fmean(x[d] for d in vistas), fmean(normal[d.month] for d in vistas)
    return Cosecha(r.regla, r.alimento, lugar, r.lugares[lugar], mes, desde.isoformat(), hasta.isoformat(), siguiente(mes, r.cosecha),
                   round(100 * siembra[m] / sum(siembra.values()), 1), round(valor, 1), round(lo_usual, 1), r.limite, round(valor - r.limite, 1),
                   len(vistas) == len(lunes), *_redondea(contra_lo_usual(r, valor, lo_usual), 3), _al_menos(r, valor),
                   vistas[0].isoformat(), (vistas[-1] + timedelta(days=6)).isoformat())


def cosechas(t: Semanal, normales: Usuales, siembra: Siembras, rs: Iterable[Regla], desde: str) -> list[Cosecha]:
    """Por mes de siembra, desde ``desde``: qué temperatura le tocó en su etapa y en qué mes se cosecharía. Un mes sin una sola semana vista no sale."""
    sale = []
    for r in rs:
        if r.se_calcula and r.pierde and r.cosecha:
            for lugar in r.lugares:
                meses = (siguiente(desde, i) for i in range(12))
                sale += [c for m in meses if (c := _siembra(t, normales, sembrado_en(r, siembra, lugar), r, lugar, m))]
    return sale


def calendario(cifras: Iterable[tuple[str, str, str, float]], hasta: int = 2023) -> dict[tuple[str, str], dict[int, float]]:
    """(alimento, departamento) → mes → hectáreas: lo que se siembra un mes cualquiera, mediana de las cifras de cierre hasta ese año."""
    juntas: dict[tuple[str, str, int], list[float]] = defaultdict(list)
    for serie, lugar, fecha, valor in cifras:
        que, _, alimento = serie.partition(".")
        if que == "siembra-cierre" and int(fecha[:4]) <= hasta:
            juntas[alimento, lugar, int(fecha[5:7])].append(valor)
    sale: dict[tuple[str, str], dict[int, float]] = defaultdict(dict)
    for (alimento, lugar, m), v in juntas.items():
        v = sorted(v)
        sale[alimento, lugar][m] = (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2
    return dict(sale)
