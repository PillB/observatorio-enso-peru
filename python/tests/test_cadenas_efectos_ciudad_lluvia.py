"""La lluvia corta la vía y la ciudad que queda detrás: en ciudades inventadas donde se sabe la verdad."""

from __future__ import annotations

import gzip
import json
import math
from datetime import date

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos_ciudad as ciudad  # noqa: E402
from enso.cadenas import efectos_ciudad_lluvia as lluvia  # noqa: E402
from enso.cadenas import efectos_cortes as cortes  # noqa: E402
from enso.cadenas.pronostico_panel import semana_de  # noqa: E402

CIUDADES, SEMANAS = 20, 364
PRIMERA = semana_de(date(2019, 1, 7))
DESDE, LARGO = PRIMERA - semana_de(cortes.DESDE), semana_de(cortes.HASTA) + 1 - semana_de(cortes.DESDE)
REGION = np.arange(CIUDADES) // 10


def _cortes(episodios=99):
    """Cada 9 semanas o más un corte deja detrás a dos ciudades de una región."""
    rng, sale, s, n = np.random.default_rng(4), np.zeros((LARGO, CIUDADES), bool), 60, 0
    while s < LARGO and n < episodios:
        sale[s, rng.choice(np.flatnonzero(REGION == n % 2), 2, replace=False)] = True
        s, n = s + int(rng.integers(9, 16)), n + 1
    return sale


CORTE = _cortes()


def _todo(cuanto=0.0, semanas=range(2), region=False, corte=CORTE, solo=None):
    """El precio sube ``cuanto`` en esas semanas desde cada comienzo, en la ciudad o en toda su región. ``solo``: solo en ese comienzo."""
    rng = np.random.default_rng(5)
    precio = np.cumsum(rng.normal(0, 0.03, (SEMANAS, 1, 3)), 0) + rng.normal(0, 0.01, (SEMANAS, CIUDADES, 3))
    for n, (s, c) in enumerate(ciudad.comienzos(corte[DESDE:DESDE + SEMANAS])):
        for h in semanas:
            if s + h < SEMANAS and solo in (None, n):
                precio[s + h, REGION == REGION[c] if region else c] += cuanto
    v = ciudad.Vias(corte, corte, np.zeros_like(corte))
    return ciudad.Todo(ciudad.Ciudades(tuple(f"c{n}" for n in range(CIUDADES)), precio, np.where(REGION[:, None] == REGION, 200.0, 900.0)), [(c + 10) % CIUDADES for c in range(CIUDADES)], v, v, PRIMERA, DESDE)


def _mide(**como):
    t = _todo(**como)
    return lluvia.mide(t, lluvia.azar(t, 80))


def test_si_sube_solo_la_de_atras_sale_cuanto_y_pasa():
    m = _mide(cuanto=math.log(1.08))
    assert m["valor"] == pytest.approx(8, abs=0.7)
    assert m["rango95"][0] < 8 < m["rango95"][1]
    assert m["rango95"][1] - m["rango95"][0] < 4
    assert (m["pasa"], set(m["cumple"].values())) == (True, {True})
    assert m["episodios"] >= 20


def test_si_sube_toda_la_region_no_es_el_corte():
    m = _mide(cuanto=math.log(1.08), region=True)
    assert max(abs(x) for x in (m["valor"], m["medidas"]["vecinas"], m["medidas"][lluvia.CONTROL], *m["sinUnEpisodio"])) < 1
    assert m["medidas"]["todo el país"] > 2
    assert not m["pasa"]


def test_si_ya_venia_subiendo_no_pasa():
    m = _mide(cuanto=math.log(1.08), semanas=range(-1, 2))
    assert not m["cumple"]["antes, menos de la mitad"]
    assert not m["pasa"]


def test_sin_efecto_no_pasa():
    m = _mide()
    assert m["azar"] > 0.05
    assert not m["pasa"]


def test_un_solo_comienzo_no_basta():
    m = _mide(cuanto=3.0, solo=3)
    assert min(m["sinUnEpisodio"]) < 0.5 < m["valor"]
    assert max(m["sinUnEpisodio"]) < 2 * m["valor"]


def _al_azar(centro):
    return {k: np.linspace(-1, 1, 201) + centro for k in (*lluvia.MANERAS, lluvia.CONTROL)}


def test_todo_se_cuenta_desde_la_media_del_azar():
    m = lluvia.mide(_todo(cuanto=math.log(1.08)), _al_azar(7.5))
    assert (m["valor"], *m["sinUnEpisodio"]) == pytest.approx([0.5] * 3, abs=0.7)
    assert m["medidas"]["previas"] == pytest.approx(-7.5, abs=1)
    assert m["azar"] > 0.2


def test_sin_superar_al_azar_no_pasa_aunque_cumpla_las_cinco(monkeypatch):
    monkeypatch.setattr(lluvia, "p_valor", lambda *_: 0.06)
    m = lluvia.mide(_todo(cuanto=math.log(1.08)), _al_azar(0))
    assert (set(m["cumple"].values()), m["pasa"]) == ({True}, False)


def test_la_carpeta_se_lee_con_la_causa_que_se_pide(monkeypatch):
    pedidas = []
    monkeypatch.setattr(ciudad, "vias", lambda datos, primera, semanas, causa: pedidas.append(causa))
    for k in ("precios", "distancias", "ajenas", "defensoria"):
        monkeypatch.setattr(ciudad, k, lambda *_: None)
    ciudad.junta("DATOS", "naturaleza")
    ciudad.junta("DATOS")
    assert pedidas == ["naturaleza", "protesta"]


BIEN = {"cifra": 4.0, "previas": 1.0, "justo antes": -1.0, "vecinas": 0.5, "todo el país": 9.0, lluvia.CONTROL: 1.0}


@pytest.mark.parametrize("cambia, cual", [({"cifra": 1.9, "previas": 0.1, "justo antes": 0.1, lluvia.CONTROL: 0.1}, "2 % o más"), ({"previas": 2.1}, "antes, menos de la mitad"),
                                          ({"justo antes": -2.1}, "antes, menos de la mitad"), ({"vecinas": -0.1}, "contra las vecinas, el mismo signo"),
                                          ({lluvia.CONTROL: -2.1}, "en el camino de otra, menos de la mitad")])
def test_cada_condicion_se_mira_sola(cambia, cual):
    assert all(lluvia.condiciones(BIEN, [3.0, 5.0]).values())
    assert [k for k, v in lluvia.condiciones({**BIEN, **cambia}, [1.0, 5.0]).items() if not v] == [cual]
    assert [k for k, v in lluvia.condiciones(BIEN, [-0.1, 5.0]).items() if not v] == ["sin un episodio, el mismo signo"]


def test_las_vias_son_las_de_la_naturaleza(tmp_path):
    filas = ["inicio,lugar,via,causa,transito_al_empezar", "2022-12-12,1201,PE-3S,naturaleza,interrumpido", "2022-12-19,1201,PE-3S,protesta,interrumpido", "2022-12-26,1201,PE-3S,naturaleza,restringido"]
    with gzip.open(tmp_path / "provias-emergencias.csv.gz", "wt", encoding="utf-8") as f:
        f.write("\n".join(filas) + "\n")
    suyos, primera = [frozenset({("1201", "PE-3S")})], semana_de(date(2022, 12, 12))
    assert cortes.por_causa(tmp_path, "naturaleza", suyos, primera, 3)[:, 0].tolist() == [1, 0, 0]
    assert cortes.por_causa(tmp_path, "protesta", suyos, primera, 3)[:, 0].tolist() == [0, 1, 0]


def test_la_orden_solo_abre_si_se_le_da_donde_dejarlo(tmp_path, monkeypatch, capsys):
    pedidas = []
    monkeypatch.setattr(ciudad, "junta", lambda datos, causa: pedidas.append(causa) or _todo())
    monkeypatch.setattr(ciudad, "sin_quietas", lambda x: x)
    monkeypatch.setattr(lluvia, "azar", lambda t: {k: np.linspace(-1, 1, 21) for k in (*lluvia.MANERAS, lluvia.CONTROL)})
    abre = []
    monkeypatch.setattr(lluvia, "mide", lambda t, falsos: abre.append(1) or {"valor": 0})
    assert lluvia.main(["DATOS"]) == 0
    assert (abre, pedidas) == ([], ["naturaleza"])
    assert "se vería desde 1.7 %" in capsys.readouterr().out
    assert lluvia.main(["DATOS", str(tmp_path / "s.json")]) == 0
    assert json.loads((tmp_path / "s.json").read_text(encoding="utf-8")) == {"valor": 0}
    assert lluvia.main([]) == 2
