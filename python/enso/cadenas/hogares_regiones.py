"""Segundo modelo de los hogares: un alimento contra los otros siete, por región y mes (docs/tablero/cadenas/hogares.md).

El primero comparaba ciudades dentro de un mes, y ahí el precio del SIEA casi no sigue a lo que se paga. Este deja entrar el
movimiento del país. El precio solo cuenta en los alimentos en que mueve con claridad lo pagado por kilo: a eso se le llama «paso».
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import t as student

from enso.cadenas import hogares as h

REGION = {d: z for z, ds in {"costa norte": "20 24 14 13 02", "Lima": "15 07", "costa sur": "11 04 18 23",
                             "sierra norte y centro": "06 05 09 12 19 10", "sierra sur": "08 21 03",
                             "selva": "01 22 16 25 17"}.items() for d in ds.split()}
ANOS = ("2022", "2023", "2024")
MESES_DE_BLOQUE = 3
F_MINIMA = 10
P_MAXIMA = 0.025  # es el segundo intento con estos años


def precio_region(precio: pd.DataFrame, gente: pd.Series, hasta: str = "2024-12") -> pd.DataFrame:
    """Cuánto se aparta cada departamento de su propio nivel (hasta 2024), promediado por personas en su región."""
    q = precio.assign(region=precio["dep"].map(REGION), w=precio["dep"].map(gente)).dropna(subset=["region", "w"])
    nivel = q[q["mes"] <= hasta].groupby(["alimento", "dep"])["x"].mean().rename("nivel")
    q = q.join(nivel, on=["alimento", "dep"])
    q["xw"] = (q["x"] - q["nivel"]) * q["w"]
    g = q.groupby(["alimento", "region", "mes"])[["xw", "w"]].sum()
    return (g["xw"] / g["w"]).rename("x").reset_index()


def _pagado(f: pd.DataFrame, alimento: str) -> pd.DataFrame:
    """Lo pagado por kilo, en log y contra el promedio de su departamento, por región y mes."""
    d = f[(f[alimento] > 0) & (f[f"soles_{alimento}"] > 0)]
    v = np.log(d[f"soles_{alimento}"] / d[alimento])
    w = d["factor"]
    nivel = (v * w).groupby(d["dep"]).sum() / w.groupby(d["dep"]).sum()
    t = d[["region", "mes"]].assign(vw=(v - d["dep"].map(nivel)) * w, w=w)
    g = t.groupby(["region", "mes"]).agg(vw=("vw", "sum"), w=("w", "sum"), compras=("w", "size")).reset_index()
    g = g[g["compras"] >= h.MINIMO_HOGARES]
    return g.assign(v=g["vw"] / g["w"])[["region", "mes", "v"]]


def tabla(hogares: pd.DataFrame, precio: pd.DataFrame, alimentos=tuple(h.ALIMENTOS)) -> pd.DataFrame:
    """Una fila por alimento, región y mes: `y` kilos, `v` lo pagado por kilo y `x` precio de mercado, en log; `n`, hogares."""
    f = hogares.assign(region=hogares["dep"].map(REGION))
    partes = []
    for a in alimentos:
        c = h.celdas(f, a, ("region", "mes"))
        c = c[c["kilos"] > 0]
        partes.append(c.assign(y=np.log(c["kilos"]), alimento=a).merge(_pagado(f, a), on=["region", "mes"]))
    return pd.concat(partes).merge(precio, on=["alimento", "region", "mes"]).drop(columns="kilos").reset_index(drop=True)


def _grupos(t: pd.DataFrame, por_ano: bool) -> list[np.ndarray]:
    llaves = [t["alimento"] + t["region"] + t["mes"].str[5:], t["region"] + t["mes"]] + ([t["alimento"] + t["mes"].str[:4]] if por_ano else [])
    return [pd.factorize(k)[0] for k in llaves]


def bloques(mes: pd.Series) -> np.ndarray:
    """Los meses seguidos no son casos distintos: de tres en tres, y el país entero junto."""
    return ((mes.str[:4].astype(int) * 12 + mes.str[5:].astype(int) - 1) // MESES_DE_BLOQUE).to_numpy()


def ajusta(t: pd.DataFrame, que: tuple[str, ...] = ("y",), por_ano: bool = False) -> tuple[np.ndarray, np.ndarray, list[str], int]:
    """Pendientes de cada columna de `que` sobre el precio, una por alimento, y la covarianza de todas juntas."""
    alimentos = sorted(t["alimento"].unique())
    suyo = (t["alimento"].to_numpy()[:, None] == np.array(alimentos)).astype(float)
    n = t["n"].to_numpy(float)
    m = h._quita(np.column_stack([t[list(que)], suyo * t[["x"]].to_numpy()]), n, _grupos(t, por_ano))
    q, x = m[:, :len(que)], m[:, len(que):]
    inversa = np.linalg.inv(x.T @ (x * n[:, None]))
    b = inversa @ (x.T @ (q * n[:, None]))
    resto = (q - x @ b) * n[:, None]
    notas = np.column_stack([(x * resto[:, [j]]) @ inversa for j in range(len(que))])
    suma = pd.DataFrame(notas).groupby(bloques(t["mes"])).sum().to_numpy()
    g = len(suma)
    return b.T.ravel(), suma.T @ suma * g / (g - 1), alimentos, g


def pasos(t: pd.DataFrame) -> pd.DataFrame:
    """Cuánto sube lo pagado por cada 1 % del mercado. Se queda el alimento cuyo rango deja fuera el 0, con F de 10 o más."""
    b, cov, alimentos, g = ajusta(t, ("v",))
    ee = np.sqrt(np.diag(cov))
    medio = student.ppf(0.975, g - 1) * ee
    r = pd.DataFrame({"paso": b, "ee": ee, "li95": b - medio, "ls95": b + medio, "F": (b / ee) ** 2}, index=alimentos)
    return r.assign(queda=(r["li95"] > 0) & (r["F"] >= F_MINIMA))


def rachas(pais: pd.Series) -> int:
    """Cuántas veces el país se aparta una desviación o más, contando una vez los meses seguidos de un mismo lado."""
    lado = np.sign(pais) * (pais.abs() > pais.std())
    return int(((lado != 0) & (lado != lado.shift())).sum())


def casos(t: pd.DataFrame) -> pd.DataFrame:
    """Casos por alimento, solo con precios: región y año según su peso, y rachas del país de un mismo lado."""
    n, sale = t["n"].to_numpy(float), {}
    x = t.assign(x=h._quita(t[["x"]].to_numpy(), n, _grupos(t, False))[:, 0], ano=t["mes"].str[:4])
    x["w"] = n * x["x"] ** 2
    for a, d in x.groupby("alimento"):
        parte = d.groupby(["region", "ano"])["w"].sum() / d["w"].sum()
        pais = d.groupby("mes")["x"].mean()
        sale[a] = {"region_ano": 1 / (parte ** 2).sum(), "rachas": rachas(pais),
                   "ano_mayor": parte.groupby("ano").sum().max(), "region_mayor": parte.groupby("region").sum().max()}
    return pd.DataFrame(sale).T


def promedio(t: pd.DataFrame, quedan: list[str], por_ano: bool = False) -> tuple[float, float]:
    """El número principal: el promedio de las pendientes de los alimentos que quedan, y su error."""
    b, cov, alimentos, _ = ajusta(t, ("y",), por_ano)
    w = np.isin(alimentos, quedan) / len(quedan)
    return float(w @ b), float(np.sqrt(w @ cov @ w))


def rango_dividido(b: float, paso: float, vb: float, vp: float, cbp: float, critico: float) -> tuple[float, float]:
    """Los valores r que no se pueden descartar: |b - r·paso| dentro de su error (Anderson y Rubin). Sin límites si el paso es débil."""
    a, m, c = paso ** 2 - critico ** 2 * vp, b * paso - critico ** 2 * cbp, b ** 2 - critico ** 2 * vb
    if a <= 0:
        return -np.inf, np.inf
    medio = np.sqrt(m ** 2 - a * c)
    return (m - medio) / a, (m + medio) / a


def tamanos(t: pd.DataFrame, quedan: list[str]) -> pd.DataFrame:
    """`b` y `b` entre el paso, de cada alimento que queda y de su promedio, con su rango."""
    b, cov, alimentos, g = ajusta(t, ("y", "v"))
    k, critico, sale = len(alimentos), student.ppf(0.975, g - 1), {}
    pesos = {a: (np.array(alimentos) == a).astype(float) for a in quedan} | {"promedio": np.isin(alimentos, quedan) / len(quedan)}
    for a, w in pesos.items():
        L = np.array([np.r_[w, np.zeros(k)], np.r_[np.zeros(k), w]])
        (by, bv), c = L @ b, L @ cov @ L.T
        medio = critico * np.sqrt(c[0, 0])
        li, ls = rango_dividido(by, bv, c[0, 0], c[1, 1], c[0, 1], critico)
        sale[a] = {"b": by, "ee": np.sqrt(c[0, 0]), "li95": by - medio, "ls95": by + medio, "dividido": by / bv, "div_li": li, "div_ls": ls}
    return pd.DataFrame(sale).T


def con_otros_anos(t: pd.DataFrame, precio: pd.DataFrame, mapa: dict[str, str]) -> pd.DataFrame:
    """La misma tabla con el precio que hubo en otro año, todas las regiones y alimentos juntos."""
    u = t.drop(columns="x").assign(_m=t["mes"].map(lambda m: mapa[m[:4]] + m[4:]))
    return u.merge(precio.rename(columns={"mes": "_m"}), on=["alimento", "region", "_m"]).drop(columns="_m")


def azar(t: pd.DataFrame, precio: pd.DataFrame, quedan: list[str], mapas: list[dict[str, str]]) -> pd.DataFrame:
    """Con cada mapa de otros años: el promedio, su distancia a cero en errores, y la mayor de un solo alimento."""
    sale = []
    for m in mapas:
        u = con_otros_anos(t, precio, m)
        b, cov, alimentos, _ = ajusta(u)
        w, ee = np.isin(alimentos, quedan), np.sqrt(np.diag(cov))
        p = w / len(quedan)
        sale.append({"b": p @ b, "t": abs(p @ b) / np.sqrt(p @ cov @ p), "mayor": np.abs(b / ee)[w].max()})
    return pd.DataFrame(sale)


def _p(verdad: float, sale: pd.Series) -> float:
    return float((1 + (sale >= abs(verdad)).sum()) / (1 + len(sale)))


def versiones(t: pd.DataFrame, quedan: list[str]) -> pd.Series:
    """El promedio sin cada año, sin cada región, y mirando solo dentro de cada año."""
    v = {"principal": promedio(t, quedan)[0], "alimento por año": promedio(t, quedan, por_ano=True)[0]}
    v |= {f"sin {a}": promedio(t[t["mes"].str[:4] != a], quedan)[0] for a in ANOS}
    return pd.Series(v | {f"sin {z}": promedio(t[t["region"] != z], quedan)[0] for z in sorted(t["region"].unique())})


def _contra_lo_usual(antes: pd.DataFrame, nuevo: pd.DataFrame) -> pd.DataFrame:
    """Precio nuevo menos el promedio de la misma región y mes en los años de antes. Si hay kilos, también los kilos."""
    llave, que = ["alimento", "region", "del_ano"], [c for c in ("x", "y") if c in nuevo]
    usual = antes.assign(del_ano=antes["mes"].str[5:]).groupby(llave)[que].mean().add_prefix("usual_").reset_index()
    t = nuevo.assign(del_ano=nuevo["mes"].str[5:]).merge(usual, on=llave)
    return t.assign(**{f"d{c}": t[c] - t[f"usual_{c}"] for c in que})


def _por_alimento(t: pd.DataFrame, alimentos: list[str]) -> np.ndarray:
    """El precio de cada alimento en su columna, sin lo que mueve a los ocho en esa región y mes."""
    suyo = (t["alimento"].to_numpy()[:, None] == np.array(alimentos)).astype(float)
    return h._quita(suyo * t[["dx"]].to_numpy(), t["n"].to_numpy(float), [pd.factorize(t["region"] + t["mes"])[0]])


def prediccion(antes: pd.DataFrame, nuevo: pd.DataFrame) -> pd.DataFrame:
    """Lo que se espera ver en los años nuevos, solo con sus precios: cambio de los kilos frente a los otros alimentos, en log."""
    b, cov, alimentos, g = ajusta(antes)
    t = _contra_lo_usual(antes, nuevo)
    x, critico, sale = _por_alimento(t, alimentos), student.ppf(0.975, g - 1), []
    for (a, ano), d in t.groupby(["alimento", t["mes"].str[:4]]):
        w = np.average(x[d.index], axis=0, weights=d["n"])
        ee = np.sqrt(w @ cov @ w)
        sale.append({"alimento": a, "ano": ano, "precio": w[alimentos.index(a)], "kilos": w @ b, "li95": w @ b - critico * ee, "ls95": w @ b + critico * ee})
    return pd.DataFrame(sale).set_index(["alimento", "ano"])


def examen(antes: pd.DataFrame, nuevo: pd.DataFrame) -> pd.Series:
    """Una sola pendiente entre lo que pasó y lo calculado, los alimentos juntos: 1 si acierta, 0 si el precio no dice nada.

    El rango junta el error de los meses nuevos, por bloques, con el de las pendientes calculadas antes.
    """
    b, cov, alimentos, _ = ajusta(antes)
    t = _contra_lo_usual(antes, nuevo)
    n = t["n"].to_numpy(float)
    x = _por_alimento(t, alimentos)
    dy = h._quita(t[["dy"]].to_numpy(), n, [pd.factorize(t["region"] + t["mes"])[0]])[:, 0]
    calculado = x @ b
    fuerza = (n * calculado ** 2).sum()
    pendiente = (n * calculado * dy).sum() / fuerza
    notas = pd.Series(n * calculado * (dy - pendiente * calculado)).groupby(bloques(t["mes"])).sum()
    g = len(notas)
    de_b = (x * (n * calculado)[:, None]).sum(axis=0) / fuerza
    ee = np.sqrt((notas ** 2).sum() / fuerza ** 2 * g / (g - 1) + de_b @ cov @ de_b)
    medio = student.ppf(0.975, g - 1) * ee
    return pd.Series({"pendiente": pendiente, "li95": pendiente - medio, "ls95": pendiente + medio, "bloques": g,
                      "dice": h.veredicto(pendiente - medio, pendiente + medio)})


def informe(t: pd.DataFrame, precio: pd.DataFrame) -> dict[str, pd.DataFrame | pd.Series]:
    s = pasos(t)
    quedan = list(s.index[s["queda"]])
    todos = sorted(precio["mes"].str[:4].unique())
    sale = azar(t, precio, quedan, h.cambia_anos(list(ANOS), todos))
    solo = [x for x in todos if x < str(h.EXAMEN)]
    cerca = azar(t, precio, quedan, h.cambia_anos(list(ANOS), solo))
    b, ee = promedio(t, quedan)
    r = tamanos(t, quedan)
    r["p"] = [_p(x, sale["mayor"]) for x in (r["b"] / r["ee"])[:-1]] + [_p(b / ee, sale["t"])]
    resumen = pd.Series({"mapas": len(sale), "p": _p(b / ee, sale["t"]), "mapas sin 2025 ni 2026": len(cerca), "p con ellos": _p(b / ee, cerca["t"]),
                         "menor que se vería": 2.8 * sale["b"].std()})
    return {"pasos": s, "respuesta": r, "azar": resumen, "versiones": versiones(t, quedan)}
