"""La lista de lugares del mapa de tormentas (tools/lugares_osm.py) y los 25 archivos publicados."""

from __future__ import annotations

import json

import pytest

from enso.geopoly import department_at
from tools import lugares_osm as osm


def en_osm(nombre: str, clave: str = "building", valor: str = "yes", **mas: object) -> dict:
    return {"osm_key": clave, "osm_value": valor, "name": {"name": nombre}, "address": {"city": "Distrito de Castilla"}, "centroid": [-80.63, -5.19], **mas}


def volcado(*lugares: dict) -> list[str]:
    return [json.dumps({"type": "NominatimDumpFile", "content": {"data_timestamp": "2026-12-19T01:00:00Z"}}),
            *(json.dumps({"type": "Place", "content": [x]}) for x in lugares)]


@pytest.mark.parametrize("nombre", [
    "Vivienda", "Casa Sra. Rosa", "SRTA MARÍA", "Casa de mi tía", "Casa de la familia Ruiz", "Doña Julia", "Pollería Lucho Cel 987654321",
    "Taller 987 654 321", "Tel: 073-30 12 34 Bodega", "Informes ventas@bodega.pe", "Casa Refugio de la Mujer"])
def test_no_entra_la_casa_ni_el_telefono_de_nadie(nombre: str) -> None:
    assert osm.lugar(en_osm(nombre)) is None


@pytest.mark.parametrize("nombre", [
    "Casa de las Novias", "Residencial Doña Laura", "Facultad de Ing. Civil", "Santuario del Sr. de Quinuapata", "Restaurant Don Pancho",
    "M@lú", "Colegio 14132", "Km 1018 Panamericana", "Refugio de montaña"])
def test_si_entra_un_negocio_que_se_le_parece(nombre: str) -> None:
    assert osm.lugar(en_osm(nombre))[0] == nombre


def test_la_familia_solo_se_mira_en_los_edificios() -> None:
    assert osm.lugar(en_osm("Familia Unida", "amenity", "pharmacy"))[1] == "farmacia"
    assert osm.lugar(en_osm("987654321", "amenity", "pharmacy")) is None


def test_un_caracter_de_control_no_parte_la_fila() -> None:
    nombre, _, distrito, *_ = osm.lugar(en_osm("Local\r=1+1\u2028fin\u200b\t.", address={"city": "Distrito de  Castilla"}))
    assert (nombre, distrito) == ("Local =1+1 fin .", "Castilla")


def test_el_muelle_entra_aunque_este_sobre_el_agua() -> None:
    muelle = osm.lugar(en_osm("Muelle de Pimentel", "man_made", "pier", centroid=[-79.9395, -6.8375]))
    altamar = osm.lugar(en_osm("Boya", "man_made", "pier", centroid=[-82.0, -6.8375]))
    assert osm.por_departamento([muelle, altamar]) == {"14": [muelle]}


def test_un_archivo_que_no_es_el_volcado_se_rechaza() -> None:
    assert osm.leer(volcado(en_osm("Mercado", "amenity", "marketplace")))[0] == "2026-12-19"
    for malo in (volcado(), volcado(en_osm("Mercado", "amenity", "marketplace"))[1:]):
        with pytest.raises(ValueError, match="no parece un volcado"):
            osm.leer(malo)


def publicada(codigo: str) -> tuple[dict, list[list[str]]]:
    doc = json.loads((osm.SALIDA / f"{codigo}.json").read_text(encoding="utf-8"))
    return doc, [x.split("\t") for x in doc["lugares"].split("\n")]


CODIGOS = pytest.mark.parametrize("codigo", [f"{n:02d}" for n in range(1, 26)])


@CODIGOS
def test_cada_lista_publicada_lleva_su_licencia_y_ningun_dato_de_nadie(codigo: str) -> None:
    doc, filas = publicada(codigo)
    assert "https://opendatacommons.org/licenses/odbl/1-0/" in doc["licencia"] and "OpenStreetMap" in doc["licencia"]
    assert not [f[0] for f in filas if osm.es_de_alguien(f[0], doc["tipos"][int(f[1])])]


@CODIGOS
def test_cada_lista_publicada_es_de_su_departamento(codigo: str) -> None:
    _, filas = publicada(codigo)
    assert {len(f) for f in filas} == {5}
    muestra = filas[:: max(1, len(filas) // 40)]
    assert {department_at(int(f[3]) / 1e4, int(f[4]) / 1e4) for f in muestra} == {codigo}
