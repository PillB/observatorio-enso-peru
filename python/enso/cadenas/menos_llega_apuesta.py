"""La apuesta de 2027 sobre «si llega menos, el precio sube», escrita el 1 de enero de 2027, antes de cualquier dato de ese año.

Con 2026 se firmó la frase de las 25 verduras y quedaron fuera dos cosas: que sube más en lo que no se guarda, y la cifra de los cinco del tablero. Las dos salieron más altas
de lo que se había escrito. Ese techo estaba mal puesto: una frase que dice «o más» no se cae porque suba más, y un año solo se mueve más que los siete que se usaron para
ponerlo. No se cambió después de ver; se pregunta otra vez, con un año que nadie ha visto y solo con piso (``docs/tablero/cadenas/metodos.md``, sección 7).

**Cada raya es lo que un año solo pasa 1 de cada 40 veces cuando no hay nada.** Salió de correr los precios de 20 semanas o más contra las toneladas, 21 veces por ocho años.

Uso, desde ``python/``: ``python -m enso.cadenas.menos_llega_apuesta CARPETA 2027``. Hasta que termina la primera semana de noviembre no da ninguna cifra.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from .escasez import ALIMENTOS
from .menos_llega import DESDE, Alimento, Calendario, Limpio, _pendientes, calendario, con_los_demas, por10
from .menos_llega_semana import NO_SE_GUARDAN, VERDURAS, lee, simple
from .pronostico_panel import lunes_entre

#: En %, por cada 10 % menos que llega, de enero a octubre de ese año.
RAYAS = {"las 25": 1.4, "lo que no se guarda menos lo que se guarda": 2.6, "los cinco": 3.7}
#: Octubre es el último mes que entra. El precio es el de la semana siguiente.
ULTIMO = 10


def hasta(anio: int) -> date:
    """El lunes de la semana que le sigue a la última de octubre. El mes de una semana es el de su jueves."""
    jueves = max(d for n in range(7) if (d := date(anio, ULTIMO, 31) - timedelta(days=n)).weekday() == 3)
    return jueves + timedelta(days=4)


def del_anio(anio: int, ultimo: date) -> np.ndarray:
    """Qué semanas son de enero a octubre de ese año."""
    jueves = [s + timedelta(days=3) for s in lunes_entre(DESDE, ultimo)]
    return np.array([j.year == anio and j.month <= ULTIMO for j in jueves])


def _sube(l: Limpio, entra: np.ndarray) -> float:
    """La pendiente sale solo de esas semanas. Lo que se descuenta ya se midió con todas: en un año solo no alcanzan."""
    q = entra[l.semana]
    return por10(float(_pendientes(l.x[q].T @ l.x[q], l.x[q].T @ l.y[q])[0]))


def _cada_una(alimentos: dict[str, Alimento], cal: Calendario, entra: np.ndarray) -> dict[str, float]:
    return {n: _sube(simple(a, cal), entra) for n, a in zip(alimentos, con_los_demas(list(alimentos.values()), cal))}


def _media(salen: dict[str, float], cuales: Sequence[str]) -> float:
    return float(np.mean([salen[n] for n in cuales]))


def un_anio(verduras: dict[str, Alimento], cinco: dict[str, Alimento], cal: Calendario, entra: np.ndarray) -> dict[str, float]:
    """Las tres cifras, en el orden de ``RAYAS``. Cada grupo de verduras pesa lo mismo que el otro."""
    v, c = _cada_una(verduras, cal, entra), _cada_una(cinco, cal, entra)
    se_guardan = [n for n in verduras if n not in NO_SE_GUARDAN]
    return dict(zip(RAYAS, (_media(v, list(verduras)), _media(v, [n for n in verduras if n in NO_SE_GUARDAN]) - _media(v, se_guardan), _media(c, list(cinco)))))


def dice(salen: dict[str, float]) -> dict[str, dict]:
    """Cada una se gana sola. Si las 25 no pasan, la frase firmada sale de la pantalla y de las otras dos no se dice nada."""
    primera = salen["las 25"] >= RAYAS["las 25"]
    return {n: {"salió": round(v, 1), "se pedía": RAYAS[n], "se dice": primera and v >= RAYAS[n]} for n, v in salen.items()}


def corre(carpeta: Path, anio: int, hoy: date, leer: Callable[..., dict[str, Alimento]] = lee) -> dict:
    ultimo = hasta(anio)
    abre = ultimo + timedelta(days=7)
    if hoy < abre:
        return {"falta": f"Se abre el {abre}. Antes no se mira."}
    cal = calendario(hasta=ultimo)
    return dice(un_anio(leer(carpeta, VERDURAS, hasta=ultimo), leer(carpeta, ALIMENTOS, hasta=ultimo), cal, del_anio(anio, ultimo)))


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    print(json.dumps(corre(Path(argv[0]), int(argv[1]), date.today()), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
