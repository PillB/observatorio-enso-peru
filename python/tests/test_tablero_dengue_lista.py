"""Dengue por distrito: el modelo, la ventana de semanas y las tres listas que se publican.

La muestra y de dónde salen sus cifras: ``dengue_muestra.py``. Cada prueba dice qué cambio del código la hace fallar.
"""

from __future__ import annotations

import itertools
import json
import math
from datetime import date, datetime, timezone

import pytest

from dengue_muestra import AHORA, CODIGOS, CONTRATO, anio, ejemplos, leida, validar
from enso.tablero import den_lista, den_modelo as dm, den_sala, dengue
from enso.tablero.den_lista import periodo, ultima, ventana
from enso.tablero.ext_base import FuenteCaida


@pytest.fixture(scope="module")
def lectura():
    return leida()


# --- El modelo ------------------------------------------------------------------------------------------------------------

def test_la_probabilidad_de_un_brote_es_la_de_la_binomial_negativa():
    """Valores de referencia de ``scipy.stats.nbinom.sf(29, k, k / (k + mu))``. Falla si se cuenta 30 como «menos de 30»."""
    for mu, k, espera in ((30, 1.0, 0.373927), (10, 0.5, 0.088403), (5, 2.0, 0.000395), (30, 1e6, 0.524282)):
        assert dm.llega_a(30, mu, k) == pytest.approx(espera, abs=1e-6)


def test_la_aptitud_termica_en_sus_bordes():
    """0 en 17,8 °C y en 34,6 °C, 1 en 29 °C y máximo cerca de 30 °C. Falla si se mueve un límite o pasa un valor negativo."""
    assert [dm.aptitud(t) for t in (5, 17.8, 34.6, 40)] == [0, 0, 0, 0]
    assert dm.aptitud(29) == 1 and 29 < max(range(15, 38), key=dm.aptitud) <= 30
    assert 0 < dm.aptitud(17.9) < 0.02


def test_los_vecinos_son_los_de_menos_de_60_km():
    """Contra la cuenta directa de todos los pares. Falla si el recorrido por latitud corta antes de tiempo."""
    lugares = dm.distritos()[::7]
    directo = {(i, j) for i, j in itertools.permutations(range(len(lugares)), 2) if dm.distancia_km(lugares[i], lugares[j]) < 60}
    assert {(i, j) for i, v in enumerate(dm.vecinos(lugares)) for j, _ in v} == directo


def test_la_distancia_entre_piura_y_lima():
    """Unos 850 km en línea recta. Falla si se confunde latitud con longitud o si falta el coseno."""
    d = {x.codigo: x for x in dm.distritos()}
    assert dm.distancia_km(d["200101"], d["150101"]) == pytest.approx(850, abs=20)


def _tres():
    calor = (27.0, 0, 0, 0, 0)
    return [dm.Distrito("200101", -5.0, -80.0, 100_000, 1.0, calor), dm.Distrito("200102", -5.1, -80.0, 50_000, 0.0, calor),
            dm.Distrito("230101", -18.0, -70.0, 100_000, 0.0, calor)]


def test_los_rasgos_de_un_caso_hecho_a_mano():
    """El vecino aporta su tasa por la población propia. Falla si se cuenta al distrito como vecino de sí mismo."""
    d = _tres()
    casos = [[0] * 8 + [10, 10, 20, 20], [0] * 12, [0] * 12]
    a, b, lejos = dm.rasgos(casos, 50, d, dm.vecinos(d))
    assert (a.ult2, a.ult4, a.ult12, a.antes4) == (40, 60, 60, 0)
    assert a.fuentes[:5] == pytest.approx((80, 60, 20, 0, 100_000 * 60 / 150_000))
    assert b.fuentes[3] == pytest.approx(50_000 * 60 / 100_000)  # la tasa del vecino, 60 por 100 000, en 50 000 personas
    assert lejos.fuentes[3] == lejos.fuentes[4] == 0
    assert a.propio[0] == pytest.approx(math.log(81 / 61))       # ritmo entero: tiene más de 20 casos


def test_lo_esperado_sube_con_los_casos_y_con_los_vecinos():
    """Falla si un coeficiente cambia de lado o si los aportes no suman el total."""
    d, m = _tres(), dm.modelo()

    def espera(propios, vecinos):
        return m.espera(dm.rasgos([[propios] * 12, [vecinos] * 12, [0] * 12], 50, d, dm.vecinos(d))[0])
    nada, uno, varios, rodeado = espera(0, 0), espera(1, 0), espera(20, 0), espera(1, 40)
    assert nada.casos < uno.casos < varios.casos and uno.casos < rodeado.casos and uno.p_brote < rodeado.p_brote
    assert sum(varios.aportes) == pytest.approx(varios.casos, abs=1e-3)


def test_el_frio_frena_la_entrada():
    d = [x._replace(temperatura=(12.0, 0, 0, 0, 0)) for x in _tres()]
    casos = [[0] * 12, [40] * 12, [0] * 12]
    frio = dm.modelo().espera(dm.rasgos(casos, 50, d, dm.vecinos(d))[0]).casos
    assert frio < 0.6 * dm.modelo().espera(dm.rasgos(casos, 50, _tres(), dm.vecinos(d))[0]).casos


def test_la_base_tiene_a_todo_el_pais():
    """El total del censo es el de la fila TOTAL de la tabla del INEI. Falla si se pierde o se repite un distrito."""
    base = dm.base()["distritos"]
    assert len(base) == 1891 and sum(b["poblacion"] for b in base.values()) == 32_706_028
    partes = [b[k] for b in base.values() for k in ("guarda", "sinRed", "cisterna", "noDiario", "pocasHoras", "pilon")]
    assert 0 <= min(partes) and max(partes) <= 100


def test_la_temperatura_habitual_de_enero_distingue_puna_costa_y_selva():
    """Cerro de Pasco, Lima, Iquitos y Piura. Falla si las columnas de temperatura se cruzan entre distritos."""
    lugares = {d.codigo: d for d in dm.distritos()}
    pasco, lima, iquitos, piura = (dm.temperatura(lugares[c], 3) for c in ("190101", "150101", "160101", "200101"))
    assert pasco < 10 < 20 < lima < iquitos and piura > 25


def test_el_modelo_publicado_gana_al_mapa_de_casos_hacia_atras():
    """Un reajuste que no mejore al mapa de casos no se publica. Falla con un ``den_modelo.json`` así."""
    r = dm.ficha()["retroprueba"]
    assert r["origenes"] >= 60 and r["alto"]["50"]["mapa"] < r["alto"]["50"]["modelo"] < r["alto"]["50"]["tope"]
    assert r["diferencia"]["alto50"]["mapa"][1] > 0 and r["publicada"]["ventaja"]["mapa"][1] > 0
    assert r["publicada"]["desdeP"] == den_lista.P_MINIMA and r["error"]["contraRepetir"][2] < 1
    marcados = [b["empezaron"] / b["marcados"] for b in r["probabilidad"]]
    assert marcados == sorted(marcados)


# --- La ventana de semanas ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("dia, semana", [(22, 49), (23, 50), (24, 50), (29, 50), (30, 51)])
def test_la_ultima_semana_cerro_hace_cuatro_dias(dia, semana):
    """La SE 50 terminó el sábado 19. Falla con tres días o con cinco."""
    assert ultima({2026: anio(date(2026, 12, dia), 52)}) == (2026, semana)


def test_el_periodo_son_las_cuatro_semanas_completas_que_siguen():
    assert periodo((2026, 50)) == (date(2026, 12, 27), date(2027, 1, 23))


def test_cada_semana_se_completa_segun_los_dias_que_pasaron():
    """El 24 de diciembre la SE 50 tiene 5 días (72 %) y la SE 49, 12 (95,5 %). Falla si se corrige toda la ventana igual."""
    v = ventana({2026: anio(date(2026, 12, 24), 51, {"200101": [191] * 51}, [300] * 51)}, ["200101", "200104"])
    assert v.casos["200101"][-3:] == pytest.approx([191, 200, 191 / 0.72])
    assert v.casos["200104"] == [0] * 12 and v.avisos == []
    assert v.pais == [300] * 12


def test_el_modelo_no_ve_los_conteos_de_1_a_4():
    """Dos lecturas que solo cambian en una casilla de 1 a 4 dan la misma ventana. Falla si el modelo recibe el número: con lo
    esperado, que es público y se repite cada día, se podría deducir."""
    def de(n):
        return ventana({2026: anio(date(2026, 12, 24), 51, {"200101": [n] * 51})}, ["200101"])
    assert de(1) == de(4) and de(3).vistos["200101"] == [None] * 12
    assert de(4).casos["200101"][0] == 2 and de(5).casos["200101"][0] == 5


def test_enero_usa_el_archivo_del_anio_anterior():
    """La lectura de 2027 trae solo 2027. Una casilla tapada vale 2. Falla si diciembre se toma como cero."""
    viejo = anio(date(2027, 1, 11), 52, {"200101": [30] * 51 + [None]}, [900] * 52)
    v = ventana({2027: anio(date(2027, 1, 27), 3, {"200101": [40, 41, 42]}, [70, 80, 90]), 2026: viejo}, ["200101"])
    assert v.pais == [900] * 9 + [70, 80, 90]
    assert v.semana == (2027, 3)
    assert v.casos["200101"][-5:] == pytest.approx([30 / 0.98, 2 / 0.89, 40, 41 / 0.945, 42 / 0.64])


def test_una_semana_que_no_se_leyo_cerrada_se_estima_y_se_dice():
    """El CDC pasó a 2027 antes de que cerrara la SE 52. Falla si queda en cero o si no se avisa."""
    viejo = anio(date(2026, 12, 31), 52, {"200101": [30] * 50 + [20, 1]})
    v = ventana({2027: anio(date(2027, 1, 13), 1, {"200101": [70]}), 2026: viejo}, ["200101"])
    esperada = (20 / 0.72 + 70 / 0.64) / 2
    assert v.casos["200101"][-2] == pytest.approx(esperada) and v.vistos["200101"][-2] is None
    assert [a["codigo"] for a in v.avisos] == ["den-semana-hueco"] and "SE 52 de 2026" in v.avisos[0]["texto"]


def test_sin_el_archivo_del_anio_anterior_no_hay_lista():
    """Falla si las semanas que faltan se completan con ceros, o si se dice que la sala está caída: lo que falta es el archivo."""
    with pytest.raises(den_lista.SinAnioAnterior, match="faltan semanas anteriores: SE 44 de 2026"):
        ventana({2027: anio(date(2027, 1, 27), 3, {"200101": [40, 41, 42]})}, ["200101"])


def test_con_el_anio_anterior_a_medias_se_estiman_dos_semanas_y_no_tres():
    """El archivo de 2026 se dejó de leer antes de que terminara el año. Falla si se inventan tres semanas seguidas, o si se deja de
    publicar por dos."""
    def con(semanas):
        viejo = anio(date(2027, 1, 20), semanas, {"200101": [30] * semanas})
        return ventana({2027: anio(date(2027, 1, 27), 3, {"200101": [40, 41, 42]}), 2026: viejo}, ["200101"])
    assert [a["codigo"] for a in con(50).avisos] == ["den-semana-hueco"] * 2
    with pytest.raises(den_lista.SinAnioAnterior, match="SE 50 de 2026, SE 51 de 2026, SE 52 de 2026"):
        con(49)


def _con(malas: dict[int, int]) -> dict:
    """2026 hasta la semana 50 en catorce distritos, con 100 casos más cada semana; ``malas``: semana → de cuál trae los casos (0, ninguno)."""
    def casos(s: int) -> int:
        return 100 * malas.get(s, s)
    return {2026: anio(date(2026, 12, 23), 50, {c: [casos(s) for s in range(1, 51)] for c in CODIGOS[:14]}, [14 * casos(s) for s in range(1, 51)])}


@pytest.mark.parametrize("malas, dice", [({45: 0}, ["no trae ningún caso en el país"]), ({45: 44}, ["trae los mismos casos que la anterior en todos los distritos"]),
                                         ({45: 0, 47: 46}, ["no trae ningún caso en el país", "trae los mismos casos que la anterior en todos los distritos"]), ({45: 43}, [])])
def test_una_semana_que_no_puede_ser_se_estima_y_se_dice(malas, dice):
    """Falla si un cero de la fuente pasa por una semana sin dengue, si la copia de la anterior entra como buena o si no se dice cuál fue."""
    v = ventana(_con(malas), CODIGOS[:14])
    assert [a["texto"] for a in v.avisos] == [f"La SE {s} de 2026 {x}: se estimó con las de los lados." for s, x in zip(malas, dice)]
    assert (v.casos[CODIGOS[0]][6], v.pais[6]) == ((4500, None) if dice else (4300, 14 * 4300))


def test_con_tres_semanas_que_no_pueden_ser_no_hay_lista():
    """No le falta el año anterior: la fuente está mal. Falla si se inventan tres, o si el motivo manda a buscar el archivo de diciembre."""
    with pytest.raises(FuenteCaida, match="no sirven: SE 41 de 2026, SE 43 de 2026, SE 45 de 2026") as e:
        ventana(_con({41: 0, 43: 0, 45: 0}), CODIGOS[:14])
    assert not isinstance(e.value, den_lista.SinAnioAnterior)


def test_con_huecos_en_los_dos_anios_no_se_manda_a_buscar_diciembre():
    """Falta una semana de 2026 y dos de 2027 no pueden ser. Falla si el código es el de que falta el año anterior: bajarlo no arregla nada."""
    huecos = {(2026, 52): "no se pudo leer cerrada", (2027, 2): "no trae ningún caso en el país", (2027, 4): "no trae ningún caso en el país"}
    with pytest.raises(FuenteCaida, match="no sirven") as e:
        den_lista._alcanza(huecos, 2027)
    assert not isinstance(e.value, den_lista.SinAnioAnterior)


@pytest.mark.parametrize("distritos, pais, repetida", [(12, 24, True), (11, 24, False), (12, 25, False)])
def test_cuando_dos_semanas_son_la_misma(distritos, pais, repetida):
    """Con las casillas tapadas, dos semanas con pocos casos se parecen: el total del país las distingue. Falla si se mueve el límite de doce o si no
    se mira el total."""
    a = anio(date(2026, 12, 23), 2, {str(i): [2, 2] for i in range(distritos)}, [24, pais])
    assert bool(den_lista.rara(a, 2)) == repetida and den_lista.rara(a, 1) is None


def _doce(ultimas: list, relleno: int = 0) -> list:
    return [relleno] * (12 - len(ultimas)) + ultimas


@pytest.mark.parametrize("ultimas, desde", [
    ([100, 49], "19/12/2026"), ([100, 50], None), ([99, 9], None),
    ([40, 0], "19/12/2026"), ([39, 0], None), ([10, 10, 10, 10, 0], "19/12/2026"), ([40, 1, 1, 1, 0], "19/12/2026"), ([40, 1, 1, 1, 1, 0], None),
    ([20, 20, 0, 0], "12/12/2026"), ([20, 20, 0, 1], None),  # ya ninguno
    ([40, 0, 0, 0, 0], "28/11/2026"), ([40, 0, 0, 0, 0, 0], None),              # y se avisa también cuatro semanas
    ([200, 90, 0], "12/12/2026"),                                              # primero cayó y después nada: desde que cayó
    ([100, 49, 49, 49, 49], "28/11/2026"), ([100, 49, 49, 49, 49, 49], None),  # sigue callado: se avisa cuatro semanas
    ([100, 49, 50], None), ([100, 60, 40], None),                              # se recuperó; bajó de a poco
    ([100, None, 49], "19/12/2026"), ([100, None, 50], None)])                 # con una semana sin leer en medio, también la mitad
def test_un_departamento_que_se_calla_se_avisa_mientras_siga_asi(ultimas, desde):
    """Falla si una caída a menos de la mitad pasa por mejora, si se avisa con pocos casos, si el aviso dura una sola semana, si sigue
    cuando ya se recuperó, o si la semana estimada con las de los lados parte la caída en dos."""
    leidas = _doce(ultimas)
    piura = [70.0 if n is None else n for n in leidas]
    casos = {"200101": [n - n // 3 for n in piura], "200601": [n // 3 for n in piura], "150101": [500] * 12}
    v = den_lista.Ventana((2026, 50), casos, {}, [n if n is None else 1 for n in leidas], [])
    avisos = den_lista.silencios(v)
    assert den_lista.silencios(v, ["20", "1501"]) == []  # el que falta en la fuente ya tiene su aviso, con otra fecha
    assert [(a["texto"].partition(":")[0], a["texto"].partition(" el ")[2][:10]) for a in avisos] == [("Piura", desde)] * bool(desde)


@pytest.mark.parametrize("ultimas, avisa", [
    ([100, 181], True), ([100, 180], False), ([180, 100], False), ([181, 100], True), ([99, 990], False),
    ([100, 181, 181, 181, 181], True), ([100, 181, 181, 181, 181, 181], False),
    ([100, None, 240], False), ([100, None, 241], True), ([350, None, None, 100], False), ([351, None, None, 100], True)])
def test_un_salto_del_total_del_pais_se_avisa(ultimas, avisa):
    """En enero no hay un corte del mismo año con qué comparar. Falla si se mueve un límite, si no se mira hacia los dos lados, si con pocos
    casos también avisa o si la semana estimada, que sale del promedio de las dos, esconde el salto."""
    leidas = _doce(ultimas, ultimas[0])
    casos = {"150101": [150.0 if n is None else n - 7 for n in leidas], "200101": [7.0] * 12}  # la que no se leyó, a medio camino
    avisos = den_lista.salto_del_pais(den_lista.Ventana((2027, 1), casos, {}, [n if n is None else 1 for n in leidas], []))
    assert [a["codigo"] for a in avisos] == ["den-pais-salta"] * avisa


def test_con_menos_de_cinco_semanas_leidas_tambien_se_compara():
    """La sala volvió después de meses sin leerse. Falla si con pocas semanas cada una se compara consigo misma y nunca avisa."""
    def con(*ultimas):
        return den_lista.Ventana((2026, 50), {"200101": [150.0] * 10 + [*ultimas]}, {}, [None] * 10 + [1, 1], [])
    assert [a["codigo"] for f in (den_lista.salto_del_pais, den_lista.silencios) for a in f(con(100, 40))] == ["den-pais-salta", "den-silencio"]


def test_el_salto_del_pais_dice_entre_que_semanas(lectura):
    """La semana estimada no se nombra. Falla si se corren las fechas del aviso: quien lo lee iría a mirar otra semana."""
    v = den_lista.Ventana((2027, 1), {"150101": [130.0] * 9 + [100, 170, 900]}, {}, [1] * 10 + [None, 1], [])
    assert "entre la semana que terminó el 26/12/2026 y la que terminó el 09/01/2027" in den_lista.salto_del_pais(v)[0]["texto"]


@pytest.mark.parametrize("veces, avisa", [(1, False), (4, True)])
def test_el_salto_del_pais_llega_al_documento(lectura, tmp_path, veces, avisa):
    """La primera semana de 2027 trae los casos de la 50, o cuatro veces más; la 51 y la 52 no se leyeron cerradas. Falla si el aviso se
    calcula y no se publica, o si se compara con las dos que se estimaron."""
    dengue.arma(lectura, tmp_path, AHORA)
    enero = den_sala.Lectura(date(2027, 1, 14), 2027, {c: [veces * v[49]] * 2 for c, v in lectura.casos.items()}, [veces * lectura.pais[49]] * 2, [])
    codigos = [a["codigo"] for a in dengue.arma(enero, tmp_path, datetime(2027, 1, 15, 3, tzinfo=timezone.utc))["avisos"]]
    assert codigos.count("den-semana-hueco") == 2 and codigos.count("den-pais-salta") == avisa


def test_el_silencio_de_un_departamento_llega_al_documento(lectura, tmp_path):
    """La lectura real, sin la SE 50 de Lambayeque. Falla si el aviso se calcula y no se publica."""
    sin = {c: [n if c[:2] != "14" or i != 49 else 0 for i, n in enumerate(v)] for c, v in lectura.casos.items()}
    avisos = dengue.arma(lectura._replace(casos=sin), tmp_path, AHORA)["avisos"]
    assert [(a["codigo"], a["texto"].partition(":")[0]) for a in avisos] == [("den-silencio", "Lambayeque")]


@pytest.mark.parametrize("antes, ahora, avisa", [([18, 20, 17, 19], 100, True), ([18, 20, 17, 19], 99, False), ([21, 18, 17, 19], 100, False), ([18, 17, 19, 21], 100, False),
                                                 ([None] * 4, 100, True), ([0, 0, 0, 0], 99, False)])
def test_un_distrito_que_se_dispara_se_avisa(antes, ahora, avisa):
    """Desde 100 casos y cinco veces cualquiera de las cuatro semanas anteriores. Falla si se mueve un límite, si una casilla
    tapada tumba la cuenta o si se mira la cifra ya completada, que sube sola con la corrección del atraso."""
    vistos = {"150115": [900] * 7 + antes + [ahora], "150101": [500] * 12}
    v = den_lista.Ventana((2026, 50), {c: [9999.0] * 12 for c in vistos}, vistos, [], [])
    assert [a["texto"].partition(" tiene")[0] for a in den_lista.saltos(v)] == ["La Victoria, Lima: en la semana que terminó el 19/12/2026"] * avisa


@pytest.mark.parametrize("semanas, avisa", [([20, 20, 20, 20, 100, 110], True), ([20, 20, 20, 21, 100, 110], False), ([20, 20, 20, 20, 100, 90, 95], False)])
def test_una_carga_en_las_dos_ultimas_semanas_tambien_se_avisa(semanas, avisa):
    """La fuente estuvo ocho días sin responder y volvió con dos semanas nuevas infladas: la última no salta contra la de al lado.
    Falla si solo se mira la última, si no se dice cuál fue o si se sigue avisando a la tercera semana."""
    v = den_lista.Ventana((2026, 50), {"150115": [0.0] * 12}, {"150115": [20] * (12 - len(semanas)) + semanas}, [], [])
    assert [(a["codigo"], "que terminó el 12/12/2026" in a["texto"]) for a in den_lista.saltos(v)] == [("den-salto", True)] * avisa


def test_el_salto_de_un_distrito_llega_al_documento(lectura, tmp_path):
    """La lectura real con una carga de 3 000 casos en una semana en Tacna. Falla si se calcula y no se publica."""
    casos = {**lectura.casos, "230101": [0] * 49 + [3000, 0]}
    avisos = dengue.arma(lectura._replace(casos=casos), tmp_path, AHORA)["avisos"]
    assert [(a["codigo"], a["texto"].partition(":")[0]) for a in avisos] == [("den-salto", "Tacna, Tacna")]


# --- Las listas -----------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def corrida(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("dengue")
    return dengue.arma(leida(), carpeta, AHORA), carpeta


#: Lo que falta por llegar en cada una de las ocho últimas semanas, a mano: SE 43 a 50 al corte del 24 de diciembre.
FALTA = [1, 1, 1, 1, 1, 1, 0.955, 0.72]


def ultimas(lectura, codigo, desde=4, hasta=8):
    """Los casos de cuatro semanas de un distrito, ya completados, contados fuera del programa."""
    semanas = lectura.casos.get(codigo, [0] * 51)[42:50]
    return sum(n / f for n, f in list(zip(semanas, FALTA))[desde:hasta])


def codigos(doc: dict, *listas: str) -> list[str]:
    return [f["codigo"] for k in listas for f in doc[k]]


def test_el_24_de_diciembre_lima_va_primero(corrida):
    """En diciembre de 2026 el brote crecía en Lima. El mapa de casos ponía primero a Chiclayo. Falla si se ordena por casos."""
    doc, _ = corrida
    assert {f["provincia"] for f in doc["alto"][:5]} == {"Lima"} and doc["alto"][0]["nombre"] == "San Juan de Lurigancho"
    assert max(doc["alto"], key=lambda f: f["ultimas4"]["casos"])["nombre"] == "Chiclayo"


def test_los_casos_de_una_fila_son_los_de_la_sala(corrida, lectura):
    """Contra la lectura, sin pasar por la ventana. Falla si se corren las semanas o si la tasa por habitante cambia de escala."""
    for f in corrida[0]["alto"]:
        n = lectura.casos[f["codigo"]]
        assert (f["ultimas4"]["casos"], f["anteriores4"]["casos"]) == (sum(n[46:50]), sum(n[42:46]))
        assert f["por100mil"] == pytest.approx(sum(n[46:50]) * 100_000 / f["contexto"]["poblacion"], abs=0.51)


def test_los_casos_del_pais_son_los_notificados_y_aparte_los_estimados(corrida, lectura):
    """Falla si se publica como notificado lo que se completó, o si los dos periodos se cruzan."""
    p = corrida[0]["pais"]
    assert (p["ultimas4"], p["anteriores4"]) == (sum(lectura.pais[46:50]), sum(lectura.pais[42:46]))
    assert p["estimado4"] == pytest.approx(sum(ultimas(lectura, c) for c in CODIGOS), rel=0.01) and p["estimado4"] > p["ultimas4"]
    assert p["estimadoAnteriores4"] == pytest.approx(sum(ultimas(lectura, c, 0, 4) for c in CODIGOS), rel=0.015)


@pytest.fixture(scope="module")
def con_casos(lectura):
    return {c for c in CODIGOS if ultimas(lectura, c) >= 10}


def test_mas_casos_y_otros_tienen_a_todos_los_que_ya_tienen_casos(corrida, con_casos):
    """Cada distrito con 10 casos o más está en una lista, y en una sola. Falla si uno queda fuera o si entra uno que tiene menos."""
    alto, otros = (set(codigos(corrida[0], k)) for k in ("alto", "otros"))
    assert con_casos == alto | otros and not alto & otros
    esperados = [f["esperado"] for f in corrida[0]["alto"]]
    assert len(alto) == 50 and esperados == sorted(esperados, reverse=True)


def test_puede_empezar_los_tiene_a_todos_desde_10_de_probabilidad(corrida, con_casos):
    """Falla si la lista se corta en 50, si el límite se mueve o si entra un distrito que ya tiene casos."""
    p = json.loads((corrida[1] / "emitidos/2026-50.json").read_text())["pBrote"]
    entra = codigos(corrida[0], "entra")
    assert set(entra) == {c for c, x in p.items() if x >= 0.1} - con_casos and len(entra) > 50


def test_ningun_distrito_con_casos_se_pierde_aunque_tenga_casillas_tapadas(tmp_path):
    """Con casillas de 1 a 4, que cuentan 2, sigue en una de las tres listas. Falla si la definición de una y otra no encajan."""
    doc = dengue.arma(_chicos(), tmp_path, AHORA)
    sellado = json.loads((tmp_path / "emitidos/2026-50.json").read_text())
    assert set(sellado["conCasos"]) <= set(codigos(doc, "alto", "entra", "otros"))


def test_una_semana_tranquila_tambien_se_publica(lectura, tmp_path):
    """La muestra es del pico de un brote. Aquí solo 20 distritos tienen casos y, por lo esperado, entre los 50 primeros hay vecinos
    que casi no tienen. Falla si uno sale en dos listas: el contrato rechazaría el documento y la lista se congelaría meses."""
    veinte = sorted(lectura.casos, key=lambda c: -sum(lectura.casos[c][46:50]))[:20]
    casos = {c: lectura.casos[c] for c in veinte}
    doc = dengue.arma(lectura._replace(casos=casos, pais=[sum(v[s] for v in casos.values()) for s in range(51)]), tmp_path, AHORA)
    sellado = json.loads((tmp_path / "emitidos/2026-50.json").read_text())
    assert set(codigos(doc, "alto")) == set(veinte) == set(sellado["listas"]["modelo"]) and len(sellado["listas"]["mapa"]) == 20
    assert len(set(sorted(sellado["esperado"], key=sellado["esperado"].get)[-50:]) - set(veinte)) == 30 and doc["otros"] == []
    assert validar.validar("dengue", doc) == [] == validar.validar("dengue-resumen", dengue.resumen(doc))


def test_lo_esperado_cae_en_su_rango_y_cada_entrada_dice_por_que(corrida):
    doc, _ = corrida
    assert all(f["rango"][0] <= f["esperado"] <= f["rango"][1] for f in doc["alto"] + doc["otros"])
    assert all(f["razones"] and f["contexto"]["agua"] for f in doc["entra"])
    assert not any({"esperado", "casos", "ultimas4", "rango"} & set(f) for f in doc["entra"])  # con tan pocos casos, no se dan


def a_menos_de_60_km(codigo: str) -> list[str]:
    lugares = {d.codigo: d for d in dm.distritos()}
    return [c for c, d in lugares.items() if c != codigo and dm.distancia_km(d, lugares[codigo]) < 60]


def test_los_casos_de_alrededor_son_los_de_los_vecinos(corrida, lectura):
    """Contados a mano para el primero de la lista: todo distrito a menos de 60 km, sin él. Falla si se suman otras semanas."""
    f = next(f for f in corrida[0]["entra"] if "y eran" in " ".join(f["razones"]))
    ahora, antes = (den_lista._miles(den_lista.redondo(sum(ultimas(lectura, c, *cuales) for c in a_menos_de_60_km(f["codigo"]))))
                    for cuales in ((4, 8), (0, 4)))
    assert f"A menos de 60 km se estiman {ahora} casos en cuatro semanas, y eran {antes} en las cuatro anteriores." in f["razones"]


@pytest.fixture
def ficha(monkeypatch):
    """Un modelo de mentira, con números que se siguen a mano."""
    prueba = {"rango": [{"desde": 10, "p10": 0.2, "p90": 3}, {"desde": 30, "p10": 0.5, "p90": 2}, {"desde": 300, "p10": 0.8, "p90": 1.5}],
              "probabilidad": [{"desde": 0.1, "hasta": 0.2, "marcados": 200, "empezaron": 30}, {"desde": 0.2, "hasta": 1, "marcados": 50, "empezaron": 20}]}
    monkeypatch.setattr(dm, "ficha", lambda: {"id": "de-mentira", "retroprueba": prueba})


@pytest.mark.parametrize("esperado, dice", [(4, [1, 12]), (29, [6, 87]), (30, [15, 60]), (299, [150, 600]), (400, [320, 600])])
def test_cada_tamano_tiene_su_rango(ficha, esperado, dice):
    """Falla si a todos se les da el mismo factor o si un límite se corre."""
    assert den_lista.rango(esperado) == dice


@pytest.mark.parametrize("p, de100", [(0.099, None), (0.1, 15), (0.199, 15), (0.2, 40), (1.0, 40)])
def test_de_cada_100_marcados_en_cuantos_empezo(ficha, p, de100):
    """Es la frecuencia medida hacia atrás, no la probabilidad del modelo, que se pasa. Falla si se publica la otra."""
    assert den_lista.de_cada_100(p) == de100


@pytest.mark.parametrize("codigo, dice", [
    ("200114", "Unas 39 000 viviendas, el 98 %, tienen que guardar agua (sin red 43 %, no todos los días 42 %). El 6 % usa un pilón público."),
    ("150132", "Unas 41 000 viviendas, el 13 %, tienen que guardar agua (con cisterna 7 %, no todos los días 4 %). El 8 % usa un pilón público."),
    ("150122", "Casi todas las viviendas con red reciben agua todos los días, más de seis horas.")])
def test_lo_que_dice_el_censo_del_agua(codigo, dice):
    """Tambo Grande, San Juan de Lurigancho (poco porcentaje y muchas viviendas) y Miraflores. Falla si la cisterna se cuenta
    dos veces, dentro y fuera de «sin red», o si quien usa un pilón a diario aparece como que tiene red."""
    assert den_lista.agua(dm.base()["distritos"][codigo]) == dice


def test_las_partes_del_agua_suman_lo_que_dicen_sumar():
    """Falla si una vivienda cuenta en dos partes."""
    for b in dm.base()["distritos"].values():
        assert b["guarda"] == pytest.approx(b["sinRed"] + b["cisterna"] + b["noDiario"] + b["pocasHoras"], abs=0.21)


def _numeros_de_casos(doc: dict) -> list:
    return [f[k]["casos"] for f in doc["alto"] for k in ("ultimas4", "anteriores4")]


def _chicos():
    """La lectura de la muestra con 40 distritos que vuelven a tener casillas de 1 a 4."""
    m = leida()
    casos = {c: list(v) for c, v in m.casos.items()}
    for i, c in enumerate(sorted(casos, key=lambda c: -sum(casos[c][46:50]))[:40]):
        casos[c][46 + i % 4] = 1 + i % 4
    return m._replace(casos=casos)


def test_ningun_archivo_publica_un_conteo_de_1_a_4(tmp_path):
    """Falla si se guarda o se publica una casilla sin tapar."""
    doc = dengue.arma(_chicos(), tmp_path, AHORA)
    casillas = set(itertools.chain(*json.loads((tmp_path / "casos/2026.json").read_text())["casos"].values()))
    assert None in casillas and not casillas & {1, 2, 3, 4}
    assert not set(_numeros_de_casos(doc)) & {1, 2, 3, 4} and any(f["ultimas4"]["oMas"] for f in doc["alto"])


def test_restar_no_revela_lo_que_se_tapo(tmp_path):
    """Dos lecturas que solo difieren en una casilla tapada (1 o 4) publican y archivan lo mismo, letra por letra. Falla si la
    suma de cuatro semanas, lo esperado o lo sellado incluyen el número que se ocultó."""
    una, otra = _chicos(), _chicos()
    distrito = next(c for c, v in una.casos.items() if v[46] == 1)
    otra.casos[distrito][46] = 4
    docs = [dengue.arma(m, tmp_path / n, AHORA) for n, m in (("a", una), ("b", otra))]
    assert distrito in {f["codigo"] for f in docs[0]["alto"]} and docs[0] == docs[1]
    for archivo in ("casos/2026.json", "emitidos/2026-50.json", "cortes.json"):
        assert (tmp_path / "a" / archivo).read_text() == (tmp_path / "b" / archivo).read_text()


@pytest.mark.parametrize("x, dice", [(7.4, 7), (54.6, 55), (1234, 1200), (99.6, 100), (7470, 7500), (0.2, 0)])
def test_lo_esperado_se_da_con_dos_cifras(x, dice):
    assert den_lista.redondo(x) == dice


# --- El contrato ------------------------------------------------------------------------------------------------------------

def test_los_ejemplos_del_contrato_son_lo_que_escribe_el_programa():
    """Falla si el documento cambia y el ejemplo se queda atrás. Para rehacerlos: ``python tests/dengue_muestra.py``."""
    for nombre, doc in ejemplos().items():
        assert json.loads((CONTRATO / "ejemplos" / f"{nombre}.json").read_text(encoding="utf-8")) == doc, nombre


def test_los_dos_documentos_dicen_que_no_son_oficiales():
    """Falla si la nota se pierde de uno de los dos: la línea del tablero solo lee el corto."""
    assert all("No es un aviso ni una lista oficial" in d["nota"] for d in ejemplos().values())
