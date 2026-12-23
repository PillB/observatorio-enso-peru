"""Cuarta ronda (14 dic 2026): lo que encontró la prueba de estrés de los lectores (``tools.estres_lectura``).

La primera pasada metió 993 variantes corruptas de los archivos reales en los lectores de tablas de texto; 232 daban
valores erróneos sin ningún aviso. Cada prueba de aquí reproduce una de esas variantes sobre el archivo real y fija
el umbral de la regla que la detecta en su borde (lo que pasa justo en el límite y justo después)."""

from __future__ import annotations

import copy
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from enso import drift
from enso import observatory as obs
from enso.feeds import FormatChanged, Parsed, cpc, period

SRC = Path(__file__).parent / "fixtures" / "sources"
ONI = (SRC / "cpc-oni.txt").read_text()


def _oni(text: str = ONI) -> list[dict]:
    return cpc.parse_seasonal(text, name="oni").data


def _codes(prev, cur) -> list[str]:
    return [c for c, _ in drift.compare(prev, cur, "cpc-oni")]


def _shift(pts: list[dict], period: str, delta: float) -> list[dict]:
    out = copy.deepcopy(pts)
    p = next(p for p in out if p["period"] == period)
    p["value"] = round(p["value"] + delta, 2)
    return out


# --- history-point-changed -------------------------------------------------------------------------------------

def test_valor_antiguo_editado_avisa_solo_pasado_el_umbral():
    base = _oni()
    assert next(p for p in base if p["period"] == "1998-01")["value"] == 2.22  # el archivo real
    assert "history-point-changed" not in _codes(base, _shift(base, "1998-01", drift.POINT_DELTA))
    got = drift.compare(base, _shift(base, "1998-01", drift.POINT_DELTA + 0.01), "cpc-oni")
    hit = [m for c, m in got if c == "history-point-changed"]
    assert hit and "1998-01" in hit[0] and "+2.22 → +3.23" in hit[0]


def test_los_ultimos_periodos_pueden_corregirse_mas():
    base = _oni()
    keys = sorted(p["period"] for p in base)
    assert "history-point-changed" not in _codes(base, _shift(base, keys[-drift.POINT_RECENT], 2.0))
    assert "history-point-changed" in _codes(base, _shift(base, keys[-drift.POINT_RECENT - 1], 2.0))


def test_el_mensaje_nombra_el_mayor_de_varios_cambios():
    base = _oni()
    cur = _shift(_shift(base, "1983-01", -1.5), "2010-01", 2.5)
    msg = next(m for c, m in drift.compare(base, cur, "cpc-oni") if c == "history-point-changed")
    assert msg.startswith("cpc-oni: 2 valor(es)") and "2010-01" in msg


# --- series-hole ------------------------------------------------------------------------------------------------

def test_un_periodo_que_falta_en_medio_avisa_y_en_las_puntas_no():
    base = _oni()
    middle = [p for p in base if p["period"] != "2015-11"]
    msg = next(m for c, m in drift.compare(base, middle, "cpc-oni") if c == "series-hole")
    assert "faltan 1 periodo" in msg and "2015-11" in msg
    assert "series-shrunk" not in _codes(base, middle)  # la regla anterior no lo veía
    assert "series-hole" not in _codes(base, base[1:])
    assert "series-hole" not in _codes(base, base[:-1])


def test_un_renglon_con_numero_ilegible_deja_hueco_avisado():
    """El renglón de 2015 OND con «2.6x» en vez de «2.64»: el lector lo salta y la serie pierde ese mes."""
    row = next(l for l in ONI.splitlines() if l.split()[:2] == ["OND", "2015"])
    got = _oni(ONI.replace(row, row[:-1] + "x"))
    assert len(got) == len(_oni()) - 1
    assert "series-hole" in _codes(_oni(), got)


# --- future-period ----------------------------------------------------------------------------------------------

def test_drop_future_borde_por_mes_y_por_dia():
    data = {"m": [{"period": "2027-01", "value": 1.0}, {"period": "2027-02", "value": 2.0}],
            "d": [{"date": "2027-01-28", "anom": 1.0}, {"date": "2027-01-29", "anom": 2.0}],
            "y": [{"period": "2027", "value": 1.0}, {"period": "2028", "value": 2.0}, {"value": 9.0}]}
    gone = drift.drop_future(data, "2027-01-28")
    assert sorted(gone) == ["2027-01-29", "2027-02", "2028"]
    assert [p.get("period") or p.get("date") for v in data.values() for p in v] == ["2027-01", "2027-01-28", "2027", None]


def test_un_anio_mal_escrito_no_se_publica_como_ultimo_dato(monkeypatch):
    monkeypatch.setattr(obs, "_utc_today", lambda: date(2026, 12, 14))
    pts = _oni()
    edge = date(2026, 12, 14).toordinal() + obs.FUTURE_DAYS  # 28 ene 2027
    assert date.fromordinal(edge).isoformat() == "2027-01-28"
    pts += [{"period": "2027-01", "value": 0.5}, {"period": "2027-02", "value": 0.6}, {"period": "2062-09", "value": 2.2}]
    parsed, log = Parsed(data=pts, fingerprint="x"), obs.EventLog()
    obs._drop_future(obs.SOURCE_BY_ID["cpc-oni"], parsed, log)
    assert max(p["period"] for p in parsed.data) == "2027-01"
    ev = [e for e in log.events if e.code == "future-period"]
    assert len(ev) == 1 and ev[0].severity == "warning" and "2 dato(s)" in ev[0].message and "2027-01-28" in ev[0].message


def test_sin_periodos_futuros_no_hay_aviso(monkeypatch):
    monkeypatch.setattr(obs, "_utc_today", lambda: date(2026, 12, 14))
    parsed, log = Parsed(data=_oni(), fingerprint="x"), obs.EventLog()
    obs._drop_future(obs.SOURCE_BY_ID["cpc-oni"], parsed, log)
    assert parsed.data == _oni() and not log.events


# --- cut-last-line ----------------------------------------------------------------------------------------------

LAST = "  JAS 2026  29.12   2.16"


@pytest.mark.parametrize("tail, cut", [
    (LAST + "\n", False),          # completo
    (LAST, False),                 # completo, sin salto final
    ("  JAS 2026  29.12   2.", True),
    ("  JAS 2026  29.12   2", True),
    ("  JAS 2026  29.12", True),
    ("  JAS 2026  29.1", True),
    ("  JAS 20", True),
    ("  JAS", False),              # sin números: el lector lo ignora solo
])
def test_cut_last_line_formas(tail, cut):
    text = ONI[: ONI.index(LAST)] + tail
    assert (obs._cut_last_line(text) is not None) == cut


def test_descarga_cortada_no_publica_un_valor_truncado():
    resp = SimpleNamespace(text=ONI[: ONI.index(LAST)] + "  JAS 2026  29.12   2.")
    parsed = obs._txt(lambda t: cpc.parse_seasonal(t, name="oni"))(resp)
    assert parsed.data[-1]["value"] == 1.80 and parsed.data[-1]["season"] == "JJA"
    assert [c for _, c, _ in parsed.meta["events"]] == ["cut-last-line"]
    assert "29.12   2." in parsed.meta["events"][0][2]
    # Sin la regla, el lector toma «2.» como 2,0 y lo publica como el dato de JAS.
    assert cpc.parse_seasonal(resp.text, name="oni").data[-1]["value"] == 2.0


def test_respuesta_completa_sin_salto_final_no_avisa():
    resp = SimpleNamespace(text=ONI.rstrip("\n"))
    parsed = obs._txt(lambda t: cpc.parse_seasonal(t, name="oni"))(resp)
    assert parsed.data == _oni() and "events" not in parsed.meta


# --- signo menos tipográfico ------------------------------------------------------------------------------------

def test_signo_menos_tipografico_se_lee_como_menos():
    typo = ONI.replace("-", "−").replace("  ", "  ")
    assert ONI.count("-") > 300
    assert cpc.parse_seasonal(typo, name="oni").data != _oni()  # el lector solo no lo entiende
    assert obs._txt(lambda t: cpc.parse_seasonal(t, name="oni"))(SimpleNamespace(text=typo)).data == _oni()


# --- calendario ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("row", ["DJF 1950", "JAS 2026"])  # la primera y la última: ninguna otra regla las ve
def test_trimestre_desconocido_avisa(row):
    season, year = row.split()
    line = next(l for l in ONI.splitlines() if l.split()[:2] == [season, year])
    typo = ONI.replace(line, line.replace(season, season[0] + season[2] + season[1]))
    got = cpc.parse_seasonal(typo, name="oni")
    assert len(got.data) == len(_oni()) - 1
    ev = got.meta["events"]
    assert [c for _, c, _ in ev] == ["unread-row"] and "1 renglón" in ev[0][2] and year in ev[0][2]


def test_archivo_real_no_tiene_trimestres_desconocidos():
    assert "events" not in cpc.parse_seasonal(ONI, name="oni").meta
    assert not cpc._unknown_season("SEAS YR TOTAL ANOM".split())
    assert not cpc._unknown_season("DJF 2026".split())  # sin valor
    assert cpc._unknown_season("dfj 2026 1.0".split())


@pytest.mark.parametrize("row, month", [("\n2015   6 ", "13"), ("\n2015   6 ", " 0"), ("\n2026   9 ", "13")])
def test_mes_imposible_detiene_la_lectura(row, month):
    """En el último renglón, «2026-13» quedaba después de diciembre y se publicaba como el dato del mes."""
    text = (SRC / "cpc-sstoi.indices").read_text()
    assert row in text
    with pytest.raises(FormatChanged, match="mes imposible|desordenados"):
        cpc.parse_nino_monthly(text.replace(row, row[:-3] + f"{month} ", 1), name="sstoi")


@pytest.mark.parametrize("month, ok", [(0, False), (1, True), (12, True), (13, False)])
def test_period_borde_de_mes(month, ok):
    if ok:
        assert period(2026, month) == f"2026-{month:02d}"
    else:
        with pytest.raises(FormatChanged, match="mes imposible"):
            period(2026, month)


# --- la herramienta ---------------------------------------------------------------------------------------------

def test_estres_sobre_oni_no_deja_problemas_sin_revisar():
    from tools import estres_lectura as E
    hits = E.run(4, 2026, {"cpc-oni"})
    assert len(hits) > 30 and {h.mutation for h in hits} >= {"history-edit", "gap", "future-row", "cut-mid-line",
                                                             "year-typo", "season-typo"}
    assert E.bad(hits) == []


# --- TSM semanal: climatología (TSM − anomalía) ---------------------------------------------------------------

WK = (SRC / "cpc-wksst9120.for").read_text()


def _wk_events(text: str) -> list:
    return cpc.parse_weekly(text).meta.get("events") or []


def test_archivo_semanal_real_no_tiene_saltos_de_climatologia():
    assert _wk_events(WK) == []


def _edit_week(row_start: str, old: str, new: str) -> str:
    line = next(l for l in WK.splitlines() if l.startswith(row_start))
    assert old in line
    return WK.replace(line, line.replace(old, new, 1))


def test_punto_decimal_corrido_en_la_ultima_anomalia_avisa():
    """La última semana real: Niño 4 con TSM 29.7 y anomalía 1.1; «0.1» es un valor plausible que nada más ve."""
    last = WK.rstrip("\n").splitlines()[-1]
    assert last.startswith(" 14OCT2026") and last.rstrip().endswith("29.7 1.1")
    ev = _wk_events(WK.replace(last, last.rstrip()[:-3] + "0.1"))
    assert [c for _, c, _ in ev] == ["weekly-clim-break"] and "nino4 2026-10-14" in ev[0][2]


def _wk_sst_edit(delta: float) -> list:
    """Niño 3.4, semana del 15 nov 2000: TSM 25.9, anomalía −0.8, la misma climatología (26.7) que sus dos vecinas;
    la TSM sube ``delta`` sin tocar la anomalía."""
    line = next(l for l in WK.splitlines() if l.startswith(" 15NOV2000"))
    assert " 25.9-0.8 " in line
    return _wk_events(WK.replace(line, line.replace(" 25.9-0.8 ", f" {25.9 + delta:.1f}-0.8 ", 1)))


def test_tsm_editada_justo_en_el_umbral_no_avisa():
    assert cpc.WEEKLY_CLIM_STEP == 0.7
    assert _wk_sst_edit(0.7) == []


def test_tsm_editada_pasado_el_umbral_avisa():
    got = _wk_sst_edit(0.8)
    assert [c for _, c, _ in got] == ["weekly-clim-break"]
    assert "2 semana(s)" in got[0][2] and "nino34 2000-11-22" in got[0][2]  # la editada y la siguiente, la última


# --- capa de lluvias del GEOSINPAD frente a la tabla de avisos del SENAMHI --------------------------------------

def _table():
    from enso import senamhi_avisos as S
    return S.Table(S.parse((SRC / "senamhi-aviso-meteorologico-20261129.html").read_bytes()))


def _rain(today: date, st: dict, table=None) -> list:
    log = obs.EventLog()
    obs.rain_layer_vs_table([{"id": "andina", "ok": True, "items": 0}, st], table or _table(), today, log)
    return [e for e in log.events if e.code == "rain-layer-empty"]


EMPTY = {"id": "senamhi-lluvias", "ok": True, "items": 0}


def test_capa_vacia_con_aviso_de_lluvias_vigente_desde_ayer_avisa():
    # N° 490 «PRECIPITACIONES EN LA COSTA NORTE Y SIERRA», rojo, del 30 nov al 2 dic de 2026 (tabla real).
    # N° 491 «LLUVIA EN LA SELVA» empieza el 1 dic: ese día no cuenta todavía, al día siguiente sí.
    ev = _rain(date(2026, 12, 1), EMPTY)
    assert len(ev) == 1 and ev[0].severity == "warning" and "1 aviso(s)" in ev[0].message and "N° 490" in ev[0].message
    ev = _rain(date(2026, 12, 2), EMPTY)
    assert len(ev) == 1 and "2 aviso(s)" in ev[0].message and "N° 491" in ev[0].message


def test_capa_vacia_el_dia_que_empieza_el_aviso_no_avisa():
    # El 30 nov solo el N° 490 está vigente (empieza ese día): la capa tiene un día para alcanzarlo. La llovizna
    # (N° 487, 28–30 nov) no cuenta: esa capa no la trae.
    assert _rain(date(2026, 11, 30), EMPTY) == []
    assert _rain(date(2026, 12, 3), EMPTY) == []  # todos vencieron el 2


def test_capa_con_avisos_o_caida_no_avisa():
    for st in ({**EMPTY, "items": 3}, {**EMPTY, "ok": False}, {**EMPTY, "carried": True}, {**EMPTY, "skipped": True}):
        assert _rain(date(2026, 12, 1), st) == []
    log = obs.EventLog()
    obs.rain_layer_vs_table([EMPTY], None, date(2026, 12, 1), log)
    assert not log.events


def test_aviso_cancelado_o_ya_no_vigente_no_cuenta():
    from dataclasses import replace
    t = _table()
    t.avisos = [replace(a, cancelled=True) if a.num in (490, 491) else a for a in t.avisos]
    assert _rain(date(2026, 12, 2), EMPTY, t) == []
    t.avisos = [replace(a, cancelled=False, current=False) if a.num in (490, 491) else a for a in t.avisos]
    assert _rain(date(2026, 12, 2), EMPTY, t) == []
    t.avisos = [replace(a, current=None) if a.num in (490, 491) else a for a in t.avisos]  # la forma HTML no lo dice
    assert len(_rain(date(2026, 12, 2), EMPTY, t)) == 1


# --- sin la tabla: los avisos del SENAMHI tal como llegan por Telegram y el COEN (22-12-2026) ----------------------

def _items():
    import json
    return json.loads((Path(__file__).parent / "fixtures" / "alertas-mapa"
                       / "avisos-senamhi-telegram-coen-20261222.json").read_text(encoding="utf-8"))


def _rain_items(today: date, st: dict = EMPTY) -> list:
    log = obs.EventLog()
    obs.rain_layer_vs_table([st], None, today, log, _items())
    return [e for e in log.events if e.code == "rain-layer-empty"]


def test_sin_tabla_avisa_con_el_aviso_del_coen_vigente():
    # «Aviso meteorológico N° 529 del SENAMHI: precipitaciones en la costa norte y sierra», válido del 21-12 05:00Z al
    # 24-12 04:59Z: en Lima, del 21 al 23. El 22 empezó ayer y sigue: avisa.
    ev = _rain_items(date(2026, 12, 22))
    assert len(ev) == 1 and ev[0].severity == "warning" and "N° 529" in ev[0].message
    assert "del 2026-12-21 al 2026-12-23" in ev[0].message and "1 aviso(s)" in ev[0].message


def test_sin_tabla_el_borde_de_cada_dia():
    assert _rain_items(date(2026, 12, 21)) != []    # «lluvias en la selva» (19–21, Telegram), su último día
    assert _rain_items(date(2026, 12, 23)) != []    # el N° 529, su último día
    # El 24: el N° 529 venció; «precipitaciones en la costa centro y sur» (23–25) empezó ayer: avisa por ese.
    ev = _rain_items(date(2026, 12, 24))
    assert len(ev) == 1 and "costa centro y sur" in ev[0].message
    assert _rain_items(date(2026, 12, 27)) == []    # todos vencieron


def test_sin_tabla_no_cuentan_los_avisos_de_corto_plazo_ni_los_de_temperatura():
    items = [i for i in _items() if not i["title"].startswith("Aviso meteorológico N° 529")
             and "lluvias en la selva" not in i["title"]]
    log = obs.EventLog()
    # El 21 el corto plazo «ante lluvias intensas» del COEN (boletín N° 353, del 20 a las 13:00 al 21 a las 13:00 en
    # Lima) empezó ayer y sigue, y hay avisos de temperatura vigentes: ninguno cuenta.
    obs.rain_layer_vs_table([EMPTY], None, date(2026, 12, 21), log, items)
    assert not log.events


def test_sin_tabla_el_dia_que_empieza_el_aviso_no_avisa():
    # El 23 solo «precipitaciones en la costa centro y sur» (23–25), que empieza ese día: la capa tiene un día.
    items = [i for i in _items() if not i["title"].startswith("Aviso meteorológico N° 529")]
    log = obs.EventLog()
    obs.rain_layer_vs_table([EMPTY], None, date(2026, 12, 23), log, items)
    assert not log.events


def test_sin_tabla_y_con_la_capa_llena_no_avisa():
    assert _rain_items(date(2026, 12, 22), {**EMPTY, "items": 2}) == []
