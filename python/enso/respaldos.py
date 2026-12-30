"""Las copias de los avisos de 24 horas del SENAMHI: cuándo sirve una, y cómo se dice que lo leído es una copia.

Si el GeoServer del SENAMHI no responde, el aviso de quebradas y el de lluvias llegan de la capa del INDECI (GEOSINPAD, ``news.Feed.alt``)
o de lo que guardó un recolector. La del INDECI va hasta un día atrás y no lo dice: el 28 de diciembre de 2026 a las 16:25 de Lima
traía el aviso del 27, terminado a las 12:00, cuando el SENAMHI ya tenía el del 28 con 438 distritos que faltaban en ella. Sus avisos no
salían como vigentes, y la fuente contaba como leída: el mapa quedaba en calma y nadie decía que faltaba el aviso del día.

La regla: una copia sirve mientras rige su aviso más nuevo, de las 12:00 del día que lleva escrito a las 12:00 del siguiente, hora de
Lima (``severity.LAYER_SPAN``, lo mismo que decide si un aviso está vigente). No se compara con la fecha de hoy: entre la medianoche y
el mediodía el aviso de ayer es el que rige. Una copia que no sirve deja la fuente como no leída; sus avisos quedan como terminados,
que es lo que son, porque el Boletín los necesita para decir que falta el siguiente.

Los ríos tienen su propia regla (``rios.sin_leer``): su copia no dice la hora y ya cuenta como no leída. De ellos aquí solo se mira la
copia vacía, y el aviso de incendios no tiene copia: la del INDECI llegó vacía en las 12 lecturas del 23 al 29 de diciembre.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from .severity import LAYER_SPAN

#: Las capas con un aviso por día.
DIARIAS = ("senamhi-quebradas", "senamhi-lluvias")
INDECI = "INDECI"
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def _dia(d: datetime) -> str:
    return f"{d.day} de {MESES[d.month - 1]}"


def no_sirve(feed_id: str, desde: Optional[datetime], filas: int, now: datetime) -> str:
    """Por qué una copia no dice qué rige ahora, o "" si sirve. ``desde``: cuándo empieza su aviso más nuevo (``hazardparse.layer_start``);
    ``filas``: cuántas trajo."""
    if not filas:
        return "llegó vacía, y no se sabe si es que no hay avisos o que dejó de actualizarse"
    if feed_id not in DIARIAS:
        return ""
    if desde is None:
        return "no dice de qué día es su aviso"
    if desde - now > LAYER_SPAN:
        return f"lleva una fecha que aún no llega ({_dia(desde)})"
    if now > desde + LAYER_SPAN:
        return f"su último aviso es del {_dia(desde)} y terminó el {_dia(desde + LAYER_SPAN)} a las 12:00"
    return ""


def _quien(st: dict) -> str:
    return f"la copia del {st['copyFrom']}" if st.get("copyFrom") else "la copia guardada del SENAMHI"


def _es_copia(f, st: dict) -> bool:
    """Una capa de avisos (``f.layer``) que se leyó, y no del SENAMHI: del INDECI o de lo que guardó un recolector."""
    return bool(st["ok"] and f.layer and (st.get("channel") or st.get("copyFrom")))


def revisa(f, res: tuple, now: datetime) -> tuple:
    """La lectura de una copia, o la misma como no leída (con sus avisos, que ya terminaron) si no dice qué rige ahora. Una lectura
    directa del SENAMHI no se toca."""
    st, found, body = res
    if not (body and _es_copia(f, st)):
        return res
    from .hazardparse import layer_start

    desde, filas = layer_start(body)
    if filas == 0 and not st.get("copyFrom"):
        return res  # vacía, pero es la respuesta del SENAMHI que guardó un recolector: así responde cuando no hay avisos
    if desde and f.id in DIARIAS:
        st["noticeDay"] = desde.date().isoformat()
    why = no_sirve(f.id, desde, filas, now)
    if why:
        st.update({"ok": False, "active": False, "error": f"{_quien(st)} no sirve: {why}", "copyRejected": why})
    return st, found, body


def mas_nueva(rechazadas: list[tuple]) -> tuple:
    """De las copias que no sirven, los avisos y el cuerpo de la que trae el más nuevo."""
    _, found, body = max(rechazadas, key=lambda r: r[0].get("noticeDay") or "", default=(None, [], None))
    return found, body


def fila(st: dict) -> dict:
    """Lo que el sitio dice de una copia en la fila de su fuente: de quién es, de qué día es su aviso y si no sirvió."""
    return {k: st[k] for k in ("copyFrom", "noticeDay", "copyRejected") if st.get(k)}
