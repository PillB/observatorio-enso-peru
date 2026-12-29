"""Consola de lugares: la API (con ``node --test``), las cuentas y un recorrido en el navegador."""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path

import pytest

from tools import geo_users

ROOT = Path(__file__).resolve().parents[2]
JS = Path(__file__).parent / "js"


def _node() -> str | None:
    node = shutil.which("node")
    if not node:
        return None
    v = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip().lstrip("v")
    major, minor = (int(x) for x in v.split(".")[:2])
    return node if (major, minor) >= (22, 5) else None  # node:sqlite


def _need_node() -> str:
    node = _node()
    if not node:
        if os.environ.get("CI"):
            pytest.fail("las pruebas de la consola necesitan Node 22.5 o más nuevo")
        pytest.skip("requiere Node 22.5 o más nuevo")
    return node


@pytest.mark.nucleo
def test_api_with_node():
    """Quién puede corregir un lugar: frena una publicación (docs/operaciones.md). Los recorridos de la consola, no."""
    _con_node("geo_console.test.mjs")


@pytest.mark.parametrize("archivo", ["geo_lugares.test.mjs", "geo_recorridos.test.mjs"])
def test_con_node(archivo):
    _con_node(archivo)


def _con_node(archivo: str) -> None:
    node = _need_node()
    env = dict(os.environ, GEO_TEST_PY_HASH=geo_users.hash_password("clave-de-prueba"))
    r = subprocess.run([node, "--test", str(JS / archivo)], capture_output=True, text=True, env=env, timeout=300)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]
    assert re.search(r"# pass [1-9]", r.stdout) and re.search(r"# fail 0", r.stdout) and not re.search(r"# skipped [1-9]", r.stdout), r.stdout[-2000:]


def test_accounts_hash_only_and_stay_out_of_the_repo(tmp_path):
    users, issued = geo_users.build(10, "pablo")
    assert len(users) == 11 and len(issued) == 11
    assert users["pablo"]["role"] == "admin" and users["revisor10"]["role"] == "tester"
    for name, _, pw in issued:
        assert len(pw) == 16 and pw not in json.dumps(users)
        assert geo_users.verify(pw, users[name]["hash"])
    # Agregar cuentas conserva las existentes; renovar cambia solo la pedida.
    more, new = geo_users.build(12, "pablo", keep=users, renew=("revisor03",))
    assert {n for n, _, _ in new} == {"revisor11", "revisor12", "revisor03"}
    assert more["revisor01"] == users["revisor01"] and more["revisor03"] != users["revisor03"]
    assert geo_users.main(["--out", str(ROOT / "python" / "tmp-claves")]) == 2
    assert not (ROOT / "python" / "tmp-claves").exists()
    assert geo_users.main(["--out", str(tmp_path), "--testers", "2"]) == 0
    rows = list(csv.DictReader(open(tmp_path / "contrasenas-consola-PRIVADO.csv", encoding="utf-8")))
    assert [r["usuario"] for r in rows] == ["pablo", "revisor01", "revisor02"]
    assert oct((tmp_path / "GEO_USERS.json").stat().st_mode)[-3:] == "600"


def test_console_is_reachable_from_the_header_but_kept_out_of_search():
    admin = (ROOT / "public" / "admin" / "index.html").read_text(encoding="utf-8")
    assert 'name="robots" content="noindex' in admin
    for f in (ROOT / "public" / "admin").iterdir():
        assert "github.com" not in f.read_text(encoding="utf-8").lower(), f
    # El botón «Ingresar» de la cabecera lleva a la consola (la API pide sesión para todo salvo «overrides»)...
    assert 'id="admin-link" href="admin/"' in (ROOT / "public" / "index.html").read_text(encoding="utf-8")
    # ...pero la consola no se ofrece a los buscadores.
    for f in ("sitemap.xml", "robots.txt"):
        assert "admin/" not in (ROOT / "public" / f).read_text(encoding="utf-8"), f


# --- Recorrido en el navegador -----------------------------------------------------------

def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def console(request):
    d = request.config.getoption("--site-dir")
    if not d:
        pytest.skip("requiere --site-dir")
    site = Path(d).resolve()
    if not (site / "data" / "geo" / "items.json").exists():
        pytest.fail(f"{site}/data/geo/items.json no existe: genere la publicación antes")
    node = _need_node()
    users = {"revisor01": {"hash": geo_users.hash_password("clave-revisor-1"), "role": "tester"},
             "pablo": {"hash": geo_users.hash_password("clave-admin-123"), "role": "admin"}}
    port = _free_port()
    proc = subprocess.Popen([node, str(JS / "dev-server.mjs"), "--site", str(site), "--port", str(port)],
                            env=dict(os.environ, GEO_USERS=json.dumps(users)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), 0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    yield f"http://localhost:{port}/"
    proc.terminate()
    proc.wait(10)


@pytest.mark.browser
def test_reviewer_logs_in_corrects_a_place_and_sees_the_history(console, browser):
    pw = pytest.importorskip("playwright.sync_api")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
    try:
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        expect = pw.expect
        # La consola se encuentra desde el sitio público: «Ingresar» en la cabecera. prepare_site lo quita fuera
        # de Cloudflare (la publicación en GitHub Pages corre esta prueba después): entonces se va directo.
        if 'id="admin-link"' in page.request.get(console).text():
            page.goto(console)
            page.get_by_role("link", name="Ingresar a la consola de revisores").click()
            expect(page).to_have_url(console + "admin/")
        else:
            page.goto(console + "admin/")
        expect(page.get_by_role("heading", name="Ingresar")).to_be_visible()
        # Sin sesión no se ve nada de la consola: ni «Salir» ni «Documentos» en la cabecera.
        expect(page.get_by_role("button", name="Salir")).to_be_hidden()
        expect(page.get_by_role("link", name="Documentos")).to_be_hidden()
        page.get_by_label("Usuario").fill("revisor01")
        page.get_by_label("Contraseña").fill("mala")
        page.get_by_role("button", name="Ingresar").click()
        expect(page.get_by_role("alert").first).to_contain_text("incorrectos")
        page.get_by_label("Contraseña").fill("clave-revisor-1")
        page.get_by_role("button", name="Ingresar").click()
        expect(page.get_by_text("revisor01")).to_be_visible()
        expect(page.get_by_role("tab", name=re.compile("Por revisar"))).to_have_attribute("aria-selected", "true")
        page.get_by_role("tab", name=re.compile("^Todas")).click()
        first = page.locator(".gc-item", has=page.get_by_role("button", name="Corregir…")).first  # no un aviso oficial
        expect(first).to_be_visible()
        title = first.locator("h2").inner_text()
        first.get_by_role("button", name="Corregir…").click()
        # El editor parte de los lugares que la nota ya tiene (en la publicación en vivo, casi siempre alguno):
        # se quitan para que la corrección sea solo Miraflores.
        remove = first.locator('.gc-chosen button[aria-label^="Quitar"]')
        while remove.count():
            remove.first.click()
        first.get_by_label("Departamento", exact=True).select_option(label="Lima")
        first.get_by_label("Provincia", exact=True).select_option(label="Lima")
        first.get_by_label("Distrito", exact=True).select_option(label="Miraflores")
        first.get_by_role("button", name="Agregar").click()
        first.get_by_label("Nota (opcional)").fill("prueba automática")
        first.get_by_role("button", name="Guardar corrección").click()
        card = page.locator(".gc-item", has_text=title).first
        expect(card.locator(".gc-fix")).to_contain_text("Miraflores")
        expect(card.locator(".gc-fix")).to_contain_text("próxima actualización")
        card.get_by_role("button", name="Historial").click()
        expect(card.locator(".gc-history")).to_contain_text("revisor01")
        page.get_by_role("tab", name=re.compile("Corregidas")).click()
        expect(page.locator(".gc-item")).to_have_count(1)
        page.get_by_role("tab", name="Registro de cambios").click()
        expect(page.locator(".gc-audit-row").first).to_contain_text("corrigió")
        expect(page.locator("#list")).to_be_hidden()
        n_deps = page.locator("#dep-filter option").count()
        page.get_by_role("button", name="Salir").click()
        expect(page.get_by_role("heading", name="Ingresar")).to_be_visible()
        expect(page.get_by_role("button", name="Salir")).to_be_hidden()
        expect(page.locator("#app-view")).to_be_hidden()
        # Volver a ingresar en la misma pestaña: la consola empieza limpia (la pestaña «Por revisar», sin el registro
        # de la sesión anterior) y no repite los departamentos del filtro (antes se agregaban en cada ingreso).
        page.get_by_label("Usuario").fill("revisor01")
        page.get_by_label("Contraseña").fill("clave-revisor-1")
        page.get_by_role("button", name="Ingresar").click()
        expect(page.get_by_role("tab", name=re.compile("Por revisar"))).to_have_attribute("aria-selected", "true")
        expect(page.locator("#list")).to_be_visible()
        expect(page.locator("#audit")).to_be_hidden()
        assert page.locator("#dep-filter option").count() == n_deps
        page.get_by_role("button", name="Salir").click()
        assert not errors, errors
        # La lista pública que lee el pipeline ya trae la corrección, sin nombres.
        pub = page.request.get(console + "api/geo/overrides").json()
        assert pub["overrides"][0]["places"] == ["150122"] and "revisor01" not in json.dumps(pub)
    finally:
        ctx.close()


@pytest.mark.browser
@pytest.mark.parametrize("pagina", ["", "analitica.html", "documentos.html"])
def test_salir_only_says_signed_out_when_the_server_confirms(console, browser, pagina):
    expect = pytest.importorskip("playwright.sync_api").expect
    ctx = browser.new_context(locale="es-PE")
    try:
        page = ctx.new_page()
        page.goto(console + "admin/" + pagina)
        r = page.evaluate("""() => fetch('/api/geo/login', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({username: 'revisor01', password: 'clave-revisor-1'})}).then((r) => r.status)""")
        assert r == 200
        # La lista de documentos sale de un servicio que el servidor de prueba no tiene.
        page.route("**/api/docs/status", lambda ruta: ruta.fulfill(json={"pending": [], "used": [], "uploads": [], "generatedAt": "2026-12-25T00:00:00Z"}))
        page.reload()
        page.route("**/logout", lambda ruta: ruta.fulfill(status=503, body="{}"))
        page.get_by_role("button", name="Salir").click()
        expect(page.locator("#login-error")).to_contain_text("No se pudo cerrar la sesión en el servidor")
        expect(page.locator("#app-view")).to_be_hidden()
        page.unroute("**/logout")
        page.get_by_role("button", name="Cerrar la sesión otra vez").click()
        expect(page.locator("#login-error")).to_contain_text("Sesión cerrada")
        assert page.evaluate("() => fetch('/api/geo/me').then((r) => r.status)") == 401
    finally:
        ctx.close()


@pytest.mark.browser
@pytest.mark.parametrize("estado", [200, 401])
@pytest.mark.parametrize("pagina, tarda", [("", "**/api/geo/corrections"), ("analitica.html", "**/api/uso/stats?*"),
                                           ("documentos.html", "**/api/docs/status")])
def test_lo_que_llega_despues_de_salir_no_vuelve_a_abrir_la_consola(console, browser, pagina, tarda, estado):
    """«Salir» mientras la página carga: la respuesta que venía en camino volvía a mostrar los datos, o tapaba el aviso
    de que la sesión sigue abierta en el servidor."""
    expect = pytest.importorskip("playwright.sync_api").expect
    ctx = browser.new_context(locale="es-PE")
    try:
        page = ctx.new_page()
        page.goto(console + "admin/" + pagina)
        page.evaluate("""() => fetch('/api/geo/login', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({username: 'revisor01', password: 'clave-revisor-1'})})""")
        en_camino = []
        page.route(tarda, lambda ruta: en_camino.append(ruta))
        page.route("**/logout", lambda ruta: ruta.fulfill(status=503, body="{}"))
        with page.expect_request(tarda):
            page.reload()
        page.get_by_role("button", name="Salir").click()
        expect(page.locator("#login-error")).to_contain_text("No se pudo cerrar la sesión en el servidor")
        assert en_camino, "la respuesta tenía que seguir en camino al salir"
        for ruta in en_camino:
            with page.expect_response(ruta.request.url):
                ruta.fulfill(status=estado, json={"corrections": [], "pending": [], "used": [], "uploads": [],
                                                  "generatedAt": "2026-12-25T00:00:00Z"})
        page.wait_for_timeout(300)  # lo que la página haga con la respuesta
        expect(page.locator("#app-view")).to_be_hidden()
        expect(page.locator("#login-view")).to_be_visible()
        expect(page.locator("#status")).to_have_text("")
        expect(page.get_by_role("button", name="Cerrar la sesión otra vez")).to_be_visible()
    finally:
        ctx.close()


@pytest.mark.browser
def test_enter_en_la_busqueda_agrega_el_lugar_y_no_envia(console, browser):
    """Enter en un campo de texto envía el formulario: así se grababan los lugares de antes como corregidos."""
    pw = pytest.importorskip("playwright.sync_api")
    ctx = browser.new_context(viewport={"width": 320, "height": 800}, locale="es-PE")
    try:
        page = ctx.new_page()
        enviados = []
        page.on("request", lambda r: enviados.append(r.url) if r.method == "POST" and r.url.endswith("/corrections") else None)
        page.goto(console + "admin/")
        page.get_by_label("Usuario").fill("revisor01")
        page.get_by_label("Contraseña").fill("clave-revisor-1")
        page.get_by_role("button", name="Ingresar").click()
        page.get_by_role("tab", name=re.compile("^Todas")).click()
        salir = page.get_by_role("button", name="Salir").bounding_box()
        assert salir["x"] >= 0 and salir["x"] + salir["width"] <= 320, "a 320 px «Salir» queda cortado"
        nota = page.locator(".gc-item", has=page.get_by_role("button", name="Corregir…")).first  # no un aviso oficial
        nota.get_by_role("button", name="Corregir…").click()
        busca = nota.locator(".find")
        busca.fill("Miraflores — distrito de Lima, Lima")
        busca.press("Enter")
        pw.expect(nota.locator(".gc-chosen")).to_contain_text("Miraflores (Lima, Lima)")
        busca.fill("miraflores")
        busca.press("Enter")
        pw.expect(nota.locator(".gc-editor .gc-error")).to_contain_text("lugares. ¿Cuál?")
        assert enviados == []
    finally:
        ctx.close()


@pytest.mark.browser
def test_a_correction_whose_reply_is_lost_is_retried_once_and_saved_once(console, browser):
    """La red se corta después de que la API guardó la corrección y antes de que llegue la respuesta. La consola no
    sabe si llegó: repite el envío una vez y la API lo reconoce como el mismo (200, sin otra revisión), en vez de
    mostrar el error o un 409 falso «otra persona corrigió esta nota»."""
    pw = pytest.importorskip("playwright.sync_api")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="es-PE")
    try:
        page = ctx.new_page()
        sent = []

        def lose_first_reply(route):
            sent.append(route.request.post_data_json)
            if len(sent) == 1:
                route.fetch()  # llega al servidor y se guarda…
                route.abort("connectionreset")  # …pero la respuesta no vuelve
            else:
                route.continue_()

        page.route("**/api/geo/corrections", lambda route: lose_first_reply(route) if route.request.method == "POST"
                   else route.continue_())
        page.goto(console + "admin/")
        page.get_by_label("Usuario").fill("revisor01")
        page.get_by_label("Contraseña").fill("clave-revisor-1")
        page.get_by_role("button", name="Ingresar").click()
        page.get_by_role("tab", name=re.compile("^Todas")).click()
        # Una nota que la otra prueba no corrigió.
        card = page.locator(".gc-item", has_not=page.locator(".gc-fix")).filter(
            has=page.get_by_role("button", name="No es del Perú")).first
        title = card.locator("h2").inner_text()
        card.get_by_role("button", name="No es del Perú").click()
        card = page.locator(".gc-item", has_text=title).first
        pw.expect(card.locator(".gc-fix")).to_be_visible()
        pw.expect(page.locator("#status")).to_contain_text("Guardado")
        assert len(sent) == 2 and sent[0] == sent[1], "un solo reintento, con el mismo cuerpo"
        item = sent[0]["item"]
        hist = page.request.get(console + f"api/geo/corrections?item={item}").json()
        assert len(hist["corrections"]) == 1, hist
    finally:
        ctx.close()


def _show(page, card, titulo):
    """Busca la nota por su título, como una persona: en la publicación hay miles. Si varias lo tienen, pide más hasta verla."""
    expect = pytest.importorskip("playwright.sync_api").expect
    query = page.locator("#q")
    cards = page.locator(".gc-item")
    if query.input_value() != titulo:
        # El filtro se aplica tras 150 ms y rehace la lista. Esperar que salga una tarjeta
        # de la vista anterior; las coincidencias también pueden venir del medio o del
        # lugar, y el buscador ignora los acentos. No usar wait_for_function (CSP).
        cards.first.evaluate("(el) => el.setAttribute('data-test-before-search', '')")
        query.fill(titulo)
        expect(page.locator("[data-test-before-search]")).to_have_count(0)
    more = page.get_by_role("button", name=re.compile("más"))
    while not card.count() and more.is_visible():
        count = cards.count()
        more.click()
        assert cards.count() > count, "Ver más no agregó notas"
    expect(card).to_be_visible()


@pytest.mark.browser
def test_show_more_adds_cards_without_redrawing_the_ones_already_there(console, browser):
    """Con miles de notas, rehacer toda la lista en cada toque congeló la página 30 segundos y detuvo una publicación."""
    pytest.importorskip("playwright.sync_api")
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
    try:
        page = ctx.new_page()
        page.goto(console + "admin/")
        page.get_by_label("Usuario").fill("revisor01")
        page.get_by_label("Contraseña").fill("clave-revisor-1")
        page.get_by_role("button", name="Ingresar").click()
        page.get_by_role("tab", name=re.compile("^Todas")).click()
        page.locator(".gc-item").first.wait_for()
        total = len(page.request.get(console + "data/geo/items.json").json()["items"])
        if total <= 50:
            pytest.skip("esta publicación trae 50 notas o menos")
        page.evaluate("document.querySelector('.gc-item').marca = 1")
        page.get_by_role("button", name="Ver más").click()
        assert page.locator(".gc-item").count() == min(total, 100)
        assert page.evaluate("document.querySelector('.gc-item').marca") == 1
        assert page.locator("#list-info").inner_text() == f"{min(total, 100)} de {total} notas."
    finally:
        ctx.close()


@pytest.mark.browser
def test_search_finds_the_official_warning_in_a_large_history(console, browser):
    """Historial sintético: títulos con/sin tilde, coincidencias por medio y un aviso al final."""
    expect = pytest.importorskip("playwright.sync_api").expect
    title = "Aviso hidrológico en Áncash"
    items = [{"id": f"{i:016x}", "title": f"Nota {i}", "region": "peru", "demo": True} for i in range(2500)]
    for item in items[:51]:
        item["title"] = "Aviso hidrologico en Ancash"
    items[51]["outlet"] = title
    items[-1].update(title=title, official=True)
    target = items[-1]["id"]

    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
    try:
        page = ctx.new_page()
        page.route("**/data/geo/items.json", lambda r: r.fulfill(json={"items": items}))
        page.route("**/api/geo/corrections*", lambda r: r.fulfill(json={"corrections": []}))
        page.goto(console + "admin/")
        page.get_by_label("Usuario").fill("revisor01")
        page.get_by_label("Contraseña").fill("clave-revisor-1")
        page.get_by_role("button", name="Ingresar").click()
        page.get_by_role("tab", name=re.compile("^Todas")).click()
        card = page.locator(f'.gc-item[data-id="{target}"]')
        _show(page, card, title)
        expect(page.locator(".gc-item")).to_have_count(53)
        expect(page.locator("#list-info")).to_have_text("53 de 53 notas.")
        expect(page.get_by_role("button", name="Ver más")).to_be_hidden()
        assert card.get_by_role("button").all_inner_texts() == ["Historial"]
    finally:
        ctx.close()


def _official_console_item(ids, items):
    """El índice de protección puede incluir avisos fuera de la lista visible."""
    protected = set(ids)
    for item in items:
        if item["id"] in protected and item.get("official"):
            return item["id"], item["title"]
    pytest.fail("La publicación no tiene un aviso oficial en común entre official.json e items.json")


def test_official_console_item_uses_the_intersection():
    ids = ["solo-en-el-indice", "sin-marca-oficial", "aviso-visible"]
    items = [{"id": "sin-marca-oficial", "title": "Otra nota"},
             {"id": "solo-en-la-lista", "title": "Otro aviso", "official": True},
             {"id": "aviso-visible", "title": "Aviso de prueba", "official": True}]
    assert _official_console_item(ids, items) == ("aviso-visible", "Aviso de prueba")
    with pytest.raises(pytest.fail.Exception, match="no tiene un aviso oficial en común"):
        _official_console_item(ids[:-1], items)


@pytest.mark.browser
def test_only_the_admin_gets_buttons_on_an_official_warning(console, browser):
    """Una cuenta revisora ve el aviso oficial y por qué no puede tocarlo; no le quedan pendientes que no puede resolver.
    Si manda la corrección por fuera de la página, la API la rechaza. La cuenta que administra sí tiene los botones."""
    pw = pytest.importorskip("playwright.sync_api")
    expect = pw.expect

    def enter(user, password):
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
        page = ctx.new_page()
        page.goto(console + "admin/")
        page.get_by_label("Usuario").fill(user)
        page.get_by_label("Contraseña").fill(password)
        page.get_by_role("button", name="Ingresar").click()
        page.get_by_role("tab", name=re.compile("^Todas")).click()
        return ctx, page

    ctx, page = enter("revisor01", "clave-revisor-1")
    try:
        ids = page.request.get(console + "data/geo/official.json").json()["ids"]
        items = page.request.get(console + "data/geo/items.json").json()["items"]
        item_id, titulo = _official_console_item(ids, items)
        card = page.locator(f'.gc-item[data-id="{item_id}"]')
        _show(page, card, titulo)
        expect(card).to_contain_text("solo la cuenta que administra")
        assert card.get_by_role("button").all_inner_texts() == ["Historial"]
        sent = page.evaluate("""(item) => fetch('/api/geo/corrections', { method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ item, action: 'none', expectedRev: 0 }) }).then((r) => r.status)""", item_id)
        assert sent == 403
        page.locator("#q").fill("")
        page.wait_for_timeout(400)                      # la búsqueda espera 150 ms a que se deje de escribir
        page.get_by_role("tab", name=re.compile("Por revisar")).click()
        assert page.locator(".gc-item", has_text="solo la cuenta que administra").count() == 0
    finally:
        ctx.close()
    ctx, page = enter("pablo", "clave-admin-123")
    try:
        card = page.locator(f'.gc-item[data-id="{item_id}"]')
        _show(page, card, titulo)
        expect(card.get_by_role("button", name="Corregir…")).to_be_visible()
        card.get_by_role("button", name="Nacional / sin lugar").click()
        expect(card.locator(".gc-fix")).to_contain_text("Se aplicará en la próxima actualización")
        # Una corrección vieja de una cuenta revisora sobre un aviso: no se aplica, se dice, y le queda pendiente a ella.
        def reviewers(route):
            got = route.fetch().json()
            for c in got["corrections"]:
                c.update(username="revisor01", admin=False)
            route.fulfill(json=got)

        page.route("**/api/geo/corrections*", reviewers)
        page.reload()
        expect(page.get_by_role("tab", name=re.compile("Por revisar"))).to_have_attribute("aria-selected", "true")
        expect(page.locator(".gc-item").first).to_be_visible()
        _show(page, card, titulo)
        expect(card.locator(".gc-fix")).to_contain_text("No se aplica")
        expect(card.get_by_role("button", name="Deshacer corrección")).to_be_visible()
    finally:
        ctx.close()


@pytest.mark.browser
def test_review_pagination_keeps_every_pending_item_after_corrections(console, browser):
    """Las correcciones cambian la lista de pendientes mientras las tarjetas siguen ahí para deshacerlas."""
    expect = pytest.importorskip("playwright.sync_api").expect
    items = [{"id": f"{i:016x}", "title": f"Nota {i}", "region": "peru", "demo": True} for i in range(1, 104)]

    def corrections(route):
        if route.request.method == "GET":
            return route.fulfill(json={"corrections": []})
        return route.fulfill(json={**route.request.post_data_json, "rev": 1, "username": "demo"})

    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="es-PE")
    try:
        page = ctx.new_page()
        page.route("**/data/geo/items.json", lambda r: r.fulfill(json={"items": items}))
        page.route("**/api/geo/corrections*", corrections)
        page.goto(console + "admin/")
        page.get_by_label("Usuario").fill("revisor01")
        page.get_by_label("Contraseña").fill("clave-revisor-1")
        page.get_by_role("button", name="Ingresar").click()
        cards = page.locator(".gc-item")
        expect(cards).to_have_count(50)
        for i in (0, 49):
            cards.nth(i).get_by_role("button", name="No es del Perú").click()
            expect(cards.nth(i).locator(".gc-fix")).to_be_visible()
        more = page.get_by_role("button", name="Ver más")
        more.click()
        expect(cards.locator("h2")).to_have_text([it["title"] for it in items[:100]])
        expect(page.locator("#list-info")).to_have_text("98 de 101 notas.")
        cards.first.get_by_role("button", name="Deshacer corrección").click()
        expect(page.locator("#list-info")).to_have_text("99 de 102 notas.")
        more.click()
        expect(cards.locator("h2")).to_have_text([it["title"] for it in items])
        expect(page.locator("#list-info")).to_have_text("102 de 102 notas.")
        expect(more).to_be_hidden()
    finally:
        ctx.close()
