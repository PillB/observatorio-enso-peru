"""Los feriados: qué fechas son, con qué se comparan y si la cuenta devuelve lo que se puso en un mercado inventado. Ninguna prueba lee las toneladas verdaderas."""

from __future__ import annotations

import csv
import gzip
import json
from collections import Counter
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos_feriados as fer  # noqa: E402
from enso.cadenas import efectos_lp as lp  # noqa: E402
from enso.cadenas.efectos_panel import calendario  # noqa: E402
from enso.cadenas.pronostico_panel import semana_de  # noqa: E402

PRIMERA, SEMANAS = semana_de(date(2019, 1, 7)), 364
X = fer.semanas(PRIMERA, SEMANAS)


def _s(dia: date) -> int:
    return semana_de(dia) - PRIMERA


# --- Las fechas ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("domingo", [date(2019, 4, 21), date(2020, 4, 12), date(2021, 4, 4), date(2022, 4, 17), date(2023, 4, 9), date(2024, 3, 31), date(2025, 4, 20), date(2026, 4, 5),
                                     date(1981, 4, 19), date(2038, 4, 25)])
def test_pascua_cae_donde_dice_el_calendario(domingo):
    assert fer.pascua(domingo.year) == domingo


def test_un_feriado_nuevo_cuenta_desde_su_ley_y_antes_sirve_de_control():
    assert [len(fer.feriados(a)) for a in (2021, 2022, 2023, 2024)] == [12, 14, 15, 16]
    assert date(2023, 7, 23) in fer.feriados(2023) and date(2023, 6, 7) in fer.todavia_no(2023) and date(2024, 6, 7) in fer.feriados(2024) and fer.todavia_no(2024) == {}
    assert [fer.feriados(2025)[date(2025, 4, d)] for d in (17, 18)] == [fer.SANTA] * 2


@pytest.mark.parametrize("dia, clase, dias, domingo, control", [
    (date(2024, 12, 25), "fin de año", 1, False, ""), (date(2022, 7, 28), "Fiestas Patrias", 2, False, ""), (date(2023, 10, 8), "", 0, True, ""), (date(2023, 6, 7), "", 0, False, "antes"),
    (date(2020, 12, 9), "8 de diciembre", 1, False, ""),  # el 9 todavía no era feriado, pero el martes 8 sí
    (date(2022, 12, 9), "8 de diciembre", 2, False, ""),  # jueves y viernes: lleva el nombre del primero
    (date(2019, 12, 9), "", 0, False, "antes"),           # lunes: el 8 cayó en domingo, en la semana de antes
    (date(2021, 8, 6), "", 0, False, ""),                 # todavía no era feriado, pero la semana de antes es la de Fiestas Patrias
    (date(2024, 7, 28), "23 de julio", 1, False, ""),     # el 28 cayó en domingo, pero esa semana ya tenía el martes 23
    (date(2024, 4, 12), "", 0, False, "otra Semana Santa"),
    (date(2019, 9, 18), "", 0, False, ""),
])
def test_cada_semana_es_de_feriado_de_control_o_de_nada(dia, clase, dias, domingo, control):
    s = _s(dia)
    assert (X.clase[s], X.dias[s], X.domingo[s], X.control[s]) == (clase, dias, domingo, control)


def test_la_semana_de_un_feriado_en_domingo_no_es_libre_y_sus_vecinas_si():
    s = _s(date(2023, 10, 8))
    assert X.libre[s - 1:s + 2].tolist() == [True, False, True]


CASOS = fer.con_vara([s for s in range(SEMANAS) if X.dias[s] and not X.cuarentena[s]], X.libre)


def test_salen_los_mismos_feriados_que_le_salen_a_metodos():
    """Los contó con otro programa (``que-mueve/fer4.py``). En semanas libres él cuenta 171 y aquí salen 170: la del 7 de enero de 2019 viene después de Año Nuevo."""
    assert int((X.dias[~X.cuarentena] > 0).sum()) == 66 and len(CASOS) == 59
    assert len(lp.episodios(np.isin(np.arange(SEMANAS), [*CASOS]))) == 32 and X.libre.sum() == 170
    clases = Counter(X.clase[s] for s in CASOS)
    assert clases["fin de año"] == 10 and "23 de julio" not in clases


def test_los_controles_son_los_catorce_que_aprobo_validacion():
    assert Counter(filter(None, X.control)) == {"antes": 5, "otra Semana Santa": 9}
    assert len(fer.con_vara([s for s, que in enumerate(X.control) if que], X.libre)) == 14


def test_las_semanas_del_borde_miran_lo_que_hay_fuera_de_la_muestra():
    """La semana del 7 de enero de 2019 viene después de Año Nuevo, y la del 15 de diciembre de 2025, antes de Navidad."""
    assert not X.libre[0] and X.libre[1]
    corta = fer.semanas(_s(date(2025, 12, 15)) - 10 + PRIMERA, 11)
    assert corta.dias[-1] == 0 and not corta.libre[-1]


def test_una_muestra_que_cruza_el_anio_trae_los_feriados_de_los_dos():
    assert fer.semanas(semana_de(date(2024, 12, 16)), 4).dias.tolist() == [0, 1, 1, 0]


# --- La vara ---------------------------------------------------------------------------------------------------------------

def test_la_vara_son_las_dos_libres_mas_cercanas_de_cada_lado_a_seis_semanas_o_menos():
    libre = np.zeros(20, bool)
    libre[[3, 4, 5, 8, 12, 14, 16, 17]] = True
    assert fer.vara(10, libre) == ([8, 5], [12, 14])
    assert fer.vara(18, libre) is None                  # nada libre después
    assert fer.vara(11, libre) == ([8, 5], [12, 14]) and fer.vara(9, libre) == ([8, 5], [12, 14])
    libre[[8, 5]] = False
    assert fer.vara(10, libre) == ([4], [12, 14]) and fer.vara(11, libre) is None  # la 4 queda a siete


# --- La cuenta -------------------------------------------------------------------------------------------------------------

def _mercado(efecto, ruido=0.0):
    """Cinco alimentos de tamaños muy distintos que crecen despacio. ``efecto``: semanas después del feriado → cuánto cambia, en %."""
    rng, llega = np.random.default_rng(5), np.ones((SEMANAS, 5)) * np.array([1, 2, 5, 10, 200]) * (1 + np.arange(SEMANAS) / 2000)[:, None]
    for k, v in efecto.items():
        for s in np.flatnonzero(X.dias > 0):
            if 0 <= s + k < SEMANAS:
                llega[s + k] *= 1 + v / 100
    return llega * (1 + ruido * rng.normal(size=(SEMANAS, 1)) + ruido * rng.normal(size=(SEMANAS, 5)))


def test_devuelve_lo_que_se_puso_aunque_la_gente_se_adelante_y_reponga():
    sale = fer.cifra(fer.cambios(_mercado({-1: 8.0, 0: -10.0, 1: 5.0}), {s: v for s, v in CASOS.items() if not X.dias[[s - 1, min(s + 1, SEMANAS - 1)]].any()}))
    assert sale == pytest.approx(-10, abs=0.1)


def test_la_semana_de_antes_y_la_de_despues_usan_la_misma_vara():
    solos = {s: v for s, v in CASOS.items() if not X.dias[max(s - 2, 0):s].any() and not X.dias[s + 1:s + 3].any()}
    llega = _mercado({-1: 8.0, 0: -10.0, 1: 5.0})
    assert [fer.cifra(fer.cambios(llega, solos, k)) for k in (-1, 1)] == pytest.approx([8, 5], abs=0.3)


def test_cada_alimento_pesa_lo_mismo_aunque_uno_traiga_cien_veces_mas():
    llega = _mercado({})
    llega[[*CASOS], 0] *= 0.5  # solo cae el más chico
    assert fer.cifra(fer.cambios(llega, CASOS)) == pytest.approx(-10, abs=0.2)


def test_lo_que_crece_despacio_no_parece_un_feriado_y_una_vara_torcida_se_nota():
    llega = _mercado({})
    assert abs(fer.cifra(fer.cambios(llega, CASOS))) < 0.1 and abs(fer.antes_contra_despues(llega, CASOS)) < 1
    for a, _ in CASOS.values():
        llega[a] = llega[a].mean(0) * 1.3
    assert fer.antes_contra_despues(llega, CASOS) > 10


def test_contra_el_mes_no_usa_semanas_de_feriado_ni_de_cuarentena():
    llega = np.where((X.dias > 0)[:, None], 60.0, 100.0) * np.ones(5)
    llega[X.cuarentena] = 5
    assert fer.contra_el_mes(llega, X, calendario(PRIMERA, SEMANAS), [*CASOS]) == pytest.approx(-40)


# --- El sorteo -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("semilla", range(5))
def test_un_calendario_falso_solo_usa_semanas_libres_y_separadas(semilla):
    falso = fer.calendario_falso(X.libre, np.random.default_rng(semilla))
    puestos, usadas = np.array(sorted(falso)), np.unique(np.concatenate([np.concatenate(v) for v in falso.values()])).astype(int)
    assert X.libre[puestos].all() and np.diff(puestos).min() >= 3 and 10 <= len(puestos) <= fer.FALSOS
    assert X.libre[usadas].all() and np.abs(usadas[:, None] - puestos[None]).min() >= 2


def test_el_sorteo_no_ve_nada_donde_no_hay_nada_y_ve_lo_que_se_puso():
    salen = {}
    for nombre, efecto in (("nada", {}), ("algo", {0: -10.0})):
        llega = _mercado(efecto, 0.06)
        de_cada, falsos = fer.cambios(llega, CASOS), fer.sorteo(llega, X.libre, 1, 199)
        valor = fer.cifra(de_cada)
        salen[nombre] = fer.rango(valor, falsos, fer.remuestreo(de_cada, 1)), fer.p_valor(valor, falsos)
    (nada, p_nada), (algo, p_algo) = salen["nada"], salen["algo"]
    assert not nada.sin_cero() and p_nada > 0.05 and algo.sin_cero() and p_algo == 1 / 200 and algo.li95 < -10 < algo.ls95


def test_el_rango_es_el_mas_ancho_de_los_dos():
    falsos, casos = np.linspace(-1, 1, 201) + 7, np.linspace(-15, -5, 1001)
    ancho_casos = fer.rango(-10.0, falsos, casos)
    assert (ancho_casos.li95, ancho_casos.ls95) == pytest.approx((-14.75, -5.25)) and (ancho_casos.li80, ancho_casos.ls80) == pytest.approx((-14, -6))
    ancho_sorteo = fer.rango(-10.0, 10 * (falsos - 7), casos)
    assert (ancho_sorteo.li95, ancho_sorteo.ls95) == pytest.approx((-19.5, -0.5), abs=0.06)


def test_el_valor_p_cuenta_los_calendarios_falsos_que_se_apartan_tanto_o_mas_de_su_centro():
    falsos = np.array([0.0, 1, 2, 3, 4])
    assert fer.p_valor(4.0, falsos) == 3 / 6 and fer.p_valor(2.0, falsos) == 1 and fer.p_valor(-9.0, falsos) == 1 / 6


# --- Todo junto ------------------------------------------------------------------------------------------------------------

NOMBRES = ["papa", "cebolla", "limón", "tomate", "zanahoria"]


def _pasan(m: fer.Medido) -> dict:
    return {x.id: x.pasa for x in m.hallazgo.pruebas}


def test_un_efecto_puesto_en_todos_los_feriados_pasa_todas_sus_pruebas():
    m = fer.mide(_mercado({0: -20.0}, 0.05), PRIMERA, NOMBRES, 199)
    assert m.hallazgo.cifra.sin_cero() and m.hallazgo.cifra.valor == pytest.approx(-20, abs=2) and m.hallazgo.episodios == 32
    assert _pasan(m) == dict.fromkeys(("E1", "E2", "E3", "E4", "E5", "E6", "E7"), True)
    assert {"sin 2024", "sin papa", "sin Semana Santa"} <= set(m.hallazgo.sin_uno) and m.al_lado["tomate"] == pytest.approx(-20, abs=3)


@pytest.mark.parametrize("cuanto", [0.8, 0.9])
def test_si_la_epoca_baja_sola_aunque_no_sea_feriado_la_prueba_lo_dice(cuanto):
    """La caída está también, entera o a medias, en las semanas de control: no es solo el feriado."""
    llega = _mercado({0: -20.0}, 0.01)
    llega[[s for s, que in enumerate(X.control) if que]] *= cuanto
    pasan = _pasan(fer.mide(llega, PRIMERA, NOMBRES, 99))
    assert pasan["E4"] and pasan["E5"] and not pasan["E3"]


def test_sin_efecto_el_sorteo_no_pasa():
    assert not _pasan(fer.mide(_mercado({}, 0.05), PRIMERA, NOMBRES, 99))["E4"]


def test_una_vara_torcida_no_pasa():
    """De las dos semanas libres de antes se fue quitando: antes llega bastante menos que después."""
    llega = _mercado({0: -20.0}, 0.01)
    for s in range(SEMANAS - 1):
        if X.libre[s] and X.dias[s + 1:s + 4].any():
            llega[s] *= 0.7
    assert not _pasan(fer.mide(llega, PRIMERA, NOMBRES, 99))["E2"]


@pytest.mark.parametrize("mes, pasa", [(-21.0, True), (-60.0, False), (5.0, False)])
def test_el_otro_camino_pasa_si_cae_dentro_del_rango(monkeypatch, mes, pasa):
    monkeypatch.setattr(fer, "contra_el_mes", lambda *a: mes)
    assert _pasan(fer.mide(_mercado({0: -20.0}, 0.05), PRIMERA, NOMBRES, 99))["E6"] == pasa


def test_sin_el_paro_deja_fuera_sus_semanas_y_nada_mas():
    assert fer._sin_el_paro(np.array([[1.0], [100], [100], [9]]), [date(2022, 11, 21), date(2022, 11, 28), date(2023, 2, 27), date(2023, 3, 6)]) == 5


def test_sin_un_anio_es_sin_ese_y_con_los_demas():
    llega = _mercado({})
    for s in CASOS:
        llega[s] *= 0.5 if calendario(PRIMERA, SEMANAS).anio[s] == 2024 else 1
    sin = fer.mide(llega, PRIMERA, NOMBRES, 19).hallazgo.sin_uno
    assert sin["sin 2024"] == pytest.approx(0, abs=0.1) and sin["sin 2023"] < -5


def test_si_todo_sale_de_una_sola_clase_de_feriado_la_prueba_lo_dice():
    llega = _mercado({}, 0.005)
    for s in CASOS:
        llega[s] *= 0.4 if X.clase[s] == "fin de año" else 1.02
    m = fer.mide(llega, PRIMERA, NOMBRES, 99)
    assert m.hallazgo.cifra.valor < 0 and m.hallazgo.sin_uno["sin fin de año"] > 0 and not _pasan(m)["E5"]


def test_lo_que_va_al_lado_separa_un_dia_de_dos_y_suma_las_tres_semanas():
    llega = _mercado({})
    for s in CASOS:
        llega[s] *= 1 - 0.1 * X.dias[s]
    lado = fer.mide(llega, PRIMERA, NOMBRES, 49).al_lado
    assert (lado["un día"], lado["dos días"]) == pytest.approx((-10, -20), abs=0.2)
    assert lado["las tres juntas"] == pytest.approx(lado["semana de antes"] + lado["semana de después"] + fer.cifra(fer.cambios(llega, CASOS)))


def test_navidad_se_compara_solo_con_las_dos_semanas_libres_de_antes():
    """Lo que entre después no cuenta, los años en que cae domingo tampoco, y los cinco juntos se suman en toneladas."""
    llega, s = np.ones((SEMANAS, 2)) * np.array([100.0, 300.0]), _s(date(2024, 12, 25))
    llega[s], llega[s + 1:s + 7] = [50, 330], 9999
    libres = [v for v in range(s - 6, s) if X.libre[v]][-2:]
    llega[libres[0]], llega[libres[1]] = [80, 300], [120, 300]
    llega[libres[0] - 1] = 9999
    salen = fer.navidades(llega, PRIMERA, range(2019, 2026))
    assert [*salen] == [2019, 2020, 2021, 2023, 2024, 2025] and salen[2024].tolist() == pytest.approx([-50, 10, -5]) and salen[2021].tolist() == [0, 0, 0]


def test_una_navidad_con_una_sola_semana_libre_antes_no_se_cuenta():
    """Antes de la de 2024 son libres las del 18 y el 25 de noviembre: si la historia empieza el 25, falta una."""
    for lunes, hay in ((date(2024, 11, 18), [2024]), (date(2024, 11, 25), [])):
        assert [*fer.navidades(np.ones((8, 2)), semana_de(lunes), [2024])] == hay


# --- Lo que se entrega -----------------------------------------------------------------------------------------------------

def test_un_feriado_que_no_se_ve_dice_hasta_cuanto_podria_ser_y_uno_que_se_ve_espera_su_frase():
    nada, algo = (fer.vinculo(fer.mide(_mercado({0: cuanto}, 0.05), PRIMERA, NOMBRES, 99)) for cuanto in (0.0, -20.0))
    assert nada["evidencia"] == "no-se-ve" and f"de menos de {nada['comoMucho']} %" in nada["frase"] and nada["comoMucho"] - 1 < abs(nada["efecto"]["li95"]) <= nada["comoMucho"]
    assert algo["evidencia"] == "asociacion" and algo["frase"] == ""


def test_la_frase_del_promedio_dice_siempre_cuanto_es_fin_de_anio_y_cuanto_los_demas():
    llega = _mercado({}, 0.0)
    llega[[s for s in range(len(llega)) if X.clase[s] == "fin de año"]] *= 0.7
    medido = fer.mide(llega, PRIMERA, NOMBRES, 49)
    ancho = medido._replace(hallazgo=medido.hallazgo._replace(cifra=fer.Rango(-5.0, -8.0, 1.0, -11.2, 1.2)))
    assert fer.vinculo(ancho)["frase"].endswith("sea de menos de 12 %. Ese promedio junta fin de año (−30 %) y todos los demás (0 %)")


def test_la_ultima_navidad_se_compara_con_las_anteriores_y_dice_si_trajo_menos_que_todas():
    filas = {2024: [-10.0, 5, 0, 0, 0, -8], 2025: [-4.0, -5, 0, 0, 0, -6], 2023: [-6.0, 0, 0, 0, 0, -12], 2026: [-10.5, -5, 1, 0, 0, -11]}
    sale = fer.navidad({a: np.array(v) for a, v in filas.items()})
    assert (sale["anio"], sale["anteriores"]) == (2026, [2023, 2024, 2025])
    assert sale["de"]["papa"] == {"ahora": -10.5, "medio": -6, "menor": -10, "mayor": -4, "menosQueTodas": True}
    assert not sale["de"]["cebolla"]["menosQueTodas"] and sale["de"][fer.CINCO] == {"ahora": -11, "medio": -8, "menor": -12, "mayor": -6, "menosQueTodas": False}


PAPA, TOMATE, CEBOLLA = fer.EnNavidad(9707, 13509, 10596), fer.EnNavidad(1512, 1840, 1546), fer.EnNavidad(3152, 4194, 2247)
FIRMADA = "En Navidad siempre llega menos. En la de 2026 faltó además papa: 28 % menos que en otras Navidades, y la menor cantidad desde 2019. De tomate llegó 18 % menos."


@pytest.mark.parametrize("cambia, sale", [
    ({}, FIRMADA),
    ({"tomate": TOMATE._replace(llego=1600)}, FIRMADA[:FIRMADA.index(" De tomate")]),  # lo corrigen: otra Navidad trajo claramente menos
    ({"tomate": TOMATE._replace(llego=1580)}, FIRMADA.replace("18 %", "14 %")),  # otra trajo menos, pero por menos de lo que se corrige
    ({"papa": PAPA._replace(llego=10300)}, ""),  # un 3 % de corrección la dejaría por encima de 2020
    ({"tomate": TOMATE._replace(llego=900)}, "En Navidad siempre llega menos. En la de 2026 faltó además tomate: 51 % menos que en otras Navidades, y la menor cantidad desde 2019. De papa llegó 28 % menos."),
    ({"tomate": fer.EnNavidad(1560, 1500, 1546)}, FIRMADA[:FIRMADA.index(" De tomate")]),  # llegó más que lo usual: no se dice que faltó
])
def test_la_frase_de_navidad_es_la_firmada_y_se_calla_lo_que_una_correccion_haria_falso(cambia, sale):
    assert fer.frase_de_navidad({"cebolla": CEBOLLA, "tomate": TOMATE, "papa": PAPA, **cambia}, 2019, 2026) == sale


@pytest.mark.parametrize("anio, domingo", [(2026, date(2027, 1, 17)), (2022, date(2023, 1, 15)), (2023, date(2024, 1, 21))])
def test_la_frase_se_va_cuando_navidad_sale_de_las_cuatro_semanas(anio, domingo):
    """En 2022 cayó domingo, el último día de su semana; en 2023, lunes, el primero."""
    assert fer.se_ve_hasta(anio) == domingo


def test_lo_usual_en_navidad_es_el_de_la_pantalla_y_cuenta_la_que_cayo_domingo():
    anios, llega = range(2019, 2026), np.full((SEMANAS, 5), 1000.0)
    for a, v in zip(anios, (50, 110, 120, 300, 130, 140, 60)):
        llega[_s(date(a, 12, 25)), 0] = v
    papa = fer.en_navidad(llega, PRIMERA, anios, {date(2025, 12, 22): 1.1})["papa"]
    assert papa == (60, pytest.approx(1.1 * (110 + 120 + 300 + 130 + 140) / 5), 50) and papa.menos() == 66


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    """Cada feriado trae 10 % menos hasta 2025 y 90 % menos en 2026. La quincena de Navidad de 2026 está en el archivo aunque el corte sea anterior."""
    largo = semana_de(date(2026, 12, 28)) + 1 - PRIMERA
    dias = fer.semanas(PRIMERA, largo).dias
    de_la_semana = [100 * (1 if not d else 0.1 if s >= SEMANAS else 0.9) for s, d in enumerate(dias)]
    with gzip.open(tmp_path / "siea-ingreso.csv.gz", "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([("serie", "lugar", "fecha", "valor", "publicado"), *((f"ingreso.{x}", "lima-mayor", date(2019, 1, 7) + timedelta(days=7 * s + k), v / 7, date(2019, 1, 7) + timedelta(days=7 * s + k))
                                 for x in fer.NOMBRES for s, v in enumerate(de_la_semana) for k in range(7))])
    monkeypatch.setattr(fer.mide, "__defaults__", (49,))
    return tmp_path


@pytest.mark.parametrize("corte, anio, ahora", [(date(2026, 12, 21), 2026, -90), (date(2026, 12, 14), 2025, -10)])
def test_el_comando_no_mira_2026_para_la_cifra_y_solo_cuenta_navidades_terminadas(carpeta, monkeypatch, corte, anio, ahora):
    monkeypatch.setattr(fer, "ultima_semana", lambda _: corte)
    assert fer.main([str(carpeta), str(carpeta / "sale.json")]) == 0
    sale = json.loads((carpeta / "sale.json").read_text(encoding="utf-8"))
    assert sale["enlace"]["efecto"]["valor"] == pytest.approx(-10, abs=0.1) and [x["semana"] for x in sale["enlace"]["curva"]] == [0, 1]
    assert (sale["navidad"]["anio"], sale["navidad"]["de"]["papa"]["ahora"], sale["navidad"]["de"]["papa"]["medio"]) == (anio, pytest.approx(ahora, abs=0.1), pytest.approx(-10, abs=0.1))
    assert sale["contraNavidades"]["limón"]["menor"] == 90 and ("En la de 2026 faltó" in sale["frase"] and "la menor cantidad desde 2019" in sale["frase"]) == (anio == 2026)
