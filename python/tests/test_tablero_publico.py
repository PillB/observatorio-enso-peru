"""Las subpestañas públicas del tablero: cómo se abren, qué dicen al fallar y qué no pueden hacer.

Los módulos de prueba se sirven en lugar de ``subpestanas.js``. ``revisa`` es la vara para cualquier subpestaña: se
prueba contra módulos que incumplen y se pasa a las que están registradas de verdad.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from test_geo_console import _need_node
from test_tablero_pantallas import (  # noqa: F401
    AHORA,
    AXE,
    EJEMPLOS,
    JS,
    ROOT,
    Api,
    documentos_publicos,
    sitio,
)

REGISTRO = ROOT / "public" / "assets" / "js" / "tablero" / "subpestanas.js"
BUENA = """export function montar(caja, { resto }) {
  caja.innerHTML = `<h2>Tema: ${resto || 'todos'}</h2><label>Buscar <input id="q"></label><p>Dato de ejemplo con su fuente.</p>`;
}"""
#: Lo que una subpestaña pública puede pedir a la API: quién es, y los documentos que se leen sin cuenta.
SIN_CUENTA = {"me", "tormentas", "publico", "radar"}
MODULOS = {
    "buena": BUENA,
    "lenta": "await new Promise((ok) => setTimeout(ok, 40000)); " + BUENA,
    "sintaxis": "export function montar( {",
    "dibujo": "export function montar(caja) { caja.innerHTML = '<p>a medias</p>'; throw new Error('columna que falta'); }",
    "contrato": "export const otra = 1;",
    "estilo-en-linea": "export function montar(caja) { caja.innerHTML = '<p style=\"color:red\">Rojo</p>'; }",
    "interno": "export async function montar(caja) { caja.textContent = 'Contenido de ejemplo'; await fetch('/api/tablero/estado'); }",
    "ruta-relativa": "export async function montar(caja) { caja.textContent = 'Contenido de ejemplo'; await fetch('assets/peru-map.json'); }",
    "vacia": "export function montar() {}",
    "ancha": "export function montar(caja) { caja.innerHTML = '<pre>' + 'x'.repeat(900) + '</pre>'; }",
}


def test_las_reglas_de_las_direcciones_con_node():
    r = subprocess.run([_need_node(), "--test", str(JS / "tablero-publico.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "# fail 0" in r.stdout and "# skipped 0" in r.stdout, r.stdout[-4000:] + r.stderr[-1000:]


def la_copia() -> dict:
    """El documento de «Ruta de los alimentos» que viene con el sitio. Lo rehace cada ronda: sus pruebas usan su propia hora, que es la que miden sus plazos."""
    return json.loads((ROOT / "public/assets/tablero/cadenas/cadenas.json").read_text(encoding="utf-8"))


def _su_hora(doc: dict) -> datetime:
    return datetime.fromisoformat(doc["generado"].replace("Z", "+00:00"))


def _su_dia(doc: dict) -> date:
    """En Lima."""
    return (_su_hora(doc) - timedelta(hours=5)).date()


# Las ramas de ejemplo, con cifras inventadas: se dibujan sin pasar por las reglas del documento, que tienen sus propias pruebas (cadenas-documento.test.mjs).
SIN_REGLAS = []


def rama_de_cadenas(route):
    """``/data/cadenas/cadenas.json`` como lo da ``functions/_lib/cadenas-datos.js`` cuando la rama responde."""
    nombre = route.request.url.split("?")[0].rsplit("/", 1)[1]
    copia = ROOT / "public/assets/tablero/cadenas" / nombre
    return route.fulfill(json=json.loads(copia.read_text(encoding="utf-8"))) if nombre == "cadenas.json" else route.fulfill(status=404, body="No existe")


def rama_con_limites(route):
    """El mismo documento con dos límites de ejemplo: una papa que se cosecha en dos meses y un tomate de ahora. El de la copia puede venir sin ninguno."""
    d = la_copia()
    estudio, fuente = {"cita": "Ejemplo 2020", "lugar": "Lima", "url": "https://ejemplo.pe/1"}, {"institucion": "Estimación de ejemplo", "url": "https://ejemplo.pe"}
    sitio = lambda valor, limite: {"lugar": "1502", "nombre": "Barranca", "valor": valor, "usual": 14, "sobre": valor - limite, "estado": "pasa", "usualPasa": False, "seguidas": 9, "enEtapa": 12, "cuenta": True}  # noqa: E731
    cosecha = lambda siembra, mes: {"lugar": "1502", "nombre": "Barranca", "siembra": siembra, "cosecha": mes, "parte": 30, "valor": 19, "usual": 14, "sobre": 4, "completa": True, "desde": "2026-09-14", "hasta": "2026-10-18", "pct": -28, "menos": -16, "mas": -52, "alMenos": False}  # noqa: E731
    base = {"unidad": "°C", "quePasa": "Ejemplo.", "enElPeru": "Ejemplo.", "estudio": estudio, "fuente": fuente, "hasta": d["datosHasta"]}
    d["limites"] = [
        {**base, "regla": "papa", "alimento": "papa", "etapa": "de noche", "variable": "minima", "limite": 15, "probadoHasta": 21.7, "pierde": {"pct": -7, "menos": -4, "mas": -13, "por": "°C"},
         "lugares": [sitio(19, 15)], "cosechas": [cosecha("2026-08", "2027-01"), cosecha("2026-09", "2027-02")]},
        {**base, "regla": "tomate", "alimento": "tomate", "etapa": "cuando florece", "variable": "media", "limite": 25, "pierde": None, "lugares": [sitio(28, 25)], "cosechas": []}]
    return route.fulfill(json=d)


def rama_con_viaje(route):
    """El mismo documento con Arequipa dando la vuelta, con las cifras del 1 de enero de 2027. El de la copia puede no traer a nadie."""
    d = la_copia()
    camino = next(c for c in d["caminos"] if c["nodo"] == "abasto-cebolla")
    camino["fecha"] = f"{_su_dia(d)}"
    origen = next(o for o in camino["origenes"] if o["lugar"] == "0401")
    origen["desvio"], origen["cortes"] = "abierto", [{"via": "PE-1S", "lugar": "0403", "km": "709", "desde": "2026-12-25", "que": "Huaico"}]
    hoy = {"fecha": d["datosHasta"], "valor": 21.1}
    origen["viaje"] = {"km": 992, "kmLarga": 1619, "antes": {"fecha": "2026-02-04", "valor": 14.49}, "hoy": hoy, "pct": {"via": 63, "diesel": 46, "juntos": 138, "extra": 29},
                       "centimos": {"via": [2.9, 10.6], "diesel": [2.1, 7.7], "juntos": [6.4, 23.0]}}
    return route.fulfill(json=d)


def en_frase(dia, otro=None):
    """«29 de diciembre», o solo «8» si el mes es el de la fecha de al lado."""
    meses = "enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split()
    return f"{dia.day}" if otro and (dia.year, dia.month) == (otro.year, otro.month) else f"{dia.day} de {meses[dia.month - 1]}"


def un_canal(doc):
    """Un canal de ejemplo con 22 días casi sin agua, medido hasta el día antes de ese documento."""
    fuente, hoy = {"institucion": "Fuente de ejemplo", "url": "https://ejemplo.pe"}, _su_dia(doc) - timedelta(days=1)
    corte, llovio = hoy - timedelta(days=21), hoy - timedelta(days=1)
    return {"id": "ejemplo", "alimento": "limon", "evidencia": "cuenta", "firma": "Ejemplo", "unidad": "m³/s", "hoy": {"valor": 1.9, "fecha": f"{hoy}"}, "bajo": {"de": 5, "desde": f"{corte}", "dias": 22},
            "normal": {"desde": 9.2, "hasta": 17.1, "anos": 10, "dentro": 8}, "usuales": [[f"{hoy - timedelta(days=7 * k)}", 9.2, 17.1] for k in range(4, -1, -1)], "vence": f"{hoy + timedelta(days=7)}", "causa": None, "fuente": fuente,
            "serie": [[f"{hoy - timedelta(days=k)}", 20 if k > 21 else 1.9] for k in range(34, -1, -1)], "lluvia": {"desde": f"{corte}", "hasta": f"{corte + timedelta(days=20)}", "mm": 390, "fuente": fuente},
            "frases": {"lleva": f"El canal llevó 1,9 m³/s el {en_frase(hoy)}, y menos de 5 desde el {en_frase(corte, hoy)}. En estas semanas, en 8 de los 10 años anteriores, llevó de 9 a 17.",
                       "riega": f"De él riega un valle, donde del {en_frase(corte, llovio)} al {en_frase(llovio)} llovieron cerca de 390 mm. El otro valle riega de otra represa."}}


def rama_con_lluvia(route):
    """El mismo documento con los años de lluvia de ejemplo. El de la copia puede no traerlos."""
    d = la_copia()
    nada, fuente = [None] * 12, {"institucion": "Fuente de ejemplo", "url": "https://ejemplo.pe"}
    anio = lambda ano, mm: {"ano": ano, "lluvia": [2, 5, mm, 0, 0, 0, *[0] * 8], "semanas": [mm], "cosecha": [20] * 7 + [12, 10, 15, 18, 20], "usual": [20] * 12}  # noqa: E731
    ahora = {"ano": 2027, "lluvia": [200, 390, *nada], "semanas": [], "suma": 0, "completa": False, "cosecha": nada, "usual": [20] * 12, "hasta": d["datosHasta"], "apuesta": None}
    d["repeticiones"] = [{
        "id": "limon-lluvia", "alimento": "limon", "evidencia": "asociacion", "firma": "Ejemplo", "hecha": "2027-01-01", "lugar": "2006", "nombre": "Sullana", "zona": "Piura", "umbral": 400, "desde": 2007,
        "frase": "Cuando de enero a abril llueven 400 mm o más en Sullana, la cosecha de limón de agosto y setiembre suele ser menor. Pasó las cuatro veces desde 2007: 2008, 2012, 2017 y 2023.",
        "mesesDeLluvia": [1, 4], "anos": [anio(2008, 500), anio(2012, 600), anio(2017, 800), anio(2023, 450)], "secos": {"anos": 16, "semanas": [300] * 18}, "ahora": ahora,
        "fuenteLluvia": fuente, "fuenteCosecha": fuente}]
    d["riego"] = [un_canal(d)]
    return route.fulfill(json=d)


def rama_con_alza(route):
    """El mismo documento con un alza de golpe de ejemplo, el día antes del último precio del limón. El de la copia casi siempre viene sin ninguna."""
    d = la_copia()
    ultimo = date.fromisoformat(next(n for n in d["nodos"] if n["id"] == "precio-limon")["reciente"]["fecha"])
    d["avisos"] = [{
        "id": "alza-limon", "clase": "alza", "alimento": "limon", "nodo": "precio-limon", "evidencia": "cuenta", "firma": "Ejemplo",
        "frase": "En otras 31 verduras, una semana después de un alza de golpe el precio había bajado 10 % o más en 5 de cada 10 casos, y había subido 10 % o más en 2. En una semana cualquiera, había bajado en 2 y había subido en 2.",
        "salto": {"fecha": f"{ultimo - timedelta(days=1)}", "veces": 3.7}, "ahora": {"fecha": f"{ultimo}", "veces": 3.7}, "desde": f"{ultimo}", "hasta": f"{ultimo + timedelta(days=7)}",
        "despues": {"baja": [5, 4, 6], "sube": [2, 1, 3]}, "cualquiera": {"baja": 2, "sube": 2},
        "cuenta": {"casos": 142, "verduras": 31, "desde": "2019-01-01", "hasta": "2025-10-31", "hecha": "2027-01-01"}}]
    return route.fulfill(json=d)


def _mes(dia, n):
    """«2027-04»: ``n`` meses después del de ``dia``."""
    k = dia.year * 12 + dia.month - 1 + n
    return f"{k // 12}-{k % 12 + 1:02d}"


def _siembra(lugar, limite, hasta, n, parte):
    """Una que todavía no pasa por sus noches. Con 2 °C sobre el límite, a 4, 7 y 13 % por grado."""
    empieza = hasta + timedelta(days=1 + 7 * (14 + 4 * n))
    nada, pierde = {"pct": 0, "menos": 0, "mas": 0, "alMenos": False}, {"pct": -14, "menos": -8, "mas": -26, "alMenos": False}
    return {"lugar": lugar["lugar"], "nombre": lugar["nombre"], "parte": parte, "siembra": _mes(empieza, -1), "cosecha": _mes(empieza, 4), "desde": f"{empieza}", "hasta": f"{empieza + timedelta(days=34)}",
            "usual": limite - 1, "da": [{"valor": limite + g, "sobre": g, **p} for g, p in ((-1, nada), (0, nada), (2, pierde))]}


def _junta(c):
    """Las dos siembras de una provincia pierden lo mismo: juntas, también."""
    return {"lugar": c["lugar"], "nombre": c["nombre"], "parte": 2 * c["parte"], "da": [{k: x[k] for k in ("pct", "menos", "mas", "alMenos")} for x in c["da"]]}


def _con_tres(l):
    """``casos`` de un límite: dos siembras por provincia si se sabe cuánto se pierde; si no, tres meses, ninguno de verano."""
    hasta, comun = date.fromisoformat(l["hasta"]), {"nombres": ["usual", "1998", "1983"], "evidencia": "cuenta", "firma": "Ejemplo", "fuente": l["fuente"]}
    if l["pierde"] is None:
        meses = [m for m in (_mes(hasta, n) for n in range(1, 13)) if m[5:] >= "04"][:3]
        suyo = {"valores": [{"mes": m, "da": [l["limite"] - 2, l["limite"] + 1.5, l["limite"] + 3]} for m in meses], "pasa": [[], meses, meses]}
        return {**comun, "meses": [{"lugar": x["lugar"], "nombre": x["nombre"], **suyo} for x in l["lugares"]]}
    todas = [_siembra(x, l["limite"], hasta, n, 20) for x in l["lugares"] for n in (0, 1)]
    return {**comun, "cosechas": todas, "juntas": [_junta(c) for c in todas[::2]]}


def rama_con_casos(route):
    """El mismo documento con los tres calores de los próximos meses, de ejemplo, en la papa y el tomate."""
    d = la_copia()
    for l in d["limites"]:
        if l["alimento"] in ("papa", "tomate") and l["lugares"]:
            l["casos"] = _con_tres(l)
    return route.fulfill(json=d)


def rama_de_alimentos(route):
    """``/data/alimentos/*.json`` como lo da ``functions/_lib/alimentos-datos.js`` cuando la rama responde: el servidor de estas pruebas no corre
    funciones. Solo los archivos que esa función sirve, y cada uno con el formato que ella exige; otro nombre es un 404."""
    nombre = route.request.url.split("?")[0].rsplit("/", 1)[1]
    sirve = dict(re.findall(r"'(\w+\.json)': '([^']+)'", (ROOT / "functions/_lib/alimentos-archivos.js").read_text(encoding="utf-8")))
    if nombre not in sirve:
        return route.fulfill(status=404, body="No existe")
    copia, hora = ROOT / "public/assets/tablero/alimentos" / nombre, f"{AHORA:%Y-%m-%dT%H:%M:%SZ}"
    doc = {"schema": "tablero-alimentos-estado/1", "revisado": hora, "cada": 15, "fuentes": [
        {"id": "siea", "nombre": "MIDAGRI, SIEA", "publica": "una vez al día", "revisado": hora, "leido": hora, "marca": "x", "hasta": "2027-01-03", "falla": None}]}
    if nombre != "estado.json":  # el único que no tiene copia en el sitio
        doc = json.loads(copia.read_text(encoding="utf-8"))
    assert doc["schema"] == sirve[nombre], nombre
    return route.fulfill(json=doc)


@pytest.fixture
def abre(browser, sitio):  # noqa: F811
    """abre(ruta, …) → (página, api, fallas de la página: consola, CSP, pedidos que no llegan)."""
    contextos = []

    def _abre(ruta, sesion=False, ids=tuple(MODULOS), ancho=1366, alto=768, rama=False):
        ctx = browser.new_context(viewport={"width": ancho, "height": alto}, locale="es-PE")
        contextos.append(ctx)
        page, api, fallas = ctx.new_page(), Api(EJEMPLOS, sesion), []
        page.on("pageerror", lambda e: fallas.append(str(e)))
        page.on("console", lambda m: fallas.append(m.text) if m.type == "error" and "/me" not in m.location["url"] else None)
        page.on("response", lambda r: fallas.append(f"{r.status} {r.url}") if r.status >= 400 and "/me" not in r.url else None)
        page.clock.install(time=_su_hora(la_copia()) if "cadenas" in ruta else AHORA)
        page.route("**/api/tablero/**", api.atiende)
        page.route("**/tablero/*/*.json", documentos_publicos)
        page.route("**/data/feed.json", lambda r: r.fulfill(json={"avisos": []}))  # «Alimentos» pregunta por las vías cerradas
        if rama:
            page.route("**/data/alimentos/*.json", rama_de_alimentos)
            page.route("**/data/cadenas/*.json", rama if callable(rama) else rama_de_cadenas)
            page.route("**/tablero/cadenas/documento.js", lambda r: r.fulfill(content_type="text/javascript", body="export const revisa = (d) => d;") if rama in SIN_REGLAS else r.fallback())
        if ids is not None:
            lineas = [f"{{ id: '{i}', nombre: 'Prueba {i}', carga: () => import('./publico/{i}.js') }}" for i in ids]
            page.route("**/tablero/subpestanas.js", lambda r: r.fulfill(content_type="text/javascript", body=f"export const SUBPESTANAS = [{','.join(lineas)}];"))
            page.route("**/tablero/publico/*.js", _sirve)
        page.goto(f"{sitio}/tablero/{ruta}")
        return page, api, fallas

    yield _abre
    for ctx in contextos:
        ctx.close()


def _sirve(route):
    cuerpo = MODULOS.get(route.request.url.rsplit("/", 1)[1][:-3])
    route.fulfill(content_type="text/javascript", body=cuerpo) if cuerpo else route.fulfill(status=404, body="")


CAJA = ".tb-publica"


@pytest.mark.browser
def test_del_ingreso_a_lo_publico_y_de_vuelta_sin_cuenta(abre):
    page, api, _ = abre("")
    page.fill("#usuario", "ana")
    page.get_by_role("link", name="Ver los datos públicos").click()
    page.locator(CAJA, has_text="Tema: todos").wait_for()
    assert page.locator("h1:visible").all_inner_texts() == ["Prueba buena"]
    assert page.locator("#ingreso").is_hidden() and page.locator("#pantallas").inner_html() == ""
    page.get_by_role("link", name="Pantallas (con cuenta)").click()
    page.locator("#ingreso").wait_for()
    assert (page.input_value("#usuario"), page.locator("#publica").is_hidden()) == ("ana", True)
    assert set(api.pedidos) == {"me"}


@pytest.mark.browser
def test_la_consulta_de_cada_minuto_no_borra_lo_que_la_persona_escribio(abre):
    page, api, _ = abre("", sesion=True)
    page.get_by_role("link", name="Datos públicos").click()
    page.fill(f"{CAJA} #q", "Piura")
    antes = api.pedidos.count("estado")
    for _ in range(2):
        with page.expect_response("**/api/tablero/estado"):
            page.clock.run_for(61_000)
    assert api.pedidos.count("estado") == antes + 2
    assert page.input_value(f"{CAJA} #q") == "Piura"
    page.evaluate("location.hash = '#/publico/buena/agua'")
    page.locator(CAJA, has_text="Tema: agua").wait_for()
    page.evaluate("location.hash = '#/'")
    page.locator(".tb-hoja:visible").wait_for()
    assert page.locator("#publica").inner_html() == ""


@pytest.mark.browser
@pytest.mark.parametrize("cual, dice", [
    ("ausente", "no cargó su módulo"), ("sintaxis", "no cargó su módulo"), ("dibujo", "falló al dibujarse: columna que falta"),
    ("contrato", "no exporta «montar(caja, { resto, anota })»"),
])
def test_una_subpestana_rota_dice_cual_y_por_que_y_las_pantallas_siguen(abre, cual, dice):
    page, _, fallas = abre(f"#/publico/{cual}", sesion=True, ids=("buena", cual))
    aviso = page.locator("#publica .tb-avisos", has_text="No se pudo abrir")
    aviso.wait_for()
    assert f"«Prueba {cual}»" in aviso.inner_text() and dice in aviso.inner_text()
    assert page.locator(CAJA).inner_html() == ""
    assert any(f"subpestaña «{cual}»" in f for f in fallas)
    page.get_by_role("link", name="Prueba buena").click()
    page.locator(CAJA, has_text="Tema: todos").wait_for()
    page.get_by_role("link", name="Pantallas (con cuenta)").click()
    page.locator(".tb-hoja:visible").wait_for()


@pytest.mark.browser
def test_una_direccion_que_no_existe_lo_dice_y_ofrece_las_que_hay(abre):
    page, _, _ = abre("#/publico/nada")
    assert "No existe la subpestaña «nada»" in page.locator("#publica .tb-avisos").inner_text()
    assert page.locator("#publica nav a").count() == len(MODULOS) + 1


@pytest.mark.browser
def test_la_que_tarda_lo_dice_y_si_se_cambia_de_pestana_no_pisa_a_la_nueva(abre):
    page, _, _ = abre("#/publico/lenta")
    aviso = page.locator("#publica .tb-avisos")
    aviso.get_by_text("Cargando").wait_for()
    page.wait_for_load_state("networkidle")
    page.clock.run_for(16_000)
    aviso.get_by_text("sigue cargando después de 15 segundos").wait_for()
    page.get_by_role("link", name="Prueba buena").click()
    page.fill(f"{CAJA} #q", "Piura")
    page.clock.run_for(60_000)
    page.wait_for_load_state("networkidle")
    assert (page.input_value(f"{CAJA} #q"), aviso.inner_text()) == ("Piura", "")


@pytest.mark.browser
def test_sin_subpestanas_no_se_ofrece_nada(abre):
    page, _, _ = abre("#/publico", ids=())
    page.locator("#ingreso").wait_for()
    assert page.locator("a[href='#/publico']:visible").count() == 0


def revisa(abre, id_, **opciones) -> list[str]:
    """Todo lo que una subpestaña pública incumple, sin cuenta y en un teléfono."""
    page, api, fallas = abre(f"#/publico/{id_}", ancho=390, alto=844, **opciones)
    page.clock.resume()
    page.wait_for_load_state("networkidle")
    malo = list(fallas)
    if len(page.locator(CAJA).inner_text().strip()) < 10:
        malo.append(f"no muestra nada: {page.locator('#publica .tb-avisos').inner_text()}")
    if set(api.pedidos) - SIN_CUENTA:
        malo.append(f"pide a la API con cuenta: {sorted(set(api.pedidos) - SIN_CUENTA)}")
    if page.evaluate("document.documentElement.scrollWidth") > 390:
        malo.append("se desborda a lo ancho en un teléfono")
    page.evaluate(_axe())
    return malo + page.evaluate(AXE, ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])


def _axe() -> str:
    return (Path(importlib.util.find_spec("axe_playwright_python").origin).parent / "axe.min.js").read_text(encoding="utf-8")


@pytest.mark.browser
@pytest.mark.parametrize("cual, reparo", [
    ("buena", None), ("estilo-en-linea", "Content Security Policy"), ("interno", "pide a la API con cuenta"), ("ruta-relativa", "404 "),
    ("vacia", "no muestra nada"), ("ancha", "se desborda"),
])
def test_la_vara_deja_pasar_la_buena_y_detecta_cada_incumplimiento(abre, cual, reparo):
    malo = revisa(abre, cual)
    assert malo == [] if reparo is None else any(reparo in m for m in malo), malo


@pytest.mark.browser
def test_la_otra_vista_de_la_ruta_de_los_alimentos_cumple_la_misma_vara(abre):
    assert revisa(abre, "cadenas/limon/puesto", ids=None, rama=True) == []


@pytest.mark.browser
@pytest.mark.parametrize("alimento, dice", [("papa", "la hectárea rendiría de 16 a 52"), ("tomate", "28 °C de promedio en Barranca")])
def test_la_vista_de_la_chacra_cumple_la_misma_vara(abre, alimento, dice):
    assert revisa(abre, f"cadenas/{alimento}/chacra", ids=None, rama=rama_con_limites) == []
    page, _, _ = abre(f"#/publico/cadenas/{alimento}/chacra", ids=None, rama=rama_con_limites)
    page.locator(".cha-filas").wait_for()
    assert dice in page.locator(".cad-dice").inner_text().replace("\u00a0", " ")


@pytest.mark.browser
def test_la_vista_del_viaje_cumple_la_misma_vara(abre):
    """Dos causas que juntas suman más: las dos llaves se abren y se cierran con el teclado, y la pantalla lo dice."""
    assert revisa(abre, "cadenas/cebolla/viaje", ids=None, rama=rama_con_viaje) == []
    page, _, _ = abre("#/publico/cadenas/cebolla/viaje", ids=None, rama=rama_con_viaje)
    page.locator(".via-maquina").wait_for()
    lee = lambda: page.locator(".cad-dice").inner_text().replace("\u00a0", " ")  # noqa: E731
    assert "138 % más que el 4 feb" in lee()
    page.locator("button[data-llave=diesel]").focus()
    page.keyboard.press("Enter")
    assert "63 % más en diésel: por el camino largo" in lee()
    assert page.locator("button[data-llave=diesel]").get_attribute("aria-pressed") == "false"
    page.evaluate("location.hash = '#/publico/cadenas'")
    page.get_by_role("button", name="Todo el camino", pressed=True).wait_for()
    page.get_by_role("button", name="En el camino", exact=True).click()
    assert "un camión de Arequipa a Lima" in lee() and "#/publico/cadenas/cebolla/viaje" in page.url  # nadie escogió alimento: el que más pesa


@pytest.mark.browser
def test_la_lluvia_y_el_limon_cumplen_la_misma_vara(abre):
    """Los cuatro años, uno debajo del otro: se abre desde «En la chacra», y de la lluvia se pasa al calor si el limón también lo trae."""
    assert revisa(abre, "cadenas/limon/lluvia", ids=None, rama=rama_con_lluvia) == []
    page, _, _ = abre("#/publico/cadenas/limon", ids=None, rama=rama_con_lluvia)
    page.get_by_role("button", name="En la chacra").click()
    page.locator(".llu-maquina").wait_for()
    assert "pasó las cuatro veces desde 2007" in page.locator(".llu-panel .cad-dice").inner_text().replace("\u00a0", " ")
    assert page.locator(".llu-dibujo").count() == 5
    dice = page.locator(".can-panel").inner_text().replace("\u00a0", " ")
    assert page.locator(".can-panel a").evaluate_all("(l) => l.map((a) => a.href)") == ["https://ejemplo.pe/"]
    assert "El canal llevó 1,9 m³/s" in dice and "riega de otra represa" in dice  # las dos frases, siempre juntas


@pytest.mark.browser
def test_el_alza_de_golpe_se_abre_desde_el_precio(abre):
    """Del precio que subió, a lo que pasó en otras verduras: en un teléfono queda a la vista y con el foco, que está al final de la página."""
    assert revisa(abre, "cadenas/limon/puesto", ids=None, rama=rama_con_alza) == []
    page, _, _ = abre("#/publico/cadenas/limon", ids=None, rama=rama_con_alza, ancho=390, alto=844)
    page.get_by_role("button", name="Qué pasó con otras verduras").click()
    page.locator(".alz").wait_for()
    assert page.evaluate("document.activeElement.className") == "alz"
    caja = page.locator(".alz").bounding_box()
    assert caja["y"] >= 0
    assert caja["y"] + caja["height"] < 845  # el navegador la sube en píxeles enteros


def rama_con_suele(route):
    """El documento de hoy, con hasta dónde es ordinario cada precio si no lo trae: sin eso «Todo el camino» no se ofrece."""
    d = la_copia()
    for n in d["nodos"]:
        if n["grupo"] in ("precio", "consumo"):
            n["suele"] = n.get("suele") or [0.7, 1.6]
    route.fulfill(status=200, content_type="application/json", body=json.dumps(d))


@pytest.mark.browser
def test_todo_el_camino_abre_la_ruta(abre):
    """La pantalla que abre: los cinco tubos y las semanas."""
    assert revisa(abre, "cadenas", ids=None, rama=rama_con_suele) == []
    page, _, _ = abre("#/publico/cadenas", ids=None, rama=rama_con_suele)
    page.locator(".tod-filas").wait_for()
    assert page.locator(".tod-fila[role=group]").count() == 5
    assert page.locator(".tod-e").count() == 25
    barra = page.get_by_role("slider", name="Semana")
    barra.evaluate("(x) => { x.value = 2; x.dispatchEvent(new Event('input', { bubbles: true })); }")
    assert "Semana al" in page.locator(".cad-semana").inner_text()
    page.locator("[data-pico]").last.click()
    assert barra.input_value() == page.locator("[data-pico]").last.get_attribute("data-pico")  # la perilla sigue al botón aunque ya la hayan arrastrado


@pytest.mark.browser
def test_con_cualquier_cuanto_texto_cada_rotulo_sigue_sobre_su_columna(abre):
    """Con «Esencial» se va una línea de la cabeza, y los rótulos se corrían: «Cuánto cuesta el kilo» quedaba sobre lo que llegó."""
    page, _, _ = abre("#/publico/cadenas", ids=None, rama=rama_con_suele)
    page.locator(".tod-filas").wait_for()
    corridos = """() => ['tod-llega', 'tod-cuesta'].map((c) => {
      const [cabeza, fila] = ['.tod-cabeza', '[role=group].tod-fila'].map((f) => document.querySelector(`${f} .${c}`).getBoundingClientRect());
      return Math.abs(cabeza.left - fila.left) + Math.abs(cabeza.width - fila.width);
    })"""
    control = page.locator("#publica").get_by_role("slider", name="Cuánto texto")
    for nivel in ("1", "2", "3", "4"):
        control.evaluate("(x, v) => { x.value = v; x.dispatchEvent(new Event('input', { bubbles: true })); x.dispatchEvent(new Event('change', { bubbles: true })); }", nivel)
        page.locator(f"html[data-texto='{nivel}']" if nivel != "3" else "html:not([data-texto='2'])").wait_for(state="attached")
        assert max(page.evaluate(corridos)) < 1, nivel
        assert all(x.is_visible() for x in page.locator(".tod-dia").all()), "la fecha de cada columna se ve siempre"


@pytest.mark.browser
def test_cada_estacion_de_todo_el_camino_lleva_a_su_detalle(abre):
    """Su dirección es la de la subpestaña, sin nada más."""
    page, _, _ = abre("#/publico/cadenas", ids=None, rama=rama_con_suele)
    page.locator('[data-estacion="papa:puesto"]').click()
    page.locator(".pue-panel, .cad-panel").first.wait_for()
    assert page.evaluate("location.hash") == "#/publico/cadenas/papa/puesto"
    page.get_by_role("button", name="Todo el camino").click()
    page.locator('[data-estacion="papa:mayor"]').click()
    assert page.evaluate("location.hash") == "#/publico/cadenas/papa"  # el precio al por mayor está en «De dónde llega»
    page.get_by_role("button", name="Todo el camino").click()
    assert page.evaluate("location.hash") == "#/publico/cadenas"
    page.locator('[data-estacion="limon:llego"]').click()
    assert page.evaluate("location.hash") == "#/publico/cadenas/limon"


@pytest.mark.browser
def test_todo_el_camino_no_corta_ninguna_frase(abre):
    """«viene de provincias que tuvieron calor…» salió cortada, y la prueba de las frases no lo ve."""
    page, _, _ = abre("#/publico/cadenas", ids=None, rama=rama_con_suele)
    page.locator(".tod-filas").wait_for()
    assert page.evaluate("[...document.querySelectorAll('.tod-e small')].filter((x) => x.scrollWidth > Math.max(x.clientWidth, x.offsetWidth)).map((x) => x.textContent)") == []


@pytest.mark.browser
def test_en_todo_el_camino_lo_que_sigue_a_una_cifra_va_con_minuscula(abre):
    """El Tablero pone con mayúscula lo que empieza un renglón, y salía «18 % menos Que lo usual»."""
    page, _, _ = abre("#/publico/cadenas", ids=None, rama=rama_con_suele)
    page.locator(".tod-filas").wait_for()
    assert page.evaluate("[...document.querySelectorAll('.tod-e small')].filter((x) => getComputedStyle(x, '::first-letter').textTransform !== 'none').map((x) => x.textContent)") == []


@pytest.mark.browser
def test_con_poco_texto_la_clave_no_pierde_un_color(abre):
    page, _, _ = abre("#/publico/cadenas", ids=None, rama=rama_con_suele)
    page.locator(".tod-filas").wait_for()
    colores = "[...document.querySelectorAll('.cad-clave i')].filter((x) => x.getClientRects().length).length"
    antes = page.evaluate(colores)
    page.evaluate("document.documentElement.dataset.texto = '1'")
    assert (antes, page.evaluate(colores)) == (7, 7)


def rama_con_sustitutos(route):
    """El documento de hoy con lo que va en lugar de la papa: casi siempre viene sin eso. Son las cifras del 27 de diciembre de 2026, con las fechas del documento."""
    d, x = la_copia(), json.loads((ROOT / "python/tests/fixtures/cadenas/sustitutos-papa.json").read_text(encoding="utf-8"))
    hasta = date.fromisoformat(d["datosHasta"])
    x.update(desde=(hasta - timedelta(days=27)).isoformat(), hasta=d["datosHasta"])
    for c in d["caminos"]:  # el reporte de vías, del día del reloj de la prueba: si no, ya venció y no avisa de ninguna
        c["fecha"] = f"{_su_dia(d)}"
    for c in x["comidas"]:
        c["ultimo"]["fecha"] = d["datosHasta"]
    route.fulfill(status=200, content_type="application/json", body=json.dumps({**d, "sustitutos": [x]}))


@pytest.mark.browser
def test_en_lugar_de_la_papa_se_abre_desde_de_donde_llega(abre):
    assert revisa(abre, "cadenas/papa/sustitutos", ids=None, rama=rama_con_sustitutos) == []
    page, _, _ = abre("#/publico/cadenas/papa", ids=None, rama=rama_con_sustitutos)
    page.get_by_role("button", name="En lugar de la papa").wait_for()
    antes, cortada = str(page.locator("[data-alimento]").all_text_contents()), "Con una vía cortada"
    page.get_by_role("button", name="En lugar de la papa").click()
    assert page.evaluate("location.hash") == "#/publico/cadenas/papa/sustitutos"
    assert page.locator(".cad-respuesta strong").all_inner_texts() == ["cerca de la tercera parte", "no alcanzan"]
    assert page.get_by_role("button", name="De dónde llega").get_attribute("aria-pressed") == "true"
    assert cortada in antes and cortada not in str(page.locator("[data-alimento]").all_text_contents())  # el triángulo es de las vías, y aquí no hay ninguna
    page.get_by_role("button", name="Limón").click()
    assert page.evaluate("location.hash") == "#/publico/cadenas/limon"  # de ese no hay, y no queda la dirección de una vista que no existe
    assert page.get_by_role("button", name="En lugar de").count() == 0


def rama_con_basicos(route):
    """El documento de hoy con lo básico de cuatro departamentos, que solo trae la semana del sello. Las cifras son de ejemplo; las fechas, las de ese día."""
    d = la_copia()
    hoy = (datetime.fromisoformat(d["generado"].replace("Z", "+00:00")) - timedelta(hours=5)).date()
    lunes = hoy - timedelta(days=hoy.weekday())
    dias = {"desde": lunes.isoformat(), "hasta": (lunes + timedelta(days=27)).isoformat(), "vale": (lunes + timedelta(days=8)).isoformat()}
    cambio = {"p05": -12.0, "p10": -10.0, "p25": -4.0, "p50": 1.0, "p75": 5.0, "p90": 9.0, "p95": 12.0}
    acierto = {"origenes": 150, "cobertura80": 80.0, "anchoMayor": 40, "mejora": 9.9, "li95": 5.8, "contra": "ultimo+propio"}
    ya = {"desde": (lunes - timedelta(days=28)).isoformat(), "hasta": (lunes - timedelta(days=1)).isoformat()}
    base = {"modelo": "arboles+propio", "clase": "modelo", **dias, "acierto": acierto}
    dicen = [{"departamento": c, "nombre": n, **base, "cambio": cambio, "publicable": True, "firma": "Ejemplo", "yaCambio": {**ya, "pct": p, "usual": [-3.0, 4.0]}} for c, n, p in (("15", "Lima", 6.1), ("07", "Callao", 2.0), ("09", "Huancavelica", 14.3))]
    callan = [{"departamento": "10", "nombre": "Huánuco", **base, "cambio": None, "publicable": False, "motivo": "su último precio es del 2026-12-18"},
              {"departamento": "20", "nombre": "Piura", **base, "cambio": {**cambio, "p10": -22.0, "p05": -30.0, "p90": 21.0, "p95": 30.0}, "publicable": False, "firma": "Ejemplo", "motivo": "su rango mide 43 puntos, y de más de 40 casi no hubo casos con que probarlo", "yaCambio": {**ya, "pct": 3.0, "usual": [-3.0, 4.0]}}]
    route.fulfill(json={**d, "basicos": [*dicen, *callan]})


@pytest.mark.browser
def test_comer_lo_basico_se_escoge_en_la_lista_y_en_el_mapa(abre):
    assert revisa(abre, "cadenas/basico", ids=None, rama=rama_con_basicos) == []
    page, _, _ = abre("#/publico/cadenas", ids=None, rama=rama_con_basicos)
    page.get_by_role("button", name="Comer lo básico").click()
    assert page.evaluate("location.hash") == "#/publico/cadenas/basico/15"
    assert page.locator(".cad-respuesta strong").all_inner_texts() == ["14\u00a0% más", "en los mercados de Huancavelica", "6\u00a0% más en los de Lima"]
    page.locator(".bas-fila", has_text="Huánuco").click()
    assert page.locator(".bas-suyo").inner_text().split("\n")[0] == "Huánuco" and "Su último precio es del 18 dic." in page.locator(".bas-suyo").inner_text()
    page.locator('.bas-pais [data-depto="07"]').dispatch_event("click")
    assert page.locator(".bas-suyo h3").inner_text() == "Callao" and page.evaluate("location.hash") == "#/publico/cadenas/basico/07"
    assert page.locator('.bas-fila[aria-pressed="true"]').inner_text().split("\n")[0] == "Callao"


#: Cuántos renglones traen dos letreros uno encima del otro, y cuánto se sale la página por el costado.
ENCIMADOS = """() => {
  const choca = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  const filas = [...document.querySelectorAll('.bas-fila')].filter((f) => { const c = [...f.querySelectorAll('b, i')].map((x) => x.getBoundingClientRect()); return c.some((a, k) => c.slice(k + 1).some((b) => choca(a, b))); });
  const tubo = document.querySelector('.bas-tubo'), fin = tubo.getBoundingClientRect().right + 1, cabe = (x) => { const r = document.createRange(); r.selectNodeContents(x); return r.getBoundingClientRect().right <= fin; };
  return [filas.length, document.documentElement.scrollWidth - innerWidth, [...tubo.querySelectorAll('tspan')].filter((x) => !cabe(x)).map((x) => x.textContent)];
}"""


@pytest.mark.browser
def test_lo_basico_en_un_telefono_con_la_letra_al_doble_no_encima_sus_cifras(abre):
    page, _, _ = abre("#/publico/cadenas/basico", ids=None, rama=rama_con_basicos, ancho=390, alto=844)
    page.locator(".bas-fila", has_text="Piura").click()
    assert "pronóstico" in page.locator(".bas-tubo").text_content()
    assert page.evaluate(ENCIMADOS) == [0, 0, []]
    page.evaluate("document.documentElement.style.setProperty('font-size', '200%', 'important'); dispatchEvent(new Event('resize'))")
    page.locator("[data-subpestana=cadenas][data-angosta]").wait_for()
    assert page.evaluate(ENCIMADOS) == [0, 0, []]
    assert page.locator(".bas-ya").first.evaluate("(x) => getComputedStyle(x, '::before').content").startswith('"Ya cambió"')


#: Hasta dónde llega la página, hasta dónde el precio en Lima, y si el mapa, la lista y los tubos van de costado.
DONDE_LLEGA = """() => [document.documentElement.scrollWidth, document.querySelector('.cad-lima').getBoundingClientRect().right <= innerWidth, document.querySelector('[data-subpestana=cadenas]').hasAttribute('data-ancha')]"""


@pytest.mark.browser
def test_de_donde_llega_con_la_letra_grande_o_en_una_tableta_no_deja_el_precio_fuera(abre):
    page, _, _ = abre("#/publico/cadenas/papa", ids=None)
    page.locator(".cad-tubos svg").wait_for()
    assert page.evaluate(DONDE_LLEGA) == [1366, True, True]
    for letra, de_costado in (("125%", True), ("150%", False), ("200%", False), ("100%", True)):
        page.evaluate("(x) => { document.documentElement.style.setProperty('font-size', x, 'important'); dispatchEvent(new Event('resize')); }", letra)
        page.locator("[data-subpestana=cadenas]" + ("[data-ancha]" if de_costado else ":not([data-ancha])")).wait_for()
        assert page.evaluate(DONDE_LLEGA) == [1366, True, de_costado], letra
    page.set_viewport_size({"width": 700, "height": 900})
    page.locator("[data-subpestana=cadenas]:not([data-ancha])").wait_for()
    assert page.evaluate(DONDE_LLEGA) == [700, True, False]


def con_nino() -> dict:
    """El documento de hoy con la tabla del ENFEN del 30 de diciembre de 2026, como si hubiera salido ayer, y un calendario de ejemplo: sus cifras de los alimentos son inventadas.
    Son de 2027: en enero de 2028 la vista se retira, y estas pruebas con ella."""
    d, f = la_copia(), json.loads((ROOT / "python/tests/fixtures/cadenas/nino-2027.json").read_text(encoding="utf-8"))
    hoy, (dura,) = _su_dia(d), f["duracion"]
    ayer = f"{hoy - timedelta(days=1)}"
    dura |= {"fecha": ayer, "vence": f"{hoy + timedelta(days=30)}", "proximo": f"{hoy + timedelta(days=14)}", "meses": [m for m in dura["meses"] if m["mes"] >= f"{hoy:%Y-%m}"]}
    return {**d, "duracion": [{**dura, "comunicado": {**dura["comunicado"], "fecha": ayer}}], "calendario": f["calendario"]}


def rama_con_nino(route):
    route.fulfill(json=con_nino())


SIN_REGLAS += [rama_con_nino]


# Cuántos letreros se enciman dentro de un mismo dibujo, y cuánto se sale la página a lo ancho.
LETREROS = """() => {
  const choca = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 2 && b.top < a.bottom - 2;
  const de = (svg) => [...svg.querySelectorAll('text')].filter((x) => x.getClientRects().length).map((x) => x.getBoundingClientRect());
  const malos = [...document.querySelectorAll('.dur-franja')].filter((s) => { const c = de(s); return c.some((a, k) => c.slice(k + 1).some((b) => choca(a, b))); });
  return [malos.length, document.documentElement.scrollWidth - innerWidth];
}"""


@pytest.mark.browser
def test_el_nino_en_2027_se_abre_con_lo_que_se_espera_y_otro_camino_no_lo_quita(abre):
    assert revisa(abre, "cadenas/nino", ids=None, rama=rama_con_nino) == []
    page, _, _ = abre("#/publico/cadenas", ids=None, rama=rama_con_nino)
    page.get_by_role("button", name="El Niño en 2027", exact=True).click()
    assert page.evaluate("location.hash") == "#/publico/cadenas/nino"
    espera, todo = (page.get_by_role("button", name=re.compile(x)) for x in ("^Lo que se espera", "^Todo 2027"))
    assert [x.get_attribute("aria-pressed") for x in (espera, todo)] == ["true", "false"]
    todo.click()
    page.locator(".dur-con", has_text="si durara todo 2027").first.wait_for()
    assert page.locator(".cad-respuesta").inner_text().startswith("Se espera que El Niño termine entre julio y agosto")
    page.get_by_role("button", name="Cebolla", exact=True).click()
    assert [page.locator(x).inner_text() for x in (".dur-suyo h3", ".cad-segunda strong")] + [todo.get_attribute("aria-pressed")] == ["Cebolla", "Cebolla.", "true"]
    page.get_by_role("button", name="De dónde llega").click()
    assert page.evaluate("location.hash") == "#/publico/cadenas/cebolla"


def rama_con_aceituna(route):
    """La parte de verdad, vigente el día del documento."""
    (x,) = json.loads((ROOT / "python/enso/data/cadenas/partes/aceituna.json").read_text(encoding="utf-8"))["aceituna"]
    d = con_nino()
    route.fulfill(json={**d, "aceituna": [{**x, "vence": f"{_su_dia(d) + timedelta(days=30)}"}]})


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto, antes", [(1366, 768, 1), (390, 844, 0)])
def test_el_renglon_de_la_aceituna_lleva_a_sus_cosechas(abre, ancho, alto, antes):
    page, _, _ = abre("#/publico/cadenas/nino", ids=None, rama=rama_con_aceituna, ancho=ancho, alto=alto)
    page.locator(".dur-alimentos").get_by_role("button", name="Ver esas cosechas").focus()
    suya = page.locator(".dur-aceituna h3")
    assert suya.count() == antes
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.textContent") == suya.inner_text() and suya.evaluate("(x) => { const { top, bottom } = x.getBoundingClientRect(); return top >= 0 && bottom <= innerHeight; }")


@pytest.mark.browser
def test_en_un_telefono_la_aceituna_sale_debajo_de_su_boton_y_al_irse_de_la_vista_vuelve_el_alimento(abre):
    """Bajar hasta su cuadro lo dejaba a media pantalla, debajo de la papa: «pensé que me había mandado mal»."""
    page, _, errores = abre("#/publico/cadenas/nino", ids=None, rama=rama_con_aceituna, ancho=390, alto=844)
    boton = page.locator(".dur-cuales").get_by_role("button", name="Aceituna", exact=True)
    boton.focus()
    page.keyboard.press("Enter")
    page.locator(".dur-cuales + .dur-aceituna").wait_for()
    assert [boton.get_attribute("aria-pressed"), boton.evaluate("(x) => x === document.activeElement"), page.locator(".dur-alimentos").count()] == ["true", True, 0]
    page.get_by_role("button", name=re.compile("^Todo 2027")).click()
    assert page.locator(".dur-cuales + .dur-aceituna").count() == 1
    page.get_by_role("button", name="De dónde llega", exact=True).click()
    page.get_by_role("button", name="El Niño en 2027", exact=True).click()
    page.locator(".dur-alimentos").wait_for()
    assert page.locator(".dur-cuales [aria-pressed=true]").inner_text() != "Aceituna" and errores == []


@pytest.mark.browser
def test_en_un_telefono_los_alimentos_van_antes_del_dibujo_y_cada_uno_lleva_al_suyo(abre):
    """Quien leía «de papa» antes que los otros nombres cerraba la página."""
    page, _, _ = abre("#/publico/cadenas/nino", ids=None, rama=rama_con_nino, ancho=390, alto=844)
    boton = {x: page.locator(".dur-cuales").get_by_role("button", name=x, exact=True) for x in ("Cebolla", "Limón")}
    boton["Cebolla"].wait_for()
    assert page.evaluate("document.querySelector('.dur-cuales').getBoundingClientRect().bottom <= document.querySelector('.dur-maquina').getBoundingClientRect().top")
    for nombre, dibujos in (("Cebolla", 1), ("Limón", 0)):  # el limón no tiene siembras en la cuenta: dice lo suyo, y no queda el dibujo de otro
        boton[nombre].focus()
        page.keyboard.press("Enter")
        assert page.evaluate("(n) => { const { bottom } = document.querySelector('.dur-cuales').getBoundingClientRect(), x = document.querySelector('.dur-cuales + .cad-segunda'); return x.innerText.startsWith(`${n}.`) && x.getBoundingClientRect().top - bottom < 16; }", nombre)
        assert [page.locator(".dur-suyo h3", has_text=nombre).count(), page.locator(".dur-alimentos").count(), boton[nombre].get_attribute("aria-pressed"), boton[nombre].evaluate("(x) => x === document.activeElement")] == [dibujos, dibujos, "true", True]


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto, letra", [(1366, 768, "100%"), (1366, 768, "200%"), (390, 844, "100%"), (390, 844, "200%")])
def test_el_nino_en_2027_no_encima_sus_letreros(abre, ancho, alto, letra):
    """Al doble, en un teléfono, las cifras no caben en su mes: salen del dibujo y van escritas debajo."""
    page, _, _ = abre("#/publico/cadenas/nino", ids=None, rama=rama_con_nino, ancho=ancho, alto=alto)
    page.evaluate("(x) => { document.documentElement.style.setProperty('font-size', x, 'important'); dispatchEvent(new Event('resize')); }", letra)
    page.get_by_role("button", name=re.compile("^Hasta noviembre")).click()
    page.locator(".dur-largo", has_text="si durara hasta noviembre").wait_for(state="attached")
    assert page.evaluate(LETREROS) == [0, 0]
    angosta = (ancho, letra) == (390, "200%")
    assert page.locator(".dur-letras").first.is_visible() == angosta and page.locator(".dur-cifra").first.is_visible() != angosta


def la_cadena() -> dict:
    """Una cadena del mar a la gente de cifras inventadas. Lo que se espera vence un mes después del documento. La última cifra es de las que llevan su condición al lado: es lo más largo que va en un renglón."""
    a = json.loads((ROOT / "python/tests/fixtures/cadenas/arrastre.json").read_text(encoding="utf-8"))["arrastre"][0]
    vence = {"fecha": f"{_su_dia(la_copia()) + timedelta(days=30)}", "que": "ejemplo", "exacta": False}
    cajas = [{**c, "esperado": {**c["esperado"], "vence": vence}} if "esperado" in c else c for c in a["cajas"]]
    (pobreza,) = (c for c in cajas if c["id"] == "pobreza")
    pobreza |= {"dice": "Si la pesca empieza tarde, serían 20 000 menos.", "esperado": {**pobreza["esperado"], "valor": -20000}}
    return {**a, "cajas": cajas}


def lo_que_hacen():
    """Cómo se adapta el campo, inventado: un hecho de cada lado y otro de otra vez."""
    fuente = {"quien": "Un gremio de ejemplo, Encuesta, en Un diario", "fecha": "2026-07-05", "url": "https://example.org/gremio", "cita": "x"}
    uno = {"grupo": "cuesta", "clase": "lo dice", "cifras": [], "vence": {"fecha": "2099-12-31", "que": "x"}, "fuentes": [fuente]}
    return {"id": "nino-2027", "firma": "x", "hechos": [
        {**uno, "id": "a", "grupo": "haciendo", "hace": "empresas", "caja": "agroexport", "dice": "Según su gremio, ya cosecharon."},
        {**uno, "id": "b", "hace": "agricultores", "caja": "comida", "dice": "Según su gremio, cambiar cuesta más de 70 000 soles por hectárea."},
        {"id": "c", "grupo": "otras-veces", "clase": "medido", "cifras": [], "fuentes": [fuente], "hace": "agricultores", "cuando": "1998", "dice": "En 1998 salieron 650 mil toneladas."},
    ]}


def rama_con_arrastre(route):
    route.fulfill(json={**con_nino(), "arrastre": [la_cadena()], "adaptacion": [lo_que_hacen()]})


def descompone(parte: dict):
    """La misma cadena, con una parte de otra forma."""
    def rama(route):
        route.fulfill(json={**con_nino(), "arrastre": [{**la_cadena(), **parte}]})
    return rama


rama_rota_al_leerla, rama_rota_al_dibujarla = descompone({"cajas": 3}), descompone({"cajas": [{**c, "nombre": None} for c in la_cadena()["cajas"]]})
SIN_REGLAS += [rama_con_arrastre, rama_rota_al_leerla, rama_rota_al_dibujarla]


# Qué cajas se pisan, a cuáles se les sale algo escrito, y cuánto se sale la página a lo ancho. La unidad puede ir cortada: entera está abajo, al tocar su caja.
CAJAS = """() => {
  const l = [...document.querySelectorAll('.arr-caja')], de = (x) => x.getBoundingClientRect();
  const choca = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  const pisan = l.flatMap((a, i) => l.slice(i + 1).filter((b) => choca(de(a), de(b))).map((b) => `${a.dataset.caja} y ${b.dataset.caja}`));
  const sale = (x, c) => x.width && (x.right > c.right + 1 || x.left < c.left - 1 || x.bottom > c.bottom + 1 || x.top < c.top - 1);
  const salen = l.filter((c) => [...c.querySelectorAll('strong, .arr-cifras b, .arr-si')].some((x) => sale(de(x), de(c)) || x.scrollWidth > x.clientWidth + 1 && x.clientWidth)).map((c) => c.dataset.caja);
  return [pisan, salen, Math.max(0, document.documentElement.scrollWidth - innerWidth)];
}"""


# Qué cajas, al abrirlas, llevan letras que se salen por el lado: con la letra al doble, una barra que no dejaba partir su renglón cortaba también las frases.
# Se mide el texto y no su elemento, que puede caber entero mientras lo escrito sigue de largo: así se perdía «si la pesca empieza tarde» a 320.
CORTADAS = """() => [...document.querySelectorAll('.arr-caja')].map((c) => c.dataset.caja).filter((id) => {
  document.querySelector(`[data-caja=${id}]`).click();
  const caja = document.querySelector('.arr-cerca'), borde = caja.getBoundingClientRect().right + 1;
  const letras = document.createTreeWalker(caja, NodeFilter.SHOW_TEXT), r = document.createRange();
  while (letras.nextNode()) { r.selectNodeContents(letras.currentNode); if ([...r.getClientRects()].some((x) => x.right > borde)) return true; }
  return false;
})"""


@pytest.mark.browser
def test_del_mar_a_la_gente_cumple_la_vara_y_al_tocar_una_caja_se_prende_su_camino(abre):
    assert revisa(abre, "cadenas/nino/arrastre", ids=None, rama=rama_con_arrastre) == []
    page, _, _ = abre("#/publico/cadenas/nino", ids=None, rama=rama_con_arrastre)
    page.get_by_role("button", name="Del mar a la gente", exact=True).click()
    assert page.evaluate("location.hash") == "#/publico/cadenas/nino/arrastre"
    assert page.get_by_role("button", name="El Niño en 2027", exact=True).get_attribute("aria-pressed") == "true"
    assert page.locator(".arr-caja.arr-lejos").count() == 0
    pesca = page.locator("[data-caja=pesca]")
    pesca.focus()
    page.keyboard.press("Enter")
    page.locator(".arr-caja.arr-lejos").first.wait_for()
    assert [pesca.get_attribute("aria-pressed"), page.evaluate("document.activeElement.dataset.caja"), page.locator(".arr-otras h3").inner_text().split()[0]] == ["true", "pesca", "Pesca:"]
    assert [page.locator(f"[data-caja={x}].arr-lejos").count() for x in ("caminos", "mar")] == [1, 0]
    page.get_by_role("button", name="Siembras y cosechas", exact=True).click()
    assert page.evaluate("location.hash") == "#/publico/cadenas/nino" and page.locator(".dur-panel").count() == 1


@pytest.mark.browser
def test_al_tocar_una_caja_se_marca_lo_que_le_toca_de_como_se_adapta_el_campo(abre):
    page, _, _ = abre("#/publico/cadenas/nino/arrastre", ids=None, rama=rama_con_arrastre)
    assert page.locator(".adp-suyo").count() == 0
    page.locator("[data-caja=agroexport]").click()
    assert [x.split(" Un gremio")[0] for x in page.locator(".adp-suyo").all_inner_texts()] == ["Según su gremio, ya cosecharon."]


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto, letra, queda", [(1366, 768, "100%", ".arr-echada"), (1366, 768, "160%", ":not(.arr-echada)"), (390, 844, "100%", ":not(.arr-echada)"), (320, 700, "100%", ":not(.arr-echada)"), (390, 844, "200%", ":not(.arr-echada)")])
def test_del_mar_a_la_gente_no_encima_sus_cajas(abre, ancho, alto, letra, queda):
    """Con la letra grande, la cadena se pone de pie; al doble, en un teléfono, es una lista."""
    page, _, _ = abre("#/publico/cadenas/nino/arrastre", ids=None, rama=rama_con_arrastre, ancho=ancho, alto=alto)
    page.evaluate("(x) => { document.documentElement.style.setProperty('font-size', x, 'important'); dispatchEvent(new Event('resize')); }", letra)
    lista = letra == "200%"
    page.locator(f"[data-subpestana=cadenas]{'[data-angosta]' if lista else ':not([data-angosta])'} .arr-panel{queda}").wait_for()
    assert page.evaluate(CAJAS) == [[], [], 0]
    assert page.locator(".arr-tubos").is_visible() != lista
    assert page.evaluate(CORTADAS) == []


def lo_que_volvio():
    """Cuánto tardó en volver, inventado: lo que volvió pronto y tarde, lo que seguía mal y lo que no vuelve."""
    fuente = {"quien": "Un servicio de ejemplo, en Un diario", "fecha": "2026-07-05", "url": "https://example.org/vuelve", "cita": "x"}
    uno = {"desde": "golpe", "lugar": "Perú", "fuentes": [fuente], "dice": "Bajó de 20 975 a 11 927 toneladas, y al año siguiente fueron 31 890."}
    return {"id": "otros", "firma": "x", "vence": {"fecha": "2099-12-31", "que": "x"}, "renglones": [
        {**uno, "id": "a", "que": "La pesca de algo para harina", "estado": "volvio", "meses": 12, "evento": "2023"}, {**uno, "id": "b", "que": "La pesca de algo para harina", "estado": "volvio", "meses": 48, "evento": "2014 a 2017"},
        {**uno, "id": "c", "que": "El ingreso de los hogares pobres que se inundaron", "estado": "sigue", "meses": 36, "evento": "2017", "lugar": "Norte del Perú"},
        {"id": "d", "que": "El espacio del reservorio", "estado": "no-vuelve", "evento": "1983 y 1998", "lugar": "Piura", "fuentes": [fuente], "dice": "El barro ya le quitó cerca de 60 %."}]}


def rama_con_vuelta(route):
    route.fulfill(json={**con_nino(), "arrastre": [la_cadena()], "vuelta": [lo_que_volvio()]})


SIN_REGLAS += [rama_con_vuelta]


@pytest.mark.browser
def test_cuanto_tarda_en_volver_cumple_la_vara_y_lleva_las_dos_pescas_seguidas_con_sus_anos(abre):
    """Con una sola de las dos, se leería que siempre vuelve en un año, o que siempre tarda cuatro."""
    assert revisa(abre, "cadenas/nino/vuelta", ids=None, rama=rama_con_vuelta) == []
    page, _, _ = abre("#/publico/cadenas/nino", ids=None, rama=rama_con_vuelta)
    page.get_by_role("button", name="Cuánto tarda en volver", exact=True).click()
    assert page.evaluate("location.hash") == "#/publico/cadenas/nino/vuelta"
    assert page.locator(".cad-respuesta").inner_text() == "Después de otros El Niño, lo que más rápido volvió tardó un año. La pesca de algo llegó a tardar cuatro."
    assert [x.split("\n")[:2] for x in page.locator(".vue-que").all_inner_texts()[:2]] == [["La pesca de algo para harina", "2023"], ["La pesca de algo para harina", "2014 a 2017"]]


@pytest.mark.browser
@pytest.mark.parametrize("ancho, alto, letra", [(1366, 768, "100%"), (1366, 768, "200%"), (390, 844, "100%"), (320, 700, "200%")])
def test_cuanto_tarda_en_volver_no_se_sale_ni_corta_lo_que_dice_cada_vara(abre, ancho, alto, letra):
    page, _, _ = abre("#/publico/cadenas/nino/vuelta", ids=None, rama=rama_con_vuelta, ancho=ancho, alto=alto)
    page.evaluate("(x) => { document.documentElement.style.setProperty('font-size', x, 'important'); dispatchEvent(new Event('resize')); }", letra)
    page.locator(f".vue-panel{'.vue-echada' if (ancho, letra) == (1366, '100%') else ':not(.vue-echada)'}").wait_for()
    salen = """() => [...document.querySelectorAll('.vue-vara')].filter((s) => [...s.querySelectorAll('text')].some((t) => t.getBoundingClientRect().right > s.getBoundingClientRect().right + 1)).length"""
    assert [page.evaluate(salen), page.evaluate("Math.max(0, document.documentElement.scrollWidth - innerWidth)")] == [0, 0]


@pytest.mark.browser
@pytest.mark.parametrize("rama", [rama_rota_al_leerla, rama_rota_al_dibujarla], ids=["al leerla", "al dibujarla"])
def test_una_parte_que_no_se_sabe_dibujar_se_va_sola_y_las_demas_vistas_se_abren(abre, rama):
    """La primera se rompe al leerla y la segunda recién al dibujarla: en las dos queda la otra mitad, y el resto de la ruta se abre."""
    page, _, fallas = abre("#/publico/cadenas/nino/arrastre", ids=None, rama=rama)
    page.locator(".dur-panel").wait_for()
    assert page.get_by_role("button", name="Del mar a la gente", exact=True).count() == 0
    page.get_by_role("button", name="En la chacra", exact=True).click()
    page.locator(".cha-mapa").wait_for()
    assert fallas == []


@pytest.mark.browser
def test_los_proximos_meses_cumplen_la_misma_vara(abre):
    vistas = [f"cadenas/{x}/proximos" for x in ("papa", "tomate")]
    assert {v: m for v in vistas if (m := revisa(abre, v, ids=None, rama=rama_con_casos))} == {}


@pytest.mark.browser
def test_los_proximos_meses_de_la_papa_van_con_los_dos_anos_y_ninguno_marcado(abre):
    """Los otros alimentos van con un calor a la vez, y se abren en la misma vista."""
    page, _, _ = abre("#/publico/cadenas/papa/chacra", ids=None, rama=rama_con_casos)
    page.get_by_role("button", name="Próximos meses").click()
    assert "como cada año con noches como las de El Niño de 1998, y de 8 a 26 % menos con las de El Niño de 1983" in page.locator(".cad-respuesta").inner_text().replace("\u00a0", " ")
    assert page.locator("[data-caso]").count() == 0
    assert [x.split("\n")[0] for x in page.locator(".cas-anos p").all_inner_texts()][1:] == ["Con noches como las de 1998", "Con noches como las de 1983"]
    assert page.get_by_role("button", name="En la chacra").get_attribute("aria-pressed") == "true"
    page.get_by_role("button", name="Tomate").click()
    page.get_by_role("button", name="Como en El Niño de 1998").click()
    assert "Con calor como el de 1998" in page.locator(".cad-segunda").inner_text()
    assert page.get_by_role("button", name="Próximos meses").get_attribute("aria-pressed") == "true"
    assert page.locator(".cas-calendario tbody tr").count() == 9
    assert page.evaluate("location.hash") == "#/publico/cadenas/tomate/proximos"


@pytest.mark.browser
def test_cada_subpestana_registrada_cumple_la_vara(abre):
    ids = re.findall(r"^\s*\{ id: '([^']+)'", REGISTRO.read_text(encoding="utf-8"), re.MULTILINE)
    assert {i: m for i in ids if (m := revisa(abre, i, ids=None, rama=True))} == {}
