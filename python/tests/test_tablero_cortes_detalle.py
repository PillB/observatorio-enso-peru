"""El detalle de cada corte de agua: distrito, conexiones, horas y color, y los anunciados.

La tabla es la real de la rama ``data-cortes-agua`` (cortes abiertos o por empezar el 24 de diciembre de 2026, y
los tramos anteriores que se unen a ellos). El color y las
horas de cada fila los calculó otro programa, el flujo que la escribe: aquí sirven de verdad independiente.
"""

from __future__ import annotations

import csv
import gzip
import io
from collections import Counter

import pytest
from enso.tablero import ext_sunass
from enso.tablero import ext_sunass_detalle as detalle
from enso.tablero.ext_base import FuenteCaida, desde_iso
from tests.test_tablero_externo import FIXTURES
from tests.test_tablero_externo_servicios import SIN_FICHAS as AGUA, AHORA
from tests.test_tablero_reciente import _ctx

CUERPO = gzip.decompress((FIXTURES / "cortes-agua.csv.gz").read_bytes())
CON_TABLA = {**AGUA, detalle.CLAVE: CUERPO}


def _lee(respuestas=CON_TABLA, ahora=AHORA):
    ctx = _ctx(respuestas, ahora)
    ext_sunass.cortes_de_agua(ctx)
    lectura = ext_sunass.uno_por_uno(ctx)
    return {i["id"]: i for i in lectura.indicadores}, lectura


def test_un_corte_dice_su_distrito_sus_conexiones_y_sus_horas():
    """El 079440, leído a mano en la tabla: Barrancos, 1175 conexiones, 300 horas seguidas."""
    uno = _lee()[0]["corte-imprevisto:079440"]
    assert uno["ambito"] == {"nivel": "distrito", "codigo": "240203", "nombre": "Canoas de Punta Sal (Contralmirante Villar, Tumbes)"}
    assert (uno["valor"], uno["unidad"], uno["nivel"]["texto"], uno["nivel"]["original"]) == (1175, "conexiones", "300 horas seguidas, del 16/12 06:00 al 28/12 18:00 en 2 registros", "rojo")
    assert uno["nombre"].endswith("Reposición prevista: 28/12 18:00. Dirección: BARRANCOS")
    assert uno["nivel"]["rango"] is None, "el color es del equipo: no es un nivel oficial"


def test_un_corte_que_todavia_no_esta_en_la_tabla_queda_con_su_departamento():
    """De los 23 abiertos esa mañana, al 079546 le faltaba la ficha."""
    cortes = {k: i for k, i in _lee()[0].items() if k.startswith(("corte-imprevisto", "corte-programado"))}
    assert Counter(i["ambito"]["nivel"] for i in cortes.values()) == {"distrito": 22, "departamento": 1}
    (sin,) = [k for k, i in cortes.items() if i["ambito"]["nivel"] == "departamento"]
    assert sin.endswith(":079546") and cortes[sin]["valor"] is None


@pytest.mark.parametrize("fin, color", [("2026-12-24T21:00:01Z", "rojo"), ("2026-12-24T21:00:00Z", "sin densidad")])
def test_sin_ficha_solo_se_sabe_si_pasa_de_8_horas(fin, color):
    """Desde las 13:00 UTC. Con 8 horas o menos falta la densidad: el color no se decide."""
    nivel = detalle.agrega({"id": "corte-programado:1"}, {"inicio": "2026-12-24T13:00:00Z", "fin": fin}, None, {})["nivel"]
    assert nivel["original"] == color


def test_una_hora_ilegible_de_un_anunciado_no_borra_los_cortes_en_curso():
    anunciado = _anunciadas()[0]["codigo"]
    ids, lectura = _lee(_cambia(anunciado, inicio="29/12/26"))
    assert sum(k.startswith(("corte-imprevisto", "corte-programado")) for k in ids) == 23
    assert not any("anunciado" in k for k in ids) and "anunciados" in lectura.avisos[0][1]


@pytest.mark.parametrize("retorno, color", [("2026-12-28T17:00:00Z", "sin densidad"), ("2026-12-28T19:00:00Z", "rojo")])
def test_sin_densidad_el_color_solo_se_sabe_si_pasa_de_8_horas(retorno, color):
    """Desde las 10:00 UTC: 7 horas y 9 horas. Una densidad vacía no es un distrito despoblado."""
    fila = {"codigo": "1", "horario_dudoso": "no", "densidad": ""}
    nivel = detalle._nivel(fila, {"1": detalle.Seguidas(detalle.horas(desde_iso(retorno), desde_iso("2026-12-28T10:00:00Z")), None)})
    assert nivel["original"] == color


def test_una_tabla_vieja_no_dice_que_no_viene_ningun_corte():
    """La tabla con lo anotado hasta el 20 y un corte que sigue en curso el 24: no cuenta los que vienen, y lo avisa."""
    filas = list(csv.DictReader(io.StringIO(CUERPO.decode())))
    vieja = io.StringIO()
    salida = csv.DictWriter(vieja, filas[0].keys())
    salida.writeheader()
    salida.writerows(f for f in filas if f["inicio"] < "2026-12-20" or f["codigo"] == "079440")
    ids, lectura = _lee({**AGUA, detalle.CLAVE: vieja.getvalue().encode()})
    assert not any("anunciado" in k for k in ids) and "36 horas" in lectura.avisos[0][1]
    assert ids["corte-imprevisto:079440"]["ambito"]["nivel"] == "distrito", "los que están en curso conservan su ficha"


def test_el_color_coincide_con_el_de_la_tabla_en_todas_sus_filas():
    filas = [f for f in csv.DictReader(io.StringIO(CUERPO.decode())) if f["horas_seguidas"]]
    assert {f["alerta"] for f in filas} == {"rojo", "naranja", "amarillo", "verde"}
    assert [f["codigo"] for f in filas if detalle.color(float(f["horas_seguidas"]), float(f["densidad"])) != f["alerta"]] == []


@pytest.mark.parametrize("seguidas, densidad, espera", [
    (8.01, 10, "rojo"), (8, 1500, "naranja"), (8, 1499, "amarillo"), (6, 1500, "naranja"), (5.99, 1500, "amarillo"), (5.99, 1499, "verde"), (3.99, 9000, "verde")])
def test_los_bordes_del_color(seguidas, densidad, espera):
    assert detalle.color(seguidas, densidad) == espera


def _cambia(codigo: str, **campos) -> dict:
    filas = list(csv.DictReader(io.StringIO(CUERPO.decode())))
    salida = io.StringIO()
    escribe = csv.DictWriter(salida, filas[0])
    escribe.writeheader()
    escribe.writerows({**f, **campos} if f["codigo"] == codigo else f for f in filas)
    return {**AGUA, detalle.CLAVE: salida.getvalue().encode()}


def test_si_la_empresa_corre_la_hora_valen_las_del_registro():
    """El 079440 dura 168 horas en el registro; una ficha vieja que diga 5 no lo acorta. Con su tramo anterior son 300."""
    uno = _lee(_cambia("079440", horas_seguidas="5", retorno_previsto="2026-12-21 23:00"))[0]["corte-imprevisto:079440"]
    assert (uno["nivel"]["texto"], uno["nivel"]["original"]) == ("300 horas seguidas, del 16/12 06:00 al 28/12 18:00 en 2 registros", "rojo")


def test_las_horas_seguidas_son_las_que_calculo_el_flujo_que_escribe_la_tabla():
    """Sin registro y antes de todos los cortes, cada fila tiene que dar lo que dice su columna, que calculó otro programa."""
    filas = detalle.tabla(CUERPO)
    duran = detalle.seguidas(filas, {}, desde_iso("2026-11-01T00:00:00Z"))
    dicen = {k: float(f["horas_seguidas"]) for k, f in filas.items() if f["horas_seguidas"]}
    assert duran.keys() == dicen.keys() and [k for k in dicen if abs(duran[k].horas - dicen[k]) > 0.01] == []
    assert any(float(f["horas_seguidas"]) > float(f["horas"]) for f in filas.values() if f["horas"]), "la tabla trae tramos unidos"


def _seguidas(ahora: str, registro: dict[str, tuple[str, str]], *tramos: tuple) -> dict[str, detalle.Seguidas]:
    """Las horas seguidas de unos tramos (código, desde, hasta, cambios) del 28 de diciembre, hora de Lima."""
    base = {"empresa": "E", "ubigeo": "180303", "distrito": "Pacocha", "motivo": "x", "conexiones": "", "direccion": "CALLE 1"}
    filas = {k: {**base, "codigo": k, "inicio": f"2026-12-28 {a}", "retorno_previsto": b if " " in b else f"2026-12-28 {b}", **mas} for k, a, b, mas in tramos}
    hora = {k: {"inicio": f"2026-12-28T{a}:00-05:00", "fin": f"2026-12-28T{b}:00-05:00"} for k, (a, b) in registro.items()}
    return detalle.seguidas(filas, hora, desde_iso(f"2026-12-28T{ahora}:00-05:00"))


def _zona(*pide) -> dict[str, float]:
    return {k: s.horas for k, s in _seguidas(*pide).items()}


def test_el_tramo_llega_hasta_donde_vuelve_el_ultimo_aunque_este_corte_vuelva_antes():
    """A vuelve a las 12:00 y B, anunciado, lo sigue hasta las 18:00: 13 horas desde las 5:00. Contar 13 hacia atrás desde el retorno de A
    daría las 23:00 del día anterior."""
    dura = _seguidas("08:00", {}, ("A", "05:00", "12:00", {}), ("B", "12:30", "18:00", {}), ("C", "20:00", "21:00", {}))
    textos = {k: detalle._dicho(s, "rojo")["texto"] for k, s in dura.items() if k != "A"}
    # A ya empezó y el registro no lo trae: no cuenta. Con él en el registro, los dos se juntan.
    assert textos == {"B": "5,5 horas seguidas", "C": "1 horas seguidas"}
    dura = _seguidas("08:00", {"A": ("05:00", "12:00")}, ("A", "05:00", "12:00", {}), ("B", "12:30", "18:00", {}), ("C", "20:00", "21:00", {}))
    junto = "13 horas seguidas, del 28/12 05:00 al 28/12 18:00 en 2 registros"
    assert {k: detalle._dicho(s, "rojo")["texto"] for k, s in dura.items()} == {"A": junto, "B": junto, "C": "1 horas seguidas"}


LARGO, SIGUE = ("A", "05:00", "2027-01-04 12:00", {}), ("B", "13:00", "18:00", {})


def test_un_corte_que_termino_antes_no_se_une_al_que_empieza_despues():
    """La tabla da A hasta el 4 de enero; terminó a las 8:00, según el registro, o ya no figura en él. B dura 5 horas, no 13."""
    assert _zona("14:00", {"A": ("05:00", "08:00"), "B": ("13:00", "18:00")}, LARGO, SIGUE) == {"A": 3, "B": 5}
    assert _zona("14:00", {"B": ("13:00", "18:00")}, LARGO, SIGUE)["B"] == 5


@pytest.mark.parametrize("empieza, seguidas", [("09:00", 9), ("09:01", 4)])
def test_una_hora_con_agua_no_corta_el_corte_y_mas_de_una_si(empieza, seguidas):
    dura = _zona("04:00", {}, ("A", "04:00", "08:00", {}), ("B", empieza, "13:00", {}))
    assert dura["A"] == seguidas


@pytest.mark.parametrize("otra", [{"empresa": "F"}, {"distrito": "Ilo"}, {"ubigeo": "180301"}, {"direccion": "CALLE 2"}])
def test_dos_tramos_de_otra_empresa_u_otro_lugar_no_se_unen(otra):
    assert _zona("04:00", {}, ("A", "04:00", "08:00", {}), ("B", "08:00", "13:00", otra)) == {"A": 4, "B": 5}


def test_el_registro_recuerda_a_que_hora_termino_un_corte_viejo():
    """El 079178 empezó el 15: si termina el 24 a las 10:30, la corrida siguiente todavía lo sabe; pasados tres días, ya no."""
    estado = {}
    ctx = _ctx(AGUA, estado=estado)
    ext_sunass.cortes_de_agua(ctx)
    estado["sunass"]["cortes"]["079178"]["fin"] = "2026-12-24T15:30:00Z"
    for ahora, sabe in (("2026-12-24T16:00:00Z", True), ("2026-12-27T16:00:00Z", False)):
        ctx = _ctx(AGUA, ahora, estado=estado)
        ctx.estado["sunass"]["completa"] = ahora
        ext_sunass.cortes_de_agua(ctx)
        assert ("079178" in estado["sunass"]["cortes"]) is sabe


def _pacocha(**registro):
    """Los dos cortes de Pacocha (Ilo) del 28 de diciembre de 2026, tal como estaban en la tabla, con lo que da el registro."""
    base = {"empresa": "EPS ILO", "ubigeo": "180303", "distrito": "Pacocha", "motivo": "Fuga en conexión", "conexiones": "500",
            "inicio": "2026-12-28 05:00", "horario_dudoso": "no", "horas_seguidas": "175", "densidad": "14"}
    filas = {"079661": {**base, "codigo": "079661", "direccion": "CIUDAD NUEVA MZ. H", "retorno_previsto": "2027-01-04 12:00"},
             "079662": {**base, "codigo": "079662", "direccion": "CIUDAD NUEVA MZ.H", "retorno_previsto": "2026-12-28 12:00"}}
    en_curso = {k: {"inicio": "2026-12-28T10:00:00Z", "fin": fin} for k, fin in registro.items()}
    duran = detalle.seguidas(filas, {k.removeprefix("c"): c for k, c in en_curso.items()}, desde_iso("2026-12-28T14:00:00Z"))
    return {k: detalle._nivel(f, duran) for k, f in filas.items()}


def test_si_la_empresa_adelanta_el_retorno_baja_el_color_de_los_cortes_unidos():
    """La ficha de uno decía 4 de enero y el registro ya dice hoy a las 12:00: son 7 horas, no 175, para los dos."""
    niveles = _pacocha(c079661="2026-12-28T17:00:00Z", c079662="2026-12-28T17:00:00Z")
    assert {(n["texto"], n["original"]) for n in niveles.values()} == {("7 horas seguidas", "amarillo")}


def test_si_el_corte_largo_ya_no_esta_en_el_registro_no_alarga_a_su_vecino():
    """A las 9:00 el registro solo trae el corto, que vuelve a las 12:00."""
    assert _pacocha(c079662="2026-12-28T17:00:00Z")["079662"]["texto"] == "7 horas seguidas"


def test_un_corte_partido_en_tramos_sigue_sumando():
    niveles = _pacocha(c079661="2027-01-04T17:00:00Z", c079662="2026-12-28T17:00:00Z")
    assert niveles["079661"]["texto"] == "175 horas seguidas", "abarca al otro: sus horas son las suyas"
    assert niveles["079662"]["texto"] == "175 horas seguidas, del 28/12 05:00 al 04/01 12:00 en 2 registros"


def test_una_cifra_o_un_horario_dudosos_no_se_muestran():
    uno = _lee(_cambia("079440", cifra_dudosa="si", horario_dudoso="si"))[0]["corte-imprevisto:079440"]
    assert uno["valor"] is None and uno["nivel"] is None and uno["ambito"]["codigo"] == "240203"


def test_un_corte_en_varios_distritos_los_nombra_con_el_codigo_de_la_provincia():
    uno = _lee(_cambia("079440", ubigeo="2402", distrito="Zorritos; Casitas"))[0]["corte-imprevisto:079440"]
    assert uno["ambito"] == {"nivel": "provincia", "codigo": "2402", "nombre": "Zorritos, Casitas (Contralmirante Villar, Tumbes)"}


@pytest.mark.parametrize("cuerpo", [FuenteCaida("no respondió a tiempo"), b"codigo,ubigeo\n079440,240203\n", b"<html>"])
def test_sin_la_tabla_los_cortes_se_listan_igual_y_se_avisa(cuerpo):
    ctx = _ctx(AGUA)
    registro = ctx.pedir

    def pedir(clave, url):
        if clave != detalle.CLAVE:
            return registro(clave, url)
        if isinstance(cuerpo, FuenteCaida):
            raise cuerpo
        return cuerpo
    ctx.pedir = pedir
    ext_sunass.cortes_de_agua(ctx)
    lectura = ext_sunass.uno_por_uno(ctx)
    assert len(lectura.indicadores) == 23 and {i["ambito"]["nivel"] for i in lectura.indicadores} == {"departamento"}
    assert "detalle por distrito" in lectura.avisos[0][1]


def _anunciadas() -> list[dict]:
    """Las filas que empiezan entre el 24 a las 10:00 y el 28 a las 10:00, contadas por su texto."""
    filas = csv.DictReader(io.StringIO(CUERPO.decode()))
    return [f for f in filas if "2026-12-24 10:00" < f["inicio"] <= "2026-12-28 10:00"]


def test_los_anunciados_se_cuentan():
    assert _lee()[0]["cortes-anunciados:PE"]["valor"] == len(_anunciadas()) > 3


def test_de_los_anunciados_se_nombran_los_mayores():
    dichos = [i for k, i in _lee()[0].items() if k.startswith("corte-anunciado:")]
    cifras = [int(f["conexiones"]) for f in _anunciadas() if f["cifra_dudosa"] == "no"]
    assert [i["valor"] for i in dichos] == sorted(cifras, reverse=True)[:3]
    assert all("Empieza: " in i["nombre"] and i["datosHasta"] <= AHORA for i in dichos)


def test_una_hora_prevista_con_el_mes_mal_escrito_no_alarga_el_corte():
    """El 079643 de Socabaya (27 de diciembre): 28/12/26 15:00 en una columna y 28/01/27 13:00 en la otra."""
    inicio, bien, mal = (desde_iso(f"{x}:00-05:00") for x in ("2026-12-27T11:00", "2026-12-28T15:00", "2027-01-28T13:00"))
    assert ext_sunass._fin(inicio, bien, mal) == bien == ext_sunass._fin(inicio, mal, bien)
    casi = desde_iso("2026-12-28T16:00:00-05:00")
    assert ext_sunass._fin(inicio, bien, casi) == casi, "si difieren poco vale la más tardía"
    assert ext_sunass._fin(inicio, desde_iso("2026-11-28T15:00:00-05:00"), bien) == bien, "una anterior al inicio no vale"
