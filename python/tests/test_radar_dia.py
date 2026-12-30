"""La cuenta de un día del radar: contra lo que pasó y contra dejar la lluvia quieta, solo en ese rato y sin dar por sabido lo que no se vio."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy", reason="necesita requirements-tormentas.txt")
pytest.importorskip("cv2", reason="necesita requirements-tormentas.txt")

from tests.radar_de_mentira import Mancha, lluvia, png  # noqa: E402
from tools import radar_archivo, radar_dia as rd, radar_examen as ex, radar_plan as plan  # noqa: E402

HORA = datetime(2026, 12, 29, 18, 0, tzinfo=timezone.utc)
MINUTO = timedelta(minutes=1)


def serie(manchas: list[Mancha], minutos, viva=lambda m: True) -> ex.Serie:
    campos = [lluvia("PIU", manchas, m) * viva(m) for m in minutos]
    return ex.Serie("PIU", [HORA + m * MINUTO for m in minutos], campos, [float(np.nanmax(c)) < 0.1 for c in campos])


def dia(s: ex.Serie, desde: int = 0, hasta: int = 240) -> dict:
    return rd.del_rato(s, HORA + desde * MINUTO, HORA + hasta * MINUTO)


def aciertos(v: dict, cual: str) -> float:
    return v[cual]["dijoYLlovio"] / v[cual]["dijo"]


#: Cinco lluvias que van a 40 km/h hacia el oeste y pasan por la costa de Piura, donde hay más distritos.
CRUZAN = [Mancha(20 + 28 * k, 26 * (k % 3 - 1), -40, 0, 20, 5) for k in range(5)]
CADA_10 = range(-60, 241, 10)


def test_la_cuenta_hecha_a_mano():
    si, no = True, False
    r = rd.Rato(np.array([si, si, no, no, si]), np.array([no, si, si, no, no]), np.array([si, no, si, no, si]))
    assert rd.cuenta(r) == {"casos": 5, "llovio": 3, "movida": {"dijo": 3, "dijoYLlovio": 2}, "quieta": {"dijo": 2, "dijoYLlovio": 1}}


def test_si_la_lluvia_cruza_moverla_acierta_mas_que_dejarla_quieta():
    v = dia(serie(CRUZAN, CADA_10))["ventanas"]["lluvia"]
    assert set(v) == {1, 2, 3, 4}
    assert aciertos(v[2], "movida") > 0.8 and aciertos(v[2], "movida") > aciertos(v[2], "quieta") + 0.3, v[2]


def test_si_la_lluvia_no_se_mueve_las_dos_aciertan_igual():
    v = dia(serie([m._replace(al_este=0) for m in CRUZAN], CADA_10))["ventanas"]["lluvia"]
    assert v[2]["movida"]["dijo"] > 20 and aciertos(v[2], "movida") > 0.95 and aciertos(v[2], "quieta") == 1, v[2]


def test_si_la_lluvia_se_apaga_lo_anunciado_cuenta_como_error():
    v = dia(serie(CRUZAN, CADA_10, viva=lambda m: m <= 0), hasta=200)["ventanas"]["lluvia"]
    assert v[2]["movida"]["dijo"] > 5 and v[2]["movida"]["dijoYLlovio"] == v[2]["llovio"] == 0, v[2]


def test_solo_cuenta_lo_de_ese_rato():
    """Llovió hasta 10 minutos antes: lo que se anunció ahí no entra, aunque esas imágenes se usen para ver si algo se mueve. Lo de después de la hora final tampoco."""
    s = serie(CRUZAN, CADA_10, viva=lambda m: m < 80)
    todo, despues, antes = dia(s), dia(s, 90), dia(s, 0, 100)
    assert (todo["pronosticos"], todo["conLluvia"], todo["imagenes"]) == (9, 3, 25)
    assert (despues["pronosticos"], despues["conLluvia"], despues["imagenes"]) == (6, 0, 16)
    assert (antes["pronosticos"], antes["conLluvia"], antes["imagenes"]) == (4, 3, 11)
    assert despues["ventanas"]["lluvia"][1]["movida"]["dijo"] == 0 and despues["llegadas"]["lluvia"]["dijo"] == 0
    assert todo["llegadas"]["lluvia"]["dijo"] > 0


def test_con_la_computadora_dormida_no_se_inventa_lo_que_paso():
    """Faltan 75 minutos de imágenes con lluvia. Lo anunciado para ese rato no es acierto ni error."""
    entero, cortado = (dia(serie(CRUZAN, [m for m in CADA_10 if not a < m < 135])) for a in (999, 60))
    assert cortado["pronosticos"] < entero["pronosticos"]
    assert cortado["ventanas"]["lluvia"][2]["casos"] < 0.7 * entero["ventanas"]["lluvia"][2]["casos"]


def test_sin_ninguna_imagen_en_ese_rato_lo_dice_y_no_falla():
    r = dia(serie(CRUZAN, range(-600, -300, 10)))
    assert (r["imagenes"], r["pronosticos"], r["ventanas"], r["llegadas"]) == (0, 0, {"lluvia": {}, "fuerte": {}}, {})


def test_de_las_imagenes_guardadas_a_la_cuenta(tmp_path, capsys):
    archivo, radar = radar_archivo.Archivo(tmp_path), plan.RADARES["PIU"]
    for m in range(-60, 181, 10):
        archivo.pone("PIU", HORA + m * MINUTO, png("PIU", lluvia("PIU", CRUZAN, m)), HORA + m * MINUTO, radar.escala, radar.ancho_mapa)
    archivo.cierra()
    assert rd.main(["--archivo", str(tmp_path), "--desde", "2026-12-29T18:00", "--hasta", "2026-12-29T21:00", "--procesos", "1"]) == 0
    r = json.loads(capsys.readouterr().out)
    assert (r["ilegibles"], r["radar"], r["imagenes"], r["pronosticos"]) == (0, "PIU", 19, 7)
    v = r["ventanas"]["lluvia"]["2"]
    assert aciertos(v, "movida") > aciertos(v, "quieta") + 0.2, v
