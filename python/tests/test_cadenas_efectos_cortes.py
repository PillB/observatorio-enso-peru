"""E4, los cortes por protesta: qué corte le toca a qué origen. Con vías, provincias y semanas inventadas."""

from __future__ import annotations

import gzip
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos_cortes as cortes  # noqa: E402
from enso.cadenas.efectos_enlaces import muestra  # noqa: E402
from enso.cadenas.efectos_lp import Panel  # noqa: E402
from enso.cadenas.efectos_panel import calendario  # noqa: E402
from enso.cadenas.efectos_ruta import LIMA, Salida  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, semana_de  # noqa: E402

COSTA, SIERRA = frozenset({("0403", "PE-1S"), (LIMA, "PE-1S")}), frozenset({("1201", "PE-3S")})
CUALES = (Salida("cebolla", "0401", ("0403", LIMA)), Salida("papa", "1201", (LIMA,)))


def _corte(semana, lugar="0403", via="PE-1S", causa="protesta", total=True):
    return cortes.Corte(semana, (lugar, via), causa, total)


def test_un_corte_cuenta_si_coinciden_la_provincia_y_la_via():
    suyos = [COSTA, SIERRA]
    sale = cortes.en_su_via([_corte(10), _corte(11, via="PE-34A"), _corte(12, lugar="1201"), _corte(12, "1201", "PE-3S"), _corte(13), _corte(13, "1201", "PE-3S"), _corte(9), _corte(15)],
                            suyos, 10, 5)
    assert sale.T.tolist() == [[1, 0, 0, 1, 0], [0, 0, 1, 1, 0]]


def _emergencias(d, filas):
    with gzip.open(d / "provias-emergencias.csv.gz", "wt", encoding="utf-8", newline="") as f:
        f.write("inicio,lugar,via,causa,transito_al_empezar\n" + "".join(",".join(x) + "\n" for x in filas))


def test_solo_las_protestas_con_el_paso_interrumpido(tmp_path):
    lunes = date(2022, 12, 12)
    _emergencias(tmp_path, [(str(lunes + timedelta(days=6)), "0403", "PE-1S", "protesta", "interrumpido"), (str(lunes + timedelta(days=7)), "0403", "PE-1S", "protesta", "restringido"),
                            (str(lunes + timedelta(days=14)), "0403", "PE-1S", "naturaleza", "interrumpido")])
    primera = semana_de(lunes)
    assert cortes._por_protesta(tmp_path, [COSTA], primera, 3)[:, 0].tolist() == [1, 0, 0]
    assert cortes._por_protesta(tmp_path, [COSTA], primera, 3, True)[:, 0].tolist() == [1, 1, 0]


def test_si_la_fuente_cambia_de_palabras_la_cuenta_se_detiene(tmp_path):
    _emergencias(tmp_path, [("2022-12-12", "0403", "PE-1S", "protesta", "cerrado")])
    with pytest.raises(DatosNoSirven, match="revise si cambiaron los nombres"):
        cortes.cortes(tmp_path)


def test_los_pasos_son_los_de_la_ruta_usual(tmp_path):
    (tmp_path / "rutas-a-lima.csv").write_text("origen,ruta,orden,provincia,vias\nA,1,1,A,PE-1S PE-34A\nA,1,2,B,PE-1S\nA,2,1,C,PE-3S\n", encoding="utf-8")
    assert cortes.pasos(tmp_path) == {"A": {("A", "PE-1S"), ("A", "PE-34A"), ("B", "PE-1S")}}


def test_lo_ajeno_es_el_camino_mas_parecido_que_no_comparte_provincias(monkeypatch):
    rutas = {"0401": (("0403", LIMA), 16.0), "0402": (("0403", LIMA), 15.0), "2006": (("1401", LIMA), 18.0), "1201": ((LIMA,), 6.0), LIMA: ((), 16.1)}
    monkeypatch.setattr(cortes, "rutas", lambda d: rutas)
    monkeypatch.setattr(cortes, "pasos", lambda d: {"2006": frozenset({("1401", "PE-1N"), (LIMA, "PE-1N")}), "1201": SIERRA, "0402": COSTA, LIMA: frozenset()})
    assert cortes.pasos_ajenos(CUALES[0], "datos") == {("1401", "PE-1N")}


@pytest.fixture
def base(monkeypatch):
    m = muestra(antes=16)
    p = Panel(np.ones((m.semanas, 2)), None, np.ones((m.semanas, 2)), (), np.arange(2))
    monkeypatch.setattr(cortes, "_base", lambda d, por_semana=True: (p, CUALES, m, np.full((m.semanas, 2, 3), 7.0)))
    monkeypatch.setattr(cortes, "pasos", lambda d: {"0401": COSTA, "1201": SIERRA})
    return m


def test_el_azar_mueve_campanias_enteras_de_protestas_y_deja_lo_demas(base, monkeypatch):
    """Un corte en la primera semana de cada campaña en la costa, y uno en la sierra solo en 2022-2023: el mapa viaja junto y ninguna campaña queda en su lugar."""
    lunes = {c: date(c - 1, 7, 8) for c in range(2018, 2027)}
    todos = tuple(_corte(semana_de(d - timedelta(days=d.weekday()))) for d in lunes.values()) + (_corte(semana_de(date(2022, 12, 12)), "1201", "PE-3S"),)
    monkeypatch.setattr(cortes, "cortes", lambda d: todos)
    campania = calendario(base.primera, base.semanas).campania
    for causa in cortes.causas("datos", 5, 20):
        assert causa.shape == (base.semanas, 2, 4) and (causa[:, :, 1:] == 7).all()
        donde = campania[causa[:, 1, 0] > 0]
        assert len(donde) <= 1 and 2023 not in donde
        assert (causa[:, 0, 0] > 0).sum() == 7


def test_la_defensoria_pide_dos_dias_y_no_mira_antes_de_tener_sus_rezagos(base, monkeypatch):
    s = semana_de(date(2022, 12, 12))
    monkeypatch.setattr(cortes, "_dias_bloqueados", lambda d: {(s, "0403"): 2, (s + 1, "0403"): 1, (s + 2, LIMA): 5, (s + 3, "1201"): 4})
    p = cortes.defensoria("datos")
    fila = s - base.primera
    assert p.causa[fila:fila + 4, :, 0].tolist() == [[1, 0], [0, 0], [0, 0], [0, 1]] and p.causa[fila:fila + 4, 0, 4].tolist() == [0, 1, 0, 0]
    primera = np.flatnonzero(np.isfinite(p.resultado[:, 0]))[0] + base.primera
    assert primera == semana_de(date(2019, 3, 18))


def test_los_dias_de_la_defensoria_se_cuentan_por_semana_y_provincia(tmp_path):
    with gzip.open(tmp_path / "via-bloqueos.csv.gz", "wt", encoding="utf-8", newline="") as f:
        f.write("serie,lugar,fecha,valor\nvia.bloqueos,0403,2022-12-12,3\nvia.bloqueos,0403,2022-12-18,1\nvia.bloqueos,0403,2022-12-19,1\nvia.bloqueos,0403,2022-12-20,0\nvia.bloqueos,04,2022-12-12,9\n")
    s = semana_de(date(2022, 12, 12))
    assert cortes._dias_bloqueados(tmp_path) == {(s, "0403"): 2, (s + 1, "0403"): 1}
