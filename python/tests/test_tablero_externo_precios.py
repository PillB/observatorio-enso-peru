"""Precios diarios de alimentos en Lima (``ext_precios``). Los textos son de los boletines reales del MIDAGRI del 28 de diciembre de 2026,
sacados con ``pdftotext -layout``; los valores esperados se leyeron en los PDF, no en el lector."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from enso.tablero import ext_precios, ext_serie
from enso.tablero.ext_base import FuenteCaida, desde_iso, pedir_de
from tests.test_tablero_externo_servicios import con

PRECIOS = Path(__file__).resolve().parent / "fixtures/tablero/externo-precios"
AHORA, DIA = "2026-12-29T03:00:00Z", date(2026, 12, 28)
RESPUESTAS = {k: pedir_de(PRECIOS)(k, "").decode() for k in (
    "midagri-gmml.pdf", "midagri-aves.pdf", "midagri-lista-gmml.html", "midagri-lista-aves.html", "midagri-mes-gmml.html", "midagri-mes-aves.html")}
GMML, AVES = RESPUESTAS["midagri-gmml.pdf"], RESPUESTAS["midagri-aves.pdf"]


def lee(cambios: dict | None = None, ahora: str = AHORA, estado: dict | None = None):
    return con(ext_precios.precios, {**RESPUESTAS, **(cambios or {})}, ahora, estado)


def _cambia(texto: str, antes: str, despues: str) -> str:
    assert texto.count(antes) == 1, antes
    return texto.replace(antes, despues)


def _linea(producto: str) -> str:
    return next(r for r in GMML.splitlines() if r.strip().startswith(producto))


def test_los_precios_del_28_de_diciembre_en_soles_por_kilo():
    """El limón: 77,50 la bolsa de 45 kilos. El tomate: 105,00 el cajón de 27."""
    ids, lectura, _ = lee()
    assert {k[7:-3]: i["valor"] for k, i in ids.items() if "cambio" not in k} == {
        "papa": 4.25, "cebolla": 2.68, "limon": 1.72, "tomate": 3.89, "zanahoria": 2.23, "pollo": 7.4}
    assert "77.50" in _linea("Limon Sutil Bolsa") and "105.00" in _linea("Tomate"), "lo que dice el boletín"
    assert ids["precio-papa:15"]["datosHasta"] == "2026-12-28T11:00:00Z" and lectura.avisos == []


HACE_CUATRO = {"2026-11-24": 1.71, "2026-11-25": 1.84, "2026-11-26": 1.83, "2026-11-27": 2.0, "2026-11-30": 2.08}
ULTIMOS = {"2026-12-22": 4.43, "2026-12-23": 4.13, "2026-12-24": 4.1}


def _con(dias: dict) -> dict:
    return {"series": {"semanas": {}, "dias": {"precio-papa:15": {d: [v, 0] for d, v in dias.items()}}}}


def test_el_cambio_compara_el_promedio_de_siete_dias_con_el_de_cuatro_semanas_antes():
    """Papa, con el 4,25 del 28: 4,2275 contra 1,892. Un día contra otro, de 2,08 a 4,25, daba +104,3 %."""
    assert {d: ext_serie.referencia()["precio-papa:15"][d] for d in HACE_CUATRO} == HACE_CUATRO
    ids, *_ = lee(estado=_con(ULTIMOS))
    assert ids["precio-papa-cambio:15"]["valor"] == 123.4 and ids["precio-papa-cambio:15"]["nombre"].endswith("promedio de 7 días (4 boletines) frente al de cuatro semanas antes (5)")


def test_un_salto_de_un_dia_no_mueve_el_cambio_de_golpe(monkeypatch):
    """El 1 de diciembre la papa pasó de 2,08 a 2,43. Con un día más bajo o más alto hace cuatro semanas, el cambio apenas se mueve."""
    monkeypatch.setattr(ext_precios, "referencia", dict)
    salen = [ext_precios._cambio("x", {d: [v, 0] for d, v in {**HACE_CUATRO, **ULTIMOS, "2026-11-30": uno}.items()}, DIA, 4.25) for uno in (2.08, 2.43)]
    assert salen == [(123.4, 4, 5), (115.5, 4, 5)]


@pytest.mark.parametrize("quitar, sale", [
    ((), (123.4, 4, 5)), (("2026-11-24", "2026-11-25"), (114.6, 4, 3)), (("2026-11-24", "2026-11-25", "2026-11-26"), None), (("2026-12-22", "2026-12-23"), None)])
def test_con_menos_de_tres_boletines_no_hay_cambio(monkeypatch, quitar, sale):
    monkeypatch.setattr(ext_precios, "referencia", dict)
    dias = {d: [v, 0] for d, v in {**HACE_CUATRO, **ULTIMOS}.items() if d not in quitar}
    assert ext_precios._cambio("x", dias, DIA, 4.25) == sale


def test_el_dia_de_hace_35_y_el_de_hace_siete_no_entran(monkeypatch):
    monkeypatch.setattr(ext_precios, "referencia", dict)
    dias = {d: [v, 0] for d, v in {**HACE_CUATRO, **ULTIMOS, "2026-11-23": 90, "2026-12-01": 90, "2026-12-21": 90}.items()}
    assert ext_precios._cambio("x", dias, DIA, 4.25) == (123.4, 4, 5)


@pytest.mark.parametrize("cambios, dice", [
    (lambda: {"midagri-gmml.pdf": GMML.replace("28 de diciembre", "27 de diciembre")}, "fecha de su nombre"),
    (lambda: {"midagri-gmml.pdf": _cambia(GMML, _linea("Zanahoria"), "")}, "sin fila: zanahoria"),
    (lambda: {"midagri-gmml.pdf": _cambia(GMML, _linea("Tomate"), _linea("Tomate").replace("27.00", "0.27"))}, "tomate: S/ 388"),
])
def test_un_boletin_que_no_cuadra_se_dice_y_no_da_precios(cambios, dice):
    ids, lectura, _ = lee(cambios())
    assert {k for k in ids if "cambio" not in k} == {"precio-pollo:15"} and dice in lectura.avisos[0][1]


def test_un_producto_sin_precio_hoy_no_toma_el_de_ayer():
    fila = _linea("Papa Blanca")
    ids, *_ = lee({"midagri-gmml.pdf": _cambia(GMML, fila, fila.replace("4.25", "   :"))})
    assert "precio-papa:15" not in ids and "precio-cebolla:15" in ids


def test_el_pollo_sale_de_la_portada_del_boletin_de_aves():
    with pytest.raises(FuenteCaida, match="ya no abre"):
        ext_precios.lee_aves(AVES.replace("Precio promedio por kg", "Precio"), DIA)


def test_cada_boletin_se_baja_una_vez_y_si_falla_sigue_el_anterior_hasta_vencer():
    estado: dict = {}
    assert sum(k.endswith(".pdf") for k in lee(estado=estado)[2]) == 2
    assert not any(k.endswith(".pdf") for k in lee(estado=estado)[2])
    caido = {k: FuenteCaida("no respondió") for k in RESPUESTAS}
    ids, lectura, _ = lee(caido, "2027-01-03T10:00:00Z", estado)
    assert ids["precio-papa:15"]["estado"] == "vigente" and "no respondió" in lectura.avisos[0][1]
    ids, *_ = lee(caido, "2027-01-03T12:00:00Z", estado)
    assert ids["precio-papa:15"]["motivo"] == "El último boletín es el del 28/12"
    with pytest.raises(FuenteCaida, match="ningún boletín"):
        lee(caido)


def test_la_serie_da_el_promedio_de_cada_semana_y_el_del_anio_pasado():
    ids, *_ = lee(estado=(estado := {}))
    ext_serie.agrega(estado, list(ids.values()), desde_iso(AHORA))
    serie, ref = ids["precio-papa:15"]["serie"], ext_serie.referencia()["precio-papa:15"]
    ultima = [v for d, v in ref.items() if "2026-12-20" <= d <= "2026-12-26"]
    assert (serie["desde"], serie["dias"], len(serie["valores"])) == ("2026-11-01", 7, 8) and len(ultima) >= 3
    assert serie["valores"][-1] == round(sum(ultima) / len(ultima), 2) and serie["haceUnAno"][-1] < 1
    assert estado["series"]["dias"]["precio-papa:15"]["2026-12-28"][0] == 4.25, "lo leído hoy queda para la semana que viene"


def test_la_referencia_solo_trae_precios_posibles():
    suyas = {k: v for k, v in ext_serie.referencia().items() if k.startswith("precio-")}
    assert set(suyas) == {f"precio-{p}:15" for p in ext_precios.DICE} == set(ext_serie.PROMEDIOS) - {"camas-dengue-ocupadas:PE", "mercado-total:15"}
    assert all(ext_precios.CREIBLE[0] < n < 10 and len(v) > 140 for v in suyas.values() for n in v.values()), json.dumps(list(suyas))
