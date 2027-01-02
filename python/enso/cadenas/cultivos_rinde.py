"""Qué rindió de verdad la papa de la costa, contra esos mismos meses de 2019 a 2022. Es lo que se cosechó: no dice por qué."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional

from . import cultivos_abasto as abasto
from . import cultivos_cosecha as cosecha
from .refresco import Clave, Filas, lee

LIMA, ICA, AREQUIPA = "15", "11", "04"
NOMBRES = {LIMA: "la región Lima", ICA: "Ica", AREQUIPA: "Arequipa"}
#: Contra qué se compara: las primeras cifras empiezan en 2019, y 2023 fue caliente.
USUALES = range(2019, 2023)
TEMPORADA = (9, 10, 11, 12)
MES = "enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split()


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


# --- Lo que pasó en 2023 ------------------------------------------------------------------------------------------------------

#: Las dos frases que firmó quien valida el 2 de enero de 2027, con sus cifras en %. Cada una sale solo mientras el dato diga eso: el ministerio corrige.
AQUEL = 2023
RINDIO = ("En 2023, con El Niño costero, la papa que se cosechó de setiembre a diciembre rindió por hectárea 34 % menos en la región Lima, 13 % menos en Arequipa y 4 % menos en Ica que de 2019 a 2022.",
          {LIMA: -34, AREQUIPA: -13, ICA: -4})
ENTRO = ("A Lima entró 6 % más papa: vino de otras regiones.", 6)


def _rindio(f: Filas) -> bool:
    cifras = {lugar: cambio(f, lugar, AQUEL, TEMPORADA, "-cierre") for lugar in RINDIO[1]}
    return None not in cifras.values() and {lugar: round(v) for lugar, v in cifras.items() if v is not None} == RINDIO[1]


def _entro(t: abasto.PorMes) -> bool:
    """Lo que llegó de todas partes en esos cuatro meses, contra el promedio de los años usuales."""
    def toneladas(anio: int) -> float:
        return sum(meses.get(f"{anio}-{m:02}", 0.0) for lugar, meses in t.items() if len(lugar) == 2 for m in TEMPORADA)
    usual = sum(map(toneladas, USUALES)) / len(USUALES)
    return usual > 0 and round(100 * (toneladas(AQUEL) / usual - 1)) == ENTRO[1]


def aquel_ano(f: Filas, t: abasto.PorMes) -> str:
    if not _rindio(f):
        return ""
    return f"{RINDIO[0]} {ENTRO[0]}" if _entro(t) else RINDIO[0]


def dice(carpeta: Path) -> str:
    """Lo de 2023 y lo de la última temporada."""
    f, llega = filas(carpeta), abasto.lee(carpeta, cosecha.ALIMENTO) if (carpeta / abasto.ORIGEN).exists() else {}
    return " ".join(filter(None, (aquel_ano(f, llega), frase(f))))
