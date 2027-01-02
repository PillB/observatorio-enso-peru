"""Cuánto menos compran las familias. Todos los datos de aquí son sintéticos."""
import zipfile

import pytest

np = pytest.importorskip("numpy")
pd = pytest.importorskip("pandas")

from enso.cadenas import hogares as h  # noqa: E402
from tools import cadenas_hogares as lector  # noqa: E402


DEPS = [f"{d:02d}" for d in range(1, 13)]


def _panel(b=(-0.6, 0.0), anos=("2022", "2023", "2024"), ruido=0.05, semilla=3):
    """Dos alimentos en doce ciudades. Cada una tiene su temporada, y a veces un bloqueo sube los precios y baja las compras."""
    azar = np.random.default_rng(semilla)
    filas = [(a, d, f"{y}-{m:02d}") for a in ("limon", "papa") for d in DEPS for y in anos for m in range(1, 13)]
    t = pd.DataFrame(filas, columns=["alimento", "dep", "mes"])

    def de(*columnas, tamano=1.0):
        codigo = pd.factorize(t[list(columnas)].agg("".join, axis=1))[0]
        return azar.normal(0, tamano, codigo.max() + 1)[codigo]

    t["_cal"] = t.mes.str[5:]
    temporada, pais, bloqueo = de("alimento", "dep", "_cal"), de("alimento", "mes"), de("dep", "mes", tamano=0.1)
    t["x"] = 0.5 * temporada + 0.5 * pais + bloqueo + azar.normal(0, 0.15, len(t))
    t["y"] = t.alimento.map({"limon": b[0], "papa": b[1]}) * t.x + 2 * temporada + 2 * pais - 3 * bloqueo + azar.normal(0, ruido, len(t))
    return t.drop(columns="_cal").assign(n=60)


def _precio(t):
    return t[["alimento", "dep", "mes", "x"]]


CIERTA = pd.Series({"limon": -0.6, "papa": 0.0})


def test_recupera_cada_respuesta_aunque_temporada_pais_y_bloqueo_enganen():
    # Error de cada una, cerca de 0,05 / (0,15 · √250) = 0,02; el promedio de 20 yerra 0,005 y se pide 0,02.
    varias = [h.rango(h.pendientes(_panel(semilla=s)), len(DEPS)) for s in range(20)]
    assert sum(r.b for r in varias).div(20).to_dict() == pytest.approx(CIERTA.to_dict(), abs=0.02)
    # Con 95 de cada 100, menos de 32 de 40 pasaría mucho menos de 1 de cada 100 veces.
    assert sum(int(CIERTA.between(r.li95, r.ls95).sum()) for r in varias) >= 32


def test_sin_quitar_temporada_o_bloqueo_la_respuesta_engana():
    t = _panel()
    assert np.polyfit(t.x, t.y, 1)[0] > 1  # comprarían más cuando sube
    assert h.pendientes(t, juntos=False).b["papa"] < -0.3  # el bloqueo se haría pasar por respuesta al precio


def test_el_azar_no_encuentra_nada_y_la_verdad_queda_lejos():
    t = _panel()
    azar = h.por_azar(t, _precio(t), h.cambia_departamentos(DEPS, 60), "dep")
    p = h.p_de(h.pendientes(t).t, azar)
    assert abs(np.mean([a.b["limon"] for a in azar])) < 0.1
    assert p["limon"] == pytest.approx(1 / 61) and p["papa"] > 0.05


def test_ningun_departamento_ni_ano_se_queda_con_lo_suyo():
    assert all(a != b for r in h.cambia_departamentos(DEPS, 50) for a, b in r.items())
    # 4 años entre 7, sin que ninguno caiga en sí mismo: 840 - 4·120 + 6·20 - 4·4 + 1 = 465
    siete = [str(a) for a in range(2019, 2026)]
    assert len(h.cambia_anos(["2019", "2022", "2023", "2024"], siete)) == 465


def test_el_precio_de_otro_ano_llega_con_su_mes_y_su_departamento():
    t = pd.DataFrame({"alimento": "papa", "dep": ["01", "02"], "mes": ["2022-03", "2022-04"], "x": [9.0, 9.0], "y": 0.0, "n": 50})
    precio = pd.DataFrame({"alimento": "papa", "dep": ["01", "02", "01"], "mes": ["2020-03", "2020-04", "2020-04"], "x": [1.0, 2.0, 3.0]})
    assert h._con_otro_precio(t, precio, {}, {"2022": "2020"}).x.tolist() == [1.0, 2.0]


def _examen(sigue, semilla, de=("2022", "2023", "2024")):
    """Un cuarto año en que las familias siguen respondiendo igual, o dejan de responder a lo que el precio se aparta de lo usual."""
    t = _panel(b=(-0.6, -0.6), semilla=semilla, anos=(*de, "2025"))
    es_nuevo = t.mes >= "2025"
    usual = t.x.where(~es_nuevo).groupby([t.alimento, t.dep, t.mes.str[5:]]).transform("mean")
    t["y"] += np.where(es_nuevo & (not sigue), 0.6 * (t.x - usual), 0)
    antes, nuevo = t[~es_nuevo], t[es_nuevo]
    r = h.examen(antes, nuevo, h.pendientes(antes))
    return [h.veredicto(r.li95[a], r.ls95[a]) for a in r.index]


def test_el_examen_pasa_lo_que_se_repite_y_tumba_lo_que_desaparece():
    repite = [v for s in range(10) for v in _examen(True, s)]
    desaparece = [v for s in range(10) for v in _examen(False, s)]
    assert repite.count("pasa") >= 16 and desaparece.count("falla") == 20


def test_una_respuesta_cierta_no_falla_el_examen_mas_de_lo_prometido():
    # Con dos años de antes, `b` yerra tanto como el año nuevo. Se promete 5 de 100; sin contar ese error salen unas 16.
    dice = [v for s in range(50) for v in _examen(True, s, de=("2023", "2024"))]
    assert dice.count("falla") <= 10


@pytest.mark.parametrize("rango,dice", [((0.1, 1.0), "pasa"), ((0.0, 1.2), "no dice nada"), ((-0.3, 0.99), "falla"), ((1.01, 2.0), "falla")])
def test_las_tres_respuestas_del_examen_en_su_borde(rango, dice):
    assert h.veredicto(*rango) == dice


def test_quien_no_compro_cuenta_como_cero_y_pesan_las_personas():
    f = pd.DataFrame({"dep": "20", "mes": "2024-01", "factor": [100, 300, *[0] * 28], "personas": [4, 2, *[1] * 28],
                      "papa": [200.0, np.nan, *[0.0] * 28]})
    # 100 hogares con 200 kilos = 20 000 kilos, entre 100·4 + 300·2 = 1000 personas
    assert h.celdas(f, "papa").kilos.tolist() == [20.0]


def test_una_celda_con_pocos_hogares_no_sale():
    f = pd.DataFrame({"dep": "20", "mes": "2024-01", "factor": 1, "personas": 1, "papa": 1.0}, index=range(29))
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
    assert h.holm(pd.Series({"a": 0.03, "b": 0.01, "c": 0.02})).to_dict() == pytest.approx({"a": 0.04, "b": 0.03, "c": 0.04})


def _enaho(carpeta, quita=(), sin_codigo="", estrato=7):
    """Dos hogares inventados, con la forma de los módulos 07 y 34 de 2019 (sin SG27)."""
    clave = {"conglome": ["1", "2"], "vivienda": ["1", "1"], "hogar": ["11", "11"]}
    dinero = dict.fromkeys([c.lower() for c in [*lector.EN_CASA, *lector.AFUERA] if c != "SG27"], 0.0)
    s = pd.DataFrame({**clave, "mes": ["01", "12"], "ubigeo": ["200101", "150101"], "dominio": [1, 8], "estrato": [estrato, 6], "mieperho": [4, 1], "factor07": [10.0, 20.0],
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


@pytest.mark.parametrize("estrato,ciudad", [(5, True), (6, False)])
def test_ciudad_es_estrato_5_o_menos_y_toda_lima_metropolitana(tmp_path, estrato, ciudad):
    _enaho(tmp_path, estrato=estrato)
    assert lector.lee(tmp_path, 2019).set_index("dep").urbano.to_dict() == {"20": ciudad, "15": True}


def test_una_columna_que_desaparece_detiene_la_lectura(tmp_path):
    _enaho(tmp_path, quita=["g05hd"])
    with pytest.raises(ValueError, match="G05HD"):
        lector.lee(tmp_path, 2019)


def test_un_codigo_de_alimento_que_cambia_no_pasa_por_cero_kilos(tmp_path):
    _enaho(tmp_path, sin_codigo="3800")
    with pytest.raises(ValueError, match="limon"):
        lector.lee(tmp_path, 2019)
