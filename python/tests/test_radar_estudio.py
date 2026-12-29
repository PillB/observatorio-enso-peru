"""La cuenta que decide si el radar suma: que los puntos del mapa caigan en su celda, que un cerro no cuente como lluvia, y que la regla diga
que sí cuando el radar sabe algo, que no cuando no sabe nada y «no concluye» con pocos días."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

from enso.radar import rejilla  # noqa: E402
from enso.tormentas import malla, rasgos  # noqa: E402
from tests import radar_mentira as mentira  # noqa: E402
from tools import radar_archivo, radar_dibujo as dibujo, radar_estudio as re_, radar_malla as rm, radar_plan as plan  # noqa: E402

UTC = timezone.utc
INICIO = datetime(2026, 12, 1, tzinfo=UTC)
PIURA = plan.RADARES["PIU"]
ALTO_MAPA = dibujo.PANEL[1] - dibujo.PANEL[0]


def vacio(clave: str = "PIU") -> np.ndarray:
    return np.zeros((ALTO_MAPA, plan.RADARES[clave].ancho_mapa), np.uint8)


# --- Del mapa a la malla ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("clave, lugar, lat, lon", [
    ("PIU", "Chulucanas", -5.0925, -80.1625), ("PIU", "Lambayeque", -6.7011, -79.9061), ("ICA", "Nasca", -14.8289, -74.9431), ("LIM", "Chosica", -11.9431, -76.7094)])
def test_una_mancha_sobre_un_lugar_cae_en_la_celda_de_ese_lugar(clave, lugar, lat, lon):
    s, mapa = rm.SITIOS[clave], vacio(clave)
    fila, columna = round(s.fila - dibujo.PANEL[0] - (lat - s.lat) * s.por_grado), round(s.columna + (lon - s.lon) * s.por_grado)
    lado = round(0.02 * s.por_grado)
    mapa[fila - lado:fila + lado + 1, columna - lado:columna + lado + 1] = 8
    lluvia = rm.a_malla(clave, mapa.tobytes())
    f, c = np.unravel_index(int(np.nan_to_num(lluvia).argmax()), lluvia.shape)
    donde = malla.celda(lat, lon)
    assert max(abs(f - donde[0]), abs(c - donde[1])) <= 1, lugar


def test_la_celda_promedia_y_fuera_del_alcance_no_dice_que_no_llueve():
    lluvia = rm.a_malla("PIU", (vacio() + 5).tobytes())
    km = rm.lejania("PIU")
    dentro = (km >= 10) & (km <= 200)
    assert np.isfinite(lluvia).sum() == dentro.sum() and np.allclose(lluvia[dentro], 12.5), "la casilla 5 va de 10 a 15 mm/h"
    media = vacio()
    media[:, ::2] = 5
    assert rm.a_malla("PIU", media.tobytes())[dentro].mean() == pytest.approx(6.25, abs=0.05)


def test_lima_pasa_de_dbz_a_mm_h_con_la_formula_de_marshall_y_palmer():
    assert rm.DE_DBZ[0] == 0 and (np.diff(rm.DE_DBZ) > 0).all()
    casilla = 1 + dibujo.DBZ.valores.index(37)  # de 37 a 39 dBZ
    assert rm.DE_DBZ[casilla] == pytest.approx((10 ** 3.8 / 200) ** (1 / 1.6)) == pytest.approx(8.65, abs=0.01)


def test_un_cerro_no_es_lluvia_y_una_lluvia_encima_del_cerro_tampoco_se_inventa():
    """Un cerro marca las 48 horas; una tormenta pasa 6 horas por otro lado; y donde nunca marcó nada, no se sabe."""
    dibujos = {}
    for h in range(48):
        mapa = vacio()
        mapa[300:340, 500:540] = 9
        mapa[600:680, 700:780] = 5 if 10 <= h < 16 else 0
        dibujos[INICIO + timedelta(hours=h)] = mapa.tobytes()
    for m in range(5, 360, 5):  # de la tormenta hay una cada 5 minutos: no pueden volverla un cerro
        dibujos[INICIO + timedelta(hours=10, minutes=m)] = dibujos[INICIO + timedelta(hours=10)]
    r = re_.arma_radar("PIU", dibujos, malas=3)
    assert r.cuenta == {"imagenes": 48 + 66, "ilegibles": 3, "puntosFijos": 40 * 40}
    assert np.nanmax(r.lluvia[INICIO]) == 0 and np.nanmax(r.lluvia[INICIO + timedelta(hours=12)]) == 12.5
    s = rm.SITIOS["PIU"]
    nunca = malla.celda(s.lat + 1, s.lon + 0.1)
    tormenta = malla.celda(s.lat - (640 + dibujo.PANEL[0] - s.fila) / s.por_grado, s.lon + (740 - s.columna) / s.por_grado)
    assert not r.ve[nunca] and r.ve[tormenta]


def test_leer_con_opencv_da_lo_mismo_que_sin_nada_instalado(monkeypatch):
    mentira.achica(monkeypatch)
    for clave in plan.RADARES:
        r = plan.RADARES[clave]
        png = mentira.imagen(clave, [(3, 4, 9, 4), (15, 30, 8, 7), (20, 44, 6, 2)])
        directo = dibujo.lluvia(dibujo.abre(png), r.escala, r.ancho_mapa).casillas
        assert re_.casillas(clave, png) == directo and sum(map(bool, directo)) > 100
    with pytest.raises(dibujo.Roto, match="no mide"):
        re_.casillas("PIU", mentira.imagen("PIU", ancho=65))
    with pytest.raises(dibujo.Roto, match="barra de colores"):
        re_.casillas("PIU", mentira.imagen("PIU", barra=("d9f0ff",) * 14))


@pytest.mark.parametrize("sur, este", [(0, 0), (2, -3), (-1, 4)])
def test_se_nota_si_el_mapa_esta_corrido(sur, este):
    azar, pares = np.random.default_rng(1), []
    for _ in range(4):
        ruido = cv2.GaussianBlur(azar.random((60, 60)).astype(np.float32), (0, 0), 2)
        cielo = np.where(ruido > 0.52, ruido * 20, 0)
        radar = np.roll(cielo, (-sur, -este), (0, 1))
        radar[:5] = np.nan
        pares.append((radar, cielo + azar.random(cielo.shape) * 0.1))
    assert rm.corrimiento(pares)[:2] == (sur, este)


# --- Qué pasó -------------------------------------------------------------------------------------------------------

def radar_con(horas: list[datetime], fuerte: set[datetime] = frozenset()) -> re_.Radar:
    campo = {h: np.where(np.arange(malla.COLUMNAS) == 100, 8.0 if h in fuerte else 1.0, 0) * np.ones((malla.FILAS, 1)) for h in horas}
    return re_.Radar(campo, np.ones((malla.FILAS, malla.COLUMNAS), bool), {})


@pytest.mark.parametrize("minutos, se_sabe", [
    (range(0, 181, 5), True), ((0, 60, 120, 180), True), ((25, 90, 155), True), ((24, 90, 155), False),  # 65 minutos sí, 66 no
    ((0, 25, 95, 120), False), ((60, 80), False), ((20, 85, 91), True)])
def test_se_sabe_si_llovio_solo_sin_huecos_largos(minutos, se_sabe):
    radar = radar_con([INICIO + timedelta(minutes=m) for m in minutos])
    vio = re_.hubo(radar, INICIO + timedelta(minutes=30), INICIO + timedelta(minutes=90))
    assert (vio is not None) == se_sabe and (vio is None or not vio.any())


def test_la_lluvia_cuenta_dentro_de_la_ventana_y_a_menos_de_10_km():
    horas = [INICIO + timedelta(minutes=m) for m in range(0, 181, 5)]
    desde, hasta = INICIO + timedelta(minutes=30), INICIO + timedelta(minutes=90)
    for minuto, cuenta in ((30, False), (35, True), (90, True), (95, False)):
        vio = re_.hubo(radar_con(horas, {INICIO + timedelta(minutes=minuto)}), desde, hasta)
        assert vio[200].nonzero()[0].tolist() == (list(range(98, 103)) if cuenta else [])


# --- La regla -------------------------------------------------------------------------------------------------------

CENTRO = malla.celda(-5.1671, -80.6892)
FILA, COLUMNA = np.mgrid[0:malla.FILAS, 0:malla.COLUMNAS]


def tormenta(azar: np.random.Generator) -> list[np.ndarray]:
    """Media hora antes y 7 horas y media después, cada 10 minutos: cruza el radar hacia el oeste a 40 km/h y dura 200 minutos. 4 de cada 10 veces no sale."""
    sale, y, x = azar.random() < 0.6, CENTRO[0] + azar.integers(-20, 20), CENTRO[1] + azar.integers(0, 25)
    lejos = {m: np.hypot(FILA - y, COLUMNA - (x - m / 60 * 40 / malla.KM)) for m in range(-30, 451, 10)}
    return [np.where(sale and m < 200, 15 * np.exp(-((d / 5) ** 2)), 0).astype(np.float32) for m, d in lejos.items()]


def _en_hora(cuadros: dict[datetime, list[np.ndarray]]) -> dict[datetime, np.ndarray]:
    return {h + timedelta(minutes=10 * k - 30): c for h, cs in cuadros.items() for k, c in enumerate(cs)}


def _del_satelite(horas: list[datetime], verdad: re_.Radar, vistas: dict[datetime, np.ndarray]) -> dict[str, np.ndarray]:
    celdas, alcance = re_.celdas_de_estudio(), re_._alcance()
    si = np.array([[re_.hubo(verdad, *rasgos.limites(h, v)).ravel()[celdas] for v in rasgos.VENTANAS] for h in horas], np.int8)
    lluvia = np.stack([np.rint(np.minimum(vistas[h].ravel()[alcance], 25) * 10) for h in horas]).astype(np.uint8)
    return {"hora": np.array([h.isoformat() for h in horas]), "celdas": celdas, "alcance": alcance, "lluvia": lluvia,
            "logito": np.full(si.shape, -32, np.int8), "si": si}


def mundo(dias: int, azar: np.random.Generator, sirve: bool = True) -> tuple[re_.Radar, dict[str, np.ndarray]]:
    """Dos cálculos por día. El satélite no ve las tormentas: su pronóstico es siempre el mismo. Si no ``sirve``, al calcular el radar muestra
    la tormenta de otro día."""
    horas = [INICIO + timedelta(days=d, hours=h) for d in range(dias) for h in (3, 15)]
    cuadros, ve = {h: tormenta(azar) for h in horas}, rm.lejania("PIU") <= 200
    vistas = verdad = _en_hora(cuadros)
    if not sirve:
        vistas = verdad | _en_hora({h: cuadros[otra][:4] for h, otra in zip(horas, [*horas[7:], *horas[:7]])})
    return re_.Radar(vistas, ve, {}), _del_satelite(horas, re_.Radar(verdad, ve, {}), vistas)


def test_un_casi_seguro_que_no_se_guarda_distinto_de_uno_que_falta():
    dicho = np.array([-40.0, -8.0, -7.9, np.nan, 0.5, 40.0])
    assert re_.guarda_logito(dicho).tolist() == [-127, -127, -126, re_.SIN_LOGITO, 8, 127]


def test_lo_que_el_satelite_daba_por_imposible_tambien_se_cuenta():
    radar, sat = mundo(2, np.random.default_rng(3))
    enteros, _ = re_.junta("PIU", radar, sat)
    sat["logito"][:, 0] = re_.guarda_logito(np.full(sat["logito"][:, 0].shape, -9.0))
    sat["logito"][0, 1] = re_.guarda_logito(np.full(sat["logito"][0, 1].shape, np.nan))
    casos, _ = re_.junta("PIU", radar, sat)
    assert casos[0].dia.size == enteros[0].dia.size and np.all(casos[0].logito == -127 / 16)
    assert casos[1].dia.size == enteros[1].dia.size * 3 // 4, "de cuatro cálculos, uno no la tuvo"


@pytest.fixture(scope="module")
def resultados() -> dict[str, dict]:
    return {n: re_.juzga("PIU", *mundo(dias, np.random.default_rng(3), sirve)) for n, dias, sirve in
            (("sabe", 16, True), ("no sabe", 16, False))}


def test_un_radar_que_ve_venir_la_tormenta_suma(resultados):
    primera = resultados["sabe"]["ventanas"]["1"]
    assert primera["decision"] == "suma el radar" and primera["radar"]["mejoraPct"] > 20
    assert primera["radar"]["vistasConRadarPct"] > primera["radar"]["vistasSinRadarPct"] + 20


def test_un_radar_que_muestra_otro_dia_no_suma(resultados):
    ventanas = resultados["no sabe"]["ventanas"]
    assert [ventanas[n]["decision"] for n in "123"] == ["no suma"] * 3 and all(ventanas[n]["radar"]["mejoraPct"] < 1 for n in "123")


@pytest.mark.parametrize("dias, dice", [(7, "no concluye"), (8, "suma el radar")])
def test_con_menos_de_8_dias_de_lluvia_no_se_da_ni_un_numero(dias, dice):
    """El radar aquí lo sabe todo. Con 7 días no se dice nada igual."""
    azar = np.random.default_rng(0)
    dia = np.repeat(np.arange(730_000, 730_000 + 3 * dias, 3), 200)
    y = (azar.random(dia.size) < 0.3).astype(np.int8)
    c = re_.Casos(dia, np.full(y.size, -2.0), y[:, None].astype(float), {"radar": y, "satelite": y})
    sale = re_.puntua(c)
    assert sale["decision"] == dice and ("mejoraPct" in sale["radar"]) == (dias == 8)


@pytest.mark.parametrize("mejora, piso, en_satelite, dice", [
    (2.0, 0.1, -0.5, "suma el radar"), (1.9, 0.1, 0, "no suma"), (9, 0.0, 0, "no suma"), (9, 1, -0.6, "no suma")])
def test_la_regla_es_la_que_se_escribio(mejora, piso, en_satelite, dice):
    assert re_.decide({"mejoraPct": mejora, "rango": [piso, 20]}, {"mejoraPct": en_satelite}) == dice


def test_si_el_mapa_no_cae_donde_debe_no_se_juzga():
    radar, sat = mundo(3, np.random.default_rng(3))
    corrido = re_.Radar({h: np.roll(c, 4, 1) for h, c in radar.lluvia.items()}, radar.ve, {})
    assert "ventanas" not in (r := re_.juzga("PIU", corrido, sat)) and r["corrimiento"] == [0, -4] and "no se juzga" in r["decision"]


# --- De punta a punta, con un archivo de verdad ---------------------------------------------------------------------

def test_lee_las_imagenes_del_archivo_sueltas_y_empacadas(tmp_path, monkeypatch):
    mentira.achica(monkeypatch)
    monkeypatch.setitem(rm.SITIOS, "PIU", rejilla.Sitio(-5.1671, -80.6892, 24, 14, 10, (10, 200)))
    monkeypatch.setattr(re_, "ProcessPoolExecutor", ThreadPoolExecutor)  # en macOS un proceso nuevo no hereda el radar achicado
    rm._donde_cae.cache_clear()
    a = radar_archivo.Archivo(tmp_path)
    r = plan.RADARES["PIU"]
    for k in range(30):
        h = INICIO + timedelta(hours=k)
        a.pone("PIU", h, mentira.imagen("PIU", [(3 + 9 * (k % 2), 9 * (k % 5), 8, 5)]), h, r.escala, r.ancho_mapa)
    a.pone("PIU", INICIO + timedelta(minutes=5), mentira.imagen("PIU", ancho=65), INICIO, r.escala, r.ancho_mapa)
    assert a.empaca(INICIO + timedelta(days=2, hours=10))
    a.cierra()
    radar = re_.lee_radar(tmp_path, "PIU", [INICIO.date(), INICIO.date() + timedelta(days=1)], 1)
    rm._donde_cae.cache_clear()
    assert radar.cuenta["imagenes"] == 30 and radar.cuenta["ilegibles"] == 1 and np.nanmax(radar.lluvia[INICIO]) == 12.5
