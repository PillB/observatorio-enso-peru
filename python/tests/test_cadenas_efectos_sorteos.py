"""Volver a medir con datos nuevos: la prueba de azar es siempre de los mismos datos que la cifra. Todo con paneles y precios inventados."""

from __future__ import annotations

import gzip
from datetime import date

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos_azar as azar  # noqa: E402
from enso.cadenas import efectos_enlaces as precios  # noqa: E402
from enso.cadenas import efectos_lp as lp  # noqa: E402
from enso.cadenas import efectos_sorteos as sorteos  # noqa: E402

SEMANAS, LUGARES = 120, 3


def _panel(cambio=0.0):
    rng = np.random.default_rng(1)
    causa = (rng.random((SEMANAS, LUGARES, 1)) > 0.9) * 1.0
    resultado = rng.normal(size=(SEMANAS, LUGARES)) + cambio * (np.arange(SEMANAS) == 50)[:, None]
    unidad = np.repeat(np.arange(LUGARES)[None], SEMANAS, 0)
    return lp.Panel(resultado, causa, np.ones((SEMANAS, LUGARES)), (unidad,), np.arange(LUGARES))


def _causas(datos, hasta, semilla, veces):
    """Cada reparto da vuelta la causa en el tiempo."""
    rng, causa = np.random.default_rng(semilla), _panel().causa
    return (np.roll(causa, int(rng.integers(20, 100)), axis=0) for _ in range(veces))


@pytest.fixture
def pregunta(monkeypatch):
    """Una pregunta chica. ``de``: con qué panel se contesta, para cambiarle los datos."""
    de = {"panel": _panel()}
    monkeypatch.setattr(precios, "SORTEOS", 40)
    monkeypatch.setitem(sorteos.PREGUNTAS, "x", sorteos.Pregunta(lambda d, h: de["panel"], _causas, lambda d, h, z: z, "1"))
    return de


def test_los_repartos_entre_varios_procesos_son_los_mismos_que_uno_detras_de_otro(pregunta):
    z, p = sorteos.reparte("datos", None, "x"), _panel()
    listo = azar.prepara(p, lp.tramos(p))
    solo = precios.en_partes([azar.sortea(listo, _causas(None, None, k, 40 // sorteos.TANDAS)) for k in range(sorteos.TANDAS)])
    assert z.medidas == solo.medidas and z.valor.shape[0] == 40
    np.testing.assert_array_equal(z.valor, solo.valor)
    np.testing.assert_array_equal(z.error, solo.error)


def test_con_los_mismos_datos_no_se_reparte_otra_vez_y_con_otros_si(pregunta, tmp_path, monkeypatch):
    veces, reparte = [], sorteos.reparte
    monkeypatch.setattr(sorteos, "reparte", lambda *a: veces.append(a) or reparte(*a))
    uno, otra_vez = sorteos.azar("datos", tmp_path, "x"), sorteos.azar("datos", tmp_path, "x")
    assert len(veces) == 1 and uno.medidas == otra_vez.medidas
    np.testing.assert_array_equal(uno.valor, otra_vez.valor)
    (tmp_path / "xy-de-otra-pregunta.npz").touch()
    pregunta["panel"] = _panel(3.0)
    nuevo = sorteos.azar("datos", tmp_path, "x")
    assert len(veces) == 2 and not np.array_equal(nuevo.valor, uno.valor)
    assert len([*tmp_path.glob("x-*.npz")]) == 1 and (tmp_path / "xy-de-otra-pregunta.npz").exists()  # lo viejo se fue; lo de otra pregunta, no


@pytest.mark.parametrize("campo", ["resultado", "causa", "peso"])
def test_la_huella_cambia_si_cambia_un_solo_numero(campo):
    p, reparto = _panel(), np.zeros(4)
    x = getattr(p, campo).copy()
    x.flat[7] += 0.001
    assert sorteos.huella(p, reparto) == sorteos.huella(_panel(), reparto) != sorteos.huella(p._replace(**{campo: x}), reparto)


def test_la_huella_cambia_si_cambia_la_historia_o_cuantos_repartos_se_piden(monkeypatch):
    p, antes = _panel(), sorteos.huella(_panel(), np.zeros(4))
    assert sorteos.huella(p, np.ones(4)) != antes
    monkeypatch.setattr(precios, "SORTEOS", 7)
    assert sorteos.huella(p, np.zeros(4)) != antes


def test_solo_las_preguntas_ya_abiertas_leen_2026(monkeypatch):
    """Abrir 2026 para las demás lo decide quien valida: hasta entonces, aunque lleguen datos, siguen en 2025."""
    monkeypatch.setattr(precios, "ultima_semana", lambda d: date(2027, 3, 1))
    assert {k: sorteos.hasta("datos", k) for k in sorteos.PREGUNTAS} == {"alzas": date(2027, 3, 1), "bajas": date(2027, 3, 1),
                                                                        **dict.fromkeys(("toneladas", "precio", "ruta", "cortes"), date(2025, 12, 22))}


def _precios(carpeta, mayor, puesto):
    """``mayor`` y ``puesto``: el último día de cada uno. En otra ciudad hay precios posteriores, que no cuentan."""
    def escribe(nombre, serie, lugar, cuales, ultimo):
        filas = [f"{serie}.{x},{lugar},{d},1,{d}" for k, x in enumerate(cuales) for d in ("2026-11-02", ultimo[bool(k)])]
        with gzip.open(carpeta / nombre, "wt", encoding="utf-8") as f:
            f.write("serie,lugar,fecha,valor,publicado\n" + "\n".join([*filas, f"{serie}.otra,{lugar},2026-01-01,1,2026-01-01", *(f"{serie}.{x},99,2030-01-01,1,2030-01-01" for x in cuales)]) + "\n")
    escribe("siea-precio-lima.csv.gz", "precio-mayor", precios.MAYORISTA, [x for _, x in precios.PAREJAS.values()], mayor)
    escribe("siea-precio-ciudad.csv.gz", "precio-consumidor", precios.LIMA, [x for x, _ in precios.PAREJAS.values()], puesto)


@pytest.mark.parametrize("mayor, puesto, lunes", [
    (("2026-12-26", "2026-12-26"), ("2026-12-25", "2026-12-25"), date(2026, 12, 21)),  # sábado y viernes: la semana está entera
    (("2026-12-26", "2026-12-25"), ("2026-12-25", "2026-12-25"), date(2026, 12, 14)),  # a un alimento le falta el sábado
    (("2026-12-26", "2026-12-26"), ("2026-12-25", "2026-12-23"), date(2026, 12, 14)),  # a otro, el viernes del puesto
    (("2026-12-30", "2026-12-30"), ("2026-12-25", "2026-12-25"), date(2026, 12, 21)),  # ya empezó la siguiente
])
def test_la_ultima_semana_es_la_ultima_que_tienen_entera_los_dos_precios_de_los_cinco(tmp_path, mayor, puesto, lunes):
    _precios(tmp_path, mayor, puesto)
    assert precios.ultima_semana(tmp_path) == lunes
