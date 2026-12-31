"""El control que decide si una edición se publica (``nucleo_cuenta``) lee la lista de distritos de un aviso de quebradas.

El 30-12-2026 a las 22:55 el sitio no se publicó: Mi zona daba amarillo en Chachapoyas y el control, naranja. Tenía razón Mi zona. El
aviso naranja nombra 641 distritos y Chachapoyas no está; el control solo leía «Amazonas». Hasta esa noche la lista salía cortada en 600,
Mi zona no podía descartar a nadie y los dos daban lo mismo, de más."""

from __future__ import annotations

import csv
import gzip
import json
import subprocess
from datetime import timedelta

import nucleo_cuenta as cuenta
import pytest
from conftest import FIX
from test_geo_console import JS, _need_node

MAPA = FIX.parent / "alertas-mapa"
DISTRITOS = [f["ubigeo"] for f in csv.DictReader((FIX.parent.parent / "geo" / "indeci-distritos.csv").open(encoding="utf-8"))]
CHACHAPOYAS, LEIMEBAMBA = "010101", "010110"


def _edicion(dia: str) -> dict:
    return json.loads(gzip.decompress((MAPA / f"alertas-{dia}.json.gz").read_bytes()))


def _avisos(feed: dict) -> list[dict]:
    return next(g["items"] for g in feed["groups"] if g["id"] == "alertas")


def _solo_naranja(cambia=lambda filas: filas) -> dict:
    """El aviso naranja de quebradas de esa noche y ninguno más, con su lista cambiada."""
    feed = _edicion("2026-12-31")
    [aviso] = [a for a in _avisos(feed) if "quebradas por lluvias, nivel 3" in a["title"]]
    aviso["detail"]["areas"] = cambia(aviso["detail"]["areas"])
    return {**feed, "groups": [{"id": "alertas", "items": [aviso]}]}


def _nivel_en(feed: dict, distrito: str) -> int:
    return cuenta.en_distrito(feed, cuenta.hora(feed["generatedAt"]), distrito)


def test_el_caso_real_chachapoyas_es_amarillo_y_leimebamba_naranja():
    feed = _edicion("2026-12-31")
    assert (_nivel_en(feed, CHACHAPOYAS), _nivel_en(feed, LEIMEBAMBA)) == (1, 2)
    assert (_nivel_en(_solo_naranja(), CHACHAPOYAS), _nivel_en(_solo_naranja(), LEIMEBAMBA)) == (0, 2)


@pytest.mark.parametrize("cambia", [
    lambda filas: filas[:600],
    lambda filas: [f for f in filas if f["code"] != LEIMEBAMBA],
    lambda filas: [{**filas[0], "code": None}, *filas[1:]],
    lambda filas: [{k: v for k, v in f.items() if k != "n"} for f in filas],
    lambda filas: [*filas, filas[0]],
    lambda filas: [],
], ids=["cortada-en-600", "falta-un-distrito", "fila-sin-codigo", "sin-cuantas", "fila-repetida", "sin-lista"])
def test_con_la_lista_incompleta_vale_todo_el_departamento(cambia):
    """Un distrito que no está puede ser justo el que falta: el control se queda con el nivel más alto."""
    assert [_nivel_en(_solo_naranja(cambia), d) for d in (CHACHAPOYAS, LEIMEBAMBA)] == [2, 2]


def test_un_departamento_que_el_aviso_nombra_y_la_lista_no_trae_cuenta_entero():
    feed = _solo_naranja()
    [aviso] = _avisos(feed)
    assert _nivel_en(feed, "180101") == 0
    aviso["geo"]["places"].append({"code": "18"})
    assert _nivel_en(feed, "180101") == 2


def _de_mi_zona(tmp_path, feed: dict, horas: list) -> list[dict]:
    (tmp_path / "in.json").write_text(json.dumps({"alerts": _avisos(feed), "times": [h.isoformat() for h in horas], "places": DISTRITOS}), encoding="utf-8")
    r = subprocess.run([_need_node(), str(JS / "mi-zona-nivel.mjs"), str(tmp_path / "in.json")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


@pytest.mark.parametrize("dia", ["2026-12-25", "2026-12-28", "2026-12-31"])
def test_mi_zona_y_el_control_dan_lo_mismo_en_los_1891_distritos(tmp_path, dia):
    """La revisión corta mira un distrito por nivel: aquí van todos, a la hora de la edición y ocho horas después."""
    feed = _edicion(dia)
    horas = [cuenta.hora(feed["generatedAt"]) + timedelta(hours=h, seconds=30) for h in (0, 8)]
    for hora, sitio in zip(horas, _de_mi_zona(tmp_path, feed, horas), strict=True):
        distintos = {d: (n, suyo) for d, n in sitio.items() if n != (suyo := cuenta.en_distrito(feed, hora, d))}
        assert len(sitio) == 1891 and not distintos, (len(distintos), dict(list(distintos.items())[:5]))


@pytest.mark.parametrize("dia", ["2026-12-25", "2026-12-28", "2026-12-31"])
def test_leer_la_lista_no_baja_el_nivel_de_ningun_departamento(dia, monkeypatch):
    feed = _edicion(dia)
    hora = cuenta.hora(feed["generatedAt"])
    con_lista = cuenta.por_departamento(feed, hora)
    monkeypatch.setattr(cuenta, "_de_su_lista", lambda aviso: [])
    assert con_lista == cuenta.por_departamento(feed, hora)
