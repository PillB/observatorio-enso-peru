"""El calendario del año: qué siembras pasarían calor según cuánto dure El Niño. Las cifras están hechas a mano."""

from __future__ import annotations

import csv
import gzip
import json
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

pytest.importorskip("numpy")

from enso.cadenas import cultivos_calendario as c  # noqa: E402
from enso.cadenas import cultivos_casos as casos  # noqa: E402
from enso.cadenas import cultivos_limites as lim  # noqa: E402

PAPA = lim.Regla("papa-noche", "papa", "minima", 15.0, (-7.0, -4.0, -13.0), 21.7, 4, 8, (4, 5, 6, 7, 8, 9), (), 5, {"1506": "costa", "1101": "costa"})
LIMON = PAPA._replace(regla="limon-flor", alimento="limon", limite=20.0, pierde=None, probado=None, siembra=(), meses=(5, 6), cosecha=None)
SEMANA, ULTIMO = timedelta(weeks=1), date(2026, 12, 21)
UNO, OCHENTA_Y_TRES, LARGO = c.CAMINOS.values()


def _ano(grados, ano):
    lunes = date(ano, 1, 1) - timedelta(days=date(ano, 1, 1).weekday())
    return {d: float(grados) for d in (lunes + k * SEMANA for k in range(54)) if d.year <= ano}


def _lugar(codigo="1506", usual=14, siembra=((4, 1.0),), visto=(), **anos):
    """Cada año, a unos grados: ``a1983=18``. Los que no se dicen van como lo usual; 2026 se vio, a 20."""
    suyos = {"1983": usual, "1998": usual, "2015": usual, **{k[1:]: v for k, v in anos.items()}}
    antes = {d: v for a, g in suyos.items() for d, v in _ano(g, int(a)).items()}
    visto_2026 = {d: 20.0 for d in _ano(20, 2026) if d <= ULTIMO}
    return casos.Lugar(codigo, f"Lugar {codigo}", {**visto_2026, **dict(visto)}, antes, _ano(usual, 1998), dict(siembra))


def _campo(manda, **lugar):
    return c.Campo(_lugar(**lugar), manda)


def _cultivo(*campos, regla=PAPA, todo=8.0):
    return c.Cultivo(regla, campos, dict.fromkeys(range(1, 13), todo))


# --- Un día ---------------------------------------------------------------------------------------------------------------------

def test_el_camino_largo_cambia_de_ano_el_primero_de_setiembre():
    """1983 a 18 y 2015 a 17: el 31 de agosto y el 1 de setiembre promedian 17,5. En el que dura hasta noviembre, 18."""
    de, dias = _lugar(a1983=18, a2015=17, a1998=16), [date(2027, 8, 31), date(2027, 9, 1)]
    assert [c.en_dias(de, dias, x) for x in (UNO, OCHENTA_Y_TRES, LARGO)] == [16, 18, 17.5]


def test_lo_que_ya_se_midio_vale_mas_que_cualquier_camino():
    de = _lugar(a1983=18, visto={date(2027, 5, 10): 11.0})
    assert c.en_dias(de, [date(2027, 5, 16), date(2027, 5, 17)], OCHENTA_Y_TRES) == pytest.approx((11 + 18) / 2)


@pytest.mark.parametrize("dia, sale", [(date(2027, 3, 31), None), (date(2027, 4, 1), 18), (date(2027, 12, 31), 18), (date(2028, 1, 1), None), (date(2028, 4, 3), None), (date(2026, 12, 27), 20)])
def test_del_verano_que_no_ha_pasado_y_del_ano_que_viene_no_se_dice_nada(dia, sale):
    """Basta un día para callar: un promedio con medio verano dentro hablaría del otro medio."""
    de = _lugar(a1983=18)
    assert c.en_dias(de, [dia], OCHENTA_Y_TRES) == sale
    assert c.en_dias(de, [date(2027, 6, 1), dia], OCHENTA_Y_TRES) == (None if sale is None else (18 + sale) / 2)


def test_una_semana_pasada_que_nadie_leyo_no_se_llena_con_la_de_otro_ano():
    """Del 10 de mayo se leyó 11; del 17, nada, y el 24 ya se leyó: 16. El promedio es de las dos que hay, en los tres caminos. Si no se leyó ninguna, no se sabe."""
    de = _lugar(a1983=18, visto={date(2027, 5, 10): 11.0, date(2027, 5, 24): 16.0})
    assert {c.en_dias(de, [date(2027, 5, 12), date(2027, 5, 19), date(2027, 5, 26)], x) for x in (UNO, OCHENTA_Y_TRES, LARGO)} == {13.5}
    assert c.en_dias(de, [date(2027, 5, 19)], LARGO) is None


def test_una_etapa_que_ya_paso_sin_leerse_no_se_dice():
    """El limón florece en junio y de ese mes no se leyó nada: al 11 de julio ya no se va a saber. La de julio sigue abierta."""
    campo = _campo({10: 4.0, 11: 4.0}, a1983=22, visto={date(2027, 5, 24): 21.0, date(2027, 7, 5): 21.0})
    limon = _cultivo(campo, regla=LIMON._replace(meses=(6, 7)))
    assert c._siembra(limon, "2027-06") is None and c._siembra(limon, "2027-07")["decidida"] is False


@pytest.mark.parametrize("ultima, sigue", [(date(2027, 5, 31), True), (date(2027, 5, 10), True), (date(2027, 5, 3), False)])
def test_un_lugar_con_semanas_sin_leer_sigue_tres_semanas_y_lo_que_falta_no_se_llena(ultima, sigue):
    """Hoy lo último es la semana del 31 de mayo. Lo que no se leyó desde entonces no se cambia por 1983."""
    lugar = c._hasta_hoy(_lugar(a1983=18, visto={ultima: 11.0}), date(2027, 5, 31))
    assert (lugar is not None) == sigue
    if sigue:
        assert c.en_dias(lugar, [ultima, date(2027, 6, 6)], OCHENTA_Y_TRES) == 11 and c.en_dias(lugar, [date(2027, 6, 7)], OCHENTA_Y_TRES) == 18


def test_el_tope_repite_2026_desde_julio_y_su_ultima_semana_vale_la_anterior_si_no_se_leyo():
    de = _lugar(a1983=18)
    assert [c.en_dias(de, [d], c.TOPE) for d in (date(2027, 6, 30), date(2027, 7, 1), date(2027, 12, 31))] == [18, 20, 20]


# --- Una siembra ----------------------------------------------------------------------------------------------------------------

def test_cuanto_pasa_es_de_todo_lo_que_llega_ese_mes_y_no_de_esa_siembra():
    """En setiembre llegan 8 kg de todas partes: 2 de un valle que pasaría a 18 °C y 2 de otro que sigue a 14. Pasan 25 de cada 100, no 50.
    El primero pierde 3 grados por 4 y por 13 %: 12 y 39. El otro, nada, y no abarata la pérdida del primero. Donde nadie pasa no se dice cuánto se pierde."""
    sale = c._siembra(_cultivo(_campo({9: 2.0}, a1983=18, a2015=18), _campo({9: 2.0}, codigo="1101")), "2027-04")
    assert sale["da"] == [{"pasa": 0}, {"pasa": 25, "menos": -12, "mas": -39}, {"pasa": 25, "menos": -12, "mas": -39}]
    assert {k: sale[k] for k in ("siembra", "riesgo", "cosecha", "decidida", "parte", "mes", "siempre")} == {
        "siembra": "2027-04", "riesgo": ["2027-05", "2027-06"], "cosecha": "2027-09", "decidida": False, "parte": 4, "mes": 8, "siempre": 0}


def test_solo_cuentan_los_lugares_que_siembran_ese_mes_y_mandan_en_el_de_la_cosecha():
    siembra, no_siembra, no_manda = _campo({9: 2.0}), _campo({9: 2.0}, siembra=((6, 1.0),)), _campo({10: 2.0})
    assert c._siembra(_cultivo(siembra, no_siembra, no_manda), "2027-04")["parte"] == 2 and c._siembra(_cultivo(no_siembra), "2027-04") is None


def test_lo_que_pasa_tambien_en_un_ano_usual_se_dice_aparte():
    """Usual a 17: pasa siempre, 2 de los 10 kg de ese mes. La pérdida es contra ese año usual, y no hay."""
    sale = c._siembra(_cultivo(_campo({9: 2.0}, usual=17), todo=10.0), "2027-04")
    assert sale["siempre"] == 20 and sale["da"] == [{"pasa": 20, "menos": 0, "mas": 0}] * 3


def test_una_siembra_esta_decidida_cuando_se_leyo_la_ultima_de_sus_semanas_en_todos_los_lugares():
    """La de abril termina el 13 de junio. Un lugar con una semana de atraso la deja abierta."""
    def visto(hasta):
        return {date(2027, 1, 4) + k * SEMANA: 16.5 for k in range(40) if date(2027, 1, 4) + k * SEMANA <= hasta}
    al_dia, atrasado = _campo({9: 2.0}, a1983=18, visto=visto(date(2027, 6, 7))), _campo({9: 2.0}, a1983=18, codigo="1101", visto=visto(date(2027, 5, 31)))
    decidida, abierta = c._siembra(_cultivo(al_dia), "2027-04"), c._siembra(_cultivo(al_dia, atrasado), "2027-04")
    assert decidida["decidida"] and decidida["da"] == [{"pasa": 25, "menos": -6, "mas": -19.5}] * 3
    assert not abierta["decidida"] and abierta["da"][0] != abierta["da"][1]


def test_si_lo_que_pasa_no_llega_a_medio_kilo_de_cada_cien_no_se_dice_cuanto_pierde():
    assert c._siembra(_cultivo(_campo({9: 0.03}, a1983=18), _campo({9: 2.0}, codigo="1101")), "2027-04")["da"][1] == {"pasa": 0}


def test_lo_que_no_trae_perdida_probada_solo_dice_si_pasa_y_va_de_la_flor():
    flor = c._siembra(_cultivo(_campo({9: 4.0}, a1983=22, usual=18), regla=LIMON), "2027-05")
    assert flor["da"] == [{"pasa": 0}, {"pasa": 50}, {"pasa": 50}] and (flor["riesgo"], flor["cosecha"]) == (["2027-05", "2027-05"], "2027-09")
    assert c._siembra(_cultivo(_campo({12: 4.0}), regla=LIMON), "2027-08") is None, "en agosto no hay flor que dañar"


def test_van_las_que_se_cosechan_este_ano_y_las_que_se_siembran_este_ano():
    campo = _campo(dict.fromkeys(range(1, 13), 1.0), siembra=tuple((m, 1.0) for m in range(1, 13)))
    meses = [s["siembra"] for s in c._siembras(_cultivo(campo))]
    assert (meses[0], meses[-1], len(meses)) == ("2026-08", "2027-12", 17)


# --- Todo el año ----------------------------------------------------------------------------------------------------------------

def test_dice_de_que_anos_es_cada_camino_y_que_hasta_marzo_se_quedan_cortos():
    sale = c.de_una(_cultivo(_campo({9: 2.0})), "2026-12-27")
    assert json.loads(json.dumps(dict(zip(sale["caminos"], sale["anos"])))) == {"1998": [[1, 1998]], "1983": [[1, 1983]], "largo": [[1, 1983], [9, 2015]]}
    assert sale["piso"] == "Hasta marzo, el mar estaría más caliente que en 1983 y en 1998."


def test_un_lugar_se_nombra_si_pasa_en_algo_que_falta_decidir_y_que_no_pasa_siempre():
    def nombra(**lugar):
        x = _cultivo(_campo({9: 2.0}, **lugar))
        return c._pasa_en(PAPA, x.campos[0], c._siembras(x))
    junio = {date(2027, 1, 4) + k * SEMANA: 20.0 for k in range(23)}
    assert nombra(a1998=16.5, a1983=18, a2015=18) == ["1998", "1983", "largo"] and nombra(a1998=15.8, a1983=18) == ["1983", "largo"]
    assert nombra(usual=17, a1983=19) == [] and nombra(a1983=18, visto=junio) == []


def test_el_calor_del_campo_es_el_de_los_lugares_que_pasan_y_pesa_lo_que_manda_cada_uno():
    """A +4 y a +1, mandando 3 y 1: 3,25. El que no pasa en ningún camino no entra."""
    caliente, tibio, fresco = (_campo({9: kg}, a1983=14 + g, codigo=x) for kg, g, x in ((3.0, 4, "1506"), (1.0, 1, "1101"), (9.0, 0, "0401")))
    assert c._sobre([caliente, tibio], OCHENTA_Y_TRES) == [None] * 3 + [3.2] * 9
    entero = c.de_una(_cultivo(caliente, fresco), "2026-12-27")
    assert entero["sobre"][1] == [None] * 3 + [4] * 9 and entero["sobre"][0][3:] == [0] * 9
    assert [(x["lugar"], x["manda"], x["pasa"]) for x in entero["lugares"]] == [("0401", 9, []), ("1506", 3, ["1983", "largo"])] and entero["otros"] == 88


def test_manda_es_de_los_ultimos_cuatro_anos_enteros_y_el_total_son_los_departamentos():
    """De 2023 a 2026: 75 t en mayo y 25 en junio cada año. 2022 no entra, ni lo de 2027, que va por la mitad."""
    t = {"15": {f"{a}-05-10": 75.0 for a in range(2023, 2027)}, "1506": {f"{a}-05-10": 15.0 for a in range(2023, 2027)}, "12": {f"{a}-06-10": 25.0 for a in range(2023, 2027)}}
    t["15"] |= {"2022-05-10": 999.0, "2027-05-10": 999.0}
    sale = c.manda(t, date(2027, 6, 30))
    assert sale == {"15": {5: 75}, "1506": {5: 15}, "12": {6: 25}}
    assert c.manda(t, date(2026, 12, 31)) == sale and c.manda(t, date(2026, 12, 30)) != sale


@pytest.mark.parametrize("huaral, arequipa, dice", [
    (2.5, 9.0, ""), (0.5, 9.0, ""), (None, 9.0, "papa: los lugares que se miran mandan 9 de cada 100 kg, y se firmó con 12 (sin Huaral)"), (2.5, 6.9, "papa: los lugares que se miran mandan 9 de cada 100 kg, y se firmó con 12"),
    (2.5, 11.1, "papa: los lugares que se miran mandan 14 de cada 100 kg, y se firmó con 12")])
def test_si_falta_un_lugar_que_pesa_o_lo_que_manda_ya_no_es_lo_firmado_no_sale(huaral, arequipa, dice):
    """Firmado con 11,5. Dos kilos de cada cien pueden moverse; más, ya son otras cifras."""
    campos = [_campo({9: kg}, codigo=x) for x, kg in (("1506", huaral), ("0401", arequipa)) if kg]
    assert c.le_falta(_cultivo(*campos), {"1506": 2.5, "0401": 9.0}, {"1506": "Huaral", "0401": "Arequipa"}) == dice


@pytest.fixture
def huaral(monkeypatch):
    """Huaral manda 50 de cada 100 kg, y se leyó todo hasta ``lunes``. De Ica hay temperatura y nunca mandó nada. La cebolla no está firmada."""
    def con(lunes, mandaba):
        papa, desde = PAPA, date(2026, 12, 21)
        leido = {desde + k * SEMANA: 14.0 for k in range(60) if desde + k * SEMANA <= lunes}
        x = SimpleNamespace(semanal={("minima", lim.campos_de(papa, lugar)[0], lugar): leido for lugar in ("1506", "1101")})
        todo = {lugar: {f"{a}-{m:02}-10": kg for a in range(2022, 2027) for m in range(1, 13)} for lugar, kg in (("15", 200.0), ("1506", 100.0))}
        for donde, que, da in ((lim, "reglas", lambda: [papa, PAPA._replace(regla="cebolla-bulbo", alimento="cebolla")]), (c.pantalla, "lee", lambda *_: x), (c.pantalla, "al_dia", lambda *_: (lunes, [], ["1506"])),
                               (c.pantalla, "hasta", lambda suyo, _: suyo), (casos, "lee", lambda: None), (casos, "lugar_de", lambda r, x, antes, lugar, nombre: _lugar(lugar, a1983=18, visto=leido)),
                               (c.abasto, "por_dia", lambda *_: todo), (c, "firmas", lambda: {"papa": {"firma": "otro programa", "mandan": {"1506": mandaba}}})):
            monkeypatch.setattr(donde, que, da)
        return c.arma(Path("no-se-lee"), lunes + 6 * timedelta(days=1))
    return con


@pytest.mark.parametrize("lunes, mandaba, salen, faltan", [(ULTIMO, 50, ["papa"], 0), (ULTIMO, 80, [], 1), (date(2027, 12, 27), 50, ["papa"], 0), (date(2028, 1, 3), 50, [], 0)])
def test_sale_lo_firmado_con_su_firma_hasta_que_pasa_el_ano_y_lo_que_ya_no_cuadra_se_dice(huaral, lunes, mandaba, salen, faltan):
    """El lunes 27 de diciembre de 2027 todavía es de ese año."""
    dos = huaral(lunes, mandaba)
    assert ([x["alimento"] for x in dos[0]], len(dos[1])) == (salen, faltan)
    assert [(x["firma"], x["hasta"]) for x in dos[0]] == [("otro programa", (lunes + timedelta(days=6)).isoformat())] * len(salen)


# --- Lima y el tope -------------------------------------------------------------------------------------------------------------

def _llega():
    return {x: {f"{a}-{m:02}-10": 100.0 for a in range(2022, 2027) for m in range(1, 13)} for x in ("15", "1506")}


def test_el_tope_se_dice_aparte_y_solo_si_es_mas_que_el_camino_largo():
    """Todo viene de ese valle. Lo de junio pasa sus semanas en julio y agosto: a 18 °C pierde de 12 a 39, y a los 20 de 2026, de 20 a 65. Lo de abril, en mayo y junio: el tope no cambia nada."""
    junio = c._lima(_cultivo(_campo({11: 8.0}, a1983=18, siembra=((6, 1.0),))), _llega(), ULTIMO)
    assert (junio["meses"], junio["da"], junio["tope"]["da"]) == (["2027-11"], [None, [12, 39], [12, 39]], [20, 65])
    assert junio["tope"]["frase"] == "Si se repitiera el calor de julio a diciembre de 2026, que ningún pronóstico da: de 20 a 65 de cada 100 kg de papa."
    abril = c._lima(_cultivo(_campo({9: 8.0}, a1983=18)), _llega(), ULTIMO)
    assert abril["da"] == [None, [12, 39], [12, 39]] and "tope" not in abril


def test_si_nadie_pierde_nada_no_se_dice_nada_de_lima():
    assert c._lima(_cultivo(_campo({9: 8.0})), _llega(), ULTIMO) is None


# --- La lluvia ------------------------------------------------------------------------------------------------------------------

def test_la_lluvia_dice_que_parte_viene_de_donde_llovio_y_el_camino_largo_cambia_de_ano_en_setiembre():
    """El 20 de febrero, enero ya pasó y va en blanco. Llegan 8 en mayo: 6 de un lugar y 2 de otro. En 1983 llovió en el primero; en 1998, en los dos; usual, uno de cada diez años en el segundo: 2,5, que es 2."""
    nada, mayo, setiembre = [0] * 12, [0] * 4 + [3] + [0] * 7, [0] * 8 + [1] + [0] * 3
    anos = {"1998": {"1506": mayo, "1101": mayo}, "1983": {"1506": mayo, "1101": nada}, "2015": {"1506": mayo, "1101": setiembre}, "usual": {"1506": nada, "1101": [0.1] * 12}}
    sale = c._llueve(_cultivo(_campo({5: 6.0, 9: 4.0}), _campo({5: 2.0, 9: 4.0}, codigo="1101")), anos, "2027-02-20")
    assert [x[:2] for x in sale["caminos"]] == [[None, 0]] * 3
    assert [x[4] for x in sale["caminos"]] == [100, 75, 75] and [x[8] for x in sale["caminos"]] == [0, 0, 50] and (sale["usual"][4], sale["usual"][8]) == (2, 5)


@pytest.mark.parametrize("firmados, regla, sale", [({"limon", "lluvia"}, LIMON, True), ({"limon"}, LIMON, False), ({"papa", "lluvia"}, PAPA._replace(cosecha=None), False)])
def test_la_lluvia_es_solo_del_limon_y_espera_su_propia_firma(monkeypatch, firmados, regla, sale):
    monkeypatch.setattr(c, "firmas", lambda: dict.fromkeys(firmados, {"firma": "otro programa"}))
    dos = c._mas(_cultivo(_campo({9: 2.0}, codigo="2006"), regla=regla), _llega(), ULTIMO, "2026-12-27", json.loads(c.ENTONCES.read_text("utf-8")))
    assert ("lluvia" in dos) == sale and dos["entonces"]["anos"][0]["pct"] == ([-36] if regla is LIMON else [1, 8])


# --- Los meses de la cosecha de 1998 ------------------------------------------------------------------------------------------------

def test_los_meses_suman_cada_parte_de_ese_ano_y_del_anterior(tmp_path):
    """1997: 10 cada mes. 1998: 20 de enero a abril y 5 los demás. Las hectáreas y la cebolla no cuentan."""
    filas = [("miles_t", "papa", 1997, m, 10) for m in range(1, 13)] + [("miles_t", "papa", 1998, m, 20 if m < 5 else 5) for m in range(1, 13)] + [("ha", "papa", 1998, 7, 900), ("miles_t", "cebolla", 1998, 7, 700)]
    (tmp_path / "cosecha-mes-1996-1999.csv").write_text("que,producto,ano,mes,valor,informe\n" + "".join(f"{q},{p},{a},{m},{v},1\n" for q, p, a, m, v in filas), "utf-8")
    assert [(x["de"], x["a"], x["antes"], x["ese"]) for x in c.cuenta_meses(tmp_path)["da"]] == [(1, 12, 120, 120), (1, 4, 40, 80), (7, 9, 30, 15)]


@pytest.mark.parametrize("firmados, alimento, sale", [({"papa", "meses"}, "papa", True), ({"papa"}, "papa", False), ({"cebolla", "meses"}, "cebolla", False)])
def test_los_meses_van_solo_en_la_papa_de_1998_y_con_su_propia_firma(monkeypatch, firmados, alimento, sale):
    monkeypatch.setattr(c, "firmas", lambda: dict.fromkeys(firmados, {"firma": "otro programa", "frase": "vino antes"}))
    cosecha = json.loads(c.ENTONCES.read_text("utf-8"))["cosecha"]
    assert [(a["ano"], "meses" in a) for a in c._con_meses(alimento, cosecha)] == [("1998", sale), ("1983", False)]
    assert all("meses" not in a for a in cosecha["anos"]["papa"])


# --- Lo que va con el código ----------------------------------------------------------------------------------------------------

def test_sin_firma_no_se_lee_ni_sale_nada(monkeypatch):
    monkeypatch.setattr(c, "firmas", dict)
    assert c.arma(Path("no-existe"), ULTIMO) == ([], [])


def test_trae_los_dias_de_2015_de_todos_los_lugares():
    with gzip.open(casos.CALOR, "rt", encoding="utf-8", newline="") as f:
        filas = [*csv.DictReader(f)]
    de_2015 = Counter((x["serie"], x["lugar"]) for x in filas if x["fecha"][:4] == "2015")
    assert {*de_2015} == {(x["serie"], x["lugar"]) for x in filas} and {*de_2015.values()} == {18}, "del lunes 31 de agosto al 28 de diciembre"


def test_trae_la_lluvia_de_todos_los_lugares_del_limon_en_todos_los_anos_de_los_caminos():
    limon, llovio = next(r for r in lim.reglas() if r.regla == "limon-flor"), json.loads(c.ENTONCES.read_text("utf-8"))["lluvia"]
    anos = {str(a) for camino in c.CAMINOS.values() for _, a in camino}
    assert {k: {*x} for k, x in llovio["anos"].items()} == dict.fromkeys([*anos, "usual"], {*limon.lugares}) and {len(v) for x in llovio["anos"].values() for v in x.values()} == {12}


def test_una_semana_de_lluvia_fuerte_cuenta_por_sus_milimetros_aunque_sea_lo_de_siempre_y_es_del_mes_de_su_jueves(monkeypatch):
    """Un lugar con 28 mm todas las semanas y otro con 27,9: el primero tiene las cuatro o cinco de cada mes, y lo usual es que las tenga. El jueves de la semana del lunes 28 de febrero de 1983 es 3 de marzo."""
    np = pytest.importorskip("numpy")
    from enso.cadenas import efectos_lluvia as campo
    primera, semanas = (date(1981, 1, 5) - date(1970, 1, 5)).days // 7, 2400
    monkeypatch.setattr(campo, "provincias", lambda *_: ("2006", "1401"))
    monkeypatch.setattr(campo, "milimetros", lambda *_: (np.tile([28.0, 27.9], (semanas, 1)), primera))
    monkeypatch.setattr(campo, "cuanto_dana", lambda *_: np.array([28.0, 28.0]))
    sale = c.cuenta_lluvia(Path("no-se-lee"))
    assert sale["mm"] == 28 and sale["anos"]["usual"] == {"2006": [1] * 12, "1401": [0] * 12}
    assert sale["anos"]["1983"] == {"2006": [4, 4, 5, 4, 4, 5, 4, 4, 5, 4, 4, 5], "1401": [0] * 12}


def test_la_cosecha_de_aquellos_anos_es_contra_el_anterior_y_lo_dudoso_va_con_y_sin(tmp_path):
    """Papa de 1998: 260 contra 200, +30 %. La Libertad pasa de 40 a 90: sin ella, 170 contra 160, +6 %. De la zanahoria de 1983 no hay cifra, y no se inventa. Hectáreas solo hay de la papa de 1983: 75 de 100."""
    filas = [("papa", "PE", 1982, 100), ("papa", "PE", 1983, 80), ("papa", "PE", 1997, 200), ("papa", "PE", 1998, 260), ("papa", "13", 1997, 40), ("papa", "13", 1998, 90), ("zanahoria", "PE", 1997, 50), ("zanahoria", "PE", 1998, 40)]
    (tmp_path / "campo-1970-1998.csv").write_text("serie,lugar,fecha,valor,publicado\n" + "".join(f"produccion-t.{a},{x},{y}-01-01,{v},1999-12-31\n" for a, x, y, v in filas)
                                                  + "cosecha-ha.papa,PE,1982-01-01,100,1999-12-31\ncosecha-ha.papa,PE,1983-01-01,75,1999-12-31\n", encoding="utf-8")
    anos = c.cuenta_cosecha(tmp_path)["anos"]
    assert anos["papa"] == [{"ano": "1998", "pct": [6, 30], "ha": None}, {"ano": "1983", "pct": [-20], "ha": -25}] and anos["zanahoria"] == [{"ano": "1998", "pct": [-20], "ha": None}] and anos["tomate"] == []


def test_la_firma_del_calendario_es_por_alimento_y_dice_quien():
    suyos = {r.alimento for r in lim.reglas() if r.regla in c.REGLAS}
    assert {*c.firmas()} <= suyos | {"lluvia", "meses"} and all(x["firma"].strip() for x in c.firmas().values())


def test_lo_que_mandaba_cada_lugar_al_firmar_es_de_los_lugares_de_su_regla():
    lugares = {r.alimento: {*r.lugares} for r in lim.reglas() if r.regla in c.REGLAS}
    assert {a for a in c.firmas() if a not in ("lluvia", "meses")} == {a for a, x in c.firmas().items() if "mandan" in x and {*x["mandan"]} <= lugares[a] and sum(x["mandan"].values()) <= 100.5}


def test_cada_regla_del_calendario_existe_y_lo_probado_trae_sus_meses():
    reglas = {r.regla: r for r in lim.reglas()}
    assert set(c.REGLAS) <= set(reglas) and all(reglas[x].cosecha in (None, meses) for x, meses in c.REGLAS.items()) and reglas["papa-noche"].cosecha == 5
