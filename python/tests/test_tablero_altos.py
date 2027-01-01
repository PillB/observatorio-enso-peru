"""Qué ríos, distritos con aviso y lagunas estuvieron altos cada día (``ext_altos``). Las cuentas están hechas a mano."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from enso.tablero import ext_altos, externo

UNO = datetime(2026, 12, 30, 17, tzinfo=timezone.utc)


def _fila(id_, nivel, codigo, nombre, rango, estado="vigente", valor=1):
    return {"id": id_, "ambito": {"nivel": nivel, "codigo": codigo, "nombre": nombre}, "nivel": None if rango is None else {"rango": rango}, "estado": estado, "valor": valor}


def rio(codigo, rango, dep="Piura", estado="vigente"):
    return _fila(f"rio-estacion:{codigo}", "estacion", codigo, f"Puente {codigo} ({dep})", rango, estado)


def distrito(codigo, rango):
    return _fila(f"aviso-quebradas:{codigo}", "distrito", codigo, "X", rango)


def pais(cuantos=1, estado="vigente"):
    return [_fila("rio-umbral:PE", "nacional", "PE", "Perú", 3), _fila("quebradas-distritos:PE", "nacional", "PE", "Perú", None, estado, cuantos)]


def corre(*dias):
    """Una corrida por (días desde el 30 de diciembre, filas); devuelve la memoria y las filas del país de la última."""
    estado = {}
    for n, filas in dias:
        todas = [*pais(), *filas]
        ext_altos.agrega(estado, todas, UNO + timedelta(days=n))
    return estado, {i["id"]: i.get("altos") for i in todas}


def test_un_rio_alto_tres_dias_cuenta_una_vez_y_con_su_peor_nivel():
    _, por = corre((0, [rio("1", 2), rio("2", 1)]), (1, [rio("1", 3), rio("2", 0)]), (2, [rio("1", 2), rio("3", 2, "Tumbes")]))
    assert por["rio-umbral:PE"]["temporada"] == {"valor": 2, "rojos": 1, "desde": "2026-12-30", "hasta": "2027-01-01", "deptos": {"20": 1, "24": 1}}


def test_la_semana_son_siete_dias_y_el_octavo_ya_no_entra():
    dias = [(n, [rio("1", 3 if n == 0 else 0), rio("2", 2 if n == 1 else 0)]) for n in range(8)]
    _, por = corre(*dias)
    assert (por["rio-umbral:PE"]["semana"]["valor"], por["rio-umbral:PE"]["mes"]["valor"]) == (1, 2)
    assert por["rio-umbral:PE"]["semana"]["desde"] == "2026-12-31" and "minimo" not in por["rio-umbral:PE"]["semana"]


def test_lo_de_antes_sale_solo_con_todos_sus_dias_leidos_y_los_dos_meses_cuando_hay_tantos():
    """Nueve días desde el 30: los de la última semana van del 1 al 7, y antes solo hubo dos. A los catorce sí hay otra semana entera."""
    alto = lambda n: [rio("1", 3 if n < 3 else 0), rio("2", 2 if n == 4 else 0), rio("3", 3 if n > 9 else 0)]  # noqa: E731
    dias = [(n, alto(n)) for n in range(56)]
    de = lambda hasta, fuera=(): corre(*[d for d in dias[:hasta] if d[0] not in fuera])[1]["rio-umbral:PE"]  # noqa: E731
    assert "antes" not in de(9)["semana"]
    assert (de(14)["semana"]["valor"], de(14)["semana"]["antes"]) == (1, 2)
    assert "antes" not in de(14, fuera=(3,))["semana"]
    assert "bimestre" not in de(55) and "antes" not in de(56)["bimestre"]
    assert (de(56)["bimestre"]["valor"], de(56)["bimestre"]["desde"]) == (3, "2026-12-30")


def test_en_un_mismo_dia_queda_lo_mas_alto_aunque_despues_baje():
    estado, por = corre((0, [rio("1", 3)]), (0.1, [rio("1", 2)]), (0.2, [rio("1", 0)]))
    assert estado["altos"]["rios"]["son"] == {"20:1": "3"} and por["rio-umbral:PE"]["semana"]["rojos"] == 1


@pytest.mark.parametrize("dos", [[], [rio("1", 3, estado="atrasado")]])
def test_un_dia_que_no_se_leyo_no_es_un_dia_sin_ninguno(dos):
    estado, por = corre((0, [rio("1", 2)]), (1, dos), (2, [rio("1", 0)]))
    assert estado["altos"]["rios"]["leidos"] == "101"
    assert por["rio-umbral:PE"]["semana"] == {"valor": 1, "rojos": 0, "desde": "2026-12-30", "hasta": "2027-01-01", "deptos": {"20": 1}, "minimo": True}


def test_sin_ningun_aviso_de_huaico_el_dia_si_se_leyo_y_si_la_fuente_cayo_no():
    estado = {}
    for n, filas in enumerate([[*pais(), distrito("200104", 2)], pais(0), pais(0, "sin_dato")]):
        ext_altos.agrega(estado, filas, UNO + timedelta(days=n))
    assert estado["altos"]["quebradas"] == {"desde": "2026-12-30", "leidos": "11", "son": {"20:200104": "2"}}


def test_las_lagunas_se_anotan_desde_amarillo():
    laguna = [_fila(f"laguna:{c}", "estacion", c, f"{c} ({d})", r) for c, d, r in (("PALC", "Áncash", 1), ("CARH", "Huánuco", 0))]
    estado, _ = corre((0, laguna))
    assert estado["altos"]["lagunas"]["son"] == {"02:PALC": "1"}


def test_si_no_se_puede_anotar_el_documento_sale_igual_y_se_dice(monkeypatch):
    def cae(*_):
        raise ValueError("x")

    monkeypatch.setattr(ext_altos, "agrega", cae)
    ctx = externo.Contexto(UNO, None, {})
    assert [e["code"] for e in externo._con_altos(ctx, [])] == ["tablero-lector-roto"]


def test_el_contrato_acepta_lo_que_arma_el_robot():
    raiz = json.loads((Path(__file__).resolve().parents[2] / "docs/tablero/contrato/externo.schema.json").read_text(encoding="utf-8"))
    contrato = Draft202012Validator({"$ref": "#/$defs/unosAltos", "$defs": raiz["$defs"]})
    _, por = corre((0, [rio("1", 3)]), (2, [rio("1", 0)]))
    for uno in por["rio-umbral:PE"].values():
        contrato.validate(uno)
        assert not contrato.is_valid({**uno, "deptos": {"26": 1}})


def test_un_lugar_sin_departamento_reconocido_cuenta_en_el_pais_y_no_se_ubica():
    _, por = corre((0, [rio("1", 3, "Piura y Tumbes"), rio("2", 2), distrito("990101", 3)]))
    assert [(x["valor"], x["deptos"]) for x in (por["rio-umbral:PE"]["semana"], por["quebradas-distritos:PE"]["semana"])] == [(2, {"20": 1}), (1, {})]
