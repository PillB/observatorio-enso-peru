"""Lo sumado desde el 1 de noviembre (``ext_acumulado``): cada corte, cierre o huaico cuenta una vez, el día en que empezó."""

from __future__ import annotations

from datetime import date

import pytest

from enso.tablero import ext_acumulado, ext_serie
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso

AGUA = "codigo,inicio,tipo\n1,2026-12-01 11:00,imprevista\n1,2026-12-01 11:00,imprevista\n2,2026-12-03 08:00,programada\n3,2027-01-11 07:00,programada\n4,2026-12-29 01:00,imprevista\n"
VIAS = "reporte,codigo,estado\n2026-12-20 18:00,A,interrumpido\n2026-12-21 18:00,A,interrumpido\n2026-12-21 18:00,B,restringido\n2026-12-22 18:00,B,interrumpido\n2026-12-29 08:00,A,normal\n"
TABLA = """codigo,evento,fecha_evento,ocurrencia,ultimo_reporte
A,HUAICO,2026-12-02,cayó en la vía,2026-12-29 dia
B,DERRUMBE,2026-12-03,por la activación de huaicos en la zona,2026-12-29 dia
C,DERRUMBE,2026-12-03,cayeron piedras,2026-12-29 dia
D,HUAICO,2026-10-30,antes de noviembre,2026-12-29 dia
"""
HOY = date(2026, 12, 29)


@pytest.fixture(autouse=True)
def sin_referencia(monkeypatch):
    monkeypatch.setattr(ext_acumulado, "referencia", dict)


def _suma(cual, lee, texto):
    return ext_acumulado.por_dia(cual, lee(texto.encode(), HOY), HOY)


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
    ext_acumulado.agrega(estado, [fila, {"id": "vias:20"}], HOY)
    assert len(ext_acumulado.lee(_ctx({}, estado))) == 4
    ext_acumulado.agrega(estado, [otra], HOY)
    assert otra == fila and list(otra["acumula"]) == ["nuevos"] and sum(otra["acumula"]["nuevos"]["valores"]) == 2


def test_una_tabla_cortada_no_se_lee():
    with pytest.raises(FuenteCaida):
        ext_acumulado.vias(b"reporte,codigo,estado\n2026-12-20 18:00,A\n", HOY)


LUZ = "registro,inicio,fin,lugares,ubigeos,empresa,motivo,causa,usuarios,registrado,repetido_de,retirado\n"


def _luz(n: int, inicio: str, motivo: str, desde: int, registrado: str = "2026-12-29 10:32:59") -> str:
    return "".join(f"{desde + k},{inicio},,LIMA,150101,E{k},{motivo},Terceros,10,{registrado},,no\n" for k in range(n))


@pytest.mark.parametrize("cual, lee, tabla, ultimo", [
    ("agua-cortes:PE/nuevos", ext_acumulado.agua, AGUA.replace("4,2026-12-29 01:00", "4,2026-12-25 01:00"), "2026-12-24"),
    ("vias:PE/nuevos", ext_acumulado.vias, VIAS.replace("2026-12-29", "2026-12-25"), "2026-12-24"),
    ("vias:PE/huaicos", ext_acumulado.huaicos, TABLA.replace("2026-12-29 dia", "2026-12-25 noche"), "2026-12-24"),
    ("luz-cortes:PE/nuevos", ext_acumulado.luz, LUZ + _luz(1, "2026-12-20 08:00:00", "Falla", 1, "2026-12-25 09:00:00"), "2026-12-24"),
])
def test_los_dias_que_una_tabla_no_llego_a_ver_no_son_ceros(cual, lee, tabla, ultimo):
    """Con la tabla detenida el 25, el último día completo es el 24: lo de después no se sabe, y no «no hubo ninguno»."""
    serie = _suma(cual, lee, tabla)
    desde = date.fromisoformat(serie["desde"])
    assert (date.fromisoformat(ultimo) - desde).days + 1 == len(serie["valores"])
    fila = {"id": cual.partition("/")[0]}
    ext_acumulado.agrega({"acumulado": {cual: serie}}, [fila], HOY)
    assert next(iter(fila["acumula"].values()))["atraso"] == 4


def test_una_cuenta_al_dia_no_lleva_atraso():
    fila = {"id": "agua-cortes:PE"}
    ext_acumulado.agrega({"acumulado": {"agua-cortes:PE/nuevos": _suma("agua-cortes:PE/nuevos", ext_acumulado.agua, AGUA)}}, [fila], HOY)
    assert "atraso" not in fila["acumula"]["nuevos"]


def test_una_falla_nacional_cuenta_todos_sus_registros_y_dice_cuantos_son_suyos():
    tabla = LUZ + _luz(65, "2026-12-26 00:04:00", "Rechazo de carga", 100) + _luz(3, "2026-12-26 15:00:00", "Falla", 300) + _luz(30, "2026-12-20 06:00:00", "Programado", 400)
    serie = _suma("luz-cortes:PE/nuevos", ext_acumulado.luz, tabla)
    assert sum(serie["valores"]) == 98
    assert serie["juntos"] == [{"dia": "2026-12-26", "cuantos": 65}]
