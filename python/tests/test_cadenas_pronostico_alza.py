"""La lista de alzas del puesto: cada caso se arma a mano y se sabe de antemano cuántas veces subió, cuántas suele subir y a quién toca nombrar."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import pronostico_alza as alza  # noqa: E402
from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas.pronostico_consumo import CONSUMO, pregunta  # noqa: E402
from enso.cadenas.pronostico_notas import Ventaja  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Tabla  # noqa: E402

UN_DIA, SEMANA = timedelta(days=1), timedelta(weeks=1)
LUNES = [date(2022, 1, 3) + n * SEMANA for n in range(12)]
P = pregunta()
NAN = float("nan")


def _tabla(precio):
    """Una visita los miércoles, desde tres semanas antes. ``precio(alimento, n)``: el de la semana que empieza el lunes ``n``."""
    return Tabla([(serie, lugar, LUNES[0] + n * SEMANA + 2 * UN_DIA, precio(a, n), LUNES[0] + n * SEMANA + 3 * UN_DIA)
                  for a, (serie, lugar) in enumerate(P.objetivos) for n in range(-3, len(LUNES))])


def _corrida(precio, abre=0.10):
    """``junta`` dice 0,01 más que el último precio, y de punta a punta ``abre`` a cada lado, en logaritmo; ``ultimo-dia``, el último precio con otro ancho."""
    base = np.array([[precio(a, n - 1) for a in range(5)] for n in range(len(LUNES))])
    z = (np.array(P.niveles) - 0.5) * 2
    q = np.stack([np.exp(np.log(base)[:, :, None, None] + centro + ancho * z) * np.ones((1, 1, 4, 1)) for centro, ancho in ((0, 0.5), (0.01, abre))])
    return banco.Corrida([alza.ULTIMO, alza.REGLA], LUNES, P, q, base, [])


def test_dice_la_probabilidad_desde_el_ultimo_precio_y_ve_si_subio():
    """La papa sube 6 % en la quinta semana y ahí se queda: ese lunes subió, y el siguiente ya no. El limón sube 4 y no cuenta."""
    def precio(a, n):
        return 2.0 * (1.06 if (a, n >= 5) == (0, True) else 1.04 if (a, n >= 5) == (2, True) else 1.0)
    a = alza.mira(_tabla(precio), _corrida(precio))
    assert a.alimentos[0] == "papa" and a.subio[:-1, 0].tolist() == [0] * 5 + [1] + [0] * 5 and a.subio[:-1, 1:].sum() == 0
    assert np.isnan(a.subio[-1]).all()  # la última semana todavía no termina
    assert a.dice[3, 0] == pytest.approx(0.5 - (np.log(1.05) - 0.01) / 0.2, abs=0.006)  # el rango va parejo de -0,09 a 0,11
    assert a.movido[6, 0] == pytest.approx(np.log(1.06) / 4 / 0.08)  # de 10 a 90 hay 0,16, y su mitad es 0,08


def test_con_dos_versiones_de_los_datos_se_detiene():
    """El error del 1 de enero de 2027: los pronósticos conocían el precio del viernes, y el de partida era el del miércoles. Parecía fallar 32 % menos."""
    with pytest.raises(DatosNoSirven, match="otra versión de los datos"):
        alza.mira(_tabla(lambda a, n: 2.0 + 0.1 * n), _corrida(lambda a, n: 2.0 + 0.1 * (n + 1)))


def test_lo_usual_es_lo_que_ya_se_sabia_ese_lunes():
    """El primer lunes subió; el segundo no; el tercero no se supo. La semana recién terminada todavía no cuenta."""
    usual = alza._usual(np.array([[1.0], [0.0], [NAN], [0.0], [1.0], [1.0]]))[:, 0]
    assert np.isnan(usual[:2]).all() and usual[2:].tolist() == [1.0, 0.5, 0.5, pytest.approx(1 / 3)]


def test_cuanto_se_movio_es_el_promedio_de_cuatro_semanas_en_mitades_de_su_rango():
    precio = np.exp(np.array([[0.0], [0.1], [0.0], [0.1], [0.0], [0.0], [0.3]]))
    movido = alza._movido(precio, np.full((7, 1), 0.05))[:, 0]
    assert np.isnan(movido[:4]).all() and movido[4:] == pytest.approx([2.0, 1.5, 2.5])


def _alzas(dice, usual, subio, movido=0.0, lunes=None):
    dice = np.asarray(dice, float)
    forma = [np.broadcast_to(np.asarray(x, float), dice.shape).copy() for x in (usual, subio, movido)]
    return alza.Alzas(lunes or [date(2024, 1, 22) + n * SEMANA for n in range(len(dice))], ["papa"], dice, *forma)


@pytest.mark.parametrize("dice, usual, movido, nombra", [(0.30, 0.20, 1.0, True), (0.29, 0.20, 1.0, False), (0.90, 0.20, 1.61, False), (0.90, 0.20, 1.6, True), (0.30, NAN, 1.0, False), (0.30, 0.20, NAN, True)])
def test_nombra_al_que_pasa_de_lo_usual_por_diez_puntos_y_no_esta_frenado(dice, usual, movido, nombra):
    assert _alzas([[dice]], usual, 0.0, movido).nombra.tolist() == [[nombra]]


#: 120 lunes: en uno de cada cuatro dice 60 de cada 100, y ahí sube 6 de cada 10 veces; en los demás dice 10, y sube 1 de cada 10.
ALTO = np.arange(120) % 4 == 0
TURNO = np.arange(120) // 4 * 3 % 10  # repartidos, para que no haya rachas
SUBE = np.where(ALTO, TURNO < 6, TURNO == np.arange(120) % 4).astype(float)[:, None]


def _bueno(**cambia):
    return _alzas(**{"dice": np.where(ALTO, 0.6, 0.1)[:, None], "usual": 0.225, "subio": SUBE, **cambia})


def test_el_que_acierta_pasa_y_la_lista_dice_cuantas_veces_lo_usual():
    a = _bueno()
    l = alza.lista(a)
    assert (l.casos, l.lunes, l.dijo, l.paso, l.usual) == (30, 30, 60.0, 60.0, 22.5) and l.veces[0] == pytest.approx(60 / 22.5) and l.veces[1] > 1
    assert [(x["desde"], x["casos"], x["dijo"], x["paso"]) for x in alza.calibra(a)] == [(10, 90, 10.0, 10.0), (40, 30, 60.0, 60.0)]
    assert alza.brier(a).valor == pytest.approx(1 - (0.25 * 0.24 + 0.75 * 0.09) / np.mean((SUBE - 0.225) ** 2)) and alza.le_falta(a) == []


@pytest.mark.parametrize("cambia, falta", [
    ({"dice": np.full((120, 1), 0.225)}, ["fallar 5 %", "que los nombrados"]),  # dice siempre lo usual: no nombra a nadie
    ({"subio": np.roll(SUBE, 1)}, ["fallar 5 %", "que los nombrados", "que en ningún tramo", "no fallar más"]),  # acierta una semana tarde
    ({"dice": np.where(ALTO, 0.6, 0.205)[:, None]}, ["que en ningún tramo"]),  # de los tranquilos dice 20 y suben 10
])
def test_el_que_no_cumple_dice_que_le_falta(cambia, falta):
    salen = alza.le_falta(_bueno(**cambia))
    assert len(salen) == len(falta) and all(s.startswith(f) for s, f in zip(salen, falta))


@pytest.mark.parametrize("gana, veces, falta", [
    ((0.05, 0.001), (1.5, 1.01), 0), ((0.049, 0.001), (1.5, 1.01), 1), ((0.05, 0.0), (1.5, 1.01), 1), ((0.05, 0.001), (1.49, 1.01), 1), ((0.05, 0.001), (1.5, 1.0), 1)])
def test_los_limites_son_los_que_se_escribieron(monkeypatch, gana, veces, falta):
    """Justo en el límite pasa; un pelo menos, no."""
    monkeypatch.setattr(alza, "brier", lambda a: Ventaja(*gana, 0.2, len(a.lunes)))
    monkeypatch.setattr(alza, "lista", lambda a: alza.Lista(30, 30, 60.0, 60.0, 22.5, (*veces, 3.0)))
    assert len(alza.le_falta(_bueno())) == falta


def test_si_este_anio_falla_mas_que_lo_usual_no_pasa_aunque_los_otros_lo_tapen():
    """Los últimos 20 lunes son de 2026 y ahí dice al revés."""
    lunes = [date(2024, 1, 22) + n * SEMANA for n in range(100)] + [date(2026, 1, 5) + n * SEMANA for n in range(20)]
    dice = np.where(ALTO, 0.6, 0.1)[:, None]
    dice[100:] = 0.7 - dice[100:]
    assert "no fallar más que lo usual en 2026" in alza.le_falta(_bueno(dice=dice, lunes=lunes)) and alza.le_falta(_bueno(lunes=lunes)) == []


def test_el_examen_mira_solo_sus_lunes_y_lo_usual_viene_de_antes(monkeypatch):
    """Julio de 2021 da lo usual: el primer lunes con nota ya lo tiene."""
    def precio(a, n):
        return 2.0 + (n % 2)
    monkeypatch.setattr(alza, "corrida", lambda t, grupo, desde, hasta, reglas, procesos: _corrida(precio) if (grupo, reglas) == (CONSUMO, [alza.REGLA]) else None)
    a = alza.examina(_tabla(precio), LUNES[6], LUNES[-1], 1)
    assert a.lunes == LUNES[6:] and a.usual[0].tolist() == [pytest.approx(0.4)] * 5  # de cinco lunes resueltos, dos veces subió


def test_con_otra_orden_dice_como_se_usa(capsys):
    assert alza.main([]) == 2 and alza.main(["datos", "examinar"]) == 2 and "pronostico_alza CARPETA" in capsys.readouterr().out
