"""Un valor récord se publica; uno imposible se descarta (control de rango en dos niveles).

El Niño costero de 2026 ya pasó los récords de 1983 y 1998: Niño 1+2 OISST +5,68 °C en noviembre (``sstoi.indices``,
14 dic 2026), +6,4 °C semanal en diciembre, ICEN oficial +4,50 °C en setiembre y temporal +5,00 °C en octubre. Los
lectores descartaban todo lo que pasaba de un rango fijo (ICEN > 6,0 °C, Niño 1+2 > 7,0 °C) y el informe del ENFEN
bloqueaba su tabla de índices con un ICEN > 6,0 °C: en el pico del evento el sitio habría mostrado el mes anterior
como «último». Las pruebas parten de las respuestas reales del 14 dic 2026 y cambian solo el último valor."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from enso import observatory as obs
from enso import reports as R
from enso.feeds import BEYOND_RECORD, COASTAL_SST_HARD, cpc, peru

SRC = Path(__file__).parent / "fixtures" / "sources"
N20 = Path(__file__).parent / "fixtures" / "reports" / "informe-tecnico-enfen-ano-12-n20-al-11-noviembre-2026.pages.json.gz"


def _icen_with_last(value: str) -> str:
    """El ICEN.txt real del IGP con el último mes (2026-09, +4.50) cambiado por ``value``."""
    text = (SRC / "igp-icen-20261214.txt").read_text(encoding="utf-8")
    assert "2026   9    4.50" in text
    return text.replace("2026   9    4.50", f"2026   9    {value}")


def test_real_icen_of_december_2026_parses_without_warnings():
    p = peru.parse_icen_txt((SRC / "igp-icen-20261214.txt").read_text(encoding="utf-8"))
    assert p.data[-1] == {"period": "2026-09", "value": 4.5}
    assert p.warnings == []


@pytest.mark.parametrize("value, kept, beyond", [
    ("6.00", 6.0, False),    # en el borde del rango histórico: sin aviso
    ("6.01", 6.01, True),    # justo encima: se conserva y se avisa (antes: descartado)
    ("7.35", 7.35, True),    # un ICEN de evento récord
    ("12.00", 12.0, True),   # en el límite físico: se conserva
    ("12.01", None, False),  # justo encima del límite físico: imposible, se descarta
    ("-8.01", None, False),
])
def test_icen_beyond_record_is_kept_and_impossible_is_dropped(value, kept, beyond):
    p = peru.parse_icen_txt(_icen_with_last(value))
    assert p.data[-1]["period"] == "2026-09"
    assert p.data[-1]["value"] == kept
    assert any(BEYOND_RECORD in w for w in p.warnings) is beyond
    if kept is None:
        assert any("descartado 2026-09" in w for w in p.warnings)


def test_monthly_nino12_beyond_record_is_kept_but_nino34_keeps_its_tighter_limit():
    """En ``sstoi.indices`` Niño 1+2 tiene el límite físico costero; Niño 3.4 (TSM de ~27 °C, techo ~32 °C) no puede
    tener +7,3 °C: ahí sigue siendo un error y se descarta."""
    text = (SRC / "cpc-sstoi-20261214.indices").read_text(encoding="utf-8")
    row = "2026  11   27.30    5.68   29.61    4.41   30.04    1.36   30.02    3.20"
    assert row in text
    p = cpc.parse_nino_monthly(text.replace(row, "2026  11   28.90    7.28   29.61    4.41   30.04    1.36   34.10    7.30"),
                             name="sstoi")
    assert p.data["anom"]["nino12"][-1] == {"period": "2026-11", "value": 7.28}
    assert p.data["anom"]["nino34"][-1] == {"period": "2026-11", "value": None}
    assert any(BEYOND_RECORD in w and "nino12" in w for w in p.warnings)
    assert any("descartado 2026-11" in w and "nino34" in w for w in p.warnings)


def test_warning_codes_tell_a_kept_record_from_a_dropped_value():
    """Un récord conservado abre ``value-beyond-record`` (comprobar con otra fuente), no ``implausible-value``
    (que dice que el valor se descartó)."""
    log = obs.EventLog()
    obs._log_parser_warnings(log, "igp-icen", peru.parse_icen_txt(_icen_with_last("6.40")).warnings)
    obs._log_parser_warnings(log, "igp-icen", peru.parse_icen_txt(_icen_with_last("13.00")).warnings)
    # 6,40 tras 4,50 es también un salto mayor que cualquiera de la historia (test_ataques_lectura.py).
    assert [(e.severity, e.code) for e in log.events] == [("warning", "value-beyond-record"),
                                                          ("warning", "step-beyond-record"),
                                                          ("warning", "implausible-value")]


def test_hard_limit_is_physical_not_historical():
    """El límite costero sale de la física (TSM ≤ ~32 °C sobre una climatología de ~20 °C), no del récord."""
    lo, hi = COASTAL_SST_HARD
    assert hi >= 32 - 20 and lo <= 14 - 22


def _informe_with_provisional(icen: float) -> list:
    d = json.loads(gzip.open(N20, "rt", encoding="utf-8").read())
    ext = R.parse_informe(d["pages"], d["source"])
    ext.data["indices"]["provisional"][0]["icen"] = icen
    return R.check(R.SCHEMAS["enfen-informe"], ext.data)


def test_informe_schema_accepts_a_record_provisional_icen():
    """El informe N° 20 real con su ICEN temporal llevado a +6,2 °C (lo esperable en diciembre de 2026 con Niño 1+2
    OISST de +5,3, +5,7 y +6,4 °C): la tabla de índices debe seguir publicándose."""
    assert _informe_with_provisional(6.2) == []
    assert _informe_with_provisional(12.5) != []  # imposible: sigue bloqueado
