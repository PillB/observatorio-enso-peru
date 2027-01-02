"""Una protesta corta la vía: ¿cuánto sube la comida fresca en la ciudad que queda detrás? Es la parte de E5 que faltaba; Lima se alimenta por muchos lados y ahí no se ve.

Uso, desde ``python/``::

    python -m enso.cadenas.efectos_ciudad DATOS             # qué tan chica es la subida que se vería, solo con cortes de otras campañas
    python -m enso.cadenas.efectos_ciudad DATOS SALIDA.json # la de verdad: gasta la pregunta, así que antes la acepta quien valida

**Cuenta el corte en otro departamento**, después de seis semanas sin ninguno en toda la ruta: el precio de una ciudad puede causar una protesta en ella, y no en otro lado.
Lo que esa ciudad manda a Lima queda fuera: con la vía cortada se le acumula, y eso la abarata.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import sys
from datetime import date
from pathlib import Path
from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

from . import efectos_cortes as cortes
from .efectos import HIPOTESIS, Hallazgo, Prueba, Rango, coincide, quieto, se_apoya_en_uno, todos
from .efectos_azar import reparto
from .efectos_enlaces import muestra
from .efectos_feriados import CUARENTENA, p_valor, rango
from .efectos_panel import calendario
from .efectos_ruta import CALLAO, LIMA, rutas
from .precio_quieto import VENTANA, quietas
from .pronostico_panel import DatosNoSirven, lunes_de, semana_de

ALIMENTOS = ("papa", "cebolla", "limon", "tomate", "zanahoria", "ajo", "arveja-verde", "camote", "choclo", "platano", "yuca", "zapallo")
#: Ciudades del SIEA fuera de Lima y el Callao. Iquitos no tiene carretera.
CIUDADES = ("01", "02", "03", "0302", "04", "05", "06", "0604", "0608", "08", "09", "10", "11", "12", "13", "14", "17", "18", "19", "20", "21", "2111", "22", "23", "24", "25")
#: Un departamento «manda» un alimento si de ahí sale esta parte o más de lo que llega a Lima.
MANDA = 0.05
#: Semanas sin ningún corte antes de uno que cuenta; ciudades sin corte con qué comparar; y cuántas veces las horas tarda, a lo más, una ruta que sirve de otra.
LIBRES, CON_QUE, OTRA = 6, 8, 1.5
#: La región: ciudades a menos de estos kilómetros, dos o más. Si todo el sur sube y por eso protesta, las vecinas con la vía abierta suben igual.
CERCA_KM, VECINAS = 400.0, 2
#: La misma cuenta contra las más cercanas, estén a lo que estén: casi todos los casos la tienen.
CERCANAS = 6
#: Menos que esto puede salir sin que el corte haga nada, si una subida de toda la región trae la protesta (ciudades inventadas, 1 de enero de 2027).
PISO = 2.0
SORTEOS = 999
OTRAS_MANERAS = ("todos los cortes", "Defensoría", "sin restar", "vecinas con la vía abierta", "las seis más cercanas")
Semanas = tuple[int, int]
DESPUES, ANTES = (0, 2), (-2, 0)
#: Lo de antes del corte: las dos últimas semanas contra las cuatro anteriores, y la última contra las dos anteriores.
PREVIAS = ("previas", "justo antes")
#: La misma cuenta, de otras maneras: qué semanas, contra cuáles y contra qué ciudades.
MANERAS: dict[str, dict] = {
    "cifra": {}, "previas": {"mide": (-2, 0), "contra": (-6, -2)}, "justo antes": {"mide": (-1, 0), "contra": (-3, -1)},
    **{f"semana {h}": {"mide": (h, h + 1)} for h in range(7)},
    "sin restar": {"resta": False}, "vecinas con la vía abierta": {"vecinas": True}, "las seis más cercanas": {"cercanas": CERCANAS}, "sin la última semana": {"contra": (-3, -1)}}

Caso = tuple[int, int]


class Ciudades(NamedTuple):
    nombres: tuple[str, ...]
    #: (semana, ciudad, alimento), en logaritmo. En blanco lo que esa ciudad manda y lo que nadie informó.
    precio: np.ndarray
    #: (ciudad, ciudad), en kilómetros, en línea recta.
    lejos: np.ndarray


class Vias(NamedTuple):
    """(semana, ciudad)."""

    corte: np.ndarray
    en_otro: np.ndarray
    sin_otra_ruta: np.ndarray

    def filas(self, cuales: np.ndarray) -> Vias:
        return Vias(*(x[cuales] for x in self))


def sin_quietas(x: Ciudades) -> Ciudades:
    """Sin las ciudades que repiten el precio de semanas atrás: en ellas, a dos semanas de un corte, «no subió» puede ser «nadie lo volvió a preguntar»."""
    return x._replace(precio=np.where(quietas(x.precio)[:, None], np.nan, x.precio))


# --- La cuenta -------------------------------------------------------------------------------------------------------------

def comienzos(corte: np.ndarray, cuenta: Optional[np.ndarray] = None) -> list[Caso]:
    """(semana, ciudad) en que empieza un corte tras ``LIBRES`` semanas sin ninguno. ``cuenta``: solo los de estos, que son parte de ``corte``."""
    return [(int(s), int(c)) for s, c in zip(*np.nonzero(corte if cuenta is None else cuenta)) if s >= LIBRES and s + DESPUES[1] <= len(corte) and not corte[s - LIBRES:s, c].any()]


def sin_corte(corte: np.ndarray, caso: Caso) -> np.ndarray:
    """Con quién se compara: las que no tienen corte ni en las dos semanas de antes ni en las dos que se miden."""
    s, c = caso
    sale = ~corte[s + ANTES[0]:s + DESPUES[1]].any(0)
    sale[c] = False
    return sale


def _media(x: np.ndarray) -> np.ndarray:
    """Promedio de las filas, sin lo que falta. En blanco si falta todo."""
    hay = np.isfinite(x)
    n = hay.sum(0)
    return np.where(n > 0, np.where(hay, x, 0).sum(0) / np.maximum(n, 1), np.nan)


def _en_sus_semanas(precio: np.ndarray, desde: int, hasta: int, c: int) -> np.ndarray:
    """(ciudad, alimento): el promedio de las semanas en que la ciudad ``c`` tiene precio. Si a ella le falta una, a las demás tampoco se les cuenta: un alza
    de todo el país esa semana se leería como suya."""
    x = precio[desde:hasta]
    return _media(np.where(np.isfinite(x[:, [c]]), x, np.nan))


def cambio(x: Ciudades, corte: np.ndarray, caso: Caso, mide: Semanas = DESPUES, contra: Semanas = ANTES, vecinas: bool = False, cercanas: Optional[int] = None, resta: bool = True) -> float:
    """Cuánto cambió el precio en esa ciudad menos cuánto cambió en las demás, alimento por alimento, y el promedio. En logaritmo; en blanco si no hay con quién."""
    s, c = caso
    if s + min(mide[0], contra[0]) < 0 or s + mide[1] > len(x.precio):
        return float("nan")
    paso = _en_sus_semanas(x.precio, s + mide[0], s + mide[1], c) - _en_sus_semanas(x.precio, s + contra[0], s + contra[1], c)
    otras = np.flatnonzero(sin_corte(corte, caso) & np.isfinite(paso).any(1))
    if len(otras) < CON_QUE:
        return float("nan")
    if vecinas and len(otras := otras[x.lejos[c, otras] <= CERCA_KM]) < VECINAS:
        return float("nan")
    otras = otras[np.argsort(x.lejos[c, otras], kind="stable")][:cercanas]
    return float(_media(paso[c] - (_media(paso[otras]) if resta else 0.0)))


def por_ciento(cambios: np.ndarray) -> float:
    return 100 * math.expm1(float(_media(np.asarray(cambios, float)))) if len(cambios) else float("nan")


def _de(x: Ciudades, corte: np.ndarray, casos: Sequence[Caso], **como) -> float:
    return por_ciento([cambio(x, corte, q, **como) for q in casos])


def todo(x: Ciudades, v: Vias, ajena: Sequence[Optional[int]], defensoria: Vias) -> dict[str, float]:
    """Cada medida, en %. La misma cuenta para los cortes de verdad y para los de otras campañas."""
    casos = comienzos(v.corte, v.en_otro)
    sin, con = ([q for q in casos if v.sin_otra_ruta[q] == falta] for falta in (True, False))
    return {k: _de(x, v.corte, casos, **como) for k, como in MANERAS.items()} | {
        "sin otra ruta": _de(x, v.corte, sin) - _de(x, v.corte, con),
        "todos los cortes": _de(x, v.corte, comienzos(v.corte)),
        "Defensoría": _de(x, defensoria.corte, comienzos(defensoria.corte, defensoria.en_otro)),
        "camino de otra": _de(x, v.corte, prestados(v, ajena))}


def prestados(v: Vias, ajena: Sequence[Optional[int]]) -> list[Caso]:
    """Lo que no debe moverse: los comienzos de otra ciudad que no comparte camino, en semanas en que la propia está libre."""
    de: dict[int, list[int]] = {}
    for s, c in comienzos(v.corte, v.en_otro):
        de.setdefault(c, []).append(s)
    return [(s, c) for c, otra in enumerate(ajena) if otra is not None for s in de.get(otra, []) if not v.corte[s - LIBRES:s + DESPUES[1], c].any()]


# --- El azar y las pruebas -------------------------------------------------------------------------------------------------

def episodios_de(casos: Sequence[Caso], separa: int = 4) -> list[int]:
    """De cada comienzo, en qué episodio cae: los separados por ``separa`` semanas o menos son uno solo."""
    semanas = sorted({s for s, _ in casos})
    numero, sale = 0, {}
    for anterior, s in zip([semanas[0], *semanas] if semanas else [], semanas):
        numero += s - anterior > separa
        sale[s] = numero
    return [sale[s] for s, _ in casos]


def _otra_vez(de_cada: np.ndarray, grupo: np.ndarray, veces: int = 2000) -> np.ndarray:
    """Se vuelven a sacar episodios enteros: los comienzos de un mismo paro no son casos distintos."""
    cuales = np.unique(grupo)
    suma, n = (np.array([f(de_cada[grupo == g]) for g in cuales], float) for f in (np.sum, len))
    saca = np.random.default_rng(1).integers(0, len(cuales), (veces, len(cuales)))
    return 100 * np.expm1(suma[saca].sum(1) / n[saca].sum(1))


class Medido(NamedTuple):
    hallazgo: Hallazgo
    sin_otra_ruta: Rango
    sin_la_ultima: Rango
    #: Con cada episodio pesando igual: un paro nacional deja atrás a muchas ciudades, y es un caso.
    por_episodio: float
    previas: dict[str, Rango]
    casos: tuple[Caso, ...]
    episodio: tuple[int, ...]


def _sin_uno(de_cada: np.ndarray, casos: Sequence[Caso], grupo: np.ndarray, anio: np.ndarray, nombres: Sequence[str]) -> dict[str, float]:
    marcas = {"episodio": grupo + 1, "año": anio, "ciudad": np.array([nombres[c] for _, c in casos])}
    return {f"{k} {g}": por_ciento(de_cada[m != g]) for k, m in marcas.items() for g in np.unique(m)}


def _dice(r: Rango) -> str:
    return f"{r.valor:.1f} % ({r.li95:.1f} a {r.ls95:.1f})"


def _centrados(medidas: Mapping[str, float], falsos: Mapping[str, np.ndarray]) -> dict[str, Rango]:
    """Contra el centro del azar y no contra cero: las protestas pueden caer siempre en los mismos meses."""
    return {k: rango(v - float(falsos[k].mean()), falsos[k] - falsos[k].mean(), np.full(1, v - float(falsos[k].mean()))) for k, v in medidas.items()}


def _pruebas(m: Medido, comienzos_: int) -> tuple[Prueba, ...]:
    h, valor, extremos = m.hallazgo, m.hallazgo.cifra.valor, sorted(m.hallazgo.sin_uno.values())
    control = h.placebos["camino de otra"]
    return (
        Prueba("E1", f"{h.episodios} episodios separados por más de 4 semanas; {comienzos_} comienzos", h.episodios >= 8),
        Prueba("E2", "antes del corte: " + "; ".join(f"{k} {_dice(r)}" for k, r in m.previas.items()), todos([quieto(r, valor) for r in m.previas.values()])),
        Prueba("E3", f"cortes en el camino de otra ciudad: {_dice(control)}", quieto(control, valor)),
        Prueba("E4", f"con los cortes de otras campañas sale algo así {100 * h.p_azar:.1f} de cada 100 veces; corregido por {HIPOTESIS} preguntas", h.p_azar * HIPOTESIS < 0.05),
        Prueba("E5", f"sin cada episodio, año y ciudad queda entre {extremos[0]:.1f} y {extremos[-1]:.1f}; con cada episodio pesando igual, {m.por_episodio:.1f}",
               not se_apoya_en_uno(valor, h.sin_uno) and m.por_episodio / valor >= 0.5),
        Prueba("E6", "; ".join(f"{k}: {_dice(r)}" for k, r in h.otros.items()), todos([coincide(r, valor) for r in h.otros.values()])),
        Prueba("E7", f"{PISO:.0f} % o más", valor >= PISO))


def mide(x: Ciudades, v: Vias, ajena: Sequence[Optional[int]], defensoria: Vias, primera: int, falsos: Mapping[str, np.ndarray]) -> Medido:
    """La de verdad, con sus pruebas. ``falsos``: lo mismo con los cortes de otras campañas (``sorteo``)."""
    hay = {q: d for q in comienzos(v.corte, v.en_otro) if np.isfinite(d := cambio(x, v.corte, q))}
    casos, de_cada = [*hay], np.array([*hay.values()])
    grupo, medidas, centro = np.array(episodios_de(casos)), todo(x, v, ajena, defensoria), float(falsos["cifra"].mean())
    sale, n = _centrados(medidas, falsos), int(grupo.max()) + 1
    cifra = rango(sale["cifra"].valor, falsos["cifra"] - centro, _otra_vez(de_cada, grupo) - centro)
    sin = _sin_uno(de_cada, casos, grupo, np.array([lunes_de(primera + s).year for s, _ in casos]), x.nombres)
    iguales = por_ciento(np.array([de_cada[grupo == g].mean() for g in range(n)])) - centro
    h = Hallazgo(cifra, {k: sale[f"semana {k}"] for k in range(7)}, sale["previas"], float("nan"), p_valor(medidas["cifra"], falsos["cifra"]), (), n,
                 {k: z - centro for k, z in sin.items()}, {k: sale[k] for k in OTRAS_MANERAS}, {"camino de otra": sale["camino de otra"]})
    # Si un paro avisado hace comprar antes, falla «justo antes» con razón: la cifra sin esa semana va al lado, y no decide.
    m = Medido(h, sale["sin otra ruta"], sale["sin la última semana"], iguales, {k: sale[k] for k in PREVIAS}, tuple(casos), tuple(grupo.tolist()))
    return m._replace(hallazgo=h._replace(pruebas=_pruebas(m, len(casos))))


def _antes_no_se_opone(m: Medido) -> bool:
    """El corte fue en otro departamento. Por eso, si las semanas de antes no alcanzan a decir nada, basta con que lo que se ve sea menos de la mitad y su rango incluya el cero."""
    return all(abs(r.valor) < m.hallazgo.cifra.valor / 2 and r.li95 <= 0 <= r.ls95 for r in m.previas.values())


def palabra(m: Medido, pasa_2026: Optional[bool]) -> str:
    """La regla que aceptaron Métodos y Validación antes de abrir. ``nada``: se ve algo, pero no va a la pantalla."""
    pasa = {p.id: p.pasa for p in m.hallazgo.pruebas}
    if not (m.hallazgo.cifra.li95 > 0 and pasa["E4"] and pasa["E7"]):
        return "no-se-ve"
    if not all(pasa[k] for k in ("E1", "E3", "E5", "E6")):
        return "nada"
    return {True: "efecto" if pasa_2026 else "asociacion", None: "asociacion" if _antes_no_se_opone(m) else "nada", False: "nada"}[pasa["E2"]]


def ancho_de_un_anio(t: Todo, casos: Sequence[Caso]) -> float:
    """Medio rango de 95 % que tendría la cifra con tan pocos casos como ``casos``, puestos en cualquier semana de los otros años. Dice si 2026 puede contestar."""
    base, sale = min(s for s, _ in casos) - LIBRES, []
    for corre in range(len(t.ciudades.precio) - max(s for s, _ in casos) + base - DESPUES[1]):
        corte = np.zeros(t.ciudades.precio.shape[:2], bool)
        puestos = [(s - base + corre, c) for s, c in casos]
        corte[tuple(np.array(puestos).T)] = True
        sale.append(por_ciento([cambio(t.ciudades, corte, q) for q in puestos]))
    return 1.96 * float(np.nanstd(sale))


# --- El caso que la regla deja fuera -----------------------------------------------------------------------------------------

#: El bloqueo del sur: la regla pide seis semanas libres, y un corte corto de noviembre lo dejó fuera entero. Enero de 2023 contra octubre de 2022.
BLOQUEO = date(2022, 12, 5), date(2023, 1, 29)
OCTUBRE, ENERO = ((10, 3), (10, 31)), ((1, 9), (1, 23))
#: Semanas con corte para contar como bloqueada; y alimentos con precio sin los cuales una ciudad no se compara.
BLOQUEADA, CON_ALIMENTOS = 5, 7
#: Las ocho que firmó Validación: Chachapoyas, Cajamarca, Chota, Jaén, Huancayo, Trujillo, Chiclayo y Cerro de Pasco. Solo la última no tuvo ningún corte; las otras, una semana.
#: Chota y Jaén salen solas de la cuenta, porque repiten precios. Una sola regla para todas las ciudades, aunque sin ellas Puerto Maldonado pase de 35 a 37 %.
DEL_NORTE_Y_EL_CENTRO = ("01", "06", "0604", "0608", "12", "13", "14", "19")


class EnElCaso(NamedTuple):
    """De una ciudad: % que subió de más, cuántos alimentos subieron, de cuántos, y lo mismo en los otros años."""

    sube: float
    suben: int
    de: int
    sin_el_mayor: float
    otros_anios: dict[int, float]


def _de_octubre_a_enero(x: Ciudades, primera: int, anio: int, contra: Sequence[int]) -> np.ndarray:
    """(ciudad, alimento): cuánto cambió de octubre a enero de ``anio``, menos lo que cambió en las ciudades ``contra``."""
    def media(a: int, tramo: tuple[tuple[int, int], tuple[int, int]]) -> np.ndarray:
        desde, hasta = (semana_de(date(a, *d)) - primera for d in tramo)
        return _media(x.precio[desde:hasta + 1])

    cambia = media(anio, ENERO) - media(anio - 1, OCTUBRE)
    return cambia - _media(cambia[[*contra]])


class Bloqueadas(NamedTuple):
    informan: dict[str, EnElCaso]
    #: Las que casi no dieron precio en enero.
    callaron: list[str]
    #: Las que lo dieron, pero en el año de antes lo repetían: con ellas no se sabe si subió.
    quietas: list[str]


def _sirve(cambia: np.ndarray) -> np.ndarray:
    """Por ciudad: si tiene precio de bastantes alimentos en los dos tramos."""
    return np.isfinite(cambia).sum(-1) >= CON_ALIMENTOS


def _en_el_caso(por_anio: Mapping[int, np.ndarray], c: int) -> EnElCaso:
    z = np.sort(por_anio[2023][c][np.isfinite(por_anio[2023][c])])
    return EnElCaso(por_ciento(z), int((z > 0).sum()), len(z), por_ciento(z[:-1]), {a: por_ciento(x[c]) for a, x in por_anio.items() if a != 2023 and _sirve(x[c])})


def caso_del_sur(x: Ciudades, corte: np.ndarray, primera: int, contra: Sequence[str] = DEL_NORTE_Y_EL_CENTRO, anios: Sequence[int] = (2020, 2021, 2022, 2024, 2025)) -> Bloqueadas:
    """Cada ciudad bloqueada, también las que no subieron. Es un caso y no un promedio: no tiene rango."""
    desde, hasta = (semana_de(d) - primera for d in BLOQUEO)
    # Con el año de antes del bloqueo, para que lo que pasó en él no decida a quién se escucha.
    repiten = quietas(x.precio[desde - VENTANA:desde])
    norte = [c for c in map(x.nombres.index, contra) if not repiten[c]]
    por_anio = {a: _de_octubre_a_enero(x, primera, a, norte) for a in (2023, *anios)}
    bloqueadas = np.flatnonzero(corte[desde:hasta + 1].sum(0) >= BLOQUEADA)
    informo = _sirve(por_anio[2023])

    def nombres(cuales: np.ndarray) -> list[str]:
        return [x.nombres[c] for c in bloqueadas if cuales[c]]

    return Bloqueadas({x.nombres[c]: _en_el_caso(por_anio, c) for c in bloqueadas if (informo & ~repiten)[c]}, nombres(~informo), nombres(informo & repiten))


# --- De los archivos a la cuenta -------------------------------------------------------------------------------------------

def capital(ciudad: str) -> str:
    """Su provincia. Las que se llaman como un departamento son su capital."""
    return ciudad if len(ciudad) == 4 else f"{ciudad}01"


def _salen(datos: Path, desde: str, hasta: str) -> dict[str, dict[str, float]]:
    """Alimento → departamento → toneladas que llegaron a Lima. El archivo trae lo mismo por provincia: se suma un solo nivel."""
    suma: dict[str, dict[str, float]] = {f"origen.{a}": {} for a in ALIMENTOS}
    with gzip.open(datos / "siea-origen.csv.gz", "rt", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if x["serie"] in suma and len(d := x["lugar"]) == 2 and desde <= x["fecha"] < hasta:
                de = suma[x["serie"]]
                de[d] = de.get(d, 0.0) + float(x["valor"])
    return {k.removeprefix("origen."): v for k, v in suma.items()}


def lo_que_manda(datos: Path, desde: str = "2019", hasta: str = "2026") -> set[tuple[str, str]]:
    """(alimento, departamento) de los que sale ``MANDA`` o más de lo que llega a Lima."""
    suma = _salen(datos, desde, hasta)
    faltan = [k for k, v in suma.items() if not v]
    if faltan:
        raise DatosNoSirven(f"siea-origen.csv.gz no trae de dónde sale {faltan}: revise si cambiaron los nombres")
    return {(a, d) for a, de in suma.items() for d, v in de.items() if v >= MANDA * sum(de.values())}


def _por_dia(datos: Path, desde: date, hasta: date) -> dict[tuple[int, int, int], dict[str, tuple[str, float]]]:
    """(semana, ciudad, alimento) → día → lo último que se publicó de ese día."""
    ciudad, alimento = {c: n for n, c in enumerate(CIUDADES)}, {f"precio-consumidor.{a}": n for n, a in enumerate(ALIMENTOS)}
    sale: dict[tuple[int, int, int], dict[str, tuple[str, float]]] = {}
    with gzip.open(datos / "siea-precio-ciudad.csv.gz", "rt", encoding="utf-8", newline="") as f:
        for serie, lugar, dia, valor, publicado in csv.reader(f):
            if serie in alimento and lugar in ciudad and desde.isoformat() <= dia < hasta.isoformat():
                de = sale.setdefault((semana_de(date.fromisoformat(dia)) - semana_de(desde), ciudad[lugar], alimento[serie]), {})
                de[dia] = max(de.get(dia, ("", 0.0)), (publicado, float(valor)))
    return sale


def precios(datos: Path, primera: int, semanas: int) -> np.ndarray:
    """(semana, ciudad, alimento): el promedio del logaritmo de sus días. En blanco lo que la ciudad manda y la cuarentena de 2020."""
    sale = np.full((semanas, len(CIUDADES), len(ALIMENTOS)), np.nan)
    for donde, dias in _por_dia(datos, lunes_de(primera), lunes_de(primera + semanas)).items():
        sale[donde] = np.mean([math.log(v) for _, v in dias.values() if v > 0] or [np.nan])
    for alimento, departamento in lo_que_manda(datos):
        sale[:, [c[:2] == departamento for c in CIUDADES], ALIMENTOS.index(alimento)] = np.nan
    sale[max(semana_de(CUARENTENA[0]) - primera, 0):max(semana_de(CUARENTENA[1]) + 1 - primera, 0)] = np.nan
    vacias = [a for n, a in enumerate(ALIMENTOS) if not np.isfinite(sale[:, :, n]).any()]
    if vacias:
        raise DatosNoSirven(f"siea-precio-ciudad.csv.gz no trae {vacias} en ninguna ciudad: revise si la fuente les cambió el nombre")
    return sale


def distancias(datos: Path) -> np.ndarray:
    """Kilómetros en línea recta entre ciudades, desde donde empieza la ruta de cada una."""
    with gzip.open(datos / "rutas-a-lima.json.gz", "rt", encoding="utf-8") as f:
        lineas = json.load(f)
    lon, lat = np.radians(np.array([lineas[f"{capital(c)}-1"][0] for c in CIUDADES])).T
    return 6371 * np.hypot((lon[:, None] - lon) * np.cos((lat[:, None] + lat) / 2), lat[:, None] - lat)


def _segunda(datos: Path) -> dict[str, tuple[frozenset[cortes.Paso], float]]:
    """Origen → los pasos de su segunda ruta y sus horas."""
    pasos: dict[str, set[cortes.Paso]] = {}
    horas: dict[str, float] = {}
    with open(datos / "rutas-a-lima.csv", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if x["ruta"] == "2":
                pasos.setdefault(x["origen"], set()).update((x["provincia"], v) for v in x["vias"].split())
                horas[x["origen"]] = float(x["horas"])
    return {k: (frozenset(v), horas[k]) for k, v in pasos.items()}


def _fuera_de_lima(pasos: frozenset[cortes.Paso], departamento: str = "") -> frozenset[cortes.Paso]:
    return frozenset(p for p in pasos if p[0] != LIMA and p[0][:2] != departamento)


def vias(datos: Path, primera: int, semanas: int, causa: str = "protesta") -> Vias:
    """Los cortes de Provías en la ruta de cada ciudad, y si le quedaba otra: que tarde hasta ``OTRA`` veces lo mismo y no esté cortada esa semana ni la siguiente."""
    def hay(suyos: Sequence[frozenset[cortes.Paso]]) -> np.ndarray:
        return cortes.por_causa(datos, causa, suyos, primera, semanas) > 0

    usual, otra = cortes.pasos(datos), _segunda(datos)
    sirve = np.array([capital(c) in otra and otra[capital(c)][1] <= OTRA * rutas(datos)[capital(c)][1] for c in CIUDADES])
    tambien = hay([_fuera_de_lima(otra[capital(c)][0]) if capital(c) in otra else frozenset() for c in CIUDADES])
    tambien = tambien | np.vstack([tambien[1:], tambien[-1:]])
    return Vias(hay([_fuera_de_lima(usual[capital(c)]) for c in CIUDADES]), hay([_fuera_de_lima(usual[capital(c)], c[:2]) for c in CIUDADES]), ~sirve | tambien)


def _provincias(datos: Path, ciudad: str) -> set[str]:
    return {*rutas(datos)[capital(ciudad)][0], capital(ciudad)} - {LIMA, CALLAO}


def defensoria(datos: Path, primera: int, semanas: int) -> Vias:
    """Dos días o más de bloqueo esa semana en una provincia de la ruta. Solo dice la provincia."""
    dias = cortes._dias_bloqueados(datos)

    def hay(c: str, sin: str) -> list[bool]:
        suyas = {p for p in _provincias(datos, c) if p[:2] != sin}
        return [any(dias.get((primera + s, p), 0) >= cortes.DIAS for p in suyas) for s in range(semanas)]

    en_todas, en_otro = (np.array([hay(c, c[:2] if fuera else "") for c in CIUDADES]).T for fuera in (False, True))
    return Vias(en_todas, en_otro, np.zeros_like(en_todas))


def ajenas(datos: Path) -> list[Optional[int]]:
    """Por ciudad, otra con la que no comparte ninguna provincia del camino y que queda a horas parecidas."""
    suyas, horas = [_provincias(datos, c) for c in CIUDADES], [rutas(datos)[capital(c)][1] for c in CIUDADES]
    sale: list[Optional[int]] = []
    for c, mias in enumerate(suyas):
        otras = [(abs(horas[o] - horas[c]), o) for o, de in enumerate(suyas) if not mias & de]
        sale.append(min(otras)[1] if otras else None)
    return sale


class Todo(NamedTuple):
    """Lo que hace falta para la cuenta. Las vías traen más años que los precios: prestan sus cortes al azar."""

    ciudades: Ciudades
    ajena: list[Optional[int]]
    historia: Vias
    de_defensoria: Vias
    primera: int
    desde: int

    def suyas(self) -> tuple[Vias, Vias]:
        filas = np.arange(self.desde, self.desde + len(self.ciudades.precio))
        return self.historia.filas(filas), self.de_defensoria.filas(filas)


def junta(datos: Path, causa: str = "protesta") -> Todo:
    m, primera = muestra(), semana_de(cortes.DESDE)
    largo = semana_de(cortes.HASTA) + 1 - primera
    return Todo(Ciudades(CIUDADES, precios(datos, m.primera, m.semanas), distancias(datos)), ajenas(datos), vias(datos, primera, largo, causa), defensoria(datos, primera, largo), m.primera, m.primera - primera)


def sorteo(t: Todo, semilla: int, veces: int = SORTEOS) -> dict[str, np.ndarray]:
    """Cada medida con los cortes de otras campañas, enteras y con su mapa. Ninguna campaña queda en su lugar: nada de esto mira lo que pasó de verdad."""
    rng, campania = np.random.default_rng(semilla), calendario(t.primera - t.desde, len(t.historia.corte)).campania
    filas = (reparto(campania, t.desde, t.desde + len(t.ciudades.precio), rng) for _ in range(veces))
    cada = [todo(t.ciudades, t.historia.filas(f), t.ajena, t.de_defensoria.filas(f)) for f in filas]
    return {k: np.array([c[k] for c in cada]) for k in cada[0]}


def main(argv: Sequence[str]) -> int:
    todas = junta(Path(argv[0]))
    t = todas._replace(ciudades=sin_quietas(todas.ciudades))
    falsos = sorteo(t, 1)
    for k, v in falsos.items():
        print(f"{k}: al azar {v.mean():+.1f} %, entre {np.quantile(v, 0.025):+.1f} y {np.quantile(v, 0.975):+.1f}; se vería desde {2.8 * v.std():.1f} %")
    if len(argv) > 1:
        m = mide(t.ciudades, t.suyas()[0], t.ajena, t.suyas()[1], t.primera, falsos)
        Path(argv[1]).write_text(json.dumps({**m.hallazgo._asdict(), "sin_otra_ruta": m.sin_otra_ruta, "sin_la_ultima": m.sin_la_ultima, "casos": m.casos,
                                             "ciudades": int(np.isfinite(t.ciudades.precio).any((0, 2)).sum()), "bloqueo_del_sur": caso_del_sur(todas.ciudades, t.suyas()[0].corte, t.primera)._asdict()}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
