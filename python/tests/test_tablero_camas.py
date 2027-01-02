"""«Camas de hospital» en el navegador: una cifra del país, cinco zonas, el mapa y los 25 departamentos, con el documento real del 29 de diciembre.

Las sumas de aquí se hacen con el documento, no con lo que la página escribe.
"""
from __future__ import annotations

import re
import subprocess
from datetime import datetime, timezone

import pytest
from test_geo_console import _need_node
from test_tablero_estilos import ESTILOS, MODOS
from test_tablero_pantallas import JS, abre, expect, sitio  # noqa: F401
from test_tablero_periodo import dia_29  # noqa: F401
from test_tablero_personal import dia_real  # noqa: F401

from tools import tablero_legible as legible

EL_29 = datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc)
CAJA = ".tb-publica"
MAPA, TABLA = f"{CAJA} [data-seccion=cam-mapa]", f"{CAJA} [data-seccion=cam-deptos]"


def test_las_cuentas_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-camas.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-4000:] + r.stderr[-1000:]


def _de_essalud(base: dict, codigo: str) -> dict:
    """360 camas en cada departamento, con 300 ocupadas en promedio; el país suma los 25."""
    veces, ambito = (25, base["ambito"]) if codigo == "PE" else (1, {"nivel": "departamento", "codigo": codigo, "nombre": codigo})
    quedan = {k: v for k, v in base.items() if k not in {"serie", "acumula", "anterior", "enlace"}}
    return {**quedan, "id": f"essalud-camas-ocupadas:{codigo}", "ambito": ambito, "valor": 300 * veces, "denominador": 360 * veces, "fuente": "essalud-camas", "datosHasta": "2026-12-01T04:59:59Z",
            "nombre": "Camas de EsSalud ocupadas en promedio en noviembre de 2026"}


def _de_clinicas(base: dict, codigo: str) -> dict:
    """100 camas en cada departamento, sin decir cuántas están libres."""
    return {**_de_essalud(base, codigo), "id": f"clinicas-camas:{codigo}", "valor": 2500 if codigo == "PE" else 100, "denominador": None, "nivel": None, "fuente": "clinicas-camas",
            "nombre": f"Camas en {250 if codigo == 'PE' else 10} establecimientos privados, noviembre de 2026"}


def con_essalud(dia: dict) -> None:
    externo = dia["externo"]
    base = next(i for i in externo["indicadores"] if i["id"] == "camas-disponibles:PE")
    ficha = next(f for f in externo["fuentes"] if f["id"] == "minsa-camas-dengue")
    externo["fuentes"].append({**ficha, "id": "essalud-camas", "institucion": "EsSalud", "datosHasta": "2026-12-01T04:59:59Z", "maxAtrasoHoras": 1488, "url": "https://www.gob.pe/institucion/essalud/"})
    externo["fuentes"].append({**externo["fuentes"][-1], "id": "clinicas-camas", "institucion": "SUSALUD", "url": "http://datos.susalud.gob.pe/"})
    externo["indicadores"] += [de(base, c) for de in (_de_essalud, _de_clinicas) for c in ("PE", *(f"{n:02}" for n in range(1, 26)))]


@pytest.fixture
def pagina(abre, dia_29):  # noqa: F811
    con_essalud(dia_29)

    def _pagina(ancho=1366, alto=768, estilo=None, ahora=EL_29):
        page, _ = abre(dia_29, ancho=ancho, alto=alto, ahora=ahora)
        if estilo:
            page.evaluate("(v) => localStorage.setItem('enso-tablero-preferencias-v1', JSON.stringify(v))", {"v": 1, "orden": {}, "plegadas": [], "ocultos": {}, "periodo": "hoy", **estilo})
        page.goto(page.url.split("#")[0] + "#/publico/camas")
        if estilo:
            page.reload()
        page.locator(f"{MAPA} path[data-depto]").first.wait_for()
        return page
    return _pagina


def ocupadas(dia, familia: str, codigo: str) -> str:
    x = next(i for i in dia["externo"]["indicadores"] if i["id"] == f"{familia}:{codigo}")
    return f"{100 * (x['denominador'] - x['valor']) // x['denominador']} %"


def texto(loc) -> str:
    return loc.inner_text().replace("\u00a0", " ")


@pytest.mark.browser
def test_una_cifra_del_pais_y_las_mismas_por_departamento_que_trae_la_fuente(pagina, dia_29):  # noqa: F811
    page = pagina()
    assert texto(page.locator(".cam-pais b").first) == ocupadas(dia_29, "camas-disponibles", "PE")
    for codigo in ("23", "15", "20"):
        assert texto(page.locator(f"[data-fila='{codigo}'] td b").first) == ocupadas(dia_29, "camas-disponibles", codigo)
    expect(page.locator(".cam-titulo")).to_contain_text("no incluye EsSalud, clínicas ni hospitales militares")
    assert page.locator(".cam-zona").count() == 5
    escritas = [t for t in page.locator(f"{MAPA} svg text").all_text_contents() if t.strip()]
    assert escritas and all(re.fullmatch(r"\d{1,3}", t.strip()) for t in escritas), escritas


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
def test_cada_tipo_de_cama_y_cada_departamento_responde(pagina, ancho, alto):
    page = pagina(ancho, alto)
    fallas = []
    page.on("pageerror", lambda e: fallas.append(str(e)))
    tipo = page.locator("select[name=tipo]")
    leyendas = set()
    for v in ("camas", "uci", "uviclin"):
        tipo.select_option(v)
        expect(tipo).to_be_focused()
        leyendas.add(page.locator(f"{MAPA} .tb-leyenda-m").inner_text())
        codigos = page.locator(f"{MAPA} path[data-depto]").evaluate_all("l => l.map((p) => p.dataset.depto)")
        assert len(set(codigos)) == 25
        for c in codigos:
            page.locator(f"{MAPA} path[data-depto='{c}']").dispatch_event("click")
            assert page.locator(".cam-marcada").evaluate_all("l => l.map((f) => f.dataset.fila)") == [c]
    assert len(leyendas) == 3 and "#/publico/camas" in page.url
    assert not re.search(r"undefined|NaN|\[object", page.locator(CAJA).inner_text())
    assert fallas == [] and page.evaluate("document.documentElement.scrollWidth") <= ancho


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 600), (1366, 768), (1536, 730), (1920, 1080)])
def test_todo_entra_en_la_pantalla(pagina, ancho, alto):
    page = pagina(ancho, alto)
    d = page.evaluate("[document.documentElement.scrollWidth - innerWidth, document.documentElement.scrollHeight - innerHeight]")
    assert max(d) <= 0, d
    menu = page.locator(".tb-cab:visible nav a").evaluate_all("l => new Set(l.map((a) => Math.round(a.getBoundingClientRect().top))).size")
    assert menu == 1, "el menú va en un renglón"


@pytest.mark.browser
@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("estilo", ESTILOS)
def test_se_lee_en_cada_estilo(pagina, estilo, modo):
    page = pagina(estilo={"estilo": estilo, "modo": modo}, alto=1900)  # la tabla entera a la vista: lo que un cuadro recorta no se puede medir
    page.evaluate("async () => { await document.fonts.ready; }")
    assert page.evaluate("[document.documentElement.dataset.estilo, document.documentElement.dataset.theme]") == [estilo, modo]
    assert len(legible.mide(page, "body")) >= 3 and legible.no_se_leen(page, "body") == []


@pytest.mark.browser
def test_plegar_y_quitar_se_anuncia_y_vuelve(pagina):
    page = pagina()
    for s in ("cam-zonas", "cam-mapa", "cam-deptos"):
        page.locator(f"[data-pliega={s}]").click()
        expect(page.locator(f"[data-seccion={s}].tb-plegada")).to_contain_text("ocupadas en")
        page.locator(f"[data-pliega={s}]").click()
        expect(page.locator(f"[data-seccion={s}].tb-plegada")).to_have_count(0)
    page.locator(".tb-cab:visible [data-personalizar=boton]").click()
    page.locator("[data-casilla='zonas:centro']").uncheck()
    page.locator("[data-listo]").click()
    zonas = page.locator("[data-seccion=cam-zonas]")
    expect(zonas).to_contain_text("Fuera de su vista: Centro")
    assert zonas.locator(".cam-zona").count() == 4


@pytest.mark.browser
def test_un_dia_despues_sin_datos_nuevos_dice_que_esta_atrasado(pagina):
    page = pagina(ahora=datetime(2026, 12, 31, 18, 20, tzinfo=timezone.utc))
    expect(page.locator(".cam-titulo [role=status]")).to_contain_text("Dato atrasado")


@pytest.mark.browser
@pytest.mark.parametrize(("ancho", "alto"), [(1366, 768), (390, 844)])
def test_las_camas_de_essalud_van_con_su_mes_y_no_cambian_las_del_minsa(pagina, dia_29, ancho, alto):  # noqa: F811
    page = pagina(ancho, alto)
    assert texto(page.locator(f"{CAJA} .cam-pais")).startswith(ocupadas(dia_29, "camas-disponibles", "PE"))
    assert "83 % 7500 de 9000 camas ocupadas, en promedio en noviembre de 2026" in re.sub(r"\s+", " ", texto(page.locator(f"{CAJA} .cam-essalud")))
    lima = page.locator(f"{CAJA} .cam-zona", has_text="Lima y Callao")
    assert "EsSalud, noviembre de 2026 83 % 600 de 720" in re.sub(r"\s+", " ", texto(lima))
    assert "Clínicas: 2500 camas en total en 250 establecimientos privados, noviembre de 2026" in re.sub(r"\s+", " ", texto(page.locator(f"{CAJA} .cam-clinicas")))
    assert "Clínicas 200 camas" in re.sub(r"\s+", " ", texto(lima))
    assert page.locator(f"{TABLA} [data-fila='23'] td").count() == 5
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
