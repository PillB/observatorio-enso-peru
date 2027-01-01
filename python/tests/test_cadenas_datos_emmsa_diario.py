"""Lo que el operador del mercado dijo cada día, anotado antes de que lo pise. Con respuestas reales de su consulta de 2017."""
from __future__ import annotations

import csv
import gzip
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

from tools import cadenas_emmsa_diario as t

CRUDOS = {date.fromisoformat(d): x for d, x in json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "cadenas" / "emmsa.json.gz").read_bytes()))["crudos"].items()}
VISPERA, NAVIDAD = date(2017, 12, 24), date(2017, 12, 25)
MARZO = date(2017, 3, 16)
LIMON, BOLSA = "emmsa-precio.limon.bolsa", ("30", "02")
UNA, OTRA = datetime(2017, 3, 16, 1, 20, tzinfo=t.LIMA), datetime(2017, 3, 17, 4, 20, tzinfo=t.LIMA)


def precios(*dias):
    return {d: CRUDOS[d]["precio"] for d in dias}


def lineas(archivo):
    with archivo.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_se_anota_el_precio_promedio_de_cada_dia():
    dice = t.dicho(precios(MARZO - timedelta(days=1), MARZO))
    assert (dice["2017-03-15", LIMON], dice["2017-03-16", LIMON]) == ("2.31", "1.33")


def test_el_feriado_que_repite_la_vispera_no_se_anota():
    dice = t.dicho(precios(VISPERA, NAVIDAD))
    assert {fecha for fecha, _ in dice} == {"2017-12-24"}


def test_el_archivo_solo_crece_y_lo_igual_no_se_repite(tmp_path):
    archivo, antes = tmp_path / "leido.csv", t.dicho(precios(MARZO))
    assert t.anota(archivo, antes, UNA) == len(antes) == 2 and t.anota(archivo, antes, OTRA) == 0
    escrito = archivo.read_text(encoding="utf-8")
    assert t.anota(archivo, {**antes, ("2017-03-16", LIMON): "1.45"}, OTRA) == 1
    assert archivo.read_text(encoding="utf-8") == escrito + f"2017-03-17T04:20-05:00,2017-03-16,{LIMON},1.45\n", "la corrección va aparte, y lo que dijo primero se queda"
    assert t.anota(archivo, {("2017-03-16", LIMON): "1.45"}, OTRA) == 0, "se compara con lo último que se anotó"


@pytest.fixture
def red(monkeypatch):
    """``red(responde)`` hace que la consulta dé lo que diga ``responde(día)``; devuelve los días pedidos."""
    def arma(responde):
        pedidos = []
        def atiende(peticion):
            assert peticion.headers["user-agent"] == t.UA
            cuerpo = parse_qs(peticion.content.decode())
            pedidos.append(date(*(int(cuerpo[c][0]) for c in ("anoenc", "mesenc", "numero"))))
            return responde(pedidos[-1])
        cliente = httpx.Client
        monkeypatch.setattr(t.httpx, "Client", lambda **k: cliente(transport=httpx.MockTransport(atiende), headers=k["headers"]))
        return pedidos
    return arma


def test_se_piden_hoy_ayer_y_anteayer_y_queda_la_hora_en_que_se_leyo(red, tmp_path, capsys):
    hoy = datetime.now(t.LIMA).date()
    pedidos = red(lambda d: httpx.Response(200, json=CRUDOS[MARZO - (hoy - d)]["precio"]))
    assert t.main(["--archivo", str(tmp_path / "leido.csv")]) == 0
    limon = [f for f in lineas(tmp_path / "leido.csv") if f["serie"] == LIMON]
    assert sorted(pedidos) == [hoy - timedelta(days=2), hoy - timedelta(days=1), hoy]
    assert [(f["fecha"], f["valor"]) for f in limon] == [(f"{hoy - timedelta(days=2)}", "1.25"), (f"{hoy - timedelta(days=1)}", "2.31"), (f"{hoy}", "1.33")]
    assert datetime.fromisoformat(limon[0]["leido"]).date() == hoy and "precios nuevos" in capsys.readouterr().out


def test_si_la_fuente_falla_no_se_escribe_nada_y_se_dice(red, tmp_path, capsys):
    red(lambda d: httpx.Response(403, text="no"))
    assert t.main(["--archivo", str(tmp_path / "leido.csv")]) == 1
    assert not (tmp_path / "leido.csv").exists() and "EMMSA no dio su consulta" in capsys.readouterr().err


def test_el_robot_lo_anota_en_cada_ronda_antes_de_guardar_y_sin_detenerla():
    pasos = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "cadenas-datos.yml").read_text(encoding="utf-8").split("\n      - ")
    corre = [next((i for i, x in enumerate(pasos) if que in x), -1) for que in ("tools.cadenas_refresca --rama", "tools.cadenas_emmsa_diario --archivo", "sube-rama.sh data-cadenas")]
    assert -1 < corre[0] < corre[1] < corre[2], "después de guardar no se sube, y antes de la ronda no hay carpeta"
    assert "continue-on-error: true" in pasos[corre[1]] and '"$RUNNER_TEMP/cadenas/emmsa-leido.csv"' in pasos[corre[1]]
