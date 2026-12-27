"""El detalle de cada corte de agua: distrito, conexiones, horas y color, y los anunciados.

La tabla es la real de la rama ``data-cortes-agua`` (cortes abiertos o por empezar el 24 de diciembre de 2026). El color y las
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
from tests.test_tablero_externo_servicios import AGUA, AHORA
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
    assert (uno["valor"], uno["unidad"], uno["nivel"]["texto"], uno["nivel"]["original"]) == (1175, "conexiones", "300 horas seguidas", "rojo")
    assert uno["nombre"].endswith("Reposición prevista: 28/12 18:00. Dirección: BARRANCOS")
    assert uno["nivel"]["rango"] is None, "el color es del equipo: no es un nivel oficial"


def test_un_corte_que_todavia_no_esta_en_la_tabla_queda_con_su_departamento():
    """De los 23 abiertos esa mañana, al 079546 le faltaba la ficha."""
    cortes = {k: i for k, i in _lee()[0].items() if k.startswith(("corte-imprevisto", "corte-programado"))}
    assert Counter(i["ambito"]["nivel"] for i in cortes.values()) == {"distrito": 22, "departamento": 1}
    (sin,) = [k for k, i in cortes.items() if i["ambito"]["nivel"] == "departamento"]
    assert sin.endswith(":079546") and cortes[sin]["valor"] is None


@pytest.mark.parametrize("fin, color", [("2026-12-24T21:00:01Z", "rojo"), ("2026-12-24T21:00:00Z", None)])
def test_sin_ficha_solo_se_sabe_si_pasa_de_8_horas(fin, color):
    """Desde las 13:00 UTC. Con 8 horas o menos falta la densidad: el color no se decide."""
    nivel = detalle.agrega({"id": "corte-programado:1"}, {"inicio": "2026-12-24T13:00:00Z", "fin": fin}, None)["nivel"]
    assert (nivel and nivel["original"]) == color


def test_una_hora_ilegible_de_un_anunciado_no_borra_los_cortes_en_curso():
    anunciado = _anunciadas()[0]["codigo"]
    ids, lectura = _lee(_cambia(anunciado, inicio="29/12/26"))
    assert sum(k.startswith(("corte-imprevisto", "corte-programado")) for k in ids) == 23
    assert not any("anunciado" in k for k in ids) and "anunciados" in lectura.avisos[0][1]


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
    """El 079440 dura 168 horas en el registro; una ficha vieja que diga 5 no lo deja en verde."""
    uno = _lee(_cambia("079440", horas_seguidas="5"))[0]["corte-imprevisto:079440"]
    assert (uno["nivel"]["texto"], uno["nivel"]["original"]) == ("168 horas seguidas", "rojo")


def test_una_cifra_o_un_horario_dudosos_no_se_muestran():
    uno = _lee(_cambia("079440", cifra_dudosa="si", horario_dudoso="si"))[0]["corte-imprevisto:079440"]
    assert uno["valor"] is None and uno["nivel"] is None and uno["ambito"]["codigo"] == "240203"


def test_un_corte_en_varios_distritos_los_nombra_con_el_codigo_de_la_provincia():
    uno = _lee(_cambia("079440", ubigeo="2402", distrito="Zorritos; Casitas"))[0]["corte-imprevisto:079440"]
    assert uno["ambito"] == {"nivel": "provincia", "codigo": "2402", "nombre": "Zorritos, Casitas (Contralmirante Villar, Tumbes)"}


@pytest.mark.parametrize("cuerpo", [FuenteCaida("no respondió a tiempo"), b"codigo,ubigeo\n079440,240203\n", b"<html>"])
def test_sin_la_tabla_los_cortes_se_listan_igual_y_se_avisa(cuerpo):
    ctx = _ctx(AGUA)
    ext_sunass.cortes_de_agua(ctx)

    def pedir(_clave, _url):
        if isinstance(cuerpo, FuenteCaida):
            raise cuerpo
        return cuerpo
    ctx.pedir = pedir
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
