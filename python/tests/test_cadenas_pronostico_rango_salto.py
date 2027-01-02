"""El rango que se ensancha el mismo lunes del salto: la recta y lo que hizo falta, a mano; lo demás, contra el ancho de siempre. Precios inventados."""

from __future__ import annotations

import copy
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_bases as bases  # noqa: E402
from enso.cadenas import pronostico_cuestiones as cuestiones  # noqa: E402
from enso.cadenas import pronostico_publica as publica  # noqa: E402
from enso.cadenas import pronostico_rango as rango  # noqa: E402
from enso.cadenas import pronostico_rango_salto as ancho  # noqa: E402
from enso.cadenas.pronostico_panel import Tabla, Uso  # noqa: E402

UN_DIA, INICIO, HASTA = timedelta(days=1), date(2018, 12, 31), date(2022, 3, 21)
GRUPO = "precio-mayor"
PREGUNTA = cuestiones.pregunta(GRUPO)
LUNES = banco.origenes(ancho.DESDE, HASTA)
SIEMPRE, MIRA = "ultimo-dia+corrige", "ultimo-dia+salto"
DONDE = {n: k for k, n in enumerate(PREGUNTA.niveles)}


def _filas(semilla=4):
    """Cinco precios que caminan. Cada tres meses, y cada uno en su semana, saltan el sábado; las cuatro semanas que siguen se mueven ocho veces más."""
    azar, filas = np.random.default_rng(semilla), []
    for a, (serie, lugar) in enumerate(PREGUNTA.objetivos):
        semanas = np.arange((HASTA - INICIO).days // 7 + 8)
        desde_el_salto = (semanas - 2 * a) % 13
        pasos = azar.normal(0, 0.02, (len(semanas), 6)) * np.where((desde_el_salto > 0) & (desde_el_salto < 5), 8, 1)[:, None]
        pasos[desde_el_salto == 0, 5] += 0.3 * azar.choice([-1, 1], int((desde_el_salto == 0).sum()))
        for (n, dia), x in zip(np.ndindex(pasos.shape), np.cumsum(pasos)):
            cuando = INICIO + int(n) * 7 * UN_DIA + dia * UN_DIA
            filas.append((serie, lugar, cuando, float(np.exp(x)), cuando + UN_DIA))
    return filas


def _sueltos(t, lunes):
    return banco.repite(t, {"ultimo-dia": bases.BASES["ultimo-dia"]}, lunes, PREGUNTA)


@pytest.fixture(scope="module")
def hecho():
    t = Tabla(_filas(), Uso.ELEGIR)
    c = _sueltos(t, LUNES)
    return t, c, rango.que_corrige(c, t), ancho.con_salto(c, t), ancho.saltos(t, LUNES, PREGUNTA.objetivos)


def _medio_rango(c):
    return np.log(c.cuantiles[0][..., DONDE[0.9]] / c.cuantiles[0][..., DONDE[0.5]])


# --- A mano ----------------------------------------------------------------------------------------------------------------

def test_la_recta_pasa_por_el_centil_80_y_no_por_la_media():
    """Seis casos en cada salto: el quinto está justo en la recta. Los de abajo bajan mucho más de prisa, y la media iría para abajo."""
    x = np.repeat(np.arange(5.0), 6)
    y = 0.3 * x + np.tile([-4.0, -3.0, -2.0, -1.0, 0.0, 1.0], 5) * np.where(np.tile(np.arange(6), 5) < 4, 1 + x, 1)
    assert np.polyfit(x, y, 1)[0] < -1 and ancho.pendiente(x, y) == pytest.approx(0.3, abs=0.01)


def test_un_salto_nunca_angosta_el_rango():
    x = np.repeat(np.arange(5.0), 6)
    assert ancho.pendiente(x, -0.5 * x + np.tile(np.arange(6.0), 5)) == 0


@pytest.mark.parametrize("error, pide", [(0.2, 0), (0.4, np.log(2)), (-0.1, 0), (-0.3, np.log(3)), (0.05, np.log(0.25)), (1e6, 4), (0, -4)])
def test_cuantas_veces_su_medio_rango_hizo_falta_de_su_lado(error, pide):
    """Hacia arriba llega 0,2 y hacia abajo 0,1."""
    q = np.array([[[[0.9, 1.0, 1.2]]]])
    with np.errstate(over="ignore"):
        sale = ancho._pidio(q, np.exp(np.array([[[1.0 + min(error, 500)]]])), {0.1: 0, 0.5: 1, 0.9: 2})
    assert sale[0, 0, 0] == pytest.approx(pide, abs=1e-6)


def test_con_menos_de_60_casos_el_salto_no_cambia_nada():
    s, pidio = np.tile(np.arange(5.0), (12, 1)), np.full((12, 5, 2), np.nan)
    pidio[:, :, 0] = s
    pidio[1:, :, 1] = s[1:]
    assert ancho._pendientes(s, pidio) == pytest.approx([1, 0], abs=0.01)


# --- Contra el ancho de siempre --------------------------------------------------------------------------------------------

def test_si_ningun_precio_saltara_mas_que_otro_daria_el_ancho_de_siempre(hecho, monkeypatch):
    t, c, siempre, *_ = hecho
    monkeypatch.setattr(ancho, "saltos", lambda t, lunes, objetivos: np.ones((len(lunes), len(objetivos))))
    assert np.allclose(ancho.con_salto(c, t).cuantiles, siempre.cuantiles, rtol=1e-9)


def test_se_ensancha_el_mismo_lunes_del_salto_y_el_medio_no_se_mueve(hecho):
    _, c, siempre, mira, s = hecho
    veces, aprendio = _medio_rango(mira) / _medio_rango(siempre), np.arange(len(LUNES)) >= 52
    salto_ahora = (s > 4) & aprendio[:, None]
    assert salto_ahora.sum() > 15 and (veces[salto_ahora] > 1.3).all() and np.median(veces[(s < 1) & aprendio[:, None]]) < 1
    assert np.allclose(mira.cuantiles[..., DONDE[0.5]], c.cuantiles[..., DONDE[0.5]]) and mira.modelos == [MIRA]


def test_despues_de_un_salto_contiene_lo_que_dice_y_el_de_siempre_no(hecho):
    t, _, siempre, mira, s = hecho
    y = banco.lo_que_paso(t.verdad(), LUNES, PREGUNTA)
    aprendio = np.broadcast_to((np.arange(len(LUNES)) >= 52)[:, None], s.shape)
    def contiene(c, cuales):
        q = c.cuantiles[0]
        return np.mean(((y >= q[..., DONDE[0.1]]) & (y <= q[..., DONDE[0.9]]))[cuales])
    assert contiene(siempre, aprendio & (s > 4)) < 0.6 and contiene(mira, aprendio & (s > 4)) > 0.75
    assert 0.75 < contiene(mira, aprendio) < 0.85  # y en todos los casos no se pasa de ancho


def test_un_salto_de_mas_de_cinco_cuenta_como_cinco(hecho, monkeypatch):
    t, *_ = hecho
    monkeypatch.setattr(ancho, "salto", lambda vista, serie, lugar: {"precio-mayor.papa": 5.0, "precio-mayor.limon": 50.0, "precio-mayor.cebolla": float("nan")}.get(serie, 1.0))
    s = ancho.saltos(t, LUNES[:3], PREGUNTA.objetivos)
    de = dict(zip([serie for serie, _ in PREGUNTA.objetivos], s.T.tolist()))
    assert de["precio-mayor.papa"] == de["precio-mayor.limon"] == [5] * 3 and de["precio-mayor.cebolla"] == [3] * 3  # el que no se sabe, el medio de 1, 1, 5 y 50


def test_no_usa_nada_que_ese_lunes_no_se_conocia(hecho):
    lunes, azar, filas = LUNES[90], np.random.default_rng(1), _filas()
    revueltas = Tabla([f if f[4] < lunes else (*f[:3], float(azar.lognormal(3, 2)), f[4]) for f in filas], Uso.ELEGIR)
    otra = ancho.con_salto(_sueltos(revueltas, LUNES[:91]), revueltas)
    assert np.array_equal(otra.cuantiles[0], hecho[3].cuantiles[0, :91])


# --- En las preguntas de cada lunes ----------------------------------------------------------------------------------------

def test_su_ancho_aprende_desde_diciembre_de_2019_y_el_de_siempre_no_cambia(hecho):
    t, *_, mira, _ = hecho
    c, sola = (cuestiones.corrida(t, GRUPO, HASTA, HASTA, nombres) for nombres in ([SIEMPRE, MIRA], [SIEMPRE]))
    assert c.origenes[0] == banco.PREVIO and np.array_equal(c.cuantiles[c.modelos.index(MIRA)], mira.cuantiles[0][-len(c.origenes):])
    assert np.array_equal(c.cuantiles[c.modelos.index(SIEMPRE)], sola.cuantiles[sola.modelos.index(SIEMPRE)])


def test_un_lunes_de_2020_sin_respuesta_se_salta_como_en_el_examen(hecho, monkeypatch):
    """Ni su error ni su salto cuentan, y esta semana tiene pronóstico."""
    def calla(vista, p):
        if vista.origen == LUNES[20]:
            raise ValueError("ese lunes no hubo precio")
        return bases.BASES["ultimo-dia"](vista, p)
    cual = cuestiones.CUESTIONES[GRUPO]
    monkeypatch.setitem(cuestiones.CUESTIONES, GRUPO, cual._replace(modelos={**cual.modelos, "ultimo-dia": calla}))
    c = cuestiones.corridas(hecho[0], GRUPO, HASTA, [SIEMPRE, MIRA])
    sin_ese = ancho.con_salto(_sueltos(hecho[0], [o for o in LUNES if o != LUNES[20]]), hecho[0])
    assert np.array_equal(c.cuantiles[c.modelos.index(MIRA)], sin_ese.cuantiles[0][-len(c.origenes):]) and c.fallas == []


def test_en_la_pantalla_el_freno_sigue_midiendo_con_el_rango_de_siempre(hecho):
    """Una firma de mentira que nombra la regla nueva: la misma cuenta de cuánto se mueve cada alimento, el mismo precio al medio, y los rangos de ella."""
    t, *_ = hecho
    de_hoy = {**copy.deepcopy(publica.prueba_de(GRUPO, date(2027, 1, 4))), "ancha": None, "freno": 99}
    hoy, nueva = (publica.pronostica(t, GRUPO, HASTA, {**de_hoy, "modelo": m}) for m in (SIEMPRE, MIRA))
    assert _dicen(hoy, "modelo") == [SIEMPRE] * 5 and _dicen(nueva, "modelo") == [MIRA] * 5
    assert _dicen(hoy, "movido") == _dicen(nueva, "movido") and _a_una_semana(hoy, "p50") == _a_una_semana(nueva, "p50")
    assert all(a != b for a, b in zip(_a_una_semana(hoy, "p10"), _a_una_semana(nueva, "p10")))


def _dicen(pronosticos, que):
    return [x[que] for x in pronosticos]


def _a_una_semana(pronosticos, que):
    return [x["semanas"][0][que] for x in pronosticos]
