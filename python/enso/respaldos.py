"""Las copias de los avisos de 24 horas del SENAMHI: cuándo sirve una, y cómo se dice que lo leído es una copia.

Si el GeoServer del SENAMHI no responde, el aviso de quebradas y el de lluvias llegan de la capa del INDECI (GEOSINPAD, ``news.Feed.alt``)
o de lo que guardó un recolector. La del INDECI va hasta un día atrás y no lo dice: el 28 de diciembre de 2026 a las 16:25 de Lima
traía el aviso del 27, terminado a las 12:00, cuando el SENAMHI ya tenía el del 28 con 438 distritos que faltaban en ella. Sus avisos no
salían como vigentes, y la fuente contaba como leída: el mapa quedaba en calma y nadie decía que faltaba el aviso del día.

La regla: una copia sirve mientras rige su aviso, de las 12:00 del día que lleva escrito a las 12:00 del siguiente, hora de Lima
(``severity.LAYER_SPAN``, lo mismo que decide si un aviso está vigente). No se compara con la fecha de hoy: entre la medianoche y el
mediodía el aviso de ayer es el que rige. Tampoco sirve la que trae el aviso de mañana, filas de dos días o menos filas de las que
tenía: ninguna de las 370 lecturas con avisos de estas capas, del 21 de octubre al 30 de diciembre de 2026, llegó así. Una copia que no
sirve deja la fuente como no leída y conserva sus avisos si tienen fecha: los terminados quedan como terminados, y el Boletín los
necesita para decir que falta el siguiente. Los de una copia sin fecha o adelantada se descartan, porque saldrían como vigentes.

Los ríos tienen su propia regla (``rios.sin_leer``): su copia no dice la hora y ya cuenta como no leída. De ellos aquí solo se mira la
copia vacía. El peligro de incendios no tiene la del INDECI, que llegó vacía en las 12 lecturas del 23 al 29 de diciembre. Lo que guardó
un recolector sí se usa, con la misma regla.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from .feedparse import LIMA
from .severity import LAYER_SPAN

#: Las capas con un aviso por día.
DIARIAS = ("senamhi-quebradas", "senamhi-lluvias", "senamhi-incendios")
INDECI = "INDECI"
#: Lo que el reloj de un recolector puede ir adelantado al de la corrida, como en el Tablero (``tablero.ext_base.ADELANTO``).
ADELANTO = timedelta(minutes=15)
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def _dia(d: datetime) -> str:
    return f"{d.day} de {MESES[d.month - 1]}"


def no_sirve(feed_id: str, dias: set, filas: int, now: datetime) -> str:
    """Por qué una copia no dice qué rige ahora, o "" si sirve. ``dias``: cuándo empieza el aviso de cada fila, ``None`` si no lo dice
    (``hazardparse.layer_days``); ``filas``: cuántas trajo."""
    if not filas:
        return "llegó vacía, y no se sabe si es que no hay avisos o que dejó de actualizarse"
    if feed_id not in DIARIAS:
        return ""
    if len(dias) > 1:
        return "trae filas de días distintos o sin fecha, como si estuviera a medio actualizar"
    desde = next(iter(dias))
    if desde is None:
        return "no dice de qué día es su aviso"
    if _adelantada(desde, now):
        return f"lleva una fecha que aún no llega ({_dia(desde)})"
    if now > desde + LAYER_SPAN:
        return f"su último aviso es del {_dia(desde)} y terminó el {_dia(desde + LAYER_SPAN)} a las 12:00"
    return ""


def _adelantada(desde: datetime, now: datetime) -> bool:
    """El aviso es de un día que en Lima aún no empieza. El de hoy vale desde la mañana: el de incendios sale antes del mediodía."""
    return desde.date() > now.astimezone(LIMA).date()


def _con_fecha(dias: set, now: datetime) -> bool:
    """Todas las filas dicen un día que ya llegó: de una sin día, o de uno adelantado, el aviso saldría como vigente desde ahora."""
    return None not in dias and not any(_adelantada(d, now) for d in dias)


def _vacia_vieja(st: dict, now: datetime) -> str:
    """Una capa vacía que guardó un recolector es la respuesta del SENAMHI, que así contesta cuando no hay avisos. No lleva fecha: vale
    24 horas desde que se guardó. Con una hora futura no se sabe de cuándo es: sin ese límite valdría hasta que esa hora llegara."""
    try:
        edad = now - datetime.fromisoformat(st.get("copyAt") or "")
        if -ADELANTO <= edad <= LAYER_SPAN:
            return ""
        if edad < timedelta(0):
            return "llegó vacía y la hora en que se guardó aún no llega"
    except (TypeError, ValueError):
        pass  # sin una hora que se pueda leer no se sabe de cuándo es
    return "llegó vacía y no se guardó en las últimas 24 horas"


def _quien(st: dict) -> str:
    return f"la copia del {st['copyFrom']}" if st.get("copyFrom") else "la copia guardada del SENAMHI"


def _es_copia(f, st: dict) -> bool:
    """Una capa de avisos (``f.layer``) que se leyó, y no del SENAMHI: del INDECI o de lo que guardó un recolector."""
    return bool(st["ok"] and f.layer and (st.get("channel") or st.get("copyFrom")))


def revisa(f, res: tuple, now: datetime) -> tuple:
    """La lectura de una copia, o la misma como no leída si no dice qué rige ahora: con sus avisos si todas sus filas tienen una fecha
    que ya llegó, o sin ninguno. Una lectura directa del SENAMHI no se toca."""
    st, found, body = res
    if not (body and _es_copia(f, st)):
        return res
    from .hazardparse import layer_days

    dias, filas = layer_days(body)
    fechada = _con_fecha(dias, now)
    if dias and fechada and f.id in DIARIAS:
        st["noticeDay"] = max(dias).date().isoformat()
    why = _por_que(f, st, dias, filas, now)
    if why:
        st.update({"ok": False, "active": False, "error": f"{_quien(st)} no sirve: {why}", "copyRejected": why})
    return st, found if fechada or not why else [], body


def _por_que(f, st: dict, dias: set, filas: int, now: datetime) -> str:
    """``no_sirve``, y lo que se sabe por el estado de la lectura: si lo vacío lo respondió el SENAMHI y si llegó entera."""
    if not filas and not st.get("copyFrom"):
        return _vacia_vieja(st, now) if f.id in DIARIAS else ""  # los ríos: ``rios.sin_leer``
    return no_sirve(f.id, dias, filas, now) or (f"llegó incompleta ({st['truncated']})" if st.get("truncated") and f.id in DIARIAS else "")


def mas_nueva(rechazadas: list[tuple]) -> tuple:
    """De las copias que no sirven, los avisos y el cuerpo de la que trae el más nuevo."""
    _, found, body = max(rechazadas, key=lambda r: r[0].get("noticeDay") or "", default=(None, [], None))
    return found, body


def fila(st: dict) -> dict:
    """Lo que el sitio dice de una copia en la fila de su fuente: de quién es, de qué día es su aviso y si no sirvió."""
    return {k: st[k] for k in ("copyFrom", "noticeDay", "copyRejected") if st.get(k)}
