"""El reemplazo del SIEA mientras calla: los días que siguen a su último, del reporte diario del Gran Mercado (``datos_boletin.py``).

Va **encima** de la historia, nunca dentro: en su propia carpeta de la rama y en su propia carpeta de trabajo. Lo ve solo el documento, en el último precio y en los días sueltos.
Quien pronostica, firma o mide un efecto sigue con el SIEA: nadie midió sus cuentas con esto. Cuando el SIEA vuelve a dar esos días el reemplazo deja de usarse solo, y no queda
como una corrección de la fuente.

No arma semanas: el reporte no dice de dónde vino cada carga, y el sábado no lo cuenta nadie.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Callable, Iterable, Mapping, NamedTuple, Optional

from enso.tablero.alimentos_refresco import Fuente
from enso.tablero.ext_base import LIMA, desde_iso

from .refresco import Clave, Dato, Filas

CARPETA, UN_DIA = "respaldo", timedelta(days=1)
#: Los archivos que reemplaza y cuántos días de la semana trae cada uno en el SIEA, desde el lunes: el domingo no se toman precios. De 2019 a 2026 no faltó ninguno de esos días.
TRAEN = {"siea-ingreso": 7, "siea-precio-lima": 6}
#: Desde cuántos días sin llegar se pregunta aunque el SIEA responda. Uno es lo de siempre: informa al día siguiente.
ATRASO = 2


class Reemplazo(NamedTuple):
    """``marca`` y ``lee`` reciben (desde, hoy). ``lee`` da archivo → filas, desde ese día y sin el de hoy. ``marca`` cambia cada vez que ``lee`` traería algo más: también
    al día siguiente de un reporte, cuando lo de ese día ya entra."""

    id: str
    nombre: str
    publica: str
    marca: Callable[[date, date], str]
    lee: Callable[[date, date], Mapping[str, Iterable[tuple]]]


def ultimos(siea: Mapping[str, Filas]) -> dict[str, date]:
    """Hasta qué día llega el SIEA en cada archivo que se puede reemplazar."""
    return {a: date.fromisoformat(max(k.fecha for k in siea[a])) for a in TRAEN}


def faltan(ultimo: date, hoy: date, traen: int) -> int:
    """Cuántos días con dato pasaron desde el último, sin contar el de hoy."""
    return sum((ultimo + UN_DIA * n).weekday() < traen for n in range(1, (hoy - ultimo).days))


def hace_falta(hasta: Mapping[str, date], falla: Optional[dict], hoy: date) -> bool:
    """Si falta un día y el SIEA no responde desde ayer o antes, o si faltan dos aunque responda."""
    desde_ayer = falla is not None and desde_iso(falla["desde"]).astimezone(LIMA).date() < hoy
    return max(faltan(u, hoy, TRAEN[a]) for a, u in hasta.items()) >= (1 if desde_ayer else ATRASO)


def despues(filas: Mapping[str, Filas], hasta: Mapping[str, date]) -> dict[str, Filas]:
    """De cada archivo, solo los días que el SIEA todavía no da."""
    return {a: {k: d for k, d in filas[a].items() if k.fecha > u.isoformat()} for a, u in hasta.items()}


def _hasta(d: dict, hasta: Mapping[str, date]) -> str:
    """Si el reporte tampoco trae nada más nuevo, llega hasta donde llega el SIEA: no es una falla."""
    return max([k.fecha for filas in d["filas"].values() for k in filas] + [max(hasta.values()).isoformat()])


def fuente(r: Reemplazo, hasta: Mapping[str, date], viejo: Mapping[str, Filas], hoy: date) -> Fuente:
    """``dato``: archivo → los días que siguen al SIEA. Cada fila conserva el día en que se supo por primera vez."""
    desde = min(hasta.values()) + UN_DIA

    def lee() -> dict:
        vienen = {a: {Clave(s, lugar, str(dia)): v for s, lugar, dia, v, _ in filas} for a, filas in r.lee(desde, hoy).items() if a in TRAEN}
        filas = {a: {k: Dato(v, viejo[a][k].publicado if k in viejo[a] else hoy.isoformat()) for k, v in suyas.items()} for a, suyas in vienen.items()}
        return {"filas": despues(filas, hasta)}
    return Fuente(r.id, r.nombre, r.publica, lambda: r.marca(desde, hoy), lee, lambda d: _hasta(d, hasta), lambda d: sum(map(len, d["filas"].values())))
