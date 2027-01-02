"""La regla de la señal de GLP vehicular: qué provincia tiene más grifos callados que el resto del país.

Un grifo es **habitual** si registró un precio en 20 o más de los 28 días anteriores. De los habituales de una provincia se mira
qué parte no registró ni ese día ni el anterior, y se le resta la misma parte en el resto del país. Con 25 puntos o más, hay un
posible desabastecimiento. Una provincia con menos de 12 habituales no se juzga.

La regla se escribió el 30 de diciembre de 2026 mirando solo enero a agosto, y se probó una sola vez con septiembre a diciembre
(docs/tablero/glp-senal.md). Se vuelve a probar con enero de 2027: hasta entonces estos números no se tocan.
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable, Mapping, NamedTuple

ATRAS, HABITUAL, MINIMO, LIMITE = 28, 20, 12, .25
#: Fuera de esto la lectura no se cree (septiembre a diciembre de 2026: 781 habituales el día que menos hubo; callados dos días
#: en el país, 8,5 % el día que más, y 11,5 % el 29 de julio; callados un día, 59 % el domingo que más).
HABITUALES_PAIS, CALLADOS_DOS, CALLADOS_UNO = 600, .25, .75

Conteo = tuple[int, int]  # (habituales, los que callaron ese día y el anterior)


class Dia(NamedTuple):
    """Un día contado. ``lugares``: los habituales de cada provincia; ``None`` junta las que no están en la lista del INEI."""

    lugares: dict
    callados: int  # habituales del país que no registraron ese día

    @property
    def pais(self) -> Conteo:
        return sum(u for u, _ in self.lugares.values()), sum(s for _, s in self.lugares.values())


def cuenta(registros: Mapping[tuple, set], dia: int) -> Dia:
    """``registros``: {(provincia, grifo): los días en que registró}. Quien llama ya comprobó que hay ``ATRAS`` días antes."""
    habituales, dos, callados = Counter(), Counter(), 0
    for (lugar, _), dias in registros.items():
        if sum(dia - k in dias for k in range(1, ATRAS + 1)) < HABITUAL:
            continue
        habituales[lugar] += 1
        callados += dia not in dias
        dos[lugar] += dia not in dias and dia - 1 not in dias
    return Dia({k: (u, dos[k]) for k, u in habituales.items()}, callados)


def puntos(conteo: Conteo, pais: Conteo) -> float:
    """La parte callada de la provincia menos la del resto del país, de −1 a 1."""
    (u, s), (todos, sin) = conteo, pais
    return s / u - ((sin - s) / (todos - u) if todos > u else 0)


def juzga(lugares: Mapping, pais: Conteo) -> dict:
    """{provincia: puntos} de las que se pueden juzgar."""
    return {k: puntos(c, pais) for k, c in lugares.items() if k is not None and c[0] >= MINIMO}


def posibles(juzgadas: Mapping[str, float]) -> list[str]:
    return sorted(k for k, p in juzgadas.items() if p >= LIMITE)


def juzgables(vistos: Iterable[int], inicio: int, desde: int, hasta: int) -> list[int]:
    """Los días que se pueden juzgar: con sus 28 anteriores en el archivo, y con registros ese día y el anterior. Un día que falta en
    el archivo no es un día callado."""
    vistos = set(vistos)
    return [d for d in range(max(desde, inicio + ATRAS), hasta + 1) if d in vistos and d - 1 in vistos]


def no_creible(dia: Dia) -> str | None:
    """Por qué un día no se muestra, o ``None``. «pais»: calla todo el país, y esta señal no distingue una falla del registro de un
    desabastecimiento nacional."""
    todos, sin = dia.pais
    if todos < HABITUALES_PAIS:
        return "pocos"
    return "pais" if sin / todos >= CALLADOS_DOS or dia.callados / todos >= CALLADOS_UNO else None
