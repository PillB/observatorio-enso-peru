"""Qué rindió de verdad la papa de la costa, contra lo que se pierde según los estudios. La pantalla lo dice al lado, y si un año caliente desmiente la cifra, la retira sola.

Lo que la tumbaría se escribió el 1 de enero de 2027, antes de abrir las cosechas de noviembre y diciembre de 2026: que tras noches calurosas la región Lima rinda de setiembre a
diciembre menos de 10 % por debajo de lo usual, o que Ica, con noches más frescas, baje tanto como Lima.

**Que baje no la prueba.** En noviembre de 2024, con noches normales, Lima también rindió 30 % menos, y la primera cifra de diciembre de ese año se corrigió de 18 a 54 t por hectárea.
Por eso manda la cifra de cierre en cuanto sale, un año después.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Mapping, NamedTuple, Optional

from . import cultivos_cosecha as cosecha
from .refresco import Clave, Filas, lee

LIMA, ICA, AREQUIPA = "15", "11", "04"
NOMBRES = {LIMA: "la región Lima", ICA: "Ica", AREQUIPA: "Arequipa"}
#: Contra qué se compara: las primeras cifras empiezan en 2019, y 2023 fue caliente.
USUALES = range(2019, 2023)
TEMPORADA = (9, 10, 11, 12)
#: Se juzga un año en que la regla esperaba perder al menos 15 %; con menos de 10, no se sostuvo.
ESPERABA, TUMBA = -15.0, -10.0
MES = "enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split()


class Rinde(NamedTuple):
    frase: str
    sostiene: bool


def filas(carpeta: Path) -> Filas:
    return lee(ruta) if (ruta := carpeta / f"{cosecha.ARCHIVO}.csv.gz").exists() else {}


def _suma(f: Filas, que: str, lugar: str, anios: Iterable[int], meses: Iterable[int]) -> Optional[float]:
    cifras = [f.get(Clave(f"{que}.{cosecha.ALIMENTO}", lugar, f"{a}-{m:02}-01")) for a in anios for m in meses]
    return None if None in cifras else sum(c.valor for c in cifras if c)


def _por_hectarea(f: Filas, lugar: str, anios: Iterable[int], meses: Iterable[int], cierre: str) -> Optional[float]:
    toneladas, hectareas = (_suma(f, f"{que}{cierre}", lugar, anios, meses) for que in ("produccion", "cosecha"))
    return toneladas / hectareas if toneladas and hectareas else None


def cambio(f: Filas, lugar: str, anio: int, meses: Iterable[int], cierre: str = "") -> Optional[float]:
    """% contra los mismos meses de los años usuales, todas las hectáreas juntas. Primera cifra contra primera, y cierre contra cierre."""
    este, usual = (_por_hectarea(f, lugar, anios, meses, cierre) for anios in ((anio,), USUALES))
    return 100 * (este / usual - 1) if este and usual else None


def _mejor(f: Filas, lugar: str, anio: int, meses: Iterable[int]) -> Optional[float]:
    de_cierre = cambio(f, lugar, anio, meses, "-cierre")
    return cambio(f, lugar, anio, meses) if de_cierre is None else de_cierre


def sostiene(f: Filas, anio: int) -> bool:
    """De un año en que la regla esperaba una pérdida clara. Sin las cifras de toda la temporada no se juzga."""
    lima, lima_sin_diciembre, ica = (_mejor(f, lugar, anio, meses) for lugar, meses in ((LIMA, TEMPORADA), (LIMA, TEMPORADA[:3]), (ICA, TEMPORADA[:3])))
    if lima is None:
        return True
    return round(lima, 1) <= TUMBA and (ica is None or ica > lima_sin_diciembre)


def _hasta(f: Filas, anio: int) -> tuple[int, ...]:
    """Los meses de la temporada, seguidos desde setiembre, que ya están en las tres regiones."""
    van = [m for m in TEMPORADA if all(_suma(f, "produccion", x, (anio,), (m,)) is not None for x in NOMBRES)]
    return tuple(m for i, m in enumerate(van) if m == TEMPORADA[i])


def _dice(v: float) -> str:
    return "lo mismo" if abs(v) < 0.5 else f"{abs(v):.0f} % {'más' if v > 0 else 'menos'}"


def frase(f: Filas) -> str:
    """La última temporada con al menos un mes."""
    anios = sorted({int(k.fecha[:4]) for k in f}, reverse=True)
    anio = next((a for a in anios if _hasta(f, a)), None)
    if anio is None:
        return ""
    meses = _hasta(f, anio)
    lima, ica, arequipa = (_dice(v) if (v := cambio(f, x, anio, meses)) is not None else None for x in NOMBRES)
    if None in (lima, ica, arequipa):
        return ""
    cuando = f"en {MES[meses[0] - 1]}" if len(meses) == 1 else f"de {MES[meses[0] - 1]} a {MES[meses[-1] - 1]}"
    return f"En {anio}, {cuando}, la región Lima rindió por hectárea {lima} que en esos meses de {USUALES[0]} a {USUALES[-1]}; Ica, {ica}, y Arequipa, {arequipa}."


def mira(f: Filas, esperaba: Mapping[int, float]) -> Rinde:
    """``esperaba``: año → % que la regla esperaba perder en la región Lima, de setiembre a diciembre, con las noches que hubo."""
    cayo = next((a for a, v in sorted(esperaba.items(), reverse=True) if v <= ESPERABA and not sostiene(f, a)), None)
    final = f" Con las noches de {cayo}, los estudios esperaban {abs(esperaba[cayo]):.0f} % menos en la región Lima, y la cosecha no lo confirmó: ya no decimos cuánto se pierde." if cayo else ""
    return Rinde(frase(f) + final, cayo is None)
