"""Ríos y quebradas del mapa de «Cómo amaneció»: los archivos contra sus fuentes, y el botón en un navegador."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from test_expert_review import _contrast, _rgb
from test_tablero_maqueta import ENCIMADOS
from test_tablero_pantallas import abre, sitio  # noqa: F401
from test_tablero_periodo import dia_29  # noqa: F401
from test_tablero_personal import dia_real  # noqa: F401
from tools import build_rios_tablero as brt
from tools.build_rios_tablero import por_departamento, sin_relleno, tramos, una_grafia

RAIZ = Path(__file__).resolve().parents[2]
CAPAS = RAIZ / "public" / "assets" / "capas" / "rios"
DEPTOS = [f"{k:02d}" for k in range(1, 26)]


def _doc(nombre: str) -> dict:
    return json.loads((CAPAS / f"{nombre}.json").read_text(encoding="utf-8"))


def _inicios(doc: dict) -> list[tuple[float, float]]:
    """Dónde empieza cada trazo, en grados."""
    from tools.build_peru_map import BOX, COS, K

    trazos = "".join(t for g in ("rios", "chicos", "quebradas") for _, t in doc[g])
    return [(float(x) / COS / K + BOX[0], BOX[3] - float(y) / K) for x, y in re.findall(r"M(-?[\d.]+) (-?[\d.]+)", trazos)]


def _fuera(p, caja) -> bool:
    # 0,1°: el trazo se redondea y el límite departamental también está simplificado
    return not (caja[0] - 0.1 <= p[0] <= caja[2] + 0.1 and caja[1] - 0.1 <= p[1] <= caja[3] + 0.1)


def test_cada_trazo_empieza_dentro_de_su_departamento():
    from enso.limites import limits

    lim = limits()
    for d in DEPTOS:
        caja, inicios = [v / lim.scale for v in lim.levels[2][d]["bbox"]], _inicios(_doc(d))
        assert inicios, d
        assert [p for p in inicios if _fuera(p, caja)] == [], d


@pytest.mark.parametrize(("depto", "rio"), [("20", "Río Piura"), ("15", "Río Rímac"), ("24", "Río Tumbes"), ("16", "Río Marañón"), ("11", "Río Ica")])
def test_los_rios_que_todos_conocen_estan_en_su_departamento(depto, rio):
    doc = _doc(depto)
    assert rio in {n for g in ("rios", "anchos") for n, _ in doc[g]}


def test_en_el_pais_no_faltan_los_rios_mas_grandes():
    # El 29 de diciembre faltaban: la Carta los trae como áreas y no como líneas.
    doc = _doc("pais")
    assert {"Río Amazonas", "Río Ucayali", "Río Marañón", "Río Napo", "Río Madre de Dios"} <= {n for g in ("rios", "anchos") for n, _ in doc[g]}


def test_el_relleno_de_la_carta_no_es_un_nombre():
    assert [sin_relleno(n) for n in ("UNK", "Unk", "N/P", "Quebrada", "Qda.", "Río S/N")] == [""] * 6
    assert [sin_relleno(n) for n in ("Río Unkal", "Quebrada Honda", "Río Napo")] == ["Río Unkal", "Quebrada Honda", "Río Napo"]


def test_un_cauce_sin_nombre_no_queda_con_medio_relleno(tmp_path):
    def pagina(nombre):
        return {"attributes": {"NOMBRE": nombre, "RASGO_PRIN": "Quebrada"}, "geometry": {"paths": [[[-78, -5], [-78, -6]]]}}

    datos = {"features": [pagina(n) for n in ("Quebrada S/N", "Río S/N", None, "Quebrada Quemadal/Gramadal")]}
    (tmp_path / "rios-000000.json").write_text(json.dumps(datos), encoding="utf-8")
    assert [n for n, _, _ in tramos(tmp_path, "rios")] == ["", "", "", "Quebrada Quemadal"]


def test_un_rio_con_y_sin_tilde_es_uno():
    def nombres(*n, manda=()):
        return {x for x, _, _ in una_grafia([(k, "Rio", []) for k in n], set(manda))}

    assert nombres("Río Rimac", "Río Rimac", "Río Rímac", manda=["Río Rímac"]) == {"Río Rímac"}
    assert nombres("Río Amazonas", "Río Amazonas", "Río Amazónas") == {"Río Amazonas"}
    assert nombres("Río Lurin", "Río Lurín") == {"Río Lurín"}
    lima = [n for g in ("rios", "chicos") for n, _ in _doc("15")[g]]
    assert "Río Rímac" in lima and "Río Rimac" not in lima


def _norte_sur(km: float) -> list:
    return [(-78.0, -5.0), (-78.0, -5.0 - km / 110.57)]


def test_los_minimos_de_largo_deciden_en_que_lista_queda_cada_cauce():
    suyo = {"quebradas": {"Quebrada Corta": [_norte_sur(4.9)], "Quebrada Larga": [_norte_sur(5.1)]},
            "rios": {"Río Corto": [_norte_sur(29.9)], "Río Largo": [_norte_sur(30.1)]}}
    doc = brt.departamento(suyo, {}, 5)
    assert doc.pop("desde") == 5
    assert {k: [n for n, _ in v] for k, v in doc.items()} == {
        "anchos": [], "rios": ["Río Largo"], "chicos": ["Río Corto"], "quebradas": ["Quebrada Larga"]}
    assert [n for k in ("rios", "chicos", "quebradas") for n, _ in brt.departamento(suyo, {}, 30)[k]] == ["Río Largo"]  # el mínimo también vale para los ríos


def test_una_quebrada_no_se_dibuja_como_rio_y_un_area_sin_nombre_no_se_dibuja():
    assert brt.clase_de("Quebrada Baco", "Rio") == "quebradas"  # la Carta clasifica así algunas
    cuadro = [(-78.0, -5.0), (-77.9, -5.0), (-77.9, -5.1), (-78.0, -5.1), (-78.0, -5.0)]  # media vuelta: 22 km
    grid = type("G", (), {"district": lambda self, x, y: "200101"})()
    anchos = brt.anchos_por_departamento([("", "Rio", cuadro), ("Quebrada Ancha", "Rio", cuadro), ("Río Ancho", "Rio", cuadro)], grid)["20"]
    suyo = {"quebradas": {}, "rios": {}}
    doc = brt.departamento(suyo, anchos, 21)
    assert [n for n, _ in doc["anchos"]] == ["Río Ancho"] and [n for n, _ in doc["quebradas"]] == ["Quebrada Ancha"]
    doc = brt.departamento(suyo, anchos, 23)  # el mínimo también vale para los anchos
    assert doc["anchos"] == doc["quebradas"] == []


def test_ningun_archivo_trae_un_cauce_sin_nombre_ni_una_quebrada_entre_los_rios():
    for d in DEPTOS:
        doc = _doc(d)
        assert [n for k in ("anchos", "rios", "chicos") for n, _ in doc[k] if not n or n.startswith("Quebrada")] == [], d
        assert [n for n, _ in doc["quebradas"] if not n] == [], d


def test_en_el_pais_solo_van_los_rios_anchos_de_50_km2():
    def cuadro(area):  # junto al ecuador, un grado mide 111,32 por 110,57 km
        lado = (area / (111.32 * 110.57)) ** 0.5
        return [(-75.0, 0.0), (-75.0 + lado, 0.0), (-75.0 + lado, -lado), (-75.0, -lado), (-75.0, 0.0)]

    doc = brt.pais([], [("Río Chico", "Rio", cuadro(49)), ("Río Grande", "Rio", cuadro(51))])
    assert [n for n, _ in doc["anchos"]] == ["Río Grande"]


def test_un_rio_que_cruza_dos_departamentos_se_corta_sin_dejar_hueco():
    class Grid:
        def district(self, x, _y):
            return "010101" if x < -780000 else "020101"

    linea = [(-78.2, -5.0), (-78.1, -5.0), (-77.9, -5.0), (-77.8, -5.0)]
    assert por_departamento(linea, Grid()) == [("01", linea[:3]), ("02", linea[1:])]  # el tramo que cruza va en los dos


def test_un_rio_que_es_el_limite_va_en_los_dos_departamentos():
    class Grid:
        def district(self, _x, y):
            return "010101" if y >= -50000 else "020101"

    cerca, lejos = [(-78.2, -5.002), (-78.1, -5.002)], [(-78.2, -5.004), (-78.1, -5.004)]  # a 221 y 442 m del límite
    assert por_departamento(cerca, Grid()) == [("01", cerca), ("02", cerca)]
    assert por_departamento(lejos, Grid()) == [("02", lejos)]


def test_en_el_callao_el_rimac_y_el_chillon_llegan_al_mar():
    from tools.build_peru_map import BOX, COS, K

    rios = {n: t for g in ("rios", "chicos") for n, t in _doc("07")[g]}
    for rio, boca in (("Río Rímac", -77.14), ("Río Chillón", -77.12)):
        xs = []
        for x, _y, resto in re.findall(r"M(-?[\d.]+) (-?[\d.]+)l([^M]*)", rios[rio]):
            pasos = [float(v) for v in resto.split()][::2]
            xs += [float(x) + sum(pasos[:k]) for k in range(len(pasos) + 1)]
        lon = [x / COS / K + BOX[0] for x in xs]
        assert min(lon) < boca + 0.02 and (max(lon) - min(lon)) * 108.9 > 4, (rio, min(lon), max(lon))  # km de este a oeste


def _puntos(d: str) -> list[list[tuple[float, float]]]:
    """Los trazos «M x y l dx dy … z», en coordenadas del mapa."""
    out: list = []
    x = y = 0.0
    for orden, resto in re.findall(r"([MLl])([^MLlZz]*)", d):
        n = [float(v) for v in re.findall(r"-?\d*\.?\d+", resto)]
        if orden == "M":
            out.append([])
        for dx, dy in zip(n[::2], n[1::2]):
            x, y = (x + dx, y + dy) if orden == "l" else (dx, dy)
            out[-1].append((x, y))
    return out


def _grosor(clase: str) -> float:
    css = (RAIZ / "public/assets/css/tablero.css").read_text(encoding="utf-8")
    return float(re.search(rf"\.tb-mapa-svg {re.escape(clase)} {{[^}}]*stroke-width: ([\d.]+)px", css)[1])


MUESTRAS = 4  # por lado de píxel


def _agua(mapa: dict, k: float):
    """Lo que cubren los ríos del país: su borde claro y el ancho del cauce. ``k``: muestras por unidad del mapa."""
    imagen, dibujo = pytest.importorskip("PIL.Image"), pytest.importorskip("PIL.ImageDraw")
    agua = imagen.new("L", (int(mapa["width"] * k) + 9, int(mapa["height"] * k) + 9))
    pincel, doc = dibujo.Draw(agua), _doc("pais")
    for grupo, orilla in (("anchos", ".tb-cauces .tb-orilla-f"), ("rios", ".tb-cauces .tb-orilla-g")):
        for son in ([(x * k, y * k) for x, y in linea] for _, d in doc[grupo] for linea in _puntos(d)):
            pincel.line(son, fill=1, width=round(_grosor(orilla) * MUESTRAS), joint="curve")
            if grupo == "anchos":
                pincel.polygon(son, fill=1)
    return agua


def _tinta(formas: list, tam: list[int], contorno: float = 0) -> bytes:
    """Lo que pinta un distrito: su relleno o, con ``contorno``, solo su borde de ese grosor."""
    from PIL import Image, ImageDraw

    hoja = Image.new("L", tam)
    for son in formas:
        if contorno:
            ImageDraw.Draw(hoja).line([*son, son[0]], fill=1, width=round(contorno * MUESTRAS))
        else:
            ImageDraw.Draw(hoja).polygon(son, fill=1)
    return hoja.tobytes()


def _de_uno(trazo: str, agua, k: float, contorno: float) -> tuple[float, float]:
    """(los píxeles de un distrito, los que se ven), si está en rojo."""
    formas = [[(x * k, y * k) for x, y in t] for t in _puntos(trazo)]
    xs, ys = zip(*sum(formas, []))
    x0, y0 = int(min(xs)), int(min(ys))
    tam = [int(max(xs)) - x0 + 2, int(max(ys)) - y0 + 2]
    formas = [[(x - x0, y - y0) for x, y in t] for t in formas]
    suyo, rio = _tinta(formas, tam), agua.crop((x0, y0, x0 + tam[0], y0 + tam[1])).tobytes()
    borde = _tinta(formas, tam, contorno) if contorno else bytes(len(suyo))
    return sum(suyo) / MUESTRAS ** 2, sum(s and (b or not r) for s, r, b in zip(suyo, rio, borde)) / MUESTRAS ** 2


def _a_la_vista(ancho_px: int, contorno: float) -> dict[str, tuple[float, float]]:
    publico = RAIZ / "public/assets"
    mapa = json.loads((publico / "peru-map.json").read_text(encoding="utf-8"))
    k = ancho_px * MUESTRAS / mapa["width"]
    agua = _agua(mapa, k)
    distritos = (json.loads((publico / f"distritos/{d}.json").read_text(encoding="utf-8"))["districts"] for d in DEPTOS)
    return {codigo: _de_uno(trazo, agua, k, contorno) for suyos in distritos for codigo, trazo in suyos.items()}


def test_un_rio_no_esconde_un_distrito_en_rojo():
    """Corrales (Tumbes), a 400 px de ancho, se quedaba con menos de la mitad de su rojo; a 180 px, el ancho de un teléfono, con nada."""
    grosor = _grosor(".tb-sobre path")
    sin, con = _a_la_vista(400, 0), _a_la_vista(400, grosor)
    assert sin["240102"][1] < sin["240102"][0] / 2, "si ya no lo tapan, esta prueba no mide nada"
    assert len(con) == 1891 and [c for c, (son, ve) in con.items() if ve < son / 2] == []
    son, ve = _a_la_vista(180, grosor)["240102"]
    assert ve > son / 2


class _Ign:
    """Un servicio que dice tener ``total`` y da páginas más cortas que las pedidas."""

    def __init__(self, total: int, paginas: list[int]):
        self.total, self.paginas = total, paginas

    def __call__(self, pedido):
        import httpx

        if "robots" in pedido.url.path:
            return httpx.Response(404)
        if "returnCountOnly" in pedido.url.params:
            return httpx.Response(200, json={"count": self.total})
        return httpx.Response(200, json={"features": [{}] * (self.paginas.pop(0) if self.paginas else 0)})


def _baja(monkeypatch, carpeta, ign):
    import httpx

    monkeypatch.setattr(brt, "CAPAS", {"rios": brt.CAPAS["rios"]})
    monkeypatch.setattr(brt, "PAUSA_S", 0)
    monkeypatch.setattr(brt.Robots, "pace", lambda *_: None)
    with httpx.Client(transport=httpx.MockTransport(ign)) as client:
        brt.descarga(client, carpeta)


def test_una_pagina_corta_no_es_el_final_y_las_viejas_se_borran(monkeypatch, tmp_path):
    (tmp_path / "rios-009000.json").write_text("{}", encoding="utf-8")
    _baja(monkeypatch, tmp_path, _Ign(5, [2, 2, 1]))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["rios-000000.json", "rios-000002.json", "rios-000004.json"]


def test_si_el_ign_corta_la_descarga_la_herramienta_falla(monkeypatch, tmp_path):
    with pytest.raises(SystemExit, match="2 de 5"):
        _baja(monkeypatch, tmp_path, _Ign(5, [2]))


BOTON = "[data-cauces]"


@pytest.mark.browser
def test_el_boton_dibuja_los_rios_y_al_acercar_salen_las_quebradas_y_no_pinta_un_aviso(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    assert page.locator(".tb-cauces").count() == 0
    antes = page.locator("[data-aparte='mapa'] path[data-depto]").evaluate_all("l => l.map(x => x.getAttribute('class'))")
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-cauces .tb-rio", state="attached")
    assert page.locator(BOTON).get_attribute("aria-pressed") == "true"
    assert page.locator("[data-aparte='mapa'] path[data-depto]").evaluate_all("l => l.map(x => x.getAttribute('class'))") == antes
    pie = page.locator(".tb-pie-cauces").inner_text()  # lo primero que se ve, antes de tocar un departamento
    assert "No indican que hoy haya un aviso" in pie and "sin fecha de edición publicada" in pie
    page.locator("[data-aparte='mapa'] path[data-depto='20']").click()  # los ríos no se comen el toque
    page.wait_for_selector(".tb-cauces .tb-qda", state="attached")
    pie = page.locator(".tb-pie-cauces").inner_text()
    assert "No indican que hoy haya un aviso" in pie and "Río corto o quebrada" in pie
    assert f"Solo cauces con nombre y de {_doc('20')['desde']} km o más: faltan quebradas conocidas" in pie
    page.locator(BOTON).click()
    assert page.locator(".tb-cauces, .tb-pie-cauces").count() == 0


@pytest.mark.browser
def test_los_rios_siguen_al_pasar_el_dengue_de_casos_a_por_habitante(abre, dia_29):  # noqa: F811
    page, _ = abre(dia_29, periodo="temporada", ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    page.locator("[data-capa='enfermedades'], [data-capa='dengue']").first.click()
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-cauces .tb-rio", state="attached")
    assert page.locator("path.tb-lider").get_attribute("data-depto") == "15"  # el que tiene más conserva su borde
    assert page.evaluate(ENCIMADOS) == [] and page.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0
    page.locator("[data-gente]").click()
    page.wait_for_selector("[data-gente][aria-pressed='true']")
    assert page.locator(".tb-cauces .tb-rio").count() > 0 and page.locator(BOTON).get_attribute("aria-pressed") == "true"


TAPADO = """() => { const svg = document.querySelector("[data-aparte='mapa'] svg"), r = svg.getBoundingClientRect(), m = svg.getScreenCTM().inverse();
  const orillas = [...svg.querySelectorAll('.tb-orilla')], suelo = [...svg.querySelectorAll('path')].filter((p) => !p.closest('.tb-cauces'));
  let son = 0, tapa = 0;
  for (let x = r.left; x < r.right; x += 3.5) for (let y = r.top; y < r.bottom; y += 3.5) {
    const p = new DOMPoint(x, y).matrixTransform(m);
    if (!suelo.some((e) => e.isPointInFill(p))) continue;
    son += 1; tapa += orillas.some((e) => e.isPointInStroke(p)); }
  return tapa / son; }"""


@pytest.mark.browser
@pytest.mark.parametrize("letra", ["browser", "browser_letras_anchas"])
def test_los_cauces_dejan_ver_el_color_del_departamento(abre, request, dia_29, letra):  # noqa: F811
    # El 29 de diciembre, a 1366 × 768, los cauces y su borde tapaban el 70 % de Lima. Con la letra ancha el mapa queda más bajo y se tapa más:
    # en GitHub, Loreto pasó de 41 a 47 %.
    page, _ = abre(dia_29, periodo="temporada", nav=request.getfixturevalue(letra), ancho=1366, alto=768,
                   ahora=datetime(2026, 12, 29, 18, 20, tzinfo=timezone.utc))
    page.locator("[data-capa='enfermedades'], [data-capa='dengue']").first.click()
    page.locator(BOTON).click()
    tapado = {}
    for depto in ("15", "01", "08", "16", "17", "21"):  # Lima, y los que más se tapaban
        page.locator(f"[data-aparte='mapa'] path[data-depto='{depto}']").dispatch_event("click")
        page.wait_for_selector("[data-aparte='mapa'] svg:not(:has([data-depto])) .tb-cauces", state="attached")
        tapado[depto] = page.evaluate(TAPADO)
        page.locator("[data-pais]").click()
    assert {d: v for d, v in tapado.items() if v > 0.42} == {}
    assert max(tapado["16"], tapado["17"]) <= 0.38  # con margen: la letra de GitHub no es la de aquí


TRAZOS = """() => Object.fromEntries(['orilla-f', 'orilla-g', 'qda', 'rio', 'rio-a'].map((k) => {
  const e = document.querySelector(`.tb-cauces .tb-${k}`), s = getComputedStyle(e);
  return [k, { color: s.stroke, ancho: parseFloat(s.strokeWidth), opaco: s.strokeOpacity, orden: [...e.parentNode.children].indexOf(e) }];
}))"""


@pytest.mark.browser
@pytest.mark.parametrize("tema", ["light", "dark"])
def test_cada_cauce_lleva_debajo_un_borde_que_lo_separa_de_cualquier_color(abre, dia_real, tema):  # noqa: F811
    # Contra el relleno el azul no llega a 3:1 en los tonos oscuros ni en el rojo; contra su borde, sí (WCAG 1.4.11).
    page, _ = abre(dia_real)
    page.evaluate("t => { document.documentElement.dataset.theme = t; }", tema)
    page.locator(BOTON).click()
    page.locator("[data-aparte='mapa'] path[data-depto='20']").click()
    page.wait_for_selector(".tb-cauces .tb-qda", state="attached")
    v = page.evaluate(TRAZOS)
    for linea, orilla in (("qda", "orilla-f"), ("rio", "orilla-g"), ("rio-a", "orilla-f")):
        colores = [_rgb("rgba(" + ",".join([*re.findall(r"[\d.]+", v[k]["color"])[:3], "1)"])) for k in (linea, orilla)]
        assert _contrast(*colores) >= 3, (linea, v[linea], v[orilla])
        assert v[linea]["opaco"] == "1" and v[orilla]["orden"] < v[linea]["orden"]
        assert v[orilla]["ancho"] >= v[linea]["ancho"] + 1.5, linea


@pytest.mark.browser
def test_el_puntero_llega_al_nombre_de_una_quebrada(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    page.locator(BOTON).click()
    page.locator("[data-aparte='mapa'] path[data-depto='20']").click()
    page.wait_for_selector(".tb-cauces .tb-qda", state="attached")
    nombres = page.evaluate("""() => [...document.querySelectorAll('.tb-cauces .tb-toca')].map((e) => {
      const p = e.getPointAtLength(e.getTotalLength() / 2).matrixTransform(e.getScreenCTM());
      return document.elementFromPoint(p.x, p.y)?.closest('.tb-toca')?.querySelector('title')?.textContent;
    }).filter(Boolean)""")
    quebradas = {n for n, _ in _doc("20")["quebradas"]}
    assert len(quebradas & set(nombres)) > len(quebradas) / 2


@pytest.mark.browser
@pytest.mark.parametrize("depto", [None, "20"])
def test_en_modo_sala_se_ve_que_no_son_avisos_y_entra_en_el_televisor(abre, dia_real, depto):  # noqa: F811
    page, _ = abre(dia_real)
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.locator(BOTON).click()
    if depto:
        page.locator(f"[data-aparte='mapa'] path[data-depto='{depto}']").click()
    page.wait_for_selector(f".tb-cauces .tb-{'qda' if depto else 'rio'}", state="attached")
    page.locator("[data-sala]").click()
    pie = page.locator(".tb-pie-cauces")
    assert pie.is_visible() and "No indican que hoy haya un aviso" in pie.inner_text() and "IGN" in pie.inner_text()
    assert not depto or "faltan quebradas conocidas" in pie.inner_text()
    # nada lo recorta: su final está dentro de la tarjeta del mapa y de la pantalla
    abajo, tarjeta = pie.evaluate("e => [e.getBoundingClientRect().bottom, e.closest('.tb-panel').getBoundingClientRect().bottom]")
    assert abajo <= min(tarjeta, 1080)
    # y los nombres no tapan el mapa: medían 24 unidades de un dibujo de unas 100
    alto, letra = page.locator("[data-aparte='mapa'] svg.tb-mapa-svg").evaluate("e => [e.viewBox.baseVal.height, parseFloat(getComputedStyle(e.querySelector('text')).fontSize)]")
    assert letra < alto * 0.05


@pytest.mark.browser
def test_en_el_callao_el_nombre_no_tapa_los_rios(abre, dia_real):  # noqa: F811
    # El borde del nombre medía 3 unidades de un dibujo que tiene 12 de alto: tapaba la mitad del Callao y el Chillón.
    page, _ = abre(dia_real)
    page.locator("[data-aparte='mapa'] path[data-depto='07']").dispatch_event("click")
    page.wait_for_selector("[data-aparte='mapa'] svg[aria-label^='Mapa de Callao']", state="attached")
    borde, alto = page.locator("[data-aparte='mapa'] svg.tb-mapa-svg text").first.evaluate("e => [parseFloat(getComputedStyle(e).strokeWidth), e.ownerSVGElement.viewBox.baseVal.height]")
    assert borde < alto * 0.04


@pytest.mark.browser
def test_si_los_distritos_no_llegan_el_pie_habla_del_pais_que_se_ve(abre, dia_real):  # noqa: F811
    page, _ = abre(dia_real)
    page.route("**/distritos/**", lambda r: r.fulfill(status=503, body=""))
    page.locator("[data-aparte='mapa'] path[data-depto='20']").click()
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-cauces .tb-rio", state="attached")
    pie = page.locator(".tb-pie-cauces").inner_text()
    assert "Ríos principales" in pie and "Río corto o quebrada" not in pie


@pytest.mark.browser
@pytest.mark.parametrize(("estado", "cuerpo"), [(503, ""), (200, "{}")], ids=["no-responde", "con-otra-forma"])
def test_si_los_rios_no_cargan_lo_dice_y_el_mapa_sigue(abre, dia_real, estado, cuerpo):  # noqa: F811
    page, _ = abre(dia_real)
    page.route("**/capas/rios/*.json", lambda r: r.fulfill(status=estado, body=cuerpo, content_type="application/json"))
    page.locator(BOTON).click()
    page.wait_for_selector(".tb-pie-cauces:has-text('no cargaron')")
    assert page.locator("[data-aparte='mapa'] path[data-depto]").count() == 25
