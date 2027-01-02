"""La aceituna después de un invierno cálido: se calla el día que vence, la página la acepta hasta entonces, y la firma vale para un solo texto."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

pytest.importorskip("numpy")  # lo pide documento.py

from enso.cadenas import documento  # noqa: E402

PARTE = Path(__file__).resolve().parents[2] / "python/enso/data/cadenas/partes/aceituna.json"


@pytest.mark.parametrize("generado, quedan", [("2027-12-01T04:59:00Z", 1), ("2027-12-01T05:00:00Z", 0)])
def test_sale_hasta_que_se_sabe_la_cosecha_de_2027(generado, quedan):
    """El 30 de noviembre en Lima todavía vale: ese día se lee cuánto se cosechó, y la frase se queda vieja."""
    doc = {"datosHasta": "2027-11-28", "generado": generado, "pronosticos": [], **json.loads(PARTE.read_text(encoding="utf-8"))}
    assert len(documento.vigente(doc)["aceituna"]) == quedan


def test_lo_que_entrega_un_equipo_ocupa_el_lugar_de_lo_que_habia():
    vieja = json.loads(PARTE.read_text(encoding="utf-8"))
    nueva = {"aceituna": [{**vieja["aceituna"][0], "vence": "2027-06-30"}]}
    assert documento.une(vieja, nueva, "otra.json")["aceituna"] == nueva["aceituna"]


#: La huella del texto que revisó la validación, sin el renglón de la firma. Sin firma, no hay huella.
FIRMADO = "a5fcaaffaf81fc441fa994ba820c8334c9970b5c0755932913a0ce6f6124172c"


def _huella(parte):
    sin = {"aceituna": [{**x, "firma": None} for x in parte["aceituna"]]}
    return hashlib.sha256(json.dumps(sin, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def test_la_firma_vale_solo_para_el_texto_que_se_firmo():
    """K29 arma la frase otra vez con los casos de al lado, y no sabe si esos casos son los que se midieron: eso lo leyó una persona, y lo guarda la huella."""
    parte = json.loads(PARTE.read_text(encoding="utf-8"))
    assert [bool(x["firma"]) for x in parte["aceituna"]] == [_huella(parte) == FIRMADO]
