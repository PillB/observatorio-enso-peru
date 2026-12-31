"""Guarda, tal como llegan, las respuestas de la sala diaria del CDC: dengue y leptospirosis.

    python -m tools.copia_diaria --crudo CARPETA

La sala solo muestra el año en curso. Esto deja una copia de cada respuesta, con su dirección y su hora. No la usa el Tablero.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from enso.fetch import Fetcher
from enso.tablero import ext_cdc, ext_diaria

NOMBRE = "proyecto-datos-abiertos/1.0 (programa automatico)"
#: Entre una enfermedad y la otra, y entre un pedido y el siguiente.
DESCANSO_S, PAUSA_S = 20, 1.0
ext_diaria.TOPE_S = 180  # con las pausas, la sesión dura más


def copia(carpeta: Path, enfermedad: str) -> dict:
    """Una sesión, con cada respuesta en su archivo y una lista con dirección, hora y huella."""
    lista: list[dict] = []
    fetcher = Fetcher(timeout=45, retries=2, polite_delay=PAUSA_S, allow_archive=False, robots=True)
    fetcher.client.headers["User-Agent"] = NOMBRE

    def guarda(url: str, cuerpo: bytes) -> None:
        archivo = f"{enfermedad}-{len(lista):03d}.txt"
        (carpeta / archivo).write_bytes(cuerpo)
        lista.append({"archivo": archivo, "direccion": url, "hora": datetime.now(UTC).isoformat(timespec="seconds"), "bytes": len(cuerpo),
                      "sha256": hashlib.sha256(cuerpo).hexdigest()})

    class Graba(ext_cdc.Sesion):
        def _post(self, ruta: str, contenido: str = "") -> str:
            time.sleep(PAUSA_S)
            texto = super()._post(ruta, contenido)
            guarda(self.base + ruta, texto.encode())
            return texto

    fetcher.client.event_hooks["response"].append(lambda r: r.request.method == "GET" and (r.read(), guarda(str(r.url), r.content)))
    leido = ext_diaria.lector(enfermedad, Graba)(fetcher, "")
    (carpeta / f"{enfermedad}.json").write_bytes(leido)
    d = ext_diaria.convierte(leido, enfermedad)
    return {"enfermedad": enfermedad, "corte": d.corte.isoformat(), "anio": d.anio, "semanas": len(d.pais("casos")), "totales": {q: sum(d.pais(q)) for q in ext_diaria.SALIDAS},
            "confirmados": d.confirmados and sum(d.confirmados), "nombre": NOMBRE, "respuestas": lista}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--crudo", type=Path, required=True)
    a = ap.parse_args(argv)
    a.crudo.mkdir(parents=True, exist_ok=True)
    fallas = 0
    for n, enfermedad in enumerate(ext_diaria.ENFERMEDADES):
        time.sleep(DESCANSO_S * bool(n))
        try:
            nota = copia(a.crudo, enfermedad)
        except Exception as exc:  # noqa: BLE001  una que falla no quita la otra
            fallas += 1
            nota = {"enfermedad": enfermedad, "falla": f"{type(exc).__name__}: {exc}"}
        (a.crudo / f"{enfermedad}.lista.json").write_text(json.dumps(nota, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in nota.items() if k != "respuestas"}, ensure_ascii=False))
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
