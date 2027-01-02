"""El segundo modelo de los hogares, contra tablas hechas a mano o con la respuesta puesta adentro."""
import numpy as np
import pandas as pd
import pytest

from enso.cadenas import hogares as h
from enso.cadenas import hogares_regiones as r

REGIONES = sorted(set(r.REGION.values()))
B = {"cebolla": -0.5, "papa": -0.3, "tomate": 0.0}
PASO = {"cebolla": 0.7, "papa": 0.6, "tomate": 0.0}


def _mundo(semilla=1, b=B, moda=0.0, anos=range(2019, 2027)):
    """Precios de ocho años y kilos de tres. Hay cosecha, un mes malo de cada región y, si `moda`, un alimento de moda en 2023."""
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
    t = pd.DataFrame(filas, columns=["alimento", "region", "mes", "x", "y", "v", "n"])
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
