"""Los dos informes mensuales del INEI. Las cifras que se esperan se copiaron a mano de los PDF: «Producción nacional» de diciembre, octubre, marzo y febrero de 2026, cuadro 1; «Informe de
precios» de enero de 2027, y de noviembre y marzo de 2026, variación porcentual en Lima. Con 40 informes (marzo de 2025 a diciembre de 2026), las 140 cifras fueron iguales a las que saca otro
lector de PDF (pdftotext)."""

import json
from copy import deepcopy
from datetime import date
from pathlib import Path

import httpx
import pytest

pytest.importorskip("numpy")

from enso.cadenas import datos_inei as d  # noqa: E402
from enso.cadenas import datos_ultimos, documento  # noqa: E402
from enso.cadenas.refresco import FuenteCambio  # noqa: E402
from enso.tablero.alimentos_refresco import Falla  # noqa: E402
from tools import cadenas_refresca as t  # noqa: E402

DE = Path(__file__).parent / "fixtures" / "cadenas"
LEIDO = json.loads((DE / "inei-informes.json").read_text(encoding="utf-8"))
PDF = (DE / "inei-precios-2026-12.pdf").read_bytes()
BCRP = json.loads((DE / "bcrp-produccion.json").read_text(encoding="utf-8"))
HOY = date(2027, 1, 1)


def _lee(que, mes, hojas=None, del_mes=None):
    de, lee = {"produccion": (d.PRODUCCION, d.produccion), "precios": (d.PRECIOS, d.precios)}[que]
    del_mes = date.fromisoformat(f"{del_mes or mes}-01")
    return lee(hojas or LEIDO[que][mes]["hojas"], d.Salida("https://www.inei.gob.pe/x.pdf", datos_ultimos.mas(del_mes, de.tarda), del_mes))["ultimos"]


def _cuentas(cajas):
    """Sin lo que dice de dónde salió."""
    return {x["caja"]: {k: v for k, v in x.items() if k not in ("quien", "url", "serie")} for x in cajas}


@pytest.mark.parametrize("mes, campo, pesca, pais", [("2026-10", (0.1, -9.7), (-23.7, -28.7), (3.0, 1.6)), ("2026-08", (1.4, 3.4), (-20.9, -17.3), (3.3, 3.2)),
                                                    ("2026-01", (4.8, 4.0), (0.2, -9.6), (3.4, 3.5)), ("2025-12", (4.8, 2.5), (2.9, 0.6), (3.4, 3.8))])
def test_de_cada_sector_los_doce_meses_y_el_mes_solo(mes, campo, pesca, pais):
    """En medio va lo que va del año, −29,35 en la pesca de octubre: no es ninguna de las dos. Enero no lo trae. En diciembre el año es los doce meses, y es la última columna."""
    assert {x["caja"]: (x["valor"], x["delMes"]) for x in _lee("produccion", mes)} == {"comida": campo, "pesca": pesca, "pbi": pais}


@pytest.mark.parametrize("mes, valor", [("2026-12", 13.2), ("2026-10", 6.0), ("2026-02", 4.0)])
def test_la_comida_es_la_de_lima_en_doce_meses(mes, valor):
    """Diciembre trae una columna menos. Octubre: la de todo el país, 5,54, va en una página de antes. Febrero: el lector del PDF partió la palabra, «AL IMENTOS»."""
    (x,) = _lee("precios", mes)
    assert (x["caja"], x["valor"], x["mes"]) == ("precios", valor, mes)


def test_lleva_lo_mismo_que_la_copia_del_banco_y_dice_de_donde_es():
    """El INEI imprime los doce meses; los del BCRP se suman aquí, de su índice. La industria, solo del BCRP."""
    leido = _lee("produccion", "2026-10")
    inei, banco = _cuentas(leido), _cuentas(datos_ultimos.arma(deepcopy(BCRP))["ultimos"])
    assert banco.keys() - inei.keys() == {"industria"} and inei == {k: banco[k] for k in inei}
    assert {x["quien"] for x in leido} == {"INEI"}


def test_la_frase_de_la_comida_se_entiende_sola():
    assert _lee("precios", "2026-12")[0]["dice"] == "En diciembre de 2026, la comida que se compra para la casa costaba en Lima 13,2 % más que un año antes."


def test_la_comida_va_en_la_unidad_de_lo_que_se_espera():
    """En la cadena quedan una al lado de la otra: «sobre 10 %» y «13,2 %» tienen que ser de la misma cuenta."""
    (cadena,) = json.loads((t.FIRMADAS / "arrastre.json").read_text(encoding="utf-8"))["arrastre"]
    assert _lee("precios", "2026-12")[0]["unidad"] == next(x for x in cadena["cajas"] if x["id"] == "precios")["unidad"]


def test_cada_uno_vence_cuando_termina_el_mes_en_que_tocaba_el_que_sigue():
    """La producción sale a los dos meses y los precios, al mes."""
    assert {x["vence"] for x in _lee("produccion", "2026-10")} == {"2027-01-31"} and [x["vence"] for x in _lee("precios", "2026-12")] == ["2027-02-28"]


# --- La lista -----------------------------------------------------------------------------------------------------------------

def test_se_toma_el_mas_nuevo_por_su_fecha_y_no_por_su_nombre():
    """«produccion-nacionalsetiembre2026.pdf» salió en noviembre; el de precios de noviembre se llama «boletin-de-precios.pdf»."""
    salida = d.mas_nuevo(LEIDO["produccion"]["lista"], d.PRODUCCION)
    assert salida == ("https://www.inei.gob.pe/media/MenuRecursivo/boletines/produccion_dic_2026.pdf", date(2026, 12, 15), date(2026, 10, 1))
    partes = LEIDO["precios"]["lista"].split("</tr>")
    al_reves = "</tr>".join([partes[2], partes[1], partes[0]]) + "</tr>"
    assert d.mas_nuevo(al_reves, d.PRECIOS)[1:] == (date(2027, 1, 1), date(2026, 12, 1))


@pytest.mark.parametrize("otra_vez, queda", [("15/01/2027", "boletin-de-precios.pdf"), ("01/12/2026", "precios-al-consumidor-diciembre-2026.pdf")])
def test_si_un_informe_sale_dos_veces_vale_el_ultimo(otra_vez, queda):
    """El de noviembre, con la fecha cambiada a la del mes en que salió el de diciembre."""
    hay = d.salidas(LEIDO["precios"]["lista"].replace("01/12/2026", otra_vez), d.PRECIOS)
    assert hay[date(2026, 12, 1)].url.endswith(f"/{queda}") and [*hay][-1] == date(2026, 12, 1)


def test_la_lista_de_otra_cosa_no_sirve():
    with pytest.raises(FuenteCambio, match="ya no trae la lista de «Informe de Precios»"):
        d.mas_nuevo(LEIDO["produccion"]["lista"], d.PRECIOS)


# --- Si el INEI cambia algo ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("que, mes, busca, pone, dice", [
    ("produccion", "2026-10", "Nacional: Octubre 2026", "Nacional: Setiembre 2026", "es de 2026-09 y se esperaba 2026-10"),
    ("produccion", "2026-10", "Nacional: Octubre 2026", "Nacional: Octubre 2025", "es de 2025-10 y se esperaba 2026-10"),
    ("produccion", "2026-10", "Octubre Enero-Octubre", "Enero-Octubre Octubre", "las columnas de siempre"),
    ("produccion", "2026-10", "Nov 24-Oct 25", "", "las columnas de siempre"), ("produccion", "2026-10", "Nov 24-Oct 25", "Nov 23-Oct 24", "las columnas de siempre"),
    ("produccion", "2026-01", "Feb 2025-Ene 2026", "Enero-Enero", "las columnas de siempre"), ("produccion", "2025-12", "Enero-Diciembre", "Enero-Noviembre", "las columnas de siempre"),
    ("produccion", "2026-10", "Evolución del Índice Mensual", "Evolución del Indicador", "ya no trae la tabla «Evolución"),
    ("produccion", "2026-10", "\nPesca 0,74 -28,71 -29,35 -23,67", "", "un renglón de «Pesca» y hay 0"),
    ("produccion", "2026-10", "\nPesca 0,74 -28,71", "\nPesca 0,74 -2,10 1,00\nPesca 0,74 -28,71", "un renglón de «Pesca» y hay 2"),
    ("produccion", "2026-10", "\nPesca 0,74 -28,71", "\nPesca 0,74 -128,71", "no son cambios"),
    ("precios", "2026-10", "Nov.25 - Oct.26", "Oct.25 - Oct.26", "las columnas de siempre"), ("precios", "2026-12", "Ene. - Dic.26", "Ene. - Nov.26", "las columnas de siempre"),
    ("precios", "2026-10", "de Lima Metropolitana", "de la Costa", "ya no trae la tabla «Variación")])
def test_si_el_inei_cambia_algo_se_detiene_y_dice_que(que, mes, busca, pone, dice):
    hojas = LEIDO[que][mes]["hojas"]
    assert any(busca in h for h in hojas), "la prueba ya no cambia nada"
    with pytest.raises(FuenteCambio, match=dice):
        _lee(que, mes, [h.replace(busca, pone) for h in hojas])


def test_un_informe_de_otro_mes_no_pasa_por_el_de_ahora():
    """La lista puede enlazar el PDF equivocado."""
    with pytest.raises(FuenteCambio, match="es de 2026-08 y se esperaba 2026-10"):
        _lee("produccion", "2026-08", del_mes="2026-10")


def test_un_renglon_que_termina_igual_no_es_el_mismo():
    hojas = [h.replace("\nPesca 0,74", "\nTotal sin Pesca 99,26 2,10 3,30 3,20\nPesca 0,74") for h in LEIDO["produccion"]["2026-10"]["hojas"]]
    assert hojas != LEIDO["produccion"]["2026-10"]["hojas"] and _lee("produccion", "2026-10", hojas) == _lee("produccion", "2026-10")


def test_del_pdf_se_lee_solo_hasta_donde_hace_falta():
    def hojas():
        yield from LEIDO["produccion"]["2026-10"]["hojas"]
        raise AssertionError("siguió leyendo")
    assert len(d.produccion(hojas(), d.Salida("x", date(2026, 12, 15), date(2026, 10, 1)))["ultimos"]) == 3


# --- La ronda -----------------------------------------------------------------------------------------------------------------

LISTAS = {d.PRODUCCION.pagina: LEIDO["produccion"]["lista"], d.PRECIOS.pagina: LEIDO["precios"]["lista"]}


def _cliente(de_la_red, pedidos=None):
    def responde(pedido):
        url = str(pedido.url)
        if pedidos is not None:
            pedidos.append(url)
        cuerpo = next((v for k, v in de_la_red.items() if url.startswith(k)), None)
        return httpx.Response(503) if cuerpo is None else httpx.Response(200, content=cuerpo if isinstance(cuerpo, bytes) else cuerpo.encode())
    return httpx.Client(transport=httpx.MockTransport(responde))


def test_la_ronda_mira_la_lista_y_baja_el_pdf_solo_para_leerlo():
    pedidos = []
    f = t._comida(_cliente({**LISTAS, "https://www.inei.gob.pe/media/": PDF}, pedidos), HOY)
    assert f.marca() == f"2027-01-01 https://www.inei.gob.pe/media/MenuRecursivo/boletines/precios-al-consumidor-diciembre-2026.pdf {t._cuenta(t.DEL_INEI)}" and pedidos == [d.PRECIOS.pagina]
    sale = f.lee()
    assert [x["valor"] for x in sale["ultimos"]] == [13.2] and (f.id, f.hasta(sale), f.cuantos(sale)) == ("ultimos-precios", "2026-12-01", 1)


def test_si_cambia_el_programa_se_vuelve_a_leer_el_mismo_informe(tmp_path, monkeypatch):
    """El 1 de enero la frase pasó a doce meses, y la ronda siguió con la cifra de un mes: el informe era el mismo."""
    fuentes = (lambda: t._comida(_cliente(LISTAS), HOY), lambda: t._ultimos(_cliente(LISTAS), tmp_path, HOY))
    antes = [f().marca() for f in fuentes]
    assert antes == [f().marca() for f in fuentes] and {x.name for x in t.DEL_INEI} == {"datos_inei.py", "datos_ultimos.py"}
    monkeypatch.setattr(t, "_cuenta", lambda archivos: "otro programa")
    assert not {*antes} & {f().marca() for f in fuentes}


def test_un_pdf_a_medias_es_otra_forma_y_no_detiene_la_ronda():
    with pytest.raises(FuenteCambio, match="no se deja leer"):
        t._comida(_cliente({**LISTAS, "https://www.inei.gob.pe/media/": b"%PDF-1.7 cortado"}), HOY).lee()


def test_si_el_informe_que_tocaba_no_sale_el_estado_lo_dice(tmp_path):
    red = _cliente(LISTAS)
    assert t._comida(red, date(2027, 2, 28)).marca() and t._ultimos(red, tmp_path, date(2027, 1, 31)).marca()
    with pytest.raises(Falla, match="no da el informe que sigue. Informe de Precios: el último es del 2027-01-01, con datos de 2026-12"):
        t._comida(red, date(2027, 3, 1)).marca()


# --- El respaldo --------------------------------------------------------------------------------------------------------------

#: Como responde el BCRP si no se le pide la industria.
SIN_INDUSTRIA = [i for i, s in enumerate(BCRP["config"]["series"]) if "Manufactura" not in s["name"]]
RESPALDO = {"config": {"series": [BCRP["config"]["series"][i] for i in SIN_INDUSTRIA]}, "periods": [{"name": p["name"], "values": [p["values"][i] for i in SIN_INDUSTRIA]} for p in BCRP["periods"]]}
BANCO = {"https://estadisticas.bcrp.gob.pe/": json.dumps(RESPALDO)}


def _con_noviembre():
    """Como si en noviembre se hubiera producido lo mismo que un año antes."""
    doc = deepcopy(RESPALDO)
    antes = next(p["values"] for p in doc["periods"] if p["name"] == "Nov.2025")
    doc["periods"].append({"name": "Nov.2026", "values": ["0", "0", "0", *antes[3:]]})
    return {"https://estadisticas.bcrp.gob.pe/": json.dumps(doc)}


def _deja(rama, vence):
    (rama / "partes").mkdir(exist_ok=True)
    (rama / "partes" / "ultimos.json").write_text(json.dumps({"ultimos": [{"caja": "pesca", "vence": vence}]}))


def test_el_banco_no_entra_mientras_lo_que_se_muestra_sirva(tmp_path):
    """El 17 de enero el INEI ya dio noviembre y el BCRP, no: con el INEI caído un rato, la página volvería a octubre."""
    _deja(tmp_path, "2027-02-28")
    pedidos = []
    f = t._ultimos(_cliente(BANCO, pedidos), tmp_path, date(2027, 1, 17))
    for hace in (f.marca, f.lee):
        with pytest.raises(Falla, match="www.inei.gob.pe, HTTP 503"):
            hace()
    assert set(pedidos) == {d.PRODUCCION.pagina}


def test_vencido_lo_que_habia_entra_el_banco_y_lo_dice(tmp_path, capsys):
    _deja(tmp_path, "2027-01-31")
    pedidos = []
    f = t._ultimos(_cliente(_con_noviembre(), pedidos), tmp_path, date(2027, 2, 1))
    assert f.marca() == t._ultimos(_cliente(_con_noviembre()), tmp_path, date(2027, 2, 1)).marca()
    assert {x["caja"]: (x["mes"], x["delMes"], x["quien"][:5]) for x in f.lee()["ultimos"]} == dict.fromkeys(("comida", "pesca", "pbi"), ("2026-11", 0.0, "Banco"))
    assert len([x for x in pedidos if "bcrp" in x]) == 1, "se le pide una vez en cada ronda"
    assert "::warning::El INEI no dio la producción del mes (www.inei.gob.pe, HTTP 503): va la del BCRP." in capsys.readouterr().out


def test_si_los_dos_se_niegan_dice_lo_de_los_dos(tmp_path):
    _deja(tmp_path, "2027-01-31")
    for red, dice in ((BANCO, "el BCRP no da el mes que sigue"), ({"https://estadisticas.bcrp.gob.pe/": "<script src=/_Incapsula_Resource>"}, "estadisticas.bcrp.gob.pe, HTTP 200")):
        with pytest.raises(Falla, match=f"www.inei.gob.pe, HTTP 503; y el BCRP: .*{dice}"):
            t._ultimos(_cliente(red), tmp_path, date(2027, 2, 1)).lee()


def test_lo_que_vino_con_el_codigo_cuenta_si_la_rama_no_tiene_nada(tmp_path, monkeypatch):
    firmadas = tmp_path / "codigo"
    firmadas.mkdir()
    monkeypatch.setattr(t, "FIRMADAS", firmadas)
    assert not t._siguen(tmp_path, "ultimos", HOY)
    (firmadas / "ultimos.json").write_text(json.dumps({"ultimos": [{"vence": "2027-01-31"}, {"vence": "2027-01-01"}]}))
    assert t._siguen(tmp_path, "ultimos", HOY) and not t._siguen(tmp_path, "ultimos", date(2027, 1, 2)), "una vencida basta"
    _deja(tmp_path, "2026-12-31")
    assert not t._siguen(tmp_path, "ultimos", HOY), "lo de la rama tapa a lo del código, como en el documento"


def test_lo_que_viene_con_el_codigo_es_lo_que_dicen_los_informes():
    """Para que la caja no quede vacía si las dos fuentes se niegan el primer día."""
    junto = dict.fromkeys(documento.MISMO, [])
    industria = [x for x in datos_ultimos.arma(deepcopy(BCRP))["ultimos"] if x["caja"] == "industria"]
    for nombre, leido in (("ultimos", _lee("produccion", "2026-10")), ("ultimos-industria", industria), ("ultimos-precios", _lee("precios", "2026-12"))):
        parte = json.loads((t.FIRMADAS / f"{nombre}.json").read_text(encoding="utf-8"))
        assert _cuentas(parte["ultimos"]) == _cuentas(leido)
        junto = documento.une(junto, parte, nombre)
    de = {x["caja"]: x["url"].split("/")[2] for x in junto["ultimos"]}
    assert de == {**dict.fromkeys(("comida", "pesca", "pbi", "precios"), "www.inei.gob.pe"), "industria": "estadisticas.bcrp.gob.pe"}
