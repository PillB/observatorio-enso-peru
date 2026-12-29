"""Lo que ninguna fuente deja leer sola: cada hueco dice por qué y a qué página ir para anotarlo a mano.

Estas fuentes salen siempre en ``sin_dato`` con su enlace. La consola de datos internos ofrece como registro manual toda
fuente de clase ``manual`` de este documento: la lista vive solo aquí. Medido el 24 de diciembre de 2026
(``docs/tablero/externo.md``): el INDECI no publica un acumulado nacional que se pueda leer, y la suma
de los reportes que sí llegan (``ext_coen``) es solo un mínimo.
"""

from __future__ import annotations

from typing import Callable

from .ext_base import PERU, Contexto, Fuente, Lectura, hueco

LEY = "Información pública (Ley N° 27806)"
#: Un registro a mano vale un día: la consola lo vence sola con su propia fecha.
UN_DIA = 24


def _fuente(id_: str, institucion: str, producto: str, url: str, dimension: str) -> Fuente:
    return Fuente(id_, institucion, producto, url, LEY, "manual", UN_DIA, dimension)


INDECI = _fuente("indeci-impacto", "INDECI, COEN", "Daños acumulados a las personas",
                 "https://www.gob.pe/institucion/indeci/noticias", "impacto")

IMPACTO = ("fallecidos", "desaparecidos", "heridos", "damnificados", "afectados")



def _nacional(id_: str, nombre: str, unidad: str) -> tuple:
    return (f"{id_}:PE", nombre, unidad, dict(PERU))


#: Fuente → (qué huecos deja, qué dice cada uno). El motivo sale en cada fila: corto. El INDECI da el acumulado nacional en notas
#: de prensa, no en una tabla: se anota a mano, con la fecha de la nota.
MANUALES: list[tuple[Fuente, Callable[[], list[tuple]], str]] = [
    (INDECI, lambda: [_nacional(f"impacto-{k}", f"{k.capitalize()} por las lluvias", "personas") for k in IMPACTO],
     "Sin cifra al día"),
]


def _lector(fuente: Fuente, filas: Callable[[], list[tuple]], motivo: str) -> Callable[[Contexto], Lectura]:
    def lee(_: Contexto) -> Lectura:
        huecos = [hueco(id_, fuente.dimension, nombre, unidad, fuente, donde, motivo) for id_, nombre, unidad, donde in filas()]
        return Lectura(huecos, None, detalle=motivo, leida=False)
    return lee


LECTORES = [(f, _lector(f, filas, motivo)) for f, filas, motivo in MANUALES]
