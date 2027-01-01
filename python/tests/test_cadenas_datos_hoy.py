"""Lo que la pantalla dice de hoy: cortes, diésel y por dónde viene cada alimento. Cifras inventadas salvo los cortes del 31 de diciembre de 2026."""
from __future__ import annotations

import csv
import io
import math
from datetime import date, timedelta
from pathlib import Path

import pytest

from enso.cadenas import datos_caminos as c
from enso.cadenas import datos_combustible as comb
from enso.cadenas import datos_hoy as h
from enso.cadenas import origenes
from enso.cadenas.datos_base import Fila
from tools import cadenas_rutas as r

AQUI = Path(__file__).parent / "fixtures" / "cadenas"
DIA = timedelta(days=1)
HOY = date(2026, 12, 31)


# --- Cortes de hoy -----------------------------------------------------------------------------------------------------------

REPORTES = "reporte,fuente,interrumpidos,restringidos\n2026-12-30 noche,x,15,1\n2026-12-30 dia,x,14,1\n2026-12-31 dia,x,22,1\n"


def test_de_cada_dia_vale_el_reporte_de_la_noche_aunque_venga_antes_en_el_archivo():
    assert h.reportes(REPORTES) == {date(2026, 12, 30): 15, HOY: 22}


def test_lo_usual_sale_de_la_misma_epoca_de_otros_anios_y_cruza_el_fin_de_anio():
    historia = h.conteos("fecha,interrumpidas\n2026-01-10,3\n2025-12-20,5\n2026-02-01,90\n2026-12-20,90\n")
    assert sorted(h.misma_epoca(historia, HOY)) == [3, 5]


def test_con_pocos_conteos_no_se_dice_que_es_lo_usual():
    nueve = {date(2026, 1, 1) + n * DIA: n for n in range(9)}
    assert h.vias(REPORTES, nueve)["normal"] is None and h.vias(REPORTES, {})["normal"] is None
    nodo = h.vias(REPORTES, nueve | {date(2026, 1, 10): 9})
    assert nodo["normal"]["valor"] == 4.5 and nodo["hoy"] == {"valor": 22, "fecha": "2026-12-31"} and nodo["serie"] == [["2026-12-30", 15], ["2026-12-31", 22]]


def test_los_departamentos_que_el_reporte_no_nombra_van_en_cero():
    vias = "codigo,departamento\nA,Arequipa\nB,Arequipa\nC,Piura\n"
    historico = "reporte,codigo,estado\n2026-12-31 dia,A,interrumpido\n2026-12-31 dia,B,interrumpido\n2026-12-31 dia,C,restringido\n2026-12-30 dia,C,interrumpido\n2026-12-30 noche,C,restringido\n"
    hay = {(f.serie.split(".")[1], f.lugar, f.fecha.day): f.valor for f in h.por_departamento(historico, vias)}
    assert (hay["interrumpidas", "PE", 31], hay["interrumpidas", "04", 31], hay["interrumpidas", "20", 31], hay["restringidas", "20", 31]) == (2, 2, 0, 1)
    assert hay["interrumpidas", "20", 30] == 0 and len(hay) == 2 * 2 * 26


def test_el_diesel_de_hoy_es_el_ultimo_dia_con_precio_y_no_dice_lo_usual():
    antes = h.del_visor({"fechas": ["2026-12-29", "2026-12-30", "2026-12-31"], "serie": {"diesel": {"PE": [21.4, 21.1, None]}}})
    nodo = h.diesel(antes)
    assert nodo["hoy"] == {"valor": 21.1, "fecha": "2026-12-30"} and nodo["normal"] is None and nodo["serie"][-1] == ["2026-12-31", None]
    lectura = {"2026-12-31": 21.0}
    nodo = h.diesel(antes, lectura)
    assert nodo["hoy"] == {"valor": 21.0, "fecha": "2026-12-31"} and nodo["serie"] == h.diesel(nodo["serie"], lectura)["serie"], "leer dos veces el mismo día no repite el punto"


# --- Los caminos -------------------------------------------------------------------------------------------------------------

VIAS = (AQUI / "vias-mtc-2026-12-31.csv").read_text(encoding="utf-8")


def test_los_cortes_del_31_de_diciembre_con_su_via_su_provincia_y_desde_cuando():
    """El de la bajada de Atico entró a los reportes el 20, con paso, y recién el 25 lo dieron por cortado. Los demás entraron ya cortados: vale el hecho."""
    hay, sin = c.cortes(VIAS)
    assert [(x.via, x.lugar, x.km, x.desde.day, x.que) for x in hay] == [
        ("PE-1N", "2007", "1111", 29, "colapso de puente"), ("PE-1NL", "2002", "104", 8, "colapso de puente"), ("PE-1S", "0402", "736", 28, "huaico"),
        ("PE-1S", "0403", "709", 28, "huaico"), ("PE-1S", "0403", "722", 25, "derrumbe"), ("PE-5NA", "1009", "175", 30, "precipitaciones pluviales -huaico")]
    assert sin == 0, "el séptimo ya no está vigente, y por el octavo se pasa a medias"
    assert [x.entre for x in hay[:3]] == ["entre Sullana y Máncora, en Puente Pariñas I", "entre Tambo Grande y Puente Macará, en Puente Quiroz", "entre Atico y Ocoña, en La Planchada"]
    assert [(x.lugar, x.km) for x in c.cortes(VIAS, "restringido")[0]] == [("2402", "1250")]


def test_un_corte_sin_tramo_ni_sector_no_inventa_entre_donde_esta():
    assert [c._entre({"tramo": t, "sector": s}) for t, s in (("", ""), ("Cusco", "Km 3+100"), ("Cusco – Urcos", "(Km 3+100)"), ("Atico - Ocoña", "Ocoña Km 780+050"))] == [
        "", "", "entre Cusco y Urcos", "entre Atico y Ocoña"]


def _reporte(**cambios):
    """Un corte del reporte del 31 de diciembre de 2026, con lo que se le cambie."""
    fila = {**next(csv.DictReader((AQUI / "vias-mtc-2026-12-31.csv").read_text(encoding="utf-8").splitlines())), **cambios}
    sale = io.StringIO()
    escribe = csv.DictWriter(sale, fila)
    escribe.writeheader()
    escribe.writerow(fila)
    return c.cortes(sale.getvalue())[0][0]


def test_la_panamericana_es_la_del_departamento_aunque_el_reporte_diga_la_otra():
    """El 31 de diciembre de 2026 el MTC puso PE-1N en Chala, Arequipa: ahí solo pasa la del sur, y la cebolla viene por ella."""
    assert _reporte(ruta="PE-1N", ubigeo="040307").via == "PE-1S" and _reporte(ruta="PE-1N", ubigeo="200701").via == "PE-1N"


@pytest.mark.parametrize("suyo,sector,km", [("41.7", "Santa Lucia Km 41+700 - Km 41+900 (Km 1074+120 - Km 1074+320)", "1074"), ("1.13", "Puente Allahualla Km 1+130 (Local Km 26+790)", "1"),
                                            ("103.2", "Badén Querpón Km 103+200 - Km 103+400 (Km 132+200 - Km 132+400)", "103"), ("1111.195", "Puente Pariñas I Km 1111+195 (Km local 78+700)", "1111"), ("", "Quebrada (Km 12+000)", "")])
def test_el_kilometro_es_el_de_la_via_nacional_y_no_el_de_la_concesion(suyo, sector, km):
    """Son sectores del reporte del 31 de diciembre de 2026."""
    assert _reporte(km_inicio=suyo, sector=sector).km == km


@pytest.mark.parametrize("evento,ocurrencia,es,origen", [(*x, "Acción humana") for x in [
    ("Obstrucción por disturbio social/huelga/paro", "", True), ("", "Debido a la huelga indefinida de transportistas se interrumpió el tránsito.", True),
    ("", "Debido al Paro Nacional los manifestantes cerraron la vía.", True), ("", "Debido al paro de 48 horas, se interrumpió el tránsito.", True),
    ("Accidente de tránsito", "Debido al despiste de un semirremolque se paró el tránsito.", False), ("Vandalismo / Daño por negligencia a terceros", "Debido a la acción humana registrada en el sector.", False),
    ("Huaico", "El bloqueo de la vía por un derrumbe interrumpió el paso. El conductor no paro a tiempo.", False), ("", "", False)]] + [("", "", True, "Conflicto social")])
def test_un_corte_es_de_una_protesta_solo_si_el_reporte_lo_dice(evento, ocurrencia, es, origen):
    """«Acción humana» junta protestas con choques y daños: con esa palabra sola no se sabe, y no se marca."""
    corte = _reporte(evento=evento, origen=origen, ocurrencia=ocurrencia)
    assert corte.protesta is es
    camino = c.Camino({corte.lugar: frozenset([corte.via])}, [corte.punto, corte.punto])
    assert [x.get("protesta", "callado") for x in c._en_la_usual([camino], [corte])] == [True if es else "callado"]


def test_ningun_corte_del_31_de_diciembre_es_de_una_protesta():
    assert not any(x.protesta for estado in ("interrumpido", "restringido") for x in c.cortes(VIAS, estado)[0])


def test_un_corte_sin_via_o_sin_provincia_se_cuenta_aparte():
    crudo = VIAS.replace("PE-1N,", ",").replace("100902", "")
    hay, sin = c.cortes(crudo)
    assert (len(hay), sin) == (4, 2)


RUTAS = ("origen,ruta,orden,provincia,km,vias,horas,tope\n0401,1,1,0402,90,PE-1S,20,no\n0401,1,2,1501,9,PE-1S,20,no\n0401,2,1,0301,90,PE-3S,36,no\n0401,2,2,1501,9,PE-22,36,no\n"
         "0402,1,1,0402,9,PE-1S,18,no\n0402,1,2,1501,9,PE-1S,18,no\n0402,2,1,0402,9,AR-1,30,no\n0402,2,2,1501,9,PE-1S,30,no\n1501,1,1,1501,9,,1,no\n")
OCONA = (-73.16, -16.41)
LINEAS = {"0401-1": [OCONA], "0401-2": [(-72.9, -13.6)], "0402-1": [OCONA], "0402-2": [OCONA], "1501-1": [(-77.0, -12.0)]}


def _corte(via="PE-1S", lugar="0402", punto=OCONA):
    return c.Corte(via, lugar, "736", HOY, "huaico", punto)


def test_cerca_se_mide_al_trazo_y_no_a_sus_puntos():
    """Dos puntos a 111 km uno del otro sobre la misma línea: uno a la mitad está encima; uno más allá del final, a lo que le falta."""
    linea = [(-75.0, -10.0), (-75.0, -11.0)]
    assert c._lejos_km((-75.0, -10.5), linea) == pytest.approx(0, abs=1e-9) and c._lejos_km((-75.0, -11.5), linea) == pytest.approx(55.6, abs=0.3)


def test_el_trazo_recortado_no_se_aparta_mas_de_lo_que_dice():
    """Un zigzag de 100 metros se vuelve recta. De media vuelta de 22 km de radio quedan pocos puntos, y los que se van estaban a menos de 300 metros."""
    zigzag = [(-75.0 + 0.001 * (n % 2), -10.0 - 0.01 * n) for n in range(41)]
    assert c.recorta(zigzag) == [zigzag[0], zigzag[-1]]
    vuelta = [(-75.0 + 0.2 * math.cos(math.radians(g)), -10.0 + 0.2 * math.sin(math.radians(g))) for g in range(181)]
    quedan = c.recorta(vuelta)
    assert 5 < len(quedan) < 30 and max(c._lejos_km(p, quedan) for p in vuelta) <= 0.3 and (quedan[0], quedan[-1]) == (vuelta[0], vuelta[-1])


def test_la_segunda_ruta_cuenta_solo_si_va_por_otra_provincia():
    assert {o: len(x) for o, x in c.caminos(RUTAS, LINEAS).items()} == {"0401": 2, "0402": 1, "1501": 1}


@pytest.mark.parametrize("corte,pasa", [(_corte(), True), (_corte(via="PE-1SA"), False), (_corte(lugar="0403"), False), (_corte(punto=None), True),
                                        (_corte(punto=(-73.16, -16.44)), True), (_corte(punto=(-73.16, -16.47)), False)])
def test_un_corte_esta_en_la_ruta_por_via_y_provincia_y_cerca(corte, pasa):
    """De -16,41 a -16,44 hay 3,3 km; a -16,47, 6,7 km, que ya es otra parte de la misma vía."""
    assert bool(c.en_la_ruta(c.caminos(RUTAS, LINEAS)["0401"][0], [corte])) is pasa


def _semanas(**lugares):
    """Cinco años a la misma altura: cada lugar mandó lo mismo todas las semanas."""
    lunes = HOY - timedelta(days=HOY.weekday())
    dias = [lunes - timedelta(days=364 * a + 7 * k) for a in range(1, 6) for k in (-2, -1, 0, 1, 2)]
    return {k[1:]: dict.fromkeys(dias, x) for k, x in lugares.items()}


def test_de_donde_viene_y_que_tiene_cortado():
    de = _semanas(_0401=75.0, _04=75.0, _0402=20.0, _1501=4.5, _1502=0.5)
    sale = c.arma("cebolla", HOY, de, _semanas(_x=100.0)["x"], c.caminos(RUTAS, LINEAS), [_corte()], [])
    assert [(o["lugar"], o["parte"], len(o["cortes"]), o["desvio"]) for o in sale["origenes"]] == [
        ("0401", 75.0, 1, "abierto"), ("0402", 20.0, 1, "no-hay"), ("1501", 4.5, 0, "no-hay"), ("otros", 0.5, 0, "abierto")]
    assert sale["nodo"] == "abasto-cebolla" and sale["origenes"][0]["cortes"] == [{"via": "PE-1S", "lugar": "0402", "km": "736", "desde": "2026-12-31", "que": "huaico", "entre": ""}]
    otra = c.arma("cebolla", HOY, de, _semanas(_x=100.0)["x"], c.caminos(RUTAS, LINEAS), [_corte(), _corte("PE-3S", "0301", (-72.9, -13.6))], [])
    assert otra["origenes"][0]["desvio"] == "cortado"


def test_la_parte_de_cada_provincia_no_salta_en_la_semana_de_la_fiesta():
    """Camaná manda 75 de cada 100 en la época; en las cinco semanas de Año Nuevo mandó 50. Con las 25 vecinas son (20 × 75 + 5 × 50) / 25 = 70."""
    de, total = _semanas(_0401=25.0, _0402=75.0), _semanas(_x=100.0)["x"]
    for s in de["0401"]:
        if origenes.fiesta(s) == "Año Nuevo":
            de["0401"][s] = de["0402"][s] = 50.0
    assert origenes.fiesta(HOY - timedelta(days=HOY.weekday())) == "Año Nuevo" and list(de["0401"].values()).count(50.0) == 5
    sale = c.arma("cebolla", HOY, de, total, c.caminos(RUTAS, LINEAS), [], [])
    assert [(o["lugar"], o["parte"]) for o in sale["origenes"]] == [("0402", 70.0), ("0401", 30.0), ("otros", 0.0)]


@pytest.mark.parametrize("mando, sale", [([0, 0, 0, 4.0], True), ([0, 0, 0, 3.9], False), ([1.0, 1.0, 1.0, 1.0], True), ([0, 0, 0, 0], False)])
def test_el_que_no_suele_mandar_y_ahora_manda_sale_con_sus_cortes(mando, sale):
    """De 0402 no venía nada en la época. Desde 1 de cada 100 en las últimas cuatro semanas enteras, su vía cortada se ve. Lo de la quinta semana de atrás no cuenta. Y 0401, que
    suele mandarlo todo y en esas semanas no mandó nada, sigue ahí."""
    lunes = HOY - timedelta(days=HOY.weekday())
    de, total = _semanas(_0401=100.0), _semanas(_x=100.0)["x"]
    ultimas = [lunes - timedelta(days=7 * n) for n in (5, 4, 3, 2, 1)]
    total |= dict.fromkeys(ultimas, 100.0)
    de["0402"] = dict(zip(ultimas, [90.0, *mando]))
    salen = {o["lugar"]: o for o in c.arma("cebolla", HOY, de, total, c.caminos(RUTAS, LINEAS), [_corte()], [])["origenes"]}
    assert ("0402" in salen) == sale and salen["0401"]["parte"] == 100.0
    assert not sale or (salen["0402"]["parte"], len(salen["0402"]["cortes"])) == (0.0, 1)


POR_LA_SIERRA = _corte("PE-3S", "0301", (-72.9, -13.6))


def _con_medias(hay, medias):
    de, total = _semanas(_0401=75.0, _0402=20.0), _semanas(_x=100.0)["x"]
    return c.arma("cebolla", HOY, de, total, c.caminos(RUTAS, LINEAS), hay, medias)["origenes"]


def test_el_paso_restringido_va_aparte_de_los_cortes():
    """De 0401, un tramo en la ruta usual y uno en la segunda; el de otra provincia no toca a nadie."""
    uno, dos, otros = _con_medias([], [_corte(), POR_LA_SIERRA, _corte(lugar="0403")])
    assert uno["restringida"] == [{"via": "PE-1S", "lugar": "0402", "km": "736", "desde": "2026-12-31", "que": "huaico", "entre": ""}]
    assert (uno["cortes"], uno["desvio"], uno["desvioRestringido"], len(dos["restringida"])) == ([], "abierto", 1, 1)
    assert "desvioRestringido" not in dos and "restringida" not in otros


def test_con_la_segunda_ruta_cortada_ya_no_importa_que_tenga_otro_tramo_a_medias():
    uno = _con_medias([POR_LA_SIERRA], [POR_LA_SIERRA])[0]
    assert uno["desvio"] == "cortado" and not {"restringida", "desvioRestringido"} & uno.keys()


def test_sin_tres_anios_no_se_dice_cuanto_manda_cada_lugar():
    with pytest.raises(ValueError, match="tres años de cebolla"):
        c.arma("cebolla", HOY, {}, {}, {}, [], [])


# --- Las rutas ---------------------------------------------------------------------------------------------------------------

def _via(nodos, puntos, ref="", clase="trunk", **mas):
    return {"n": nodos, "g": puntos, "t": {"highway": clase, "ref": ref, **mas}}


SUR, CAPITAL, ALTO = (-77.0, -13.0), (-77.0, -12.0), (-76.5, -12.5)


def _red(*vias, mercado=CAPITAL):
    """Tres «provincias»: 01 al sur, 15 la de Lima y 20 al este."""
    return r.Red(vias, mercado, lambda p: "2001" if p[0] > -76.8 else "1501" if p[1] > -12.2 else "0101")


COSTA = _via([1, 2, 3], [SUR, (-77.0, -12.5), CAPITAL], "PE-1S")
SIERRA = _via([1, 4, 3], [SUR, ALTO, CAPITAL], "PE-3S")


def test_la_ruta_mas_rapida_y_lo_que_recorre_en_cada_provincia():
    """La costa mide un grado de latitud, 111 km. La vía está dibujada de sur a norte o al revés, y da igual."""
    al_reves = _via([3, 2, 1], [CAPITAL, (-77.0, -12.5), SUR], "PE-1S")
    for costa in (COSTA, al_reves):
        red = _red(costa, SIERRA)
        primera = red.primera(SUR)
        assert [(p, round(km), vias) for p, km, vias in red.cruza(primera.camino)] == [("0101", 111, "PE-1S")] and red.linea(primera.camino)[0] == SUR
        segunda = red.segunda(SUR, primera)
        assert [p for p, _, _ in red.cruza(segunda.camino)] == ["0101", "2001"] and not segunda.tope


def _tres_tramos(nodos, x):
    """De sur a norte en tres tramos: uno en la provincia de origen, otro en la 02 y el último en Lima."""
    puntos = [SUR, (x, -12.7), (x, -12.3), CAPITAL]
    return [_via([a, b], [p, q], "PE-1S") for a, b, p, q in zip(nodos, nodos[1:], puntos, puntos[1:])]


def _franjas(punto):
    return "0101" if punto[1] < -12.6 else "0201" if punto[1] < -12.2 else "1501"


def test_la_otra_calzada_de_la_misma_via_no_es_una_segunda_ruta():
    for lejos, hay in ((0.0005, False), (0.3, True)):
        red = r.Red(_tres_tramos([1, 2, 3, 4], -77.0) + _tres_tramos([1, 5, 6, 4], -77.0 + lejos), CAPITAL, _franjas)
        assert bool(red.segunda(SUR, red.primera(SUR)).camino) is hay


def test_lo_que_toda_ruta_cruza_al_salir_no_cuenta_como_repetido():
    """Setenta kilómetros obligados en la provincia de origen, y luego dos pasos distintos de treinta."""
    salida, llega = (-77.0, -12.3), (-77.0, -12.0)
    red = r.Red([_via([1, 2], [SUR, salida]), _via([2, 3], [salida, (-77.0, -12.1), llega]), _via([2, 4, 3], [salida, (-76.8, -12.15), llega])], llega,
                lambda p: "0101" if p[1] <= -12.3 or p == salida else "1501" if p == llega else "0201" if p[0] < -76.9 else "0202")
    assert "0202" in [red.provincia(i) for i in red.segunda(SUR, red.primera(SUR)).camino]


def test_una_via_que_tarda_mas_del_doble_no_es_salida_y_una_con_tope_de_ejes_se_avisa():
    lenta, angosta = ({**SIERRA, "t": {**SIERRA["t"], **x}} for x in ({"highway": "tertiary"}, {"ref": "PE-24"}))
    assert [bool((red := _red(COSTA, otra)).segunda(SUR, red.primera(SUR)).camino) for otra in (SIERRA, lenta)] == [True, False]
    red = _red(COSTA, angosta)
    assert red.segunda(SUR, red.primera(SUR)).tope


def test_una_provincia_sin_carretera_no_tiene_ruta_y_un_mercado_sin_via_detiene_todo():
    assert _red(COSTA).primera((-73.0, -4.0)).camino == []
    with pytest.raises(ValueError, match="el mercado queda lejos"):
        _red(COSTA, mercado=(-70.0, -5.0))


def test_el_afirmado_va_mas_lento_y_un_sendero_no_es_via():
    assert [r.rapidez({"highway": "trunk"}), r.rapidez({"highway": "trunk_link", "surface": "gravel"}), r.rapidez({"highway": "path"})] == [50, 30, None]


# --- El combustible ------------------------------------------------------------------------------------------------------------

def _informe():
    return (AQUI / "minem-diesel-2024-05-02.txt").read_text(encoding="utf-8")


def test_el_informe_del_minem_de_mayo_de_2024():
    corte, precios = comb.semana(_informe())
    assert corte == date(2024, 5, 2) and len(precios) == 25
    assert (precios["PE"], precios["07"], precios["17"], precios["02"]) == (17.41, 16.83, 16.98, 16.88), "el total, Callao, Madre de Dios y Áncash"


@pytest.mark.parametrize("de,a,que", [("Fecha: Al 02.05.2024", "", "falta la fecha"), ("PRECIOS DE DIESEL", "PRECIOS DE OTRO", "no trae el cuadro"),
                                      ("17.41", "27.41", "no está entre su mínimo y su máximo"), ("Total general", "Otra cosa", "solo se leyeron 24")])
def test_un_informe_que_cambio_se_detiene_y_dice_por_que(de, a, que):
    with pytest.raises(ValueError, match=que):
        comb.semana(_informe().replace(de, a))


def test_de_dos_informes_de_la_misma_semana_vale_el_ultimo():
    jueves, viernes = _informe(), _informe().replace("02.05.2024", "03.05.2024").replace("17.41", "17.50")
    for orden in ([jueves, viernes], [viernes, jueves]):
        hay = {f.lugar: f for f in comb.semanales((t, date(2024, 5, 6)) for t in orden)}
        assert (hay["PE"].valor, hay["PE"].fecha, hay["PE"].publicado) == (17.50, date(2024, 4, 29), date(2024, 5, 6))


def _bcrp(**meses):
    return {"periods": [{"name": k.replace("_", "."), "values": x} for k, x in meses.items()]}


def test_el_indice_real_vuelve_a_soles_con_la_inflacion_y_la_escala_del_minem():
    """Real igual en los tres meses, IPC de 50, 100 y 110: lo nominal fue la mitad, uno y 1,1. En el mes que los dos informan el MINEM dice 20."""
    respuesta = _bcrp(Dic_2010=["80", "50"], May_2024=["80", "100"], Jun_2024=["80", "110"], Jul_2024=["n.d.", "111"])
    en_lima = [Fila("precio-combustible.diesel.semanal", "15", date(2024, 5, d), x, date(2024, 6, 1)) for d, x in ((6, 19.0), (13, 21.0))]
    en_lima.append(en_lima[0]._replace(lugar="16", valor=90.0))
    hay = {f.fecha: (round(f.valor, 6), f.publicado) for f in comb.mensuales(respuesta, en_lima)}
    assert hay == {date(2010, 12, 1): (10.0, date(2011, 1, 7)), date(2024, 5, 1): (20.0, date(2024, 6, 7)), date(2024, 6, 1): (22.0, date(2024, 7, 7))}
    with pytest.raises(ValueError, match="ningún mes"):
        list(comb.mensuales(respuesta, []))


def test_el_dolar_de_un_viernes_se_supo_el_lunes_y_un_feriado_no_es_un_dato():
    periodos = {"periods": [{"name": "25.Dic.26", "values": ["3.5"]}, {"name": "31.Dic.26", "values": ["n.d."]}, {"name": "30.Dic.26", "values": ["3.6"]}]}
    assert [(f.fecha, f.publicado) for f in comb.diarias(periodos, "mercado.dolar")] == [(date(2026, 12, 25), date(2026, 12, 28)), (date(2026, 12, 30), date(2026, 12, 31))]
