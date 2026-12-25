"""Ajusta y prueba hacia atrás el modelo de dengue por distrito (``enso.tablero.den_modelo``).

    pip install -r requirements-dengue.txt
    python -m tools.dengue_fuentes observatorio --carpeta /tmp/dengue     # 25 libros del CDC, unos 12 minutos
    python -m tools.dengue_fuentes censo --carpeta /tmp/dengue
    python -m tools.dengue_entrena --carpeta /tmp/dengue --escribir

Escribe ``den_base.json`` (lo fijo de cada distrito) y ``den_modelo.json`` (los coeficientes y sus aciertos hacia atrás).
Los rasgos salen de ``den_modelo.rasgos``, el mismo código que corre cada día.

Cómo se prueba: para cada año desde 2021 se ajusta solo con lo anterior y se pronostica ese año cada cuatro semanas. La
última semana se ve incompleta y las casillas de 1 a 4 casos van tapadas, como el día en que se emite. Nada de lo que pasó
después entra en un ajuste. Los mapas de casos con los que se compara sí usan los números completos: es la vara más alta. La
población es la del censo 2025 para todos los años: un solo conteo oficial, con los distritos nuevos (los cálculos usan tasas
gruesas).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path
from typing import NamedTuple

import numpy as np
from scipy.optimize import minimize
from scipy.special import digamma, gammaln
from scipy.stats import nbinom

from enso.tablero import den_modelo as dm
from enso.tablero.den_lista import P_MINIMA, PRIVADO, TAPADO
from enso.tablero.ext_salud import _domingo_1
from tools.dengue_fuentes import libro

#: Primer año con casos y primer año que se pronostica.
DESDE, PRUEBA = 2018, 2021
#: El periodo: de la segunda a la quinta semana después de la última cerrada (las cuatro próximas completas).
INICIO, FIN = 2, 5
#: Lo que se ve al emitir de la última semana y de la anterior: media y desvío entre departamentos (Sala diaria, dic. 2026).
VISTO = ((0.80, 0.12), (0.95, 0.03))
CADA = 2            # semanas entre orígenes de ajuste
FONDO_CASOS = 50.0
MUESTRA_CERO = 0.05  # de los distritos sin casos alrededor basta uno de cada veinte, con peso 20
LISTAS = (20, 50, 100)


class Panel(NamedTuple):
    codigos: list
    semanas: list        # (año, semana) de cada fila
    casos: np.ndarray    # semana × distrito
    temperatura: np.ndarray  # 52 × distrito, habitual


# --- Datos ---------------------------------------------------------------------------------------------------------------

def semanas_de(desde: int, hasta: int) -> list[tuple[int, int]]:
    return [(a, s + 1) for a in range(desde, hasta + 1) for s in range((_domingo_1(a + 1) - _domingo_1(a)).days // 7)]


def _libro(ruta: Path) -> list[tuple]:
    return libro(ruta, ("UBIGEO", "Ano", "Semana", "Casos", "tmean_clima"))


def lee_libros(carpeta: Path, corte: tuple[int, int], procesos: int = 4) -> Panel:
    """La hoja ``Distrito`` de cada libro. Tras el corte la fuente rellena con ceros: esas semanas no se leen."""
    semanas = semanas_de(DESDE, corte[0])
    semanas = semanas[:semanas.index(corte) + 1]
    fila = {s: i for i, s in enumerate(semanas)}
    with ProcessPoolExecutor(procesos) as grupo:
        filas = [(str(r[0]).zfill(6), *r[1:]) for libro in grupo.map(_libro, sorted(carpeta.glob("*_TOTAL.xlsx"))) for r in libro]
    codigos = sorted({r[0] for r in filas})
    casos, calor = _reparte(filas, fila, {c: i for i, c in enumerate(codigos)}, corte[0] - 1)
    for nombre, m in (("casos", casos), ("temperatura habitual", calor)):
        if np.isnan(m).any():
            raise SystemExit(f"Falta {nombre} en {int(np.isnan(m).sum())} casillas: un libro bajó incompleto")
    return Panel(codigos, semanas, casos, calor)


def _reparte(filas: list[tuple], fila: dict, col: dict, anio_calor: int) -> tuple[np.ndarray, np.ndarray]:
    """(casos por semana y distrito, temperatura habitual por semana del año y distrito). Lo que no llegó queda en NaN."""
    casos, calor = np.full((len(fila), len(col)), np.nan), np.full((52, len(col)), np.nan)
    for codigo, anio, semana, n, grados in filas:
        if (anio, semana) in fila:
            casos[fila[anio, semana], col[codigo]] = n
        if anio == anio_calor and semana <= 52:
            calor[semana - 1, col[codigo]] = grados
    return casos, calor


def armonicos(serie: np.ndarray) -> tuple[np.ndarray, float]:
    """Media y dos armónicos de la temperatura habitual de cada distrito, y el error más grande."""
    x = 2 * math.pi * np.arange(1, 53) / 52
    a = np.column_stack([np.ones(52), np.cos(x), np.sin(x), np.cos(2 * x), np.sin(2 * x)])
    b = np.linalg.lstsq(a, serie, rcond=None)[0]
    return b.T, float(np.abs(a @ b - serie).max())


def centros(codigos: list[str]) -> np.ndarray:
    import gzip

    limites = json.loads(gzip.decompress((dm.DATOS.parent.parent / "data" / "limites-ign.json.gz").read_bytes()))["districts"]
    cajas = np.array([limites[c]["bbox"] for c in codigos]) / 1e4
    return np.column_stack([(cajas[:, 1] + cajas[:, 3]) / 2, (cajas[:, 0] + cajas[:, 2]) / 2])


# --- Rasgos por origen ---------------------------------------------------------------------------------------------------

class Tabla(NamedTuple):
    origen: np.ndarray
    distrito: np.ndarray
    fuentes: np.ndarray
    propio: np.ndarray
    entra: np.ndarray
    conocido4: np.ndarray  # las cuatro últimas semanas con las casillas de 1 a 4 tapadas, como las ve el modelo
    ult2: np.ndarray       # dos y cuatro semanas con los números completos, para los mapas
    ult4: np.ndarray
    y: np.ndarray


def toma(d: Tabla, i: np.ndarray) -> Tabla:
    return Tabla(*(c[i] for c in d))


def _fondo(casos: np.ndarray, t: int) -> np.ndarray:
    """De 1 a 4 casos en esos años cuentan como 2,5: el número va en un archivo público, y así no los descubre."""
    n = casos[max(0, t - 259):max(0, t - 51)].sum(0)
    return np.minimum(1.0, np.where((n > 0) & (n < 5), 2.5, n) / FONDO_CASOS)


def _visto(casos: np.ndarray, t: int, dep: np.ndarray, azar) -> tuple[np.ndarray, np.ndarray]:
    """Las 12 semanas hasta ``t`` como se verían al emitir, corregidas por lo que falta en promedio: (completas, tapadas)."""
    v, parte = casos[t - dm.SEMANAS + 1:t + 1].copy(), np.ones((dm.SEMANAS, 1))
    for atras, (media, desvio) in enumerate(VISTO):
        q = np.clip(azar.normal(media, desvio, dep.max() + 1), 0.2, 1.0)[dep]
        v[-1 - atras], parte[-1 - atras] = azar.binomial(v[-1 - atras].astype(int), q), media
    return v / parte, np.where((v > 0) & (v < PRIVADO), TAPADO, v) / parte


def _origen(x) -> tuple:
    """Los rasgos de todos los distritos en una semana, con el código que corre cada día."""
    t, (completo, tapado), semana, lugares, cerca = x
    r = dm.rasgos(tapado.T.tolist(), semana, lugares, cerca)
    return (np.full(len(r), t), np.arange(len(r)), np.array([q.fuentes for q in r]), np.array([q.propio for q in r]),
            np.array([q.entra for q in r]), np.array([q.ult4 for q in r]), completo[-2:].sum(0), completo[-4:].sum(0))


def arma_tabla(p: Panel, pob: np.ndarray, xy: np.ndarray, calor: np.ndarray, procesos: int = 4) -> Tabla:
    dep = np.unique([c[:2] for c in p.codigos], return_inverse=True)[1]
    azar, tareas = np.random.default_rng(20261225), []
    fijos = [dm.Distrito(c, xy[i, 0], xy[i, 1], float(pob[i]), 0.0, tuple(calor[i])) for i, c in enumerate(p.codigos)]
    cerca = dm.vecinos(fijos)
    for t in range(p.semanas.index((DESDE, 13)), len(p.semanas), CADA):
        lugares = [d._replace(fondo=float(f)) for d, f in zip(fijos, _fondo(p.casos, t))]
        tareas.append((t, _visto(p.casos, t, dep, azar), p.semanas[t][1], lugares, cerca))
    with ProcessPoolExecutor(procesos) as grupo:
        partes = list(grupo.map(_origen, tareas, chunksize=4))
    cols = [np.concatenate(c) for c in zip(*partes)]
    y = np.concatenate([_despues(p.casos, t[0]) for t in tareas])
    return Tabla(*cols, y)


def _despues(casos: np.ndarray, t: int) -> np.ndarray:
    """Los casos del periodo pronosticado, o hueco si todavía no terminó de notificarse (dos semanas más)."""
    if t + FIN + 2 >= len(casos):
        return np.full(casos.shape[1], np.nan)
    return casos[t + INICIO:t + FIN + 1].sum(0)


# --- Ajuste --------------------------------------------------------------------------------------------------------------

N, A, B = len(dm.PROPIAS) + len(dm.ENTRAN), len(dm.MOD_PROPIO), len(dm.MOD_ENTRA)
PROPIA = np.arange(N) < len(dm.PROPIAS)


def _exp_acotada(x: np.ndarray, menor: float, mayor: float) -> tuple[np.ndarray, np.ndarray]:
    """``exp(x)`` con ``x`` entre dos topes, y dónde no los toca: ahí, y solo ahí, su derivada no es cero."""
    v = np.clip(x, menor, mayor)
    return np.exp(v), v == x


def costo(q: np.ndarray, d: Tabla, w: np.ndarray, pena: float = 2e-4) -> tuple[float, np.ndarray]:
    """Menos la verosimilitud media de la binomial negativa, y su gradiente."""
    c = d.fuentes * np.exp(q[:N])
    e1, libre1 = _exp_acotada(d.propio @ q[N:N + A], -3, 3)
    e2, libre2 = _exp_acotada(d.entra @ q[N + A:N + A + B], -4, 4)
    m1, m2 = e1 * c[:, PROPIA].sum(1), e2 * c[:, ~PROPIA].sum(1)
    mu = m1 + m2 + 1e-4
    lm = np.log(mu + 0.1)
    k, libre_k = _exp_acotada(q[-2] + q[-1] * lm, -5, 6)
    ll = gammaln(d.y + k) - gammaln(k) - gammaln(d.y + 1) + k * np.log(k / (k + mu)) + d.y * np.log(mu / (k + mu))
    dk = libre_k * (digamma(d.y + k) - digamma(k) + np.log(k / (k + mu)) + 1 - (d.y + k) / (k + mu)) * k
    dmu = w * ((d.y - mu) / (mu * (1 + mu / k)) + dk * q[-1] / (mu + 0.1))
    g = np.r_[np.where(PROPIA, (dmu * e1) @ c, (dmu * e2) @ c), (dmu * m1 * libre1) @ d.propio, (dmu * m2 * libre2) @ d.entra,
              (w * dk).sum(), (w * dk * lm).sum()]
    mod = np.r_[np.zeros(N), q[N:N + A + B], 0, 0]
    return -(w * ll).sum() / w.sum() + pena * (mod ** 2).sum(), -g / w.sum() + 2 * pena * mod


def ajusta(d: Tabla, semilla: int) -> np.ndarray:
    azar = np.random.default_rng(semilla)
    vivo = (d.fuentes[:, :5].sum(1) > 0) | (d.y > 0)
    i = vivo | (azar.random(len(d.y)) < MUESTRA_CERO)
    x0 = np.r_[np.log(np.full(N, 0.12)), np.zeros(A + B), -1.5, 0.5]
    limites = [(-9, 4)] * N + [(-3, 3)] * (A + B) + [(-4, 4), (-1, 1.5)]
    r = minimize(costo, x0, args=(toma(d, i), np.where(vivo[i], 1.0, 1 / MUESTRA_CERO)), jac=True, method="L-BFGS-B",
                 bounds=limites, options={"maxiter": 500})
    if not r.success:
        raise SystemExit(f"El ajuste no convergió: {r.message}")
    return r.x


def coeficientes(q: np.ndarray) -> dict:
    r = [round(float(v), 4) for v in q]
    return {"pesos": dict(zip(dm.PROPIAS + dm.ENTRAN, r[:N])), "propio": dict(zip(dm.MOD_PROPIO, r[N:N + A])),
            "entra": dict(zip(dm.MOD_ENTRA, r[N + A:N + A + B])), "dispersion": {"constante": r[-2], "pendiente": r[-1]}}


class Pronostico(NamedTuple):
    mu: np.ndarray
    k: np.ndarray
    p: np.ndarray


def pronostica(q: np.ndarray, d: Tabla) -> Pronostico:
    m = dm.modelo({"coeficientes": coeficientes(q)})
    r = [m.espera(dm.Rasgos(0, 0, 0, 0, tuple(f), tuple(a), tuple(b)))
         for f, a, b in zip(d.fuentes.tolist(), d.propio.tolist(), d.entra.tolist())]
    return Pronostico(*(np.array(c) for c in zip(*((e.casos, e.dispersion, e.p_brote) for e in r))))


def ajusta_repetir(d: Tabla) -> np.ndarray:
    """La vara de quien pronostica: «las próximas cuatro semanas serán como las últimas», con su propia incertidumbre
    (binomial negativa ajustada con los mismos años que el modelo)."""
    x, y = d.ult4, d.y

    def cuesta(q: np.ndarray) -> float:
        mu, k = _repetido(q, x)
        return -float((gammaln(y + k) - gammaln(k) - gammaln(y + 1) + k * np.log(k / (k + mu)) + y * np.log(mu / (k + mu))).mean())
    r = minimize(cuesta, np.array([0.0, 0.0, -1.0, 0.5]), method="L-BFGS-B", bounds=[(-3, 3), (-6, 6), (-4, 4), (-1, 1.5)])
    if not r.success:
        raise SystemExit(f"La vara de repetir no convergió: {r.message}")
    return r.x


def _repetido(q: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mu = np.exp(q[0]) * x + np.exp(q[1])
    return mu, np.exp(np.clip(q[2] + q[3] * np.log(mu + 0.1), -5, 6))


#: Los intervalos centrales con los que se puntúa: 50, 80 y 95 %.
INTERVALOS = (0.5, 0.2, 0.05)


def error_wis(y: np.ndarray, mu: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Error ponderado de intervalos (Bracher y otros, 2021) de cada pronóstico, en logaritmo de casos + 1 como recomiendan
    para epidemias (Bosse y otros, 2023): cuenta parejo a un distrito de 50 casos y a uno de 5 000. Menos es mejor."""
    def cuantil(a: float) -> np.ndarray:
        return np.log1p(nbinom.ppf(a, k, k / (k + mu)))
    v, total = np.log1p(y), 0.5 * np.abs(np.log1p(y) - cuantil(0.5))
    for a in INTERVALOS:
        lo, hi = cuantil(a / 2), cuantil(1 - a / 2)
        total += a / 2 * (hi - lo) + np.maximum(lo - v, 0) + np.maximum(v - hi, 0)
    return total / (len(INTERVALOS) + 0.5)


# --- Prueba hacia atrás --------------------------------------------------------------------------------------------------

def _primeros(v: np.ndarray, n: int) -> np.ndarray:
    return np.argsort(-v, kind="stable")[:n]


def _mas_casos(d: Tabla, f: Pronostico, n: int) -> dict:
    """La lista «más casos» tal como sale: hasta ``n`` distritos de los que ya tenían 10 casos o más, por lo esperado. En semanas
    tranquilas son menos. Los mapas y el tope, con igual número de distritos y con cualquiera del país."""
    con_casos = np.flatnonzero(d.conocido4 >= dm.POCOS)
    sale = con_casos[_primeros(f.mu[con_casos], n)]
    de_la_lista = {"modelo": sale, **{k: _primeros(v, len(sale)) for k, v in (("mapa", d.ult4), ("mapaDos", d.ult2), ("tope", d.y))}}
    return {f"distritos{n}": len(sale), **{f"{k}{n}": d.y[v].sum() for k, v in de_la_lista.items()}}


def fila_origen(d: Tabla, f: Pronostico) -> dict:
    """Una fecha: qué parte de los casos captó cada lista y cuántos de los brotes que empezaron encontró."""
    out = {"casos": float(d.y.sum())}
    for n in LISTAS:
        out |= _mas_casos(d, f, n)
    i = d.conocido4 < dm.POCOS
    empieza, p, u4, u2 = d.y[i] >= dm.BROTE, f.p[i], d.ult4[i], d.ult2[i]
    out["inicios"] = empieza.sum()
    for n in LISTAS:
        out |= {f"modeloInicio{n}": empieza[_primeros(p, n)].sum(), f"mapaInicio{n}": empieza[_primeros(u4, n)].sum(),
                f"mapaDosInicio{n}": empieza[_primeros(u2, n)].sum()}
    return {c: float(v) for c, v in {**out, **_publicada(empieza, p, u4, u2), **_bandas(empieza, p)}.items()}


def _publicada(empieza: np.ndarray, p: np.ndarray, u4: np.ndarray, u2: np.ndarray) -> dict:
    """La lista «puede empezar» tal como sale: todos los que llegan a ``P_MINIMA``. Los mapas, con igual número de distritos."""
    n = int((p >= P_MINIMA).sum())
    return {"publicados": n, "hallados": empieza[_primeros(p, n)].sum(), "mapaHallados": empieza[_primeros(u4, n)].sum(),
            "mapaDosHallados": empieza[_primeros(u2, n)].sum()}


def _bandas(empieza: np.ndarray, p: np.ndarray) -> dict:
    en = {j: (p >= lo) & (p < hi) for j, (lo, hi) in enumerate(zip(BANDAS_P, BANDAS_P[1:]))}
    return {**{f"marcados_{j}": i.sum() for j, i in en.items()}, **{f"empezaron_{j}": empieza[i].sum() for j, i in en.items()}}


class Detalle(NamedTuple):
    """Una fila por distrito y fecha pronosticada."""
    anio: np.ndarray
    origen: np.ndarray
    conocido4: np.ndarray
    y: np.ndarray
    mu: np.ndarray
    error: np.ndarray
    error_repetir: np.ndarray


def _anio(x) -> tuple:
    anio, corte, tabla, origenes = x
    antes = toma(tabla, (tabla.origen + FIN < corte) & ~np.isnan(tabla.y))
    q, rep, filas, detalle = ajusta(antes, anio), ajusta_repetir(antes), [], []
    for t in origenes:
        d = toma(tabla, tabla.origen == t)
        f = pronostica(q, d)
        filas.append({"anio": anio, "origen": int(t), **fila_origen(d, f)})
        detalle.append((np.full(len(f.mu), anio), d.origen, d.conocido4, d.y, f.mu, error_wis(d.y, f.mu, f.k), error_wis(d.y, *_repetido(rep, d.ult4))))
    return q, filas, [np.concatenate(c) for c in zip(*detalle)]


def _origenes(p: Panel, tabla: Tabla, anio: int) -> list[int]:
    """Uno cada cuatro semanas del año, de los que ya tienen el periodo completo."""
    i0, completos = p.semanas.index((anio, 1)), np.unique(tabla.origen[~np.isnan(tabla.y)]).tolist()
    return [t for t in completos if p.semanas[t][0] == anio and (t - i0) % 4 < CADA]


def retroprueba(p: Panel, tabla: Tabla, procesos: int = 4) -> tuple[dict, list[dict], Detalle]:
    tareas = [(a, p.semanas.index((a, 1)), tabla, _origenes(p, tabla, a)) for a in range(PRUEBA, p.semanas[-1][0] + 1)]
    with ProcessPoolExecutor(procesos) as grupo:
        partes = list(grupo.map(_anio, tareas))
    ajustes = {t[0]: x[0] for t, x in zip(tareas, partes)}
    return ajustes, [f for x in partes for f in x[1]], Detalle(*(np.concatenate(c) for c in zip(*(x[2] for x in partes))))


def _bloques(n: int, bloque: int = 6, veces: int = 2000):
    """Remuestras de fechas en bloques de seis seguidas: los distritos de una misma fecha no son pruebas independientes."""
    azar = np.random.default_rng(0)
    for _ in range(veces):
        yield np.concatenate([np.arange(s, s + bloque) % n for s in azar.integers(0, n, n // bloque + 1)])[:n]


def razon(filas: list[dict], arriba: str, abajo: str, menos: str | None = None) -> list[float]:
    """``(arriba - menos) / abajo`` en todas las fechas, y su intervalo del 95 %."""
    a, c = (np.array([f[k] for f in filas]) for k in (arriba, abajo))
    a = a - np.array([f[menos] for f in filas]) if menos else a
    difs = [a[i].sum() / c[i].sum() for i in _bloques(len(a)) if c[i].sum()]
    return [round(float(v), 3) for v in (a.sum() / c.sum(), *np.percentile(difs, [2.5, 97.5]))]


def _parte(filas: list[dict], arriba: str, abajo: str) -> float:
    return round(sum(f[arriba] for f in filas) / sum(f[abajo] for f in filas), 3)


def listas(filas: list[dict]) -> dict:
    alto = {str(n): {k: _parte(filas, f"{k}{n}", "casos") for k in ("modelo", "mapa", "mapaDos", "tope")} for n in LISTAS}
    entra = {str(n): {k: _parte(filas, f"{k}Inicio{n}", "inicios") for k in ("modelo", "mapa", "mapaDos")} for n in LISTAS}
    return {"origenes": len(filas), "casos": int(sum(f["casos"] for f in filas)), "inicios": int(sum(f["inicios"] for f in filas)),
            "alto": alto, "entra": entra}


def del_anio(filas: list[dict]) -> dict:
    """Las listas de un solo año y «puede empezar» tal como se publica. Sin intervalo: son once o trece fechas."""
    parte = {k: _parte(filas, h, "inicios") for k, h in (("modelo", "hallados"), ("mapa", "mapaHallados"), ("mapaDos", "mapaDosHallados"))}
    return {**listas(filas), "publicada": {"marcados": int(sum(f["publicados"] for f in filas)), **parte}}


def por_fecha(filas: list[dict], clave: str) -> dict:
    """Con cuántos distritos salió una lista: la vez que menos, la de en medio y la que más."""
    n = sorted(int(f[clave]) for f in filas)
    return {"menos": n[0], "mediana": n[len(n) // 2], "mas": n[-1]}


def publicada(filas: list[dict]) -> dict:
    """Qué hizo la lista «puede empezar» tal como se publica, contra un mapa de casos con el mismo número de distritos."""
    return {"desdeP": P_MINIMA, "marcados": int(sum(f["publicados"] for f in filas)), "porFecha": por_fecha(filas, "publicados"),
            "hallados": int(sum(f["hallados"] for f in filas)), "parte": razon(filas, "hallados", "inicios"),
            "mapa": razon(filas, "mapaHallados", "inicios"), "mapaDos": razon(filas, "mapaDosHallados", "inicios"),
            "ventaja": {m: razon(filas, "hallados", "inicios", f"{m}Hallados") for m in ("mapa", "mapaDos")},
            "empezaron": razon(filas, "hallados", "publicados")}


BANDAS_P = (0.05, 0.1, 0.2, 0.3, 1.01)
BANDAS_CASOS = (0, 10, 30, 100, 300, 1e9)


def bandas_p(filas: list[dict]) -> list[dict]:
    """Por banda de probabilidad: cuántos distritos se marcaron, en cuántos empezó de verdad y el intervalo de esa parte."""
    return [{"desde": lo, "hasta": min(hi, 1), "marcados": int(sum(f[f"marcados_{j}"] for f in filas)),
             "empezaron": int(sum(f[f"empezaron_{j}"] for f in filas)), "intervalo": razon(filas, f"empezaron_{j}", f"marcados_{j}")[1:]}
            for j, (lo, hi) in enumerate(zip(BANDAS_P, BANDAS_P[1:]))]


def _p10_p90(r: np.ndarray) -> tuple[float, float]:
    a, b = np.percentile(r, [10, 90])
    return float(a), float(b)


def cobertura(d: Detalle, i: np.ndarray) -> list[float]:
    """En qué parte cayó lo ocurrido dentro del rango, si el rango de cada año se saca de los demás años; y su intervalo."""
    r, dentro = d.y[i] / d.mu[i], np.zeros(i.sum(), dtype=bool)
    for a in np.unique(d.anio[i]):
        este = d.anio[i] == a
        lo, hi = _p10_p90(r[~este])
        dentro[este] = (r[este] >= lo) & (r[este] <= hi)
    fechas = np.unique(d.origen)
    filas = [{"dentro": dentro[d.origen[i] == t].sum(), "n": (d.origen[i] == t).sum()} for t in fechas]
    return razon(filas, "dentro", "n")


def bandas_casos(d: Detalle) -> list[dict]:
    """Entre qué y qué cayó lo ocurrido frente a lo esperado, 8 de cada 10 veces, donde ya había 10 casos o más."""
    out = []
    for lo, hi in zip(BANDAS_CASOS, BANDAS_CASOS[1:]):
        i = (d.conocido4 >= dm.POCOS) & (d.mu >= lo) & (d.mu < hi)
        p10, p90 = _p10_p90(d.y[i] / d.mu[i])
        out.append({"desde": lo, "n": int(i.sum()), "p10": round(p10, 2), "p90": round(p90, 2), "cobertura": cobertura(d, i)})
    return out


def error(d: Detalle) -> dict:
    """El error del pronóstico entero, con su incertidumbre, entre el de repetir las últimas cuatro semanas: menos de 1 es
    mejor. Donde ya había 10 casos o más."""
    i = d.conocido4 >= dm.POCOS
    filas = [{"anio": int(d.anio[j][0]), "uno": d.error[j].sum(), "otro": d.error_repetir[j].sum()} for t in np.unique(d.origen) if (j := i & (d.origen == t)).any()]
    return {"n": int(i.sum()), "contraRepetir": razon(filas, "uno", "otro"),
            "porAnio": {str(a): razon([f for f in filas if f["anio"] == a], "uno", "otro")[0] for a in sorted({f["anio"] for f in filas})}}


# --- Archivos ------------------------------------------------------------------------------------------------------------

def _aciertos(filas: list[dict], det: Detalle) -> dict:
    return {**listas(filas), "porAnio": {str(a): del_anio([f for f in filas if f["anio"] == a]) for a in sorted({f["anio"] for f in filas})},
            "diferencia": {"alto50": {m: razon(filas, "modelo50", "casos", f"{m}50") for m in ("mapa", "mapaDos")},
                           "entra50": {m: razon(filas, "modeloInicio50", "inicios", f"{m}Inicio50") for m in ("mapa", "mapaDos")}},
            "alto50PorFecha": por_fecha(filas, "distritos50"), "publicada": publicada(filas), "probabilidad": bandas_p(filas), "rango": bandas_casos(det), "error": error(det)}


def escribe_base(p: Panel, xy: np.ndarray, calor: np.ndarray, censo: dict, destino: Path) -> None:
    fondo = np.round(_fondo(p.casos, len(p.semanas) - 1), 2)
    filas = {c: {"lat": round(float(xy[i, 0]), 3), "lon": round(float(xy[i, 1]), 3), "fondo": float(fondo[i]),
                 "temperatura": [round(float(v), 2) for v in calor[i]], **censo[c]} for i, c in enumerate(p.codigos)}
    doc = {"hasta": list(p.semanas[-1]), "distritos": filas}
    destino.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).replace('},"', '},\n"') + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--carpeta", type=Path, required=True)
    ap.add_argument("--corte", default="2026-49", help="última semana con datos del Observatorio (año-semana)")
    ap.add_argument("--escribir", action="store_true")
    o = ap.parse_args(argv)
    anio, semana = (int(v) for v in o.corte.split("-"))
    p = lee_libros(o.carpeta, (anio, semana))
    calor, error = armonicos(p.temperatura)
    censo = json.loads((o.carpeta / "censo.json").read_text(encoding="utf-8"))
    pob, xy = np.array([censo[c]["poblacion"] for c in p.codigos], dtype=float), centros(p.codigos)
    print(f"{len(p.codigos)} distritos, {len(p.semanas)} semanas, {int(p.casos.sum())} casos; temperatura a ±{error:.2f} °C")
    tabla = arma_tabla(p, pob, xy, calor)
    ajustes, filas, det = retroprueba(p, tabla)
    aciertos = _aciertos(filas, det)
    final = ajusta(toma(tabla, ~np.isnan(tabla.y)), 0)
    print(json.dumps(aciertos, ensure_ascii=False, indent=1))
    print(json.dumps({str(a): coeficientes(q) for a, q in ajustes.items()} | {"final": coeficientes(final)}, ensure_ascii=False))
    if o.escribir:
        escribe_base(p, xy, calor, censo, dm.DATOS / "den_base.json")
        doc = {"id": f"dengue-distrito-{anio}-{semana}", "ajustadoCon": f"SE 13 de {DESDE} a SE {semana} de {anio}", "ajustadoEl": date.today().isoformat(),
               "coeficientes": coeficientes(final), "retroprueba": {"desde": PRUEBA, "hasta": anio, **aciertos}}
        (dm.DATOS / "den_modelo.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
