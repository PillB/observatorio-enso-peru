"""Cuánto dura una temporada cara. Verduras inventadas de las que se sabe cuándo suben y cuándo vuelven; nada de aquí mira un precio verdadero."""

import csv
import gzip
import json
import math
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import temporadas_caras as tc  # noqa: E402
from enso.cadenas.inflacion import Ipc  # noqa: E402

LUNES, LARGO = date(2013, 12, 30), 600


def _precio(alza=slice(0, 0), veces=3.0, alimento="a", estacion=0.0):
    """Un sol la semana. Con ``estacion``, cada año se encarece por los mismos meses."""
    v = 1 + estacion * (np.sin(2 * np.pi * np.arange(LARGO) / tc.ANIO) > 0.6)
    v[alza] *= veces
    return tc.Precio(alimento, LUNES, v)


# --- Lo usual y lo caro ------------------------------------------------------------------------------------------------------

def test_lo_usual_es_el_mismo_momento_de_los_anos_de_antes():
    v = np.arange(300.0)
    assert tc.usual(v, 200, 200) == pytest.approx(np.median([148, 96, 43])) and tc.usual(v, 110, 110) == pytest.approx((58 + 6) / 2)
    assert math.isnan(tc.usual(v, 107, 107)), "un solo año con sus nueve semanas no alcanza"


def test_lo_usual_no_mira_la_propia_alza():
    """Un año después, el año anterior es el del alza: se salta, y con uno solo de antes no alcanza."""
    p = _precio(slice(96, 140))
    assert tc.usual(p.semanas, 150, 150) > 1.5 and math.isnan(tc.usual(p.semanas, 150, 96)) and tc.usual(_precio(slice(148, 190)).semanas, 202, 148) == 1.0


@pytest.mark.parametrize(("faltan", "sale"), [(4, 1.0), (5, math.nan)])
def test_lo_usual_pide_cinco_de_nueve_semanas(faltan, sale):
    """De la semana 148, los dos años de antes son las nueve alrededor de la 96 y de la 44."""
    v = np.ones(200)
    v[92:92 + faltan] = np.nan
    assert tc.usual(v, 148, 148) == pytest.approx(sale, nan_ok=True)


def test_empieza_cuando_el_promedio_del_mes_llega_al_doble():
    """Con el precio al triple, dos semanas de cuatro ya son el doble."""
    assert [*tc.comienzos(_precio(slice(300, 340)).semanas)] == [301] and [*tc.comienzos(_precio(slice(300, 301)).semanas)] == []


def test_lo_que_sube_todos_los_anos_no_es_una_temporada_cara():
    assert [*tc.comienzos(_precio(estacion=2.0).semanas)] == []


def test_dos_subidas_seguidas_son_una_y_con_trece_semanas_en_calma_son_dos():
    def dos(calma):
        v = _precio(slice(300, 310)).semanas
        v[310 + calma:320 + calma] = 3.0
        return len([*tc.comienzos(v)])
    assert (dos(10), dos(17)) == (1, 2)


def test_la_que_ya_venia_cara_no_cuenta():
    """Los precios se pierden trece semanas y vuelven al triple: no se sabe cuándo empezó."""
    v = _precio(slice(300, 320)).semanas
    v[285:305] = np.nan
    assert [*tc.comienzos(v)] == []


@pytest.mark.parametrize(("dura", "despues"), [(10, (1, 1, 1)), (20, (3, 1, 1)), (40, (3, 3, 1)), (70, (3, 3, 3))])
def test_dice_como_estaba_tres_meses_seis_y_un_ano_despues(dura, despues):
    (t,) = tc.temporadas(_precio(slice(300, 300 + dura)))
    assert t.despues == pytest.approx(despues) and t.empieza == LUNES + timedelta(days=7 * 301) and t.veces == pytest.approx(2)


def test_lo_usual_de_despues_es_el_de_antes_de_empezar():
    """Lo usual es 1,25: un año a 1 y otro a 1,5. Un año después, 4 son 3,2 veces; con el propio año del alza metido en lo usual serían 2,7."""
    v = np.concatenate([np.full(60, 1.0), np.full(60, 1.5), np.full(80, 4.0)])
    (t,) = tc.temporadas(tc.Precio("a", LUNES, v))
    assert t.despues == pytest.approx((3.2, 3.2, 3.2), abs=0.15) and t.despues[2] == pytest.approx(3.2)


def test_si_no_hay_precio_despues_no_se_sabe():
    (t,) = tc.temporadas(_precio(slice(580, 600)))
    assert all(math.isnan(x) for x in t.despues[1:]) and tc._sabidas([t], 1)[0] == []


# --- Contar ------------------------------------------------------------------------------------------------------------------

def _t(alimento, empieza, *despues):
    return tc.Temporada(alimento, empieza, 2.0, despues)


def test_lo_que_empieza_junto_cuenta_junto():
    """Cuarenta verduras en diez trimestres, y en cada uno todas hacen lo mismo: dicen tanto como diez casos. Si en cada trimestre hay de las dos, también se cuentan diez, por Wilson."""
    ts = [_t(f"v{n}", date(2015 + n // 16, 1 + 3 * (n // 4 % 4), 6)) for n in range(40)]
    iguales, mezcladas = tc.parte(ts, np.arange(40) // 4 % 2 == 0), tc.parte(ts, np.arange(40) % 2 == 0)
    assert iguales["rango"] == [2.0, 8.0] and mezcladas["rango"] == [2.4, 7.6]


def test_el_rango_es_el_mas_ancho_de_los_tres():
    """Dos verduras que siempre hacen lo suyo, en doce trimestres: manda sortear verduras."""
    ts = [_t("ab"[n % 2], date(2018 + n // 4, 1 + 3 * (n % 4), 6)) for n in range(12)]
    assert tc.parte(ts, np.arange(12) % 2 == 0)["rango"] == [0.0, 10.0]


def test_cuenta_las_que_volvieron_y_las_que_siguen_al_doble():
    ts = [_t(f"v{n}", date(2021, 1, 4) + timedelta(days=91 * n), 3, x, math.nan) for n, x in enumerate((0.8, 0.81, 1.25, 1.26, 2.0))]
    a = tc.a_las(ts, 26)
    assert (a["casos"], a["trimestres"], a["volvió"]["de 10"], a["sigue al doble"]["de 10"], a["más barata que siempre"]["de 10"], a["la del medio, en veces"]) == (5, 5, 6.0, 2.0, 2.0, 1.25)


def _mundo():
    """34 verduras con un alza cada una, cada once semanas: las pares duran dos años y las otras, cinco meses. Hay una en 2016, que no toca contar. Una sube solo a 1,9 veces y vuelve."""
    def una(n):
        empieza, dura = 170 + 11 * n, 20 if n % 2 else 104
        return np.where((np.arange(LARGO) >= empieza) & (np.arange(LARGO) < empieza + dura), 3.0, 1.0)
    return [*(tc.Precio(f"v{n}", LUNES, una(n)) for n in range(34)), tc.Precio("antes", LUNES, _precio(slice(140, 244)).semanas), tc.Precio("casi", LUNES, _precio(slice(400, 410), 1.9).semanas)]


def test_encuentra_la_mitad_donde_es_la_mitad():
    r = tc.resume(_mundo(), date(2017, 1, 1), date(2024, 1, 31))
    assert r["temporadas"] == r["verduras"] == 33 and r["a las 26"]["volvió"]["de 10"] == 4.8 and r["a las 26"]["sigue al doble"]["de 10"] == 5.2
    assert r["a las 13"]["volvió"]["de 10"] == 0.0 and r["desde 1,75 veces"] == 5.0 and "sin 2018" in r["sin cada"] and "sin v0" not in r["sin cada"]


def test_las_que_tardan_como_la_papa_van_aparte():
    dos = [_precio(slice(200, 220), alimento="papa"), _precio(slice(400, 500), alimento="culantro")]
    assert tc.resume(dos)["las que tardan como la papa"] == 10.0 and {*tc.LENTAS} < {*tc.OTRAS, *tc.ALIMENTOS}


def test_las_dos_encuestas_van_por_separado():
    """La de antes de 2019 vuelve y la de después no."""
    dos = [_precio(slice(200, 220), alimento="vieja"), _precio(slice(400, 500), alimento="nueva")]
    assert tc.resume(dos)["antes y después de 2019"] == [10.0, 0.0]


def test_sin_cada_deja_fuera_un_ano_o_una_verdura():
    ts = [_t("a", date(2021, 1, 4), 1, 1, 1), _t("a", date(2022, 1, 3), 1, 1, 1), _t("b", date(2022, 1, 3), 1, 3, 1)]
    assert tc.sin_cada(ts) == {"sin 2021": 5.0, "sin 2022": 10.0, "sin a": 0.0}


def test_una_semana_cualquiera_es_de_esos_anos():
    """De las semanas de 2020, a 3 veces lo usual estuvo la mitad: 22, y las tres en que el mes todavía las trae."""
    p = _precio(slice(313, 335))
    assert tc.cualquiera([p], date(2019, 12, 30), date(2020, 12, 20))["volvió"] == pytest.approx(5.0, abs=0.5) and tc.cualquiera([p], date(2018, 1, 1), date(2018, 12, 31)) == {"volvió": 10.0, "más barata que siempre": 0.0}
    assert tc.cualquiera([_precio(slice(313, 335), 0.5)], date(2019, 12, 30), date(2020, 12, 20))["más barata que siempre"] == pytest.approx(4.3, abs=0.5)


# --- Lo que se decide --------------------------------------------------------------------------------------------------------

def _r(cifra=6.0, rango=(4.0, 8.0), casos=40, trimestres=18, sin=6.5, menos=6.0, dos=(6.5, 5.5), lentas=5.0):
    return {"a las 26": {"casos": casos, "trimestres": trimestres, "volvió": {"de 10": cifra, "rango": list(rango)}}, "sin cada": {"sin 2023": sin}, "desde 1,75 veces": menos, "las que tardan como la papa": lentas, "antes y después de 2019": list(dos)}


@pytest.mark.parametrize(("cambia", "falla"), [
    ({}, []), ({"casos": 29}, ["casos"]), ({"trimestres": 11}, ["casos"]), ({"rango": (3.5, 8.1)}, ["rango"]), ({"sin": 7.6}, ["sin cada uno"]), ({"sin": 4.4}, ["sin cada uno"]), ({"sin": 7.5}, []),
    ({"menos": 3.9}, ["desde 1,75 veces"]), ({"menos": 8.1}, ["desde 1,75 veces"]), ({"lentas": 3.9}, ["las que tardan como la papa"]), ({"lentas": 8.1}, ["las que tardan como la papa"]), ({"dos": (8.1, 5.0)}, ["las dos encuestas"]), ({"dos": (7.0, 3.9)}, ["las dos encuestas"])])
def test_con_una_que_falle_no_se_dice(cambia, falla):
    assert tc.fallas(_r(**cambia)) == falla


@pytest.mark.parametrize(("volvieron", "cabe"), [(0, False), (1, False), (2, True), (9, True), (10, True)])
def test_el_examen_cabe_si_el_azar_lo_explica(volvieron, cabe):
    """Con 10 casos y de 4 a 8 de cada 10: volver 1 o ninguna, si lo de siempre fueran 4, pasa 46 veces de mil; y volver las 10, si fueran 8, 107."""
    assert tc.cabe(volvieron, 10, (4.0, 8.0)) is cabe


def test_el_examen_es_de_lo_que_empezo_despues():
    """De julio de 2025 a junio de 2026 empiezan tres: una vuelve, otra no y de la tercera todavía no se sabe. La de mayo de 2025 ya se contó."""
    def una(empieza, acaba, hay=652):
        v = np.where((np.arange(652) >= empieza) & (np.arange(652) < acaba), 3.0, 1.0)
        return tc.Precio(str(empieza), LUNES, np.where(np.arange(652) < hay, v, np.nan))
    precios = [una(592, 600), una(605, 615), una(606, 652), una(620, 652, 640)]
    assert tc.examen(precios, (4.0, 8.0)) == {"temporadas": 2, "volvieron": 1, "cabe": True}
    assert tc.examen(precios[2:3] * 9, (4.0, 8.0)) == {"temporadas": 9, "volvieron": 0, "cabe": False}


def test_el_examen_tambien_falla_por_arriba():
    assert not tc.cabe(10, 10, (1.0, 7.0)) and tc.cabe(9, 10, (1.0, 7.0))


# --- Leer --------------------------------------------------------------------------------------------------------------------

def _escribe(ruta, filas):
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])


SIEA = [f"precio-mayor.{a}" for a in (*tc.OTRAS, *tc.ALIMENTOS)]
MERCADO = [f"emmsa-precio.{a}.{v}" for a, v in tc.VARIEDAD.items()]


def _siete(lunes, vale, series, cuantos=7):
    return [[s, "lima-mayor", lunes + timedelta(days=n), vale, ""] for s in series for n in range(cuantos)]


def _con_precio(p):
    return {p.lunes(t): v for t, v in enumerate(p.semanas.tolist()) if not math.isnan(v)}


def test_una_semana_pide_dos_precios():
    lunes = date(2021, 1, 4)
    sale = tc.por_semana({lunes: 1.0, lunes + timedelta(days=6): 3.0, lunes + timedelta(days=7): 9.0}, lunes, 3)
    assert sale[0] == 2.0 and np.isnan(sale[1:]).all()


def test_lo_cerrado_no_se_lee_y_los_soles_son_los_de_hoy(tmp_path, monkeypatch):
    """En 2021 todo costaba la mitad que en 2022: 5 soles de entonces son 10 de ahora. Lo del mercado de antes queda como estaba."""
    monkeypatch.setattr(tc, "carga", lambda carpeta: Ipc({12 * a + m: 100.0 if a < 2022 else 200.0 for a in range(2018, 2023) for m in range(12)}))
    _escribe(tmp_path / tc.SIEA, [*_siete(date(2021, 1, 4), 5, SIEA), *_siete(date(2022, 7, 4), 8, SIEA, 3), *_siete(date(2022, 7, 7), 90, SIEA)])
    _escribe(tmp_path / tc.MERCADO, _siete(date(2014, 1, 6), 5, MERCADO))
    nueva, vieja = (p for p in tc.lee(tmp_path, date(2022, 7, 6)) if p.alimento == "papa")
    assert _con_precio(nueva) == {date(2021, 1, 4): 10.0, date(2022, 7, 4): 8.0} and len(nueva.semanas) == 184
    assert _con_precio(vieja) == {date(2014, 1, 6): 5.0} and len(vieja.semanas) == 338


def test_las_verduras_son_las_de_las_alzas_y_los_cinco():
    assert len(SIEA) == 36 and len(MERCADO) == 23


def test_antes_de_abrir_solo_dice_cuantas(monkeypatch, capsys):
    monkeypatch.setattr(tc, "lee", lambda carpeta, hasta: _mundo() if hasta == date(2026, 1, 4) else None)
    assert tc.main(["x", "antes"]) == 0
    assert json.loads(capsys.readouterr().out) == {"temporadas": 34, "trimestres": 28, "verduras": 34}
