"""Muertes por toda causa del tablero. Los valores esperados se calcularon a mano, con las cuentas a la vista, sobre las tres
respuestas archivadas el 24 de diciembre de 2026 (datos hasta el 23)."""

from __future__ import annotations

import contextlib
import gzip
import json

import pytest

from enso.tablero import ext_defunciones as d
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso
from tests.test_tablero_externo import FIXTURES
from tests.test_tablero_externo_servicios import con

META, PAIS = (json.loads((FIXTURES / f"defunciones-{n}.json").read_text(encoding="utf-8")) for n in ("meta", "pais"))
DEPS = json.loads(gzip.decompress((FIXTURES / "defunciones-departamentos.json.gz").read_bytes()))
TRES = ["defunciones-meta", "defunciones-departamentos", "defunciones-pais"]


def sitio(hasta: str = "2026-12-23", cambia=None, **meta) -> dict:
    """Las tres respuestas del sitio, con su último día y con ``cambia(por departamento, del país)`` aplicado a sus filas."""
    deps, pais = json.loads(json.dumps([DEPS, PAIS]))
    if cambia:
        cambia(deps["datos"], pais["datos"])
    deps["meses"] = sorted({*deps["meses"], hasta[:7]})
    return dict(zip(TRES, map(json.dumps, ({**META, "fecha_max": hasta, **meta}, deps, pais))))


def fila(filas: list, mes: str, serie: str = "") -> dict:
    [f] = [f for f in filas if f["mes"] == mes and f.get("serie", "") == serie]
    return f


def pon(serie: str, **meses):
    """Cambia las muertes de un departamento y, para que las sumas sigan cuadrando, las del país."""
    def cambia(deps, pais):
        for mes, n in meses.items():
            f = fila(deps, mes[1:].replace("_", "-"), serie)
            fila(pais, f["mes"])["n"] += n - f["n"]
            f["n"] = n
    return cambia


def lee(respuestas: dict, ahora: str = "2026-12-24T15:00:00Z", estado=None):
    return con(d.muertes, respuestas, ahora, estado)


# --- Qué dice ------------------------------------------------------------------------------------------------------------

def test_noviembre_contra_noviembre():
    ids, lectura, pedidos = lee(sitio())
    assert pedidos == TRES and not lectura.avisos
    # 16 256 / 13 530 = 1,2015; 992 / 578 = 1,7163; 65 / 103 = 0,6311; 386 / 383 = 1,0078
    assert {c: ids[f"defunciones-cambio:{c}"]["valor"] for c in ("PE", "14", "01", "22")} == {"PE": 20, "14": 72, "01": -37, "22": 1}
    assert ids["defunciones-cambio:14"]["nombre"] == (
        "Muertes por toda causa en noviembre frente a noviembre de 2025 (992 contra 578; de -6 % a 16 % en los 12 meses "
        "anteriores), causa no establecida")
    assert ids["defunciones-cambio:PE"]["nombre"] == (  # la pantalla lee el mes de aquí: modelo1.js, «muertes»
        "Muertes por toda causa en noviembre frente a noviembre de 2025 (16.256 contra 13.530; de -5 % a 7 % en los 12 meses "
        "anteriores), causa no establecida")
    assert lectura.censo == (25, 25) and "14 muertes de noviembre no dicen en qué departamento fueron" in lectura.detalle


def test_el_mes_en_curso_va_con_su_ultimo_dia_y_con_el_mes_entero_del_anio_anterior():
    i = lee(sitio())[0]["defunciones-curso:PE"]
    assert (i["valor"], i["unidad"], i["datosHasta"]) == (14844, "personas", "2026-12-24T04:59:59Z")
    assert i["nombre"] == ("Muertes por toda causa registradas del 1 al 23 de diciembre (todo diciembre de 2025: 14.323), "
                           "causa no establecida")


def test_departamentos_que_suben_mas_que_en_cualquiera_de_sus_doce_meses():
    """Nueve: Lambayeque, La Libertad, Piura, Ucayali, Áncash, Callao, Lima, Cusco y Puno. Madre de Dios sube 33 %, pero ya
    había subido 47 % en uno de esos meses; Junín empata con su máximo."""
    i = lee(sitio())[0]["defunciones-suben:PE"]
    assert (i["valor"], i["denominador"], i["unidad"]) == (9, 25, "departamentos")
    assert i["nombre"] == ("Departamentos donde las muertes de noviembre subieron más que en cualquiera de sus 12 meses anteriores "
                           "(por azar serían unos 2): Lambayeque (72 %), La Libertad (46 %), Piura (35 %) y 6 más, causa no establecida")


def test_si_ninguno_sube_mas_que_antes_lo_dice_con_un_cero():
    def parejo(deps, pais):
        """Todos los meses iguales en cada departamento: ningún cambio pasa de 0 %."""
        for f in deps:
            f["n"] = 500
        for f in pais:
            f["n"] = 500 * sum(x["mes"] == f["mes"] for x in deps)
    i = lee(sitio(cambia=parejo))[0]["defunciones-suben:PE"]
    assert (i["valor"], i["denominador"]) == (0, 25) and i["nombre"].endswith("(por azar serían unos 2), causa no establecida")


def test_ninguna_cifra_da_nivel_ni_atribuye_causa():
    ids, _, _ = lee(sitio())
    assert len(ids) == 28 and {i["nivel"] for i in ids.values()} == {None}
    assert all("causa no establecida" in i["nombre"] for i in ids.values())


def test_la_fuente_se_presenta_como_un_sitio_independiente():
    assert "independiente" in d.DEFUNCIONES.institucion and not {"MINSA", "SINADEF"} & set(d.DEFUNCIONES.institucion.upper().split())
    assert "no publica" in d.DEFUNCIONES.licencia


# --- Qué mes se compara --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("hasta, compara, curso", [
    ("2026-12-06", "en octubre frente a octubre de 2025", "registradas en noviembre, que aún puede subir (todo noviembre de 2025"),
    ("2026-12-07", "en noviembre frente a noviembre de 2025", "registradas del 1 al 7 de diciembre (todo diciembre de 2025"),
])
def test_un_mes_se_compara_cuando_pasaron_siete_dias_del_siguiente(hasta, compara, curso):
    ids, _, _ = lee(sitio(hasta), f"{hasta}T23:00:00Z")
    assert compara in ids["defunciones-cambio:PE"]["nombre"] and curso in ids["defunciones-curso:PE"]["nombre"]


def test_en_enero_compara_con_el_anio_que_toca():
    def enero(deps, pais):
        for filas in (deps, pais):
            filas += [{**f, "mes": "2027-01", "n": 1} for f in filas if f["mes"] == "2026-12"]
        fila(pais, "2027-01")["n"] = 26
    ids, _, _ = lee(sitio("2027-01-07", enero), "2027-01-08T15:00:00Z")
    assert "en diciembre frente a diciembre de 2025 (14.844 contra 14.323" in ids["defunciones-cambio:PE"]["nombre"]
    assert "del 1 al 7 de enero (todo enero de 2026: 14.644)" in ids["defunciones-curso:PE"]["nombre"]


def test_el_ultimo_dia_del_mes_no_depende_de_que_el_sitio_lo_llame_parcial():
    r = sitio("2026-12-31")
    r[TRES[1]] = json.dumps({**json.loads(r[TRES[1]]), "mes_parcial": None})
    assert "del 1 al 31 de diciembre" in lee(r, "2027-01-01T15:00:00Z")[0]["defunciones-curso:PE"]["nombre"]


@pytest.mark.parametrize("hasta, desde", [("2026-12-23", 2024), ("2027-02-06", 2024), ("2027-02-07", 2025)])
def test_se_piden_solo_los_anios_que_hacen_falta(hasta, desde):
    """De enero de 2027 hacen falta los cambios de 2026, contra 2025; de diciembre de 2026, también los de 2025 contra 2024."""
    rutas = []

    def pedir(clave, url):
        rutas.append(url)
        return sitio(hasta)[clave].encode()
    with contextlib.suppress(FuenteCaida):  # lo archivado no llega a 2027: solo importa qué se pidió
        d.muertes(Contexto(desde_iso("2027-02-08T15:00:00Z"), pedir, {}))
    base = f"https://sinadef.appsbi.net/api/serie-mensual?desde={desde}"
    assert rutas == ["https://sinadef.appsbi.net/api/meta", f"{base}&serie_por=departamento", base]


def test_el_dato_de_hoy_no_lleva_una_hora_que_no_ha_llegado():
    ids, _, _ = lee(sitio("2026-12-24"))
    assert ids["defunciones-curso:PE"]["datosHasta"] == "2026-12-24T15:00:00Z"


# --- Pocas muertes y huecos ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("n, valor", [(50, -51), (49, None)])
def test_con_menos_de_cincuenta_no_hay_porcentaje(n, valor):
    i = lee(sitio(cambia=pon("AMAZONAS", m2026_11=n)))[0]["defunciones-cambio:01"]  # 50 / 103 = 0,4854
    assert i["valor"] == valor and ("muy pocas" in (i["motivo"] or "")) == (valor is None)


def test_un_conteo_de_uno_a_cuatro_no_aparece_ni_en_el_texto():
    i = lee(sitio(cambia=pon("PASCO", m2026_11=3)))[0]["defunciones-cambio:19"]
    assert i["estado"] == "sin_dato" and "3 contra" not in i["nombre"] and "86" not in i["nombre"] + i["motivo"]


def test_un_departamento_sin_un_mes_es_un_hueco_y_no_un_cero():
    def quita(deps, pais):
        f = fila(deps, "2025-11", "TUMBES")
        deps.remove(f)
        fila(pais, "2025-11")["n"] -= f["n"]
    ids, lectura, _ = lee(sitio(cambia=quita))
    assert (ids["defunciones-cambio:24"]["valor"], lectura.censo) == (None, (25, 24))
    assert "no trae" in ids["defunciones-cambio:24"]["motivo"]


# --- Lo que no cuadra no se publica --------------------------------------------------------------------------------------

def _una_menos(deps, _):
    fila(deps, "2026-03", "LIMA")["n"] -= 1


def _nombre_nuevo(deps, _):
    fila(deps, "2026-11", "LIMA")["serie"] = "LIMA METROPOLITANA Y ALREDEDORES"


def _todo_por_diez(deps, pais):
    for f in deps + pais:
        f["n"] *= 10


@pytest.mark.parametrize("respuestas, dice", [
    (sitio(cambia=_una_menos), "en 2026-03 los departamentos suman 14.921 muertes y el total dice 14.922"),
    (sitio(cambia=_nombre_nuevo), "departamento desconocido"),
    (sitio(cambia=_todo_por_diez), "fuera de lo creíble"),
    (sitio(cambia=lambda _, pais: pais.clear()), "no trae los 25 meses"),
    (sitio(filas=1_599_999), "menos registros"),
    ({**sitio(), TRES[1]: json.dumps({**DEPS, "meses": DEPS["meses"][:-1]})}, "no son del mismo corte"),
    (sitio("2026-12-25"), "fecha futura"),
    (sitio("23/12/2026"), "fecha ilegible"),
    ({**sitio(), TRES[2]: "<html>Mantenimiento</html>"}, "no son datos"),
])
def test_lo_que_no_cuadra_no_se_publica(respuestas, dice):
    with pytest.raises(FuenteCaida, match=dice):
        lee(respuestas)


def test_mil_seiscientos_mil_registros_todavia_vale():
    assert lee(sitio(filas=1_600_000))[0]["defunciones-cambio:PE"]["valor"] == 20


def test_si_deja_de_cuadrar_la_lectura_anterior_no_sigue_como_actual():
    estado: dict = {}
    lee(sitio(), estado=estado)
    mala = sitio("2026-12-24", _una_menos)
    for hora, pedidos in (("2026-12-24T21:00:00Z", 3), ("2026-12-25T02:59:00Z", 0)):
        antes = json.dumps(estado)
        with pytest.raises(FuenteCaida, match="suman"):
            lee(mala, hora, estado)
        assert (json.dumps(estado) != antes) == bool(pedidos), "la falla se recuerda: no se vuelve a pedir cada hora"
    assert lee(sitio("2026-12-24"), "2026-12-25T03:00:00Z", estado)[0]["defunciones-cambio:PE"]["valor"] == 20


def test_si_pierde_mas_del_uno_por_ciento_de_sus_registros_no_se_publica():
    estado: dict = {}
    lee(sitio(filas=1_700_000), estado=estado)
    with pytest.raises(FuenteCaida, match="menos registros"):
        lee(sitio(filas=1_682_999), "2026-12-24T21:00:00Z", estado)
    estado = {}
    lee(sitio(filas=1_700_000), estado=estado)
    assert lee(sitio(filas=1_683_000), "2026-12-24T21:00:00Z", estado)[0]


# --- Cuándo se pide y cuándo vence ---------------------------------------------------------------------------------------

def test_se_pide_cada_seis_horas_y_las_series_solo_si_hay_algo_nuevo():
    estado: dict = {}
    pide = lambda hora, r=None: lee(r or sitio(), f"2026-12-{hora}:00Z", estado)[2]
    assert pide("24T15:00") == TRES
    assert pide("24T20:59") == []
    assert pide("24T21:00") == TRES[:1], "mismo corte y mismas filas: las series no cambiaron"
    assert pide("25T02:59") == [], "la consulta corta también cuenta para las seis horas"
    assert pide("25T03:00", sitio(filas=META["filas"] + 1)) == TRES


def test_si_el_sitio_no_responde_sigue_lo_anterior_con_su_fecha_hasta_que_vence():
    estado: dict = {}
    lee(sitio(), estado=estado)
    caido = dict.fromkeys(TRES, FuenteCaida("no respondió a tiempo"))
    # Los datos llegan hasta las 23:59:59 del 23 en Lima; 72 horas después son las 04:59:59 UTC del 27.
    ids, lectura, _ = lee(caido, "2026-12-27T04:59:59Z", estado)
    assert ids["defunciones-cambio:PE"]["estado"] == "vigente" and "se sigue con la lectura anterior" in lectura.avisos[0][1]
    ids, _, _ = lee(caido, "2026-12-27T05:00:00Z", estado)
    assert {i["estado"] for i in ids.values()} == {"atrasado"}
    assert ids["defunciones-cambio:PE"]["motivo"] == "El sitio solo llega hasta el 23/12"


def test_si_nunca_respondio_no_hay_nada_que_seguir_mostrando():
    with pytest.raises(FuenteCaida, match="a tiempo"):
        lee(dict.fromkeys(TRES, FuenteCaida("no respondió a tiempo")))
