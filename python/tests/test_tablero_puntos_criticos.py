"""Los puntos críticos 2026 de la ANA en el mapa de «Cómo amaneció», contra lo que cuenta su servicio."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import pytest

from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import dia_real  # noqa: F401
from tools.build_rios_tablero import lee_puntos

RAIZ = Path(__file__).resolve().parents[2]
DEPTOS = [f"{k:02d}" for k in range(1, 26)]


def _doc(nombre: str) -> dict:
    return json.loads((RAIZ / "public/assets/capas/rios" / f"{nombre}.json").read_text(encoding="utf-8"))


def _filas() -> list[dict]:
    with (RAIZ / "data/rios/puntos-criticos-ana-2026.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _cuenta(filas, campo) -> dict:
    return dict(Counter(f[campo] for f in filas))


def test_los_puntos_criticos_son_los_que_cuenta_la_ana_y_ninguno_se_pierde():
    # Lo que respondió el servicio de la ANA al pedirle la cuenta (29 de diciembre de 2026), no lo que sale de sumar el archivo.
    filas = _filas()
    assert _cuenta(filas, "nivel") == {"Muy Alto": 973, "Alto": 798}
    assert _cuenta(filas, "tipo") == {"Río": 1231, "Quebrada": 540}
    dibujados = [p for d in DEPTOS for p in _doc(d)["puntos"]]
    assert len(dibujados) == len({r["codigo"] for r in filas}) == 1771
    assert _cuenta(dibujados, 2) == {3: 973, 2: 798}


def test_cada_punto_cae_en_su_distrito_o_a_menos_de_dos_kilometros():
    from enso.limites import _in_polys, limits

    lim = limits()
    lejos = []
    for p in lee_puntos():
        polys = lim.levels[6][p["ubigeo"]]["polys"]
        x, y = p["xy"][0] * lim.scale, p["xy"][1] * lim.scale
        if not _in_polys(x, y, polys) and lim._edge(x, y, polys)[0] > 2:
            lejos.append(p["codigo"])
    assert lejos == []


@pytest.mark.browser
def test_al_acercar_salen_los_puntos_con_su_periodo_y_su_nivel(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    page.locator("[data-cauces]").click()
    page.locator("[data-aparte='mapa'] path[data-depto='20']").click()
    page.wait_for_selector(".tb-cauces circle", state="attached")
    assert page.locator(".tb-cauces circle").count() == 95  # los que la ANA cuenta en Piura
    assert "periodo 2026: 80 de peligro muy alto y 15 de peligro alto" in page.locator(".tb-pie-cauces").inner_text()
