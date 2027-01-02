"""Las segundas fuentes. Las cifras con que se comparan son las que dio la primera: el SIEA, leído el 31 de diciembre de 2026, y el BCRP.

``gran-mercado-*.txt`` es el texto de cuatro reportes de verdad (lunes 28 a jueves 31 de diciembre de 2026); ``inei-ipc-2026-11.xlsx``, el Excel tal como vino, sin los nombres de quienes lo editaron."""

import gzip
import json
import re
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

from enso.cadenas import datos_boletin, datos_diario, datos_ipc
from enso.cadenas.refresco import Clave, Dato, FuenteCambio, escribe
from enso.tablero.ext_base import FuenteCaida
from tools import cadenas_respaldo as respaldo

FIX = Path(__file__).parent / "fixtures" / "cadenas"
#: El índice del INEI viene en un Excel. El trabajo general de GitHub no instala openpyxl; «tablero-cadenas» sí, y comprueba que está.
con_excel = pytest.mark.usefixtures("excel")
XLSX = (FIX / "inei-ipc-2026-11.xlsx").read_bytes()
LUNES, JUEVES = date(2026, 12, 28), date(2026, 12, 31)
TEXTOS = {d: (FIX / f"gran-mercado-{d}.txt").read_text(encoding="utf-8") for d in (LUNES + timedelta(days=n) for n in range(4))}
FIJO = datos_diario.de_json(json.loads(gzip.decompress(respaldo.FIJO.read_bytes())))


@pytest.fixture
def excel():
    pytest.importorskip("openpyxl")


def series(textos=TEXTOS, hasta=JUEVES):
    filas = datos_boletin.series({d: datos_boletin.renglones(t, d) for d, t in textos.items()}, FIJO, hasta)
    return {a: {(f.serie, str(f.fecha)): f.valor for f in suyas} for a, suyas in filas.items()}


@pytest.fixture(scope="module")
def todo():
    return series()


# --- El reporte del Gran Mercado --------------------------------------------------------------------------------------------

def test_un_reporte_trae_sus_72_variedades_y_los_dos_puntos_no_son_un_cero():
    filas = {r.variedad: r for r in datos_boletin.renglones(TEXTOS[JUEVES], JUEVES)}
    ayer = JUEVES - timedelta(days=1)
    assert len(filas) == 72
    assert filas["Papa Blanca"] == ("Papa Blanca", {ayer: 1646, JUEVES: 1349}, {ayer: 4.33, JUEVES: 5.38})
    assert filas["Zanahoria"].precio[JUEVES] == 1.5, "97,50 el saco de 65 kilos"
    assert filas["Papa Canchan"].toneladas == {JUEVES: 47}, "la nota al pie no es parte del nombre, y la víspera no entró"
    assert filas["Papa Huamantanga"].toneladas == {}


def test_el_nombre_que_el_pdf_pego_al_titulo_se_lee():
    """El del 16 de diciembre de 2026 vino así."""
    pegado = re.sub(r"\n\s*jueves\s*\nAcelga", "\njueve\nsAcelga", TEXTOS[JUEVES])
    assert "sAcelga" in pegado
    assert datos_boletin.renglones(pegado, JUEVES) == datos_boletin.renglones(TEXTOS[JUEVES], JUEVES)


@pytest.mark.parametrize("texto, dice", [(TEXTOS[LUNES], "no lleva la fecha"), (TEXTOS[JUEVES][:2500], "su cuadro cambió")])
def test_un_reporte_de_otro_dia_o_cortado_no_entra(texto, dice):
    with pytest.raises(FuenteCambio, match=dice):
        datos_boletin.renglones(texto, JUEVES)


#: Lo que dio el SIEA.
TONELADAS = {"papa": (1284, 779, 2093, 1923), "limon": (78, 544, 67, 361), "cebolla": (145, 535, 696, 459), "tomate": (230, 161, 229, 255), "zanahoria": (413, 177, 467, 438)}
PRECIOS = {"papa": (4.39545, 4.42996, 4.47131), "papa.papa-blanca": (4.25, 4.28, 4.33), "limon": (1.77899, 2.00719, 5.54486), "cebolla": (2.68962, 3.12339, 3.14236),
           "tomate": (3.89, 3.98, 4.21), "zanahoria": (2.23, 2.12, 2.38)}


@pytest.mark.parametrize("que", TONELADAS)
def test_las_toneladas_son_las_del_siea_y_el_lunes_dice_las_del_domingo(todo, que):
    suyas = {d: t for (s, d), t in todo["siea-ingreso"].items() if s == f"ingreso.{que}"}
    assert suyas == pytest.approx(dict(zip(("2026-12-27", "2026-12-28", "2026-12-29", "2026-12-30"), TONELADAS[que])), abs=1.01)


@pytest.mark.parametrize("que", PRECIOS)
def test_los_precios_son_los_del_siea_y_el_domingo_sin_sabado_no_tiene(todo, que):
    suyos = {d: p for (s, d), p in todo["siea-precio-lima"].items() if s == f"precio-mayor.{que}"}
    assert suyos == pytest.approx(dict(zip(("2026-12-28", "2026-12-29", "2026-12-30"), PRECIOS[que])), rel=0.002)


def test_lo_que_el_reporte_no_dice_entero_no_sale(todo):
    """El olluco redondo no está en el cuadro: con lo que hay, el olluco saldría con 28 % menos. El arroz entra por otro mercado."""
    salen = {s.split(".")[1] for s, _ in todo["siea-ingreso"]}
    assert set(todo) == {"siea-ingreso", "siea-ingreso-variedad", "siea-precio-lima"}, "sin origen: el reporte no lo trae y saldría en cero"
    assert "Olluco" in TEXTOS[JUEVES] and not salen & {"olluco", "hierbas", "calabaza", "arroz", "mango"}
    assert len(salen) == 40


def test_si_falta_el_renglon_de_una_papa_ese_dia_no_hay_papa():
    sin_yungay = {**TEXTOS, date(2026, 12, 30): re.sub(r"Papa Yungay.*\n", "", TEXTOS[date(2026, 12, 30)])}
    con_el_jueves, sin_el_jueves = series(sin_yungay), series({d: t for d, t in sin_yungay.items() if d < JUEVES})
    assert con_el_jueves["siea-ingreso"]["ingreso.papa", "2026-12-30"] == pytest.approx(1923, abs=1.01), "el reporte del jueves también dice las del miércoles"
    assert ("ingreso.papa", "2026-12-30") not in sin_el_jueves["siea-ingreso"]
    assert ("ingreso.limon", "2026-12-30") in sin_el_jueves["siea-ingreso"]


def test_un_reporte_incompleto_no_borra_lo_que_ya_dijo_el_de_la_vispera():
    """El del martes vino sin una papa: del lunes ya habló entero el suyo."""
    martes = date(2026, 12, 29)
    sale = series({LUNES: TEXTOS[LUNES], martes: re.sub(r"Papa Yungay.*\n", "", TEXTOS[martes])}, hasta=martes)
    assert sale["siea-ingreso"]["ingreso.papa", "2026-12-28"] == pytest.approx(779, abs=1.01)


def test_si_dos_reportes_hablan_del_mismo_dia_vale_el_mas_nuevo():
    corregido = {**TEXTOS, JUEVES: TEXTOS[JUEVES].replace("Papa Blanca 1646 ", "Papa Blanca 1746 ")}
    antes, ahora = (series(t)["siea-ingreso"]["ingreso.papa", "2026-12-30"] for t in (TEXTOS, corregido))
    assert ahora - antes == 100


def test_una_variedad_nueva_se_dice_y_no_entra():
    texto = TEXTOS[JUEVES].replace("Papa Huayro ", "Papa Marciana ")
    assert datos_boletin.desconocidas({JUEVES: datos_boletin.renglones(texto, JUEVES)}, FIJO) == ["Papa Marciana"]
    assert datos_boletin.desconocidas({JUEVES: datos_boletin.renglones(TEXTOS[JUEVES], JUEVES)}, FIJO) == []


# --- El índice, del INEI -----------------------------------------------------------------------------------------------------

@con_excel
def test_el_excel_del_inei_da_el_indice_del_bcrp():
    """La de julio de 2024 es la única de las 96 que difiere, y en el cuarto decimal."""
    filas = datos_ipc.filas(XLSX)
    bcrp = {"2018-12-01": 90.4219, "2021-11-01": 99.2232, "2021-12-01": 100, "2024-06-01": 113.7294, "2024-07-01": 113.9981, "2026-11-01": 122.863}
    assert len(filas) == 96
    assert {m: filas[Clave("ipc.lima", "15", m)].valor for m in bcrp} == pytest.approx(bcrp, abs=0.00011)
    assert filas[Clave("ipc.lima", "15", "2026-11-01")].publicado == "2026-12-01"


def test_la_pagina_del_inei_lleva_a_un_solo_excel():
    uno = '<a href="/media/MenuRecursivo/indices_tematicos/n01_indice-precios_al_consumidor-lm_nov26.xlsx">'
    otro = '<a href="/media/MenuRecursivo/indices_tematicos/n02_indice-precios_al_consumidor-nac_nov26.xlsx">'
    assert datos_ipc.enlace(uno + otro + uno).endswith("/n01_indice-precios_al_consumidor-lm_nov26.xlsx")
    for pagina in (otro, uno + uno.replace("nov26", "dic26")):
        with pytest.raises(FuenteCambio, match="se esperaba uno"):
            datos_ipc.enlace(pagina)


@con_excel
def test_otra_base_no_pasa_por_la_misma():
    from io import BytesIO

    from openpyxl import load_workbook
    libro, sale = load_workbook(BytesIO(XLSX)), BytesIO()
    next(h for h in libro.worksheets if "2021" in h.title).title = "Base Dic2027"
    libro.save(sale)
    with pytest.raises(FuenteCambio, match="cambiado de base"):
        datos_ipc.filas(sale.getvalue())


# --- La red -------------------------------------------------------------------------------------------------------------------

MES = '<a class="leading-6 font-bold" href="/institucion/midagri/informes-publicaciones/{}-reporte-de-ingreso-y-precios-en-el-gran-mercado-mayorista-de-lima-gmml-{}">'
LISTA = MES.format(8885675, "diciembre-2026") + MES.format(8779792, "noviembre-2026") + MES.format(8540865, "setiembre-2026")
PDF = "https://cdn.www.gob.pe/uploads/document/file/112{0:%d}/8885675-reporte-de-ingreso-y-precios-en-el-gran-mercado-mayorista-de-lima-{0:%d-%m-%Y}.pdf"
DICIEMBRE = "".join(f'<a href="{PDF.format(d)}?v=1798734999">' for d in (date(2026, 12, 2), *TEXTOS))


@pytest.fixture
def red(monkeypatch):
    """Una red de mentira con páginas de verdad: anota lo que se pidió. ``rotas``: lo que responde 403."""
    pedidas, rotas = [], set()

    def responde(r: httpx.Request) -> httpx.Response:
        url = str(r.url)
        pedidas.append(url)
        if any(x in url for x in rotas):
            return httpx.Response(403, text="no")
        if url.endswith(".pdf"):
            m = re.search(r"(\d\d)-(\d\d)-(\d{4})\.pdf", url)
            return httpx.Response(200, text=TEXTOS[date(int(m[3]), int(m[2]), int(m[1]))])
        if url.endswith(".xlsx"):
            return httpx.Response(200, content=XLSX)
        inei = '<a href="/media/MenuRecursivo/indices_tematicos/n01_indice-precios_al_consumidor-lm_nov26.xlsx">'
        return httpx.Response(200, text=inei if "inei" in url else LISTA if "colecciones" in url else DICIEMBRE)
    monkeypatch.setattr(respaldo, "pdf_text", lambda b: b.decode())
    monkeypatch.setattr(respaldo.time, "sleep", lambda s: None)
    with httpx.Client(transport=httpx.MockTransport(responde)) as cliente:
        yield cliente, pedidas, rotas


def test_se_piden_solo_los_dias_que_hacen_falta(red):
    cliente, pedidas, _ = red
    filas = {a: list(f) for a, f in respaldo.lee_boletin(cliente, date(2026, 12, 30), date(2027, 1, 1)).items()}
    assert [u[-14:-4] for u in pedidas if u.endswith(".pdf")] == ["28-12-2026", "29-12-2026", "30-12-2026", "31-12-2026"], "cinco días de margen, y nada del 2"
    assert sum("informes-publicaciones" in u for u in pedidas) == 1, "solo la página de diciembre; la de enero todavía no existe y no es una falla"
    assert {str(f.fecha) for f in filas["siea-ingreso"]} == {"2026-12-30", "2026-12-31"}


def test_la_pregunta_corta_no_baja_ningun_reporte_y_cambia_cuando_bajarlos_traeria_algo_mas(red):
    """El del jueves 31 dice lo de ese día, que recién se cuenta el viernes. Y el viernes, feriado, no sale ninguno."""
    cliente, pedidas, _ = red
    miercoles, jueves, viernes, sabado = (respaldo.marca_boletin(cliente, date(2026, 12, 30), JUEVES + timedelta(days=n)) for n in range(-1, 3))
    assert [u for u in pedidas if u.endswith(".pdf")] == [] and len(pedidas) == 8
    assert [x.rsplit(", ", 1)[0] for x in (miercoles, jueves)] == ["3 reportes, sirven hasta el 2026-12-29", "4 reportes, sirven hasta el 2026-12-30"]
    assert viernes == sabado == jueves.replace("2026-12-30", "2026-12-31")


def test_la_pregunta_corta_cambia_si_reemplazan_un_reporte(red, monkeypatch):
    antes = respaldo.marca_boletin(red[0], date(2026, 12, 30), JUEVES)
    monkeypatch.setitem(globals(), "DICIEMBRE", DICIEMBRE.replace("file/11231/", "file/99931/"))
    despues = respaldo.marca_boletin(red[0], date(2026, 12, 30), JUEVES)
    assert despues != antes and despues.rsplit(", ", 1)[0] == antes.rsplit(", ", 1)[0]


def test_sin_reportes_de_esos_dias_lo_dice_y_un_rechazo_no_se_insiste(red):
    cliente, pedidas, rotas = red
    with pytest.raises(FuenteCaida, match="no hay reportes"):
        respaldo.boletines(cliente, date(2027, 1, 1), date(2027, 1, 2))
    rotas.add("colecciones")
    pedidas.clear()
    with pytest.raises(FuenteCaida) as e:
        respaldo.boletines(cliente, LUNES, JUEVES)
    assert "HTTP 403" in e.value.tecnico and len(pedidas) == 1


def test_si_las_paginas_dejan_de_decir_su_mes_el_error_es_de_forma():
    """No es que falten reportes: hay que cambiar el programa."""
    with pytest.raises(FuenteCambio, match="ya no trae páginas con su mes"):
        respaldo._paginas(MES.format(8885675, "2026"), LUNES, JUEVES)


@pytest.mark.parametrize("pagina, mes", [("…-gmml-setiembre-2026", (2026, 9)), ("…-gmml-septiembre-2026", (2026, 9)), ("…-gmml-enero-2027", (2027, 1)), ("…-gmml-2026", None)])
def test_de_que_mes_es_cada_pagina(pagina, mes):
    assert respaldo._mes(pagina) == mes


# --- ¿Siguen diciendo lo mismo? --------------------------------------------------------------------------------------------

def _deja(carpeta: Path, todo: dict, cambia=lambda s, v: v) -> Path:
    """La carpeta con lo que dio la primera fuente."""
    for a in ("siea-ingreso", "siea-precio-lima"):
        escribe(carpeta / f"{a}.csv.gz", {Clave(s, "lima-mayor", d): Dato(cambia(s, v), d) for (s, d), v in todo[a].items()})
    escribe(carpeta / "bcrp-ipc.csv.gz", datos_ipc.filas(XLSX))
    return carpeta


@con_excel
def test_si_las_dos_dicen_lo_mismo_el_respaldo_sirve(red, todo, tmp_path):
    vistos = list(respaldo.revisa(red[0], _deja(tmp_path, todo), LUNES, JUEVES))
    assert [sirve for sirve, _ in vistos] == [True] * 3
    assert vistos[2][1] == "bcrp-ipc: 96 de 96 cifras iguales"


@con_excel
def test_si_una_se_aparta_dice_cual_y_las_otras_se_revisan_igual(red, todo, tmp_path):
    datos = _deja(tmp_path, todo, lambda s, v: v * 1.05 if s.startswith("precio-mayor.papa") else v)
    vistos = dict(zip(("toneladas", "precios", "indice"), respaldo.revisa(red[0], datos, LUNES, JUEVES)))
    assert [vistos[k][0] for k in vistos] == [True, False, True]
    assert "precio-mayor.papa del 2026-12-28" in vistos["precios"][1]
    red[2].add("inei.gob.pe")
    ultimo = list(respaldo.revisa(red[0], datos, LUNES, JUEVES))[-1]
    assert not ultimo[0] and "HTTP 403" in ultimo[1]


@pytest.mark.parametrize("archivo, respaldo_, primera, sirve", [
    ("siea-ingreso", 124.0, 125.0, True), ("siea-ingreso", 3980.0, 4000.0, True), ("siea-ingreso", 124.0, 131.0, False),
    ("siea-precio-lima", 0.39, 0.40, True), ("siea-precio-lima", 5.0, 5.04, True), ("siea-precio-lima", 0.39, 0.41, False)])
def test_cuanto_se_pueden_apartar(archivo, respaldo_, primera, sirve):
    """El reporte redondea a toneladas enteras y a céntimos: en lo chico manda el redondeo, en lo grande, el 1 %."""
    claves = [Clave("x.y", "lima-mayor", f"2026-12-{d:02}") for d in range(1, 31)]
    assert respaldo.compara(archivo, dict.fromkeys(claves, respaldo_), dict.fromkeys(claves, Dato(primera, "")))[0] is sirve


def test_con_pocas_cifras_en_comun_no_se_da_por_bueno():
    clave = Clave("ingreso.papa", "lima-mayor", "2026-12-30")
    assert respaldo.compara("siea-ingreso", {clave: 1923.0}, {clave: Dato(1923.0, "2027-01-04")}) == (
        False, "siea-ingreso: solo 1 cifras en común; con menos de 20 no se sabe si el respaldo sirve")
