"""Lugares donde el Estado llevó, o anunció que llevará, alimentos por la emergencia: notas del PAE, del INDECI y del MIDIS.

Ninguna institución publica qué zonas se quedaron sin comida. Esto es lo más cercano que se puede leer cada día, y dice otra cosa: a
dónde va la ayuda. **Un lugar que no figura es desconocido**: puede no necesitarla o puede no haberla recibido.

* Se leen la búsqueda de gob.pe y el texto de cada nota. Cuenta la que nombra alimentos para llevar (canastas, víveres, raciones,
  donaciones alimentarias) y además la emergencia. El desayuno escolar de siempre, los kits de cocina o los de higiene, no.
* El lugar es el que dice la nota; si solo nombra el departamento, se dice el departamento. Dos notas del mismo lugar son un lugar.

Cómo se midió la regla, en ``docs/tablero/externo.md``.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Callable

from ..textnorm import fold
from .ext_base import (HORAS_HECHO, PERU, Contexto, Fuente, Lectura, ambito, de_esta_corrida, indicador)
from .ext_gobpe import busqueda, entradas

PAGINA = "https://www.gob.pe/institucion/pae/noticias"
AYUDA = Fuente("ayuda-alimentaria", "PAE, INDECI y MIDIS", "Notas sobre alimentos para los afectados", PAGINA,
               "Información pública (Ley N° 27806)", "reporte", 36, "alimentos")
UNA = Fuente("ayuda-alimentaria-lugares", AYUDA.institucion, "Alimentos para los afectados, lugar por lugar", PAGINA, AYUDA.licencia, "reporte",
             HORAS_HECHO, "alimentos")
#: (institución en gob.pe, lo que se busca). Con una sola búsqueda del INDECI faltan notas: no todas dicen «alimentos».
BUSQUEDAS = (("pae", "canastas"), ("indeci", "alimentos"), ("indeci", "donaciones"), ("midis", "alimentos"))
DIAS = 30
#: Hasta dónde se lee una nota. Un discurso largo nombra de todo.
TEXTO = 3000
#: Hasta dónde se busca el lugar si el título no lo dice: más abajo salen los almacenes y las autoridades de otros sitios.
COMIENZO = 900
_COMIDA = re.compile(r"\b(?:canastas? (?:de (?:alimentos|viveres)|alimentari\w+)|viveres|kits? de alimentos|raci(?:on|ones) (?:de alimentos|diarias?|alimentari\w+)"
                     r"|(?:donaciones|bienes|ayuda|asistencia)(?: de ayuda humanitaria)?(?: \w+)? ?\(?(?:\w+ )?,? ?(?:alimentos|alimentari\w+)"
                     r"|(?:entrega|recepcion|traslado|envio)(?: \w+){0,4} de alimentos)\b")
_NO_ES = re.compile(r"\bno alimentari\w+")
_EMERGENCIA = re.compile(r"\b(?:afectad\w+|damnificad\w+|emergencias?|decreto de urgencia|fenomeno (?:de )?el nino|ante el nino|huaicos?|inundaci\w+)\b")


def lleva_alimentos(titulo: str, texto: str) -> bool:
    """¿La nota cuenta que hay alimentos para la gente que afectó la emergencia?"""
    t = _NO_ES.sub(";", fold(f"{titulo}. {texto[:TEXTO]}").lower())
    return bool(_COMIDA.search(t) and _EMERGENCIA.search(t))


def _nombrados(titulo: str, texto: str = "") -> list[str]:
    from ..geo import locate_item

    lugar = locate_item({"title": titulo, "summary": texto}) or {}
    return [p["code"] for p in lugar.get("places") or []]


def lugares(titulo: str, texto: str) -> list[str]:
    """Los distritos que nombra la nota, del departamento de su título; si no nombra ninguno, el departamento. Vacío si no dice dónde."""
    deps = {c[:2] for c in _nombrados(titulo)}
    todos = [c for c in _nombrados(titulo, texto[:COMIENZO]) if not deps or c[:2] in deps]
    return sorted({c for c in todos if len(c) == 6}) or sorted(deps or {c[:2] for c in todos})


def _por_lugar(notas: list[dict]) -> dict[str, dict]:
    """Lugar → su nota más nueva. Un departamento que ya tiene un distrito nombrado no se repite."""
    out: dict[str, dict] = {}
    for n in sorted(notas, key=lambda n: n["hora"], reverse=True):
        for codigo in lugares(n["titulo"], n["texto"]):
            out.setdefault(codigo, n)
    con_distrito = {c[:2] for c in out if len(c) == 6}
    return {c: n for c, n in out.items() if len(c) == 6 or c not in con_distrito}


def ayuda(ctx: Contexto) -> Lectura:
    notas = {n["enlace"]: n for institucion, t in BUSQUEDAS
             for n in entradas(ctx, f"alimentos-{institucion}-{t}.xml", busqueda("noticias", institucion, t), institucion)}
    desde = ctx.ahora - timedelta(days=DIAS)
    suyas = [n for n in notas.values() if n["hora"] >= desde and lleva_alimentos(n["titulo"], n["texto"])]
    donde = _por_lugar(suyas)
    ctx.capas["ayuda-alimentaria"] = (donde,)
    fila = indicador("ayuda-alimentos:PE", "alimentos", f"Lugares con alimentos para los afectados, entregados o anunciados en {DIAS} días", "lugares", AYUDA,
                     dict(PERU), len(donde), ctx.ahora)
    return Lectura([fila], ctx.ahora, None, f"{len(suyas)} notas oficiales. Dice a dónde va la ayuda, no dónde falta comida: de un lugar que no figura, no se sabe")


def lugar_por_lugar(ctx: Contexto) -> Lectura:
    (donde,) = de_esta_corrida(ctx, "ayuda-alimentaria", "las notas de la ayuda alimentaria")
    out = [indicador(f"ayuda-alimento:{codigo}", "alimentos", n["titulo"], "nota", UNA, ambito(codigo), None, min(n["hora"], ctx.ahora), enlace=n["enlace"])
           for codigo, n in sorted(donde.items())]
    return Lectura(out, ctx.ahora, detalle="La hora es la de la nota, no la de la entrega")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(AYUDA, ayuda), (UNA, lugar_por_lugar)]
