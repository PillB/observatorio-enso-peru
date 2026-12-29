"""El corte de las 07:00 de Lima y la comparación con el de ayer.

El documento se rehace cada hora; ``corte`` es su hora en punto. Además se guarda, sin volver a tocarlo, lo que decía el
primer documento de cada día desde las 07:00: es «cómo amaneció». ``anterior`` compara siempre con el amanecer del día
previo al corte de la mañana vigente, así que el cambio que se ve a las 15:00 es el mismo «desde ayer» de las 07:15.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from .ext_base import LIMA

HORA = 7
#: Si el robot no corrió entre las 07:00 y las 10:00, ese día no tiene corte: una foto de mediodía no es el amanecer.
TOLERANCIA_HORAS = 3
GUARDA_DIAS = 8
#: Lo que no se compara con ayer: las muertes de los últimos días siempre están incompletas, y al cambiar de mes el mismo
#: indicador pasa a hablar de otro.
SIN_AYER = "defunciones-"
#: Lo que dice el nombre de una cuenta a la que le falta leer parte de su fuente. No se guarda ni se compara: con 31 reportes sin leer,
#: 64 fallecidos después de 90 parecería que bajaron, y 90 después de 64, que murieron 26 en un día.
A_MEDIAS = "por leer)"


def en_punto(ahora: datetime) -> datetime:
    return ahora.replace(minute=0, second=0, microsecond=0)


def dia_vigente(ahora: datetime) -> str:
    """El día (de Lima) del último corte de las 07:00: a las 06:59 todavía es el de ayer."""
    return (ahora.astimezone(LIMA) - timedelta(hours=HORA)).date().isoformat()


def _amanecer(dia: str) -> datetime:
    return datetime.fromisoformat(dia).replace(hour=HORA, tzinfo=LIMA)


def _comparable(i: dict) -> bool:
    return not i["id"].startswith(SIN_AYER) and A_MEDIAS not in i.get("nombre", "")


def congela(estado: dict, indicadores: list[dict], ahora: datetime) -> bool:
    """Guarda el corte del día si aún no está. Devuelve si lo guardó."""
    cortes, dia = estado.setdefault("cortes", {}), dia_vigente(ahora)
    if dia in cortes or ahora - _amanecer(dia) >= timedelta(hours=TOLERANCIA_HORAS):
        return False
    cortes[dia] = {i["id"]: [i["valor"], i["datosHasta"]] for i in indicadores
                   if i["valor"] is not None and _comparable(i)}
    for viejo in sorted(cortes)[:-GUARDA_DIAS]:
        del cortes[viejo]
    return True


def compara(estado: dict, indicadores: list[dict], ahora: datetime) -> None:
    """Pone en cada indicador lo que decía el corte de la mañana anterior; ``None`` si ese día no hubo corte o el
    indicador no tenía dato. Un indicador sin dato hoy conserva el de ayer: es lo último que se supo."""
    ayer = (datetime.fromisoformat(dia_vigente(ahora)) - timedelta(days=1)).date().isoformat()
    corte = estado.get("cortes", {}).get(ayer, {})
    for i in indicadores:
        visto = corte.get(i["id"]) if _comparable(i) else None
        i["anterior"] = {"valor": visto[0], "datosHasta": visto[1]} if visto else None
