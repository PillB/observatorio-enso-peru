"""Del archivo de datos al pronóstico de la pantalla: qué se elige, qué se puede publicar y qué dice. Datos sintéticos."""

from __future__ import annotations

import csv
import gzip
import json
import shutil
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import calor, documento  # noqa: E402
from enso.cadenas import pronostico_prueba as prueba  # noqa: E402
from enso.cadenas import pronostico_publica as publica  # noqa: E402
from enso.cadenas.pronostico_banco import Fila  # noqa: E402
from enso.cadenas.pronostico_firma import con_firma  # noqa: E402
from enso.cadenas.pronostico_notas import NIVELES  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Uso  # noqa: E402

LUNES, UN_DIA = date(2026, 12, 28), timedelta(days=1)
BIEN = {"juntos": {"en50": 50.0, "en80": 79.0, "en90": 90.0}, "cada": {a: 80.0 for a in documento.ALIMENTOS}, "cumple": True}


def _hecha(**cambia) -> dict:
    uno = {"origenes": 104, "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": 80.0}
    return {"modelo": "ultimo-dia+corrige", "clase": "simple", "firma": None, "rangos": BIEN, "acierto": {a: uno for a in documento.ALIMENTOS}, **cambia}


def _clima(d) -> list[list]:
    """Una semana de noches en los valles de Lima, y las hectáreas con que pesan: el documento no se arma sin ellas."""
    (d / calor.HECTAREAS).write_text("lugar,alimento,hectareas_2012\n" + "".join(f"{v},papa,1\n" for v in calor.VALLES), encoding="utf-8")
    return [[calor.SERIE, v, LUNES - 7 * UN_DIA, 20.0, LUNES] for v in calor.VALLES]


@pytest.fixture(scope="module")
def carpeta(tmp_path_factory):
    """Ocho años de precios que caminan al azar y de toneladas parejas, hasta el miércoles 30. El limón salta al triple ese miércoles."""
    d, azar = tmp_path_factory.mktemp("siea"), np.random.default_rng(6)
    dias = [date(2018, 12, 31) + n * UN_DIA for n in range((date(2026, 12, 30) - date(2018, 12, 31)).days + 1)]
    precio, ingreso = [], []
    for a in documento.ALIMENTOS:
        camina = np.exp(np.cumsum(azar.normal(0, 0.02, len(dias))))
        camina[-1] *= 3 if a == "limon" else 1
        for s in {a, documento.VARIEDAD[a][0]}:
            precio += [[f"precio-mayor.{s}", "lima-mayor", x, f"{v:.4f}", x + UN_DIA] for x, v in zip(dias, camina) if x.weekday() < 6]
        ingreso += [[f"ingreso.{a}", "lima-mayor", x, 100 + x.weekday(), x + 2 * UN_DIA] for x in dias]
    origen = [[f"origen.{f[0].split('.')[1]}", "12", *f[2:]] for f in ingreso]  # todo de un departamento
    for nombre, filas in (("siea-precio-lima.csv.gz", precio), ("siea-ingreso.csv.gz", ingreso), ("siea-origen.csv.gz", origen), (calor.TEMPERATURA, _clima(d))):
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
    ({"firma": "validación", "dibuja": [80]}, {"publicable": True, "firma": "validación", "rangos": [80]}),
    ({"firma": "validación", "rangos": {**BIEN, "juntos": {**BIEN["juntos"], "en80": 73.1}, "cumple": False}},
     {"publicable": False, "motivo": "no cumplió los rangos pedidos: el de 80 % contuvo 73,1 de cada 100 en la prueba"}),
])
def test_sin_firma_o_sin_cumplir_no_se_publica_y_una_firma_no_lo_salva(cambia, sale):
    assert publica.firma_de(_hecha(**cambia)) == sale


def _firma(**cambia) -> dict:
    cada = {a: 70.0 + n for n, a in enumerate(documento.ALIMENTOS)}
    return {"modelo": "ultimo-dia+corrige", "clase": "simple", "firma": "quien valida", "rangos": {"juntos": {"en80": 81.0}, "cada": cada, "cumple": True}, "origenes": 150,
            "crisis": {"episodios": 5, "cobertura80": 74.1}, "finDeAnio": {"cobertura80": 83.1}, "dibuja": [80, 90], "vence": "2027-01-25",
            "ahora": {a: {"desde": "2026-11-30", "casos": 14, "cobertura80": 29.0 + n} for n, a in enumerate(documento.ALIMENTOS)}, **cambia}


def test_la_firma_trae_la_nota_del_examen_y_no_la_de_la_eleccion():
    sale = con_firma(_hecha(), _firma(), LUNES)
    assert sale["firma"] == "quien valida" and sale["dibuja"] == [80, 90] and sale["rangos"]["juntos"]["en80"] == 81.0
    assert sale["acierto"]["limon"] == {"origenes": 150, "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": 71.0, "crisis": {"episodios": 5, "cobertura80": 74.1},
                                        "finDeAnio": {"cobertura80": 83.1}, "ahora": {"desde": "2026-11-30", "casos": 14, "cobertura80": 30.0}}


@pytest.mark.parametrize("firma, origen", [
    (_firma(modelo="otra"), LUNES), (_firma(clase="modelo"), LUNES), (_firma(), date(2027, 1, 25)), (None, LUNES),
], ids=["otra regla", "otra clase", "vencida", "sin firma"])
def test_una_firma_de_otra_cosa_o_vencida_no_vale(firma, origen):
    assert con_firma(_hecha(), firma, origen) == _hecha()
    assert con_firma(_hecha(), _firma(), date(2027, 1, 24))["firma"] == "quien valida"


def test_una_firma_incompleta_es_un_error_y_dice_que_le_falta():
    firma = _firma()
    del firma["ahora"]
    with pytest.raises(ValueError, match="la firma de ultimo-dia.corrige no trae ahora"):
        con_firma(_hecha(), firma, LUNES)


@pytest.mark.skipif(not shutil.which("node"), reason="la revisión de la página corre en Node")
def test_firmado_se_publica_menos_el_que_ya_se_salio(carpeta, tmp_path):
    """El limón saltó al triple el miércoles: con firma y todo, ese no va."""
    listos = publica.pronostica(publica.tabla(carpeta, "precio-mayor", Uso.PUBLICAR), "precio-mayor", LUNES, con_firma(_hecha(), _firma(), LUNES))
    (tmp_path / "partes").mkdir()
    (tmp_path / "partes" / "p.json").write_text(json.dumps({"pronosticos": listos}), encoding="utf-8")
    doc = documento.con_partes(documento.arma(carpeta, date(2026, 12, 30), datetime(2026, 12, 31, 15, tzinfo=timezone.utc)), tmp_path / "partes")
    (tmp_path / "doc.json").write_text(json.dumps(doc), encoding="utf-8")
    assert documento.revisa(tmp_path / "doc.json") == ""
    assert {p["nodo"]: p["publicable"] for p in doc["pronosticos"]} == {f"precio-{a}": a != "limon" for a in documento.ALIMENTOS}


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
