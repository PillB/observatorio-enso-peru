"""Lo que se le da a cada modelo que viene entrenado, y cómo se lee lo que contesta. Aquí no corre ninguno: pesan dos gigas. En su lugar va uno que anota lo que recibe."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_bases as bases  # noqa: E402
from enso.cadenas import pronostico_previos as previos  # noqa: E402
from enso.cadenas.pronostico_panel import Tabla  # noqa: E402

UN_DIA, PRIMERO, LUNES = timedelta(days=1), date(2018, 12, 31), date(2022, 12, 12)
NIVELES = bases.NIVELES
TONELADAS = bases.Pregunta((("ingreso.papa", "lima-mayor"), ("ingreso.limon", "lima-mayor")))
PRECIOS = bases.Pregunta((("precio-mayor.papa", "lima-mayor"), ("precio-mayor.limon", "lima-mayor")))


@pytest.fixture(scope="module")
def vista():
    """Cada semana todo vale lo mismo, y cada semana algo distinto: así se sabe qué semana es cada número."""
    salen = []
    for n in range(230):
        for d in range(7):
            dia = PRIMERO + (7 * n + d) * UN_DIA
            salen += [(f"{g}.{a}", "lima-mayor", dia, veces * (1000.0 + n), dia + UN_DIA)
                      for g, a, veces in (("precio-mayor", "papa", 1), ("precio-mayor", "limon", 2), ("ingreso", "papa", 1 / 7), ("ingreso", "limon", 2 / 7))]
    return Tabla(salen).vista(LUNES)


ULTIMA = 1000 + (LUNES - PRIMERO).days // 7 - 1


# --- Las colas de Toto -----------------------------------------------------------------------------------------------------

def test_de_una_normal_salen_los_cuantiles_de_esa_normal():
    from statistics import NormalDist
    nueve = np.array([NormalDist(3, 2).inv_cdf(t) for t in previos.DE_TOTO])
    salen = previos.con_colas(nueve[None], (0.05, 0.10, 0.5, 0.95))[0]
    assert np.allclose(salen, [NormalDist(3, 2).inv_cdf(t) for t in (0.05, 0.10, 0.5, 0.95)], atol=0.01)


def test_cada_cola_se_abre_por_su_lado():
    """Con el 90 % el doble de lejos que el 10 %, el 95 también queda el doble de lejos que el 5."""
    nueve = np.array([-10, -8, -6, -3, 0, 6, 12, 16, 20.0])
    abajo, arriba = previos.con_colas(nueve[None], (0.05, 0.95))[0]
    assert arriba == pytest.approx(-2 * abajo) and arriba == pytest.approx(20 * previos.COLA)


# --- Lo que recibe cada uno ------------------------------------------------------------------------------------------------

def test_toto_recibe_la_historia_entera_con_lo_que_falta_del_trozo_marcado_como_vacio(vista, monkeypatch):
    torch = pytest.importorskip("torch")
    llego = {}

    class Falso:
        def forecast(self, entra, horizon, decode_block_size):
            llego.update(entra)
            ultimo = entra["target"][0, :, -1]
            return torch.stack([(ultimo + 0.1 * k)[None, :, None].repeat(1, 1, horizon) for k in range(-4, 5)])
    monkeypatch.setattr(previos, "_toto", Falso)
    q = previos.PREVIOS["toto-2"]("PI")(vista, PRECIOS)
    largo, hay = len(vista.semanas), llego["target_mask"][0, 0]
    assert llego["target"].shape[1:] == (4, 224) and int(hay.sum()) == largo == 206 and not hay[:18].any()
    assert q.shape == (2, 4, len(NIVELES)) and np.allclose(q[:, :, NIVELES.index(0.5)], [[ULTIMA] * 4, [2 * ULTIMA] * 4], rtol=1e-5)
    assert np.allclose(q[0, 0, NIVELES.index(0.9)], ULTIMA * np.exp(0.4), rtol=1e-5)


class _Anota:
    """En lugar de Chronos: contesta cero y guarda lo que le dieron."""

    def predict_quantiles(self, entran, prediction_length, quantile_levels):
        torch = pytest.importorskip("torch")
        (self.llego,) = entran
        return [torch.zeros(len(self.llego["target"]), prediction_length, len(quantile_levels))], None


@pytest.fixture()
def chronos(monkeypatch):
    uno = _Anota()
    monkeypatch.setattr(previos, "_chronos", lambda cual: uno)
    return uno


def test_chronos_sabe_los_feriados_de_las_semanas_que_vienen_y_solo_en_las_toneladas(vista, chronos):
    previos.PREVIOS["chronos-2-synth"]("P")(vista, TONELADAS)
    # Desde el 12 de diciembre de 2022: 12, 19 (Navidad, domingo 25), 26 (Año Nuevo, domingo 1) y 2 de enero.
    assert chronos.llego["future_covariates"]["feriados"].tolist() == [0, 1, 1, 0] == chronos.llego["future_covariates"]["fiestas"].tolist()
    antes = chronos.llego["past_covariates"]["feriados"]
    assert len(antes) == len(vista.semanas) and antes[-1] == 2  # la del 5 de diciembre trae el 8 y el 9
    previos.PREVIOS["chronos-2-synth"]("P")(vista, PRECIOS)
    assert chronos.llego["future_covariates"] == {} == chronos.llego["past_covariates"]


def test_a_chronos_los_objetivos_le_llegan_primero_y_la_otra_mitad_al_lado(vista, chronos):
    previos.PREVIOS["chronos-2-synth"]("PI")(vista, TONELADAS)
    assert np.allclose(np.exp(chronos.llego["target"][:, -1]), [ULTIMA, 2 * ULTIMA])
    otras = [v for n, v in chronos.llego["past_covariates"].items() if n.startswith("otra")]
    assert len(otras) == 2 and np.allclose(np.exp([v[-1] for v in otras]), [ULTIMA, 2 * ULTIMA])


def test_tabpfn_aprende_solo_de_los_que_se_preguntan_y_de_semanas_con_respuesta(vista, monkeypatch):
    vistas = []

    class Falso:
        def fit(self, x, z):
            vistas.append((x.shape, np.isfinite(z).all()))
            return self

        def predict(self, x, output_type, quantiles):
            return [np.full(len(x), t) for t in quantiles]
    monkeypatch.setattr(previos, "_tabpfn", Falso)
    q = previos.PREVIOS["tabpfn"]("P")(vista, PRECIOS)
    assert all(bien for _, bien in vistas) and [x[0] for x, _ in vistas] == sorted([x[0] for x, _ in vistas], reverse=True) and vistas[0][0][0] <= 2 * previos.SEMANAS
    assert (np.diff(q, axis=-1) > 0).all() and np.allclose(q[0], q[0, 0])


def test_lo_que_vio_series_publicas_de_esos_anios_esta_marcado():
    assert set(previos.CONTAMINADOS) == {"chronos-2"} and all(len(version) == 40 for _, version in previos.PESOS.values())
