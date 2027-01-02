"""El agua guardada y la que corre en Arequipa y en Piura: ``python -m tools.cadenas_agua --crudos carpeta --sale carpeta``.

Baja lo que falta a ``--crudos`` (``autodema/AAAA-MM-C.json.gz``, un trimestre de la cuenca C; ``pechp/AAAA-MM-DD.csv``, un día) y con todo rehace ``agua.csv.gz``. La primera vez son unos
330 pedidos a la AUTODEMA y 4 000 al PECHP, con pausa: más de dos horas. Después, unos cuantos. Cada archivo queda como lo dio su fuente. Si una no responde, se rehace con lo que ya había
de ella, se dice y termina con error.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Iterable, Iterator

import httpx

from enso.cadenas import datos_agua
from enso.cadenas.datos_base import Fila, escribe
from enso.fetch import ssl_context
from enso.nombre import UA
from enso.tablero.ext_autodema import API
from enso.tablero.ext_base import LIMA, FuenteCaida
from enso.tablero.ext_pechp import PAGINA

UN_DIA = timedelta(days=1)
#: El primer trimestre y el primer día con datos de cada una.
AREQUIPA_DESDE, PIURA_DESDE = date(1986, 1, 1), date(2016, 2, 14)
CUENCAS = (1, 2)
#: Un trimestre se vuelve a pedir hasta que pasen estos días de su cierre; un día sin informe, hasta que pasen estos.
CIERRA, INSISTE = timedelta(days=45), timedelta(days=10)
#: Con el último volumen de una represa más viejo que esto, la serie está atrasada.
VIEJO = timedelta(days=7)
ESPERAS = (20, 60)


def pide(pregunta: Callable[[], httpx.Response], esperas: tuple[int, ...] = ESPERAS) -> httpx.Response:
    """Insiste si se cortó o si el servidor tropezó. Un rechazo no se insiste."""
    for espera in (*esperas, None):
        try:
            r = pregunta()
            if r.status_code < 500:
                return r
            que = f"HTTP {r.status_code}"
        except httpx.HTTPError as exc:
            que = type(exc).__name__
        if espera is not None:
            time.sleep(espera)
    raise FuenteCaida("no respondió", que)


# --- Bajar --------------------------------------------------------------------------------------------------------------------

def _trimestres(hoy: date) -> Iterator[tuple[date, date]]:
    desde = AREQUIPA_DESDE
    while desde <= hoy:
        sigue = date(desde.year + desde.month // 10, (desde.month + 2) % 12 + 1, 1)
        yield desde, sigue - UN_DIA
        desde = sigue


def baja_arequipa(cliente: httpx.Client, carpeta: Path, hoy: date, pausa: float = 3.0) -> int:
    """Cuántos trimestres se pidieron."""
    carpeta.mkdir(parents=True, exist_ok=True)
    faltan = [(d, h, c) for d, h in _trimestres(hoy) for c in CUENCAS if hoy - h <= CIERRA or not (carpeta / f"{d:%Y-%m}-{c}.json.gz").exists()]
    for desde, hasta, cuenca in faltan:
        r = pide(lambda: cliente.post(API, json={"filtro": {"fechadesde": f"{desde}", "fechahasta": f"{min(hasta, hoy)}", "cuenca": cuenca}}))
        if r.status_code != 200 or "detalles" not in (r.json().get("reporte") or {}):
            raise FuenteCaida("la AUTODEMA no dio su reporte", f"HTTP {r.status_code}, {len(r.content)} bytes")
        (carpeta / f"{desde:%Y-%m}-{cuenca}.json.gz").write_bytes(gzip.compress(r.content, mtime=0))
        time.sleep(pausa)
    return len(faltan)


def _falta(carpeta: Path, dia: date, hoy: date) -> bool:
    return not (carpeta / f"{dia}.csv").exists() and (hoy - dia <= INSISTE or not (carpeta / f"{dia}.no").exists())


def un_informe(cliente: httpx.Client, dia: date, pausa: float = 1.2, esperas: tuple[int, ...] = ESPERAS, limite: float = 90) -> bytes | None:
    """El del PECHP de ese día, o ``None`` si no está. ``limite``: segundos por pedido."""
    r = pide(lambda: cliente.get(f"{PAGINA}/csv/{dia}", headers={"User-Agent": UA}, timeout=limite), esperas)
    if r.status_code not in (200, 404):
        raise FuenteCaida("el PECHP no dio su informe", f"HTTP {r.status_code}, {len(r.content)} bytes")
    time.sleep(pausa)
    return r.content if r.status_code == 200 else None


def baja_piura(cliente: httpx.Client, carpeta: Path, hoy: date, pausa: float = 1.2) -> int:
    """Cuántos días se pidieron. El que no tuvo informe queda anotado con un archivo vacío, ``AAAA-MM-DD.no``."""
    carpeta.mkdir(parents=True, exist_ok=True)
    faltan = [d for n in range((hoy - PIURA_DESDE).days + 1) if _falta(carpeta, d := PIURA_DESDE + UN_DIA * n, hoy)]
    for dia in faltan:
        cuerpo = un_informe(cliente, dia, pausa)
        (carpeta / f"{dia}{'.no' if cuerpo is None else '.csv'}").write_bytes(cuerpo or b"")
    return len(faltan)


# --- Rehacer ------------------------------------------------------------------------------------------------------------------

def _de_arequipa(carpeta: Path) -> Iterator[Fila]:
    reportes = (json.loads(gzip.decompress(f.read_bytes()))["reporte"] for f in sorted(carpeta.glob("*.json.gz")))
    return datos_agua.arequipa(datos_agua.lecturas(reportes))


def _de_piura(carpeta: Path) -> Iterator[Fila]:
    """Un informe que no se puede leer no se lleva a los demás: se dice cuál y por qué."""
    def informes() -> Iterator[tuple]:
        for f in sorted(carpeta.glob("*.csv")):
            try:
                yield datos_agua.informe(f.read_bytes(), date.fromisoformat(f.stem))
            except FuenteCaida as exc:
                print(f"PECHP, {f.stem}: {exc}. {exc.tecnico}", file=sys.stderr)
    return datos_agua.piura(informes())


def _atrasadas(filas: Iterable[Fila], hoy: date) -> list[str]:
    ultima = {f.serie: f.fecha for f in filas if f.serie.startswith("embalse.")}
    return [f"{serie} llega al {dia}" for serie, dia in sorted(ultima.items()) if hoy - dia > VIEJO]


def rehace(crudos: Path, sale: Path, hoy: date) -> list[str]:
    """Qué está mal. Vacío si la serie quedó al día."""
    filas = [*_de_arequipa(crudos / "autodema"), *_de_piura(crudos / "pechp")]
    print(f"agua.csv.gz: {escribe(sale / 'agua.csv.gz', filas)} filas, {len({f.serie for f in filas})} series")
    return _atrasadas(filas, hoy)


def _baja(cual: str, hace: Callable[[], int]) -> list[str]:
    try:
        print(f"{cual}: {hace()} pedidos")
        return []
    except FuenteCaida as exc:
        return [f"{cual}: {exc}. {exc.tecnico}"]


def main(argv: Iterable[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--crudos", type=Path, required=True, help="donde se guarda lo que da cada fuente; lo que ya está no se vuelve a pedir")
    p.add_argument("--sale", type=Path, required=True, help="donde queda agua.csv.gz")
    a, hoy = p.parse_args(argv), datetime.now(LIMA).date()
    with httpx.Client(timeout=90, headers={"User-Agent": UA}, verify=ssl_context()) as cliente:
        mal = _baja("AUTODEMA", lambda: baja_arequipa(cliente, a.crudos / "autodema", hoy)) + _baja("PECHP", lambda: baja_piura(cliente, a.crudos / "pechp", hoy))
    try:
        mal += rehace(a.crudos, a.sale, hoy)
    except ValueError as exc:  # también FuenteCambio
        mal.append(f"no se rehízo la serie, y queda la anterior: {exc}")
    for que in mal:
        print(que, file=sys.stderr)
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())
