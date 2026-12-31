"""Una ronda de la vigilancia de fuentes (docs/vigilancia-fuentes.md), y su resumen.

    python -m tools.vigila_fuentes ronda --archivo CARPETA     # pide cada fuente una vez, si esta hora no se midió
                                         --turnos 2            # y otra vez al empezar la hora siguiente
    python -m tools.vigila_fuentes resumen --archivo CARPETA   # rehace el resumen con lo ya medido, sin red
    python -m tools.vigila_fuentes aviso --archivo CARPETA     # falla si en el último día una fuente dijo que no y alguien tiene que verlo

``CARPETA`` es la rama ``data-vigilancia``: ``estado.json``, ``rondas/AAAA-MM-DD.jsonl``, ``resumen.json``, ``resumen.md`` y
``muestras/``. La primera ronda empieza a contar los 14 días; después del último, ``ronda`` no pide nada.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

import httpx

from enso.disco import escribe
from enso.fetch import ssl_context
from enso.nombre import UA
from enso.reach import Robots, get_checked
from enso.registry import ROOT
from enso.tablero.ext_base import UTC, desde_iso
from enso.vigilancia import Respuesta, en_tabla, le_toca, nuevo_estado, por_avisar, resumen, ronda

CONFIG = ROOT / "data/vigilancia/fuentes.json"
#: Una fuente que de pronto manda más que esto no se termina de bajar.
MAX_BYTES = 8_000_000
#: Cuánto espera una corrida, ocupando una máquina, para medir también la hora siguiente. El tablero corre cada hora y media como
#: mucho: si empieza en la primera media hora, la corrida que viene llega a tiempo para la hora siguiente.
ESPERA_MAX_S = 31 * 60
PLAZO_S, PROHIBIDO, SIN_ROBOTS = 60, "su robots.txt lo prohíbe", "su robots.txt no respondió: no se pide"


class Pesado(httpx.HTTPError):
    """La respuesta pasa de ``MAX_BYTES``."""


class ConTope(httpx.BaseTransport):
    """Corta la descarga al pasar de ``MAX_BYTES``, contados ya descomprimidos."""

    def __init__(self, dentro: httpx.BaseTransport):
        self.dentro = dentro

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        r = self.dentro.handle_request(request)
        trozos, total = [], 0
        try:
            for trozo in r.iter_bytes():
                trozos.append(trozo)
                total += len(trozo)
                if total > MAX_BYTES:
                    raise Pesado(f"pesa más de {MAX_BYTES} bytes")
        finally:
            r.close()
        cabeceras = [(k, v) for k, v in r.headers.items() if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")]
        return httpx.Response(r.status_code, headers=cabeceras, content=b"".join(trozos), request=request)


def pide(client: httpx.Client, robots: Robots, url: str, cabeceras: dict) -> Respuesta:
    """Un GET, sin reintentos: un fallo también es un dato. Las pausas y el robots.txt son los de todo el proyecto."""
    permiso = robots.allowed(url)
    if permiso is None and robots.failure(url) == "challenge":
        return Respuesta(negada="verificación antirobots en lugar de su robots.txt")
    if permiso is not True:
        return Respuesta(negada=PROHIBIDO) if permiso is False else Respuesta(error=SIN_ROBOTS)
    t0 = time.monotonic()
    try:
        r, salto, veredicto = get_checked(client, url, robots, headers=cabeceras)
    except httpx.HTTPError as exc:
        return Respuesta(error=f"{type(exc).__name__}: {exc}", ms=round((time.monotonic() - t0) * 1000))
    ms = round((time.monotonic() - t0) * 1000)
    if salto:
        return Respuesta(r.status_code, ms=ms, negada=PROHIBIDO) if veredicto is False else Respuesta(error=SIN_ROBOTS, ms=ms)
    return Respuesta(r.status_code, r.content, dict(r.headers), ms=ms)


# --- La carpeta -----------------------------------------------------------------------------------------------------------

def _escribe(ruta: Path, texto: str) -> None:
    # «\ud800» es un texto JSON válido que UTF-8 no puede escribir: queda como su código, y la ronda no se pierde.
    escribe(ruta, texto.encode("utf-8", errors="backslashreplace"))


def _json(d: object) -> str:
    return json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def lee_filas(archivo: Path) -> list[dict]:
    return [json.loads(x) for a in sorted((archivo / "rondas").glob("*.jsonl")) for x in a.read_text(encoding="utf-8").splitlines()]


def guarda_resumen(archivo: Path, config: dict, estado: dict) -> list[dict]:
    fuentes = resumen(config, estado, lee_filas(archivo))
    _escribe(archivo / "resumen.json", _json({"esquema": "vigilancia-resumen/1", "inicio": estado["inicio"], "fin": estado["fin"],
                                              "ultima_ronda": estado["ronda"], "detenidas": estado["detenidas"],
                                              "por_probar": estado["por_probar"], "fuentes": fuentes}))
    _escribe(archivo / "resumen.md", en_tabla(estado, fuentes))
    return fuentes


def lee_estado(archivo: Path) -> Optional[dict]:
    """``None`` si todavía no empezó. Con rondas y sin su estado no se empieza otra vez: se mezclarían dos vigilancias."""
    guardado = archivo / "estado.json"
    if guardado.exists():
        return json.loads(guardado.read_text(encoding="utf-8"))
    if any((archivo / "rondas").glob("*.jsonl")):
        raise SystemExit("Hay rondas guardadas y falta estado.json: hay que recuperarlo de la historia de la rama data-vigilancia.")
    return None


def corre_ronda(archivo: Path, config: dict, ahora: datetime, pedir: Callable[[str, dict], Respuesta]) -> Optional[list[dict]]:
    """Las filas de la ronda, o ``None`` si esta hora ya se midió o los 14 días terminaron. Cada una lleva desde dónde se pidió."""
    estado = lee_estado(archivo) or nuevo_estado(config, ahora)
    if not le_toca(estado, ahora):
        return None
    filas, muestras = ronda(config, estado, ahora, pedir, "la nube" if os.environ.get("GITHUB_ACTIONS") else "otra computadora")
    dia = archivo / "rondas" / f"{ahora:%Y-%m-%d}.jsonl"
    antes = dia.read_text(encoding="utf-8") if dia.exists() else ""
    _escribe(dia, antes + "".join(json.dumps(f, ensure_ascii=False, sort_keys=True) + "\n" for f in filas))
    for nombre, muestra in muestras.items():
        _escribe(archivo / "muestras" / f"{nombre}.json", _json(muestra))
    _escribe(archivo / "estado.json", _json(estado))
    guarda_resumen(archivo, config, estado)
    return filas


def terminada(archivo: Path, ahora: datetime) -> bool:
    estado = lee_estado(archivo)
    return estado is not None and ahora >= desde_iso(estado["fin"])


def avisa(archivo: Path, config: dict, ahora: datetime) -> int:
    """1 si hace menos de un día una fuente quedó por probar desde el Perú, o se detuvo una de hoy: la corrida sale mal, el vigilante
    abre un issue y alguien lo ve ese mismo día, en vez de descubrirlo a las dos semanas."""
    pendientes = por_avisar(config, lee_estado(archivo) or nuevo_estado(config, ahora), ahora)
    for d in pendientes:
        print(f"::error::Una fuente dijo que no: {d}")
    return int(bool(pendientes))


def una_ronda(archivo: Path, config: dict, ahora: datetime) -> Optional[list[dict]]:
    with httpx.Client(transport=ConTope(httpx.HTTPTransport(verify=ssl_context())), timeout=PLAZO_S, headers={"User-Agent": UA}) as client:
        robots = Robots(client)
        return corre_ronda(archivo, config, ahora, lambda url, cabeceras: pide(client, robots, url, cabeceras))


def turnos(cuantos: int, archivo: Path, ronda_de: Callable[[datetime], Optional[list[dict]]], reloj: Callable[[], datetime],
           espera: Callable[[float], None]) -> None:
    """El turno de esta hora y los de las siguientes, un minuto después de cada hora en punto. Si la vigilancia terminó, no espera; si
    falta más de ``ESPERA_MAX_S``, tampoco: esa hora le toca a la corrida que viene."""
    for n in range(cuantos):
        if n:
            ahora = reloj()
            falta = (ahora.replace(minute=1, second=0, microsecond=0) + timedelta(hours=1) - ahora).total_seconds()
            if falta > ESPERA_MAX_S:
                return
            espera(falta)
        ahora = reloj()
        filas = ronda_de(ahora)
        print("\n".join(map(en_linea, filas)) if filas is not None else "Esta hora ya se midió, o los 14 días terminaron.", flush=True)
        if terminada(archivo, ahora):
            return


def en_linea(f: dict) -> str:
    """Una fila de la ronda para el registro de la corrida. Lo que mandó la fuente va escapado: una línea suya que empiece con
    «::» sería una orden para GitHub."""
    return f"{f['id']}: {'contesta' if f['contesta'] else 'NO'} {f['estado']} {f['clase']} {f['bytes']} B, filas {f['filas']}, " \
           f"fecha {f['fecha']}, {ascii(f['motivo'])}"


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("que", choices=("ronda", "resumen", "aviso"))
    p.add_argument("--archivo", type=Path, required=True)
    p.add_argument("--turnos", type=int, default=1)
    a = p.parse_args(argv)
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    if a.que == "resumen":
        guarda_resumen(a.archivo, config, json.loads((a.archivo / "estado.json").read_text(encoding="utf-8")))
        return 0
    if a.que == "aviso":
        return avisa(a.archivo, config, datetime.now(UTC))
    turnos(a.turnos, a.archivo, lambda ahora: una_ronda(a.archivo, config, ahora), lambda: datetime.now(UTC), time.sleep)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
