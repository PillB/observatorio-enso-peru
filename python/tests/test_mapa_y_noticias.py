"""El mapa de alertas y la lista de Noticias, como los ve una persona.

Los datos son un día cargado hecho a mano: tres avisos reales del 24-12-2026 y otros cincuenta y tantos, con los rojos
al fondo si se ordenan por fecha, distritos con quebradas encima de un mapa ya pintado y avisos que solo existen como
capas de datos. Cada prueba mira lo que se ve (colores, textos, posiciones, foco) y lo compara con esos datos.
"""

import base64
import json
import re
import subprocess
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso import boletin as B
from enso.enlaces import of_item
from test_browser import browser, expect, site  # noqa: F401 — fixtures
from test_geo_console import JS, _need_node

FIXTURES = Path(__file__).parent / "fixtures" / "alertas-mapa"
AHORA = datetime(2026, 12, 24, 20, 0, tzinfo=timezone.utc)  # las 3 de la tarde en Lima
WFS = "https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature&outputFormat=json&CQL_FILTER=n%3D"
NIVEL = {3: "Rojo", 2: "Naranja", 1: "Amarillo", 0: "Verde"}
DEPS = [f"{i:02d}" for i in range(1, 26)]
TELEFONO, CHICO, COMPUTADORA = (390, 844), (320, 640), (1366, 768)


def iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def _aviso(n: int, rank, dep: str, horas: float, distritos=(), **k) -> dict:
    """Un aviso del SENAMHI leído de una capa de datos, vigente, emitido hace ``horas``."""
    desde = AHORA - timedelta(hours=horas)
    return {"group": "alertas", "id": f"prueba-{n}", "source": "news-senamhi-quebradas", "institution": "SENAMHI",
            "kind": "pronostico", "title": f"SENAMHI · aviso de prueba N° {n}", "text": "Texto del aviso.", "date": iso(desde),
            "url": f"{WFS}{n}", "hazards": ["huaico"], "stale": False, "archive": "archive/sources/senamhi-avisos/c8bc9d4c9de0.json",
            "geo": {"places": [{"code": dep, "level": "departamento", "name": dep, "confidence": 0.95, "method": "campo"}]},
            "severity": None if rank is None else {"rank": rank, "label": NIVEL[rank]},
            "valid": {"from": iso(desde), "until": iso(AHORA + timedelta(hours=20))},
            "detail": {"areas": [{"code": c, "name": "", "n": 3} for c in distritos]}, **k}


@pytest.fixture(scope="module")
def dia(site):  # noqa: F811
    """El feed del día. Los avisos amarillos son los más nuevos y los rojos los más viejos."""
    root = site[1]
    distritos = [c for c in json.loads((root / "assets/historico/mapa.json").read_text(encoding="utf-8"))["districts"] if len(c) == 6]
    de = lambda d: [c for c in distritos if c.startswith(d)][:60]  # noqa: E731
    items = json.loads((FIXTURES / "avisos-rojos-2026-12-24.json").read_text(encoding="utf-8"))
    del items[1]  # la copia del INDECI del primero: cómo se juntan dos copias lo mira test_alert_map.py
    n = 0
    for rank, deps in ((1, DEPS), (2, DEPS[:14]), (None, DEPS[14:18]), (3, DEPS[:8])):
        for d in deps:
            n += 1
            items.append(_aviso(n, rank, d, n / 2, de(d) if rank in (1, 2) else ()))
    # Un boletín con varios niveles, uno que empieza a medianoche y dos reportes de daños.
    items.append(_aviso(89, None, "24", 4, levelStatus={"code": "multinivel", "label": "Varios niveles, hasta rojo", "why": "cada zona tiene el suyo", "loud": False}))
    items.append(_aviso(90, 3, "22", 3, valid={"from": "2026-12-25T05:00:00Z", "until": "2026-12-26T04:59:00Z"}))
    items += [_aviso(91 + i, None, "20", 5 + i, kind="reporte", title=f"Reporte de daños {i}", url=f"https://portal.indeci.gob.pe/{i}/",
                     valid=None, institution="INDECI") for i in range(2)]
    feed = json.loads((root / "data" / "feed.json").read_text(encoding="utf-8"))
    otros = [g for g in feed["groups"] if g["id"] != "alertas"]
    grupo = {"id": "alertas", "label": "Alertas oficiales", "items": sorted(items, key=lambda i: i["date"], reverse=True),
             "sources": [{"id": "a", "name": "SENAMHI · avisos hidrológicos (GeoServer)", "url": f"{WFS}0", "ok": False},
                         {"id": "b", "name": "INDECI · COEN", "url": "https://portal.indeci.gob.pe/", "ok": True}]}
    return {**feed, "generatedAt": iso(AHORA - timedelta(minutes=30)), "groups": [grupo, *otros]}


@pytest.fixture(scope="module")
def noticias(site):  # noqa: F811
    """Notas agrupadas: la lista va por la última, y la primera de cada grupo es de otro día."""
    pub = json.loads((site[1] / "data" / "dashboard.json").read_text(encoding="utf-8"))["publicationId"]
    out = []
    for region, n in (("peru", 130), ("mundo", 25)):
        for i in range(n):
            last, first = AHORA - timedelta(hours=2 * i), AHORA - timedelta(hours=2 * i + 24 * (i % 5))
            link = {"id": f"{region}{i}", "title": f"Nota {i}", "url": f"{WFS}{i}" if i == 3 else f"https://medio.pe/{region}/{i}",
                    "outlet": "SENAMHI · avisos hidrológicos (GeoServer)" if i == 3 else "Medio", "published": iso(first), "kind": "diario"}
            out.append({"id": f"{region}{i}", "region": region, "title": "Crecida del río Rímac en Ñaña" if i == 117 else f"Noticia {region} {i}",
                        "summary": "", "first": iso(first), "last": iso(last), "relevance": "enso", "count": 1, "outlets": [link["outlet"]],
                        "kinds": ["radio" if i % 3 else "diario"], "hazards": ["lluvias"] if i % 2 else ["huaico"],
                        "departments": ["20"] if i % 4 == 0 else ["15"], "places": [], "links": [link]})
    return {"schema": "x", "publicationId": pub, "generatedAt": iso(AHORA), "days": 14, "clusters": out, "departmentNames": None}


def _responde(doc: dict):
    return lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(doc))


def _espera_que(pg, js: str, arg=None) -> None:
    """Hasta que la página lo cumpla. Mira desde fuera: ``wait_for_function`` reintenta con eval, que la CSP del sitio prohíbe."""
    fin = time.monotonic() + 15
    while not pg.evaluate(js, arg):
        assert time.monotonic() < fin, f"no se cumplió en 15 s: {js[:160]} con {arg}"
        pg.wait_for_timeout(50)


def _que_habia(pg, errores):
    """Lo que hacía falta para diagnosticar una espera vencida y no quedaba: la dirección (¿la reescribió la vista
    anterior?), lo pintado y los errores de la página (una falla al cambiar de vista se perdía tras el TimeoutError)."""
    # Primero lo que no le pide nada a la página: si quedó colgada, lo de abajo no contesta.
    print(f"dirección: {pg.url}\nerrores de la página: {errores}", flush=True)
    try:
        print(f"pintado: {pg.locator('main h1').all_inner_texts()}")
    except Exception as e:  # que no tape la falla original
        print(f"no se pudo leer lo pintado: {e}")


@contextmanager
def abre(browser, base, dia, noticias, tam=COMPUTADORA, ruta="#/noticias", version="A", vista="resumen", ahora=AHORA, espera=".amap", **ctx_kw):  # noqa: F811
    """Una visita con ese día. Al salir, la consola no puede tener errores."""
    ctx = browser.new_context(viewport={"width": tam[0], "height": tam[1]}, locale="es-PE", has_touch=tam[0] < 700, is_mobile=tam[0] < 700, **ctx_kw)
    guarda = {"enso-vista-noticias": vista, "enso-mapa-version": version, "enso-version-sitio": "A", "enso-vista-boletin": "mapa"}
    ctx.add_init_script("for (const [k, v] of Object.entries(%s)) if (!localStorage.getItem(k)) localStorage.setItem(k, "
                        "JSON.stringify({v, chosen: true, at: '2000-01-01'}));" % json.dumps(guarda))
    pg = ctx.new_page()
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    pg.route("**/data/feed.json*", _responde(dia))
    pg.route("**/data/news/clusters.json*", _responde(noticias))
    pg.clock.install(time=ahora)
    try:
        pg.goto(f"{base}{ruta}")
        pg.wait_for_selector(espera, timeout=20000)
        try:
            yield pg
        except BaseException:
            _que_habia(pg, errores)
            raise
        assert not errores, errores
    finally:
        ctx.close()


def test_las_piezas_con_node():
    archivos = [str(JS / f) for f in ("enlaces.test.mjs", "lista-y-cuadro.test.mjs")]
    r = subprocess.run([_need_node(), "--test", *archivos], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


# --- Los enlaces --------------------------------------------------------------------------------------------------

ENLACES = """() => [...document.querySelectorAll('main a[href]')].filter((a) => /service=WFS|outputFormat=json|\\.json($|[?#])/i.test(a.href))
  .map((a) => [a.textContent.trim(), a.href.slice(0, 120)])"""


def _mudos(pg) -> tuple[int, list]:
    """Cuántos enlaces a datos hay y los que no lo dicen."""
    enlaces = pg.evaluate(ENLACES)
    return len(enlaces), [e for e in enlaces if not re.search(r"datos|JSON", e[0])]


def _lista_entera(pg):
    while pg.locator("#fg-alertas-list [data-lista-mas]").is_visible():
        pg.locator("#fg-alertas-list [data-lista-mas]").click()
    pg.locator("#feeds-status summary").click()


def _dos_direcciones(dia: dict) -> dict:
    """El mismo día como lo publica la corrida de hoy: ``url``, la página; ``dataUrl``, lo que se leyó."""
    alertas, *otros = dia["groups"]
    return {**dia, "groups": [{**alertas, "items": [{**i, **of_item(i)} for i in alertas["items"]]}, *otros]}


@pytest.mark.browser
@pytest.mark.parametrize("formato", ["anterior", "nuevo"])
def test_ningun_enlace_abre_un_archivo_de_datos_sin_decirlo(site, browser, dia, noticias, formato):  # noqa: F811
    """El título de «aviso hidrológico N° 1956 (nivel rojo)» abría una respuesta de datos en Noticias, el Boletín y Mi
    zona. Vale también para una publicación anterior, que solo trae esa dirección."""
    base, _ = site
    dia = {"anterior": dia, "nuevo": _dos_direcciones(dia)}[formato]
    boletin = {**B.build(dia, {}, None, AHORA), "publicationId": noticias["publicationId"], "generatedAt": iso(AHORA)}
    con_datos = 0
    with abre(browser, base, dia, noticias, ruta="#/noticias") as pg:
        pg.route("**/data/boletin.json*", _responde(boletin))
        # Quien quiere leer el aviso tiene a dónde ir: la página de la institución, al lado del archivo.
        for ruta, listo, antes, con_pagina in (
                ("#/noticias", ".amap", _lista_entera, True), ("#/noticias?tab=peru", ".feed-item", None, False),
                ("#/noticias?vista=cuencas", ".amap-det", None, False), ("#/zona?area=20", "#zn-hoy", None, True),
                ("#/metodologia", "main table", None, False), ("#/boletin", ".bol-evs", None, True)):
            pg.goto(f"{base}{ruta}")
            pg.wait_for_selector(listo, state="attached", timeout=20000)
            (antes or (lambda _pg: None))(pg)
            pg.wait_for_timeout(300)
            n, mudos = _mudos(pg)
            con_datos += n
            assert not mudos, f"{ruta}: {len(mudos)} de {n} enlaces a datos no lo dicen: {mudos[:3]}"
            pagina = pg.locator('main a[href^="https://www.senamhi.gob.pe/"]', has_text="Página del SENAMHI")
            assert not con_pagina or pagina.count(), ruta
        for forma in ("mosaico", "ficha"):  # las otras dos formas del boletín
            pg.locator(f"[data-variant={forma}]").first.click()
            pg.wait_for_selector(f"#bol-sheet[data-form={forma}]")
            assert not _mudos(pg)[1], forma
    assert con_datos > 50, "la prueba no vio los archivos de datos: no prueba nada"


# --- La lista -----------------------------------------------------------------------------------------------------

LISTAS = """() => [...document.querySelectorAll('[data-lista]')].map((e) => ({ id: e.dataset.lista, n: e.querySelectorAll('ul.feed > li').length,
  dice: e.querySelector('[data-lista-n]').textContent, titulos: [...e.querySelectorAll('.feed-title')].map((t) => t.textContent) }))"""


def _dice(texto: str) -> tuple[int, int]:
    n, m = re.match(r"Se muestran (\d+) de (\d+) ", texto).groups()
    return int(n), int(m)


def _cuentas(pg, totales: dict):
    """Cada lista dice cuántas filas tiene de cuántas, y crea a lo más 20."""
    for x in pg.evaluate(LISTAS):
        n, m = _dice(x["dice"])
        assert n == x["n"] <= 20, x["dice"]
        assert n <= m == totales.get(x["id"], m), x["dice"]


def _titulos(dia: dict, noticias: dict) -> dict:
    return {"alertas": [i["title"] for i in dia["groups"][0]["items"]],
            "noticias": [c["title"] for c in noticias["clusters"] if c["region"] == "peru"]}


@pytest.mark.browser
@pytest.mark.parametrize("version", ["A", "B"])
@pytest.mark.parametrize("lista", ["alertas", "noticias"])
def test_la_lista_crea_solo_lo_que_muestra_y_dice_cuanto_falta(site, browser, dia, noticias, version, lista):  # noqa: F811
    """«Perú» pintaba sus 2466 noticias de una vez: 747 799 px en un teléfono y 59 826 elementos."""
    base, _ = site
    titulos = _titulos(dia, noticias)
    totales = {k: len(v) for k, v in titulos.items()}
    ruta = f"?sitio={version}#/noticias{'?tab=peru' * (lista == 'noticias')}"
    with abre(browser, base, dia, noticias, tam=TELEFONO, ruta=ruta, espera=f"[data-lista={lista}] li") as pg:
        _cuentas(pg, totales)
        assert pg.evaluate("document.querySelectorAll('*').length") < 8000
        assert pg.evaluate("document.documentElement.scrollHeight") < 40000
        mas = pg.locator(f"[data-lista={lista}] [data-lista-mas]")
        mas.focus()
        pg.keyboard.press("Enter")
        # Quien usa el teclado sigue en la primera fila nueva.
        assert pg.evaluate("[...document.activeElement.closest('ul').children].indexOf(document.activeElement.closest('li'))") == 20
        while mas.is_visible():
            mas.click()
        todo = {x["id"]: x for x in pg.evaluate(LISTAS)}[lista]
        assert _dice(todo["dice"]) == (totales[lista], totales[lista]) == (todo["n"], todo["n"])
        assert Counter(todo["titulos"]) == Counter(titulos[lista]), "ni falta una ni se repite"


def _cuenta(pg) -> tuple[int, int]:
    return _dice(pg.locator("#news-body [data-lista-n]").inner_text())


@pytest.mark.browser
def test_los_filtros_miran_la_lista_entera(site, browser, dia, noticias):  # noqa: F811
    base, _ = site
    with abre(browser, base, dia, noticias, ruta="#/noticias?tab=peru", espera=".feed-item") as pg:
        pg.locator("[data-kind=radiotv]").click()
        pg.locator("#news-dep").select_option("20")
        pg.locator("#news-haz").select_option("huaico")
        pedidas = [c for c in noticias["clusters"]
                   if (c["region"], c["kinds"], c["departments"], c["hazards"]) == ("peru", ["radio"], ["20"], ["huaico"])]
        assert len(pedidas) > 20
        assert _cuenta(pg) == (20, len(pedidas))


@pytest.mark.browser
def test_el_buscador_mira_la_lista_entera_y_no_pierde_lo_que_se_escribe(site, browser, dia, noticias):  # noqa: F811
    """La nota 117 no está entre las 20 que se ven: se encuentra igual, sin tildes ni eñes."""
    base, _ = site
    with abre(browser, base, dia, noticias, ruta="#/noticias?tab=peru", espera=".feed-item") as pg:
        assert pg.locator(".feed-item", has_text="Ñaña").count() == 0
        q = pg.locator("#news-q")
        q.press_sequentially("rimac en nana", delay=20)
        pg.clock.run_for(1000)
        expect(pg.locator("#news-body .feed-item")).to_have_count(1)
        assert _cuenta(pg) == (1, 1)
        assert (q.input_value(), pg.evaluate("document.activeElement.id")) == ("rimac en nana", "news-q")
        # Se corrige la palabra por el medio mientras la lista cambia: el cursor sigue donde estaba.
        q.press("Home")
        q.press_sequentially("RÍO ")
        pg.clock.run_for(1000)
        q.press_sequentially("RÍMAC en ÑAÑA")
        assert q.input_value() == "RÍO RÍMAC en ÑAÑArimac en nana"
        q.fill("RÍO RÍMAC en ÑAÑA")
        pg.clock.run_for(1000)
        expect(pg.locator("#news-body .feed-item")).to_have_count(1)
        q.fill("no hay nada así")
        pg.clock.run_for(1000)
        expect(pg.locator("#news-body")).to_contain_text("No hay noticias del Perú con «no hay nada así»")
        pg.reload()
        expect(pg.locator("#news-q")).to_have_value("no hay nada así", timeout=15000)


MESES = {"diciembre": 12, "noviembre": 11}


def _leida(texto: str) -> tuple:
    """«24 de diciembre de 2026 a las 3:00 p. m.», como número para comparar."""
    d, mes, a, h, mi, m = re.match(r"(\d+) de (\w+) de (\d+)\D+(\d+):(\d+)\s*([ap])", texto).groups()
    return int(a), MESES[mes], int(d), int(h) % 12 + 12 * (m == "p"), int(mi)


@pytest.mark.browser
@pytest.mark.parametrize("tab", ["peru", "mundo"])
def test_las_noticias_van_de_la_mas_nueva_a_la_mas_vieja_segun_la_fecha_que_se_lee(site, browser, dia, noticias, tab):  # noqa: F811
    """Cada tarjeta decía la fecha de su primera nota y la lista iba por la última: 27, 14, 13, 14 de diciembre."""
    base, _ = site
    with abre(browser, base, dia, noticias, ruta=f"#/noticias?tab={tab}", espera=".feed-item") as pg:
        leidas = [_leida(t) for t in pg.locator("#news-body .feed-meta time").all_inner_texts()]
        assert len(set(leidas)) == 20, leidas
        assert leidas == sorted(leidas, reverse=True)
        # Si la noticia empezó otro día, también se dice; si no, no.
        metas = pg.locator("#news-body .feed-meta").all_inner_texts()
        assert "desde el" not in metas[0], metas[0]
        assert "(desde el 23 de diciembre de 2026)" in metas[1], metas[1]


# --- El orden y lo que falta --------------------------------------------------------------------------------------

def _zonas(item: dict) -> list:
    return [z for z in (item.get("detail") or {}).get("zones", []) if z["until"] >= iso(AHORA)]


def _nivel(item: dict, dep: str = "") -> int:
    """El nivel de un aviso de este día, calculado aparte: el suyo o, por zonas, el más alto (en ``dep``)."""
    zonas = [(int(r), c) for z in _zonas(item) for r, cs in z["levels"].items() for c in cs]
    if zonas:
        return max((r for r, c in zonas if c.startswith(dep)), default=0)
    return (item["severity"] or {"rank": 0})["rank"]


COLOR = {3: "en rojo", 2: "en naranja", 1: "en amarillo", 0: "sin nivel de aviso"}


def _dice_lo_que_falta(texto: str, faltan: Counter):
    """Cada nivel que falta está con su número, y ninguno que no falte."""
    for r, color in COLOR.items():
        assert (f"{faltan[r]} {color}" in texto) == bool(faltan[r]), (texto, faltan)


@pytest.fixture(scope="module")
def vigentes(dia):
    return {i["title"]: i for i in dia["groups"][0]["items"] if i["kind"] != "reporte"}


@pytest.mark.browser
def test_la_cronologia_pone_lo_rojo_primero_y_dice_lo_que_falta(site, browser, dia, noticias, vigentes):  # noqa: F811
    """Mostraba 14 avisos por fecha: los rojos más viejos quedaban en «y 42 avisos más»."""
    base, _ = site
    todos = Counter(map(_nivel, vigentes.values()))
    with abre(browser, base, dia, noticias, version="D", espera=".tl-row") as pg:
        visto = [_nivel(vigentes[t]) for t in pg.locator(".tl-row").evaluate_all("(l) => l.map((b) => b.title)")]
        assert visto == sorted(todos.elements(), reverse=True)[:14], "los 14 de nivel más alto, en orden"
        colores = pg.locator(".tl-bar").evaluate_all("(l) => l.map((b) => /b-(\\w+)/.exec(b.className)[1])")
        assert colores == [{0: "un"}.get(r, f"r{r}") for r in visto], "el color de la barra es el nivel del aviso"
        pie = pg.locator(".tl-more").inner_text()
        assert f"Se muestran 14 de {len(vigentes)} avisos" in pie
        _dice_lo_que_falta(pie, todos - Counter(visto))
        pg.locator("[data-tl-todos]").click()
        expect(pg.locator(".tl-row")).to_have_count(len(vigentes))


@pytest.mark.browser
def test_la_lista_pone_lo_rojo_primero_y_dice_lo_que_falta(site, browser, dia, noticias, vigentes):  # noqa: F811
    base, _ = site
    todos = Counter(map(_nivel, vigentes.values()))
    with abre(browser, base, dia, noticias) as pg:
        lista = pg.locator("#fg-alertas-list")
        visto = [_nivel(vigentes[t]) for t in lista.locator(".feed-title").all_inner_texts()]  # un reporte aquí sería un error
        assert visto == sorted(todos.elements(), reverse=True)[:20]
        dice = lista.locator("[data-lista-quedan]").inner_text()
        assert dice.startswith(f"Quedan {len(vigentes) + 2 - 20}: ") and "2 reportes o avisos pasados" in dice
        _dice_lo_que_falta(dice, todos - Counter(visto))


@pytest.mark.browser
@pytest.mark.parametrize("tam", [TELEFONO, COMPUTADORA], ids=["telefono", "computadora"])
def test_una_barra_lleva_a_su_aviso(site, browser, dia, noticias, tam):  # noqa: F811
    """Tocar una barra filtraba por el primer departamento del aviso, y el aviso quedaba 6629 px más abajo."""
    base, _ = site
    with abre(browser, base, dia, noticias, tam=tam, version="D", espera=".tl-row") as pg:
        pg.locator("[data-tl-todos]").click()
        n = pg.locator(".tl-row").count()
        for i in (0, 13, n // 2, n - 1):
            barra = pg.locator(".tl-row").nth(i)
            titulo = barra.get_attribute("title")
            barra.click()
            got = pg.evaluate("""() => { const li = document.activeElement.closest('#fg-alertas-list li'), r = li.getBoundingClientRect();
              return [li.querySelector('.feed-title').textContent, r.top - document.querySelector('.site-header').getBoundingClientRect().bottom, innerHeight - r.top] }""")
            assert got[0] == titulo and 0 <= got[1] < 60 and got[2] > 200, (i, got)


# --- Los colores y las cuentas del mapa ---------------------------------------------------------------------------

# La foto se lee en una página en blanco: la del sitio no deja cargar imágenes ajenas.
PIXELES = """async ([png, puntos]) => { const img = new Image(); img.src = 'data:image/png;base64,' + png; await img.decode();
  const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const g = c.getContext('2d'); g.drawImage(img, 0, 0);
  return puntos.map((l) => l.map(([x, y]) => [...g.getImageData(Math.round(x), Math.round(y), 1, 1).data].slice(0, 3))); }"""
REJILLA = """() => [...document.querySelectorAll('.amap-svg path.dep')].map((p) => { const r = p.getBoundingClientRect(), out = [];
  for (let i = 1; i < 30; i++) for (let j = 1; j < 30; j++) { const x = r.left + r.width * i / 30, y = r.top + r.height * j / 30;
    if (document.elementsFromPoint(x, y).includes(p)) out.push([x, y]); }
  const caja = p.getBoundingClientRect();
  return { dep: p.dataset.dep, ancho: Math.min(caja.width, caja.height), nivel: /d-(\\w+)/.exec(p.getAttribute('class'))[1], rayas: Boolean(p.getAttribute('style')), nombre: p.getAttribute('aria-label'), puntos: out }; })"""
LEYENDA = """() => Object.fromEntries(['r3', 'r2', 'r1', 'un'].map((k) => [k, getComputedStyle(document.querySelector(`.amap-legend .sw-${k}`)).backgroundColor.match(/\\d+/g).slice(0, 3).map(Number)]))"""


def _cerca(a, b, tol=14) -> bool:
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _parte(px: list, color) -> float:
    return sum(_cerca(c, color) for c in px) / len(px)


def _es_de_su_color(d: dict, px: list, leyenda: dict):
    # Lo demás: su borde, los límites de provincia, los puntos de las quebradas y los rótulos.
    comun, propio = Counter(map(tuple, px)).most_common(3), _parte(px, leyenda[d["nivel"]])
    assert propio >= 0.4 and _cerca(comun[0][0], leyenda[d["nivel"]]), f"{d['nombre']}: solo el {propio:.0%} se ve con su color; lo demás: {comun}"
    ajeno = max(_parte(px, color) for nivel, color in leyenda.items() if nivel != d["nivel"])
    assert ajeno <= 0.05, f"{d['nombre']}: el {ajeno:.0%} se ve con el color de otro nivel"


@pytest.mark.browser
@pytest.mark.parametrize("version,tema", [("A", "light"), ("A", "dark"), ("C", "light"), ("D", "light")])
def test_los_colores_del_mapa_son_los_de_la_leyenda(site, browser, dia, noticias, version, tema):  # noqa: F811
    """Con las capas que vienen prendidas, el rojo se veía granate, el naranja, marrón, y el amarillo, oliva: los
    distritos con quebradas se pintaban encima con el color de su nivel oscurecido."""
    base, _ = site
    hoja = browser.new_page()
    with abre(browser, base, dia, noticias, version=version, color_scheme=tema) as pg:
        pg.locator(".amap-svg").evaluate("(e) => { document.querySelector('.site-header').style.visibility = 'hidden'; e.scrollIntoView({ block: 'center' }); }")
        expect(pg.locator(".amap-svg .amap-area")).not_to_have_count(0)
        leyenda = pg.evaluate(LEYENDA)
        # Sin el Callao ni Tumbes: miden unos pocos píxeles y casi todo es su borde y el círculo con el número.
        deps = [d for d in pg.evaluate(REJILLA) if (d["rayas"], d["ancho"] > 40, d["nivel"] in leyenda) == (False, True, True)]
        colores = hoja.evaluate(PIXELES, [base64.b64encode(pg.screenshot()).decode(), [d["puntos"] for d in deps]])
        for d, px in zip(deps, colores):
            _es_de_su_color(d, px, leyenda)
        assert {n: k >= 3 for n, k in Counter(d["nivel"] for d in deps).items()} == {"r3": True, "r2": True, "r1": True}
        # La leyenda no nombra nada que no esté dibujado, ni calla lo que sí.
        for sw, forma in ((".sw-area", ".amap-area"), (".sw-prov", ".amap-prov"), (".sw-shape", ".amap-shape")):
            assert bool(pg.locator(f".amap-legend-detail {sw}").count()) == bool(pg.locator(f".amap-svg {forma}").count()), sw
    hoja.close()


ESTADOS = {3: "nivel rojo hoy", 2: "nivel naranja hoy", 1: "nivel amarillo hoy", 0: ""}
MAPA = """() => { const lista = Object.fromEntries([...document.querySelectorAll('.amap-a11y [data-dep]')].map((b) => [b.dataset.dep, b.textContent]));
  return [...document.querySelectorAll('.amap-svg path.dep')].map((p) => ({ dep: p.dataset.dep, nombre: p.getAttribute('aria-label'), clase: /d-(\\w+)/.exec(p.getAttribute('class'))[1], lista: lista[p.dataset.dep] })); }"""
CIRCULOS = """() => [...document.querySelectorAll('.ping')].filter((p) => p.dataset.spot.length === 2).map((p) => [p.dataset.dep, /p-(\\w+)/.exec(p.getAttribute('class'))[1]])"""


def _hoy(item: dict) -> dict:
    """El aviso con solo los días de sus mapas que ya empezaron."""
    empezadas = [z for z in _zonas(item) if z["from"] <= iso(AHORA)]
    return {**item, "detail": {"zones": empezadas}}


def _en(item: dict, dep: str) -> bool:
    """Si el aviso rige hoy en el departamento: por sus zonas o, sin ellas, por el lugar que nombra."""
    codigos = [c for z in _zonas(item) for cs in z["levels"].values() for c in cs] or [p["code"] for p in item["geo"]["places"]]
    desde = (item["valid"] or {"from": ""})["from"]  # el río en curso no declara fechas
    return desde <= iso(AHORA) and dep in {c[:2] for c in codigos}


@pytest.fixture(scope="module")
def hoy(vigentes):
    """El nivel más alto que rige hoy en cada departamento."""
    rigen = [_hoy(i) for i in vigentes.values()]
    return {d: max(_nivel(i, d) for i in rigen if _en(i, d)) for d in DEPS}


def _dice_su_nivel(d: dict, nivel: int):
    assert ESTADOS[nivel] in d["nombre"], (d, nivel)
    assert d["lista"] == d["nombre"] and "sin avisos. 0" not in d["nombre"], d


@pytest.mark.browser
@pytest.mark.parametrize("version", "ABCD")
def test_cada_version_dice_lo_mismo_de_cada_departamento(site, browser, dia, noticias, hoy, version):  # noqa: F811
    """El color, el círculo, el nombre que lee un lector de pantalla y la lista: un solo nivel por departamento, el del
    aviso más alto que rige hoy ahí."""
    base, _ = site
    with abre(browser, base, dia, noticias, version=version, espera=f".amap-v{version}") as pg:
        mapa = pg.evaluate(MAPA)
        assert len(mapa) == 25
        for d in mapa:
            _dice_su_nivel(d, hoy[d["dep"]])
        colores = {d["dep"]: d["clase"] for d in mapa} if version != "B" else dict(pg.evaluate(CIRCULOS))
        assert colores
        assert colores.items() <= {d: f"r{r}" for d, r in hoy.items()}.items(), colores


@pytest.mark.browser
def test_la_cuenta_del_mapa_es_la_de_la_lista_con_cualquier_filtro(site, browser, dia, noticias):  # noqa: F811
    """Cajamarca en rojo: el mapa decía «6 vigentes y 1 próximo» sobre una lista de 4."""
    base, _ = site
    with abre(browser, base, dia, noticias) as pg:
        for ruta in [f"dep={d}&nivel={n}&fase={f}" for d in ("", "06", "24") for n in ("", "3", "1", "sin") for f in ("", "ahora", "proxima")][1:]:
            pg.evaluate("(r) => { location.hash = `#/noticias?${r}`; }", ruta)
            # El hash repinta la vista entera: se espera a que la lista sea la de este filtro.
            _espera_que(pg, "(r) => { const q = new URLSearchParams(r), s = document.querySelector('.amap [data-f=nivel][aria-pressed=true]'), t = document.querySelector('.amap [data-f=fase][aria-pressed=true]'); return document.querySelector('.amap-filtered') && s?.dataset.v === q.get('nivel') && t?.dataset.v === q.get('fase') && Boolean(document.querySelector('.dep-on')) === Boolean(q.get('dep')); }", ruta)
            mapa = [int(x) for x in re.findall(r"(\d+)", pg.locator(".amap-sum").inner_text().split(" El nivel")[0])] or [0]
            lista = int(pg.locator(".amap-filtered strong").inner_text())
            assert sum(mapa[:3]) == lista, (ruta, pg.locator(".amap-sum").inner_text(), lista)


# --- El texto grande ---------------------------------------------------------------------------------------------


@pytest.mark.browser
@pytest.mark.parametrize("ruta", ["#/noticias", "#/noticias?dep=20&vista=resumen", "#/noticias?tab=peru", "#/noticias?vista=cuencas"])
def test_con_el_texto_al_doble_nada_se_sale_de_un_telefono_chico(site, browser, dia, noticias, ruta):  # noqa: F811
    """La etiqueta «Varios niveles, hasta rojo» no partía en dos líneas: la página se movía de lado 14 px."""
    base, _ = site
    with abre(browser, base, dia, noticias, tam=CHICO, ruta=ruta, espera="#news-body li") as pg:
        while pg.locator("#fg-alertas-list [data-lista-mas]:visible").count():
            pg.locator("#fg-alertas-list [data-lista-mas]").click()
        pg.evaluate("document.documentElement.style.fontSize = '200%'")
        # Con la fuente del sistema y con una ancha, la de GitHub: solo con esa se salían 40 px y aquí no se veía.
        for fuente in ("", "DejaVu Serif"):
            pg.evaluate("f => document.querySelectorAll('main *, header *').forEach((e) => { e.style.fontFamily = f; })", fuente)
            pg.wait_for_timeout(300)
            assert pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0, fuente


# --- El teclado, el dedo y el cuadro ------------------------------------------------------------------------------

CONTROLES = """() => { const seña = (c) => (c.id ? `#${c.id}` : `#alert-map ${c.localName}${[...c.attributes].filter((a) => a.name.startsWith('data-') && a.name !== 'data-tip').map((a) => `[${a.name}="${a.value}"]`).join('')}`);
  const todos = [...document.querySelectorAll('#alert-map :is(button:not([disabled]), summary, [tabindex="0"])')].filter((c) => c.checkVisibility());
  const visto = {}; // dos de cada clase bastan: 25 departamentos hacen lo mismo
  return todos.filter((c) => { const k = `${c.className?.baseVal ?? c.className}|${Object.keys(c.dataset)}`; visto[k] = (visto[k] || 0) + 1; return visto[k] <= 2; }).map((c) => seña(c)); }"""


DONDE = """(c) => { const a = document.activeElement; return a.matches(c) ? 'mismo' : a.closest('#alert-map') ? 'mapa' : a.closest('#fg-alertas-list') ? 'lista' : a.outerHTML.slice(0, 90); }"""


ALTO = "() => Math.round(document.activeElement.getBoundingClientRect().top)"


def _pulsa(pg, paso, control, c: str):
    """Con Enter. Si el control sigue ahí, el foco sigue en él y él a la misma altura de la pantalla: un segundo toque no
    cae en otro botón. Una barra de la cronología lleva a su aviso en la lista."""
    paso.focus()
    antes = pg.evaluate(ALTO)
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(150)
    donde = pg.evaluate(DONDE, c)
    assert donde == ("mapa" if control.count() == 0 else "lista" if "data-id" in c else "mismo"), f"tras pulsar {c}: {donde}"
    if (donde, paso.count()) == ("mismo", control.count()):
        assert abs(pg.evaluate(ALTO) - antes) <= 2, f"tras pulsar {c} se movió de {antes} a {pg.evaluate(ALTO)}"


@pytest.mark.browser
@pytest.mark.parametrize("vista", ["A", "B", "C", "D", "cuencas", "distritos"])
def test_ningun_control_del_mapa_pierde_el_foco(site, browser, dia, noticias, vista):  # noqa: F811
    """Al pulsar «Por cuenca», una cuenca, «Quitar filtros» o el departamento elegido, el foco caía en <body>: quien usa
    el teclado empezaba la página otra vez. Se prueban todos los controles que haya, no una lista."""
    base, _ = site
    version, det = (vista, "resumen") if len(vista) == 1 else ("A", vista)
    listo = ".amap-svg" if det == "resumen" else f".amap-det-{det}"
    # Sin animaciones: el círculo que late en la versión B cambia de tamaño, y su altura en la pantalla, él solo.
    with abre(browser, base, dia, noticias, version=version, ruta=f"#/noticias?dep=20&vista={det}", espera=listo, reduced_motion="reduce") as pg:
        controles = pg.evaluate(CONTROLES)
        assert len(controles) >= 9, controles
        probados = 0
        for i, c in enumerate(controles):
            # Otra vez al punto de partida: se espera a que el mapa sea el nuevo y no el que se va.
            pg.evaluate("(a) => { document.querySelector('.amap').id = 'viejo'; location.hash = a; }", f"#/noticias?dep=20&vista={det}&n={i}")
            pg.wait_for_selector(f".amap:not(#viejo) {listo}")
            control = pg.locator(c).locator("visible=true")
            if control.count() == 0:
                continue
            probados += 1
            # Se pulsa y, si se abrió una ficha con su «Cerrar», también se cierra.
            for paso in (control.first, pg.locator('#alert-map .amap-sel [aria-label="Cerrar"]')):
                if paso.count():
                    _pulsa(pg, paso, control, c)
        assert probados >= 0.8 * len(controles), (probados, controles)


CUADRO = """() => { const t = document.querySelector('.amap-tip'), p = document.activeElement, a = t.getBoundingClientRect(), b = p.getBoundingClientRect();
  const cruce = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
  return { abierto: !t.hidden, dentro: a.top >= 0 && a.left >= 0 && a.bottom <= innerHeight && a.right <= innerWidth, tapa: cruce / (b.width * b.height), alto: a.height, foco: p.dataset.dep, texto: t.innerText }; }"""


DICE_NIVEL = r"(Rojo|Naranja|Amarillo) (hoy|en los próximos días)"


@pytest.mark.browser
def test_con_el_teclado_el_cuadro_no_tapa_ni_se_sale_y_escape_lo_quita(site, browser, dia, noticias):  # noqa: F811
    """El cuadro medía hasta 970 px en una ventana de 768, tapaba hasta el 42 % del departamento y Escape no lo quitaba."""
    base, _ = site
    with abre(browser, base, dia, noticias) as pg:
        for d in DEPS:
            pg.locator(".amap-svg").evaluate("(e) => e.scrollIntoView({ block: 'center' })")
            pg.keyboard.press("Tab")  # la persona viene usando el teclado
            pg.locator(f'path.dep[data-dep="{d}"]').focus()
            c = pg.evaluate(CUADRO)
            assert (c["abierto"], c["dentro"], c["tapa"] <= 0.02) == (True, True, True), (d, c)
            assert re.search(DICE_NIVEL + r"[\s\S]*Escape", c["texto"]), c["texto"]
            pg.keyboard.press("Escape")
            c = pg.evaluate(CUADRO)
            assert (c["abierto"], c["foco"]) == (False, d), "Escape lo quita y no mueve a la persona"


@pytest.mark.browser
def test_con_el_raton_el_cuadro_cabe_entero_y_dice_el_nivel_del_departamento(site, browser, dia, noticias):  # noqa: F811
    base, _ = site
    with abre(browser, base, dia, noticias) as pg:
        pg.locator(".amap-svg").evaluate("(e) => e.scrollIntoView({ block: 'center' })")
        r = pg.locator(".amap-svg").bounding_box()
        cuadros = []
        for i in range(64):
            pg.mouse.move(r["x"] + r["width"] * (i % 8 + 1) / 9, r["y"] + r["height"] * (i // 8 + 1) / 9)
            cuadros.append(pg.evaluate(CUADRO.replace("p = document.activeElement", "p = document.body")))
        abiertos = [c for c in cuadros if c["abierto"]]
        assert len(abiertos) >= 15
        assert not [c for c in abiertos if not (c["dentro"] and re.search(DICE_NIVEL, c["texto"]))]


@pytest.mark.browser
def test_bajar_con_el_dedo_sobre_el_mapa_no_abre_el_cuadro(site, browser, dia, noticias):  # noqa: F811
    base, _ = site
    with abre(browser, base, dia, noticias, tam=TELEFONO) as pg:
        pg.locator(".amap-svg").evaluate("(e) => { e.scrollIntoView({ block: 'center' }); window.abrio = 0; new MutationObserver(() => { window.abrio += !document.querySelector('.amap-tip').hidden; }).observe(document.querySelector('.amap-tip'), { attributes: true }); }")
        r = pg.locator(".amap-svg").bounding_box()
        dedo = pg.context.new_cdp_session(pg)
        for i in range(6):
            punto = {"x": r["x"] + r["width"] * 0.5 + 2 * i, "y": r["y"] + r["height"] * 0.5 - 3 * i}
            dedo.send("Input.dispatchTouchEvent", {"type": "touchMove" if i else "touchStart", "touchPoints": [punto]})
        dedo.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        assert pg.evaluate("window.abrio") == 0


@pytest.mark.browser
def test_con_el_dedo_no_se_abre_el_cuadro(site, browser, dia, noticias):  # noqa: F811
    """Tocar Puno en un teléfono abría un cuadro de 934 px en una pantalla de 844, que no se podía recorrer ni cerrar."""
    base, _ = site
    with abre(browser, base, dia, noticias, tam=TELEFONO) as pg:
        for dep in ("21", "08", "15"):
            pg.locator(".amap-svg").evaluate("(e) => e.scrollIntoView({ block: 'center' })")
            # Un punto de adentro, no del borde: ahí el navegador le da el toque al departamento de al lado.
            x, y = pg.evaluate("""(d) => { const p = document.querySelector(`path.dep[data-dep="${d}"]`), r = p.getBoundingClientRect();
              const suyo = (x, y) => document.elementFromPoint(x, y)?.closest?.('[data-dep]')?.dataset.dep === d;
              for (let i = 1; i < 20; i++) for (let j = 1; j < 20; j++) { const x = r.left + r.width * i / 20, y = r.top + r.height * j / 20;
                if ([[0, 0], [-10, 0], [10, 0], [0, -10], [0, 10]].every(([a, b]) => suyo(x + a, y + b))) return [x, y]; } }""", dep)
            pg.touchscreen.tap(x, y)
            _espera_que(pg, "(d) => location.hash.includes(`dep=${d}`)", dep)
            expect(pg.locator(".amap-tip")).to_be_hidden()
            expect(pg.locator(".amap-sel h3").first).to_be_visible()  # el detalle va abajo, en la página


# --- Llegar al mapa, y quedarse ------------------------------------------------------------------------------------

VISTO = """() => { const s = document.querySelector('.amap-svg'); if (!s) return -1; const r = s.getBoundingClientRect(), arriba = document.querySelector('.site-header').getBoundingClientRect().bottom;
  return Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, arriba)) / Math.min(r.height, innerHeight - arriba); }"""


@pytest.mark.browser
@pytest.mark.parametrize("tam", [CHICO, TELEFONO, COMPUTADORA], ids=["320", "390", "1366"])
def test_ver_el_mapa_de_alertas_lleva_al_mapa(site, browser, dia, noticias, tam):  # noqa: F811
    """El enlace de la portada abría Noticias por el comienzo: el mapa quedaba 1414 px más abajo en un teléfono."""
    base, _ = site
    with abre(browser, base, dia, noticias, tam=tam, ruta="#/", espera="#hoy-slot .notice") as pg:
        # Todos los enlaces que dicen «mapa de alertas», no solo el de la portada.
        sin = []
        for ruta, listo in (("#/", "#hoy-slot .notice"), ("#/boletin", ".bol-foot")):
            pg.goto(f"{base}{ruta}")
            pg.wait_for_selector(listo, timeout=20000)
            enlaces = pg.locator("main a", has_text=re.compile("mapa de alertas", re.I))
            assert enlaces.count(), ruta
            sin += [h for h in enlaces.evaluate_all("(l) => l.map((a) => a.getAttribute('href'))") if h != "#/noticias?ver=mapa"]
        assert not sin, sin
        pg.goto(f"{base}#/")
        pg.wait_for_selector("#hoy-slot .notice")
        pg.locator("#hoy-slot a", has_text="Ver el mapa de alertas").first.evaluate("(a) => a.click()")
        _espera_que(pg, f"() => ({VISTO})() >= 0.55")
        pg.clock.run_for(4000)
        assert pg.evaluate(VISTO) >= 0.55, "el mapa se fue de la vista mientras la página terminaba de armarse"
        assert pg.evaluate("document.activeElement.id") == "amap-h"
        # Si la persona baja, la página no la devuelve; y al volver con «Atrás» el enlace la deja otra vez en el mapa.
        pg.evaluate("location.hash = '#/boletin'")
        pg.wait_for_selector(".bol-foot")
        pg.go_back()
        _espera_que(pg, f"() => ({VISTO})() >= 0.55")
        pg.locator('.amap [data-f="nivel"][data-v="3"]').evaluate("(b) => b.click()")
        assert "ver=" not in pg.url and "nivel=3" in pg.url, "al filtrar, la dirección ya es la del filtro"


@pytest.mark.browser
def test_la_pagina_abierta_pasa_la_medianoche(site, browser, dia, noticias):  # noqa: F811
    """El aviso rojo de Tacna empieza a las 00:00: el mapa avanzaba solo y la lista de abajo seguía en «Próximo»."""
    base, _ = site
    with abre(browser, base, dia, noticias, tam=TELEFONO, ahora=datetime(2026, 12, 25, 4, 50, tzinfo=timezone.utc)) as pg:
        fila = pg.locator("#fg-alertas-list li", has=pg.get_by_text("SENAMHI · aviso de prueba N° 90", exact=True))
        expect(fila.locator(".tag-phase")).to_have_text("Próximo", timeout=15000)
        pg.locator("#fg-alertas-list [data-lista-mas]").click()
        antes = pg.locator("#fg-alertas-list .feed-item").count()
        foco = pg.evaluate("document.activeElement.closest('li').querySelector('.feed-title').textContent")
        pg.clock.fast_forward("00:16:00")
        expect(fila.locator(".tag-phase")).to_have_text("Vigente")
        assert pg.locator("#fg-alertas-list .feed-item").count() == antes, "las filas que se habían pedido siguen"
        assert pg.evaluate("document.activeElement.closest('li')?.querySelector('.feed-title').textContent") == foco


@pytest.mark.browser
def test_apagar_y_prender_las_formas_no_rompe_el_mapa(site, browser, dia, noticias):  # noqa: F811
    """Prender otra vez «Formas y puntos» daba un error y el botón quedaba sin hacer nada."""
    base, _ = site
    with abre(browser, base, dia, noticias) as pg:
        capa = pg.locator('.amap [data-layer="detalle"]')
        antes = pg.locator(".amap-svg .amap-area").count()
        assert antes
        capa.click()
        expect(pg.locator(".amap-svg .amap-area")).to_have_count(0)
        capa.dblclick()  # dos toques seguidos lo dejan como estaba
        expect(pg.locator(".amap-svg .amap-area")).to_have_count(0)
        capa.click()
        expect(pg.locator(".amap-svg .amap-area")).to_have_count(antes)


@pytest.mark.browser
def test_lo_que_la_persona_abrio_sigue_abierto_al_filtrar(site, browser, dia, noticias):  # noqa: F811
    """«Cómo leer esto» se cerraba con cada filtro, y volvía 80 ms después empujando los botones 58 px."""
    base, _ = site
    with abre(browser, base, dia, noticias, tam=TELEFONO) as pg:
        for abre_esto in (".amap .leer summary", ".amap .amap-a11y summary"):
            pg.locator(abre_esto).click()
        pg.locator('.amap [data-f="nivel"][data-v="3"]').click()
        assert pg.evaluate("[...document.querySelectorAll('.amap :is(.leer, .amap-a11y)')].map((d) => d.open)") == [True, True]


@pytest.mark.browser
@pytest.mark.parametrize("tam", [TELEFONO, COMPUTADORA], ids=["telefono", "computadora"])
def test_un_doble_toque_en_ver_mas_no_abre_una_noticia(site, browser, dia, noticias, tam):  # noqa: F811
    """Las filas nuevas entran donde estaba el botón: el segundo toque caía en el título de una y la abría."""
    base, _ = site
    with abre(browser, base, dia, noticias, tam=tam, ruta="#/noticias?tab=peru", espera="[data-lista-mas]") as pg:
        pg.evaluate("window.abiertas = 0; addEventListener('click', (e) => { window.abiertas += Boolean(e.target.closest('a')) && !e.defaultPrevented; })")
        mas = pg.locator("[data-lista-mas]")
        for pulsa in (mas.dblclick, lambda: (mas.press("Enter"), pg.keyboard.press("Enter"))):
            mas.scroll_into_view_if_needed()
            pulsa()
            assert pg.evaluate("window.abiertas") == 0
        # Pasado ese instante, el enlace vuelve a funcionar.
        pg.wait_for_timeout(600)
        assert pg.evaluate("(() => { const a = document.activeElement; a.addEventListener('click', (e) => { window.va = !e.defaultPrevented; e.preventDefault(); }); a.click(); return window.va; })()")


@pytest.mark.browser
def test_el_panel_del_departamento_nombra_sus_tres_avisos_mas_altos(site, browser, dia, noticias):  # noqa: F811
    """Un corte mal hecho dejaba fuera justo el primero, el rojo."""
    with abre(browser, site[0], dia, noticias, ruta="#/noticias?dep=08") as pg:
        filas = pg.locator(".amap-side .amap-sel > ul > li")
        expect(filas).to_have_count(3)
        expect(filas.first.locator(".lvl").first).to_have_class(re.compile(r"\blvl-r3\b"))


@pytest.mark.browser
def test_la_direccion_filtra_por_peligro_y_por_tipo_y_los_controles_lo_dicen(site, browser, dia, noticias):  # noqa: F811
    with abre(browser, site[0], dia, noticias, ruta="#/noticias?tab=peru&peligro=lluvias&tipo=radiotv", espera="#news-body .feed li") as pg:
        expect(pg.locator("#news-haz")).to_have_value("lluvias")
        expect(pg.locator("#news-dep")).to_have_count(1)
        assert pg.locator(".kind-chip[data-kind]").evaluate_all("l => l.filter((b) => b.getAttribute('aria-pressed') === 'true').map((b) => b.dataset.kind)") == ["radiotv"]
        # Las notas con lluvias son las impares y las de radio, las que no son múltiplo de 3.
        numeros = [int(n) for n in re.findall(r"Noticia peru (\d+)", pg.locator("#news-body .feed").inner_text())]
        assert numeros and all(n % 2 and n % 3 for n in numeros), numeros
    with abre(browser, site[0], dia, noticias, ruta="#/noticias?tab=mundo", espera="#news-body .feed li") as pg:
        expect(pg.locator("#news-haz")).to_have_count(1)
        expect(pg.locator("#news-dep")).to_have_count(0)


@pytest.mark.browser
def test_cada_aviso_dice_su_clase_y_cada_feed_de_donde_es(site, browser, dia, noticias):  # noqa: F811
    with abre(browser, site[0], dia, noticias, espera="#news-body .feed li") as pg:
        expect(pg.locator("#news-body .feed").first).to_contain_text("· pronóstico")
        pg.locator("#feeds-status summary").click()
        expect(pg.locator("#feeds-status tr", has_text="Gobierno Regional de Amazonas").first).to_contain_text("Amazonas ·")
        expect(pg.locator("#feeds-status tr", has_text="Gobierno Regional de Amazonas").first).not_to_contain_text("Perú ·")


@pytest.mark.browser
@pytest.mark.parametrize("ruta", ["#/noticias?dep=22", "#/noticias?tab=peru&dep=22"])
def test_al_volver_a_la_pestana_el_aviso_que_ya_empezo_deja_de_ser_proximo(site, browser, dia, noticias, ruta):  # noqa: F811
    """El aviso de prueba N° 90 empieza a medianoche: con la pestaña abierta de antes, al volver ya está en curso, sin
    esperar los cinco minutos del reloj."""
    with abre(browser, site[0], dia, noticias, ruta=ruta) as pg:
        noventa = pg.locator(".amap-side .amap-sel li", has_text="N° 90")
        expect(noventa).not_to_contain_text("vigente hasta")
        pg.clock.set_system_time(AHORA + timedelta(hours=10))
        pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(noventa).to_contain_text("vigente hasta")


@pytest.mark.browser
def test_una_lista_vacia_se_llena_cuando_el_aviso_empieza(site, browser, dia, noticias):  # noqa: F811
    """Con «Vigentes ahora» y un solo aviso, el N° 90, que empieza a medianoche: la lista se abre vacía."""
    solo = [{**g, "items": [i for i in g["items"] if "N° 90" in i["title"]]} if g["id"] == "alertas" else g for g in dia["groups"]]
    with abre(browser, site[0], {**dia, "groups": solo}, noticias, ruta="#/noticias?fase=ahora") as pg:
        fila = pg.locator('[data-lista="alertas"] li', has_text="N° 90")
        expect(fila).to_have_count(0)
        pg.clock.set_system_time(AHORA + timedelta(hours=10))
        pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(fila).to_have_count(1)


#: Monta el cuadro del mapa sobre dos formas de mentira.
CUADRO_SUELTO = """async () => {
  const { montarCuadro } = await import('./assets/js/lib/cuadro.js');
  const el = document.createElement('div');
  el.innerHTML = '<button id="f1">Uno</button><button id="f2">Dos</button><div id="tip" role="tooltip" hidden style="position:fixed;z-index:999;width:200px;overflow:hidden"></div>';
  document.body.prepend(el);
  window.cuadro = montarCuadro(el, { caja: () => el.querySelector('#tip'), forma: (t) => (t.tagName === 'BUTTON' ? t : null),
    texto: (f, corto) => (corto ? 'corto' : '<div style="height:600px">largo</div>') });
}"""


@pytest.mark.browser
def test_el_cuadro_se_quita_solo_con_escape_vuelve_despues_de_callar_y_cabe_en_la_ventana(site, browser, dia, noticias):  # noqa: F811
    with abre(browser, site[0], dia, noticias, tam=(683, 384)) as pg:
        pg.evaluate(CUADRO_SUELTO)
        tip = pg.locator("#tip")
        pg.locator("#f1").hover()
        expect(tip).to_have_text("corto")  # el largo no cabe en 384 px de alto
        pg.mouse.move(600, 300)
        pg.evaluate("window.cuadro.callado(() => document.querySelector('#f2').focus())")
        expect(tip).to_be_hidden()
        pg.keyboard.press("Shift+Tab")
        expect(tip).to_be_visible()
        pg.keyboard.press("a")
        expect(tip).to_be_visible()
        pg.keyboard.press("Escape")
        expect(tip).to_be_hidden()


#: Una lista de 30 filas, con las 20 primeras puestas.
LISTA_SUELTA = """async () => {
  const { ponerLista } = await import('./assets/js/lib/lista-larga.js');
  const { html } = await import('./assets/js/lib/dom.js');
  const el = document.createElement('div');
  document.body.append(el);
  const l = ponerLista(el, { items: [...Array(30).keys()], fila: (i) => html`<li>fila ${i}</li>`, nombre: ['fila', 'filas'], primeras: 20 });
  return [l.verHasta(20)?.textContent, l.vistas()];
}"""


@pytest.mark.browser
def test_pedir_la_primera_fila_que_no_se_ve_la_pone(site, browser, dia, noticias):  # noqa: F811
    with abre(browser, site[0], dia, noticias) as pg:
        texto, vistas = pg.evaluate(LISTA_SUELTA)
        assert texto == "fila 20" and vistas > 20, (texto, vistas)


@pytest.mark.browser
@pytest.mark.parametrize("vista, dato", [("distritos", "dist"), ("cuencas", "basin")])
def test_tocar_un_distrito_o_una_cuenca_abre_su_ficha_y_tocarlo_otra_vez_la_cierra(site, browser, dia, noticias, vista, dato):  # noqa: F811
    with abre(browser, site[0], dia, noticias, ruta=f"#/noticias?dep=20&vista={vista}", espera=f".amap-det-{vista}") as pg:
        primero = pg.locator(f"#alert-map .rank-row[data-{dato}]").first.get_attribute(f"data-{dato}")
        forma = pg.locator(f".amap-det-{vista} path[data-{dato}='{primero}']")
        ficha = pg.locator("#alert-map .amap-sel-top")
        forma.dispatch_event("click")
        expect(ficha).to_be_visible()
        forma.dispatch_event("click")
        expect(ficha).to_have_count(0)
