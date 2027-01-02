"""Cuánto falta para entrenar cada técnica de aprendizaje profundo, contado de nuevo cada día con los datos del día.

    python -m enso.cadenas.profundo DATOS CARPETA      # deja CARPETA/hoy.json y CARPETA/tabla.md, y agrega el día a CARPETA/historia.csv

Lo que se cuenta no son filas: dos alimentos que se mueven juntos enseñan casi lo mismo, y dos ventanas que comparten semanas también. Por eso salen dos cuentas:

* **series independientes**: cuántas series sin relación entre sí variarían tanto como estas (la razón de participación de los valores propios de sus correlaciones);
* **historias independientes**: esas series por las veces que entra, sin repetir semanas, lo que una red mira y pronostica (52 semanas y 4).

Cada condición dice cuánto pide, quién lo dice y cuánto hay. Una técnica está lista cuando cumple todas las de datos; que además sirva lo dice su prueba, no esta cuenta.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Iterable, NamedTuple, Optional

import numpy as np

from .pronostico_bases import ANIO
from .pronostico_cuestiones import ARCHIVOS
from .pronostico_largo import ARCHIVO as LARGO
from .pronostico_largo import DESDE as DESDE_LARGO
from .pronostico_panel import COLUMNAS, SEMANA, DatosNoSirven, lunes_de, semana_de

VENTANA = ANIO + 4
#: Una serie cuenta si tiene esta parte de las semanas. Las ciudades informan menos seguido.
COMPLETA, EN_CIUDADES = 0.9, 0.6
#: La mitad de sus cambios de una semana a otra tiene que pasar de esto: fideos y aceite no enseñan.
SE_MUEVE = 0.01
CIUDADES = "siea-precio-ciudad.csv.gz"
#: Con menos semanas en común, la correlación de dos series es ruido: se toman por independientes.
EN_COMUN = 100
ATRASO = timedelta(days=10)
#: El Niño costero de 2023 y el de 2023-24 van juntos: son la misma temporada larga. El de ahora no terminó.
NINOS_TERMINADOS = 1
LIMA = timezone(timedelta(hours=-5))


class Cuenta(NamedTuple):
    series: int
    independientes: float
    semanas: int
    historias: float
    hasta: date


class Condicion(NamedTuple):
    """``pide`` y ``hay`` en la misma unidad; ``por_semana``, lo que crece solo con esperar."""

    que: str
    pide: float
    hay: float
    por_semana: float
    fuente: str

    @property
    def cumple(self) -> bool:
        return self.hay >= self.pide

    def cuando(self, hoy: date) -> Optional[date]:
        """Cuándo se cumpliría solo con esperar. ``None`` si ya se cumple o si esperar no alcanza en treinta años."""
        if self.cumple or self.por_semana <= 0:
            return None
        semanas = math.ceil(round((self.pide - self.hay) / self.por_semana, 6))
        return hoy + timedelta(weeks=semanas) if semanas <= 30 * ANIO else None


# --- Contar ----------------------------------------------------------------------------------------------------------------

def independientes(cambios: np.ndarray) -> float:
    """De (serie, semana). Si todas son la misma, 1; si ninguna tiene relación con otra, casi tantas como series."""
    hay = np.isfinite(cambios).astype(float)
    x = np.where(hay > 0, cambios, 0.0)
    n = hay @ hay.T
    with np.errstate(invalid="ignore", divide="ignore"):
        mx, my = x @ hay.T / n, hay @ x.T / n
        vx, vy = (x ** 2) @ hay.T / n - mx ** 2, hay @ (x ** 2).T / n - my ** 2
        r = (x @ x.T / n - mx * my) / np.sqrt(vx * vy)
    r = np.clip(np.where((n >= EN_COMUN) & np.isfinite(r), r, 0.0), -1, 1)
    np.fill_diagonal(r, 1.0)
    return float(len(r) ** 2 / (r ** 2).sum())


def _suma_filas(lector: Iterable[list[str]], grupos: tuple[str, ...]) -> tuple[dict, dict, str]:
    """(serie, lugar, semana) → cuánto suma y cuántos datos tiene; y el último día. Solo alimentos, no sus variedades."""
    total, cuantos, ultimo = {}, {}, ""
    de = lru_cache(maxsize=None)(lambda dia: semana_de(date.fromisoformat(dia)))  # millones de filas, tres mil días
    for serie, lugar, dia, valor, _ in lector:
        if serie.startswith(grupos) and serie.count(".") == 1:
            clave = serie, lugar, de(dia)
            total[clave] = total.get(clave, 0.0) + float(valor)
            cuantos[clave] = cuantos.get(clave, 0) + 1
            ultimo = max(ultimo, dia)
    return total, cuantos, ultimo


def por_semana(ruta: Path, grupos: Iterable[str], suma: bool) -> tuple[np.ndarray, int, date]:
    """(serie, semana) con la media o la suma de la semana, el número de la primera y el último día con dato."""
    import gzip

    grupos = tuple(f"{g}." for g in grupos)
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        lector = csv.reader(f)
        if next(lector) != COLUMNAS:
            raise DatosNoSirven(f"{ruta.name}: se esperaban las columnas {COLUMNAS}")
        total, cuantos, ultimo = _suma_filas(lector, grupos)
    if not total:
        raise DatosNoSirven(f"{ruta.name} no trae ninguna serie de {grupos}")
    nombres = {s: k for k, s in enumerate(sorted({c[:2] for c in total}))}
    semanas = [c[2] for c in total]
    primera = min(semanas)
    sale = np.full((len(nombres), max(semanas) - primera + 1), np.nan)
    for c, v in total.items():
        sale[nombres[c[:2]], c[2] - primera] = v if suma else v / cuantos[c]
    return sale, primera, date.fromisoformat(ultimo)


def cambios(y: np.ndarray, completa: float) -> np.ndarray:
    """Los de las series que enseñan. Las dos puntas se quitan: son semanas a medias."""
    with np.errstate(divide="ignore", invalid="ignore"):
        d = np.diff(np.log(np.where(y > 0, y, np.nan)), axis=1)[:, 1:-1]
    hay = np.isfinite(d)
    return d[(hay.mean(1) >= completa) & (np.array([np.median(np.abs(f[h])) if h.any() else 0 for f, h in zip(d, hay)]) >= SE_MUEVE)]


def _cuenta(d: np.ndarray, desde: date, hasta: date) -> Cuenta:
    """Las semanas van con los días de la última: así se ve crecer cada día."""
    n, semanas = independientes(d), ((hasta - desde).days + 1) / SEMANA
    return Cuenta(len(d), n, semanas, n * semanas / VENTANA, hasta)


def _alinea(partes: list[tuple[np.ndarray, int]]) -> np.ndarray:
    """Una debajo de otra, por semana."""
    desde, hasta = min(p for _, p in partes), max(p + d.shape[1] for d, p in partes)
    return np.concatenate([np.pad(d, ((0, 0), (p - desde, hasta - p - d.shape[1])), constant_values=np.nan) for d, p in partes])


def cuentas(carpeta: Path) -> dict[str, Cuenta]:
    """Precio mayorista de Lima, el mismo con las demás ciudades y el puesto, y toneladas con su historia desde 2012."""
    precio, p0, ultimo = por_semana(carpeta / ARCHIVOS["precio-mayor"], ["precio-mayor"], False)
    ciudad, c0, _ = por_semana(carpeta / CIUDADES, ["precio-mayor", "precio-consumidor"], False)
    toneladas, t0, ultima = por_semana(carpeta / ARCHIVOS["ingreso"], ["ingreso"], True)
    de_lima = cambios(precio, COMPLETA)
    todas = _alinea([(de_lima, p0), (cambios(ciudad, EN_CIUDADES), c0)])
    return {"precio": _cuenta(de_lima, lunes_de(p0), ultimo), "precios": _cuenta(todas, lunes_de(p0), ultimo),
            "toneladas": _cuenta(cambios(toneladas, COMPLETA), DESDE_LARGO if (carpeta / LARGO).exists() else lunes_de(t0), ultima)}


# --- Las condiciones -------------------------------------------------------------------------------------------------------

def tecnicas(c: dict[str, Cuenta], selladas: int = 0) -> dict[str, list[Condicion]]:
    """Lo que pide cada una. Las fuentes y por qué esos números: ``wiki/profundo.md``."""
    crece = {n: v.independientes / VENTANA for n, v in c.items()}
    return {
        "Small network of our own": [Condicion("weeks of prices", 211, c["precio"].semanas, 1, "arXiv 2107.12770")],
        "Network taught with the energy score (the GAN without its critic)": [Condicion("weeks of prices", 328, c["precio"].semanas, 1, "arXiv 2603.07108")],
        "One network for hundreds of series": [Condicion("price series of all cities", 500, c["precios"].series, 0, "arXiv 2612.08361")],
        "Diffusion model, to multiply our series": [Condicion("weeks of prices", 221, c["precio"].semanas, 1, "arXiv 2605.17866")],
        "Adjusting a pretrained model to our tonnes": [Condicion("weeks of tonnes", 700, c["toneladas"].semanas, 1, "arXiv 2607.04919")],
        "Adjusting a pretrained model to our prices": [Condicion("weeks of prices", 700, c["precio"].semanas, 1, "arXiv 2607.04919")],
        "GAN, the least ever shown to work": [Condicion("separate histories", 1000, c["precios"].historias, crece["precios"], "arXiv 2006.06676")],
        "GAN, good quality": [Condicion("separate histories", 5000, c["precios"].historias, crece["precios"], "arXiv 2006.06676")],
        "Any network that learns what a great El Niño does": [Condicion("finished El Niño with weekly data", 8, NINOS_TERMINADOS, 0, "revision/protocolo.md, E1")],
        "Showing a network on screen": [Condicion("sealed Mondays", 26, selladas, 1, "revision/protocolo.md, 12")],
    }


def tabla(t: dict[str, list[Condicion]], hoy: date, ayer: dict[str, float]) -> str:
    """En inglés, como la wiki del equipo: la lee quien arma el informe del día."""
    filas = ["| Technique | Needs | Have | Since last count | Data ready | By waiting alone |", "|---|---|---|---|---|---|"]
    for nombre, condiciones in t.items():
        for c in condiciones:
            antes, cuando = ayer.get(f"{nombre}|{c.que}"), c.cuando(hoy)
            cambio = "first day" if antes is None else f"{c.hay - antes:+.2f}"
            espera = "" if c.cumple else f"{cuando:%b %Y}" if cuando else "more than 30 years, or never"
            filas.append(f"| {nombre} | {c.pide:g} {c.que} | {c.hay:.1f} ({min(100, 100 * c.hay / c.pide):.0f} %) | {cambio} | {'yes' if c.cumple else 'no'} | {espera} |")
    return "\n".join(filas) + "\n"


def lo_de_ayer(historia: Path, hoy: date) -> dict[str, float]:
    """Lo último anotado antes de hoy."""
    if not historia.exists():
        return {}
    with open(historia, encoding="utf-8", newline="") as f:
        filas = [x for x in csv.DictReader(f) if x["dia"] < hoy.isoformat()]
    ultimo = max((x["dia"] for x in filas), default="")
    return {f"{x['tecnica']}|{x['que']}": float(x["hay"]) for x in filas if x["dia"] == ultimo}


def anota(historia: Path, t: dict[str, list[Condicion]], hoy: date) -> None:
    """Un día, una vez: correrlo de nuevo cambia lo de hoy y no toca los días anteriores."""
    viejas = []
    if historia.exists():
        with open(historia, encoding="utf-8", newline="") as f:
            viejas = [x for x in csv.DictReader(f) if x["dia"] != hoy.isoformat()]
    nuevas = [{"dia": hoy.isoformat(), "tecnica": n, "que": c.que, "pide": f"{c.pide:g}", "hay": f"{c.hay:.3f}", "cumple": int(c.cumple)} for n, cs in t.items() for c in cs]
    with open(historia, "w", encoding="utf-8", newline="") as f:
        salida = csv.DictWriter(f, ["dia", "tecnica", "que", "pide", "hay", "cumple"])
        salida.writeheader()
        salida.writerows([*viejas, *nuevas])


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    datos, sale = map(Path, argv)
    sale.mkdir(parents=True, exist_ok=True)
    hoy, c = datetime.now(LIMA).date(), cuentas(datos)
    if c["precio"].hasta < hoy - ATRASO:
        raise DatosNoSirven(f"los precios llegan a la semana del {c['precio'].hasta} y hoy es {hoy}: hay que bajarlos de nuevo antes de contar")
    t = tecnicas(c, len(list((sale / "sellos").glob("*.json"))))
    texto = tabla(t, hoy, lo_de_ayer(sale / "historia.csv", hoy))
    anota(sale / "historia.csv", t, hoy)
    (sale / "tabla.md").write_text(texto, encoding="utf-8")
    (sale / "hoy.json").write_text(json.dumps({"dia": hoy.isoformat(), "cuentas": {n: v._asdict() for n, v in c.items()}}, default=str, indent=1), encoding="utf-8")
    print(json.dumps({n: v._asdict() for n, v in c.items()}, default=str, indent=1), texto, sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
