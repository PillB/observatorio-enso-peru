"""Cómo se adaptan: cada hecho se va solo cuando vence, y la página acepta lo que queda. Lo escrito a mano es inventado; las fechas que se prueban con la parte de verdad son las suyas."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from enso.cadenas import adaptacion as a

PARTE = Path(__file__).resolve().parents[2] / "python/enso/data/cadenas/partes/adaptacion.json"


def _hecho(ident, grupo, vence="2027-03-31", **mas):
    return {"id": ident, "grupo": grupo, **({} if grupo == "otras-veces" else {"vence": {"fecha": vence}}), **mas}


@pytest.fixture
def parte():
    return {"id": "nino", "firma": "revisión aparte", "hechos": [_hecho("antes", "haciendo", "2027-01-15", caja="fruta"), _hecho("arroz", "haciendo", caja="campo"), _hecho("cuesta", "cuesta"), _hecho("1998", "otras-veces")]}


def _hoy(parte, hoy="2027-01-01", cajas=("fruta", "campo")):
    return a.al_dia({"arrastre": [{"cajas": [{"id": c} for c in cajas]}], "adaptacion": [parte], "otra": 1}, hoy)["adaptacion"]


def test_un_hecho_vale_su_ultimo_dia_y_se_va_al_siguiente(parte):
    assert _hoy(parte, "2027-01-15") == [parte]
    (queda,) = _hoy(parte, "2027-01-16")
    assert queda == {**parte, "hechos": parte["hechos"][1:]}


def test_sin_nada_de_ahora_no_sale_lo_que_cuesta_ni_lo_de_otras_veces(parte):
    parte["hechos"][1]["vence"]["fecha"] = "2027-01-15"
    assert _hoy(parte, "2027-01-15") == [parte] and _hoy(parte, "2027-01-16") == []


def test_sin_firma_no_sale(parte):
    for firma in (None, ""):
        assert _hoy({**parte, "firma": firma}) == []


def test_un_hecho_cuya_caja_ya_no_esta_se_queda_sin_lugar_y_sigue_valiendo(parte):
    (queda,) = _hoy(parte, cajas=("campo",))
    assert queda["hechos"] == [{k: v for k, v in parte["hechos"][0].items() if k != "caja"}, *parte["hechos"][1:]]
    (sola,) = a.al_dia({"adaptacion": [parte]}, "2027-01-01")["adaptacion"]
    assert not any("caja" in h for h in sola["hechos"]) and len(sola["hechos"]) == 4


def test_un_documento_sin_esta_parte_sale_igual():
    doc = {"arrastre": [], "otra": 1}
    assert a.al_dia(doc, "2027-01-01") is doc


def test_la_parte_de_verdad_trae_a_los_dos_y_ningun_nombre_de_persona_en_sus_frases():
    (x,) = json.loads(PARTE.read_text(encoding="utf-8"))["adaptacion"]
    assert [h["id"] for h in x["hechos"]][0] == "todo-el-pais" and {h["hace"] for h in x["hechos"]} == {"agricultores", "empresas"}
    assert {h["grupo"] for h in x["hechos"]} == {"haciendo", "cuesta", "otras-veces"}


#: La huella del texto que revisó la validación el 1 de enero de 2027, sin el renglón de la firma. Cuando se firma otro texto, cambia con él.
FIRMADO = "bdbf4931466115701fd1ffe5adac6f7746b74067632a7416a2735bd488e057e0"


def _huella(x):
    return hashlib.sha256(json.dumps({**x, "firma": None}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def test_la_firma_vale_solo_para_el_texto_que_se_firmo():
    """K27 dejó pasar 8 de 13 frases falsas, como cambiar de lugar las dos cifras de la papa. Que sea la frase que alguien leyó en su fuente lo dice la huella."""
    (x,) = json.loads(PARTE.read_text(encoding="utf-8"))["adaptacion"]
    assert bool(x["firma"]) == (_huella(x) == FIRMADO)
    x["hechos"][1]["cifras"].reverse()
    assert _huella(x) != FIRMADO
