"""El segundo modelo de los hogares, contra tablas hechas a mano o con la respuesta puesta adentro."""
import pytest

np = pytest.importorskip("numpy")
pd = pytest.importorskip("pandas")

from enso.cadenas import hogares as h  # noqa: E402
from enso.cadenas import hogares_regiones as r  # noqa: E402
from tools import cadenas_hogares as lector  # noqa: E402

REGIONES = sorted(set(r.REGION.values()))
B = {"cebolla": -0.5, "papa": -0.3, "tomate": 0.0}
PASO = {"cebolla": 0.7, "papa": 0.6, "tomate": 0.0}


def _entero(semilla=1, moda=0.0, b=B, anos=range(2019, 2027)):
    """Ocho años. Hay cosecha, un mes malo de cada región y, si `moda`, un alimento de moda en 2023."""
    azar, filas = np.random.default_rng(semilla), []
    meses = [f"{a}-{m:02d}" for a in anos for m in range(1, 13)]
    malo = {(z, m): azar.normal(0, 0.3) for z in REGIONES for m in meses}
    for a in b:
        pais, cosecha = np.repeat(azar.normal(0, 0.2, len(meses) // 3), 3), azar.normal(0, 0.3, 12)
        for z in REGIONES:
            for i, m in enumerate(meses):
                x = pais[i] + cosecha[i % 12] + azar.normal(0, 0.05) + (moda if (a, m[:4]) == ("papa", "2023") else 0)
                sube = 5 * moda if (a, m[:4]) == ("papa", "2023") else 0
                y = b[a] * x + sube - 2 * cosecha[i % 12] + malo[z, m] + azar.normal(0, 0.02)
                filas.append((a, z, m, x, y, PASO[a] * x + malo[z, m] + azar.normal(0, 0.02), 100 + 50 * (z == "Lima")))
    return pd.DataFrame(filas, columns=["alimento", "region", "mes", "x", "y", "v", "n"])


def _mundo(semilla=1, moda=0.0):
    """Precios de ocho años y kilos de tres."""
    t = _entero(semilla, moda)
    return t[t["mes"].str[:4].isin(r.ANOS)].reset_index(drop=True), t[["alimento", "region", "mes", "x"]]


def test_recupera_la_respuesta_y_el_paso_aunque_cosecha_y_mes_malo_enganen():
    t, _ = _mundo()
    b, cov, alimentos, g = r.ajusta(t, ("y", "v"))
    assert alimentos == sorted(B) and g == 12
    assert b == pytest.approx([*B.values(), *PASO.values()], abs=0.04)
    assert cov.shape == (6, 6)


def test_solo_queda_el_alimento_cuyo_precio_de_mercado_se_paga():
    s = r.pasos(_mundo()[0])
    assert s["queda"].to_dict() == {"cebolla": True, "papa": True, "tomate": False}


def test_el_promedio_no_cuenta_al_que_no_queda():
    b, ee = r.promedio(_mundo()[0], ["cebolla", "papa"])
    assert b == pytest.approx(-0.4, abs=0.03) and 0 < ee < 0.05


def test_la_moda_de_un_ano_engana_y_mirar_dentro_del_ano_lo_arregla():
    t, _ = _mundo(moda=0.4)
    assert r.promedio(t, ["papa"])[0] > 0.3
    assert r.promedio(t, ["papa"], por_ano=True)[0] == pytest.approx(-0.3, abs=0.08)


def test_los_meses_van_de_tres_en_tres_y_no_cruzan_de_ano():
    b = r.bloques(pd.Series(["2022-01", "2022-03", "2022-04", "2022-12", "2023-01"]))
    assert b[0] == b[1] and b[2] == b[0] + 1 and b[4] == b[3] + 1


def test_el_error_es_mayor_si_los_meses_seguidos_se_parecen():
    """Un golpe que dura el trimestre y toma al país entero es un solo caso: el error debe crecer casi raíz de tres."""
    t, _ = _mundo()
    azar = np.random.default_rng(4)
    llave = t["alimento"] + r.bloques(t["mes"]).astype(str)
    junto = llave.map({k: azar.normal(0, 0.2) for k in llave.unique()})
    suelto = (t["alimento"] + t["mes"]).map({k: azar.normal(0, 0.2) for k in (t["alimento"] + t["mes"]).unique()})
    ee = [np.sqrt(np.diag(r.ajusta(t.assign(y=t["y"] + s))[1])).mean() for s in (junto, suelto)]
    assert ee[0] > 1.3 * ee[1]


def test_el_error_dice_cuanto_baila_de_verdad_la_respuesta():
    """En 40 mundos, lo que baila `b` tiene que parecerse al error que se anuncia."""
    t, _ = _mundo()
    llave = t["alimento"] + r.bloques(t["mes"]).astype(str)
    azar, sale = np.random.default_rng(8), []
    for _ in range(40):
        golpe = llave.map({k: azar.normal(0, 0.2) for k in llave.unique()})
        sale.append(r.promedio(t.assign(y=t["y"] + golpe), ["cebolla", "papa"]))
    b, ee = np.array(sale).T
    assert 0.7 < b.std(ddof=1) / ee.mean() < 1.6


def test_el_rango_dividido_acaba_donde_la_cuenta_queda_en_su_error():
    b, paso, vb, vp, c, k = -0.3, 0.6, 0.01, 0.004, 0.001, 2.2
    li, ls = r.rango_dividido(b, paso, vb, vp, c, k)
    assert li < b / paso < ls
    for v in (li, ls):
        assert abs(b - v * paso) == pytest.approx(k * np.sqrt(vb - 2 * v * c + v * v * vp))


def test_con_un_paso_debil_el_rango_no_tiene_limites():
    assert r.rango_dividido(-0.3, 0.1, 0.01, 0.004, 0, 2.2) == (-np.inf, np.inf)


def test_dividir_da_la_respuesta_a_lo_que_se_paga():
    s = r.tamanos(_mundo()[0], ["cebolla", "papa"])
    assert s.loc["cebolla", "dividido"] == pytest.approx(-0.5 / 0.7, abs=0.06)
    assert (s["div_li"] < s["dividido"]).all() and (s["dividido"] < s["div_ls"]).all()


def test_el_precio_de_la_region_pesa_personas_y_su_nivel_no_mira_2025():
    p = pd.DataFrame([("papa", "20", "2024-01", 1.0), ("papa", "20", "2024-02", 3.0), ("papa", "24", "2024-01", 5.0), ("papa", "24", "2024-02", 5.0),
                      ("papa", "20", "2025-01", 9.0), ("papa", "99", "2024-01", 7.0)], columns=["alimento", "dep", "mes", "x"])
    s = r.precio_region(p, pd.Series({"20": 3, "24": 1, "99": 1})).set_index("mes")["x"]
    assert s.to_dict() == {"2024-01": -0.75, "2024-02": 0.75, "2025-01": 7.0}


def test_la_tabla_cuenta_kilos_y_lo_pagado_por_kilo():
    n = h.MINIMO_HOGARES
    f = pd.DataFrame({"dep": "20", "mes": ["2022-01"] * n + ["2022-02"] * n, "factor": 1.0, "personas": 2,
                      "papa": [4.0] * n + [2.0] * n, "soles_papa": [4.0] * n + [4.0] * n})
    x = pd.DataFrame({"alimento": "papa", "region": "costa norte", "mes": ["2022-01", "2022-02"], "x": [0.1, 0.2]})
    t = r.tabla(f, x, ("papa",)).sort_values("mes")
    assert np.exp(t["y"]).tolist() == pytest.approx([2, 1])
    assert t["v"].tolist() == pytest.approx([-np.log(2) / 2, np.log(2) / 2])
    assert t["n"].tolist() == [n, n] and t["x"].tolist() == [0.1, 0.2]


def test_cada_departamento_tiene_una_region_y_son_seis():
    assert len(r.REGION) == 25 and len(REGIONES) == 6


def test_los_precios_de_otros_anos_no_ven_nada_y_los_suyos_si():
    t, precio = _mundo()
    mapas = h.cambia_anos(list(r.ANOS), [str(a) for a in range(2019, 2027)])
    assert len(mapas) == 227
    sale = r.azar(t, precio, ["cebolla", "papa"], mapas[::6])
    b, ee = r.promedio(t, ["cebolla", "papa"])
    assert abs(b / ee) > sale["t"].max() and abs(sale["b"].mean()) < 0.1
    assert (sale["mayor"] > 0).all()


def test_el_mapa_lleva_el_precio_del_mismo_mes_y_region():
    t, precio = _mundo()
    u = r.con_otros_anos(t, precio, {"2022": "2019", "2023": "2020", "2024": "2026"})
    fila = u[(u["alimento"] == "papa") & (u["region"] == "Lima") & (u["mes"] == "2024-05")]["x"].item()
    assert fila == precio[(precio["alimento"] == "papa") & (precio["region"] == "Lima") & (precio["mes"] == "2026-05")]["x"].item()


def test_los_casos_se_cuentan_por_su_peso():
    """Un precio que solo se mueve en 2023 no puede tener muchos casos ni repartirse entre años."""
    t, _ = _mundo()
    solo = t.assign(x=np.where((t["alimento"] == "papa") & (t["mes"] == "2023-05"), 1.0, 0.0) + t["x"] * 1e-6)
    c, d = r.casos(solo).loc["papa"], r.casos(t).loc["papa"]
    assert c["ano_mayor"] > 0.6 > d["ano_mayor"] and c["region_ano"] < d["region_ano"] <= 18


def test_los_meses_seguidos_de_un_lado_son_una_racha():
    assert r.rachas(pd.Series([0, 3, 3, 0, 0, -3, 3, 0, 0, 0, 0, 0])) == 3


def _examen(nuevo_b, semilla=1):
    """Tres años con una respuesta y dos nuevos, 2025 y 2026, con la que se diga."""
    t = _entero(semilla)
    nuevo = t[t["mes"] >= "2025"].reset_index(drop=True)
    cambia = nuevo["alimento"].map(nuevo_b) - nuevo["alimento"].map(B)
    return t[t["mes"].str[:4].isin(r.ANOS)].reset_index(drop=True), nuevo.assign(y=nuevo["y"] + cambia * nuevo["x"])


def test_el_examen_pasa_lo_que_sigue_y_tumba_lo_que_desaparece_o_se_voltea():
    s = r.examen(*_examen(B))
    assert s["bloques"] == 8 and s["dice"] == "pasa"
    assert r.examen(*_examen(dict.fromkeys(B, 0.0)))["dice"] == "falla"
    assert r.examen(*_examen({a: -b for a, b in B.items()}))["pendiente"] < 0


def test_la_prediccion_sale_de_los_precios_y_no_necesita_kilos():
    """Papa 30 % más cara y los otros dos igual: su precio relativo sube dos tercios de eso, y los kilos lo siguen."""
    viejo, _ = _mundo()
    nuevo = viejo[viejo["mes"].str[:4] == "2024"].drop(columns=["y", "v"])
    usual = viejo.assign(c=viejo["mes"].str[5:]).groupby(["alimento", "region", "c"])["x"].mean()
    x = [usual[a, z, m[5:]] + 0.3 * (a == "papa") for a, z, m in zip(nuevo["alimento"], nuevo["region"], nuevo["mes"])]
    s = r.prediccion(viejo, nuevo.assign(x=x).reset_index(drop=True)).loc[("papa", "2024")]
    assert s["precio"] == pytest.approx(0.2) and s["kilos"] == pytest.approx(-0.3 * 0.2, abs=0.01)
    assert s["li95"] < s["kilos"] < s["ls95"]


def test_el_examen_carga_con_el_error_de_lo_calculado_antes(monkeypatch):
    """Kilos nuevos casi sin ruido y viejos con mucho: lo que baila la pendiente viene de antes, y el rango lo dice."""
    viejo, nuevo = _examen(B)
    normal = r.examen(viejo, nuevo)
    monkeypatch.setattr(r, "AGRANDA", 1.0)
    angosto = r.examen(viejo, nuevo)
    assert normal["ls95"] - normal["li95"] > 1.02 * (angosto["ls95"] - angosto["li95"])
    llave = viejo["alimento"] + r.bloques(viejo["mes"]).astype(str)
    azar, sale = np.random.default_rng(5), []
    for _ in range(40):
        golpe = llave.map({k: azar.normal(0, 0.15) for k in llave.unique()})
        # El golpe va solo en lo que enseña la pendiente: el nivel usual de cada mes se deja como estaba.
        golpe -= golpe.groupby([viejo["alimento"], viejo["region"], viejo["mes"].str[5:]]).transform("mean")
        sale.append(r.examen(viejo.assign(y=viejo["y"] + golpe), nuevo))
    s = pd.DataFrame(sale)
    from scipy.stats import t as student
    ee = (s["ls95"] - s["li95"]).astype(float) / 2 / student.ppf(0.975, 7)
    assert 0.6 < s["pendiente"].astype(float).std() / ee.mean() < 1.6


def _hogares(monkeypatch, abiertos):
    """Un lector de mentira: 40 hogares por departamento y mes, y anota qué años se pidieron."""
    def lee(crudo, ano, validacion=False):
        h.exige_abierto(ano, validacion)
        abiertos.append(ano)
        azar, filas = np.random.default_rng(ano), []
        for z, d in enumerate(("15", "20", "04")):
            for m in range(1, 13):
                f = pd.DataFrame({"dep": d, "mes": f"{ano}-{m:02d}", "ano": ano, "factor": 1.0 + 9 * (ano == 2025), "personas": 3, "urbano": True}, index=range(40))
                filas.append(f.assign(**{k: azar.uniform(5, 15, 40) for a in h.ALIMENTOS for k in (a, f"soles_{a}")}))
        return pd.concat(filas)
    monkeypatch.setattr(lector, "lee", lee)
    azar = np.random.default_rng(0)
    monkeypatch.setattr(lector, "precios", lambda csv, a: pd.DataFrame(
        [(d, f"{y}-{m:02d}", azar.uniform(1, 3)) for d in ("15", "20", "04") for y in range(2019, 2026) for m in range(1, 13)], columns=["dep", "mes", "precio"]))


def test_el_examen_no_corre_sin_validacion_y_la_prediccion_no_abre_2025(monkeypatch, capsys):
    abiertos: list[int] = []
    _hogares(monkeypatch, abiertos)
    base = ["--crudo", "x", "--precios", "y"]
    with pytest.raises(h.ExamenCerrado):
        lector.main(["examen", *base])
    abiertos.clear()
    lector.main(["prediccion", *base])
    assert abiertos == [2022, 2023, 2024] and "2025" in capsys.readouterr().out
    lector.main(["examen", *base, "--validacion"])
    assert abiertos[-1] == 2025 and "pendiente" in capsys.readouterr().out


def test_el_rango_de_los_mapas_tiene_la_respuesta_y_acaba_donde_la_prueba_rechaza():
    t, precio = _mundo()
    mapas, quedan = h.cambia_anos(list(r.ANOS), [str(a) for a in range(2019, 2027)])[::4], ["cebolla", "papa"]
    li, ls = r.rango_por_mapas(t, precio, quedan, mapas)
    assert li < -0.4 < ls < 0 and ls - li < 0.5
    for valor, entra in ((ls, True), (ls + 0.01, False), (li, True), (li - 0.01, False)):
        u = t.assign(y=t["y"] - valor * t["x"])
        b, ee = r.promedio(u, quedan)
        assert (r._p(b / ee, r.azar(u, precio, quedan, mapas)["t"]) > 0.05) is entra
    dli, dls = r.rango_por_mapas(t, precio, quedan, mapas, "v")
    assert dli < -0.4 / 0.65 < dls < 0


def test_un_pasa_que_cambia_de_signo_sin_un_alimento_no_dice_nada(monkeypatch):
    def finge(signo):
        return lambda a, n, sin="", sin_nivel=False: pd.Series({"pendiente": signo if sin == "huevos" else 1.0, "li95": 0.5, "ls95": 1.5, "bloques": 4, "dice": "pasa"})
    monkeypatch.setattr(r, "examen", finge(-0.1))
    assert r.examen_final(None, None)[1] == "no dice nada"
    monkeypatch.setattr(r, "examen", finge(0.8))
    assert r.examen_final(None, None)[1] == "pasa"


def test_las_guardas_del_examen_quitan_lo_que_dicen():
    """Papa con un gusto nuevo todo 2025: sin el promedio del año, o sin la papa, la pendiente vuelve cerca de 1."""
    viejo, nuevo = _examen(B)
    nuevo = nuevo[nuevo["mes"] < "2026"].reset_index(drop=True)
    gusto = nuevo.assign(y=nuevo["y"] + 0.5 * (nuevo["alimento"] == "papa"))
    lejos = abs(r.examen(viejo, gusto)["pendiente"] - 1)
    assert abs(r.examen(viejo, gusto, sin_nivel=True)["pendiente"] - 1) < 0.15 < lejos
    assert abs(r.examen(viejo, gusto, sin="papa")["pendiente"] - 1) < 0.3 < lejos
