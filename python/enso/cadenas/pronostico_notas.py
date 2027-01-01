"""Las notas de un pronóstico: cuánto se equivoca, si su rango acierta lo que promete y si la ventaja aguanta.

* **Pérdida** (menos es mejor): la de cuantil, en los siete que muestra la pantalla. Premia a la vez acertar y no exagerar ni esconder la duda (Gneiting y
  Raftery, 2007). Se mide sobre el valor entre su referencia (el último precio conocido, o el ingreso medio del último año): así la papa y el limón pesan igual.
* **MASE**: el error absoluto entre el de repetir el último valor una semana, medido solo con la historia de antes de la prueba (Hyndman y Koehler, 2006).
* **Ventaja**: 1 menos la nota del modelo entre la del rival, sobre las mismas semanas. Su rango sale de remuestrear bloques de semanas seguidas,
  porque dos semanas vecinas fallan juntas.

La ventaja de aquí orienta a quien arma los modelos. **No aprueba ninguno**: eso lo decide la validación con sus reglas (``tools/cadenas_valida.py``), que
cuentan todos los modelos probados. El mejor de veinte gana algo por azar.
"""

from __future__ import annotations

from typing import NamedTuple, Sequence

import numpy as np

#: Diecinueve cuantiles, de 5 % a 95 %: con ellos se calcula la probabilidad de pasar un corte.
NIVELES = tuple(round(0.05 * k, 2) for k in range(1, 20))
#: Los que muestra la pantalla, y los únicos que llevan nota.
CON_NOTA = (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)
#: Semanas seguidas que se remuestrean juntas. Un pronóstico a cuatro semanas comparte tres con el de al lado.
BLOQUE = 8
VECES = 2000


def perdida(cuantiles: np.ndarray, verdad: np.ndarray, niveles: Sequence[float] = NIVELES) -> np.ndarray:
    """La pérdida de cuantil, promediada en los de ``CON_NOTA``. El último eje de ``cuantiles`` son los ``niveles``."""
    cuales = [list(niveles).index(t) for t in CON_NOTA]
    t = np.array(CON_NOTA)
    d = np.asarray(verdad)[..., None] - cuantiles[..., cuales]
    return np.maximum(t * d, (t - 1) * d).mean(-1)


def dentro(cuantiles: np.ndarray, verdad: np.ndarray, parte: float, niveles: Sequence[float] = NIVELES) -> np.ndarray:
    """1 si lo que pasó cayó en el rango central que promete ``parte`` (0,8: del 10 al 90), 0 si no y ``nan`` si no se sabe."""
    niveles = list(niveles)
    bajo, alto = (niveles.index(round(x, 2)) for x in ((1 - parte) / 2, (1 + parte) / 2))
    cae = (verdad >= cuantiles[..., bajo]) & (verdad <= cuantiles[..., alto])
    return np.where(np.isnan(verdad) | np.isnan(cuantiles[..., bajo]), np.nan, cae)


def escala(historia: np.ndarray) -> float:
    """El error medio de repetir el último valor una semana, en la historia de antes de la prueba."""
    d = np.abs(np.diff(historia))
    if not np.isfinite(d).any() or np.nanmean(d) == 0:
        raise ValueError(f"la historia de {len(historia)} semanas no tiene dos seguidas con dato, o nunca cambia: no hay con qué comparar el error")
    return float(np.nanmean(d))


def media(x: np.ndarray, ejes) -> np.ndarray:
    """La media de lo que hay; ``nan`` donde no hay nada, sin avisos de numpy."""
    cuenta = np.isfinite(x).sum(ejes)
    return np.divide(np.nansum(x, ejes), cuenta, out=np.full(np.shape(cuenta), np.nan), where=cuenta > 0)


# --- ¿Aguanta la ventaja? --------------------------------------------------------------------------------------------------

def _bloques(n: int, veces: int, bloque: int, semilla: int) -> np.ndarray:
    """Índices de ``veces`` historias de ``n`` semanas, hechas con tramos seguidos que dan la vuelta al llegar al final."""
    azar = np.random.default_rng(semilla)
    inicios = azar.integers(0, n, size=(veces, -(-n // bloque)))
    return ((inicios[:, :, None] + np.arange(bloque)) % n).reshape(veces, -1)[:, :n]


class Ventaja(NamedTuple):
    valor: float
    li95: float
    ls95: float
    semanas: int


def _utiles(*notas: np.ndarray) -> list[np.ndarray]:
    """Las semanas en que todos tienen nota. Comparar cada uno en las suyas premiaría al que calla cuando es difícil."""
    sirven = np.all([np.isfinite(x) for x in notas], axis=0)
    if sirven.sum() < 2 * BLOQUE:
        raise ValueError(f"solo {int(sirven.sum())} semanas con nota de todos; hacen falta {2 * BLOQUE} para medir una ventaja")
    return [x[sirven] for x in notas]


def ventaja(modelo: np.ndarray, rival: np.ndarray, *, bloque: int = BLOQUE, veces: int = VECES, semilla: int = 7) -> Ventaja:
    """Cuánto menos se equivoca ``modelo`` que ``rival``, con su rango de 95 %. Cada uno trae una nota por semana de origen."""
    m, r = _utiles(np.asarray(modelo, float), np.asarray(rival, float))
    k = _bloques(len(m), veces, bloque, semilla)
    muestras = 1 - m[k].mean(1) / r[k].mean(1)
    li, ls = np.quantile(muestras, [0.025, 0.975])
    return Ventaja(float(1 - m.mean() / r.mean()), float(li), float(ls), len(m))
