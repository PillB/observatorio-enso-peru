"""Los dos modelos en la temporada: que se cuenten los mismos casos, que nadie mire antes de tiempo y que la regla sea la escrita."""

from __future__ import annotations

import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("sklearn")

from tools import tormentas_temporada as t  # noqa: E402

NADA = {"error": 0.0, "vistas": 0, "marcas": 0, "falsas": 0, "medio": 0, "dijo": 0.0, "ocurrio": 0}


def dia(**cambia) -> dict:
    """Un día en que la mezcla cumple todo por poco: 3 % menos de error, las mismas anunciadas y bien calibrada."""
    x = {"error_peru": 97.0, "error_costa": 97.0, "vistas_peru": 60, "vistas_costa": 60, "ocurrio": 50, "empiezan_costa": 100} | cambia
    return {z: {"casos": 1000, "empiezan": x["empiezan_costa"] if z == "costa" else 100, "arboles": NADA | {"error": 100.0, "vistas": 60},
                "mezcla": NADA | {"error": x[f"error_{z}"], "vistas": x[f"vistas_{z}"], "medio": 100, "dijo": 50.0, "ocurrio": x["ocurrio"]}} for z in t.ZONAS}


def temporada(cuantos: int = 60, **cambia) -> dict[date, dict]:
    return {t.DESDE + timedelta(days=n): dia(**cambia) for n in range(cuantos)}


def test_se_adopta_si_cumple_las_cuatro():
    x = t.decide(temporada())
    assert x["seAdopta"] and x["menosErrorPct"]["peru"] == (3.0, 3.0, 3.0) and x["anunciaPuntos"]["costa"] == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("cambia, falla", [
    ({"error_peru": 98.5}, "menos error en todo el Perú"), ({"error_costa": 101.0}, "no más error en la costa"),
    ({"vistas_costa": 54}, "no anuncia bastante menos"), ({"vistas_peru": 54}, "no anuncia bastante menos"), ({"ocurrio": 56}, "no se queda corta")])
def test_una_sola_que_falle_basta_para_no_adoptar(cambia, falla):
    x = t.decide(temporada(**cambia))
    assert [k for k, v in x["cumple"].items() if not v] == [falla] and not x["seAdopta"]


def test_una_ventaja_que_puede_ser_azar_no_alcanza():
    """En promedio gana 5 %, pero la ganancia entera sale de una racha y en las demás pierde."""
    dias = {d: dia(error_peru=40.0 if n < 6 else 102.0) for n, d in enumerate(temporada())}
    x = t.decide(dias)
    assert x["menosErrorPct"]["peru"][0] > t.GANA > 0 > x["menosErrorPct"]["peru"][1]
    assert not x["cumple"]["menos error en todo el Perú"]


@pytest.mark.parametrize("dias, dice", [
    (temporada(54), "van 54 días"), (temporada(55), ""), (temporada(80, empiezan_costa=0), "van 0 días"),
    (temporada((t.TOPE - t.DESDE).days + 1, empiezan_costa=0), ""), ({}, "van 0 días"),
    ({d: x for d, x in temporada(80).items() if d != t.DESDE + timedelta(days=3)}, "faltan días en medio, y no se eligen: 2027-01-02"),
    ({d: x for d, x in temporada(80).items() if d != t.DESDE}, f"faltan días en medio, y no se eligen: {t.DESDE}")])
def test_no_se_mira_antes_de_tiempo_ni_se_saltan_dias(dias, dice):
    assert (dice in t.falta(dias)) if dice else t.falta(dias) == ""


def test_antes_de_tiempo_no_dice_como_va_cada_uno(tmp_path, capsys):
    (tmp_path / "temporada").mkdir()
    for d, x in temporada(10).items():
        (tmp_path / "temporada" / f"{d}.json").write_text(json.dumps(x), encoding="utf-8")
    with pytest.raises(SystemExit, match="van 10 días"):
        t.main(["decidir", "--cache", str(tmp_path)])
    assert capsys.readouterr().out == ""


def test_correrla_mas_tarde_da_lo_mismo():
    """La mezcla pierde en los primeros 55 días de la costa y gana en todos los que siguen."""
    dias = temporada(110)
    for d in list(dias)[:55]:
        dias[d] = dia(vistas_costa=50)
    a_tiempo = t.resuelve({d: x for d, x in dias.items() if d < t.DESDE + timedelta(days=55)})
    assert t.resuelve(dias) == a_tiempo and not a_tiempo["seAdopta"] and a_tiempo["dias"] == 55


def test_un_dia_sin_archivos_queda_fuera_con_su_nombre_y_no_detiene_la_decision():
    dias = temporada(70)
    dias[t.DESDE + timedelta(days=3)] = {"fuera": "no hay GFS"}
    x = t.resuelve(dias)
    assert t.falta(dias) == "" and x["seAdopta"] and x["fuera"] == {"2027-01-02": "no hay GFS"}
    assert x["dias"] == 55 and x["hasta"] == str(t.DESDE + timedelta(days=55))  # uno más, por el que faltó
    dias |= {t.DESDE + timedelta(days=n): {"fuera": "no hay GFS"} for n in range(8)}
    assert not t.resuelve(dias)["seAdopta"]


@pytest.mark.parametrize("dias, ya", [((0, 0, 0), False), ((0, 15), False), ((0, 1, 14), False), ((0, 7, 15), True)])
def test_un_dia_solo_queda_fuera_tras_quince_dias_de_intentos(tmp_path, dias, ya):
    hoy = date(2027, 3, 1)
    assert [t.no_aparece(tmp_path / "x" / "dia.json", hoy + timedelta(days=n)) for n in dias][-1] is ya


def test_lo_que_se_le_suma_a_la_mezcla_lleva_el_18_y_medio_al_20():
    assert t.sube(np.array([0.1845, 0.5])) == pytest.approx([0.2, 0.525], abs=5e-4)


def test_con_otros_pesos_no_se_cuenta(tmp_path):
    for nombre in t.CONGELADOS:
        (tmp_path / nombre).write_bytes((t.rasgos.DATOS / nombre).read_bytes())
    t.comprueba_pesos(tmp_path)
    (tmp_path / "redes.npz").write_bytes(b"otros")
    with pytest.raises(SystemExit, match="redes.npz no es el que se congel"):
        t.comprueba_pesos(tmp_path)


def test_cuenta_a_mano_un_dia_con_los_mismos_casos_para_los_dos(monkeypatch):
    """Cuatro casos de la sierra y uno de la costa. En el cuarto la mezcla no dijo nada, y tampoco cuenta para los árboles."""
    c = SimpleNamespace(y=np.array([1.0, 0, 1, 1, 0]), region=np.array([2, 2, 2, 2, 1]))
    arboles, mezcla = np.array([0.5, 0.3, 0.1, 0.9, 0.1]), np.array([0.6, 0.1, 0.45, np.nan, 0.2])
    monkeypatch.setattr(t.ajuste, "del_grupo", lambda c, zona, _: np.isin(c.region, t.ajuste.GRUPOS[zona][0]))
    vistos = []
    monkeypatch.setattr(t.ajuste, "comienzos", lambda c, p, *_: vistos.append(p) or (np.array([2.0]), np.array([1.0])))
    x = t.cuenta(c, arboles, mezcla)
    assert x["peru"]["casos"] == 4 and x["costa"]["casos"] == 1 and all(np.isnan(p[3]) for p in vistos)
    a, m = x["peru"]["arboles"], x["peru"]["mezcla"]
    assert a["error"] == pytest.approx(0.25 + 0.09 + 0.81 + 0.01) and (a["marcas"], a["falsas"], a["medio"], a["ocurrio"]) == (2, 1, 1, 1)
    assert m["error"] == pytest.approx(0.16 + 0.01 + 0.3025 + 0.04) and (m["marcas"], m["falsas"], m["medio"], m["dijo"]) == (3, 1, 1, pytest.approx(0.45))
