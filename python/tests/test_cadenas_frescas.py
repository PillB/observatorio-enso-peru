"""Las provincias que mandan un alimento a Lima, no pasan su límite y se dicen frescas. Las cifras están hechas a mano, salvo donde se leen los archivos del repositorio."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import cultivos as prog  # noqa: E402
from enso.cadenas import cultivos_diario as diario  # noqa: E402
from enso.cadenas import cultivos_frescas as f  # noqa: E402
from enso.cadenas import cultivos_limites as lim  # noqa: E402
from enso.cadenas.cultivos_rejilla import Distrito  # noqa: E402

PAPA = lim.Regla("papa-noche", "papa", "minima", 15.0, None, None, 4, 8, (), (), None, {"1506": "costa"})
LUNES = [date(2026, 6, 29) + timedelta(weeks=i) for i in range(26)]
NOMBRES = {"1201": "Huancayo", "1001": "Huánuco", "1506": "Huaral"}


def _semanas(valor=8.0, **cambia):
    """Medio año y las tres semanas de antes, iguales. ``s5=12``: la sexta del medio año."""
    suya = {LUNES[0] + timedelta(weeks=i): valor for i in range(-3, 26)}
    return suya | {LUNES[int(k[1:])]: v for k, v in cambia.items()}


def _dice(suya, de_mas=2.0, lugar="1201"):
    sale = f.arma(PAPA, [f.Candidata("papa-noche", lugar, 13.4, de_mas)], {("minima", "papa", lugar): suya}, LUNES, NOMBRES)
    return [x["valor"] for x in sale["frescas"]], sale["sinDecir"]


# --- una vez al año -------------------------------------------------------------------------------------------------------------

def test_mandan_las_que_ponen_medio_por_ciento_en_los_ultimos_dos_anos():
    """De 2.000 t en 24 meses: Huancayo 200, Tarma 10, justo el medio por ciento, y Jauja 9. Lo que se mandó antes, por mucho que fuera, no cuenta."""
    meses = [f"{a}-{m:02}" for a in (2025, 2026) for m in range(1, 13)]
    t = {"12": {"2024-12": 9999.0, **dict.fromkeys(meses, 50.0), "2026-12": 850.0}, "1201": dict.fromkeys(meses[-10:], 20.0), "1207": {"2026-01": 10.0}, "1204": {"2024-12": 9000.0, "2026-01": 9.0}}
    assert f.mandan(t) == {"1201": 10.0, "1207": 0.5}


def test_cuanto_mas_caliente_llega_a_estar_la_parte_baja_de_una_provincia():
    """Un distrito con 4 de cada 100 ha no decide; con 6, sí. El de abajo está 10 °C más caliente que el resto, y el promedio lleva su parte."""
    x = np.tile([18.0, 8.0], (6, 1))
    assert f.de_mas(x, np.array([4.0, 96.0])) == -0.4 and f.de_mas(x, np.array([6.0, 94.0])) == 9.4


def test_vale_el_peor_mes_de_la_parte_baja_y_no_su_peor_semana():
    """Una sola semana, 8 °C más; repartida en cuatro, 2, y la mitad del promedio es ella misma: queda 1. Con cuatro seguidas, 4."""
    def con(semanas):
        x = np.full((12, 2), 8.0)
        x[3:3 + semanas, 0] += 8
        return f.de_mas(x, np.array([50.0, 50.0]))
    assert con(1) == 1.0 and con(4) == 4.0


def test_de_mas_mira_solo_los_distritos_de_su_provincia_que_siembran_eso():
    """El de Lima está hirviendo y no es de Huancayo; el tercero de Huancayo no siembra."""
    c = prog.Campo([Distrito(u, 0, 0) for u in ("120101", "150101", "120102", "120103")], {})
    x = np.tile([12.0, 40.0, 8.0, 30.0], (5, 1))
    assert prog._de_mas(x, c, {"120101": 50.0, "150101": 50.0, "120102": 50.0}, "1201") == 2.0
    assert prog._de_mas(x, c, {"150101": 50.0}, "1201") is None


# --- en cada ronda --------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("valor, de_mas, fresca", [(8.0, 6.0, True), (8.0, 6.1, False), (12.0, 2.0, True), (12.0, 2.2, False), (14.5, 0.0, False), (15.5, -3.0, True)])
def test_es_fresca_si_ni_su_parte_baja_llego_cerca_del_limite(valor, de_mas, fresca):
    """El límite es 15 y la temperatura falla 0,9: desde 14,1 ya no se dice. El último: una provincia pasada en promedio no es fresca porque la tabla diga que sus campos están más arriba."""
    assert _dice(_semanas(valor), de_mas) == (([round(valor, 1)], []) if fresca else ([], ["Huancayo"]))


def test_un_mes_caliente_de_hace_cinco_le_quita_lo_fresca_aunque_hoy_lo_este():
    """Cuatro semanas a 13 en agosto, más 2 de su parte baja, son 15. Lo que se muestra es lo de hoy."""
    assert _dice(_semanas(s5=13, s6=13, s7=13, s8=13)) == ([], ["Huancayo"])
    assert _dice(_semanas(s5=13)) == ([8.0], []) and _dice(_semanas(s25=12.0)) == ([9.0], [])


def test_sin_la_ultima_semana_o_sin_la_mitad_de_las_de_atras_no_se_dice():
    """Una semana que falta deja sin promedio a cuatro. De 26 hacen falta 13."""
    assert _dice(_semanas(s25=None)) == ([], ["Huancayo"]) and _dice({}) == ([], ["Huancayo"])
    assert _dice(_semanas(s5=None)) == ([8.0], [])
    de_atras = lambda n: {d: 8.0 for d in LUNES[-n:]}  # noqa: E731
    assert _dice(de_atras(16)) == ([8.0], []) and _dice(de_atras(15)) == ([], ["Huancayo"])


def test_la_que_siembra_muy_poco_segun_el_censo_se_nombra_y_no_se_mide():
    assert _dice(_semanas(), None) == ([], ["Huancayo"])


def test_la_que_ya_esta_en_la_tabla_de_la_regla_no_sale_otra_vez():
    assert _dice(_semanas(), lugar="1506") == ([], [])


# --- con los archivos del repositorio -------------------------------------------------------------------------------------------

REGLAS = {r.regla: r for r in lim.reglas()}
FILAS = [(REGLAS[regla], c) for regla, de in f.lee(diario.FIJOS / f.TABLA).items() for c in de]


def test_cada_fila_es_de_una_regla_que_se_mide_y_no_de_sus_lugares():
    assert len(FILAS) == 21 and [c for r, c in FILAS if not r.se_calcula or c.lugar in r.lugares or c.manda < f.MANDA] == []


def test_la_ronda_lee_la_temperatura_de_cada_una():
    """Sin su serie en la receta, una provincia fresca se quedaría en «no se sabe» para siempre y nadie lo notaría."""
    receta = diario._receta(diario.FIJOS / diario.RECETA)["temperatura"]
    lee = {(serie, lugar) for serie, lugares in receta.items() for lugar in lugares}
    pide = {(f"temperatura.{x}.estimada-{r.alimento}", c.lugar) for r, c in FILAS if c.de_mas is not None for x in {"media": ("minima", "maxima")}.get(r.variable, (r.variable,))}
    assert len(pide) == 18 and pide <= lee
