"""La cuenta de un día del radar: contra lo que pasó y contra dejar la lluvia quieta, solo en ese rato y sin dar por sabido lo que no se vio."""
from __future__ import annotations

import json
import zlib
from datetime import datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy", reason="necesita requirements-tormentas.txt")
pytest.importorskip("cv2", reason="necesita requirements-tormentas.txt")

from enso.radar import pronostico as pr  # noqa: E402
from tests.radar_de_mentira import Mancha, lluvia, png  # noqa: E402
from tools import radar_archivo, radar_dia as rd, radar_dibujo as dibujo, radar_examen as ex, radar_plan as plan  # noqa: E402

HORA = datetime(2026, 12, 29, 18, 0, tzinfo=timezone.utc)
MINUTO = timedelta(minutes=1)


def serie(manchas: list[Mancha], minutos, viva=lambda m: True) -> ex.Serie:
    campos = [lluvia("PIU", manchas, m) * viva(m) for m in minutos]
    return ex.Serie("PIU", [HORA + m * MINUTO for m in minutos], campos, [float(np.nanmax(c)) < 0.1 for c in campos])


def llegan(s: ex.Serie, tarde: dict[int, int] = {}) -> dict[datetime, datetime]:
    """Cada imagen llega 10 minutos después de su hora. ``tarde``: las de esos minutos llegaron recién a esos otros."""
    return {h: h + 10 * MINUTO for h in s.horas} | {HORA + m * MINUTO: HORA + n * MINUTO for m, n in tarde.items()}


def dia(s: ex.Serie, desde: int = 0, hasta: int = 240, tarde: dict[int, int] = {}) -> dict:
    return rd.del_rato(s, llegan(s, tarde), HORA + desde * MINUTO, HORA + hasta * MINUTO)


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
    """Llovió hasta 15 minutos antes de la hora en que empieza: lo que se anunció ahí no entra. Lo que pasó después de la hora final tampoco."""
    s = serie(CRUZAN, CADA_10, viva=lambda m: m < 80)
    todo, despues, antes = dia(s), dia(s, 95), dia(s, 0, 100)
    assert (todo["pronosticos"], todo["conLluvia"]) == (25, 9), "de la imagen de 10 minutos antes a la de 230 después, y con lluvia hasta la de los 70"
    assert (despues["pronosticos"], despues["conLluvia"]) == (15, 0), "las que llegaron de los 100 a los 240"
    assert (antes["pronosticos"], antes["conLluvia"]) == (11, 9)
    assert despues["ventanas"]["lluvia"][1]["movida"]["dijo"] == 0 and despues["llegadas"]["lluvia"]["dijo"] == 0
    assert todo["llegadas"]["lluvia"]["dijo"] > 0
    assert set(antes["ventanas"]["lluvia"]) == {1, 2, 3}, "de los 105 a los 135 minutos de la primera imagen todavía no había terminado de pasar"


def test_solo_usa_lo_que_ya_habia_llegado():
    """Las imágenes de la primera hora llegaron todas a la hora y media, como cuando se recupera lo que faltó: dicen qué pasó, y no de ahí salió ningún anuncio."""
    tarde = {m: 94 for m in range(0, 60, 10)}  # entre la de los 80 y la de los 90, solas
    s = serie(CRUZAN, CADA_10)
    a_tiempo, despues = dia(s), dia(s, tarde=tarde)
    assert (a_tiempo["pronosticos"], despues["pronosticos"]) == (25, 19), "las seis de los 0 a los 50 no salieron nunca"
    assert a_tiempo["minutosDeDemora"] == despues["minutosDeDemora"] == [10, 10, 10]
    assert a_tiempo["huecos"] == [] and despues["huecos"] == [["2026-12-29T18:00Z", 70]], "del de las 18:00 al de la imagen de los 60, que llegó a los 70"


def test_el_movimiento_se_mide_solo_con_las_que_habia():
    """De la imagen de hace 10 minutos para atrás no había llegado nada: con una sola no se sabe hacia dónde va, y no se cuenta como si se hubiera sabido."""
    s = serie(CRUZAN, CADA_10)
    salen = rd.salidas(s, llegan(s, {m: 300 for m in range(-60, 60, 10)}), HORA, HORA + 240 * MINUTO)
    assert [len(x.cuadros) for x in salen][:6] == [1, 2, 3, 4, 5, 5] and s.horas[salen[0].i] == HORA + 60 * MINUTO


def test_dos_que_llegan_juntas_son_un_solo_pronostico_con_la_mas_nueva():
    s = serie(CRUZAN, CADA_10)
    salen = rd.salidas(s, llegan(s, {50: 69}), HORA + 61 * MINUTO, HORA + 85 * MINUTO)
    assert [round((s.horas[x.i] - HORA) / MINUTO) for x in salen] == [60, 70]


#: La de los 60 llegó a los 130, y nada en el medio: lo que decía para los primeros 70 minutos ya no servía a nadie.
UNA_TARDE = {m: 300 for m in range(70, 240, 10)} | {60: 130}


def test_una_imagen_que_llega_tarde_no_acierta_lo_que_ya_paso():
    solo = dia(serie(CRUZAN, CADA_10), 125, 240, UNA_TARDE)
    assert solo["pronosticos"] == 1 and solo["minutosDeDemora"] == [70, 70, 70]
    assert set(solo["ventanas"]["lluvia"]) == {3, 4}


def test_lo_que_llego_antes_que_la_imagen_no_cuenta_como_llegada():
    s = serie(CRUZAN, CADA_10)
    [x] = rd.salidas(s, llegan(s, UNA_TARDE), HORA + 125 * MINUTO, HORA + 240 * MINUTO)
    movida = pr.arrastra("PIU", x.cuadros)
    todas, cuentan = ex.anunciadas(s, x.i, movida, 1.0), dict(rd._llegadas(s, x, movida))["lluvia"].tolist()
    assert any(0 < m < 70 for *_, m in todas)
    assert cuentan == [[*f] for f in todas if not 0 <= f[2] < 70]


def test_con_la_computadora_dormida_no_se_inventa_lo_que_paso():
    """Faltan 75 minutos de imágenes con lluvia. Lo anunciado para ese rato no es acierto ni error."""
    entero, cortado = (dia(serie(CRUZAN, [m for m in CADA_10 if not a < m < 135])) for a in (999, 60))
    assert cortado["pronosticos"] == entero["pronosticos"] - 7 and cortado["huecos"] == [["2026-12-29T19:10Z", 80]]
    assert cortado["ventanas"]["lluvia"][2]["casos"] < 0.7 * entero["ventanas"]["lluvia"][2]["casos"]


def test_sin_ninguna_imagen_en_ese_rato_lo_dice_y_no_falla():
    r = dia(serie(CRUZAN, range(-600, -300, 10)))
    assert (r["pronosticos"], r["ventanas"], r["minutosDeDemora"], r["huecos"]) == (0, {"lluvia": {}, "fuerte": {}}, None, [["2026-12-29T18:00Z", 240]])
    assert r["llegadas"]["lluvia"]["dijo"] == 0


@pytest.fixture
def guardadas(tmp_path):
    """Un archivo con 26 horas secas, una imagen por hora, y después cuatro horas de lluvias que cruzan."""
    archivo, radar = radar_archivo.Archivo(tmp_path), plan.RADARES["PIU"]
    seca = png("PIU", lluvia("PIU", [], 0))
    for h in range(2, 28):
        archivo.pone("PIU", HORA - timedelta(hours=h), seca, HORA - timedelta(hours=h - 1), radar.escala, radar.ancho_mapa)
    for m in range(-60, 181, 10):
        archivo.pone("PIU", HORA + m * MINUTO, png("PIU", lluvia("PIU", CRUZAN, m)), HORA + (m + 12) * MINUTO, radar.escala, radar.ancho_mapa)
    archivo.cierra()
    return tmp_path


def corre(carpeta, desde: str) -> int:
    return rd.main(["--archivo", str(carpeta), "--desde", desde, "--hasta", "2026-12-29T21:00", "--procesos", "1"])


def test_de_las_imagenes_guardadas_a_la_cuenta(guardadas, capsys):
    assert corre(guardadas, "2026-12-29T18:00") == 0
    r = json.loads(capsys.readouterr().out)
    assert (r["ilegibles"], r["radar"], r["pronosticos"], r["minutosDeDemora"]) == (0, "PIU", 18, [12, 12, 12])
    v = r["ventanas"]["lluvia"]["2"]
    assert aciertos(v, "movida") > aciertos(v, "quieta") + 0.2, v


def test_lo_que_es_cerro_se_sabe_solo_con_lo_de_antes_del_rato(guardadas):
    """Antes de las 10:00 UTC hay 19 horas de imágenes, y después 7 secas más y las de lluvia: esas no se pueden usar para completar."""
    with pytest.raises(SystemExit, match="antes de las 2026-12-29 10:00 UTC hay imágenes de 19 horas, y para saber qué ecos son cerros hacen falta 24"):
        corre(guardadas, "2026-12-29T10:00")


def _dibujos(mojadas: range, horas: range) -> dict[datetime, bytes]:
    """Una imagen por hora; en las mojadas llueve siempre en el mismo sitio."""
    radar, alto = plan.RADARES["PIU"], dibujo.PANEL[1] - dibujo.PANEL[0]
    seca = np.zeros((alto, radar.ancho_mapa), np.uint8)
    mojada = seca.copy()
    mojada[400:460, 500:560] = radar.escala.desde + 2
    return {HORA + timedelta(hours=h): zlib.compress((mojada if h in mojadas else seca).tobytes(), 1) for h in horas}


def test_una_lluvia_que_dura_no_pasa_por_cerro_en_el_dia_que_se_cuenta():
    """30 horas lloviendo en el mismo sitio, después de 24 secas. Mirando todo junto sería un cerro; el programa en vivo todavía la veía."""
    dibujos = _dibujos(range(0, 30), range(-24, 30))
    junto, aparte = ex.arma("PIU", dibujos), ex.arma("PIU", dibujos, fijo_hasta=HORA)
    assert np.nanmax(junto.lluvia[-1]) == 0 and np.nanmax(aparte.lluvia[-1]) > 1


def test_un_cerro_de_antes_no_cuenta_como_lluvia():
    s = ex.arma("PIU", _dibujos(range(-24, 5), range(-24, 5)), fijo_hasta=HORA)
    assert np.nanmax(s.lluvia[-1]) == 0


def _con(s: ex.Serie, horas) -> ex.Serie:
    toma = [k for k, h in enumerate(s.horas) if h in horas]
    return s._replace(horas=[s.horas[k] for k in toma], lluvia=[s.lluvia[k] for k in toma], seca=[s.seca[k] for k in toma])


def test_de_una_sin_hora_de_llegada_no_sale_pronostico_pero_dice_que_paso():
    s = serie(CRUZAN, CADA_10)
    cuando = {h: b for h, b in llegan(s).items() if not HORA + 100 * MINUTO <= h < HORA + 160 * MINUTO}
    estan, faltan = (rd.del_rato(x, cuando, HORA, HORA + 240 * MINUTO) for x in (s, _con(s, cuando)))
    assert [(r["sinHoraDeLlegada"], r["pronosticos"]) for r in (estan, faltan, dia(s))] == [(6, 19), (0, 19), (0, 25)]
    assert estan["ventanas"]["lluvia"][2]["casos"] > faltan["ventanas"]["lluvia"][2]["casos"] > 0
