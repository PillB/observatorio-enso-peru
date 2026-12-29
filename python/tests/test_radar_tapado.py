"""Qué tapa un cerro: con relieves inventados, de los que la respuesta sale con regla y papel."""

from __future__ import annotations

import pytest

np = pytest.importorskip("numpy", reason="necesita requirements-tormentas.txt")
pytest.importorskip("cv2", reason="necesita requirements-tormentas.txt")

from enso.radar import rejilla as rj  # noqa: E402
from tools import radar_plan as plan, radar_tapado as rt  # noqa: E402

KM = np.arange(0.1, 100.1, 0.1)


def perfil(cerro_km: float, metros: float) -> np.ndarray:
    z = np.zeros((1, KM.size))
    z[0, np.isclose(KM, cerro_km)] = metros
    return z


@pytest.mark.parametrize("metros, parte", [(20, 0.0), (174, 0.5), (360, 1.0)])
def test_un_cerro_tapa_lo_de_atras_y_nada_de_adelante(metros, parte):
    """A 20 km, medio grado son 174 m de alto. Con la antena a 0 m y la tierra casi plana, un cerro de 174 m corta la mitad del haz."""
    z = perfil(20, metros + 400 / (2 * rt.RADIO_KM) * 1000)  # lo que baja la tierra en 20 km
    f = rt.parte_tapada(0.0, z, 0.5, KM)[0]
    assert (f[KM > 20.05] == pytest.approx(parte, abs=0.03)) and f[KM < 19.95].max() < 0.2


def test_la_tierra_se_curva_y_lejos_un_cerro_bajo_ya_no_tapa():
    """El mismo cerro de 300 m tapa más de la mitad a 20 km y nada a 90."""
    cerca, lejos = (rt.parte_tapada(20.0, perfil(d, 300), 0.5, KM)[0, -1] for d in (20, 90))
    assert cerca > 0.5 > 0.2 > lejos


@pytest.mark.parametrize("hacia, fila, columna", [("este", 0, 1), ("norte", -1, 0)])
def test_una_cordillera_tapa_su_lado_y_no_el_otro(hacia, fila, columna):
    s, r = rj.SITIOS["PIU"], rj.REJILLAS["PIU"]
    f, c = r.celda(s.lat, s.lon)

    def altura(lat, lon):
        km = (lon - s.lon) * rj.KM_GRADO if hacia == "este" else (lat - s.lat) * rj.KM_GRADO
        return np.where(np.abs(km - 60) < 3, 3000.0, 0.0)
    celdas = rt.tapado("PIU", altura)
    assert celdas[f + 45 * fila, c + 45 * columna] and not celdas[f - 45 * fila, c - 45 * columna] and not celdas[f + 20 * fila, c + 20 * columna]


def test_el_error_de_lugar_no_baja_la_antena_a_la_ladera():
    """Un radar en un pico angosto de 1000 m y, a 20 km, una cordillera de 900: desde arriba no tapa nada, desde la ladera taparía todo."""
    s, r = rj.SITIOS["PIU"], rj.REJILLAS["PIU"]
    f, c = r.celda(s.lat, s.lon)

    def altura(lat, lon):
        km = np.hypot(lat - s.lat, (lon - s.lon) * np.cos(np.radians(s.lat))) * rj.KM_GRADO
        return np.where(km < 0.2, 1000.0, np.where(np.abs(km - 20) < 1.5, 900.0, 0.0))
    assert not rt.tapado("PIU", altura)[f + 25, c + 25]


def test_la_inclinacion_es_la_del_nombre_de_cada_imagen():
    assert {k: float(plan.RADARES[k].nivel[1:].replace("p", ".")) for k in rt.INCLINA} == rt.INCLINA


def test_lo_guardado_es_de_estas_celdas_y_deja_ver_las_dos_ciudades():
    for clave, r in rj.REJILLAS.items():
        assert rj.tapado(clave).shape == (r.filas, r.columnas) and not (rj.tapado(clave) & ~rj.en_rango(clave)).any()
        assert rj.alcanza(clave)[r.celda(*r.ciudad[1:])], clave
