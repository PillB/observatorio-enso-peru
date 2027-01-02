"""Fertilizantes, jornal y tractor, con los cuadros reales de cinco boletines del MIDAGRI. Dos vienen mal armados de origen.

Lo que se espera está leído a mano en los Excel."""

import gzip
import json
import zipfile
from datetime import date
from pathlib import Path

import pytest

openpyxl = pytest.importorskip("openpyxl")

from enso.cadenas import datos_insumos as campo  # noqa: E402
from tools import cadenas_chacra as programa  # noqa: E402

AQUI = Path(__file__).parent / "fixtures" / "cadenas"
BOLETINES = json.loads(gzip.decompress((AQUI / "chacra-insumos.json.gz").read_bytes()))
DE_CHACRA = json.loads(gzip.decompress((AQUI / "chacra-boletines.json.gz").read_bytes()))


def leido(edicion, hojas=None):
    return {x[:3]: x.soles for x in campo.boletin(edicion, hojas or BOLETINES[edicion])}


def test_los_tres_cuadros_de_una_edicion():
    de = leido("2026-10")
    assert de["urea", "15", "2026-10"] == 2702
    assert de["jornal", "20", "2026-10"] == pytest.approx(43.5714)
    assert de["jornal", "20", "2025-10"] == 50
    assert {m for _, _, m in de} == {"2025-10", "2026-10"}
    assert {c for c, _, _ in de} == {"urea", "nitrato-de-amonio", "sulfato-de-amonio", "fosfato-diamonico", "cloruro-de-potasio", "jornal", "tractor"}


def test_la_provincia_que_se_llama_como_su_departamento_no_cuenta():
    """La urea de Piura, octubre de 2020: 1 330 el departamento y otra cifra la provincia."""
    filas = [f for f in BOLETINES["2021-10"][0][1] if str(f[0]).strip().lower() == "piura"]
    assert len(filas) == 2 and filas[0][1] != filas[1][1]
    assert leido("2021-10")["urea", "20", "2020-10"] == filas[0][1] == 1330


def test_lima_metropolitana_no_se_toma_por_lima():
    """En el cuadro del tractor el nombre va partido en dos filas: «Lima» y, debajo, «Metropolitana», con 198 soles. La región dice 134."""
    de = leido("2026-10")
    assert de["tractor", "15", "2025-10"] == 134
    assert ("tractor", "15", "2026-10") not in de                        # un guion: nadie informó
    assert not [k for k in de if k[1] not in campo.midagri.REGIONES.values() and k[1] != "15"]


def test_puntos_suspensivos_no_son_un_precio():
    amazonas = next(f for f in BOLETINES["2026-10"][1][1] if f[0] == "AMAZONAS")
    assert amazonas[1] == "..."
    de = leido("2026-10")
    assert ("urea", "01", "2025-10") not in de and de["urea", "01", "2026-10"] == 2580


@pytest.mark.parametrize(("cual", "soles", "sale"), [("nitrato-de-amonio", 13893, False), ("urea", 5886, True), ("urea", 120, False), ("jornal", 100, True), ("jornal", 5000, False),
                                                     ("tractor", 316, True), ("tractor", 2, False)])
def test_un_precio_imposible_no_entra(cual, soles, sale):
    """13 893 soles la tonelada de nitrato en Apurímac, noviembre de 2023: un año después el MIDAGRI puso 2 594."""
    assert bool(list(campo._valor(cual, "03", "2023-11", soles))) is sale


def test_un_cuadro_de_otro_anio_se_rechaza():
    with pytest.raises(ValueError, match="del boletín 2027-10 es de 2026"):
        campo.boletin("2027-10", BOLETINES["2026-10"])


def test_otra_unidad_no_se_lee():
    hojas = json.loads(json.dumps(BOLETINES["2026-10"], ensure_ascii=False).replace("Soles por tonelada", "Soles por saco"))
    assert {c for c, _, _ in leido("2026-10", hojas)} == {"jornal", "tractor"}


def test_sin_ningun_cuadro_se_dice_que_trae():
    with pytest.raises(ValueError, match=r"2026-10 no trae ningún cuadro.*trae \['C.53'\]"):
        campo.boletin("2026-10", [["C.53", DE_CHACRA["2026-10"][1][1]]])


# --- Las ediciones en fila ----------------------------------------------------------------------------------------------------------

def sin_copias(*ediciones):
    return campo.sin_copias({e: campo.boletin(e, BOLETINES[e]) for e in ediciones})


def test_la_edicion_que_repite_los_fertilizantes_del_mes_anterior():
    """Febrero de 2023 trae los de enero, en sus dos columnas. El jornal sí es de febrero."""
    buenos, avisos = sin_copias("2023-01", "2023-02")
    assert avisos == ["2023-02: los fertilizantes repiten los de la edición anterior; no se usa 2023-02",
                      "2023-02: la columna del año anterior de los fertilizantes repite la de la edición anterior; no se usa 2022-02"]
    assert {x.cual for x in buenos["2023-02"]} == {"jornal", "tractor"}
    assert {x.cual for x in buenos["2023-01"]} > {"urea", "jornal"}


def test_sin_la_edicion_anterior_no_se_puede_saber_si_repite():
    buenos, avisos = sin_copias("2023-02")
    assert not avisos and "urea" in {x.cual for x in buenos["2023-02"]}


def test_el_cuadro_del_tractor_que_trae_los_jornales():
    """Febrero de 2019: 38 soles la hora de tractor en Piura, lo mismo que el día de trabajo. En octubre de 2020 son 115."""
    buenos, avisos = sin_copias("2019-02")
    assert avisos == ["2019-02: el cuadro del tractor trae los precios del jornal; no se usa"]
    assert "tractor" not in {x.cual for x in buenos["2019-02"]}
    assert ("jornal", "20", "2019-02", 38.0) in buenos["2019-02"]


def test_se_dice_lo_que_una_edicion_no_trae():
    """El cuadro del jornal de octubre de 2021 llega solo hasta septiembre."""
    buenos, avisos = sin_copias("2021-10")
    assert avisos == ["2021-10: no trae jornal de ese mes"]
    assert ("jornal", "20", "2020-10", 35.0) in buenos["2021-10"]


# --- Las series ------------------------------------------------------------------------------------------------------------------------

def test_la_primera_cifra_y_la_de_un_anio_despues_con_su_dia():
    filas = {(f.serie, f.lugar, str(f.fecha)): (f.valor, f.publicado) for f in campo.series({"2026-10": campo.boletin("2026-10", BOLETINES["2026-10"])})}
    assert filas["insumo.jornal", "20", "2026-10-01"] == (43.57, date(2026, 12, 31))
    assert filas["insumo-cierre.jornal", "20", "2025-10-01"] == (50, date(2026, 12, 31))
    assert ("insumo.jornal", "20", "2025-10-01") not in filas


@pytest.mark.parametrize(("cuantos", "sale"), [(11, None), (12, 6.5)])
def test_el_pais_es_la_mediana_y_hacen_falta_doce_departamentos(cuantos, sale):
    insumos = [campo.Insumo("jornal", f"{n:02d}", "2026-10", float(n)) for n in range(1, cuantos + 1)]
    pais = [f.valor for f in campo.series({"2026-10": insumos}) if f.lugar == "PE"]
    assert pais == ([] if sale is None else [sale])


# --- El programa ------------------------------------------------------------------------------------------------------------------------

def test_el_programa_escribe_los_dos_archivos(tmp_path, capsys):
    zips = tmp_path / "zips"
    zips.mkdir()
    with zipfile.ZipFile(zips / "2026-10.zip", "w") as z:
        for nombre, hojas in (("6.- INSUMOS Y SERVICIOS AGROPECUARIOS.xlsx", BOLETINES["2026-10"]), ("4.- COMERCIO INTERNO.xlsx", DE_CHACRA["2026-10"])):
            libro = openpyxl.Workbook()
            libro.remove(libro.active)
            for titulo, filas in hojas:
                hoja = libro.create_sheet(titulo)
                for f in filas:
                    hoja.append(f)
            libro.save(tmp_path / "libro.xlsx")
            z.write(tmp_path / "libro.xlsx", nombre)
    assert programa.main(["--boletines", str(zips), "--sale", str(tmp_path)]) == 0
    with gzip.open(tmp_path / "insumo-campo.csv.gz", "rt") as f:
        assert "insumo.urea,15,2026-10-01,2702,2026-12-31" in f.read().split("\n")
    assert (tmp_path / "precio-chacra.csv.gz").exists()
    assert "insumo-campo.csv.gz: " in capsys.readouterr().out


def test_un_excel_antiguo_con_nombre_de_nuevo_se_lee_por_su_contenido(tmp_path, monkeypatch):
    """El de diciembre de 2019 se llama .xlsx y es .xls."""
    abiertos = []
    monkeypatch.setattr(programa.midagri, "hojas", lambda ruta: abiertos.append(ruta.suffix) or [])
    for n, crudo in enumerate((programa.EXCEL_ANTIGUO + b"...", b"PK\x03\x04...")):
        with zipfile.ZipFile(tmp_path / f"{n}.zip", "w") as z:
            z.writestr("6.- INSUMOS DICIEMBRE 2019.xlsx", crudo)
        programa.libro_de(tmp_path / f"{n}.zip", programa.CAMPO)
    assert abiertos == [".xls", ".xlsx"]
