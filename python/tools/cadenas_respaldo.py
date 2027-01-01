"""Las segundas fuentes de «Ruta de los alimentos», para cuando la primera no responde: leerlas y comprobar que siguen diciendo lo mismo.

    cd python && python -m tools.cadenas_respaldo --datos CARPETA [--dias 14]

``CARPETA`` tiene ``siea-ingreso.csv.gz``, ``siea-precio-lima.csv.gz`` y ``bcrp-ipc.csv.gz``. Dice, de cada cifra que dan las dos, cuántas son iguales, y termina con 1 si
alguna ya no se parece: un respaldo que nadie prueba falla el día que hace falta. ``lee_boletin`` y ``lee_ipc`` devuelven lo mismo que la fuente que reemplazan.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Iterator, Mapping

import httpx

from enso.cadenas import datos_boletin, datos_diario, datos_ipc, inflacion
from enso.cadenas.datos_base import Fila
from enso.cadenas.refresco import Clave, Filas, FuenteCambio, lee
from enso.documentos import pdf_text
from enso.nombre import UA
from enso.tablero.ext_base import LIMA, FuenteCaida
from enso.tablero.ext_precios import GMML

from .cadenas_datos import FIJO

MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre", "diciembre")
#: Lo que se puede alejar una cifra de la otra (la parte, y el piso en soles o en toneladas), y la parte de las cifras que tiene que quedar dentro. En 49 días
#: de 2026 fueron iguales 1 953 de 1 960 toneladas y todos los precios.
CERCA = {"siea-ingreso": (0.01, 1.01), datos_boletin.PRECIO: (0.01, 0.011), "bcrp-ipc": (0.0, 0.0002)}
BASTA = 0.95
#: Con menos cifras en común no se sabe si se parecen.
COMUNES = 20


def _pide(cliente: httpx.Client, url: str) -> bytes:
    r = cliente.get(url, headers={"User-Agent": UA})
    if r.status_code != 200 or not r.content:
        raise FuenteCaida(f"{r.url.host} no respondió", f"HTTP {r.status_code}, {len(r.content)} bytes")
    return r.content


# --- El índice de precios, del INEI ------------------------------------------------------------------------------------------

def lee_ipc(cliente: httpx.Client) -> Filas:
    """Los meses del índice de Lima, como los da ``inflacion.filas`` con la respuesta del BCRP."""
    return datos_ipc.filas(_pide(cliente, datos_ipc.enlace(_pide(cliente, datos_ipc.PAGINA).decode("utf-8", errors="replace"))))


# --- El Gran Mercado, del reporte diario del MIDAGRI ------------------------------------------------------------------------

def _mes(pagina: str) -> tuple[int, int] | None:
    """(año, mes) de «…-gmml-enero-2026». ``None`` si la dirección no lo dice."""
    m = re.search(r"-([a-z]+)-(\d{4})(?:-\d+)?$", pagina.replace("septiembre", "setiembre"))
    return (int(m[2]), MESES.index(m[1]) + 1) if m and m[1] in MESES else None


def _paginas(lista: str, desde: date, hoy: date) -> list[str]:
    """Las páginas de los meses pedidos. El primero de un mes todavía no está la suya, y no es una falla."""
    de = {m[0]: _mes(m[0]) for m in GMML.mes.finditer(lista)}
    if not any(de.values()):
        raise FuenteCambio("la lista de reportes del Gran Mercado ya no trae páginas con su mes y su año")
    return sorted(p for p, mes in de.items() if mes and (desde.year, desde.month) <= mes <= (hoy.year, hoy.month))


def _reportes(pagina: str, desde: date, hoy: date) -> dict[date, str]:
    dias = {date(int(m[3]), int(m[2]), int(m[1])): m[0] for m in GMML.pdf.finditer(pagina)}
    return {d: url for d, url in dias.items() if desde <= d <= hoy}


def publicados(cliente: httpx.Client, desde: date, hoy: date) -> dict[date, str]:
    """Día → dirección de su PDF, sin bajar ninguno."""
    lista, de = _pide(cliente, GMML.lista).decode("utf-8", errors="replace"), {}
    for pagina in _paginas(lista, desde, hoy):
        de |= _reportes(_pide(cliente, f"https://www.gob.pe{pagina}").decode("utf-8", errors="replace"), desde, hoy)
    if not de:
        raise FuenteCaida("no hay reportes del Gran Mercado de esos días", f"del {desde} al {hoy}")
    return de


def marca_boletin(cliente: httpx.Client, desde: date, hoy: date) -> str:
    """Cambia cuando sale un reporte más, cuando reemplazan uno y al día siguiente del último, que es cuando ``lee_boletin`` cuenta lo de ese día: el del viernes vale desde el
    sábado, y el que sigue sale el lunes."""
    de = publicados(cliente, desde - datos_diario.MARGEN, hoy)
    return f"{len(de)} reportes, sirven hasta el {min(max(de), hoy - timedelta(days=1))}, {hashlib.sha256(repr(sorted(de.items())).encode()).hexdigest()[:8]}"


def boletines(cliente: httpx.Client, desde: date, hoy: date, pausa: float = 1.0) -> dict[date, list[datos_boletin.Renglon]]:
    """Un PDF por día hábil, de unos 600 KB: se piden solo los días que hacen falta."""
    salen = {}
    for dia, url in sorted(publicados(cliente, desde, hoy).items()):
        salen[dia] = datos_boletin.renglones(pdf_text(_pide(cliente, url)), dia)
        time.sleep(pausa)
    return salen


def lee_boletin(cliente: httpx.Client, desde: date, hoy: date, avisa: Callable[[str], None] = print) -> dict[str, Iterator[Fila]]:
    """Lo mismo que ``cadenas_datos.lee_siea``, menos el origen, las ciudades y lo que entra por otro mercado. Con las mismas cifras, desde ``desde`` y sin hoy."""
    fijo = datos_diario.de_json(json.loads(gzip.decompress(FIJO.read_bytes())))
    leidos = boletines(cliente, desde - datos_diario.MARGEN, hoy)
    if nuevas := datos_boletin.desconocidas(leidos, fijo):
        avisa(f"Aviso: el reporte del Gran Mercado trae variedades que la historia no conoce y no entran: {', '.join(nuevas)}")
    return {a: (f for f in filas if f.fecha >= desde) for a, filas in datos_boletin.series(leidos, fijo, hoy).items()}


# --- ¿Siguen diciendo lo mismo? ---------------------------------------------------------------------------------------------

def _iguales(archivo: str, respaldo: Mapping[Clave, float], historia: Filas) -> tuple[int, list[str]]:
    """(cuántas cifras dan las dos, las que no se parecen)."""
    parte, piso = CERCA[archivo]
    juntas = sorted(respaldo.keys() & historia.keys(), key=lambda k: (k.fecha, k.serie))
    lejos = [k for k in juntas if abs(respaldo[k] - historia[k].valor) > max(piso, parte * historia[k].valor)]
    return len(juntas), [f"{k.serie} del {k.fecha}: {respaldo[k]:.2f} y era {historia[k].valor:.2f}" for k in lejos]


def compara(archivo: str, respaldo: Mapping[Clave, float], historia: Filas) -> tuple[bool, str]:
    """(si sirve, qué se vio)."""
    comunes, lejos = _iguales(archivo, respaldo, historia)
    if comunes < COMUNES:
        return False, f"{archivo}: solo {comunes} cifras en común; con menos de {COMUNES} no se sabe si el respaldo sirve"
    dicho = f"{archivo}: {comunes - len(lejos)} de {comunes} cifras iguales" + (f". No se parecen, por ejemplo: {'; '.join(lejos[:3])}" if lejos else "")
    return len(lejos) <= (1 - BASTA) * comunes, dicho


def revisa(cliente: httpx.Client, datos: Path, desde: date, hoy: date) -> Iterator[tuple[bool, str]]:
    def una(archivos: tuple[str, ...], trae: Callable[[], Mapping[str, Mapping[Clave, float]]]) -> Iterator[tuple[bool, str]]:
        try:
            respaldo = trae()
            yield from (compara(a, respaldo[a], lee(datos / f"{a}.csv.gz")) for a in archivos)
        except (FuenteCaida, FuenteCambio, httpx.HTTPError, OSError) as e:
            yield False, f"{', '.join(archivos)}: {e}. {getattr(e, 'tecnico', '')}".strip(" .")

    def mercado() -> dict[str, dict[Clave, float]]:
        return {a: {Clave(f.serie, f.lugar, str(f.fecha)): f.valor for f in filas} for a, filas in lee_boletin(cliente, desde, hoy).items()}

    def indice() -> dict[str, dict[Clave, float]]:
        return {"bcrp-ipc": {k: d.valor for k, d in lee_ipc(cliente).items()}}
    yield from una(("siea-ingreso", datos_boletin.PRECIO), mercado)
    yield from una((inflacion.ARCHIVO.removesuffix(".csv.gz"),), indice)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--datos", type=Path, required=True, help="la carpeta con las series de la primera fuente")
    p.add_argument("--dias", type=int, default=14, help="cuántos días hacia atrás se comparan")
    a, hoy = p.parse_args(argv), datetime.now(LIMA).date()
    with httpx.Client(timeout=90, headers={"User-Agent": UA}, follow_redirects=True) as cliente:
        vistos = list(revisa(cliente, a.datos, hoy - timedelta(days=a.dias), hoy))
    for sirve, dicho in vistos:
        print(dicho if sirve else f"::warning::Respaldo: {dicho}", flush=True)
    return 0 if all(sirve for sirve, _ in vistos) else 1


if __name__ == "__main__":
    sys.exit(main())
