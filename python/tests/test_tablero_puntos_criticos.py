"""Los puntos críticos 2026 de la ANA en el mapa de «Cómo amaneció», contra lo que cuenta su servicio."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import pytest

from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_personal import dia_real  # noqa: F401
from tools.build_rios_tablero import lee_puntos, periodo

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


def _dibujados(depto: str) -> set:
    return {(p[4], p[5]) for p in _doc(depto)["puntos"]}


def test_un_punto_del_limite_sale_en_el_departamento_que_nombra_la_ana():
    # Su ubigeo decía La Libertad y el Callao; la fila nombra Chimbote y San Martín de Porres, a 210 m o menos.
    assert ("Santa", "Chimbote") in _dibujados("02") and ("Santa", "Chimbote") not in _dibujados("13")
    assert ("Chillón", "San Martín de Porres") in _dibujados("15") and _doc("07")["puntos"] == []


def test_donde_se_equivoca_el_nombre_vale_el_lugar():
    # Tres filas de Matalaque dicen Arequipa: sus coordenadas caen en Moquegua, a más de 14 km del límite.
    assert "Matalaque" in {d for _, d in _dibujados("18")} and "Matalaque" not in {d for _, d in _dibujados("04")}


def test_un_punto_nuevo_que_se_contradice_detiene_la_herramienta(tmp_path):
    filas = _filas()[:2]
    filas[0] |= {"codigo": "2026_9999", "ubigeo": "070106", "departamento": "Lima"}
    ruta = tmp_path / "p.csv"
    with ruta.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    with pytest.raises(SystemExit, match="2026_9999"):
        lee_puntos(ruta)


def test_el_periodo_sale_de_los_datos_y_no_se_mezclan_dos():
    assert {_doc(d)["periodo"] for d in DEPTOS} == {2026}
    assert periodo([{"codigo": "2027_1"}, {"codigo": "2027_2"}]) == 2027
    with pytest.raises(SystemExit, match="2026.*2027"):
        periodo([{"codigo": "2026_1"}, {"codigo": "2027_1"}])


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
    titulos = page.locator(".tb-cauces circle title").evaluate_all("l => l.map((e) => e.textContent)")
    assert any(t.startswith("Río Piura, ") for t in titulos)
    assert not [t for t in titulos if t.startswith(("Río Río", "Quebrada Quebrada"))]
    assert "periodo 2026: 80 de peligro muy alto y 15 de peligro alto" in page.locator(".tb-pie-cauces").inner_text()
