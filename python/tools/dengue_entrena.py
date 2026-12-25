"""Ajusta y prueba hacia atrás el modelo de dengue por distrito (``enso.tablero.den_modelo``).

    pip install -r requirements-dengue.txt
    python -m tools.dengue_fuentes observatorio --carpeta /tmp/dengue     # 25 libros del CDC, unos 12 minutos
    python -m tools.dengue_fuentes censo --carpeta /tmp/dengue
    python -m tools.dengue_entrena --carpeta /tmp/dengue --escribir

Escribe ``den_base.json`` (lo fijo de cada distrito) y ``den_modelo.json`` (los coeficientes y sus aciertos hacia atrás).
Los rasgos salen de ``den_modelo.rasgos``, el mismo código que corre cada día.

Cómo se prueba: para cada año desde 2021 se ajusta solo con lo anterior y se pronostica ese año cada cuatro semanas. La
última semana se ve incompleta, como el día en que se emite. Nada de lo que pasó después entra en un ajuste. La población es la
del censo 2025 para todos los años: un solo conteo oficial, con los distritos nuevos (los cálculos usan tasas gruesas).
"""

from __future__ import annotations

import argparse
import csv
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

from enso.tablero import den_modelo as dm
from enso.tablero.ext_salud import _domingo_1

RAIZ = Path(__file__).resolve().parents[2]
REF = RAIZ / "data" / "historico" / "ref"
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
    """(ubigeo, año, semana, casos, temperatura habitual) de la hoja ``Distrito``."""
    import openpyxl

    hoja = openpyxl.load_workbook(ruta, read_only=True)["Distrito"].iter_rows(values_only=True)
    col = {str(n).strip(): i for i, n in enumerate(next(hoja))}
    quiero = [col[n] for n in ("UBIGEO", "Ano", "Semana", "Casos", "tmean_clima")]
    return [tuple(r[i] for i in quiero) for r in hoja]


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


def _csv(nombre: str) -> dict[str, dict]:
    with (REF / nombre).open(encoding="utf-8") as f:
        return {r["ubigeo"]: r for r in csv.DictReader(f)}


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
    ult2: np.ndarray
    ult4: np.ndarray
    y: np.ndarray


def toma(d: Tabla, i: np.ndarray) -> Tabla:
    return Tabla(*(c[i] for c in d))


def _fondo(casos: np.ndarray, t: int) -> np.ndarray:
    """De 1 a 4 casos en esos años cuentan como 2,5: el número va en un archivo público, y así no los descubre."""
    n = casos[max(0, t - 259):max(0, t - 51)].sum(0)
    return np.minimum(1.0, np.where((n > 0) & (n < 5), 2.5, n) / FONDO_CASOS)


def _visto(casos: np.ndarray, t: int, dep: np.ndarray, azar) -> np.ndarray:
    """Las 12 semanas hasta ``t`` como se verían al emitir, ya corregidas por lo que falta en promedio."""
    v = casos[t - dm.SEMANAS + 1:t + 1].copy()
    for atras, (media, desvio) in enumerate(VISTO):
        q = np.clip(azar.normal(media, desvio, dep.max() + 1), 0.2, 1.0)[dep]
        v[-1 - atras] = azar.binomial(v[-1 - atras].astype(int), q) / media
    return v


def _origen(x) -> tuple:
    """Los rasgos de todos los distritos en una semana, con el código que corre cada día."""
    t, visto, semana, lugares, cerca = x
    r = dm.rasgos(visto.T.tolist(), semana, lugares, cerca)
    return (np.full(len(r), t), np.arange(len(r)), np.array([q.fuentes for q in r]), np.array([q.propio for q in r]),
            np.array([q.entra for q in r]), np.array([q.ult2 for q in r]), np.array([q.ult4 for q in r]))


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


def pronostica(q: np.ndarray, d: Tabla) -> tuple[np.ndarray, np.ndarray]:
    m = dm.modelo({"coeficientes": coeficientes(q)})
    r = [m.espera(dm.Rasgos(0, 0, 0, 0, tuple(f), tuple(a), tuple(b)))
         for f, a, b in zip(d.fuentes.tolist(), d.propio.tolist(), d.entra.tolist())]
    return np.array([e.casos for e in r]), np.array([e.p_brote for e in r])


# --- Prueba hacia atrás --------------------------------------------------------------------------------------------------

def _primeros(v: np.ndarray, n: int) -> np.ndarray:
    return np.argsort(-v, kind="stable")[:n]


def fila_origen(d: Tabla, mu: np.ndarray, p: np.ndarray) -> dict:
    """Un origen: qué parte de los casos captó cada lista y cuántos de los brotes que empezaron encontró."""
    f = {"casos": float(d.y.sum())}
    for n in LISTAS:
        f |= {f"modelo{n}": d.y[_primeros(mu, n)].sum(), f"mapa{n}": d.y[_primeros(d.ult4, n)].sum(),
              f"mapaDos{n}": d.y[_primeros(d.ult2, n)].sum(), f"tope{n}": d.y[_primeros(d.y, n)].sum()}
    i = d.ult4 < dm.POCOS
    empieza = d.y[i] >= dm.BROTE
    f["inicios"] = float(empieza.sum())
    for n in LISTAS:
        f |= {f"modeloInicio{n}": empieza[_primeros(p[i], n)].sum(), f"mapaInicio{n}": empieza[_primeros(d.ult4[i], n)].sum(),
              f"mapaDosInicio{n}": empieza[_primeros(d.ult2[i], n)].sum()}
    return {c: float(v) for c, v in f.items()}


def _anio(x) -> tuple:
    anio, corte, tabla, origenes = x
    antes = toma(tabla, (tabla.origen + FIN < corte) & ~np.isnan(tabla.y))
    q, filas, detalle = ajusta(antes, anio), [], []
    for t in origenes:
        d = toma(tabla, tabla.origen == t)
        mu, p = pronostica(q, d)
        filas.append({"anio": anio, "origen": int(t), **fila_origen(d, mu, p)})
        detalle.append((np.full(len(mu), anio), d.ult4, d.y, mu, p))
    return q, filas, [np.concatenate(c) for c in zip(*detalle)]


def _origenes(p: Panel, tabla: Tabla, anio: int) -> list[int]:
    """Uno cada cuatro semanas del año, de los que ya tienen el periodo completo."""
    i0, completos = p.semanas.index((anio, 1)), np.unique(tabla.origen[~np.isnan(tabla.y)]).tolist()
    return [t for t in completos if p.semanas[t][0] == anio and (t - i0) % 4 < CADA]


def retroprueba(p: Panel, tabla: Tabla, procesos: int = 4) -> tuple[dict, list[dict], list[np.ndarray]]:
    tareas = [(a, p.semanas.index((a, 1)), tabla, _origenes(p, tabla, a)) for a in range(PRUEBA, p.semanas[-1][0] + 1)]
    with ProcessPoolExecutor(procesos) as grupo:
        partes = list(grupo.map(_anio, tareas))
    ajustes = {t[0]: x[0] for t, x in zip(tareas, partes)}
    return ajustes, [f for x in partes for f in x[1]], [np.concatenate(c) for c in zip(*(x[2] for x in partes))]


def intervalo(filas: list[dict], uno: str, otro: str, base: str, bloque: int = 6, veces: int = 2000) -> list[float]:
    """La diferencia de dos proporciones y su intervalo del 95 %, remuestreando bloques de seis orígenes seguidos: los
    distritos de una misma fecha no son pruebas independientes."""
    a, b, c = (np.array([f[k] for f in filas]) for k in (uno, otro, base))
    n, azar = len(a), np.random.default_rng(0)
    difs = []
    for _ in range(veces):
        i = np.concatenate([np.arange(s, s + bloque) % n for s in azar.integers(0, n, n // bloque + 1)])[:n]
        difs.append((a[i].sum() - b[i].sum()) / c[i].sum())
    return [round(float(v), 3) for v in ((a.sum() - b.sum()) / c.sum(), *np.percentile(difs, [2.5, 97.5]))]


def _parte(filas: list[dict], arriba: str, abajo: str) -> float:
    return round(sum(f[arriba] for f in filas) / sum(f[abajo] for f in filas), 3)


def listas(filas: list[dict]) -> dict:
    alto = {str(n): {k: _parte(filas, f"{k}{n}", "casos") for k in ("modelo", "mapa", "mapaDos", "tope")} for n in LISTAS}
    entra = {str(n): {k: _parte(filas, f"{k}Inicio{n}", "inicios") for k in ("modelo", "mapa", "mapaDos")} for n in LISTAS}
    return {"origenes": len(filas), "casos": int(sum(f["casos"] for f in filas)), "inicios": int(sum(f["inicios"] for f in filas)),
            "alto": alto, "entra": entra}


BANDAS_P = (0.05, 0.1, 0.2, 0.3, 1.01)
BANDAS_CASOS = (10, 30, 100, 300, 1e9)


def bandas_p(det: list[np.ndarray]) -> list[dict]:
    """Por banda de probabilidad: cuántos distritos se marcaron y en cuántos empezó de verdad."""
    _, ult4, y, _, p = det
    out = []
    for lo, hi in zip(BANDAS_P, BANDAS_P[1:]):
        i = (ult4 < dm.POCOS) & (p >= lo) & (p < hi)
        out.append({"desde": lo, "hasta": min(hi, 1), "marcados": int(i.sum()), "empezaron": int((y[i] >= dm.BROTE).sum())})
    return out


def bandas_casos(det: list[np.ndarray]) -> list[dict]:
    """Entre qué y qué cayó lo ocurrido frente a lo esperado: 8 de cada 10 veces."""
    _, _, y, mu, _ = det
    out = []
    for lo, hi in zip(BANDAS_CASOS, BANDAS_CASOS[1:]):
        r = y[(mu >= lo) & (mu < hi)] / mu[(mu >= lo) & (mu < hi)]
        out.append({"desde": lo, "n": len(r), "p10": round(float(np.percentile(r, 10)), 2), "p90": round(float(np.percentile(r, 90)), 2)})
    return out


def direccion(razon: np.ndarray) -> np.ndarray:
    return np.where(razon >= 1.25, 1, np.where(razon <= 0.8, -1, 0))


def direcciones(det: list[np.ndarray]) -> dict:
    """De los distritos con 20 casos o más que se dijo que subirían o bajarían, en qué parte pasó."""
    _, ult4, y, mu, _ = det
    i = ult4 >= 20
    dicho, paso = direccion(mu[i] / ult4[i]), direccion(y[i] / ult4[i])
    return {n: {"dichos": int((dicho == v).sum()), "acierto": round(float((paso[dicho == v] == v).mean()), 2)}
            for n, v in (("sube", 1), ("igual", 0), ("baja", -1))}


# --- Archivos ------------------------------------------------------------------------------------------------------------

def _aciertos(filas: list[dict], det: list[np.ndarray]) -> dict:
    return {**listas(filas), "porAnio": {str(a): listas([f for f in filas if f["anio"] == a]) for a in sorted({f["anio"] for f in filas})},
            "diferencia": {"alto50": {m: intervalo(filas, "modelo50", f"{m}50", "casos") for m in ("mapa", "mapaDos")},
                           "entra50": {m: intervalo(filas, "modeloInicio50", f"{m}Inicio50", "inicios") for m in ("mapa", "mapaDos")}},
            "probabilidad": bandas_p(det), "rango": bandas_casos(det), "direccion": direcciones(det)}


def escribe_base(p: Panel, xy: np.ndarray, calor: np.ndarray, censo: dict, destino: Path) -> None:
    fondo, ref = np.round(_fondo(p.casos, len(p.semanas) - 1), 2), _csv("distritos.csv")
    filas = {c: {"lat": round(float(xy[i, 0]), 3), "lon": round(float(xy[i, 1]), 3), "fondo": float(fondo[i]),
                 "temperatura": [round(float(v), 2) for v in calor[i]], **censo[c],
                 "pobreza": _numero(ref.get(c, {}).get("pobreza_pct"))} for i, c in enumerate(p.codigos)}
    doc = {"hasta": list(p.semanas[-1]), "distritos": filas}
    destino.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).replace('},"', '},\n"') + "\n", encoding="utf-8")


def _numero(texto) -> float | None:
    return round(float(texto), 1) if texto else None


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
