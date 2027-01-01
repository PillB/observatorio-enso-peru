"""La consola de carga del tablero (``/admin/tablero.html``) en un navegador, contra la API real y una base vacía.

Cada prueba levanta su propio servidor con una copia de ``public/admin``: no necesita la publicación (``--site-dir``).
Los datos son inventados (``DEMO-…``) y las cuentas se crean aquí mismo.
"""

from __future__ import annotations

import csv
import io
import json
import os
import shutil
import socket
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import pytest
from test_accesibilidad_axe import _axe_source, _violations
from test_geo_console import _free_port, _need_node

from enso.geo_overrides import console_gazetteer
from tools import geo_users

ROOT = Path(__file__).resolve().parents[2]
CLAVE = "clave-de-prueba-1"
CUENTAS = {"canales1": ["canales"], "canales2": ["canales"], "riesgo1": ["gestion_riesgo"], "personas1": ["personas"],
           "seguridad1": ["seguridad"], "jefa1": ["lectura"], "admin1": ["admin"], "todo1": ["canales", "gestion_riesgo", "admin"]}
SEDES = [("DEMO-01", "Sede Uno", "200101", -5.19, -80.63), ("DEMO-02", "Sede Dos", "200601", -4.9, -80.69), ("DEMO-03", "Sede Tres", "140101", -6.77, -79.84)]

pytestmark = pytest.mark.browser
expect = pytest.importorskip("playwright.sync_api").expect


@pytest.fixture(scope="module")
def sitio(tmp_path_factory):
    d = tmp_path_factory.mktemp("sitio") / "public"
    for parte in ("admin", "assets", "tablero"):
        shutil.copytree(ROOT / "public" / parte, d / parte)
    shutil.copy(ROOT / "public" / "favicon.svg", d)
    (d / "data" / "geo").mkdir(parents=True)
    (d / "data" / "geo" / "ubigeo.json").write_text(json.dumps(console_gazetteer(), ensure_ascii=False), encoding="utf-8")
    return d


@pytest.fixture(scope="module")
def cuentas():
    clave = geo_users.hash_password(CLAVE)
    return json.dumps({u: {"hash": clave, "roles": r} for u, r in CUENTAS.items()})


@contextmanager
def servidor(raiz: Path, sitio: Path, cuentas: str):
    """La API y la consola de ``raiz`` sobre una base vacía. Da la dirección de la consola."""
    puerto = _free_port()
    proc = subprocess.Popen([_need_node(), str(raiz / "python" / "tests" / "js" / "dev-server.mjs"), "--site", str(sitio), "--port", str(puerto)],
                            env=dict(os.environ, TABLERO_USERS=cuentas), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", puerto), 0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        yield f"http://localhost:{puerto}/admin/tablero.html"
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.fixture
def base(sitio, cuentas):
    with servidor(ROOT, sitio, cuentas) as url:
        yield url


@pytest.fixture
def abre(browser, base):
    """Abre la consola con una cuenta. Al terminar, ninguna página puede haber tenido un error de JavaScript."""
    contextos, errores = [], []

    def _abre(usuario: str, ancho: int = 1280, **extra):
        ctx = browser.new_context(viewport={"width": ancho, "height": 844}, locale="es-PE", **extra)
        contextos.append(ctx)
        page = ctx.new_page()
        page.set_default_timeout(8000)
        page.on("pageerror", lambda e: errores.append(str(e)))
        page.goto(base)
        entra(page, usuario)
        return page

    yield _abre
    for c in contextos:
        c.close()
    assert errores == []


def entra(page, usuario: str) -> None:
    page.locator("#t-usuario").fill(usuario)
    page.locator("#t-clave").fill(CLAVE)
    page.locator("#t-clave").press("Enter")
    page.locator("#t-vista h1").wait_for()


def api(page, ruta: str, cuerpo=None):
    """La API con la sesión de la página: para preparar datos y para mirar lo que de verdad quedó guardado."""
    return page.evaluate("""async ([ruta, cuerpo]) => {
      const r = await fetch('/api/tablero/' + ruta, cuerpo ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(cuerpo)} : {});
      return {status: r.status, data: await r.json()};
    }""", [ruta, cuerpo])


def ahora(page, horas: float = 0) -> str:
    return page.evaluate("(h) => new Date(Date.now() - h * 3600e3).toISOString().replace(/\\.\\d{3}Z$/, 'Z')", horas)


def con_sedes(abre, sedes=SEDES) -> None:
    page = abre("riesgo1")
    filas = [{"expectedRev": 0, "registro": {"sede": s, "nombre": n, "clase": "agencia", "ubigeo": u, "lat": la, "lon": lo, "clientesDia": 300,
                                              "respaldo": None, "activa": True, "umbralRio": None, "nota": "", "corte": ahora(page)}} for s, n, u, la, lo in sedes]
    r = api(page, "registros/lote", {"tipo": "sede", "demo": True, "filas": filas})
    assert r["status"] == 201, r


def guardados(page, tipo: str) -> dict:
    return {r["id"].split(":", 1)[1]: r for r in api(page, f"registros?tipo={tipo}")["data"]["registros"]}


class Teclado:
    """Usa la página solo con el teclado y cuenta las acciones: activar algo o llenar un campo. Tab y flechas no cuentan."""

    def __init__(self, page):
        self.page, self.acciones = page, 0

    def _llega(self, loc, tecla: str, pasos: int) -> None:
        for _ in range(pasos):
            if loc.evaluate("(e) => e === document.activeElement"):
                return
            self.page.keyboard.press(tecla)
        pytest.fail(f"no se llega con {tecla} a {loc}")

    def activa(self, loc, tecla: str = "Enter") -> None:
        loc.wait_for()
        self._llega(loc, "Tab", 90)
        self.page.keyboard.press(tecla)
        self.acciones += 1

    def elige(self, etiqueta: str) -> None:
        """Una opción de un grupo: Tab entra al grupo y las flechas se mueven dentro."""
        opcion = self.page.get_by_label(etiqueta, exact=True)
        opcion.wait_for()
        for _ in range(90):
            if self.page.evaluate("(e) => document.activeElement.name === e", opcion.get_attribute("name")):
                break
            self.page.keyboard.press("Tab")
        self._llega(opcion, "ArrowRight", 10)
        self.page.keyboard.press("Space")
        assert opcion.is_checked()
        self.acciones += 1

    def llena(self, etiqueta: str, texto: str) -> None:
        campo = self.page.get_by_label(etiqueta, exact=True)
        campo.wait_for()
        self._llega(campo, "Tab", 90)
        self.page.keyboard.press("Control+a")
        self.page.keyboard.insert_text(texto)
        self.acciones += 1


def _boton(page, nombre: str):
    return page.get_by_role("button", name=nombre, exact=True)


def _manana(abre, ancho: int = 1280):
    """Diez agencias sin reporte: nueve abrieron y la 04 cerró. Devuelve la página y el teclado que la usó."""
    con_sedes(abre, [(f"DEMO-{i:02}", f"Sede {i}", "200101", -5.19, -80.63) for i in range(1, 11)])
    page = abre("canales1", ancho=ancho)
    t = Teclado(page)
    t.activa(_boton(page, "Llenar las 10 que faltan"))
    # El foco entra en el primer dato; la lista de agencias queda antes, a un Shift+Tab.
    excepcion = page.get_by_label("DEMO-04 · Sede 4")
    excepcion.wait_for()
    t._llega(excepcion, "Shift+Tab", 20)
    t.activa(excepcion, "Space")
    t.elige("Abierta")
    t.activa(_boton(page, "Guardar"))
    page.get_by_text("Guardado a las").wait_for()
    t.activa(page.locator("[data-id='continuidad:DEMO-04']").get_by_role("button", name="Llenar"))
    t.elige("Cerrada")
    t.activa(page.get_by_label("Agua en el local o sin agua"), "Space")
    t.llena("Clientes sin atender", "300")
    t.activa(_boton(page, "Guardar"))
    page.get_by_text("10 de 10 al día").wait_for()
    return page, t


@pytest.mark.parametrize("ancho", [390, 1280])
def test_recorrido_1_la_manana_de_diez_agencias_solo_con_teclado(abre, ancho):
    page, t = _manana(abre, ancho)
    g = guardados(page, "continuidad")
    assert {k: r["estado"] for k, r in g.items()} == {**{f"DEMO-{i:02}": "abierta" for i in range(1, 11)}, "DEMO-04": "cerrada"}
    assert (g["DEMO-04"]["causas"], g["DEMO-04"]["clientesImpactados"], g["DEMO-01"]["clientesImpactados"]) == (["agua"], 300, None)
    assert t.acciones <= 12, f"la carga tomó {t.acciones} acciones (el límite del encargo es 40)"


def test_recorrido_2_corregir_un_error_solo_con_teclado(abre):
    page, _ = _manana(abre)
    t = Teclado(page)
    t.activa(page.locator("[data-id='continuidad:DEMO-04']").get_by_role("button", name="Editar"))
    t.llena("Clientes sin atender", "30")
    t.activa(_boton(page, "Guardar"))
    page.get_by_text("Guardado a las").wait_for()
    r = guardados(page, "continuidad")["DEMO-04"]
    assert (r["clientesImpactados"], r["causas"], r["rev"]) == (30, ["agua"], 2)
    assert t.acciones <= 12


def test_recorrido_3_pegar_el_catalogo_solo_con_teclado(abre):
    page = abre("riesgo1")
    t = Teclado(page)
    t.activa(_boton(page, "Catálogo de sedes"))
    t.activa(_boton(page, "Pegar desde Excel"))
    filas = "".join(f"\nDEMO-{i:02}\tSede {i}\tagencia\t200101\t-5,19\t-80,63" for i in range(1, 61))
    t.llena("La tabla, con su fila de títulos", f"Código\tNombre\tClase\tUbigeo\tLatitud\tLongitud{filas}")
    page.get_by_role("button", name="Guardar 60").wait_for()
    t.activa(page.get_by_role("button", name="Guardar 60"))
    page.get_by_text("Catálogo guardado: 60 sedes.").wait_for()
    assert len(guardados(page, "sede")) == 60
    assert t.acciones <= 10


def test_dos_personas_a_la_vez_ven_las_dos_versiones_y_no_se_pisan(abre):
    con_sedes(abre)
    a, b = abre("canales1"), abre("canales2")
    for p in (a, b):
        p.locator("[data-id='continuidad:DEMO-01']").get_by_role("button", name="Llenar").click()
    a.get_by_label("Abierta", exact=True).check()
    a.get_by_role("button", name="Guardar", exact=True).click()
    a.get_by_text("Guardado a las").wait_for()
    b.get_by_label("Cerrada", exact=True).check()
    b.get_by_label("Sin energía").check()
    b.get_by_label("Nota").fill("Sin luz desde temprano")
    b.get_by_role("button", name="Guardar", exact=True).click()
    b.get_by_role("heading", name="Otra persona guardó este dato mientras usted escribía").wait_for()
    assert guardados(b, "continuidad")["DEMO-01"]["estado"] == "abierta", "el choque no debe guardar nada"
    fila = b.get_by_role("region", name="Las dos versiones").get_by_role("row", name="Estado")
    assert fila.locator("td").all_inner_texts() == ["Abierta", "Cerrada"]
    assert b.get_by_label("Nota").input_value() == "Sin luz desde temprano", "lo escrito se perdió"
    b.get_by_role("button", name="Guardar la mía").click()
    b.get_by_text("Guardado a las").wait_for()
    r = guardados(b, "continuidad")["DEMO-01"]
    assert (r["estado"], r["rev"], r["autor"]) == ("cerrada", 2, "canales2")


def _se_lee(caja: dict, ancho: int) -> None:
    """Un renglón que ocupa casi todo el ancho y no se sale: no una letra por línea."""
    assert caja["width"] >= 200, caja
    assert caja["x"] + caja["width"] <= ancho, caja
    assert caja["height"] < 60, caja


def test_en_el_telefono_las_dos_versiones_se_leen_campo_por_campo(abre):
    """A 390 px la tabla de tres columnas dejaba una letra por renglón y «La suya» fuera de la pantalla."""
    con_sedes(abre)
    otra, page = abre("canales1"), abre("canales2", ancho=390)
    page.locator("[data-id='continuidad:DEMO-01']").get_by_role("button", name="Llenar").click()
    assert api(otra, "registros", {"tipo": "continuidad", "demo": True, "expectedRev": 0, "registro": {
        "sede": "DEMO-01", "estado": "cerrada", "causas": ["agua"], "clientesImpactados": 90, "cajerosSinServicio": 1, "reaperturaEstimada": None, "atiendeEn": None, "nota": "", "corte": ahora(otra)}})["status"] == 201
    page.get_by_label("Cerrada", exact=True).check()
    page.get_by_label("Agua en el local o sin agua").check()
    page.get_by_label("Clientes sin atender").fill("250")
    page.get_by_role("button", name="Guardar", exact=True).click()
    region = page.get_by_role("region", name="Las dos versiones")
    region.wait_for()
    tabla = region.locator("table").first
    assert tabla.locator("tbody th").all_inner_texts() == ["Clientes sin atender", "Cajeros sin servicio"], "solo lo que cambia queda a la vista"
    assert not region.locator("table").nth(1).is_visible(), "lo igual va plegado"
    for celda in tabla.locator("tbody th, tbody td").all():
        _se_lee(celda.bounding_box(), 390)
    assert "La guardada" in region.locator("td").first.evaluate("(e) => getComputedStyle(e, '::before').content")
    assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0


@pytest.mark.parametrize("ancho", [320, 390])
def test_el_encabezado_no_corta_salir_y_el_resumen_se_lee_entero(abre, ancho):
    con_sedes(abre, SEDES[:1])
    page = abre("canales1", ancho=ancho)
    nota = "Una frase larga que ocupa varios renglones en el teléfono. " * 6
    assert api(page, "registros", {"tipo": "continuidad", "demo": True, "expectedRev": 0, "registro": {
        "sede": "DEMO-01", "estado": "cerrada", "causas": ["agua"], "clientesImpactados": 90, "cajerosSinServicio": 1, "reaperturaEstimada": None, "atiendeEn": None, "nota": nota.strip(), "corte": ahora(page)}})["status"] == 201
    page.reload()
    page.locator("[data-id='continuidad:DEMO-01']").wait_for()
    salir = page.get_by_role("button", name="Salir").bounding_box()
    assert salir["x"] >= 0 and salir["x"] + salir["width"] <= ancho
    assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
    r = page.locator("[data-id='continuidad:DEMO-01'] .gc-summary")
    assert r.evaluate("(e) => e.scrollHeight - e.clientHeight") <= 1, "el resumen quedó cortado"
    assert r.evaluate("(e) => e.clientHeight / parseFloat(getComputedStyle(e).fontSize)") > 6, "la nota no llega a cuatro renglones: la prueba no mira nada"


def test_lo_escrito_no_se_borra_sin_preguntar(abre):
    con_sedes(abre)
    page = abre("canales1")

    def escribe(texto):
        page.locator("[data-id='continuidad:DEMO-01']").get_by_role("button", name="Llenar").click()
        page.get_by_label("Nota").fill(texto)

    escribe("Sin luz desde temprano")
    page.get_by_role("button", name="Entorno de la sede").click()
    page.get_by_role("heading", name="Tiene cambios sin guardar. ¿Salir igual?").wait_for()
    page.keyboard.press("Escape")  # cerrar el cuadro es quedarse
    expect(page.get_by_label("Nota")).to_have_value("Sin luz desde temprano")
    page.go_back()
    page.get_by_role("button", name="Seguir aquí").click()
    expect(page.get_by_label("Nota")).to_have_value("Sin luz desde temprano")
    page.go_back()
    page.get_by_role("button", name="Salir sin guardar").click()
    page.get_by_role("button", name="Llenar las 3 que faltan").wait_for()
    assert page.url.endswith("/admin/tablero.html#continuidad"), "«Atrás» no se va de la consola"
    escribe("otra")
    # Chromium no pregunta si se recarga unos milisegundos después de la primera letra, como hace una prueba y no una persona:
    # 32 de 801 intentos. Leer lo escrito basta para que pregunte siempre (docs/rondas/2026-12-31-pruebas-que-esperan.md).
    expect(page.get_by_label("Nota")).to_have_value("otra")
    avisos = []
    page.on("dialog", lambda d: (avisos.append(d.type), d.accept()))
    page.reload()
    page.get_by_role("button", name="Llenar las 3 que faltan").wait_for()
    assert avisos == ["beforeunload"]
    page.reload()
    page.get_by_role("button", name="Llenar las 3 que faltan").wait_for()
    assert avisos == ["beforeunload"], "sin nada escrito no avisa"


def test_sin_red_cambiar_de_pestana_no_borra_el_formulario(abre):
    con_sedes(abre)
    page = abre("canales1")
    page.locator("[data-id='continuidad:DEMO-01']").get_by_role("button", name="Llenar").click()
    page.get_by_label("Nota").fill("Escrita sin red")
    page.context.set_offline(True)
    page.get_by_role("button", name="Entorno de la sede").click()
    page.get_by_role("button", name="Salir sin guardar").click()
    page.get_by_text("No se abrió «Entorno de la sede». Sin conexión.").wait_for()
    expect(page.get_by_label("Nota")).to_have_value("Escrita sin red")
    page.context.set_offline(False)
    page.get_by_label("Abierta", exact=True).check()
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("Guardado a las").wait_for()


def test_si_se_pierde_la_respuesta_guardar_otra_vez_no_inventa_a_otra_persona(abre):
    con_sedes(abre)
    page = abre("canales1")
    enviados = []

    def pierde(ruta):
        enviados.append(ruta.request.post_data_json)
        if len(enviados) == 1:
            ruta.fetch()  # llega y se guarda…
            ruta.abort("connectionreset")  # …pero la respuesta no vuelve
        else:
            ruta.continue_()

    page.route("**/registros/lote", pierde)
    page.get_by_role("button", name="Llenar las 3 que faltan").click()
    page.get_by_label("Abierta", exact=True).check()
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("Sin conexión. Lo que escribió sigue aquí").wait_for()
    page.wait_for_timeout(1100)  # la hora del dato va al segundo
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("Ya estaba guardado: 3 registros.").wait_for()
    assert enviados[0] == enviados[1], "el reenvío lleva la hora del primer intento"
    assert {r["rev"] for r in guardados(page, "continuidad").values()} == {1}


def test_quedarse_con_la_guardada_no_escribe(abre):
    con_sedes(abre)
    a, b = abre("canales1"), abre("canales2")
    b.locator("[data-id='continuidad:DEMO-02']").get_by_role("button", name="Llenar").click()
    assert api(a, "registros", {"tipo": "continuidad", "demo": True, "expectedRev": 0, "registro": {
        "sede": "DEMO-02", "estado": "abierta", "causas": [], "clientesImpactados": 0, "cajerosSinServicio": 0, "reaperturaEstimada": None, "atiendeEn": None, "nota": "", "corte": ahora(a)}})["status"] == 201
    b.get_by_label("Atiende con restricciones").check()
    b.get_by_label("Seguridad", exact=True).check()
    b.get_by_role("button", name="Guardar", exact=True).click()
    b.get_by_role("button", name="Quedarme con la guardada").click()
    b.get_by_text("Quedó lo que guardó la otra persona.").wait_for()
    r = guardados(b, "continuidad")["DEMO-02"]
    assert (r["estado"], r["rev"]) == ("abierta", 1)


def test_si_la_sesion_vence_lo_escrito_sigue_ahi(abre):
    con_sedes(abre)
    page = abre("canales1")
    page.locator("[data-id='continuidad:DEMO-01']").get_by_role("button", name="Llenar").click()
    page.get_by_label("Cerrada", exact=True).check()
    page.get_by_label("Nota").fill("Nota que no se debe perder")
    page.context.clear_cookies()
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("Elija por qué no atiende con normalidad").wait_for()  # la falla de campo sale antes que la de sesión
    expect(page.get_by_label("Agua en el local o sin agua")).to_be_focused()  # y lleva a donde se corrige
    page.get_by_label("Riesgo sanitario").check()
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("La sesión venció").wait_for()
    assert not page.get_by_label("Nota").is_visible()
    entra(page, "canales1")
    assert page.get_by_label("Nota").input_value() == "Nota que no se debe perder"
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("Guardado a las").wait_for()
    assert guardados(page, "continuidad")["DEMO-01"]["nota"] == "Nota que no se debe perder"


def test_otra_cuenta_no_hereda_lo_escrito_y_salir_no_deja_nada(abre):
    con_sedes(abre)
    page = abre("canales1")
    page.locator("[data-id='continuidad:DEMO-01']").get_by_role("button", name="Llenar").click()
    page.get_by_label("Nota").fill("CANARIO-INTERNO")
    page.context.clear_cookies()
    page.get_by_label("Abierta", exact=True).check()
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("La sesión venció").wait_for()
    entra(page, "canales2")
    page.get_by_role("button", name="Llenar las 3 que faltan").wait_for()
    assert page.locator("textarea").count() == 0, "la segunda cuenta ve el formulario de la primera"
    page.get_by_role("button", name="Salir").click()
    page.get_by_text("Nada de lo que cargó queda en este equipo").wait_for()
    assert "DEMO-01" not in page.content() and page.locator("#t-vista").inner_html() == ""
    assert page.evaluate("[localStorage.length, sessionStorage.length]") == [0, 0]


def test_con_otra_pestana_en_otra_cuenta_nadie_firma_lo_ajeno(abre, base):
    con_sedes(abre)
    una = abre("canales1")
    una.locator("[data-id='continuidad:DEMO-01']").get_by_role("button", name="Llenar").click()
    una.get_by_label("Abierta", exact=True).check()
    una.get_by_label("Nota").fill("Escrito por canales1")
    otra = una.context.new_page()
    otra.goto(base)
    otra.get_by_role("button", name="Salir").click()
    entra(otra, "canales2")
    una.get_by_role("button", name="Guardar", exact=True).click()
    una.get_by_text("La sesión venció o en este navegador entró otra cuenta").wait_for()
    assert guardados(otra, "continuidad") == {}
    entra(una, "canales1")
    una.get_by_role("button", name="Guardar", exact=True).click()
    una.get_by_text("Guardado a las").wait_for()
    r = guardados(una, "continuidad")["DEMO-01"]
    assert (r["autor"], r["nota"]) == ("canales1", "Escrito por canales1")


def test_la_vista_previa_ensena_el_umbral_y_pregunta_lo_ambiguo(abre):
    page = abre("riesgo1")
    titulos = "Sede;Nombre;Clase;Ubigeo;Lat;Lon;umbralRio.estacion;umbralRio.caudalAlerta;umbralRio.caudalDesborde\nDEMO-01;Uno;agencia;200101;-5.19;-80.63;Est. Uno;"
    _pega(page, titulos + "1.125;1.775")
    page.get_by_text("Caudal de alerta (m³/s): Escriba un número, sin separar los miles.").wait_for()
    page.get_by_label("La tabla, con su fila de títulos").fill(titulos + "1125;1775")
    page.get_by_text("Caudal de alerta (m³/s): 1125; Caudal de desborde (m³/s): 1775").wait_for()


def test_sin_red_no_se_pierde_lo_escrito(abre):
    con_sedes(abre)
    page = abre("canales1")
    page.locator("[data-id='continuidad:DEMO-01']").get_by_role("button", name="Llenar").click()
    page.get_by_label("Abierta", exact=True).check()
    page.get_by_label("Nota").fill("Escrita sin red")
    page.context.set_offline(True)
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("Sin conexión. Lo que escribió sigue aquí").wait_for()
    page.context.set_offline(False)
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("Guardado a las").wait_for()
    assert guardados(page, "continuidad")["DEMO-01"]["nota"] == "Escrita sin red"


def test_un_grupo_de_tres_enfermos_nunca_sale_del_navegador(abre):
    page = abre("personas1")
    enviado = []
    page.on("request", lambda r: enviado.append(r.post_data) if r.method == "POST" else None)
    page.get_by_role("button", name="Agregar", exact=True).click()
    page.get_by_label("Departamento").select_option(label="Piura")
    page.get_by_label("Dotación").fill("40")
    for campo, n in (("Enfermos", "3"), ("Internados", "0"), ("En estado crítico", "0"), ("Ausentes", "6")):
        page.get_by_label(campo).fill(n)
    page.get_by_label("Internados").click()
    assert page.get_by_label("Enfermos").input_value() == "menos de 5"
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("Enfermos: menos de 5").wait_for()
    reg = json.loads(enviado[-1])["registro"]
    assert (reg["enfermos"], reg["suprimido"], reg["internados"], reg["ausentes"]) == (None, True, 0, 6)
    page.get_by_role("button", name="Editar").click()
    assert page.get_by_label("Enfermos").input_value() == "menos de 5", "al editar, el total suprimido no puede verse vacío"
    # Un total que no se sabe queda vacío: no hereda el «menos de 5» del otro, ni al verlo ni al volver a editar.
    page.get_by_label("Internados").fill("")
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("Internados: No se sabe").wait_for()
    page.get_by_text("Enfermos: menos de 5").wait_for()
    assert guardados(page, "salud_personal")["20"]["suprimidos"] == ["enfermos"]
    page.get_by_role("button", name="Editar").click()
    assert (page.get_by_label("Internados").input_value(), page.get_by_label("Enfermos").input_value()) == ("", "menos de 5")


# Un valor válido por clase de campo, escrito como lo escribe una persona. `None`: se elige la última opción de la lista.
ESCRITO = {"numero": lambda c: "-5,19412" if c["id"] == "lat" else "-80,63281" if c["id"] == "lon" else "12,5",
           "entero": lambda c: str(min(c.get("max") or 40, 40)), "texto": lambda c: {"sede": "DEMO-77"}.get(c["id"], "Prueba")}


def test_cada_campo_escrito_acepta_un_valor_valido_tecla_por_tecla(abre):
    """Se teclea, no se rellena: `fill` se salta el tope de letras y no vio que en «Latitud» no cabía nada."""
    con_sedes(abre, SEDES[:1])
    page = abre("todo1")
    probados = 0
    for tipo in ("sede", "continuidad"):
        campos = page.evaluate("async (t) => (await import('/admin/tablero-campos.js')).TIPOS[t].campos.map(({id, etiqueta, tipo, max}) => ({id, etiqueta, tipo, max}))", tipo)
        page.locator(f"[data-tipo='{tipo}']").click()
        if probados:  # lo escrito en el tipo anterior: pregunta antes de borrarlo
            page.get_by_role("button", name="Salir sin guardar").click()
        page.locator(f"[data-tipo='{tipo}'][aria-current]").wait_for()
        page.get_by_role("button", name="Agregar una sede" if tipo == "sede" else "Llenar", exact=True).first.click()
        for c in campos:
            control = page.locator(f"[data-campo='{c['id']}'] input, [data-campo='{c['id']}'] textarea").first
            if c["tipo"] not in ESCRITO or not control.count() or not control.is_visible():
                continue
            valor = ESCRITO[c["tipo"]](c)
            control.fill("")
            control.press_sequentially(valor)
            assert control.input_value() == valor, f"{tipo}.{c['id']}"
            probados += 1
    assert probados >= 5, "la prueba dejó de encontrar los campos"


def _corta(page, como: str) -> None:
    """El pedido de salida: `503`, la red cortada, o un servidor que no contesta."""
    page.route("**/logout", lambda r: r.fulfill(status=503, body="{}") if como == "503" else r.abort() if como == "red" else None)


@pytest.mark.parametrize("como", ["503", "red", "colgado"])
def test_salir_sin_respuesta_tapa_los_datos_y_no_dice_que_cerro(abre, como):
    con_sedes(abre, SEDES[:1])
    page = abre("canales1")
    page.locator("[data-id='continuidad:DEMO-01']").wait_for()
    _corta(page, como)
    page.get_by_role("button", name="Salir").click()
    page.get_by_text("Cerrando la sesión" if como == "colgado" else "No se pudo cerrar la sesión en el servidor").wait_for()
    assert "Sede Uno" not in page.locator("body").inner_text(), "los datos se tapan sin esperar al servidor"
    reintento = page.get_by_role("button", name="Cerrar la sesión otra vez")
    reintento.wait_for(timeout=12000)
    assert api(page, "me")["status"] == 200, "la sesión sigue abierta: por eso no puede decir que cerró"
    # Al recargar no vuelve a entrar solo: primero la cierra.
    page.unroute("**/logout")
    page.reload()
    page.get_by_text("Sesión cerrada.").wait_for()
    assert api(page, "me")["status"] == 401
    page.reload()
    page.locator("#t-usuario").wait_for()
    assert page.get_by_text("Sesión cerrada.").count() == 0
    entra(page, "canales1")


def test_salir_con_otra_cuenta_en_el_navegador_no_cierra_la_ajena(abre, base):
    """El 409 de «otra cuenta» cuenta como cerrada: la sesión que queda no es la de quien salió."""
    una = abre("canales1")
    otra = una.context.new_page()
    otra.goto(base)
    otra.get_by_role("button", name="Salir").click()
    otra.get_by_text("Sesión cerrada.").wait_for()
    entra(otra, "canales2")
    una.get_by_role("button", name="Salir").click()
    una.get_by_text("Sesión cerrada.").wait_for()
    assert api(otra, "me")["data"]["usuario"] == "canales2"
    una.reload()
    expect(una.locator("#t-quien")).to_have_text("canales2")
    assert api(otra, "me")["data"]["usuario"] == "canales2"


def test_entrar_despues_de_una_salida_fallida_no_cierra_la_sesion_nueva(abre):
    page = abre("canales1")
    _corta(page, "red")
    page.get_by_role("button", name="Salir").click()
    page.get_by_role("button", name="Cerrar la sesión otra vez").wait_for()
    page.unroute("**/logout")
    entra(page, "canales2")
    page.reload()
    page.locator("#t-vista h1").wait_for()
    assert page.locator("#t-quien").inner_text() == "canales2"


def test_entrar_en_las_pantallas_tambien_reemplaza_la_salida_pendiente(abre, base):
    page = abre("canales1")
    _corta(page, "red")
    page.get_by_role("button", name="Salir").click()
    page.get_by_role("button", name="Cerrar la sesión otra vez").wait_for()
    page.unroute("**/logout")
    page.context.clear_cookies()
    page.goto(base.replace("/admin/tablero.html", "/tablero/"))
    page.locator("#usuario").fill("canales2")
    page.locator("#clave").fill(CLAVE)
    page.locator("#clave").press("Enter")
    expect(page.locator("#clave")).to_have_value("")  # se vacía solo después de entrar
    assert page.evaluate("localStorage.length") == 0
    page.goto(base)
    page.locator("#t-vista h1").wait_for()
    assert page.locator("#t-quien").inner_text() == "canales2"


def test_confirmar_ensena_los_valores_y_a_la_cuarta_pide_revisar(abre):
    con_sedes(abre, SEDES[:1])
    page = abre("canales1")
    page.locator("[data-id='continuidad:DEMO-01']").get_by_role("button", name="Llenar").click()
    page.get_by_label("Cerrada", exact=True).check()
    page.get_by_label("Falta personal").check()
    page.get_by_role("button", name="Guardar", exact=True).click()
    for _ in range(3):
        page.get_by_role("button", name="Sin cambios desde la última carga").click()
        assert "Causas: Falta personal" in page.get_by_role("row", name="DEMO-01").inner_text()
        page.wait_for_timeout(1100)  # la hora del dato va al segundo
        page.get_by_role("button", name="Siguen igual: confirmar").click()
        page.get_by_text("Confirmado 1 registro").wait_for()
    # A la cuarta, la tabla enseña todos los campos y pide una marca más: sin ella no se envía nada.
    page.get_by_role("button", name="Sin cambios desde la última carga").click()
    assert "Reapertura estimada: No se sabe" in page.get_by_role("row", name="DEMO-01").inner_text()
    page.get_by_role("button", name="Siguen igual: confirmar").click()
    page.get_by_text("piden además «Revisé cada campo y siguen igual»").wait_for()
    assert guardados(page, "continuidad")["DEMO-01"]["rev"] == 4
    page.get_by_role("button", name="Volver sin confirmar").click()
    page.get_by_role("button", name="Editar").click()
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_label("Revisé cada campo y sigue igual").check()
    page.get_by_role("button", name="Guardar", exact=True).click()
    page.get_by_text("Guardado a las").wait_for()
    assert guardados(page, "continuidad")["DEMO-01"]["rev"] == 5
    page.get_by_role("button", name="Historial").click()
    page.get_by_role("dialog").get_by_role("heading", name="Historial").wait_for()
    assert page.get_by_role("dialog").get_by_role("listitem").count() == 5
    page.get_by_role("button", name="Cerrar").click()
    expect(page.locator("#t-dialogo")).to_be_empty()


@pytest.mark.parametrize("ancho", [390, 1280])
def test_el_historial_de_mas_de_200_cambios_se_ve_entero(abre, ancho):
    page = abre("riesgo1", ancho)
    estado = page.evaluate("""async ([s, n, u, lat, lon]) => {
      const corte = new Date(Date.now() - 60e3).toISOString().replace(/\\.\\d{3}Z$/, 'Z');
      for (let i = 1; i <= 203; i++) {
        const registro = {sede: s, nombre: n, clase: 'agencia', ubigeo: u, lat, lon, clientesDia: 1000 + i, respaldo: null, activa: true, umbralRio: null, nota: '', corte};
        const r = await fetch('/api/tablero/registros', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({tipo: 'sede', demo: true, expectedRev: i - 1, registro})});
        if (r.status !== 201) return [i, r.status, await r.text()];
      }
      return 'listo';
    }""", list(SEDES[0]))
    assert estado == "listo"
    page.locator("#t-tipos").get_by_role("button", name="Catálogo de sedes").click()
    page.get_by_role("button", name="Historial").click()
    cuadro = page.get_by_role("dialog")
    items = cuadro.get_by_role("listitem")
    expect(items).to_have_count(200)
    expect(cuadro.get_by_role("status")).to_have_text("Cambios a la vista: 200. Hay más, anteriores.")
    # La última de la parte también dice qué cambió, aunque la anterior no se ve todavía.
    expect(items.nth(199)).to_contain_text("Cambió:")
    mas = cuadro.get_by_role("button", name="Ver cambios anteriores")

    page.route("**/historial*antes=*", lambda r: r.abort())
    mas.click()
    expect(cuadro.get_by_role("alert")).to_contain_text("Sin conexión")
    expect(items).to_have_count(200)
    page.unroute("**/historial*antes=*")
    mas.click()
    expect(items).to_have_count(203)
    expect(items.nth(200)).to_be_focused()
    expect(cuadro.get_by_role("alert")).to_be_empty()
    expect(items.nth(202)).not_to_contain_text("Cambió:")
    expect(cuadro.get_by_role("status")).to_have_text("Cambios a la vista: 203. No hay más que su cuenta pueda ver.")
    expect(mas).to_be_hidden()
    assert _violations(page, _axe_source()) == []


def test_si_la_primera_parte_del_historial_viene_vacia_lo_dicho_se_corrige_al_seguir(abre):
    """Los 200 cambios más nuevos pueden ser reservados para esta cuenta. Lo halló Codex en la PR 477: quedaba «0. Hay más»."""
    con_sedes(abre)
    page = abre("riesgo1")
    una = api(page, "historial?id=sede:DEMO-01")["data"]["revisiones"]
    partes = {False: {"revisiones": [], "anterior": None, "sigue": 2}, True: {"revisiones": una, "anterior": None, "sigue": None}}
    page.route("**/historial?*", lambda r: r.fulfill(json=partes["antes=" in r.request.url]))
    page.locator("#t-tipos").get_by_role("button", name="Catálogo de sedes").click()
    page.get_by_role("button", name="Historial").first.click()
    cuadro = page.get_by_role("dialog")
    expect(cuadro.get_by_role("status")).to_have_text("Cambios a la vista: 0. Hay más, anteriores.")
    cuadro.get_by_role("button", name="Ver cambios anteriores").click()
    expect(cuadro.get_by_role("listitem")).to_have_count(1)
    expect(cuadro.get_by_role("status")).to_have_text("Cambios a la vista: 1. No hay más que su cuenta pueda ver.")


def _pega(page, texto: str) -> None:
    page.get_by_role("button", name="Catálogo de sedes").click()
    page.get_by_role("button", name="Pegar desde Excel").click()
    page.get_by_label("La tabla, con su fila de títulos").fill(texto)


def test_catalogo_pegado_desde_excel_con_columnas_en_otro_orden(abre):
    page = abre("riesgo1")
    enviado = []
    page.on("request", lambda r: enviado.append(r.post_data or "") if r.method == "POST" else None)
    _pega(page, "Longitud\tNOMBRE\tCódigo\tTipo\tUbigeo\tLatitud\tTeléfono del gerente\n-80,63\tSede \"Uno\"\tdemo-01\tagencia\t200101\t-5,19\t987 654 321\n-77.03\tSede Lima\tDEMO-02\tCajero\t150101\t-12.05\t1\n\n")
    page.get_by_text("Nuevas: 2 · cambian: 0 · iguales: 0").wait_for()
    assert "Columnas que no se usan ni se envían: Teléfono del gerente." in page.locator("#t-vista").inner_text()
    page.get_by_role("button", name="Guardar 2").click()
    page.get_by_text("Catálogo guardado: 2 sedes.").wait_for()
    g = guardados(page, "sede")
    assert {k: (r["nombre"], r["clase"], r["ubigeo"], r["lat"], r["lon"], r["clientesDia"]) for k, r in g.items()} == {
        "DEMO-01": ('Sede "Uno"', "agencia", "200101", -5.19, -80.63, None), "DEMO-02": ("Sede Lima", "cajero", "150101", -12.05, -77.03, None)}
    assert not any("987" in x for x in enviado), "salió del navegador una columna que no se usa"


def test_catalogo_no_guarda_nada_si_una_fila_falla(abre):
    page = abre("riesgo1")
    _pega(page, "Sede,Nombre,Clase,UBIGEO,Lat,Lon\nDEMO-01,Uno,agencia,200101,-5.19,-80.63\nDEMO-02,Dos,agencia,999999,-5.19,-80.63\nDEMO-03,Tres,agencia,200101,-80.63,-5.19\nDEMO-04,Cuatro,agencia,150101,-5.19,-80.63")
    page.get_by_text("Ese distrito no existe en la lista del INEI.").wait_for()
    vista = page.locator("#t-vista").inner_text()
    assert "La latitud y la longitud parecen intercambiadas" in vista and "El punto cae fuera del distrito declarado" in vista
    assert "por corregir: 2 · con aviso: 1" in vista
    assert page.get_by_role("button", name="Guardar", exact=True).is_disabled()
    assert guardados(page, "sede") == {}


def test_lo_exportado_vuelve_a_entrar_sin_ningun_cambio(abre):
    con_sedes(abre)
    page = abre("riesgo1")
    r = guardados(page, "sede")["DEMO-02"]
    cuerpo = {k: v for k, v in r.items() if k not in ("tipo", "id", "rev", "autor")}
    cuerpo.update(nota='=1+1, "ojo"\ncon salto', respaldo="DEMO-01", corte=ahora(page), umbralRio={"estacion": "Est. Uno", "caudalAlerta": 1.125, "caudalDesborde": 1200.5, "unidad": "m3/s", "confirmadoPor": None})
    assert api(page, "registros", {"tipo": "sede", "demo": True, "expectedRev": 1, "registro": cuerpo})["status"] == 201
    page.get_by_role("button", name="Catálogo de sedes").click()
    with page.expect_download() as d:
        page.get_by_role("link", name="Descargar CSV").click()
    texto = Path(d.value.path()).read_text(encoding="utf-8-sig")
    assert {f["sede"] for f in csv.DictReader(io.StringIO(texto))} == {"DEMO-01", "DEMO-02", "DEMO-03"}
    _pega(page, texto)
    page.get_by_text("Nuevas: 0 · cambian: 0 · iguales: 3").wait_for()


def test_un_cambio_en_el_catalogo_dice_que_cambia(abre):
    con_sedes(abre)
    page = abre("riesgo1")
    _pega(page, "Sede;Clientes por día\nDEMO-01;450\nDEMO-02;300\nDEMO-09;1")
    page.get_by_text("Hay sedes nuevas y faltan columnas").wait_for()
    page.get_by_label("La tabla, con su fila de títulos").fill("Sede;Clientes por día\nDEMO-01;450\nDEMO-02;300")
    page.get_by_text("Nuevas: 0 · cambian: 1 · iguales: 1").wait_for()
    assert "Clientes por día: 300 → 450" in page.locator("[data-linea='2']").inner_text()
    page.get_by_role("button", name="Guardar 1").click()
    page.get_by_text("Catálogo guardado: 1 sede.").wait_for()
    r = guardados(page, "sede")["DEMO-01"]
    assert (r["clientesDia"], r["nombre"], r["rev"]) == (450, "Sede Uno", 2)


def test_cada_cuenta_ve_solo_lo_que_carga(abre):
    def pestanas(usuario):
        return abre(usuario).locator("#t-tipos button").all_inner_texts()

    assert pestanas("canales1") == ["Agencias: ¿abrieron?", "Entorno de la sede"]
    assert pestanas("personas1") == ["Salud del personal"]
    lectura = abre("jefa1")
    assert lectura.locator("#t-tipos button").count() == 0
    assert "Su cuenta solo mira el tablero" in lectura.locator("#t-vista").inner_text()


def test_la_votacion_cambia_el_orden_de_los_peligros(abre):
    page = abre("admin1")
    page.get_by_role("button", name="Configuración", exact=True).click()
    antes = api(page, "config")["data"]["config"]
    segundo = sorted(antes["peligros"], key=lambda p: p["orden"])[1]
    page.get_by_role("button", name=f"Subir {segundo['nombre']}", exact=True).click()
    page.get_by_label("Este orden salió de la votación").check()
    page.get_by_role("button", name="Guardar la configuración").click()
    page.get_by_text("Configuración guardada.").wait_for()
    nueva = api(page, "config")["data"]["config"]
    assert next(p["id"] for p in nueva["peligros"] if p["orden"] == 1) == segundo["id"]
    assert {p["origen"] for p in nueva["peligros"]} == {"votacion"}
    assert (nueva["maxHoras"], nueva["reglas"]) == (antes["maxHoras"], antes["reglas"]), "guardar el orden no debe tocar lo demás"


PANTALLAS = {
    "lista": lambda p: None,
    "formulario con fallas": lambda p: (p.get_by_role("button", name="Llenar las 3 que faltan").click(), p.get_by_role("button", name="Guardar", exact=True).click()),
    "catálogo": lambda p: _pega(p, "Sede,Clientes\nDEMO-01,x"),
    "catálogo con vista previa": lambda p: _pega(p, "Sede;Clientes por día\nDEMO-01;x\nDEMO-02;5"),
    "pregunta antes de salir": lambda p: (p.get_by_role("button", name="Llenar las 3 que faltan").click(), p.get_by_label("Nota").fill("algo"), p.get_by_role("button", name="Entorno de la sede").click()),
    "valores raros": lambda p: (p.get_by_role("button", name="Llenar las 3 que faltan").click(), p.get_by_label("Abierta", exact=True).check(), p.get_by_label("Clientes sin atender").fill("1200"),
                                p.get_by_role("button", name="Guardar", exact=True).click()),
    "configuración": lambda p: p.get_by_role("button", name="Configuración", exact=True).click(),
}


@pytest.mark.parametrize(("ancho", "tema"), [(390, "light"), (1280, "dark")])
def test_accesible_en_telefono_y_en_escritorio(abre, ancho, tema):
    con_sedes(abre)
    page = abre("todo1", ancho=ancho, color_scheme=tema)
    for nombre, lleva in PANTALLAS.items():
        page.reload()
        page.locator("#t-vista h1").wait_for()
        page.get_by_role("button", name="Agencias: ¿abrieron?").click()
        page.get_by_role("button", name="Llenar las 3 que faltan").wait_for()
        lleva(page)
        page.wait_for_timeout(300)
        vs = _violations(page, _axe_source())
        assert [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in vs] == [], nombre
        assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, f"{nombre} se desborda a lo ancho"


def test_enter_en_cuanto_abre_llena_a_todas_las_que_faltan(abre):
    con_sedes(abre)
    page = abre("canales1")
    expect(page.get_by_role("button", name="Llenar las 3 que faltan")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.get_by_label("Abierta", exact=True)).to_be_focused()
    page.keyboard.press("Space")
    page.keyboard.press("Enter")
    page.get_by_text("3 de 3 al día").wait_for()
    assert {r["estado"] for r in guardados(page, "continuidad").values()} == {"abierta"}


def test_un_campo_nuevo_en_la_tabla_se_ve_se_valida_y_se_guarda_sin_tocar_nada_mas(browser, sitio, cuentas, tmp_path):
    """2.3.1: en una copia se agrega una línea a tablero-campos.js y nada más."""
    raiz = tmp_path / "repo"
    shutil.copytree(sitio, raiz / "public")
    shutil.copytree(ROOT / "functions", raiz / "functions")
    shutil.copytree(ROOT / "python" / "tests" / "js", raiz / "python" / "tests" / "js")
    campos = raiz / "public" / "admin" / "tablero-campos.js"
    antes = campos.read_text(encoding="utf-8")
    marca = "      entero('pendientes', 'Necesidades abiertas',"
    assert antes.count(marca) == 1
    campos.write_text(antes.replace(marca, "      entero('extintores', 'Extintores vencidos', 'Cuántos.', { max: 50 }),\n" + marca), encoding="utf-8")
    with servidor(raiz, raiz / "public", cuentas) as url:
        ctx = browser.new_context(locale="es-PE")
        page = ctx.new_page()
        page.set_default_timeout(8000)
        page.goto(url)
        entra(page, "riesgo1")
        corte = ahora(page)
        sede = {"sede": "DEMO-01", "nombre": "Uno", "clase": "agencia", "ubigeo": "200101", "lat": -5.19, "lon": -80.63, "clientesDia": None, "respaldo": None, "activa": True, "umbralRio": None, "nota": "", "corte": corte}
        assert api(page, "registros", {"tipo": "sede", "demo": True, "expectedRev": 0, "registro": sede})["status"] == 201
        inspeccion = {"sede": "DEMO-01", "fecha": corte[:10], "resultado": "conforme", "extintores": 51, "pendientes": 0, "vence": None, "nota": "", "corte": corte}
        r = api(page, "registros", {"tipo": "inspeccion", "demo": True, "expectedRev": 0, "registro": inspeccion})
        assert (r["status"], [f["campo"] for f in r["data"]["fallas"]]) == (400, ["extintores"]), "el servidor también lo valida"
        page.get_by_role("button", name="Inspecciones").click()
        page.locator("[data-id='inspeccion:DEMO-01']").get_by_role("button", name="Llenar").click()
        page.get_by_label("Fecha de la visita").fill("2026-12-01")
        page.get_by_label("Conforme").check()
        page.get_by_label("Extintores vencidos").fill("3")
        page.get_by_label("Necesidades abiertas").fill("0")
        page.get_by_role("button", name="Guardar", exact=True).click()
        page.get_by_text("Extintores vencidos: 3").wait_for()
        assert guardados(page, "inspeccion")["DEMO-01"]["extintores"] == 3
        ctx.close()


def test_coordenadas_admiten_signo_y_decimales_con_teclado(abre):
    """El máximo geográfico no limita el número de caracteres al teclear en teléfono."""
    page = abre("riesgo1", ancho=390)
    _boton(page, "Catálogo de sedes").click()
    _boton(page, "Agregar una sede").click()
    for etiqueta, valor in (("Latitud", "-5,19"), ("Longitud", "-80,63")):
        campo = page.get_by_label(etiqueta, exact=True)
        campo.press_sequentially(valor)
        expect(campo).to_have_value(valor)
        assert campo.get_attribute("maxlength") is None
    assert page.get_by_label("Nota", exact=True).get_attribute("maxlength") == "500"
