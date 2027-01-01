"""El cuadro del último mes de «Alimentos» (``alimentos_mes``), con las filas verdaderas del SIEA leídas el 31 de diciembre de 2026.

Lo que se espera sale de otras cuentas: la llegada a Lima, de la suma de cada día (``siea-llegada-lima-tres-meses``); los precios, de sumar aquí las
filas de una ciudad sin usar el programa. Enero no existe todavía: se arma corriendo las mismas filas un mes."""

from __future__ import annotations

import gzip
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean, median

import pytest

from enso.tablero import alimentos_mes as mes
from enso.tablero import alimentos_periodos as per

RAIZ = Path(__file__).resolve().parents[2]
FIJOS = Path(__file__).parent / "fixtures/tablero/alimentos-diario"
CONSUMO = json.loads((RAIZ / "python/enso/tablero/datos/consumo_alimentos.json").read_text(encoding="utf-8"))
PUBLICADO = json.loads((RAIZ / "public/assets/tablero/alimentos/precios.json").read_text(encoding="utf-8"))
LLEGO = json.loads(gzip.decompress((FIJOS / "siea-llegada-lima-tres-meses-2026-12-31.json.gz").read_bytes()))["toneladas"]
HOY, UN_DIA = date(2026, 12, 31), timedelta(days=1)
DICIEMBRE, NOVIEMBRE = (date(2026, 12, 1), date(2026, 12, 30)), (date(2026, 11, 1), date(2026, 11, 30))


def _abre() -> dict[str, list]:
    """Cada renglón es una serie: [campos…, [día, valor, día, valor…]], con los días contados desde ``dia0``."""
    crudo = json.loads(gzip.decompress((FIJOS / "siea-dos-meses-2026-12-31.json.gz").read_bytes()))
    dia0 = date.fromisoformat(crudo["dia0"])
    filas = {que: [[dia0 + timedelta(days=d), *campos, v] for *campos, l in crudo[que] for d, v in zip(l[::2], l[1::2])] for que in ("ciudades", "ingreso")}
    return {**filas, "origen": crudo["origen"]}


FILAS = _abre()


def arma(hoy: date = HOY, ciudades: list | None = None, ingreso: list | None = None, publicado: dict = PUBLICADO) -> dict:
    ciudades, ingreso = ciudades or FILAS["ciudades"], ingreso or FILAS["ingreso"]
    corte = mes.corte(per.precios(ciudades)[0], ingreso, hoy)
    return mes.documento(ciudades, ingreso, tuple(FILAS["origen"]), corte, publicado, CONSUMO, hoy)


@pytest.fixture(scope="module")
def doc() -> dict:
    return arma()


def alimento(d: dict, n: str) -> dict:
    return next(x for x in d["alimentos"] if x["n"] == n)


def depto(d: dict, codigo: str) -> dict:
    return next(x for x in d["departamentos"] if x["codigo"] == codigo)


def fuente(d: dict, ident: str) -> dict:
    return next(x for x in d["fuentes"] if x["id"] == ident)


# --- Con lo que publicó el SIEA ------------------------------------------------------------------------------------------------

def test_lo_que_llega_a_lima_es_la_suma_de_cada_dia_hasta_el_ultimo_completo(doc):
    """El 30 la carga venía a medias: con ese día huevos daría otra cifra. El corte es el 29, y cada mes se cuenta hasta su día 29."""
    assert fuente(doc, "lima")["datosHasta"] == "2026-12-29"
    con = {x["n"]: x["lima"] for x in doc["alimentos"] if x["lima"]}
    assert set(con) == set(LLEGO)
    for n, dias in LLEGO.items():
        hoy, antes, hubo = (sum(dias[m][:29]) for m in ("2026-12", "2026-11", "2025-12"))
        assert con[n]["toneladas"] == pytest.approx(hoy, abs=1), n
        assert con[n]["mes"] == pytest.approx(100 * (hoy / antes - 1), abs=0.05), n
        assert con[n]["anual"] == pytest.approx(100 * (hoy / hubo - 1), abs=0.05), n


def _papas(tramo: tuple[date, date]) -> dict:
    """(ciudad, variedad) → sus precios al consumidor en esos días."""
    lee = defaultdict(list)
    for dia, lugar, tipo, grupo, variedad, precio in FILAS["ciudades"]:
        if (tipo, grupo) == (2, "Papa") and tramo[0] <= dia <= tramo[1]:
            lee[lugar, variedad].append(precio)
    return lee


def _papa_a_mano() -> tuple[float, float]:
    """(precio, cambio) de la papa: variedad por variedad y ciudad por ciudad, sin usar el programa."""
    hoy, antes, por = _papas(DICIEMBRE), _papas(NOVIEMBRE), defaultdict(list)
    for clave in hoy.keys() & antes.keys():
        por[clave[0]].append((fmean(hoy[clave]), fmean(antes[clave]), min(len(hoy[clave]), len(antes[clave]))))
    van = [(fmean(x[0] for x in l), fmean(x[1] for x in l)) for l in por.values() if max(x[2] for x in l) >= 3]
    return median(x[0] for x in van), median(100 * (a / b - 1) for a, b in van)


def test_el_precio_de_la_papa_y_su_cambio_salen_iguales_sumando_las_filas_a_mano(doc):
    precio, cambio = _papa_a_mano()
    papa = alimento(doc, "Papa")
    assert (papa["precio"], papa["mes"]) == (pytest.approx(precio, abs=0.01), pytest.approx(cambio, abs=0.05))
    assert 25 < cambio < 35


def test_las_carnes_y_la_leche_se_comparan_con_todo_noviembre_y_con_hace_un_ano(doc):
    """La foto anterior las tomaba de otro tablero que empezaba el 18 de noviembre, y no tenía el año."""
    for n in ("Pollo", "Carne de res", "Carne de cerdo", "Carne de oveja", "Leche"):
        assert alimento(doc, n)["anual"] is not None and "nota" not in alimento(doc, n), n
    assert min(next(c for c in doc["criticas"] if c["tipo"] == "carne")["registros"]) >= mes.DIAS_ALZA


def _costo_a_mano(d: dict) -> tuple[float, float]:
    precios = {x["n"]: x for x in d["alimentos"]}
    hoy = {n: k / 12 * precios[n]["precio"] / {"Leche": 0.395, "Aceite": 0.83}.get(n, 1) for n, k in d["conjunto"]["kilos"].items()}
    costo = sum(hoy.values())
    return costo, 100 * (costo / sum(v / (1 + precios[n]["mes"] / 100) for n, v in hoy.items()) - 1)


def test_el_costo_de_cada_departamento_sale_de_los_precios_que_se_muestran(doc):
    con = [d for d in doc["departamentos"] if d["conjunto"]]
    assert len(con) == 19
    for d in con:
        costo, cambio = _costo_a_mano(d)
        assert (d["conjunto"]["costo"], d["conjunto"]["cambio"]) == (pytest.approx(costo, abs=0.01), pytest.approx(cambio, abs=0.01)), d["codigo"]
        assert len(d["conjunto"]["kilos"]) >= 0.8 * len(CONSUMO["kilos"][d["codigo"]])


def test_un_departamento_sin_costo_dice_por_que(doc):
    """Contado en las filas: Áncash dio un solo día de diciembre, Puno dos, y los otros cuatro ninguno."""
    assert {d["codigo"]: d["falta"]["dias"] for d in doc["departamentos"] if not d["conjunto"]} == {"01": 0, "02": 1, "08": 0, "21": 2, "22": 0, "24": 0}
    assert (depto(doc, "20")["hasta"], "hasta" in depto(doc, "15")) == ("2026-12-23", False)


def test_el_cuadro_publicado_es_el_que_da_el_programa(doc):
    """La copia del sitio se rehace con el robot, no a mano: si alguien la edita, o cambia la cuenta sin rehacerla, esto falla."""
    for d in PUBLICADO["departamentos"]:
        suyo = depto(doc, d["codigo"])["conjunto"]
        assert (d["conjunto"] is None) == (suyo is None)
        if suyo:
            assert d["conjunto"]["cambio"] == pytest.approx(suyo["cambio"], abs=0.1), d["codigo"]
    assert [(c["id"], c["alimento"], c.get("departamento")) for c in PUBLICADO["criticas"]] == [(c["id"], c["alimento"], c.get("departamento")) for c in doc["criticas"]]


def test_un_alimento_en_riesgo_sube_y_llega_menos_y_dice_de_donde(doc):
    """Leído en la lista: la papa (+31 % y −8 %) y el zapallo (+11 % y −15 %) son los únicos básicos con las dos señales."""
    son = {x["alimento"]: x for x in doc["riesgo"]["alimentos"]}
    assert set(son) == {"Papa", "Zapallo"}
    assert (round(son["Papa"]["mes"]), round(son["Papa"]["ingreso"])) == (31, -8)
    lima = son["Papa"]["origen"][0]
    assert lima[0] == "15" and lima[1] < 0, "de Lima llegó menos papa que en noviembre"


def test_lo_que_no_sale_del_siea_queda_con_su_fecha(doc):
    for ident in ("produccion", "consumo"):
        assert fuente(doc, ident) == fuente(PUBLICADO, ident)
    assert depto(doc, "15")["produccion"] == depto(PUBLICADO, "15")["produccion"]


# --- De dónde llega ---------------------------------------------------------------------------------------------------------------

def test_lo_que_viene_de_fuera_del_pais_o_sin_origen_no_se_reparte_a_nadie():
    assert mes.origen([["AMERICA", "Papa", 9], ["PROCEDENCIA DESCONOCIDA", "Papa", 9], ["HUANUCO", "Papa", 5], ["LIMA", "Pera", 3]]) == {"Papa": {"10": 5.0}}


def test_se_nombran_hasta_tres_origenes_y_desde_5_por_ciento():
    t = {"Papa": {date(2026, 12, 1): 100.0, date(2026, 11, 1): 80.0, date(2025, 12, 1): 100.0}}
    son = mes.meses(date(2026, 12, 1), date(2026, 12, 10), mismos_dias=True)
    de = {"Papa": {"10": 40.0, "12": 30.0, "04": 20.0, "15": 6.0, "11": 4.0}}
    assert mes.a_lima(t, son, de)["Papa"] == {"toneladas": 100, "mes": 25.0, "anual": 0.0, "origen": [["10", 40.0], ["12", 30.0], ["04", 20.0]]}


# --- El cambio de mes -------------------------------------------------------------------------------------------------------------

#: Diciembre, corrido 31 días, hace de enero: del 1 al 30, con sus mismas ciudades y sus mismos huecos.
def con_enero(filas: list, hasta: date) -> list:
    nuevas = [[x[0] + timedelta(days=31), *x[1:]] for x in filas if x[0] >= date(2026, 12, 1)]
    return [x for x in filas if x[0] < date(2027, 1, 1)] + [x for x in nuevas if x[0] <= hasta]


def en(hoy: date) -> tuple[list, list]:
    return con_enero(FILAS["ciudades"], hoy), con_enero(FILAS["ingreso"], hoy - UN_DIA)


@pytest.mark.parametrize(("hoy", "entra"), [(date(2027, 1, 4), False), (date(2027, 1, 10), False), (date(2027, 1, 20), True)])
def test_enero_entra_cuando_ya_tiene_dias_y_ciudades(hoy, entra):
    assert mes.que_mes(per.precios(en(hoy)[0])[0], hoy) == (date(2027, 1, 1) if entra else date(2026, 12, 1))


def test_diez_dias_no_bastan_si_reportaron_pocas_ciudades():
    """Tres de cada cuatro: con 15 de las 20 que dieron precio en diciembre entra; con 14, no."""
    dias = {f"{k:02d}0000": {date(2026, 12, d) for d in (1, 3, 5)} | ({date(2027, 1, d) for d in (4, 6, 8)} if k < 15 else {date(2027, 1, 4), date(2027, 1, 6)}) for k in range(20)}

    def precios(sin=()):
        return {("Papa", per.MINORISTA, lugar): {"Papa": {d: 1.0 for d in l if lugar not in sin or d.month == 12}} for lugar, l in dias.items()}
    assert mes.que_mes(precios(), date(2027, 1, 11)) == date(2027, 1, 1)
    assert mes.que_mes(precios({"000000"}), date(2027, 1, 11)) == date(2026, 12, 1)
    assert mes.que_mes(precios(), date(2027, 1, 10)) == date(2026, 12, 1), "el día 10 todavía no pasaron diez días"


def test_en_los_primeros_dias_de_enero_sigue_diciembre_completo_y_no_sale_atrasado():
    hoy = date(2027, 1, 12)
    pocas = [x for x in en(hoy)[0] if x[0] < date(2027, 1, 1) or x[1][:2] in {"15", "20"}]  # solo Lima y Piura reportaron en enero
    d = arma(hoy, pocas, en(hoy)[1])
    precio = fuente(d, "precio")
    assert precio["datosHasta"] == "2026-12-30", "el último día con precio en la mitad de las ciudades, y no el 11 de enero de Lima y Piura"
    assert date.fromisoformat(precio["datosHasta"]) + timedelta(days=precio["maxDias"]) > hoy
    assert alimento(d, "Papa")["mes"] == pytest.approx(alimento(arma(), "Papa")["mes"], abs=1)


def test_con_enero_adentro_se_compara_con_diciembre_y_en_lima_los_mismos_dias():
    hoy = date(2027, 1, 20)
    ciudades, ingreso = en(hoy)
    d, corte = arma(hoy, ciudades, ingreso), mes.corte(per.precios(ciudades)[0], ingreso, hoy)
    assert {fuente(d, i)["datosHasta"][:7] for i in ("precio", "carnes", "pescado", "lima")} == {"2027-01"}
    assert corte.precios.antes == (date(2026, 12, 1), date(2026, 12, 31))
    assert corte.lima.antes == (date(2026, 12, 1), corte.lima.ahora.hasta.replace(year=2026, month=12))
    assert corte.precios.ano.desde == date(2026, 1, 1)
    assert fuente(d, "precio")["maxDias"] == 10


@pytest.mark.parametrize(("hasta", "cierra", "ano"), [(date(2027, 3, 31), date(2027, 2, 28), date(2026, 3, 31)), (date(2028, 2, 29), date(2028, 1, 29), date(2027, 2, 28))])
def test_un_mes_mas_corto_no_se_pasa_al_siguiente(hasta, cierra, ano):
    m = mes.meses(hasta.replace(day=1), hasta, mismos_dias=True)
    assert (m.antes.hasta, m.ano.hasta) == (cierra, ano)


# --- Una lectura a medias -----------------------------------------------------------------------------------------------------------

def test_un_dia_que_un_mercado_no_mando_no_cuenta_como_dia_flojo():
    """Sin Santa Anita el 29, ese día no está completo: el corte baja al 28 y los cambios no se desploman."""
    sin = [x for x in FILAS["ingreso"] if not (x[0] == date(2026, 12, 29) and x[1] == max({y[1] for y in FILAS["ingreso"]}))]
    assert fuente(arma(ingreso=sin), "lima")["datosHasta"] == "2026-12-28"


def test_un_dia_con_todos_los_productos_pero_menos_de_la_mitad_de_las_toneladas_tampoco():
    flojo = [[*x[:-1], x[-1] * 0.3] if x[0] == date(2026, 12, 29) else x for x in FILAS["ingreso"]]
    assert fuente(arma(ingreso=flojo), "lima")["datosHasta"] == "2026-12-28"


def test_una_variedad_que_dejo_de_reportarse_no_mueve_el_cambio():
    """Dos papas a S/ 2 y S/ 6. La cara deja de salir en diciembre y la otra no se movió: el cambio es cero, no una caída de 50 %."""
    dias = {date(2026, 11, d): 2.0 for d in (2, 4, 6)} | {date(2026, 12, d): 2.0 for d in (2, 4, 7)}
    p = {("Papa", per.MINORISTA, "150000"): {"Blanca": dias, "Amarilla": {d: 6.0 for d in dias if d.month == 11}}}
    x = mes.del_mes(p, per.MINORISTA, mes.meses(date(2026, 12, 1), date(2026, 12, 30)))["Papa", "150000"]
    assert (x.cambio.pct, x.precio) == (0, 2.0)


def test_con_dos_dias_en_un_mes_no_hay_cambio_y_se_dice(doc):
    puno = depto(doc, "21")["alimentos"]
    assert puno and all((x["mes"], x["nota"]) == (None, "pocos") and x["precio"] > 0 for x in puno)


def test_un_basico_que_una_ciudad_dejo_de_reportar_se_avisa():
    """Piura deja de dar precio del arroz en diciembre y sigue dando los demás."""
    sin = [x for x in FILAS["ciudades"] if not (x[1].startswith("20") and x[3] == "Arroz" and x[0] >= date(2026, 12, 1))]
    assert arma()["riesgo"]["callan"] == []
    assert [(x["departamento"], x["alimentos"]) for x in arma(ciudades=sin)["riesgo"]["callan"]] == [("20", ["Arroz"])]


def test_el_motivo_escrito_con_su_fuente_sigue_mientras_la_alza_sea_la_misma():
    motivo = {"texto": "Lluvias", "fuente": "SENAMHI", "url": "https://www.senamhi.gob.pe/x", "fecha": "2026-12-20"}
    con = json.loads(json.dumps(PUBLICADO))
    con["criticas"][0]["motivo"], con["criticas"][1]["motivo"], con["criticas"][1]["alimento"] = motivo, motivo, "Yuca"
    sale = arma(publicado=con)["criticas"]
    assert (sale[0].get("motivo"), "motivo" in sale[1]) == (motivo, False)
