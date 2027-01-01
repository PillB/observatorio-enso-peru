"""«Alimentos» por periodos (``alimentos_periodos``) y sus datos generales (``alimentos_generales``).

Los precios son los del SIEA del 30 de diciembre de 2026: todas las filas de papa y limón desde el 25 de octubre, y las de los mismos días de 2025.
La capa del SENAMHI es la de palta de diciembre, entera. Las reglas se prueban además con filas chicas cuya cuenta se hace a mano."""

from __future__ import annotations

import gzip
import json
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean, median

import pytest

from enso.tablero import alimentos_generales as generales
from enso.tablero import alimentos_periodos as arma
from enso.tablero.ext_base import FuenteCaida
from tools import alimentos_historia as historia

RAIZ = Path(__file__).resolve().parents[2]
AQUI, SITIO = RAIZ / "python/tests/fixtures/tablero/alimentos-diario", RAIZ / "public/assets/tablero/alimentos"
HOY, LUNES = date(2026, 12, 30), date(2026, 12, 28)


def publicado(cual: str) -> dict:
    return json.loads((SITIO / f"{cual}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def filas() -> dict[str, list]:
    crudo = json.loads(gzip.decompress((AQUI / "siea-papa-limon-2025-2026.json.gz").read_bytes()))
    return {que: [[date.fromisoformat(x[0]), *x[1:]] for x in l] for que, l in crudo.items()}


@pytest.fixture(scope="module")
def doc(filas) -> dict:
    return arma.documento(filas["ciudades"], filas["mayor"], filas["ingreso"], HOY)


# --- Con lo que publicó el SIEA ------------------------------------------------------------------------------------------------

def test_llega_al_ultimo_dia_en_que_reporto_la_mitad_de_las_ciudades(doc):
    """El 28 fue lunes, día de reporte. Lima al por mayor sí llega al 30, y del ingreso no se usa el día de la lectura."""
    assert (doc["datosHasta"], doc["mayorHasta"], doc["limaHasta"]) == ("2026-12-28", "2026-12-30", "2026-12-29")


def test_diciembre_frente_a_noviembre_sale_igual_que_en_la_foto_mensual(filas):
    """La foto (``precios.json``) se armó aparte: si los mismos datos diarios no dieran su +30 % de la papa, uno de los dos estaría mal."""
    ciudad = defaultdict(lambda: {11: [], 12: []})
    for dia, lugar, precio in ((x[0], x[1], x[5]) for x in filas["ciudades"] if x[2:4] == [2, "Papa"] and date(2026, 11, 1) <= x[0] <= LUNES):
        ciudad[lugar][dia.month].append(precio)
    van = [100 * (fmean(x[12]) / fmean(x[11]) - 1) for x in ciudad.values() if min(map(len, x.values())) > 2]
    papa = next(x for x in publicado("precios")["alimentos"] if x["n"] == "Papa")
    assert median(van) == pytest.approx(papa["mes"], abs=1.5)


def _hoy_creible(x: dict) -> bool:
    return isinstance(x["anual"], (int, float)) and x["precio"] > 0 and x["suben"] + x["bajan"] <= x["de"]


def test_lo_publicado_es_lo_que_da_este_calculo(doc):
    """La muestra del repositorio solo tiene papa y limón, y su día de referencia es el 28. La foto del 31 trae los 25 con el día 30.

    Si se vuelve a poner la foto anterior, la temporada de la papa coincide con la muestra y esta prueba falla. El limón al por
    mayor llegó a 5,55 el 30 de diciembre, no un número copiado de la muestra de ciudades. El aceite en «Hoy» salía
    +4,89 % con el promedio de ±3 días y +4,18 % en el mismo día de la semana.
    """
    sale = publicado("periodos")
    assert (sale["extraido"], sale["datosHasta"], sale["mayorHasta"], sale["limaHasta"], sale["saltados"]) == ("2026-12-31", "2026-12-30", "2026-12-31", "2026-12-30", 6)
    hoy = sale["periodos"]["hoy"]
    assert len(hoy["alimentos"]) == 25 and all(_hoy_creible(x) for x in hoy["alimentos"].values())
    assert hoy["mayorista"]["Limón"]["antes"] == 5.55  # el salto del 30, que ahora es el día anterior al 31
    assert hoy["alimentos"]["Aceite"]["anual"] == 4.18 and hoy["alimentos"]["Papa"]["anual"] == 82.94
    assert doc["periodos"]["temporada"]["alimentos"]["Papa"] != sale["periodos"]["temporada"]["alimentos"]["Papa"]



def test_el_limon_salta_al_por_mayor_en_lima_antes_que_en_las_ciudades(doc):
    """El 30 de diciembre pasó de S/ 2,02 a 5,55 en un día. Es la señal que la página gana con el precio diario."""
    hoy = doc["periodos"]["hoy"]
    salto = next(c for c in hoy["criticas"] if c["tipo"] == "mayor")
    assert (salto["alimento"], salto["de"], salto["a"]) == ("Limón", 2.02, 5.55) and salto["cambio"] == pytest.approx(174.5, abs=0.5)
    assert abs(hoy["alimentos"]["Limón"]["cambio"]) < 10


# --- Las reglas, con cuentas hechas a mano ---------------------------------------------------------------------------------------

def dia(n: int) -> date:
    return LUNES - timedelta(days=n)


def fila(cuando: date, precio, lugar="150000", variedad="Papa Blanca", tipo=2, grupo="Papa"):
    return [cuando, lugar, tipo, grupo, variedad, precio]


def compara(filas: list, periodo="semana", nivel=arma.MINORISTA):
    return arma.cambios(arma.precios(filas)[0], periodo, nivel, LUNES)


def test_una_variedad_que_deja_de_reportarse_no_mueve_el_precio():
    """La blanca sigue en 2; la amarilla, de 6, falta esta semana. El promedio de todo diría −50 %."""
    c = compara([fila(dia(8), 2), fila(dia(1), 2), fila(dia(8), 6, variedad="Papa Amarilla")])
    assert c["Papa", "150000"][0].pct == 0


# --- Lima al por mayor, por toneladas ----------------------------------------------------------------------------------------

def en_lima(son: dict[str, tuple], grupo: str = "Papa", mercado: str = "2") -> list[list]:
    """variedad → (precio hace una semana, precio de ayer). ``None`` no se reportó."""
    return [[dia(cuando), mercado, grupo, v, p] for v, par in son.items() for cuando, p in zip((8, 1), par)]


def lima(filas: list, alimento: str = "Papa"):
    return arma.cambios(arma.en_lima(filas), "semana", arma.LIMA_MAYOR, LUNES)[alimento, "150000"][0]


@pytest.fixture
def pesos(monkeypatch):
    monkeypatch.setattr(arma, "PESOS", {"Papa Blanca": 90, "Papa Amarilla": 10, "Platano Isla": 60, "Platano Seda": 40})


def test_la_papa_que_mas_llega_pesa_mas(pesos):
    """La blanca se duplica y la amarilla sigue igual. Con todas iguales: de 3 a 4, +33 %. Por toneladas: de 2,2 a 4, +82 %."""
    c = lima(en_lima({"Papa Blanca": (2, 4), "Papa Amarilla": (4, 4)}))
    assert (round(c.antes, 2), round(c.ahora, 2), c.pesado) == (2.2, 4.0, True) and c.pct == pytest.approx(81.8, abs=0.1)


def test_si_la_que_mas_llega_falta_en_un_tramo_los_pesos_se_reparten_entre_las_otras(pesos):
    c = lima(en_lima({"Papa Blanca": (2, None), "Papa Amarilla": (4, 5)}))
    assert (c.antes, c.ahora) == (4, 5)


def test_la_papa_seca_no_es_papa(pesos):
    """Cuesta S/ 9 y sale de varios kilos de papa fresca."""
    assert lima(en_lima({"Papa Blanca": (2, 4), "Papa Seca": (9, 9)})).ahora == 4


def test_una_sin_toneladas_no_cuenta_y_si_ninguna_tiene_cuentan_todas_igual(pesos):
    con_una = lima(en_lima({"Papa Blanca": (2, 4), "Papa Nueva": (10, 10)}))
    sin = lima(en_lima({"Papa Nueva": (1, 2), "Papa Otra": (3, 4)}))
    assert (con_una.antes, con_una.ahora) == (2, 4) and (sin.antes, sin.ahora, sin.pesado) == (2, 3, False)


def test_una_variedad_en_dos_mercados_no_pesa_el_doble(pesos):
    isla, seda = {"Platano Isla": (1, 2)}, {"Platano Seda": (1, 1)}
    en_uno, en_dos = ([x for m in ms for x in en_lima(isla, "Platano", m)] + en_lima(seda, "Platano", "3") for ms in ("3", "35"))
    assert lima(en_uno, "Plátano").ahora == pytest.approx(lima(en_dos, "Plátano").ahora) == pytest.approx(1.6)


def test_en_las_ciudades_todas_cuentan_igual(pesos):
    """De las ciudades no se publica cuánto llega de cada variedad."""
    c = compara([fila(dia(8), 2), fila(dia(1), 4), fila(dia(8), 4, variedad="Papa Amarilla"), fila(dia(1), 4, variedad="Papa Amarilla")])["Papa", "150000"][0]
    assert (c.antes, c.ahora, c.pesado) == (3, 4, False)


def test_los_pesos_son_de_un_ano_entero_de_antes_de_la_emergencia():
    guardado = json.loads((RAIZ / "data/tablero/alimentos-pesos-lima.json").read_text(encoding="utf-8"))
    assert guardado["ano"] == arma.PESOS_DE == arma.NOVIEMBRE.year - 1
    papas = {v: t for v, t in guardado["toneladas"].items() if v.startswith("Papa")}
    assert max(papas, key=papas.get) == "Papa Blanca" and 0.7 < papas["Papa Blanca"] / sum(papas.values()) < 0.9


def test_cada_variedad_con_precio_en_la_muestra_tiene_su_peso(filas):
    """Las dos tablas escriben igual el nombre: con otro, la variedad pesaría cero sin que se note."""
    con_precio = {x[3] for x in filas["mayor"]} - arma.FUERA_EN_LIMA
    assert con_precio and con_precio <= set(arma.PESOS)


def test_una_ciudad_sin_precio_en_un_tramo_no_entra():
    assert compara([fila(dia(1), 3), fila(dia(1), 3, lugar="200000"), fila(dia(9), 2, lugar="200000")]).keys() == {("Papa", "200000")}


def test_hoy_es_el_ultimo_precio_frente_al_anterior_y_uno_de_hace_dias_no_es_hoy():
    c = compara([fila(dia(0), 3), fila(dia(3), 2), fila(dia(5), 1), fila(dia(4), 9, lugar="200000"), fila(dia(6), 5, lugar="200000")], "hoy")
    assert {k: x.pct for k, (x, _) in c.items()} == {("Papa", "150000"): 50.0}


def test_hoy_en_un_ano_es_ese_dia_y_no_el_promedio_de_los_vecinos():
    """364 días cae en el mismo día. El de tres días después no entra: 10 frente a 5 es +100 %, no 10 frente al promedio 12,5 (−20 %)."""
    objetivo = LUNES - timedelta(days=364)
    assert objetivo.weekday() == LUNES.weekday()
    filas = [fila(LUNES, 10), fila(LUNES - timedelta(days=2), 8), fila(objetivo, 5), fila(objetivo + timedelta(days=3), 20)]
    ahora, anual = compara(filas, "hoy")["Papa", "150000"]
    assert (ahora.pct, anual.pct) == (25.0, 100.0)


def test_si_falta_ese_dia_del_ano_pasado_no_se_toma_el_de_al_lado():
    objetivo = LUNES - timedelta(days=364)
    filas = [fila(LUNES, 10), fila(LUNES - timedelta(days=2), 8), fila(objetivo + timedelta(days=3), 20)]
    assert compara(filas, "hoy")["Papa", "150000"][1] is None


def test_un_precio_imposible_se_salta_y_se_cuenta():
    p, malos = arma.precios([fila(dia(1), 204.0 * 10), fila(dia(1), 3)])
    assert len(malos) == 1 and list(p["Papa", arma.MINORISTA, "150000"]["Papa Blanca"].values()) == [3.0]


def test_en_la_semana_se_promedia_y_en_lo_demas_vale_la_ciudad_del_medio():
    c = compara([x for lugar, ahora in (("150000", 2), ("200000", 2), ("060000", 5)) for x in (fila(dia(8), 2, lugar), fila(dia(1), ahora, lugar))])
    assert arma.del_pais(c, "semana")["Papa"]["cambio"] == 50.0  # 0, 0 y 150
    assert arma.del_pais(c, "semanas4")["Papa"]["cambio"] == 0


def test_un_alza_se_avisa_solo_si_tambien_sube_al_por_mayor_en_esa_ciudad():
    minorista = [fila(dia(k), p) for k, p in ((8, 2), (10, 2), (1, 3), (3, 3))]
    def avisa(por_mayor):
        l = [*minorista, *(fila(dia(k), p, tipo=1) for k, p in ((8, 1), (1, por_mayor)))]
        return [x["id"] for x in arma.alzas(compara(l), compara(l, nivel=arma.MAYORISTA), "semana")]
    assert (avisa(1.5), avisa(1.0)) == (["alza-1"], [])


def test_lo_que_entra_a_lima_en_un_dia_se_compara_con_el_mismo_dia_de_la_semana():
    t = {"Papa": {dia(0): 100.0, dia(1): 10.0, dia(7): 200.0}}
    assert arma.a_lima(t, "hoy", LUNES, {"Papa": LUNES})["Papa"] == {"toneladas": 100, "antes": 200, "cambio": -50.0, "anual": None}


def test_sin_un_tramo_no_se_inventa_un_cero():
    assert arma.a_lima({"Papa": {dia(1): 10.0}}, "semana", LUNES, {"Papa": LUNES})["Papa"]["cambio"] is None


def _entradas(ultimo_de_productores: int) -> list[list]:
    """Tres semanas de dos mercados: la papa entra al mayorista y un poco a productores; el arroz, solo a productores."""
    mayor, productores = "Gran Mercado Mayorista De Lima", "Mcdo Prod. Santa Anita"
    papa, arroz = (next(g for g, a in arma.GRUPOS.items() if a == que) for que in ("Papa", "Arroz"))
    todos = [[dia(k), mayor, papa, 1000.0] for k in range(21)]
    return todos + [x for k in range(ultimo_de_productores, 21) for x in ([dia(k), productores, papa, 5.0], [dia(k), productores, arroz, 300.0])]


def test_un_mercado_que_todavia_no_reporta_no_es_que_no_haya_llegado_nada():
    """El 30 de diciembre de 2026 el mercado de productores no había mandado el día: seis alimentos salieron con 0 toneladas y −100 %."""
    l = _entradas(ultimo_de_productores=1)
    reporta = arma.ultimo_reporte(l, LUNES)
    hoy = arma.a_lima(arma.toneladas(l), "hoy", LUNES, reporta)
    assert hoy["Arroz"] == {"toneladas": 300, "antes": 300, "cambio": 0.0, "anual": None, "hasta": dia(1).isoformat()}
    assert "hasta" not in hoy["Papa"] and hoy["Papa"]["toneladas"] == 1000  # la papa sigue al mercado donde más entra
    assert arma.a_lima(arma.toneladas(l), "semana", LUNES, reporta)["Arroz"]["cambio"] == 0.0


def test_un_mercado_con_una_semana_de_atraso_deja_su_alimento_sin_dato():
    for atraso, esta in ((6, True), (7, False)):
        l = _entradas(ultimo_de_productores=atraso)
        assert ("Arroz" in arma.a_lima(arma.toneladas(l), "hoy", LUNES, arma.ultimo_reporte(l, LUNES))) is esta


@pytest.mark.parametrize(("parte", "atraso", "dia_esperado"), [(0.4, 2, 2), (0.05, 2, 0), (0.4, 7, 0)])
def test_el_mercado_mas_atrasado_manda_si_pesa_y_sigue_reportando(parte, atraso, dia_esperado):
    """El plátano entra por tres mercados. Si falta uno que trae 40 %, el total de ese día saldría 40 % más bajo sin que nadie lo dijera."""
    platano = next(g for g, a in arma.GRUPOS.items() if a == "Plátano")
    l = [[dia(k), "grande", platano, 100.0 * (1 - parte)] for k in range(28)] + [[dia(k), "chico", platano, 100.0 * parte] for k in range(atraso, 28)]
    reporta = arma.ultimo_reporte(l, LUNES)
    assert reporta == {"Plátano": dia(dia_esperado)}
    if parte == 0.4 and atraso == 2:
        assert arma.a_lima(arma.toneladas(l), "hoy", LUNES, reporta)["Plátano"]["cambio"] == 0.0


def test_en_lo_publicado_ningun_alimento_deja_de_llegar_a_lima_del_todo():
    """Lo que falló de verdad: 0 toneladas en seis alimentos a la vez."""
    ceros = {cual: [a for a, x in p["ingreso"].items() if x["toneladas"] == 0] for cual, p in publicado("periodos")["periodos"].items()}
    assert all(len(x) <= 1 for x in ceros.values()), ceros


# --- Los datos generales ---------------------------------------------------------------------------------------------------------

PALTA = gzip.decompress((AQUI / "senamhi-palta-2026-12.csv.gz").read_bytes()).decode()


def test_el_riesgo_de_la_palta_es_el_del_senamhi():
    areas = generales.riesgo(PALTA)
    sueltas = defaultdict(float)
    for linea in PALTA.splitlines()[1:]:
        _, nivel, _, _, area = linea.split(",")
        sueltas[nivel.lower()] += float(area)
    assert generales.en_alto(areas["PE"]) == pytest.approx(100 * (sueltas["alto"] + sueltas["muy alto"]) / sum(sueltas.values()), abs=0.05) == pytest.approx(28.2, abs=0.05)
    assert generales.mes_de(PALTA) == "2026-12"


@pytest.mark.parametrize("cambia, dice", [(lambda t: t.replace("Medio", "Extremo", 1), "nivel que no se conoce"), (lambda t: t.replace("nivel,", "clase,", 1), "cambió de forma"),
                                          (lambda t: t + (t.splitlines()[1] + "\n") * generales.TOPE_SENAMHI, "vino cortada")])
def test_una_capa_que_cambio_o_vino_cortada_se_rechaza(cambia, dice):
    with pytest.raises(FuenteCaida, match=dice):
        generales.riesgo(cambia(PALTA))


def test_la_comida_de_un_mes_frente_al_sueldo_minimo_con_los_numeros_de_la_fuente():
    leido = json.loads(generales.LEIDO.read_text(encoding="utf-8"))
    son = {x["id"]: x for x in generales.del_bolsillo(generales.series(leido), leido["promedio2025"]["PN39445PM"])}
    indice = [*leido["series"]["PN39445PM"].values()][-1]
    canasta = 4 * 307 * indice / leido["promedio2025"]["PN39445PM"]
    assert son["canasta"]["valor"] == pytest.approx(canasta, abs=0.01)
    assert son["canasta-minimo"]["valor"] == pytest.approx(100 * canasta / 1230, abs=0.01)
    assert son["canasta"]["estimado"] and son["canasta-minimo"]["estimado"], "no es la canasta del INEI y se dice"


def test_si_falta_una_serie_del_bcrp_no_se_arma_a_medias():
    leido = json.loads(generales.LEIDO.read_text(encoding="utf-8"))
    del leido["series"]["PN09822PM"]
    with pytest.raises(FuenteCaida, match="PN09822PM|faltan series"):
        generales.series(leido)


def test_lo_publicado_es_creible_y_no_lleva_combustible_ni_datos_de_personas():
    doc, texto = publicado("generales"), json.dumps(publicado("generales"), ensure_ascii=False)
    limites = {"%": (-100, 150), "S/": (500, 5000), "ha": (0, 200_000)}
    for x in doc["indicadores"]:
        assert limites[x["unidad"]][0] <= x["valor"] <= limites[x["unidad"]][1], x["id"]
        assert date.fromisoformat(x["hasta"]) <= date(2026, 12, 31) and x["maxDias"] > 0
    assert not re.search(r"combustible|gasolina|\bGLP\b|di[eé]sel|@|\bRUC\b", texto, re.IGNORECASE)
    assert {re.sub(r"^https://([^/]+)/.*", r"\1", x["url"]) for x in doc["indicadores"]} == {"estadisticas.bcrp.gob.pe", "www.gob.pe", "idesep.senamhi.gob.pe"}


# --- Dos años de semanas, para los umbrales (``tools.alimentos_historia``) -------------------------------------------------------

def test_las_semanas_de_la_historia_terminan_en_sabado_ya_cerrado_y_tienen_sus_cuatro_semanas_antes():
    for hoy, ultimo in ((date(2026, 12, 25), date(2026, 12, 19)), (date(2026, 12, 26), date(2026, 12, 19)), (date(2026, 12, 27), date(2026, 12, 26))):
        son = historia.sabados(hoy)
        assert son == [ultimo - timedelta(days=7 * k) for k in reversed(range(len(son)))] and ultimo.weekday() == 5
        assert timedelta(days=34) <= son[0] - historia.DESDE < timedelta(days=41)


def test_una_semana_de_la_historia_no_mira_los_dias_que_vinieron_despues(filas):
    """La misma semana, armada con todo lo que llegó después y armada solo con lo de entonces, da igual."""
    dia = date(2026, 12, 12)
    def arma_con(l_ciudades, l_mayor, l_ingreso):
        p, _ = arma.precios(l_ciudades)
        return historia.semana({**p, **arma.en_lima(l_mayor)}, arma.toneladas(l_ingreso), dia, historia.reportes(l_ingreso, dia))
    todo = arma_con(filas["ciudades"], filas["mayor"], filas["ingreso"])
    entonces = arma_con(*([x for x in filas[c] if x[0] <= dia] for c in ("ciudades", "mayor", "ingreso")))
    assert todo == entonces and todo["datosHasta"] == "2026-12-12"


def test_lo_que_entra_a_lima_son_siete_dias_y_los_mismos_siete_de_cuatro_semanas_antes():
    dia = date(2026, 12, 12)
    dias = {dia - timedelta(days=k): 10.0 for k in range(60)} | {dia - timedelta(days=28 + k): 20.0 for k in range(7)} | {dia + timedelta(days=1): 999.0}
    assert historia.entra({"Papa": dias}, dia, {}) == [70.0, 140.0]


def test_un_mercado_que_no_reporto_el_sabado_cuenta_hasta_su_ultimo_dia_y_no_como_cero():
    dia, uno = date(2026, 12, 12), timedelta(days=1)
    arroz = {dia - uno * k: 10.0 for k in range(1, 60)}
    assert historia.entra({"Arroz": arroz}, dia, {"Arroz": dia - uno}) == [70.0, 70.0]
    assert historia.entra({"Arroz": arroz}, dia, {"Arroz": dia - 7 * uno}) == [0, 0], "con una semana de atraso no entra"
    assert historia.entra({"Arroz": arroz, "Avena": arroz}, dia, {"Arroz": dia}) == [60.0, 70.0], "sin ningún reporte en cuatro semanas, tampoco"


def test_la_historia_tambien_pregunta_con_el_nombre_generico(monkeypatch, tmp_path):
    """Sin él, la biblioteca pone el suyo, y un rechazo a ese nombre no dice nada de la fuente."""
    nombres = []

    def baja(cliente, *_):
        nombres.append(cliente.headers["User-Agent"])
        raise KeyboardInterrupt  # basta con el primer pedido
    monkeypatch.setattr(historia, "baja", baja)
    with pytest.raises(KeyboardInterrupt):
        historia.main([str(tmp_path / "x.json")])
    assert nombres == ["proyecto-datos-abiertos/1.0 (programa automatico)"]
