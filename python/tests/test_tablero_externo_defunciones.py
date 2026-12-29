"""Muertes por toda causa del tablero. Los valores esperados se calcularon a mano, con las cuentas a la vista, sobre la cuenta del
archivo oficial con datos hasta el 23 de diciembre de 2026."""

from __future__ import annotations

import contextlib
import hashlib
import json
import re
from datetime import date

import pytest

from enso import sinadef
from enso.tablero import ext_defunciones as d
from enso.tablero import externo
from enso.tablero.ext_base import FuenteCaida
from tests.test_sinadef import tabla
from tests.test_tablero_externo import FIXTURES, contexto
from tests.test_tablero_externo_servicios import con

INDICE, TOTALES = (json.loads((FIXTURES / f"{n}.json").read_text(encoding="utf-8")) for n in ("peru-indice", "defunciones-totales"))
DOS = ["peru-indice", "defunciones-totales"]


def indice(cuerpo: str, **cambia) -> str:
    """El índice del recolector del Perú, con la entrada de los totales apuntando a ``cuerpo``."""
    sha = hashlib.sha256(cuerpo.encode()).hexdigest()
    *otras, suya = INDICE["entries"]
    return json.dumps({**INDICE, "entries": [*otras, {**suya, "sha256": sha, "file": f"files/{sha[:16]}.json", **cambia}]})


def cuenta(hasta: str = "2026-12-23", cambia=None, **mas) -> dict:
    """Lo que deja el recolector una noche, con su último día y con ``cambia(series)`` aplicado: departamento → mes → muertes."""
    datos = {**json.loads(json.dumps(TOTALES)), "hasta": hasta, **mas}
    if cambia:
        cambia(datos["series"])
    cuerpo = json.dumps(datos)
    return dict(zip(DOS, (indice(cuerpo), cuerpo)))


def mes_de(k: str) -> str:
    return k[1:].replace("_", "-")


def pon(lugar: str, **meses):
    """Cambia las muertes de un departamento: el total del país es la suma, y cambia igual."""
    return lambda series: series[lugar].update({mes_de(k): n for k, n in meses.items()})


def _y(*cambios):
    return lambda series: [cambia(series) for cambia in cambios]


def _solo_lima(mes: str, n: int):
    """Un mes con solo ``n`` muertes, todas en Lima."""
    def cambia(series):
        for lugar, meses in series.items():
            meses[mes_de(mes)] = n if lugar == "LIMA" else 0
    return cambia


def lee(respuestas: dict, ahora: str = "2026-12-24T15:00:00Z", estado=None):
    return con(d.muertes, respuestas, ahora, estado)


# --- Qué dice ------------------------------------------------------------------------------------------------------------

def test_noviembre_contra_noviembre():
    ids, lectura, pedidos = lee(cuenta())
    assert pedidos == DOS and [c for c, _ in lectura.avisos] == ["tablero-primera-lectura"]
    # 16 256 / 13 530 = 1,2015; 992 / 578 = 1,7163; 65 / 103 = 0,6311; 386 / 383 = 1,0078
    assert {c: ids[f"defunciones-cambio:{c}"]["valor"] for c in ("PE", "14", "01", "22")} == {"PE": 20, "14": 72, "01": -37, "22": 1}
    assert ids["defunciones-cambio:14"]["nombre"] == (
        "Muertes por toda causa ocurridas en el departamento en noviembre frente a noviembre de 2025 (992 hasta ahora contra 578; de -6 % a 16 % en los 12 meses "
        "anteriores), causa del cambio no establecida")
    assert ids["defunciones-cambio:PE"]["nombre"] == (  # la pantalla lee el mes de aquí: modelo1.js, «muertes»
        "Muertes por toda causa en noviembre frente a noviembre de 2025 (16.256 hasta ahora contra 13.530; de -5 % a 7 % en los 12 meses "
        "anteriores), causa del cambio no establecida")
    assert lectura.censo == (25, 25) and lectura.detalle == (
        "Certificados del archivo oficial, contados por el observatorio. Cada muerte va en el departamento donde ocurrió; en "
        "noviembre, 14 no dicen en cuál")


@pytest.mark.parametrize("sin_lugar, dice", [(0, "0"), (1, "menos de 5"), (4, "menos de 5"), (5, "5")])
def test_de_una_a_cuatro_personas_no_se_da_el_numero(sin_lugar, dice):
    _, lectura, _ = lee(cuenta(cambia=pon("SIN REGISTRO", _2026_11=sin_lugar)))
    assert lectura.detalle.endswith(f"en noviembre, {dice} no dicen en cuál")


def test_el_mes_en_curso_va_con_su_ultimo_dia_y_con_el_mes_entero_del_anio_anterior():
    i = lee(cuenta())[0]["defunciones-curso:PE"]
    assert (i["valor"], i["unidad"], i["datosHasta"]) == (14844, "personas", "2026-12-24T04:59:59Z")
    assert i["nombre"] == "Muertes por toda causa registradas del 1 al 23 de diciembre (todo diciembre de 2025: 14.323)"


def test_departamentos_que_suben_mas_que_en_cualquiera_de_sus_doce_meses():
    """Nueve: Lambayeque, La Libertad, Piura, Ucayali, Áncash, Callao, Lima, Cusco y Puno. Madre de Dios sube 33 %, pero ya
    había subido 47 % en uno de esos meses; Junín empata con su máximo."""
    i = lee(cuenta())[0]["defunciones-suben:PE"]
    assert (i["valor"], i["denominador"], i["unidad"]) == (9, 25, "departamentos")
    assert i["nombre"] == ("Departamentos donde las muertes de noviembre subieron más que en cualquiera de sus 12 meses anteriores "
                           "(en los 6 meses previos fueron de 0 a 5): Lambayeque (72 %), La Libertad (46 %), Piura (35 %), Ucayali "
                           "(34 %), Áncash (33 %), Callao (28 %), Lima (20 %), Cusco (15 %), Puno (9 %), causa del cambio no establecida")


def test_los_meses_previos_se_cuentan_igual_y_solo_desde_que_el_registro_es_comparable():
    """De mayo a octubre de 2026 fueron 2, 0, 1, 1, 2 y 5. En abril y antes, la cuenta usaría meses de antes de mayo de 2024,
    cuando el certificado electrónico todavía no era obligatorio. En enero se suman noviembre y diciembre, con su propio 9."""
    series = d._series(TOTALES)
    assert d._previos(series, "2026-11") == [0, 5, 6]
    assert d._previos(series, "2026-10") == [0, 2, 5]
    assert d._previos({**series, "PE": {**series["PE"], "2027-01": 1}}, "2027-01")[1:] == [9, 8]
    assert d._previos(series, "2027-05")[2] == d._previos(series, "2027-08")[2] == 12, "nunca más de un año"


def test_un_departamento_con_menos_de_cincuenta_hace_un_anio_no_cuenta_entre_los_que_suben():
    """Amazonas: 49 hace un año y 100 ahora subiría 104 %. Con 50 hace un año, sí cuenta."""
    def con_base(base):
        i = lee(cuenta(cambia=pon("AMAZONAS", m2025_11=base, m2026_11=100)))[0]
        return i["defunciones-suben:PE"], i["defunciones-cambio:01"]
    suben, cambio = con_base(49)
    assert (suben["valor"], suben["denominador"], cambio["valor"]) == (9, 24, None) and "Amazonas" not in suben["nombre"]
    suben, cambio = con_base(50)
    assert (suben["valor"], suben["denominador"], cambio["valor"]) == (10, 25, 100) and ": Amazonas (100 %)" in suben["nombre"]


def test_si_ninguno_sube_mas_que_antes_lo_dice_con_un_cero():
    def parejo(series):
        """Todos los meses iguales en cada departamento: ningún cambio pasa de 0 %."""
        for lugar, meses in series.items():
            meses.update(dict.fromkeys(meses, 20 if lugar == "SIN REGISTRO" else 500))
    i = lee(cuenta(cambia=parejo))[0]["defunciones-suben:PE"]
    assert (i["valor"], i["denominador"]) == (0, 25) and i["nombre"].endswith("(en los 6 meses previos fueron 0), causa del cambio no establecida")


def test_ninguna_cifra_da_nivel_ni_atribuye_causa():
    ids, _, _ = lee(cuenta())
    assert len(ids) == 28 and {i["nivel"] for i in ids.values()} == {None}
    compara = {k: i["nombre"].endswith(", causa del cambio no establecida") for k, i in ids.items()}
    assert compara == {k: k != "defunciones-curso:PE" for k in ids}, "un conteo no es un cambio: sus causas están en los certificados"


def test_la_fuente_es_el_registro_oficial_y_no_lleva_otro_nombre():
    assert "Minsa" in d.DEFUNCIONES.institucion and d.DEFUNCIONES.url.startswith("https://www.datosabiertos.gob.pe/")
    assert "ODC-BY" in d.DEFUNCIONES.licencia


# --- Qué mes se compara --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("hasta, compara, curso", [
    ("2026-12-06", "en octubre frente a octubre de 2025", "registradas en noviembre, que aún puede subir (todo noviembre de 2025"),
    ("2026-12-07", "en noviembre frente a noviembre de 2025", "registradas del 1 al 7 de diciembre (todo diciembre de 2025"),
])
def test_un_mes_se_compara_cuando_pasaron_siete_dias_del_siguiente(hasta, compara, curso):
    ids, _, _ = lee(_con_diciembre(int(hasta[-2:])), f"{hasta}T23:00:00Z")
    assert compara in ids["defunciones-cambio:PE"]["nombre"] and curso in ids["defunciones-curso:PE"]["nombre"]


def test_en_enero_compara_con_el_anio_que_toca():
    def enero(series):
        for meses in series.values():
            meses["2027-01"] = 1
    ids, _, _ = lee(cuenta("2027-01-07", enero), "2027-01-08T15:00:00Z")
    assert "en diciembre frente a diciembre de 2025 (14.844 hasta ahora contra 14.323" in ids["defunciones-cambio:PE"]["nombre"]
    assert "del 1 al 7 de enero (todo enero de 2026: 14.644)" in ids["defunciones-curso:PE"]["nombre"]


def test_lo_que_cuenta_el_recolector_alcanza_para_comparar_en_cualquier_mes():
    """El tablero necesita hasta 36 meses antes del mes que compara; el recolector manda años enteros."""
    for anio in (2027, 2028, 2031):
        for dia in ("-01-01", "-01-07", "-02-06", "-02-07", "-06-15", "-12-31"):
            hasta = f"{anio}{dia}"
            mandados = sinadef.cuenta(tabla([(hasta, "LIMA"), *((f"{a}-{m:02d}-01", "LIMA") for a in range(2020, anio) for m in range(1, 13))]))
            assert min(mandados["series"]["LIMA"]) <= d._desde(d._cerrado(date.fromisoformat(hasta)))


def test_el_dato_de_hoy_no_lleva_una_hora_que_no_ha_llegado():
    ids, _, _ = lee(cuenta("2026-12-24"))
    assert ids["defunciones-curso:PE"]["datosHasta"] == "2026-12-24T15:00:00Z"


# --- Pocas muertes y huecos ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("n, valor", [(50, -51), (49, None)])
def test_con_menos_de_cincuenta_no_hay_porcentaje(n, valor):
    i = lee(cuenta(cambia=pon("AMAZONAS", m2026_11=n)))[0]["defunciones-cambio:01"]  # 50 / 103 = 0,4854
    assert i["valor"] == valor and ("muy pocas" in (i["motivo"] or "")) == (valor is None)


def test_un_conteo_de_uno_a_cuatro_no_aparece_ni_en_el_texto():
    i = lee(cuenta(cambia=lambda series: series["PASCO"].update(dict.fromkeys(series["PASCO"], 3))))[0]["defunciones-cambio:19"]
    assert i["estado"] == "sin_dato" and not re.search(r"\b3\b", i["nombre"] + i["motivo"])
    with pytest.raises(FuenteCaida, match="trae menos de 5 muertes en Pasco y el mes anterior 95"):  # el motivo también se lee
        lee(cuenta(cambia=pon("PASCO", m2026_11=3)))


def test_un_departamento_sin_un_mes_es_un_hueco_y_no_un_cero():
    def quita(series):
        series["TUMBES"] = {mes: n for mes, n in series["TUMBES"].items() if mes >= "2025-01"}
    ids, lectura, _ = lee(cuenta(cambia=quita))
    assert (ids["defunciones-cambio:24"]["valor"], lectura.censo) == (None, (25, 24))
    assert "no trae" in ids["defunciones-cambio:24"]["motivo"]


# --- Lo que no cuadra no se publica --------------------------------------------------------------------------------------

def _nombre_nuevo(series):
    series["LIMA METROPOLITANA Y ALREDEDORES"] = series.pop("LIMA")


def _todo_por_diez(series):
    for meses in series.values():
        meses.update({mes: n * 10 for mes, n in meses.items()})


def _falta(mes: str):
    def cambia(series):
        for meses in series.values():
            meses.pop(mes, None)
    return cambia


def _a_otro_lugar(series, mes: str, n: int):
    """Lo que deja el contador cuando el departamento de una línea no es uno de los 25."""
    series["LIMA"][mes] -= n
    series["OTRO LUGAR"] = {mes: n}


def _con_indice(**cambia) -> dict:
    r = cuenta()
    return {**r, DOS[0]: indice(r[DOS[1]], **cambia)}


@pytest.mark.parametrize("respuestas, dice", [
    (cuenta(cambia=_nombre_nuevo), "departamento desconocido"),
    (cuenta(cambia=_todo_por_diez), "fuera de lo creíble"),
    (cuenta(cambia=lambda series: series.clear()), "no trae todos los meses"),
    (cuenta(cambia=_falta("2024-05")), "no trae todos los meses"),
    (cuenta(filas=1_499_999), "menos registros"),
    (cuenta(filas=10_000_001), "10.000.001 registros"),
    (cuenta("2026-12-25"), "fecha futura"),
    (cuenta("23/12/2026"), "no sabe leer"),
    (cuenta(esquema="enso-defunciones/2"), "cambió de forma"),
    ({**cuenta(), DOS[0]: "<html>Mantenimiento</html>"}, "índice .* no se puede leer"),
    ({**cuenta(), DOS[0]: json.dumps({**INDICE, "entries": INDICE["entries"][:1]})}, "falta actualizar su programa"),
    (_con_indice(file=None, error="HTTP 403"), "no pudo traer o contar el archivo del Minsa"),
    (_con_indice(sha256="0" * 64), "no son de la misma noche"),
    (cuenta(cambia=lambda series: series["LIMA"].update({"2026-13": 1})), "no sabe leer"),
    (cuenta(cambia=lambda series: series["LIMA"].update({"\ud800": 1})), "no sabe leer"),
    # Una de cada mil de las 1 628 318 líneas son 1628.
    (cuenta(ilegibles=1629), "trae 1629 líneas sin una fecha"),
    # Con un nombre que no se reconoce caben 10; sin nombre ya había 14 en cada noviembre, y entre los dos caben 50.
    (cuenta(cambia=lambda series: _a_otro_lugar(series, "2026-11", 11)), "trae 25 muertes de noviembre de 2026 sin un departamento"),
    (cuenta(cambia=lambda series: _a_otro_lugar(series, "2025-11", 11)), "trae 25 muertes de noviembre de 2025 sin un departamento"),
    (cuenta(cambia=pon("SIN REGISTRO", m2026_11=51)), "trae 51 muertes de noviembre de 2026 sin un departamento"),
    (cuenta(cambia=_y(lambda series: _a_otro_lugar(series, "2026-11", 10), pon("SIN REGISTRO", m2026_11=41))),
     "trae 51 muertes de noviembre de 2026 sin un departamento"),
])
def test_lo_que_no_cuadra_no_se_publica(respuestas, dice):
    with pytest.raises(FuenteCaida) as cae:
        lee(respuestas)
    assert re.search(dice, f"{cae.value} {cae.value.tecnico}")


@pytest.mark.parametrize("filas", [1_500_000, 10_000_000])
def test_los_registros_del_borde_todavia_valen(filas):
    assert lee(cuenta(filas=filas))[0]["defunciones-cambio:PE"]["valor"] == 20


def test_pocas_lineas_sin_fecha_o_sin_departamento_no_detienen_la_cuenta():
    ids, lectura, _ = lee(cuenta(cambia=_y(lambda series: _a_otro_lugar(series, "2026-11", 10), pon("SIN REGISTRO", m2026_11=40)),
                                 ilegibles=1628))
    assert ids["defunciones-cambio:PE"]["valor"] == 20 and "noviembre, 50 no dicen en cuál" in lectura.detalle
    assert lectura.detalle.endswith(". Líneas del archivo que no se pudieron leer y no están en ninguna cifra: 1628")


@pytest.mark.parametrize("dia, filas, ilegibles, vale", [
    # Un día suma unas 540 líneas y una de cada mil no llega a 1: se aceptan 10. Con 20 000 líneas nuevas, 20.
    ("2026-12-24", 540, 10, True), ("2026-12-24", 540, 11, False), ("2026-12-26", 20_000, 20, True), ("2026-12-26", 20_000, 21, False)])
def test_de_las_lineas_nuevas_casi_todas_tienen_que_traer_su_fecha(dia, filas, ilegibles, vale):
    """Las 1600 de antes no cuentan. Si a Lambayeque le faltaran sus fechas desde noviembre, parecería que ahí ya no muere nadie."""
    estado: dict = {}
    lee(cuenta(ilegibles=1600), estado=estado)
    nueva = cuenta(dia, filas=TOTALES["filas"] + filas, ilegibles=1600 + ilegibles)
    with contextlib.nullcontext() if vale else pytest.raises(FuenteCaida, match=f"trae {ilegibles} líneas sin una fecha"):
        assert lee(nueva, "2026-12-27T15:00:00Z", estado)[0]["defunciones-cambio:PE"]["valor"] == 20


def test_las_lineas_sin_fecha_se_suman_mientras_se_compara_el_mismo_mes():
    """Diez cada noche son 300 al mes: las muertes de Ucayali, y ahí se leería una baja. Con otro mes la suma empieza de nuevo."""
    estado: dict = {}
    noche = lambda dia, n, hora=15: lee(_con_diciembre(dia, ilegibles=n), f"2026-12-{dia + 1:02d}T{hora}:00:00Z", estado)
    noche(5, 1600), noche(6, 1610)  # se compara octubre
    with pytest.raises(FuenteCaida, match="trae 11 líneas sin una fecha"):
        noche(7, 1611)
    noche(7, 1610, 21), noche(8, 1620)  # noviembre: la cuenta parte de las 1610 del día 7
    with pytest.raises(FuenteCaida, match="trae 11 líneas sin una fecha"):
        noche(9, 1621)


@pytest.mark.parametrize("mes, n, vale", [
    ("2025-02", 8_000, True), ("2025-02", 7_999, False), ("2025-02", 60_000, True), ("2025-02", 60_001, False),
    ("2026-12", 60_001, False), ("2026-12", 0, True)])
def test_un_mes_del_pais_tiene_que_ser_creible(mes, n, vale):
    with contextlib.nullcontext() if vale else pytest.raises(FuenteCaida, match="fuera de lo creíble"):
        d._creible({**d._series(TOTALES)["PE"], mes: n}, "2026-11")


def test_un_mes_en_curso_sin_ninguna_muerte_registrada_es_un_hueco():
    ids = lee(cuenta(cambia=_solo_lima("m2026_12", 0)))[0]
    assert (ids["defunciones-curso:PE"]["valor"], ids["defunciones-cambio:PE"]["valor"]) == (None, 20)


@pytest.mark.parametrize("falta, vale", [("2024-12", True), ("2025-01", False), ("2027-06", False)])
def test_hacen_falta_los_tres_anios_enteros(falta, vale):
    """De enero de 2028 hacen falta los 36 meses anteriores: el primero es enero de 2025."""
    total = {f"{anio}-{m:02d}": 14_000 for anio in range(2024, 2028) for m in range(1, 13)} | {"2028-01": 14_000}
    del total[falta]
    with contextlib.nullcontext() if vale else pytest.raises(FuenteCaida, match="todos los meses"):
        d._creible(total, "2028-01")


def test_el_dia_de_hoy_es_el_de_lima():
    """A las 03:00 UTC del 25 en Lima todavía es 24: un dato del 25 sería del futuro. A las 05:00 UTC ya es 25."""
    with pytest.raises(FuenteCaida, match="fecha futura"):
        lee(cuenta("2026-12-25"), "2026-12-25T04:59:59Z")
    assert lee(cuenta("2026-12-25"), "2026-12-25T05:00:00Z")[0]


@pytest.mark.parametrize("cambia", [
    lambda series: series.update({"ALERTA ROJA: EVACUE": {"2026-11": 1}}), lambda series: series["LIMA"].update({"2026-11": "ALERTA ROJA"}),
    lambda series: series.update({"\ud800ALERTA ROJA": {"2026-11": 1}})])
def test_lo_que_escribe_la_fuente_no_llega_a_la_pantalla(cambia):
    """El motivo se lee en el tablero: lo que trae el archivo va aparte, para quien mantiene el robot, y también se recuerda. Tiene
    que poder escribirse: un ``\\ud800`` suelto detendría la corrida al guardar la memoria de todas las fuentes."""
    estado: dict = {}
    for hora in ("2026-12-24T15:00:00Z", "2026-12-24T16:00:00Z"):
        with pytest.raises(FuenteCaida) as e:
            lee(cuenta(cambia=cambia), hora, estado)
        assert "ALERTA" not in str(e.value) and e.value.tecnico
        assert json.dumps(estado, ensure_ascii=False).encode()


def test_dos_nombres_del_mismo_departamento_se_suman():
    def con_tilde(series):
        series["ÁNCASH"] = {"2026-11": 100}
        series["ANCASH"]["2026-11"] -= 100
    antes, ahora = (lee(cuenta(cambia=c))[0]["defunciones-cambio:02"] for c in (None, con_tilde))
    assert (antes["valor"], antes["nombre"]) == (ahora["valor"], ahora["nombre"]) and antes["valor"] == 33


def test_si_deja_de_cuadrar_la_lectura_anterior_no_sigue_como_actual():
    estado: dict = {}
    lee(cuenta(), estado=estado)
    mala = cuenta("2026-12-24", _falta("2026-05"))
    for hora, pedidos in (("2026-12-24T21:00:00Z", 3), ("2026-12-25T02:59:00Z", 0)):
        antes = json.dumps(estado)
        with pytest.raises(FuenteCaida, match="todos los meses"):
            lee(mala, hora, estado)
        assert (json.dumps(estado) != antes) == bool(pedidos), "la falla se recuerda: no se vuelve a pedir cada hora"
    assert lee(cuenta("2026-12-24"), "2026-12-25T03:00:00Z", estado)[0]["defunciones-cambio:PE"]["valor"] == 20


def test_un_archivo_a_medias_no_pasa_aunque_insista():
    """La lectura buena se recuerda a través de las fallas: si no, el mismo archivo corto valdría a la segunda."""
    estado: dict = {}
    lee(cuenta(filas=1_700_000), estado=estado)
    corto = cuenta("2026-12-24", filas=1_650_000)
    for hora in ("2026-12-24T21:00:00Z", "2026-12-25T03:00:00Z", "2026-12-25T09:00:00Z"):
        with pytest.raises(FuenteCaida, match="menos registros"):
            lee(corto, hora, estado)
    ids, _, _ = lee(cuenta(filas=1_700_000), "2026-12-25T15:00:00Z", estado)  # vuelve justo lo que ya se había leído
    assert (ids["defunciones-cambio:PE"]["valor"], "falla" in estado["defunciones"]) == (20, False)


def test_si_tras_una_falla_no_hay_respuesta_lo_anterior_no_vuelve():
    estado: dict = {}
    lee(cuenta(), estado=estado)
    with pytest.raises(FuenteCaida, match="todos los meses"):
        lee(cuenta("2026-12-24", _falta("2026-05")), "2026-12-24T21:00:00Z", estado)
    with pytest.raises(FuenteCaida, match="a tiempo"):
        lee(dict.fromkeys(DOS, FuenteCaida("no respondió a tiempo")), "2026-12-25T03:00:00Z", estado)


def test_una_cuenta_que_no_se_puede_leer_tambien_se_recuerda():
    """«series» vacía no es un silencio: hay cuenta nueva y no sirve. La lectura anterior no vuelve aunque después no haya otra."""
    estado: dict = {}
    lee(cuenta(), estado=estado)
    with pytest.raises(FuenteCaida, match="no sabe leer") as e:
        lee(cuenta("2026-12-24", series=None), "2026-12-24T21:00:00Z", estado)
    assert "AttributeError" in e.value.tecnico
    with pytest.raises(FuenteCaida, match="a tiempo"):
        lee(dict.fromkeys(DOS, FuenteCaida("no respondió a tiempo")), "2026-12-25T03:00:00Z", estado)


# --- Contra qué se compara cada lectura ----------------------------------------------------------------------------------

def _por(mes: str, cuanto: float, solo: str = ""):
    """El mes con sus muertes multiplicadas, en todo el país o en un departamento."""
    def cambia(series):
        for lugar, meses in series.items():
            if mes in meses and solo in ("", lugar):
                meses[mes] = int(meses[mes] * cuanto)
    return cambia


def _reparte(mes: str, suma: int):
    """``suma`` muertes más en un mes, repartidas para que ningún departamento pase de su propio tope."""
    def cambia(series):
        suyas = [m for m in series.values() if m.get(mes, 0) >= 50]
        base = sum(m[mes] for m in suyas)
        partes = [suma * m[mes] // base for m in suyas]
        for m, parte in zip(suyas, partes):
            m[mes] += parte
        series["LIMA"][mes] += suma - sum(partes)
    return cambia


def _como_octubre(n: int, mes: str = "2026-11"):
    """Un mes con ``n`` muertes en el país, repartidas entre los departamentos como en octubre."""
    def cambia(series):
        total = sum(meses["2026-10"] for meses in series.values())
        for meses in series.values():
            meses[mes] = meses["2026-10"] * n // total
        series["LIMA"][mes] += n - sum(meses[mes] for meses in series.values())
    return cambia


@pytest.mark.parametrize("cambia, dice", [
    # Octubre tuvo 14 949 muertes, 482,2 por día, y noviembre 16 256, 541,9 por día: 12 % más. Con el 70 % queda 21 % por debajo.
    (_por("2026-11", 0.7), "noviembre de 2026 trae 11.3.. muertes en Perú y el mes anterior 14.949"),
    (_por("2026-11", 2), "noviembre de 2026 trae 32.512 muertes"),
    # El otro mes de la cuenta: con el 70 % de noviembre de 2025, el 20 % más sería un 72 %.
    (_por("2025-11", 0.7), "noviembre de 2025 trae 94.. muertes en Perú y el mes anterior 14.340"),
    (_por("2026-11", 1.2), "noviembre de 2026 trae 19.4.. muertes en Perú"),
    # 482,2 × 30 días = 14 466,8: caben de 14 466,8 × 0,8 = 11 573,4 a 14 466,8 × 1,3 = 18 806,8.
    (_y(_como_octubre(11_574), _por("2026-12", 0.5)), None), (_y(_como_octubre(11_573), _por("2026-12", 0.5)), "11.573 muertes en Perú"),
    (_como_octubre(18_806), None), (_como_octubre(18_807), "18.807 muertes en Perú"),
    # Un departamento solo no se nota en el total. Con 100 el mes anterior el azar suma 70 puntos, 7 entre la raíz de 100: puede
    # bajar 90 % y subir 120 %. Por día, 100 en octubre son 96,8 en noviembre: de 9,7 a 212,9.
    (_por("2026-11", 0.05, "LAMBAYEQUE"), "noviembre de 2026 trae 49 muertes en Lambayeque y el mes anterior 730"),
    (_por("2025-11", 0.05, "LAMBAYEQUE"), "noviembre de 2025 trae 28 muertes en Lambayeque"),
    (pon("AMAZONAS", m2026_10=100, m2026_11=10), None), (pon("AMAZONAS", m2026_10=100, m2026_11=9), "9 muertes en Amazonas"),
    (pon("AMAZONAS", m2026_10=100, m2026_11=212), None), (pon("AMAZONAS", m2026_10=100, m2026_11=213), "213 muertes en Amazonas"),
    # Con menos de 50 no hay qué medir. Con 50 caben 48,4 × 2,49 = 120,5.
    (pon("AMAZONAS", m2026_10=49, m2026_11=200), None), (pon("AMAZONAS", m2026_10=50, m2026_11=120), None),
    (pon("AMAZONAS", m2026_10=50, m2026_11=121), "121 muertes en Amazonas"),
    # Dos meses seguidos a medias no se notan entre ellos, y un mes viejo dañado mueve el rango de los 12 meses anteriores. De los
    # meses anteriores a mayo de 2024 no se usa ninguno.
    (_y(_por("2026-10", 0.6), _por("2026-11", 0.6), _por("2026-12", 0.6)), "octubre de 2026 trae 89.. muertes en Perú y el mes anterior 13.827"),
    (_por("2026-03", 2), "marzo de 2026 trae 29.844 muertes en Perú"), (_por("2024-06", 0.65), "junio de 2024 trae 90.. muertes"), (_por("2024-04", 0.5), None),
    # Noviembre fue de 541,9 muertes por día: en los 23 días de diciembre caben 23 × 541,9 × 1,5 = 18 694.
    (_como_octubre(18_694, "2026-12"), None), (_como_octubre(18_695, "2026-12"), "diciembre de 2026 trae 18.695 muertes en 23 días")])
def test_sin_una_lectura_anterior_cada_mes_se_mide_con_el_que_lo_antecede(cambia, dice):
    if dice is None:
        assert lee(cuenta(cambia=cambia))[1].avisos
        return
    with pytest.raises(FuenteCaida, match=dice):
        lee(cuenta(cambia=cambia))


@pytest.mark.parametrize("ultima", [None, "2026-12-31"])
def test_un_diciembre_como_va_se_acepta_en_enero_aunque_no_haya_una_lectura_anterior(ultima):
    """Diciembre lleva 14 844 muertes en 23 días: entero serían 20 007, 23 % más que noviembre y 19 % más por día. También en
    Lambayeque (52 %), La Libertad (49 %) y Lima (34 %). Rechazarlo escondería justo el mes en que más sube."""
    def enero(dias: int):
        def aplica(series):
            _por("2026-12", 31 / 23)(series)
            for meses in series.values():
                meses["2027-01"] = meses["2026-12"] * dias // 31
        return cuenta(f"2027-01-{dias:02d}", aplica)
    estado: dict = {}
    if ultima:
        lee(cuenta("2026-12-31", _por("2026-12", 31 / 23)), "2027-01-01T15:00:00Z", estado)
    for dia in (7, 24):
        ids, _, _ = lee(enero(dia), f"2027-01-{dia + 1:02d}T15:00:00Z", estado if ultima else None)
        assert ids["defunciones-cambio:PE"]["valor"] == 40  # 19 996 / 14 323: cada departamento se redondea hacia abajo


def test_si_el_mes_que_sigue_ya_termino_su_ritmo_es_el_del_mes_entero():
    """El 3 de enero se compara noviembre, y lo que sigue es diciembre con sus 31 días: caben 31 × 541,9 × 1,5 = 25 196."""
    for n, vale in ((25_196, True), (25_197, False)):
        with contextlib.nullcontext() if vale else pytest.raises(FuenteCaida, match="25.197 muertes en 31 días"):
            lee(cuenta("2027-01-03", _como_octubre(n, "2026-12")), "2027-01-04T15:00:00Z")


@pytest.mark.parametrize("dias, cuanto", [(2, 1.2), (3, 1.3), (5, 1.5)])
def test_a_un_mes_que_ya_termino_no_le_caben_los_dias_del_siguiente(dias, cuanto):
    """La última cuenta es del 30 de noviembre. Repetido en parte, el 7 de diciembre se publicaba un 44, 56 u 80 % en vez de un
    20 %, y el archivo bueno ya no se aceptaba."""
    estado: dict = {}
    lee(cuenta("2026-11-30", _falta("2026-12")), "2026-12-01T15:00:00Z", estado)
    with pytest.raises(FuenteCaida, match="muchas más muertes de noviembre de 2026 en"):
        lee(_con_diciembre(dias, _por("2026-11", cuanto)), f"2026-12-{dias + 1:02d}T15:00:00Z", estado)
    assert lee(_con_diciembre(8), "2026-12-09T15:00:00Z", estado)[0]["defunciones-cambio:PE"]["valor"] == 20


@pytest.mark.parametrize("hasta, dia, suma, vale", [
    # A noviembre le quedaban dos días el 28 y ninguno el 30, más los dos últimos de cada cuenta, que están a medias: 1500 por día.
    ("2026-11-28", 5, 6000, True), ("2026-11-28", 5, 6001, False), ("2026-11-30", 5, 3000, True), ("2026-11-30", 5, 3001, False),
    # Si solo pasó un día, uno, aunque sean menos que el 10 % de un mes terminado: 16 256 × 0,1 + 10 = 1635,6.
    ("2026-11-28", 1, 4500, True), ("2026-11-28", 1, 4501, False), ("2026-11-30", 1, 1635, True), ("2026-11-30", 1, 1636, False)])
def test_a_un_mes_en_curso_solo_le_caben_los_dias_que_le_quedaban(hasta, dia, suma, vale):
    estado: dict = {}
    lee(cuenta(hasta, _falta("2026-12")), "2026-12-01T15:00:00Z", estado)
    with contextlib.nullcontext() if vale else pytest.raises(FuenteCaida, match="muchas más muertes de noviembre de 2026 en Perú"):
        lee(_con_diciembre(dia, _reparte("2026-11", suma)), f"2026-12-{dia + 1:02d}T15:00:00Z", estado)


@pytest.mark.parametrize("ultima, falta", [("2026-11-30", "2026-12"), ("2026-11-28", "2026-12")])
def test_si_nadie_vio_empezar_el_mes_siguiente_el_cerrado_se_mide_como_la_primera_vez(ultima, falta):
    """Tras una semana sin cuentas, a noviembre le cabían 2000 muertes por día: repetido a medias pasaba, y el bueno ya no."""
    estado: dict = {}
    lee(cuenta(ultima, _falta(falta)), "2026-12-01T15:00:00Z", estado)
    with pytest.raises(FuenteCaida, match="noviembre de 2026 trae 24.3.. muertes en Perú y el mes anterior 14.949"):
        lee(_con_diciembre(7, _por("2026-11", 1.5)), "2026-12-08T15:00:00Z", estado)
    ids, lectura, _ = lee(_con_diciembre(8), "2026-12-09T15:00:00Z", estado)
    assert ids["defunciones-cambio:PE"]["valor"] == 20 and lectura.avisos == []


def test_una_cuenta_de_otra_noche_se_muestra_y_se_avisa():
    """Si el equipo en el Perú no pudo contar, sube la cuenta anterior y anota por qué (``peru_collector.carry_forward``)."""
    estado: dict = {}
    vieja = _con_indice(carried=True, last_attempt={"at": "2026-12-25T02:11:00+00:00", "status": 200, "error": "no se pudo contar: \ud800"})
    lee(cuenta(), estado=estado)
    for hora in ("2026-12-25T15:00:00Z", "2026-12-25T16:00:00Z"):
        ids, lectura, _ = lee(vieja, hora, estado)
        assert ids["defunciones-cambio:PE"]["valor"] == 20
        assert [c for c, m in lectura.avisos if m.endswith(" esta noche: no se pudo contar: \\ud800")] == ["tablero-fuente-caida"]
        assert json.dumps(estado, ensure_ascii=False).encode(), "lo que escribe el índice no detiene la corrida al guardar la memoria"
    assert "tablero-fuente-caida" not in [c for c, _ in lee(cuenta("2026-12-24"), "2026-12-25T21:00:00Z", estado)[1].avisos]


def test_solo_hasta_que_haya_otra_con_que_comparar_se_avisa_que_es_la_primera():
    estado: dict = {}
    codigos = lambda hora, r: [c for c, _ in lee(r, hora, estado)[1].avisos]
    with pytest.raises(FuenteCaida):
        lee(cuenta(cambia=_falta("2026-05")), "2026-12-24T09:00:00Z", estado)
    assert codigos("2026-12-24T15:00:00Z", cuenta()) == ["tablero-primera-lectura"], "una falla no es una lectura con que comparar"
    assert codigos("2026-12-24T16:00:00Z", cuenta()) == codigos("2026-12-24T21:00:00Z", cuenta()) == ["tablero-primera-lectura"]
    assert codigos("2026-12-25T03:00:00Z", cuenta("2026-12-24")) == []


def _con_diciembre(dias: int, cambia=None, **mas):
    """Diciembre con ``dias`` días cargados, repartido como el archivado, que tiene 23."""
    def aplica(series):
        _por("2026-12", dias / 23)(series)
        if cambia:
            cambia(series)
    return cuenta(f"2026-12-{dias:02d}", aplica, **mas)


@pytest.mark.parametrize("cambia, dice", [
    (_por("2026-11", 2), "el archivo trae muchas más muertes de noviembre de 2026 en Perú que la lectura anterior: puede estar incompleto o"),
    (_por("2026-11", 2, "AMAZONAS"), "muchas más muertes de noviembre de 2026 en Amazonas que la lectura anterior")])
def test_el_dia_que_un_mes_se_cierra_tampoco_puede_venir_repetido(cambia, dice):
    """El 6 de diciembre se comparaba octubre; el 7, noviembre. Doblado, el país habría subido 140 %."""
    estado: dict = {}
    assert "octubre" in lee(_con_diciembre(6), "2026-12-07T15:00:00Z", estado)[0]["defunciones-cambio:PE"]["nombre"]
    with pytest.raises(FuenteCaida, match=dice):
        lee(_con_diciembre(7, cambia), "2026-12-08T15:00:00Z", estado)
    assert lee(_con_diciembre(8), "2026-12-09T15:00:00Z", estado)[0]["defunciones-cambio:PE"]["valor"] == 20


@pytest.mark.parametrize("hasta, suma, vale", [
    # Un día después caben 1500 muertes más en el mes en curso; dos días después, 3000. Si el recolector repite la cuenta el mismo
    # día vale como un día.
    ("2026-12-23", 1500, True), ("2026-12-23", 1501, False),
    ("2026-12-24", 1500, True), ("2026-12-24", 1501, False), ("2026-12-25", 3000, True), ("2026-12-25", 3001, False)])
def test_el_mes_en_curso_del_pais_no_crece_mas_de_1500_muertes_por_dia(hasta, suma, vale):
    estado: dict = {}
    lee(cuenta(), estado=estado)
    lima = TOTALES["series"]["LIMA"]["2026-12"]
    with contextlib.nullcontext() if vale else pytest.raises(FuenteCaida, match="muchas más muertes de diciembre de 2026 en Perú que la"):
        lee(cuenta(hasta, pon("LIMA", m2026_12=lima + suma)), "2026-12-26T15:00:00Z", estado)


@pytest.mark.parametrize("n, vale", [(2 * 1500, True), (2 * 1500 + 1, False)])
def test_un_mes_que_no_estaba_en_la_ultima_lectura_parte_de_cero(n, vale):
    """Del 31 de diciembre al 2 de enero son dos días."""
    def enero(series):
        series["LIMA"]["2027-01"] = n
    estado: dict = {}
    lee(cuenta("2026-12-31"), "2027-01-01T15:00:00Z", estado)
    with contextlib.nullcontext() if vale else pytest.raises(FuenteCaida, match="muchas más muertes de enero de 2027"):
        lee(cuenta("2027-01-02", enero), "2027-01-03T15:00:00Z", estado)


@pytest.mark.parametrize("lugar", sorted(x for x in TOTALES["series"] if x not in d.SIN_LUGAR))
def test_un_departamento_repetido_de_una_noche_a_otra_no_pasa(lugar):
    """El mes en curso crece cada día, pero no el doble en uno. Si pasara, al cerrarse el mes se leería un alza que no hubo."""
    estado: dict = {}
    lee(_con_diciembre(22), "2026-12-23T15:00:00Z", estado)
    with pytest.raises(FuenteCaida, match="muchas más muertes de diciembre de 2026"):
        lee(cuenta(cambia=_por("2026-12", 2, lugar)), estado=estado)


def test_un_alza_enorme_que_crece_dia_a_dia_se_publica():
    """En la pandemia murieron en Loreto unas cinco veces más personas que en un mes normal. Es lo que esta fuente tiene que mostrar."""
    estado: dict = {}
    for dia in range(1, 24):
        ids, _, _ = lee(_con_diciembre(dia, _por("2026-12", 5, "LORETO")), f"2026-12-{dia + 1:02d}T15:00:00Z", estado)
    assert ids["defunciones-curso:PE"]["valor"] == 14_844 + 4 * 254  # Loreto lleva 254
    assert "falla" not in estado["defunciones"]


def test_si_faltan_muertes_recientes_no_se_publica_aunque_el_archivo_pese_casi_igual():
    """Sin la octava parte de noviembre faltan 2 000 de 1,6 millones de registros, y el 20 % más se leería como un 5 %."""
    def octava(series):
        for meses in series.values():
            meses["2026-11"] = meses.get("2026-11", 0) * 7 // 8
    estado: dict = {}
    lee(cuenta(), estado=estado)
    with pytest.raises(FuenteCaida, match="menos muertes de noviembre de 2026"):
        lee(cuenta("2026-12-24", octava), "2026-12-24T21:00:00Z", estado)


@pytest.mark.parametrize("serie, mes, n, dice", [
    # Lima tuvo 5495 en noviembre: el 1 % son 54,95. Amazonas, 65: ahí mandan las 10 muertes.
    ("LIMA", "m2026_11", 5441, None), ("LIMA", "m2026_11", 5440, "menos muertes de noviembre de 2026 en Lima que la"),
    ("AMAZONAS", "m2026_11", 55, None), ("AMAZONAS", "m2026_11", 54, "menos muertes de noviembre de 2026 en Amazonas que la"),
    # Un mes cerrado del departamento gana hasta 65 × 1,25 + 10 = 91,25; el del país, hasta 16 256 × 1,1 + 10 = 17 891,6.
    ("AMAZONAS", "m2026_11", 91, None), ("AMAZONAS", "m2026_11", 92, "muchas más muertes de noviembre de 2026 en Amazonas que la"),
    ("LIMA", "m2026_11", 7130, "muchas más muertes de noviembre de 2026 en Lima que la"),
    # El mes en curso crece todos los días. Lambayeque lleva 1115 y tuvo 992 en noviembre: en un día le caben 10 × 992 / 30 = 330,7.
    ("LAMBAYEQUE", "m2026_12", 1445, None),
    ("LAMBAYEQUE", "m2026_12", 1446, "muchas más muertes de diciembre de 2026 en Lambayeque que la"),
    # Una muerte sin lugar puede pasar a su departamento.
    ("SIN REGISTRO", "m2026_08", 0, None)])
def test_cuanto_puede_cambiar_un_mes_entre_dos_lecturas(serie, mes, n, dice):
    estado: dict = {}
    lee(cuenta(), estado=estado)
    otra = cuenta("2026-12-24", pon(serie, **{mes: n}))
    if dice is None:
        assert lee(otra, "2026-12-24T21:00:00Z", estado)[0]
        return
    with pytest.raises(FuenteCaida, match=dice):
        lee(otra, "2026-12-24T21:00:00Z", estado)


@pytest.mark.parametrize("sube, vale", [(1635, True), (1636, False)])
def test_un_mes_cerrado_del_pais_no_crece_mas_de_un_diez_por_ciento(sube, vale):
    """16 256 × 1,1 + 10 = 17 891,6: caben 1635 más."""
    estado: dict = {}
    lee(cuenta(), estado=estado)
    with contextlib.nullcontext() if vale else pytest.raises(FuenteCaida, match="noviembre de 2026 en Perú que la"):
        lee(cuenta("2026-12-24", _reparte("2026-11", sube)), "2026-12-24T21:00:00Z", estado)


def test_al_cambiar_de_anio_los_meses_que_ya_no_se_piden_no_son_una_perdida():
    estado: dict = {}
    lee(cuenta(), estado=estado)
    guardado = estado["defunciones"]
    guardado["series"]["PE"]["2022-12"] = 11_000
    guardado["series"]["15"]["2022-12"] = 5_000
    assert lee(cuenta("2026-12-24"), "2026-12-24T21:00:00Z", estado)[0]


def test_lo_guardado_por_otra_version_del_lector_no_cuenta():
    """También es la forma de aceptar una corrección de verdad: se sube ``VERSION``."""
    estado: dict = {}
    lee(cuenta(filas=1_700_000), estado=estado)
    assert estado["defunciones"]["version"] == d.VERSION
    estado["defunciones"]["version"] -= 1
    ids, _, pedidos = lee(cuenta(), "2026-12-24T16:00:00Z", estado)
    assert pedidos == DOS and ids["defunciones-cambio:PE"]["valor"] == 20


def test_una_falla_no_deja_las_cifras_anteriores_en_el_nombre():
    ctx = contexto("2026-12-24T15:00:00Z")
    externo.lee_fuente(d.DEFUNCIONES, d.muertes, ctx)

    def lector(_):
        raise FuenteCaida("no cuadra")
    _, filas, _ = externo.lee_fuente(d.DEFUNCIONES, lector, ctx)
    assert len(filas) == 28 and {i["valor"] for i in filas} == {None}
    assert {i["nombre"] for i in filas} == {
        "Muertes por toda causa en noviembre frente a noviembre de 2025",
        "Muertes por toda causa ocurridas en el departamento en noviembre frente a noviembre de 2025",
        "Departamentos donde las muertes de noviembre subieron más que en cualquiera de sus 12 meses anteriores",
        "Muertes por toda causa registradas del 1 al 23 de diciembre"}


def test_si_pierde_mas_del_uno_por_ciento_de_sus_registros_no_se_publica():
    estado: dict = {}
    lee(cuenta(filas=1_700_000), estado=estado)
    with pytest.raises(FuenteCaida, match="menos registros"):
        lee(cuenta(filas=1_682_999), "2026-12-24T21:00:00Z", estado)
    estado = {}
    lee(cuenta(filas=1_700_000), estado=estado)
    assert lee(cuenta(filas=1_683_000), "2026-12-24T21:00:00Z", estado)[0]


# --- Cuándo se pide y cuándo vence ---------------------------------------------------------------------------------------

def test_se_pide_cada_seis_horas_y_la_cuenta_solo_si_es_otra():
    estado: dict = {}
    pide = lambda hora, r=None: lee(r or cuenta(), f"2026-12-{hora}:00Z", estado)[2]
    assert pide("24T15:00") == DOS
    assert pide("24T20:59") == []
    assert pide("24T21:00") == DOS[:1], "el índice trae la misma cuenta"
    assert pide("25T02:59") == [], "la consulta corta también cuenta para las seis horas"
    assert pide("25T03:00", cuenta(filas=TOTALES["filas"] + 1)) == DOS


def test_si_no_hay_cuenta_nueva_sigue_lo_anterior_con_su_fecha_hasta_que_vence():
    estado: dict = {}
    lee(cuenta(), estado=estado)
    caido = dict.fromkeys(DOS, FuenteCaida("no respondió a tiempo"))
    # Los datos llegan hasta las 23:59:59 del 23 en Lima; 72 horas después son las 04:59:59 UTC del 27.
    ids, lectura, _ = lee(caido, "2026-12-27T04:59:59Z", estado)
    assert ids["defunciones-cambio:PE"]["estado"] == "vigente" and "se sigue con la lectura anterior" in lectura.avisos[0][1]
    ids, _, _ = lee(caido, "2026-12-27T05:00:00Z", estado)
    assert {i["estado"] for i in ids.values()} == {"atrasado"}
    assert ids["defunciones-cambio:PE"]["motivo"] == "El archivo solo llega hasta el 23/12"


def test_si_nunca_respondio_no_hay_nada_que_seguir_mostrando():
    with pytest.raises(FuenteCaida, match="a tiempo"):
        lee(dict.fromkeys(DOS, FuenteCaida("no respondió a tiempo")))


def test_en_pantalla_no_se_cuenta_que_paso_nuestro_fallo():
    for respuestas in ({"peru-indice": json.dumps({"entries": []})}, {"peru-indice": json.dumps({"entries": [{"url": sinadef.TOTALES}]})}):
        with pytest.raises(FuenteCaida) as cae:
            con(d.muertes, respuestas)
        assert str(cae.value) == "no llegó la última edición" and "recolector del Perú" in cae.value.tecnico
