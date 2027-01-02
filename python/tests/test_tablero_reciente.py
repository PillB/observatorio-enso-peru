"""Lo nuevo en «Frente externo»: cortes con su tipo, vías cortadas una por una y protestas informadas por la Defensoría.

Las respuestas son las reales del 24 de diciembre de 2026; los valores esperados se contaron en ellas a mano.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from enso.tablero import ext_mtc, ext_protestas, ext_sunass, externo
from enso.tablero.ext_base import FuenteCaida, ListaAtrasada, desde_iso
from tests.test_tablero_externo import FIXTURES, contexto
from tests.test_tablero_externo_servicios import AHORA, LIBRO, PAGINA, _libro
from tests.test_tablero_externo_servicios import SIN_FICHAS as AGUA

NOTAS = json.loads((FIXTURES / "defensoria-notas.json").read_text(encoding="utf-8"))


def _ctx(respuestas: dict, ahora: str = AHORA, estado: dict | None = None):
    ctx = contexto(ahora, estado={} if estado is None else estado)

    def pedir(clave, _url):
        if clave not in respuestas:
            raise FuenteCaida(f"sin respuesta archivada para {clave}")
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
    assert "corte-imprevisto:079440" not in cortes and cortes["corte-desague:079440"]["nivel"] is None
    assert "Servicio: alcantarillado" in cortes["corte-desague:079440"]["nombre"]
    pais = conteos["agua-imprevistos:PE"]
    assert (conteos["agua-cortes:PE"]["valor"], pais["valor"], pais["denominador"]) == (22, 21, 22)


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
    cerrados = [t for t in tramos if t["id"].startswith("tramo:")]
    assert len(cerrados) == pais["valor"] == 7
    quiroz = next(t for t in cerrados if t["ambito"]["nombre"] == "Suyo (Piura)")
    assert (quiroz["nombre"], quiroz["ambito"]["codigo"], quiroz["datosHasta"]) == (
        "PE-1NL, km 104+473 a 104+781, cerrada por colapso de puente. Tramo: Tambo Grande - Puente Macará", "200210", "2026-12-08T05:00:00Z")
    assert not any("@" in t["nombre"] or "Ing." in t["nombre"] for t in tramos)


def test_el_robot_lista_las_vias_los_mismos_dias_que_la_pagina_las_muestra():
    """Con plazos distintos, el mapa contaría cierres que ya no puede ubicar, o callaría los que llegan."""
    codigo = (Path(__file__).resolve().parents[2] / "public/assets/js/tablero/capa-vias.js").read_text(encoding="utf-8")
    assert f"export const HORAS_ULTIMO = {ext_mtc.HORAS_LISTA};" in codigo


@pytest.mark.parametrize("dias, hechos", [(1, 0), (2, 7), (4, 7), (5, None)])
def test_un_reporte_atrasado_sigue_listando_sus_vias_hasta_cinco_dias(dias, hechos):
    """El 27 de diciembre el MTC no publicó: la lista entera desaparecía. Se cuentan las que llevan la advertencia."""
    ctx = contexto(AHORA)
    ctx.ahora = datetime(2026, 12, 24, 12, tzinfo=timezone.utc) + timedelta(days=dias)
    ext_mtc.vias(ctx)
    if hechos is None:
        with pytest.raises(ListaAtrasada, match="24/12"):
            ext_mtc.uno_por_uno(ctx)
        return
    lectura = ext_mtc.uno_por_uno(ctx)
    tarde = [i for i in lectura.indicadores if i["id"].startswith("tramo:") and i["estado"] == "atrasado"]
    assert len(tarde) == hechos and all(i["motivo"] == "El último reporte es el del 24/12" for i in tarde)


@pytest.mark.parametrize("texto, alterna", [
    ("Lluvia - Huaico\n26.12.26 Sigue.\n\nRuta alterna: Puerto Maldonado – Puente Inambari – Urcos.", "Puerto Maldonado - Puente Inambari - Urcos"),
    ("Lluvia - Huaico\nRuta Alterna: Puerto Naranjitos - Jamalca.", "Puerto Naranjitos - Jamalca"),
    ("Lluvia - Huaico\nfue activada la vía alterna AR-534", ""),
    ("Lluvia - Huaico\nRuta alterna: por Jambur, cel. 999888777", ""),
    ("Lluvia - Huaico\nRuta alterna: por Jambur, cel. 987 654 321", ""),
    ("Lluvia - Huaico\nRuta alterna: por Jambur, 987-654-321", ""),
    ("Lluvia - Huaico\nRuta alterna: por Jambur, (01) 555.0100", ""),
    ("Lluvia - Huaico\nRuta alterna: por Jambur, obra@ejemplo.pe", ""),
    ("Lluvia - Huaico\nRuta alterna: " + "Urcos " * 19 + "987654321", ""),
    ("Lluvia - Huaico\nRuta alterna: PE-34B, Km 136+780 al Km 140+000", "PE-34B, Km 136+780 al Km 140+000"),
    ("Lluvia - Huaico\nRuta alterna: " + "x" * 130, "x" * 120)])
def test_la_ruta_alterna_es_la_que_escribe_el_reporte(texto, alterna):
    assert _hecho(ocurrencia=texto)["alterna"] == alterna


def test_el_tramo_no_arrastra_el_sector():
    fila = _fila()
    fila[4] = "Red Vial Nacional: PE-12A,\nTramo: San Pedro de Chonta - Uchiza, Sector: Crisnejas Km 305+270 - Km 305+330"
    assert ext_mtc._hechos([TITULOS, fila])[0]["tramo"] == "San Pedro de Chonta - Uchiza"


def _tras(antes: list[dict], hechos: list[dict], dia: int = 26) -> list:
    ext_mtc._desde_que_cambio(hechos, antes, date(2026, 12, dia))
    return [h["dia"] for h in hechos]


def _del_libro(dia, **cambios):
    return _hecho(**cambios) | {"dia": dia, "libro": dia}


def test_si_el_mtc_corrige_o_completa_la_fecha_vale_la_del_libro():
    corregida, completa = _del_libro("2026-12-22"), _del_libro("2026-12-25")
    assert _tras([_del_libro("2026-12-24")], [corregida]) == ["2026-12-22"]
    assert _tras([_del_libro(None)], [completa]) == ["2026-12-25"]


CERRADA = {"estado": "TRÁNSITO INTERRUMPIDO", "km": "Km 1+000"}


@pytest.mark.parametrize("al_reves", [False, True])
def test_dos_tramos_del_mismo_numero_conservan_cada_uno_su_fecha_en_cualquier_orden(al_reves):
    def dos():
        return [_del_libro("2026-12-01", **CERRADA) | {"dia": "2026-12-10"}, _del_libro("2026-12-05", km="Km 2+000")]
    hechos = dos()[::-1] if al_reves else dos()
    assert sorted(_tras(dos(), hechos)) == ["2026-12-05", "2026-12-10"] and not any(h["indeterminado"] for h in hechos)


def test_si_desaparece_el_tramo_cerrado_el_otro_del_mismo_numero_no_cambia_de_fecha():
    queda = _del_libro("2026-12-05", km="Km 2+000")
    assert _tras([_del_libro("2026-12-01", **CERRADA), dict(queda)], [queda], 27) == ["2026-12-05"]


def test_pasar_de_demora_a_limitada_o_al_reves_tambien_es_un_cambio():
    carril = {"ocurrencia": "Lluvia - Huaico\nSe habilitó un carril"}
    assert _tras([_del_libro("2026-12-05")], [_del_libro("2026-12-05", **carril)], 27) == ["2026-12-27"]
    assert _tras([_del_libro("2026-12-05", **carril)], [_del_libro("2026-12-05")], 27) == ["2026-12-27"]


@pytest.mark.parametrize("antes, ahora", [
    ([CERRADA, CERRADA], [CERRADA]), ([CERRADA], [CERRADA, CERRADA]), ([{"km": "Km 1+000"}], [{**CERRADA, "km": "Km 1+500"}])])
def test_un_tramo_que_no_se_reconoce_queda_con_la_fecha_del_dano_y_lo_dice(antes, ahora):
    hechos = [_del_libro("2026-12-05", **x) for x in ahora]
    assert set(_tras([_del_libro("2026-12-05", **x) for x in antes], hechos, 27)) == {"2026-12-05"}
    nombre = ext_mtc._tramo("tramo:1", hechos[0], "https://x.pe/", datetime(2026, 12, 27, tzinfo=timezone.utc), None)["nombre"]
    assert "(fecha del daño; no se sabe si cambió después)" in nombre


def test_el_dia_del_cambio_se_conserva_en_los_reportes_siguientes():
    cerrada = _del_libro("2026-12-01", estado="TRÁNSITO INTERRUMPIDO")
    assert _tras([_del_libro("2026-12-01")], [cerrada], 25) == ["2026-12-25"]
    assert _tras([cerrada], [_del_libro("2026-12-01", estado="TRÁNSITO INTERRUMPIDO")], 26) == ["2026-12-25"]


def test_dos_filas_con_el_mismo_numero_no_comparten_identificador():
    """El 25 de diciembre el VIALES-006969 venía dos veces."""
    ctx = contexto(AHORA)
    ext_mtc.vias(ctx)
    r, _ = ctx.capas["mtc"]
    r["hechos"] = [_hecho(estado="TRÁNSITO INTERRUMPIDO", km=km) for km in ("Km 1+000", "Km 2+000")]
    assert [i["id"] for i in ext_mtc.uno_por_uno(ctx).indicadores] == ["tramo:V-1", "tramo:V-1-2"]


def _fila(estado="TRÁNSITO RESTRINGIDO", ocurrencia="Precipitaciones pluviales - Huaico", donde="Lima\nHuarochirí / San Mateo",
          km="Km 95+800 - 99+000", id_="V-1"):
    return ["1", id_, "46380", donde, f"Red Vial Nacional: PE-22 (Carretera Central),\nSector: X {km}", estado, "-", ocurrencia]


TITULOS = ["N°", "VER MAPA", "FECHA", "DEPARTAMENTO", "AFECTACIÓN", "ESTADO", "METRAJE", "EVENTO"]


def _hecho(**cambios):
    return ext_mtc._hechos([TITULOS, _fila(**cambios)])[0]


@pytest.mark.parametrize("estado, ocurrencia, familia", [
    ("TRÁNSITO INTERRUMPIDO", "Lluvia - Huaico\nSe habilitó un carril", "tramo"),
    ("TRÁNSITO RESTRINGIDO", "Precipitaciones pluviales - Huaico\nLa Concesionaria informa que se logró habilitar un (01) carril de circulación, permitiendo el tránsito vehicular de manera restringida.", "via-limitada"),
    ("TRÁNSITO RESTRINGIDO", "Precipitaciones pluviales - Huaico\nla limpieza de algunos tramos. Se dio pase a un carril.", "via-limitada"),
    ("TRÁNSITO RESTRINGIDO", "Precipitaciones pluviales - Derrumbe\nse habilitó un carril de circulación para permitir el paso", "via-limitada"),
    ("TRÁNSITO RESTRINGIDO", "Precipitaciones pluviales - Pérdida de plataforma\npermitiéndose el tránsito vehicular de manera limitada", "via-limitada"),
    ("TRÁNSITO RESTRINGIDO", "Lluvia - Socavación de puente", "via-limitada"),
    ("TRÁNSITO RESTRINGIDO", "Lluvia - Erosión\nerosión de plataforma del carril derecho de la vía", "via-demora"),
    ("TRÁNSITO RESTRINGIDO", "Lluvia - Erosión\nse habilitó ambos carriles", "via-demora"),
    ("TRÁNSITO RESTRINGIDO", "Lluvia - Huaico\nMaquinaria cerca del puente", "via-demora")])
def test_el_estado_oficial_manda_y_el_texto_solo_separa_las_restringidas(estado, ocurrencia, familia):
    """Las frases con la redacción completa son del reporte del 26 de diciembre."""
    assert _hecho(estado=estado, ocurrencia=ocurrencia)["familia"] == familia


@pytest.mark.parametrize("escrito, dicho", [
    ("Km 95+800 - 99+000", "km 95+800 a 99+000"), ("Km 782+000", "km 782+000"),
    ("Km 251+520 - Km 251+620; Km 251+900 - Km 252+000;  Km 253+300 - Km 253+700", "km 251+520 a 253+700"),
    ("Km 41+700 - Km 41+900 (Km 1074+120 - Km 1074+320)", "km 41+700 a 41+900"),
    ("Km 77+500 - Km 74+000", "km 74+000 a 77+500"), ("", "sin kilómetro en el reporte")])
def test_el_kilometro_se_lee_como_lo_escribe_el_reporte(escrito, dicho):
    assert _hecho(km=escrito)["km"] == dicho


def test_un_distrito_que_no_figura_conserva_su_nombre_y_su_departamento():
    h = _hecho(donde="Piura\nMorrropón / Distrito Inventado")
    assert (h["codigo"], h["lugar"]) == ("20", "Distrito Inventado (Piura)")


def test_una_via_que_solo_demora_se_lista_una_semana_y_despues_queda_en_el_conteo():
    def queda(dias, **cambios):
        return ext_mtc._se_lista(_hecho(**cambios) | {"dia": f"2026-12-{26 - dias}"}, date(2026, 12, 26))
    assert [queda(7), queda(8), queda(8, estado="TRÁNSITO INTERRUMPIDO"), queda(8, ocurrencia="Lluvia - Colapso de puente")] == [True, False, True, True]


def test_una_via_que_cambia_de_estado_lleva_el_dia_en_que_cambio():
    cerrada, abierta = {"estado": "TRÁNSITO INTERRUMPIDO"}, {}
    def pasa(antes, despues):
        a, b = _hecho(**antes), _hecho(**despues)
        ext_mtc._desde_que_cambio([b], [a], date(2026, 12, 26))
        return b["dia"]
    assert (pasa(abierta, cerrada), pasa(cerrada, abierta)) == ("2026-12-26", "2026-12-26")
    assert (pasa(cerrada, cerrada), pasa(abierta, {"id_": "V-2"})) == ("2026-12-24", "2026-12-24")


def test_dos_tramos_con_el_mismo_codigo_o_uno_raro_no_invalidan_el_documento():
    """El 25 de diciembre el libro del MTC repitió un código. El contrato pide códigos únicos y solo con ciertos caracteres."""
    cerradas = [h["id"] for h in ext_mtc.lee_libro(LIBRO)[1] if h["familia"] == "tramo"]
    libro = _libro(lambda _, t: t.replace(cerradas[1], cerradas[0]).replace(cerradas[2], "VIALES 7/A ñ"))
    ctx = _ctx({"mtc-pagina.html": PAGINA, "mtc-reporte.xlsx": libro})
    ext_mtc.vias(ctx)
    ids = [t["id"] for t in ext_mtc.uno_por_uno(ctx).indicadores]
    contrato = json.loads((Path(__file__).parents[2] / "docs/tablero/contrato/externo.schema.json").read_text(encoding="utf-8"))
    patron = contrato["properties"]["indicadores"]["items"]["properties"]["id"]["pattern"]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(patron, k) for k in ids)
    assert {f"tramo:{cerradas[0]}", f"tramo:{cerradas[0]}-2", "tramo:VIALES-7-A"} <= set(ids)


@pytest.mark.parametrize("dia, dice", [("2024-03-05", "05/03/2024"), ("2025-12-20", "20/12/2025"), ("2026-01-10", None)])
def test_un_tramo_con_una_fecha_de_hace_anios_no_invalida_el_documento(dia, dice):
    """Con más de 400 días el contrato rechaza el documento entero (E4)."""
    ctx = contexto(AHORA)
    ext_mtc.vias(ctx)
    next(h for h in ctx.capas["mtc"][0]["hechos"] if h["familia"] == "tramo")["dia"] = dia
    uno = next(i for i in ext_mtc.uno_por_uno(ctx).indicadores if i["id"].startswith("tramo:"))
    dias = (desde_iso(AHORA) - desde_iso(uno["datosHasta"])).days
    assert dias < 370 and (f"desde el {dice})" in uno["nombre"] if dice else "desde el" not in uno["nombre"])
    assert not dice or dias >= 365, "sigue siendo un hecho viejo"


def test_un_tramo_con_una_fecha_futura_lo_dice():
    ctx = contexto(AHORA)
    ext_mtc.vias(ctx)
    next(h for h in ctx.capas["mtc"][0]["hechos"] if h["familia"] == "tramo")["dia"] = "2027-12-08"
    uno = next(i for i in ext_mtc.uno_por_uno(ctx).indicadores if i["id"].startswith("tramo:"))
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
