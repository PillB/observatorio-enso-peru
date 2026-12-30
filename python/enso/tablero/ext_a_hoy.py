"""Lo que suma cada enfermedad de la sala diaria desde el 1 de noviembre hasta su último corte, y cuántos de esos casos están confirmados.

La semana que se muestra para comparar es la última completa (``ext_salud.cerrada``), y va una semana atrás. Esto es lo otro que hace falta para
decidir: todo lo notificado hasta hoy, con las semanas que aún se completan y la que está en curso. Puede subir, y por eso no se compara con nada.

Sale de la memoria de la historia (``ext_serie``) y no de la sala: en enero la sala solo trae el año nuevo, y la cuenta tiene que seguir.
El CDC llama «probable» al caso que cumple la definición y todavía no tiene laboratorio: es el que mucha gente llama sospechoso.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from . import ext_diaria
from .ext_base import Contexto, Fuente
from .ext_boletines import LEPTO
from .ext_salud import DENGUE, _dia, de_diaria
from .ext_serie import TEMPORADA, UN_ANIO, _domingo

FUENTES: dict[str, Fuente] = {"dengue": DENGUE, "leptospirosis": LEPTO}


def _domingos(hasta: date) -> list[str]:
    """Las semanas desde la del 1 de noviembre hasta la de ese día."""
    return [(TEMPORADA + timedelta(weeks=n)).isoformat() for n in range((hasta - TEMPORADA).days // 7 + 1)]


def _hasta(semanas: dict, corte: date) -> date:
    """El corte, o el sábado anterior si la semana en curso no se sabe: aún no tiene columna, o lleva de 1 a 4 personas y restando se sabría."""
    ultima = date.fromisoformat(_domingos(corte)[-1])
    n = semanas.get(ultima.isoformat())
    return ultima - timedelta(days=1) if n is None or 0 < n < 5 else corte


def _suma(semanas: dict, hasta: date) -> Optional[int]:
    """Si falta una semana no hay total: uno incompleto se leería como la cuenta entera."""
    valores = [semanas.get(d) for d in _domingos(hasta)]
    return None if not valores or None in valores else sum(valores)


def _confirmados(estado: dict, enfermedad: str, leida: ext_diaria.Diaria) -> dict[str, int]:
    """Los de cada semana, guardados aparte porque en enero la sala ya no da los de diciembre. No salen semana por semana: solo su suma."""
    memoria = estado.setdefault("confirmados", {}).setdefault(enfermedad, {})
    memoria.update({_domingo(leida.corte.year, s).isoformat(): n for s, n in enumerate(leida.confirmados or [], 1) if _domingo(leida.corte.year, s) >= TEMPORADA})
    return memoria


def _de(ctx: Contexto, enfermedad: str, semanas: dict) -> list[dict]:
    guardada = ctx.estado.get(f"cdc-diaria-{enfermedad}")
    if not guardada:
        return []
    leida = ext_diaria._de(guardada)
    firmes = _confirmados(ctx.estado, enfermedad, leida)
    if not TEMPORADA <= leida.corte < TEMPORADA + UN_ANIO:
        return []
    hasta = _hasta(semanas, leida.corte)
    return _filas(de_diaria(ctx, FUENTES[enfermedad], enfermedad, leida), hasta, _suma(semanas, hasta), _suma(firmes, hasta))


def _filas(b, hasta: date, total: Optional[int], firmes: Optional[int]) -> list[dict]:
    if total is None:
        return []
    rango = f"del {_dia(TEMPORADA)} al {_dia(hasta)}"
    filas = [b.personas(f"{b.que}-a-hoy:PE", f"Casos de {b.que} {rango}, confirmados y probables: puede subir", "PE", total)]
    if firmes is not None and firmes <= total:
        filas.append(b.personas(f"{b.que}-a-hoy-confirmados:PE", f"Casos confirmados de {b.que} {rango}", "PE", firmes, denominador=total))
    return [{**f, "enlace": ext_diaria.pagina(b.que)} for f in filas]


def agrega(ctx: Contexto, filas: list[dict]) -> None:
    semanas = ctx.estado["series"]["semanas"]
    filas += [f for e in FUENTES for f in _de(ctx, e, semanas.get(f"{e}-se:PE", {}))]
