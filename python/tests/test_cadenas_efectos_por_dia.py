"""Los cierres por día: qué es un caso, contra qué se compara y cuándo pasa. Con provincias, vías y toneladas inventadas."""

from __future__ import annotations

import gzip
import json
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos_por_dia as dia  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, semana_de  # noqa: E402

DIAS, CIERRE = 140, 100


def _parejo(provincias=3):
    """Cada provincia manda siempre lo mismo ese día de la semana: 10 el lunes, 20 el martes…, por 1, 2 y 3."""
    return np.outer(10.0 * (1 + np.arange(DIAS) % 7), 1 + np.arange(provincias))


def _cierres(*cuales, provincias=3):
    m = np.zeros((DIAS, provincias), bool)
    for d, o in cuales:
        m[d, o] = True
    return m


def test_lo_usual_es_el_mismo_dia_de_la_semana_de_dos_a_nueve_semanas_antes():
    t = np.arange(DIAS, dtype=float)[:, None]
    x = dia.usual(t)[:, 0]
    assert np.isnan(x[:63]).all()
    assert x[63] == np.mean([0, 7, 14, 21, 28, 35, 42, 49])
    assert x[100] == np.mean([100 - 7 * k for k in range(2, 10)])


def test_un_caso_pide_catorce_dias_limpios():
    m = _cierres((10, 0), (24, 0), (30, 0), (45, 0), (10, 1))
    d, o = np.nonzero(dia.empiezan(m))
    assert list(zip(d.tolist(), o.tolist())) == [(10, 0), (10, 1), (45, 0)]
    assert np.nonzero(dia.empiezan(_cierres((10, 0), (25, 0))))[0].tolist() == [10, 25]


def test_devuelve_lo_que_falta_y_lo_que_llega_despues():
    t = _parejo()
    t[CIERRE + 1:CIERRE + 4, 1] *= 0.5
    t[CIERRE + 4:CIERRE + 14, 1] *= 1.2
    t[CIERRE, 1] = 0
    c = dia.mira(t, _cierres((CIERRE, 1)))
    x = dia.cifras(c)
    assert (c.dia.tolist(), c.origen.tolist()) == ([CIERRE], [1])
    assert x["dias1a3"] == pytest.approx(-0.5)
    assert x["antes"] == pytest.approx(0)
    assert x["dias4a13"] == pytest.approx(0.2)
    suele = np.array([20.0 * (1 + d % 7) for d in range(CIERRE, CIERRE + 14)])
    assert x["los14"] == pytest.approx(14 * (t[CIERRE:CIERRE + 14, 1].sum() - suele.sum()) / suele.sum())


def test_lo_que_ya_faltaba_antes_se_ve_aparte():
    t = _parejo()
    t[CIERRE - 7:CIERRE, 1] *= 0.7
    x = dia.cifras(dia.mira(t, _cierres((CIERRE, 1))))
    assert x["antes"] == pytest.approx(-0.3)
    assert x["dias1a3"] == pytest.approx(0)


def test_un_feriado_de_todo_el_pais_no_cuenta_como_cierre():
    t = _parejo()
    t[CIERRE + 2] *= 0.3
    assert dia.cifras(dia.mira(t, _cierres((CIERRE, 1))))["dias1a3"] == pytest.approx(0)
    assert dia.cifras(dia.mira(t, _cierres((CIERRE, 1)), solo=True))["dias1a3"] < -0.2


def test_las_provincias_cerradas_no_sirven_para_saber_como_les_fue_a_las_demas():
    t = _parejo()
    t[CIERRE + 1:CIERRE + 4, :2] *= 0.5
    assert dia.cifras(dia.mira(t, _cierres((CIERRE, 0), (CIERRE, 1))))["dias1a3"] == pytest.approx(-0.5)


def test_si_las_otras_mandan_mas_la_falta_se_ve_mas_grande_y_sin_mirarlas_no():
    t = _parejo()
    t[CIERRE + 1:CIERRE + 4, 1] *= 0.5
    t[CIERRE + 1:CIERRE + 4, [0, 2]] *= 1.25
    m = _cierres((CIERRE, 1))
    assert dia.cifras(dia.mira(t, m))["dias1a3"] == pytest.approx(0.5 / 1.25 - 1)
    assert dia.cifras(dia.mira(t, m, solo=True))["dias1a3"] == pytest.approx(-0.5)


def test_los_casos_pesan_por_lo_que_suelen_mandar():
    t = _parejo()
    t[CIERRE + 1:CIERRE + 4, 0] = 0
    x = dia.cifras(dia.mira(t, _cierres((CIERRE, 0), (CIERRE, 2))))
    assert x["dias1a3"] == pytest.approx(-1 / 4)


def test_se_puede_dejar_casos_fuera():
    m = _cierres((CIERRE, 0), (CIERRE + 3, 2))
    assert dia.mira(_parejo(), m, _cierres((CIERRE, 0))).origen.tolist() == [2]


def test_un_caso_necesita_su_historia_y_sus_trece_dias():
    m = _cierres((69, 0), (70, 1), (DIAS - 14, 0), (DIAS - 13, 2))
    assert dia.mira(_parejo(), m).dia.tolist() == [70, DIAS - 14]


def test_los_episodios_se_separan_por_mas_de_cuatro_semanas():
    vacio = np.zeros((4, 21))
    assert dia.episodios(dia.Casos(vacio, vacio, np.array([129, 70, 98, 127]), np.zeros(4, int))).tolist() == [1, 0, 0, 1]


def test_el_lunes_cae_en_lunes():
    assert dia.en_dias(np.array([3, 0])).tolist() == [21, 22, 23, 24, 25, 26, 27, 0, 1, 2, 3, 4, 5, 6]


# --- El juicio ---

PASA = {"dias1a3": -0.2, "antes": -0.05, "dias4a13": 0.0, "los14": -0.5}
SUPERA = {"dias1a3": 0.99, "antes": 0.3, "dias4a13": 0.1, "los14": 0.5}


def _cumple(valor=None, episodios=(-0.15, -0.25), arequipa=-0.15, otros=-0.01, demas=-0.15):
    return dia.condiciones({**PASA, **(valor or {})}, episodios, arequipa, otros, demas)


def test_pasa_solo_si_falta_comida_supera_al_azar_y_cumple_las_cinco():
    assert dia.juzga(PASA, SUPERA, _cumple()) == {"pasa": True, "termina": "no se sabe"}
    assert not dia.juzga(PASA, {**SUPERA, "dias1a3": 0.97}, _cumple())["pasa"]
    assert not dia.juzga({**PASA, "dias1a3": 0.2}, SUPERA, {"todas": True})["pasa"]


@pytest.mark.parametrize("cambia", [{"valor": {"antes": -0.11}}, {"valor": {"antes": 0.11}}, {"episodios": (-0.2, 0.01)}, {"episodios": (-0.2, -0.09)}, {"arequipa": -0.09}, {"arequipa": 0.3}, {"otros": 0.01},
                                    {"demas": -0.09}, {"demas": 0.3}])
def test_cada_condicion_basta_para_no_pasar(cambia):
    cumple = _cumple(**cambia)
    assert list(cumple.values()).count(False) == 1
    assert dia.juzga(PASA, SUPERA, cumple) == {"pasa": False, "termina": None}


@pytest.mark.parametrize("valor, supera_a, dice", [({"dias4a13": 0.1}, {"dias4a13": 0.96}, "llega tarde"), ({"dias4a13": 0.1}, {"dias4a13": 0.94}, "no se sabe"),
                                                   ({"dias4a13": -0.1}, {"dias4a13": 0.96}, "no se sabe"), ({}, {"los14": 0.96}, "no llega"), ({"los14": 0.5}, {"los14": 0.96}, "no se sabe")])
def test_como_termina(valor, supera_a, dice):
    assert dia.como_termina({**PASA, **valor}, {**SUPERA, **supera_a}) == dice


def test_contra_el_azar_se_cuenta_desde_su_media():
    azar = np.linspace(-0.1, 0.3, 401)
    assert dia.supera(0.1, azar) == 0
    assert dia.supera(-0.5, azar) == 1
    assert dia.supera(0.2, azar) == pytest.approx(0.5, abs=0.01)
    a, b = dia.rango(-0.2, azar)
    assert (a, b) == (pytest.approx(-0.39), pytest.approx(-0.01))
    cargado = np.concatenate([np.zeros(90), np.ones(10)])
    assert dia.rango(0.5, cargado) == pytest.approx([0.5 - 0.9, 0.5 + 0.1])
    assert dia.se_veria(azar) == pytest.approx(0.195 + 0.84 * azar.std(), abs=0.001)


# --- Las pruebas de la regla ---

CUATRO = dia.Envios(0, ("0401", "1001", "1201", "2006"), _parejo(4))


def _pruebas(toneladas, cierres, otros=(), media=0.0, media_solo=0.0):
    m = _cierres(*cierres, provincias=4)
    return dia._pruebas(CUATRO._replace(toneladas=toneladas), m, _cierres(*otros, provincias=4), dia.mira(toneladas, m), {"dias1a3": media, dia.SOLO: media_solo})


def test_sin_arequipa_queda_lo_de_las_demas():
    t = _parejo(4)
    t[CIERRE + 1:CIERRE + 4, 0] = 0
    t[CIERRE + 1:CIERRE + 4, 1] *= 0.9
    assert _pruebas(t, [(CIERRE, 0), (CIERRE, 1)])["sinArequipa"] == pytest.approx(-0.1)


@pytest.mark.parametrize("otro, queda", [(CIERRE - 14, 0), (CIERRE - 15, -0.25), (CIERRE + 13, 0), (CIERRE + 14, -0.25)])
def test_sin_los_casos_con_otro_cierre_dos_semanas_antes_o_despues(otro, queda):
    """La 1001 pierde tres de cada cuatro y la 2006, nada; si la 1001 tuvo otro cierre cerca, solo queda la 2006."""
    t = _parejo(4)
    t[CIERRE + 1:CIERRE + 4, 1] = 0.25 * t[CIERRE + 1:CIERRE + 4, 1]
    assert _pruebas(t, [(CIERRE, 1), (CIERRE, 3)], [(otro, 1)])["sinOtrosCierres"] == pytest.approx(queda)


def test_cada_prueba_resta_la_media_de_su_propio_azar():
    x = _pruebas(_parejo(4), [(CIERRE, 1)], media=0.1, media_solo=0.3)
    assert (x["sinArequipa"], x["sinOtrosCierres"], x[dia.SOLO]) == (pytest.approx(-0.1), pytest.approx(-0.1), pytest.approx(-0.3))


def test_se_quita_un_episodio_cada_vez():
    dias = dia.DESPUES + dia.ANTES + 1
    c = dia.Casos(np.outer([-1.0, 0.0, -4.0], np.ones(dias)), np.full((3, dias), 10.0), np.array([70, 75, 120]), np.zeros(3, int))
    assert dia._sin_cada_episodio(c, 0.1) == pytest.approx([-0.4 - 0.1, -0.05 - 0.1])


# --- De los archivos a la cifra ---

def _gz(ruta, renglones):
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        f.write("\n".join(renglones) + "\n")


LUNES, FIN = date(2022, 1, 3), date(2023, 12, 31)


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    """Dos provincias: a la 1201 le cierran la vía el lunes 6 de marzo de 2023 y los tres días siguientes manda la mitad."""
    monkeypatch.setattr(dia, "ALIMENTOS", frozenset({"papa", "ajo"}))
    corte, dias = date(2023, 3, 6), [LUNES + timedelta(n) for n in range((FIN - LUNES).days + 1)]
    filas = ["serie,lugar,fecha,valor,publicado"]
    for d in dias:
        mitad = 0.5 if 1 <= (d - corte).days <= 3 else 1
        for lugar, papa in (("1201", 80 * mitad), ("0401", 100), ("12", 9999), ("1501", 9999)):
            filas += [f"origen.papa,{lugar},{d},{papa},x", f"origen.ajo,{lugar},{d},{papa / 4},x", f"origen.arroz,{lugar},{d},5000,x"]
    _gz(tmp_path / "siea-origen.csv.gz", filas)
    _gz(tmp_path / "provias-emergencias.csv.gz", ["inicio,lugar,via,causa,transito_al_empezar,concesionada", f"{corte},1201,PE-3S,protesta,interrumpido,no", "2023-08-07,1201,PE-3S,protesta,restringido,no",
                                                "2023-09-04,1201,PE-3S,protesta,interrumpido,si", "2023-10-02,1201,PE-3S,naturaleza,interrumpido,no", "2022-06-06,1501,PE-1S,protesta,interrumpido,no",
                                                "2023-10-09,1201,PE-3S,naturaleza,interrumpido,no"])
    (tmp_path / "rutas-a-lima.csv").write_text("origen,ruta,provincia,vias\n1201,1,1201,PE-3S PE-22\n1201,1,1501,PE-1S\n0401,1,0401,PE-1S\n0401,1,1501,PE-1S\n1501,1,1501,PE-1S\n", encoding="utf-8")
    return tmp_path


def test_de_los_archivos_a_los_casos(carpeta):
    e = dia.envios(carpeta, semana_de(date(2023, 1, 2)), semana_de(FIN))
    assert (e.origenes, e.toneladas.shape) == (("0401", "1201"), (364, 2))
    assert e.toneladas[0].tolist() == [125, 100]
    m = dia.historia(carpeta, e.origenes, "protesta")[dia.en_dias(dia.verdaderas(e))]
    assert np.argwhere(m).tolist() == [[63, 1]]
    assert dia.cuenta(carpeta, e.origenes, date(2023, 1, 1), FIN)["protesta, en concesión"] == {"casos": 1, "fechas": 1}
    assert dia.cuenta(carpeta, e.origenes, date(2023, 3, 7), FIN)["protesta"] == {"casos": 0, "fechas": 0}
    assert dia.cuenta(carpeta, e.origenes, date(2023, 1, 1), FIN)["naturaleza"] == {"casos": 1, "fechas": 1}


def test_los_otros_cierres_son_los_de_la_otra_causa_y_los_de_una_via_en_concesion(carpeta):
    fechas = [str(dia.PRIMER_CIERRE + timedelta(int(d))) for d in np.nonzero(dia._otros_cierres(carpeta, ("1201",), "protesta"))[0]]
    assert fechas == ["2023-09-04", "2023-10-02", "2023-10-09"]


def test_aparte_los_cierres_en_otra_provincia(carpeta):
    """La 1201 pierde la mitad con un cierre en su propia provincia; ninguno fue en otra."""
    e = dia.envios(carpeta, semana_de(date(2022, 6, 6)), semana_de(FIN))
    assert len(dia.mira(e.toneladas, dia.historia(carpeta, e.origenes, "protesta")[dia.en_dias(dia.verdaderas(e))]).dia) == 1
    assert dia._en_otra_provincia(carpeta, e, "protesta", 0.0)["casos"] == 0
    otra = carpeta / "otra"
    otra.mkdir()
    for nombre in ("siea-origen.csv.gz", "provias-emergencias.csv.gz"):
        (otra / nombre).write_bytes((carpeta / nombre).read_bytes())
    (otra / "rutas-a-lima.csv").write_text("origen,ruta,provincia,vias\n0401,1,1201,PE-3S\n1201,1,2001,PE-1N\n", encoding="utf-8")
    # Ahora la cerrada es la 0401, que manda lo de siempre mientras la 1201, abierta, manda la mitad: le sobra el doble.
    assert dia._en_otra_provincia(otra, e, "protesta", 0.1) == {"casos": 1, "dias1a3": pytest.approx(1 - 0.1)}


def test_la_orden_entera(carpeta, monkeypatch):
    monkeypatch.setattr(dia, "VECES", 1)
    monkeypatch.setattr(dia, "azar", lambda e, cierres: {n: np.linspace(-0.1, 0.1, 201) + 0.02 for n in (*dia.TRAMOS, dia.SOLO)})
    assert dia.main([str(carpeta), "2023-03-06", str(FIN), str(carpeta / "sale.json")]) == 0
    sale = json.loads((carpeta / "sale.json").read_text(encoding="utf-8"))
    protesta, naturaleza = sale["vinculos"]
    assert (protesta["casos"], protesta["valor"]["dias1a3"], protesta["sinLosDemas"]) == (1, pytest.approx(-0.52), pytest.approx(-0.52))
    assert protesta["porDia"] == pytest.approx([0] * 8 + [-0.5] * 3 + [0] * 10)
    assert (naturaleza["casos"], naturaleza["valor"]["dias1a3"], naturaleza["pasa"]) == (1, pytest.approx(-0.02), False)


def test_si_un_alimento_cambia_de_nombre_se_detiene(carpeta, monkeypatch):
    monkeypatch.setattr(dia, "ALIMENTOS", frozenset({"papa", "haba"}))
    with pytest.raises(DatosNoSirven, match="haba"):
        dia.envios(carpeta, semana_de(date(2023, 1, 2)), semana_de(FIN))


def test_sin_salida_no_mira_los_cierres_verdaderos(carpeta, monkeypatch, capsys):
    monkeypatch.setattr(dia, "mide", lambda *_: pytest.fail("abrió los verdaderos"))
    monkeypatch.setattr(dia, "que_se_veria", lambda datos: {"protesta": 0.09})
    assert dia.main([str(carpeta)]) == 0
    assert json.loads(capsys.readouterr().out) == {"protesta": 0.09}
    assert dia.main([]) == 2


def test_el_azar_reparte_campanias_enteras_y_nunca_la_verdadera():
    dias = 7 * 104
    e = dia.Envios(semana_de(date(2021, 7, 5)), ("0401", "1201"), np.ones((dias, 2)))
    cierres = np.zeros((7 * (semana_de(dia.ULTIMO_CIERRE) - semana_de(dia.PRIMER_CIERRE) + 1), 2), bool)
    n, campanias = dia.mapas(e)
    assert campanias == 8
    assert n == 8 * 7 - 7 - 7 + 1
    cierres[dia.en_dias(dia.verdaderas(e))[90], 1] = True
    z = dia.azar(e, cierres, veces=20)
    assert set(z) == {*dia.TRAMOS, dia.SOLO}
    assert all((v == 0).all() for v in z.values())
