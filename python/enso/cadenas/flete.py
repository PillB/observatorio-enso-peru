"""E6: cuánto pone el diésel en el costo de traer un kilo de comida a Lima, y cuánto más cuando hay que dar la vuelta. ``docs/tablero/cadenas/flete.md``.

Es una cuenta y no un efecto medido: kilómetros de la ruta, galones por kilómetro, toneladas por camión y precio del galón. Dice el **costo**, no el precio: cuánto de
ese costo paga quien compra y cuánto quien siembra no se sabe. Cada cifra sale como un rango, del caso más barato al más caro.

Uso, desde ``python/``: ``python -m enso.cadenas.flete DATOS DIESEL.json SALIDA.json``. ``DIESEL.json``: la parte ``diesel`` del documento de la pantalla.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, Mapping, NamedTuple, Sequence

#: Kilómetros por galón de un tracto con semirremolque, ida y vuelta: el peor y el mejor promedio por ruta (Lima-Huancayo y Lima-Arequipa, agosto y noviembre de 2022) de una
#: flota de 18 (Acuña, Universidad César Vallejo). Toneladas: la configuración T3S3 del MTC (DS 020-2021, anexo III).
RINDE, CARGA = (5.75, 8.71), 30
#: Lo que se carga a la comida del viaje de regreso: nada si el camión vuelve con otra carga; entero si vuelve vacío.
REGRESO = (0, 1)
#: La empresa formal recupera el IGV del diésel; la que no, no.
IGV = 1.18
FUENTE = {"cita": "MTC, valores referenciales de transporte de carga, DS 020-2021-MTC y DS 022-2025-MTC", "url": "https://busquedas.elperuano.pe/dispositivo/NL/1962212-2"}
#: Firma la cuenta, no cada cifra: cambian con el diésel del día. Si cambia un supuesto de arriba, se firma otra vez.
FIRMA = "Validación, 1 de enero de 2027: la cuenta repetida a mano"
DOCUMENTO = "docs/tablero/cadenas/flete.md"
NOMBRES = {"papa": "papa", "cebolla": "cebolla", "limon": "limón", "tomate": "tomate", "zanahoria": "zanahoria"}
SEMANAS = 52
#: (día, soles por galón).
Dia = tuple[str, float]


class Entre(NamedTuple):
    """Del caso más barato al más caro."""

    menos: float
    mas: float

    def por(self, x: float) -> "Entre":
        return Entre(self.menos * x, self.mas * x)


def galones(km: float) -> Entre:
    """Galones por tonelada traída."""
    return Entre(km * (1 + REGRESO[0]) / RINDE[1] / CARGA, km * (1 + REGRESO[1]) / RINDE[0] / CARGA)


def centimos(km: float, diesel: float) -> Entre:
    """Céntimos de diésel por kilo traído. Un sol por tonelada es un décimo de céntimo por kilo."""
    g = galones(km)
    return Entre(g.menos * diesel / IGV / 10, g.mas * diesel / 10)


class Ruta(NamedTuple):
    km: float
    cruza: frozenset[str]


def rutas(archivo: Path) -> dict[tuple[str, int], Ruta]:
    """(provincia, 1 la ruta usual o 2 la otra) → kilómetros hasta Santa Anita y provincias que cruza."""
    pasos: dict[tuple[str, int], list[tuple[float, str]]] = defaultdict(list)
    with open(archivo, encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            pasos[x["origen"], int(x["ruta"])].append((float(x["km"]), x["provincia"]))
    return {cual: Ruta(sum(km for km, _ in de), frozenset(p for _, p in de)) for cual, de in pasos.items()}


def mandan(ruta: Path, alimentos: Iterable[str], hasta: date) -> dict[str, dict[str, float]]:
    """Alimento → provincia → qué parte mandó en las 52 semanas que terminan el domingo ``hasta``."""
    pide, desde, toneladas = {f"origen.{a}": a for a in alimentos}, (hasta - timedelta(days=7 * SEMANAS)).isoformat(), {a: defaultdict(float) for a in alimentos}
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if x["serie"] in pide and len(x["lugar"]) == 4 and desde < x["fecha"] <= hasta.isoformat():
                toneladas[pide[x["serie"]]][x["lugar"]] += float(x["valor"])
    return {a: {p: v / sum(de.values()) for p, v in de.items()} for a, de in toneladas.items()}


def recorre(partes: Mapping[str, float], hay: Mapping[tuple[str, int], Ruta]) -> float:
    """Kilómetros que hace en promedio un kilo. Un origen sin ruta detiene la cuenta: contarlo como cero la achicaría sin decirlo."""
    if sin := sorted(p for p in partes if (p, 1) not in hay):
        raise ValueError(f"rutas-a-lima.csv no trae la ruta de {', '.join(sin)}")
    return sum(parte * hay[p, 1].km for p, parte in partes.items())


# --- Cuando hay que dar la vuelta --------------------------------------------------------------------------------------------

class Vuelta(NamedTuple):
    """El combustible de un viaje contra el de antes: por la vía larga, con el diésel de hoy, y las dos cosas. En %. No depende de cuánto rinde el camión."""

    via: float
    diesel: float
    juntos: float

    def extra(self) -> float:
        """Lo que pesan juntos de más sobre la suma: cada kilómetro de la vuelta también se paga al precio nuevo."""
        return self.juntos - self.via - self.diesel


def vuelta(km: float, km_larga: float, antes: float, hoy: float) -> Vuelta:
    via, diesel = km_larga / km, hoy / antes
    return Vuelta(100 * (via - 1), 100 * (diesel - 1), 100 * (via * diesel - 1))


# --- Lo que se entrega -------------------------------------------------------------------------------------------------------

def _afuera(x: Entre) -> list[float]:
    """Con un decimal y hacia afuera: el rango redondeado nunca dice menos de lo que no se sabe."""
    return [math.floor(round(10 * x.menos, 6)) / 10, math.ceil(round(10 * x.mas, 6)) / 10]


def _dice(x: float) -> str:
    return f"{x:.1f}".replace(".", ",").removesuffix(",0")


def enlace(alimento: str, km: float, diesel: float) -> dict:
    menos, mas = _afuera(centimos(km, diesel).por(0.1))
    return {"id": f"diesel>precio-{alimento}", "de": "diesel", "a": f"precio-{alimento}", "signo": 1, "evidencia": "cuenta", "firma": FIRMA, "rezago": {"dias": 0},
            "frase": f"Con un camión de {CARGA} toneladas, un diésel 10 % más caro agrega entre {_dice(menos)} y {_dice(mas)} céntimos al costo de traer un kilo de {NOMBRES[alimento]}",
            "nota": "Es una cuenta del costo, no del precio", "centimos": {"por10": [menos, mas], "hoy": _afuera(centimos(km, diesel))}, "km": round(km), "fuente": FUENTE, "documento": DOCUMENTO}


def da_la_vuelta(p: str, hay: Mapping[tuple[str, int], Ruta]) -> bool:
    """Tiene otra ruta, más larga y por otras provincias. Una por las mismas provincias son caminos chicos: nadie comprobó que pase un camión."""
    return (p, 2) in hay and hay[p, 2].km > hay[p, 1].km and bool(hay[p, 2].cruza - hay[p, 1].cruza)


def agrega(km: float, km_larga: float, antes: float, hoy: float) -> dict[str, Entre]:
    """Céntimos por kilo que pone cada cosa sobre el viaje de antes, con el mismo camión en los dos: el que gasta poco y vuelve cargado, y el que gasta mucho y vuelve vacío."""
    era = centimos(km, antes)
    def mas(otro: Entre) -> Entre:
        return Entre(*sorted((otro.menos - era.menos, otro.mas - era.mas)))
    return {"via": mas(centimos(km_larga, antes)), "diesel": mas(centimos(km, hoy)), "juntos": mas(centimos(km_larga, hoy))}


def _viaje(p: str, hay: Mapping[tuple[str, int], Ruta], antes: Dia, hoy: Dia) -> dict:
    km, larga = hay[p, 1].km, hay[p, 2].km
    pct = {k: round(x) for k, x in vuelta(km, larga, antes[1], hoy[1])._asdict().items()}
    return {"lugar": p, "km": round(km), "kmLarga": round(larga), **{k: {"fecha": fecha, "valor": valor} for k, (fecha, valor) in (("antes", antes), ("hoy", hoy))},
            "pct": {**pct, "extra": Vuelta(**pct).extra()}, "centimos": {k: _afuera(x) for k, x in agrega(km, larga, antes[1], hoy[1]).items()}}


def viajes(mandan_algo: Iterable[str], hay: Mapping[tuple[str, int], Ruta], antes: Dia, hoy: Dia) -> list[dict]:
    """El combustible de un viaje dando la vuelta, de cada origen que puede darla. Cuál tiene hoy su vía cortada lo sabe el documento (``documento.con_partes``)."""
    return [_viaje(p, hay, antes, hoy) for p in sorted(set(mandan_algo)) if da_la_vuelta(p, hay)]


def hace_un_anio(serie: Sequence[Sequence]) -> Dia:
    """El precio de hace 52 semanas o, si la serie es más corta, el primero que hay."""
    con = [(d, v) for d, v in serie if v is not None]
    desde = (date.fromisoformat(con[-1][0]) - timedelta(days=7 * SEMANAS)).isoformat()
    return next((d, v) for d, v in con if d >= desde)


def arma(datos: Path, diesel: dict) -> dict:
    hoy, antes = (diesel["hoy"]["fecha"], diesel["hoy"]["valor"]), hace_un_anio(diesel["serie"])
    fecha, hay = date.fromisoformat(diesel["hoy"]["fecha"]), rutas(datos / "rutas-a-lima.csv")
    partes = mandan(datos / "siea-origen.csv.gz", NOMBRES, fecha - timedelta(days=fecha.isoweekday() % 7))
    return {"enlaces": [enlace(a, recorre(partes[a], hay), hoy[1]) for a in NOMBRES], "viajes": viajes((p for x in partes.values() for p in x), hay, antes, hoy)}


def del_dia(datos: Path, parte: Path) -> tuple[dict, str]:
    """Lo que va en ``partes/flete.json`` y de qué día es el precio del diésel. ``parte``: ``partes/diesel.json``, que lee OSINERGMIN."""
    hay = {n["id"]: n for n in json.loads(parte.read_text(encoding="utf-8")).get("nodos", [])}
    if "diesel" not in hay:
        raise ValueError(f"{parte.name} no trae el precio del diésel")
    return arma(datos, hay["diesel"]), hay["diesel"]["hoy"]["fecha"]


def main(argv: Sequence[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    datos, parte, salida = (Path(x) for x in argv)
    doc, _ = del_dia(datos, parte)
    salida.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(*(e["frase"] for e in doc["enlaces"]), *doc["viajes"], sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
