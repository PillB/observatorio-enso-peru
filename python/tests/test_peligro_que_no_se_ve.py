"""Un peligro que la fuente da y la página calla: un departamento que falta en el texto de un aviso, un distrito que no se reconoce por
cómo lo escribe el SENAMHI y una lista cortada por un tope (30-12-2026)."""

from __future__ import annotations

import csv

from conftest import FIX

from enso import hazardparse as H
from enso import sourcefeed
from enso.geo import gazetteer
from enso.tablero import ext_senamhi

#: La zona de nivel 4 del SENAMHI para las 24 horas desde el 30-12-2026 a las 12:00, como la guardó el sitio a las 16:25.
ZONA = FIX.parent / "alertas-mapa" / "senamhi-lluvia-24h-rojo-2026-12-30.json"
CAPA = "https://geosinpad.indeci.gob.pe/arcgis/rest/services/SENAMHI/MapServer/0/query?f=geojson"
#: Cada distrito como lo escribe el INDECI, con su código: la grafía que usan las capas del SENAMHI.
OFICIALES = list(csv.DictReader((FIX.parent.parent / "geo" / "indeci-distritos.csv").open(encoding="utf-8")))


def test_el_aviso_rojo_nombra_todos_los_departamentos_que_alcanza():
    """Piura, Tumbes, Lambayeque y Cajamarca, y también La Libertad: medido aparte, punto por punto con los límites del INEI, la zona cubre
    el 78 % de Sayapullo y más del 20 % de Huaranchal y de Usquil. El texto no la nombraba, y es el rojo."""
    [aviso] = H.parse(ZONA.read_bytes(), CAPA, "arcgis").items
    assert aviso["ubigeo"][0] == "20" and set(aviso["ubigeo"]) == {"20", "24", "14", "06", "13"}
    assert "La Libertad" in aviso["title"] and "La Libertad" in aviso["summary"] and "La Libertad" in aviso["geo"][0]


def test_una_astilla_en_el_borde_no_nombra_a_un_departamento():
    """Un cuadrado dentro de Loreto con una punta de 0,01° sobre Ucayali: no cubre el 5 % de ningún distrito de allí."""
    cuadro = {"type": "Polygon", "coordinates": [[[-75.0, -4.0], [-74.0, -4.0], [-74.0, -5.0], [-74.5, -5.0], [-74.505, -7.6], [-74.51, -5.0], [-75.0, -5.0], [-75.0, -4.0]]]}
    assert H._drawn_departments({"16": 1.0, "25": 0.01}, [cuadro]) == ["16"]


def _codigos(fila: dict) -> tuple:
    """Los dos lectores de las capas del SENAMHI: el del Tablero y el del sitio."""
    dep, prov, dist = fila["departamento"], fila["provincia"], fila["distrito"]
    return ext_senamhi._codigo_quebradas(fila["ubigeo"][:2], prov, dist), gazetteer().from_admin(H._proper(dist), H._proper(prov), H._dep_name(dep))


def test_cada_grafia_oficial_de_un_distrito_llega_a_su_codigo():
    """«QUISQUI (KICHKI)» en el Tablero y «SANTA CRUZ DE TOLED» en el sitio se quedaban sin código: contaban en el total, y el mapa los
    pintaba como si no tuvieran aviso."""
    mal = [(f["ubigeo"], f["distrito"], dado) for f in OFICIALES if (dado := _codigos(f)) != (f["ubigeo"], f["ubigeo"])]
    assert len(OFICIALES) == 1891 and not mal, mal[:10]


def test_un_nombre_cortado_que_sirve_para_dos_no_se_adivina():
    gz = gazetteer()
    assert gz.district_in("SANTA CRUZ DE TOLED", "0605") == "060506"
    assert gz.district_in("SANTA CRUZ", "0605") is None and gz.district_in("SANTA CRUZ DE TOLED", None) is None
    assert gz.from_admin("DISTRITO INVENTADO LARGO", "Huaraz", "Áncash") == "0201"


def test_un_aviso_que_alcanza_a_todos_los_distritos_se_publica_entero():
    """El tope de 600 quitaba en silencio los distritos con menos quebradas: 41 en naranja y 304 en amarillo."""
    todos = [{"code": f["ubigeo"], "name": f["distrito"], "n": 1} for f in OFICIALES]
    assert len(sourcefeed._detail({"detail": {"areas": todos}})["areas"]) == len(todos) == 1891
