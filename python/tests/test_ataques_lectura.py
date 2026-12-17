"""Ataques a la lectura de las series que el simulador de deriva no cubría (red team, 14 dic 2026).

El simulador cambiaba el archivo entero (coma decimal, columnas, unidades). Estos cambian solo lo nuevo, que es lo
que una carga a mano, un proceso a medias o un espejo hacen de verdad:

* **signo perdido en el mes nuevo** (+3,98 → −3,98): cae dentro del rango y el simulador lo daba por SILENT-WRONG en
  13 fuentes (ICEN, ONI, RONI, SOI, vientos, contenido de calor, OISST, ERSSTv6);
* **meses finales rellenados con 0,00** en lugar del centinela: el ICEN de diciembre de 2026 (que necesita enero) se
  publicaba como 0,00, «neutro», en plena alerta de El Niño costero;
* **un valor ya publicado que vuelve con el signo cambiado** (una revisión no da el valor espejo).

Todas parten de las respuestas reales del 14 dic 2026."""

from __future__ import annotations

from pathlib import Path

import pytest

from enso import drift
from enso import observatory as obs
from enso.feeds import STEP_BEYOND, ZERO_FILL, peru

SRC = Path(__file__).parent / "fixtures" / "sources"
ICEN = (SRC / "igp-icen-20261214.txt").read_text(encoding="utf-8")


def _icen(*rows: str):
    return peru.parse_icen_txt(ICEN.rstrip() + "\n" + "".join(f"{r}\n" for r in rows))


def _record_step() -> float:
    """El mayor cambio mensual del ICEN real hasta setiembre de 2026, calculado aparte del código."""
    vals = [float(l.split()[2]) for l in ICEN.splitlines() if l[:1].isdigit() and float(l.split()[2]) > -99]
    return max(abs(round(b - a, 6)) for a, b in zip(vals, vals[1:]))


def test_the_real_series_raises_nothing():
    assert peru.parse_icen_txt(ICEN).warnings == []


def test_sign_lost_in_the_new_month_is_loud():
    p = _icen("2026  10   -3.98")  # dentro del rango [−4, 6]: antes, ningún aviso
    assert p.data[-1] == {"period": "2026-10", "value": -3.98}  # se publica (puede ser real) pero se avisa
    assert [w for w in p.warnings if STEP_BEYOND in w]


@pytest.mark.parametrize("delta, loud", [(0.0, False), (-0.01, True), (0.01, True)])
def test_step_threshold_edge(delta, loud):
    """Exactamente el mayor salto de la historia no avisa; un centésimo más, sí (hacia arriba o hacia abajo)."""
    rec = _record_step()
    step = (rec + abs(delta)) * (1 if delta >= 0 else -1) if delta else rec
    p = _icen(f"2026  10   {4.50 + step:.2f}")
    assert bool([w for w in p.warnings if STEP_BEYOND in w]) is loud


def test_zero_filled_future_months_are_not_published_as_neutral():
    p = _icen("2026  10    0.00", "2026  11    0.00", "2026  12    0.00")
    assert p.data[-1] == {"period": "2026-09", "value": 4.5}
    assert [w for w in p.warnings if ZERO_FILL in w]


def test_a_single_real_zero_is_data():
    """Un 0,00 solo es un valor posible (ICEN neutro); lo que se trata como relleno son dos o más al final."""
    p = _icen("2026  10    0.00")
    assert p.data[-1] == {"period": "2026-10", "value": 0.0}
    assert not [w for w in p.warnings if ZERO_FILL in w]


def test_parser_warnings_get_their_own_codes():
    log = obs.EventLog()
    obs._log_parser_warnings(log, "igp-icen", _icen("2026  10   -3.98").warnings)
    obs._log_parser_warnings(log, "igp-icen", _icen("2026  10    0.00", "2026  11    0.00").warnings)
    assert [e.code for e in log.events] == ["step-beyond-record", "zero-fill"]


def test_published_value_returning_mirrored_is_flagged():
    before = peru.parse_icen_txt(ICEN).data
    after = [dict(p) for p in before]
    after[-1]["value"] = -after[-1]["value"]  # setiembre +4,50 → −4,50, un mes «reciente» que sí se revisa
    assert [c for c, _ in drift.compare(before, after, "igp-icen")] == ["recent-sign-flip"]


@pytest.mark.parametrize("old, new, flagged", [
    (4.50, -4.50, True),
    (4.50, -4.05, True),    # |nuevo + anterior| = 0,45 = 10 % de 4,50: en el borde, cuenta
    (4.50, -4.04, False),   # 0,46: una revisión (grande, pero no el espejo)
    (0.49, -0.49, False),   # cerca de cero una revisión real puede cruzar el cero
    (4.50, 4.20, False),
])
def test_mirror_edges(old, new, flagged):
    before = peru.parse_icen_txt(ICEN).data
    after = [dict(p) for p in before]
    before = [dict(p) for p in before]
    before[-1]["value"], after[-1]["value"] = old, new
    assert bool(drift.compare(before, after, "igp-icen")) is flagged


# --- Niño 3.4 ERSSTv6: PSL frente a CPC (fuente nueva de CPC, diciembre de 2026) --------------------------------------
def _n34():
    from enso.feeds import cpc
    c = cpc.parse_monthly_anom((SRC / "cpc-detrend-nino34.txt").read_text(encoding="utf-8"), name="nino34-detrend").data
    p = cpc.rebase_anomalies(cpc.parse_psl_matrix((SRC / "psl-nina34-20261214.anom.data").read_text(encoding="utf-8"),
                                                  name="ersst6-nino34").data, (1991, 2020))
    return c, p


def test_psl_and_cpc_nino34_disagree_only_in_october_2026():
    """Los dos archivos reales del 14 dic 2026: la diferencia PSL − CPC es la de siempre (base distinta) salvo en
    octubre de 2026, −0,19 frente a −0,05 °C. El ONI de CPC (SON 2,73 = media de 2,54, 2,83 y 2,82) cuadra con CPC."""
    c, p = _n34()
    breaks = drift.offset_breaks(c, p)
    assert [k for k, _, _ in breaks] == ["2026-10"]
    k, d, usual = breaks[0]
    assert round(d - usual, 2) == -0.14


def test_offset_tolerance_edge():
    c, p = _n34()
    # Se lleva octubre a su diferencia habitual y se mueve un mes viejo justo hasta el borde y un centésimo más.
    by = {x["period"]: x for x in p}
    by["2026-10"]["value"] = round(by["2026-10"]["value"] + 0.14, 2)
    assert drift.offset_breaks(c, p) == []
    by["2025-06"]["value"] = round(by["2025-06"]["value"] + 0.10, 6)
    assert drift.offset_breaks(c, p) == []
    by["2025-06"]["value"] = round(by["2025-06"]["value"] + 0.011, 6)
    assert [k for k, _, _ in drift.offset_breaks(c, p)] == ["2025-06"]
