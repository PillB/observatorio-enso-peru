"""Vías, caminos y diésel del día, leídos de las dos ramas: qué sale y por qué se detiene. Los cortes son los del 31 de diciembre de 2026; la historia, inventada."""
from __future__ import annotations

import json
import subprocess
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

from enso.cadenas.datos_base import Fila, escribe
from enso.cadenas.refresco import FuenteCambio
from enso.tablero.ext_base import FuenteCaida
from tools import cadenas_hoy as t

DIA = timedelta(days=1)
HOY = date(2027, 1, 1)
VIAS = (Path(__file__).parent / "fixtures" / "cadenas" / "vias-mtc-2026-12-31.csv").read_text(encoding="utf-8")
REPORTES = "reporte,fuente,interrumpidos,restringidos\n2026-12-30 dia,x,9,1\n2026-12-31 dia,x,6,1\n"
PRECIOS = {"registrosHasta": "2026-12-31T09:59:47Z", "pais": {"regular": [18.99, 5272], "diesel": [21.0, 5423]}}
BUENO = {"vias_mtc.csv": VIAS, "vias_mtc_reportes.csv": REPORTES, "precios.json": json.dumps(PRECIOS)}


def _trae(**cambia):
    hay = {**BUENO, **{k.replace("__", "."): v for k, v in cambia.items()}}
    return lambda rama, archivo: hay[archivo]


@pytest.fixture(scope="module")
def historia(tmp_path_factory):
    """Cuatro años en que la cebolla viene de Camaná, el limón de Contralmirante Villar y lo demás de Huancayo."""
    carpeta, dias = tmp_path_factory.mktemp("historia"), [date(2022, 12, 26) + n * DIA for n in range(365 * 4 + 6)]
    viene = {"cebolla": "0402", "limon": "2402"}
    escribe(carpeta / "siea-ingreso.csv.gz", (Fila(f"ingreso.{que}", "15", d, 100.0, d) for que in t.ALIMENTOS for d in dias))
    escribe(carpeta / "siea-origen.csv.gz", (Fila(f"origen.{que}", lugar, d, 100.0, d)
            for que in t.ALIMENTOS for d in dias for lugar in {viene.get(que, "1201"), viene.get(que, "1201")[:2]}))
    return carpeta


# --- Lo que sale -------------------------------------------------------------------------------------------------------------

def _vias(caminos, que, como="cortes", dice="via"):
    """Por lugar de origen, las vías cortadas (o con paso a medias) en su ruta usual."""
    (suyo,) = (x for x in caminos if que in x["nodo"])
    return {o["lugar"]: {c[dice] for c in o.get(como, ())} for o in suyo["origenes"] if o["parte"]}


def test_los_cortes_del_dia_y_por_donde_viene_cada_alimento(historia):
    """La Panamericana Sur estaba cortada en Atico y Chala: la cebolla de Camaná no tenía paso. La papa de Huancayo sí."""
    sale = t.caminos_y_vias(_trae(), historia, HOY)
    (vias,), caminos = sale["vias"]["nodos"], sale["caminos"]["caminos"]
    assert vias["hoy"] == {"valor": 6, "fecha": "2026-12-31"} and vias["normal"]["valor"] == 2.0
    assert len(caminos) == len(t.ALIMENTOS) and _vias(caminos, "papa") == {"1201": set()} and _vias(caminos, "cebolla") == {"0402": {"PE-1S"}}
    assert [_vias(caminos, "limon", como, "km")["2402"] for como in ("cortes", "restringida")] == [{"1111"}, {"1250"}]


def test_una_semana_con_menos_de_seis_dias_no_dice_cuanto_suele_llegar(tmp_path):
    lunes = date(2026, 12, 7)
    escribe(tmp_path / "siea-ingreso.csv.gz", (Fila("ingreso.papa", "15", lunes + n * DIA, 10.0, HOY) for n in range(14) if n not in (8, 9)))
    assert t._semanas(tmp_path) == {"papa": {lunes: 70.0}}


def test_el_diesel_sigue_la_serie_de_ayer_o_empieza_por_la_de_la_pagina():
    (primero,) = t.diesel(_trae(), HOY)["diesel"]["nodos"]
    assert primero["hoy"] == {"valor": 21.0, "fecha": "2026-12-31"} and primero["serie"][0][0] == "2026-02-04"
    maniana = json.dumps({**PRECIOS, "registrosHasta": "2027-01-02T09:00:00Z", "pais": {"diesel": [20.9, 5000]}})
    (segundo,) = t.diesel(_trae(precios__json=maniana), HOY + DIA, {"nodos": [primero]})["diesel"]["nodos"]
    assert segundo["serie"] == [*primero["serie"], ["2027-01-02", 20.9]]


# --- Lo que lo detiene -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cambia,hoy,falla,que", [
    ({"vias_mtc__csv": VIAS.replace("ubigeo", "cod_ubigeo", 1)}, HOY, FuenteCambio, "a vias_mtc.csv le falta ubigeo"),
    ({"vias_mtc_reportes__csv": REPORTES.splitlines()[0]}, HOY, FuenteCaida, "vias_mtc_reportes.csv vino sin filas"),
    ({"vias_mtc_reportes__csv": ""}, HOY, FuenteCambio, "le falta interrumpidos, reporte, restringidos"),
    ({}, HOY + 2 * DIA, FuenteCaida, "«Cortes totales en vías nacionales» es del 2026-12-31 y hoy es 2027-01-03"),
    ({}, date(2026, 12, 30), FuenteCaida, "es del 2026-12-31 y hoy es 2026-12-30"),
    ({"vias_mtc_reportes__csv": REPORTES.replace(",6,", ",22,")}, HOY, FuenteCaida, "cuenta 22 cortes y vias_mtc.csv trae 6"),
], ids=["columna", "sin filas", "vacío", "atrasado", "de mañana", "no cuadra"])
def test_las_vias_se_detienen_y_dicen_por_que(historia, cambia, hoy, falla, que):
    with pytest.raises(falla, match=que):
        t.caminos_y_vias(_trae(**cambia), historia, hoy)


@pytest.mark.parametrize("precios,hoy,falla,que", [
    ({**PRECIOS, "pais": {"diesel_b5": [21.0, 5423]}}, HOY, FuenteCambio, "ya no trae el diésel del país como antes: KeyError"),
    ({**PRECIOS, "pais": {"diesel": [None, 0]}}, HOY, FuenteCambio, "ya no trae el diésel"),
    ({**PRECIOS, "registrosHasta": None}, HOY, FuenteCambio, "ya no trae el diésel"),
    ({**PRECIOS, "pais": {"diesel": [5.55, 5423]}}, HOY, FuenteCambio, r"pasó de 21.1 \(2026-12-30\) a 5.55 \(2026-12-31\): parece otra unidad"),
    ({**PRECIOS, "pais": {"diesel": [79.5, 5423]}}, HOY, FuenteCambio, "parece otra unidad"),
    (PRECIOS, HOY + 14 * DIA, FuenteCaida, "«Diésel» es del 2026-12-31 y hoy es 2027-01-15"),
    ({**PRECIOS, "registrosHasta": "2027-01-02T00:00:00Z"}, HOY, FuenteCaida, "es del 2027-01-02 y hoy es 2027-01-01"),
], ids=["campo", "sin precio", "sin fecha", "por litro", "por balde", "atrasado", "de mañana"])
def test_el_diesel_se_detiene_y_dice_por_que(precios, hoy, falla, que):
    with pytest.raises(falla, match=que):
        t.diesel(_trae(precios__json=json.dumps(precios)), hoy)


def test_los_dos_archivos_de_una_rama_son_de_la_misma_entrega(monkeypatch):
    """Si alguien entrega entre un pedido y otro, el segundo todavía se lee de la primera."""
    entregas, pedidos = iter(["a" * 40, "b" * 40]), []
    monkeypatch.setattr(t.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, f"{next(entregas)}\trefs/heads/x\n", ""))

    def responde(pedido):
        pedidos.append(pedido.url.path.split("/")[3])
        return httpx.Response(200, text="bien") if "vias" in pedido.url.path else httpx.Response(404)
    trae = t.de_github(httpx.Client(transport=httpx.MockTransport(responde)))
    assert trae(t.VIAS, "vias_mtc.csv") == trae(t.VIAS, "vias_mtc_reportes.csv") == "bien" and pedidos == ["a" * 40] * 2
    with pytest.raises(FuenteCaida, match="no se pudo leer precios.json de data-combustibles"):
        trae(t.COMBUSTIBLES, "precios.json")


def test_una_rama_que_ya_no_esta_lo_dice(monkeypatch):
    monkeypatch.setattr(t.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "", ""))
    with pytest.raises(FuenteCaida, match="la rama data-vias-mtc no está"):
        t.de_github(httpx.Client())(t.VIAS, "vias_mtc.csv")
