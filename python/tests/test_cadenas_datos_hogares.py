"""Los dos informes de cada tres meses del INEI sobre la gente. Las cifras que se esperan se copiaron a mano de los PDF: «Condiciones de vida», punto 5, de los terceros trimestres de 2025 y 2026;
«Mercado laboral», cuadros 1.10 y 06, del tercer trimestre de 2026. El promedio de doce meses se sacó aparte, con una calculadora.
«Informe de precios» de octubre de 2026 y enero de 2027, Lima, alimentos y bebidas no alcohólicas: 3,87 en setiembre y 13,22 en diciembre."""

import json
from copy import deepcopy
from datetime import date
from pathlib import Path

import httpx
import pytest

pytest.importorskip("numpy")

from enso.cadenas import arrastre, documento  # noqa: E402
from enso.cadenas import datos_hogares as d  # noqa: E402
from enso.cadenas import datos_inei  # noqa: E402
from enso.cadenas.refresco import FuenteCambio  # noqa: E402
from enso.tablero.alimentos_refresco import Falla  # noqa: E402
from tools import cadenas_refresca as t  # noqa: E402

LEIDO = json.loads((Path(__file__).parent / "fixtures" / "cadenas" / "inei-gente.json").read_text(encoding="utf-8"))
INFORMES = json.loads((Path(__file__).parent / "fixtures" / "cadenas" / "inei-informes.json").read_text(encoding="utf-8"))["precios"]
PRECIOS, LOS_PRECIOS = {"2026-09": LEIDO["precios"]["2026-09"], "2026-12": INFORMES["2026-12"]["hojas"]}, "".join(LEIDO["lista"]["precios"])
LISTAS = {d.VIDA.pagina: "".join(LEIDO["lista"]["vida"]), d.TRABAJO.pagina: "".join(LEIDO["lista"]["trabajo"])}
HOY, SETIEMBRE, UN_ANO_ANTES = date(2027, 1, 1), date(2026, 9, 1), date(2025, 9, 1)
SUBIA = {"2026-09": 3.87, None: 13.22}


def _sube(sube=None):
    """De diciembre, que era el último, y de setiembre, que es cuando acaba la encuesta."""
    return lambda mes: (mes or date(2026, 12, 1), {**SUBIA, **(sube or {})}[mes and f"{mes:%Y-%m}"])


DE_QUE = {"vida": (d.VIDA, lambda trae, hay: d.vida(trae, hay, _sube())), "trabajo": (d.TRABAJO, d.trabajo)}


def _lee(que, cambia=None, hay=None):
    """``cambia``: el mes del informe, lo que se busca en sus hojas y lo que se pone."""
    de, lee = DE_QUE[que]

    def trae(x):
        mes, hojas = f"{x.mes:%Y-%m}", LEIDO[que][f"{x.mes:%Y-%m}"]
        if cambia and cambia[0] == mes:
            assert any(cambia[1] in h for h in hojas), "la prueba ya no cambia nada"
            return [h.replace(*cambia[1:]) for h in hojas]
        return hojas
    (x,) = lee(trae, hay or d.informes(LISTAS[de.pagina], de))["ultimos"]
    return x


# --- La lista -----------------------------------------------------------------------------------------------------------------

def test_la_lista_dice_que_meses_mide_cada_informe():
    """Los títulos cambian de forma: «III Trimestre 2026», «Enero - Febrero - Marzo 2025», «Cuarto Trimestre del año 2023»."""
    vida, trabajo = (d.informes(LISTAS[x.pagina], x) for x in (d.VIDA, d.TRABAJO))
    assert [f"{m:%Y-%m}" for m in vida] == ["2024-12", "2025-03", "2025-09", "2025-12", "2026-03", "2026-06", "2026-09"]
    assert [f"{m:%Y-%m}" for m in trabajo] == ["2022-12", "2023-12", "2026-03", "2026-06", "2026-09"]
    assert vida[SETIEMBRE] == d.Informe("https://www.gob.pe/institucion/inei/informes-publicaciones/8974920-condiciones-de-vida-en-el-peru-iii-trimestre-2026", date(2026, 12, 24), SETIEMBRE)


def test_si_el_mas_nuevo_no_dice_de_cuando_es_se_detiene_y_uno_viejo_no():
    nuevo, viejo = "Perú: III Trimestre 2026<", "Octubre - Noviembre - Diciembre 2024<"
    assert SETIEMBRE in d.informes(LISTAS[d.VIDA.pagina].replace(viejo, "edición especial<"), d.VIDA)
    with pytest.raises(FuenteCambio, match="de qué trimestre es su último informe: «Condiciones de Vida en el Perú: edición especial»"):
        d.informes(LISTAS[d.VIDA.pagina].replace(nuevo, "Perú: edición especial<"), d.VIDA)
    with pytest.raises(FuenteCambio, match="ya no trae la lista de informes: https://www.gob.pe/institucion/inei/colecciones/6059"):
        d.informes("<html>Estamos en mantenimiento</html>", d.VIDA)


def test_el_pdf_se_toma_solo_del_sitio_del_estado():
    assert d.documento(LEIDO["pagina"]) == "https://cdn.www.gob.pe/uploads/document/file/11181361/8974920-04-informe-tecnico-condiciones-de-vida-iii-trimestre-2026.pdf"
    with pytest.raises(FuenteCambio, match="ya no trae el PDF"):
        d.documento(LEIDO["pagina"].replace("cdn.www.gob.pe", "cdn.www.gob.pe.otro.com"))


# --- El hambre ----------------------------------------------------------------------------------------------------------------

def test_cuanta_gente_vive_donde_la_comida_no_alcanza():
    x = _lee("vida")
    assert (x["caja"], x["valor"], x["unAnoAntes"], x["mes"], x["vence"]) == ("pobreza", 37.9, 37.6, "2026-09", "2027-03-31")
    assert x["dice"] == ("De julio a setiembre de 2026, 38 de cada 100 personas vivían en casas donde la comida no da las calorías que necesitan. Un año antes, casi las mismas. "
                         "En Lima, la comida subía 4 % al año en setiembre y 13 % en diciembre. Lo de octubre a diciembre sale en marzo.")


@pytest.mark.parametrize("sube, dice", [({None: 0.5}, "casi las mismas. En Lima, la comida subía 4 % al año en setiembre y 1 % en diciembre. Lo de octubre"),
                                        ({None: 0.4}, "casi las mismas. Lo de octubre"), ({"2026-09": -3.0}, "casi las mismas. Lo de octubre")])
def test_lo_que_subia_la_comida_va_solo_si_subia_entonces_y_sube_ahora(sube, dice):
    de = d.informes(LISTAS[d.VIDA.pagina], d.VIDA)
    (x,) = d.vida(lambda x: LEIDO["vida"][f"{x.mes:%Y-%m}"], de, _sube(sube))["ultimos"]
    assert dice in x["dice"]


@pytest.mark.parametrize("antes, dice", [("35,2", "Un año antes, 35."), ("35,3", "Un año antes, casi las mismas."), ("42,5", "Un año antes, 43.")])
def test_solo_dice_que_cambio_si_pasa_del_error(antes, dice):
    """37,9 menos 35,3 son 2,6 puntos: lo que puede moverse sola."""
    x = _lee("vida", ("2025-09", "el 37,6% de la población del país", f"el {antes}% de la población del país"))
    assert f" {dice} En Lima" in x["dice"] and x["unAnoAntes"] == float(antes.replace(",", "."))


@pytest.mark.parametrize("mes, busca, pone, dice", [
    ("2026-09", "el 37,9% de la población", "una parte de la población", "ya no dice cuánta gente tiene déficit calórico en 2026-09"),
    ("2026-09", "tercer trimestre del 2026", "segundo trimestre del 2026", "es de 2026-06 y se esperaba 2026-09"),
    ("2025-09", "tercer trimestre del 2025", "tercer trimestre del 2024", "es de 2024-09 y se esperaba 2025-09")])
def test_si_el_informe_de_vida_cambia_se_detiene_y_dice_que(mes, busca, pone, dice):
    with pytest.raises(FuenteCambio, match=dice):
        _lee("vida", (mes, busca, pone))


def test_sin_el_informe_de_hace_un_ano_no_compara_con_otro():
    hay = d.informes(LISTAS[d.VIDA.pagina], d.VIDA)
    del hay[UN_ANO_ANTES]
    with pytest.raises(FuenteCambio, match="no trae el informe de condiciones de vida de 2025-09"):
        _lee("vida", hay=hay)


# --- El trabajo ---------------------------------------------------------------------------------------------------------------

def test_cuanta_gente_trabaja_en_el_campo_la_pesca_y_la_mineria():
    """(4086,2 + 4274,3 + 4041,0 + 4084,4) contra (4091,4 + 4312,1 + 4203,9 + 4276,5). El trimestre solo, −4,5 %, no es esta cifra."""
    x = _lee("trabajo")
    assert (x["caja"], x["valor"], x["mes"], x["vence"]) == ("empleo", -2.4, "2026-09", "2027-02-28")
    assert x["dice"] == ("En los doce meses hasta setiembre de 2026 trabajaban en el campo, la pesca y la minería 4,1 millones de personas; en los doce anteriores, 4,2 millones.")


@pytest.mark.parametrize("total, campo, dice", [("17 302,0", "3 561,0", "4,0 millones de personas; en los doce anteriores, 4,2 millones."),
                                                ("17 285,0", "3 544,0", "4,0 millones de personas, 5,3 % menos que en los doce anteriores."),
                                                ("19 125,0", "5 384,0", "4,5 millones de personas, 5,6 % más que en los doce anteriores."),
                                                ("18 180,0", "4 439,0", "4,2 millones de personas, casi las mismas que en los doce anteriores.")])
def test_la_frase_del_trabajo_dice_mas_o_menos_solo_si_pasa_del_error(total, campo, dice):
    """Como si de abril a junio de 2026 hubiera trabajado otra cantidad de gente. La primera es 5,2 % menos: el error, justo."""
    assert _lee("trabajo", ("2026-09", "Abril-Mayo-Junio 17 782,0 4 041,0", f"Abril-Mayo-Junio {total} {campo}"))["dice"].endswith(f" {dice}")


@pytest.mark.parametrize("busca, pone, dice", [
    ("Julio-Agosto-Septiembre 17 973,2 4 084,4 1 544,8", "Julio-Agosto-Septiembre 17 973,2 1 544,8 4 084,4", "no dicen lo mismo del campo"),
    ("17 973,2 4 084,4", "17 973,2 4 184,4", "los grupos no suman el total: Julio-Agosto-Septiembre"),
    ("Octubre-Noviembre-Diciembre 17 834,8", "4T 17 834,8", "le falta 2025-12"),
    ("POBLACIÓN OCUPADA POR RAMA DE ACTIVIDAD, SEGÚN TRIMESTRE", "POBLACIÓN OCUPADA POR SEXO", "ya no trae la tabla de cada trimestre"),
    ("Agricultura/ Pesca/ Minería 4 276,5", "Sector primario 4 276,5", "no dicen lo mismo del campo")])
def test_si_el_informe_de_trabajo_cambia_se_detiene_y_dice_que(busca, pone, dice):
    with pytest.raises(FuenteCambio, match=dice):
        _lee("trabajo", ("2026-09", busca, pone))


# --- La ronda -----------------------------------------------------------------------------------------------------------------

def _cliente(de_la_red, pedidos):
    def responde(pedido):
        pedidos.append(url := str(pedido.url))
        cuerpo = next((v for k, v in de_la_red.items() if url.startswith(k)), None)
        return httpx.Response(503) if cuerpo is None else httpx.Response(200, content=cuerpo.encode())
    return httpx.Client(transport=httpx.MockTransport(responde))


def _fuente(que, red, hoy=HOY, pedidos=None):
    cliente = _cliente({datos_inei.PRECIOS.pagina: LOS_PRECIOS, **red}, [] if pedidos is None else pedidos)
    return t._vida(cliente, hoy) if que == "vida" else t._de_la_gente(cliente, hoy, "ultimos-trabajo", "INEI", *DE_QUE[que])


def _sitio():
    """Cada PDF de mentira dice de qué mes es."""
    sitio, precios, red = "https://cdn.www.gob.pe/uploads/document/file/", "https://www.inei.gob.pe/media/MenuRecursivo/boletines/", dict(LISTAS)
    for mes, x in d.informes(LISTAS[d.VIDA.pagina], d.VIDA).items():
        red |= {x.url: f'<a href="{sitio}{mes:%Y-%m}.pdf?v=1">', f"{sitio}{mes:%Y-%m}": f"{mes:%Y-%m}"}
    red |= {f"{precios}boletin-precios-set2026.pdf": "precios 2026-09", f"{precios}precios-al-consumidor-diciembre-2026.pdf": "precios 2026-12"}
    return sitio, precios, red


def _hojas(pdf):
    que, _, mes = pdf.decode().rpartition(" ")
    return (PRECIOS if que else LEIDO["vida"])[mes]


def test_la_ronda_mira_las_listas_y_baja_los_informes_solo_para_leerlos(monkeypatch):
    sitio, precios, red = _sitio()
    pedidos = []
    monkeypatch.setattr(t.datos_inei, "paginas", _hojas)
    f = _fuente("vida", red, pedidos=pedidos)
    assert f.marca() == f"2026-12-24 https://www.gob.pe/institucion/inei/informes-publicaciones/8974920-condiciones-de-vida-en-el-peru-iii-trimestre-2026 2027-01-01 {t._cuenta(t.DE_LA_GENTE)}"
    assert pedidos == [d.VIDA.pagina, datos_inei.PRECIOS.pagina]
    sale = f.lee()
    assert sale["ultimos"] == [_lee("vida")] and (f.id, f.hasta(sale)) == ("ultimos-vida", "2026-09-01")
    assert [x for x in pedidos if x.endswith(".pdf")] == [f"{sitio}2026-09.pdf", f"{sitio}2025-09.pdf", f"{precios}boletin-precios-set2026.pdf", f"{precios}precios-al-consumidor-diciembre-2026.pdf"]


def test_sin_el_informe_de_precios_de_entonces_se_detiene(monkeypatch):
    """Y con uno más nuevo, la pregunta corta cambia: la frase dice cuánto sube ahora."""
    monkeypatch.setattr(t.datos_inei, "paginas", _hojas)
    *_, red = _sitio()
    assert "01/10/2026" in LOS_PRECIOS and "01/01/2027" in LOS_PRECIOS
    with pytest.raises(FuenteCambio, match="ya no da el informe de precios de 2026-09"):
        _fuente("vida", {**red, datos_inei.PRECIOS.pagina: LOS_PRECIOS.replace("01/10/2026", "01/10/2025")}).lee()
    assert " 2027-02-01 " in _fuente("vida", {**red, datos_inei.PRECIOS.pagina: LOS_PRECIOS.replace("01/01/2027", "01/02/2027")}).marca()


@pytest.mark.parametrize("que, sirve, no", [("vida", date(2027, 3, 31), date(2027, 4, 1)), ("trabajo", date(2027, 2, 28), date(2027, 3, 1))])
def test_si_el_informe_que_tocaba_no_sale_el_estado_lo_dice(que, sirve, no):
    assert _fuente(que, LISTAS, sirve).marca()
    with pytest.raises(Falla, match="no da el informe que sigue. INEI.*: el último es del 2026-1[12]-[0-9]{2}, con datos hasta 2026-09"):
        _fuente(que, LISTAS, no).marca()


def test_lo_que_viene_con_el_codigo_es_lo_que_dicen_los_informes_y_cae_en_su_caja():
    partes = {que: json.loads((t.FIRMADAS / f"ultimos-{que}.json").read_text(encoding="utf-8")) for que in DE_QUE}
    assert {que: p["ultimos"] for que, p in partes.items()} == {que: [_lee(que)] for que in DE_QUE}
    junto = dict.fromkeys(documento.MISMO, [])
    for que, p in partes.items():
        junto = documento.une(junto, p, f"ultimos-{que}")
    cadena = json.loads((t.FIRMADAS / "arrastre.json").read_text(encoding="utf-8"))["arrastre"]
    (sale,) = arrastre.al_dia({"arrastre": deepcopy(cadena), "ultimos": junto["ultimos"]}, HOY.isoformat())["arrastre"]
    assert {c["id"]: c["ultimo"]["valor"] for c in sale["cajas"] if c.get("ultimo", {}).get("quien") == "INEI"} == {"empleo": -2.4, "pobreza": 37.9}
