"""La cadena de El Niño a la gente: cada caja pierde sola lo de 2027 el día que vence, y la página acepta lo que queda. Lo escrito a mano lleva cifras inventadas; las fechas
que se prueban con la parte de verdad son las suyas."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

from enso.cadenas import arrastre as a

REPO = Path(__file__).resolve().parents[2]
PARTE = REPO / "python/enso/data/cadenas/partes/arrastre.json"
CAJAS = ("mar", "calor", "lluvia", "campo", "precios", "pais", "gente")


def _caja(ident, columna, vence="2027-03-31", **mas):
    return {"id": ident, "columna": columna, "dice": f"{ident} en 2027", "diceAntes": f"{ident} en 1998", "esperado": {"valor": 1, "vence": {"fecha": vence}}, "antes": {"valor": 2}, **mas}


@pytest.fixture
def cadena():
    """Siete cajas. La lluvia y el calor llegan juntos al campo; de ahí sale lo demás, en fila."""
    return {"id": "nino", "firma": "revisión aparte", "cajas": [_caja(c, n) for n, c in enumerate(CAJAS)],
            "flechas": [{"de": "mar", "a": "calor"}, {"de": "mar", "a": "lluvia"}, {"de": ["lluvia", "calor"], "a": "campo"}, {"de": "campo", "a": "precios"}, {"de": "precios", "a": "gente"}, {"de": "campo", "a": "pais"}]}


def _hoy(cadena, hoy="2027-01-01", ultimos=()):
    return a.al_dia({"arrastre": [cadena], "ultimos": list(ultimos), "otra": 1}, hoy)["arrastre"]


def _de(cadena, ident):
    return next(c for c in cadena["cajas"] if c["id"] == ident)


def test_lo_que_vence_se_va_al_dia_siguiente_y_queda_lo_que_ya_paso(cadena):
    _de(cadena, "calor").update(_caja("calor", 1, "2027-01-15", otrosEsperado=[1], vuelve=[2], porDuracion={"dice": "si dura"}, partes=[{"ano": 1998}, {"ano": 2027, "esperado": True}]))
    assert _hoy(cadena, "2027-01-15") == [cadena]
    (queda,) = _hoy(cadena, "2027-01-16")
    assert _de(queda, "calor") == {"id": "calor", "columna": 1, "dice": "calor en 1998", "diceAntes": "calor en 1998", "antes": {"valor": 2}, "partes": [{"ano": 1998}]}
    assert [c for c in queda["cajas"] if c["id"] != "calor"] == [c for c in cadena["cajas"] if c["id"] != "calor"] and queda["flechas"] == cadena["flechas"]


def test_la_caja_sin_pasado_se_va_con_lo_que_solo_llegaba_por_ella(cadena):
    """Sin los precios se van sus dos flechas, y la gente, a la que solo se llegaba por ahí. Con ocho cajas quedan seis vivas."""
    _de(cadena, "precios").update(_caja("precios", 4, "2027-01-15", diceAntes=None))
    cadena["cajas"].append(_caja("fabricas", 3))
    cadena["flechas"].append({"de": "campo", "a": "fabricas"})
    (queda,) = _hoy(cadena, "2027-01-16")
    assert [c["id"] for c in queda["cajas"]] == ["mar", "calor", "lluvia", "campo", "pais", "fabricas"]
    assert [(f["de"], f["a"]) for f in queda["flechas"]] == [("mar", "calor"), ("mar", "lluvia"), (["lluvia", "calor"], "campo"), ("campo", "pais"), ("campo", "fabricas")]


def test_una_flecha_de_dos_cajas_necesita_las_dos(cadena):
    cadena["cajas"] += [_caja(f"mar-{n}", 0) for n in range(6)]
    _de(cadena, "calor").update(_caja("calor", 1, "2027-01-15", diceAntes=None))
    (queda,) = _hoy(cadena, "2027-01-16")
    assert [c["id"] for c in queda["cajas"] if c["columna"]] == ["lluvia"], "el campo se queda sin flecha, y con él todo lo que sigue"
    assert [(f["de"], f["a"]) for f in queda["flechas"]] == [("mar", "lluvia")]


def test_lo_que_viene_de_afuera_no_necesita_que_le_llegue_nada(cadena):
    cadena["cajas"].append({"id": "combustible", "columna": 3, "afuera": True, "dice": "subió en el mundo", "diceAntes": "subió en el mundo"})
    assert _hoy(cadena) == [cadena]


@pytest.mark.parametrize(("vencen", "sale"), [(1, 1), (2, 0)])
def test_con_menos_de_seis_cajas_que_digan_algo_de_2027_la_cadena_se_calla(cadena, vencen, sale):
    for c in cadena["cajas"][:vencen]:
        c["esperado"]["vence"]["fecha"] = "2027-01-15"
    assert len(_hoy(cadena, "2027-01-16")) == sale


@pytest.mark.parametrize("firma", [None, ""])
def test_sin_firma_no_sale(cadena, firma):
    assert _hoy({**cadena, "firma": firma}) == [] and _hoy({k: v for k, v in cadena.items() if k != "firma"}) == []


def test_lo_ultimo_medido_va_en_su_caja_y_se_va_solo(cadena):
    suelto = {"caja": "campo", "valor": -9.7, "mes": "2026-10", "vence": "2027-01-31"}
    (con,) = _hoy(cadena, "2027-01-31", [suelto, {**suelto, "caja": "otra"}])
    assert _de(con, "campo") == {**_de(cadena, "campo"), "ultimo": {"valor": -9.7, "mes": "2026-10", "vence": "2027-01-31"}}
    assert [c["id"] for c in con["cajas"] if "ultimo" in c] == ["campo"]
    assert _hoy(cadena, "2027-02-01", [suelto]) == [cadena], "su frase habla de 2027, y sigue"


@pytest.mark.parametrize(("mes", "dice"), [("2026-10", "la firmada"), ("2026-11", "la de la cosecha")])
def test_la_frase_firmada_de_lo_ultimo_vale_solo_para_su_mes(cadena, mes, dice):
    """La cosecha la borraría cada día; y con el mes siguiente ya hablaría de otra cifra."""
    _de(cadena, "campo")["ultimoFirmado"] = {"mes": "2026-10", "dice": "la firmada"}
    suelto = {"caja": "campo", "valor": -9.7, "mes": mes, "dice": "la de la cosecha", "vence": "2027-01-31"}
    (con,) = _hoy(cadena, ultimos=[suelto])
    assert _de(con, "campo")["ultimo"] == {"valor": -9.7, "mes": mes, "dice": dice, "vence": "2027-01-31"}
    (sola,) = _hoy(cadena)
    assert ["ultimoFirmado" in _de(x, "campo") for x in (con, sola)] == [False, False] and "ultimo" not in _de(sola, "campo"), "la página no la conoce"


def test_las_otras_veces_se_van_solas_el_dia_que_hay_una_mas(cadena):
    sin = json.loads(json.dumps(cadena))
    _de(cadena, "campo")["otrasVeces"] = {"dice": "Las cinco veces", "vence": {"fecha": "2027-01-20"}}
    assert [_hoy(cadena, dia) for dia in ("2027-01-20", "2027-01-21")] == [[cadena], [sin]], "lo que se espera sigue, con su frase"


def test_la_caja_que_solo_trae_lo_contado_pasa_a_su_frase_de_antes_cuando_eso_vence(cadena):
    contado = {"id": "dengue", "columna": 0, "dice": "En 2026 hubo 9", "diceAntes": "En 2023 hubo 8", "antes": {"valor": 8}, "ultimo": {"valor": 9, "vence": "2027-03-01"}}
    cadena["cajas"].append(contado)
    assert _hoy(cadena, "2027-03-01") == [cadena]
    (queda,) = _hoy(cadena, "2027-03-02")
    assert _de(queda, "dengue") == {"id": "dengue", "columna": 0, "dice": "En 2023 hubo 8", "diceAntes": "En 2023 hubo 8", "antes": {"valor": 8}}


@pytest.fixture
def pais():
    """Lo que el Banco Central espera que El Niño le quite al país en dos años, con cifras inventadas, y lo último medido."""
    return _caja("pais", 4, partes=[{"ano": 1998, "total": 9.9}, {"ano": 2026, "total": 0.7, "esperado": True}, {"ano": 2027, "total": 0.8, "esperado": True}],
                 esperado={"valor": -0.8, "quien": "Banco Central (BCRP), en un diario", "vence": {"fecha": "2027-03-31"}}, ultimo={"valor": 2.5, "vence": "2027-04-15"})


def test_el_pais_crece_pero_menos_que_sin_el_nino_y_la_frase_se_va_con_lo_que_se_esperaba(cadena, pais):
    _de(cadena, "pais").update(pais)
    cadena["cajas"] += [_caja(f"mar-{n}", 0, "2027-12-31") for n in range(6)]
    (con,) = _hoy(cadena, "2027-03-31")
    assert _de(con, "pais")["ultimo"] == {**pais["ultimo"], "sinElNino": "El país crece, pero menos que sin El Niño: en 2026, 0,7 puntos menos, según el Banco Central."}
    assert _hoy(con, "2027-03-31") == [con], "publicarla otra vez no la cambia"
    (queda,) = _hoy(con, "2027-04-01")
    assert _de(queda, "pais")["ultimo"] == pais["ultimo"]


@pytest.mark.parametrize("cambia", [{"ultimo": {"valor": 0, "vence": "2027-04-15"}}, {"ultimo": {"valor": -0.1, "vence": "2027-04-15"}}, {"partes": [{"ano": 1998, "total": 9.9}]},
                                    {"esperado": {"valor": -0.8, "quien": "Ministerio de Economía", "vence": {"fecha": "2027-03-31"}}}])
def test_si_el_pais_no_crece_o_no_lo_dijo_el_banco_central_no_hay_frase(cadena, pais, cambia):
    _de(cadena, "pais").update({**pais, **cambia})
    (con,) = _hoy(cadena)
    assert "sinElNino" not in _de(con, "pais")["ultimo"]


def test_sin_cadena_no_se_inventa_una_y_lo_suelto_no_llega_a_la_pagina(cadena):
    assert a.al_dia({"ultimos": [1], "otra": 1}, "2027-01-01") == {"otra": 1}
    assert a.al_dia({"arrastre": [cadena], "ultimos": [], "otra": 1}, "2027-01-01") == {"otra": 1, "arrastre": [cadena]}


def test_el_minimo_es_el_de_la_pagina():
    regla = (REPO / "public/assets/js/tablero/cadenas/reglas-arrastre.js").read_text(encoding="utf-8")
    assert re.findall(r"export const MINIMO = (\d+);", regla) == [str(a.MINIMO)]


# --- La parte de verdad ----------------------------------------------------------------------------------------------------

def test_la_parte_de_verdad_trae_su_frase_sin_2027_o_dice_que_no_tiene():
    """Sin ``diceAntes`` el publicador falla el día que vence, no hoy. Y una frase del pasado que nombra 2027 seguiría prometiendo."""
    (x,) = json.loads(PARTE.read_text(encoding="utf-8"))["arrastre"]
    assert all("diceAntes" in c and "2027" not in (c["diceAntes"] or "") for c in x["cajas"])


#: La huella de lo que la validación firmó, palabra por palabra y cifra por cifra: la parte con ``firma`` vacía, las claves en orden y sin espacios. Si cambia algo, se borra la firma, se
#: vuelve a pedir y la huella nueva la da quien firma.
FIRMADO = "36be1768efffad0923e93f9ed6caa67b278c8856f25cc1d2e9e8023403b0a042"


def _huella(parte):
    sin = {"arrastre": [{**x, "firma": None} for x in parte["arrastre"]]}
    return hashlib.sha256(json.dumps(sin, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def test_la_firma_vale_solo_para_el_texto_que_se_firmo():
    """K25 acepta una frase cambiada si sigue siendo coherente: que sea la que alguien leyó en su fuente solo lo dice la huella."""
    parte = json.loads(PARTE.read_text(encoding="utf-8"))
    assert [bool(x["firma"]) for x in parte["arrastre"]] == [_huella(parte) == FIRMADO]
    parte["arrastre"][0]["cajas"][0]["dice"] += " "
    assert _huella(parte) != FIRMADO


def test_la_frase_del_pais_es_la_que_se_firmo():
    """Con la parte de verdad y su última medida: la frase firmada, letra por letra."""
    partes = {**json.loads(PARTE.read_text(encoding="utf-8")), **json.loads(PARTE.with_name("ultimos.json").read_text(encoding="utf-8"))}
    (x,) = a.al_dia(partes, "2027-01-01")["arrastre"]
    assert _de(x, "pbi")["ultimo"]["sinElNino"] == "El país crece, pero menos que sin El Niño: en 2026, 1,1 puntos menos, según el Banco Central."
