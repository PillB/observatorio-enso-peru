"""La lectura de muestra de las pruebas de dengue y lo que varias de ellas comparten.

``fixtures/tablero/dengue/sala-2026-12-24.json.gz`` es lo que respondió la sala del CDC el 24 de diciembre de 2026, con un
cambio: cada casilla de 1 a 4 casos vale 5 y los totales están rehechos, porque el tablero no da esos números. Las cifras
que se comparan a mano salen del Excel que baja el botón de la misma página.

    python tests/dengue_muestra.py     # rehace los dos ejemplos del contrato con esa lectura
"""

from __future__ import annotations

import gzip
import importlib.util
import json
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))

from enso.tablero import den_modelo as dm, den_sala, dengue  # noqa: E402
from enso.tablero.den_lista import Anio  # noqa: E402

SALA = json.loads(gzip.decompress((AQUI / "fixtures/tablero/dengue/sala-2026-12-24.json.gz").read_bytes()))
CODIGOS = [d.codigo for d in dm.distritos()]
AHORA = datetime(2026, 12, 25, 3, 0, tzinfo=timezone.utc)
CONTRATO = AQUI.parents[1] / "docs/tablero/contrato"


_spec = importlib.util.spec_from_file_location("validar_contrato", CONTRATO / "validar.py")
validar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validar)


def crudo(sala: dict) -> bytes:
    return json.dumps(sala, ensure_ascii=False).encode()


def leida() -> den_sala.Lectura:
    return den_sala.matriz(crudo(SALA))


def anio(corte: date, semanas: int, casos=None, pais=None) -> Anio:
    return Anio(corte, semanas, casos or {}, pais or [0] * semanas)


def ejemplos() -> dict[str, dict]:
    """Los dos documentos que saldrían de la lectura de muestra, sin nada archivado antes."""
    with tempfile.TemporaryDirectory() as t:
        doc = dengue.arma(leida(), Path(t), AHORA)
    return {"dengue": doc, "dengue-resumen": dengue.resumen(doc)}


if __name__ == "__main__":
    for nombre, doc in ejemplos().items():
        (CONTRATO / "ejemplos" / f"{nombre}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
