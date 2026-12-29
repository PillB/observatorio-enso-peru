"""Los pasos que da un usuario automático: qué puede hacer, cómo elige y cómo se repite después un paso guardado.

Un paso es un texto corto que se guarda en JSON (``["clic", clave, n]``): la misma lista de pasos se vuelve a correr
igual, que es lo que permite acortar una caminata que falló hasta los pasos que hacen falta.
"""

from __future__ import annotations

import random
import re
from typing import NamedTuple, Optional

RUTAS = ["", "boletin", "costero", "pacifico", "oceano", "mapa", "historia", "memoria", "zona", "noticias", "datos", "metodologia", "asistente"]
#: Direcciones que alguien podría recibir por WhatsApp cortadas, viejas o escritas a mano.
ENLACES = ["zona?area=20", "zona?area=150101", "zona?area=99", "zona?area=%", "memoria?area=20", "memoria?area=xx&anio=1998", "noticias?tab=peru&dep=20",
           "noticias?tab=nada&dep=99&peligro=x", "boletin?dep=20", "boletin?dep=zz", "datos?serie=nada", "no-existe", "costero?a=%E0%A4%A", "memoria?area=20&area=15"]
#: Lo que la gente escribe o pega sin querer: marcas, emojis, textos larguísimos, comillas, otro alfabeto.
TEXTOS = ["Piura", "piura ", "<img src=x onerror=alert(1)>", "'; DROP TABLE x;--", "🌧️🌊", "a" * 3000, "-1", "1e999", "٣٤٥", "Ñañaíque%00", "\\", ""]
ANCHOS = [(320, 568), (390, 844), (568, 320), (768, 1024), (1024, 600), (1366, 768), (1920, 1080)]
#: Con el sitio publicado no se toca lo que manda correo, inicia sesión o escribe datos.
PELIGRO = re.compile(r"suscrib|enviar|ingresar|salir|borrar|eliminar|guardar los cambios|publicar|darse de baja|confirmar|probar", re.I)

#: Las páginas con ingreso no son el sitio público: tienen sus propias pruebas.
CON_CUENTA = re.compile(r"^(/|\./)?(tablero|admin)/")

#: Peso de cada clase de paso. Un usuario sobre todo toca; el resto son las cosas que rompen páginas.
PESOS = {"clic": 60, "clic-tecla": 6, "doble": 3, "atras": 6, "adelante": 2, "recarga": 3, "enlace": 5, "ruta": 6, "carrera": 4, "ventana": 4, "tecla": 4, "tema": 1}


class Paso(NamedTuple):
    tipo: str
    a: object = ""
    b: object = 0

    def lista(self) -> list:
        return [self.tipo, self.a, self.b]


def externo(c: dict, base: str) -> bool:
    return bool(re.match(r"^(https?:|mailto:|tel:|blob:)", c["href"])) and not c["href"].startswith(base)


def tocable(c: dict, base: str, en_vivo: bool) -> bool:
    """Lo que esta ronda puede tocar: nunca un sitio ajeno ni un archivo por subir; en vivo, tampoco lo que escribe."""
    if externo(c, base) or c["tipo"] == "file" or CON_CUENTA.search(c["href"]):
        return False
    return not (en_vivo and (PELIGRO.search(c["texto"]) or c["tipo"] in ("email", "password", "submit")))


def elegir(azar: random.Random, controles: list[dict], visto: dict[str, int]) -> Optional[Paso]:
    """Un control al azar, con más peso para los que menos se han tocado (exploración por novedad)."""
    if not controles:
        return None
    pesos = [1.0 / (1 + visto.get(c["k"], 0)) ** 1.5 for c in controles]
    c = azar.choices(controles, pesos)[0]
    return Paso("clic", c["k"], c["n"])


def _enlace(azar: random.Random) -> Paso:
    return Paso("enlace", azar.choice(ENLACES))


def _carrera(azar: random.Random) -> Paso:
    """Dos pestañas casi a la vez: la segunda llega cuando la primera todavía está cargando."""
    return Paso("carrera", azar.choice(RUTAS), azar.choice(RUTAS))


SIN_CONTROL = {
    "atras": lambda azar: Paso("atras"), "adelante": lambda azar: Paso("adelante"), "recarga": lambda azar: Paso("recarga"),
    "enlace": _enlace, "ruta": lambda azar: Paso("ruta", azar.choice(RUTAS)), "carrera": _carrera,
    "ventana": lambda azar: Paso("ventana", *azar.choice(ANCHOS)), "tecla": lambda azar: Paso("tecla", azar.choice(["Escape", "Tab", "ArrowRight", "ArrowDown", "Home", "End", "Enter"]), azar.randint(1, 6)),
    "tema": lambda azar: Paso("tema", azar.choice(["dark", "light"])),
}


def siguiente(azar: random.Random, controles: list[dict], visto: dict[str, int], solo_clics: bool = False) -> Paso:
    tipo = "clic" if solo_clics else azar.choices(list(PESOS), list(PESOS.values()))[0]
    if tipo in SIN_CONTROL:
        return SIN_CONTROL[tipo](azar)
    p = elegir(azar, controles, visto)
    if p is None:
        return Paso("ruta", azar.choice(RUTAS))
    return _con_valor(azar, p._replace(tipo=tipo), controles, solo_clics)


def _con_valor(azar: random.Random, p: Paso, controles: list[dict], solo_clics: bool) -> Paso:
    """Un campo de texto se escribe y una lista se elige: el valor queda en el paso para poder repetirlo."""
    c = next(x for x in controles if (x["k"], x["n"]) == (p.a, p.b))
    if c["tag"] == "select":
        return Paso("elige", [p.a, p.b], azar.randint(0, 40))
    if c["tag"] in ("input", "textarea") and c["tipo"] in ("text", "search", "number", "email", "date", "month", "textarea", "password", ""):
        return Paso("escribe", [p.a, p.b], "Piura" if solo_clics else azar.choice(TEXTOS))
    return p


# --- Hacer un paso ------------------------------------------------------------------------------------------------

class Destruida(Exception):
    """La página se fue a otra dirección mientras se hacía el paso (tocar «Recargar la página»)."""


class NoSePudo(Exception):
    """El control del paso ya no está: no es una falla del sitio (pasa al acortar una caminata)."""


def _apunta(page, k: str, n: int):
    r = page.evaluate("([k, n]) => window.__ronda.apunta(k, n)", [k, n])
    if r is None:
        raise NoSePudo(k)
    return page.locator("[data-ronda]").first, r


def _clic(page, p: Paso) -> dict:
    loc, r = _apunta(page, p.a, p.b)
    if r["tapa"]:
        return r
    if p.tipo == "clic-tecla":
        loc.focus(timeout=2000)
        page.keyboard.press("Enter")
        return r
    x, y = r["punto"]
    if page.evaluate("navigator.maxTouchPoints > 0") and p.tipo == "clic":
        page.touchscreen.tap(x, y)
    else:
        page.mouse.click(x, y, click_count=2 if p.tipo == "doble" else 1)
    return r


def _elige(page, p: Paso) -> dict:
    loc, r = _apunta(page, *p.a)
    if not r["tapa"]:
        valores = loc.evaluate("s => [...s.options].map((o) => o.value)")
        loc.select_option(index=p.b % max(1, len(valores)), timeout=2000)
    return {**r, "campo": True}


def _escribe(page, p: Paso) -> dict:
    loc, r = _apunta(page, *p.a)
    if not r["tapa"]:
        try:
            loc.fill(str(p.b), timeout=2000)
        except Exception as e:  # noqa: BLE001 — un campo de número o fecha rechaza texto: el navegador, no el sitio
            if "Cannot type text" not in str(e) and "Malformed value" not in str(e):
                raise
        loc.press("Enter", timeout=2000)
    return {**r, "campo": True}


def _ruta(page, a: object) -> None:
    page.evaluate("(h) => { location.hash = h; }", f"#/{a}")


def _carrera_ya(page, p: Paso) -> None:
    page.evaluate("([a, b]) => { location.hash = `#/${a}`; setTimeout(() => { location.hash = `#/${b}`; }, 30); }", [p.a, p.b])
    page.wait_for_timeout(60)


def _teclas(page, p: Paso) -> None:
    for _ in range(int(p.b) or 1):
        page.keyboard.press(str(p.a))


def _historia(page, delta: int) -> None:
    """Atrás o adelante, sin salirse del sitio: la primera página de la pestaña es la vacía."""
    (page.go_back if delta < 0 else page.go_forward)(wait_until="commit", timeout=5000)
    if page.url.startswith("about:"):
        page.go_forward(wait_until="commit", timeout=5000)


HACER = {
    "clic": _clic, "clic-tecla": _clic, "doble": _clic, "elige": _elige, "escribe": _escribe,
    "atras": lambda page, p: _historia(page, -1), "adelante": lambda page, p: _historia(page, 1),
    "recarga": lambda page, p: page.reload(wait_until="domcontentloaded"),
    "enlace": lambda page, p: _ruta(page, p.a), "ruta": lambda page, p: _ruta(page, p.a), "carrera": _carrera_ya,
    "ventana": lambda page, p: page.set_viewport_size({"width": int(p.a), "height": int(p.b)}), "tecla": _teclas,
    "tema": lambda page, p: page.emulate_media(color_scheme=str(p.a)),
}


def hacer(page, p: Paso) -> dict:
    """Da el paso. Devuelve lo que dijo la página del control (``tapa``, ``actual``), o ``{}``."""
    try:
        return HACER[p.tipo](page, p) or {}
    except NoSePudo:
        raise
    except Exception as e:
        if "context was destroyed" in str(e):
            raise Destruida(str(p)) from e
        raise


def en_palabras(p: Paso) -> str:
    """El paso para una persona: «tocar «Reproducir» (botón, en #map-card)»."""
    if p.tipo == "repaso":
        return f"repaso «{p.a}»" + (f" ({p.b})" if p.b else "")
    if p.tipo in ("elige", "escribe"):
        que = f"escribir «{str(p.b)[:30]}» en" if p.tipo == "escribe" else f"elegir la opción {p.b} de"
        return f"{que} {_control(p.a[0])}"
    if p.tipo in ("clic", "clic-tecla", "doble"):
        return {"clic": "tocar", "clic-tecla": "con el teclado, Enter en", "doble": "doble toque en"}[p.tipo] + " " + _control(str(p.a))
    fijos = {"conexion": "vuelve la conexión" if p.a else "se va la conexión", "atras": "volver atrás", "adelante": "ir adelante", "recarga": "recargar", "enlace": f"abrir el enlace #/{p.a}", "ruta": f"ir a la pestaña #/{p.a}",
             "carrera": f"ir a #/{p.a} y, antes de que cargue, a #/{p.b}", "ventana": f"cambiar la ventana a {p.a}×{p.b}", "tecla": f"tecla {p.a} ({p.b} veces)", "tema": f"poner el sistema en tema {p.a}"}
    return fijos[p.tipo]


def _control(k: str) -> str:
    tag, ident, nombre, destino, lugar = (k.split("|") + [""] * 5)[:5]
    donde = f", en #{lugar}" if lugar else ""
    return f"«{nombre or ident or destino}» ({tag}{'#' + ident if ident else ''}{donde})"
