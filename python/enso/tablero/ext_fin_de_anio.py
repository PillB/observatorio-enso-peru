"""Las últimas semanas de 2026 de dengue y leptospirosis, para cuando la sala diaria del CDC ya solo muestre 2027.

Esa sala no trae años anteriores, y de los hospitalizados, las muertes y los confirmados de cada semana no hay otra fuente. Lo leído vive en la
memoria de la corrida, que es una caché: si se pierde en enero, ya no se puede volver a leer. ``data/tablero/semanas-2026.json`` es la copia
que queda en el repositorio (``tools.semanas_anio``)::

    {"dengue": {"anio": 2026, "corte": "2026-12-31", "semanas": {"dengue-se:PE": {"2026-11-01": 9754, …}, …},
                "confirmados": {"2026-11-01": [6249, 9754], …}}, "leptospirosis": …}

Solo llena las semanas que a la memoria le faltan, con el corte de la copia: una lectura más nueva manda. Por departamento, de 1 a 4 personas va
como ``null``.

También sirve para no creerle a un cero de enero: quien tuvo casos hasta diciembre no pasa a ninguno por el cambio de año.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Optional

COPIA = Path(__file__).resolve().parents[3] / "data" / "tablero" / "semanas-2026.json"
#: Qué cuenta la sala diaria → la fila que lo lleva. Las muertes, solo en el país.
FAMILIAS = {"casos": "-se", "hospital": "-hospital-se", "muertes": "-muertes"}
#: Con cuántas semanas ya completadas del año anterior se compara, y cuántos días lleva una desde su domingo cuando ya se completó.
ULTIMAS, COMPLETADA = 4, timedelta(days=13)


@lru_cache(maxsize=1)
def copia() -> dict[str, dict]:
    return json.loads(COPIA.read_text(encoding="utf-8"))


def siembra(memoria: dict, enfermedad: str, anio: int) -> None:
    """Pone en la historia las semanas que le faltan o que leyó antes que la copia, si la sala ya pasó al año siguiente."""
    guardada = copia().get(enfermedad)
    if not guardada or anio <= guardada["anio"]:
        return
    cortes = memoria.setdefault("cortes", {})
    tenia = {familia: dict(suyos) for familia, suyos in cortes.items()}
    for id_, valores in guardada["semanas"].items():
        familia = id_.partition(":")[0]
        faltan = {d: n for d, n in valores.items() if guardada["corte"] > tenia.get(familia, {}).get(d, "")}
        memoria["semanas"].setdefault(id_, {}).update(faltan)
        cortes.setdefault(familia, {}).update(dict.fromkeys(faltan, guardada["corte"]))


def confirmados(enfermedad: str) -> dict[str, list[int]]:
    """Domingo → [confirmados, casos] de esa semana en la copia."""
    return copia().get(enfermedad, {}).get("confirmados", {})


def ultimas(enfermedad: str, anio: int, que: str) -> dict[str, int]:
    """Código → lo que sumó en las últimas semanas completadas del año anterior, según la copia."""
    guardada = copia().get(enfermedad)
    if not guardada or guardada["anio"] != anio - 1:
        return {}
    corte, prefijo = date.fromisoformat(guardada["corte"]), f"{enfermedad}{FAMILIAS[que]}:"
    return {id_.removeprefix(prefijo): _suma(valores, corte) for id_, valores in guardada["semanas"].items() if id_.startswith(prefijo)}


def _suma(valores: dict[str, Optional[int]], corte: date) -> int:
    completadas = [d for d in sorted(valores) if date.fromisoformat(d) + COMPLETADA <= corte]
    return sum(valores[d] or 0 for d in completadas[-ULTIMAS:])
