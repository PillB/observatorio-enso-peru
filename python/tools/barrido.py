"""Barrido del sitio con un navegador: toca cada control de cada pestaña y dice cuál falla.

Para cada pestaña, versión del sitio (A, B) y pantalla (escritorio, teléfono), abre la página, marca los controles
visibles (enlaces internos, botones, resúmenes plegables, listas, campos) y los toca uno por uno. Un control
**falla** si al tocarlo hay un error de JavaScript, si no se puede tocar (otro elemento lo tapa aun centrado en la
pantalla), o si no hace nada: ni cambia la página, ni la ruta, ni el foco, ni abre un diálogo, una pestaña o una
descarga. También cuenta las peticiones que fallan (4xx, 5xx, cortadas) y los objetivos de menos de 24 × 24 px en
el teléfono (WCAG 2.2, 2.5.8; los que van dentro de una frase están exentos).

No toca lo que manda correo, inicia sesión o escribe datos (``PELIGRO``), ni los enlaces externos (los lista). Con
el sitio publicado no se mide a sí mismo: marca «No participar en la medición» en el navegador del barrido y corta
los avisos a ``/api/ab/e`` y ``/api/uso/e`` (así no ensucia los experimentos A/B, que ya son en su mayoría tráfico del
equipo: ver ``tools.ab_report``).

    python -m tools.barrido --base https://enso-peru.pages.dev/            # todo: ~1 h en serie
    python -m tools.barrido --base http://127.0.0.1:8000/ --rutas zona,boletin --pantallas telefono --json out.json

Salida: 0 sin fallas · 1 hubo fallas (se listan) · 2 no se pudo hacer el barrido (sitio caído, sin navegador).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field

RUTAS = ["", "boletin", "costero", "pacifico", "oceano", "mapa", "historia", "memoria", "zona", "noticias", "datos", "metodologia", "asistente"]
PANTALLAS = {"escritorio": {"viewport": {"width": 1366, "height": 900}}, "telefono": {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}}
#: Lo que nunca se toca: manda correo, inicia sesión, escribe o borra datos.
PELIGRO = re.compile(r"suscrib|enviar|ingresar|salir|borrar|eliminar|guardar los cambios|publicar|darse de baja|probar", re.I)
MEDICION = re.compile(r"/api/(ab/e|uso/e)\b")
#: «¿Hay sesión?», lo primero que pregunta /tablero/ al seguir su enlace. Sin cuenta, el 401 es la respuesta correcta y el
#: navegador lo anota como error. El barrido la da él mismo (una copia sin servidor diría 404) y no la cuenta.
SESION = re.compile(r"/api/tablero/me$")

INIT = """
try { localStorage.setItem('enso-medicion-no', '1'); localStorage.removeItem('enso-tour'); } catch {}  // el tutorial
// que se abrió con «Cómo se usa esta pestaña» volvería solo en cada recarga y dejaría la página detrás de él
window.__mut = 0; window.__errs = []; window.__impreso = 0;
// Imprimir abre el diálogo del sistema (sin rastro en la página, y en algunos navegadores sin navegador visible): se
// cuenta en vez de abrirlo.
window.print = () => { window.__impreso += 1; };
addEventListener('error', (e) => window.__errs.push(String(e.message)));
addEventListener('unhandledrejection', (e) => window.__errs.push('promesa: ' + String(e.reason && e.reason.message || e.reason)));
new MutationObserver((l) => { window.__mut += l.length; }).observe(document, { subtree: true, childList: true, attributes: true, characterData: true });
"""

#: Marca los controles visibles con data-barrido=<n> y devuelve su descripción.
MARCAR = """() => {
  const sel = 'a[href], button, select, input:not([type=hidden]), textarea, summary, [role=button], [role=tab], [role=switch]';
  const out = [];
  // Las marcas de una pasada anterior (en lo que se ocultó desde entonces) se borran: dos controles con el mismo número
  // harían tocar el equivocado.
  for (const el of document.querySelectorAll('[data-barrido]')) delete el.dataset.barrido;
  for (const el of document.querySelectorAll(sel)) {
    if (!el.checkVisibility() || el.closest('[inert], [aria-hidden=true]')) continue;  // [aria-hidden]: la trampa para robots del formulario
    // Lo que queda en una sección plegada de la versión B se alcanza con «Mostrar toda la sección» (que sí se toca).
    if (el.closest('.folded') && !el.matches('.fold-btn')) continue;
    const r = el.getBoundingClientRect();
    // «Saltar al contenido» vive arriba, fuera de la página; lo que solo quedó arriba de la pantalla (se bajó) sí cuenta.
    if (r.width === 0 || r.height === 0 || r.bottom + scrollY < -1 || r.right + scrollX < 0) continue;
    // Una casilla dentro de su etiqueta se toca por la etiqueta: el objetivo que se mide es la etiqueta.
    const lab = el.matches('input[type=checkbox], input[type=radio]') && el.closest('label');
    const t = lab ? lab.getBoundingClientRect() : r;
    el.dataset.barrido = String(out.length);
    out.push({ i: out.length, tag: el.tagName.toLowerCase(), type: el.type || el.getAttribute('role') || '',
      text: (el.innerText || el.value || el.getAttribute('aria-label') || el.title || '').trim().replace(/\\s+/g, ' ').slice(0, 70),
      href: el.getAttribute('href') || '', disabled: !!el.disabled, form: !!el.closest('form'),
      w: Math.round(t.width), h: Math.round(t.height), inline: !!el.closest('p'),
      // La pestaña en la que ya se está: tocarla no tiene que hacer nada.
      // (y un botón ya pulsado de un grupo de opciones, aria-pressed / aria-selected).
      actual: el.getAttribute('aria-current') === 'page' || el.getAttribute('aria-pressed') === 'true'
        || el.getAttribute('aria-selected') === 'true' || (el.hasAttribute('href') && el.href === location.href) });
  }
  return out;
}"""

#: El estado que un toque puede cambiar. El foco que queda en el propio control tocado no cuenta como efecto (todo
#: botón lo toma al pulsarlo): sí cuenta que el foco se vaya a otro lado («Saltar al contenido», abrir un panel).
ESTADO = """(i) => { const a = document.activeElement;
  return { h: location.href, m: window.__mut, p: window.__impreso, e: window.__errs.length, d: document.querySelectorAll('dialog[open]').length,
    y: Math.round(scrollY), f: !a ? '' : a.dataset.barrido === String(i) ? 'propio' : a.outerHTML.slice(0, 80) }; }"""


@dataclass
class Pagina:
    version: str
    pantalla: str
    ruta: str
    controles: int = 0
    tocados: int = 0
    fallas: list = field(default_factory=list)
    red: list = field(default_factory=list)
    consola: list = field(default_factory=list)
    pequenos: list = field(default_factory=list)
    externos: list = field(default_factory=list)
    guardado: str = ""  # el localStorage de la primera carga (JSON), que se repone en cada recarga

    def etiqueta(self) -> str:
        return f"{self.version} {self.pantalla} #/{self.ruta}"


def _externo(it: dict, base: str) -> bool:
    return bool(re.match(r"^(https?:|mailto:|tel:)", it["href"])) and not it["href"].startswith(base)


def _se_salta(it: dict) -> bool:
    """Lo peligroso, lo desactivado, los archivos y los campos de correo no se tocan."""
    if PELIGRO.search(it["text"]) or (it["form"] and it["type"] == "submit") or it["disabled"]:
        return True
    return it["tag"] == "input" and it["type"] in ("file", "email", "password")


def _tocar(page, loc, it: dict) -> str:
    """Toca un control según su tipo. Devuelve una nota (descarga, ventana nueva) o ''."""
    if it["tag"] == "select":
        valores = loc.evaluate("s => [...s.options].map(o => o.value)")
        otro = next((v for v in valores if v != loc.input_value()), None)
        if otro is not None:
            loc.select_option(otro, timeout=3000)
        return ""
    if it["tag"] in ("input", "textarea") and it["type"] in ("text", "search", "number", "textarea", ""):
        loc.fill("3" if it["type"] == "number" else "Piura", timeout=3000)
        loc.press("Enter")
        return ""
    if it["tag"] in _FORMAS:
        # Una forma de un mapa no es un rectángulo: el centro de su caja (donde hace clic el navegador) puede caer en la
        # forma vecina (la caja de Lima cae sobre el Callao). Se le manda el clic a ella.
        loc.dispatch_event("click")
        return ""
    return _clic(page, loc)


def _clic(page, loc) -> str:
    """Un clic, atento a lo que abre fuera de la página: una ventana nueva o una descarga."""
    vistos = []

    def ventana(p):
        vistos.append(("ventana", p))

    def descarga(d):
        vistos.append(("descarga", d))

    page.context.on("page", ventana)
    page.on("download", descarga)
    try:
        loc.click(timeout=4000)
        page.wait_for_timeout(300)
    finally:
        page.context.remove_listener("page", ventana)
        page.remove_listener("download", descarga)
    for tipo, obj in vistos:
        if tipo == "descarga":
            return "descarga:" + obj.suggested_filename
        url = obj.url
        obj.close()
        return "ventana:" + url
    return ""


def _tapado(loc) -> dict | None:
    """Si el control sigue tapado con el centro en la pantalla, qué lo tapa; None si estaba tapado solo por el borde."""
    return loc.evaluate("""el => { el.scrollIntoView({ block: 'center' }); const r = el.getBoundingClientRect();
        const t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        const quien = (x) => x.tagName + (x.id ? '#' + x.id : '') + '.' + [...x.classList].join('.');
        return (t === el || el.contains(t)) ? null : { por: !t ? 'nada' : t.parentElement ? quien(t) + ' en ' + quien(t.parentElement) : quien(t) }; }""")


def _probar(page, it: dict, espera: int = 350) -> dict | None:
    """Toca un control y devuelve la falla, o None."""
    loc = page.locator(f'[data-barrido="{it["i"]}"]')
    if not loc.count() or not loc.is_visible():
        return None
    # El navegador lleva el control a la pantalla antes del clic: ese desplazamiento no es efecto del control. Al centro,
    # lejos de la cabecera fija (con «lo más cerca», un control de arriba quedaba bajo ella).
    loc.evaluate("el => el.scrollIntoView({ block: 'center' })")
    antes = page.evaluate(ESTADO, it["i"])
    try:
        nota = _tocar(page, loc, it)
    except Exception as e:  # noqa: BLE001 — cualquier error del clic se informa con su mensaje
        tapado = _tapado(loc) if loc.count() else None
        if tapado is None:
            return None
        return {**it, "falla": f"no se puede tocar: {tapado['por']} ({str(e).splitlines()[0][:120]})"}
    page.wait_for_timeout(espera)
    return _efecto(page, it, antes, nota)


def _efecto(page, it: dict, antes: dict, nota: str) -> dict | None:
    """La falla que deja ver el estado de la página después del toque: un error de JavaScript, o ningún efecto."""
    despues = page.evaluate(ESTADO, it["i"])
    errores = page.evaluate(f"window.__errs.slice({antes['e']})")
    if errores:
        return {**it, "falla": "error de JavaScript: " + "; ".join(errores)[:300]}
    foco = despues["f"] not in ("propio", antes["f"])
    # Un campo (lista, casilla, texto) puede guardar un ajuste que se usa después (la velocidad del mapa se aplica al
    # pulsar «Reproducir»): su efecto no siempre se ve al cambiarlo, así que solo se juzgan botones, enlaces y plegables.
    campo = it["tag"] in ("select", "input", "textarea")
    if not nota and not foco and not campo and not it["actual"] and all(antes[k] == despues[k] for k in ("h", "m", "d", "p")) and abs(antes["y"] - despues["y"]) <= 5:
        return {**it, "falla": "no hace nada"}
    return None


#: Repone el localStorage de la primera carga. Devuelve si había cambiado.
REPONER = """(s) => { const o = JSON.parse(s), ahora = { ...localStorage };
  const igual = Object.keys(o).length === Object.keys(ahora).length && Object.keys(o).every((k) => ahora[k] === o[k]);
  if (!igual) { localStorage.clear(); for (const [k, v] of Object.entries(o)) localStorage.setItem(k, v); }
  return !igual; }"""


def _cargar(page, base: str, pag: "Pagina") -> None:
    # Primero una página vacía: si solo cambiara el «#», el navegador no recargaría y quedaría el estado del toque
    # anterior (un área elegida, un filtro, una ficha abierta).
    page.goto("about:blank")
    page.goto(f"{base}?sitio={pag.version}#/{pag.ruta}", wait_until="domcontentloaded", timeout=45000)


def _abrir(page, base: str, pag: "Pagina") -> None:
    """Abre la página como la primera vez. Lo que un toque guardó en el navegador (la vista elegida en la Memoria, un
    lugar) haría abrir otra cosa y perder la pista de los controles: se repone el localStorage de la primera carga
    (tomado ya armada la página, con las versiones de los experimentos sorteadas) y se vuelve a cargar."""
    _cargar(page, base, pag)
    _esperar(page)
    if not pag.guardado:
        pag.guardado = page.evaluate("() => JSON.stringify({ ...localStorage })")
    elif page.evaluate(REPONER, pag.guardado):
        _cargar(page, base, pag)
        _esperar(page)


def _que_termine_de_cargar(page) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:  # noqa: BLE001 — un sitio con sondeos largos nunca queda «idle»: se sigue igual
        pass


def _esperar(page) -> None:
    page.locator("main h1").first.wait_for(timeout=30000)
    _que_termine_de_cargar(page)
    # Un toque que bajó por la página (un enlace «al final») deja la posición, que el navegador repone al recargar: lo
    # que quedara arriba, fuera de la pantalla, no se marcaría.
    page.evaluate("() => scrollTo(0, 0)")
    _quieta(page)


#: Cuántos controles visibles hay (sin marcarlos).
CONTAR = """() => [...document.querySelectorAll('a[href], button, select, input, summary')].filter((e) => e.checkVisibility()).length"""


def _quieta(page, tope_ms: int = 15000) -> None:
    """Espera a que la página deje de pintar controles: la Memoria y Noticias arman sus mapas y listas después de
    cargar (el catálogo, los avisos), y marcar antes deja la mitad de los controles fuera."""
    previo, quieta = -1, 0
    for _ in range(tope_ms // 500):
        n = page.evaluate(CONTAR)
        quieta = quieta + 1 if n == previo else 0
        if quieta >= 2:
            return
        previo = n
        page.wait_for_timeout(500)


#: Formas de un mapa SVG: cada departamento también está en la tabla o la lista de al lado (excepción «equivalente» de
#: 2.5.8), y un enlace va dentro de un texto (excepción «en línea»).
_FORMAS = {"path", "circle", "g", "rect", "polygon"}
_EXENTOS = {"a"} | _FORMAS


def _pequeno(x: dict) -> bool:
    return (x["w"] < 24 or x["h"] < 24) and not x["inline"] and x["tag"] not in _EXENTOS


def _clave(x: dict) -> tuple:
    return (x["tag"], x["text"], x["href"])


def _volver_a_marcar(page, it: dict) -> dict | None:
    """Después de recargar, los números de los controles pueden correrse (lo que se pinta depende del estado): se
    busca el mismo control por su etiqueta, texto y destino. None si ya no está."""
    nuevo = next((x for x in page.evaluate(MARCAR) if _clave(x) == _clave(it)), None)
    return {**it, "i": nuevo["i"]} if nuevo else None


def _confirmar(page, pag: Pagina, base: str, it: dict, falla: dict) -> dict | None:
    """«No hace nada» se confirma en una página recién abierta y con más tiempo: con el sitio lento o el estado que
    dejó el toque anterior (un panel abierto, un filtro puesto) un control que anda puede parecer muerto."""
    if falla["falla"] != "no hace nada":
        return falla
    _abrir(page, base, pag)
    otra = _volver_a_marcar(page, it)
    return _probar(page, otra, espera=1500) if otra else None


def _recorrer(page, pag: Pagina, base: str, maximo: int) -> None:
    items = page.evaluate(MARCAR)
    pag.controles = len(items)
    if pag.pantalla == "telefono":
        pag.pequenos = sorted({f'{x["tag"]} «{x["text"]}» {x["w"]}x{x["h"]}' for x in items if _pequeno(x)})
    pag.externos = [x["href"] for x in items[:maximo] if _externo(x, base)]
    recargada = False
    for it in _a_tocar(items[:maximo], base):
        if recargada:
            it = _volver_a_marcar(page, it)
        if it:
            recargada = _uno(page, pag, base, it) or recargada


def _a_tocar(items: list[dict], base: str) -> list[dict]:
    return [x for x in items if not _externo(x, base) and not _se_salta(x)]


def _uno(page, pag: Pagina, base: str, it: dict) -> bool:
    """Toca un control, anota la falla confirmada y deja la página como estaba. Devuelve si hubo que recargarla."""
    antes = page.url
    falla = _probar(page, it)
    falla = _confirmar(page, pag, base, it, falla) if falla else None
    pag.tocados += 1
    if falla:
        pag.fallas.append(falla)
    if page.url.split("#")[0] != antes.split("#")[0]:
        _que_termine_de_cargar(page)  # el enlace llevó a otra página: sin esto se la dejaba a medio cargar y lo que falla ahí no se veía
    _cerrar_tutorial(page)
    page.evaluate(CERRAR, it["i"])
    # Los menús de navegación B son divs, no details: no dejar su capa encima del siguiente control.
    # Reabrir restaura también el foco, las marcas y el estado local, sin forzar clics a través de la capa.
    if page.locator('#nav .nav-menu:not([hidden])').count():
        _abrir(page, base, pag)
        return True
    if page.url == antes and not page.locator("dialog[open]").count() and not falla:
        return False
    page.keyboard.press("Escape")
    _abrir(page, base, pag)
    return True


#: Un plegable que el toque abrió se vuelve a cerrar: un menú que se abre encima («Más» del Boletín) taparía los
#: controles siguientes, y cada control se prueba con la página como estaba.
CERRAR = """(i) => { const s = document.querySelector(`summary[data-barrido="${i}"]`);
  if (s && s.parentElement.open) s.parentElement.open = false; }"""


def _cerrar_tutorial(page) -> None:
    """«Cómo se usa esta pestaña» abre el tutorial, que se pone encima de todo: se prueba que abre y se cierra."""
    if page.locator(".tour-pop").count() and page.locator(".tour-pop").first.is_visible():
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)


def barrer_pagina(browser, base: str, version: str, pantalla: str, ruta: str, maximo: int = 140, extra: str = "") -> Pagina:
    """Una página. ``extra``: un guion más que corre en cada carga (las pruebas lo usan para poner controles rotos)."""
    pag = Pagina(version, pantalla, ruta)
    ctx = browser.new_context(**PANTALLAS[pantalla], locale="es-PE", accept_downloads=True)
    # Solo en el sitio: la página vacía que se abre entre cargas no tiene localStorage (lo de ``extra`` fallaría ahí).
    ctx.add_init_script("if (location.protocol.startsWith('http')) {\n" + INIT + extra + "\n}")
    ctx.route(MEDICION, lambda r: r.fulfill(status=204, body=""))
    ctx.route(SESION, lambda r: r.fulfill(status=401, json={"error": "Inicie sesión."}))
    page = ctx.new_page()
    page.on("response", lambda r: r.status >= 400 and not MEDICION.search(r.url) and not SESION.search(r.url) and pag.red.append(f"{r.status} {r.url}"))
    page.on("requestfailed", lambda r: "ERR_ABORTED" not in (r.failure or "") and pag.red.append(f"cortada {r.failure} {r.url}"))
    page.on("console", lambda m: m.type == "error" and not SESION.search(m.location["url"]) and pag.consola.append(m.text[:300]))
    page.on("pageerror", lambda e: pag.consola.append(str(e)[:300]))
    try:
        _abrir(page, base, pag)
        _recorrer(page, pag, base, maximo)
    finally:
        ctx.close()
    pag.red = sorted(set(pag.red))
    pag.consola = sorted(set(pag.consola))
    return pag


def _lineas(p: Pagina) -> list[str]:
    lineas = [f"  {f['tag']} «{f['text']}»: {f['falla']}" for f in p.fallas]
    lineas += [f"  red: {x}" for x in p.red] + [f"  consola: {x}" for x in p.consola]
    return lineas + [f"  objetivo pequeño (WCAG 2.5.8): {x}" for x in p.pequenos]


def _informe(paginas: list[Pagina]) -> int:
    problemas = 0
    for p in paginas:
        lineas = _lineas(p)
        problemas += len(lineas)
        print(f"{p.etiqueta()}: {p.controles} controles, {p.tocados} tocados, {len(lineas)} problemas")
        print("\n".join(lineas)) if lineas else None
    externos = sorted({x for p in paginas for x in p.externos})
    print(f"\n{sum(p.tocados for p in paginas)} controles tocados en {len(paginas)} páginas; {len(externos)} enlaces externos sin tocar; {problemas} problemas.")
    return 1 if problemas else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", required=True, help="URL del sitio, con la barra final")
    ap.add_argument("--rutas", default=",".join(RUTAS), help="pestañas separadas por coma («» es el Resumen)")
    ap.add_argument("--versiones", default="A,B")
    ap.add_argument("--pantallas", default="escritorio,telefono")
    ap.add_argument("--maximo", type=int, default=140, help="controles por página")
    ap.add_argument("--json", help="guardar el detalle en este archivo")
    args = ap.parse_args(argv)
    base = args.base.rstrip("/") + "/"
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        print(f"ERROR: falta Playwright ({e}). pip install -r requirements-dev.txt", file=sys.stderr)
        return 2
    paginas = []
    try:
        with sync_playwright() as pw:
            exe = os.environ.get("PW_CHROMIUM")
            browser = pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch()
            for v in args.versiones.split(","):
                for s in args.pantallas.split(","):
                    paginas += [barrer_pagina(browser, base, v, s, r, args.maximo) for r in args.rutas.split(",")]
            browser.close()
    except Exception as e:  # noqa: BLE001 — sitio caído o navegador ausente: «no se pudo», nunca «sin fallas»
        print(f"ERROR: no se pudo hacer el barrido de {base}: {type(e).__name__}: {str(e).splitlines()[0]}", file=sys.stderr)
        return 2
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump([p.__dict__ for p in paginas], fh, ensure_ascii=False, indent=1)
    return _informe(paginas)


if __name__ == "__main__":
    sys.exit(main())
