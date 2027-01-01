"""Rehace las series del SIEA (MIDAGRI) para «cadenas»: baja lo que falta y vuelve a leer las últimas semanas, que la fuente corrige.

    cd python && python -m tools.cadenas_datos --crudo CARPETA --sale CARPETA              # baja y escribe las cinco
    cd python && python -m tools.cadenas_datos --crudo CARPETA --sale CARPETA --sin-bajar  # solo las cuentas, con lo ya bajado

Deja en ``--sale`` ``siea-ingreso``, ``siea-ingreso-variedad``, ``siea-origen``, ``siea-precio-lima`` y ``siea-precio-ciudad``, en ``.csv.gz``
(``docs/tablero/cadenas/datos.md``). Son consultas públicas, sin usuario. La primera vez baja ocho años, cerca de diez minutos; después, solo las últimas semanas.

* **Lo leído no se pierde.** En ``--crudo`` cada tramo de días es un archivo. Si al volver a leerlo cambió, el anterior pasa a ``antes/`` con la hora en
  que se reemplazó, y lo mismo hace cada serie: así se sabe qué decía la fuente el día en que se hizo un pronóstico.
* **Una lectura más corta no reemplaza a una más larga.** Si un tramo vuelve con menos de ``QUEDA`` de sus filas, todo se detiene y queda lo que había.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Iterator

import httpx

from enso.cadenas import datos_siea as siea
from enso.cadenas.datos_base import escribe
from enso.tablero.alimentos_siea import API, CIUDADES, INGRESO_LIMA, PRECIOS_LIMA, RECURSO, _filas, consulta
from enso.tablero.ext_base import LIMA, FuenteCaida

CARPETA = {INGRESO_LIMA: "abasto", PRECIOS_LIMA: "lima", CIUDADES: "ciudades"}
#: Días por pedido. Con más, la respuesta pasa de 30 000 filas y llega cortada.
DIAS = {INGRESO_LIMA: 28, PRECIOS_LIMA: 28, CIUDADES: 14}
#: Hasta cuándo se vuelve a leer: del 30 al 31 de diciembre de 2026 cambiaron toneladas de hasta 28 días antes.
REPASA = timedelta(days=60)
#: Con menos de esta parte de las filas que ya tenía, un tramo no creció ni se corrigió: se perdió.
QUEDA = 0.95
#: Un tramo que empezó hace menos puede venir vacío: fin de semana, feriado o atraso.
RECIEN = timedelta(days=7)
AGENTE = {"User-Agent": "proyecto-datos-abiertos/1.0 (programa automatico)", "X-PowerBI-ResourceKey": RECURSO}
Pide = Callable[[str, date, date], list[list]]


# --- Bajar -----------------------------------------------------------------------------------------------------------------

def _vacia(respuesta: dict) -> bool:
    """Así contesta el tablero cuando de esos días no tiene nada."""
    try:
        return respuesta["results"][0]["result"]["data"]["dsr"]["DS"][0]["PH"] == [{"DM0": []}]
    except (KeyError, IndexError, TypeError):
        return False


def pide(cliente: httpx.Client, tabla: str, desde: date, hasta: date, pausa: float = 0.3) -> list[list]:
    """Las filas de unos días. ``hasta`` no entra."""
    for intento in range(1, 4):
        time.sleep(pausa * intento ** 2)
        r = cliente.post(f"{API}querydata", params={"synchronous": "true"}, json=consulta(tabla, desde, hasta, de=siea.CAMPOS), headers=AGENTE)
        if r.status_code == 200:
            return [] if _vacia(r.json()) else _filas(r.json())
    raise FuenteCaida("el tablero del SIEA no respondió", f"{tabla}, {desde}: {r.status_code}")


def _texto(filas: list[list]) -> bytes:
    """Un archivo igual para las mismas filas, en cualquier orden que hayan venido."""
    sale = io.StringIO()
    limpias = (["" if x is None else str(x) for x in f] + ["" if n is None else f"{float(n):.12g}"] for *f, n in filas)
    csv.writer(sale, lineterminator="\n").writerows(sorted(limpias))
    return gzip.compress(sale.getvalue().encode(), 6, mtime=0)


def _lineas(archivo: Path) -> Iterator[list]:
    """Las filas de un tramo, como las dio la fuente: una casilla vacía es ``None``."""
    with gzip.open(archivo, "rt", encoding="utf-8", newline="") as f:
        for dia, *resto in csv.reader(f):
            yield [date.fromisoformat(dia), *(x or None for x in resto)]


def guarda(archivo: Path, crudo: bytes, ahora: datetime) -> bool:
    """Escribe si cambió, y deja lo anterior en ``antes/`` con la hora. Dice si cambió."""
    if archivo.exists():
        if archivo.read_bytes() == crudo:
            return False
        viejo = archivo.parent / "antes" / f"{archivo.name.split('.')[0]}@{ahora:%Y-%m-%dT%H%M}.csv.gz"
        viejo.parent.mkdir(exist_ok=True)
        archivo.replace(viejo)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_bytes(crudo)
    return True


def _tramo(archivo: Path, filas: list[list], desde: date, ahora: datetime) -> bool:
    habia = sum(1 for _ in _lineas(archivo)) if archivo.exists() else 0
    if not filas and ahora.date() - desde >= RECIEN:
        raise FuenteCaida("el SIEA no trajo nada de unos días que ya pasaron", f"{archivo.parent.name}, desde {desde}; había {habia} filas")
    if len(filas) < QUEDA * habia:
        raise FuenteCaida("el SIEA mandó menos de lo que ya había dado", f"{archivo.parent.name}, desde {desde}: {len(filas)} filas y había {habia}. No se cambió ese tramo")
    return guarda(archivo, _texto(filas), ahora)


def baja(crudo: Path, pregunta: Pide, ahora: datetime) -> int:
    """Pide los tramos que faltan y los recientes. Dice cuántos cambiaron."""
    hoy, cambios = ahora.date(), 0
    for tabla, dias in DIAS.items():
        for n in range((hoy - siea.DESDE).days // dias + 1):
            desde = siea.DESDE + timedelta(days=n * dias)
            archivo, hasta = crudo / CARPETA[tabla] / f"{desde}.csv.gz", min(desde + timedelta(days=dias), hoy + timedelta(days=1))
            if not archivo.exists() or hoy - hasta < REPASA:
                cambios += _tramo(archivo, pregunta(tabla, desde, hasta), desde, ahora)
    return cambios


# --- Las cuentas ------------------------------------------------------------------------------------------------------------

def _tramos(crudo: Path, tabla: str) -> Iterator[Iterator[list]]:
    archivos = sorted((crudo / CARPETA[tabla]).glob("*.csv.gz"))
    if not archivos:
        raise FuenteCaida("no hay nada bajado del SIEA", f"{crudo / CARPETA[tabla]}: corra sin «--sin-bajar»")
    return (_lineas(a) for a in archivos)


def series(crudo: Path, hasta: date) -> Iterator[tuple[str, Iterator]]:
    """(archivo, sus filas). ``hasta``: el día de la última lectura, que está a medio informar y no entra."""
    cargas = [c for filas in _tramos(crudo, INGRESO_LIMA) for c in siea.cargas(filas)]
    suma = siea.Ingreso(cargas, hasta)
    yield "siea-ingreso", siea.ingresos(suma)
    yield "siea-ingreso-variedad", siea.ingresos_por_variedad(suma)
    yield "siea-origen", siea.origenes(suma)
    yield "siea-precio-lima", siea.precios_de_lima((p for filas in _tramos(crudo, PRECIOS_LIMA) for p in siea.precios(filas)), cargas, hasta)
    yield "siea-precio-ciudad", siea.precios_de_ciudades((p for filas in _tramos(crudo, CIUDADES) for p in siea.precios(filas)), hasta)


def publica(sale: Path, nombre: str, filas: Iterator, ahora: datetime) -> str:
    """Escribe la serie nueva y deja la edición anterior en ``antes/``. Si algo no cumple el contrato, queda la que había."""
    nueva = sale / f"{nombre}.nueva"
    cuantas = escribe(nueva, filas)
    cambio = guarda(sale / f"{nombre}.csv.gz", nueva.read_bytes(), ahora)
    nueva.unlink()
    return f"{nombre}: {cuantas} filas, {'cambió' if cambio else 'igual que antes'}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--crudo", type=Path, required=True, help="donde se guarda lo bajado")
    p.add_argument("--sale", type=Path, required=True, help="donde quedan las series")
    p.add_argument("--sin-bajar", action="store_true")
    p.add_argument("--hasta", type=date.fromisoformat, help="el primer día que no entra (AAAA-MM-DD); si no se dice, hoy en Lima")
    a = p.parse_args(argv)
    ahora = datetime.now(LIMA)
    try:
        if not a.sin_bajar:
            with httpx.Client(timeout=180) as cliente:
                print(f"{baja(a.crudo, lambda *q: pide(cliente, *q), ahora)} tramos nuevos o corregidos", flush=True)
        for nombre, filas in series(a.crudo, a.hasta or ahora.date()):
            print(publica(a.sale, nombre, filas, ahora), flush=True)
    except (FuenteCaida, ValueError, httpx.HTTPError) as exc:
        print(f"No se terminó: {exc}. {getattr(exc, 'tecnico', '')}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
