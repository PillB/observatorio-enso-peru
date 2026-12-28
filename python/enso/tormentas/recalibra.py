"""Puntajes de lo ya ocurrido y corrección de la probabilidad con ellos.

**Puntaje.** Brier (0 perfecto) y cuánto mejora al de «lo habitual»: la frecuencia por región y tramo de 3 horas de los
mismos días. Es una vara alta: lo habitual se calcula sabiendo ya lo que pasó. El intervalo (90 %) sale de volver a sortear
grupos de hasta 5 días seguidos, no celdas ni días sueltos: dos celdas vecinas de la misma tormenta no son dos pruebas, y dos
días seguidos de la misma racha lluviosa tampoco del todo.

**Corrección.** Una suma y un factor sobre el logito, por ventana, ajustados a los últimos 60 días. Está pensada para no
empeorar nada: tira hacia «sin corrección», un día pesa como ``PESO_DIA`` casos por más celdas que tenga, y solo se usa si,
prediciendo cada grupo de días sin haberlo visto, el puntaje mejora de forma que no se explica por la suerte y no empeora
en ninguna región.
"""

from __future__ import annotations

from datetime import date
from typing import Optional, Sequence

import numpy as np

from .documento import PELDANOS, en_peldanos
from .rasgos import VENTANAS, REGIONES

DIAS = 60
MINIMO_DIAS = 20
PESO_DIA = 50.0
#: Cuánto se espera que se aparten la suma y el factor de 0 y 1 (desviación): lo que falte de datos lo pone esto.
APARTA = np.array([0.4, 0.2])
SORTEOS = 1000
#: Días seguidos que se sortean juntos. La mejora de un día se parece a la del siguiente (0,45) y a la del otro (0,31).
BLOQUE = 5
COSTA = (REGIONES.index("mar"), REGIONES.index("costa"))
#: Desde qué probabilidades se da la cuenta de aciertos y falsas alarmas: cada quien elige según lo que le cuesta cada error.
AVISOS = (20, 40, 60)

_P = np.clip(PELDANOS / 100, 0.004, 0.97)
_LOGITO = np.log(_P / (1 - _P))


def bloques(dias: Sequence[date]) -> np.ndarray:
    """El grupo de cada día (en orden): seguidos, a dos o menos de distancia, y de ``BLOQUE`` días como mucho."""
    salen, inicio, antes = [], dias[0], dias[0]
    for d in dias:
        nuevo = (d - antes).days > 2 or (d - inicio).days >= BLOQUE
        inicio, antes = d if nuevo else inicio, d
        salen.append((salen[-1] if salen else 0) + int(nuevo))
    return np.array(salen)


def sorteo(dias: Sequence[date], veces: int = SORTEOS) -> np.ndarray:
    """``[sorteo, día]``: cuántas veces sale cada día al volver a sortear los grupos."""
    grupo = bloques(dias)
    n = int(grupo[-1]) + 1
    return np.random.default_rng(0).multinomial(n, np.full(n, 1 / n), size=veces).astype(np.float64)[:, grupo]


def _dias(lineas: list[dict]) -> list[date]:
    return [date.fromisoformat(x["dia"]) for x in lineas]


def _brier(celdas: np.ndarray) -> np.ndarray:
    """Suma de errores cuadrados sobre los peldaños, para cada índice anterior."""
    p = PELDANOS / 100
    return (celdas[..., 0] * p**2 + celdas[..., 1] * (1 - p) ** 2).sum(-1)


def _de_frecuencia(grupos: np.ndarray) -> np.ndarray:
    """Suma de errores cuadrados de decir en cada grupo la frecuencia que tuvo en todos los días. ``[día, ..., grupo, llovió]``."""
    total = grupos.sum(0)
    f = total[..., 1] / np.maximum(total.sum(-1), 1)
    return (grupos[..., 0] * f**2 + grupos[..., 1] * (1 - f) ** 2).sum(-1)


def _mejora(modelo: np.ndarray, vara: np.ndarray, veces_dia: np.ndarray) -> tuple[Optional[float], Optional[list[float]]]:
    """Mejora en % sobre la vara y su intervalo del 90 %. ``None`` si la vara no tuvo error: no hay contra qué comparar."""
    def pct(m: np.ndarray, v: np.ndarray) -> np.ndarray:
        return 100 * (1 - m / np.maximum(v, 1e-12))

    if vara.sum() <= 0:
        return None, None
    sirve = veces_dia @ vara > 0
    veces = pct((veces_dia @ modelo)[sirve], (veces_dia @ vara)[sirve])
    return round(float(pct(modelo.sum(), vara.sum())), 1), [round(float(q), 1) for q in np.quantile(veces, (0.05, 0.95))]


TODAS = tuple(range(len(REGIONES)))


def puntaje(lineas: list[dict], regiones: tuple[int, ...] = TODAS, solo_secas: bool = False) -> list[dict]:
    """Una fila por ventana: casos, días con lluvia fuerte, mejora sobre lo habitual y sobre «sigue como está», y avisos.

    ``solo_secas`` deja solo las celdas donde no llovía al emitir: mide si se anuncia lo que *empieza*.
    """
    if not lineas:
        return []
    r, ya = list(regiones), slice(0, 1 if solo_secas else 2)
    # [día, hora, región, ya llovía, peldaño o tramo, llovió]
    celdas = np.array([x["celdas"] for x in lineas], np.float64)[:, :, r, ya]
    franjas = np.array([x["franjas"] for x in lineas], np.float64)[:, :, r, ya]
    modelo = _brier(celdas).sum((2, 3))
    habitual, quieta = _de_frecuencia(franjas.sum(3)).sum(2), _de_frecuencia(celdas.sum(4)).sum(2)
    veces = sorteo(_dias(lineas))
    filas = []
    for k, numero in enumerate(VENTANAS):
        c = celdas[:, k].sum((0, 1, 2))
        contra, rango = _mejora(modelo[:, k], habitual[:, k], veces)
        filas.append({
            "ventana": numero, "casos": int(c.sum()), "diasConLluvia": int((celdas[:, k, ..., 1].sum((1, 2, 3)) > 0).sum()),
            "mejoraPct": contra, "mejoraRango": rango, "sobreQuietaPct": _mejora(modelo[:, k], quieta[:, k], veces)[0],
            "avisos": [_avisos(c, umbral) for umbral in AVISOS],
            "fiabilidad": [[int(p), _pct(si, no + si), int(no + si)] for p, (no, si) in zip(PELDANOS, c) if no + si > 0],
        })
    return filas


def _avisos(c: np.ndarray, umbral: int) -> dict:
    """Si se avisara desde ese porcentaje: qué parte de las lluvias fuertes se habría avisado y qué parte de los avisos sobró."""
    avisa = PELDANOS >= umbral
    return {"desdePct": umbral, "vistasPct": _pct(c[avisa, 1].sum(), c[:, 1].sum()), "falsasPct": _pct(c[avisa, 0].sum(), c[avisa].sum())}


def _pct(parte: float, total: float) -> Optional[float]:
    return round(100 * float(parte) / float(total), 1) if total else None


# --- Corrección ---------------------------------------------------------------------------------------------------

def _perdida(ab: np.ndarray, c: np.ndarray) -> float:
    z = ab[0] + ab[1] * _LOGITO
    return float((c.sum(1) * np.logaddexp(0, z) - c[:, 1] * z).sum())


def _ajusta(c: np.ndarray) -> np.ndarray:
    """Suma y factor de mayor verosimilitud con el freno de ``APARTA``. ``c[peldaño, llovió]`` ya viene pesado por día."""
    ab, freno = np.array([0.0, 1.0]), np.diag(1 / APARTA**2)
    x = np.stack([np.ones_like(_LOGITO), _LOGITO], 1)
    for _ in range(25):
        p = 1 / (1 + np.exp(-(x @ ab)))
        n = c.sum(1)
        cuesta = x.T @ (c[:, 1] - n * p) - freno @ (ab - (0, 1))
        paso = np.linalg.solve((x * (n * p * (1 - p))[:, None]).T @ x + freno, cuesta)
        ab = ab + np.clip(paso, -0.5, 0.5)
        if np.abs(paso).max() < 1e-6:
            break
    return ab


def correccion(lineas: list[dict], version: str) -> dict[int, tuple[float, float]]:
    """Por ventana, la suma y el factor que se aplican al logito; ``(0, 1)`` es no tocar nada.

    Solo mira días en que se usó esta versión del modelo: corregir uno nuevo con los errores de otro lo empeoraría.
    """
    sirven = [x for x in lineas if x["versiones"] == [version]][-DIAS:]
    nada = {numero: (0.0, 1.0) for numero in VENTANAS}
    if not sirven:
        return nada
    c = np.array([x["crudas"] for x in sirven], np.float64)  # [día, ventana, región, peldaño, llovió]
    c *= (PESO_DIA / np.maximum(c.sum((2, 3, 4)), 1))[..., None, None, None]
    return {numero: _si_mejora(c[:, k], _dias(sirven)) for k, numero in enumerate(VENTANAS)}


def _gana(c: np.ndarray, grupo: np.ndarray) -> np.ndarray:
    """``[día, región]``: cuánto baja la pérdida con la corrección ajustada sin ver el grupo de días de cada uno."""
    todas, sin, salen = c.sum((0, 1)), np.array([0.0, 1.0]), np.zeros(c.shape[:2])
    for g in np.unique(grupo):
        suyos = np.flatnonzero(grupo == g)
        ab = _ajusta(todas - c[suyos].sum((0, 1)))
        for d in suyos:
            salen[d] = [_perdida(sin, r) - _perdida(ab, r) for r in c[d]]
    return salen


def _si_mejora(c: np.ndarray, dias: list[date]) -> tuple[float, float]:
    """La corrección de una ventana (``c[día, región, peldaño, llovió]``), o ninguna: pide ``MINIMO_DIAS`` con lluvia fuerte, que en
    9 de cada 10 sorteos de días mejore, y que ninguna región salga perdiendo."""
    if (c[..., 1].sum((1, 2)) > 0).sum() < MINIMO_DIAS:
        return 0.0, 1.0
    gana = _gana(c, bloques(dias))
    costa = gana[:, COSTA].sum()
    if np.quantile(sorteo(dias) @ gana.sum(1), 0.1) <= 0 or min(costa, *gana[:, max(COSTA) + 1:].sum(0)) < 0:
        return 0.0, 1.0
    a, b = _ajusta(c.sum((0, 1)))
    return round(float(a), 3), round(float(b), 3)


def publicada(ajustes: dict[int, tuple[float, float]]) -> np.ndarray:
    """``[ventana, peldaño del modelo]`` da el peldaño que se publica. Sin corrección, el mismo."""
    p = np.stack([1 / (1 + np.exp(-(a + b * _LOGITO))) for a, b in (ajustes[n] for n in VENTANAS)])
    igual = np.arange(len(PELDANOS))
    salen = [igual if ajustes[n] == (0.0, 1.0) else np.searchsorted(PELDANOS, en_peldanos(x)) for n, x in zip(VENTANAS, p)]
    return np.stack(salen).astype(np.uint8)
