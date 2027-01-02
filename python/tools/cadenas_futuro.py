"""¿«Ruta de los alimentos» se sigue poniendo al día dentro de un año? Corre la ronda de verdad con el calendario adelantado, sin red.

    cd python && python -m tools.cadenas_futuro --rama /tmp/cadenas --sale /tmp/futuro --fechas 2027-03-01,2027-08-16,2028-02-01

``--rama`` es una rama ``data-cadenas`` ya llena: se copia y no se toca. Lo que vendría después se inventa: cada día repite el de 364 días antes, que cae el mismo día de la
semana, y cada mes, el del año anterior. No pronostica nada. Encuentra lo que una ronda de hoy no puede mostrar: el programa que se detiene en un mes que no ha vivido, el lugar
que deja de contar, la parte que caduca y se lleva la página.

Deja un documento por fecha, que la pantalla abre igual que el de hoy. Termina con 1 si en alguna fecha algo falló o el documento se quedó atrás, y dice qué. Con ``--sella`` también
firma y sella cada semana, unos diez minutos por fecha; sin eso, el sello va en blanco.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from functools import partial
from pathlib import Path
from typing import Callable, Iterable

import httpx

from enso.cadenas import datos_riego, pronostico_canasta_sello, pronostico_sello, refresco, ronda
from enso.cadenas.refresco import Clave, Dato, Filas
from enso.nombre import UA
from enso.tablero.alimentos_refresco import Fuente

from . import cadenas_refresca

UN_ANO, UNA_SEMANA, UN_DIA = timedelta(days=364), timedelta(days=7), timedelta(days=1)
#: Lo más tarde que llega un día inventado. Lo que se leyó de una vez, años después, dice que se publicó ese día.
TARDE = 10
#: Hasta cuántos días atrás puede quedar el documento: un lunes todavía cuenta hasta el domingo de la semana anterior.
ATRAS = 9
FECHA = re.compile(r"\d{4}-\d\d-\d\d")
D = date.fromisoformat
Reales = Callable[[Path, date], ronda.Piezas]


# --- Lo que vendría -----------------------------------------------------------------------------------------------------------

Del_dia = dict[date, list[tuple[str, str, float, int]]]


def por_dia(filas: Filas, fin: date) -> dict[date, list[tuple]]:
    """día → (serie, lugar, fecha, valor, publicado): lo que ya pasó y, hasta ``fin``, lo de 364 días antes."""
    de: Del_dia = defaultdict(list)
    for k, d in filas.items():
        de[D(k.fecha)].append((k.serie, k.lugar, d.valor, (D(d.publicado) - D(k.fecha)).days))
    empezo = {x[:2]: dia for dia in sorted(de, reverse=True) for x in de[dia]}
    for dia in _dias(max(de) + UN_DIA, fin):
        if vienen := _vienen(de, empezo, dia):
            de[dia] = vienen
    return {dia: [(s, lugar, dia, v, dia + timedelta(days=demora)) for s, lugar, v, demora in x] for dia, x in de.items()}


def _vienen(de: Del_dia, empezo: dict[tuple[str, str], date], dia: date) -> list[tuple]:
    """Lo que se empezó a leer hace menos de un año repite su última semana."""
    hace_un_ano, nuevas = de.get(dia - UN_ANO, []), (x for x in de.get(dia - UNA_SEMANA, []) if empezo[x[:2]] > dia - UN_ANO)
    return [(s, lugar, v, min(demora, TARDE)) for s, lugar, v, demora in (*hace_un_ano, *nuevas)]


def _dias(desde: date, hasta: date) -> Iterable[date]:
    return (desde + UN_DIA * i for i in range((hasta - desde).days + 1))


def por_mes(filas: Filas, fin: date) -> Filas:
    """Lo mismo para lo que sale una vez al mes: el del año anterior, con la misma demora."""
    sale = dict(filas)
    for k, d in sorted(filas.items(), key=lambda x: x[0].fecha):
        fecha, demora = D(k.fecha), D(d.publicado) - D(k.fecha)
        for ano in range(fecha.year + 1, fin.year + 1):
            otra = fecha.replace(year=ano)
            sale.setdefault(Clave(k.serie, k.lugar, str(otra)), Dato(d.valor, str(otra + demora)))
    return sale


def movida(parte: dict, hoy: date) -> dict:
    """Lo que llega hecho, como los cortes de vías: el mismo reporte con fecha de ayer. Una serie no se mueve: sigue, con su último valor.

    Lo que no es de cada día, como un comunicado del ENFEN o un informe del INEI, se queda como está: nadie ha publicado otro, y así se ve si caduca a tiempo."""
    if "nodos" not in parte:
        return parte
    ayer, era = hoy - UN_DIA, max(D(n["hoy"]["fecha"]) for n in parte["nodos"])
    sale = json.loads(FECHA.sub(lambda x: str(D(x[0]) + (ayer - era)), json.dumps(parte)))
    for n, antes in zip(sale["nodos"], parte["nodos"], strict=True):
        if serie := antes.get("serie"):
            n["serie"] = [*serie, *([str(dia), serie[-1][1]] for dia in _dias(era + UN_DIA, ayer))]
    return sale


def guardado(origen: Path, archivo: str) -> Filas:
    """Como lo lee la ronda: lo que viene con el código y, encima, lo de la rama. El canal puede no estar en la rama: su fuente no siempre contesta."""
    fijo = cadenas_refresca.FIJOS / f"{archivo}.csv.gz"
    return (refresco.lee(fijo) if fijo.exists() else {}) | ronda.historia(origen, archivo)


def entera(origen: Path, archivo: str, fin: date) -> Filas:
    """El canal se mide cada día; las demás que se bajan enteras, cada mes."""
    filas = guardado(origen, archivo)
    if archivo != datos_riego.ARCHIVO:
        return por_mes(filas, fin)
    return {Clave(s, lugar, str(dia)): Dato(v, str(sale)) for suyas in por_dia(filas, fin).values() for s, lugar, dia, v, sale in suyas}


# --- Las mismas piezas, con fuentes inventadas ----------------------------------------------------------------------------------

class Mundo:
    """Lo que cada fuente habría publicado hasta la última fecha. Se arma una vez: son millones de filas."""

    def __init__(self, origen: Path, archivos: Iterable[str], fin: date):
        self.origen = origen
        self.dias = {a: por_dia(ronda.historia(origen, a), fin) for a in archivos}
        self.meses = {i: entera(origen, i, fin) for i in ronda.ENTERAS}

    def _de_dias(self, f: ronda.DeDias, hoy: date) -> ronda.DeDias:
        def lee(desde: date, hasta: date) -> dict[str, list[tuple]]:
            return {a: [x for dia, suyas in self.dias[a].items() if desde <= dia < hasta for x in suyas if x[4] <= hasta] for a in f.archivos}
        return f._replace(marca=lambda: str(hoy), lee=lee)

    def _otra(self, f: Fuente, hoy: date) -> Fuente:
        def lee() -> dict:
            if f.id in self.meses:
                return {"filas": {k: d for k, d in self.meses[f.id].items() if d.publicado <= str(hoy)}}
            return movida(json.loads((self.origen / "partes" / f"{f.id}.json").read_text(encoding="utf-8")), hoy)
        return f._replace(marca=lambda: str(hoy), lee=lee)

    def piezas(self, p: ronda.Piezas, hoy: date, sella: bool) -> ronda.Piezas:
        p = p._replace(de_dias=[self._de_dias(f, hoy) for f in p.de_dias], otras=[self._otra(f, hoy) for f in p.otras], reemplazo=None)
        if sella:  # con la hora de esa fecha: un sello no acepta una semana que no ha empezado
            return p._replace(sella=partial(pronostico_sello.en_la_rama, ahora=a_las_diez(hoy)), sella_canasta=partial(pronostico_canasta_sello.en_la_rama, ahora=a_las_diez(hoy)))
        return p._replace(firma=lambda datos, rama, lunes: None, sella=_en_blanco("sellos"), sella_canasta=_en_blanco(pronostico_canasta_sello.SELLOS))


def a_las_diez(hoy: date) -> datetime:
    """De la mañana, en Lima."""
    return datetime(hoy.year, hoy.month, hoy.day, 15, tzinfo=UTC)


def _en_blanco(sellos: str) -> Callable[[Path, Path, date], None]:
    def sella(_datos: Path, rama: Path, lunes: date) -> None:
        (rama / sellos).mkdir(exist_ok=True)
        (rama / sellos / f"{lunes}.json").write_text("{}", encoding="utf-8")
    return sella


# --- Las rondas ---------------------------------------------------------------------------------------------------------------

def _mal(estado: dict, hasta: str, hoy: date) -> list[str]:
    fallas = [f"{x['nombre']}: {x['falla']['detalle']}" for x in estado["fuentes"] if x["falla"]]
    return fallas + ([f"el documento se quedó en el {hasta}"] if (hoy - D(hasta)).days > ATRAS else [])


def corre(origen: Path, sale: Path, fechas: list[date], reales: Reales, sella: bool = False) -> dict[date, list[str]]:
    """Qué salió mal en cada fecha. Cada ronda sigue de la anterior, como en la rama de verdad."""
    rama, fechas = sale / "rama", sorted(fechas)
    shutil.copytree(origen, rama)
    mundo, mal = Mundo(origen, {a for f in reales(rama, fechas[0]).de_dias for a in f.archivos}, fechas[-1]), {}
    for hoy in fechas:
        estado = ronda.corre(rama, mundo.piezas(reales(rama, hoy), hoy, sella), a_las_diez(hoy))
        shutil.copyfile(rama / "cadenas.json", sale / f"{hoy}.json")
        mal[hoy] = _mal(estado, json.loads((rama / "cadenas.json").read_text(encoding="utf-8"))["datosHasta"], hoy)
        print(f"{hoy}: {'; '.join(mal[hoy]) or 'al día'}", flush=True)
    return mal


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--rama", type=Path, required=True, help="una rama data-cadenas ya llena; no se toca")
    p.add_argument("--sale", type=Path, required=True, help="carpeta nueva, para la rama adelantada y un documento por fecha")
    p.add_argument("--fechas", type=lambda x: [*map(D, x.split(","))], required=True, help="AAAA-MM-DD, separadas por comas")
    p.add_argument("--sella", action="store_true", help="firma y sella cada semana de verdad")
    a = p.parse_args(argv)
    with httpx.Client(transport=httpx.MockTransport(_sin_red), headers={"User-Agent": UA}) as cliente:
        mal = corre(a.rama, a.sale, a.fechas, lambda rama, hoy: cadenas_refresca.piezas(cliente, rama, hoy), a.sella)
    return 1 if any(mal.values()) else 0


def _sin_red(pide: httpx.Request) -> httpx.Response:
    raise AssertionError(f"aquí nada sale a la red, y se pidió {pide.url}")


if __name__ == "__main__":
    sys.exit(main())
