"""La pestaña «Cuentas» y la página de la invitación, en un navegador y contra la API real sobre una base vacía.

Las personas y los correos son inventados. Lo que decide el servidor se prueba en ``js/tablero_cuentas.test.mjs``; aquí, que
una persona pueda hacerlo: con teclado, en el teléfono y sin perder lo escrito.
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest
from test_accesibilidad_axe import _axe_source, _violations
from test_tablero_carga import (  # noqa: F401  (fixtures)
    CLAVE,
    ROOT,
    abre,
    api,
    base,
    cuentas,
    entra,
    servidor,
    sitio,
)

pytestmark = pytest.mark.browser
expect = pytest.importorskip("playwright.sync_api").expect


def a_cuentas(page) -> None:
    page.locator("#t-tipos").get_by_role("button", name="Cuentas").click()
    page.get_by_role("heading", name="Cuentas", level=1).wait_for()


def llena(page, nombre: str, correo: str) -> None:
    page.get_by_role("button", name="Cuenta nueva").click()
    page.get_by_label("Nombre y apellido").fill(nombre)
    page.get_by_label("Correo").fill(correo)
    page.get_by_label("Correo").press("Tab")


def crea(page, nombre: str, correo: str, plantilla: str) -> str:
    """Crea una cuenta y devuelve el enlace de su invitación."""
    llena(page, nombre, correo)
    page.get_by_role("button", name=plantilla, exact=True).click()
    page.get_by_role("button", name="Crear y dar la invitación").click()
    enlace = page.get_by_label("Enlace de la invitación").input_value()
    page.get_by_role("button", name="Listo").click()
    page.locator("#t-estado", has_text="quedó creada").wait_for()
    return enlace


def contrasena(page, enlace: str) -> str:
    page.goto(enlace)
    page.get_by_role("button", name="Crear mi contraseña").click()
    return page.get_by_label("Su contraseña").input_value()


def ingresa(page, usuario: str, clave: str) -> None:
    page.locator("#t-usuario").fill(usuario)
    page.locator("#t-clave").fill(clave)
    page.locator("#t-clave").press("Enter")


@pytest.mark.parametrize("ancho", [390, 1366])
def test_de_la_cuenta_nueva_al_primer_ingreso(abre, browser, base, ancho):  # noqa: F811
    admin = abre("admin1", ancho)
    a_cuentas(admin)
    enlace = crea(admin, "Persona Nueva", "persona.nueva@prueba.example", "Solo anotar lo externo")
    ficha = admin.locator("[data-usuario='persona.nueva']")
    expect(ficha).to_contain_text("Falta que abra la invitación")
    expect(ficha).to_contain_text("Frente externo")

    ctx = browser.new_context(viewport={"width": ancho, "height": 844}, locale="es-PE")
    persona = ctx.new_page()
    clave = contrasena(persona, enlace)
    assert "#" not in persona.url, "el token no queda en la barra ni en el historial"
    persona.goto(enlace)
    expect(persona.get_by_role("alert")).to_contain_text("ya se usó")
    persona.goto(base)
    ingresa(persona, "persona.nueva", clave)
    expect(persona.locator("#t-tipos button")).to_have_count(1)
    ctx.close()

    a_cuentas(admin)
    expect(ficha).to_contain_text("Activa")
    ficha.get_by_role("button", name="Ver ingresos").click()
    expect(admin.locator("#t-vista")).to_contain_text("1 ingreso en 1 día distinto")
    expect(admin.locator(".tc-tabla")).to_contain_text("Chrome en")
    assert admin.evaluate("document.documentElement.scrollWidth <= innerWidth"), "sin desplazarse de lado"


def test_suspender_saca_a_quien_esta_adentro_y_reactivar_devuelve_la_misma_clave(abre, browser, base):  # noqa: F811
    admin = abre("admin1")
    otra = abre("canales1")
    a_cuentas(admin)
    ficha = admin.locator("[data-usuario='canales1']")
    ficha.get_by_role("button", name="Suspender").click()
    admin.locator("dialog").get_by_role("button", name="Cancelar").click()
    assert api(otra, "me")["data"]["usuario"] == "canales1", "cancelar no hace nada"
    ficha.get_by_role("button", name="Suspender").click()
    admin.locator("dialog").get_by_role("button", name="Suspender").click()
    admin.locator("#t-estado", has_text="quedó suspendida").wait_for()
    otra.reload()
    ingresa(otra, "canales1", CLAVE)
    expect(otra.locator("#t-ingreso-error")).to_contain_text("está suspendida")
    admin.get_by_label("Mostrar").select_option("sin")
    ficha.get_by_role("button", name="Reactivar").click()
    admin.locator("#t-estado", has_text="quedó activa").wait_for()
    ingresa(otra, "canales1", CLAVE)
    otra.locator("#t-vista h1").wait_for()


def test_lo_mal_escrito_se_dice_en_su_campo_y_nada_se_pierde(abre):  # noqa: F811
    page = abre("admin1")
    a_cuentas(page)
    llena(page, "Persona Nueva", "sin-arroba")
    page.get_by_label("Correo").press("Enter")
    expect(page.locator("[data-campo='correo'] .tc-falla")).to_contain_text("Escriba un correo")
    expect(page.get_by_label("Correo")).to_be_focused()
    page.get_by_label("Correo").fill("jefa@prueba.example")
    page.get_by_label("Correo").press("Tab")
    expect(page.get_by_role("textbox", name="Usuario")).to_have_value("jefa")
    page.get_by_role("textbox", name="Usuario").fill("jefa1")
    page.get_by_role("textbox", name="Usuario").press("Enter")
    expect(page.locator("[data-campo='usuario'] .tc-falla")).to_contain_text("ya existe")
    expect(page.get_by_label("Nombre y apellido")).to_have_value("Persona Nueva")
    page.go_back()
    page.locator("dialog").get_by_role("button", name="Seguir aquí").click()
    expect(page.get_by_label("Correo")).to_have_value("jefa@prueba.example")


def test_acceso_por_24_horas_y_sin_pantallas_no_hay_frente_interno(abre):  # noqa: F811
    page = abre("admin1")
    a_cuentas(page)
    llena(page, "Consultora Temporal", "consultora@prueba.example")
    for nombre in ("Cómo amaneció", "Lo que viene", "Detalle", "Indicadores"):
        page.get_by_role("checkbox", name=nombre).uncheck()
    expect(page.get_by_role("checkbox", name="Ve también lo interno")).to_be_disabled()
    page.get_by_role("checkbox", name="Lo que viene").check()
    page.get_by_role("checkbox", name="Ve también lo interno").uncheck()
    expect(page.locator(".tc-aviso[role=status]")).to_contain_text("ver lo que viene, sin lo interno. Cargar: nada")
    page.get_by_role("button", name="24 horas").click()
    page.get_by_role("button", name="Crear y dar la invitación").click()
    page.get_by_role("button", name="Listo").click()
    cuenta = next(c for c in api(page, "cuentas")["data"]["cuentas"] if c["usuario"] == "consultora")
    assert (cuenta["pantallas"], cuenta["interno"]) == (["viene"], False)
    horas = page.evaluate("(v) => (Date.parse(v) - Date.now()) / 3600e3", cuenta["vence"])
    assert 23.9 < horas <= 24.02, horas


def test_pide_la_clave_otra_vez_y_repite_el_cambio(abre):  # noqa: F811
    """A los 15 minutos el servidor responde ``confirmar``. Aquí se contesta así la primera vez; lo demás es la API real."""
    page = abre("admin1")
    a_cuentas(page)
    veces = []

    def primera(route):
        veces.append(1)
        if route.request.method == "POST" and len(veces) == 1:
            return route.fulfill(status=403, content_type="application/json", body=json.dumps({"error": "x", "confirmar": True}))
        return route.continue_()

    page.route("**/api/tablero/cuentas", primera)
    page.locator("[data-usuario='canales2']").get_by_role("button", name="Suspender").click()
    page.locator("dialog").get_by_role("button", name="Suspender").click()
    page.get_by_label("Contraseña de admin1").fill("equivocada")
    page.keyboard.press("Enter")
    expect(page.locator("dialog [role=alert]")).to_contain_text("incorrectos")
    page.get_by_label("Contraseña de admin1").fill(CLAVE)
    page.keyboard.press("Enter")
    page.locator("#t-estado", has_text="quedó suspendida").wait_for()


def test_quien_no_administra_no_ve_la_pestana(abre):  # noqa: F811
    page = abre("canales1")
    expect(page.locator("#t-tipos").get_by_role("button", name="Cuentas")).to_have_count(0)


def test_las_de_rescate_y_la_propia_no_tienen_botones_para_cambiarlas(abre):  # noqa: F811
    page = abre("admin1")
    a_cuentas(page)
    for usuario in ("admin1", "todo1"):
        expect(page.locator(f"[data-usuario='{usuario}'] button")).to_have_count(1)
    expect(page.locator("[data-usuario='todo1']")).to_contain_text("solo se cambia ahí")


def test_el_registro_se_filtra(abre):  # noqa: F811
    page = abre("admin1")
    a_cuentas(page)
    crea(page, "Persona Nueva", "persona@prueba.example", "Solo ver, todo")
    page.get_by_role("button", name="Registro de uso").click()
    page.locator("#t-vista select").nth(1).select_option("cuenta")
    expect(page.locator(".tc-tabla tbody tr")).to_have_count(1)
    expect(page.locator(".tc-tabla")).to_contain_text("persona: Creó la cuenta. Todas las pantallas, con lo interno")
    expect(page.locator(".tc-tabla")).not_to_contain_text("Persona Nueva")


def test_el_registro_se_descarga_entero_o_no_se_descarga(sitio, cuentas, browser, monkeypatch):  # noqa: F811
    """5001 eventos son uno más de los que el servidor da de una vez."""
    monkeypatch.setenv("TABLERO_RELLENO", "5001")
    with servidor(ROOT, sitio, cuentas) as url:
        ctx = browser.new_context(locale="es-PE", accept_downloads=True)
        page = ctx.new_page()
        bajadas = []
        page.on("download", bajadas.append)
        page.goto(url)
        entra(page, "admin1")
        a_cuentas(page)
        page.get_by_role("button", name="Registro de uso").click()
        expect(page.locator(".tc-tabla tbody tr")).to_have_count(50)
        boton = page.get_by_role("button", name="Descargar CSV")

        # La segunda parte falla: se dice, y no queda un archivo a medias que parezca completo.
        page.route("**/cuentas/exportar*antes=*", lambda r: r.abort())
        boton.click()
        expect(page.get_by_role("alert").filter(has_text="No se descargó nada")).to_contain_text("Sin conexión")
        assert bajadas == []

        page.unroute("**/cuentas/exportar*antes=*")
        with page.expect_download() as espera:
            boton.click()
        texto = Path(espera.value.path()).read_text(encoding="utf-8")
        dicho = page.get_by_text("Se descargó tablero-registro.csv, completo")
        dicho.wait_for()
        filas = list(csv.DictReader(io.StringIO(texto.removeprefix("\ufeff"))))
        assert texto.startswith("\ufeffid,"), "sin la marca, Excel lee mal las tildes"
        assert sum(f["evento"] == "prueba" for f in filas) == 5001
        assert len({f["id"] for f in filas}) == len(filas), "ninguna repetida"
        assert int(filas[-1]["id"]) == 1, "llega hasta la primera"
        expect(dicho).to_contain_text(f"{len(filas)} filas")
        expect(page.get_by_role("alert").filter(has_text="No se descargó")).to_have_count(0)

        page.locator("#t-vista select").nth(1).select_option("login")
        expect(page.locator(".tc-tabla tbody tr")).to_have_count(1)
        expect(dicho).to_have_count(0)
        with page.expect_download() as espera:
            boton.click()
        assert espera.value.suggested_filename == "tablero-registro-login.csv"
        page.get_by_text("completo: 1 fila.").wait_for()
        ctx.close()


@pytest.mark.parametrize("ancho", [390, 1366])
def test_accesible(abre, browser, ancho):  # noqa: F811
    page = abre("admin1", ancho)
    a_cuentas(page)
    assert _violations(page, _axe_source()) == []
    enlace = crea(page, "Persona Nueva", "persona@prueba.example", "Solo ver, todo")
    page.get_by_role("button", name="Cuenta nueva").click()
    assert _violations(page, _axe_source()) == []
    page.get_by_role("button", name="Volver sin guardar").click()
    page.get_by_role("button", name="Registro de uso").click()
    page.locator(".tc-tabla").wait_for()
    assert _violations(page, _axe_source()) == []
    page.goto(enlace)
    page.get_by_role("button", name="Crear mi contraseña").wait_for()
    assert _violations(page, _axe_source()) == []


def test_dar_la_salud_del_personal_se_avisa_antes_y_queda_a_la_vista(abre):  # noqa: F811
    page = abre("admin1")
    a_cuentas(page)
    llena(page, "Persona Nueva", "persona@prueba.example")
    aviso = page.locator(".tc-aviso[role=status]")
    expect(aviso).not_to_contain_text("salud del personal")
    page.get_by_role("button", name="Administra", exact=True).click()
    expect(aviso).not_to_contain_text("salud del personal")
    page.get_by_role("button", name="Solo ver, todo", exact=True).click()
    expect(aviso).to_contain_text("Lee la salud del personal")
    page.get_by_role("button", name="Crear y dar la invitación").click()
    page.get_by_role("button", name="Listo").click()
    expect(page.locator("[data-usuario='persona']")).to_contain_text("Lee salud del personal")
    expect(page.locator("[data-usuario='admin1']")).not_to_contain_text("Lee salud del personal")
    page.get_by_label("Mostrar").select_option(label="Lee salud del personal")
    expect(page.locator("[data-usuario='persona']")).to_be_visible()
    page.get_by_role("button", name="Registro de uso").click()
    expect(page.locator(".tc-tabla")).to_contain_text("Le dio acceso a la salud del personal")


def test_la_franja_dice_que_es_inventado_en_cada_pestana(abre):  # noqa: F811
    page = abre("admin1")
    franja = page.locator("#t-demo")
    a_cuentas(page)
    expect(franja).to_contain_text("Las cuentas son de verdad")
    expect(franja).not_to_contain_text("no escriba nada real")
    page.locator("#t-tipos").get_by_role("button", name="Medidas").click()
    expect(franja).to_have_text("Modo demostración. Solo datos inventados: no escriba nada real.")


def test_con_datos_reales_no_se_da_la_salud_del_personal(sitio, cuentas, browser, monkeypatch):  # noqa: F811
    monkeypatch.setenv("TABLERO_MODO", "real")
    with servidor(ROOT, sitio, cuentas) as url:
        page = browser.new_context(locale="es-PE").new_page()
        page.goto(url)
        entra(page, "admin1")
        a_cuentas(page)
        expect(page.locator("#t-demo")).to_be_hidden()
        llena(page, "Persona Nueva", "persona@prueba.example")
        page.get_by_role("button", name="Solo ver, todo", exact=True).click()
        expect(page.locator(".tc-aviso[role=status]")).to_contain_text("el servidor no lo va a guardar")
        page.get_by_role("button", name="Crear y dar la invitación").click()
        expect(page.locator(".tu-form [role=alert]")).to_contain_text("aprobación de una segunda persona")
        expect(page.get_by_label("Nombre y apellido")).to_have_value("Persona Nueva")
        # Una cuenta que la tenía de antes: la API no deja crearla en este modo, así que se cambia lo que responde.
        page.route("**/api/tablero/cuentas", lambda r: r.fulfill(json={**(d := r.fetch().json()), "cuentas": [{**c, "cerradaPorSalud": c["usuario"] == "canales1", "interno": True, "pantallas": ["detalle"]} for c in d["cuentas"]]}))
        page.reload()
        a_cuentas(page)
        page.get_by_label("Mostrar").select_option(label="Por atender")
        expect(page.locator("[data-usuario]")).to_have_count(1)
        expect(page.locator("[data-usuario='canales1']")).to_contain_text("Cerrada: quítele la salud del personal")
        page.context.close()


def test_cerrar_la_invitacion_sin_copiarla_avisa_y_dice_como_tener_otra(abre):  # noqa: F811
    page = abre("admin1", 390)
    a_cuentas(page)
    llena(page, "Nombre" * 12, "persona@prueba.example")
    page.get_by_role("button", name="Crear y dar la invitación").click()
    cuadro = page.locator("dialog[open]")
    cuadro.wait_for()
    assert cuadro.evaluate("d => d.scrollWidth <= d.clientWidth"), "un nombre largo no se sale"
    page.keyboard.press("Escape")
    expect(cuadro).to_contain_text("Todavía no copió el enlace")
    page.keyboard.press("Escape")
    expect(page.locator("#t-estado")).to_contain_text("Si no copió el enlace, «Nueva invitación» da otro.")


@pytest.mark.parametrize("ancho", [390, 1366])
def test_una_cuenta_sin_nombre_ni_correo_se_crea_se_invita_y_se_lista(abre, browser, ancho):  # noqa: F811
    page = abre("admin1", ancho)
    a_cuentas(page)
    page.get_by_role("button", name="Cuenta nueva").click()
    expect(page.get_by_label("Nombre y apellido (opcional)")).to_have_value("")
    page.get_by_role("textbox", name="Usuario").fill("sin-datos")
    page.get_by_role("button", name="Crear y dar la invitación").click()
    cuadro = page.locator("dialog[open]")
    expect(cuadro).to_contain_text("Invitación para sin-datos")
    expect(cuadro.get_by_role("link", name="Escribirle un correo")).to_have_count(0)
    enlace = page.get_by_label("Enlace de la invitación").input_value()
    page.get_by_role("button", name="Listo").click()
    ficha = page.locator("[data-usuario='sin-datos']")
    expect(ficha.get_by_role("heading")).to_have_text("sin-datos")
    assert "null" not in page.locator("#t-vista").inner_text()
    page.get_by_label("Buscar por nombre, usuario o correo").fill("null")
    expect(page.locator("[data-usuario]")).to_have_count(0)
    ctx = browser.new_context(viewport={"width": ancho, "height": 844}, locale="es-PE")
    persona = ctx.new_page()
    persona.goto(enlace)
    expect(persona.get_by_role("heading", name="Hola, sin-datos")).to_be_visible()
    expect(persona.locator("body")).to_contain_text("si los dieron, su nombre y su correo")
    ctx.close()
