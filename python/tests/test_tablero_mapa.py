"""El mapa del Tablero: que esté al día con sus partes y con las pantallas de verdad, y que lo que una persona marca en él
llegue entero a su agente y a la copia de docs/.

Las reglas sobre las marcas se prueban con ``node --test``; aquí, la herramienta y lo que solo se ve en un navegador.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from test_geo_console import _need_node

from tools import tablero_mapa as mapa
from tools import tablero_mapa_capturas as camara
from tools import tablero_mapa_ejemplo as ejemplo

RAIZ = Path(__file__).resolve().parents[2]
CONTRATO = RAIZ / "docs/tablero/contrato"


def _contrato():
    spec = importlib.util.spec_from_file_location("validar_contrato_mapa", CONTRATO / "validar.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture
def copia(tmp_path, monkeypatch):
    """Un mapa aparte, sin marcas, para no escribir en docs/."""
    destino = tmp_path / "mapa-tablero.html"
    destino.write_text(mapa.arma(mapa.actual()[0], mapa.SIN_MARCAS), encoding="utf-8", newline="\n")
    monkeypatch.setattr(mapa, "MAPA", destino)
    monkeypatch.setattr(mapa, "RAIZ", tmp_path)
    return destino


def test_la_logica_con_node():
    r = subprocess.run([_need_node(), "--test", str(Path(__file__).parent / "js/tablero-mapa.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert "# fail 0" in r.stdout and "# skipped 0" in r.stdout


def test_el_mapa_publicado_sale_de_sus_partes():
    assert mapa.main(["--check"]) == 0, "Desde python/: python -m tools.tablero_mapa"


def test_check_nota_un_cambio_a_mano(copia, capsys):
    assert mapa.main(["--check"]) == 0
    copia.write_text(copia.read_text(encoding="utf-8").replace("Mapa del Tablero</title>", "Otro</title>"), encoding="utf-8")
    assert mapa.main(["--check"]) == 1
    assert "no coincide" in capsys.readouterr().out


def test_los_datos_de_ejemplo_cumplen_el_contrato_y_se_declaran_inventados():
    configuracion = json.loads((CONTRATO / "ejemplos/interno.json").read_text(encoding="utf-8"))["configuracion"]
    datos, valida = ejemplo.documentos(configuracion), _contrato().validar
    documentos = [*datos["estado"].items(), ("interno", datos["ayer"])]
    assert [valida(tipo, d) for tipo, d in documentos] == [[]] * 4
    assert all(d["demo"] is True for _, d in documentos)
    assert all(f["institucion"].endswith("(ejemplo)") for f in datos["estado"]["externo"]["fuentes"])


MARCAS = {"schema": "mapa-tablero/1", "guardado": "2027-01-04T12:00:00.000Z", "respuestas": {"quien": "Quien decide el cierre"},
          "marcas": [{"id": "m1", "lugar": "viene/mapa", "accion": "poner", "bloques": ["mapa"], "posicion": "dentro", "nota": "Más ancho </script> $&", "vista": "escritorio",
                      "recuadro": {"x": 10, "y": 400, "ancho": 300, "alto": 200}, "hecha": False, "pr": None},
                     {"id": "m2", "lugar": "viene/ya-no", "accion": "quitar", "bloques": [], "nota": ""}]}


def test_las_marcas_pasan_a_docs_y_sobreviven_a_rearmar(copia, tmp_path, capsys):
    entrada = tmp_path / "pegado.txt"
    entrada.write_text(f"Esto marcó:\n\n```json\n{json.dumps(MARCAS)}\n```\n", encoding="utf-8")
    assert mapa.main(["--marcas", str(entrada)]) == 0
    dicho = capsys.readouterr().out
    assert "«viene/ya-no» no está en este mapa" in dicho and "Poner «Mapa» en Lo que viene › Mapa de lo que viene, dentro" in dicho
    guardadas = json.loads(mapa.actual()[1])
    assert guardadas["marcas"][0] == MARCAS["marcas"][0] and guardadas["marcas"][1]["lugar"] == "viene/ya-no"
    con_marcas = copia.read_bytes()
    assert mapa.main([]) == 0 and copia.read_bytes() == con_marcas
    assert mapa.main(["--marcas", str(copia)]) == 0 and copia.read_bytes() == con_marcas


def test_una_marca_hecha_queda_con_su_pr(copia, capsys):
    mapa.pasa_marcas(json.dumps(MARCAS))
    assert mapa.main(["--hecha", "m1", "--pr", "260"]) == 0
    assert [(m["hecha"], m["pr"]) for m in json.loads(mapa.actual()[1])["marcas"]] == [(True, 260), (False, None)]
    capsys.readouterr()
    assert mapa.main(["--resumen"]) == 0 and "Hecha en el #260." in capsys.readouterr().out
    mapa.pasa_marcas(json.dumps({**MARCAS, "marcas": MARCAS["marcas"][:1]}))  # la persona devuelve una copia de antes
    assert "ya no viene «Quitar viene/ya-no" in capsys.readouterr().out
    assert [(m["hecha"], m["pr"]) for m in json.loads(mapa.actual()[1])["marcas"]] == [(True, 260)]


@pytest.mark.parametrize("argumentos, dice", [(["--marcas", "no-existe.txt"], "No pude leer"), (["--hecha", "m9"], "No existe la marca m9")])
def test_un_error_se_explica_y_no_cambia_el_mapa(copia, capsys, argumentos, dice):
    antes = copia.read_bytes()
    assert mapa.main(argumentos) == 2
    assert dice in capsys.readouterr().err and copia.read_bytes() == antes


def test_un_texto_sin_marcas_no_borra_las_que_hay(copia, tmp_path, capsys):
    mapa.pasa_marcas(json.dumps(MARCAS))
    antes = copia.read_bytes()
    (tmp_path / "x.txt").write_text("hola", encoding="utf-8")
    assert mapa.main(["--marcas", str(tmp_path / "x.txt")]) == 2
    assert "No encontré marcas" in capsys.readouterr().err and copia.read_bytes() == antes


# --- En el navegador ----------------------------------------------------------------------------------------------

AXE = "axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] }).then((r) => r.violations.map((v) => `${v.id}: ${v.nodes[0].html.slice(0, 160)}`))"


@pytest.fixture(scope="module")
def motores(request, playwright, browser):
    """El navegador que se pida. Quien recibe el mapa lo abre con el suyo: también tiene que servir en Safari y Firefox."""
    if not request.config.getoption("--site-dir"):
        pytest.skip("requiere --site-dir")
    abiertos = {"chromium": browser}

    def _motor(nombre):
        try:
            abiertos.setdefault(nombre, None)
            abiertos[nombre] = abiertos[nombre] or getattr(playwright, nombre).launch(executable_path=os.environ.get(f"PW_{nombre.upper()}"))
        except Exception as e:  # motor no instalado en este equipo; en CI están los tres
            if os.environ.get("CI"):
                raise
            pytest.skip(f"{nombre} no está instalado: {str(e).splitlines()[0]}")
        return abiertos[nombre]

    yield _motor
    for nombre, b in abiertos.items():
        if nombre != "chromium" and b:
            b.close()


@pytest.fixture
def abre(motores, copia):
    """Abre el archivo con doble clic, como lo hará quien lo recibe (file://), y junta lo que salga mal."""
    fallas: list[str] = []

    def _abre(ruta="", archivo=None, motor="chromium", **contexto):
        c = motores(motor).new_context(**{"viewport": {"width": 1366, "height": 768}, "accept_downloads": True, **contexto})
        p = c.new_page()
        p.on("pageerror", lambda e: fallas.append(str(e)))
        p.on("console", lambda m: fallas.append(m.text) if m.type == "error" else None)
        p.on("request", lambda r: fallas.append(f"pidió {r.url}") if r.url.startswith("http") else None)
        p.goto((archivo or copia).as_uri() + ruta)
        p.wait_for_selector("main")
        return p

    yield _abre
    assert not fallas, fallas


def _listo(p, pantalla):
    p.wait_for_selector(f'.lienzo[data-lista="{pantalla}"]')


@pytest.mark.browser
@pytest.mark.parametrize("motor", ["chromium", "firefox", "webkit"])
def test_de_la_marca_al_agente(abre, copia, tmp_path, motor):
    """El recorrido entero: elegir un bloque, tocar el lugar, dibujar, guardar, reabrir el archivo y pasarlo a docs/."""
    p = abre(motor=motor)
    p.locator(".bandeja").get_by_role("button", name="Agua").click()
    p.locator('.caja[data-nodo="amanecio/afuera"]').click()
    _listo(p, "amanecio")
    p.locator('.toque[data-id="amanecio/afuera/servicios"]').click()
    p.get_by_text("Después o debajo").click()
    p.fill("#nota", "Cortes por <b>provincia</b> $&")
    p.click("[data-do=dibuja]")
    caja = p.locator(".marco").bounding_box()
    escala = caja["width"] / 1368
    p.mouse.move(caja["x"] + 100, caja["y"] + 200)
    p.mouse.down()
    p.mouse.move(caja["x"] + 200, caja["y"] + 260, steps=3)
    p.mouse.up()
    p.get_by_role("button", name="Guardar la marca").click()
    assert p.locator(".marca p").first.inner_text() == "Cortes por <b>provincia</b> $&"
    with p.expect_download() as d:
        p.locator(".cab [data-do=guardar]").click()
    guardado = tmp_path / "devuelto.html"
    d.value.save_as(guardado)

    otra = abre("#/marcas", archivo=guardado, motor=motor)  # otra computadora: sin nada guardado en el navegador
    assert otra.locator(".marca strong").all_inner_texts() == ["Poner «Agua» en Cómo amaneció › Frente externo › Servicios esenciales, después o debajo"]
    assert mapa.main(["--marcas", str(guardado)]) == 0
    m = json.loads(mapa.actual()[1])["marcas"][0]
    assert (m["lugar"], m["bloques"], m["posicion"], m["nota"]) == ("amanecio/afuera/servicios", ["agua"], "despues", "Cortes por <b>provincia</b> $&")
    assert m["recuadro"]["ancho"] == pytest.approx(100 / escala, abs=3) and m["recuadro"]["alto"] == pytest.approx(60 / escala, abs=3)


@pytest.mark.browser
def test_todo_lugar_se_puede_tocar_en_su_pantalla(abre):
    """En cada pantalla, los botones puestos encima de la copia son los mismos lugares que lista el mapa."""
    p = abre("#/lugar/amanecio")
    capturas = mapa.actual()[0]
    for id_, copia_ in [*capturas["pantallas"].items(), ("propuesta", capturas.get("propuesta"))]:
        if copia_:
            p.evaluate("(h) => { location.hash = h; }", f"#/lugar/{id_}")
            _listo(p, id_)
            tocables = p.evaluate("[...new Set([...document.querySelectorAll('.toque')].map((t) => t.dataset.id))]")
            assert sorted(tocables) == sorted({x["id"] for x in copia_["puestos"]}), id_


@pytest.mark.browser
@pytest.mark.parametrize("ancho, primera", [(1366, "afuera"), (390, "afuera")])
def test_cada_copia_lleva_el_orden_de_su_ancho(abre, ancho, primera):
    """Los cinco temas van primero también en el teléfono."""
    p = abre("#/lugar/amanecio", viewport={"width": ancho, "height": 844})
    _listo(p, "amanecio")
    assert p.evaluate("document.querySelector('.lienzo iframe').contentDocument.querySelector('[data-seccion]').dataset.seccion") == primera


@pytest.mark.browser
def test_lo_que_dejaste_a_medias_sigue_ahi_y_el_archivo_nuevo_manda(abre, copia):
    p = abre("#/lugar/viene/mapa")
    p.get_by_role("button", name="Quitar esto").click()
    p.get_by_role("button", name="Guardar la marca").click()
    p.reload()
    assert "Seguimos con lo que marcaste" in p.locator(".aviso").inner_text() and p.locator(".cab .n").inner_text() == "1"
    mapa.pasa_marcas(json.dumps({**MARCAS, "guardado": "2099-01-01T00:00:00.000Z"}))
    p.reload()
    assert p.locator(".aviso").count() == 0 and p.locator(".cab .n").inner_text() == "2"


@pytest.mark.browser
def test_una_marca_vacia_no_se_guarda(abre):
    p = abre("#/lugar/viene/afuera")
    p.get_by_role("button", name="Poner algo mío").click()
    p.get_by_role("button", name="Guardar la marca").click()
    assert p.locator(".mal").inner_text() == "Elige un bloque o descríbelo." and p.locator(".cab .n").count() == 0


@pytest.mark.browser
def test_solo_con_teclado(abre):
    """Del diagrama a una marca guardada sin tocar el ratón, y sin que el foco se pierda al redibujar."""
    p = abre()
    p.locator('.caja[data-nodo="viene/mapa"]').focus()
    p.keyboard.press("Enter")
    p.wait_for_selector(".panel [data-do=empieza]")
    p.locator("[data-foco=volver]").focus()
    p.keyboard.press("Enter")
    p.locator('.partes [data-id="viene/senales"]').focus()
    p.keyboard.press("Enter")
    p.locator(':focus:text-is("Señales")').wait_for()
    p.locator("[data-foco=accion-poner]").focus()
    p.keyboard.press("Enter")
    assert p.evaluate("document.activeElement.id") == "nota"
    p.keyboard.type("Una línea más")
    p.locator("[data-foco=bloques-conflictos]").focus()
    p.keyboard.press("Space")
    assert p.evaluate("document.activeElement.value") == "conflictos" and p.input_value("#nota") == "Una línea más"
    p.keyboard.press("Enter")
    assert p.locator(".marca strong").inner_text() == "Poner «Conflictos» en Lo que viene › Medidas y señales › Señales, dentro"


@pytest.mark.browser
def test_copiar_incluye_lo_que_se_estaba_escribiendo(abre):
    p = abre("#/lugar/viene/afuera", permissions=["clipboard-read", "clipboard-write"])
    p.get_by_role("button", name="Preguntar").click()
    p.fill("#nota", "¿Caben ocho ciudades?")
    p.locator(".cab [data-do=copiar]").click()
    # Con un selector: `wait_for_function` reintenta con eval, y la política de la página lo prohíbe.
    p.locator(".dicho", has_text="Incluye la marca").wait_for(state="attached")
    pegado = p.evaluate("navigator.clipboard.readText()")
    assert [m["nota"] for m in json.loads(mapa.reglas(pegado, mapa.actual()[0])["json"])["marcas"]] == ["¿Caben ocho ciudades?"]


@pytest.mark.browser
@pytest.mark.parametrize("cambia, queda", [(False, [True, 260]), (True, [False, None])])
def test_cambiar_lo_pedido_reabre_una_marca_hecha(abre, cambia, queda):
    """El PR que la resolvió no resolvió lo que ahora se pide. Guardarla igual no la reabre."""
    mapa.pasa_marcas(json.dumps(MARCAS), ["m1"], 260)
    p = abre("#/lugar/viene/mapa")
    p.locator('.marca [data-do="edita"]').click()
    if cambia:
        p.fill("#nota", "Ahora con provincias")
    p.get_by_role("button", name="Guardar la marca").click()
    m = p.evaluate("JSON.parse(localStorage.getItem('mapa-tablero')).marcas[0]")
    assert [m["id"], m["hecha"], m["pr"]] == ["m1", *queda]


@pytest.mark.browser
def test_un_bloque_en_la_mano_no_se_pone_sobre_la_propuesta(abre, copia):
    capturas = mapa.actual()[0]  # con una propuesta de muestra: la de verdad se quita del mapa cuando ya tiene su lugar
    capturas["propuesta"] = {"commit": "0", "css": "", "ventana": False, "alto": {"escritorio": 768, "telefono": 844}, "puestos": [{"id": "propuesta/mapa"}],
                             "html": '<main><div data-lugar="propuesta/mapa" style="height:300px">Mapa</div></main>'}
    copia.write_text(mapa.arma(capturas, mapa.SIN_MARCAS), encoding="utf-8")
    p = abre()
    p.locator(".bandeja").get_by_role("button", name="Agua").click()
    p.evaluate("location.hash = '#/lugar/propuesta/mapa'")
    _listo(p, "propuesta")
    assert p.locator(".panel form").count() == 0 and "Estás ubicando Agua" in p.locator(".aviso").inner_text()


@pytest.mark.browser
@pytest.mark.parametrize("ancho, tema", [(1366, "light"), (1366, "dark"), (390, "light"), (390, "dark")])
def test_accesible_y_sin_desbordar(abre, ancho, tema):
    axe = (Path(importlib.util.find_spec("axe_playwright_python").origin).parent / "axe.min.js").read_text(encoding="utf-8")
    mapa.pasa_marcas(json.dumps(MARCAS))
    p = abre(viewport={"width": ancho, "height": 768 if ancho > 1000 else 844}, color_scheme=tema)
    p.evaluate(axe)
    lienzo = ".lienzo[data-lista]"
    for ruta, listo in (("#/", ".lamina"), ("#/lugar/amanecio", lienzo), ("#/lugar/viene/mapa", lienzo), ("#/marcas", ".mis")):
        p.evaluate("(h) => { location.hash = h; }", ruta)
        p.locator(listo).first.wait_for(state="attached")
        if ruta.endswith("riesgo"):
            p.get_by_role("button", name="Poner algo mío").click()
        assert p.evaluate(AXE) == [], ruta
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), ruta
    if ancho > 1000:
        p.evaluate("location.hash = '#/'")
        p.wait_for_selector(".lamina")
        assert p.evaluate("document.documentElement.scrollHeight <= innerHeight"), "el diagrama ya no cabe entero en 1366 × 768"
        p.add_style_tag(content="* { font-family: 'DejaVu Sans' !important; }")  # la letra ancha con que GitHub encontró el desborde
        assert p.evaluate("document.documentElement.scrollHeight <= innerHeight"), "con una letra ancha el diagrama ya no cabe entero"


class _ConVista:
    """Un navegador donde alguien ya dejó dos secciones plegadas, y con ``traba`` ninguna se abre."""

    def __init__(self, navegador, traba=False):
        self.navegador, self.traba = navegador, traba

    def new_context(self, **como):
        contexto = self.navegador.new_context(**como)
        vista = json.dumps({"v": 1, "orden": {}, "plegadas": ["mapa-viene", "medidas"], "ocultos": {}})
        contexto.add_init_script(f"localStorage.setItem('enso-tablero-preferencias-v1', {json.dumps(vista)})")
        if self.traba:
            contexto.add_init_script("addEventListener('click', (e) => e.stopImmediatePropagation(), true)")
        return contexto


@pytest.mark.browser
def test_el_mapa_abre_todo_lo_que_empieza_plegado_o_dice_que_no_pudo(motores):
    with camara.servidor(RAIZ / "public") as base:
        def copia(navegador):
            c = camara.Camara(navegador, RAIZ, base, (mapa.FUENTE / "captura.js").read_text(encoding="utf-8").rstrip().rstrip(";"))
            return c.una("escritorio", {"id": "viene", "ruta": "#/viene", "cuenta": True, "espera": ".tb-p2", "lugares": []})["html"]
        assert copia(_ConVista(motores("chromium"))).count('aria-expanded="true"') == 2
        with pytest.raises(RuntimeError, match="viene: no se abre mapa-viene, medidas"):
            copia(_ConVista(motores("chromium"), traba=True))


@pytest.mark.browser
def test_las_pantallas_de_verdad_tienen_esos_lugares(motores):
    """Los selectores del mapa contra el Tablero de hoy: si alguien mueve o quita un panel, el mapa mentiría."""
    fuente, capturas = mapa.fuente(), mapa.actual()[0]
    with camara.servidor(RAIZ / "public") as base:
        c = camara.Camara(motores("chromium"), RAIZ, base, (mapa.FUENTE / "captura.js").read_text(encoding="utf-8").rstrip().rstrip(";"))
        for p in camara.pantallas(fuente, capturas["temas"], ""):
            if p["id"] in {"amanecio", "viene", "ventana/zona", "ingreso", "detalle/agua", "detalle/continuidad"}:
                hoy = [x["id"] for x in c.una("escritorio", p)["puestos"]]
                assert hoy == [x["id"] for x in capturas["pantallas"][p["id"]]["puestos"]], f"{p['id']}: desde python/, python -m tools.tablero_mapa --capturas"
