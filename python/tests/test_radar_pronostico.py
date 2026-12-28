"""El pronóstico de radar a 2 horas con lluvias inventadas, de las que se sabe la respuesta: adónde va cada mancha y a qué hora llega."""
from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")

from enso.radar import documento as dc, pronostico as pr, rejilla as rj  # noqa: E402
from enso.tormentas.documento import SIN_DATO, descomprime  # noqa: E402
from tests.radar_de_mentira import HORA, Mancha, cuadros, ejemplo, lluvia  # noqa: E402

CONTRATO = Path(__file__).resolve().parents[2] / "docs" / "tablero" / "contrato"


def minutos(texto: str, desde=HORA) -> int:
    from datetime import datetime, timezone
    return round((datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) - desde).total_seconds() / 60)


# --- Las celdas -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("clave, lugar, lat, lon", [("PIU", "Chulucanas", -5.0925, -80.1625), ("ICA", "Nasca", -14.8289, -74.9431), ("LIM", "Chosica", -11.9431, -76.7094)])
def test_un_punto_del_mapa_cae_en_la_celda_del_lugar_que_dibuja(clave, lugar, lat, lon):
    """La cuenta del mapa a los grados está hecha aparte, con los rótulos medidos sobre la imagen."""
    s, r = rj.SITIOS[clave], rj.REJILLAS[clave]
    fila, columna = round(s.fila - rj.PANEL[0] - (lat - s.lat) * s.por_grado), round(s.columna + (lon - s.lon) * s.por_grado)
    mapa = np.zeros((rj.PANEL[1] - rj.PANEL[0], r.columnas * rj.LADO + 3), np.float32)
    mapa[fila, columna] = 16
    celdas = rj.en_celdas(clave, mapa)
    donde = np.unravel_index(int(np.nan_to_num(celdas).argmax()), celdas.shape)
    assert celdas[donde] == 1 and max(abs(a - b) for a, b in zip(donde, r.celda(lat, lon))) <= 1, lugar


def test_un_cerro_no_es_lluvia_y_una_celda_toda_de_cerros_no_se_sabe():
    r = rj.REJILLAS["PIU"]
    mapa, fijos = np.zeros((rj.PANEL[1] - rj.PANEL[0], 1072), np.float32), np.zeros((rj.PANEL[1] - rj.PANEL[0], 1072), bool)
    mapa[400:408, 600:608] = 40
    fijos[400:404, 600:604] = fijos[400:404, 604:606] = True
    celdas = rj.en_celdas("PIU", mapa, fijos)
    assert np.isnan(celdas[100, 150]) and celdas[100, 151] == 40 and celdas[101, 150] == 40
    assert celdas.shape == (r.filas, r.columnas)


def test_fuera_del_alcance_y_encima_del_radar_no_dice_que_no_llueve():
    celdas = rj.en_celdas("LIM", np.zeros((rj.PANEL[1] - rj.PANEL[0], 1092), np.float32))
    km = rj.lejania("LIM")
    assert np.isnan(celdas[(km > 60) | (km < 3)]).all() and (celdas[(km >= 3) & (km <= 60)] == 0).all()


# --- Hacia dónde va y cuándo llega ------------------------------------------------------------------------------------

def test_cada_paso_cae_en_una_sola_ventana():
    assert [[k * pr.PASO for k in pr.en_ventana(n)] for n in pr.VENTANAS] == [[20, 30, 40], [50, 60, 70], [80, 90, 100], [110, 120, 130]]


def test_el_rato_de_la_llegada_se_ensancha_con_la_distancia_y_nunca_es_menor_de_diez_minutos_a_cada_lado():
    assert [pr.Llegada(m, 5).entre for m in (10, 20, 100)] == [(0, 20), (10, 30), (60, 140)]


def test_si_crece_se_mide_por_media_hora_aunque_las_imagenes_esten_mas_juntas():
    """Del doble en 15 minutos sale el cuádruple en 30."""
    r = rj.REJILLAS["PIU"]
    dos = [pr.Cuadro(HORA - timedelta(minutes=m), np.full((r.filas, r.columnas), x, np.float32)) for m, x in ((15, 10), (0, 20))]
    medio = pr.arrastra("PIU", dos).cambio[0][r.filas // 2, r.columnas // 2]
    assert np.exp(medio) == pytest.approx(4, rel=0.02)


@pytest.mark.parametrize("clave, este, al_este, al_norte, km", [("PIU", 60, -30, 0, 9), ("PIU", -45, 25, 0, 12), ("LIM", 25, -15, 0, 4)])
def test_una_mancha_que_viene_derecho_llega_a_la_hora_que_toca(clave, este, al_este, al_norte, km):
    """Llega cuando su borde de 5 mm/h pasa a ``cerca`` km de la ciudad: 20·exp(−d²/2σ²) = 5 da un borde a 1,665 σ."""
    r, borde = rj.REJILLAS[clave], 1.665 * km
    espera = 60 * (abs(este) - borde - r.cerca) / abs(al_este)
    a = pr.arrastra(clave, cuadros(clave, [Mancha(este, 0, al_este, al_norte, 20, km)]))
    llega = pr.llegada(a, r.celda(*r.ciudad[1:]), 5.0)
    assert llega is not None and abs(llega.minutos - espera) <= 12, (llega, espera)


@pytest.mark.parametrize("al_este, al_norte, rumbo", [(-30, 0, "oeste"), (0, 30, "norte"), (20, -20, "sureste")])
def test_dice_el_rumbo_y_la_velocidad(al_este, al_norte, rumbo):
    [m] = pr.manchas(pr.arrastra("PIU", cuadros("PIU", [Mancha(50, 20, al_este, al_norte)])))
    assert m.rumbo == rumbo and m.rapidez == pytest.approx(np.hypot(al_este, al_norte), rel=0.2)


@pytest.mark.parametrize("crece, dice", [(3, "crece"), (0.3, "se debilita"), (1, "estable")])
def test_dice_si_crece_o_se_apaga(crece, dice):
    [m] = pr.manchas(pr.arrastra("PIU", cuadros("PIU", [Mancha(50, 20, -20, 0, crece=crece)])))
    assert m.tendencia(HORA) == dice


def test_primero_va_la_mancha_mas_intensa_aunque_otra_mas_ancha_junte_mas_agua():
    """La página dice «la más intensa» de la primera, y si hay más de 40 manda solo las primeras: una celda chica y fuerte no puede quedar detrás."""
    chica, ancha = Mancha(50, 40, -20, 0, 40, 4), Mancha(-60, -40, -20, 0, 9, 20)
    primera, segunda = pr.manchas(pr.arrastra("PIU", cuadros("PIU", [ancha, chica])))
    assert primera.maximo > 30 > 10 > segunda.maximo and primera.total < segunda.total


def test_la_que_se_aleja_no_llega_y_la_que_ya_esta_se_dice():
    r = rj.REJILLAS["PIU"]
    ciudad = r.celda(*r.ciudad[1:])
    assert pr.llegada(pr.arrastra("PIU", cuadros("PIU", [Mancha(45, 0, 30, 0)])), ciudad, 5.0) is None
    assert pr.llegada(pr.arrastra("PIU", cuadros("PIU", [Mancha(12, 3, 10, 0)])), ciudad, 5.0).minutos == 0


@pytest.mark.parametrize("hay", [(0,), (-4, 0)])
def test_con_una_sola_imagen_no_inventa_un_movimiento_ni_dice_que_no_llega(hay):
    """Al despertar la computadora. Dos de casi la misma hora valen por una."""
    todas = cuadros("PIU", [Mancha(50, 0, -30, 0)], minutos=hay)
    a, x = pr.arrastra("PIU", todas), dc.de_un_radar("PIU", todas)
    assert not a.v.any() and pr.manchas(a)[0].rumbo is None
    assert x["imagenes"] == 1 and x["ciudad"]["seSabeHasta"] == x["imagen"] and x["manchas"][0]["rumbo"] is None
    assert all((descomprime(p["datos"], x["malla"]["filas"], x["malla"]["columnas"]) == SIN_DATO).all() for p in x["pasos"])


def test_usa_las_de_los_ultimos_45_minutos_y_no_una_de_hace_horas():
    """Con la computadora dormida puede quedar una de hace 3 horas: seguir la lluvia de esa a la de ahora daría cualquier velocidad."""
    todas = cuadros("PIU", [Mancha(50, 0, -30, 0)], minutos=(-180, -100, -47, -42, -31, -22, -9, -4, 0))
    usa = [round((HORA - c.hora).total_seconds() / 60) for c in pr.elige(todas)]
    assert usa == [42, 31, 22, 9, 0]


@pytest.mark.parametrize("clave, al_este, donde", [("LIM", -15, (4, 0)), ("LIM", -30, (8, 5)), ("PIU", 30, (150, 40))])
def test_cerca_del_borde_del_alcance_la_lluvia_no_parece_quieta(clave, al_este, donde):
    """El centro de Lima está a 5 km del borde. Lluvia despareja que sale por ahí: su velocidad se mide a menos de la cuarta parte."""
    ancho = {"LIM": 2.5, "PIU": 9}[clave]
    lluvias = cuadros(clave, [Mancha(donde[0] + 2.4 * ancho * np.cos(k), donde[1] + 2.4 * ancho * np.sin(k), al_este, 0, 6 + 2 * k, ancho) for k in range(6)])
    a, r = pr.arrastra(clave, lluvias), rj.REJILLAS[clave]
    borde = np.nan_to_num(lluvias[-1].lluvia) > 1
    borde &= rj.SITIOS[clave].km[1] - rj.lejania(clave) < 8 * r.km
    assert borde.sum() > 20
    este, sur = a.v[borde].mean(0) * r.km * 6
    assert abs(este - al_este) < abs(al_este) / 4 and abs(sur) < abs(al_este) / 4, (este, sur)


def test_lo_que_entra_desde_fuera_del_alcance_no_se_sabe():
    """La lluvia va al este a 40 km/h: en 2 horas el aire de Lima viene de 80 km al oeste, donde el radar no alcanza. Y hacia el oeste, sí se sabe."""
    r = rj.REJILLAS["LIM"]
    lima = r.celda(*r.ciudad[1:])
    entra, sale = (pr.arrastra("LIM", cuadros("LIM", [Mancha(12, 0, v, 0, 10, 3), Mancha(22, 9, v, 0, 14, 2), Mancha(5, -11, v, 0, 8, 2.5)])) for v in (40, -20))
    assert not pr.se_sabe(entra, 4)[lima] and pr.se_sabe(sale, 4)[lima]


# --- El documento -----------------------------------------------------------------------------------------------------

def test_el_ejemplo_del_contrato_es_lo_que_sale_del_calculo():
    guardado = json.loads((CONTRATO / "ejemplos" / "radar.json").read_text(encoding="utf-8"))
    nuevo = json.loads(dc.escribe(ejemplo()))
    assert guardado["demo"] is True

    def forma(x):
        return {k: forma(v) for k, v in x.items()} if isinstance(x, dict) else [forma(x[0])] if isinstance(x, list) and x else type(x).__name__
    assert forma(guardado) == forma(nuevo)
    for a, b in zip(guardado["radares"], nuevo["radares"]):
        assert {d["ubigeo"] for d in a["distritos"]} == {d["ubigeo"] for d in b["distritos"]} and a["ciudad"]["fuerte"] == b["ciudad"]["fuerte"]


def test_el_mapa_dice_sin_dato_donde_no_se_ve_y_la_lluvia_donde_esta():
    r, x = rj.REJILLAS["PIU"], dc.de_un_radar("PIU", cuadros("PIU", [Mancha(60, 0, -30, 0, 25)]))
    ahora, en_60 = (descomprime(t, r.filas, r.columnas) for t in (x["ahora"], next(p["datos"] for p in x["pasos"] if p["minutos"] == 60)))
    f, c = r.celda(*r.ciudad[1:])
    assert ahora[0, 0] == SIN_DATO and ahora[f, c] == 0 and ahora[f, c + round(60 / r.km)] == 5 and en_60[f, c + round(30 / r.km)] >= 4


def test_cada_radar_lleva_su_hora_y_vence_por_su_cuenta():
    atraso = timedelta(minutes=22)
    doc = dc.documento([dc.de_un_radar("PIU", cuadros("PIU", [])), dc.de_un_radar("LIM", cuadros("LIM", [], hora=HORA - atraso))], HORA, False)
    piura, lima = doc["radares"]
    assert minutos(piura["imagen"]) == 0 and minutos(lima["imagen"]) == -22
    assert minutos(piura["venceEn"]) == 135 and minutos(lima["venceEn"]) == 113 and doc["venceEn"] == piura["venceEn"]


def test_sin_lluvia_dice_hasta_cuando_no_se_ve_y_no_hay_distritos():
    x = dc.de_un_radar("PIU", cuadros("PIU", []))
    assert x["distritos"] == [] and x["distritosVistos"] > 90 and x["manchas"] == [] and x["distritosSinSaber"][0] < 50
    assert x["ciudad"]["lluvia"] is None and minutos(x["ciudad"]["seSabeHasta"]) == 135


@pytest.mark.parametrize("clave, detras, delante", [("PIU", "Huancabamba", "Sullana"), ("LIM", "Matucana", "Lurigancho")])
def test_detras_de_un_cerro_no_dice_que_este_seco(clave, detras, delante):
    """El haz sale casi horizontal y los Andes lo cortan. Sin una sola gota en la imagen, de los de atrás no se sabe, y del mapa tampoco."""
    r, lluvias = rj.REJILLAS[clave], cuadros(clave, [])
    x, p = dc.de_un_radar(clave, lluvias), dc.Pronostico(pr.arrastra(clave, lluvias), dc.SIN_AJUSTE)
    ahora = descomprime(x["ahora"], r.filas, r.columnas)
    a, b = (next((lat, lon) for _, nombre, lat, lon in dc.capitales() if nombre == n and r.celda(lat, lon)) for n in (detras, delante))
    assert ahora[r.celda(*a)] == SIN_DATO and p.lugar(detras, *a)["seSabeHasta"] == x["imagen"]
    assert ahora[r.celda(*b)] == 0 and p.lugar(delante, *b)["seSabeHasta"] > x["imagen"]
    assert 0 < x["distritosSinSaber"][0] < x["distritosVistos"]


def test_con_una_sola_imagen_seca_no_se_sabe_de_ningun_distrito():
    x = dc.de_un_radar("PIU", cuadros("PIU", [], minutos=(0,)))
    assert x["distritosSinSaber"] == [x["distritosVistos"]] * 4 and x["distritosVistos"] > 90


def test_la_lluvia_que_se_ve_detras_de_un_cerro_no_se_borra():
    """Algo del haz pasa por encima: si ahí marca lluvia, es lluvia."""
    r = rj.REJILLAS["PIU"]
    x = dc.de_un_radar("PIU", cuadros("PIU", [Mancha(120, 0, 0, 0, 25)]))
    f, c = r.celda(*r.ciudad[1:])
    celda = (f, c + round(120 / r.km))
    assert rj.tapado("PIU")[celda] and descomprime(x["ahora"], r.filas, r.columnas)[celda] == 5


def test_no_da_ningun_porcentaje_que_no_haya_pasado_el_examen():
    pesos = {u: {str(n): [0.0, 1.0, 0.5, 0.2, 0.1, 0.4, 0.2, 0.1] for n in pr.VENTANAS} for u in pr.UMBRALES}
    lluvias = cuadros("PIU", [Mancha(30, 0, -30, 0)])
    sin = dc.de_un_radar("PIU", lluvias)
    con = dc.de_un_radar("PIU", lluvias, dc.Ajuste({"lluvia": 3, "fuerte": 1}, pesos, None))
    assert sin["ciudad"]["p"] == {"lluvia": [], "fuerte": []}
    assert [len(con["ciudad"]["p"][u]) for u in ("lluvia", "fuerte")] == [3, 1]
    assert all(5 <= p <= 95 and p % 5 == 0 for u in con["ciudad"]["p"].values() for p in u)


def test_la_lluvia_que_se_ve_ahora_es_la_de_la_ultima_imagen():
    todas = cuadros("PIU", [Mancha(50, 0, -30, 0)])
    a = pr.arrastra("PIU", todas)
    ve = np.isfinite(todas[-1].lluvia)
    assert np.array_equal(a.pasos[0][ve], todas[-1].lluvia[ve]) and a.hora == HORA
    assert np.array_equal(lluvia("PIU", [Mancha(50, 0, -30, 0)], 0)[ve], todas[-1].lluvia[ve])


def test_donde_se_ve_lluvia_no_se_dice_ademas_que_no_se_sabe():
    """Llueve en todas partes, también detrás de los cerros: esos distritos salen con lluvia y no se cuentan otra vez como «no se sabe»."""
    r = rj.REJILLAS["PIU"]
    todo = [pr.Cuadro(HORA - timedelta(minutes=m), np.full((r.filas, r.columnas), 20, np.float32)) for m in (10, 0)]
    d = dc.de_un_radar("PIU", todo)
    assert len(d["distritos"]) == d["distritosVistos"] > 0 and d["distritosSinSaber"] == [0] * 4


def test_una_capital_tapada_no_cuenta_como_seca_aunque_alrededor_se_vea():
    """Máncora queda en una franja angosta detrás de un cerro: a 25 km casi todo se ve, pero encima de ella no."""
    r, x = rj.REJILLAS["PIU"], dc.de_un_radar("PIU", cuadros("PIU", []))
    tapadas = [c for _, _, lat, lon in dc.capitales() if (c := r.celda(lat, lon)) and rj.en_rango("PIU")[c] and rj.tapado("PIU")[c]]
    lat, lon = next((lat, lon) for _, nombre, lat, lon in dc.capitales() if nombre == "Máncora")
    p = dc.Pronostico(pr.arrastra("PIU", cuadros("PIU", [])), dc.SIN_AJUSTE)
    assert r.celda(lat, lon) in tapadas and p.lugar("Máncora", lat, lon)["seSabeHasta"] == x["imagen"]
    assert x["distritosSinSaber"][0] >= len(tapadas)


def test_con_los_minutos_se_sabe_de_menos_distritos():
    """Una tormenta en el mar que va al oeste: el aire que llega a la sierra viene de fuera del alcance."""
    x = dc.de_un_radar("PIU", cuadros("PIU", [Mancha(-60, 0, -45, 0, 12)]))
    nose = x["distritosSinSaber"]
    assert nose == sorted(nose) and nose[-1] > nose[0] and nose[-1] + len(x["distritos"]) <= x["distritosVistos"]


def test_el_rato_no_empieza_antes_de_la_imagen_aunque_sus_minutos_no_sean_redondos():
    """Las de Lima salen a cualquier minuto. Redondear hacia atrás de 5 en 5 diría que pudo llegar cuando la imagen mostraba que no."""
    hora = HORA + timedelta(minutes=3)
    todas = [c._replace(hora=c.hora + timedelta(minutes=3)) for c in cuadros("LIM", [Mancha(12, 0, -30, 0, 20, 3)])]
    ll = pr.llegada(pr.arrastra("LIM", todas), rj.REJILLAS["LIM"].celda(*rj.REJILLAS["LIM"].ciudad[1:]), 5.0)
    desde, hasta = (minutos(x, hora) for x in dc.de_un_radar("LIM", todas)["ciudad"]["fuerte"]["entre"])
    assert ll.minutos == 10 and (desde, hasta) == (0, 22)


def test_a_una_capital_tapada_no_le_da_ningun_porcentaje():
    lat, lon = next((lat, lon) for _, nombre, lat, lon in dc.capitales() if nombre == "Máncora")
    pesos = {u: {str(n): [0.0, 1.0, 0.5, 0.2, 0.1, 0.4, 0.2, 0.1] for n in pr.VENTANAS} for u in pr.UMBRALES}
    p = dc.Pronostico(pr.arrastra("PIU", cuadros("PIU", [Mancha(30, 0, -30, 0)])), dc.Ajuste({"lluvia": 4, "fuerte": 4}, pesos, None))
    assert p.lugar("Máncora", lat, lon)["p"] == {"lluvia": [None] * 4, "fuerte": [None] * 4}
    assert None not in p.lugar(*p.a.rejilla.ciudad)["p"]["lluvia"][:1]


@pytest.mark.parametrize("hay, dice", [((-30, -20, -10, 0), "recién aparece"), ((-10, 0), None), ((0,), None)])
def test_que_recien_aparece_se_dice_solo_si_antes_se_miro(hay, dice):
    """La mancha nace en la imagen de hace 10 minutos. Sin una de media hora antes puede llevar horas ahí: al volver la computadora o el radar."""
    nace = [pr.Cuadro(c.hora, c.lluvia * (c.hora >= HORA - timedelta(minutes=10))) for c in cuadros("PIU", [Mancha(40, 0, -20, 0)], minutos=hay)]
    assert dc.de_un_radar("PIU", nace)["manchas"][0]["tendencia"] == dice
