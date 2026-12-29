"""Arma ``tablero-prospectiva/1``: lo que viene en los próximos 14 días.

    python -m enso.tablero.prospectiva --corridas CARPETA --salida prospectiva.json [--estaciones CARPETA] [--demo] [--sin-bajar]

Junta tres modelos: lluvia del ECMWF (``pro_lluvia``), crecidas y deslizamientos del SENAMHI (``pro_senamhi``). Cada uno
falla por su cuenta y lo dice en ``corridas``. Si la corrida nueva del ECMWF no llegó, se usa la anterior, rotulada, hasta
las 48 horas; después, la lluvia queda sin dato. Nunca se rellena un hueco.

Salidas: 0 documento escrito; 1 escrito, pero sin ninguna corrida de lluvia utilizable; 2 no se pudo armar.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

from . import pro_archivo, pro_correccion, pro_lluvia, pro_senamhi, verificacion
from .pro_ecmwf import LIMA, bajar, candidatas
from .pro_red import FuenteError, cliente_http, pide

#: El ECMWF termina de publicar los 15 días unas 9 horas después de la hora de la corrida.
DEMORA = timedelta(hours=10)
MAXIMO = timedelta(hours=48)
LICENCIA = "CC-BY-4.0, ECMWF"
SIN_CORREGIR = "La probabilidad de más de 20 mm va sin corregir: el modelo suele dar de más"


def iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def esperada(ahora: datetime) -> datetime:
    """La corrida más nueva que ya debería estar completa en línea."""
    return next(c for c in candidatas(ahora) if ahora - c >= DEMORA)


def _ficha_lluvia(corrida: datetime, estado: str, detalle: Optional[str]) -> dict:
    return {"fuente": pro_lluvia.FUENTE, "modelo": "ECMWF, 51 pronósticos, celdas de 28 km", "corrida": iso(corrida),
            "licencia": LICENCIA, "estado": estado, "detalle": detalle}


def lluvia(carpeta: Path, ahora: datetime, curva: Optional[pro_correccion.Curva] = None) -> tuple[dict, list[dict]]:
    """La corrida más nueva guardada, rotulada según qué tan nueva es."""
    toca = esperada(ahora)
    hay = pro_archivo.corridas(carpeta)
    ultima = hay[-1] if hay else None
    if ultima is None or ahora - ultima > MAXIMO:
        return _ficha_lluvia(ultima or toca, "sin_dato", "Ninguna corrida de las últimas 48 horas"), []
    pronosticos = pro_lluvia.pronosticos(pro_archivo.abrir(carpeta, ultima), ahora.astimezone(LIMA).date(), curva)
    if ultima < toca:
        return _ficha_lluvia(ultima, "atrasado", f"No llegó la corrida del {toca:%d/%m %H} UTC; se usa la anterior"), pronosticos
    return _ficha_lluvia(ultima, "ok", None if curva else SIN_CORREGIR), pronosticos


def documento(carpeta: Path, ahora: datetime, trae: Callable[[str], bytes], demo: bool, comprobado: list[dict],
              curva: Optional[pro_correccion.Curva] = None) -> dict:
    hoy = ahora.astimezone(LIMA).date()
    ficha, pronosticos = lluvia(carpeta, ahora, curva)
    modelos = [pro_senamhi.sonics(trae, hoy, iso(ahora)), pro_senamhi.silvia(trae, hoy, iso(ahora))]
    return {
        "schema": "tablero-prospectiva/1", "demo": demo, "generadoEn": iso(ahora),
        "corridas": [ficha, *(m.ficha for m in modelos)],
        "pronosticos": pronosticos + [p for m in modelos for p in m.pronosticos],
        "expuestos": [e for m in modelos for e in m.expuestos],
        "verificacion": comprobado,
    }


Comprobacion = tuple[list[dict], Optional[pro_correccion.Curva]]


def comprobacion(corridas: Path, estaciones: Optional[Path], ahora: datetime) -> Comprobacion:
    """Cuánto acertó la lluvia, o nada, y con qué corrección se publica. Que falte la lluvia medida o no se lea no detiene el
    pronóstico: se avisa, y sigue la corrección, que ya se probó antes de guardarla."""
    curva = _curva()
    if estaciones is None or not (estaciones / "aparatos.csv").exists():
        print("::warning::Falta la lluvia medida (rama data-estaciones): hoy no se comprueba si el pronóstico acierta", file=sys.stderr)
        return [], curva
    try:
        hecho = verificacion.comprueba(corridas, estaciones, ahora.astimezone(LIMA).date(), curva)
    except (FuenteError, OSError, ValueError, KeyError, TypeError) as e:
        print(f"::warning::No se pudo comparar la lluvia con lo medido: {e!r}", file=sys.stderr)
        return [], curva
    if hecho.prueba.frena:
        print(f"::warning::La corrección de la lluvia ya no mejora al modelo ({hecho.prueba.texto()}): se publica sin corregir. "
              "Rehágala con «python -m tools.ajusta_lluvia» (docs/tablero/prospectiva.md, «La corrección»)", file=sys.stderr)
    elif curva:
        print(f"Corrección de la lluvia: {hecho.prueba.texto() if hecho.prueba.dias else 'todavía sin días nuevos para comprobarla'}")
    return hecho.filas, hecho.curva


def _curva() -> Optional[pro_correccion.Curva]:
    try:
        return pro_correccion.vigente()
    except (FuenteError, OSError, ValueError, KeyError, TypeError) as e:
        print(f"::warning::No se pudo leer la corrección de la lluvia; se publica sin corregir: {e!r}", file=sys.stderr)
        return None


def escribe(ruta: Path, doc: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(temporal, ruta)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corridas", type=Path, required=True, help="carpeta del archivo de corridas (pro_archivo)")
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--estaciones", type=Path, help="carpeta con la lluvia medida (rama data-estaciones); sin ella no se comprueba")
    ap.add_argument("--demo", action="store_true", help="marca el documento como datos de ejemplo")
    ap.add_argument("--sin-bajar", action="store_true", help="usa solo las corridas ya guardadas")
    a = ap.parse_args(argv)
    ahora = datetime.now(timezone.utc)
    with cliente_http() as cliente:
        if not a.sin_bajar:
            pro_archivo.completar(a.corridas, ahora, lambda c: bajar(c, cliente))
            pro_archivo.podar(a.corridas, ahora)
        try:
            doc = documento(a.corridas, ahora, lambda u: pide(cliente, u), a.demo, *comprobacion(a.corridas, a.estaciones, ahora))
        except (FuenteError, OSError) as e:
            print(f"::error::No se pudo armar la prospectiva: {e}", file=sys.stderr)
            return 2
    escribe(a.salida, doc)
    for c in doc["corridas"]:
        print(f"{'' if c['estado'] == 'ok' else '::warning::'}{c['fuente']}: {c['estado']}, corrida {c['corrida']}. {c['detalle'] or ''}")
    print(f"{len(doc['pronosticos'])} pronósticos, {len(doc['expuestos'])} filas de exposición, {a.salida.stat().st_size / 1e3:.0f} KB")
    return 0 if doc["corridas"][0]["estado"] in ("ok", "atrasado") else 1


if __name__ == "__main__":
    sys.exit(main())
