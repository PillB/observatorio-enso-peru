"""Las hectáreas perdidas desde 2003. Los renglones son los de los dos archivos del INDECI, tal como están publicados."""

import csv
import gzip
import json
from datetime import date
from pathlib import Path

import pytest

from enso.cadenas import datos_emergencias, datos_perdidas
from tools import cadenas_emergencias

FIX = Path(__file__).parent / "fixtures" / "cadenas"
ARCHIVOS = [FIX / "indeci-abierta-2003-2025.csv", FIX / "indeci-abierta-2026.csv"]
AREA = datos_emergencias.areas(json.loads(gzip.decompress(cadenas_emergencias.LIMITES.read_bytes())))


def renglones(archivo):
    return archivo.read_text(encoding="latin-1").splitlines()


@pytest.fixture(scope="module")
def todas():
    return [p for a in ARCHIVOS for p in datos_perdidas.lee(renglones(a))]


def de(todas, codigo):
    return [p for p in todas if p.codigo == codigo]


def series(perdidas):
    return {(f.serie, f.lugar, str(f.fecha)): f.valor for f in datos_perdidas.series(perdidas, AREA)}


def test_los_dos_archivos_se_leen_igual_aunque_escriban_distinto_la_fecha_y_el_peligro(todas):
    vice, huancaray, maria = de(todas, 82934)[0], de(todas, 249102)[0], de(todas, 255083)[0]
    assert vice[:4] == (82934, date(2017, 3, 7), "lluvia", "200805"), "07/03/2017 es 7 de marzo"
    assert (vice.medidas["perdidas"], vice.medidas["afectadas"]) == (5000, 10000)
    assert huancaray[1:4] == (date(2026, 1, 7), "sequia", "030205"), "01/07/26 es 7 de enero, y «SEQUÍA» va con tilde desde 2026"
    assert (huancaray.medidas["perdidas"], huancaray.medidas["afectadas"]) == (1, 574.46)
    assert maria.medidas["carretera_afectada_km"] == 0.62 and maria.medidas["camino_afectado_km"] == 0


def test_un_incendio_no_entra_y_una_emergencia_sin_danos_si(todas):
    assert not de(todas, 61122) and not de(todas, 266146), "los dos anotan hectáreas, de monte"
    assert not any(de(todas, 249997)[0].medidas.values())


@pytest.mark.parametrize("cambia, dice", [
    (("LLUVIA INTENSA", "LLUVIA DE PECES"), "LLUVIA DE PECES"), (("07/03/2017", "03/07/2017"), "cambió el orden de la fecha"),
    (("HAS CULTIVO DESTRUIDO", "HA PERDIDAS"), "ya no trae una columna para: HAS CULTIVO DESTRUIDO")])
def test_si_el_archivo_cambia_se_detiene_y_dice_que(cambia, dice):
    with pytest.raises(ValueError, match=dice):
        list(datos_perdidas.lee([r.replace(*cambia) for r in renglones(ARCHIVOS[0])]))


def test_la_anotada_dos_veces_cuenta_una(todas):
    """Azángaro, 2 de febrero de 2016, 18 234 hectáreas con dos códigos; y el código 154908, con las mismas hectáreas en 2022 y en 2023."""
    unicas = list(datos_perdidas.sin_repetir(todas))
    assert sorted(p.codigo for p in todas) != sorted(p.codigo for p in unicas)
    assert len(de(todas, 75119) + de(todas, 74641)) == 2 and len(de(unicas, 75119) + de(unicas, 74641)) == 1
    assert len(de(todas, 154908)) == 2 and len(de(unicas, 154908)) == 1
    sin_danos = de(todas, 249997) * 2
    assert len(list(datos_perdidas.sin_repetir(sin_danos))) == 2, "dos sin daño pueden ser dos"


def test_lo_que_no_cabe_no_se_suma(todas):
    """Chivay, cinco veces su distrito; Tacna, treinta años de sus cosechas. Mochumí, inundado entero en 2023, sí cabe."""
    assert {c: datos_perdidas.creible(de(todas, c)[0], AREA) for c in (71870, 9593, 171028, 82934)} == {71870: False, 9593: False, 171028: True, 82934: True}
    sale = series(todas)
    assert sale["cultivo-afectado.sequia", "23", "2005-01-03"] == 0


def test_la_semana_suma_lo_suyo_con_lo_perdido_aparte_de_lo_afectado(todas):
    """Tumbes, del 1 al 7 de mayo de 2023: tres emergencias por lluvia, y una sin cultivos."""
    sale = series(todas)
    assert (sale["cultivo-perdido.lluvia", "24", "2023-05-01"], sale["cultivo-afectado.lluvia", "24", "2023-05-01"]) == (33.257, 92.25)
    assert sale["cultivo-perdido.lluvia", "24", "2023-05-08"] == 0 == sale["cultivo-perdido.inundacion", "24", "2023-05-01"]


def test_las_series_van_de_la_primera_semana_entera_a_la_ultima(todas):
    filas = list(datos_perdidas.series(todas, AREA))
    semanas = {f.fecha for f in filas}
    assert (min(semanas), max(semanas), len(semanas)) == (date(2003, 1, 6), date(2026, 6, 22), 1225)
    assert len(filas) == 2 * 8 * 25 * 1225 and {f.publicado for f in filas} == {date(2026, 10, 30)}


def test_el_programa_deja_las_series_y_la_lista_sin_las_que_no_danaron_nada(tmp_path):
    dichos = list(cadenas_emergencias.perdidas(tmp_path, ARCHIVOS, AREA))
    with gzip.open(tmp_path / "perdidas-lista.csv.gz", "rt", encoding="utf-8") as f:
        lista = {int(x["codigo"]): x for x in csv.DictReader(f)}
    assert "2 repetidas" in dichos[0]
    assert 249997 not in lista and lista[255083]["carretera_afectada_km"] == "0.62"
    assert (lista[9593]["hectareas_creibles"], lista[82934]["hectareas_creibles"]) == ("0", "1")
    assert (tmp_path / "cultivo-perdido.csv.gz").exists()
