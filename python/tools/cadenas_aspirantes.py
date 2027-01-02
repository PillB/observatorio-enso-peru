"""Sella lo que dicen esta semana los modelos que todavía no salen en la página, con los datos que la ronda guardó.

    cd python && python -m tools.cadenas_aspirantes --rama /tmp/cadenas

``--rama`` es una copia de ``data-cadenas``. Deja ahí ``sellos-aspirantes/<lunes>.json``. Termina con 0 si selló o si ya estaba, y con 1 si no pudo, con el motivo. Qué sella:
``enso/cadenas/pronostico_aspirantes.py``.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from enso.cadenas import pronostico_aspirantes as aspirantes
from enso.cadenas import ronda
from enso.cadenas.pronostico_cuestiones import ARCHIVOS
from enso.cadenas.pronostico_panel import DatosNoSirven
from enso.cadenas.pronostico_sello import LIMA


def este_lunes(ahora: datetime) -> date:
    hoy = ahora.astimezone(LIMA).date()
    return hoy - timedelta(days=hoy.weekday())


def carpeta_de(rama: Path, donde: Path) -> Path:
    """Los archivos que piden los aspirantes, con la historia que guarda la ronda. Las causas del precio no están en la rama: el que las mira calla."""
    historias = {a.removesuffix(".csv.gz"): ronda.historia(rama, a.removesuffix(".csv.gz")) for a in ARCHIVOS.values()}
    if vacias := [a for a, filas in historias.items() if not filas]:
        raise DatosNoSirven(f"la rama no trae la historia de {', '.join(vacias)}")
    return ronda.como_archivos(historias, donde)


def main(argv: list[str], ahora: Optional[datetime] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rama", type=Path, required=True)
    rama, ahora = p.parse_args(argv).rama, ahora or datetime.now(timezone.utc)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            aspirantes.deja(carpeta_de(rama, Path(tmp)), rama, este_lunes(ahora), ahora)
    except (DatosNoSirven, ImportError, OSError) as exc:
        print(f"::error::No se sellaron los aspirantes. {type(exc).__name__}: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
