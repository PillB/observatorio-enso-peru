"""Arma la lista de lugares que se puede buscar en el mapa de tormentas, a partir de OpenStreetMap.

    python -m tools.lugares_osm photon-dump-peru-1.0-latest.jsonl.zst    # escribe public/assets/tablero/lugares/NN.json

El archivo sale de https://download1.graphhopper.com/public/south-america/peru/ (unos 67 MB, se renueva cada semana) y
necesita ``pip install zstandard``. Se vuelve a correr a mano cuando haga falta: los lugares cambian poco.

**Por qué una lista propia y no preguntar a un servidor.** El de búsqueda de OpenStreetMap no admite autocompletar, y
preguntarle a cualquiera le contaría qué lugares le importan a cada persona. Con la lista en el sitio, la búsqueda ocurre
en el navegador. Lo que cuesta: envejece hasta que se vuelve a armar, y solo trae lo que alguien dibujó en el mapa.

**Licencia.** © colaboradores de OpenStreetMap, ODbL 1.0. Lo que sale es una base derivada y queda bajo la misma licencia;
el archivo la lleva escrita y la página la nombra junto al buscador.

**Personas.** De cada lugar se copian el nombre, el tipo, el distrito y las coordenadas, sin su teléfono, correo ni dirección.
Tampoco entra un lugar cuyo nombre trae un teléfono o un correo, el que parece la casa de alguien ni un refugio de mujeres,
que en el registro oficial es reservado (Ley 30364, art. 29). Se reconocen por palabras: puede escaparse alguno.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Iterable, Optional

from enso.geopoly import department_at

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "public" / "assets" / "tablero" / "lugares"
LICENCIA = ("© colaboradores de OpenStreetMap (https://www.openstreetmap.org/copyright). "
            "Base derivada, ODbL 1.0: https://opendatacommons.org/licenses/odbl/1-0/")
#: Nueve cifras que empiezan en 9 (celular) o siete a nueve precedidas de «Tel», «Cel», «Fono» o «WhatsApp»; y un correo.
CONTACTO = re.compile(r"(?<!\d)(?:\+?51[ -]?)?9\d{2}[ .-]?\d{3}[ .-]?\d{3}(?!\d)|\b(?:tel|cel|fono|whats)\w*\W*(?:\d[ .-]?){6,}|\S+@\S+\.\w{2,}", re.I)
REFUGIO = re.compile(r"\b(?:refugio|casa de acogida|hogar de acogida|hogar de refugio)\b.*\b(?:mujer|mujeres|v[ií]ctimas?)\b", re.I)
#: En un edificio sin otro tipo. «Casa de las Novias», «Residencial Doña Laura» o «Facultad de Ing. Civil» sí entran.
CASA = re.compile(r"^(?:vivienda|domicilio|mi casa|familia|flia|sra?|srta|(?:don|doña) \w+$)\b"
                  r"|^casa (?:de )?(?:la )?(?:familia|flia|sra?|don|doña|mi|mis|t[ií][ao]|mam[aá]|pap[aá]|abuel\w+)\b", re.I)
#: Qué se incluye de cada clave de OSM: el nombre en español de los valores que lo tienen y el que se usa para el resto
#: (``None``: el resto no entra).
TIPOS: dict[str, tuple[Optional[str], dict[str, str]]] = {
    "amenity": (None, {
        "school": "colegio", "kindergarten": "inicial", "college": "instituto", "university": "universidad", "bank": "banco",
        "atm": "cajero", "bureau_de_change": "casa de cambio", "money_transfer": "envío de dinero", "restaurant": "restaurante",
        "fast_food": "comida rápida", "cafe": "café", "bar": "bar", "pharmacy": "farmacia", "clinic": "clínica",
        "hospital": "hospital", "doctors": "centro de salud", "dentist": "dentista", "veterinary": "veterinaria",
        "fuel": "grifo", "marketplace": "mercado", "police": "comisaría", "fire_station": "bomberos", "townhall": "municipalidad",
        "courthouse": "juzgado", "post_office": "correo", "bus_station": "terminal", "car_wash": "lavado de autos",
        "place_of_worship": "iglesia", "community_centre": "local comunal", "social_facility": "servicio social",
        "library": "biblioteca", "theatre": "teatro", "cinema": "cine", "ferry_terminal": "embarcadero", "prison": "penal"}),
    "shop": ("tienda", {"supermarket": "supermercado", "mall": "centro comercial", "car_repair": "taller", "hardware": "ferretería",
                        "bakery": "panadería", "convenience": "bodega", "wholesale": "mayorista"}),
    "office": ("oficina", {"company": "empresa", "government": "oficina pública", "financial": "financiera", "insurance": "seguros",
                           "ngo": "ONG", "telecommunication": "telecomunicaciones"}),
    "tourism": (None, {"hotel": "hotel", "hostel": "hospedaje", "guest_house": "hospedaje", "museum": "museo"}),
    "craft": ("taller", {}), "healthcare": ("salud", {}), "club": ("club", {}),
    "building": (None, {"yes": "edificio", "commercial": "edificio", "industrial": "industria", "warehouse": "almacén",
                        "office": "edificio", "retail": "edificio", "hospital": "hospital"}),
    "landuse": (None, {"industrial": "zona industrial", "commercial": "zona comercial", "retail": "zona comercial", "port": "puerto"}),
    "man_made": (None, {"works": "planta", "wastewater_plant": "planta de tratamiento", "water_works": "planta de agua", "pier": "muelle"}),
    "aeroway": (None, {"aerodrome": "aeropuerto"}), "railway": (None, {"station": "estación"}),
    "place": (None, {"city": "ciudad", "town": "ciudad", "village": "pueblo", "hamlet": "caserío", "suburb": "urbanización",
                     "quarter": "urbanización", "neighbourhood": "urbanización"}),
}

Lugar = tuple[str, str, str, float, float]


def tipo(clave: str, valor: str) -> Optional[str]:
    resto, conocidos = TIPOS.get(clave, (None, {}))
    return conocidos.get(valor, resto)


def lugar(x: dict) -> Optional[Lugar]:
    """Nombre, tipo, distrito, latitud y longitud; ``None`` si no tiene nombre o no es de los que se buscan."""
    que, nombre = tipo(x.get("osm_key", ""), x.get("osm_value", "")), _limpio((x.get("name") or {}).get("name") or "")
    if que is None or not nombre or es_de_alguien(nombre, que):
        return None
    a, (lon, lat) = x.get("address") or {}, x["centroid"]
    distrito = str(a.get("city") or a.get("county") or a.get("state") or "")
    return (nombre, que, _limpio(distrito.removeprefix("Distrito de ").removeprefix("Provincia de ")), float(lat), float(lon))


def _limpio(texto: str) -> str:
    """Sin tabuladores ni saltos, que separan campos y filas, ni otros caracteres de control; los nombres kilométricos se cortan."""
    return " ".join("".join(" " if unicodedata.category(c) in ("Cc", "Cf") else c for c in str(texto)).split())[:80].strip()


def es_de_alguien(nombre: str, que: str) -> bool:
    """Si el nombre lleva un teléfono o un correo, o parece la casa de una persona o un refugio de mujeres."""
    return bool(CONTACTO.search(nombre) or REFUGIO.search(nombre) or (que == "edificio" and CASA.search(nombre)))


def leer(lineas: Iterable[str]) -> tuple[str, list[Lugar]]:
    """La fecha de los datos y los lugares. Falla si el archivo no es el volcado que se espera."""
    fecha, salen = None, []
    for linea in lineas:
        d = json.loads(linea)
        if d["type"] == "NominatimDumpFile":
            fecha = d["content"]["data_timestamp"][:10]
        elif d["type"] == "Place":
            salen += [x for x in map(lugar, d["content"]) if x]
    if fecha is None or not salen:
        raise ValueError(f"no parece un volcado de Photon: fecha {fecha}, {len(salen)} lugares")
    return fecha, salen


def por_departamento(lugares: list[Lugar]) -> dict[str, list[Lugar]]:
    """El departamento sale del punto y no del texto: OSM escribe provincias donde va el departamento."""
    salen: dict[str, list[Lugar]] = {}
    for x in lugares:
        codigo = department_at(x[3], x[4])
        if codigo:
            salen.setdefault(codigo, []).append(x)
    return salen


def archivo(fecha: str, lugares: list[Lugar]) -> str:
    """Tipos y distritos una sola vez; cada lugar es una fila «nombre, tipo, distrito, lat, lon» (diezmilésimas de grado)."""
    unicos = sorted({(n, t, d, round(lat * 1e4), round(lon * 1e4)) for n, t, d, lat, lon in lugares})
    tipos, distritos = (sorted({x[i] for x in unicos}) for i in (1, 2))
    numero_tipo, numero_distrito = ({v: k for k, v in enumerate(lista)} for lista in (tipos, distritos))
    filas = "\n".join(f"{n}\t{numero_tipo[t]}\t{numero_distrito[d]}\t{lat}\t{lon}" for n, t, d, lat, lon in unicos)
    doc = {"schema": "lugares-osm/1", "licencia": LICENCIA, "fecha": fecha, "tipos": tipos, "distritos": distritos, "lugares": filas}
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n"


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("volcado", type=Path)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    import zstandard

    with a.volcado.open("rb") as f:
        fecha, lugares = leer(io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8"))
    grupos = por_departamento(lugares)
    if len(grupos) != 25:
        raise SystemExit(f"se esperaban lugares en los 25 departamentos y hay en {len(grupos)}: {sorted(grupos)}")
    a.salida.mkdir(parents=True, exist_ok=True)
    for codigo, suyos in sorted(grupos.items()):
        (a.salida / f"{codigo}.json").write_text(archivo(fecha, suyos), encoding="utf-8")
    cuenta = Counter(x[1] for x in lugares)
    print(f"{fecha}: {sum(map(len, grupos.values()))} lugares de {len(lugares)} caen en el Perú; {cuenta.most_common(8)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
