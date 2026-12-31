"""Lo sumado desde el 1 de noviembre (``ext_acumulado``): cada corte, cierre o huaico cuenta una vez, el día en que empezó."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from enso.tablero import ext_acumulado, ext_serie
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso

AGUA = "codigo,inicio,tipo\n1,2026-12-01 11:00,imprevista\n1,2026-12-01 11:00,imprevista\n2,2026-12-03 08:00,programada\n3,2027-01-11 07:00,programada\n4,2026-12-29 01:00,imprevista\n".replace("\n", ",E,1,x,m,completo\n").replace(
    "tipo,E,1,x,m,completo", "tipo,empresa,ubigeo,retorno_previsto,motivo,estado_registro")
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


def test_el_corte_que_su_empresa_volvio_a_anotar_cuenta_una_vez_desde_noviembre():
    """El 079644 (incompleto, «desde el 25») y el 079645 (completo, «desde el 27») son uno: queda el del 27."""
    otra_vez = AGUA + "79644,2026-12-25 13:45,imprevista,S,8,y,m,incompleto\n79645,2026-12-27 13:45,imprevista,S,8,y,m,completo\n"
    dias = ext_acumulado.agua(otra_vez.encode(), HOY).dias
    assert (dias.count(date(2026, 12, 25)), dias.count(date(2026, 12, 27))) == (0, 1)
    dos = ext_acumulado.agua(otra_vez.replace("m,incompleto", "m,completo").encode(), HOY).dias
    assert len(dos) == len(dias) + 1, "dos completos son dos cortes"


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


@pytest.mark.parametrize("suelto, dia_suelto", [("2026-12-25 23:55:00", 1), ("2026-12-26 00:05:00", 0), ("2026-12-25 23:40:00", 0)])
def test_un_corte_suelto_justo_antes_no_parte_la_falla(suelto, dia_suelto):
    """Con uno nueve minutos antes salían 25 el día 25 y 41 el 26: el grupo se contaba desde el primero."""
    tabla = LUZ + _luz(1, suelto, "Falla", 1) + _luz(24, "2026-12-26 00:04:00", "Rechazo de carga", 100) + _luz(41, "2026-12-26 00:06:00", "Rechazo de carga", 200)
    juntos = {j["dia"]: j["cuantos"] for j in _suma("luz-cortes:PE/nuevos", ext_acumulado.luz, tabla)["juntos"]}
    assert juntos.get("2026-12-25", 0) == dia_suelto and juntos["2026-12-26"] == 65 + (suelto == "2026-12-26 00:05:00")


def _periodos(**mas) -> dict:
    return {"semana": {"valor": 4200, "desde": "2026-12-22", "hasta": "2026-12-28", **mas}}


@pytest.mark.parametrize("periodos, vale", [
    (_periodos(), True), (_periodos(minimo=True, nota="sin confirmar"), True), (_periodos(nota=""), False), (_periodos(nota="x" * 61), False),
    (_periodos(minimo=False), False), (_periodos(valor=None), False), (_periodos(hasta="2026-13-39"), False), (_periodos(hasta="2026-12-00"), False), ({"anio": _periodos()["semana"]}, False), ({}, False),
])
def test_el_contrato_acepta_la_cifra_ya_calculada_de_un_periodo(periodos, vale):
    esquema = json.loads((Path(__file__).parents[2] / "docs/tablero/contrato/externo.schema.json").read_text(encoding="utf-8"))
    suyo = {**esquema["properties"]["indicadores"]["items"]["properties"]["periodos"], "$defs": esquema["$defs"]}
    assert Draft202012Validator(suyo).is_valid(periodos) == vale


def test_por_departamento_cuenta_los_mismos_hechos_y_lo_que_solo_se_sabe_del_pais_no_se_reparte(monkeypatch):
    monkeypatch.setattr(ext_acumulado, "referencia", lambda: {"agua-cortes-nuevos:PE": {"2026-11-01": 5}})
    tabla = "codigo,inicio,tipo,empresa,ubigeo,retorno_previsto,motivo,estado_registro\n" + "".join(
        f"{n},{dia} 11:00,imprevista,E,{ubigeo},x{n},m,completo\n" for n, dia, ubigeo in ((1, "2026-12-26", "150103"), (2, "2026-12-28", "150101"), (3, "2026-12-28", "200101"), (4, "2026-12-29", "200101")))
    serie = _suma("agua-cortes:PE/nuevos", ext_acumulado.agua, tabla)
    assert (serie["desde"], sum(serie["valores"])) == ("2026-11-01", 8)
    assert serie["deptos"] == {"desde": "2026-12-26", "son": {"15": [1, 0, 1], "20": [0, 0, 1]}}


def test_un_corte_de_luz_que_toca_dos_departamentos_cuenta_en_los_dos():
    tabla = LUZ + _luz(1, "2026-12-27 10:00:00", "Falla", 1).replace("150101", "150101; 200101")
    serie = _suma("luz-cortes:PE/nuevos", ext_acumulado.luz, tabla)
    assert (sum(serie["valores"]), {d: sum(v) for d, v in serie["deptos"]["son"].items()}) == (1, {"15": 1, "20": 1})


def test_el_departamento_de_una_via_sale_de_la_otra_tabla_y_sin_ella_queda_el_total():
    donde = "codigo,departamento\nA,Piura\nB,Lima\n"
    cuenta = ext_acumulado.vias(VIAS.encode(), HOY)._replace(donde=ext_acumulado._donde_las_vias(VIAS.encode(), donde.encode()))
    assert {d: sum(v) for d, v in ext_acumulado.por_dia("vias:PE/nuevos", cuenta, HOY)["deptos"]["son"].items()} == {"15": 1, "20": 1}
    sin = {ext_acumulado.HISTORICO.rpartition("/")[2]: VIAS}

    def pedir(_clave, url):
        if (nombre := url.rpartition("/")[2]) not in sin:
            raise FuenteCaida("no llegó")
        return sin[nombre].encode()
    ctx = Contexto(desde_iso("2026-12-29T17:00:00Z"), pedir, {})
    ext_acumulado.lee(ctx)
    serie = ctx.estado["acumulado"]["vias:PE/nuevos"]
    assert sum(serie["valores"]) == 2 and "deptos" not in serie


@pytest.mark.parametrize("deptos, vale", [({"desde": "2026-12-01", "son": {"15": [1, 0]}}, True), ({"desde": "2026-12-01", "son": {"26": [1]}}, False), ({"son": {"15": [1]}}, False)])
def test_el_contrato_acepta_el_reparto_por_departamento(deptos, vale):
    raiz = json.loads((Path(__file__).resolve().parents[2] / "docs/tablero/contrato/externo.schema.json").read_text())
    dia = {"desde": "2026-12-01", "dias": 1, "valores": [1, 0], "deptos": deptos}
    assert Draft202012Validator({"$ref": "#/$defs/porDia", "$defs": raiz["$defs"]}).is_valid(dia) is vale


def test_un_huaico_en_un_departamento_que_no_se_reconoce_cuenta_en_el_pais():
    tabla = "codigo,evento,fecha_evento,ocurrencia,ultimo_reporte,departamento\n" + "".join(
        f"{c},HUAICO,2026-12-0{n},x,2026-12-29 dia,{dep}\n" for n, (c, dep) in enumerate((("A", "PIURA - TUMBES"), ("B", "PIURA"), ("C", "")), 1))
    serie = _suma("vias:PE/huaicos", ext_acumulado.huaicos, tabla)
    assert sum(serie["valores"]) == 3
    assert {d: sum(v) for d, v in serie["deptos"]["son"].items()} == {"20": 1}


@pytest.mark.parametrize("ubigeo", ["", "990101", "1"])
def test_un_corte_de_agua_con_un_distrito_que_no_existe_no_va_a_ningun_departamento(ubigeo):
    """Con un código fuera del contrato, el sitio rechazaría el documento entero."""
    cabeza = "codigo,inicio,tipo,empresa,ubigeo,retorno_previsto,motivo,estado_registro\n"
    serie = _suma("agua-cortes:PE/nuevos", ext_acumulado.agua, f"{cabeza}1,2026-12-26 11:00,imprevista,E,{ubigeo},x,m,completo\n2,2026-12-29 11:00,imprevista,E,150101,y,m,completo\n3,2026-12-27 11:00,imprevista,F,150101,z,m,completo\n")
    assert serie["valores"][-3:] == [1, 1, 0] and serie["deptos"] == {"desde": "2026-12-27", "son": {"15": [1, 0]}}
