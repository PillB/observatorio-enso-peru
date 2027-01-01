"""Qué señal ayuda a decir lo que costará comer en un departamento. Los datos son inventados: se sabe de antemano cuál empuja."""

from __future__ import annotations

import csv
import gzip
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_canasta as canasta  # noqa: E402
from enso.cadenas import pronostico_canasta_senales as senales  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Tabla  # noqa: E402

UN_DIA, SEMANA, INICIO, SEMANAS = timedelta(days=1), timedelta(weeks=1), date(2018, 1, 1), 250
DEPARTAMENTOS = ("03", "04", "05", "20", "23")
LUNES = [INICIO + s * SEMANA for s in range(200, 244)]


@pytest.fixture(autouse=True)
def _pocos(monkeypatch):
    monkeypatch.setattr(canasta, "pesos", lambda: {d: {"papa": 6.0} for d in DEPARTAMENTOS})
    monkeypatch.setattr(canasta, "FILAS", 300)


def _filas(sube: float):
    """Un cierre encarece ``sube`` la papa de ese departamento las cuatro semanas que siguen. La lluvia y el diésel no le hacen nada a nadie."""
    azar = np.random.default_rng(8)
    for d in DEPARTAMENTOS:
        cierra, ruido = azar.random(SEMANAS) < 0.12, azar.normal(0, 0.02, SEMANAS)
        for s in range(SEMANAS):
            lunes = INICIO + s * SEMANA
            caro = sube * cierra[max(0, s - 4):s].any()
            yield from (("precio-consumidor.papa", d, lunes + k * UN_DIA, 2 * float(np.exp(caro + ruido[s])), lunes + (k + 1) * UN_DIA) for k in (0, 4))
            yield from ((serie, d, lunes, float(v), lunes + 6 * UN_DIA) for serie, v in (("causa.cortes", cierra[s]), ("causa.lluvia", azar.normal()), ("causa.diesel", azar.normal())))
    yield from (("precio-mayor.papa", "lima-mayor", INICIO + n * UN_DIA, float(np.exp(azar.normal(0, 0.02))), INICIO + (n + 1) * UN_DIA) for n in range(7 * SEMANAS))


def _tabla(sube=0.3, filas=None):
    filas = list(filas or _filas(sube))
    return Tabla([*filas, *canasta.resultados(Tabla(filas))])


@pytest.fixture(scope="module")
def medidas():
    with pytest.MonkeyPatch.context() as parche:
        parche.setattr(canasta, "pesos", lambda: {d: {"papa": 6.0} for d in DEPARTAMENTOS})
        parche.setattr(canasta, "FILAS", 300)
        parche.setattr(senales, "FAMILIAS", {"lineal": canasta._lineal})
        parche.setattr(banco, "origenes", lambda: LUNES)
        parche.setattr(banco, "desde", lambda c: c)
        filas = list(_filas(0.3))
        parche.setattr(canasta, "filas", lambda *_: [*filas, *canasta.resultados(Tabla(filas))])
        parche.setattr(senales, "causas", lambda _: [])
        parche.setattr(senales, "RUIDO", {"testigo": 0.2, "testigo-fino": 0.2})
        t = senales.tabla(None)
        c = senales.corre(t, senales.modelos(), procesos=1)
        return {a.senal: a for a in senales.ayudas(t, c, banco.pon_notas(c, t))}


def test_el_cierre_que_encarece_ayuda_y_las_otras_senales_no(medidas):
    assert medidas["cortes"].toda.li95 > 0.05 and max(medidas[s].toda.valor for s in ("lluvia", "diesel", "mayorista")) < 0.02


def test_la_prueba_ve_al_testigo_que_dice_lo_que_paso_cuatro_semanas_despues(medidas):
    """Sin ruido es la respuesta: el cambio que se conoce un mes más tarde. Las cuatro últimas semanas no la tienen."""
    filas = list(_filas(0.3))
    filas += canasta.resultados(Tabla(filas))
    v = Tabla([*filas, *senales.testigo(Tabla(filas), senales._los_19(), senales._lo_que_viene, 0.0, 11)]).verdad()
    dice, paso = v.de("causa.testigo", "20"), v.de("canasta.20", "20")
    assert np.allclose(dice[:-4], np.log(paso[4:] / 100), equal_nan=True) and np.isnan(dice[-4:]).all() and np.isfinite(dice).sum() > 200
    assert min(medidas[t].toda.li95 for t in ("testigo", "testigo-fino")) > 0.1


def test_ayuda_mas_la_semana_del_cierre(medidas):
    cortes = medidas["cortes"]
    assert cortes.encendida.valor > cortes.apagada.valor and 0 < cortes.casos < 0.25 * len(LUNES) * len(DEPARTAMENTOS)


@pytest.mark.parametrize("modelo", ["lineal-cortes", "lineal-lluvia"])
def test_la_causa_de_despues_no_cambia_el_pronostico(modelo):
    lunes, antes = LUNES[0], list(_filas(0.3))
    despues = [(*f[:3], f[3] * (1 if f[4] < lunes else 5) + (f[4] >= lunes), f[4]) for f in antes]
    uno, dos = (senales.modelos()[modelo](_tabla(filas=x).vista(lunes), canasta.pregunta()) for x in (antes, despues))
    assert np.array_equal(uno, dos)


def test_un_departamento_sin_camino_va_vacio_y_si_no_llega_ninguno_el_modelo_no_contesta():
    lunes, modelo = LUNES[0], senales.modelos()["lineal-cortes"]
    def sin(quienes, desde):
        return _tabla(filas=[f for f in _filas(0.3) if not (f[0] == "causa.cortes" and f[1] in quienes and f[2] >= desde)]).vista(lunes)
    assert np.isfinite(modelo(sin(("20",), INICIO), canasta.pregunta())).all()
    with pytest.raises(DatosNoSirven, match="de «causa.cortes» no hay nada en las últimas 4 semanas"):
        modelo(sin(DEPARTAMENTOS, lunes - 4 * SEMANA), canasta.pregunta())


def _guarda(ruta, *filas):
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])


def test_la_lluvia_es_la_media_de_sus_provincias_y_el_camino_sale_de_la_capital(tmp_path, monkeypatch):
    monkeypatch.setattr(canasta, "pesos", lambda: dict.fromkeys(("03", "15", "16")))
    _guarda(tmp_path / "clima-lluvia-imerg.csv.gz", *(("lluvia.total.imerg", p, INICIO, 1, INICIO) for p in ("0301", "0302", "1501", "0401")))
    (tmp_path / "rutas-a-lima.csv").write_text("origen,ruta,provincia\n0301,1,0301\n0302,1,0302\n1501,1,1501\n0401,1,0401\n", encoding="utf-8")
    assert senales._provincias(tmp_path) == {"03": {"0301": 0.5, "0302": 0.5}, "15": {"1501": 1.0}, "16": {}}
    assert senales._capitales(tmp_path) == {"03": {"0301": 1.0}}
