"""Las cuentas de GLP de cada noche. El número de cada caso es el de la tabla de fallas, en docs/rondas/2027-01-01-cuentas-de-la-noche.md."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from noche_muestra import COLUMNAS, DIRECCION, GRIFO, PROVINCIAS, RAZON, RUC, TOTAL, excel, fila, filas, foto, historia, serial

from enso.tablero import combustibles_noche as noche
from enso.tablero.combustibles_precios import LecturaCaida, indice_ubigeo
from tools import combustibles_noche as herramienta

BUSCA = indice_ubigeo(herramienta.UBIGEO.read_text(encoding="utf-8"))
#: Pasada la medianoche del 5 de marzo: la hora recomendada.
AHORA = datetime(2027, 3, 6, 0, 20)
HASTA = datetime(2027, 3, 5, 23, 58)


def copia(todas, ahora=AHORA):
    return noche.copia(todas, ahora, BUSCA)


def una(hasta: datetime, total: int = 1000, **lugares) -> tuple[str, dict]:
    """Una noche escrita a mano: todos registraron ese día."""
    return noche.noche_de(hasta).isoformat(), {"hasta": hasta.isoformat(), "lugares": {"PE": [0, total] + [0] * 9, **lugares}}


# --- lo que cuenta --------------------------------------------------------------------------------------------------------------

def test_cuenta_por_provincia_hace_cuantos_dias_registro_cada_uno():
    """19 de 60 callados en Arequipa y 10 de 30 en Tacna desde hace tres días. La provincia de 5 grifos solo va en el total."""
    cual, c, info = copia(filas(HASTA, {"0401": 19, "2301": 10}))
    assert cual == "2027-03-05" and c["hasta"] == "2027-03-05T23:58:00" and info == (TOTAL, 0, 0, 0)
    assert c["lugares"]["0401"] == [0, 41, 0, 0, 19, 0, 0, 0, 0, 0, 0]
    assert c["lugares"]["2301"] == [0, 20, 0, 0, 10, 0, 0, 0, 0, 0, 0]
    assert c["lugares"]["PE"] == [0, TOTAL - 29, 0, 0, 29, 0, 0, 0, 0, 0, 0]
    assert set(c["lugares"]) == {"PE", *PROVINCIAS} - {"2402"}


@pytest.mark.parametrize("cuantos, sale", [(11, False), (12, True)])
def test_una_provincia_sale_desde_los_doce_grifos(cuantos, sale):
    _, c, _ = copia(filas(HASTA) + [fila(5000 + i, "2402", HASTA) for i in range(cuantos - 5)])
    assert ("2402" in c["lugares"]) is sale


@pytest.mark.parametrize("dias, cubeta", [(0, 1), (1, 2), (7, 8), (8, 9), (29, 9), (30, 10), (400, 10)])
def test_cada_antiguedad_cae_en_su_cubeta(dias, cubeta):
    _, c, _ = copia(filas(HASTA, {"2301": 1}, dias))
    esperado = [0, 29] + [0] * 9
    esperado[cubeta] += 1
    assert c["lugares"]["2301"] == esperado


@pytest.mark.parametrize("hasta, cual", [("2027-03-05T23:58:00", "2027-03-05"), ("2027-03-06T00:00:07", "2027-03-05"), ("2027-03-06T11:59:59", "2027-03-05"),
                                         ("2027-03-06T12:00:00", "2027-03-06"), ("2027-12-31T23:59:00", "2027-12-31"), ("2028-01-01T00:00:10", "2027-12-31"),
                                         ("2028-02-29T23:00:00", "2028-02-29"), ("2028-03-01T00:30:00", "2028-02-29")])
def test_17_21_una_copia_es_de_la_noche_mas_cercana_tambien_en_ano_nuevo_y_bisiesto(hasta, cual):
    assert noche.noche_de(datetime.fromisoformat(hasta)).isoformat() == cual


def test_13_un_grifo_repetido_o_mudado_cuenta_una_vez_por_su_registro_mas_nuevo():
    todas = filas(HASTA)
    mudado = fila(1, "0401", HASTA + timedelta(minutes=1))
    viejo = fila(TOTAL - 5, "1301", HASTA - timedelta(days=2))
    for orden in ([*todas, mudado, viejo], [viejo, mudado, *todas]):
        _, c, info = copia(orden)
        assert info.grifos == TOTAL and sum(c["lugares"]["1501"]) == 699 and c["lugares"]["0401"][1] == 61 and c["lugares"]["1301"][1] == 100


def test_14_cambiar_los_codigos_de_los_grifos_no_cambia_ninguna_cuenta():
    todas = filas(HASTA, {"0401": 19})
    assert copia(todas) == copia([f | {"CODIGO_OSINERG": f"Z-{i}"} for i, f in enumerate(todas)])


def test_otro_combustible_no_cuenta_como_glp():
    """Un grifo sin GLP desde hace tres días que hoy registró diésel sigue callado."""
    diesel = [fila(n, "1501", HASTA, "Diesel B5 S-50 UV") for n in range(1, 20)]
    assert copia([*filas(HASTA, {"1501": 19}), *diesel])[1] == copia(filas(HASTA, {"1501": 19}))[1]


# --- archivos malos: se rechazan enteros, con su motivo y sin decir de quién son -------------------------------------------------------

MALOS = {
    "1 sin filas": ([], "no trae registros"),
    "6 reloj en UTC o fecha futura": (filas(AHORA + timedelta(hours=4)), "fechas futuras"),
    "11 producto con otro nombre": ([f | {"PRODUCTO": "GLP AUTOMOTOR"} for f in filas(HASTA)], "muy pocos grifos"),
    "12 provincia con otro nombre": ([f | ({"PROVINCIA": "TRUJILLO METROPOLITANO"} if f["PROVINCIA"] == "TRUJILLO" else {}) for f in filas(HASTA)], "ubigeo"),
    "15 muchas filas sin fecha": ([f | ({"FCHA_REGISTRO": None} if i % 50 == 0 else {}) for i, f in enumerate(filas(HASTA))], "incompletas"),
    "15 fechas escritas como texto": ([f | {"FCHA_REGISTRO": "05/03/2027 23:58"} for f in filas(HASTA)], "incompletas"),
    "18 el Excel empieza de nuevo": (filas(HASTA)[:899], "899, y el mínimo es 900"),
}


@pytest.mark.parametrize("todas, dice", MALOS.values(), ids=MALOS)
def test_un_archivo_malo_se_rechaza_con_su_motivo_y_sin_nombrar_a_nadie(todas, dice):
    with pytest.raises(LecturaCaida, match=dice) as e:
        copia(todas)
    assert not any(x in str(e.value) for x in (RUC, RAZON, DIRECCION, GRIFO))


def test_7_12_15_unas_pocas_filas_malas_se_dejan_fuera_y_se_dicen():
    """Una fecha del año que viene no mueve la noche; una provincia nueva con 10 grifos cuenta en el país."""
    todas = filas(HASTA)
    todas[0] |= {"FCHA_REGISTRO": serial(HASTA + timedelta(days=365))}
    todas[1] |= {"FCHA_REGISTRO": None}
    for f in todas[2:12]:
        f |= {"PROVINCIA": "PROVINCIA NUEVA"}
    cual, c, info = copia(todas)
    assert cual == "2027-03-05" and info == (TOTAL - 2, 1, 1, 10)
    assert sum(c["lugares"]["PE"]) == TOTAL - 2 and sum(c["lugares"]["1501"]) == 688


@pytest.mark.parametrize("cuantas, pasa", [(10, True), (11, False)])
def test_15_el_uno_por_ciento_justo_pasa_y_una_fila_mas_no(cuantas, pasa):
    todas = filas(HASTA)[:1000]
    for f in todas[:cuantas]:
        f |= {"CODIGO_OSINERG": " "}
    if pasa:
        assert copia(todas)[2].rotas == 10
    else:
        with pytest.raises(LecturaCaida, match="11 de 1000"):
            copia(todas)


# --- juntar noches -------------------------------------------------------------------------------------------------------------

def test_21_queda_la_copia_mas_cercana_a_la_medianoche_en_cualquier_orden():
    copias = [una(datetime(2027, 3, 5, 18, 40), 1001), una(datetime(2027, 3, 6, 0, 0, 7), 1002), una(datetime(2027, 3, 6, 6, 40), 1003)]
    for orden in (copias, copias[::-1], [copias[1], copias[0], copias[2]]):
        noches = {}
        for par in orden:
            noches, dudosas = noche.junta(noches, [par])
            assert dudosas == []
        assert noches == dict([copias[1]])


def test_8_20_un_archivo_que_retrocede_llena_su_noche_y_no_toca_las_otras():
    buena, vieja = una(datetime(2027, 3, 5, 23, 58), 1000), una(datetime(2027, 3, 3, 15, 0), 990)
    noches, _ = noche.junta(dict([buena]), [vieja])
    assert list(noches) == ["2027-03-03", "2027-03-05"] and noches["2027-03-05"] == buena[1], "la noche del 4 falta: no es un cero"


@pytest.mark.parametrize("total, entra", [(1200, True), (1201, False), (800, True), (799, False)])
def test_19_un_salto_de_mas_del_20_por_ciento_no_entra(total, entra):
    antes = dict([una(datetime(2027, 3, 4, 23, 58), 1000)])
    nueva = una(HASTA, total)
    noches, dudosas = noche.junta(antes, [nueva])
    assert (nueva[0] in noches) is entra and dudosas == ([] if entra else [(nueva[0], nueva[1]["hasta"])])


def test_19_si_el_numero_nuevo_sigue_igual_mas_de_siete_dias_se_acepta_solo():
    noches, entro = dict([una(datetime(2027, 3, 4, 23, 58), 1700)]), []
    for d in range(1, 12):
        noches, _ = noche.junta(noches, [una(datetime(2027, 3, 4, 23, 58) + timedelta(days=d), 1000)])
        entro.append(len(noches) > 1)
    assert entro == [False] * 7 + [True] * 4


def test_28_guarda_400_noches_y_el_archivo_no_pasa_de_dos_megas():
    """Con 60 provincias, el doble de las que hoy llegan a 12 grifos."""
    lugares = {f"{i:04d}": [999] * 11 for i in range(101, 161)}
    noches, _ = noche.junta({}, [una(datetime(2027, 1, 1, 23) + timedelta(days=d), **lugares) for d in range(450)])
    assert len(noches) == 400 and min(noches) == "2027-02-20" and max(noches) == "2028-03-25"
    assert len(noche.texto(noches)) < 2_000_000


# --- la forma del archivo ---------------------------------------------------------------------------------------------------------

def test_lo_que_escribe_se_vuelve_a_leer_igual_con_una_noche_por_linea():
    noches = dict([una(HASTA), una(HASTA + timedelta(days=1))])
    assert noche.abre(noche.texto(noches)) == noches and noche.texto(noches).count("\n") == 4


def _con(cambia):
    doc = json.loads(noche.texto(dict([una(HASTA, **{"0401": [0, 60] + [0] * 9})])))
    cambia(doc, doc["noches"]["2027-03-05"])
    return json.dumps(doc)


DANADOS = {
    "nombre en lugar del código": lambda d, n: n["lugares"].update({RAZON: n["lugares"].pop("0401")}),
    "ruc en lugar del código": lambda d, n: n["lugares"].update({RUC: n["lugares"].pop("0401")}),
    "dirección en una cuenta": lambda d, n: n["lugares"]["0401"].__setitem__(0, DIRECCION),
    "campo de más en la noche": lambda d, n: n.update(grifo=GRIFO),
    "campo de más arriba": lambda d, n: d.update(ruc=RUC),
    "nota cambiada": lambda d, n: d.update(nota=DIRECCION),
    "texto en la hora": lambda d, n: n.update(hasta=f"2027-03-05T23:58:00 {RAZON}"),
    "hora de otra noche": lambda d, n: n.update(hasta="2027-03-09T23:58:00"),
    "fecha que no existe": lambda d, n: d["noches"].update({"2027-02-30": d["noches"].pop("2027-03-05")}),
    "hora con más cosas detrás": lambda d, n: n.update(hasta=n["hasta"] + ".123456"),
    "el año uno": lambda d, n: n.update(hasta="0001-01-01T00:00:00"),
    "cuenta negativa": lambda d, n: n["lugares"]["PE"].__setitem__(1, -1),
    "cuenta con decimales": lambda d, n: n["lugares"]["PE"].__setitem__(1, 1.5),
    "verdadero en vez de un número": lambda d, n: n["lugares"]["PE"].__setitem__(1, True),
    "cubeta de menos": lambda d, n: n["lugares"]["PE"].pop(),
    "sin el total del país": lambda d, n: n["lugares"].pop("PE"),
    "noche vacía": lambda d, n: d["noches"].update({"2027-03-05": None}),
    "otra versión": lambda d, n: d.update(schema="glp-noche/2"),
    "provincias en una lista": lambda d, n: n.update(lugares=["PE"]),
    "noches en una lista": lambda d, n: d.update(noches=[]),
}


@pytest.mark.parametrize("cambia", DANADOS.values(), ids=DANADOS)
def test_26_29_solo_pasan_fechas_codigos_y_cuentas(cambia):
    with pytest.raises(noche.NoSeEntiende) as e:
        noche.abre(_con(cambia))
    assert not any(x in str(e.value) for x in (RUC, RAZON, DIRECCION, GRIFO))


def test_29_al_escribir_rige_la_misma_forma():
    with pytest.raises(noche.NoSeEntiende):
        noche.texto(dict([una(HASTA, **{RAZON: [1] * 11})]))


@pytest.mark.parametrize("corte", [0, 1, 50, 300, -2, -4])
def test_26_un_archivo_cortado_no_se_toma_por_bueno(corte):
    with pytest.raises(noche.NoSeEntiende):
        noche.abre(noche.texto(dict([una(HASTA)]))[:corte])


# --- rehacer un día -----------------------------------------------------------------------------------------------------------------

def _verdad(registros, dia: date, ahora: datetime) -> dict[str, tuple[int, int]]:
    """Con la historia entera, que el Excel no tiene: (callados ese día, callados que además registraron en los 30 días anteriores a la copia)."""
    out = {}
    for lugar, suyos in registros.values():
        vistos = [r for r in suyos if r <= ahora]
        if vistos and (noche.noche_de(ahora) - vistos[-1].date()).days < 30:
            for u in (lugar, "PE"):
                out[u] = out.get(u, 0) + (not any(r.date() == dia for r in vistos))
    return out


@pytest.mark.parametrize("semilla", range(4))
@pytest.mark.parametrize("noches_despues", [0, 1, 2, 3])
def test_20_el_rango_de_un_dia_rehecho_siempre_contiene_la_verdad(semilla, noches_despues):
    registros, dia = historia(semilla, date(2027, 1, 20), 60), date(2027, 3, 5)
    ahora = datetime.combine(dia, datetime.min.time()) + timedelta(days=1 + noches_despues, seconds=5)
    cual, c, _ = copia(foto(registros, ahora), ahora)
    sale, verdad = noche.rehace({cual: c}, dia), _verdad(registros, dia, ahora)
    assert sale["estimado"] is True and sale["completo"] is True
    for u, (minimo, maximo, _) in sale["lugares"].items():
        assert minimo <= verdad[u] <= maximo
        if noches_despues == 0:
            assert minimo == verdad[u] == maximo, "la copia de la misma medianoche da el número exacto"
    ancho = sale["lugares"]["PE"][1] - sale["lugares"]["PE"][0]
    assert (ancho == 0) is (noches_despues == 0), "con cada noche que pasa se sabe menos, y el rango lo dice"


def test_20_sin_copia_en_tres_noches_no_hay_numero():
    noches = dict([una(datetime(2027, 3, 9, 23, 58)), una(datetime(2027, 3, 4, 23, 58))])
    assert noche.rehace(noches, date(2027, 3, 5)) is None
    assert noche.rehace(noches, date(2027, 3, 6))["copia"] == "2027-03-09"


@pytest.mark.parametrize("hasta, completo", [("2027-03-05T23:45:00", True), ("2027-03-05T23:44:59", False), ("2027-03-06T00:00:07", True), ("2027-03-05T18:40:00", False)])
def test_21_si_al_dia_le_faltaban_horas_lo_dice(hasta, completo):
    assert noche.rehace(dict([una(datetime.fromisoformat(hasta))]), date(2027, 3, 5))["completo"] is completo


# --- el Excel ----------------------------------------------------------------------------------------------------------------------

def test_10_las_columnas_en_otro_orden_o_sin_precio_dan_lo_mismo(tmp_path):
    todas = filas(HASTA, {"0401": 19})
    sin_precio = tuple(c for c in COLUMNAS[::-1] if c != "PRECIO_VENTA")
    assert copia(herramienta.lee(excel(tmp_path / "a.xlsx", todas))) == copia(herramienta.lee(excel(tmp_path / "b.xlsx", todas, sin_precio)))


@pytest.mark.parametrize("columna", noche.COLUMNAS)
def test_9_si_falta_una_columna_la_nombra(tmp_path, columna):
    cambiadas = tuple(f"{c}_NUEVA" if c == columna else c for c in COLUMNAS)
    with pytest.raises(LecturaCaida, match=columna):
        herramienta.lee(excel(tmp_path / "a.xlsx", filas(HASTA)[:3], cambiadas))


def test_9_mayusculas_y_espacios_en_los_titulos_no_son_otra_columna(tmp_path):
    distintas = {c: f" {c.lower()} " for c in COLUMNAS}
    todas = [{distintas[c]: v for c, v in f.items()} for f in filas(HASTA)]
    assert copia(herramienta.lee(excel(tmp_path / "a.xlsx", todas, tuple(distintas.values())))) == copia(filas(HASTA))


def test_29_de_la_hoja_solo_salen_cinco_columnas(tmp_path):
    for f in herramienta.lee(excel(tmp_path / "a.xlsx", filas(HASTA)[:3])):
        assert set(f) == set(noche.COLUMNAS) and not {RUC, RAZON, DIRECCION} & set(f.values())


def test_la_guia_dice_lo_mismo_que_el_programa():
    guia = (Path(herramienta.RAIZ) / "docs/tablero/combustibles.md").read_text(encoding="utf-8")
    assert "0:20" in guia and f"{herramienta.ABRE.day} de febrero de 2027" in guia and f"{noche.GUARDA} noches" in guia and "config/glp-noche.json" in guia
