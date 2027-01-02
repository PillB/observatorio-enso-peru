"""Cuánto menos compran las familias cuando un alimento sube (diseño: docs/tablero/cadenas/hogares.md).

Cruza lo que compraron los hogares de la Enaho (kilos, con su factor de expansión) con el precio al consumidor del SIEA en el
mismo departamento y mes. Aquí solo hay cuentas sobre tablas ya leídas: no baja nada ni guarda filas de hogares.
"""
from __future__ import annotations

from itertools import permutations
from typing import Callable

import numpy as np
import pandas as pd

ALIMENTOS = {"papa": "0500", "pollo": "0900", "huevos": "0700", "fideos": "1900", "cebolla": "3200", "tomate": "3300",
             "limon": "3800", "platano": "4000"}
SIN_ALCANCE = {"arroz": "0300", "leche": "0400", "azucar": "0600", "aceite": "2300"}
MASCOTAS = "4900"
EXAMEN = 2025
HOGAR = ["ano", "CONGLOME", "VIVIENDA", "HOGAR"]
MINIMO_HOGARES = 30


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
    return t.assign(y=np.log(t["kilos"]), x=np.log(t["precio"])).drop(columns=["kilos", "precio"]).reset_index(drop=True)


def panel(hogares: pd.DataFrame, precio_de: Callable[[str], pd.DataFrame], alimentos=tuple(ALIMENTOS)) -> pd.DataFrame:
    """Una fila por alimento, departamento y mes: `y`, log de los kilos por persona; `x`, log del precio; `n`, hogares."""
    return pd.concat([con_precio(celdas(hogares, a), precio_de(a)).assign(alimento=a) for a in alimentos], ignore_index=True)


def _efectos(t: pd.DataFrame, juntos: bool) -> list[np.ndarray]:
    """Cada ciudad se compara consigo misma en el mismo mes de otros años, y con el resto del país en ese mes.

    `juntos` quita además lo que mueve a la vez a todos los alimentos de una ciudad en un mes: un bloqueo, un feriado, otros hogares.
    """
    del_ano = t["mes"].str[5:]
    llaves = [t["alimento"] + t["dep"] + del_ano, t["alimento"] + t["mes"]] + ([t["dep"] + t["mes"]] if juntos else [])
    return [pd.factorize(k)[0] for k in llaves]


def _quita(v: np.ndarray, n: np.ndarray, grupos: list[np.ndarray], vueltas: int = 500) -> np.ndarray:
    """Resta a cada columna el promedio de cada grupo, uno tras otro, hasta que ya no cambia."""
    pesos = [np.bincount(g, n) for g in grupos]
    for _ in range(vueltas):
        antes = v
        for g, w in zip(grupos, pesos):
            medias = np.column_stack([np.bincount(g, n * c) for c in v.T]) / w[:, None]
            v = v - medias[g]
        if np.abs(v - antes).max() < 1e-7:
            return v
    raise RuntimeError("los promedios no se asientan: revise si hay grupos sin unir")


def _ajusta(t: pd.DataFrame, y: np.ndarray, x: np.ndarray, grupos: list[np.ndarray]) -> pd.DataFrame:
    """Una pendiente por alimento, todas a la vez, pesadas por hogares y con el error agrupado por departamento."""
    alimentos = sorted(t["alimento"].unique())
    suyo = (t["alimento"].to_numpy()[:, None] == np.array(alimentos)).astype(float)
    n = t["n"].to_numpy(float)
    r = _quita(np.column_stack([y, suyo * x[:, None]]), n, grupos)
    ry, rx = r[:, 0], r[:, 1:]
    inversa = np.linalg.inv(rx.T @ (rx * n[:, None]))
    b = inversa @ (rx.T @ (n * ry))
    notas = pd.DataFrame(rx * (n * (ry - rx @ b))[:, None]).groupby(t["dep"].to_numpy()).sum().to_numpy()
    g = len(notas)
    ee = np.sqrt(np.diag(inversa @ (notas.T @ notas) @ inversa) * g / (g - 1))
    return pd.DataFrame({"b": b, "ee": ee, "t": b / ee}, index=alimentos)


def pendientes(t: pd.DataFrame, juntos: bool = True) -> pd.DataFrame:
    """Por alimento: `b`, % que cambian los kilos por cada 1 % más de precio; su error; y `b` entre su error."""
    return _ajusta(t, t["y"].to_numpy(), t["x"].to_numpy(), _efectos(t, juntos))


def rango(r: pd.DataFrame, departamentos: int) -> pd.DataFrame:
    """Añade el rango de 95 %: t de Student con un grado menos que departamentos."""
    from scipy.stats import t as student

    medio = student.ppf(0.975, departamentos - 1) * r["ee"]
    return r.assign(li95=r["b"] - medio, ls95=r["b"] + medio)


def examen(antes: pd.DataFrame, nuevo: pd.DataFrame, fijo: pd.DataFrame) -> pd.DataFrame:
    """¿Lo que pasó sigue a lo calculado? `fijo` es lo que dio `pendientes`, sin tocar. La pendiente es 1 si acierta y 0 si el precio no dice nada.

    Cada celda nueva se mide contra el promedio del mismo departamento y mes de los años de antes. El rango junta el error del año
    nuevo con el de `b`: sin el segundo, una respuesta cierta «falla» 18 de cada 100 veces.
    """
    llave = ["alimento", "dep", "del_ano"]
    con = [x.assign(del_ano=x["mes"].str[5:]) for x in (antes, nuevo)]
    base = con[0].groupby(llave)[["y", "x"]].mean().add_prefix("usual_").reset_index()
    t = con[1].merge(base, on=llave, how="inner")
    calculado = (t["x"] - t["usual_x"]) * t["alimento"].map(fijo["b"])
    grupos = [pd.factorize(t["alimento"] + t["mes"])[0], pd.factorize(t["dep"] + t["mes"])[0]]
    r = _ajusta(t, (t["y"] - t["usual_y"]).to_numpy(), calculado.to_numpy(), grupos)
    return rango(r.assign(ee=np.hypot(r["ee"], fijo["ee"] / fijo["b"])), t["dep"].nunique())


def veredicto(li95: float, ls95: float) -> str:
    """Tres respuestas, como E8 del protocolo."""
    if not li95 <= 1 <= ls95:
        return "falla"
    return "no dice nada" if li95 <= 0 else "pasa"


def _con_otro_precio(t: pd.DataFrame, precio: pd.DataFrame, dep: dict[str, str], ano: dict[str, str]) -> pd.DataFrame:
    """La misma tabla, con el precio de otro departamento o de otro año. `precio`: `alimento`, `dep`, `mes`, `x`."""
    de = t.assign(_d=t["dep"].map(lambda d: dep.get(d, d)), _m=t["mes"].map(lambda m: ano.get(m[:4], m[:4]) + m[4:]))
    otro = precio.rename(columns={"dep": "_d", "mes": "_m", "x": "_x"})
    u = de.merge(otro, on=["alimento", "_d", "_m"], how="inner")
    return u.assign(x=u["_x"]).drop(columns=["_d", "_m", "_x"])


def cambia_departamentos(deps: list[str], veces: int, semilla: int = 20270102) -> list[dict[str, str]]:
    """Repartos en que ningún departamento se queda con sus precios."""
    azar, sale = np.random.default_rng(semilla), []
    while len(sale) < veces:
        orden = azar.permutation(len(deps))
        if not (orden == np.arange(len(deps))).any():
            sale.append({d: deps[i] for d, i in zip(deps, orden)})
    return sale


def cambia_anos(suyos: list[str], todos: list[str]) -> list[dict[str, str]]:
    """Todas las maneras de dar a cada año los precios de otro. El mapa entero viaja junto: los vecinos siguen siendo vecinos."""
    return [dict(zip(suyos, p)) for p in permutations(todos, len(suyos)) if all(a != b for a, b in zip(suyos, p))]


def por_azar(t: pd.DataFrame, precio: pd.DataFrame, repartos: list[dict[str, str]], que: str, juntos: bool = True) -> list[pd.DataFrame]:
    """Lo que sale con precios que no son los suyos. `que`: «dep» o «ano»."""
    return [pendientes(_con_otro_precio(t, precio, **{"dep": {}, "ano": {}, que: r}), juntos) for r in repartos]


def p_de(verdad: pd.Series, azar: list[pd.DataFrame]) -> pd.Series:
    """Cuántas veces el azar da un `b` entre su error tan lejos de cero como el verdadero."""
    lejos = pd.DataFrame([a["t"].abs() for a in azar])[verdad.index]
    return (1 + (lejos >= verdad.abs()).sum()) / (1 + len(azar))


def alcance(azar: list[pd.DataFrame]) -> pd.Series:
    """El menor cambio que se vería 80 de cada 100 veces, con 5 de falsa alarma."""
    return 2.8 * pd.DataFrame([a["b"] for a in azar]).std(ddof=1)


def holm(ps: pd.Series) -> pd.Series:
    orden = ps.sort_values()
    return (orden * np.arange(len(ps), 0, -1)).clip(upper=1).cummax().reindex(ps.index)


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
