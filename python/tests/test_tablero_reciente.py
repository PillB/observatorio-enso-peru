"""Lo nuevo en «Afuera»: cortes con su tipo, vías cortadas una por una y protestas informadas por la Defensoría.

Las respuestas son las reales del 24 de diciembre de 2026; los valores esperados se contaron en ellas a mano.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from enso.tablero import ext_mtc, ext_protestas, ext_sunass, externo
from enso.tablero.ext_base import FuenteCaida, desde_iso
from tests.test_tablero_externo import FIXTURES, contexto
from tests.test_tablero_externo_servicios import AGUA, AHORA, LIBRO, PAGINA, _libro

NOTAS = json.loads((FIXTURES / "defensoria-notas.json").read_text(encoding="utf-8"))


def _ctx(respuestas: dict, ahora: str = AHORA, estado: dict | None = None):
    ctx = contexto(ahora, estado={} if estado is None else estado)

    def pedir(clave, _url):
        r = respuestas[clave]
        return r if isinstance(r, bytes) else r.encode()
    ctx.pedir = pedir
    return ctx


def _agua(respuestas=AGUA, estado=None):
    ctx = _ctx(respuestas, estado=estado)
    conteos = {i["id"]: i for i in ext_sunass.cortes_de_agua(ctx).indicadores}
    return conteos, {i["id"]: i for i in ext_sunass.uno_por_uno(ctx).indicadores}


def test_cada_corte_dice_su_tipo_y_el_servicio_afectado():
    conteos, cortes = _agua()
    uno = cortes["corte-imprevisto:079440"]
    assert uno["nombre"].startswith("Tipo: imprevista. Servicio: agua potable. Motivo: ") and uno["ambito"]["codigo"] == "24"
    assert "Reposición prevista: 28/12 18:00" in uno["nombre"] and uno["datosHasta"] == "2026-12-21T23:00:00Z"
    imprevistos = [k for k in cortes if k.startswith("corte-imprevisto")]
    pais = conteos["agua-imprevistos:PE"]
    assert (pais["valor"], pais["denominador"], len(imprevistos), len(cortes)) == (22, 23, 22, 23)


def test_programado_e_imprevisto_no_se_confunden():
    """Con todo el registro pasado a programado no queda ningún imprevisto, y los cortes siguen siendo 23."""
    conteos, cortes = _agua({k: p.replace("IMPREVISTA", "PROGRAMADA") for k, p in AGUA.items()})
    assert conteos["agua-imprevistos:PE"]["valor"] == 0 and len(cortes) == 23
    assert all(k.startswith("corte-programado") for k in cortes)


def test_un_corte_de_desague_se_lista_y_no_suma_como_agua_potable():
    """El 079440 de Tumbes, pasado a alcantarillado en las dos respuestas."""
    def cambia(pagina):
        filas = pagina.split("<tr")
        return "<tr".join(f.replace("AGUA POTABLE", "ALCANTARILLADO") if "079440" in f else f for f in filas)
    conteos, cortes = _agua({k: cambia(p) for k, p in AGUA.items()})
    assert "Servicio: alcantarillado" in cortes["corte-imprevisto:079440"]["nombre"]
    assert (conteos["agua-cortes:PE"]["valor"], conteos["agua-imprevistos:PE"]["denominador"]) == (22, 23)


def test_un_tipo_de_interrupcion_desconocido_no_se_adivina():
    with pytest.raises(FuenteCaida, match="desconocido"):
        _agua({k: p.replace("IMPREVISTA", "PARCIAL") for k, p in AGUA.items()})


def test_una_memoria_de_antes_del_tipo_se_rehace():
    viejo = {"dep": "24", "inicio": "2026-12-21T23:00:00Z", "fin": "2026-12-28T23:00:00Z", "anotado": "2026-12-21T23:00:00Z"}
    estado = {"sunass": {"completa": "2026-12-24T14:00:00Z", "cortes": {"079440": viejo}}}
    assert "corte-imprevisto:079440" in _agua(estado=estado)[1]


@pytest.mark.parametrize("lector", [ext_sunass.uno_por_uno, ext_mtc.uno_por_uno, ext_protestas.una_por_una])
def test_sin_la_lectura_de_hoy_no_se_lista_ningun_hecho(lector):
    """Un corte de la memoria de ayer puede haberse repuesto: si hoy no se pudo leer, no se muestra."""
    with pytest.raises(FuenteCaida, match="no se pudo leer"):
        lector(_ctx({}))


def test_cada_via_cortada_dice_cual_donde_y_desde_cuando():
    ctx = contexto(AHORA)
    pais = ext_mtc.vias(ctx).indicadores[0]
    tramos = ext_mtc.uno_por_uno(ctx).indicadores
    assert len(tramos) == pais["valor"] > 0
    quiroz = next(t for t in tramos if "Ayabaca, Suyo" in t["nombre"])
    assert "colapso de puente" in quiroz["nombre"] and quiroz["ambito"]["codigo"] == "20" and quiroz["datosHasta"] == "2026-12-08T05:00:00Z"
    assert not any("@" in t["nombre"] or "Ing." in t["nombre"] for t in tramos)


def test_dos_tramos_con_el_mismo_codigo_o_uno_raro_no_invalidan_el_documento():
    """El 25 de diciembre el libro del MTC repitió un código. El contrato pide códigos únicos y solo con ciertos caracteres."""
    codigos = [c["id"] for c in ext_mtc.lee_libro(LIBRO)[1]]
    libro = _libro(lambda _, t: t.replace(codigos[1], codigos[0]).replace(codigos[2], "VIALES 7/A ñ"))
    ctx = _ctx({"mtc-pagina.html": PAGINA, "mtc-reporte.xlsx": libro})
    ext_mtc.vias(ctx)
    ids = [t["id"] for t in ext_mtc.uno_por_uno(ctx).indicadores]
    contrato = json.loads((Path(__file__).parents[2] / "docs/tablero/contrato/externo.schema.json").read_text(encoding="utf-8"))
    patron = contrato["properties"]["indicadores"]["items"]["properties"]["id"]["pattern"]
    assert len(ids) == len(set(ids)) == len(codigos) and all(re.fullmatch(patron, k) for k in ids)
    assert {f"tramo:{codigos[0]}", f"tramo:{codigos[0]}-2", "tramo:VIALES-7-A"} <= set(ids)


@pytest.mark.parametrize("dia, dice", [("2024-03-05", "05/03/2024"), ("2025-12-20", "20/12/2025"), ("2026-01-10", None)])
def test_un_tramo_con_una_fecha_de_hace_anios_no_invalida_el_documento(dia, dice):
    """Con más de 400 días el contrato rechaza el documento entero (E4)."""
    ctx = contexto(AHORA)
    ext_mtc.vias(ctx)
    ctx.capas["mtc"][0]["cortados"][0]["dia"] = dia
    uno = ext_mtc.uno_por_uno(ctx).indicadores[0]
    dias = (desde_iso(AHORA) - desde_iso(uno["datosHasta"])).days
    assert dias < 370 and (f"desde el {dice})" in uno["nombre"] if dice else "desde el" not in uno["nombre"])
    assert not dice or dias >= 365, "sigue siendo un hecho viejo"


def test_un_tramo_con_una_fecha_futura_lo_dice():
    ctx = contexto(AHORA)
    ext_mtc.vias(ctx)
    ctx.capas["mtc"][0]["cortados"][0]["dia"] = "2027-12-08"
    uno = ext_mtc.uno_por_uno(ctx).indicadores[0]
    assert uno["datosHasta"] <= AHORA and "desde el 08/12/2027)" in uno["nombre"]


def test_una_fuente_de_hechos_sin_ninguno_esta_al_dia():
    ctx = _protestas([n for n in NOTAS if "protesta" not in n["title"]["rendered"]])[1]
    ficha, filas, _ = externo.lee_fuente(ext_protestas.UNA, ext_protestas.una_por_una, ctx)
    assert filas == [] and ficha["estado"] == "ok" and ficha["datosHasta"]


# --- Protestas -----------------------------------------------------------------------------------------------------------

#: Los 476 títulos del 20 de setiembre al 25 de diciembre de 2026 se leyeron a mano: estos son los que nombran una protesta,
#: y si cuentan una que ocurrió y no dice haber terminado.
ETIQUETADOS = [
    (True, "Defensoría del Pueblo interviene ante protesta de docentes por falta de pago en Mariscal Ramón Castilla y Alto Amazonas"),
    (True, "Defensoría del Pueblo supervisa atención de personas heridas y situación de detenidos tras disturbios en Oxapampa"),
    (False, "Defensoría del Pueblo supervisó restablecimiento del tránsito en la carretera central tras protesta de mineros artesanales"),
    (False, "Defensoría del Pueblo mantiene monitoreo tras desbloqueo de la carretera central"),
    (True, "Defensoría del pueblo supervisa el desarrollo de huelga nacional indefinida convocada por el SINTRAP INPE"),
    (True, "Defensoría del Pueblo promueve mesa de diálogo ante protestas por obras en la Plaza de Armas de Huaral"),
    (False, "Defensoría del Pueblo contribuye al levantamiento definitivo de las medidas de protesta en la Universidad Nacional de Ucayali"),
    (True, "Defensoría del Pueblo interviene ante detención de comuneros por enfrentamiento en Mina de Sal de Sechura"),
    (False, "Defensoría del Pueblo realiza mesa de trabajo con el Ministerio Público sobre investigaciones en agravio de las víctimas en "
            "protestas sociales de los años 2022 y 2023"),
    (False, "Defensoría del Pueblo lidera articulación interinstitucional para prevenir conflictos sociales en Cajamarca"),
    (False, "Defensoría del Pueblo: en octubre se registraron 192 conflictos sociales a nivel nacional"),
    (False, "Defensoría del Pueblo: se registraron más de 40 protestas en noviembre"),
    (True, "Defensoría del Pueblo supervisa bloqueo de carretera registrado en Puno"),
    (True, "Defensoría del Pueblo interviene ante protestas registradas en Juliaca"),
    (True, "Defensoría del Pueblo atiende a víctimas de enfrentamiento en Pataz"),
    # Los siguientes no son títulos reales: prueban los bordes de la regla.
    (True, "Defensoría del Pueblo interviene ante protesta por el restablecimiento del servicio de agua en Talara"),
    (True, "Defensoría del Pueblo supervisa disturbios tras dictarse prisión preventiva contra dirigente"),
    (True, "Defensoría del Pueblo exhorta a restablecer el tránsito ante bloqueo en Puno"),
    (True, "Defensoría pide el desbloqueo de la carretera ante paro"),
    (False, "Defensoría del Pueblo pide diálogo tras el desbloqueo de la carretera por paro en Cusco"),
    (False, "Defensoría del Pueblo: comuneros levantan bloqueo en Corredor Vial Sur"),
    (False, "Defensoría del Pueblo: docentes suspenden huelga en Puno"),
    (False, "Defensoría del Pueblo: culmina paro de transportistas en Cusco"),
    (True, "Defensoría del Pueblo exhorta a suspender el paro en Cusco"),
    (False, "Alcalde solicita apoyo y se logra restablecer el tránsito tras bloqueo"),
    (False, "Transportistas piden diésel y anuncian levantamiento de paro"),
    (False, "Defensoría del Pueblo: levantan bloqueo en la Panamericana Sur"),
    (True, "Defensoría del Pueblo supervisa colegios que suspenden clases por paro en Puno"),
    (False, "Defensoría del Pueblo: se restableció el tránsito tras bloqueo en Chala"),
    (False, "Defensoría del Pueblo participa en acciones preventivas ante paro en Cusco")]


@pytest.mark.parametrize("es, titulo", ETIQUETADOS)
def test_solo_cuenta_lo_que_ya_ocurrio_y_no_termino(es, titulo):
    assert ext_protestas.es_protesta(titulo) is es


def _protestas(notas, ahora=AHORA):
    ctx = _ctx({"defensoria-notas.json": json.dumps(notas)}, ahora)
    return ext_protestas.protestas(ctx), ctx


def test_la_protesta_nueva_sale_con_su_lugar_su_fecha_y_su_enlace():
    lectura, ctx = _protestas(NOTAS)
    [una] = ext_protestas.una_por_una(ctx).indicadores
    assert lectura.indicadores[0]["valor"] == 1
    assert una["nombre"].startswith("Protesta de docentes") and una["ambito"]["nombre"] == "Loreto"
    assert una["datosHasta"] == "2026-12-23T22:21:55Z" and una["enlace"].startswith("https://www.defensoria.gob.pe/")


def test_una_nota_repetida_en_la_respuesta_cuenta_una_vez():
    assert _protestas(NOTAS * 2)[0].indicadores[0]["valor"] == 1


def test_cero_protestas_es_cero_y_ninguna_nota_es_una_falla():
    sin = [n for n in NOTAS if "protesta" not in n["title"]["rendered"]]
    assert _protestas(sin)[0].indicadores[0]["valor"] == 0
    with pytest.raises(FuenteCaida, match="ninguna nota"):
        _protestas([])


def test_si_la_defensoria_deja_de_publicar_se_dice():
    lectura, ctx = _protestas(NOTAS, "2026-12-29T15:00:00Z")
    assert lectura.indicadores[0]["estado"] == "atrasado"
    assert externo.lee_fuente(ext_protestas.UNA, ext_protestas.una_por_una, ctx)[0]["estado"] == "atrasado"


def _mtc_del_martes():
    ctx = contexto("2026-12-29T23:00:00Z")
    ext_mtc.vias(ctx)
    return ctx, ext_mtc.TRAMOS, ext_mtc.uno_por_uno


def _agua_tres_dias_despues():
    ctx = _ctx(AGUA, "2026-12-29T23:00:00Z")
    ext_sunass.cortes_de_agua(ctx)
    return ctx, ext_sunass.DETALLE, ext_sunass.uno_por_uno


@pytest.mark.parametrize("prepara", [_mtc_del_martes, _agua_tres_dias_despues])
def test_un_reporte_viejo_pero_leido_no_se_anota_como_caida(prepara):
    """La lista de hechos queda atrasada, sin hechos y con su propio aviso, no el de una falla: la fuente sí respondió."""
    ctx, fuente, lector = prepara()
    ficha, filas, eventos = externo.lee_fuente(fuente, lector, ctx)
    assert (ficha["estado"], filas, [e["code"] for e in eventos]) == ("atrasado", [], ["tablero-lista-atrasada"])
    assert ficha["leidoEn"] and ficha["datosHasta"] and "no se pudo leer" not in ficha["detalle"]
