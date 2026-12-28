"""Represas de Arequipa (enso/tablero/ext_autodema.py), contra las respuestas reales de la AUTODEMA del 17 al 24 de diciembre de
2026. Los porcentajes esperados se calcularon aparte, y se comparan con los que publicó el SENAMHI para el mismo día."""

from __future__ import annotations

import gzip
import json
from datetime import datetime

import httpx
import pytest

from enso.tablero import ext_autodema as a
from enso.tablero import ext_senamhi as s
from enso.tablero import externo
from enso.tablero.ext_base import LIMA, FuenteCaida, pedir_de
from tests.test_tablero_externo import FIXTURES, contexto

AHORA = "2026-12-24T15:19:00Z"
CHILI, COLCA = (json.loads(gzip.decompress((FIXTURES / f"{k}.gz").read_bytes())) for k in a.CUENCAS)
leer = a.lector(s._dias_embalses)


def con(ahora: str = AHORA, **cambia):
    """Un contexto con las respuestas archivadas, salvo las que se dan: un documento, o la falla que levanta."""
    ctx, archivo = contexto(ahora), pedir_de(FIXTURES)
    ctx.pedidos = []

    def pedir(clave, url):
        ctx.pedidos.append(clave)
        r = cambia.get(clave.split(".")[0].replace("-", "_"))
        if isinstance(r, Exception):
            raise r
        return archivo(clave, url) if r is None else json.dumps(r).encode()
    ctx.pedir = pedir
    return ctx


def ids(lector, ctx) -> dict[str, dict]:
    return {i["id"]: i for i in lector(ctx).indicadores}


def sin(doc: dict, desde: str) -> dict:
    """El mismo reporte, sin las lecturas de ``desde`` en adelante."""
    return {"reporte": {**doc["reporte"], "detalles": [d for d in doc["reporte"]["detalles"] if d["fecha"] < desde]}}


def cambiado(doc: dict, cual, **con_) -> dict:
    return {"reporte": {**doc["reporte"], "detalles": [{**d, **con_} if cual(d) else d for d in doc["reporte"]["detalles"]]}}


def test_el_frayle_tiene_el_dato_de_hoy_y_no_el_de_noviembre():
    frayle = ids(leer, con())["embalse:S_EL-001"]
    # 46 649 900 m³ de 119,02 Hm³
    assert (frayle["valor"], frayle["datosHasta"], frayle["estado"], frayle["fuente"]) == (39.2, "2026-12-24T05:00:00Z", "vigente", "autodema-embalses")


def test_cada_embalse_sale_una_sola_vez_entre_las_dos_fuentes():
    ctx = con()
    del_operador, del_senamhi = ids(leer, ctx), ids(s.embalses, ctx)
    assert (len(del_operador), len(del_senamhi), set(del_operador) & set(del_senamhi)) == (8, 16, set())
    assert {k: i["ambito"] for k, i in del_operador.items()} == {
        k: i["ambito"] for k, i in ids(s.embalses, con(autodema_chili=FuenteCaida("x"))).items() if k in del_operador}, "el mismo lugar"
    assert sorted(ctx.pedidos) == ["autodema-chili.json", "autodema-colca.json", "embalses.json"[:-5]], "cada pedido, una vez"


def test_coincide_con_el_senamhi_en_los_embalses_de_la_misma_fecha():
    """Otra cuenta de lo mismo: si cambia la unidad o el total, se separan. El SENAMHI divide entre otro total: hasta 3 puntos."""
    del_senamhi = ids(s.embalses, con(autodema_chili=FuenteCaida("x")))
    iguales = []
    for corte in ("2026-12-19", "2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25"):
        for k, i in ids(leer, con(autodema_chili=sin(CHILI, corte), autodema_colca=sin(COLCA, corte), embalses=FuenteCaida("x"))).items():
            if i["datosHasta"] == del_senamhi[k]["datosHasta"]:
                iguales.append(k)
                assert abs(i["valor"] - del_senamhi[k]["valor"]) < 3, k
    assert len(set(iguales)) >= 6


@pytest.mark.parametrize("falla", [FuenteCaida("no respondió"), {"reporte": None}, {"reporte": {"cabecera": [], "detalles": []}}])
def test_si_la_autodema_falla_queda_el_senamhi_sin_huecos_repetidos(falla):
    ctx = con(autodema_colca=falla)
    lectura = leer(ctx)
    assert (lectura.indicadores, lectura.avisos[0][0], bool(lectura.detalle)) == ([], "tablero-fuente-caida", True)
    assert ids(s.embalses, ctx)["embalse:S_EL-001"]["estado"] == "atrasado"
    assert ctx.pedidos.count("autodema-colca.json") == 1, "una fuente caída no se pide dos veces"


def test_si_el_senamhi_falla_quedan_las_represas_de_la_autodema():
    assert len(ids(leer, con(embalses=FuenteCaida("no respondió")))) == 8


def _corrida(estado: dict, **cambia) -> dict[str, dict]:
    """Los embalses del documento entero, con la memoria que deja la corrida anterior."""
    ctx = con(**cambia)
    ctx.estado = estado
    doc = externo.documento(ctx, ctx.ahora, [x for x in externo.LECTORES if x[0].id in ("senamhi-embalses", "autodema-embalses")])[0]
    todos = [i["id"] for i in doc["indicadores"]]
    assert len(todos) == len(set(todos)), "un id repetido haría rechazar el documento"
    return {i["id"]: i for i in doc["indicadores"]}


def test_las_dos_fuentes_caen_por_turnos_y_ninguna_represa_se_repite_ni_se_pierde():
    """Con la AUTODEMA caída, la memoria del SENAMHI guarda las 24; si después cae él, sus huecos no repiten las ocho."""
    estado, caida = {}, FuenteCaida("no respondió")
    assert len(_corrida(estado, autodema_chili=caida)) == 24
    despues = _corrida(estado, embalses=caida)
    assert (len(despues), despues["embalse:S_EL-001"]["valor"], despues["embalse:N_POE001"]["estado"]) == (24, 39.2, "sin_dato")
    assert len(_corrida(estado)) == 24
    ninguna = _corrida(estado, embalses=caida, autodema_chili=caida)
    assert len(ninguna) == 24 and {i["estado"] for i in ninguna.values()} == {"sin_dato"}


def test_si_el_senamhi_es_mas_nuevo_queda_el_suyo():
    ctx = con(autodema_chili=sin(CHILI, "2026-12-19"))
    assert "embalse:S_EL-001" in ids(leer, ctx), "el del SENAMHI es de noviembre"
    assert "embalse:S_AGU001" not in ids(leer, ctx) and "embalse:S_AGU001" in ids(s.embalses, ctx)


def _volumen(codigo: int):
    return lambda d: (d["estructura"], d["medida"]) == (codigo, a.VOLUMEN)


@pytest.mark.parametrize("valor", [46.65, 200e6, -5.0, "46649900"])
def test_un_volumen_en_otra_unidad_o_imposible_no_se_publica(valor):
    """46,65 son hectómetros cúbicos: leído como metros cúbicos, El Frayle saldría vacío."""
    ctx = con(autodema_chili=cambiado(CHILI, _volumen(7), lectura=valor))
    lectura = leer(ctx)
    assert "embalse:S_EL-001" not in {i["id"] for i in lectura.indicadores} and lectura.avisos[0][0] == "tablero-fila-ilegible"
    assert ids(s.embalses, ctx)["embalse:S_EL-001"]["fuente"] == "senamhi-embalses"


def test_una_represa_vacia_es_un_cero():
    assert ids(leer, con(autodema_chili=cambiado(CHILI, _volumen(13), lectura=0.0)))["embalse:S_CHA001"]["valor"] == 0


def test_un_dato_de_mas_de_siete_dias_se_ve_atrasado():
    ctx = con("2027-01-02T15:00:00Z", embalses=FuenteCaida("x"))
    frayle = ids(leer, ctx)["embalse:S_EL-001"]
    assert (frayle["estado"], frayle["motivo"]) == ("atrasado", "La AUTODEMA no actualiza esta represa desde el 24/12")


def test_una_represa_nueva_se_avisa_y_no_se_le_pone_nombre():
    nueva = {"reporte": {**CHILI["reporte"], "cabecera": [*CHILI["reporte"]["cabecera"], {**CHILI["reporte"]["cabecera"][0], "codigo": 99}]}}
    lectura = leer(con(autodema_chili=nueva))
    assert len(lectura.indicadores) == 8 and "no conocemos" in lectura.avisos[0][1]


def test_el_pedido_lleva_la_cuenca_y_los_ultimos_dias():
    vistos = []

    def servidor(r: httpx.Request) -> httpx.Response:
        vistos.append(json.loads(r.content))
        return httpx.Response(200 if len(vistos) == 1 else 403, content=b"{}")

    class Cliente:
        client, deadline, max_seconds = httpx.Client(transport=httpx.MockTransport(servidor)), None, 5
    assert a.DIALOGOS["autodema-colca.json"](Cliente, a.API) == b"{}"
    assert (vistos[0]["filtro"]["cuenca"], vistos[0]["filtro"]["fechahasta"]) == (2, datetime.now(LIMA).date().isoformat())
    with pytest.raises(FuenteCaida, match="403"):  # un bloqueo es un «no»
        a.DIALOGOS["autodema-colca.json"](Cliente, a.API)
