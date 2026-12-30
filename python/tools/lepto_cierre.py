"""Completa las semanas de leptospirosis del año que terminó.

    python -m tools.lepto_cierre --memoria LENTO.json [--ahora ISO]

La sala diaria del CDC solo muestra el año en curso: en enero las últimas semanas del anterior se quedan a medio completar, y sin ellas no hay
total desde noviembre (``ext_serie``). El Observatorio de Clima y Salud, también del CDC, sí las trae: 25 libros, uno por departamento, de los que se
toma la hoja ``Departamento``. Lo corre ``tablero-lento.yml`` una vez al día. Sin una edición nueva solo mira su página, y con el año completo, ni eso.

Salidas: 0, al día o todavía no toca; 1, no se pudo (queda lo que había).
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Iterable

import httpx

from enso.fetch import FetchError
from enso.tablero.den_archivo import CIERRE_DIAS, semanas_del
from enso.tablero.ext_base import LIMA, FuenteCaida, codigo_dep, departamentos, desde_iso
from enso.tablero.ext_salud import fechas_se, se_de
from enso.tablero.ext_serie import OBSERVATORIO as CLAVE
from enso.tablero.externo import _memoria, escribe

from .dengue_fuentes import HASTA_SEMANA, libro, observatorio, renglon

COLUMNAS = ("Departamento", "Ano", "Semana", "Tipo caso", "Casos")


def _enteras(leidas: dict[str, dict[int, int]], ultima: int) -> dict[str, list[int]]:
    """Los departamentos con un número en cada semana. Un hueco no es un cero."""
    filas = {c: [s.get(n) for n in range(1, ultima + 1)] for c, s in sorted(leidas.items())}
    return {c: v for c, v in filas.items() if None not in v}


def por_departamento(filas: Iterable[tuple], anio: int) -> dict[str, list[int]]:
    """Código → casos de la semana 1 a la última publicada. Una semana sin casos y una que aún no se publica vienen igual: con cero y sin tipo de
    caso. La última es la última en que algún departamento tuvo casos."""
    leidas: dict[str, dict[int, int]] = {}
    ultima = 0
    for nombre, a, semana, tipo, casos in filas:
        if a == anio and tipo in ("TOTAL", None) and semana <= semanas_del(anio):
            leidas.setdefault(codigo_dep(nombre), {})[semana] = casos
            ultima = max(ultima, semana if tipo else 0)
    enteras = _enteras(leidas, ultima)
    if not ultima or set(enteras) != set(departamentos()):
        raise FuenteCaida(f"los libros de leptospirosis de {anio} vienen incompletos: {len(enteras)} de {len(departamentos())} departamentos enteros")
    return enteras


def _termina(anio: int) -> date:
    return fechas_se(anio, semanas_del(anio))[1]


def _completa(guardada: dict, anio: int) -> bool:
    """Si trae todas las semanas del año y salió cuando ya casi no llegaban casos. Una edición puede ser nueva y todavía no traer la última semana."""
    return (guardada.get("anio") == anio and date.fromisoformat(guardada["corte"]) >= _termina(anio) + timedelta(days=CIERRE_DIAS)
            and all(len(v) == semanas_del(anio) for v in guardada["casos"].values()))


def _al_dia(guardada: dict, anio: int, hoy: date) -> bool:
    """Si ya no hace falta mirar: el año se leyó completo, o quedó muy atrás."""
    return _completa(guardada, anio) or se_de(hoy)[1] > HASTA_SEMANA


def _baja_leptospirosis(carpeta: Path, anio: int, sirve):
    return observatorio(carpeta, anio, anio, sirve, enfermedad="lepto")


def cierra(memoria: dict, hoy: date, baja=_baja_leptospirosis) -> str:
    """Guarda en la memoria la edición nueva, si la hay. Devuelve qué hizo. Una que no se entiende se anota y no se pide otra vez."""
    anio, guardada = se_de(hoy)[0] - 1, memoria.get(CLAVE) or {}
    if _al_dia(guardada, anio, hoy):
        return f"{anio} ya está completo o ya no se necesita"
    desde = max(_termina(anio).isoformat(), memoria.get(f"{CLAVE}-visto", ""))
    with tempfile.TemporaryDirectory() as t:
        fecha = baja(Path(t), anio, lambda f: f.isoformat() > desde)
        if fecha is None:
            return f"el Observatorio todavía no pasa del {desde}"
        memoria[f"{CLAVE}-visto"] = fecha.isoformat()
        casos = por_departamento((f for r in sorted(Path(t).glob("*_TOTAL.xlsx")) for f in libro(r, COLUMNAS, "Departamento")), anio)
    memoria[CLAVE] = {"anio": anio, "corte": fecha.isoformat(), "casos": casos}
    return f"{anio}, con el Observatorio del {fecha}: {sum(map(sum, casos.values()))} casos"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--memoria", type=Path, required=True)
    ap.add_argument("--ahora", type=desde_iso, default=None)
    a = ap.parse_args(argv)
    memoria, hoy = _memoria(a.memoria), (a.ahora or datetime.now(UTC)).astimezone(LIMA).date()
    try:
        print("leptospirosis,", cierra(memoria, hoy))
        return 0
    except (FuenteCaida, FetchError, httpx.HTTPError) as exc:
        print("leptospirosis, año anterior:", renglon(exc), file=sys.stderr)
        return 1
    finally:
        escribe(a.memoria, memoria)


if __name__ == "__main__":
    sys.exit(main())
