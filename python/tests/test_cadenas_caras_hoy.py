"""Qué se dice al lado de un alimento que lleva un mes al doble de lo usual. Precios inventados: un sol todas las semanas, y tres desde el lunes que se pida."""

import csv
import gzip
import json
import math
import re
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import caras_hoy as c  # noqa: E402
from enso.cadenas import temporadas_caras as tc  # noqa: E402

CORTE, DOMINGO, SEMANA = date(2026, 12, 30), date(2026, 12, 27), timedelta(days=7)
ULTIMO = DOMINGO - timedelta(days=6)
FIRMADO = json.loads(c.CUENTA.read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def pocas(monkeypatch):
    """Tres de las otras verduras bastan, y no treinta y una."""
    monkeypatch.setattr(c, "OTRAS", ("apio", "nabo", "poro"))


def _carpeta(tmp_path, **desde):
    """De cada alimento, el precio desde un lunes: ``papa=[(lunes, 3.0), (otro, 1.2)]``."""
    lunes = [tc.DE_SIEA + k * SEMANA for k in range((DOMINGO - tc.DE_SIEA).days // 7 + 1)]
    def precio(a, d):
        return next((v for dia, v in reversed(desde.get(a.replace("-", "_"), [])) if d >= dia), 1.0)
    for nombre, filas in (("siea-precio-lima", [(f"precio-mayor.{a}", "lima-mayor", x + n * timedelta(days=1), precio(a, x)) for a in (*c.OTRAS, *c.ALIMENTOS) for x in lunes for n in range(3)]),
                          ("bcrp-ipc", [("ipc.lima", "PE", date(a, m, 1), 100.0) for a in range(2018, 2027) for m in range(1, 13)])):
        with gzip.open(tmp_path / f"{nombre}.csv.gz", "wt", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *([s, lugar, d, v, d] for s, lugar, d, v in filas)])
    return tmp_path


def _hace(semanas):
    return ULTIMO - semanas * SEMANA


def _salen(carpeta, **mas):
    return {x["id"]: x for x in c.arma(carpeta, CORTE, **mas)["caras"]}


def test_sale_el_que_lleva_un_mes_al_doble_y_dice_desde_cuando_y_hasta_cuando_vale(tmp_path):
    """Al triple desde el 30 de noviembre: con dos semanas de las cuatro, el promedio llega al doble la del 7 de diciembre."""
    sale = _salen(_carpeta(tmp_path, papa=[(date(2026, 11, 30), 3.0)], zanahoria=[(date(2026, 11, 30), 3.0)], apio=[(date(2026, 11, 30), 3.0)], tomate=[(date(2026, 11, 30), 1.9)]))
    assert [*sale] == ["papa", "zanahoria"], "del apio la página no muestra el precio, y el tomate no llegó al doble"
    papa = sale["papa"]
    assert (papa["desde"], papa["seisMeses"], papa["hasta"], papa["nodo"], papa["evidencia"]) == ("2026-12-07", "2027-06-07", "2026-12-27", "precio-papa", "cuenta")
    assert papa["todas"] == FIRMADO["todas"] and papa["firma"] == FIRMADO["firma"] and papa["frases"] == FIRMADO["frases"]


def test_si_ya_habia_estado_cara_otro_ano_habla_de_la_de_ahora(tmp_path):
    assert _salen(_carpeta(tmp_path, papa=[(date(2023, 3, 6), 3.0), (date(2023, 5, 1), 1.0), (_hace(3), 3.0)]))["papa"]["desde"] == str(_hace(2))


def test_la_frase_de_los_que_tardan_en_crecer_va_con_los_que_tardan(tmp_path):
    sale = _salen(_carpeta(tmp_path, **{a: [(_hace(3), 3.0)] for a in ("papa", "cebolla", "tomate", "zanahoria")}))
    assert {a: (x["lentas"] is None, x["frases"]["lentas"] is None) for a, x in sale.items()} == {"papa": (False, False), "cebolla": (False, False), "tomate": (False, False), "zanahoria": (True, True)}


def test_el_limon_nunca(tmp_path):
    """Volvió y a los seis meses estaba a tres o cuatro veces lo usual, las dos veces que siguió a las lluvias."""
    assert _salen(_carpeta(tmp_path, limon=[(_hace(3), 9.0)])) == {}


@pytest.mark.parametrize(("ahora", "sale"), [(1.25, False), (1.3, True)])
def test_cuando_vuelve_deja_de_salir(tmp_path, ahora, sale):
    """Estuvo diez semanas al triple y lleva cuatro a ``ahora``."""
    assert bool(_salen(_carpeta(tmp_path, papa=[(_hace(13), 3.0), (_hace(3), ahora)]))) is sale


@pytest.mark.parametrize(("hace", "sale"), [(25, True), (26, False)])
def test_a_los_seis_meses_deja_de_salir(tmp_path, hace, sale):
    """Llegó al doble hace tantas semanas, y sigue. Lo que se contó es hasta seis meses."""
    assert bool(_salen(_carpeta(tmp_path, papa=[(_hace(hace + 1), 3.0)]))) is sale


@pytest.mark.parametrize(("cuantas", "sale"), [(2, True), (3, False)])
def test_si_este_ano_no_se_parece_a_los_otros_la_frase_se_va(tmp_path, cuantas, sale):
    """A las 13 semanas siguen al triple, sobre las 2,05 de la banda. Que dos de dos queden fuera pasa por azar 4 veces de cada 100; tres de tres, menos de una."""
    carpeta = _carpeta(tmp_path, papa=[(_hace(3), 3.0)], **{a: [(_hace(15), 3.0)] for a in ("apio", "nabo", "poro")[:cuantas]})
    if sale:
        assert [*_salen(carpeta)] == ["papa"]
    else:
        with pytest.raises(c.YaNoCabe, match="a las 13 semanas, 0 de 3.*salió de la pantalla"):
            c.arma(carpeta, CORTE)


def test_se_vigila_tambien_a_las_26_y_solo_lo_que_empezo_desde_julio(tmp_path):
    def con(despues, dia):
        return [tc.Temporada("x", dia, 2.0, (*despues, math.nan))] * 3
    julio, antes = date(2026, 7, 6), date(2026, 6, 29)
    assert c.vigila(con((1.0, 3.0), julio), FIRMADO["banda"]).startswith("a las 26 semanas, 0 de 3") and c.vigila(con((1.0, 1.0), julio), FIRMADO["banda"]) is None
    assert c.vigila([], FIRMADO["banda"]) is None, "antes de que alguna cumpla no hay nada que mirar"
    assert c.DESDE > tc.EXAMEN[1] >= antes, "lo que ya está en la cuenta no se vigila"
    viejas = {a: [(antes - SEMANA, 3.0)] for a in ("apio", "nabo", "poro")}
    assert _salen(_carpeta(tmp_path, **viejas)) == {}, "empezaron el 29 de junio, siguen al triple y no frenan nada"


@pytest.mark.parametrize(("cambia", "dice"), [({"firma": None}, "firma"), ({"frases": None}, "frases"), ({"hecha": "2025-11-25"}, "volver a contar")])
def test_sin_firma_sin_frases_o_con_la_cuenta_vieja_no_sale(tmp_path, cambia, dice):
    (tmp_path / "cuenta.json").write_text(json.dumps(FIRMADO | cambia), encoding="utf-8")
    with pytest.raises(ValueError, match=dice):
        c.arma(tmp_path, CORTE, tmp_path / "cuenta.json")


def test_el_ultimo_domingo_es_el_de_la_semana_que_ya_termino():
    assert [str(c.hasta_cuando(date(2026, 12, d))) for d in (26, 27, 28)] == ["2026-12-20", "2026-12-27", "2026-12-27"]


# --- Lo firmado -------------------------------------------------------------------------------------------------------------

def _numeros(frase):
    return [float(n.replace(",", ".")) for n in re.findall(r"\d+(?:,\d+)?", frase)]


def test_las_frases_firmadas_dicen_las_cifras_de_al_lado():
    todas, lentas, frases = FIRMADO["todas"], FIRMADO["lentas"], FIRMADO["frases"]
    assert _numeros(frases["todas"]) == [todas["casos"], todas["alDoble"]] and "la mitad" in frases["todas"] and 0.5 <= todas["usualOMenos"] / todas["casos"] < 0.55
    assert _numeros(frases["lentas"]) == [lentas["casos"], lentas["hastaUnCuarto"], lentas["alDoble"], lentas["aLosTresMeses"]] and "un cuarto más" in frases["lentas"] and tc.VOLVIO == 1.25
    assert not [a for a in c.ALIMENTOS if a in " ".join(frases.values()).lower()], "ninguna nombra a los de la página"


def test_la_frase_de_el_nino_dice_de_cuantas_y_que_casi_todas_eran_con_uno_mas_debil():
    nino, frase = FIRMADO["conNino"], FIRMADO["frases"]["nino"]
    assert _numeros(frase) == [nino["casos"], FIRMADO["todas"]["casos"], nino["usualOMenos"]] and "más débil que el de ahora" in frase


def test_la_cuenta_dice_cuantas_volvieron_y_cuantas_siguen_y_aparte_las_que_tardan():
    def t(a, tres, seis):
        return tc.Temporada(a, date(2020, 1, 6), 2.0, (tres, seis, math.nan))
    ts = [t("papa", 1.58, 1.0), t("apio", 1.9, 1.25), t("yuca", 1.2, 2.0), t("nabo", 9.0, 1.01), t("nabo", 9.0, 0.5), t("nabo", 9.0, math.nan)]
    assert c.cuenta(ts) == {"todas": {"casos": 5, "usualOMenos": 2, "alDoble": 1}, "conNino": {"casos": 0, "usualOMenos": 0}, "lentas": {"casos": 3, "hastaUnCuarto": 2, "alDoble": 1, "aLosTresMeses": 1.5}}


@pytest.mark.parametrize(("empieza", "habia"), [
    (date(2023, 9, 4), False),  # El Niño estaba cuando empezó, pero a los seis meses, el 4 de marzo de 2024, ya había terminado
    (date(2023, 8, 28), True),  # seis meses después es 26 de febrero: el último mes
    (date(2022, 8, 29), False), (date(2022, 9, 5), True),  # 27 de febrero y 6 de marzo de 2023: no había cuando empezó, y a los seis meses sí
    (date(2026, 6, 29), True),  # el de ahora no ha terminado
    (date(2019, 7, 1), False)])
def test_con_el_nino_cuenta_el_que_lo_tenia_a_los_seis_meses_y_no_al_empezar(empieza, habia):
    t = tc.Temporada("papa", empieza, 2.0, (1.5, 0.8, math.nan))
    assert c.con_nino(t) is habia and c.cuenta([t] * 3)["conNino"] == ({"casos": 3, "usualOMenos": 3} if habia else {"casos": 0, "usualOMenos": 0})


def test_contar_otra_vez_borra_las_frases_y_la_firma_y_la_banda_no_mira_el_examen(tmp_path, monkeypatch):
    """Las de la primera cuenta quedaron todas a 1 y las del examen, a 3: la banda, que se escribió antes, no las ve."""
    primeras = [tc.Temporada("papa", date(2020, 1, 6), 2.0, (1.0, 1.0, 1.0))] * 9
    despues = [tc.Temporada("papa", date(2026, 1, 5), 2.0, (3.0, 3.0, 3.0))] * 9
    monkeypatch.setattr(c, "CUENTA", tmp_path / "nueva.json")
    monkeypatch.setattr(c, "lee", lambda carpeta, hasta: [1])
    monkeypatch.setattr(c, "temporadas", lambda p: primeras + despues)
    assert c.main(["x"]) == 0 and c.main([]) == 2
    nueva = json.loads((tmp_path / "nueva.json").read_text(encoding="utf-8"))
    assert (nueva["frases"], nueva["firma"], nueva["todas"]["casos"], nueva["banda"]) == (None, None, 18, {"13": [1.0, 1.0], "26": [1.0, 1.0]})
