"""Cómo se junta el precio de varias variedades en uno solo, sin que lo mueva qué variedades se informaron ese día.

Cada variedad se compara con lo que ella misma costaba, y se promedian esos cambios. En las ciudades pesan todas igual (``de_base``). En Lima pesan por
lo que entró el año anterior, con los años empalmados (``encadenada``). Lo que sale es una ``Canasta``: con ella y los precios de un día basta para el
precio de ese día (``en_soles``), sin leer otra vez la historia. Por qué así: ``docs/tablero/cadenas/datos.md``.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date
from statistics import fmean, median
from typing import Iterable, NamedTuple

DESDE = date(2019, 1, 1)
#: Los años con que se fijan las variedades de las ciudades. Son anteriores a las semanas con que se prueban los modelos.
BASE = (date(2019, 1, 1), date(2021, 12, 31))
#: Una variedad entra a la canasta fija si tuvo precio en esta parte de los días de la base; y un día vale si están las que pesan esta parte.
PRESENTE, PESO_MINIMO = 0.5, 0.5
#: Variedad nueva → la que dejó de informarse en esa misma ciudad. Se unen si entre una y otra pasan como mucho estos días; pueden convivir.
RELEVOS = {"Tomate": "Tomate Marzano", "Aceite Clásico Botella 900 Ml": "Aceite Clásico Botella X 1L", "Limon Sutil Bolsa": "Limon Sutil Cajon",
           "Fideos Spaghetti/Tallarin": "Fideos Nicolini Tallarin", "Arveja Verde Blanca Serrana": "Arveja Verde Americana",
           "Platano Seda Congo": "Platano Seda (Selva)"}
ENTRE_UNA_Y_OTRA, DE_CADA_LADO, COINCIDEN = 60, 4, 30
#: Desde 2027 nada se vuelve a pesar: todo año nuevo usa lo de 2026, que son las toneladas de 2025 y los mercados habituales de 2026. Así la emergencia
#: no entra en los pesos, un pronóstico de diciembre y su resultado de enero se comparan sin tocar nada, y la lectura diaria no necesita la historia.
ESCALA = 2026
#: Con cuántos días con precio del final de un año se empalma el siguiente: cerca de un mes, para que un día raro no mueva toda la serie.
EMPALME = 25

#: Día → variedad → precio.
Dias = dict[date, dict[str, float]]


def _relativo(hoy: dict[str, float], normal: dict[str, float], pesos: dict[str, float]) -> float | None:
    """Cuánto está hoy el alimento sobre lo normal de sus variedades, en logaritmo. ``None`` si las que hay pesan poco."""
    suyas = [v for v in hoy if v in normal and pesos.get(v)]
    peso = sum(pesos[v] for v in suyas)
    if not peso or peso < PESO_MINIMO * sum(pesos[v] for v in normal if pesos.get(v)):
        return None
    return sum(pesos[v] * (math.log(hoy[v]) - normal[v]) for v in suyas) / peso


def _normales(dias: Iterable[dict[str, float]]) -> dict[str, float]:
    """El logaritmo medio de cada variedad que tuvo precio en ``PRESENTE`` de los días o más."""
    dias, logs = list(dias), defaultdict(list)
    for hoy in dias:
        for v, p in hoy.items():
            logs[v].append(math.log(p))
    return {v: fmean(x) for v, x in logs.items() if len(x) >= PRESENTE * len(dias)}


def _nivel(normal: dict[str, float], pesos: dict[str, float]) -> float:
    return sum(pesos.get(v, 0.0) * n for v, n in normal.items()) / sum(pesos.get(v, 0.0) for v in normal)


class Tramo(NamedTuple):
    """Un año de un precio que junta variedades: con qué se compara cada una y cuánto pesa."""
    normal: dict[str, float]
    pesos: dict[str, float]


class Canasta(NamedTuple):
    """Lo que hace falta para volver los precios de un día uno solo. Un año después de ``ESCALA`` usa el de ``ESCALA``."""
    tramos: dict[int, Tramo]
    nivel: dict[int, float]
    relevos: dict[str, float] = {}  # variedad nueva → cuánto más cuesta que la que reemplazó en esa ciudad


def en_soles(dias: Dias, canasta: Canasta) -> dict[date, float]:
    salen = {}
    for d, hoy in dias.items():
        anio = min(d.year, ESCALA)
        x = _relativo(releva(hoy, canasta.relevos), *canasta.tramos[anio]) if anio in canasta.tramos else None
        if x is not None:
            salen[d] = math.exp(canasta.nivel[anio] + x)
    return salen


def de_base(dias: Dias, saltos: dict[str, float]) -> Canasta:
    """La de un alimento en una ciudad, para que su precio no lo mueva qué variedades se informaron.

    Cada variedad se compara con su propio promedio de la base (``BASE``), se promedian esos cambios, todos con el mismo peso, y se vuelve a
    soles. Es el índice de relativos de largo plazo del manual del IPC del FMI (cap. 8): una variedad que falta un día no mueve a las demás."""
    normal = _normales(hoy for d, hoy in dias.items() if BASE[0] <= d <= BASE[1])
    tramo, anios = Tramo(normal, dict.fromkeys(normal, 1.0)), range(DESDE.year, ESCALA + 1) if normal else ()
    relevos = {nueva: x for nueva, x in saltos.items() if _cambio(dias, nueva) is not None}
    return Canasta(dict.fromkeys(anios, tramo), dict.fromkeys(anios, _nivel(*tramo) if normal else 0.0), relevos)


def _pesos(con_precio: set[str], entro: dict[str, float]) -> dict[str, float]:
    if sum(entro.get(v, 0.0) for v in con_precio) >= PESO_MINIMO * sum(entro.values()) > 0:
        return {v: entro[v] for v in con_precio if entro.get(v)}
    return dict.fromkeys(con_precio, 1.0)


def pesos_por_anio(dias: Dias, entro: dict[int, dict[str, float]]) -> dict[int, dict[str, float]]:
    """``entro``: año → variedad → toneladas. Quedan las de cada variedad con precio ese año, por año. Si las variedades con precio no son ni la mitad de lo que entró, los nombres de los
    dos cuadros no se corresponden (el aceite entra como «Aceite Vegetal» y se cotiza por marca) y pesan todas igual."""
    con_precio: dict[int, set[str]] = defaultdict(set)
    for d, hoy in dias.items():
        con_precio[d.year].update(hoy)
    return {anio: _pesos(suyas, entro.get(anio, {})) for anio, suyas in con_precio.items()}


def _al_empezar(anio: int, dias: Dias) -> set[str]:
    """Las variedades informadas en los primeros ``EMPALME`` días del año. Uno que recién empieza se completa con los últimos del anterior: si no, la
    variedad que falte el 2 de enero saldría de la canasta, y volvería a entrar el 3."""
    antes, hay = (sorted(d for d in dias if d.year == a) for a in (anio - 1, anio))
    return {v for d in (hay[:EMPALME] if len(hay) >= EMPALME else (antes + hay)[-EMPALME:]) for v in dias[d]}


def _tramo(anio: int, dias: Dias, toneladas: dict[int, dict[str, float]]) -> Tramo | None:
    """El de un año usa lo que pasó el anterior, que ya se sabía. El primero usa el suyo. Una variedad que ya no se informa al empezar el año no entra: su
    peso se reparte entre las que quedan."""
    de = max(anio - 1, DESDE.year)
    normal, pesos = _normales(hoy for d, hoy in dias.items() if d.year == de), toneladas.get(de, {})
    siguen = _al_empezar(anio, dias)
    normal = {v: n for v, n in normal.items() if pesos.get(v) and v in siguen}
    return Tramo(normal, {v: pesos[v] for v in normal}) if normal else None


def _empalme(viejo: Tramo, nuevo: Tramo, dias: Dias, anio: int) -> float | None:
    """Lo que hay que sumarle al tramo nuevo para que siga donde quedó el viejo: la diferencia media en los últimos días del año anterior."""
    dobles = [(a, b) for d in sorted(dias) if d.year == anio - 1
              and (a := _relativo(dias[d], *viejo)) is not None and (b := _relativo(dias[d], *nuevo)) is not None][-EMPALME:]
    return fmean(a - b for a, b in dobles) if dobles else None


def _tramos(dias: Dias, toneladas: dict[int, dict[str, float]]) -> tuple[dict[int, Tramo], dict[int, float]]:
    """Los años que se pueden empalmar hasta hoy, y cuánto hay que sumarle a cada uno. Un año sin con qué empalmar deja fuera lo de antes."""
    tramos, suma = {}, {}
    for anio in sorted({d.year for d in dias if d.year <= ESCALA}):
        nuevo = _tramo(anio, dias, toneladas)
        if nuevo is None:
            continue
        salto = _empalme(tramos[anio - 1], nuevo, dias, anio) if anio - 1 in tramos else None
        if salto is None:
            tramos, suma = {}, {}
        tramos[anio], suma[anio] = nuevo, suma.get(anio - 1, 0.0) + (salto or 0.0)
    return tramos, suma


def encadenada(dias: Dias, toneladas: dict[int, dict[str, float]]) -> Canasta:
    """La de un alimento en Lima, con pesos que siguen lo que entra: cada año, las toneladas por variedad del año anterior.

    Los años se empalman por sus últimos días juntos, así el cambio de pesos no hace un salto, y todo queda en la escala del último, que no pasa de
    ``ESCALA``: ese está en soles por kilo y los demás conservan sus cambios, no su nivel."""
    tramos, suma = _tramos(dias, toneladas)
    nivel = _nivel(*tramos[max(tramos)]) - suma[max(tramos)] if tramos else 0.0
    return Canasta(tramos, {anio: nivel + x for anio, x in suma.items()})


# --- Una variedad que toma el lugar de otra -------------------------------------------------------------------------------------

def _cambio(dias: Dias, nueva: str) -> float | None:
    """Cuánto cambió el precio, en logaritmo, cuando ``nueva`` tomó el lugar de la anterior en una ciudad. ``None`` si ahí no hubo relevo:
    la nueva ya estaba en la base, y pesa por sí misma, o empezó mucho después de que la otra se dejó de informar."""
    antes, despues = (sorted((d, hoy[v]) for d, hoy in dias.items() if v in hoy) for v in (RELEVOS[nueva], nueva))
    if not antes or not despues or despues[0][0] <= BASE[1] or (despues[0][0] - antes[-1][0]).days > ENTRE_UNA_Y_OTRA:
        return None
    return fmean(math.log(p) for _, p in despues[:DE_CADA_LADO]) - fmean(math.log(p) for _, p in antes[-DE_CADA_LADO:])


def saltos_de_relevo(ciudades: Iterable[Dias]) -> dict[str, float]:
    """Cuánto más o menos cuesta cada variedad que la que reemplazó, en logaritmo. Esa diferencia se descuenta; lo demás sí es precio.

    Se mide donde las dos se informaron el mismo día. Si casi no coincidieron, vale el cambio típico al pasar de una a otra, entre ciudades."""
    juntas, cambios = defaultdict(list), defaultdict(list)
    for dias in ciudades:
        for nueva, vieja in RELEVOS.items():
            juntas[nueva] += [math.log(hoy[nueva] / hoy[vieja]) for hoy in dias.values() if nueva in hoy and vieja in hoy]
            if (cambio := _cambio(dias, nueva)) is not None:
                cambios[nueva].append(cambio)
    return {nueva: median(juntas[nueva] if len(juntas[nueva]) >= COINCIDEN else x) for nueva, x in cambios.items()}


def releva(hoy: dict[str, float], relevos: dict[str, float]) -> dict[str, float]:
    """Los precios de un día con cada variedad nueva puesta en el lugar de la que reemplazó, si la anterior ya no está."""
    toman = {RELEVOS[n]: hoy[n] / math.exp(salto) for n, salto in relevos.items() if n in hoy and RELEVOS[n] not in hoy}
    return {**{v: p for v, p in hoy.items() if RELEVOS.get(v) not in toman}, **toman}
