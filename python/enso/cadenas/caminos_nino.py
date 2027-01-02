"""Cuánto puede durar este El Niño, en mil caminos enteros de enero a diciembre, que devuelven los porcentajes del ENFEN mes por mes. No va a la pantalla: es para los modelos.

La tabla del ENFEN dice cuánto le da a cada intensidad en cada mes, y no qué mes sigue a cuál: «38 de cada 100 en setiembre» pueden ser caminos que nunca se enfriaron o que se
enfriaron y volvieron. Lo que se sembró en marzo se encuentra con el mar de junio: hace falta el camino.

* **Cómo se hacen.** Salen del índice de la costa (ICEN): desde su diciembre, cómo siguió cada año de 1951 a 2025, y cuánto se aparta un año de otro. De ahí se sortean muchos caminos, y
  se pesan hasta que cada mes tenga los porcentajes del ENFEN (``rastrilla``). Así el enlace entre meses es el que se ha visto, y lo que se cree de cada mes, lo del ENFEN.
* **Pasos como los vistos.** Un cambio de un mes a otro más grande que el mayor desde 1950 pesa muy poco (``FRENO``). Alguno queda, porque la tabla obliga: de mayo a junio de 2027 pone a 9
  de cada 100 en frío cuando un mes antes solo 4 estaban por debajo de lo cálido.
* **De octubre a diciembre no habla el ENFEN:** esos meses siguen con lo que hizo el índice otros años, y el archivo lo dice.
* **Dos juegos.** En los años pasados, los meses enlazados acertaron mejor cuántos meses duró lo cálido que los meses sueltos, y no se distinguieron de «todo en orden», donde el camino más
  caliente lo es todos los meses. Van los dos (``en_orden``): lo que cambie entre uno y otro no se sabe.
* **Lo que no da el ENFEN.** Cuánto pasa de 3,5 °C lo extraordinario. Aquí lo pone la historia, y este diciembre es más caliente que todos los de ella.

Lo midió Expertos con una regla escrita antes: ``docs/tablero/cadenas/caminos-de-el-nino.md``. Los tres caminos de la pantalla (``datos_duracion.CAMINOS``) son ejemplos y no el rango.

Uso: ``python -m enso.cadenas.caminos_nino ICEN.json duracion.json SALIDA``
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import date
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .datos_calido import CALIDO, serie
from .refresco import FuenteCambio

#: Hasta dónde llega cada intensidad del ENFEN, en °C sobre lo usual (Nota Técnica 01-2024). Lo de arriba no tiene tope.
INTENSIDADES, CORTES = ("fria", "neutra", "debil", "moderada", "fuerte", "extraordinaria"), np.array([-0.7, CALIDO, 1.3, 2.1, 3.5])
#: El mayor cambio de un mes a otro en el índice desde 1950, y cuánto menos pesa cada uno que lo pase: e⁻⁸. Con 4 quedan 15 de cada mil; con 8, 9; la tabla obliga a 7 u 8.
PASO, FRENO = 1.06, 8.0
#: De dónde puede partir diciembre y hasta dónde llega un camino: entre lo más frío medido y lo más caliente que da un pronóstico (Centro Europeo, diciembre de 2026).
DICIEMBRE, FRIO, CALOR = (3.5, 7.0), -2.3, 6.5
CAMINOS, PRIMEROS, MESES = 1000, 200, 12
#: Cuánto se puede apartar un porcentaje del que dio el ENFEN, de cada 100.
TOLERA = 2


class Historia(NamedTuple):
    """Cómo siguió el índice, de enero a diciembre, desde su diciembre de antes."""

    empieza: np.ndarray
    por_grado: np.ndarray
    resto: np.ndarray


def anos_de(icen: dict[date, float]) -> list[int]:
    """Los años enteros que tienen también su diciembre de antes."""
    return [a for a in range(min(icen).year + 1, max(icen).year + 1) if date(a, 12, 1) in icen and date(a - 1, 12, 1) in icen]


def historia(icen: dict[date, float], sin: int | None = None) -> Historia:
    """``sin``: el año que se esconde para probar."""
    anos = [a for a in anos_de(icen) if a != sin]
    antes = np.array([icen[date(a - 1, 12, 1)] for a in anos])
    meses = np.array([[icen[date(a, m, 1)] for m in range(1, MESES + 1)] for a in anos])
    (empieza, por_grado), *_ = np.linalg.lstsq(np.c_[np.ones_like(antes), antes], meses, rcond=None)
    return Historia(empieza, por_grado, meses - empieza - antes[:, None] * por_grado)


def sortea(h: Historia, azar: np.random.Generator, cuantos: int) -> np.ndarray:
    """Caminos que se apartan unos de otros como se apartaron los años, sin salirse de lo que puede marcar el índice."""
    lados = np.linalg.cholesky(h.resto.T @ h.resto / (len(h.resto) - 2) + 1e-9 * np.eye(MESES))
    c = h.empieza + azar.uniform(*DICIEMBRE, (cuantos, 1)) * h.por_grado + azar.standard_normal((cuantos, MESES)) @ lados.T
    return c[(c.min(1) > FRIO) & (c.max(1) < CALOR)]


def clases(caminos: np.ndarray) -> np.ndarray:
    """La intensidad de cada mes, de 0 a 5. Lo cálido no incluye su corte de abajo."""
    return np.searchsorted(CORTES, np.round(caminos, 2), side="left")


def rastrilla(clase: np.ndarray, metas: np.ndarray, base: np.ndarray, vueltas: int = 500, basta: float = 0.001) -> np.ndarray:
    """Los pesos más parecidos a ``base`` que dan, en cada mes, lo que pide ``metas``. Se ajusta un mes a la vez y se repite hasta que todos cuadran."""
    n, peso = metas.shape[1], base / base.sum()
    for _ in range(vueltas):
        peor = 0.0
        for m, meta in enumerate(metas):
            hay = np.bincount(clase[:, m], peso, n)
            if (falta := (hay <= 0) & (meta > 0)).any():
                raise FuenteCambio(f"ningún camino llega a {[INTENSIDADES[i] for i in np.nonzero(falta)[0]]} en el mes {m + 1}: la tabla del ENFEN pide algo que la historia no da")
            peor = max(peor, abs(hay - meta).max())
            peso = peso * np.divide(meta, hay, out=np.zeros(n), where=hay > 0)[clase[:, m]]
        if peor < basta:
            return peso / peso.sum()
    raise FuenteCambio(f"los pesos no cuadran con la tabla del ENFEN después de {vueltas} vueltas: queda {100 * peor:.1f} de cada 100")


def _cuenta(clase: np.ndarray, n: int) -> np.ndarray:
    return np.array([np.bincount(c, minlength=n) for c in clase.T], dtype=float)


def elige(clase: np.ndarray, peso: np.ndarray, metas: np.ndarray, cuantos: int, azar: np.random.Generator, ya: tuple[int, ...] = (), cambios: int = 30000) -> list[int]:
    """Cuáles se quedan. Salen por su peso, y luego se cambia uno por otro mientras eso acerque los porcentajes. ``ya``: los que se quedaron antes, que no se tocan."""
    salen = [*azar.choice(len(peso), cuantos - len(ya), p=peso)]
    mes, otros = np.arange(len(metas)), azar.choice(len(peso), cambios, p=peso)
    sobra = _cuenta(clase[[*ya, *salen]][:, mes], metas.shape[1]) - cuantos * metas
    for i, nuevo in zip(azar.integers(0, len(salen), cambios), otros):
        prueba = sobra.copy()
        prueba[mes, clase[salen[i]][mes]] -= 1
        prueba[mes, clase[nuevo][mes]] += 1
        if (prueba**2).sum() < (sobra**2).sum():
            sobra, salen[i] = prueba, nuevo
    return [*ya, *salen]


def saltos(caminos: np.ndarray, peso: np.ndarray | None = None) -> float:
    """De cada cambio de un mes al siguiente, qué parte es mayor que el mayor visto."""
    return float(np.average((abs(np.diff(caminos, axis=1)) > PASO).mean(1), weights=peso))


def caminos(icen: dict[date, float], metas: np.ndarray, semilla: int = 2027, tandas: int = 15) -> np.ndarray:
    """``CAMINOS`` filas de enero a diciembre. Las primeras ``PRIMEROS`` también cumplen solas."""
    azar, h = np.random.default_rng(semilla), historia(icen)
    todos = np.concatenate([sortea(h, azar, 200_000) for _ in range(tandas)])
    grandes = (abs(np.diff(todos[:, : len(metas)], axis=1)) > PASO).sum(1)
    todos, grandes = todos[grandes < 3], grandes[grandes < 3]
    clase = clases(todos)
    peso = rastrilla(clase, metas, np.exp(-FRENO * grandes))
    primeros = elige(clase, peso, metas, PRIMEROS, azar)
    return np.round(todos[elige(clase, peso, metas, CAMINOS, azar, tuple(primeros))], 2)


def en_orden(c: np.ndarray) -> np.ndarray:
    """Los mismos valores de cada mes, con el camino más caliente siempre arriba. Los primeros 200 van repartidos: de cada cinco, uno."""
    orden = np.sort(c, axis=0)
    paso = len(c) // PRIMEROS
    toca = np.arange(len(c)) % paso == paso // 2
    return np.concatenate([orden[toca], orden[~toca]])


def metas_de(tabla: dict) -> np.ndarray:
    """Los porcentajes de la parte ``duracion`` del documento, un renglón por mes desde enero."""
    meses = tabla["meses"]
    if [x["mes"][5:] for x in meses] != [f"{i:02d}" for i in range(1, len(meses) + 1)]:
        raise FuenteCambio(f"la tabla del ENFEN ya no empieza en enero: {[x['mes'] for x in meses]}")
    m = np.array([[x[i] for i in INTENSIDADES] for x in meses], dtype=float)
    return m / m.sum(1, keepdims=True)


def apartados(c: np.ndarray, metas: np.ndarray) -> float:
    """Lo más que se aparta un porcentaje de los del ENFEN, de cada 100."""
    return float(100 * abs(_cuenta(clases(c)[:, : len(metas)], metas.shape[1]) / len(c) - metas).max())


def resumen(c: np.ndarray, hasta: int) -> dict:
    """Lo que los porcentajes de cada mes no dicen solos. ``hasta``: cuántos meses da el ENFEN."""
    calido = c > CALIDO
    seguidos = np.cumprod(calido, axis=1).sum(1)
    return {"caminos": len(c), "calido": [round(100 * float(x), 1) for x in calido.mean(0)], "sinCortarse": [round(100 * float((seguidos > m).mean()), 1) for m in range(c.shape[1])],
            "vuelve": round(100 * float((np.diff(calido[:, :hasta].astype(int), axis=1) > 0).any(1).mean()), 1), "fuerteEnDiciembre": round(100 * float((c[:, -1] > 2.1).mean()), 1),
            "saltos": round(100 * saltos(c[:, :hasta]), 2), "mediana": [round(float(x), 2) for x in np.median(c, axis=0)]}


def escribe(c: np.ndarray, meses: list[str], donde: Path) -> None:
    with open(donde, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["camino", *meses])
        w.writerows([i, *fila] for i, fila in enumerate(c.tolist(), 1))


def main(argv: list[str]) -> int:
    icen, parte, salida = (Path(a) for a in argv)
    tabla = json.loads(parte.read_text(encoding="utf-8"))["duracion"][0]
    metas, ano = metas_de(tabla), tabla["meses"][0]["mes"][:4]
    c = caminos(serie(json.loads(icen.read_text(encoding="utf-8"))), metas)
    juegos, meses = {"enlazados": c, "en-orden": en_orden(c)}, [f"{ano}-{m:02d}" for m in range(1, MESES + 1)]
    for nombre, juego in juegos.items():
        escribe(juego, meses, salida / f"caminos-nino-{ano}-{nombre}.csv")
    dice = {"informe": tabla["fuente"], "datosHasta": tabla["fecha"], "delEnfen": meses[: len(metas)], "deLaHistoria": meses[len(metas):],
            "juegos": {n: {**resumen(j, len(metas)), "seAparta": [round(apartados(x, metas), 2) for x in (j, j[:PRIMEROS])]} for n, j in juegos.items()}}
    (salida / f"caminos-nino-{ano}.json").write_text(json.dumps(dice, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(dice["juegos"], ensure_ascii=False))
    return int(max(x for j in dice["juegos"].values() for x in j["seAparta"]) > TOLERA)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
