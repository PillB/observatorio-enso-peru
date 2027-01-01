"""La lista ``limites`` del documento, y los archivos que van con el código para que la ronda la arme sin una persona."""

from __future__ import annotations

import csv
import gzip
import shutil
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso.cadenas import calor  # noqa: E402
from enso.cadenas import cultivos_diario as diario  # noqa: E402
from enso.cadenas import cultivos_limites as lim  # noqa: E402
from enso.cadenas import cultivos_pantalla as pantalla  # noqa: E402
from enso.cadenas.datos_base import Fila  # noqa: E402

JUEVES = date(2026, 12, 31)


@pytest.fixture(scope="module")
def carpeta(tmp_path_factory):
    """Los archivos fijos y las semanas ya leídas, como los arma la ronda: un ``.csv.gz`` por archivo."""
    d = tmp_path_factory.mktemp("datos")
    for f in diario.FIJOS.iterdir():
        shutil.copy(f, d / f.name)
    por_archivo = defaultdict(list)
    for fila in diario.lee_inicio(diario.FIJOS / diario.INICIO):
        por_archivo[diario.archivo(fila.serie)].append(fila)
    for nombre, filas in por_archivo.items():
        with gzip.open(d / f"{nombre}.csv.gz", "wt", encoding="utf-8", newline="") as g:
            csv.writer(g, lineterminator="\n").writerows([Fila._fields, *filas])
    return d


def _de(lista, regla):
    return next(x for x in lista if x["regla"] == regla)


def _donde(lista, lugar):
    return next(x for x in lista if x["lugar"] == lugar)


# --- con los archivos del repositorio -------------------------------------------------------------------------------------------

def test_con_los_archivos_fijos_sale_la_cosecha_que_se_sello_antes(carpeta):
    """La cosecha de enero de 2027 se escribió y selló el 1 de enero, antes de este programa: 30 % menos en los tres valles juntos, con noches de 19,3 contra 13,8."""
    enero = [c for c in _de(pantalla.arma(carpeta, JUEVES), "papa-noche")["cosechas"] if c["cosecha"] == "2027-01" and c["lugar"] in ("1502", "1505", "1506")]
    assert [sum(c[k] for c in enero) / 3 for k in ("valor", "usual", "pct")] == pytest.approx([19.3, 13.8, -30.4], abs=0.11)


def test_salen_todas_las_reglas_y_el_nodo_del_calor_sin_una_semana_en_blanco(carpeta):
    assert [x["regla"] for x in pantalla.arma(carpeta, JUEVES)] == [r.regla for r in lim.reglas()]
    noches = calor.noches(carpeta)
    assert max(noches) == date(2026, 12, 21) and min(noches) == date(2018, 12, 31) and len(noches) == (max(noches) - min(noches)).days / 7 + 1


def test_la_receta_y_el_inicio_traen_lo_mismo(carpeta):
    """Una serie que esté en un lado y no en el otro dejaría la historia cortada el día en que empieza la red."""
    receta = diario._receta(diario.FIJOS / diario.RECETA)
    de_la_receta = {(s, p) for que in ("lluvia", "temperatura") for s, lugares in receta[que].items() for p in lugares}
    semanas = defaultdict(set)
    for f in diario.lee_inicio(diario.FIJOS / diario.INICIO):
        semanas[f.serie, f.lugar].add(f.fecha)
    assert set(semanas) == de_la_receta and len({frozenset(s) for s in semanas.values()}) == 1


def test_la_lluvia_sale_donde_se_juzgo_que_sirve(carpeta):
    with open(carpeta / "clima-provincias-servibles.csv", encoding="utf-8", newline="") as f:
        sirven = {(f"lluvia.total.imerg-{x['alimento']}", x["lugar"]) for x in csv.DictReader(f) if x["pisco"] in ("sirve", "duda")}
    pesos = {(s, p): sum(celdas.values()) for s, lugares in diario._receta(diario.FIJOS / diario.RECETA)["lluvia"].items() for p, celdas in lugares.items()}
    assert len(sirven) == 19 and sirven | {("lluvia.total.imerg", p) for _, p in sirven} == set(pesos)
    assert list(pesos.values()) == pytest.approx([1] * len(pesos), abs=0.01), "los pesos de una provincia suman uno"


# --- qué dice y qué calla ------------------------------------------------------------------------------------------------------

def test_solo_la_papa_de_la_costa_lleva_cuanto_se_pierde(carpeta):
    limites = pantalla.arma(carpeta, JUEVES)
    assert [x["regla"] for x in limites if x["pierde"]] == ["papa-noche"]
    assert _de(limites, "papa-noche")["pierde"] == {"pct": -7.0, "menos": -4.0, "mas": -13.0, "por": "°C de noche sobre el límite"}
    assert all(not x["cosechas"] and not {"pct", "menos", "mas"} & set().union(*x["lugares"]) for x in limites if not x["pierde"])


def test_si_la_cifra_de_la_papa_deja_de_sostenerse_basta_con_marcarlo_en_la_tabla(carpeta, tmp_path):
    tabla = lim.REGLAS.read_text("utf-8")
    (tmp_path / "reglas.csv").write_text(tabla.replace(",media,si,", ",media,no,"), "utf-8")
    papa = _de(pantalla.arma(carpeta, JUEVES, tmp_path / "reglas.csv"), "papa-noche")
    assert papa["pierde"] is None and papa["cosechas"] == [] and papa["lugares"]


def test_una_semana_entra_cuando_paso_su_domingo(carpeta):
    def hasta(corte):
        return {x["hasta"] for x in pantalla.arma(carpeta, corte)}
    assert hasta(date(2026, 12, 27)) == {"2026-12-27", None} and hasta(date(2026, 12, 26)) == {"2026-12-20", None}
    with pytest.raises(ValueError, match="ninguna semana de temperatura hasta el 2018-12-31"):
        pantalla.arma(carpeta, date(2018, 12, 31))


def test_una_regla_que_no_se_mide_no_dice_hasta_cuando_ni_de_donde(carpeta):
    agua = _de(pantalla.arma(carpeta, JUEVES), "papa-agua")
    assert (agua["lugares"], agua["cosechas"], agua["hasta"], agua["fuente"]) == ([], [], None, None) and agua["estudio"]["url"].startswith("https://")


def test_el_tomate_de_ica_pasa_y_su_papa_no_cuenta(carpeta):
    """En diciembre Ica tiene tomate en flor con 25 °C pasados. Sus noches también pasan los 15, y no hay papa formando tubérculos: no daña nada."""
    limites = pantalla.arma(carpeta, JUEVES)
    tomate, papa = (_donde(_de(limites, r)["lugares"], "1101") for r in ("tomate-cuajado", "papa-noche"))
    assert (tomate["nombre"], tomate["estado"], tomate["cuenta"]) == ("Ica", "pasa", True) and tomate["enEtapa"] > 2
    assert (papa["estado"], papa["cuenta"], papa["enEtapa"]) == ("pasa", False, 0.0)


def test_una_semana_que_falta_detiene_la_lista(carpeta, tmp_path):
    """Cuatro semanas con una menos serían tres que dicen ser cuatro."""
    shutil.copytree(carpeta, tmp_path / "x")
    ruta = tmp_path / "x" / "clima-temperatura-estimada-alimento.csv.gz"
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        quedan = [x for x in f if "2026-12-14" not in x.split(",")[2:3]]
    with gzip.open(ruta, "wt", encoding="utf-8") as f:
        f.writelines(quedan)
    with pytest.raises(ValueError, match="papa-noche, 1501: faltan las semanas 2026-12-14"):
        pantalla.arma(tmp_path / "x", JUEVES)


def test_la_tabla_de_reglas_no_tiene_una_coma_de_mas():
    """Pasó el 1 de enero de 2027: un texto con coma y sin comillas dejó su segunda mitad fuera de la tabla."""
    for nombre in ("cultivos_limites.csv", "cultivos_limites_estudios.csv"):
        with open(lim.AQUI / nombre, encoding="utf-8", newline="") as f:
            assert len({len(x) for x in csv.reader(f)}) == 1, nombre


def test_ocho_meses_de_siembras_y_ninguna_ya_cosechada(carpeta):
    """La papa se cosecha cinco meses después: lo sembrado en abril se cosechó en setiembre, y todavía es noticia."""
    siembras = {c["siembra"] for c in _de(pantalla.arma(carpeta, JUEVES), "papa-noche")["cosechas"]}
    assert siembras == {f"2026-{m:02d}" for m in range(4, 10)}
