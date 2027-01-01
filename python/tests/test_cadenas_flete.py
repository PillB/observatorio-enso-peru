"""El costo del diésel por kilo: la cuenta contra números hechos a mano y contra la del Ministerio, que llega por otro camino."""

from __future__ import annotations

import csv
import gzip
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from enso.cadenas import flete

RUTAS = flete.rutas(Path(flete.__file__).parents[1] / "data" / "cadenas" / "rutas-a-lima.csv")
ANTES, HOY = ("2026-02-04", 14.49), ("2026-12-30", 21.1)
#: S/ por tonelada desde Lima (DS 020-2021-MTC, anexo II).
MTC = {"0401": 255.37, "0402": 204.28, "1201": 106.13, "1001": 132.98, "1101": 92.41, "1103": 113.31, "1505": 68.75, "1502": 76.19, "2006": 246.09, "1401": 185.94, "1207": 91.78, "0501": 158.09}


@pytest.mark.parametrize("origen", sorted(MTC))
def test_dos_caminos_dan_lo_mismo_el_consumo_del_camion_y_la_parte_del_combustible_que_usa_el_ministerio(origen):
    """El decreto le da al combustible 23,33 % del valor. En el primer semestre de 2021 el galón costó entre 11,61 y 13,69 soles en Lima (BCRP)."""
    menos, mas = flete.galones(RUTAS[origen, 1].km)
    assert menos <= 0.2333 * MTC[origen] / 13.69 and 0.2333 * MTC[origen] / 11.61 <= mas


def test_mil_kilometros_a_veinte_soles_hechos_a_mano():
    barato, caro = flete.centimos(1000, 20)
    assert barato == pytest.approx(1000 / 8.71 / 30 * 20 / 1.18 * 100 / 1000) and caro == pytest.approx(2000 / 5.75 / 30 * 20 * 100 / 1000)
    assert (round(barato, 2), round(caro, 2)) == (6.49, 23.19)


#: Qué supuestos repitió quien firmó: rinde, toneladas, regreso e IGV. Con otros hay que pedir otra firma y ponerla aquí **al lado** de la anterior, no cambiar estos números.
FIRMADO = {"Validación, 1 de enero de 2027: la cuenta repetida a mano": ((5.75, 8.71), 30, (0, 1), 1.18)}


def test_la_firma_vale_solo_para_los_supuestos_que_se_repitieron():
    assert FIRMADO.get(flete.FIRMA) == (flete.RINDE, flete.CARGA, flete.REGRESO, flete.IGV), "cambió un supuesto: la cuenta se vuelve a firmar"


def test_la_vuelta_y_el_diesel_se_multiplican_y_no_solo_se_suman():
    v = flete.vuelta(1000, 1500, 10, 14)
    assert v == (pytest.approx(50), pytest.approx(40), pytest.approx(110)) and v.extra() == pytest.approx(20)
    assert flete.vuelta(1000, 1000, 10, 14).extra() == pytest.approx(0) and flete.vuelta(1000, 1500, 10, 10).extra() == pytest.approx(0)


def test_los_centimos_comparan_el_mismo_camion_en_los_dos_viajes():
    """Mil kilómetros a 10 soles: 3,24 céntimos el camión que gasta poco, 11,59 el que gasta mucho. Cruzarlos daría un rango que empieza bajo cero."""
    c = flete.agrega(1000, 1500, 10, 14)
    assert {k: (round(x.menos, 2), round(x.mas, 2)) for k, x in c.items()} == {"via": (1.62, 5.80), "diesel": (1.30, 4.64), "juntos": (3.57, 12.75)}
    assert flete.agrega(1000, 1500, 10, 8)["diesel"] == (pytest.approx(-2.3188, abs=1e-4), pytest.approx(-0.6487, abs=1e-4)), "con un diésel más barato, menos"


def test_solo_da_la_vuelta_quien_tiene_otra_ruta_por_otras_provincias():
    hay = {("A", 1): flete.Ruta(100, frozenset("AL")), ("A", 2): flete.Ruta(160, frozenset("ABL")), ("C", 1): flete.Ruta(100, frozenset("CL")), ("C", 2): flete.Ruta(120, frozenset("CL")),
           ("D", 1): flete.Ruta(100, frozenset("DL")), ("E", 1): flete.Ruta(100, frozenset("EL")), ("E", 2): flete.Ruta(90, frozenset("EFL"))}
    assert [p for p in "ACDE" if flete.da_la_vuelta(p, hay)] == ["A"]
    assert [x["lugar"] for x in flete.viajes("CADA", hay, ANTES, HOY)] == ["A"] and flete.viajes("CE", hay, ANTES, HOY) == []


def test_las_partes_que_se_muestran_suman_lo_que_se_muestra():
    todos = flete.viajes((p for p, _ in RUTAS), RUTAS, ANTES, HOY)
    assert len(todos) > 50 and all(v["via"] + v["diesel"] + v["extra"] == v["juntos"] for v in (x["pct"] for x in todos))


def test_un_origen_sin_ruta_detiene_la_cuenta():
    hay = {("A", 1): flete.Ruta(100, frozenset()), ("B", 1): flete.Ruta(300, frozenset())}
    assert flete.recorre({"A": 0.25, "B": 0.75}, hay) == 250
    with pytest.raises(ValueError, match="1602"):
        flete.recorre({"A": 0.9, "1602": 0.1}, hay)


def test_el_precio_de_antes_es_el_de_hace_un_anio_o_el_primero_que_hay():
    serie = [[(date(2025, 1, 1) + timedelta(days=7 * n)).isoformat(), 10 + n] for n in range(60)]
    assert flete.hace_un_anio(serie) == (serie[7][0], 17) and flete.hace_un_anio([["2026-02-04", None], *serie[50:]]) == (serie[50][0], 60)


def test_el_redondeo_va_hacia_afuera():
    assert flete._afuera(flete.Entre(0.29, 1.01)) == [0.2, 1.1] and flete._afuera(flete.Entre(0.3, 1.0)) == [0.3, 1.0]


@pytest.fixture
def carpeta(tmp_path):
    """Arequipa manda 30 toneladas y Huancayo 10 en el último año. Lo de un día antes y lo de un día después no cuenta, ni la fila del departamento entero."""
    (tmp_path / "rutas-a-lima.csv").write_text("origen,ruta,orden,provincia,km,vias,horas,tope\n0401,1,1,0401,600,,9,no\n0401,1,2,1501,400,,9,no\n0401,2,1,0801,1500,,9,no\n1201,1,1,1201,200,,4,no\n", encoding="utf-8")
    llego = (("0401", "2026-12-27", 30), ("1201", "2025-12-29", 10), ("04", "2026-12-27", 30), ("1201", "2025-12-28", 500), ("1201", "2026-12-28", 500))
    with gzip.open(tmp_path / "siea-origen.csv.gz", "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([("serie", "lugar", "fecha", "valor"), *((f"origen.{a}", *x) for a in flete.NOMBRES for x in llego)])
    (tmp_path / "diesel.json").write_text(json.dumps({"nodos": [{"id": "diesel", "hoy": {"valor": 20, "fecha": "2026-12-30"}, "serie": [["2026-02-04", 10], ["2026-12-30", 20]]}]}), encoding="utf-8")
    return tmp_path


def test_el_comando_pesa_cada_origen_por_lo_que_mando_el_ultimo_anio(carpeta):
    assert flete.main([str(carpeta), str(carpeta / "diesel.json"), str(carpeta / "sale.json")]) == 0
    sale = json.loads((carpeta / "sale.json").read_text(encoding="utf-8"))
    cebolla = next(e for e in sale["enlaces"] if e["id"] == "diesel>precio-cebolla")
    assert cebolla["km"] == 800 and cebolla["centimos"] == {"por10": [0.5, 1.9], "hoy": [5.1, 18.6]}
    assert cebolla["frase"] == "Con un camión de 30 toneladas, un diésel 10 % más caro agrega entre 0,5 y 1,9 céntimos al costo de traer un kilo de cebolla"
    assert sale["viajes"] == [{"lugar": "0401", "km": 1000, "kmLarga": 1500, "antes": {"fecha": "2026-02-04", "valor": 10}, "hoy": {"fecha": "2026-12-30", "valor": 20},
                               "pct": {"via": 50, "diesel": 100, "juntos": 200, "extra": 50}, "centimos": {"via": [1.6, 5.8], "diesel": [3.2, 11.6], "juntos": [6.4, 23.2]}}]


def test_sin_el_precio_del_diesel_lo_dice(carpeta):
    (carpeta / "diesel.json").write_text('{"nodos": []}', encoding="utf-8")
    with pytest.raises(ValueError, match="diesel.json no trae el precio"):
        flete.del_dia(carpeta, carpeta / "diesel.json")
