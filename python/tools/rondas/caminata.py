"""Una caminata: abrir el sitio con un clima, dar pasos, y después de cada uno preguntar a los jueces.

Los jueces que miran la página están en ``pagina.js``. Aquí van los que necesitan comparar dos momentos o dos páginas:

* ``sin-efecto``: se tocó un control y no cambió nada (ni la página, ni la dirección, ni el foco).
* ``tapado``: el control está a la vista pero otra cosa recibe el toque.
* ``falla-silenciosa``: un archivo de datos no llegó y la pestaña que lo pidió no lo dice.
* ``no-cierra``: se pulsó Escape y el menú, el panel o la ventana siguen abiertos.
* ``no-carga``: se pidió una pestaña y nunca terminó de cargar.
* ``gemela``: lo que queda en la pantalla después de caminar no es lo que se ve al abrir esa misma dirección de nuevo.
  Con la red que falla una vez y vuelve, dice si el sitio se recupera sin que nadie recargue la página.
"""

from __future__ import annotations

import json
import random
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import climas, pasos
from .pasos import NoSePudo, Paso

PAGINA = (Path(__file__).parent / "pagina.js").read_text(encoding="utf-8")
PANTALLAS = {"computadora": {"viewport": {"width": 1366, "height": 768}}, "telefono": {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}}
#: Solo en el repaso: el teléfono acostado deja 320 px de alto para la cabecera, un menú abierto y la página.
ACOSTADO = {"viewport": {"width": 568, "height": 320}, "is_mobile": True, "has_touch": True}
#: La medición de uso y la pregunta «¿hay sesión?» no son parte de lo que se prueba, y en vivo no se deben ensuciar.
MEDICION = re.compile(r"/api/(ab/e|uso/e)\b")
SESION = re.compile(r"/api/tablero/me$")
PREPARA = "if (location.protocol.startsWith('http')) { try { localStorage.setItem('enso-medicion-no', '1'); } catch {} }"
DE_PAGINA = ("error-js", "texto-roto", "uno-plural", "desborde", "encimado", "vacia", "titular", "pestana", "id-repetido", "sin-nombre", "abierto-sin-verse", "icono-gigante", "duplicado")
DE_REPASO = ("contraste", "no-se-recupera", "no-entiende", "se-contradice", "olvida")
DE_CAMINATA = ("sin-efecto", "no-cierra", "tapado", "red", "falla-silenciosa", "no-carga", "gemela")
TODOS = DE_PAGINA + DE_CAMINATA + DE_REPASO


#: Lo que sigue en el detalle es una muestra: no distingue una falla de otra.
EJEMPLO = " · por ejemplo"
#: Lo mismo en doce pestañas es una falla y no doce: la cabecera es una sola.
EN_TODAS = ("no-carga", "sin-nombre", "id-repetido")


@dataclass(frozen=True)
class Plan:
    """Todo lo que hace falta para repetir una caminata: sin azar, la misma lista de pasos da la misma caminata."""

    semilla: int
    version: str = "A"
    pantalla: str = "computadora"
    clima: str = "bueno"
    inicio: str = ""

    def etiqueta(self) -> str:
        return f"versión {self.version}, {self.pantalla}, {climas.en_palabras(self.clima)}"


@dataclass
class Falla:
    juez: str
    vista: str
    detalle: str
    plan: Plan
    pasos: list
    foto: bytes = b""
    veces: str = ""

    @property
    def firma(self) -> str:
        """Dos caminatas que tropiezan con lo mismo dan la misma firma: juez, pestaña y qué, sin números."""
        vista = "" if self.juez in EN_TODAS else self.vista
        return f"{self.juez}|{vista}|{re.sub(r'[0-9]+', '#', self.detalle.split(EJEMPLO)[0])[:120]}"


@dataclass
class Resultado:
    plan: Plan
    pasos: list = field(default_factory=list)
    fallas: list = field(default_factory=list)
    tocados: Counter = field(default_factory=Counter)
    vistas: Counter = field(default_factory=Counter)
    segundos: float = 0.0


def planear(semilla: int) -> Plan:
    azar = random.Random(semilla)
    return Plan(semilla, azar.choice("AB"), azar.choice(list(PANTALLAS)), climas.elegir(azar), azar.choice(pasos.RUTAS))


class Caminata:
    def __init__(self, navegador, base: str, plan: Plan, jueces: tuple = TODOS, en_vivo: bool = False):
        self.navegador, self.base, self.plan, self.jueces, self.en_vivo = navegador, base, plan, jueces, en_vivo
        self.res = Resultado(plan)
        self.rotos: list[str] = []
        self.red: list[str] = []
        self.sin_red = False
        self.bajadas = 0
        self.paciencia = 9000
        self._vistas_firmas: set[str] = set()
        self._sanas: dict[str, set[str]] = {}

    # --- Abrir y cerrar ---------------------------------------------------------------------------------------------
    def _contexto(self, guardado: str = "", ventana: dict | None = None):
        ctx = self.navegador.new_context(**{**(PANTALLAS | {"acostado": ACOSTADO})[self.plan.pantalla], **climas.contexto(self.plan.clima), **(ventana or {})}, locale="es-PE", reduced_motion="reduce", accept_downloads=True)
        if guardado and self.plan.clima != "sin-almacen":
            ctx.add_init_script("if (location.protocol.startsWith('http') && !sessionStorage.getItem('ronda')) { sessionStorage.setItem('ronda', '1');"
                                f" for (const [k, v] of Object.entries({guardado})) localStorage.setItem(k, v); }}")
        if not guardado:
            climas.poner(ctx, self.plan.clima, self.rotos)
        ctx.add_init_script(PREPARA)
        ctx.add_init_script(PAGINA)
        ctx.route(MEDICION, lambda r: r.fulfill(status=204, body=""))
        ctx.route(SESION, lambda r: r.fulfill(status=401, json={"error": "Inicie sesión."}))
        return ctx

    def _escucha(self, page) -> None:
        page.on("response", lambda r: r.status >= 400 and self._ajena(r.url) and self.red.append(f"{r.status} {r.url.replace(self.base, '')}"))
        page.on("dialog", lambda d: d.dismiss())
        page.on("download", self._bajada)
        page.on("requestfailed", lambda r: "DISCONNECTED" in (r.failure or "") and "/data/" in r.url and self.rotos.append(r.url.split("/data/")[-1].split("?")[0]))
        page.context.on("page", lambda p: p != page and p.close())

    def _bajada(self, _d) -> None:
        self.bajadas += 1

    def _ajena(self, url: str) -> bool:
        return url.startswith(self.base) and not MEDICION.search(url) and not SESION.search(url) and not self.plan.clima.startswith("archivo") and "no-existe" not in url

    def abrir(self):
        self.ctx = self._contexto()
        self.page = self.ctx.new_page()
        self._escucha(self.page)
        self.page.goto("about:blank")
        self.page.goto(f"{self.base}?sitio={self.plan.version}#/{self.plan.inicio}", wait_until="domcontentloaded", timeout=30000)
        self._calma(tope=8000)

    def cerrar(self) -> None:
        self.ctx.close()

    # --- Esperar y mirar --------------------------------------------------------------------------------------------
    def _js(self, codigo: str, arg=None):
        """``evaluate`` que aguanta una recarga a medias: la página nueva contesta la segunda vez."""
        try:
            return self.page.evaluate(codigo, arg)
        except Exception as e:  # noqa: BLE001 — cualquier otro error sigue su camino
            if "context was destroyed" not in str(e) and "navigation" not in str(e):
                raise
            self.page.wait_for_load_state("domcontentloaded", timeout=8000)
            return self.page.evaluate(codigo, arg)

    def _calma(self, quieta: int = 180, tope: int = 2500) -> bool:
        """Hasta que la pestaña esté lista y deje de cambiar (o el tope: un mapa que se anima no para nunca)."""
        try:
            self.page.wait_for_function("(ms) => window.__ronda && window.__ronda.quieta(ms)", arg=quieta, timeout=tope, polling=60)
        except Exception as e:  # noqa: BLE001 — se juzga lo que haya
            if "Timeout" not in type(e).__name__ and "context was destroyed" not in str(e):
                raise
            return False
        return True

    def _juzga_carga(self) -> None:
        """Pasado el tope de un paso, se espera lo que esperaría una persona con paciencia antes de decir que no carga."""
        if self._js("window.__ronda.listo"):
            return
        try:
            self.page.wait_for_function("() => window.__ronda && window.__ronda.listo", timeout=self.paciencia, polling=100)
        except Exception as e:  # noqa: BLE001
            if "Timeout" not in type(e).__name__:
                raise
            self.paciencia = 500  # ya se sabe que no carga: los pasos que siguen no esperan otra vez
            if not climas.AVISA.search(self._js("document.querySelector('main').innerText")):
                self._anota("no-carga", "la pestaña no terminó de cargar y no dice por qué")

    def vista(self) -> str:
        return self.page.url.split("#/")[-1].split("?")[0] if "#/" in self.page.url else ""

    def _anota(self, juez: str, detalle: str) -> None:
        if juez not in self.jueces:
            return
        f = Falla(juez, self.vista(), detalle, self.plan, [p.lista() for p in self.res.pasos])
        if f.firma in self._vistas_firmas:
            return
        self._vistas_firmas.add(f.firma)
        f.foto = self._foto()
        self.res.fallas.append(f)

    def _foto(self) -> bytes:
        try:
            return self.page.screenshot(timeout=5000)
        except Exception:  # noqa: BLE001 — la foto ayuda a entender la falla; sin ella, la falla sigue valiendo
            return b""

    def juzgar(self) -> None:
        self._juzga_carga()
        for d in self._js("(j) => window.__ronda.juzga(j)", [j for j in DE_PAGINA if j in self.jueces]):
            self._anota(d["juez"], d["detalle"])
        for x in sorted(set(self.red)):
            self._anota("red", x)
        self.red.clear()
        self._juzga_silencio()

    def _juzga_silencio(self) -> None:
        """El archivo roto que pidió esta pestaña: la página tiene que decir que algo falta."""
        rotos, self.rotos[:] = sorted(set(self.rotos)), []
        if rotos and not self._lo_dice():
            self._anota("falla-silenciosa", f"no llegó {', '.join(rotos)} y nada en la página lo dice")

    def _lo_dice(self) -> bool:
        """Lo dice algo que no está en la misma página sana: Resumen y Costero siempre dicen «no disponible» de un dato, y
        con eso una falla de verdad no se veía nunca."""
        dicen = [x for x in self._js("window.__ronda.textos()") if climas.AVISA.search(x)]
        return bool(dicen) and bool(set(dicen) - self._sana())

    def _sana(self) -> set[str]:
        hash_ = self.page.url.partition("#")[2]
        if hash_ not in self._sanas:
            ctx = self._contexto(self.page.evaluate("() => JSON.stringify({ ...localStorage })") if self.plan.clima != "sin-almacen" else "{}")
            principal, self.page = self.page, ctx.new_page()
            try:
                self.page.goto(f"{self.base}?sitio={self.plan.version}#{hash_}", wait_until="domcontentloaded", timeout=30000)
                self._calma(600, 8000)
                self._sanas[hash_] = set(self._js("window.__ronda.textos()"))
            finally:
                self.page = principal
                ctx.close()
        return self._sanas[hash_]

    # --- Un paso ----------------------------------------------------------------------------------------------------
    def dar(self, p: Paso) -> None:
        antes = self._estado()
        self.res.pasos.append(p)
        try:
            r = pasos.hacer(self.page, p) if p.tipo != "conexion" else self.conexion(bool(p.a)) or {}
        except NoSePudo:
            self.res.pasos.pop()
            raise
        except pasos.Destruida:
            r = {}
        except Exception as e:  # noqa: BLE001 — Playwright no pudo tocarlo: se juzga abajo si algo lo tapaba
            r = {"error": str(e).splitlines()[0][:160]}
        if self._volver_al_sitio():
            return
        self._calma()
        self._efecto(p, antes, r)
        self.juzgar()
        self.res.vistas[self.vista()] += 1

    def _volver_al_sitio(self) -> bool:
        """Un archivo que se abre en la misma pestaña (un JSON, un PDF archivado) saca a la persona del sitio: se vuelve
        con «atrás», como haría ella, y el sitio tiene que estar ahí."""
        self.page.wait_for_timeout(60)
        if self._js("Boolean(window.__ronda && document.querySelector('#main'))"):
            return False
        self.ctx.set_offline(False)
        self.page.go_back(wait_until="domcontentloaded", timeout=8000)
        self._calma(tope=5000)
        self.ctx.set_offline(self.sin_red)
        return True

    def _estado(self) -> dict:
        return {**self._js("window.__ronda.estado()"), "bajadas": self.bajadas}

    def _efecto(self, p: Paso, antes: dict, r: dict) -> None:
        if p.tipo == "tecla" and p.a == "Escape":
            self._juzga_escape()
        if p.tipo in ("clic", "doble", "elige", "escribe"):
            self._juzga_toque(p, antes, r)

    def _juzga_escape(self) -> None:
        abierto = self._js("window.__ronda.abierto()")
        if abierto:
            self._anota("no-cierra", f"Escape no cerró {abierto}")

    def _juzga_toque(self, p: Paso, antes: dict, r: dict) -> None:
        k = str(p.a if isinstance(p.a, str) else p.a[0])
        self.res.tocados[k] += 1
        if r.get("tapa"):
            if not r.get("encima"):
                self._anota("tapado", f"{pasos.en_palabras(p)}: lo tapa {r['tapa']}")
            return
        if p.tipo == "clic" and not r.get("actual") and not r.get("error") and self._igual(antes):
            self._confirma_muerto(p, antes)

    def _igual(self, antes: dict) -> bool:
        d = self._estado()
        return all(antes[c] == d[c] for c in ("url", "origen", "impreso", "dialogos", "bajadas")) and d["mut"] == antes["mut"] and abs(d["y"] - antes["y"]) <= 5 and d["foco"] in ("propio", "body", antes["foco"])

    def _confirma_muerto(self, p: Paso, antes: dict) -> None:
        """Con más tiempo: un control que espera a la red parece muerto a los 200 ms."""
        self.page.wait_for_timeout(1200)
        if self._igual(antes):
            self._anota("sin-efecto", f"{pasos.en_palabras(p)}: no pasa nada")

    def conexion(self, hay: bool) -> None:
        self.sin_red = not hay
        self.ctx.set_offline(self.sin_red)

    # --- La gemela --------------------------------------------------------------------------------------------------
    def gemela(self) -> None:
        """Sale de la pestaña y vuelve (lo que se abrió a mano se olvida) y compara con otra página abierta de cero en
        la misma dirección, con lo mismo guardado. Lo que difiera quedó pegado de la caminata."""
        if "gemela" not in self.jueces or not climas.se_recupera(self.plan.clima):
            return
        self.conexion(True)
        ventana = {"viewport": self.page.viewport_size}
        aqui = self.vista()
        self._ida_y_vuelta(aqui)
        url, guardado = self.page.url, self.page.evaluate("() => JSON.stringify({ ...localStorage })")
        mia = self._js("window.__ronda.foto()")
        ctx = self._contexto(guardado, ventana)
        try:
            otra = ctx.new_page()
            otra.goto(url, wait_until="domcontentloaded", timeout=30000)
            principal, self.page = self.page, otra
            self._ida_y_vuelta(aqui)
            suya = otra.evaluate("window.__ronda.foto()")
        finally:
            self.page = principal
            ctx.close()
        dif = _diferencia(mia, suya)
        if dif:
            self._anota("gemela", dif)

    def _ida_y_vuelta(self, aqui: str) -> None:
        self.page.keyboard.press("Escape")
        h = self.page.evaluate("location.hash")
        for destino in ("#/historia" if aqui != "historia" else "#/mapa", h):
            self.page.evaluate("(h) => { location.hash = h; }", destino)
            self._calma(400, 6000)
        self.page.evaluate("scrollTo(0, 0)")
        self._calma(300, 2500)


def _diferencia(mia: list[str], suya: list[str]) -> str:
    a, b = Counter(mia), Counter(suya)
    solo_a, solo_b = a - b, b - a
    if sum(solo_a.values()) + sum(solo_b.values()) <= 2:
        return ""
    return f"después de caminar: {_muestra(solo_a)}; recién abierta: {_muestra(solo_b)}"


def _muestra(c: Counter) -> str:
    return " · ".join(k.replace("¦", " ")[:70] for k in sorted(c)[:3]) or "nada distinto"


def caminar(navegador, base: str, plan: Plan, largo: int, visto: dict | None = None, jueces: tuple = TODOS, en_vivo: bool = False, solo_clics: bool = False) -> Resultado:
    """Una caminata nueva: ``largo`` pasos elegidos con la semilla del plan."""
    t0, azar, visto = time.monotonic(), random.Random(plan.semilla * 7919 + 1), Counter(visto or {})
    c = Caminata(navegador, base, plan, jueces, en_vivo)
    try:
        c.abrir()
        c.juzgar()
        for i in range(largo):
            if plan.clima == "sin-red" and i in (largo // 3, 2 * largo // 3):
                c.dar(Paso("conexion", i > largo // 3))
                continue
            controles = [x for x in c._js("window.__ronda.controles()") if pasos.tocable(x, base, en_vivo)]
            try:
                p = pasos.siguiente(azar, controles, visto + c.res.tocados, solo_clics)
                c.dar(p if p.tipo != "recarga" or not c.sin_red else Paso("ruta", c.vista()))
            except NoSePudo:
                continue
        c.gemela()
    finally:
        c.cerrar()
    c.res.segundos = time.monotonic() - t0
    return c.res


def repetir(navegador, base: str, plan: Plan, lista: list, jueces: tuple, en_vivo: bool = False) -> list[Falla]:
    """La misma caminata con estos pasos. Un control que ya no aparece se salta: los demás pasos siguen."""
    c = Caminata(navegador, base, plan, jueces, en_vivo)
    try:
        c.abrir()
        c.juzgar()
        for x in lista:
            try:
                c.dar(Paso(*x))
            except NoSePudo:
                continue
        if "gemela" in jueces:
            c.gemela()
    finally:
        c.cerrar()
    return c.res.fallas


def a_json(f: Falla) -> dict:
    return {"firma": f.firma, "juez": f.juez, "vista": f.vista, "detalle": f.detalle, "plan": f.plan.__dict__, "donde": f.plan.etiqueta(), "veces": f.veces,
            "pasos": json.loads(json.dumps(f.pasos)), "en_palabras": [pasos.en_palabras(Paso(*p)) for p in f.pasos]}
