"""La carretera por donde llega el GLP al sur: cuándo figura cerrada, cuándo no se sabe y que no toca la cuenta de los grifos.

``vias-glp-2026-12-31-*``: las tres tablas de la rama ``data-vias-mtc`` del 31 de diciembre de 2026, con los 19 reportes del MTC que
traían. De la de vías quedan solo las columnas que se usan: las otras son relatos largos.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
from pathlib import Path

import pytest

import glp_muestra as m
from enso.tablero import glp, glp_via

REALES = Path(__file__).parent / "fixtures" / "tablero" / "externo"
TABLAS = {"vias": "vias_mtc.csv", "historico": "vias_mtc_historico.csv", "reportes": "vias_mtc_reportes.csv"}


def _reales() -> dict[str, list[dict]]:
    return {k: list(csv.DictReader(io.StringIO(gzip.decompress((REALES / f"vias-glp-2026-12-31-{k}.csv.gz").read_bytes()).decode("utf-8-sig")))) for k in TABLAS}


def _deja(carpeta: Path, tablas: dict[str, list[dict]]) -> Path:
    carpeta.mkdir(exist_ok=True)
    for k, filas in tablas.items():
        with open(carpeta / TABLAS[k], "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(filas[0]))
            w.writeheader()
            w.writerows(filas)
    return carpeta


def _hasta(reporte: str) -> dict[str, list[dict]]:
    """Las tablas como estaban cuando ese era el último reporte."""
    t = _reales()
    return t | {k: [f for f in t[k] if f["reporte"] <= reporte] for k in ("historico", "reportes")}


def _via(codigo="A", dep="Arequipa", ruta="PE-1S", ini="765", fin="766", tramo="Atico - Ocoña") -> dict:
    return {"codigo": codigo, "departamento": dep, "ruta": ruta, "tramo": tramo, "km_inicio": ini, "km_fin": fin}


OTRA = _via("OTRA", "Piura", "PE-1N", "900", "901", "Otra")


def _inventa(vias: list[dict], *reportes: tuple[str, dict[str, str]]) -> dict[str, list[dict]]:
    """Tablas inventadas: cada reporte es (cuándo, {código: estado}), con su resumen bien contado."""
    cuenta = lambda e, x: str(sum(v == x for v in e.values()))  # noqa: E731
    return {"vias": [*vias, OTRA], "historico": [{"reporte": r, "codigo": c, "estado": x} for r, e in reportes for c, x in (e | {"OTRA": "interrumpido"}).items()],
            "reportes": [{"reporte": r, "fuente": "x", "interrumpidos": cuenta(e | {"OTRA": "interrumpido"}, "interrumpido"), "restringidos": cuenta(e, "restringido")} for r, e in reportes]}


def _dice(tmp_path, tablas) -> dict:
    return glp_via.lee(_deja(tmp_path / "t", tablas))


CERRADA, PASO, NADA = {"A": "interrumpido"}, {"A": "restringido"}, {}
SEIS = ("2026-12-23 dia", "2026-12-23 noche", "2026-12-24 dia", "2026-12-24 noche", "2026-12-25 dia", "2026-12-25 noche")


def _corre(tmp_path, *estados, vias=None) -> dict:
    return _dice(tmp_path, _inventa(vias or [_via()], *zip(SEIS, estados)))


# --- Lo que pasó en diciembre ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("ultimo, estado, desde, km", [
    ("2026-12-23 dia", "abierta", None, None),
    ("2026-12-23 noche", "un_reporte", "2026-12-23", [722, 771]),
    ("2026-12-24 dia", "cerrada", "2026-12-23", [722, 771]),
    ("2026-12-24 noche", "reabriendo", None, [722, 771]),
    ("2026-12-25 dia", "cerrada", "2026-12-25", [762, 780]),
    ("2026-12-31 dia", "cerrada", "2026-12-25", [709, 782]),
])
def test_diciembre_de_2026_reporte_por_reporte(tmp_path, ultimo, estado, desde, km):
    """El 24 en la noche el MTC no dio ningún cierre y el 25 en la mañana volvieron: no se retira con uno solo, y «desde» no cuenta lo de antes."""
    d = _dice(tmp_path, _hasta(ultimo))
    assert (d["estado"], (d["desde"] or {}).get("dia"), d["km"]) == (estado, desde, km)
    assert d["reporte"] == dict(zip(("dia", "turno"), ultimo.split()))
    assert d["tramos"] == ([] if estado == "abierta" else ["Atico - Ocoña"])


def test_reabriendo_dice_cual_fue_el_ultimo_reporte_con_cierre(tmp_path):
    assert _dice(tmp_path, _hasta("2026-12-24 noche"))["hasta"] == {"dia": "2026-12-24", "turno": "dia"}


# --- La regla --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("estados, estado", [
    ([CERRADA], "un_reporte"),
    ([NADA, CERRADA], "un_reporte"),
    ([CERRADA, CERRADA], "cerrada"),
    ([CERRADA, NADA, CERRADA], "un_reporte"),
    ([CERRADA, NADA], "abierta"),
    ([CERRADA, CERRADA, NADA], "reabriendo"),
    ([CERRADA, CERRADA, NADA, CERRADA], "cerrada"),
    ([CERRADA, CERRADA, NADA, NADA], "abierta"),
    ([CERRADA, CERRADA, NADA, NADA, CERRADA], "un_reporte"),
    ([PASO, PASO, PASO], "abierta"),
    ([CERRADA, PASO], "abierta"),
])
def test_dos_reportes_seguidos_la_muestran_y_dos_la_retiran(tmp_path, estados, estado):
    assert _corre(tmp_path, *estados)["estado"] == estado


@pytest.mark.parametrize("ini, fin, dentro", [
    ("430", "439.999", False), ("430", "440", True), ("980", "990", True), ("980.001", "990", False),
    ("100", "1200", True), ("990", "430", True), ("700", "", True), ("100", "", False),
])
def test_los_bordes_del_tramo(tmp_path, ini, fin, dentro):
    assert (_corre(tmp_path, CERRADA, CERRADA, vias=[_via(ini=ini, fin=fin)])["estado"] == "cerrada") is dentro


@pytest.mark.parametrize("dep, ruta, es", [
    ("Arequipa", "PE-1S", True), ("Ica", "pe - 1s", True), ("Arequipa", "PE-1N", True),
    ("Piura", "PE-1N", False), ("Arequipa", "PE-1SD", False), ("Arequipa", "PE-30A", False), ("Piura", "PE-1S", False),
])
def test_solo_la_panamericana_sur_aunque_el_mtc_confunda_su_codigo(tmp_path, dep, ruta, es):
    """El 28 de diciembre de 2026 el MTC escribió PE-1N en Chala (Arequipa). La costanera, PE-1SD, es otra vía."""
    assert (_corre(tmp_path, CERRADA, CERRADA, vias=[_via(dep=dep, ruta=ruta)])["estado"] == "cerrada") is es


@pytest.mark.parametrize("segundo, estado", [("2026-12-25 noche", "cerrada"), ("2026-12-26 dia", "un_reporte")])
def test_dos_reportes_separados_por_dias_no_son_seguidos(tmp_path, segundo, estado):
    d = _dice(tmp_path, _inventa([_via()], ("2026-12-23 dia", CERRADA), (segundo, CERRADA)))
    assert d["estado"] == estado and d["desde"]["dia"] == ("2026-12-23" if estado == "cerrada" else "2026-12-26")


def test_un_aviso_viejo_no_sobrevive_a_un_hueco(tmp_path):
    d = _dice(tmp_path, _inventa([_via()], ("2026-12-10 dia", CERRADA), ("2026-12-10 noche", CERRADA), ("2026-12-20 dia", NADA)))
    assert d["estado"] == "abierta"


def test_los_tramos_van_de_norte_a_sur_y_sin_repetir(tmp_path):
    vias = [_via("A", ini="765"), _via("B", ini="610", fin="611", tramo="Chala  -  Atico"), _via("C", ini="770", fin="771.9")]
    todas = {"A": "interrumpido", "B": "interrumpido", "C": "interrumpido"}
    d = _corre(tmp_path, todas, todas, vias=vias)
    assert (d["tramos"], d["km"]) == (["Chala - Atico", "Atico - Ocoña"], [610, 771])


# --- Lo que no se sabe no es «abierta» -------------------------------------------------------------------------------

@pytest.mark.parametrize("falta", TABLAS)
def test_sin_una_tabla_no_hay_datos(tmp_path, falta):
    carpeta = _deja(tmp_path / "t", _hasta("2026-12-23 dia"))
    (carpeta / TABLAS[falta]).unlink()
    assert glp_via.lee(carpeta) == glp_via._vacia("sin_datos", motivo="no_llego")


def _sin_columna(t):
    t["vias"] = [{k: v for k, v in f.items() if k != "km_inicio"} for f in t["vias"]]


def _sin_filas(t):
    """El último reporte perdió más filas que las que el flujo suele juntar."""
    ultimo = t["reportes"][-1]["reporte"]
    suyas = [h for h in t["historico"] if h["reporte"] == ultimo and h["estado"] == "restringido"]
    t["historico"] = [h for h in t["historico"] if h not in suyas[:3]]


def _otra_corrida(t):
    t["historico"].append({"reporte": "2026-12-23 dia", "codigo": "VIALES-999999", "estado": "interrumpido"})


def _historico_adelantado(t):
    t["historico"].append(t["historico"][-1] | {"reporte": "2026-12-23 noche"})


@pytest.mark.parametrize("dano, motivo", [
    (_sin_columna, "formato"), (_sin_filas, "a_medias"), (_otra_corrida, "a_medias"), (_historico_adelantado, "a_medias"),
    (lambda t: t["reportes"][-1].update(reporte="23/12/2026"), "formato"),
    (lambda t: t["reportes"][-1].update(interrumpidos="varios"), "formato"),
    (lambda t: t["vias"][0].update(ruta="PE-1S", departamento="Marte"), "formato"),
])
def test_una_tabla_rota_no_sale_como_via_abierta(tmp_path, dano, motivo, capsys):
    t = _hasta("2026-12-23 dia")
    assert _dice(tmp_path, t)["estado"] == "abierta", "sin el daño, ese día no había cierres"
    dano(t)
    assert _dice(tmp_path, t) == glp_via._vacia("sin_datos", motivo=motivo)
    assert f"::warning::GLP, carretera: sin datos ({motivo})" in capsys.readouterr().out


@pytest.mark.parametrize("quita, estado", [(2, "abierta"), (3, "sin_datos")])
def test_el_resumen_puede_diferir_en_dos_filas_y_no_en_tres(tmp_path, quita, estado):
    t = _hasta("2026-12-23 dia")
    t["reportes"][-1]["interrumpidos"] = str(int(t["reportes"][-1]["interrumpidos"]) + quita)
    assert _dice(tmp_path, t)["estado"] == estado


def test_un_cierre_sin_kilometro_no_se_calla(tmp_path):
    """Podría estar en el tramo: no se dice que esté abierta. Si además hay otro cierre con su kilómetro, ese basta."""
    sin = _via("B", ini="", fin="")
    assert _corre(tmp_path, NADA, {"B": "interrumpido"}, vias=[sin])["motivo"] == "sin_km"
    ambas = {"A": "interrumpido", "B": "interrumpido"}
    assert _corre(tmp_path, ambas, ambas, vias=[_via(), sin])["estado"] == "cerrada"
    for entre in ([{"B": "interrumpido"}], [NADA, {"B": "interrumpido"}]):  # ese reporte no cuenta como uno sin cierres
        assert _corre(tmp_path, CERRADA, CERRADA, *entre, NADA, vias=[_via(), sin])["estado"] == "reabriendo"


def test_un_reporte_del_pais_sin_ningun_tramo_es_via_abierta(tmp_path):
    t = _inventa([_via()], ("2026-12-23 dia", NADA), ("2026-12-23 noche", NADA))
    t["historico"] = [h for h in t["historico"] if h["reporte"] == "2026-12-23 dia"]
    t["reportes"][-1] |= {"interrumpidos": "0", "restringidos": "0"}
    assert _dice(tmp_path, t)["estado"] == "abierta"


# --- Lo que se publica -----------------------------------------------------------------------------------------------

def _sitio(tmp_path, vias) -> dict:
    glp.sitio(argparse.Namespace(doc=tmp_path / "no-hay.json", vias=vias, salida=tmp_path / "s.json"))
    return json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("ultimo", ["2026-12-23 dia", "2026-12-23 noche", "2026-12-24 noche", "2026-12-31 dia", None])
def test_lo_que_se_publica_cumple_su_contrato_y_no_cambia_la_cuenta_de_los_grifos(tmp_path, ultimo):
    doc = _sitio(tmp_path, _deja(tmp_path / "t", _hasta(ultimo)) if ultimo else tmp_path / "no-llego")
    assert m.fallas(doc) == []
    assert doc.pop("via")["estado"] and doc == glp.inicial()


@pytest.mark.parametrize("config, sale, trae", [
    ('{"encendida": true, "carretera": true}', "bien", True), ('{"encendida": true, "carretera": false}', "bien", False),
    ('{"encendida": true}', "bien", False), ('{"encendida": false, "carretera": true}', "apagado", False),
])
def test_la_carretera_se_apaga_sola_y_tambien_con_la_senal(tmp_path, monkeypatch, config, sale, trae):
    (tmp_path / "c.json").write_text(config, encoding="utf-8")
    monkeypatch.setattr(glp.encendida, "__defaults__", (tmp_path / "c.json",))
    doc = _sitio(tmp_path, _deja(tmp_path / "t", _hasta("2026-12-31 dia")))
    assert (doc["estado"], "via" in doc) == (sale, trae) and m.fallas(doc) == []


def test_hoy_la_carretera_esta_encendida():
    assert glp.encendida(clave="carretera")
