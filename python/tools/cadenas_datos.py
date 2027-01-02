"""Las series del SIEA (MIDAGRI) para «cadenas», de dos formas que dan las mismas cifras.

* **Todos los días:** ``lee_siea`` pide las últimas semanas y devuelve sus filas. La junta con la historia es de ``enso.cadenas.refresco``.
* **Toda la historia:**

      cd python && python -m tools.cadenas_datos --crudo CARPETA --sale CARPETA              # baja lo que falta y rehace los cinco archivos
      cd python && python -m tools.cadenas_datos --crudo CARPETA --sale CARPETA --sin-bajar  # solo las cuentas, con lo ya bajado

  Deja en ``--sale`` ``siea-ingreso``, ``siea-ingreso-variedad``, ``siea-origen``, ``siea-precio-lima`` y ``siea-precio-ciudad``, en ``.csv.gz``
  (``docs/tablero/cadenas/datos.md``), y ``siea-fijo.json.gz``, lo que la lectura diaria necesita de la historia: se copia a ``enso/data/cadenas/``.

Son consultas públicas, sin usuario. La primera vez la historia baja en unos diez minutos; después, solo las últimas semanas.

* **Lo leído no se pierde.** En ``--crudo`` cada tramo de días es un archivo. Si al volver a leerlo cambió, el anterior pasa a ``antes/`` con la hora en
  que se reemplazó, y lo mismo hace cada serie: así se sabe qué decía la fuente el día en que se hizo un pronóstico.
* **Una lectura más corta no reemplaza a una más larga.** Si un tramo vuelve con menos de ``QUEDA`` de sus filas, todo se detiene y queda lo que había.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Iterator

import httpx

from enso.cadenas import datos_diario as diario
from enso.cadenas import datos_siea as siea
from enso.cadenas.datos_base import Fila, escribe
from enso.cadenas.refresco import FuenteCambio
from enso.nombre import UA
from enso.tablero.alimentos_siea import API, CIUDADES, INGRESO_LIMA, MODELO, PRECIOS_LIMA, RECURSO, _filas, consulta
from enso.tablero.ext_base import LIMA, FuenteCaida

CARPETA = {INGRESO_LIMA: "abasto", PRECIOS_LIMA: "lima", CIUDADES: "ciudades"}
#: Días por pedido. Con más, la respuesta pasa de 30 000 filas y llega cortada.
DIAS = {INGRESO_LIMA: 28, PRECIOS_LIMA: 28, CIUDADES: 14}
#: Hasta cuándo se vuelve a leer: del 30 al 31 de diciembre de 2026 cambiaron toneladas de hasta 28 días antes.
REPASA = timedelta(days=60)
#: Con menos de esta parte de las filas que ya tenía, un tramo no creció ni se corrigió: se perdió.
QUEDA = 0.95
#: Lo que la lectura diaria necesita de la historia.
FIJO = Path(__file__).resolve().parents[1] / "enso" / "data" / "cadenas" / "siea-fijo.json.gz"
#: Un tramo que empezó hace menos puede venir vacío: fin de semana, feriado o atraso.
RECIEN = timedelta(days=7)
AGENTE = {"User-Agent": UA, "X-PowerBI-ResourceKey": RECURSO}
Pide = Callable[[str, date, date], list[list]]


# --- Bajar -----------------------------------------------------------------------------------------------------------------

def _vacia(respuesta: dict) -> bool:
    """Así contesta el tablero cuando de esos días no tiene nada."""
    try:
        return respuesta["results"][0]["result"]["data"]["dsr"]["DS"][0]["PH"] == [{"DM0": []}]
    except (KeyError, IndexError, TypeError):
        return False


def _sin_resolver(respuesta: dict) -> str:
    """El cuadro o el campo que el tablero dice que ya no existe. Contesta 200 y lo nombra."""
    try:
        error = respuesta["results"][0]["result"]["data"]["dsr"]["DataShapes"][0]["odata.error"]
    except (KeyError, IndexError, TypeError):
        return ""
    nombres = [n for v in error.get("azure:values", []) for m in v.get("additionalMessages", []) for n in m.get("AffectedItems", [])]
    return ", ".join(nombres) or str(error.get("message", {}).get("value", "no dice cuál"))[:200]


def marca(cliente: httpx.Client) -> str:
    """Cuándo renovó el MIDAGRI su tablero. Se detiene si cambió de modelo: los nombres de los cuadros podrían no querer decir lo mismo."""
    r = cliente.get(f"{API}{RECURSO}/modelsAndExploration", params={"preferReadOnlySession": "true"}, headers=AGENTE)
    try:
        modelo = r.json()["models"][0]
        numero, hora = int(modelo["id"]), str(modelo["LastRefreshTime"])
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise FuenteCaida("el tablero del SIEA ya no está o cambió de dirección", f"HTTP {r.status_code}, {exc!r}"[:200]) from exc
    if numero != MODELO:
        raise FuenteCambio(f"el SIEA cambió el modelo de su tablero: era el {MODELO} y ahora es el {numero}. Hay que volver a mirar sus cuadros")
    return hora


def pide(cliente: httpx.Client, tabla: str, desde: date, hasta: date, pausa: float = 0.3) -> list[list]:
    """Las filas de unos días. ``hasta`` no entra."""
    for intento in range(1, 4):
        time.sleep(pausa * intento ** 2)
        r = cliente.post(f"{API}querydata", params={"synchronous": "true"}, json=consulta(tabla, desde, hasta, de=siea.CAMPOS), headers=AGENTE)
        if r.status_code == 200:
            respuesta = r.json()
            if cual := _sin_resolver(respuesta):
                raise FuenteCambio(f"el SIEA ya no tiene {cual}: le cambió el nombre o lo quitó")
            return [] if _vacia(respuesta) else _filas(respuesta)
    raise FuenteCaida(f"el SIEA no dio «{tabla}» desde el {desde}", f"HTTP {r.status_code}")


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


def _todo(crudo: Path) -> siea.Leido:
    return siea.Leido((c for filas in _tramos(crudo, INGRESO_LIMA) for c in siea.cargas(filas)),
                      (p for filas in _tramos(crudo, PRECIOS_LIMA) for p in siea.precios(filas)),
                      (p for filas in _tramos(crudo, CIUDADES) for p in siea.precios(filas)))


def publica(sale: Path, nombre: str, filas: Iterator, ahora: datetime) -> str:
    """Escribe la serie nueva y deja la edición anterior en ``antes/``. Si algo no cumple el contrato, queda la que había."""
    nueva = sale / f"{nombre}.nueva"
    cuantas = escribe(nueva, filas)
    cambio = guarda(sale / f"{nombre}.csv.gz", nueva.read_bytes(), ahora)
    nueva.unlink()
    return f"{nombre}: {cuantas} filas, {'cambió' if cambio else 'igual que antes'}"


def _cuentas(crudo: Path, sale: Path, hasta: date, ahora: datetime) -> Iterator[str]:
    fijo, series = siea.series(_todo(crudo), hasta)
    for nombre, filas in series.items():
        yield publica(sale, nombre, filas, ahora)
    guardado = diario.a_json(fijo, diario.nombres(_todo(crudo)), hasta)
    guarda(sale / FIJO.name, gzip.compress((json.dumps(guardado, ensure_ascii=False, sort_keys=True) + "\n").encode(), 9, mtime=0), ahora)


# --- Todos los días ----------------------------------------------------------------------------------------------------------

def _semanas(pregunta: Pide, desde: date, hoy: date) -> siea.Leido:
    """Los tres cuadros desde un día. Se pide hasta mañana para ver si la fuente se adelanta."""
    def de(tabla: str) -> Iterator[list]:
        dia, fin = desde, hoy + timedelta(days=2)
        while dia < fin:
            luego = min(dia + timedelta(days=DIAS[tabla]), fin)
            yield from pregunta(tabla, dia, luego)
            dia = luego
    return siea.Leido(list(siea.cargas(de(INGRESO_LIMA))), list(siea.precios(de(PRECIOS_LIMA))), list(siea.precios(de(CIUDADES))))


def lee_siea(cliente: httpx.Client, desde: date, hoy: date, avisa: Callable[[str], None] = print) -> dict[str, Iterator[Fila]]:
    """Las filas de los cinco archivos desde ``desde``, sin el día en curso, con las mismas cifras de la corrida completa. No las junta con nada.

    Desde enero de 2026 pide solo esos días, y lo que le falta de la historia lo toma de ``siea-fijo.json.gz``. Con una fecha anterior lee los ocho años: unos
    diez minutos. Si la fuente cambió, calló o no responde, se detiene y dice qué."""
    marca(cliente)
    fijo, de = None, desde - diario.MARGEN
    corta = de >= date(siea.ESCALA, 1, 1)
    leido = _semanas(lambda *q: pide(cliente, *q), de if corta else siea.DESDE, hoy)
    if corta:
        fijo, avisos = diario.revisa(leido, json.loads(gzip.decompress(FIJO.read_bytes())), de, hoy)
        for x in avisos:
            avisa(f"Aviso: el SIEA, {x}")
    return {nombre: (f for f in filas if f.fecha >= desde) for nombre, filas in siea.series(leido, hoy, fijo)[1].items()}


def _historia(a: argparse.Namespace, cliente: httpx.Client, ahora: datetime) -> Iterator[str]:
    if not a.sin_bajar:
        yield f"{baja(a.crudo, lambda *q: pide(cliente, *q), ahora)} tramos nuevos o corregidos"
    yield from _cuentas(a.crudo, a.sale, a.hasta or ahora.date(), ahora)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--crudo", type=Path, required=True, help="donde se guarda lo bajado")
    p.add_argument("--sale", type=Path, required=True, help="donde quedan las series")
    p.add_argument("--sin-bajar", action="store_true")
    p.add_argument("--hasta", type=date.fromisoformat, help="el primer día que no entra (AAAA-MM-DD); si no se dice, hoy en Lima")
    a = p.parse_args(argv)
    try:
        with httpx.Client(timeout=180, headers={"User-Agent": UA}) as cliente:
            for linea in _historia(a, cliente, datetime.now(LIMA)):
                print(linea, flush=True)
    except (FuenteCaida, ValueError, httpx.HTTPError) as exc:
        print(f"No se terminó: {exc}. {getattr(exc, 'tecnico', '')}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
