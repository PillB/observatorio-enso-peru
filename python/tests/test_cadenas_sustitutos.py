"""Lo que se come en lugar de la papa. Precios y toneladas inventados, y las cuentas hechas a mano."""

import csv
import gzip
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import sustitutos as s  # noqa: E402

CORTE = date(2026, 12, 30)
CUATRO = (date(2026, 11, 30), date(2026, 12, 27))
#: Lo que de verdad pasó en diciembre de 2026: soles por kilo y toneladas por semana.
DICIEMBRE = {"papa": (3.36, 11715), "camote": (1.23, 2334), "yuca": (1.69, 1283), "platano": (2.34, 5382), "olluco": (3.93, 590), "arroz": (2.65, None)}


def _visto(**cambia):
    return {a: s.Visto(kilo, t, (CORTE, kilo)) for a, (kilo, t) in {**DICIEMBRE, **cambia}.items()}


# --- Las palabras -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("veces", "dice"), [(1.99, "dos"), (2.05, "dos"), (2.06, "más de dos"), (2.72, "más de dos y medio"), (1.5, "uno y medio"), (2.94, "más de dos y medio"), (2.95, "tres"), (4.4, "más de cuatro")])
def test_los_kilos_de_medio_en_medio_y_hacia_abajo(veces, dice):
    assert s.cuantos(veces) == dice


@pytest.mark.parametrize(("cuales", "dice"), [([0.31, 0.34], "la tercera parte"), ([0.25, 0.28], "la cuarta parte"), ([0.19, 0.2], "la quinta parte"), ([0.26, 0.34], None), ([0.38, 0.39], None)])
def test_la_fraccion_tiene_que_quedarles_cerca_a_las_dos(cuales, dice):
    assert s.parte(cuales) == dice


def test_la_energia_es_la_de_lo_que_se_come():
    """Papa a 3,36: un kilo bota 150 gramos y deja 850 de 97 kcal, 824,5. Mil cuestan 4,08. El olluco va sin pelar: 620 kcal por 3,93."""
    v = _visto()
    assert [round(v[a].energia(s.COMIDAS[a]), 2) for a in ("papa", "camote", "yuca", "platano", "olluco", "arroz")] == [4.08, 1.28, 1.39, 1.54, 6.34, 0.74]


# --- Cada frase, mientras es cierta -----------------------------------------------------------------------------------------

def test_el_kilo():
    assert s._kilos(_visto(), "En diciembre") == "En diciembre, lo que costaba un kilo de papa al por mayor en Lima alcanzaba para dos de yuca o más de dos y medio de camote, y un kilo de cualquiera de los dos da más calorías que uno de papa."
    assert s._kilos(_visto(yuca=(2.3, 1)), "") is None, "para menos de kilo y medio no se dice"
    assert s._kilos(_visto(camote=(0.37, 1)), "") is None, "nueve kilos ya no es un número de esta frase"


def test_las_mismas_calorias():
    assert s._energia(_visto()) == "Con yuca o camote, las mismas calorías cuestan cerca de la tercera parte que con papa"
    assert s._energia(_visto(yuca=(2.2, 1))) == "Con yuca o camote, las mismas calorías cuestan menos de la mitad que con papa"


def test_un_kilo_de_cualquiera_de_los_dos_da_mas_calorias_que_uno_de_papa():
    """La frase lo dice siempre: tiene que ser cierto con lo que se bota al pelar, y también pelando la yuca y el camote el doble de mal."""
    papa = s.COMIDAS["papa"]
    for a in s.RAICES:
        c = s.COMIDAS[a]
        assert c.kcal * (1 - c.bota) > 1.1 * papa.kcal * (1 - papa.bota)


@pytest.mark.parametrize(("x", "dice"), [(2648, "2600"), (9949, "9900"), (9950, "10.000"), (11715, "11.700")])
def test_las_toneladas_se_escriben_como_en_todo_el_tablero(x, dice):
    assert s.miles(x) == dice


def test_el_arroz_se_nombra_solo_si_cuesta_menos_que_los_dos():
    """Por mil calorías el camote cuesta 1,28: el arroz empata a 4,58 el kilo."""
    assert s._arroz(_visto()) == "Por las mismas calorías, el arroz cuesta menos que los dos."
    assert s._arroz(_visto(arroz=(4.57, None))) and s._arroz(_visto(arroz=(4.59, None))) is None


def test_nunca_que_es_mas_barato_sin_decir_que_no_alcanza():
    """Con 1 400 toneladas menos, las dos tendrían que traer la cuarta parte más: eso ya pasó, y entonces no se dice nada."""
    dice = s._frases(_visto(), "En diciembre", 2648, 4046)
    assert dice["titular"] == "Con yuca o camote, las mismas calorías cuestan cerca de la tercera parte que con papa, pero entre los dos no alcanzan para cubrir la papa que falta."
    assert dice["energia"] == "Con yuca o camote, las mismas calorías cuestan cerca de la tercera parte que con papa." and all(dice.values())
    assert s._frases(_visto(), "En diciembre", 1400, 5000) is None


def test_el_olluco_se_compara_sin_botar_nada():
    """La papa pelada a 3,36 son 4,08; el olluco empata con 4,08 × 0,62 = 2,53 por kilo."""
    assert s._olluco(_visto(olluco=(2.54, 1))) == "Por las mismas calorías, el olluco cuesta más que la papa." and s._olluco(_visto(olluco=(2.52, 1))) is None


def test_no_alcanzan_solo_si_pedirian_mas_que_nunca():
    """Faltan 2 648 y de los dos llegaron 3 617: 73 % más por kilo. Por energía, 57 % más: 5 692 en total. Ese es el que se compara con lo más que llegó."""
    dice = s._no_alcanzan(_visto(), "En diciembre", 2648, 4046)
    assert dice == ("El camote y la yuca no alcanzan para cubrir la papa que falta. En diciembre llegaron a Lima cada semana 2600 toneladas menos de papa que lo usual. "
                    "Del camote y la yuca juntos llegaron 3600, que ya se consumen. Como tienen más calorías que la papa, bastaría que llegaran 5700, pero lo más que ha llegado en cuatro semanas, desde 2019, es 4000 por semana.")
    assert s._no_alcanzan(_visto(), "", 2648, 5690) is not None and s._no_alcanzan(_visto(), "", 2648, 5694) is None


@pytest.mark.parametrize(("cambia", "falta", "sale"), [({}, 1436, False), ({}, 1437, True), ({"camote": (1.97, 1)}, 2648, False), ({"yuca": (2.49, 1)}, 2648, False), ({"yuca": (2.47, 1), "camote": (1.96, 1)}, 2648, True)])
def test_sale_si_falta_papa_y_si_las_dos_cuestan_menos_de_la_mitad(cambia, falta, sale):
    assert s._conviene(_visto(**cambia), falta, 14362) is sale


# --- De los archivos al documento -------------------------------------------------------------------------------------------

def _escribe(carpeta, archivo, serie, lugar, de_cada):
    with gzip.open(carpeta / archivo, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *([f"{serie}.{a}", lugar, d, v, d] for a, dias in de_cada.items() for d, v in dias.items())])


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    """Cinco años con 14 000 toneladas de papa por semana y las cuatro últimas, 11 200. Camote 2 100 y yuca 1 400; en una racha de 2023, el doble de yuca."""
    monkeypatch.setattr(s.crecimiento, "carga", lambda carpeta: {})
    dias = [date(2019, 1, 7) + timedelta(days=n) for n in range((CORTE - date(2019, 1, 7)).days + 3)]
    def llega(a, d):
        fijo = {"papa": 1600 if d >= CUATRO[0] else 2000, "camote": 300, "yuca": 400 if date(2023, 5, 1) <= d <= date(2023, 5, 28) else 200}
        return fijo.get(a, 100)
    def cuesta(a, d):
        return DICIEMBRE[a][0] if CUATRO[0] <= d <= CUATRO[1] else 9.0
    _escribe(tmp_path, "siea-ingreso.csv.gz", "ingreso", "lima-mayor", {c.llega: {d: llega(a, d) for d in dias} for a, c in s.COMIDAS.items() if c.llega})
    _escribe(tmp_path, "siea-precio-lima.csv.gz", "precio-mayor", "lima-mayor", {c.precio: {d: cuesta(a, d) for d in dias if d.weekday() < 6} for a, c in s.COMIDAS.items()})
    return tmp_path


def test_lo_que_entrega(carpeta):
    (x,) = s.arma(carpeta, CORTE, "quien valida")["sustitutos"]
    assert (x["desde"], x["hasta"], x["evidencia"], x["firma"]) == ("2026-11-30", "2026-12-27", "cuenta", "quien valida")
    assert x["recomienda"]["fecha"] == "2026-12-15" and {*x["recomienda"]["comidas"]} < {c["id"] for c in x["comidas"]}
    assert x["falta"] == {"toneladas": 2800, "usual": 14000, "bastaria": 5670, "record": {"toneladas": 4900, "hasta": "2023-05-28"}}
    assert x["comidas"][1] == {"id": "camote", "nombre": "Camote", "kilo": 1.23, "energia": 1.28, "kcal": 116, "bota": 17, "toneladas": 2100, "ultimo": {"fecha": "2026-12-30", "valor": 9.0}}
    assert [c["toneladas"] for c in x["comidas"]] == [11200, 2100, 1400, 700, 700, None], "las del arroz son solo las de un mercado"


def test_las_frases_que_entrega(carpeta):
    frases = s.arma(carpeta, CORTE, "quien valida")["sustitutos"][0]["frases"]
    assert all(frases.values()) and "el arroz" in frases["arroz"] and frases["titular"].endswith("no alcanzan para cubrir la papa que falta.")
    assert frases["falta"].endswith("2800 toneladas menos de papa que lo usual. Del camote y la yuca juntos llegaron 3500, que ya se consumen. Como tienen más calorías que la papa, "
                                     "bastaría que llegaran 5700, pero lo más que ha llegado en cuatro semanas, desde 2019, es 4900 por semana.")
    assert frases["kilo"].startswith("Del 30 de noviembre al 27 de diciembre, ")


def test_sin_firma_o_sin_falta_no_sale_nada(carpeta):
    assert s.arma(carpeta, CORTE, None) == {"sustitutos": []}
    assert s.arma(carpeta, date(2026, 11, 25), "quien valida") == {"sustitutos": []}
    assert s.hasta_cuando(carpeta, date(2026, 11, 25)) == "2026-11-22", "aunque no salga nada, se sabe hasta cuándo se miró"


def test_sin_tres_anios_de_historia_no_se_sabe_si_falta(carpeta):
    assert s.arma(carpeta, date(2020, 3, 4), "quien valida") == {"sustitutos": []} and s.hasta_cuando(carpeta, date(2020, 3, 4)) == "2020-03-01"


def test_si_no_es_bastante_mas_barato_no_sale_nada(carpeta, monkeypatch):
    """La yuca cuesta 34 % de lo que cuesta la papa: con la raya en un tercio, ya no."""
    monkeypatch.setattr(s, "CONVIENE", 1 / 3)
    assert s.arma(carpeta, CORTE, "quien valida") == {"sustitutos": []}


def test_si_los_otros_alcanzan_no_sale_nada(carpeta, monkeypatch):
    monkeypatch.setattr(s, "record", lambda llega: (9999.0, date(2023, 5, 28)))
    assert s.arma(carpeta, CORTE, "quien valida") == {"sustitutos": []}


def test_las_cuatro_semanas_son_enteras_y_seguidas():
    """Si de una no se sabe la yuca, se usan las cuatro de antes."""
    lunes = [date(2026, 11, 2) + timedelta(days=7 * n) for n in range(8)]
    llega = {"papa": dict.fromkeys(lunes, 1.0), "yuca": {d: None if d == date(2026, 12, 21) else 1.0 for d in lunes}}
    assert s.las_ultimas(llega) == lunes[3:7]
    llega["yuca"][date(2026, 12, 7)] = None
    assert s.las_ultimas(llega) == lunes[1:5]
