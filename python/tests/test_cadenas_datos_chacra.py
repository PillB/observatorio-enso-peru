"""El precio en chacra, con cuadros reales de 14 boletines y 3 anuarios del MIDAGRI recortados a seis regiones.

Lo que se espera está leído a mano en los Excel. Cinco de esos boletines vienen mal armados de origen: son la razón de casi todo lo que aquí se prueba.
"""

import csv
import gzip
import json
import zipfile
from datetime import date
from pathlib import Path

import pytest

openpyxl = pytest.importorskip("openpyxl")

from enso.cadenas import datos_chacra as chacra  # noqa: E402
from tools import cadenas_chacra as programa  # noqa: E402

AQUI = Path(__file__).parent / "fixtures" / "cadenas"
BOLETINES = json.loads(gzip.decompress((AQUI / "chacra-boletines.json.gz").read_bytes()))
ANUARIOS = json.loads(gzip.decompress((AQUI / "chacra-anuarios.json.gz").read_bytes()))
CON_CAJAMARCA_MAL = ["2019-05", "2019-06", "2019-07", "2019-08", "2019-09", "2019-10"]


def soles(precios, alimento, lugar, mes):
    hallados = [p.soles for p in precios if p[:3] == (alimento, lugar, mes)]
    assert len(hallados) <= 1
    return hallados[0] if hallados else None


def leidos(*ediciones):
    return {e: chacra.boletin(e, BOLETINES[e]) for e in ediciones}


# --- Un boletín --------------------------------------------------------------------------------------------------------------

def test_cada_edicion_trae_su_mes_y_el_de_un_anio_antes():
    precios = leidos("2026-10")["2026-10"]
    assert {p.mes for p in precios} == {"2025-10", "2026-10"}
    assert soles(precios, "papa", "PE", "2026-10") == pytest.approx(1.6486, abs=1e-4)
    assert soles(precios, "papa", "PE", "2025-10") == pytest.approx(0.8820, abs=1e-4)
    assert soles(precios, "papa", "06", "2026-10") == pytest.approx(1.7488, abs=1e-4)


def test_lima_es_la_region_y_la_capital_no_sale():
    precios = leidos("2026-10")["2026-10"]
    assert soles(precios, "papa", "15", "2026-10") == pytest.approx(1.4164, abs=1e-4)
    assert {p.lugar for p in precios} == {"PE", "01", "02", "06", "12", "15"}


def test_un_cero_de_la_fuente_es_que_no_hubo_precio():
    fila = next(f for _, filas in BOLETINES["2026-10"] for f in filas if f[0] == "Amazonas" and len(f) > 20)
    assert 0 in fila
    assert all(p.soles > 0 for p in leidos("2026-10")["2026-10"])


def test_el_indice_del_boletin_nombra_el_cuadro_y_no_es_el_cuadro():
    assert BOLETINES["2022-02"][0][0] == "INDICE"
    assert soles(leidos("2022-02")["2022-02"], "papa", "PE", "2022-02") == pytest.approx(1.1808, abs=1e-4)


def test_el_titulo_que_no_dice_el_mes_no_impide_leer_el_cuadro_correcto():
    """Septiembre de 2026 se titula «enero 2025 - setiembre 2026», pero su fila nacional es la de septiembre en el otro cuadro."""
    assert soles(leidos("2026-09")["2026-09"], "papa", "PE", "2026-09") == pytest.approx(1.4747, abs=1e-4)


def test_un_cuadro_de_otro_mes_se_rechaza_aunque_su_titulo_diga_que_es_de_este():
    titulo = " ".join(str(c) for f in BOLETINES["2022-04"][1][1][:3] for c in f if c)
    assert "ABRIL" in titulo
    with pytest.raises(ValueError, match="2022-04 es de otro mes"):
        chacra.boletin("2022-04", BOLETINES["2022-04"])


def test_sin_el_cuadro_por_region_se_dice():
    with pytest.raises(ValueError, match="2020-10 no trae el cuadro del precio en chacra por región"):
        chacra.boletin("2020-10", BOLETINES["2020-10"])


def test_sin_el_cuadro_mes_a_mes_no_se_adivina_de_que_mes_es():
    solo_regiones = [h for h in BOLETINES["2026-10"] if h[0] == "C.53"]
    with pytest.raises(ValueError, match="no trae el cuadro mes a mes"):
        chacra.boletin("2026-10", solo_regiones)


def test_otra_unidad_se_rechaza():
    hojas = json.loads(json.dumps(BOLETINES["2026-10"]).replace("Soles por kilogramo", "Soles por tonelada"))
    with pytest.raises(ValueError, match="ya no dice que sea por kilogramo"):
        chacra.boletin("2026-10", hojas)


@pytest.mark.parametrize(("valor", "sale"), [(0.02, False), (0.03, True), (30.0, True), (41.8, False)])
def test_un_precio_imposible_no_entra(valor, sale):
    """41,8 soles por kilo de arroz en Madre de Dios, junio de 2024, es un error de la fuente."""
    assert bool(list(chacra._precio("arroz", "17", "2024-06", valor))) is sale


# --- Las ediciones en fila ------------------------------------------------------------------------------------------------------

def test_una_region_con_todos_sus_precios_multiplicados_se_quita_y_se_dice():
    crudos = leidos(*CON_CAJAMARCA_MAL)
    assert soles(crudos["2019-10"], "papa", "06", "2019-10") == pytest.approx(4.288, abs=1e-3)   # el anuario dice 1,51
    buenos, avisos = chacra.sin_errores(crudos)
    assert [a.split(" son ")[0] for a in avisos] == [
        "2019-08: en 06 casi todos los precios de 2018-08", "2019-09: en 06 casi todos los precios de 2018-09", "2019-10: en 06 casi todos los precios de 2019-10"]
    assert not [p for p in buenos["2019-10"] if p.lugar == "06" and p.mes == "2019-10"]
    assert soles(buenos["2019-10"], "papa", "06", "2018-10") == pytest.approx(0.9659, abs=1e-4)
    assert soles(buenos["2019-10"], "papa", "PE", "2019-10") == pytest.approx(1.3433, abs=1e-4)


def test_lo_que_se_quita_no_sirve_de_pasado():
    """Tres meses buenos y cinco malos: si los malos contaran como pasado, el primer mes bueno parecería una caída."""
    crudos = leidos("2019-07", "2019-08", "2019-09", "2019-10")
    def copia(de, mes):
        return [p._replace(mes=mes) for p in crudos[de] if p.mes == de]
    for mes in ("2019-11", "2019-12", "2020-01", "2020-02"):
        crudos[mes] = copia("2019-10", mes)
    crudos["2020-03"] = copia("2019-07", "2020-03")
    buenos, avisos = chacra.sin_errores(crudos)
    assert [a[:7] for a in avisos if " de 20" in a and "06" in a][-5:] == ["2019-10", "2019-11", "2019-12", "2020-01", "2020-02"]
    assert {p.lugar for p in buenos["2020-03"]} == {"PE", "01", "02", "06", "12", "15"}


def test_con_menos_de_tres_meses_de_pasado_no_se_acusa_a_nadie():
    buenos, avisos = chacra.sin_errores(leidos("2019-08", "2019-09", "2019-10"))
    assert not avisos and soles(buenos["2019-10"], "papa", "06", "2019-10") > 4


def multiplica_cajamarca(veces, alimentos):
    crudos = leidos("2019-05", "2019-06", "2019-07", "2019-08")
    crudos["2019-08"] = [p._replace(soles=p.soles * veces) if p.lugar == "06" else p for p in crudos["2019-08"] if p.mes == "2019-08" and (p.lugar != "06" or p.alimento in alimentos)]
    return chacra.sin_errores(crudos)[1]


def test_una_region_mal_se_dice_una_vez_y_no_alimento_por_alimento():
    todos = {p.alimento for p in leidos("2019-08")["2019-08"]}
    assert [a.split(" son ")[0] for a in multiplica_cajamarca(9.0, todos)] == ["2019-08: en 06 casi todos los precios de 2019-08"]


def test_con_pocos_alimentos_no_se_acusa_a_la_region():
    """Siete que suben al doble pueden ser una campaña corta. Con ocho ya se dice."""
    siete = ["papa", "camote", "yuca", "platano", "limon", "tomate", "cebolla"]
    assert multiplica_cajamarca(2.2, siete) == []
    assert len(multiplica_cajamarca(2.2, [*siete, "palta"])) == 1


def dispara(mes, veces, *lugares):
    """Cuatro boletines reales, y en el último la papa de un mes multiplicada en unas regiones."""
    crudos = leidos("2019-05", "2019-06", "2019-07", "2019-08")
    crudos["2019-08"] = [p._replace(soles=p.soles * veces) if (p.alimento, p.mes) == ("papa", mes) and p.lugar in lugares else p for p in crudos["2019-08"]]
    buenos, avisos = chacra.sin_errores(crudos)
    salen = {p.lugar for p in buenos["2019-08"] if (p.alimento, p.mes) == ("papa", mes)}
    return salen, [a for a in avisos if "papa" in a]


@pytest.mark.parametrize("veces", [6.0, 15.0])
def test_un_precio_que_se_dispara_en_una_sola_region_se_quita(veces):
    """Como la papa a 12,22 soles en la chacra de Cusco, julio de 2026."""
    salen, avisos = dispara("2019-08", veces, "12")
    assert salen == {"PE", "01", "02", "06", "15"}
    assert len(avisos) == 1 and avisos[0].startswith("2019-08: papa en 12, 2019-08: ")


@pytest.mark.parametrize(("mes", "veces", "lugares"), [
    ("2019-08", 3.0, ["12"]),                                       # un salto que puede ser verdad
    ("2019-08", 1 / 7, ["12"]),                                     # un desplome: la mitad de las veces fue verdad
    ("2019-08", 7.0, ["PE", "01", "02", "06", "12", "15"]),         # una escasez en todo el país, como la del limón de 2023, es justo lo que se quiere medir
])
def test_lo_que_puede_ser_verdad_se_queda(mes, veces, lugares):
    assert dispara(mes, veces, *lugares) == ({"PE", "01", "02", "06", "12", "15"}, [])


def test_si_un_anio_despues_la_fuente_lo_sigue_diciendo_se_queda():
    salen, avisos = dispara("2018-08", 7.0, "12")
    assert "12" in salen and not avisos


def test_la_columna_del_anio_anterior_que_es_de_otro_anio_se_quita():
    """La edición de marzo de 2020 puso en la columna de 2019 los precios de marzo de 2018. El mes propio sí sirve."""
    crudos = leidos("2019-03", "2020-03")
    assert soles(crudos["2020-03"], "papa", "15", "2019-03") == soles(crudos["2019-03"], "papa", "15", "2018-03")
    buenos, avisos = chacra.sin_errores(crudos)
    assert len(avisos) == 1 and "la columna de 2019-03 no se parece" in avisos[0]
    assert {p.mes for p in buenos["2020-03"]} == {"2020-03"}


def test_una_region_que_repite_el_mes_anterior_no_se_movio_no_la_midieron():
    """Amazonas, marzo de 2020: 23 precios idénticos a los de febrero, hasta el cuarto decimal. En las otras cuatro regiones cambiaron todos los promedios."""
    crudos = leidos("2020-02", "2020-03")
    assert soles(crudos["2020-03"], "papa", "01", "2020-03") == soles(crudos["2020-02"], "papa", "01", "2020-02") == pytest.approx(1.210022)
    buenos, avisos = chacra.sin_errores(crudos)
    assert avisos == ["2020-03: 01 repite 23 precios del mes anterior: nadie los midió; no se usan"]
    assert {p.lugar for p in buenos["2020-03"] if p.mes == "2020-03"} == {"PE", "02", "06", "12", "15"}
    assert soles(buenos["2020-03"], "papa", "01", "2019-03") == soles(crudos["2020-03"], "papa", "01", "2019-03"), "lo de un año antes no es de esa copia"


def dos_meses(iguales, otros, soles_de=lambda n: 1.2345 + n):
    """Dos meses seguidos de una región: ``iguales`` alimentos con el mismo precio y ``otros`` que cambiaron."""
    def mes(cual, mueve):
        return [chacra.Precio(f"a{n}", "20", cual, soles_de(n) + (mueve if n >= iguales else 0)) for n in range(iguales + otros)]
    return {"2021-02": mes("2021-02", 0), "2021-03": mes("2021-03", 0.1)}


@pytest.mark.parametrize(("iguales", "otros", "quedan"), [(5, 5, 5), (5, 6, 11), (4, 0, 4), (13, 7, 7)])
def test_copio_si_repite_la_mitad_y_al_menos_cinco_y_lo_que_cambio_se_queda(iguales, otros, quedan):
    buenos, avisos = chacra.sin_errores(dos_meses(iguales, otros))
    assert len(buenos["2021-03"]) == quedan and len(buenos["2021-02"]) == iguales + otros and len(avisos) == (quedan < iguales + otros)


def test_lo_que_el_mes_anterior_no_tenia_no_cuenta_a_favor_de_la_region():
    """Cinco repetidos de cinco que se pueden comparar, y seis cultivos que recién entran en cosecha: copió, y los seis se quedan."""
    crudos = dos_meses(5, 0)
    crudos["2021-03"] += [chacra.Precio(f"nuevo{n}", "20", "2021-03", 3.4567 + n) for n in range(6)]
    assert {p.alimento for p in chacra.sin_errores(crudos)[0]["2021-03"]} == {f"nuevo{n}" for n in range(6)}


def test_un_precio_redondo_puede_repetirse_de_verdad():
    """Nueve alimentos a 2,25, 3,25, 4,25… soles que no se mueven. Solo si la región también repite sus promedios se sabe que copió, y entonces se van los dos."""
    redondos = dos_meses(9, 0, lambda n: 2.25 + n)
    assert chacra.sin_errores(redondos)[1] == []
    con_promedios = {m: [*ps, *(p._replace(alimento=f"b{p.alimento}") for p in dos_meses(5, 0)[m])] for m, ps in redondos.items()}
    buenos, avisos = chacra.sin_errores(con_promedios)
    assert buenos["2021-03"] == [] and "20 repite 14 precios" in avisos[0]


def test_la_copia_de_una_copia_tambien_se_ve():
    """Ica repitió febrero en marzo, abril y mayo de 2021. Abril se compara con lo que decía marzo, aunque marzo ya no se use."""
    crudos = dos_meses(6, 0)
    crudos["2021-04"] = [p._replace(mes="2021-04") for p in crudos["2021-03"]]
    buenos, avisos = chacra.sin_errores(crudos)
    assert [a[:7] for a in avisos] == ["2021-03", "2021-04"] and not buenos["2021-03"] and not buenos["2021-04"]


def test_una_revision_normal_no_se_quita():
    crudos = leidos("2019-03")
    crudos["2020-03"] = [p._replace(soles=p.soles * (1.3 if i % 4 == 0 else 1.0)) for i, p in enumerate(crudos["2019-03"]) if p.mes == "2019-03"]
    buenos, avisos = chacra.sin_errores(crudos)
    assert avisos == []
    assert {e: sorted(p) for e, p in buenos.items()} == {e: sorted(p) for e, p in crudos.items()}


# --- Los anuarios -----------------------------------------------------------------------------------------------------------------

def test_el_anuario_trae_los_doce_meses_por_region():
    precios = chacra.anuario(2022, ANUARIOS["2022"])
    assert {p.alimento for p in precios} == {"papa"}
    assert soles(precios, "papa", "PE", "2022-01") == pytest.approx(1.0194, abs=1e-4)
    assert soles(precios, "papa", "PE", "2022-12") == pytest.approx(2.0152, abs=1e-4)


def test_un_guion_del_anuario_no_es_un_precio():
    """La palta de Cajamarca y de Lima se vende todo el año; la de Áncash también. En el cuadro real hay guiones donde no hubo venta."""
    filas = [f for _, h in ANUARIOS["2018"] for f in h]
    assert any(str(c).strip() == "-" for f in filas for c in f)
    assert len(chacra.anuario(2018, ANUARIOS["2018"])) == 66


def test_el_anio_lo_pone_el_archivo_porque_un_titulo_quedo_viejo():
    """El cuadro de la palta en el anuario de 2017 se titula «2013». Su promedio, 3,32, es el de 2017 en el cuadro 5 del mismo anuario."""
    precios = chacra.anuario(2017, ANUARIOS["2017"])
    assert soles(precios, "palta", "PE", "2017-01") == pytest.approx(2.1750, abs=1e-4)
    assert {p.mes[:4] for p in precios} == {"2017"}


# --- Las series --------------------------------------------------------------------------------------------------------------------

def test_cada_cifra_lleva_el_dia_en_que_se_supo():
    filas = {(f.serie, f.lugar, str(f.fecha)): f for f in chacra.series(leidos("2019-10", "2026-10"), [chacra.Precio("papa", "PE", "2018-10", 0.5), chacra.Precio("papa", "PE", "2017-03", 0.9)])}
    primera = filas["precio-chacra.papa", "PE", "2026-10-01"]
    assert (primera.valor, primera.publicado) == (1.6486, date(2026, 12, 31))
    assert ("precio-chacra.papa", "PE", "2025-10-01") not in filas
    assert filas["precio-chacra-cierre.papa", "PE", "2025-10-01"].publicado == date(2026, 12, 31)
    assert filas["precio-chacra-cierre.papa", "PE", "2018-10-01"].valor == 0.5            # el anuario manda sobre el boletín
    assert filas["precio-chacra-cierre.papa", "PE", "2017-03-01"].publicado == date(2022, 2, 28)


# --- El programa ------------------------------------------------------------------------------------------------------------------

def excel(destino: Path, hojas) -> Path:
    libro = openpyxl.Workbook()
    libro.remove(libro.active)
    for nombre, filas in hojas:
        hoja = libro.create_sheet(nombre)
        for f in filas:
            hoja.append(f)
    libro.save(destino)
    return destino


def carpeta_con(tmp_path, *ediciones, nombre="4.- COMERCIO INTERNO.xlsx") -> Path:
    zips = tmp_path / "zips"
    zips.mkdir(exist_ok=True)
    for e in ediciones:
        with zipfile.ZipFile(zips / f"{e}.zip", "w") as z:
            z.writestr("__MACOSX/._4.- COMERCIO INTERNO.xlsx", b"basura de otra computadora")
            z.writestr("5.- COMERCIO EXTERNO.xlsx", b"no se abre")
            z.write(excel(tmp_path / "libro.xlsx", BOLETINES[e]), nombre)
    return zips


def test_el_programa_lee_los_zip_y_escribe_la_serie(tmp_path):
    anuarios = tmp_path / "anuarios"
    anuarios.mkdir()
    excel(anuarios / "cuadros-del-anuario-2022(2).xlsx", ANUARIOS["2022"])
    zips = carpeta_con(tmp_path, "2022-04", "2026-09", "2026-10", nombre="boletin/4.- COMER INTERNO OCTUBRE.xlsx")
    hecho = programa.rehace_chacra(tmp_path / "sale", zips, anuarios)
    dicho = "\n".join(hecho.lineas)
    assert hecho.al_dia
    assert "2022-04: no se pudo leer: el cuadro por región del boletín 2022-04 es de otro mes" in dicho
    with gzip.open(tmp_path / "sale" / "precio-chacra.csv.gz", "rt") as f:
        filas = {(x["serie"], x["lugar"], x["fecha"]): float(x["valor"]) for x in csv.DictReader(f)}
    assert filas["precio-chacra.papa", "06", "2026-10-01"] == pytest.approx(1.7488)
    assert filas["precio-chacra-cierre.papa", "PE", "2022-12-01"] == pytest.approx(2.0152)
    assert not [k for k in filas if k[2].startswith("2022-04") and k[0].startswith("precio-chacra.")]


def test_el_programa_quita_lo_mal_armado_y_lo_dice(tmp_path):
    hecho = programa.rehace_chacra(tmp_path, carpeta_con(tmp_path, "2019-03", "2020-03"), None)
    assert hecho.al_dia and "2020-03: la columna de 2019-03 no se parece" in hecho.lineas[0]
    with gzip.open(tmp_path / "precio-chacra.csv.gz", "rt") as f:
        cierre = [x["fecha"] for x in csv.DictReader(f) if x["serie"] == "precio-chacra-cierre.papa"]
    assert set(cierre) == {"2018-03-01"}


def test_si_la_edicion_mas_nueva_no_entra_termina_con_error_pero_escribe(tmp_path, capsys):
    zips = carpeta_con(tmp_path, "2022-02", "2022-03", "2022-04")
    assert programa.main(["--boletines", str(zips), "--sale", str(tmp_path)]) == 1
    fuera = capsys.readouterr()
    assert "La edición más nueva no entró" in fuera.err and "última edición, 2022-03" in fuera.out
    assert (tmp_path / "precio-chacra.csv.gz").stat().st_size > 0


def test_un_zip_sin_el_excel_de_comercio_dice_que_trae(tmp_path):
    with zipfile.ZipFile(tmp_path / "2026-11.zip", "w") as z:
        z.writestr("1.- AGRICOLA.xlsx", b"x")
    with pytest.raises(ValueError, match="2026-11.zip no trae el Excel que se busca .*comer.*; trae .*AGRICOLA"):
        programa.libro_de(tmp_path / "2026-11.zip", programa.COMERCIO)


def test_una_carpeta_sin_boletines_no_escribe_nada(tmp_path, capsys):
    (tmp_path / "octubre.zip").write_bytes(b"")
    assert programa.main(["--boletines", str(tmp_path), "--sale", str(tmp_path / "sale")]) == 1
    assert "los zip deben llamarse como 2026-10.zip" in capsys.readouterr().err
    assert not (tmp_path / "sale").exists()


def test_un_anuario_sin_anio_en_el_nombre_se_rechaza(tmp_path):
    (tmp_path / "anuario.xlsx").write_bytes(b"")
    with pytest.raises(ValueError, match="no se sabe de qué año es anuario.xlsx"):
        list(programa.lee_anuarios(tmp_path))
