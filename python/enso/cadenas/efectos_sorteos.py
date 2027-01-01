"""Las preguntas que se miden, cada una con su panel, su prueba de azar y hasta qué semana puede leer.

Los mil repartos de cada una cuestan minutos. Se guardan con la huella de los datos con que se hicieron: si los datos no cambiaron no se repiten, y si cambiaron
no se reusan. Una prueba de azar vieja al lado de una cifra nueva no avisaría de nada.
"""

from __future__ import annotations

import hashlib
import multiprocessing
import os
from datetime import date
from functools import partial
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Optional

import numpy as np

from . import efectos_cortes as cortes
from . import efectos_enlaces as precios
from . import efectos_lluvia as campo
from . import efectos_lluvia_larga as larga
from . import efectos_ruta as ruta
from .efectos import Encargo, Hallazgo, examina
from .efectos_azar import Azar, Listo, prepara, sortea
from .efectos_lp import Panel, tramos

#: En cuántas tandas se parten los repartos. Cada una tiene su semilla: el resultado no depende de cuántos procesos haya.
TANDAS = 20


class Pregunta(NamedTuple):
    panel: Callable[[Path, date], Panel]
    #: (datos, hasta, semilla, veces) → la causa repartida al azar, tantas veces.
    causas: Callable[[Path, date, int, int], Iterator[np.ndarray]]
    encarga: Callable[[Path, date, Azar], Encargo]
    medida: str
    #: Si ya se gastó su prueba con 2026, lee hasta la última semana. Si no, 2026 sigue cerrado: abrirlo lo decide quien valida.
    abierta: bool = False


def _precio(bajas: bool) -> Pregunta:
    return Pregunta(lambda d, h: precios.precios(d, bajas, hasta=h).panel, lambda d, h, s, n: precios.causas_precios(d, bajas, s, n, h),
                    lambda d, h, z: precios.encargo_precios(d, bajas, z, hasta=h), str(precios.SEMANA), True)


def _lima(que: str) -> Pregunta:
    return Pregunta(lambda d, h: campo.lima(d, que)[0], lambda d, h, s, n: campo.causas_lima(d, s, n), lambda d, h, z: campo.encargo_lima(d, que, z), campo.NOMBRE)


#: Lo que llega, de 2013 a 2025, con el promedio de los dos satélites.
_LLUEVE = larga.PREGUNTAS[campo.NOMBRE].corte
_LLEGA = Pregunta(lambda d, h: larga.panel(d, "junto", larga.expuesto(d, _LLUEVE)), lambda d, h, s, n: larga.causas(d, _LLUEVE.fuentes, s, n),
                  lambda d, h, z: larga.encargo(d, "junto", campo.NOMBRE, z), campo.NOMBRE)

PREGUNTAS = {
    "alzas": _precio(False), "bajas": _precio(True), "toneladas": _LLEGA, "precio": _lima("precio"),
    "ruta": Pregunta(lambda d, h: ruta.panel(d)[0], lambda d, h, s, n: ruta.causas(d, s, n), lambda d, h, z: ruta.encargo_ruta(d, z), campo.NOMBRE),
    "cortes": Pregunta(lambda d, h: cortes.panel_cortes(d)[0], lambda d, h, s, n: cortes.causas(d, s, n), lambda d, h, z: cortes.encargo_cortes(d, z), campo.NOMBRE),
}


def hasta(datos: Path, cual: str) -> date:
    return precios.ultima_semana(datos) if PREGUNTAS[cual].abierta else precios.ULTIMA


def huella(p: Panel, un_reparto: np.ndarray) -> str:
    """De los números que entran a la cuenta y del primer reparto, que depende de la historia de donde sale."""
    h = hashlib.sha256(f"{precios.SORTEOS}/{TANDAS}".encode())
    for x in (p.resultado, p.causa, p.peso, un_reparto):
        h.update(np.ascontiguousarray(np.round(x, 9) + 0.0).tobytes())
    return h.hexdigest()[:12]


#: Lo que no cambia entre repartos. Los procesos lo heredan ya armado: copiarlo a cada uno costaría más que la cuenta.
_LISTO: Optional[Listo] = None


def _tanda(cual: str, datos: Path, h: date, semilla: int) -> Azar:
    return sortea(_LISTO, PREGUNTAS[cual].causas(datos, h, semilla, precios.SORTEOS // TANDAS))


def reparte(datos: Path, h: date, cual: str) -> Azar:
    global _LISTO
    p = PREGUNTAS[cual].panel(datos, h)
    _LISTO = prepara(p, tramos(p))
    try:
        with multiprocessing.get_context("fork").Pool(os.cpu_count()) as procesos:
            return precios.en_partes(procesos.map(partial(_tanda, cual, datos, h), range(TANDAS), chunksize=1))
    finally:
        _LISTO = None


def azar(datos: Path, guardados: Path, cual: str) -> Azar:
    """De lo guardado si es de estos mismos datos; si no, se reparte otra vez y queda guardado en lugar de lo viejo."""
    h = hasta(datos, cual)
    firma = huella(PREGUNTAS[cual].panel(datos, h), next(PREGUNTAS[cual].causas(datos, h, 0, 1)))
    este = guardados / f"{cual}-{firma}.npz"
    if not este.exists():
        z = reparte(datos, h, cual)
        for viejo in guardados.glob(f"{cual}-*.npz"):
            viejo.unlink()
        np.savez_compressed(este, medidas=np.array(z.medidas), valor=z.valor, error=z.error)
    with np.load(este) as x:
        return Azar(tuple(x["medidas"].tolist()), x["valor"], x["error"])


def mide(datos: Path, guardados: Path, cual: str) -> tuple[Encargo, Hallazgo]:
    """Supone que los repartos ya están: aquí solo se leen."""
    e = PREGUNTAS[cual].encarga(datos, hasta(datos, cual), azar(datos, guardados, cual))
    return e, examina(e, PREGUNTAS[cual].medida)
