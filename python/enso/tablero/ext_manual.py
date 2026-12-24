"""Lo que ninguna fuente deja leer sola: cada hueco dice por qué y a qué página ir para anotarlo a mano.

Estas fuentes salen siempre en ``sin_dato`` con su enlace. La consola de datos internos ofrece como registro manual toda
fuente de clase ``manual`` de este documento: la lista vive solo aquí. Medido el 24 de diciembre de 2026
(``docs/tablero/externo.md``): la API de la SUTRAN responde 403, y eso es un «no»; el INDECI no publica un acumulado
nacional que se pueda leer, y sumar los reportes sueltos que sí llegan contaría de menos.
"""

from __future__ import annotations

from typing import Callable

from .ext_base import PERU, Contexto, Fuente, Lectura, ambito, departamentos, hueco

LEY = "Información pública (Ley N° 27806)"
#: Un registro a mano vale un día: la consola lo vence sola con su propia fecha.
UN_DIA = 24


def _fuente(id_: str, institucion: str, producto: str, url: str, dimension: str) -> Fuente:
    return Fuente(id_, institucion, producto, url, LEY, "manual", UN_DIA, dimension)


SUTRAN = _fuente("sutran", "SUTRAN", "Mapa de alertas viales", "https://alertasviales.sutran.gob.pe/", "transporte")
INDECI = _fuente("indeci-impacto", "INDECI, COEN", "Daños acumulados a las personas", "https://www.gob.pe/indeci", "impacto")
SEDAPAL = _fuente("sedapal", "SEDAPAL", "Cortes de agua en Lima y Callao",
                  "https://www.gob.pe/institucion/sedapal/noticias", "agua")
MIDAGRI = _fuente("midagri-precios", "MIDAGRI", "Abastecimiento y precios mayoristas", "https://www.gob.pe/midagri",
                  "alimentos")
SUSALUD = _fuente("susalud-camas", "SUSALUD", "Camas de hospital disponibles", "https://www.gob.pe/susalud", "salud")

IMPACTO = ("fallecidos", "desaparecidos", "heridos", "damnificados", "afectados")


def _vias() -> list[tuple]:
    return [(f"vias:{d}", "Vías nacionales interrumpidas", "tramos", ambito(d)) for d in departamentos()]


def _nacional(id_: str, nombre: str, unidad: str) -> tuple:
    return (f"{id_}:PE", nombre, unidad, dict(PERU))


#: Fuente → (qué huecos deja, por qué no se lee sola).
MANUALES: list[tuple[Fuente, Callable[[], list[tuple]], str]] = [
    (SUTRAN, _vias, "La SUTRAN no permite la lectura automática: se anota a mano"),
    (INDECI, lambda: [_nacional(f"impacto-{k}", f"{k.capitalize()} por las lluvias", "personas") for k in IMPACTO],
     "El INDECI no publica un acumulado nacional que se pueda leer: se anota a mano"),
    (SEDAPAL, lambda: [_nacional("agua-cortes", "Distritos con corte de agua", "distritos")],
     "SEDAPAL no publica sus cortes como datos: se anotan a mano"),
    (MIDAGRI, lambda: [_nacional("alimentos-abastecimiento", "Productos con menor abastecimiento", "productos")],
     "El MIDAGRI no responde fuera del Perú: se anota a mano"),
    (SUSALUD, lambda: [_nacional("camas-disponibles", "Camas de hospital disponibles", "camas")],
     "SUSALUD no publica hoy las camas disponibles como datos: se anotan a mano"),
]


def _lector(fuente: Fuente, filas: Callable[[], list[tuple]], motivo: str) -> Callable[[Contexto], Lectura]:
    def lee(_: Contexto) -> Lectura:
        huecos = [hueco(id_, fuente.dimension, nombre, unidad, fuente, donde, motivo) for id_, nombre, unidad, donde in filas()]
        return Lectura(huecos, None, detalle=motivo, leida=False)
    return lee


LECTORES = [(f, _lector(f, filas, motivo)) for f, filas, motivo in MANUALES]
