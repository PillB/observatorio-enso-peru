"""Lo que suma cada enfermedad de la sala diaria desde el 1 de noviembre hasta su último corte, y cuántos de esos casos están confirmados.

La semana que se muestra para comparar es la última completa (``ext_salud.cerrada``), y va una semana atrás. Esto es lo otro que hace falta para
decidir: todo lo notificado hasta hoy, con las semanas que aún se completan y la que está en curso. Puede subir, y por eso no se compara con nada.

Sale de la memoria de la historia (``ext_serie``) y no de la sala: en enero la sala solo trae el año nuevo, y la cuenta tiene que seguir.
El CDC llama «probable» al caso que cumple la definición y todavía no tiene laboratorio: es el que mucha gente llama sospechoso.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from . import ext_diaria, ext_fin_de_anio
from .ext_base import Contexto, Fuente, desde_iso
from .ext_boletines import LEPTO
from .ext_salud import DENGUE, _dia, de_diaria
from .ext_serie import TEMPORADA, UN_ANIO, _cuantas, _domingo, _perdidas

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


def _confirmados(estado: dict, enfermedad: str, leida: ext_diaria.Diaria, casos: dict) -> dict[str, int]:
    """Los de cada semana, guardados aparte porque en enero la sala ya no da los de diciembre. Con los casos de esa semana en
    la misma lectura: si otra sala los corrigió después, no salen, porque faltarían confirmados. No se publican semana por semana: solo su suma."""
    memoria = estado.setdefault("confirmados", {}).setdefault(enfermedad, {})
    todos = _por_domingo(leida, leida.pais("casos"))
    memoria.update({d: [n, todos[d]] for d, n in _por_domingo(leida, leida.confirmados or []).items() if d >= TEMPORADA.isoformat()})
    copia = ext_fin_de_anio.confirmados(enfermedad)  # por si la memoria se perdió
    return {d: n for guardados in (copia, memoria) for d, (n, suyos) in guardados.items() if casos.get(d) == suyos}


def _por_domingo(leida: ext_diaria.Diaria, valores: list[int]) -> dict[str, int]:
    return {_domingo(leida.anio, s).isoformat(): n for s, n in enumerate(valores, 1) if s <= _cuantas(leida.anio)}


def _sin_perdidas(id_: str, semanas: dict, hasta: date, cortes: dict) -> dict:
    """Las que quedaron a medio leer y ya nadie completó no cuentan (``ext_serie``): el total saldría bajo."""
    perdidas = _perdidas(id_, [date.fromisoformat(d) for d in semanas], hasta, cortes)
    return {d: n for d, n in semanas.items() if date.fromisoformat(d) not in perdidas}


def _de(ctx: Contexto, enfermedad: str, series: dict) -> list[dict]:
    guardada = ctx.estado.get(f"cdc-diaria-{enfermedad}")
    if not guardada:
        return []
    leida, id_, cortes = ext_diaria._de(guardada), f"{enfermedad}-se:PE", series.get("cortes", {})
    firmes = _confirmados(ctx.estado, enfermedad, leida, series["semanas"].get(id_, {}))
    if not TEMPORADA <= leida.corte < TEMPORADA + UN_ANIO:
        return []
    semanas = _sin_perdidas(id_, series["semanas"].get(id_, {}), leida.corte, cortes)
    hasta = _hasta(semanas, leida.corte)
    return _filas(de_diaria(ctx, FUENTES[enfermedad], enfermedad, leida), hasta, _suma(semanas, hasta), _suma(firmes, hasta))


def _filas(b, hasta: date, total: Optional[int], firmes: Optional[int]) -> list[dict]:
    if total is None:
        return []
    rango = f"del {_dia(TEMPORADA)} al {_dia(hasta)}"
    filas = [b.personas(f"{b.que}-a-hoy:PE", f"Casos de {b.que} {rango}, confirmados y probables: puede subir", "PE", total)]
    if firmes is not None and firmes <= total and not 0 < total - firmes < 5:  # restando se sabrían los probables
        filas.append(b.personas(f"{b.que}-a-hoy-confirmados:PE", f"Casos confirmados de {b.que} {rango}", "PE", firmes, denominador=total))
    return [{**f, "enlace": ext_diaria.pagina(b.que)} for f in filas]


def agrega(ctx: Contexto, filas: list[dict]) -> None:
    filas += [f for e in FUENTES for f in _de(ctx, e, ctx.estado["series"]) if not f["datosHasta"] or desde_iso(f["datosHasta"]) <= ctx.ahora]  # una hora futura frena todo el envío
