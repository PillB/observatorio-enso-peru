"""Cuántos meses seguidos lleva cálido el mar de la costa. El ICEN es el archivo del IGP con datos hasta agosto de 2026 (``igp-icen.txt``), con los dos meses que dio después puestos a
mano. Cuánto duraron los otros lo contó aparte el hilo de expertos: 17 meses 1957-58, 1982-83 y 1997-98, 14 el de 2015-16 y 12 el de 2023-24."""

from datetime import date
from pathlib import Path

import pytest

from enso.feeds import peru
from enso.cadenas import datos_calido as c
from enso.cadenas.refresco import FuenteCambio

HOY = date(2027, 1, 1)
#: Lo que publicó el IGP hasta octubre de 2026, desde el mes en que empezó.
ESTE = {"2026-02": 0.42, "2026-03": 0.96, "2026-04": 1.34, "2026-05": 1.98, "2026-06": 2.66, "2026-07": 3.38, "2026-08": 3.98, "2026-09": 4.5, "2026-10": 5.08}


def _icen(**mas):
    del_igp = {x["period"]: x["value"] for x in peru.parse_icen_txt((Path(__file__).parent / "fixtures" / "sources" / "igp-icen.txt").read_text(encoding="latin-1")).data}
    return c.serie({"data": [{"period": k, "value": v} for k, v in {**del_igp, **ESTE, **{k.replace("_", "-")[1:]: v for k, v in mas.items()}}.items()]})


def _dice(termina, hoy=HOY, **mas):
    return c.calido(_icen(**mas), termina, 2027, hoy)["dice"]


def test_los_mas_largos_son_los_que_se_contaron_aparte():
    duraron = {f"{r.desde:%Y-%m}": r.meses for r in c.rachas(_icen())}
    assert {k: duraron[k] for k in ("1957-03", "1982-07", "1997-04", "2015-04", "2023-03", "2026-03")} == {"1957-03": 17, "1982-07": 17, "1997-04": 17, "2015-04": 14, "2023-03": 12, "2026-03": 8}
    assert max(duraron.values()) == 17


LARGOS, DICIEMBRE = "los más largos desde 1950 duraron 17.", " Si llegara a diciembre serían 22, y ninguno duró tanto."


def test_hoy_se_dice_la_frase_que_se_firmo():
    """Copiada de ``meses-calidos-validacion.md``."""
    x = c.calido(_icen(), ["2027-07", "2027-08"], 2027, HOY)
    assert x["dice"] == ("Frente a la costa, el mar llevaba 8 meses seguidos cálido en octubre. Si acaba en julio o agosto, como espera el ENFEN, serían 17 o 18; los más largos desde 1950 duraron 17. "
                         "Si llegara a diciembre serían 22, y ninguno duró tanto.")
    assert (x["desde"], x["hasta"], x["meses"], x["siSigue"]) == ("2026-03", "2026-10", 8, {"mes": "2027-12", "meses": 22})
    assert x["siAcaba"] == [{"mes": "2027-07", "meses": 17}, {"mes": "2027-08", "meses": 18}] and x["masLargos"] == {"meses": 17, "desde": ["1957-03", "1982-07", "1997-04"]}


@pytest.mark.parametrize("termina, sigue", [
    (["2027-06", "2027-06"], f" Si acaba en junio, como espera el ENFEN, serían 16; {LARGOS}{DICIEMBRE}"), (["2027-06", "2027-08"], f" Si acaba entre junio y agosto, como espera el ENFEN, serían de 16 a 18; {LARGOS}{DICIEMBRE}"),
    (None, f" L{LARGOS[1:]}{DICIEMBRE}"), (["2026-11", "2026-12"], f" L{LARGOS[1:]}{DICIEMBRE}"), (["2027-11", "2027-12"], f" Si acaba en noviembre o diciembre, como espera el ENFEN, serían 21 o 22; {LARGOS}")])
def test_la_frase_cambia_con_lo_que_dice_el_enfen(termina, sigue):
    """De un mes que ya pasó no se dice «si acaba», y si el ENFEN espera diciembre no se repite. Cuánto duraron los más largos va siempre."""
    assert _dice(termina) == "Frente a la costa, el mar llevaba 8 meses seguidos cálido en octubre." + sigue


def test_el_mes_en_que_acabaria_vale_hasta_que_termina():
    assert "Si acaba en julio o agosto" in _dice(["2027-07", "2027-08"], date(2027, 8, 31), **_hasta(2027, 6)) and "Si acaba" not in _dice(["2027-07", "2027-08"], date(2027, 9, 1), **_hasta(2027, 6))


def test_cada_mes_que_llega_la_cuenta_cambia_sola():
    assert _dice(["2027-07", "2027-08"], _2026_11=5.0).startswith("Frente a la costa, el mar llevaba 9 meses seguidos cálido en noviembre. Si acaba en julio o agosto, como espera el ENFEN, serían 17 o 18;")


def _hasta(ano, mes):
    """Este, cálido hasta ese mes."""
    sale, m = {}, date(2026, 11, 1)
    while m <= date(ano, mes, 1):
        sale[f"_{m:%Y_%m}"], m = 1.0, c.mas(m, 1)
    return sale


@pytest.mark.parametrize("corta, sigue", [("_2027_04", " Si llegara a diciembre serían 8."), ("_2026_03", DICIEMBRE.replace("22", "21")), ("_2026_05", " Si llegara a diciembre serían 19."), ("_2026_04", DICIEMBRE.replace("22", "20"))])
def test_ninguno_duro_tanto_solo_con_veinte_meses_o_mas(corta, sigue):
    """Con 18 o 19 el orden cambia con el corte: a 1997-98 le faltó una centésima para durar 18."""
    assert _dice(None, date(2027, 9, 1), **{**_hasta(2027, 7), corta: 0.5}).endswith(f"L{LARGOS[1:]}{sigue}")


def test_en_diciembre_ya_no_se_dice_si_llegara_a_diciembre():
    assert _dice(None, date(2027, 12, 1), **_hasta(2027, 9)) == f"Frente a la costa, el mar llevaba 19 meses seguidos cálido en setiembre. L{LARGOS[1:]}"


def test_si_el_igp_corrige_los_de_antes_lo_firmado_ya_no_vale():
    with pytest.raises(FuenteCambio, match="el más largo desde 1951 dura 18 meses y la frase se firmó con 17"):
        _dice(None, _1998_09=0.51)


@pytest.mark.parametrize("hoy, mas", [(HOY, {"_2026_11": 0.5}), (HOY, {"_2026_08": 0.5}), (date(2027, 3, 1), {})])
def test_se_calla_si_se_corto_si_recien_empieza_o_si_el_igp_se_atraso(hoy, mas):
    """Medio grado justo no es cálido. Octubre vale hasta el 28 de febrero."""
    assert c.calido(_icen(**mas), None, 2027, hoy) is None
    assert c.calido(_icen(), None, 2027, date(2027, 2, 28))


def test_un_mes_que_falta_no_parte_la_cuenta_en_dos():
    for datos, dice in (([{"period": "2026-01", "value": 1}, {"period": "2026-02", "value": None}, {"period": "2026-03", "value": 1}], "le faltan meses entre 2026-01 y 2026-03"), ([], "ya no trae el ICEN")):
        with pytest.raises(FuenteCambio, match=dice):
            c.serie({"data": datos})
