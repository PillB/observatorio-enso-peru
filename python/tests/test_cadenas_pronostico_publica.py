"""Del archivo de datos al pronóstico de la pantalla: qué se elige, qué se puede publicar y qué dice. Datos sintéticos."""

from __future__ import annotations

import csv
import gzip
import json
import shutil
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import documento  # noqa: E402
from enso.cadenas import pronostico_prueba as prueba  # noqa: E402
from enso.cadenas import pronostico_publica as publica  # noqa: E402
from enso.cadenas.pronostico_banco import Fila  # noqa: E402
from enso.cadenas.pronostico_notas import NIVELES  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Uso  # noqa: E402

LUNES, UN_DIA = date(2026, 12, 28), timedelta(days=1)
BIEN = {"juntos": {"en50": 50.0, "en80": 79.0, "en90": 90.0}, "cada": {a: 80.0 for a in documento.ALIMENTOS}, "cumple": True}


def _hecha(**cambia) -> dict:
    uno = {"origenes": 104, "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": 80.0}
    return {"modelo": "ultimo-dia+corrige", "clase": "simple", "firma": None, "rangos": BIEN, "acierto": {a: uno for a in documento.ALIMENTOS}, **cambia}


@pytest.fixture(scope="module")
def carpeta(tmp_path_factory):
    """Ocho años de precios que caminan al azar y de toneladas parejas, hasta el miércoles 30. El limón salta al triple ese miércoles."""
    d, azar = tmp_path_factory.mktemp("siea"), np.random.default_rng(6)
    dias = [date(2018, 12, 31) + n * UN_DIA for n in range((date(2026, 12, 30) - date(2018, 12, 31)).days + 1)]
    precio, ingreso = [], []
    for a in documento.ALIMENTOS:
        camina = np.exp(np.cumsum(azar.normal(0, 0.02, len(dias))))
        camina[-1] *= 3 if a == "limon" else 1
        precio += [[f"precio-mayor.{a}", "lima-mayor", x, f"{v:.4f}", x + UN_DIA] for x, v in zip(dias, camina) if x.weekday() < 6]
        ingreso += [[f"ingreso.{a}", "lima-mayor", x, 100 + x.weekday(), x + 2 * UN_DIA] for x in dias]
    origen = [[f"origen.{f[0].split('.')[1]}", "12", *f[2:]] for f in ingreso]  # todo de un departamento
    for nombre, filas in (("siea-precio-lima.csv.gz", precio), ("siea-ingreso.csv.gz", ingreso), ("siea-origen.csv.gz", origen)):
        with gzip.open(d / nombre, "wt", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])
    return d


def _pronostica(carpeta, **cambia) -> list[dict]:
    return publica.pronostica(publica.tabla(carpeta, "precio-mayor", Uso.PUBLICAR), "precio-mayor", LUNES, _hecha(**cambia))


def test_lo_que_sale_pasa_la_revision_de_la_pagina(carpeta, tmp_path):
    if not shutil.which("node"):
        pytest.skip("sin Node no corre la revisión de la página")
    (tmp_path / "partes").mkdir()
    (tmp_path / "partes" / "pronosticos.json").write_text(json.dumps({"pronosticos": _pronostica(carpeta)}), encoding="utf-8")
    doc = documento.con_partes(documento.arma(carpeta, date(2026, 12, 30), datetime(2026, 12, 31, 15, tzinfo=timezone.utc)), tmp_path / "partes")
    (tmp_path / "doc.json").write_text(json.dumps(doc), encoding="utf-8")
    assert len(doc["pronosticos"]) == 5 and documento.revisa(tmp_path / "doc.json") == ""


def test_parte_de_lo_que_se_sabia_el_lunes_y_no_del_salto_de_dos_dias_despues(carpeta):
    papa, limon = _pronostica(carpeta)[:2]
    with gzip.open(carpeta / "siea-precio-lima.csv.gz", "rt", encoding="utf-8") as f:
        sabado = next(float(x["valor"]) for x in csv.DictReader(f) if x["serie"] == "precio-mayor.limon" and x["fecha"] == "2026-12-26")
    assert limon["semanas"][0]["base"] == round(sabado, 2) == limon["semanas"][3]["p50"]
    assert [s["fecha"] for s in papa["semanas"]] == ["2027-01-03", "2027-01-10", "2027-01-17", "2027-01-24"] and papa["corte"] == "2026-12-27"


def test_la_probabilidad_de_subir_a_mano():
    q = np.exp(np.linspace(-0.18, 0.18, 19))  # el de 50 % en 1, y cada 5 % un paso de 0,02 en logaritmo
    # Subir 5 % es 0,0488: 2,44 pasos sobre la mitad, así que quedan arriba 50 - 12,2. Subir 10 % es 0,0953: 50 - 23,8.
    assert publica.pasa(q, 1.0) == {"5": 0.38, "10": 0.26}
    assert publica.pasa(q, 0.5) == {"5": 0.95, "10": 0.95} and len(NIVELES) == 19  # más allá del último cuantil no se inventa


def test_las_toneladas_se_comparan_con_la_ultima_semana_entera(carpeta):
    vista = publica.tabla(carpeta, "ingreso", Uso.PUBLICAR).vista(LUNES)
    assert publica.base_de(vista, "ingreso.papa", "lima-mayor") == 7 * 100 + 21  # la del 14, no la del 21, que el lunes venía a medias


@pytest.mark.parametrize("cambia, sale", [
    ({}, {"publicable": False, "motivo": publica.SIN_FIRMA}),
    ({"firma": "validación"}, {"publicable": True, "firma": "validación"}),
    ({"firma": "validación", "rangos": {**BIEN, "juntos": {**BIEN["juntos"], "en80": 73.1}, "cumple": False}},
     {"publicable": False, "motivo": "no cumplió los rangos pedidos: el de 80 % contuvo 73,1 de cada 100 en la prueba"}),
])
def test_sin_firma_o_sin_cumplir_no_se_publica_y_una_firma_no_lo_salva(cambia, sale):
    assert publica.firma_de(_hecha(**cambia)) == sale


def test_un_archivo_sin_uno_de_los_cinco_se_dice_por_su_nombre(carpeta, tmp_path):
    with gzip.open(carpeta / "siea-precio-lima.csv.gz", "rt", encoding="utf-8") as f, gzip.open(tmp_path / "siea-precio-lima.csv.gz", "wt", encoding="utf-8") as g:
        g.writelines(x for x in f if "tomate" not in x)
    with pytest.raises(DatosNoSirven, match="siea-precio-lima.csv.gz no trae precio-mayor.tomate"):
        publica.tabla(tmp_path, "precio-mayor", Uso.PUBLICAR)


def test_se_elige_el_de_menos_perdida_entre_los_que_cumplen():
    filas = [Fila(m, p, "x", None, 0, 0, 0, 1, 0) for m, p in (("rival", 0.01), ("a", 0.02), ("b", 0.03), ("c", 0.04))]
    def medidos(*cumplen):
        return {m: {"cumple": m in cumplen} for m in ("rival", "a", "b", "c")}
    assert prueba.elige(("c", "b", "a"), filas, medidos("rival", "b", "c")) == "b"
    assert prueba.elige(("c", "b", "a"), filas, medidos("rival")) == "a"
