"""La lluvia de Sullana y el limón de setiembre: semanas y meses contados a mano, qué años elige la regla y cómo se juzga lo que se escribió antes de que pasara."""
from __future__ import annotations

import csv
import gzip
import json
from datetime import date, timedelta

import pytest

pytest.importorskip("numpy")

from enso.cadenas import limon_lluvia as x  # noqa: E402
from enso.cadenas.refresco import FuenteCambio  # noqa: E402

SEMANA = timedelta(days=7)
#: Lo que lleva el archivo que viene con el código, con la lluvia que pida cada prueba. En el mundo inventado llueve 10 mm cada semana y se cosechan 30 mil toneladas cada mes.
DESDE, ULTIMA = date(2006, 11, 6), date(2026, 12, 21)


def _lluvia(mojados=(), cuanto=40.0, hasta=ULTIMA, sin=()):
    """10 mm por semana; en los años mojados, ``cuanto`` de enero a abril."""
    semanas = [DESDE + k * SEMANA for k in range((hasta - DESDE).days // 7 + 1)]
    return {d: cuanto if d.year in mojados and d.month < 5 else 10.0 for d in semanas if d not in sin}


def _fijo(tmp_path, mojados=(2008, 2012), frase=None, mm=None, **mas):
    nombra = ", ".join(map(str, mojados[:-1])) + f" y {mojados[-1]}"
    fijo = {"hecha": "2027-01-01", "firma": "otro programa", "frase": frase or f"Cuando llueve suele haber menos. Pasó desde 2007: {nombra}.",
            "fuenteLluvia": {"institucion": "NASA", "url": "https://x"}, "fuenteCosecha": {"institucion": "BCRP", "url": "https://x"},
            "cosecha": {"desde": "2007-01-01", "miles": [30.0 + (a in mojados) for a in range(2007, 2027) for _ in range(12)][:238]}, "lluvia": {"desde": str(DESDE), "mm": mm or [*_lluvia(mojados).values()]},
            "secosSinNasa": [], "fraseSecos": "Faltó de 20 a 50 %. De los otros 17, solo en 2015 faltó tanto: 20 %.", "antes": {"hasta": 2025, "mayor": 27, "frase": "Desde 1998, esos dos meses no habían pasado de 30 mm."},
            "precio": {"hasta": 2026, "soles": "2026-11", "frase": "En 2012 costó 5.", "anos": [{"ano": 2012, "soles": 5.0}, {"ano": 2013, "soles": 2.0}], "fuente": {}}, **mas}
    (tmp_path / "fijo.json").write_text(json.dumps(fijo), encoding="utf-8")
    return tmp_path / "fijo.json"


def _rama(carpeta, archivo, serie, lugar, valores):
    with gzip.open(carpeta / archivo, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *([serie, lugar, d, v, d] for d, v in valores.items())])


def _arma(carpeta, corte, ruta):
    return x.arma(carpeta, corte, ruta)["repeticiones"][0]


# --- La lluvia ----------------------------------------------------------------------------------------------------------------

def test_cada_semana_cuenta_en_el_mes_en_que_empieza():
    """Enero de 2027 tiene lunes 4, 11, 18 y 25; noviembre de 2026, cinco. El 1 de enero de 2024 fue lunes: ese año son 18 semanas."""
    assert (len(x.de_la_cuenta(2027)), x.de_la_cuenta(2027)[0], x.de_la_cuenta(2027)[-1]) == (17, date(2027, 1, 4), date(2027, 4, 26))
    assert (len(x.de_la_cuenta(2024)), x.de_la_cuenta(2024)[0], x.de_la_cuenta(2024)[-1]) == (18, date(2024, 1, 1), date(2024, 4, 29))
    ll = x.Lluvia(_lluvia(hasta=date(2027, 12, 27)), date(2027, 12, 27))
    assert ll.meses(2027) == [50.0, 40.0, 40.0, 40.0, 50.0, 40.0, 50.0, 40.0, 40.0, 50.0, 40.0, 40.0, 50.0, 40.0]
    assert ll.semanas(2027)[:3] == [10.0, 20.0, 30.0] and ll.suma(2027) == 170.0 == sum(ll.meses(2027)[2:6])


def test_un_mes_que_no_ha_empezado_es_un_hueco_y_el_que_corre_lleva_lo_que_va():
    ll = x.Lluvia(_lluvia(hasta=date(2027, 2, 8)), date(2027, 2, 8))
    assert ll.meses(2027)[:5] == [50.0, 40.0, 40.0, 20.0, None] and ll.semanas(2027) == [10.0, 20.0, 30.0, 40.0, 50.0, 60.0] and not ll.completa(2027)


def test_una_semana_que_la_fuente_no_dio_deja_su_mes_en_blanco_y_no_se_cuenta_como_seca():
    ll = x.Lluvia(_lluvia(hasta=date(2027, 4, 26), sin=[date(2027, 1, 11)]), date(2027, 4, 26))
    assert ll.meses(2027)[2] is None and ll.semanas(2027)[:3] == [10.0, None, 20.0] and ll.suma(2027) == 160.0 and not ll.completa(2027)
    assert x._secos(ll, 2028)[-1] == 2026, "de 2027 no se sabe si llegó a la raya"


# --- Los años -----------------------------------------------------------------------------------------------------------------

def test_los_anos_los_elige_la_lluvia_y_los_secos_dan_lo_usual(tmp_path):
    """Enero a abril de 2008: 17 semanas de 40 mm, 680. Lo usual de 2008 es 2007; el de 2012, 2009 a 2011, sin 2008, que también llovió."""
    r = _arma(tmp_path, date(2026, 12, 31), _fijo(tmp_path))
    assert [(a["ano"], a["semanas"][-1]) for a in r["anos"]] == [(2008, 680.0), (2012, 720.0)] and r["secos"]["anos"] == 18
    assert r["anos"][0]["cosecha"] == [31.0] * 12 and r["anos"][0]["usual"] == [30.0] * 12
    assert r["secos"]["semanas"][-3:] == [160.0, 170.0, 180.0]
    largos = x._lo_mas_seco(x.Lluvia(_lluvia(), ULTIMA), [2019, 2021])
    assert len(largos) == 18 and largos[-2:] == [170.0, 170.0], "2019 y 2021 tienen 17 semanas: la última vale también para la 18"


def _cosecha(**agosto_y_setiembre):
    """30 cada mes, y en agosto y setiembre lo que se pida de cada año."""
    return {"desde": "2007-01-01", "miles": [float(agosto_y_setiembre.get(f"de{a}", 30)) if m in (8, 9) else 30.0 for a in range(2007, 2027) for m in range(1, 13)]}


def test_de_los_secos_se_dice_cuantos_dieron_tan_poco_y_si_el_banco_corrige_la_frase_se_calla(tmp_path):
    """En 2008 faltó 50 %. En 2012, 24 de 30: 20 %, y eso es «tanto». El usual de 2015 es 2011, 2013 y 2014. 2007 no tiene años de antes y no se cuenta: quedan 17."""
    def secos(**mas):
        return _arma(tmp_path, date(2026, 12, 31), _fijo(tmp_path, cosecha=_cosecha(de2008=15, de2012=24, **mas)))["secos"]
    x2015 = secos(de2015=24)
    assert x2015["cosechas"][5] == {"ano": 2015, "hay": 48.0, "usual": 60.0} and len(x2015["cosechas"]) == 17 and "en 2015 faltó tanto: 20 %" in x2015["frase"]
    assert secos(de2015=25)["frase"] is None and secos(de2015=24, de2019=20)["frase"] is None and secos()["frase"] is None


def test_dos_secos_en_que_falto_lo_mismo_dan_la_cifra_una_vez():
    """En los dos, 48 de 60: 20 %. En el de la raya, 24 de 30."""
    con_lluvia = {"cosecha": [0.0] * 7 + [12.0, 12.0], "usual": [0.0] * 7 + [15.0, 15.0]}
    secos = [{"ano": a, "hay": h, "usual": 60.0} for a, h in ((2010, 48.0), (2014, 59.0), (2019, 48.0))]
    assert x._lo_que_dice([con_lluvia], secos) == [20, 20, 3, 2010, 2019, 20]


def test_un_seco_en_que_falto_justo_lo_mismo_que_en_el_menor_tambien_cuenta():
    con_lluvia = [{"cosecha": [0] * 7 + [hay, 0], "usual": [0] * 7 + [10, 0]} for hay in (8, 5)]
    assert x._lo_que_dice(con_lluvia, [{"ano": a, "hay": hay, "usual": 10} for a, hay in ((2009, 8.1), (2013, 8.0), (2019, 3.0))]) == [20, 50, 3, 2013, 2019, 20, 70]


def test_un_ano_seco_sin_lluvia_de_la_nasa_cuenta_en_la_cosecha_y_no_en_la_lluvia(tmp_path):
    """La lluvia inventada empieza en noviembre de 2006, así que de 2006 no se sabe si llegó a la raya. En él se cosechan 10: el usual de 2008 pasa de 30 a 20, entre dos años, y 2007 ya tiene con qué compararse."""
    miles = {"desde": "2006-01-01", "miles": [10.0] * 12 + _cosecha(de2008=15, de2012=24)["miles"]}
    sin, con = (_arma(tmp_path, date(2026, 12, 31), _fijo(tmp_path, cosecha=miles, secosSinNasa=anos)) for anos in ([], [2006]))
    assert (sin["anos"][0]["usual"][8], con["anos"][0]["usual"][8]) == (30.0, 20.0) and (sin["secos"]["anos"], con["secos"]["anos"]) == (18, 18)
    assert con["secos"]["cosechas"][0] == {"ano": 2007, "hay": 60.0, "usual": 20.0} and (len(sin["secos"]["cosechas"]), len(con["secos"]["cosechas"])) == (17, 18)


def _con_finales(**de):
    """3 mm cada semana y, en noviembre y diciembre de los años que se pidan, lo que se pida: 9 semanas de 3 son 27."""
    return {d: de.get(f"de{d.year}", 3.0) if d.month > 10 else 3.0 for d in _lluvia(hasta=date(2027, 12, 27))}


@pytest.mark.parametrize(("anio", "llueve", "mayor", "sale"), [
    (2027, {"de2026": 60.0}, 27, True),
    (2027, {}, 27, False),  # este año no llovió más que antes
    (2028, {"de2026": 60.0}, 540, False),  # lo más alto ya es lo de 2026
    (2028, {"de2026": 60.0, "de2027": 60.0}, 540, False),  # llueve dos años seguidos: lo de antes ya no fue poco
])
def test_lo_que_llovio_antes_se_dice_este_ano_y_el_siguiente_ya_no(tmp_path, anio, llueve, mayor, sale):
    fijo = json.loads(_fijo(tmp_path).read_text(encoding="utf-8"))
    mm = {d: v for d, v in _con_finales(**llueve).items() if d.year < anio}
    dice = x._antes(x.Lluvia(mm, max(mm)), fijo, anio)
    assert (dice["desde"], dice["mayor"], dice["frase"] == fijo["antes"]["frase"], dice["frase"] is None) == (1998, mayor, sale, not sale)


def test_lo_usual_son_los_tres_secos_de_antes_y_nada_de_lo_que_vino_despues():
    cosecha = {(a, 1): float((a - 2000) ** 2) for a in range(2007, 2020)}
    assert x.usual(cosecha, 2013, [2008, 2009, 2010, 2011, 2014, 2016])[:2] == [100.7, None], "2009, 2010 y 2011: 302 entre 3"
    assert x.usual(cosecha, 2008, [2009, 2010])[0] is None, "sin ninguno antes no hay con qué comparar"


def test_2023_se_compara_con_lo_que_se_sabia_en_2023():
    """35,5 mil toneladas en los agostos y setiembres de 2020 a 2022 y 30,6 en 2023: 14 % menos. Con 2024 a 2026, que dieron unas 46, salía 26."""
    fijo = json.loads(x.FIJO.read_text(encoding="utf-8"))
    cosecha = {(m.year, m.month): v for m, v in x._seguidos(fijo["cosecha"]).items()}
    hay, de_antes = sum(cosecha[2023, m] for m in (8, 9)), sum(cosecha[a, m] for a in (2020, 2021, 2022) for m in (8, 9)) / 3
    assert round(hay, 1) == 30.6 and round(de_antes, 1) == 35.5 and "de 14 a 66 %" in fijo["fraseSecos"] and "suele" not in fijo["frase"]
    assert round(sum(x.usual(cosecha, 2023, [2020, 2021, 2022, 2024, 2025, 2026])[7:9]), 1) == 35.5


def test_la_lluvia_firmada_y_la_que_llega_cada_dia_son_la_misma_version():
    """La historia venía de la versión definitiva de la NASA y lo nuevo, de la rápida, que en 2023 dio 834 mm donde la otra da 519: un año de ahora se comparaba con otra vara."""
    firmada = x._seguidas(json.loads(x.FIJO.read_text(encoding="utf-8"))["lluvia"])
    de_la_ronda = x._leida(x.FIJO.parent / "clima-inicio.csv.gz", x.LLUEVE, x.SULLANA)
    juntas = {*firmada} & {*de_la_ronda}
    assert len(juntas) > 400 and max(abs(firmada[d] - de_la_ronda[d]) for d in juntas) <= 0.1


def test_lo_firmado_de_noviembre_y_diciembre_no_lo_desmiente_ningun_ano_que_este_en_el_archivo():
    fijo = json.loads(x.FIJO.read_text(encoding="utf-8"))
    mm = x._seguidas(fijo["lluvia"])
    lluvia = x.Lluvia(mm, max(mm))
    de_antes = [sum(lluvia.meses(a + 1)[:2]) for a in range(2007, fijo["antes"]["hasta"] + 1)]
    desde, raya = x._numeros(fijo["antes"]["frase"])
    assert max(de_antes) <= fijo["antes"]["mayor"] <= raya and desde == 2000, "la versión rápida empieza en junio de 2000"


def test_el_primer_dia_del_ano_ya_habla_del_nuevo_con_la_lluvia_de_antes(tmp_path):
    ruta = _fijo(tmp_path)
    assert _arma(tmp_path, date(2026, 12, 30), ruta)["ahora"]["ano"] == 2026
    nuevo = _arma(tmp_path, date(2026, 12, 31), ruta)["ahora"]
    assert (nuevo["ano"], nuevo["lluvia"][:3], nuevo["semanas"], nuevo["suma"], nuevo["hasta"], nuevo["apuesta"]) == (2027, [50.0, 30.0, None], [], 0.0, "2026-12-27", None)


def test_manda_lo_que_llega_en_la_rama_y_no_entra_una_semana_que_no_ha_terminado(tmp_path):
    ruta = _fijo(tmp_path)
    _rama(tmp_path, x.LLUVIA, x.LLUEVE, x.SULLANA, {date(2026, 12, 21): 99.0, date(2026, 12, 28): 1.0, date(2027, 1, 4): 70.0, date(2027, 1, 11): 80.0})
    for corte, sale in ((date(2027, 1, 16), [70.0]), (date(2027, 1, 17), [70.0, 150.0])):
        ahora = _arma(tmp_path, corte, ruta)["ahora"]
        assert ahora["semanas"] == sale and ahora["lluvia"][1] == 10 + 10 + 99 + 1, "la semana corregida vale más que la que venía con el código"


def test_si_este_ano_pasa_la_raya_sigue_en_ahora_y_al_cerrar_pide_contar_otra_vez(tmp_path):
    """La frase firmada no puede decir «las cuatro veces» cuando ya son cinco."""
    ruta = _fijo(tmp_path)
    _rama(tmp_path, x.LLUVIA, x.LLUEVE, x.SULLANA, {d: v for d, v in _lluvia([2027], hasta=date(2027, 12, 27)).items() if d > ULTIMA})
    mayo, diciembre = (_arma(tmp_path, d, ruta) for d in (date(2027, 5, 31), date(2027, 12, 30)))
    assert [a["ano"] for a in diciembre["anos"]] == [2008, 2012] and mayo["ahora"]["suma"] == 680.0 and mayo["ahora"]["completa"]
    assert mayo["ahora"]["apuesta"] == {"primera": None, "segunda": None, "precio": None}, "ya corre, y todavía no se sabe"
    with pytest.raises(ValueError, match="2027.*falta volver a contar"):
        x.arma(tmp_path, date(2027, 12, 31), ruta)


# --- Lo que se escribió antes -------------------------------------------------------------------------------------------------

def _llega(anio, *por_mes, sin=0):
    """Toneladas por día de mayo a octubre. ``sin``: cuántos días de setiembre no informaron."""
    dias = [date(anio, 5, 1) + timedelta(days=k) for k in range(184)]
    return {d: float(por_mes[d.month - 5]) for d in dias if not (d.month == 9 and d.day <= sin)}


#: Los tres años de antes dan 100 en promedio, y ninguno es 100: usar uno solo se notaría.
PAREJO = {**_llega(2022, *[500] * 6), **_llega(2024, *[70] * 6), **_llega(2025, *[90] * 6), **_llega(2026, *[140] * 6)}
SECOS = [2022, 2024, 2025, 2026, 2027]


def _juzga(*por_mes, corte=date(2027, 10, 31), **mas):
    sale = x.apuesta({**PAREJO, **_llega(2027, *por_mes, **mas)}, 2027, SECOS, corte)
    return [v and (v["sale"], v["cumple"]) for v in sale.values()]


def test_lo_escrito_se_cumple_con_veinte_por_ciento_menos_y_no_con_diecinueve():
    assert _juzga(100, 100, 100, 80, 80, 100) == [(-20.0, True), (-10.0, False)]
    assert _juzga(100, 100, 100, 81, 81, 100)[0] == (-19.0, False)


def test_si_el_limon_falta_desde_mayo_solo_lo_ve_la_segunda_medida():
    """Si la lluvia de noviembre adelanta la falta, agosto contra mayo sale normal: por eso se escribió otra antes de tener un dato. Lo que falte desde setiembre no es suyo."""
    assert _juzga(60, 60, 70, 75, 80, 100) == [(pytest.approx(22.5, abs=0.5), False), (-40.0, True)]
    peor = x.apuesta({**PAREJO, **_llega(2027, 100, 90, 60, 80, 10, 10)}, 2027, SECOS, date(2027, 10, 31))["segunda"]
    assert peor["meses"] == [7, 8] and peor["sale"] == -30.0


def test_no_se_juzga_antes_de_tiempo_ni_con_medio_mes():
    assert _juzga(100, 100, 50, 50, 50, 50, corte=date(2027, 8, 30)) == [None, None]
    assert [bool(v) for v in _juzga(100, 100, 50, 50, 50, 50, corte=date(2027, 9, 29))] == [False, True]
    assert [bool(v) for v in _juzga(100, 100, 100, 50, 50, 50, corte=date(2027, 9, 30))] == [True, True]
    assert _juzga(100, 100, 100, 50, 50, 100, sin=6)[0] == (-50.0, True) and _juzga(100, 100, 100, 50, 50, 100, sin=7)[0] is None, "de 30 días, hacen falta 24"


def _precio(agosto, setiembre, dias=(27, 27)):
    """Soles por kilo desde el día 1 de cada mes."""
    return {date(2027, mes, n): v for mes, v, hasta in ((8, agosto, dias[0]), (9, setiembre, dias[1])) for n in range(1, hasta + 1)}


def test_la_apuesta_del_precio_pide_cuatro_soles_en_promedio():
    fin = date(2027, 9, 30)
    assert x.apuesta_del_precio(_precio(2.0, 6.0), 2027, fin) == {"pide": 4, "sale": 4.0, "cumple": True}
    assert x.apuesta_del_precio(_precio(3.0, 4.98), 2027, fin) == {"pide": 4, "sale": 3.99, "cumple": False}
    assert x.apuesta_del_precio({**_precio(5.0, 5.0), date(2027, 7, 31): 90.0, date(2026, 8, 1): 90.0}, 2027, fin)["sale"] == 5.0, "solo agosto y setiembre de ese año"


def test_la_apuesta_del_precio_no_se_juzga_antes_de_tiempo_ni_con_medio_mes():
    assert x.apuesta_del_precio(_precio(9.0, 9.0), 2027, date(2027, 9, 29)) is None
    assert x.apuesta_del_precio(_precio(9.0, 9.0, (15, 15)), 2027, date(2027, 9, 30)) and not x.apuesta_del_precio(_precio(9.0, 9.0, (14, 27)), 2027, date(2027, 9, 30))


def test_el_precio_se_juzga_en_soles_de_noviembre_de_2026(tmp_path):
    """Los precios de 2027 valen 10 % menos que los de noviembre de 2026: 4,40 son 4,00."""
    ruta, fin = _fijo(tmp_path), date(2027, 9, 30)
    _rama(tmp_path, x.LLUVIA, x.LLUEVE, x.SULLANA, {d: v for d, v in _lluvia([2027], hasta=fin).items() if d > ULTIMA})
    _rama(tmp_path, x.PRECIO, x.EN_BOLSA, x.LIMA, _precio(4.4, 4.4))
    _rama(tmp_path, "bcrp-ipc.csv.gz", "ipc.lima", "15", {date(2026, 11, 1): 100.0, **{date(2027, m, 1): 110.0 for m in (8, 9)}})
    assert _arma(tmp_path, fin, ruta)["ahora"]["apuesta"]["precio"] == {"pide": 4, "sale": 4.0, "cumple": True}


def test_lo_que_costo_cada_ano_se_calla_cuando_falta_contar_uno(tmp_path):
    ruta = _fijo(tmp_path)
    va, calla = (_arma(tmp_path, d, ruta)["precio"] for d in (date(2027, 12, 30), date(2027, 12, 31)))
    assert (va["pide"], va["anos"][0], "hasta" in va, calla) == (4, {"ano": 2012, "soles": 5.0}, False, None)


# --- El Banco Central ---------------------------------------------------------------------------------------------------------

def _bcrp(*valores, nombre=x.NOMBRE, meses=("Ago", "Sep", "Oct", "Nov", "Dic")):
    return {"config": {"series": [{"name": nombre}]}, "periods": [{"name": f"{m}.2026", "values": [v]} for m, v in zip(meses, valores)]}


def test_la_cosecha_llega_por_mes_y_los_ultimos_pueden_faltar():
    salen = x.filas(_bcrp("24.9", "23.9", "24.7", "n.d.", "n.d."))
    assert [(k.fecha, d.valor, d.publicado) for k, d in salen.items()] == [("2026-08-01", 24.9, "2026-10-15"), ("2026-09-01", 23.9, "2026-11-15"), ("2026-10-01", 24.7, "2026-12-15")]
    for malo, dice in ((_bcrp("1", "n.d.", "3"), "falta un mes"), (_bcrp("n.d."), "falta un mes"), (_bcrp("1", nombre="Papa"), "se pidió la cosecha de limón"), (_bcrp("1", "2", meses=("Sep", "Ago")), "en desorden")):
        with pytest.raises(FuenteCambio, match=dice):
            x.filas(malo)


def test_la_cosecha_nueva_del_banco_entra_en_el_ano_que_corre(tmp_path):
    ruta = _fijo(tmp_path)
    _rama(tmp_path, f"{x.COSECHA}.csv.gz", x.SERIE, x.PAIS, {date(2027, 1, 1): 12.34, date(2026, 11, 1): 29.0})
    assert _arma(tmp_path, date(2027, 3, 31), ruta)["ahora"]["cosecha"][:2] == [12.3, None]


def test_si_el_banco_cambia_de_unidad_se_detiene_y_si_corrige_un_mes_no(tmp_path):
    ruta, meses = _fijo(tmp_path), [date(2026, m, 1) for m in range(1, 11)]
    _rama(tmp_path, f"{x.COSECHA}.csv.gz", x.SERIE, x.PAIS, {m: 30.0 for m in meses} | {date(2026, 5, 1): 90.0})
    assert _arma(tmp_path, date(2026, 12, 30), ruta)["ahora"]["cosecha"][4] == 90.0
    _rama(tmp_path, f"{x.COSECHA}.csv.gz", x.SERIE, x.PAIS, {m: 30000.0 for m in meses})
    with pytest.raises(FuenteCambio, match="multiplicada por 1e"):
        x.arma(tmp_path, date(2026, 12, 30), ruta)


# --- Lo firmado ---------------------------------------------------------------------------------------------------------------

def test_lo_que_viene_con_el_codigo_da_los_seis_anos_y_en_los_seis_setiembre_fue_el_peor_mes(tmp_path):
    """642, 531, 528, 659, 1 095 y 853 mm con la lluvia de todos los cultivos; con la de los campos de limón, que es la que la ronda guarda, unos pocos menos. Ningún año seco se acerca a la raya."""
    r = _arma(tmp_path, date(2026, 12, 31), x.FIJO)
    assert [a["ano"] for a in r["anos"]] == [2001, 2002, 2008, 2012, 2017, 2023] and r["secos"]["anos"] == 20 and r["secos"]["frase"]
    assert all(abs(a["semanas"][-1] / otro - 1) < 0.04 for a, otro in zip(r["anos"], (642, 531, 528, 659, 1095, 853))) and r["secos"]["semanas"][-1] < 330
    peor = [min(range(12), key=lambda m: a["cosecha"][m] / a["usual"][m]) + 1 for a in r["anos"]]
    assert peor == [9] * 6


def test_la_cosecha_del_inei_y_la_del_banco_empalman():
    """Son dos fuentes de la misma cosecha. Aquí está lo que el INEI publicó de 2007, el primer año del Banco Central: si una fuera de otra cosa, 2001 y 2002 no se podrían comparar."""
    fijo = json.loads(x.FIJO.read_text(encoding="utf-8"))["cosecha"]
    banco = x._seguidos(fijo)
    inei = {date(2007, m, 1): v for m, v in enumerate((28.5, 29.8, 32.3, 25.1, 25.0, 22.7, 19.3, 15.9, 16.0, 16.2, 17.6), 1)}
    assert min(banco) == date(2000, 1, 1) and max(abs(banco[m] / v - 1) for m, v in inei.items()) < 0.03


def test_la_frase_del_precio_dice_lo_que_costo_cada_ano(tmp_path):
    """Las dos puntas de cada grupo salen de las cifras de al lado, y los años de lluvia son los que elige la regla."""
    r = _arma(tmp_path, date(2026, 12, 31), x.FIJO)
    costo = {a["ano"]: a["soles"] for a in r["precio"]["anos"]}
    mojados = [costo.pop(a["ano"]) for a in r["anos"] if a["ano"] in costo]
    assert (len(mojados), round(min(mojados)), round(max(mojados)), len(costo)) == (3, 5, 11, 10)
    assert (min(costo.values()), max(costo.values())) == (pytest.approx(1.5, abs=0.06), pytest.approx(3.6, abs=0.06))
    assert "de 5 a 11 soles" in r["precio"]["frase"] and "En otros diez años desde 2013 costó de 1,5 a 3,6" in r["precio"]["frase"]
