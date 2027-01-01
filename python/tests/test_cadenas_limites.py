"""Cuánto se pasa cada cultivo de lo que aguanta. Temperaturas y siembras inventadas; las reglas, las de verdad, contra sus estudios."""
from __future__ import annotations

import csv
import gzip
import re
from collections import defaultdict
from datetime import date, timedelta

import pytest

pytest.importorskip("numpy")

from enso.cadenas import cultivos as prog  # noqa: E402
from enso.cadenas import cultivos_limites as lim  # noqa: E402

PAPA = lim.Regla("papa-noche", "papa", "minima", 15.0, (-7.0, -4.0, -13.0), 21.7, 4, 8, (6, 7), (), 5, {"1506": "costa"})
LIMON = lim.Regla("limon-flor", "limon", "minima", 20.0, None, None, 0, 0, (), (5, 6, 7, 8), None, {"2006": "costa"})


def _semanas(desde, *valores):
    return {date.fromisoformat(desde) + timedelta(weeks=i): v for i, v in enumerate(valores)}


def _tablas():
    with open(lim.REGLAS, encoding="utf-8", newline="") as f, open(lim.AQUI / "cultivos_limites_estudios.csv", encoding="utf-8", newline="") as g:
        return list(csv.DictReader(f)), list(csv.DictReader(g))


def _citados(x, estudios):
    """{id: lo que dice cada estudio en que se apoya la regla}."""
    dice = defaultdict(str)
    for e in estudios:
        if (n := e["id"].split(".")[0]) in x["estudios"].split():
            assert e["cultivo"] in (x["alimento"], "hortalizas"), (x["regla"], e["id"])
            dice[n] += " ".join((e["rango"], e["comparado_con"], ""))
    return dice


def test_cada_limite_sale_de_uno_de_sus_estudios():
    filas, estudios = _tablas()
    assert len({x["regla"] for x in filas}) == len(filas) == 12
    for x in filas:
        dice = _citados(x, estudios)
        assert set(dice) == set(x["estudios"].split()), f"{x['regla']} cita un estudio que no está"
        assert not x["limite"] or x["limite"] in re.findall(r"\d+", " ".join(dice.values())), f"{x['regla']}: ningún estudio dice {x['limite']}"


def test_la_pantalla_solo_da_la_cifra_que_se_vio_aqui():
    filas, _ = _tablas()
    assert {x["regla"]: x["mostrar_cifra"] for x in filas if x["mostrar_cifra"] != "no"} == {"papa-noche": "si"}
    (papa,) = (x for x in filas if x["regla"] == "papa-noche")
    assert papa["pierde_pct"] and papa["confianza"] != "baja" and "Lima" in papa["en_el_peru"]


def test_las_reglas_se_leen_con_su_rango():
    por_regla = {r.regla: r for r in lim.reglas()}
    assert [por_regla[x].pierde for x in ("papa-noche", "zanahoria-calor", "cebolla-bulbo")] == [(-7, -4, -13), (-8, -8, -8), None], "un solo ensayo: sin rango"
    for r in por_regla.values():
        assert not r.se_calcula or (r.lugares and (r.meses or r.hasta - r.desde >= lim.SEMANAS)), r.regla


def test_una_regla_sin_enlace_no_pasa(tmp_path):
    (tmp_path / "r.csv").write_text(lim.REGLAS.read_text("utf-8").replace("https://doi.org/10.1111/gcb.13411", ""), "utf-8")
    with pytest.raises(ValueError, match="papa-sierra"):
        lim.reglas(tmp_path / "r.csv")


def test_la_media_sale_de_la_maxima_y_la_minima_de_la_misma_semana():
    t = lim.semanal([("temperatura.maxima.estimada-papa", "1506", "2026-01-05", 30.0), ("temperatura.minima.estimada-papa", "1506", "2026-01-05", 20.0),
                     ("temperatura.maxima.estimada-papa", "1506", "2026-01-12", 31.0), ("temperatura.media.estimada", "1506", "2026-01-05", 99.0),
                     ("temperatura.minima.estimada", "1506", "2026-01-05", 18.0)])
    assert t["media", "papa", "1506"] == {date(2026, 1, 5): 25.0}
    assert ("media", "campo", "1506") not in t, "sin máxima no hay media, aunque el archivo traiga una"
    assert lim.serie_de(t, PAPA, "1506") == ("papa", {date(2026, 1, 5): 20.0})
    valle = PAPA._replace(lugares={"1506": "valle"})
    assert lim.serie_de({**t, ("minima", "papa-valle", "1506"): {date(2026, 1, 5): 22.0}}, valle, "1506") == ("papa-valle", {date(2026, 1, 5): 22.0})
    with pytest.raises(ValueError, match="1506"):  # la de toda la provincia mezcla alturas: no la reemplaza
        lim.serie_de(t, valle, "1506")
    assert lim.serie_de(t, PAPA._replace(alimento="camote"), "1506") == ("campo", {date(2026, 1, 5): 18.0})
    with pytest.raises(ValueError, match="2006"):
        lim.serie_de(t, LIMON, "2006")


@pytest.mark.parametrize("sobre,dice", [(0.95, "pasa"), (0.85, "en el límite"), (-0.85, "en el límite"), (-0.95, "dentro")])
def test_lo_que_falla_la_temperatura_no_alcanza_para_decir_que_pasa(sobre, dice):
    assert lim.estado(sobre) == dice


def test_la_perdida_empieza_en_el_limite_y_no_se_estira_mas_alla_de_lo_probado():
    assert lim.perdida(PAPA, 2.0) == (-14.0, -8.0, -26.0)
    assert [str(x) for x in lim.perdida(PAPA, -3.0)] == ["0.0"] * 3, "ni gana ni sale -0.0"
    assert lim.perdida(PAPA, 50.0) == pytest.approx((-46.9, -26.8, -87.1)), "los ensayos llegan a noches de 21,7"
    assert lim.perdida(PAPA._replace(probado=None), 50.0)[2] == -100.0
    assert lim.perdida(LIMON, 4.0) is None, "sin cifra en los estudios no se inventa una"


def test_lo_que_un_anio_normal_ya_pierde_no_es_nuevo():
    assert lim.contra_lo_usual(PAPA, 18.0, 14.0) == (-21.0, -12.0, -39.0)
    assert lim.contra_lo_usual(PAPA, 17.0, 17.0) == (0, 0, 0)
    assert lim.contra_lo_usual(PAPA, 16.0, 17.0) == (0, 0, 0), "más fresco que lo usual: no se promete más cosecha"
    assert lim.contra_lo_usual(PAPA, 19.0, 17.0)[0] == pytest.approx(100 * 72 / 86 - 100)
    assert lim.contra_lo_usual(LIMON, 25.0, 17.0) is None


def test_en_etapa_cuenta_los_dias_sembrados():
    siembra = {6: 300.0, 1: 100.0}
    # Jueves 30 de julio: entre 8 y 4 semanas antes van del 4 de junio al 1 de julio. Son 27 de los 30 días de junio.
    assert lim.en_etapa(PAPA, siembra, date(2026, 7, 27)) == pytest.approx(100 * 270 / 400)
    assert lim.en_etapa(PAPA, siembra, date(2026, 10, 5)) == 0
    assert lim.en_etapa(PAPA, {}, date(2026, 7, 27)) is None, "sin siembras por mes no se sabe; no es cero"
    assert [lim.en_etapa(LIMON, {}, date(2026, m, 6)) for m in (4, 5, 8, 9)] == [0, 100, 100, 0]


def test_la_papa_de_la_sierra_no_cuenta_en_la_costa():
    siembra = {("papa", "15"): {6: 300.0, 7: 100.0, 10: 900.0}, ("papa", "12"): {6: 5.0}}
    assert lim.sembrado_en(PAPA, siembra, "1506") == {6: 300.0, 7: 100.0}
    assert lim.sembrado_en(PAPA._replace(siembra=()), siembra, "1506") == siembra["papa", "15"] and lim.sembrado_en(LIMON, siembra, "2006") == {}


def test_la_racha_se_corta_con_una_semana_fresca_o_que_falta():
    x = _semanas("2026-06-01", 16, 16, 15, 16, 16)
    assert lim.racha(x, 15, max(x)) == 2
    del x[date(2026, 6, 22)]
    assert lim.racha(x, 15, max(x)) == 1


HISTORIA = {("minima", "papa", "1506"): {**_semanas("1991-07-01", 13, 13, 13, 13), **_semanas("2020-07-06", 15, 15, 15, 15), **_semanas("2023-07-03", 40, 40)}}


def test_ahora_mira_cuatro_semanas_y_lo_usual_de_1991_a_2020():
    t = {("minima", "papa", "1506"): _semanas("2026-06-29", 99, 17, 17, 18, 20)}
    (x,) = lim.ahora(t, lim.usuales(HISTORIA), {("papa", "15"): {6: 1.0}}, [PAPA])
    assert (x.semana, x.valor, x.usual, x.sobre, x.estado, x.semanas_seguidas, x.en_etapa_pct) == ("2026-07-27", 18.0, 14.0, 3.0, "pasa", 5, 90.0)
    (y,) = lim.ahora(t, lim.usuales(HISTORIA), {}, [PAPA._replace(limite=13.0)])
    assert (x.usual_pasa, y.usual_pasa, y.pierde_pct) == (False, True, round(100 * 65 / 93 - 100, 1)), "a 13, un año normal ya pierde 7"
    assert (x.cuenta, x.pierde_pct, x.pierde_menos, x.pierde_mas, x.al_menos) == (True, -21.0, -12.0, -39.0, False)
    (x,) = lim.ahora(t, lim.usuales(HISTORIA), {("papa", "15"): {1: 1.0}}, [PAPA._replace(siembra=(1,))])
    assert (x.estado, x.cuenta) == ("pasa", False), "noches calientes sin papa en esa etapa no dañan papa"
    (x,) = lim.ahora(t, lim.usuales(HISTORIA), {("papa", "15"): {6: 1.0}}, [PAPA._replace(limite=17.5)])
    assert (x.estado, x.cuenta) == ("en el límite", False)
    del t["minima", "papa", "1506"][date(2026, 7, 13)]
    with pytest.raises(ValueError, match="2026-07-13"):
        lim.ahora(t, lim.usuales(HISTORIA), {}, [PAPA])


def test_cosechas_pone_cada_siembra_en_su_mes_y_avisa_si_la_etapa_no_termino():
    # Lo sembrado a mitad de junio forma tubérculos del 13 de julio al 10 de agosto: cinco lunes. El calor de antes no cuenta.
    historia = {("minima", "papa", "1506"): {date(2000, m, 3): 14.0 for m in range(1, 13)}}
    t = {("minima", "papa", "1506"): _semanas("2026-07-06", 99, 17, 17, 17, 17, 18.5, 23, 23, 23)}
    siembra = {("papa", "15"): {6: 30.0, 7: 70.0, 8: 900.0}}
    junio, julio = lim.cosechas(t, lim.usuales(historia), siembra, [PAPA, LIMON], "2026-06")
    assert (junio.siembra, junio.etapa_desde, junio.etapa_hasta, junio.cosecha, junio.parte_pct) == ("2026-06", "2026-07-13", "2026-08-10", "2026-11", 30.0)
    assert (junio.valor, junio.sobre, junio.completa, junio.pierde_pct, junio.al_menos) == (17.3, 2.3, True, -16.1, False)
    assert (julio.cosecha, julio.valor, julio.completa, julio.al_menos) == ("2026-12", 21.9, False, True)
    assert (junio.vista_desde, junio.vista_hasta) == ("2026-07-13", "2026-08-16"), "cinco semanas enteras, de lunes a domingo"
    assert (julio.vista_desde, julio.vista_hasta) == ("2026-08-10", "2026-09-06"), "la quinta no pasó todavía: no se dice que sí"


def test_calendario_es_la_mediana_de_los_cierres_hasta_2023():
    filas = [("siembra-cierre.papa", "15", f"{a}-06-01", v) for a, v in ((2019, 100.0), (2020, 120.0), (2021, 900.0), (2023, 130.0), (2024, 5000.0))]
    filas += [("siembra.papa", "15", "2022-06-01", 1.0), ("cosecha-cierre.papa", "15", "2022-06-01", 2.0)]
    assert lim.calendario(filas) == {("papa", "15"): {6: 125.0}}


def test_limites_escribe_los_tres_archivos(tmp_path, monkeypatch):
    def guarda(nombre, filas):
        with gzip.open(tmp_path / nombre, "wt", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([("serie", "lugar", "fecha", "valor", "publicado"), *filas])

    hoy = [("temperatura.minima.estimada-papa", "1506", d, v, d + timedelta(days=9)) for d, v in _semanas("2026-07-06", 17, 17, 17, 17, 18.5).items()]
    guarda("clima-temperatura-estimada-alimento.csv.gz", hoy)
    guarda("clima-temperatura-estimada.csv.gz", [])
    (tmp_path / "clima-usual.csv").write_text("variable,campos,lugar,mes,valor\n" + "".join(f"minima,papa,1506,{m},14.0\n" for m in range(1, 13)), "utf-8")
    (tmp_path / "cultivos-calendario.csv").write_text("alimento,lugar,mes,hectareas\npapa,15,6,10\n", "utf-8")
    monkeypatch.setattr(lim, "reglas", lambda: [PAPA])
    (tmp_path / "sale").mkdir()
    assert prog.limites(tmp_path, tmp_path / "sale") == {"cultivos-limites-ahora.csv": 1, "cultivos-limites-cosecha.csv": 1, "cultivos-distancia.csv.gz": 5}
    with gzip.open(tmp_path / "sale" / "cultivos-distancia.csv.gz", "rt", encoding="utf-8") as f:
        filas = list(csv.reader(f))
    assert filas[0] == ["serie", "lugar", "fecha", "valor", "publicado"] and filas[-1] == ["distancia.papa-noche", "1506", "2026-08-03", "3.5", "2026-08-12"]
