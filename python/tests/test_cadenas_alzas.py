"""Las alzas de golpe: cuándo hay una, hasta cuándo vale el aviso y cómo se cuenta lo que pasó después. Precios inventados, cuentas a mano; el limón de diciembre, el de verdad."""
from __future__ import annotations

import csv
import gzip
import json
import re
from datetime import date, timedelta

import pytest

pytest.importorskip("numpy")

from enso.cadenas import alzas as a  # noqa: E402

LUNES, DIA = date(2026, 3, 2), timedelta(days=1)
#: El índice del limón al por mayor en Lima, tal como lo dio la fuente. Lo usual el 30 son S/ 1,50: la raya, S/ 2,24.
LIMON = {date(2026, 11, 30): 1.102} | dict(zip([date(2026, 12, n) for n in (1, 2, 3, 4, 5, 7, 8, 10, 11, 12, 14, 15, 17, 18, 19, 21, 22, 24, 26, 28, 29, 30)],
                 [1.441, 1.460, 1.607, 1.722, 1.748, 1.611, 1.512, 1.481, 1.458, 1.426, 1.481, 1.458, 1.481, 1.544, 1.512, 1.544, 1.512, 1.458, 1.512, 1.779, 2.007, 5.545], strict=True))
CUENTA = {"hecha": "2026-01-15", "desde": "2019-01-01", "hasta": "2025-10-31", "verduras": 31, "casos": 142, "bloques": 69, "veces": [1.5, 1.6, 1.7, 2.5, 3.5], "despues": {"baja": [5.0, 3.8, 6.1], "sube": [1.7, 1.0, 2.8]},
          "cualquiera": {"baja": 2.3, "sube": 2.4}, "frase": "En otras 31 verduras…", "firma": "otro programa"}


def _precios(*tramos, desde=LUNES):
    """Cada tramo, (cuántos días, precio), de corrido y sin domingos cerrados: así las cuentas se hacen con los dedos."""
    valores = [v for n, v in tramos for _ in range(n)]
    return a.Precios.de({desde + k * DIA: v for k, v in enumerate(valores)})


def _dias(p):
    return [(p.dias[s.i] - LUNES).days for s in a.saltos(p)]


def test_un_alza_de_golpe_son_dos_dias_seguidos_a_una_vez_y_media_lo_usual():
    assert _dias(_precios((20, 2.0), (2, 3.0))) == [20], "1,5 veces justo ya es"
    assert _dias(_precios((20, 2.0), (2, 2.98))) == []
    assert _dias(_precios((20, 2.0), (1, 9.0), (5, 2.0))) == [], "un precio mal escrito dura un día"
    assert _dias(_precios((20, 2.0), (1, 9.0))) == [], "del primer día no se dice nada"


def test_lo_que_sube_de_a_pocos_no_es_de_golpe_y_no_deja_empezar_otra_en_cuatro_semanas():
    poco_a_poco = [(20, 2.0), (4, 2.6), (2, 3.2)]
    assert _dias(_precios(*poco_a_poco)) == [], "tres días antes ya estaba a 1,3 veces"
    assert _dias(_precios(*poco_a_poco, (27, 2.0), (2, 4.0))) == [], "a los 28 días del último día arriba, todavía no"
    assert _dias(_precios(*poco_a_poco, (28, 2.0), (2, 4.0))) == [54], "a los 29, sí"


@pytest.mark.parametrize(("tres_antes", "sale"), [(2.4, [20]), (2.42, [])])
def test_de_golpe_se_mide_tres_dias_antes_y_no_la_vispera(tres_antes, sale):
    assert _dias(_precios((17, 2.0), (1, tres_antes), (2, 2.0), (2, 3.2))) == sale


def test_lo_usual_no_mira_los_tres_dias_de_antes_y_pide_doce_precios():
    p = _precios((15, 2.0), (3, 8.0), (1, 8.0))
    assert p.usual(18) == 2.0, "los tres días caros de antes no cambian lo usual"
    assert (p.usual(14), p.usual(15)) == (None, 2.0), "con 11 precios no se sabe; con 12, sí"
    assert _precios((15, 1.0), (17, 2.0)).usual(31) == 1.0, "de 31 a 4 días antes: 15 precios de 1 sol y 13 de 2"


@pytest.mark.parametrize(("ultimo", "sale"), [(7, 50.0), (3, 50.0), (2, None)])
def test_a_la_semana_vale_el_ultimo_precio_si_no_tiene_mas_de_cuatro_dias(ultimo, sale):
    assert a.Precios.de({LUNES: 2.0, LUNES + ultimo * DIA: 3.0, LUNES + 8 * DIA: 9.0}).a_una_semana(0) == sale


def test_con_el_mercado_cerrado_cinco_dias_no_son_dos_dias_seguidos():
    veinte = {LUNES + k * DIA: 2.0 for k in range(20)}
    for cerrado, sale in ((4, 1), (5, 0)):
        assert len([*a.saltos(a.Precios.de({**veinte, LUNES + 20 * DIA: 4.0, LUNES + (20 + cerrado) * DIA: 4.0}))]) == sale


@pytest.mark.parametrize(("siguiente", "veces"), [(None, None), (2.23, None), (2.26, 1.5), (4.90, 3.3)])
def test_el_limon_del_30_de_diciembre_espera_su_segundo_dia(siguiente, veces):
    dias = {**LIMON, **({date(2027, 1, 2): siguiente} if siguiente else {})}
    sale = a.aviso("limon", a.Precios.de(dias), CUENTA, date(2027, 1, 3))
    assert (sale and (sale["salto"], sale["ahora"]["veces"], sale["desde"], sale["hasta"])) == (veces and ({"fecha": "2026-12-30", "veces": 3.7}, veces, "2027-01-02", "2027-01-09"))


def test_el_aviso_vale_una_semana_desde_el_segundo_dia_y_se_va_antes_si_el_precio_volvio():
    salto = [(20, 2.0), (2, 5.0)]
    segundo = LUNES + 21 * DIA
    arriba = _precios(*salto, (12, 4.0))

    def hoy(p, cuantos):
        hasta = a.Precios.de({d: v for d, v in zip(*p) if d <= segundo + cuantos * DIA})
        return a.aviso("papa", hasta, CUENTA, segundo + (cuantos + 1) * DIA)
    assert [bool(hoy(arriba, n)) for n in (0, 6, 7)] == [True, True, False]
    assert hoy(arriba, 3)["ahora"] == {"fecha": str(segundo + 3 * DIA), "veces": 2.0}
    assert hoy(_precios(*salto, (12, 2.4)), 1) is None and hoy(_precios(*salto, (12, 2.42)), 1), "a 1,2 veces ya volvió"


def test_lo_que_se_dice_va_de_cada_diez_y_con_lo_de_un_dia_cualquiera():
    sale = a.aviso("papa", _precios((20, 2.0), (2, 5.0)), CUENTA, LUNES + 22 * DIA)
    assert sale["despues"] == {"baja": [5, 4, 6], "sube": [2, 1, 3]} and sale["cualquiera"] == {"baja": 2, "sube": 2} and sale["nodo"] == "precio-papa"
    assert sale["cuenta"] == {"casos": 142, "verduras": 31, "desde": "2019-01-01", "hasta": "2025-10-31", "hecha": "2026-01-15", "mitad": 1.7, "asi": 2}, "saltó a 2,5 veces: dos de las cinco fueron así o más"


@pytest.mark.parametrize(("cambia", "dice"), [({"firma": None}, "su firma"), ({"frase": ""}, "su firma"), ({"hecha": "2024-01-15"}, "falta volver a contar")])
def test_sin_firma_o_sin_la_cuenta_de_enero_no_hay_avisos(tmp_path, cambia, dice):
    _archivo(tmp_path, {x: {LUNES: 2.0} for x in a.ALIMENTOS})
    (tmp_path / "cuenta.json").write_text(json.dumps({**CUENTA, **cambia}), encoding="utf-8")
    with pytest.raises(ValueError, match=dice):
        a.arma(tmp_path, LUNES, tmp_path / "cuenta.json")


def _archivo(carpeta, precios):
    with gzip.open(carpeta / a.ARCHIVO, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *([f"precio-mayor.{x}", "lima-mayor", d, v, d] for x, dias in precios.items() for d, v in dias.items())])


def test_solo_sale_el_que_salto_y_no_se_usa_un_precio_de_despues_del_corte(tmp_path):
    salta = dict(zip(*_precios((20, 2.0), (1, 5.0), (1, 5.0))))
    _archivo(tmp_path, {**{x: dict.fromkeys(salta, 2.0) for x in a.ALIMENTOS}, "tomate": salta})
    (tmp_path / "cuenta.json").write_text(json.dumps(CUENTA), encoding="utf-8")
    armado = [[x["id"] for x in a.arma(tmp_path, LUNES + n * DIA, tmp_path / "cuenta.json")["avisos"]] for n in (20, 21)]
    assert armado == [[], ["alza-tomate"]] and a.hasta_cuando(tmp_path, LUNES + 20 * DIA) == str(LUNES + 20 * DIA)


def test_el_tamano_es_el_del_mas_alto_de_los_dos_primeros_dias():
    """La primera sube a 1,6 veces y al día siguiente a 8; la de hoy llegó a 3,7 el primero. Una fue más grande que la de hoy: no se puede decir que ninguna."""
    otra, hoy = _precios((20, 2.0), (1, 3.2), (1, 16.0), (20, 3.0)), _precios((20, 2.0), (1, 7.4), (1, 4.0))
    otras = a.cuenta({"otra": otra, "chica": _precios((20, 2.0), (2, 3.2), (20, 3.0))}, LUNES, LUNES + 100 * DIA, LUNES)["veces"]
    sale = a.aviso("papa", hoy, {**CUENTA, "veces": otras}, LUNES + 22 * DIA)
    assert otras == [1.6, 8.0] and sale["salto"]["veces"] == 3.7 and sale["cuenta"]["asi"] == 1 and sale["cuenta"]["mitad"] == 4.8


def test_dos_alzas_de_las_mismas_cuatro_semanas_cuentan_una_vez():
    """Dos verduras saltan con diez días de diferencia: una semana después, una bajó 40 % y la otra subió 20 %. Meses más tarde salta una tercera, y baja. De cada 10: (5 + 10) / 2 = 7,5."""
    lejos = LUNES + 7 * 28 * DIA
    mundo = {"una": _precios((20, 2.0), (2, 5.0), (20, 3.0), desde=LUNES + 7 * DIA), "otra": _precios((20, 2.0), (2, 5.0), (20, 6.0), desde=LUNES + 17 * DIA), "tercera": _precios((20, 2.0), (2, 5.0), (20, 3.0), desde=lejos)}
    sale = a.cuenta(mundo, LUNES, lejos + 100 * DIA, lejos)
    assert (sale["verduras"], sale["casos"], sale["bloques"], sale["veces"]) == (3, 3, 2, [2.5] * 3)
    assert (sale["despues"]["baja"][0], sale["despues"]["sube"][0]) == (7.5, 2.5) and sale["firma"] is None
    menos, mas = sale["despues"]["baja"][1:]
    assert menos < 2.5 and mas > 9.5, "con dos casos no se sabe casi nada, y el rango lo dice"


def test_un_alza_sin_precios_despues_no_se_cuenta_y_un_dia_cualquiera_se_cuenta_en_todas():
    calla = _precios((20, 2.0), (2, 5.0), (2, 3.0))
    assert a.cuenta({"calla": calla, "sigue": _precios((20, 2.0), (2, 5.0), (20, 3.0))}, LUNES, LUNES + 100 * DIA, LUNES)["casos"] == 1
    quieta = a.cuenta({"quieta": _precios((40, 2.0)), "sigue": _precios((20, 2.0), (2, 5.0), (20, 3.0))}, LUNES, LUNES + 100 * DIA, LUNES)["cualquiera"]
    # «sigue» tiene 42 días. En los 3 últimos no hay un precio de la semana siguiente que valga: quedan 39. Suben los 7 de antes del salto y bajan los 2 del salto.
    assert quieta == {"baja": round(10 * (2 / 39 + 0) / 2, 1), "sube": round(10 * (7 / 39 + 0) / 2, 1)}


def test_la_frase_firmada_dice_lo_que_dice_su_cuenta():
    """Si en enero cambian los números y nadie cambia la frase, esta prueba lo nota."""
    cuenta = json.loads(a.CUENTA.read_text(encoding="utf-8"))
    dice = [int(n) for n in re.findall(r"\d+", cuenta["frase"])]
    assert dice == [cuenta["verduras"], a.MUEVE, round(cuenta["despues"]["baja"][0]), 10, a.MUEVE, round(cuenta["despues"]["sube"][0]), round(cuenta["cualquiera"]["baja"]), round(cuenta["cualquiera"]["sube"])]
    assert cuenta["verduras"] == len(a.OTRAS) and not {*a.OTRAS} & {*a.ALIMENTOS}, "la cuenta es de otras verduras"
    assert len(cuenta["veces"]) == cuenta["casos"] and min(cuenta["veces"]) >= a.SUBE
