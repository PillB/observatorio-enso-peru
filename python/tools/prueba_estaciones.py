"""¿Cuánto acierta el control de pluviómetros? Se traban en cero pluviómetros sanos y se mira cuándo los encuentra.

    python -m tools.prueba_estaciones --colombia co.npz --peru pe.npz [--salida ../docs/estaciones/prueba-pluviometros.json]

Los `.npz` los escribe `tools.ajusta_estaciones`. Corre lo mismo que la corrida diaria (`revisa.probabilidades`, con
satélite), con coeficientes que no vieron el tramo de prueba. La regla del aparato gemelo no entra: aquí no hay gemelas.

«Sano» no se puede saber mirando solo una racha de ceros, así que se mide con tres criterios, de más a menos estricto, y se
publican los tres. Todos piden 60 días con dato en el tramo de 75:

- **normal y con lluvia cada quincena**: registró al menos 60 % de los días de lluvia esperados en 14 meses, y algo en cada
  quincena del tramo. Deja fuera los valles secos y las averías: es la tasa más baja.
- **normal en todo el periodo**: solo lo primero. Deja entrar averías reales de unas semanas.
- **todos los que reportan**: también los malogrados y los que el modelo no entiende. Es el techo: como si ninguno
  estuviera malogrado.

Los cortes se eligieron mirando estos mismos tramos. `corte_a_ciegas` mide cuánto pesa eso: elige el corte con unos tramos
y lo prueba en el que falta. Los intervalos remuestrean aparatos enteros, porque los tramos de uno mismo se parecen.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

from enso.estaciones import modelo, revisa
from enso.estaciones.veredicto import S_DUDOSO, S_OBSERVACION
from tools.ajusta_estaciones import CON, Red, ajusta, perdida

SALIDA = Path(__file__).resolve().parents[2] / "docs/estaciones/prueba-pluviometros.json"
TRAMO, CALENTAMIENTO, QUINCENAS, SEPARACION = 75, 15, 5, 70
PLAZOS = (7, 10, 15, 30, 50)
CORTES = (6.0, S_OBSERVACION, 10.0, 12.0, S_DUDOSO, 16.0)
SEMILLAS = (0, 1)
QUINCENA, NORMAL, TODAS = "conLluviaCadaQuincena", "normalEnTodoElPeriodo", "todosLosQueReportan"
META_PCT = 2.0           # la meta de R1: uno de cada 50 sanos en 75 días
VUELTAS = 2000


def _entrenado(redes: list[Red], fuera: list[np.ndarray] | None = None) -> dict[str, Any]:
    """Los coeficientes con la forma de `modelo_lluvia.json`, para usar el mismo código que la corrida diaria."""
    return {n: ajusta(redes, c, fuera).a_json() for n, c in (("con_satelite", CON), ("solo_vecinas", modelo.RASGOS_VECINAS))}


def _p(red: Red, mm: np.ndarray, m: dict[str, Any], columnas: slice = slice(None)) -> np.ndarray:
    sat = {"s1": red.s1[:, columnas], "s3": red.s3[:, columnas]}
    return revisa.probabilidades(mm, modelo.distancias_km(red.lat, red.lon), sat, m)


def _moja(mm: np.ndarray) -> np.ndarray:
    return np.nan_to_num(mm) >= modelo.MOJADO_MM


def sanas(red: Red, p: np.ndarray, a: int, criterio: str) -> np.ndarray:
    """Los aparatos que sirven de sanos en el tramo que empieza en `a`, sin mirar la suma de sorpresas."""
    o, moja = ~np.isnan(red.mm), _moja(red.mm)
    buenas = o[:, a:a + TRAMO].sum(1) >= 60
    if criterio != TODAS:
        buenas &= moja.sum(1) >= 0.6 * np.where(o, p, 0).sum(1)
    if criterio == QUINCENA:
        buenas &= np.all([moja[:, a + 15 * k:a + 15 * (k + 1)].any(1) for k in range(QUINCENAS)], 0)
    return np.flatnonzero(buenas)


def de_vos(mm: np.ndarray, dist: np.ndarray, radio: float = 50.0, minimo: int = 3, claro: float = 1.0) -> np.ndarray:
    """Adaptado de De Vos y otros (2019): días seguidos en cero con la mediana de las vecinas mojada.

    El filtro original es para estaciones de aficionados: intervalos de 5 minutos y cinco vecinas a menos de 10 km. Aquí hay
    un dato al día y las vecinas están más lejos, así que se usan días, 50 km y tres vecinas.
    """
    d = dist.copy()
    np.fill_diagonal(d, np.inf)
    cuenta, salida = np.zeros(len(mm)), np.zeros(mm.shape)
    for t in range(mm.shape[1]):
        hay = ~np.isnan(mm[:, t])
        mediana = np.array([np.median(v) if len(v := mm[(d[i] < radio) & hay, t]) >= minimo else 0 for i in range(len(mm))])
        cuenta = np.where(_moja(mm[:, t]), 0, cuenta + (hay & (mediana >= claro)))
        salida[:, t] = cuenta
    return salida


def gsdr(mm: np.ndarray, dist: np.ndarray, radio: float = 50.0) -> np.ndarray:
    """Racha seca de GSDR-QC: 15 días sin lluvia mientras cada una de sus siete vecinas tuvo tres o más días mojados."""
    d = dist.copy()
    np.fill_diagonal(d, np.inf)
    salida = np.zeros(mm.shape)
    for t in range(14, mm.shape[1]):
        v = mm[:, t - 14:t + 1]
        hay, mojados = (~np.isnan(v)).sum(1) >= 12, (np.nan_to_num(v) >= 1).sum(1)
        for i in np.flatnonzero(hay & (np.nansum(v, 1) < modelo.MOJADO_MM)):
            cerca = [k for k in np.argsort(d[i]) if d[i, k] < radio and hay[k]][:7]
            salida[i, t] = len(cerca) >= 3 and mojados[cerca].min() >= 3
    return salida


def inyecta(red: Red, a: int, semilla: int, criterio: str, m: dict[str, Any], parte: float = 0.08,
            puntaje: Any = None) -> dict[str, np.ndarray]:
    """Traba en cero uno de cada doce aparatos sanos y mide. `m` no vio el tramo ni sus 15 días vecinos."""
    buenas = sanas(red, _p(red, red.mm, m), a, criterio)
    azar = np.random.default_rng(semilla)
    malas = azar.choice(buenas, int(parte * len(buenas)), replace=False)
    inicio = CALENTAMIENTO + azar.integers(0, 10, len(malas))
    tramo = slice(a, a + TRAMO)
    mm = red.mm[:, tramo].copy()
    for i, t in zip(malas, inicio):
        mm[i, t:] = np.where(np.isnan(mm[i, t:]), np.nan, 0.0)
    s = puntaje(mm) if puntaje else modelo.sorpresas(_p(red, mm, m, tramo), mm)
    quedan = np.setdiff1d(buenas, malas)
    tras = {f"d{d}": np.array([s[i, t:t + d].max() for i, t in zip(malas, inicio)]) for d in PLAZOS}
    return {"quien": quedan, "sanas": s[quedan].max(1), "malas": malas, **tras}


def _ajeno(red: Red, a: int) -> list[np.ndarray]:
    ajeno = np.zeros(red.mm.shape, bool)
    ajeno[:, max(0, a - 15):a + TRAMO + 15] = True
    return [ajeno]


def p_ajena(red: Red) -> np.ndarray:
    """La probabilidad de cada día con coeficientes que no vieron ese día ni sus 15 vecinos, por bloques de `TRAMO` días."""
    p = np.full(red.mm.shape, np.nan)
    for a in range(0, red.mm.shape[1], TRAMO):
        p[:, a:a + TRAMO] = _p(red, red.mm, _entrenado([red], _ajeno(red, a)))[:, a:a + TRAMO]
    return p


def razon(quien: np.ndarray, arriba: np.ndarray, abajo: np.ndarray) -> np.ndarray:
    """La razón de dos sumas y su intervalo de 95 %, remuestreando aparatos enteros."""
    _, k = np.unique(quien, return_inverse=True)
    x, n = np.bincount(k, arriba), np.bincount(k, abajo)
    g = np.random.default_rng(7).integers(0, len(n), (VUELTAS, len(n)))
    return np.array([x.sum() / n.sum(), *np.percentile(x[g].sum(1) / n[g].sum(1), (2.5, 97.5))])


def intervalo(quien: np.ndarray, si: np.ndarray) -> list[float]:
    return [round(float(v), 1) for v in 100 * razon(quien, si, np.ones(len(si)))]


def _una_vez(x: list[tuple[int, dict[str, np.ndarray]]]) -> tuple[np.ndarray, np.ndarray]:
    """Cada tramo sano cuenta una vez, aunque salga sano con las dos semillas."""
    visto: dict[tuple[int, int], float] = {}
    for a, e in x:
        for i, s in zip(e["quien"], e["sanas"]):
            visto.setdefault((a, int(i)), float(s))
    return np.array([i for _, i in visto]), np.array(list(visto.values()))


def tabla(x: list[tuple[int, dict[str, np.ndarray]]], cortes: tuple[float, ...]) -> dict[str, Any]:
    quien, s = _una_vez(x)
    malas = np.concatenate([e["malas"] for _, e in x])
    tras = {d: np.concatenate([e[f"d{d}"] for _, e in x]) for d in PLAZOS}
    return {"tramosSanos": len(s), "aparatosSanos": len(set(quien.tolist())), "fallas": len(malas), "cortes": [
        {"corte": c, "sanosSenalados": intervalo(quien, s >= c),
         "hallados": {str(d): intervalo(malas, v >= c) for d, v in tras.items()}} for c in cortes]}


def corte_a_ciegas(x: list[tuple[int, dict[str, np.ndarray]]]) -> dict[str, Any]:
    """Por cada tramo, el corte más bajo que en los otros cumple la meta, y lo que señala en este, que no se usó para elegirlo."""
    elegidos, quien, si = [], [], []
    for a in sorted({b for b, _ in x}):
        s = _una_vez([(b, e) for b, e in x if b != a])[1]
        elegidos.append(next(c / 2 for c in range(8, 81) if 100 * (s >= c / 2).mean() <= META_PCT))
        q, propio = _una_vez([(b, e) for b, e in x if b == a])
        quien.append(q)
        si.append(propio >= elegidos[-1])
    return {"meta": META_PCT, "cortes": elegidos, "sanosSenalados": intervalo(np.concatenate(quien), np.concatenate(si))}


def adelante(red: Red, p: np.ndarray, corte: float, dias: int = 14) -> dict[str, Any]:
    """Rachas reales: tras cruzar el corte, ¿registró la lluvia esperada en los 14 días siguientes? `p`, de `p_ajena`."""
    o, moja = ~np.isnan(red.mm), _moja(red.mm)
    s = modelo.sorpresas(p, red.mm)
    cruza = (s >= corte) & (np.c_[np.zeros(len(s)), s[:, :-1]] < corte)
    casos = [(i, t) for i, t in zip(*np.nonzero(cruza)) if t + dias < s.shape[1]]
    esp = np.array([np.where(o, p, 0)[i, t + 1:t + 1 + dias].sum() for i, t in casos])
    obs = np.array([moja[i, t + 1:t + 1 + dias].sum() for i, t in casos])
    vale = esp >= 2                              # con menos lluvia esperada, lo que pasó después no dice nada
    quien, esp, obs = np.array([i for i, _ in casos])[vale], esp[vale], obs[vale]
    return {"corte": corte, "episodios": len(quien), "sinLluviaEsperada": int((~vale).sum()), "aparatos": len(set(quien.tolist())),
            "lluviaEsperada": round(float(esp.sum())), "lluviaObservada": int(obs.sum()),
            "razon": [round(float(v), 2) for v in razon(quien, obs, esp)],
            "volvieronAMedirPct": intervalo(quien, obs >= 0.6 * esp)}


def secos(red: Red, p: np.ndarray, cuantos: int = 60) -> dict[str, Any]:
    """Los sitios más secos de Colombia que miden con normalidad: ¿a cuántos señaló alguna vez en 14 meses?"""
    o = ~np.isnan(red.mm)
    esperada = np.where(o, p, 0).sum(1) / o.sum(1)
    normal = _moja(red.mm).sum(1) >= 0.6 * np.where(o, p, 0).sum(1)
    quien = np.array([i for i in np.argsort(esperada)[:cuantos] if normal[i]])
    s = modelo.sorpresas(p, red.mm)[quien].max(1)
    return {"aparatos": len(quien), "diasConLluviaPct": round(100 * float(_moja(red.mm)[quien].sum() / o[quien].sum())),
            "algunaVez": [{"corte": c, "aparatos": int((s >= c).sum()), "pct": intervalo(quien, s >= c)}
                          for c in (S_OBSERVACION, S_DUDOSO)]}


def red_contra_satelite(red: Red, m: dict[str, Any]) -> dict[str, Any]:
    """Entre qué valores se movió la razón que vigila `revisa.dias_malos`, por día y por quincena."""
    salida = {}
    for nombre, piso in (("claras", modelo.P_MINIMA), ("todas", 0.0)):
        v, e = revisa.contra_satelite(red.mm, {"s1": red.s1, "s3": red.s3}, m, piso)
        dia = v[e > 0] / e[e > 0]
        n = max(len(v) - 14, 1)
        quincena = [v[a:a + 15].sum() / e[a:a + 15].sum() for a in range(n) if e[a:a + 15].sum() > 0]
        salida[nombre] = {"dias": len(dia), "porDia": [round(float(f(dia)), 2) for f in (np.min, np.max)],
                          "porQuincena": [round(float(f(quincena)), 2) for f in (np.min, np.max)]}
    return salida


def traslado(co: Red, pe: Red) -> dict[str, float]:
    """¿Sirve en el Perú lo aprendido en Colombia? Los coeficientes peruanos se miden en días que no vieron (bloques de 3)."""
    bloque = np.arange(pe.mm.shape[1]) // 3
    propios = []
    for b in np.unique(bloque):
        fuera = np.zeros(pe.mm.shape, bool)
        fuera[:, bloque == b] = True
        propios.append(perdida(ajusta([pe], CON, [fuera]), pe, bloque == b))
    return {"dias": int(pe.mm.shape[1]), "conLosDeColombia": round(perdida(ajusta([co], CON), pe), 3),
            "conLosPropios": round(float(np.nanmean(propios)), 3)}


def prueba(co: Red, pe: Red, m: dict[str, Any]) -> dict[str, Any]:
    dist = modelo.distancias_km(co.lat, co.lon)
    tramos = range(20, co.mm.shape[1] - TRAMO, SEPARACION)
    entrenados = {a: _entrenado([co], _ajeno(co, a)) for a in tramos}
    corre = lambda criterio, puntaje=None: [(a, inyecta(co, a, s, criterio, entrenados[a], puntaje=puntaje))  # noqa: E731
                                            for a in tramos for s in SEMILLAS]
    p, corridas = p_ajena(co), {c: corre(c) for c in (QUINCENA, NORMAL, TODAS)}
    return {
        "hecha_con": "python -m tools.prueba_estaciones", "aparatos": int(co.mm.shape[0]), "dias": int(co.mm.shape[1]),
        "desde": str(co.fechas[0]), "hasta": str(co.fechas[-1]), "tramos": len(tramos), "diasPorTramo": TRAMO,
        **{c: tabla(x, CORTES) for c, x in corridas.items()}, "corteACiegas": corte_a_ciegas(corridas[QUINCENA]),
        "reglasPublicadas": {
            "adaptada de De Vos y otros (2019): días, 50 km y 3 vecinas": tabla(corre(QUINCENA, lambda mm: de_vos(mm, dist)), (3.0, 6.0)),
            "adaptada de GSDR-QC, racha seca": tabla(corre(QUINCENA, lambda mm: gsdr(mm, dist)), (1.0,))},
        "adelante": [adelante(co, p, c) for c in (S_OBSERVACION, S_DUDOSO)], "secos": secos(co, p),
        "redContraSatelite": {"colombia": red_contra_satelite(co, m), "peru": red_contra_satelite(pe, m)},
        "traslado": traslado(co, pe),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--colombia", type=Path, required=True)
    ap.add_argument("--peru", type=Path, required=True)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    d = prueba(Red.abre(a.colombia), Red.abre(a.peru), json.loads(revisa.MODELO.read_text(encoding="utf-8")))
    a.salida.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
