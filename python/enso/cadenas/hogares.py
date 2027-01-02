"""Cuánto menos compran las familias cuando un alimento sube (diseño: docs/tablero/cadenas/hogares.md).

Cruza lo que compraron los hogares de la Enaho (kilos, con su factor de expansión) con el precio al consumidor del SIEA en el
mismo departamento y mes. Aquí solo hay cuentas sobre tablas ya leídas: no baja nada ni guarda filas de hogares.
"""
from __future__ import annotations

from typing import Callable, NamedTuple

import numpy as np
import pandas as pd

ALIMENTOS = {"papa": "0500", "pollo": "0900", "huevos": "0700", "fideos": "1900", "cebolla": "3200", "tomate": "3300",
             "limon": "3800", "platano": "4000"}
SIN_ALCANCE = {"arroz": "0300", "leche": "0400", "azucar": "0600", "aceite": "2300"}
MASCOTAS = "4900"
EXAMEN = 2025
HOGAR = ["ano", "CONGLOME", "VIVIENDA", "HOGAR"]
MINIMO_HOGARES = 10


class Pendiente(NamedTuple):
    """Cambio en % de lo de la izquierda por cada 1 % más de precio."""
    b: float
    p: float
    li95: float
    ls95: float
    celdas: int


class ExamenCerrado(RuntimeError):
    """Se pidió un año que solo abre Validación."""


def exige_abierto(ano: int, validacion: bool = False) -> None:
    if ano >= EXAMEN and not validacion:
        raise ExamenCerrado(f"La Enaho {ano} es el examen: la abre Validación, una sola vez.")


def celdas(hogares: pd.DataFrame, kilos: str, por: tuple[str, ...] = ("dep", "mes")) -> pd.DataFrame:
    """Kilos por persona de cada departamento y mes. El hogar que no compró cuenta como cero, no como hueco."""
    t = hogares.assign(_k=hogares["factor"] * hogares[kilos].fillna(0), _p=hogares["factor"] * hogares["personas"])
    g = t.groupby(list(por)).agg(k=("_k", "sum"), p=("_p", "sum"), n=("_p", "size")).reset_index()
    return g.assign(kilos=g["k"] / g["p"]).loc[lambda x: x["n"] >= MINIMO_HOGARES, [*por, "kilos", "n"]]


def con_precio(celda: pd.DataFrame, precio: pd.DataFrame) -> pd.DataFrame:
    """Une el precio (`dep`, `mes`, `precio`). Sin precio, o sin un solo kilo comprado, la celda sale: no se inventa."""
    t = celda.merge(precio, on=["dep", "mes"], how="inner", validate="one_to_one")
    t = t[(t["kilos"] > 0) & (t["precio"] > 0)]
    return t.assign(y=np.log(t["kilos"]), x=np.log(t["precio"])).reset_index(drop=True)


def _fijos(t: pd.DataFrame, extra: tuple[str, ...]) -> np.ndarray:
    d = pd.get_dummies(t[["dep", "mes", *extra]].astype(str), drop_first=True).to_numpy(float)
    return np.column_stack([np.ones(len(t)), d])


def residuos(t: pd.DataFrame, columnas: list[str], extra: tuple[str, ...] = ()) -> np.ndarray:
    """Quita departamento y mes (y `extra`) a cada columna, pesando por hogares."""
    r = np.sqrt(t["n"].to_numpy(float))[:, None]
    f, v = _fijos(t, extra) * r, t[columnas].to_numpy(float) * r
    return v - f @ np.linalg.lstsq(f, v, rcond=None)[0]


def pendiente(t: pd.DataFrame, extra: tuple[str, ...] = ()) -> float:
    y, x = residuos(t, ["y", "x"], extra).T
    return float(x @ y / (x @ x))


def _cambia_historias(t: pd.DataFrame, orden: np.ndarray, deps: np.ndarray) -> pd.DataFrame:
    """A cada departamento, la historia entera de precios de otro."""
    de = dict(zip(deps, deps[orden]))
    otro = t[["dep", "mes", "x"]].rename(columns={"dep": "_de", "x": "_x"})
    u = t.assign(_de=t["dep"].map(de)).merge(otro, on=["_de", "mes"], how="inner")
    return u.assign(x=u["_x"])


def _sin_repetir(azar: np.random.Generator, n: int) -> np.ndarray:
    while True:
        orden = azar.permutation(n)
        if not (orden == np.arange(n)).any():
            return orden


def por_azar(t: pd.DataFrame, veces: int = 999, semilla: int = 20270102) -> np.ndarray:
    """La misma cuenta con los precios cambiados de departamento. Es lo que sale cuando no hay nada que ver."""
    azar, deps = np.random.default_rng(semilla), np.sort(t["dep"].unique())
    return np.array([pendiente(_cambia_historias(t, _sin_repetir(azar, len(deps)), deps)) for _ in range(veces)])


def alcance(azar: np.ndarray) -> float:
    """El menor cambio que se vería 80 de cada 100 veces, con 5 de falsa alarma."""
    return float(2.8 * np.std(azar, ddof=1))


def _ee_por_departamento(t: pd.DataFrame, b: float) -> float:
    y, x = residuos(t, ["y", "x"]).T
    suma = pd.Series(x * (y - b * x)).groupby(t["dep"].to_numpy()).sum()
    g = len(suma)
    return float(np.sqrt(g / (g - 1) * (suma**2).sum()) / (x @ x))


def mide(t: pd.DataFrame, azar: np.ndarray) -> Pendiente:
    """`p` sale del azar; el rango, del error agrupado por departamento (t con tantos grados como departamentos menos uno)."""
    from scipy.stats import t as student

    b = pendiente(t)
    medio = student.ppf(0.975, t["dep"].nunique() - 1) * _ee_por_departamento(t, b)
    p = (1 + int((np.abs(azar) >= abs(b)).sum())) / (1 + len(azar))
    return Pendiente(b, p, b - medio, b + medio, len(t))


def holm(ps: dict[str, float]) -> dict[str, float]:
    sale, tope = {}, 0.0
    for i, (k, p) in enumerate(sorted(ps.items(), key=lambda kv: kv[1])):
        tope = max(tope, min(1.0, p * (len(ps) - i)))
        sale[k] = tope
    return sale


def quintos(hogares: pd.DataFrame, partes: int = 5) -> pd.Series:
    """Grupo de cada hogar por gasto por persona, con igual número de personas en cada uno. 1 es el más pobre."""
    por_persona = hogares["gasto"] / hogares["personas"]
    peso = (hogares["factor"] * hogares["personas"]).loc[por_persona.sort_values(kind="stable").index]
    antes = (peso.cumsum() - peso / 2) / peso.sum()
    return (np.floor(antes * partes).clip(0, partes - 1).astype(int) + 1).reindex(hogares.index)


def perdida(hogares: pd.DataFrame, sube: float = 0.10) -> pd.DataFrame:
    """Soles al año que quita una subida pareja a quien sigue comprando lo mismo, por quinto de gasto."""
    w = hogares["factor"]
    t = pd.DataFrame({"quinto": quintos(hogares), "hogares": w, "comida": w * hogares["comida"], "pagado": w * hogares["pagado"]})
    g = t.groupby("quinto").sum()
    return pd.DataFrame({"soles_hogar": sube * g["comida"] / g["hogares"], "de_cada_100": 100 * sube * g["comida"] / g["pagado"],
                         "total": sube * g["comida"]})


def potencia(hogares: pd.DataFrame, precio_de: Callable[[str], pd.DataFrame], veces: int = 400) -> dict[str, float]:
    """Lo que alcanza a ver cada alimento. No calcula ni muestra la respuesta verdadera."""
    return {a: alcance(por_azar(con_precio(celdas(hogares, a), precio_de(a)), veces)) for a in {**ALIMENTOS, **SIN_ALCANCE}}
