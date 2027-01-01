"""Los dos informes mensuales del INEI. Las cifras que se esperan se copiaron a mano de los PDF: «Producción nacional» de diciembre, octubre y marzo de 2026, cuadro 1 y sector manufactura;
«Informe de precios» de enero de 2027, y de noviembre y marzo de 2026, variación porcentual en Lima. Con 40 informes (marzo de 2025 a diciembre de 2026), las 100 cifras fueron iguales a las
que saca otro lector de PDF (pdftotext)."""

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


@pytest.mark.parametrize("mes, campo, pesca, industria, pais", [("2026-10", -9.7, -28.7, -13.7, 1.6), ("2026-08", 3.4, -17.3, 18.5, 3.2), ("2026-01", 4.0, -9.6, 0.4, 3.5)])
def test_la_produccion_es_la_del_mes_y_no_la_de_al_lado(mes, campo, pesca, industria, pais):
    """Agosto: la industria subió 18,54 %. Pegada a su peso, 24,95, se leía 8,54. Enero no trae la columna de lo que va del año."""
    assert {x["caja"]: x["valor"] for x in _lee("produccion", mes)} == {"comida": campo, "pesca": pesca, "industria": industria, "pbi": pais}


@pytest.mark.parametrize("mes, valor", [("2026-12", 13.2), ("2026-10", 6.0), ("2026-02", 4.0)])
def test_la_comida_es_la_de_lima_en_doce_meses(mes, valor):
    """Diciembre trae una columna menos. Octubre: la de todo el país, 5,54, va en una página de antes. Febrero: el lector del PDF partió la palabra, «AL IMENTOS»."""
    (x,) = _lee("precios", mes)
    assert (x["caja"], x["valor"], x["mes"]) == ("precios", valor, mes)


def test_lleva_lo_mismo_que_la_copia_del_banco_y_dice_de_donde_es():
    """El INEI separa la industria de otra manera. En lo demás, los dos dicen lo mismo."""
    leido = _lee("produccion", "2026-10")
    inei, banco = _cuentas(leido), _cuentas(datos_ultimos.arma(deepcopy(BCRP))["ultimos"])
    assert (inei.pop("industria")["valor"], banco.pop("industria")["valor"]) == (-13.7, -12.9)
    assert inei == banco and {x["quien"] for x in leido} == {"INEI"}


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


def test_la_lista_de_otra_cosa_no_sirve():
    with pytest.raises(FuenteCambio, match="ya no trae la lista de «Informe de Precios»"):
        d.mas_nuevo(LEIDO["produccion"]["lista"], d.PRECIOS)


# --- Si el INEI cambia algo ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("que, mes, busca, pone, dice", [
    ("produccion", "2026-10", "Nacional: Octubre 2026", "Nacional: Setiembre 2026", "es de 2026-09 y se esperaba 2026-10"),
    ("produccion", "2026-10", "Primario: Octubre 2026", "Primario: Octubre 2025", "es de 2025-10 y se esperaba 2026-10"),
    ("produccion", "2026-10", "Octubre Enero-Octubre", "Enero-Octubre Octubre", "las columnas de siempre"),
    ("produccion", "2026-10", "Evolución del Índice Mensual", "Evolución del Indicador", "ya no trae la tabla «Evolución"),
    ("produccion", "2026-10", "\nPesca 0,74 -28,71 -29,35 -23,67", "", "una cifra de «Pesca» y hay 0"),
    ("produccion", "2026-10", "\nPesca 0,74 -28,71", "\nPesca 0,74 -2,10 1,00\nPesca 0,74 -28,71", "una cifra de «Pesca» y hay 2"),
    ("produccion", "2026-10", "\nPesca 0,74 -28,71", "\nPesca 0,74 -128,71", "no es un cambio"),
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
    assert len(d.produccion(hojas(), d.Salida("x", date(2026, 12, 15), date(2026, 10, 1)))["ultimos"]) == 4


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
    assert f.marca() == "2027-01-01 https://www.inei.gob.pe/media/MenuRecursivo/boletines/precios-al-consumidor-diciembre-2026.pdf" and pedidos == [d.PRECIOS.pagina]
    sale = f.lee()
    assert [x["valor"] for x in sale["ultimos"]] == [13.2] and (f.id, f.hasta(sale), f.cuantos(sale)) == ("ultimos-precios", "2026-12-01", 1)


def test_un_pdf_a_medias_es_otra_forma_y_no_detiene_la_ronda():
    with pytest.raises(FuenteCambio, match="no se deja leer"):
        t._comida(_cliente({**LISTAS, "https://www.inei.gob.pe/media/": b"%PDF-1.7 cortado"}), HOY).lee()


def test_si_el_informe_que_tocaba_no_sale_el_estado_lo_dice(tmp_path):
    red = _cliente(LISTAS)
    assert t._comida(red, date(2027, 2, 28)).marca() and t._ultimos(red, tmp_path, date(2027, 1, 31)).marca()
    with pytest.raises(Falla, match="no da el informe que sigue. Informe de Precios: el último es del 2027-01-01, con datos de 2026-12"):
        t._comida(red, date(2027, 3, 1)).marca()


# --- El respaldo --------------------------------------------------------------------------------------------------------------

BANCO = {"https://estadisticas.bcrp.gob.pe/": json.dumps(BCRP)}


def _con_noviembre():
    doc = deepcopy(BCRP)
    doc["periods"].append({"name": "Nov.2026", "values": ["2.0", "-3.0", "4.0", "5.0"]})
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
    f = t._ultimos(_cliente(_con_noviembre()), tmp_path, date(2027, 2, 1))
    assert f.marca() == t._ultimos(_cliente(_con_noviembre()), tmp_path, date(2027, 2, 1)).marca()
    assert {x["caja"]: x["valor"] for x in f.lee()["ultimos"]} == {"comida": 5.0, "pesca": 4.0, "industria": -3.0, "pbi": 2.0}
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
    for nombre, que in (("ultimos", "produccion"), ("ultimos-precios", "precios")):
        parte = json.loads((t.FIRMADAS / f"{nombre}.json").read_text(encoding="utf-8"))
        assert _cuentas(parte["ultimos"]) == _cuentas(_lee(que, parte["ultimos"][0]["mes"]))
        junto = documento.une(junto, parte, nombre)
    assert [(x["caja"], x["url"][:29]) for x in junto["ultimos"]] == [(x, "https://www.inei.gob.pe/media") for x in ("comida", "pesca", "industria", "pbi", "precios")]
