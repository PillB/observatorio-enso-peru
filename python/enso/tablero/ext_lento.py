"""Los boletines que no caben en la corrida de cada hora: hoy, el de leptospirosis (5,4 MB en 7 min 34 s).

Uso:
    python -m enso.tablero.ext_lento --memoria LENTO.json [--ahora ISO] [--fixtures DIR]

``LENTO.json`` guarda la última edición leída; ``externo --lento`` la publica. Si no hay una edición nueva, solo se pide la
página que las enlaza.

Salidas: 0, la memoria está al día; 1, la edición nueva no llegó o no se entendió (queda la anterior, con su fecha).
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from . import ext_boletines
from .ext_base import UTC, Contexto, FuenteCaida, desde_iso, pedir_de, pedir_en_vivo
from .externo import _memoria, escribe

#: Por pedido y en total: el doble de lo medido, y un segundo intento. El robot tiene 40 minutos (``tablero-lento.yml``).
PEDIDO_S, PRESUPUESTO_S = 15 * 60, 32 * 60


def _pedidor(fixtures: Path | None):
    if fixtures:
        return pedir_de(fixtures)
    from ..fetch import Fetcher

    return pedir_en_vivo(Fetcher(timeout=60, retries=2, polite_delay=1, allow_archive=False, max_seconds=PEDIDO_S,
                                 budget_s=PRESUPUESTO_S, robots=True))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--memoria", type=Path, required=True)
    ap.add_argument("--ahora", type=desde_iso, default=None)
    ap.add_argument("--fixtures", type=Path)
    a = ap.parse_args(argv)
    ctx = Contexto(a.ahora or datetime.now(UTC).replace(microsecond=0), _pedidor(a.fixtures), _memoria(a.memoria))
    try:
        edicion, avisos = ext_boletines.baja_lepto(ctx)
    except FuenteCaida as exc:
        print(f"leptospirosis: {exc}", file=sys.stderr)
        return 1
    escribe(a.memoria, ctx.estado)
    print(f"leptospirosis: SE {edicion['semana']} de {edicion['anio']}, {edicion['casos']} casos")
    for _, dicho in avisos:
        print(f"leptospirosis: {dicho}", file=sys.stderr)
    return 1 if avisos else 0


if __name__ == "__main__":
    sys.exit(main())
