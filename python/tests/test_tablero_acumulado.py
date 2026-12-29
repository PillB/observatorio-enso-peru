"""Lo sumado desde el 1 de noviembre (``ext_acumulado``): cada corte, cierre o huaico cuenta una vez, el día en que empezó."""

from __future__ import annotations

from datetime import date

import pytest

from enso.tablero import ext_acumulado, ext_serie
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso

AGUA = "codigo,inicio\n1,2026-12-01 11:00\n1,2026-12-01 11:00\n2,2026-12-03 08:00\n3,2027-01-11 07:00\n4,2026-12-29 01:00\n"
VIAS = "reporte,codigo,estado\n2026-12-20 18:00,A,interrumpido\n2026-12-21 18:00,A,interrumpido\n2026-12-21 18:00,B,restringido\n2026-12-22 18:00,B,interrumpido\n"
TABLA = """codigo,evento,fecha_evento,ocurrencia
A,HUAICO,2026-12-02,cayó en la vía
B,DERRUMBE,2026-12-03,por la activación de huaicos en la zona
C,DERRUMBE,2026-12-03,cayeron piedras
D,HUAICO,2026-10-30,antes de noviembre
"""
HOY = date(2026, 12, 29)


@pytest.fixture(autouse=True)
def sin_referencia(monkeypatch):
    monkeypatch.setattr(ext_acumulado, "referencia", dict)


def _suma(cual, lee, texto):
    return ext_acumulado.por_dia(cual, lee(texto.encode()), HOY)


def test_un_corte_repetido_cuenta_una_vez_y_ni_hoy_ni_lo_anunciado_cuentan():
    serie = _suma("agua-cortes:PE/nuevos", ext_acumulado.agua, AGUA)
    assert serie["desde"] == "2026-12-01" and len(serie["valores"]) == 28 and serie["valores"][:4] == [1, 0, 1, 0] and sum(serie["valores"]) == 2


def test_un_tramo_cerrado_varios_dias_cuenta_solo_el_primero():
    serie = _suma("vias:PE/nuevos", ext_acumulado.vias, VIAS)
    assert (serie["desde"], sum(serie["valores"]), serie["valores"][:3]) == ("2026-12-20", 2, [1, 0, 1])


def test_un_huaico_lo_dice_su_evento_o_su_relato_y_antes_de_noviembre_no_cuenta():
    serie = _suma("vias:PE/huaicos", ext_acumulado.huaicos, TABLA)
    assert (serie["desde"], sum(serie["valores"]), serie["valores"][:2]) == ("2026-12-02", 2, [1, 1])


def test_la_referencia_completa_noviembre_y_no_se_suma_a_los_dias_de_la_tabla(monkeypatch):
    monkeypatch.setattr(ext_acumulado, "referencia", lambda: {"agua-cortes-nuevos:PE": {"2025-11-02": 7, "2026-10-31": 90, "2026-11-01": 5, "2026-12-01": 50}})
    serie = _suma("agua-cortes:PE/nuevos", ext_acumulado.agua, AGUA)
    assert (serie["desde"], len(serie["valores"]), sum(serie["valores"])) == ("2026-11-01", 58, 7)
    assert serie["haceUnAno"][0] == 7 and serie["haceUnAno"][1] is None


def test_la_referencia_guardada_llega_desde_noviembre_y_trae_el_ano_pasado():
    ref = ext_serie.referencia()["agua-cortes-nuevos:PE"]
    assert all(d in ref for d in ("2025-11-02", "2025-12-28", "2026-11-01", "2026-11-30"))


def _ctx(hay: dict, estado: dict) -> Contexto:
    def pedir(clave, _url):
        if clave not in hay:
            raise FuenteCaida("no llegó")
        return hay[clave].encode()
    return Contexto(ahora=desde_iso("2026-12-29T17:00:00Z"), pedir=pedir, estado=estado)


def test_si_una_tabla_no_llega_queda_la_cuenta_anterior_y_se_dice():
    estado, fila, otra = {}, {"id": "vias:PE"}, {"id": "vias:PE"}
    assert len(ext_acumulado.lee(_ctx({"vias-mtc-historico.csv": VIAS}, estado))) == 3
    ext_acumulado.agrega(estado, [fila, {"id": "vias:20"}])
    assert len(ext_acumulado.lee(_ctx({}, estado))) == 4
    ext_acumulado.agrega(estado, [otra])
    assert otra == fila and list(otra["acumula"]) == ["nuevos"] and sum(otra["acumula"]["nuevos"]["valores"]) == 2


def test_una_tabla_cortada_no_se_lee():
    with pytest.raises(FuenteCaida):
        list(ext_acumulado.vias(b"reporte,codigo,estado\n2026-12-20 18:00,A\n"))
