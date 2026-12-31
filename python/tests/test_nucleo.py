"""La revisión corta que decide si una edición se publica (``observatory.yml``, marca ``nucleo``).

Una prueba está aquí solo si, cuando falla, es mejor que la gente siga viendo los avisos de la edición anterior: el sitio
diría un nivel que no es, no abriría donde se leen los avisos o dejaría entrar a quien no debe. Todo lo demás se prueba
antes, en cada PR, y otra vez después de publicar (``despues-de-publicar.yml``). Hasta el 28-12-2026 cualquiera de las
675 pruebas de navegador detenía los avisos nuevos: la de un botón de la consola dejó el sitio 25 horas sin actualizar.

Mira el sitio ya armado, como lo ve una persona, y lo compara con una cuenta aparte (``nucleo_cuenta.py``). El reloj del
navegador se fija en la hora de la edición: un aviso que vence mientras corre la prueba no cambia el resultado. Con las
ediciones guardadas y un día sin avisos (sintético) se mide que la revisión no falle sin motivo.
"""

from __future__ import annotations

import gzip
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import nucleo_cuenta as cuenta
import pytest

from enso import boletin
from enso.boletin import DEP_NAMES
from test_browser import browser, expect, site  # noqa: F401 — fixtures

GUARDADAS = Path(__file__).parent / "fixtures" / "alertas-mapa"
NIVEL = {"rojo": 3, "naranja": 2, "amarillo": 1}
#: Lo que se sortea entre visitas, fijo: aquí se revisa lo que dicen las páginas, no sus versiones.
FIJO = "".join(f"localStorage.setItem('enso-{k}', JSON.stringify({{v: '{v}', chosen: true, at: '2000-01-01'}}));"
               for k, v in (("vista-noticias", "resumen"), ("vista-boletin", "mapa"), ("mapa-version", "A")))


def _vacia(feed: dict) -> dict:
    return {**feed, "groups": [{**g, "items": []} if g["id"] == "alertas" else g for g in feed["groups"]]}


def _guardado(dia: str, publicado: dict) -> dict:
    guardado = json.loads(gzip.decompress((GUARDADAS / f"alertas-{dia}.json.gz").read_bytes()))
    otros = [g for g in publicado["groups"] if g["id"] != "alertas"]
    return {**publicado, "generatedAt": guardado["generatedAt"], "groups": [*guardado["groups"], *otros]}


def _solo(publicado: dict, *items) -> dict:
    """La edición con esos avisos y ninguno más (sintético), con las horas contadas desde la suya."""
    ahora = cuenta.hora(publicado["generatedAt"])
    en = lambda h: (ahora + timedelta(hours=h)).isoformat()  # noqa: E731
    hechos = [{"id": f"prueba-{n}", "title": "Aviso de prueba", "text": "", "url": f"https://www.gob.pe/{n}", "institution": "SENAMHI",
               "kind": "pronostico", "hazards": ["lluvias"], "date": en(-3), "source": "prueba", "geo": {"places": []},
               "valid": {"from": en(-2), "until": en(40)}, **i(en)} for n, i in enumerate(items)]
    return {**publicado, "groups": [{**g, "items": hechos} if g["id"] == "alertas" else g for g in publicado["groups"]]}


def _rojo(num=None, zonas=None, deps=()) -> dict:
    return {"severity": {"rank": 3, "label": "Nivel rojo"}, **({"detail": {"zones": zonas}} if zonas else {}),
            **({"aviso": {"num": num, "year": 2026}} if num else {}),
            "geo": {"places": [{"code": d, "level": "departamento", "name": DEP_NAMES[d]} for d in deps]}}


def _dias(en, *niveles) -> list[dict]:
    return [{"from": en(24 * k - 2), "until": en(24 * k + 22), "levels": n} for k, n in enumerate(niveles)]


def _cambia(en, antes: str, despues: str) -> list[dict]:
    """El nivel de Piura cambia diez segundos después de armada la edición."""
    return [{"from": en(-2), "until": en(9 / 3600), "levels": {antes: ["200101"]}},
            {"from": en(10 / 3600), "until": en(40), "levels": {despues: ["200101"]}}]


def _copia() -> dict:
    """La copia del INDECI, en rojo, del aviso 990."""
    return {**_rojo(990, None, ["20"]), "institution": "INDECI"}


COSTA = ("02", "04", "07", "11", "13", "14", "15", "18", "20", "23", "24")


def _dhn(en, **cambios) -> dict:
    """El boletín 31-2025-4 de la DHN («Genera alerta de tsunami en el litoral peruano»), real, con su sismo hace 3 horas."""
    boletines = json.loads((GUARDADAS / "boletines-dhn-tsunami.json").read_text(encoding="utf-8"))
    suyo = next(b for b in boletines if b["url"].endswith("#31-2025-4"))
    return {**suyo, "date": en(-3), "source": "dhn-tsunamis", "geo": {"places": []}, **cambios}


def _alarma(en, **cambios) -> dict:
    return _dhn(en, severity={"rank": 3, "label": "Alarma de tsunami", "scale": "dhn-tsunami"}, **cambios)


#: Ediciones correctas que una revisión mal hecha detendría. Las hallaron las revisiones independientes del 28-12-2026.
SINTETICAS = {
    "sin-avisos": lambda p: _vacia(p),
    "tsunami-sin-lugar": lambda p: _solo(p, lambda en: {**_rojo(), "hazards": ["sismo"], "title": "Amenaza de tsunami",
                                                        "institution": "PTWC"}),
    "amarillo-hoy-rojo-manana": lambda p: _solo(p, lambda en: _rojo(990, _dias(en, {"1": ["200101"]}, {"3": ["200101"]}), ["20"])),
    "copia-sin-mapas": lambda p: _solo(p, lambda en: _rojo(990, _dias(en, {"1": ["200101", "150101"]}), ["15", "20"]),
                                       lambda en: {**_rojo(990, None, ["15", "20"]), "institution": "INDECI"}),
    # Un reporte de daños puede traer un nivel (el PAGER del USGS): cuenta lo que ya pasó, y no pinta nada de rojo.
    "reporte-con-nivel": lambda p: _solo(p, lambda en: {**_rojo(deps=["20"]), "kind": "reporte", "valid": None}),
    # Un rojo que llega sin su peligro, y otro aviso sin nivel: ni el Boletín calla el primero, ni el mapa dice «sin avisos».
    "sin-peligro-y-sin-nivel": lambda p: _solo(p, lambda en: {**_rojo(deps=["20"]), "hazards": [], "title":
                                                              "SENAMHI · aviso de precipitaciones para 24 horas, nivel 4: Piura"},
                                               lambda en: {**_rojo(deps=["08"]), "severity": None, "title": "Lluvias en Cusco"}),
    "rio-sin-tilde-y-sin-peligro": lambda p: _solo(p, lambda en: {**_rojo(deps=["24"]), "hazards": [], "title": "Nivel rojo en el rio Tumbes"}),
    # La portada pone delante lo de la DHN, y el rojo de las lluvias, después.
    "tsunami-de-la-dhn-y-un-rojo": lambda p: _solo(p, _dhn, lambda en: _rojo(deps=["20"])),
    "alarma-de-la-dhn": lambda p: _solo(p, _alarma),
    "alarma-de-la-dhn-en-la-costa-y-un-rojo": lambda p: _solo(
        p, lambda en: _alarma(en, kind="en-curso", currentHours=48, geo=_rojo(deps=COSTA)["geo"]), lambda en: _rojo(deps=["08"])),
    "copia-que-nombra-mas-lugares": lambda p: _solo(p, lambda en: {**_rojo(990, None, ["20"]), "source": cuenta.DEL_SENAMHI},
                                                    lambda en: {**_rojo(990, None, ["20", "24"]), "institution": "INDECI"}),
    "rojo-en-nueve-dias": lambda p: _solo(p, lambda en: {**_rojo(deps=["20"]), "valid": {"from": en(220), "until": en(240)}}),
    # Sin la lista del SENAMHI, la copia del INDECI va suelta y puede decir otra cosa que el mensaje del SENAMHI: el mapa da el del
    # SENAMHI y el Boletín, el más alto, con quién lo dijo.
    "mensaje-naranja-copia-roja": lambda p: _solo(p, lambda en: _copia(), lambda en: {**_rojo(990, None, ["20"]), "severity": {
        "rank": 2, "label": "Nivel naranja"}}),
    "mensaje-sin-nivel-copia-roja": lambda p: _solo(p, lambda en: {**_rojo(990, None, ["20"]), "severity": None}, lambda en: _copia()),
    "mensaje-anulado-copia-roja": lambda p: _solo(p, lambda en: _copia(), lambda en: {**_rojo(990, None, ["20"]), "aviso": {
        "num": 990, "year": 2026, "cancelled": True}}),
    "mensaje-vencido-copia-alargada": lambda p: _solo(p, lambda en: _copia(), lambda en: {
        **_rojo(990, None, ["20"]), "valid": {"from": en(-2), "until": en(-1)}}),
    # Los niveles del SENAMHI cambian a medianoche, y la publicación de la noche puede salir segundos antes.
    "rojo-que-termina-en-segundos": lambda p: _solo(p, lambda en: _rojo(990, _cambia(en, "3", "1"), ["20"])),
    "rojo-que-empieza-en-segundos": lambda p: _solo(p, lambda en: _rojo(990, _cambia(en, "1", "3"), ["20"])),
    "mapas-sin-distritos": lambda p: _solo(p, lambda en: _rojo(990, _dias(en, {}), ["20"])),
}


def _feed_de(cual: str, publicado: dict) -> dict:
    if cual == "publicada":
        return publicado
    return SINTETICAS[cual](publicado) if cual in SINTETICAS else _guardado(cual, publicado)


def _boletin_de(feed: dict, ahora: datetime, publicado: dict) -> dict:
    return {**boletin.build(feed, None, None, ahora), "publicationId": publicado["publicationId"]}


class Edicion:
    """Una edición (la que se va a publicar o una guardada), su hora y las páginas que la muestran."""

    def __init__(self, base, root, navegador, cual):
        leer = lambda n: json.loads((root / "data" / f"{n}.json").read_text(encoding="utf-8"))  # noqa: E731
        publicado = leer("feed")
        dia, _, horas = cual.partition("+")
        despues = timedelta(hours=int(horas or 0))
        self.base, self.id, self.feed = base, leer("dashboard")["publicationId"], _feed_de(dia, publicado)
        del_corte = cuenta.hora(self.feed["generatedAt"])
        # Una guardada se arma otra vez a la hora en que se mira; la que se va a publicar ya está armada.
        self.armada = del_corte if dia == "publicada" else del_corte + despues
        self.ahora = del_corte + despues + timedelta(seconds=30)
        self.ctx = navegador.new_context(viewport={"width": 390, "height": 844}, locale="es-PE", timezone_id="America/Lima")
        self.ctx.add_init_script(FIJO)
        self.boletin = leer("boletin") if dia == "publicada" else _boletin_de(self.feed, self.armada, publicado)
        if dia != "publicada":
            self._sirve("feed", json.dumps(self.feed, ensure_ascii=False))
            self._sirve("boletin", json.dumps(self.boletin, ensure_ascii=False))

    def _sirve(self, nombre: str, cuerpo: str) -> None:
        self.ctx.route(f"**/data/{nombre}.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=cuerpo))

    def abre(self, ruta: str):
        pg = self.ctx.new_page()
        pg.errores = []
        pg.on("pageerror", lambda e: pg.errores.append(str(e)))
        pg.clock.set_fixed_time(self.ahora)
        pg.goto(f"{self.base}#/{ruta}")
        expect(pg.locator("main h1")).to_have_count(1, timeout=20000)
        expect(pg.locator("main .skeleton")).to_have_count(0, timeout=20000)
        return pg


#: La edición que se va a publicar se mira a su hora y 8 horas después: la de la noche (23:37) se lee casi toda al día
#: siguiente, y los niveles del SENAMHI cambian a medianoche. «2026-12-28+80»: los avisos de ese día en una edición armada
#: 80 horas después, cuando no queda ningún rojo y sí naranja y amarillo. «2026-12-31»: quebradas con la lista entera de distritos.
@pytest.fixture(scope="module", params=[pytest.param("publicada", marks=pytest.mark.nucleo),
                                        pytest.param("publicada+8", marks=pytest.mark.nucleo), "2026-12-25", "2026-12-28",
                                        "2026-12-28+80", "2026-12-31", *SINTETICAS])
def edicion(site, browser, request):  # noqa: F811
    ed = Edicion(*site, browser, request.param)
    yield ed
    ed.ctx.close()


@pytest.mark.browser
@pytest.mark.parametrize("version", ["A", "B"])
@pytest.mark.parametrize("ruta", ["", "noticias", "boletin", "zona"])
def test_las_paginas_de_los_avisos_abren_y_son_de_esta_edicion(edicion, ruta, version):
    pg = edicion.abre(f"{ruta}?sitio={version}")
    expect(pg.locator("#pub-info")).to_contain_text(edicion.id)
    assert pg.errores == []


def _nivel_dicho(etiqueta: str) -> int:
    m = re.search(r"nivel (\w+) hoy", etiqueta)
    return NIVEL[m[1]] if m else 0


@pytest.mark.browser
@pytest.mark.parametrize("version", "ABCD")
def test_el_mapa_dice_el_nivel_de_cada_departamento(edicion, version):
    pg = edicion.abre(f"noticias?version={version}")
    expect(pg.locator(f".amap-v{version}")).to_have_count(1)
    areas = pg.locator(".amap path[data-dep][aria-label]")
    expect(areas).to_have_count(25, timeout=20000)
    etiquetas = {a.get_attribute("data-dep"): a.get_attribute("aria-label") for a in areas.all()}
    assert {d: _nivel_dicho(e) for d, e in etiquetas.items()} == cuenta.por_departamento(edicion.feed, edicion.ahora)
    sin_nivel = cuenta.con_aviso_sin_nivel(edicion.feed, edicion.ahora)
    assert not [d for d in sin_nivel if "sin avisos" in etiquetas[d]], "hay un aviso sin nivel, y dice que no hay ninguno"
    expect(areas.first).to_be_visible()


@pytest.mark.browser
def test_el_mapa_pinta_el_nivel_con_el_color_de_la_leyenda(edicion):
    """Lo que ve quien no usa lector de pantalla, en la versión que pinta los departamentos enteros."""
    pg = edicion.abre("noticias")
    areas = pg.locator(".amap path[data-dep][aria-label]")
    expect(areas).to_have_count(25, timeout=20000)
    leyenda = {_color(pg.locator(f".amap-legend .sw-r{n}").first, "backgroundColor"): n for n in (1, 2, 3)}
    niveles = cuenta.por_departamento(edicion.feed, edicion.ahora)
    assert {a.get_attribute("data-dep"): _nivel_pintado(a, leyenda) for a in areas.all()} == niveles


def _nivel_pintado(area, leyenda: dict[str, int]) -> int:
    """El de su color; con rayas del nivel que viene, el del fondo de las rayas (``amap-up-r1-r3``: amarillo)."""
    color = _color(area, "fill")
    rayas = re.search(r"amap-up-r(\d)-", color)
    return int(rayas[1]) if rayas else leyenda.get(color, 0)


def _color(elemento, cual: str) -> str:
    return elemento.evaluate("(e, cual) => getComputedStyle(e)[cual]", cual)


@pytest.mark.browser
def test_el_boletin_no_dice_ni_mas_ni_menos_que_los_avisos(edicion):
    """El Boletín avisa solo de lo que El Niño trae o agrava: su nivel no baja del de esos avisos ni pasa del de todos."""
    pg = edicion.abre("boletin")
    pg.locator("#bol-all").click()
    filas = pg.locator(".bol-row")
    expect(filas).to_have_count(25)
    dicho = {f.get_attribute("data-dep"): _nivel_de_ahora(f) for f in filas.all()}
    al_menos = cuenta.por_departamento(edicion.feed, edicion.ahora, cuenta.es_del_boletin)
    a_lo_mas = cuenta.por_departamento(edicion.feed, edicion.ahora, el_mas_alto=True)
    assert {d: (al_menos[d], n, a_lo_mas[d]) for d, n in dicho.items() if not al_menos[d] <= n <= a_lo_mas[d]} == {}


def _nivel_de_ahora(fila) -> int:
    """El nivel de la fila si rige ahora: «Desde mañana» y «Venció» no son de ahora, y «luego Naranja» es lo que viene."""
    if not fila.locator("[data-label='Cuándo']").inner_text().startswith("Ahora"):
        return 0
    return _nivel_de_las_etiquetas(fila.locator("th .lvl").first)


def _nivel_de_las_etiquetas(etiquetas) -> int:
    """El nivel más alto entre unas etiquetas; 0 si ninguna lo tiene. El color (``lvl-r1`` a ``lvl-r3``) y la palabra tienen
    que decir lo mismo: quien usa un lector de pantalla solo tiene la palabra."""
    niveles = [0]
    for e in etiquetas.all():
        color, palabra = re.search(r"\blvl-r(\d)\b", e.get_attribute("class")), PALABRA.search(e.inner_text())
        assert not (color and palabra) or int(color[1]) == _de_la_palabra(palabra), (e.get_attribute("class"), e.inner_text())
        niveles.append(int(color[1]) if color else 0)
    return max(niveles)


#: «Rojo aquí», «Alerta naranja» o la escala con número del SENAMHI: el nivel 4 es el rojo.
PALABRA = re.compile(r"\b(rojo|roja|naranja|amarillo|amarilla)\b|\bnivel ([1-4])\b", re.I)


def _de_la_palabra(m) -> int:
    return int(m[2]) - 1 if m[2] else {"r": 3, "n": 2, "a": 1}[m[1][0].lower()]


@pytest.mark.browser
def test_lo_que_se_manda_cuenta_los_departamentos_en_rojo(edicion):
    """El correo que envía n8n y el texto para WhatsApp salen de ``boletin.json`` sin pasar por la página: dicen lo de la hora
    en que se armó, no lo de la hora en que se mira."""
    rojos = lambda **como: {d for d, n in cuenta.por_departamento(edicion.feed, edicion.armada, **como).items() if n == 3}  # noqa: E731
    al_menos = len(rojos(cuales=cuenta.es_del_boletin))
    a_lo_mas = len(rojos(el_mas_alto=True) | cuenta.rojos_que_vienen(edicion.feed, edicion.armada))  # cuenta también los que aún no empiezan
    correo = edicion.boletin["email"]["text"].split("En una frase:", 1)[1].split("\n", 1)[0]
    dicho = [int(n) for n in re.findall(r"(?:Departamentos: |^ )(\d+)(?: departamentos?)? en rojo", edicion.boletin["whatsapp"] + "\n" + correo, re.M)]
    assert dicho and all(al_menos <= n <= a_lo_mas for n in dicho), (al_menos, dicho, a_lo_mas, correo)


#: Cómo lo afirma la portada, completa o con fuentes que faltan. «No sabemos si hay avisos oficiales en rojo ahora» no afirma.
DICE_ROJO = re.compile(r"(Avisos oficiales|Hay avisos|hay otros avisos) en rojo ahora")


def _departamentos_en(lista) -> set[str]:
    texto = " ".join(lista.all_text_contents())
    return {d for d, nombre in DEP_NAMES.items() if re.search(rf"\b{nombre}\b", texto)}


@pytest.mark.browser
def test_la_portada_nombra_cada_departamento_en_rojo_y_ninguno_mas(edicion):
    pg = edicion.abre("")
    expect(pg.locator("#hoy-slot .notice:not(.hoy-lee)").first).to_be_visible(timeout=20000)
    texto = pg.locator("#hoy-slot").text_content().strip()
    rojos = {d for d, n in cuenta.por_departamento(edicion.feed, edicion.ahora).items() if n == 3}
    # El detalle tiene una lista aparte para lo de ahora y para lo que viene; la de «Hoy: en naranja…» no es de rojos.
    assert _departamentos_en(pg.locator("#hoy-slot summary + ul")) == rojos
    vienen = _departamentos_en(pg.locator("#hoy-slot p:has-text('Llegan a rojo') + ul"))
    con_motivo = cuenta.rojos_que_vienen(edicion.feed, edicion.ahora)
    assert con_motivo - rojos <= vienen <= con_motivo
    assert bool(DICE_ROJO.search(texto)) == (bool(rojos) or cuenta.rojo_sin_lugar(edicion.feed, edicion.ahora)), texto[:200]


@pytest.mark.browser
def test_mi_zona_dice_el_nivel_del_distrito(edicion):
    """Un distrito por cada nivel que rige hoy: Mi zona dice ese nivel, ni el del departamento ni el del aviso entero."""
    for nivel, distrito in cuenta.un_distrito_por_nivel(edicion.feed, edicion.ahora).items():
        pg = edicion.abre(f"zona?area={distrito}")
        vigentes = pg.locator("#zn-root :is(h3, h4):has-text('Vigentes ahora') + ul")
        expect(vigentes).to_have_count(1, timeout=20000)
        expect(vigentes).to_be_visible()
        # «Rojo próximo aquí»: el aviso está vigente, pero en este distrito su nivel empieza otro día.
        de_ahora = vigentes.locator(".lvl").filter(has_not_text="próximo aquí")
        assert (distrito, _nivel_de_las_etiquetas(de_ahora)) == (distrito, nivel)
        assert _sin_quien_ni_hasta_cuando(vigentes, edicion) == []
        pg.close()


def _sin_quien_ni_hasta_cuando(lista, edicion) -> list[str]:
    """Las entradas de Mi zona que no dicen quién dio el aviso o, si trae plazo, hasta cuándo."""
    malas = []
    for texto in (" ".join(t.split()) for t in lista.locator("li").all_inner_texts()):
        suyo = max((a for a in cuenta.avisos(edicion.feed) if " ".join(a["title"].split()) in texto), key=lambda a: len(a["title"]), default={})
        plazo = suyo.get("kind") == "pronostico" and (suyo.get("valid") or {}).get("until")  # el de una detección es el de su lectura
        if suyo.get("institution", "¿de quién?") not in texto or plazo and "hasta" not in texto:
            malas.append(texto[:160])
    return malas


# --- La cuenta aparte ----------------------------------------------------------------------------------------------------

AHORA = datetime(2026, 12, 24, 20, tzinfo=timezone.utc)


def _aviso(**cambios) -> dict:
    """Un aviso sintético: rojo en Piura (2001…) y amarillo en Lima el 24; el 25, naranja en Piura."""
    dia = lambda d, niveles: {"from": f"2026-12-{d}T05:00:00Z", "until": f"2026-12-{d + 1}T04:59:59Z", "levels": niveles}  # noqa: E731
    base = {"kind": "pronostico", "date": "2026-12-23T20:00:00Z", "hazards": ["lluvias"], "severity": {"rank": 3},
            "valid": {"from": "2026-12-24T05:00:00Z", "until": "2026-12-26T04:59:59Z"},
            "geo": {"places": [{"code": c} for c in ("15", "20", "24")]},
            "detail": {"zones": [dia(24, {"3": ["200101"], "1": ["150101"]}), dia(25, {"2": ["200101"]})]}}
    return {**base, **cambios}


def _feed(*items) -> dict:
    return {"groups": [{"id": "alertas", "items": list(items)}]}


@pytest.mark.parametrize("aviso, horas, esperado", [
    (_aviso(), 0, {"20": 3, "15": 1}),  # cada lugar con lo suyo; Tumbes está en el texto, pero en ninguna zona
    (_aviso(), 12, {"20": 2}),  # al día siguiente Piura baja y Lima sale
    (_aviso(), 48, {}),  # vencido
    (_aviso(detail=None), 0, {"15": 3, "20": 3, "24": 3}),  # sin zonas: el del aviso en todos sus lugares
    (_aviso(detail=None, valid=None), 0, {"15": 3, "20": 3, "24": 3}),  # sin plazo: 24 horas desde que salió
    (_aviso(detail=None, valid=None), 5, {}),
    (_aviso(aviso={"cancelled": True}), 0, {}),
    (_aviso(aviso={"replaced": True}), 0, {}),
    (_aviso(kind="reporte"), 0, {}),
    (_aviso(ended=True), 0, {}),  # lo reemplazó otro antes de su plazo
    (_aviso(kind="en-curso", currentHours=72, detail=None), 40, {"15": 3, "20": 3, "24": 3}),
], ids=["por-zona", "otro-dia", "vencido", "sin-zonas", "sin-plazo", "sin-plazo-vencido", "cancelado", "reemplazado", "reporte", "terminado", "en-curso-72-h"])
def test_la_cuenta_aparte(aviso, horas, esperado):
    niveles = cuenta.por_departamento(_feed(aviso), AHORA + timedelta(hours=horas))
    assert {d: n for d, n in niveles.items() if n} == esperado


def test_la_cuenta_aparte_de_un_distrito_y_de_lo_que_viene():
    feed = _feed(_aviso(), _aviso(detail=None, severity={"rank": 2}, geo={"places": [{"code": "2402"}]}))
    assert [cuenta.en_distrito(feed, AHORA, d) for d in ("200101", "200102", "150101", "240201", "240101")] == [3, 0, 1, 2, 0]
    assert cuenta.un_distrito_por_nivel(feed, AHORA) == {1: "150101", 3: "200101"}
    antes = AHORA - timedelta(hours=20)
    assert cuenta.rojos_que_vienen(feed, antes) == {"20"} and cuenta.por_departamento(feed, antes)["20"] == 0
    assert not any(cuenta.por_departamento(feed, AHORA, lambda a: "calor" in a["hazards"]).values())


@pytest.mark.parametrize("cambios, esperado", [
    ({"aviso": {"cancelled": True}}, 0), ({"valid": {"from": "2026-12-20T05:00:00Z", "until": "2026-12-22T04:59:59Z"}}, 0),
    ({"severity": {"rank": 2}}, 2), ({}, 3)], ids=["anulado", "vencido", "bajado", "igual"])
def test_sin_mapas_manda_la_lista_del_senamhi_y_no_la_copia_del_indeci(cambios, esperado):
    """La copia sigue diciendo rojo después de que el SENAMHI anula o baja su aviso, y no por eso se detiene la publicación."""
    num = {"num": 533, "year": 2026}
    suyo = _aviso(detail=None, source=cuenta.DEL_SENAMHI, **{**cambios, "aviso": {**num, **cambios.get("aviso", {})}})
    copia = _aviso(detail=None, source="news-indeci-coen", aviso=num)
    assert cuenta.por_departamento(_feed(copia, suyo), AHORA)["20"] == esperado


def test_lo_mas_que_puede_decir_el_boletin_es_el_nivel_mas_alto_de_las_copias_y_nunca_pasa_de_los_mapas():
    """Sin mapas, el Boletín da el más alto de los dos y el mapa el de quien manda. Con mapas, los dos dicen el de cada lugar."""
    num = {"num": 533, "year": 2026}
    copia = _aviso(detail=None, source="news-indeci-coen", aviso=num)
    baja, con_mapas = (_aviso(source=cuenta.DEL_SENAMHI, aviso=num, **c) for c in ({"detail": None, "severity": {"rank": 2}}, {}))
    lee = lambda suyo, **como: {d: n for d, n in cuenta.por_departamento(_feed(copia, suyo), AHORA, **como).items() if n}  # noqa: E731
    assert lee(baja) == {"15": 2, "20": 2, "24": 2} and lee(baja, el_mas_alto=True) == {"15": 3, "20": 3, "24": 3}
    assert lee(con_mapas) == lee(con_mapas, el_mas_alto=True) == {"20": 3, "15": 1}


def test_un_aviso_sin_peligro_entra_en_el_boletin_por_su_titular_y_uno_sin_nivel_no_es_sin_avisos():
    lluvia, volcan = (_aviso(hazards=[], title=t) for t in ("SENAMHI · aviso de precipitaciones para 24 horas, nivel 4", "Volcán Ubinas"))
    assert cuenta.es_del_boletin(lluvia) and not cuenta.es_del_boletin(volcan)
    assert not cuenta.es_del_boletin(_aviso(hazards=["incendio"], title="Lluvia de cenizas"))
    sin = _aviso(detail=None, severity=None, geo={"places": [{"code": "2402"}, {"code": "20"}]})
    assert cuenta.con_aviso_sin_nivel(_feed(sin, _aviso()), AHORA) == {"24"}
