"""La apuesta de 2027 sobre «si llega menos, el precio sube», escrita el 1 de enero de 2027, antes de cualquier dato de ese año.

Con 2026 se firmó la frase de las 25 verduras y quedaron fuera dos cosas: que sube más en lo que no se guarda, y la cifra de los cinco del tablero. Las dos salieron más altas
de lo que se había escrito. Ese techo estaba mal puesto: una frase que dice «o más» no se cae porque suba más, y un año solo se mueve más que los siete que se usaron para
ponerlo. No se cambió después de ver; se pregunta otra vez, con un año que nadie ha visto y solo con piso (``docs/tablero/cadenas/metodos.md``, sección 7).

**Cada raya es lo que un año solo pasa 1 de cada 40 veces cuando no hay nada**, y ese día puede subir, nunca bajar: antes de ver la cifra se cruzan las toneladas de ese año
con los precios de los otros. **Si el año viene cortado, no contesta.** Y si pasa, el número de la frase puede bajar, nunca subir. Las tres cosas las pidió quien valida.

Uso, desde ``python/``: ``python -m enso.cadenas.menos_llega_apuesta CARPETA 2027``. Hasta que termina la primera semana de noviembre no lee nada, y nadie más saca esta cifra
con datos de 2027: ni quien valida, ni una tarea de cada semana. Lo que imprime ese día se guarda entero, con la huella de los dos archivos.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from .escasez import ALIMENTOS
from .menos_llega import DESDE, PISO, Alimento, Calendario, Limpio, _pendientes, atras, calendario, con_los_demas, por10
from .menos_llega_semana import NO_SE_GUARDAN, VERDURAS, ancha, lee, simple
from .pronostico_panel import lunes_entre

#: En %, por cada 10 % menos que llega, de enero a octubre de ese año.
RAYAS = {"las 25": 1.4, "lo que no se guarda menos lo que se guarda": 2.6, "los cinco": 3.7}
#: Lo que dice hoy la frase firmada: «3 % o más».
DICE = 3
#: Para que el año conteste: 35 de sus 43 semanas, y 20 de las 25 verduras con 30 semanas cada una. Con la mitad del año, la raya se pasa sin que haya nada 8 de cada 100 veces.
SEMANAS, VERDURAS_CON, CADA_UNA = 35, 20, 30
#: Las mismas semanas del calendario de cada otro año, y cuatro antes y después.
CORRE = (-4, 0, 4)
ARCHIVOS = ("siea-ingreso.csv.gz", "siea-precio-lima.csv.gz")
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


def _con_dato(alimentos: dict[str, Alimento], entra: np.ndarray) -> np.ndarray:
    """(alimento, semana de ese año): si se sabe lo que llegó y el precio de la semana siguiente."""
    return np.array([np.isfinite(a.llega) & (a.llega > 0) & np.isfinite(atras(a.precio, -1)) for a in alimentos.values()])[:, entra]


def con_bastante(alimentos: dict[str, Alimento], entra: np.ndarray) -> dict[str, Alimento]:
    """Solo los que tienen ese año de dónde sacar una pendiente."""
    return {n: a for (n, a), semanas in zip(alimentos.items(), _con_dato(alimentos, entra).sum(1)) if semanas >= CADA_UNA}


def alcanza(verduras: dict[str, Alimento], cinco: dict[str, Alimento], entra: np.ndarray) -> bool:
    """Un año cortado se mueve más y pasaría la raya sin que haya nada."""
    semanas = int((_con_dato(verduras, entra).sum(0) >= VERDURAS_CON).sum())
    return semanas >= SEMANAS and len(con_bastante(verduras, entra)) >= VERDURAS_CON and len(con_bastante(cinco, entra)) == len(cinco)


def _limpias(alimentos: dict[str, Alimento], cal: Calendario) -> dict[str, Limpio]:
    return {n: simple(a, cal) for n, a in zip(alimentos, con_los_demas(list(alimentos.values()), cal))}


def _media(salen: dict[str, float], cuales: Sequence[str]) -> float:
    return float(np.mean([salen[n] for n in cuales]))


def un_anio(verduras: dict[str, Alimento], cinco: dict[str, Alimento], cal: Calendario, entra: np.ndarray) -> dict[str, float]:
    """Las tres cifras, en el orden de ``RAYAS``. Cada grupo de verduras pesa lo mismo que el otro."""
    v, c = ({n: _sube(l, entra) for n, l in _limpias(cuales, cal).items()} for cuales in (verduras, cinco))
    se_guardan = [n for n in verduras if n not in NO_SE_GUARDAN]
    return dict(zip(RAYAS, (_media(v, list(verduras)), _media(v, [n for n in verduras if n in NO_SE_GUARDAN]) - _media(v, se_guardan), _media(c, list(cinco)))))


def _precio_corrido(alimentos: dict[str, Alimento], semanas: int) -> dict[str, Alimento]:
    return {n: a._replace(precio=np.roll(a.precio, semanas), dias_precio=np.roll(a.dias_precio, semanas, 0)) for n, a in alimentos.items()}


def rayas(verduras: dict[str, Alimento], cinco: dict[str, Alimento], cal: Calendario, entra: np.ndarray, anio: int) -> dict[str, float]:
    """Las de ese año. Con sus toneladas y los precios de otro no hay nada que encontrar: lo que se mueva eso dice si fue un año raro. Solo suben."""
    corre = [(anio - otro) * 52 + d for otro in range(DESDE.year, anio) for d in CORRE]
    salen = np.array([list(un_anio(_precio_corrido(verduras, k), _precio_corrido(cinco, k), cal, entra).values()) for k in corre])
    return {n: max(r, float(v)) for (n, r), v in zip(RAYAS.items(), 1.96 * salen.std(0))}


def el_numero(verduras: dict[str, Alimento], cal: Calendario) -> int | None:
    """El de la frase: el borde de abajo de todos los años juntos, redondeado. Puede bajar y no subir. Con menos del piso de siempre no hay frase."""
    borde = ancha(list(_limpias(verduras, cal).values()), cal).rango[0]
    return min(DICE, round(borde)) if borde >= PISO else None


def dice(salen: dict[str, float], pide: dict[str, float], numero: int | None) -> dict:
    """Cada una se gana sola. Si las 25 no pasan, la frase firmada sale de la pantalla y de las otras dos no se dice nada."""
    primera = salen["las 25"] >= pide["las 25"] and numero is not None
    return {"la frase dice": numero if primera else None, **{n: {"salió": round(v, 1), "se pedía": round(pide[n], 1), "se dice": bool(primera and v >= pide[n])} for n, v in salen.items()}}


def _huellas(carpeta: Path) -> dict[str, str]:
    return {a: hashlib.sha256((carpeta / a).read_bytes()).hexdigest() for a in ARCHIVOS}


def corre(carpeta: Path, anio: int, hoy: date, leer: Callable[..., dict[str, Alimento]] = lee) -> dict:
    ultimo = hasta(anio)
    abre = ultimo + timedelta(days=7)
    if hoy < abre:
        return {"falta": f"Se abre el {abre}. Antes no se mira."}
    cal, entra = calendario(hasta=ultimo), del_anio(anio, ultimo)
    verduras, cinco = (leer(carpeta, cuales, hasta=ultimo) for cuales in (VERDURAS, ALIMENTOS))
    salida = {"archivos": _huellas(carpeta)}
    if not alcanza(verduras, cinco, entra):
        return {**salida, "sin-dato": "El año viene cortado y no contesta. La frase se queda como se firmó."}
    verduras = con_bastante(verduras, entra)
    pide = rayas(verduras, cinco, cal, entra, anio)
    return {**salida, **dice(un_anio(verduras, cinco, cal, entra), pide, el_numero(verduras, cal))}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    print(json.dumps(corre(Path(argv[0]), int(argv[1]), date.today()), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
