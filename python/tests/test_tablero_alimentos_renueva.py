"""«Alimentos» con la página abierta: trae lo recién leído, lo vuelve a pedir cada 15 minutos y dice cuándo se revisó cada fuente.

El reloj de estas pruebas empieza el 4 de enero de 2027. Lo que responde el sitio se cambia en la red; la página es la de verdad."""

from __future__ import annotations

import copy
import importlib.util
import json
import re
from datetime import timedelta
from pathlib import Path

import pytest
from test_tablero_alimentos_mandos import FRANJA, GEN, PER, cabe, papa, periodo, suya
from test_tablero_pantallas import AXE, sitio  # noqa: F401
from test_tablero_personal import WCAG
from test_tablero_publico import AHORA, CAJA, abre  # noqa: F401
from test_tablero_publico_alimentos import DOC, pagina  # noqa: F401

REVISION = ".ali-revision"
CUARTO = 15 * 60 * 1000


def z(minutos: float) -> str:
    return (AHORA + timedelta(minutes=minutos)).strftime("%Y-%m-%dT%H:%M:%SZ")


def estado(revisado: float, **falla) -> dict:
    fuente = {"nombre": "MIDAGRI, SIEA", "publica": "una vez al día", "revisado": z(revisado), "leido": z(revisado), "marca": "x", "hasta": "2027-01-03"}
    return {"schema": "tablero-alimentos-estado/1", "revisado": z(revisado), "cada": 15,
            "fuentes": [{"id": "siea", **fuente, "falla": falla or None}, {"id": "bcrp", **fuente, "nombre": "BCRP e INEI", "falla": None}]}


@pytest.fixture
def renovada(pagina):  # noqa: F811
    """(página, lo que responde el sitio). Se cambia ``sirve`` a mitad de la prueba, como cambia la rama. None: no responde."""
    sirve = {"precios.json": DOC, "periodos.json": PER, "generales.json": GEN, "estado.json": estado(-12)}
    pedidos: list[str] = []

    def atiende(route):
        nombre = route.request.url.rsplit("/", 1)[1]
        pedidos.append(nombre)
        cuerpo = sirve[nombre]
        route.fulfill(status=503, body="") if cuerpo is None else route.fulfill(content_type="application/json", body=json.dumps(cuerpo))

    def _abre(**opciones):
        page = pagina(**opciones)
        page.route("**/data/alimentos/*.json", atiende)
        page.reload()
        page.locator(f"{CAJA} {FRANJA} li").first.wait_for()
        pedidos.clear()
        return page
    _abre.sirve, _abre.pedidos = sirve, pedidos
    return _abre


def con_papa(precio: float, cambio: float) -> dict:
    otro = copy.deepcopy(PER)
    papa_ = otro["periodos"]["semana"]["alimentos"]["Papa"]
    papa_["precio"], papa_["mes" if "mes" in papa_ else "cambio"] = precio, cambio
    return otro


@pytest.mark.browser
def test_a_los_15_minutos_entra_lo_nuevo_sin_tocar_lo_que_la_persona_eligio(renovada):
    page = renovada()
    periodo(page, "semana")
    page.evaluate("document.querySelector('.ali-metodo').open = true")
    antes, elegido = papa(page), suya(page)
    renovada.sirve.update({"periodos.json": con_papa(9.87, 43.0), "estado.json": estado(14)})
    page.clock.fast_forward(CUARTO - 60_000)
    assert renovada.pedidos == [] and papa(page) == antes, "pidió antes de tiempo"
    page.clock.fast_forward(61_000)
    page.wait_for_function("(a) => ![...document.querySelectorAll('[data-seccion=ali-alimentos] tbody tr')].some((x) => x.innerText.startsWith('Papa') && x.innerText.includes(a))", arg=antes)
    assert "43" in papa(page) and sorted(renovada.pedidos) == sorted(renovada.sirve)
    assert suya(page) == elegido and page.locator("button[data-periodo=semana]:visible").get_attribute("aria-pressed") == "true"
    assert page.evaluate("document.querySelector('.ali-metodo').open") is True
    assert re.search(r"Fuentes revisadas\s+hace [12] min", page.locator(REVISION).inner_text())


@pytest.mark.browser
def test_si_el_sitio_deja_de_responder_sigue_lo_que_se_veia_y_a_la_hora_dice_atrasado(renovada):
    renovada.sirve["periodos.json"] = con_papa(9.87, 43.0)
    page = renovada()
    periodo(page, "semana")
    assert "43" in papa(page) and "Atrasado" not in page.locator(REVISION).inner_text()
    renovada.sirve.update(dict.fromkeys(["periodos.json", "estado.json"], None))
    for _ in range(4):
        page.clock.fast_forward(CUARTO)
        page.wait_for_timeout(150)
    assert "43" in papa(page), "volvió a la copia vieja del sitio"
    texto = page.locator(REVISION).inner_text()
    assert "Atrasado" in texto and "hace 1 h" in texto


@pytest.mark.browser
def test_si_el_sitio_contesta_con_su_copia_de_un_dia_anterior_no_se_retrocede(renovada):
    """La rama no responde y functions/_lib/alimentos-datos.js sirve la copia publicada, con un 200."""
    renovada.sirve["periodos.json"] = {**con_papa(9.87, 43.0), "extraido": "2027-01-03"}
    page = renovada()
    periodo(page, "semana")
    renovada.sirve["periodos.json"] = PER
    page.clock.fast_forward(CUARTO + 1000)
    page.wait_for_timeout(200)
    assert len(renovada.pedidos) == 4 and "43" in papa(page)


@pytest.mark.browser
@pytest.mark.parametrize("ancho", [1366, 390])
def test_dice_que_fuente_falla_desde_cuando_y_que_sigue_lo_ultimo(renovada, ancho):
    renovada.sirve["estado.json"] = estado(-12, causa="rechaza", que="La fuente rechaza el pedido", quien="El equipo", detalle="HTTP 403 interno", desde=z(-180))
    page = renovada(ancho=ancho, alto=800)
    texto = page.locator(REVISION).inner_text()
    assert "hace 12 min" in texto and "MIDAGRI, SIEA: la fuente rechaza el pedido." in texto and "Sigue lo último que se leyó" in texto
    assert "BCRP" not in texto and "HTTP" not in texto
    page.locator(f"{REVISION} button.tb-i").click()
    nota = page.locator("[role=tooltip]:visible, .tb-explica:visible").first
    assert "Publica una vez al día" in nota.inner_text() and "Llega al 3 ene" in nota.inner_text() and "cada 15 minutos" in nota.inner_text()
    assert "Se armó el 30 dic 2026, y todavía no se rehace solo" in nota.inner_text(), "«Último mes» no lo renueva este trabajo: hay que decirlo"
    cabe(page, ancho)


@pytest.mark.browser
def test_sin_la_rama_la_pagina_abre_con_la_copia_del_sitio_y_no_inventa_una_hora(renovada):
    renovada.sirve.update(dict.fromkeys(renovada.sirve))
    page = renovada()
    assert "No se sabe cuándo se revisaron" in page.locator(REVISION).inner_text()
    assert page.locator(f"{FRANJA} li").count() == 6


@pytest.mark.browser
@pytest.mark.parametrize("modo", ["claro", "oscuro"])
def test_la_linea_de_la_revision_se_lee_en_los_dos_modos(renovada, modo):
    renovada.sirve["estado.json"] = estado(-120, causa="caida", que="La fuente no responde", quien="Nadie", detalle="x", desde=z(-180))
    page = renovada(estilo={"modo": modo})
    page.evaluate((Path(importlib.util.find_spec("axe_playwright_python").origin).parent / "axe.min.js").read_text(encoding="utf-8"))
    assert page.evaluate(AXE, WCAG) == []
