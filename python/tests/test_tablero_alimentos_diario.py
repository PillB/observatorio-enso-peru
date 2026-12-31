"""Los boletines diarios de alimentos (``alimentos_diario``) y su revisión (``alimentos_revision``).

Los textos son de los boletines reales del MIDAGRI (30 de diciembre de 2026) y de PRODUCE (17 de noviembre, 11, 16 y 28 de diciembre), sacados con
``pdftotext -layout``. Los valores esperados se leyeron en los PDF. Donde dos boletines publican el mismo precio, se comparan entre sí."""

from __future__ import annotations

import gzip
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from enso.tablero import alimentos_diario as leer
from enso.tablero import alimentos_siea as siea
from enso.tablero.alimentos_diario import GMML, LIMA_CALLAO, MAYORISTA, MINORISTA, MMF2, REGIONES, SANTA_ANITA, Dato
from enso.tablero.alimentos_revision import Serie, no_avanza, revisa, serie
from enso.tablero.ext_base import FuenteCaida

TEXTOS = Path(__file__).resolve().parent / "fixtures/tablero/alimentos-diario"
DIA, VISPERA = date(2026, 12, 30), date(2026, 12, 29)


def texto(cual: str, dia: date = DIA) -> str:
    return gzip.decompress((TEXTOS / f"{cual}-{dia}.txt.gz").read_bytes()).decode()


def del_mercado(dia: date = DIA, t: str | None = None) -> dict[str, Dato]:
    return {d.alimento: d for d in leer.mercado(t or texto("gmml", dia), dia, leer.DEL_GMML, GMML)}


def cambia(t: str, antes: str, despues: str, veces: int = 1) -> str:
    assert t.count(antes) >= 1, antes
    return t.replace(antes, despues, veces)


def linea(t: str, producto: str) -> str:
    return next(r for r in t.splitlines() if r.strip().startswith(producto))


# --- Lo que dicen los boletines --------------------------------------------------------------------------------------------

def test_el_gran_mercado_en_soles_por_kilo_y_toneladas():
    """El limón: 246,25 la bolsa de 45 kilos. El choclo: 123,75 el ciento, que cuenta como 42. La cebolla suma roja (399) y blanca (60)."""
    assert {a: (d.precio, d.toneladas) for a, d in del_mercado().items()} == {
        "Papa": (4.33, 1923), "Zanahoria": (2.38, 438), "Cebolla": (3.15, 459), "Zapallo": (3.18, 154), "Camote": (1.38, 385), "Ajo": (7.55, 33),
        "Tomate": (4.21, 255), "Limón": (5.47, 361), "Yuca": (1.93, 235), "Choclo": (2.95, 505), "Arveja verde": (5.83, 171)}


def test_la_fruta_los_abarrotes_y_el_pollo():
    [platano] = leer.mercado(texto("frutas"), DIA, leer.DEL_MMF2, MMF2)
    assert (platano.precio, platano.toneladas) == (2.29, 433)
    assert {d.alimento: (d.precio, d.unidad) for d in leer.productores(texto("productores"), DIA)} == {
        "Arroz": (2.7, "kg"), "Azúcar": (3.06, "kg"), "Fideos": (4.52, "kg"), "Aceite": (6.99, "litro"), "Leche": (3.58, "lata"),
        "Huevos": (4.53, "kg"), "Frijol seco": (8.5, "kg"), "Lenteja": (5.75, "kg")}
    assert [(d.nivel, d.precio, d.toneladas) for d in leer.aves(texto("aves"), DIA)] == [(MAYORISTA, 7.2, 2212.9), (MINORISTA, 11.47, None)]


def test_el_resumen_dice_los_mismos_doce_precios_que_los_boletines():
    """Son otro PDF y otro cuadro, con otros nombres: si los dos coinciden, ninguno se leyó corrido."""
    resumen = leer.resumen(texto("resumen"), DIA)
    leidos = {**del_mercado(), "Plátano": leer.mercado(texto("frutas"), DIA, leer.DEL_MMF2, MMF2)[0]}
    assert set(resumen) == set(leidos)
    for alimento, d in leidos.items():
        assert resumen[alimento][DIA] == pytest.approx(d.precio, abs=0.011), alimento
    for alimento, d in del_mercado(VISPERA).items():
        assert resumen[alimento][VISPERA] == pytest.approx(d.precio, abs=0.011), alimento


def test_el_resumen_repite_el_precio_en_los_dias_sin_boletin():
    papa = leer.resumen(texto("resumen"), DIA)["Papa"]
    assert list(papa) == [DIA - timedelta(days=n) for n in range(7, -1, -1)]
    assert papa[date(2026, 12, 25)] == papa[date(2026, 12, 24)] == 4.10


def test_el_huevo_del_ultimo_dia_sin_cerrar_no_es_cero():
    dias = leer.toneladas_de_huevo(texto("huevo"), DIA)
    assert (dias[VISPERA], dias[date(2026, 12, 22)]) == (188.59, 255.783)
    assert DIA not in dias


def test_el_pescado_va_por_especie_por_lugar_y_por_dia():
    datos = {(d.mercado, d.variedad, d.dia.day): d.precio for d in leer.pescado(texto("produce", date(2026, 12, 28)), date(2026, 12, 28))}
    assert [datos[LIMA_CALLAO, "Bonito", d] for d in (20, 21, 27, 28)] == [8.4, 8.5, 11.6, 14.5]
    assert [datos[REGIONES, "Bonito", d] for d in (20, 21, 27, 28)] == [11.2, 11.4, 12.1, 11.7]
    assert (LIMA_CALLAO, "Falso Volador", 20) not in datos and datos[LIMA_CALLAO, "Falso Volador", 28] == 11.0
    assert "Lambayeque" not in {k[1] for k in datos}, "se coló el cuadro de la izquierda, el de toneladas"


@pytest.mark.parametrize("dia, pota", [(date(2026, 12, 11), 4), (date(2026, 12, 16), 4)])
def test_las_otras_dos_formas_en_que_produce_arma_el_cuadro(dia, pota):
    """El 11 las fechas van en otro renglón; el 16 el título dice «Especies»."""
    datos = leer.pescado(texto("produce", dia), dia)
    assert len({d.dia for d in datos if d.variedad == "Pota" and d.mercado == LIMA_CALLAO}) == pota


def test_un_cero_de_produce_es_que_no_hubo_precio():
    """El 17 de noviembre el jurel trae «0.0» en uno de sus días."""
    dia = date(2026, 11, 17)
    jurel = [d.precio for d in leer.pescado(texto("produce", dia), dia) if d.variedad == "Jurel"]
    assert jurel and 0 not in jurel


# --- El tablero del SIEA ---------------------------------------------------------------------------------------------------

def respuesta(cual: str) -> dict:
    """Lo que respondió el tablero el 30 de diciembre a las 17:30: ciudades del 28 al 30 y Lima del 29 y el 30."""
    return json.loads(gzip.decompress((TEXTOS / f"siea-{cual}-{DIA}.json.gz").read_bytes()))


def test_el_siea_y_los_boletines_dicen_el_mismo_precio_y_las_mismas_toneladas_de_lima():
    precios, toneladas = siea.precios_de_lima(respuesta("precios-lima")), siea.toneladas_de_lima(respuesta("ingreso-lima"))
    boletin = del_mercado(VISPERA)
    assert {a: precios[VISPERA, d.variedad] for a, d in boletin.items()} == {a: pytest.approx(d.precio, abs=0.011) for a, d in boletin.items()}
    for alimento, grupo in {"Papa": "Papa", "Zanahoria": "Zanahoria", "Limón": "Limon", "Choclo": "Choclo", "Tomate": "Tomate"}.items():
        assert toneladas[VISPERA, "Gran Mercado Mayorista De Lima", grupo] == pytest.approx(boletin[alimento].toneladas, abs=1), alimento


def test_el_siea_trae_los_alimentos_de_la_pagina_con_su_ciudad_su_nivel_y_su_fecha():
    """De los 26 falta el jurel: su último precio al consumidor es del 18 de diciembre."""
    datos = siea.ciudades(respuesta("ciudades"))
    al_consumidor = [d for d in datos if d.nivel == MINORISTA]
    assert {d.alimento for d in al_consumidor} == set(siea.ALIMENTOS) - {"Jurel"}
    assert {d.nivel for d in datos} == {MAYORISTA, MINORISTA}


def test_cada_ciudad_dice_hasta_que_dia_llega():
    al_consumidor = [d for d in siea.ciudades(respuesta("ciudades")) if d.nivel == MINORISTA]
    ultimo = siea.ultimo_por_ciudad(al_consumidor)
    assert (ultimo["030201"], ultimo["150000"]) == (DIA, date(2026, 12, 28)), "Andahuaylas llega al 30 y Lima al 28"


def test_una_respuesta_cortada_no_se_toma():
    cortada = respuesta("ciudades")
    cortada["results"][0]["result"]["data"]["dsr"]["DS"][0]["RT"] = [["1"]]
    with pytest.raises(FuenteCaida, match="no mandó todas las filas"):
        siea.ciudades(cortada)


def test_se_pide_de_a_dos_semanas_y_solo_lo_de_la_lista():
    tramos = list(siea.tramos(date(2026, 12, 1), date(2026, 12, 31)))
    assert tramos == [(date(2026, 12, 1), date(2026, 12, 15)), (date(2026, 12, 15), date(2026, 12, 29)), (date(2026, 12, 29), date(2026, 12, 31))]
    pedido = json.dumps(siea.consulta(siea.CIUDADES, *tramos[0]))
    assert "datetime'2026-12-01T00:00:00'" in pedido and pedido.count('"Property"') == 8


# --- Cuando el boletín cambia ----------------------------------------------------------------------------------------------

def test_una_fila_que_desaparece_se_nombra():
    t = texto("gmml")
    with pytest.raises(FuenteCaida) as e:
        del_mercado(t=t.replace(linea(t, "Zanahoria"), ""))
    assert e.value.tecnico == "sin fila: Zanahoria"


def test_una_fila_sin_precio_ni_toneladas_queda_vacia_y_no_en_cero():
    t = texto("gmml")
    fila = linea(t, "Zapallo Macre")
    vacia = cambia(cambia(fila, " 154 ", "   : "), "3.18     2.64", "   :     2.64")
    d = del_mercado(t=t.replace(fila, vacia))["Zapallo"]
    assert (d.precio, d.toneladas) == (None, None)


def test_otra_unidad_de_venta_detiene_la_lectura():
    t = texto("productores")
    fila = linea(t, "Superior")
    with pytest.raises(FuenteCaida) as e:
        leer.productores(t.replace(fila, cambia(fila, "49 kg", "25 kg")), DIA)
    assert "Superior: «Saco de 25 kg»" in e.value.tecnico


@pytest.mark.parametrize("cual, lee", [("productores", leer.productores), ("aves", leer.aves), ("resumen", leer.resumen), ("huevo", leer.toneladas_de_huevo)])
def test_un_boletin_de_otro_dia_no_pasa_por_el_de_hoy(cual, lee):
    with pytest.raises(FuenteCaida, match="no lleva la fecha de su nombre"):
        lee(texto(cual), DIA + timedelta(days=1))


def test_una_especie_que_no_se_pudo_leer_se_cuenta():
    dia = date(2026, 12, 28)
    t = texto("produce", dia)
    fila = next(r for r in t.splitlines() if "Falso Volador" in r)
    with pytest.raises(FuenteCaida) as e:
        leer.pescado(t.replace(fila, cambia(fila, "11.0", "11,0")), dia)
    assert e.value.tecnico == f"{LIMA_CALLAO}: 5 de 6 especies; {REGIONES}: 6 de 6 especies"


# --- La revisión de cada día -----------------------------------------------------------------------------------------------

LIMON, PAPA, AJO = (Serie(a, MAYORISTA, GMML) for a in ("Limón", "Papa", "Ajo"))
ESPERADAS = [Serie(a, MAYORISTA, GMML) for a in leer.DEL_GMML]


def ultimos() -> dict[Serie, Dato]:
    return {serie(d): d for d in del_mercado(VISPERA).values()}


def test_un_dia_normal_publica_todo_y_marca_el_salto_del_limon():
    r = revisa(del_mercado().values(), ultimos(), ESPERADAS, {LIMON: 5.47})
    assert r.limpia and {serie(d) for d in r.publicar} == set(ESPERADAS)
    assert next(d.precio for d in r.publicar if d.alimento == "Limón") == 5.47
    assert [(a.serie, a.que) for a in r.releer] == [(LIMON, "de S/ 1.94 a S/ 5.47 desde el 29/12")]


def test_un_alimento_que_falta_sigue_con_su_fecha_y_se_avisa():
    hoy = [d for d in del_mercado().values() if d.alimento != "Ajo"]
    r = revisa(hoy, ultimos(), ESPERADAS)
    assert len(r.publicar) == len(ESPERADAS), "no se publica un alimento menos"
    assert next((d.precio, d.dia) for d in r.publicar if d.alimento == "Ajo") == (7.5, VISPERA)
    assert [(a.serie, a.que) for a in r.faltan] == [(AJO, "sin reporte desde el 29/12: el boletín llegó y esta fila no trae precio")]


def test_un_boletin_que_no_llega_dice_por_que_en_cada_alimento():
    r = revisa([], ultimos(), ESPERADAS, fallas={GMML: "la página del mes no respondió"})
    assert len(r.faltan) == len(r.publicar) == len(ESPERADAS)
    assert {a.que for a in r.faltan} == {"sin reporte desde el 29/12: la página del mes no respondió"}


def test_una_serie_que_nunca_llego_tambien_se_avisa():
    [aviso] = revisa([], {}, [PAPA]).faltan
    assert aviso.que.startswith("nunca llegó")


def retiene(d: Dato, **mas):
    r = revisa([d], ultimos(), [serie(d)], **mas)
    assert next(x for x in r.publicar if serie(x) == serie(d)) == ultimos()[serie(d)], "se publica el último bueno"
    [aviso] = r.retenidos
    return aviso.que


def test_se_retiene_lo_que_no_puede_ser():
    hoy = del_mercado()
    assert "parece otra unidad de venta" in retiene(hoy["Limón"]._replace(precio=87.5))
    assert "otro boletín del mismo día dice S/ 4.33" in retiene(hoy["Papa"]._replace(precio=4.83), otra_fuente={PAPA: 4.33})
    assert retiene(hoy["Papa"]._replace(dia=date(2026, 12, 22))) == "la fecha retrocede: del 29/12 al 22/12"


def test_dos_valores_para_el_mismo_dia_no_se_eligen_al_azar():
    papa = del_mercado()["Papa"]
    r = revisa([papa, papa._replace(precio=4.1)], ultimos(), [PAPA])
    assert [a.que for a in r.retenidos] == ["viene dos veces el 30/12: S/ 4.10 y S/ 4.33"]
    assert not revisa([papa, papa], ultimos(), [PAPA]).retenidos, "la misma fila repetida no es un choque"


def test_una_fecha_que_no_avanza_se_nombra():
    vistos, tope = ultimos(), {GMML: 6, SANTA_ANITA: 6}
    assert no_avanza([], vistos, date(2027, 1, 4), tope) == [f"{SANTA_ANITA}: nunca llegó"]
    assert no_avanza([], vistos, date(2027, 1, 5), {GMML: 6}) == [f"{GMML}: lo último es del 29/12, hace 7 días"]


def test_el_arroz_no_sale_de_su_propio_boletin_que_ese_dia_cambio_dos_filas():
    """El 30 de diciembre el boletín de arroz da 149,0 al Superior Despuntado (+12,7 %), que es el precio del Extra en el del mercado."""
    arroz, mercado = texto("arroz"), texto("productores")
    assert linea(arroz, "Sup.Despuntado").split()[-2:] == ["149.0", "12.7%"]
    assert linea(mercado, "Extra").split()[-2] == "149.00"
    assert linea(mercado, "Despuntado").split()[-2] == "133.25"
