"""Los totales del frente interno, escritos en la consola y vistos en el tablero: la API real, una base vacía y un navegador.

Las cifras y los comentarios son inventados.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from test_accesibilidad_axe import _axe_source, _violations
from test_tablero_carga import _boton, abre, base, cuentas, expect, guardados, sitio  # noqa: F401 — son fixtures

pytestmark = pytest.mark.browser
LIMA = timezone(timedelta(hours=-5))


def _dias(n: float) -> datetime:
    return datetime.now(LIMA) - timedelta(days=n)


def _escribe(page, tema: str, indicador: str, valor: str, *, cuando: datetime | None = None, comentario: str = "", unidad: str | None = None) -> None:
    page.locator("#ti-tema").select_option(label=tema)
    page.locator("#ti-indicador").select_option(label=indicador)
    page.locator("#ti-valor").fill(valor)
    page.locator("#ti-comentario").fill(comentario)
    if unidad is not None:
        page.locator("#ti-unidad").fill(unidad)
    if cuando:
        page.locator("#ti-corte").fill(cuando.strftime("%Y-%m-%dT%H:%M"))


def _guarda(page, dice: str) -> None:
    page.locator("form:has(#ti-valor) button[type=submit]").click()
    expect(page.locator("#t-estado")).to_contain_text(dice)


def _tablero(page):
    """El tablero en otra pestaña de la misma persona."""
    otra = page.context.new_page()
    otra.goto(page.url.split("/admin/")[0] + "/tablero/")
    return otra


def test_del_admin_al_tablero_sin_pasar_por_las_agencias(abre):  # noqa: F811
    page = abre("admin1")
    expect(page.locator("#t-vista h1")).to_have_text("Indicadores del frente interno")
    expect(page.locator("#t-demo")).to_contain_text("Aquí se escribe lo real")
    _escribe(page, "Colaboradores", "Hospitalizados", "17", comentario="Dos regiones")
    _guarda(page, "Guardado. Hospitalizados: 17")
    _escribe(page, "Colaboradores", "Hospitalizados", "10", cuando=_dias(8))
    _guarda(page, "Guardado en el historial. Hospitalizados: 10")
    page.locator("#ti-tema").select_option(label="Entorno")
    expect(page.locator("#ti-nombre")).to_be_visible()
    page.locator("#ti-nombre").fill("Zonas sin acceso")
    page.locator("#ti-valor").fill("3")
    page.locator("#ti-unidad").fill("km")
    _guarda(page, "Guardado. Zonas sin acceso: 3 km")

    jefa = abre("jefa1")
    t = _tablero(jefa)
    bloque = t.locator("[data-bloque=salud_personal]")
    expect(bloque).to_contain_text("17 Hospitalizados")
    expect(bloque).to_contain_text("+70 % (vs semana anterior)")
    expect(bloque).to_contain_text("Dos regiones")
    expect(t.locator("[data-bloque=entorno]")).to_contain_text("3 km Zonas sin acceso")
    expect(t.locator("[data-seccion=adentro]")).to_contain_text("Sin datos todavía: Agencias que atienden, Infraestructura")
    expect(t.locator("[data-seccion=adentro]")).not_to_contain_text("ejemplo")
    bloque.click()
    filas = t.locator("#detalle table tbody tr")
    expect(filas).to_have_count(2)
    expect(filas.nth(1)).to_contain_text("10")


def test_corregir_quitar_y_esconder_un_valor(abre):  # noqa: F811
    page = abre("admin1")
    _escribe(page, "Infraestructura", "Locales cerrados", "21", cuando=_dias(3))
    _guarda(page, "Guardado.")
    _escribe(page, "Infraestructura", "Locales cerrados", "22", cuando=_dias(1))
    _guarda(page, "Antes: 21.")
    fila = page.locator("[data-id='indicador:locales-cerrados']")

    fila.get_by_role("button", name="Valores").click()
    page.locator("#t-dialogo tbody tr").nth(1).get_by_role("button", name="Corregir").click()
    expect(page.locator("#ti-valor")).to_have_value("21")
    page.locator("#ti-valor").fill("20")
    _guarda(page, "Guardado en el historial. Locales cerrados: 20")
    expect(fila).to_contain_text("22")

    fila.get_by_role("button", name="Valores").click()
    quita = page.locator("#t-dialogo tbody tr").first.get_by_role("button", name="Quitar")
    quita.click()
    page.locator("#t-dialogo").get_by_role("button", name="Sí, quitarlo").click()
    expect(page.locator("#t-estado")).to_contain_text("Se quitó el valor")

    t = _tablero(abre("jefa1"))
    expect(t.locator("[data-bloque=infraestructura]")).to_contain_text("20 Locales cerrados")
    fila.get_by_role("button", name="Quitar del tablero").click()
    expect(page.locator("#t-estado")).to_contain_text("ya no se ve")
    t.reload()
    expect(t.locator("[data-bloque=infraestructura]")).not_to_contain_text("Locales cerrados")


def test_lo_que_falta_se_dice_y_no_se_guarda(abre):  # noqa: F811
    page = abre("admin1")
    envia = page.locator("form:has(#ti-valor) button[type=submit]")
    envia.click()
    expect(page.locator("#ti-valor-e")).to_contain_text("Escriba el valor")
    _escribe(page, "Agencias", "Crear uno nuevo…", "4")
    page.locator("#ti-nombre").fill("agencias que NO abrieron")
    envia.click()
    expect(page.locator("#ti-nombre-e")).to_contain_text("ya está en la lista")
    page.locator("#ti-nombre").fill("Agencias en remoto")
    page.locator("#ti-corte").fill(_dias(-2).strftime("%Y-%m-%dT%H:%M"))
    envia.click()
    expect(page.locator("#ti-corte-e")).to_contain_text("futur")
    assert guardados(page, "indicador") == {}


def test_varios_pegados_se_revisan_antes_de_guardar(abre):  # noqa: F811
    page = abre("admin1")
    page.get_by_text("Pegar varios a la vez").click()
    pega, envia = page.locator("#ti-pegar"), page.locator("form:has(#ti-pegar) button[type=submit]")
    ayer = _dias(1).strftime("%d/%m/%Y %H:%M")
    pega.fill("Colaboradores; Hospitalizados; 17\nOtro; Algo; 1")
    expect(envia).to_be_disabled()
    pega.fill(f"Colaboradores; Hospitalizados; 17; ; ; Dos regiones\nColaboradores; Hospitalizados; 12; ; {ayer}\nEntorno; Zonas sin acceso; 3")
    expect(envia).to_have_text("Guardar 3")
    envia.click()
    expect(page.locator("#t-estado")).to_contain_text("Guardados 3 valores")
    hay = guardados(page, "indicador")
    assert sorted((r["nombre"], r["valor"], r["comentario"], r["rev"]) for r in hay.values()) == [("Hospitalizados", 17, "Dos regiones", 2), ("Zonas sin acceso", 3, None, 1)]


@pytest.mark.parametrize("ancho", [1280, 390])
def test_se_usa_en_el_telefono_y_con_lector_de_pantalla(abre, ancho):  # noqa: F811
    page = abre("admin1", ancho)
    _escribe(page, "Colaboradores", "Colaboradores impactados", "17", comentario="Dos regiones")
    _guarda(page, "Guardado.")
    page.get_by_text("Pegar varios a la vez").click()
    assert page.evaluate("document.documentElement.scrollWidth") <= ancho
    assert _violations(page, _axe_source()) == []


def _pierde_la(vez: int, enviados: list):
    """El envío número ``vez`` llega y se guarda, pero su respuesta no vuelve."""
    def ruta(r):
        if r.request.method != "POST":
            return r.continue_()
        enviados.append(r.request.post_data_json)
        if len(enviados) != vez:
            return r.continue_()
        assert r.fetch().ok
        return r.abort("connectionreset")
    return ruta


def test_un_corte_de_red_al_crear_no_deja_dos_indicadores(abre):  # noqa: F811
    page, enviados = abre("admin1"), []
    page.route("**/api/tablero/registros", _pierde_la(1, enviados))
    _escribe(page, "Entorno", "Crear uno nuevo…", "3")
    page.locator("#ti-nombre").fill("Zonas sin acceso")
    envia = page.locator("form:has(#ti-valor) button[type=submit]")
    envia.click()
    page.get_by_text("Sin conexión").first.wait_for()
    page.wait_for_timeout(1100)  # la hora del dato va al segundo
    envia.click()
    expect(page.locator("#t-estado")).to_contain_text("Ya estaba guardado. Zonas sin acceso: 3")
    assert enviados[0] == enviados[1], "el reenvío es el mismo indicador a la misma hora"
    assert [(r["nombre"], r["rev"]) for r in guardados(page, "indicador").values()] == [("Zonas sin acceso", 1)]


@pytest.mark.parametrize("vez", [1, 2])
def test_un_corte_de_red_al_pegar_varios_no_repite_ninguno(abre, vez):  # noqa: F811
    page, enviados = abre("admin1"), []
    page.route("**/api/tablero/registros**", _pierde_la(vez, enviados))
    page.route("**/api/tablero/registros/lote", _pierde_la(vez, enviados))
    page.get_by_text("Pegar varios a la vez").click()
    pega, envia = page.locator("#ti-pegar"), page.locator("form:has(#ti-pegar) button[type=submit]")
    ayer = _dias(1).strftime("%d/%m/%Y %H:%M")
    pega.fill(f"Entorno; Zonas sin acceso; 3\nEntorno; Zonas sin acceso; 2; ; {ayer}\nColaboradores; Hospitalizados; 12; ; {ayer}")
    envia.click()
    page.get_by_text("Sin conexión").first.wait_for()
    expect(page.locator("form:has(#ti-pegar)")).not_to_contain_text("No se guardó nada")
    expect(pega).to_be_enabled()
    envia.click()
    expect(page.locator("#t-estado")).to_contain_text("Guardados 3 valores")
    assert sorted((r["nombre"], r["valor"], r["rev"]) for r in guardados(page, "indicador").values()) == [("Hospitalizados", 12, 1), ("Zonas sin acceso", 3, 2)]


def test_mientras_se_envian_varios_no_se_pueden_retocar(abre):  # noqa: F811
    page, libres = abre("admin1"), []

    def mira(r):
        if r.request.method == "POST":
            libres.append(page.locator("#ti-pegar").is_enabled())
        r.continue_()
    page.route("**/api/tablero/registros**", mira)
    page.get_by_text("Pegar varios a la vez").click()
    page.locator("#ti-pegar").fill(f"Entorno; Zonas sin acceso; 3\nEntorno; Zonas sin acceso; 2; ; {_dias(1).strftime('%d/%m/%Y %H:%M')}")
    page.locator("form:has(#ti-pegar) button[type=submit]").click()
    expect(page.locator("#t-estado")).to_contain_text("Guardados 2 valores")
    assert libres == [False, False]


def test_si_se_guardan_varios_y_falla_la_recarga_el_cuadro_no_queda_bloqueado(abre):  # noqa: F811
    page, envios = abre("admin1"), []

    def corta(r):
        if r.request.method == "POST":
            envios.append(1)
            r.continue_()
        elif envios:
            r.abort()
        else:
            r.continue_()
    page.route("**/api/tablero/registros**", corta)
    page.get_by_text("Pegar varios a la vez").click()
    page.locator("#ti-pegar").fill("Entorno; Zonas sin acceso; 3")
    boton = page.locator("form:has(#ti-pegar) button[type=submit]")
    with page.expect_event("requestfailed"):
        boton.click()
    expect(page.locator("#ti-pegar")).to_be_enabled()
    expect(boton).to_be_enabled()
    # Con la red de vuelta, guardar otra vez solo recarga la lista: lo que ya entró no se vuelve a enviar.
    page.unroute("**/api/tablero/registros**")
    page.on("request", lambda q: envios.append(1) if q.method == "POST" and "/registros" in q.url else None)
    boton.click()
    expect(page.locator("#t-estado")).to_contain_text("Guardados 1 valor")
    assert len(envios) == 1


# --- El cifrado ---------------------------------------------------------------------------------------------------

LLAVE = "tablero1_AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8"  # los bytes 0 a 31: inventada
OTRA = "tablero1_ICEiIyQlJicoKSorLC0uLzAxMjM0NTY3ODk6Ozw9Pj8"


@pytest.fixture
def con_llave(monkeypatch):
    monkeypatch.setenv("TABLERO_CIFRADO", LLAVE)


def _comprueba(page, copia: str, dice: str) -> None:
    page.locator("#ti-copia").fill(copia)
    page.locator("form:has(#ti-copia) button").click()
    expect(page.locator("form:has(#ti-copia) [role=status]")).to_contain_text(dice)


def test_la_llave_se_crea_en_el_navegador_y_no_sale_de_el(abre):  # noqa: F811
    page, enviado = abre("admin1"), []
    page.on("request", lambda r: enviado.append(f"{r.url} {r.post_data or ''}"))
    page.get_by_text("Cifrado: falta crear la llave").click()
    page.get_by_role("button", name="Crear la llave").click()
    primera = page.locator("#ti-llave").input_value()
    assert len(primera) == 52 and primera.startswith("tablero1_")
    assert _violations(page, _axe_source()) == []
    page.get_by_role("button", name="Crear la llave").click()
    assert page.locator("#ti-llave").input_value() != primera
    page.locator("#t-tipos [data-tipo=cuentas]").click()
    expect(page.get_by_role("dialog")).to_contain_text("sin guardar")
    assert not any("tablero1_" in x for x in enviado)
    assert page.evaluate("JSON.stringify([{...localStorage}, {...sessionStorage}])").count("tablero1_") == 0


def test_comprobar_la_copia_no_la_envia(con_llave, abre):  # noqa: F811
    page, enviado = abre("admin1"), []
    page.on("request", lambda r: enviado.append(f"{r.url} {r.post_data or ''}"))
    _escribe(page, "Infraestructura", "Locales cerrados", "21")
    _guarda(page, "Guardado.")
    page.get_by_text("Cifrado: todo cifrado").click()
    _comprueba(page, LLAVE[:-3], "no es una llave entera")
    _comprueba(page, OTRA, "Es otra llave")
    _comprueba(page, LLAVE, "La copia sirve")
    assert page.locator("#ti-copia").input_value() == ""
    assert not any("tablero1_" in x for x in enviado)
    t = _tablero(abre("jefa1"))
    expect(t.locator("[data-bloque=infraestructura]")).to_contain_text("21 Locales cerrados")


def test_cifrar_lo_guardado_sigue_hasta_acabar_y_no_gira_sin_avanzar(con_llave, abre):  # noqa: F811
    page, quedan, pedidos = abre("admin1"), [130, 30, 0], []
    base = {"llave": "4384db0c4667", "problema": None, "total": 130, "danados": 0, "conOtra": 0, "faltan": [], "cerrado": False, "conexiones": []}

    def responde(r):
        if r.request.method == "POST":
            pedidos.append(r.request.post_data_json)
        r.fulfill(json={**base, "sinCifrar": quedan[min(len(pedidos), len(quedan) - 1)]})
    page.route("**/api/tablero/cifrado", responde)
    page.reload()
    page.get_by_text("Cifrado: faltan 130 valores").click()
    _comprueba(page, OTRA, "Es otra llave")
    assert pedidos == []
    page.locator("#ti-copia").fill(LLAVE)
    page.get_by_role("button", name="Comprobar la copia y cifrar").click()
    expect(page.locator("#ti-cifrado summary")).to_have_text("Cifrado: todo cifrado")
    assert pedidos == [{"huella": "4384db0c4667"}] * 2
    pedidos.clear()
    quedan[:] = [130, 130, 130]
    page.reload()
    page.get_by_text("Cifrado: faltan 130 valores").click()
    _comprueba(page, LLAVE, "Siguen sin cifrar 130 valores")
    assert len(pedidos) == 2


def test_sin_la_llave_la_consola_y_el_tablero_lo_dicen(abre):  # noqa: F811
    page = abre("admin1")
    dice = "Falta la llave 4384db0c4667 de los indicadores guardados."
    page.route("**/api/tablero/registros?tipo=indicador", lambda r: r.fulfill(json={"registros": [], "ilegibles": [{"id": "indicador:x", "dice": dice}]}))
    page.route("**/api/tablero/cifrado", lambda r: r.fulfill(json={"llave": None, "problema": None, "total": 1, "sinCifrar": 0, "danados": 0, "conOtra": 0, "faltan": ["4384db0c4667"], "cerrado": True, "conexiones": []}))
    page.reload()
    expect(page.get_by_role("alert").filter(has_text=dice)).to_be_visible()
    expect(page.locator("#t-vista")).not_to_contain_text("Todavía no hay ningún valor")
    expect(page.locator("#ti-cifrado")).to_contain_text("una llave que ya no está en Cloudflare (huella 4384db0c4667)")
    expect(page.get_by_role("button", name="Crear la llave")).to_have_count(0)
    _comprueba(page, LLAVE, "La copia sirve")


def test_perdidas_todas_las_llaves_se_empieza_de_nuevo_pegando_los_registros(monkeypatch, tmp_path, request):
    """De punta a punta, con la API real y una sola base: cifrar, perder la llave, crear otra, apartar lo ilegible y pegar dos semanas de registros propios."""
    archivo = tmp_path / "llave"
    archivo.write_text(LLAVE, "utf-8")
    monkeypatch.setenv("TABLERO_CIFRADO_ARCHIVO", str(archivo))
    abrir = request.getfixturevalue("abre")
    page = abrir("admin1")
    _escribe(page, "Infraestructura", "Locales cerrados", "99")
    _guarda(page, "Guardado.")

    archivo.write_text("", "utf-8")  # se borró el secreto y nadie tiene la copia
    page.reload()
    caja = page.locator("#ti-empezar")
    caja.locator("summary").click()
    caja.get_by_role("button", name="Crear la llave").click()
    nueva = page.locator("#ti-llave").input_value()
    assert _violations(page, _axe_source()) == []

    archivo.write_text(nueva, "utf-8")
    page = abrir("admin1")
    _escribe(page, "Infraestructura", "Locales cerrados", "5")
    page.locator("form:has(#ti-valor) button[type=submit]").click()
    expect(page.locator("form:has(#ti-valor)")).to_contain_text("Falta la llave 4384db0c4667")
    page.reload()
    caja = page.locator("#ti-empezar")
    caja.locator("summary").click()
    envia = caja.get_by_role("button", name="Empezar de nuevo")
    page.locator("#ti-nueva").fill(LLAVE)
    page.locator("#ti-seguro").fill("empezar")
    envia.click()
    expect(caja.get_by_role("status")).to_contain_text("Esa no es la llave nueva")
    page.locator("#ti-nueva").fill(nueva)
    page.locator("#ti-seguro").fill("")
    envia.click()
    expect(caja.get_by_role("status")).to_contain_text("Escriba EMPEZAR")
    assert _violations(page, _axe_source()) == []
    page.locator("#ti-seguro").fill("empezar")
    envia.click()
    expect(page.locator("#t-estado")).to_contain_text("se apartó un valor")
    expect(page.locator("#ti-empezar")).to_have_count(0)

    page.get_by_text("Pegar varios a la vez", exact=True).click()
    filas = [f"Infraestructura; Locales cerrados; {20 + d}; ; {_dias(d).strftime('%d/%m/%Y %H:%M')}" for d in range(15)]
    filas += [f"Colaboradores; Equipos listos; {80 - d}; %; {_dias(d).strftime('%d/%m/%Y %H:%M')}; ; mejora" for d in range(15)]
    page.locator("#ti-pegar").fill("\n".join(filas))
    page.locator("form:has(#ti-pegar) button[type=submit]").click()
    expect(page.locator("#t-estado")).to_contain_text("Guardados 30 valores", timeout=30_000)
    expect(page.locator("#ti-cifrado summary").first).to_have_text("Cifrado: todo cifrado")
    t = _tablero(abrir("jefa1"))
    expect(t.locator("[data-bloque=infraestructura]")).to_contain_text("20 Locales cerrados")
    expect(t.locator("[data-bloque=infraestructura]")).to_contain_text("vs semana anterior")
    expect(t.locator("[data-ilegibles]")).to_have_count(0)
