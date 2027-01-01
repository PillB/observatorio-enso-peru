"""La lluvia y la temperatura de las últimas semanas, para la ronda que corre sola cada tres horas: ``lee_clima``.

La estimación de cada provincia es una suma con pesos. Los pesos se aprendieron una vez, con la historia entera (``cultivos_receta``), y aquí solo se usan:
quien corre la ronda baja unas cinco semanas de dos fuentes de la NASA y de los aeropuertos, no ocho años.

Tres reglas:

* **Solo salen semanas con sus siete días.** Con tres días la temperatura falla 0,4 a 0,8 °C en la costa, y una lluvia de tres días no se compara con las de siete.
* **Una fuente rota lanza ``Falla``**, con su nombre, su campo y su día. Nunca una respuesta corta sin decirlo, ni un cero donde no hubo informe.
* **Un día que falta hace poco detiene la lectura; uno que la NASA nunca completó deja su semana en blanco** y la ronda sigue: nadie tiene que venir a destrabarla.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
from contextlib import contextmanager
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterator, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from enso.cadenas import cultivos_aeropuertos as aero
from enso.cadenas import cultivos_nasa as nasa
from enso.cadenas import cultivos_version
from enso.cadenas.cultivos_rejilla import tramos
from enso.cadenas.cultivos_temperatura import armonicos
from enso.cadenas.datos_base import Fila, lunes
from enso.tablero.alimentos_refresco import _por_codigo as por_codigo
from enso.tablero.alimentos_refresco import Falla
from enso.tablero.pro_red import FuenteError, pide

FIJOS = Path(__file__).resolve().parents[1] / "data" / "cadenas"
RECETA, INICIO = "clima-receta.json", "clima-inicio.csv.gz"
DIA, SEMANA = timedelta(days=1), timedelta(weeks=1)
#: Lo que se vuelve a leer siempre: la NASA corrige semanas enteras (el 17 de agosto de 2026 rehízo la lluvia desde el 1 de julio).
VIVAS = 5 * SEMANA
#: Un día que falta y ya tiene esta edad no va a llegar. A la lluvia no le falta ninguno desde 1998; al modelo de temperatura, todo 2023.
NO_LLEGA = 14 * DIA
#: De 23. Desde 2012 ninguna semana tuvo menos de 15. Con la mitad, la estimación sería casi solo lo normal del mes.
AEROPUERTOS = 12
#: El día con menos lluvia en todo el Perú desde 1998 tuvo 5,6 mm en alguna celda. Un día sin 1 mm en ninguna no es un día seco: es un archivo vacío.
ALGO_LLUEVE = 1.0
Celdas = Mapping[str, float]
"""«lat,lon» → peso."""
Lectura = dict[str, Iterator[Fila]]
Lee = Callable[[str], Optional[bytes]]


class Origen(NamedTuple):
    nombre: str
    zarr: str
    unidad: str
    entre: tuple[float, float]
    """Lo que puede valer una celda del Perú."""
    tarda: int
    """Días que pasan hasta que sale un día."""
    caida: int
    """Con más días de atraso que estos, está caída. En 2026 la temperatura llegó a tardar 11."""


IMERG = Origen("NASA IMERG", "imerg/spatial/power_imerg_daily_spatial_utc.zarr", "mm/day", (0.0, 1500.0), 2, 4)
GEOSIT = Origen("NASA GEOS-IT", "geosit/spatial/power_geosit_daily_spatial_lst.zarr", "C", (-40.0, 55.0), 3, 6)
LLUVIA, VARIABLE = "IMERG_PRECTOT", {"maxima": "T2M_MAX", "minima": "T2M_MIN"}


class Dias(NamedTuple):
    dias: np.ndarray
    valores: np.ndarray
    """Una fila por día y una columna por celda pedida."""


# --- Los pedidos y sus fallas -------------------------------------------------------------------------------------------------

def _falla(causa: str, fuente: str, campo: str, dia: object, que: str) -> Falla:
    return Falla(causa, f"{fuente}, {campo}, {dia}: {que}")


@contextmanager
def _con_nombre(fuente: str, campo: str, hoy: date) -> Iterator[None]:
    """Cualquier error de la fuente sale con su nombre, su campo y el día en que se pidió."""
    try:
        yield
    except FuenteError as e:
        raise _falla(por_codigo(e.estado or 0), fuente, campo, hoy, str(e)) from e
    except FileNotFoundError as e:
        raise _falla("direccion", fuente, campo, hoy, str(e)) from e
    except (LookupError, ValueError, TypeError) as e:
        raise _falla("forma", fuente, campo, hoy, f"{type(e).__name__}: {e}") from e


def _nasa(cliente) -> Lee:
    """Lo que no existe es ``None``: así dice la NASA que ese día todavía no está."""
    def trae(ruta: str) -> Optional[bytes]:
        try:
            return pide(cliente, nasa.DEPOSITO + ruta)
        except FuenteError as e:
            if e.estado == 404:
                return None
            raise
    return trae


# --- Los días de una fuente de la NASA --------------------------------------------------------------------------------------

def _sitio(r: nasa.Recorte, celdas: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
    donde = {f"{a:.3f},{o:.3f}": (i, j) for i, a in enumerate(r.lat) for j, o in enumerate(r.lon)}
    if fuera := [c for c in celdas if c not in donde]:
        raise ValueError(f"la rejilla cambió: ya no tiene la celda {fuera[0]}")
    return tuple(np.array([donde[c] for c in celdas]).T)


def _al_dia(f: Origen, campo: str, dias: list[date], desde: date, hoy: date) -> None:
    """Que llegue hasta hace poco, y que no falte un día que todavía puede llegar."""
    if not dias or (hoy - dias[-1]).days > f.caida:
        raise _falla("caida", f.nombre, campo, dias[-1] if dias else "ningún día", f"es lo último que trae; lo usual es que tarde {f.tarda} días")
    primero, hay = max(desde, hoy - NO_LLEGA), set(dias)
    if huecos := [d for k in range((dias[-1] - primero).days) if (d := primero + k * DIA) not in hay]:
        raise _falla("caida", f.nombre, campo, huecos[0], "falta ese día y sí están los que siguen")


def _creibles(f: Origen, campo: str, r: nasa.Recorte) -> None:
    for k, dia in enumerate(r.dias):
        x = r.valores[k][np.isfinite(r.valores[k])]
        if x.min() < f.entre[0] or x.max() > f.entre[1]:
            raise _falla("retenida", f.nombre, campo, dia, f"va de {x.min():.4g} a {x.max():.4g} {f.unidad}")
        if f is IMERG and x.max() < ALGO_LLUEVE:
            raise _falla("retenida", f.nombre, campo, dia, f"ni una celda del Perú pasa de {x.max():.4g} mm")
        if k and np.array_equal(r.valores[k], r.valores[k - 1], equal_nan=True):
            raise _falla("retenida", f.nombre, campo, dia, "es copia exacta del día anterior")


def lee_dias(trae: Lee, f: Origen, campo: str, celdas: Sequence[str], desde: date, hoy: date) -> Dias:
    """Los días con dato en todas las celdas pedidas. El de hoy va a medias y no se pide."""
    with _con_nombre(f.nombre, campo, hoy):
        r = nasa.recorta(f.zarr, campo, desde.isoformat(), (hoy - DIA).isoformat(), trae, unidad=f.unidad)
        i, j = _sitio(r, celdas)
    x = r.valores[:, i, j]
    hay = np.isfinite(x).all(axis=1)
    _al_dia(f, campo, [d.item() for d in r.dias[hay]], desde, hoy)
    _creibles(f, campo, r)
    return Dias(r.dias[hay], x[hay])


# --- De días a provincias ---------------------------------------------------------------------------------------------------

def _filas(series: Mapping[tuple[str, str], np.ndarray], semanas: np.ndarray, tarda: int, hoy: date) -> Iterator[Fila]:
    """``publicado`` es lo que suele tardar. Si la fuente se atrasó, la ronda le pone el día en que llegó de verdad."""
    for (serie, lugar), valores in series.items():
        for s, v in zip(semanas, valores, strict=True):
            dia = s.item()
            yield Fila(serie, lugar, dia, round(float(v), 1), min(hoy, dia + (6 + tarda) * DIA))


def _suma(celdas: Celdas, orden: Mapping[str, int], x: np.ndarray) -> np.ndarray:
    return x[:, [orden[c] for c in celdas]] @ np.array(list(celdas.values()))


def _enteras(d: Dias, *, media: bool) -> tuple[np.ndarray, np.ndarray]:
    semanas, cuantos, x = tramos(d.dias, d.valores, media=media)
    return semanas[cuantos == 7], x[cuantos == 7]


def _todas(recetas: Mapping[str, Mapping[str, Celdas]]) -> list[str]:
    return sorted({c for lugares in recetas.values() for celdas in lugares.values() for c in celdas})


def _lluvia(cliente, receta: dict, desde: date, hoy: date) -> Iterator[Fila]:
    celdas = _todas(receta["lluvia"])
    semanas, x = _enteras(lee_dias(_nasa(cliente), IMERG, LLUVIA, celdas, desde, hoy), media=False)
    orden = {c: k for k, c in enumerate(celdas)}
    return _filas({(s, p): _suma(suyas, orden, x) for s, lugares in receta["lluvia"].items() for p, suyas in lugares.items()}, semanas, IMERG.tarda, hoy)


def _anuarios(cliente, anios: Sequence[int], hoy: date) -> list[str]:
    textos = []
    for a in anios:
        with _con_nombre("Aeropuertos (Iowa)", str(a), hoy):
            texto = pide(cliente, aero.URL.format(a)).decode("utf-8")
            if faltan := {"station", "day", *aero.COLUMNA.values()} - set(next(csv.reader(io.StringIO(texto)), [])):
                raise ValueError(f"no trae {', '.join(sorted(faltan))}")
        textos.append(texto)
    return textos


def _aeropuertos(textos: Sequence[str], semanas: np.ndarray, cual: str, curvas: Mapping[str, Sequence[float]], hoy: date) -> np.ndarray:
    """Cuánto se aparta cada aeropuerto de lo normal de esa semana. El que no informó cuenta como normal, si los demás alcanzan."""
    campo = aero.COLUMNA[cual]
    with _con_nombre("Aeropuertos (Iowa)", campo, hoy):
        x = aero.por_semana(textos, semanas, cual)
    for s, n in zip(semanas, np.isfinite(x).sum(axis=1), strict=True):
        if n < AEROPUERTOS:
            raise _falla("caida", "Aeropuertos (Iowa)", campo, s, f"esa semana informaron {n} de {len(aero.ESTACIONES)}")
    return np.nan_to_num(x - armonicos(semanas) @ np.array([curvas[e] for e in aero.ESTACIONES]).T)


def _estima(r: Mapping, semanas: np.ndarray, aeropuertos: np.ndarray, orden: Mapping[str, int], modelo: np.ndarray) -> np.ndarray:
    pesos = np.array([r["aeropuertos"].get(e, 0.0) for e in aero.ESTACIONES])
    return armonicos(semanas) @ np.array(r["curva"]) + aeropuertos @ pesos + _suma(r["celdas"], orden, modelo)


def _temperatura(cliente, receta: dict, desde: date, hoy: date) -> Iterator[Fila]:
    textos, trae = _anuarios(cliente, range(desde.year, hoy.year + 1), hoy), _nasa(cliente)
    for cual, campo in VARIABLE.items():
        recetas = {s: lugares for s, lugares in receta["temperatura"].items() if s.split(".")[1] == cual}
        celdas = _todas({s: {p: r["celdas"] for p, r in lugares.items()} for s, lugares in recetas.items()})
        semanas, x = _enteras(lee_dias(trae, GEOSIT, campo, celdas, desde, hoy), media=True)
        cerca, orden = _aeropuertos(textos, semanas, cual, receta["aeropuertos"][cual], hoy), {c: k for k, c in enumerate(celdas)}
        yield from _filas({(s, p): _estima(r, semanas, cerca, orden, x) for s, lugares in recetas.items() for p, r in lugares.items()}, semanas, GEOSIT.tarda, hoy)


# --- Lo que llama la ronda --------------------------------------------------------------------------------------------------

def archivo(serie: str) -> str:
    """A qué archivo va una serie: las de un alimento, aparte de las de toda la tierra de cultivo."""
    que, _, fuente = serie.split(".")
    base = {"lluvia": "clima-lluvia-imerg", "temperatura": "clima-temperatura-estimada"}[que]
    return f"{base}-alimento" if "-" in fuente else base


@lru_cache(maxsize=1)
def _receta(ruta: Path) -> dict:
    return json.loads(ruta.read_text("utf-8"))


def lee_inicio(ruta: Path) -> Iterator[Fila]:
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            yield Fila(x["serie"], x["lugar"], date.fromisoformat(x["fecha"]), float(x["valor"]), date.fromisoformat(x["publicado"]))


def _entrega(que: str, lee: Callable[..., Iterator[Fila]], cliente, desde: date, hoy: date, fijos: Path) -> Lectura:
    """Las semanas viejas salen del archivo de inicio, que viene con el código; las demás, de la red."""
    receta, guardadas = _receta(fijos / RECETA), list(lee_inicio(fijos / INICIO))
    pedida = lunes(desde + 6 * DIA)
    vivas = max(pedida, min(max(f.fecha for f in guardadas) + SEMANA, lunes(hoy) - VIVAS))
    filas = [f for f in guardadas if pedida <= f.fecha < vivas] + list(lee(cliente, receta, vivas, hoy))
    return {a: iter([f for f in filas if archivo(f.serie) == a]) for a in sorted({archivo(s) for s in receta[que]})}


def lee_lluvia(cliente, desde: date, hoy: date, fijos: Path = FIJOS) -> Lectura:
    return _entrega("lluvia", _lluvia, cliente, desde, hoy, fijos)


def lee_temperatura(cliente, desde: date, hoy: date, fijos: Path = FIJOS) -> Lectura:
    return _entrega("temperatura", _temperatura, cliente, desde, hoy, fijos)


def lee_clima(cliente, desde: date, hoy: date) -> Lectura:
    """Archivo → filas desde ``desde``. Si una fuente falla no sale ninguna: para que la otra siga, la ronda puede llamar a las dos por separado."""
    return {**lee_lluvia(cliente, desde, hoy), **lee_temperatura(cliente, desde, hoy)}


def marca(cliente, hoy: date, que: str) -> str:
    """Hasta qué día hay archivo, sin bajarlo. Sirve para no leer cinco semanas cuando no hay un día nuevo. La de la lluvia dice además de qué versión es el satélite, y se
    detiene si no es la de la historia: la temperatura trae su propia corrección."""
    f, campo, primero, trozo = {"lluvia": (IMERG, LLUVIA, date(1998, 1, 1), ".0.0"), "temperatura": (GEOSIT, "T2M_MIN", date(2019, 12, 31), ".0.0")}[que]
    for k in range(1, 31):
        dia = hoy - k * DIA
        r = cliente.head(f"{nasa.DEPOSITO}{f.zarr}/{campo}/{(dia - primero).days}{trozo}")
        if r.status_code == 200:
            return " ".join([str(dia), r.headers.get("etag", ""), *([cultivos_version.version(lambda u: pide(cliente, u), hoy)] if f is IMERG else [])])
        if r.status_code != 404:
            raise _falla(por_codigo(r.status_code), f.nombre, campo, dia, f"HTTP {r.status_code}")
    raise _falla("caida", f.nombre, campo, hoy, "ningún día en el último mes")
