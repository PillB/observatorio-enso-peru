"""Cuánto menos compran las familias. Todos los datos de aquí son sintéticos."""
import zipfile

import numpy as np
import pandas as pd
import pytest

from enso.cadenas import hogares as h
from tools import cadenas_hogares as lector


def _panel(b=-0.6, deps=20, meses=36, ruido=0.05, semilla=3):
    azar = np.random.default_rng(semilla)
    filas = [(f"{d:02d}", f"2023-{m:02d}", d, m) for d in range(deps) for m in range(meses)]
    t = pd.DataFrame(filas, columns=["dep", "mes", "d", "m"])
    de_dep, de_mes = azar.normal(0, 1, deps), azar.normal(0, 1, meses)
    # El precio sigue al departamento y al mes: sin quitarlos, la pendiente sale otra.
    t["x"] = 0.5 * de_dep[t.d] + 0.5 * de_mes[t.m] + azar.normal(0, 0.15, len(t))
    t["y"] = b * t.x + 2 * de_dep[t.d] + 2 * de_mes[t.m] + azar.normal(0, ruido, len(t))
    return t.assign(n=100)


def test_recupera_la_respuesta_aunque_departamento_y_mes_empujen_al_reves():
    # Error de cada una: 0,05 / (0,15 · √665) = 0,013. El promedio de 20 yerra 0,003; se pide 0,012.
    varias = [h.mide(_panel(semilla=s), np.zeros(1)) for s in range(20)]
    assert np.mean([m.b for m in varias]) == pytest.approx(-0.6, abs=0.012)
    # Con 95 de cada 100, menos de 16 de 20 pasaría 0,3 de cada 100 veces.
    assert sum(m.li95 < -0.6 < m.ls95 for m in varias) >= 16
    t = _panel()
    assert np.polyfit(t.x, t.y, 1)[0] > 0  # sin quitar departamento y mes saldría al revés


def test_con_los_precios_de_otro_departamento_no_queda_nada():
    t = _panel()
    azar = h.por_azar(t, 60)
    assert abs(azar.mean()) < 0.1
    m = h.mide(t, azar)
    assert m.p == pytest.approx(1 / 61) and m.ls95 < 0


def test_sin_respuesta_no_la_inventa():
    falsas = 0
    for s in range(20):
        t = _panel(b=0.0, deps=12, meses=18, semilla=s)
        falsas += h.mide(t, h.por_azar(t, 39)).p <= 0.05
    assert falsas <= 4  # 20 a 5 %: cinco o más pasaría 0,3 de cada 100 veces


def test_quien_no_compro_cuenta_como_cero_y_pesan_las_personas():
    f = pd.DataFrame({"dep": "20", "mes": "2024-01", "factor": [100, 300, *[0] * 8], "personas": [4, 2, *[1] * 8],
                      "papa": [200.0, np.nan, *[0.0] * 8]})
    # 100 hogares con 200 kilos = 20 000 kilos, entre 100·4 + 300·2 = 1000 personas
    assert h.celdas(f, "papa").kilos.tolist() == [20.0]


def test_una_celda_con_pocos_hogares_no_sale():
    f = pd.DataFrame({"dep": "20", "mes": "2024-01", "factor": 1, "personas": 1, "papa": 1.0}, index=range(9))
    assert h.celdas(f, "papa").empty


def test_sin_precio_la_celda_sale_y_un_precio_doble_se_rechaza():
    c = pd.DataFrame({"dep": ["01", "02"], "mes": "2024-01", "kilos": [1.0, 2.0], "n": 50})
    p = pd.DataFrame({"dep": ["01"], "mes": "2024-01", "precio": [3.0]})
    assert h.con_precio(c, p).dep.tolist() == ["01"]
    with pytest.raises(pd.errors.MergeError):
        h.con_precio(c, pd.concat([p, p]))


@pytest.mark.parametrize("ano", [2025, 2026])
def test_el_examen_no_se_abre_por_descuido(ano):
    with pytest.raises(h.ExamenCerrado):
        h.exige_abierto(ano)
    h.exige_abierto(ano, validacion=True)
    h.exige_abierto(2024)


def test_los_quintos_tienen_igual_numero_de_personas_y_el_1_es_el_mas_pobre():
    f = pd.DataFrame({"gasto": [500.0, 100.0, 400.0, 200.0, 300.0], "personas": 1, "factor": 10})
    assert h.quintos(f).tolist() == [5, 1, 4, 2, 3]
    # Por persona y no por hogar: 900 entre nueve es menos que 500 entre uno.
    g = pd.DataFrame({"gasto": [500.0, 900.0], "personas": [1, 9], "factor": [9, 1]})
    assert h.quintos(g, 2).tolist() == [2, 1]


def test_la_perdida_es_la_decima_parte_de_lo_que_pagan_por_comida():
    f = pd.DataFrame({"gasto": [100.0, 1000.0], "personas": 1, "factor": [3, 3], "comida": [60.0, 200.0], "pagado": [80.0, 1000.0]})
    p = h.perdida(f)
    assert p.soles_hogar.tolist() == [6.0, 20.0]
    assert p.de_cada_100.tolist() == [7.5, 2.0]
    assert p.total.sum() == pytest.approx(78.0)  # 3·6 + 3·20


def test_holm_contra_la_cuenta_a_mano():
    # 0,01·3 = 0,03; 0,02·2 = 0,04; 0,03·1 sube a 0,04 porque no puede bajar del anterior
    assert h.holm({"a": 0.03, "b": 0.01, "c": 0.02}) == pytest.approx({"b": 0.03, "c": 0.04, "a": 0.04})


def _enaho(carpeta, quita=(), sin_codigo=""):
    """Dos hogares inventados, con la forma de los módulos 07 y 34 de 2019 (sin SG27)."""
    clave = {"conglome": ["1", "2"], "vivienda": ["1", "1"], "hogar": ["11", "11"]}
    dinero = dict.fromkeys([c.lower() for c in [*lector.EN_CASA, *lector.AFUERA] if c != "SG27"], 0.0)
    s = pd.DataFrame({**clave, "mes": ["01", "12"], "ubigeo": ["200101", "150101"], "mieperho": [4, 1], "factor07": [10.0, 20.0],
                      "gashog1d": [900.0, 800.0], "gashog2d": [1000.0, 900.0], **dinero})
    s["gru11hd"], s["g05hd"] = [300.0, 200.0], [50.0, 0.0]
    a = pd.DataFrame([("1", "0500", 0, 90.0, 120.0), ("1", "0501", 110915, 90.0, 120.0), ("1", "4900", 0, 5.0, 30.0),
                      *[("1", c, 0, 1.0, 1.0) for c in {**h.ALIMENTOS, **h.SIN_ALCANCE}.values() if c not in ("0500", sin_codigo)]],
                     columns=["conglome", "p601a", "produc61", "i601b2", "i601c"]).assign(vivienda="1", hogar="11")
    for modulo, nombre, t in (("34", "sumaria-2019.dta", s), ("07", "enaho01-2019-601.dta", a)):
        t.drop(columns=list(quita), errors="ignore").to_stata(carpeta / nombre, write_index=False)
        with zipfile.ZipFile(carpeta / f"687-Modulo{modulo}.zip", "w") as z:
            z.write(carpeta / nombre, f"687-Modulo{modulo}/{nombre}")


def test_lee_cada_alimento_una_sola_vez_y_sin_la_comida_de_mascotas(tmp_path):
    _enaho(tmp_path)
    f = lector.lee(tmp_path, 2019).set_index("dep")
    assert f.papa["20"] == 90.0  # el grupo y su variedad dicen lo mismo: sumarlos daría 180
    assert f.comida["20"] == 320.0  # 300 en casa + 50 fuera - 30 de mascotas
    assert np.isnan(f.papa["15"]) and f.comida["15"] == 200.0
    assert f.mes.tolist() == ["2019-01", "2019-12"]


def test_una_columna_que_desaparece_detiene_la_lectura(tmp_path):
    _enaho(tmp_path, quita=["g05hd"])
    with pytest.raises(ValueError, match="G05HD"):
        lector.lee(tmp_path, 2019)


def test_un_codigo_de_alimento_que_cambia_no_pasa_por_cero_kilos(tmp_path):
    _enaho(tmp_path, sin_codigo="3800")
    with pytest.raises(ValueError, match="limon"):
        lector.lee(tmp_path, 2019)
