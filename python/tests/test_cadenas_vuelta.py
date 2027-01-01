"""Cuánto tardó en volver cada cosa: sin firma o vencida no sale, y la firma vale para un solo texto."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from enso.cadenas import vuelta as v

PARTE = Path(__file__).resolve().parents[2] / "python/enso/data/cadenas/partes/vuelta.json"
INVENTADA = {"id": "otros", "firma": "revisión aparte", "vence": {"fecha": "2027-04-30"}, "renglones": []}


def _sale(hoy="2027-01-01", **mas):
    return v.al_dia({"vuelta": [{**INVENTADA, **mas}], "otra": 1}, hoy)


def test_vale_su_ultimo_dia_y_se_calla_entera_al_siguiente():
    assert _sale("2027-04-30") == {"vuelta": [INVENTADA], "otra": 1} and _sale("2027-05-01") == {"vuelta": [], "otra": 1}


def test_sin_firma_no_sale():
    assert [_sale(firma=f)["vuelta"] for f in (None, "")] == [[], []]


def test_un_documento_sin_esta_parte_sale_igual():
    doc = {"otra": 1}
    assert v.al_dia(doc, "2027-01-01") is doc


#: La huella del texto que revisó la validación, sin el renglón de la firma. Sin firma, no hay huella.
FIRMADO = "9d2ff49c4639b2f7277ff2e369e4db8b04caacb48b49be545d4ee69448cac320"


def _huella(x):
    return hashlib.sha256(json.dumps({**x, "firma": None}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def test_la_firma_vale_solo_para_el_texto_que_se_firmo():
    """K28 mira que una frase diga sus números, no que sean los de la fuente: eso lo leyó una persona, y lo guarda la huella."""
    (x,) = json.loads(PARTE.read_text(encoding="utf-8"))["vuelta"]
    assert bool(x["firma"]) == (_huella(x) == FIRMADO)
