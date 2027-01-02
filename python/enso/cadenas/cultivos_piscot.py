"""Arma ``temperatura.npz``: lo que ``cultivos aprende`` y ``cultivos temperatura`` necesitan para la temperatura de cada distrito.

    python -m enso.cadenas.cultivos_piscot CARPETA      # cuando el SENAMHI publique otro PISCOt. Baja unos 2,4 GB la primera vez

El SENAMHI publica el PISCOt cada varios años, no cada año: en mayo de 2023 el que llega a 2020 y en diciembre de 2026 el que llega a 2025, cada vez en una ficha nueva de
figshare. Por eso se busca por su nombre, y se toma la edición que llega más lejos. ``hay_otro`` lo pregunta en la ronda, sin bajar nada.

La receta de la temperatura aguanta ese tiempo. Aprendida solo hasta 2017 y probada en 2025, su error de noche es de 0,96 °C; aprendida hasta 2024, 0,85 °C.

Junta cuatro fuentes: el PISCOt (lo que se quiere estimar), los aeropuertos, MERRA-2 (1981 hasta hace unos meses) y GEOS-IT (los días recientes). Trampas:

- El archivo diario de 0,1° no respeta su propia normal: se pone sobre la de 1 km, mes por mes (``cultivos_temperatura.a_nivel``).
- Una capital de distrito puede caer en una celda sin dato, sobre el mar: se toma la más cercana con dato.
- Lo bajado se compara con la huella que publica figshare: un archivo a medias no se usa.

Necesita ``h5py`` (``requirements-estaciones.txt``).
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any, Callable, Iterable, NamedTuple, Optional

import numpy as np

from enso.cadenas import cultivos_aeropuertos as aero
from enso.cadenas import cultivos_nasa as nasa
from enso.cadenas import cultivos_temperatura as temp
from enso.cadenas.cultivos_rejilla import DIA, Distrito, celda, por_semana

FIGSHARE, BUSCA = "https://api.figshare.com/v2/articles", "PISCOt"
#: En el archivo → aquí → en los de la NASA.
VARIABLES = {"tmax": ("maxima", "T2M_MAX"), "tmin": ("minima", "T2M_MIN")}
_DIARIO, _FINA, _GRUESA = re.compile(r"(tmax|tmin)_daily_1981_(\d{4})_010\.nc"), re.compile(r"(tmax|tmin)_mean_1991-2020_001\.nc"), re.compile(r"(tmax|tmin)_mean_1991-2020_010\.nc")
MERRA2, GEOSIT = "merra2/temporal/power_merra2_daily_temporal_lst.zarr", "geosit/temporal/power_geosit_daily_temporal_lst.zarr"
#: Desde cuándo informan los aeropuertos.
DESDE = date(2012, 1, 2)
#: De la normal de 1 km se promedian las celdas a esta distancia o menos de la capital: dos a cada lado.
VECINAS = 2
#: Segundos antes de cada intento de pedir un año de los aeropuertos.
PAUSAS = (3, 20, 60, 120)
Pide = Callable[..., Any]
"""Dirección y, si es una búsqueda, lo que se busca → el JSON que contesta."""


class Archivo(NamedTuple):
    nombre: str
    url: str
    md5: str


class Edicion(NamedTuple):
    hasta: int
    """El último año que trae."""
    publicada: str
    archivos: dict[str, Archivo]
    """``tmax-diario``, ``tmax-gruesa``, ``tmax-fina`` y los tres de ``tmin``."""


# --- Qué hay publicado --------------------------------------------------------------------------------------------------------

def _papeles(ficha: dict) -> dict[str, Archivo]:
    sale = {}
    for f in ficha["files"]:
        for papel, patron in (("diario", _DIARIO), ("fina", _FINA), ("gruesa", _GRUESA)):
            if m := patron.fullmatch(f["name"]):
                sale[f"{m[1]}-{papel}"] = Archivo(f["name"], f["download_url"], f["computed_md5"])
    return sale


def _diarias(fichas: Iterable[dict]) -> Iterable[Edicion]:
    for ficha in fichas:
        p = _papeles(ficha)
        if {"tmax-diario", "tmin-diario"} <= p.keys():
            yield Edicion(int(_DIARIO.fullmatch(p["tmax-diario"].nombre)[2]), ficha["published_date"][:10], p)


def ultima(pide: Pide) -> Edicion:
    """La que llega más lejos. Los archivos de 1 km están en otras dos fichas: se toma la última publicada."""
    fichas = sorted((pide(f"{FIGSHARE}/{x['id']}") for x in pide(f"{FIGSHARE}/search", search_for=BUSCA, page_size=100)), key=lambda x: x["published_date"])
    e = max(_diarias(fichas), key=lambda x: x[:2], default=None)
    if e is None:
        raise ValueError("figshare no da ningún PISCOt diario: cambió el nombre de los archivos o la búsqueda")
    finas = {k: v for x in fichas for k, v in _papeles(x).items() if k.endswith("-fina")}
    if faltan := {f"{v}-{p}" for v in VARIABLES for p in ("gruesa", "fina")} - {*e.archivos, *finas}:
        raise ValueError(f"al PISCOt que llega a {e.hasta} le falta: {', '.join(sorted(faltan))}")
    return e._replace(archivos=e.archivos | finas)


def hay_otro(pide: Pide, usado: int) -> str:
    """Una frase para quien mantiene el programa, o nada."""
    e = ultima(pide)
    return "" if e.hasta <= usado else f"El SENAMHI publicó un PISCOt que llega a {e.hasta} ({e.publicada}) y aquí se usa el que llega a {usado}: docs/tablero/cadenas/cultivos.md, «Volver a hacerlo»."


# --- El PISCOt ----------------------------------------------------------------------------------------------------------------

def _lee(ruta: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, Callable[[Any], np.ndarray]]:
    """Latitud, longitud, tiempo y una función que lee un pedazo, con lo que falta en NaN."""
    import h5py

    h = h5py.File(ruta)
    campo = next(k for k in h if h[k].ndim == 3)
    vacio = h[campo].attrs["_FillValue"][0]
    return h["latitude"][:], h["longitude"][:], h["time"][:], lambda parte: np.where((x := h[campo][parte]) == vacio, np.nan, x)


def normal_fina(ruta: Path, distritos: list[Distrito]) -> np.ndarray:
    """Doce meses por distrito: el promedio de las celdas de 1 km que rodean a la capital."""
    lat, lon, _, trae = _lee(ruta)
    x, sale = trae(slice(None)).astype("float32"), np.full((12, len(distritos)), np.nan)
    for k, d in enumerate(distritos):
        i, j = (int(np.abs(eje - v).argmin()) for eje, v in ((lat, d.lat), (lon, d.lon)))
        cerca = x[:, max(i - VECINAS, 0):i + VECINAS + 1, max(j - VECINAS, 0):j + VECINAS + 1].reshape(12, -1)
        if np.isfinite(cerca).any():
            sale[:, k] = np.nanmean(cerca, axis=1)
    return sale


def _celdas(lat: np.ndarray, lon: np.ndarray, un_dia: np.ndarray, distritos: list[Distrito]) -> tuple[np.ndarray, np.ndarray]:
    i, j = np.array([celda(lat, lon, np.isfinite(un_dia), d, lejos=np.inf) for d in distritos]).T
    return i, j


def por_distrito(diario: Path, gruesa: Path, fina: Path, distritos: list[Distrito], tanda: int = 2740) -> tuple[np.ndarray, np.ndarray]:
    """Lunes y temperatura de cada semana, puesta sobre la normal de 1 km de la capital del distrito."""
    lat, lon, tiempo, trae = _lee(diario)
    i, j = _celdas(lat, lon, trae(len(tiempo) - 1), distritos)
    dias = np.datetime64("1970-01-01") + tiempo.astype("timedelta64[D]")
    x = np.vstack([trae(slice(a, a + tanda))[:, i, j] for a in range(0, len(dias), tanda)]).astype("float32")
    normal = normal_fina(fina, distritos)
    falta = np.nan_to_num(normal - _lee(gruesa)[3](slice(None))[:, i, j]).astype("float32")
    semanas, media = por_semana(dias, x + falta[dias.astype("datetime64[M]").astype(int) % 12], media=True)
    return semanas, temp.a_nivel(semanas, media.astype("float32").astype("float64"), normal).astype("float32")


# --- Lo demás -----------------------------------------------------------------------------------------------------------------

def modelo(r: nasa.Recorte, distritos: list[Distrito], semanas: np.ndarray) -> np.ndarray:
    """La celda de la NASA más cercana a cada distrito, por semana. Una semana a la que le falta un día queda sin dato."""
    i, j = (np.array([int(np.abs(eje - v).argmin()) for v in lugar]) for eje, lugar in ((r.lat, [d.lat for d in distritos]), (r.lon, [d.lon for d in distritos])))
    todos = np.arange(r.dias[0], r.dias[-1] + DIA)
    x = np.full((len(todos), len(distritos)), np.nan)
    x[(r.dias - todos[0]).astype(int)] = r.valores[:, i, j]
    hay, media = por_semana(todos, x, media=True)
    return en(semanas, hay, media)


def en(semanas: np.ndarray, hay: np.ndarray, x: np.ndarray) -> np.ndarray:
    """``x`` en las semanas pedidas; las que no están, sin dato."""
    sale = np.full((len(semanas), *x.shape[1:]), np.nan)
    sale[np.isin(semanas, hay)] = x[np.isin(hay, semanas)]
    return sale


def cose(semanas: np.ndarray, merra2: np.ndarray, geosit: np.ndarray) -> np.ndarray:
    """MERRA-2, y donde ya no llega, GEOS-IT más lo que los dos suelen diferir en esa semana del año."""
    suelen = temp.armonicos(semanas) @ temp.curva(semanas, merra2 - geosit, np.ones(len(semanas), bool))
    return np.where(np.isfinite(merra2), merra2, geosit + suelen)


def fuentes(semanas: np.ndarray, senamhi: np.ndarray, aeropuertos: np.ndarray, merra2: np.ndarray, geosit: np.ndarray, distritos: list[Distrito]) -> temp.Fuentes:
    grados = np.array([np.hypot([d.lat - y for y, _ in aero.ESTACIONES.values()], [d.lon - x for _, x in aero.ESTACIONES.values()]) for d in distritos]).T
    lejos = temp.lejania(111 * grados, np.nanmean(aeropuertos, axis=0), np.nanmean(senamhi, axis=0))
    return temp.Fuentes(semanas, senamhi.astype("float32"), aeropuertos, cose(semanas, merra2, geosit).astype("float32"), lejos, geosit.astype("float32"))


def junta(edicion: Edicion, rutas: dict[str, Path], textos: list[str], trae: nasa.Trae, distritos: list[Distrito], hoy: date) -> dict[str, np.ndarray]:
    """Lo que va en ``temperatura.npz``: las ``Fuentes`` de máxima y mínima, y el PISCOt entero, desde 1981, para lo usual."""
    semanas = np.arange(np.datetime64(DESDE), np.datetime64(hoy) - 6 * DIA, 7 * DIA)
    sale: dict[str, np.ndarray] = {"ubigeo": np.array([d.ubigeo for d in distritos]), "hasta": np.array(edicion.hasta), "publicada": np.array(edicion.publicada)}
    for v, (nombre, campo) in VARIABLES.items():
        todas, x = por_distrito(*(rutas[f"{v}-{p}"] for p in ("diario", "gruesa", "fina")), distritos)
        m, g = (modelo(nasa.recorta(z, campo, DESDE.isoformat(), hoy.isoformat(), trae, unidad="C"), distritos, semanas) for z in (MERRA2, GEOSIT))
        f = fuentes(semanas, en(semanas, todas, x), aero.por_semana(textos, semanas, nombre), m, g, distritos)
        sale |= {"semanas": semanas, "piscot_semanas": todas, f"piscot_{nombre}": x, **{f"{nombre}_{k}": getattr(f, k) for k in temp.Fuentes._fields[1:]}}
        print(f"{nombre}: PISCOt del {todas[0]} al {todas[-1]}, estimable del {semanas[0]} al {semanas[np.isfinite(f.modelo).all(axis=1)][-1]}", flush=True)
    return sale


# --- La red -------------------------------------------------------------------------------------------------------------------

def baja(a: Archivo, guarda: Path, trozos: Callable[[str], Iterable[bytes]]) -> Path:
    """Lo ya bajado con la misma huella no se pide otra vez."""
    ruta = guarda / a.nombre
    if not (ruta.exists() and _huella(ruta) == a.md5):
        with open(ruta, "wb") as f:
            for trozo in trozos(a.url):
                f.write(trozo)
        if (huella := _huella(ruta)) != a.md5:
            raise ValueError(f"{a.nombre}: se bajó con la huella {huella} y figshare dice {a.md5}")
        print(f"{a.nombre}: {ruta.stat().st_size / 1e6:.0f} MB", flush=True)
    return ruta


def _huella(ruta: Path) -> str:
    with open(ruta, "rb") as f:
        return hashlib.file_digest(f, "md5").hexdigest()


def de_la_red(cliente: Any) -> Pide:
    def pide(url: str, **busca: Any) -> Any:
        r = cliente.post(url, json=busca) if busca else cliente.get(url)
        r.raise_for_status()
        return r.json()
    return pide


def _trozos(cliente: Any) -> Callable[[str], Iterable[bytes]]:
    def trae(url: str) -> Iterable[bytes]:
        with cliente.stream("GET", url) as r:
            r.raise_for_status()
            yield from r.iter_bytes(1 << 20)
    return trae


def anuarios(da: Callable[[str], Any], guarda: Path, hoy: date, espera: Callable[[float], None] = time.sleep) -> list[str]:
    """Un archivo por año, cada uno después de una pausa: Iowa contesta 429 a quien pide seguido. El año en curso se pide siempre; uno cerrado, una vez."""
    textos = []
    for y in range(DESDE.year, hoy.year + 1):
        ruta = guarda / f"aeropuertos-{y}.csv"
        if y == hoy.year or not ruta.exists():
            ruta.write_text(_con_calma(da, aero.URL.format(y), espera), "utf-8")
        textos.append(ruta.read_text("utf-8"))
    return textos


def _con_calma(da: Callable[[str], Any], url: str, espera: Callable[[float], None]) -> str:
    for pausa in PAUSAS:
        espera(pausa)
        if (r := da(url)).status_code != 429:
            break
    r.raise_for_status()
    return r.text


def main(argv: list[str], hoy: Optional[date] = None) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    import httpx

    from enso.cadenas.cultivos import LUGARES
    from enso.fetch import UA
    from enso.red_publica import only_public

    carpeta, hoy = Path(argv[0]), hoy or date.today()
    (guarda := carpeta / "piscot").mkdir(parents=True, exist_ok=True)
    distritos = [Distrito(d["ubigeo"], d["lat"], d["lon"]) for d in json.loads(LUGARES.read_text("utf-8"))["districts"] if d.get("lat")]
    with only_public(httpx.Client(timeout=180, headers={"User-Agent": UA}, follow_redirects=True)) as cliente:
        edicion = ultima(de_la_red(cliente))
        rutas = {k: baja(a, guarda, _trozos(cliente)) for k, a in edicion.archivos.items()}
        textos = anuarios(cliente.get, guarda, hoy)
    np.savez_compressed(carpeta / "temperatura.npz", **junta(edicion, rutas, textos, nasa.de_la_red, distritos, hoy))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
