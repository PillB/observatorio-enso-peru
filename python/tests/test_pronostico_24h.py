"""El rato entre el fin de un pronóstico de 24 horas del SENAMHI y la llegada del siguiente (``boletin.lapsed``).

El 28 de diciembre de 2026, a la 1:20 de la tarde, el Boletín decía «Madre de Dios baja de rojo a sin avisos» y otras trece bajas:
el pronóstico había terminado y el nuevo no había salido. Los niveles y las horas de abajo son los de ese día."""

from __future__ import annotations

import itertools
import random
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from enso import boletin as B, boletin_img, observatory, pronosticos, sourcefeed
from enso.pronosticos import DAILY

FIN = datetime(2026, 12, 28, 17, tzinfo=timezone.utc)  # 12:00 de Lima
ANTES, DESPUES = FIN - timedelta(minutes=14), FIN + timedelta(minutes=80)
CUSCO, JUNIN, MADRE_DE_DIOS, PIURA = "08", "12", "17", "20"
LLUVIA, QUEBRADAS = "news-senamhi-lluvias", "news-senamhi-quebradas"


def _fila(id_: str, source: str, rank: int, deps: list[str], desde: datetime, horas: int = 24) -> dict:
    return {"id": id_, "source": source, "institution": "SENAMHI", "kind": "pronostico", "title": f"Aviso {id_}",
            "date": desde.isoformat(), "hazards": ["lluvias"], "severity": {"rank": rank, "label": f"Nivel {rank + 1}"},
            "valid": {"from": desde.isoformat(), "until": (desde + timedelta(hours=horas)).isoformat()},
            "geo": {"places": [{"code": d, "level": "departamento", "confidence": 0.9} for d in deps]}, "url": "https://x.pe/"}


def _viejo(rank: int = 3, deps=(CUSCO, MADRE_DE_DIOS), source: str = LLUVIA) -> dict:
    return _fila(f"viejo-{source}-{rank}", source, rank, list(deps), FIN - timedelta(hours=24))


def _nuevo(rank: int, deps: list[str], source: str = LLUVIA) -> dict:
    return _fila(f"nuevo-{source}", source, rank, deps, FIN)


#: Un aviso numerado, que sigue: a Cusco le deja naranja.
NUMERADO = _fila("numerado", "news-senamhi-avisos", 2, [CUSCO], FIN - timedelta(hours=12), 72)
#: Uno que hoy da amarillo y desde la medianoche, rojo.
AMARILLO_Y_ROJO = {**NUMERADO, "detail": {"zones": [
    {"from": NUMERADO["valid"]["from"], "until": "2026-12-29T04:59:59Z", "levels": {"1": [f"{CUSCO}0101"]}},
    {"from": "2026-12-29T05:00:00Z", "until": NUMERADO["valid"]["until"], "levels": {"3": [f"{CUSCO}0101"]}}]}}
NUMERADO_PIURA = _fila("numerado-piura", "news-senamhi-avisos", 2, [PIURA], FIN - timedelta(hours=36), 72)
#: Las horas de uno que hoy rige hasta la 1:00.
SIN_NIVEL_HOY = {"valid": {"from": (FIN - timedelta(hours=23)).isoformat(), "until": (FIN + timedelta(hours=1)).isoformat()}}
FALTA = "Falta en esta edición el nuevo pronóstico de 24 horas del SENAMHI"
TERMINO = ("Terminó el pronóstico de 24 horas del SENAMHI. No quiere decir que el peligro bajó. "
           "Era el de {}, que regía hasta lun 28 dic, 12:00.")
ERA_ROJO = " Hasta lun 28 dic, 12:00, el pronóstico de 24 horas del SENAMHI le daba rojo."
FALTABA = " Hasta lun 28 dic, 12:00, el pronóstico de {} le daba {}, y el siguiente aún no había llegado."
MIENTRAS = "Cusco pasó de {} a {} mientras faltaba el nuevo pronóstico de lluvia."


def _edicion(t: datetime, *filas: dict, previa: dict | None = None) -> dict:
    return B.build({"groups": [{"id": "alertas", "items": list(filas)}]}, None, None, t, previa)


def _dos(*antes: dict, luego: list[dict] | None = None, t: datetime = DESPUES) -> dict:
    """La edición de ``t`` después de la de las 11:46; ``luego``: lo que se lee en la segunda, si no es lo mismo."""
    return _edicion(t, *(antes if luego is None else luego), previa=_edicion(ANTES, *antes))


def _cambios(doc: dict) -> list[str]:
    """Lo que se dice de los niveles: los departamentos que cambian y el pronóstico que terminó."""
    return [c["text"].split(" (edición de ")[0] + "." * c["text"].endswith(").") for c in doc["changes"]
            if c.get("dep") or c["rule"].startswith("pronostico-")]


def _espera(doc: dict) -> dict[str, int]:
    """Los departamentos a los que un pronóstico que terminó les daba más que el nivel de la página, y cuánto."""
    niveles, pagina = [a["ranks"] for a in doc["lapsed"]], doc["state"]["deps"]
    return {d: r for x in niveles for d, r in x.items() if r > pagina[d] and r == max(y.get(d, -1) for y in niveles)}


def _zonas(fila: dict, rank: int, deps: list[str]) -> dict:
    """Las zonas del mapa de un aviso: un distrito de cada departamento, con un nivel."""
    return {**fila, "detail": {"zones": [{"from": fila["valid"]["from"], "until": fila["valid"]["until"],
                                          "levels": {str(rank): [f"{d}0101" for d in deps]}}]}}


# --- Mientras falta el siguiente ----------------------------------------------------------------------------------------------


def test_un_pronostico_que_termino_sin_otro_no_es_una_baja():
    doc = _dos(_viejo(), NUMERADO)
    assert _cambios(doc) == [TERMINO.format("lluvia")] and _espera(doc) == {CUSCO: 3, MADRE_DE_DIOS: 3} and not doc["alert"]
    assert "No quiere decir que el peligro bajó" in _cambios(doc)[0][:89]  # el asunto del correo corta en 90 (n8n/lib/boletin.js)
    assert {s["code"]: s["rank"] for s in doc["segments"]}[MADRE_DE_DIOS] == -1  # el nivel de la página sí es el de ahora
    for donde in (doc["whatsapp"], doc["email"]["text"], doc["email"]["html"], B.atom_feed(doc, "https://x.pe/")):
        assert "baja de rojo" not in donde and "No quiere decir que el peligro bajó" in donde


def test_el_resumen_y_el_asunto_dicen_que_falta():
    doc = _dos(_viejo(), NUMERADO)
    assert (doc["counts"]["sinPronostico"], doc["counts"]["pronosticoQueFalta"]) == (2, "lluvia")
    assert f"{FALTA} (lluvia): el anterior daba más nivel en 2 departamentos." in doc["summary"]
    assert f"{FALTA} (lluvia)" in doc["whatsapp"] and "sin el nuevo pronóstico de 24 horas en 2" in doc["email"]["subject"]


@pytest.mark.parametrize("luego, falta", [([], "lluvia y quebradas"), ([LLUVIA], "quebradas"), ([QUEBRADAS], "lluvia")])
def test_se_dice_cual_de_los_dos_falta(luego, falta):
    viejos = _viejo(), _viejo(source=QUEBRADAS)
    doc = _dos(*viejos, luego=[*viejos, *(_nuevo(0, [PIURA], s) for s in luego)])
    assert doc["counts"]["pronosticoQueFalta"] == falta and _cambios(doc) == [TERMINO.format(falta)]


def test_no_se_nombra_el_que_no_daba_mas_nivel():
    """El de quebradas también terminó, pero daba menos que el aviso numerado: su falta no explica nada."""
    doc = _dos(_viejo(deps=[MADRE_DE_DIOS]), _viejo(1, [CUSCO], QUEBRADAS), NUMERADO)
    assert doc["counts"]["pronosticoQueFalta"] == "lluvia" and _cambios(doc) == [TERMINO.format("lluvia")]


def test_cuentan_los_departamentos_que_pintan_sus_zonas_aunque_el_texto_no_los_nombre():
    """El texto del 28 de diciembre no nombraba a Junín, que estaba en rojo por el mapa: su baja se decía como de verdad."""
    doc = _dos(_zonas(_viejo(deps=[CUSCO]), 3, [CUSCO, JUNIN]))
    assert doc["counts"]["sinPronostico"] == 2 and _espera(doc) == {CUSCO: 3, JUNIN: 3}


def test_el_nivel_de_cada_departamento_es_el_de_su_zona_y_no_el_del_aviso():
    fila = _zonas(_viejo(deps=[CUSCO, MADRE_DE_DIOS]), 3, [MADRE_DE_DIOS])
    fila["detail"]["zones"][0]["levels"]["1"] = [f"{CUSCO}0101"]
    assert _edicion(DESPUES, fila, NUMERADO)["counts"]["sinPronostico"] == 1  # a Cusco le daba amarillo y le queda naranja


@pytest.mark.parametrize("horas, fuente, con_zonas", [(1.3, LLUVIA, True), (25, LLUVIA, True), (25.1, LLUVIA, False), (1.3, "news-senamhi-incendios", False)])
def test_un_pronostico_recien_terminado_recibe_los_distritos_de_su_dibujo(horas, fuente, con_zonas):
    """Solo los recibía el que rige: a la 1:20 no se sabía qué departamentos había pintado el anterior."""
    olmos = [[-80.2, -6.2], [-79.6, -6.2], [-79.6, -5.8], [-80.2, -5.8], [-80.2, -6.2]]
    fila = {**_viejo(deps=["14"], source=fuente), "phaseAtPublication": "vencida", "detail": {"shapes": [{"rings": [olmos]}]}}
    observatory.zone_levels({"groups": [{"id": "alertas", "items": [fila]}]}, None, observatory.EventLog(), now=FIN + timedelta(hours=horas))
    zonas = fila["detail"].get("zones") or []
    assert bool(zonas) is con_zonas and (not zonas or "140307" in zonas[0]["levels"]["3"])


def test_se_dice_una_vez_aunque_haya_mas_ediciones_y_no_se_olvida_el_nivel():
    primera = _dos(_viejo(), NUMERADO)
    assert [c["deps"] for c in primera["changes"]] == [[CUSCO, MADRE_DE_DIOS]]  # a quién le llega en el correo por departamento
    segunda = _edicion(DESPUES + timedelta(hours=1), _viejo(), NUMERADO, previa=primera)
    otro = _fila("otro", "news-senamhi-avisos", 1, [PIURA], FIN, 48)
    tercera = _edicion(DESPUES + timedelta(hours=2), _viejo(), NUMERADO, otro, previa=segunda)
    assert segunda["edition"] == primera["edition"] and segunda["changes"] == primera["changes"]  # nada nuevo: la misma edición
    assert tercera["edition"] == primera["edition"] + 1 and TERMINO.format("lluvia") not in _cambios(tercera)
    assert _espera(segunda) == _espera(tercera) == {CUSCO: 3, MADRE_DE_DIOS: 3}


def test_si_el_segundo_termina_despues_se_dice_aparte():
    """El de quebradas ya se había dicho; al de lluvia lo sostenía hasta la 1:00 el boletín del COEN."""
    filas = _viejo(deps=[PIURA], source=QUEBRADAS), _viejo(deps=[MADRE_DE_DIOS]), COEN
    entre = _edicion(FIN + timedelta(minutes=30), *filas, previa=_edicion(ANTES, *filas))
    luego = _edicion(DESPUES, *filas, previa=entre)
    assert (_cambios(entre), _cambios(luego)) == ([TERMINO.format("quebradas")], [TERMINO.format("lluvia")])
    assert [c["deps"] for c in entre["changes"] + luego["changes"] if c["rule"] == "pronostico-termina"] == [[PIURA], [MADRE_DE_DIOS]]
    assert _espera(luego) == {PIURA: 3, MADRE_DE_DIOS: 3}


def test_un_departamento_que_baja_dos_veces_porque_terminan_los_dos_sigue_esperando():
    """Rojo por quebradas y naranja por lluvia, que el COEN sostiene una hora más: ninguna de las dos es una baja."""
    filas = _viejo(deps=[MADRE_DE_DIOS], source=QUEBRADAS), _viejo(2, [MADRE_DE_DIOS]), {**COEN, "severity": {"rank": 2, "label": "Naranja"}}
    entre = _edicion(FIN + timedelta(minutes=30), *filas, previa=_edicion(ANTES, *filas))
    luego = _edicion(DESPUES, *filas, previa=entre)
    assert [d["state"]["deps"].get(MADRE_DE_DIOS, -1) for d in (entre, luego)] == [2, -1]
    assert _espera(luego) == {MADRE_DE_DIOS: 3}
    assert (_cambios(entre), _cambios(luego)) == ([TERMINO.format("quebradas")], [TERMINO.format("lluvia")])


# --- Cuando llega el siguiente ------------------------------------------------------------------------------------------------


def _luego(*nuevos: dict, viejos: tuple = (), entre: int = 1) -> dict:
    """11:46, ``entre`` ediciones sin el pronóstico y la que ya trae los ``nuevos``."""
    filas = viejos or (_viejo(), NUMERADO)
    doc = _edicion(ANTES, *filas)
    for k in range(entre):
        doc = _edicion(DESPUES + timedelta(minutes=40 * k), *filas, previa=doc)
    return _edicion(DESPUES + timedelta(hours=3), *filas, *nuevos, previa=doc)


@pytest.mark.parametrize("entre", [0, 1, 2])
def test_si_trae_el_mismo_nivel_no_hay_nada_que_contar(entre):
    doc = _luego(_nuevo(3, [CUSCO, MADRE_DE_DIOS]), entre=entre)
    assert _cambios(doc) == [] and doc["lapsed"] == [] and doc["counts"]["sinPronostico"] == 0
    assert not any("sube" in c["text"] for c in doc["changes"])


@pytest.mark.parametrize("entre", [0, 1, 2])
def test_si_trae_menos_la_baja_se_dice_entonces_y_desde_cuando(entre):
    """La baja de verdad se perdía: la edición de la 1:20 ya había guardado el nivel de en medio. Y quien vio la página en ese rato
    la tenía en verde: sin decir de cuándo era el rojo, la frase la contradecía."""
    doc = _luego(_nuevo(1, [CUSCO, MADRE_DE_DIOS]), entre=entre)
    assert _cambios(doc) == [f"Cusco baja de rojo a naranja.{ERA_ROJO}", f"Madre de Dios baja de rojo a amarillo.{ERA_ROJO}"]
    assert [(c["from"], c["why"]) for c in doc["changes"] if c.get("dep")] == [(3, ERA_ROJO.strip())] * 2


def test_si_no_nombra_al_departamento_tambien_baja():
    assert _cambios(_luego(_nuevo(3, [PIURA, CUSCO])))[-1] == f"Madre de Dios baja de rojo a sin avisos.{ERA_ROJO}"


def test_un_departamento_que_sube_sobre_lo_ultimo_que_se_dijo_sube():
    doc = _luego(_nuevo(3, [CUSCO]), viejos=(_viejo(1, [CUSCO]),))
    assert [c["text"] for c in doc["changes"]] == [
        "Nuevo aviso del SENAMHI (nivel 4): lluvias intensas en Cusco, hasta mar 29 dic, 12:00 (sube a rojo: Cusco)."]


def test_una_subida_no_dice_de_cuando_era_el_nivel():
    """«El amarillo era de antes de que terminara…» explica una baja que la página ya mostraba; en una subida sobra."""
    nuevo = _nuevo(3, [CUSCO, MADRE_DE_DIOS])
    zona = _zonas(nuevo, 2, [CUSCO])["detail"]["zones"][0]
    nuevo["detail"] = {"zones": [{**zona, "levels": {**zona["levels"], "3": [f"{MADRE_DE_DIOS}0101"]}}]}
    assert _cambios(_luego(nuevo, viejos=(_viejo(1, [CUSCO]),))) == ["Cusco sube de amarillo a naranja: lluvias intensas."]


def test_con_uno_de_los_dos_sigue_esperando_el_otro():
    viejos = _viejo(), _viejo(source=QUEBRADAS)
    doc = _luego(_nuevo(1, [CUSCO, MADRE_DE_DIOS]), viejos=viejos)
    assert _cambios(doc) == [] and doc["counts"]["pronosticoQueFalta"] == "quebradas" and _espera(doc) == {CUSCO: 3, MADRE_DE_DIOS: 3}
    todo = _edicion(DESPUES + timedelta(hours=4), *viejos, _nuevo(1, [CUSCO, MADRE_DE_DIOS]), _nuevo(2, [CUSCO], QUEBRADAS), previa=doc)
    assert _cambios(todo) == [f"Cusco baja de rojo a naranja.{ERA_ROJO}", f"Madre de Dios baja de rojo a amarillo.{ERA_ROJO}"]


def test_ningun_cambio_dice_que_falta_porque_el_correo_los_copia_despues():
    """El correo de n8n junta los cambios de varias ediciones y copia sus frases: decía «falta» con el nuevo ya publicado."""
    doc = _luego(_nuevo(3, [CUSCO, MADRE_DE_DIOS]))
    dichos = [c["text"] for r in doc["recent"] for c in r["changes"]]
    assert TERMINO.format("lluvia") in dichos and not any("alta" in x and "pronóstico" in x for x in dichos)


@pytest.mark.parametrize("nuevo, dice", [
    ({"severity": None, "levelStatus": {"code": "no-leido", "label": "Nivel no leído"}}, []),
    ({"severity": {"rank": 0, "label": "Nivel 1"}}, [f"Madre de Dios baja de rojo a sin nivel.{ERA_ROJO}"])])
def test_uno_que_llega_sin_nivel_que_se_pueda_leer_no_es_una_baja(nuevo, dice):
    """El 25 y el 26 de diciembre la capa de quebradas llegó con el nivel vacío. El nivel 1 (verde) sí se leyó."""
    assert _cambios(_luego({**_nuevo(0, [MADRE_DE_DIOS]), **nuevo}, viejos=(_viejo(deps=[MADRE_DE_DIOS]),))) == dice


def test_si_el_que_daba_el_rojo_llega_con_menos_la_baja_se_dice_y_tambien_que_faltaba_el_otro():
    doc = _luego(_nuevo(2, [PIURA]), viejos=(_viejo(3, [CUSCO]), _viejo(1, [CUSCO], QUEBRADAS)))
    assert _cambios(doc) == ["Cusco baja de rojo a sin avisos." + FALTABA.format("quebradas", "amarillo")]
    assert "Cusco baja" not in " ".join(_cambios(_edicion(DESPUES + timedelta(hours=9), _nuevo(2, [PIURA]), _nuevo(1, [CUSCO], QUEBRADAS), previa=doc)))


@pytest.mark.parametrize("filas", [(_viejo(deps=[CUSCO]), _nuevo(1, [CUSCO])), (_nuevo(1, [CUSCO]), _viejo(deps=[CUSCO]))])
def test_una_edicion_a_las_12_en_punto_no_mezcla_el_que_termina_con_el_que_empieza(filas):
    """En ese instante rigen los dos: el rojo del viejo quedaba guardado como si fuera del nuevo, y la baja salía sin su fecha."""
    en_punto = _edicion(FIN, *filas, previa=_edicion(ANTES, _viejo(deps=[CUSCO])))
    assert en_punto["state"]["daily"][LLUVIA] == {"until": FIN.isoformat(), "ranks": {CUSCO: 3}}
    assert _cambios(en_punto) == [] and _cambios(_edicion(DESPUES, *filas, previa=en_punto)) == [f"Cusco baja de rojo a amarillo.{ERA_ROJO}"]


def test_la_baja_no_se_confunde_con_el_nivel_que_viene():
    """«Cusco: amarillo; llega a rojo desde mañana. El rojo era de antes…» daba por viejo el rojo anunciado."""
    fila = {**NUMERADO, "detail": {"zones": [
        {"from": NUMERADO["valid"]["from"], "until": "2026-12-29T04:59:59Z", "levels": {"1": [f"{CUSCO}0101"]}},
        {"from": "2026-12-29T05:00:00Z", "until": NUMERADO["valid"]["until"], "levels": {"3": [f"{CUSCO}0101"]}}]}}
    assert _cambios(_luego(_nuevo(1, [PIURA]), viejos=(_viejo(deps=[CUSCO]), fila))) == [
        f"Cusco: amarillo; llega a rojo desde mar 29 dic, 00:00.{ERA_ROJO}"]


def test_la_baja_no_se_cuenta_dentro_del_aviso_que_se_cancelo_a_la_vez():
    """El 28 de diciembre el N° 540, que a Pasco le daba amarillo, se reemplazó esa tarde: su línea decía «Pasco baja a naranja»."""
    amarillo = {**_fila("cancelado", "news-senamhi-avisos", 1, [CUSCO], FIN - timedelta(hours=12), 72), "aviso": {"num": 540, "year": 2026}}
    previa = _dos(_viejo(deps=[CUSCO]), amarillo)
    doc = _edicion(DESPUES + timedelta(hours=2), _viejo(deps=[CUSCO]), {**amarillo, "aviso": {**amarillo["aviso"], "replaced": True}},
                   _nuevo(1, [CUSCO]), previa=previa)
    assert _cambios(doc) == [f"Cusco baja de rojo a amarillo.{ERA_ROJO}"]
    assert [c["text"] for c in doc["changes"] if c["rule"] == "aviso-reemplazado"] == ["Reemplazado por otro aviso: Aviso cancelado (SENAMHI)."]


def test_la_baja_da_el_nivel_de_la_pagina_y_no_el_del_que_falta():
    """«Cusco: naranja; llega a rojo desde mañana. El naranja es del pronóstico de quebradas…» daba por vigente el que terminó."""
    doc = _luego(_nuevo(2, [PIURA]), viejos=(_viejo(3, [CUSCO]), _viejo(2, [CUSCO], QUEBRADAS), AMARILLO_Y_ROJO))
    assert _cambios(doc) == ["Cusco: amarillo; llega a rojo desde mar 29 dic, 00:00." + FALTABA.format("quebradas", "naranja")]


def test_si_faltan_los_dos_la_baja_nombra_el_que_daba_mas():
    rojo = _fila("rojo-corto", "news-senamhi-avisos", 3, [CUSCO], FIN - timedelta(hours=12), 12)
    assert _cambios(_dos(rojo, _viejo(2, [CUSCO]), _viejo(1, [CUSCO], QUEBRADAS))) == [
        "Cusco baja de rojo a sin avisos." + FALTABA.format("lluvia", "naranja")]


def test_la_fecha_es_la_del_pronostico_que_daba_ese_nivel():
    """El de quebradas terminó un día antes que el de lluvia, y el rojo era suyo."""
    ayer = {**_viejo(3, [CUSCO], QUEBRADAS), **_fila("de-ayer", QUEBRADAS, 3, [CUSCO], FIN - timedelta(hours=48))}
    filas = ayer, _viejo(1, [CUSCO])
    antes = _edicion(ANTES, *filas, previa=_edicion(FIN - timedelta(hours=25), ayer))
    doc = _edicion(DESPUES, *filas, _nuevo(1, [PIURA], QUEBRADAS), _nuevo(1, [CUSCO]), previa=antes)
    assert _cambios(doc) == ["Cusco baja de rojo a amarillo. Hasta dom 27 dic, 12:00, el pronóstico de 24 horas del SENAMHI le daba rojo."]


def test_uno_que_todavia_rige_y_el_senamhi_corrige_baja_sin_fecha():
    previa = _edicion(DESPUES, _nuevo(3, [CUSCO]))
    assert _cambios(_edicion(DESPUES + timedelta(hours=1), _nuevo(1, [CUSCO]), previa=previa)) == ["Cusco baja de rojo a amarillo."]


def test_si_otro_aviso_daba_el_mismo_nivel_se_dice_lo_que_daba_el_pronostico_y_no_que_era_suyo():
    rojo = _fila("rojo-corto", "news-senamhi-avisos", 3, [CUSCO], FIN - timedelta(hours=12), 14)  # termina dos horas después
    doc = _edicion(DESPUES + timedelta(hours=1), _viejo(deps=[CUSCO]), rojo, _nuevo(1, [PIURA]), previa=_dos(_viejo(deps=[CUSCO]), rojo))
    assert _cambios(doc) == ["Cusco baja de rojo a sin avisos." + ERA_ROJO]


def test_la_linea_no_nombra_a_los_que_ya_tienen_la_suya():
    """Cusco baja de verdad en la lluvia; a Madre de Dios se le acabó el de quebradas."""
    doc = _dos(_viejo(3, [CUSCO]), _viejo(2, [CUSCO, MADRE_DE_DIOS], QUEBRADAS),
               luego=[_viejo(3, [CUSCO]), _viejo(2, [CUSCO, MADRE_DE_DIOS], QUEBRADAS), _nuevo(1, [PIURA])])
    assert [(c["rule"], c["deps"]) for c in doc["changes"] if not c.get("key")] == [
        ("pronostico-termina", [MADRE_DE_DIOS]), ("departamento-baja", [CUSCO])]


# --- Lo que no explica el pronóstico ------------------------------------------------------------------------------------------


def test_lo_anunciado_para_otro_dia_no_es_el_nivel_de_hoy():
    """El boletín del COEN sin niveles deja la página «sin nivel», y el rojo del numerado es de mañana: no bajó nada."""
    filas = _fila("anunciado", "news-senamhi-avisos", 3, [CUSCO], FIN + timedelta(hours=12)), {**COEN_MANANA, **SIN_NIVEL_HOY}
    doc = _edicion(ANTES, *filas, NUMERADO_PIURA, previa=_edicion(ANTES - timedelta(hours=1), *filas))
    assert doc["edition"] == 2 and doc["state"]["deps"][CUSCO] == 0 and _cambios(doc) == []


def test_lo_anunciado_que_se_cancela_mientras_falta_se_dice():
    anunciado = _fila("anunciado", "news-senamhi-avisos", 2, [CUSCO], FIN + timedelta(hours=12))
    doc = _edicion(DESPUES + timedelta(hours=1), _viejo(deps=[CUSCO]), previa=_dos(_viejo(deps=[CUSCO]), anunciado))
    assert _cambios(doc) == [MIENTRAS.format("naranja", "sin avisos")]


def test_el_fin_de_un_pronostico_en_verde_se_dice_como_el_de_cualquier_aviso():
    verde = {**_viejo(0, [CUSCO]), "severity": {"rank": 0, "label": "Nivel 1"}}
    doc = _dos(verde)
    assert _cambios(doc) == ["Cusco baja de sin nivel a sin avisos."] and doc["counts"]["sinPronostico"] == 0


def test_si_solo_se_lee_el_boletin_del_coen_su_nivel_no_sube_en_cada_edicion():
    coen = _zonas(COEN, 3, [MADRE_DE_DIOS])
    doc = _edicion(ANTES, coen, NUMERADO_PIURA, previa=_edicion(ANTES - timedelta(hours=1), coen))
    assert doc["edition"] == 2 and _cambios(doc) == []


def test_si_un_pronostico_que_rige_desaparece_no_se_dice_que_termino():
    doc = _edicion(DESPUES + timedelta(hours=1), previa=_edicion(DESPUES, _nuevo(3, [CUSCO])))
    assert _cambios(doc) == ["Cusco baja de rojo a sin avisos."]


def test_lo_anunciado_que_no_se_pudo_volver_a_leer_no_es_una_baja_si_la_pagina_no_cambio():
    anunciado = _fila("anunciado", "news-senamhi-avisos", 3, [CUSCO], FIN + timedelta(hours=12))
    assert _cambios(_dos(NUMERADO, anunciado, luego=[NUMERADO, {**anunciado, "unread": True, "ended": True}])) == []


def test_lo_anunciado_que_no_se_pudo_volver_a_leer_no_hace_olvidar_el_rojo_que_falta():
    """La página sigue en amarillo: no hay nada que decir hasta que llegue el pronóstico, y entonces baja desde el rojo."""
    hoy, anunciado = (_fila(n, "news-senamhi-avisos", r, [CUSCO], FIN + timedelta(hours=h), 60) for n, r, h in (("hoy", 1, -12), ("anunciado", 2, 12)))
    sin_leer = {**anunciado, "unread": True, "ended": True}
    docs = _serie((-.25, [_viejo(3, [CUSCO]), hoy, anunciado]), (1.3, [_viejo(3, [CUSCO]), hoy, anunciado]), (2, [_viejo(3, [CUSCO]), hoy, sin_leer]),
                  (3, [_viejo(3, [CUSCO]), hoy, sin_leer, _nuevo(1, [PIURA])]))
    assert docs[2]["edition"] == docs[1]["edition"] and _cambios(docs[3])[-1] == "Cusco baja de rojo a amarillo." + ERA_ROJO


def test_un_aviso_de_esa_capa_que_no_es_de_lluvias_no_cuenta():
    assert _dos({**_viejo(), "hazards": ["sismo"], "title": "Sismo"})["lapsed"] == []


def test_dos_filas_de_la_misma_capa_dan_el_nivel_mas_alto_de_cada_departamento():
    for filas in ((_viejo(3), _viejo(1)), (_viejo(1), _viejo(3))):
        assert _espera(_dos(*filas)) == {CUSCO: 3, MADRE_DE_DIOS: 3}


def test_si_terminaron_dos_dias_seguidos_la_linea_nombra_el_ultimo_con_su_fecha():
    ayer = _fila("de-ayer", LLUVIA, 1, [CUSCO], FIN - timedelta(hours=48))
    quebradas = _fila("quebradas-de-ayer", QUEBRADAS, 2, [CUSCO], FIN - timedelta(hours=48))
    filas = ayer, _viejo(3, [CUSCO]), quebradas
    doc = _edicion(FIN + timedelta(minutes=30), *filas, previa=_edicion(ANTES, *filas))
    assert _espera(doc) == {CUSCO: 3} and _cambios(doc) == [TERMINO.format("lluvia")]  # el de quebradas terminó el domingo
    assert doc["counts"]["pronosticoQueFalta"] == "lluvia y quebradas"


def test_si_terminaron_dos_dias_seguidos_cada_departamento_va_en_una_sola_linea():
    filas = _viejo(3, [CUSCO]), _fila("quebradas-de-ayer", QUEBRADAS, 2, [CUSCO, PIURA], FIN - timedelta(hours=48))
    doc = _edicion(FIN + timedelta(minutes=30), *filas, previa=_edicion(FIN - timedelta(hours=25), *filas))
    assert [c["deps"] for c in doc["changes"] if c["rule"] == "pronostico-termina"] == [[CUSCO], [PIURA]]


def test_se_nombran_los_dos_aunque_uno_diera_menos():
    assert _cambios(_dos(_viejo(3), _viejo(2, source=QUEBRADAS))) == [TERMINO.format("lluvia y quebradas")]


def test_si_la_pagina_baja_y_ya_faltaba_uno_que_daba_mas_se_dice_aparte():
    """El de lluvia (rojo) terminó a las 12:00; el de quebradas ya había salido sin Madre de Dios, y a la 1:00 terminó el boletín del COEN
    del anterior, que la tenía en naranja: la página pasaba a «sin avisos» sin una línea."""
    coen = {**COEN, "severity": {"rank": 2, "label": "Naranja"},
            "title": "Aviso de corto plazo ante posible activación de quebradas (boletín N° 261 del COEN)"}
    filas = _viejo(deps=[MADRE_DE_DIOS]), _viejo(2, [MADRE_DE_DIOS], QUEBRADAS), coen, _nuevo(1, [PIURA], QUEBRADAS)
    entre = _edicion(FIN + timedelta(minutes=40), *filas, previa=_edicion(ANTES, *filas[:3]))
    doc = _edicion(DESPUES, *filas, previa=entre)
    assert [d["state"]["deps"].get(MADRE_DE_DIOS, -1) for d in (entre, doc)] == [2, -1]
    assert _cambios(entre) == [TERMINO.format("lluvia")] and doc["edition"] == entre["edition"] + 1
    assert _cambios(doc) == ["Madre de Dios pasó de naranja a sin avisos mientras faltaba el nuevo pronóstico de lluvia."]


def test_lo_que_sube_mientras_falta_se_dice():
    """A medianoche del 29 un aviso numerado subía a rojo a cinco departamentos que esperaban: como «seguían en rojo», nadie lo decía."""
    fila = {**NUMERADO, "detail": {"zones": [
        {"from": NUMERADO["valid"]["from"], "until": "2026-12-29T04:59:59Z", "levels": {"2": [f"{CUSCO}0101"]}},
        {"from": "2026-12-29T05:00:00Z", "until": NUMERADO["valid"]["until"], "levels": {"3": [f"{CUSCO}0101"]}}]}}
    noche = _edicion(FIN + timedelta(hours=12, minutes=30), _viejo(), fila, previa=_dos(_viejo(), fila))
    assert _cambios(noche) == [MIENTRAS.format("naranja", "rojo")] and noche["alert"]


def test_lo_que_baja_por_otro_aviso_mientras_falta_no_se_dice_como_una_baja():
    corto = _fila("corto", "news-senamhi-avisos", 2, [CUSCO], FIN - timedelta(hours=12), 24)
    luego = _edicion(FIN + timedelta(hours=13), _viejo(), corto, previa=_dos(_viejo(), corto))
    assert _cambios(luego) == [MIENTRAS.format("naranja", "sin avisos")] and not luego["alert"]


@pytest.mark.parametrize("fila", [_fila("numerado-corto", "news-senamhi-avisos", 3, [CUSCO], FIN - timedelta(hours=24)),
                                  _fila("incendios", "news-senamhi-incendios", 3, [CUSCO], FIN - timedelta(hours=24))])
def test_un_aviso_que_no_se_renueva_cada_dia_si_baja(fila):
    assert _cambios(_dos(fila)) == ["Cusco baja de rojo a sin avisos."]


def test_un_pronostico_que_daba_menos_que_lo_que_queda_no_explica_la_baja():
    rojo = _fila("rojo-corto", "news-senamhi-avisos", 3, [CUSCO], FIN - timedelta(hours=12), 12)
    assert _cambios(_dos(_viejo(1, [CUSCO]), rojo, NUMERADO)) == ["Cusco baja de rojo a naranja."]


def test_si_el_otro_aviso_daba_lo_mismo_que_el_pronostico_que_falta_todavia_no_es_una_baja():
    naranja = _fila("naranja-corto", "news-senamhi-avisos", 2, [CUSCO], FIN - timedelta(hours=12), 12)
    assert _cambios(_dos(_viejo(2, [CUSCO]), naranja)) == [TERMINO.format("lluvia")]


def test_un_pronostico_que_ya_habia_terminado_no_explica_lo_que_baja_despues():
    corto = _fila("corto", "news-senamhi-avisos", 2, [CUSCO], FIN - timedelta(hours=12), 14)
    doc = _edicion(DESPUES + timedelta(hours=1), _viejo(), corto, previa=_edicion(DESPUES - timedelta(minutes=30), _viejo(), corto))
    assert _cambios(doc) == [MIENTRAS.format("naranja", "sin avisos")] and doc["counts"]["sinPronostico"] == 2


@pytest.mark.parametrize("nivel, dice", [(3, "Cusco: estaba en rojo y no se pudo confirmar si el aviso sigue."),
                                         (2, "Cusco estaba en rojo, y no se pudo confirmar si sigue su aviso naranja.")])
def test_un_aviso_que_nadie_pudo_volver_a_leer_se_dice(nivel, dice):
    """Que no se pudo confirmar es más que «falta el siguiente»."""
    rio = _fila("rio", "news-senamhi-avisos", nivel, [CUSCO], FIN - timedelta(hours=12), 72)
    doc = _dos(_viejo(), rio, luego=[_viejo(), {**rio, "unread": True, "ended": True}])
    assert sorted(_cambios(doc)) == sorted([dice, TERMINO.format("lluvia")])
    assert doc["state"]["told"] == {MADRE_DE_DIOS: 3}  # de Cusco ya se dijo que no se sabe: no sigue «en rojo»


def test_un_aviso_que_nadie_pudo_volver_a_leer_no_se_dice_dos_veces():
    """Falta el de lluvia (rojo) desde antes, y ahora también la lectura del numerado, que era lo que quedaba."""
    doc = _edicion(DESPUES + timedelta(hours=1), _viejo(deps=[CUSCO]), {**NUMERADO, "unread": True, "ended": True}, previa=_dos(_viejo(deps=[CUSCO]), NUMERADO))
    assert _cambios(doc) == ["Cusco estaba en rojo, y no se pudo confirmar si sigue su aviso naranja."]


def test_lo_que_sube_por_otro_aviso_se_dice_aunque_a_la_vez_llegue_el_pronostico():
    """Sin ediciones entre la tarde y la medianoche: llegó el de lluvia sin Cusco, y el numerado pasó de amarillo a rojo."""
    fila = {**NUMERADO, "detail": {"zones": [
        {"from": NUMERADO["valid"]["from"], "until": "2026-12-29T04:59:59Z", "levels": {"1": [f"{CUSCO}0101"]}},
        {"from": "2026-12-29T05:00:00Z", "until": NUMERADO["valid"]["until"], "levels": {"3": [f"{CUSCO}0101"]}}]}}
    noche = _edicion(FIN + timedelta(hours=12.5), _viejo(), fila, _nuevo(2, [PIURA]), previa=_dos(_viejo(), fila))
    assert "Cusco pasó de amarillo a rojo por otro aviso." in _cambios(noche) and noche["alert"]


#: El boletín del COEN repite el pronóstico, con los niveles de sus zonas, y termina una hora después.
COEN = {**_fila("coen", "news-indeci-coen", 3, [MADRE_DE_DIOS], FIN - timedelta(hours=23)), "institution": "INDECI",
        "title": "Aviso de corto plazo ante lluvias intensas (boletín N° 360 del COEN)"}
TITULOS = {LLUVIA: COEN["title"], QUEBRADAS: "Aviso de corto plazo ante posible activación de quebradas (boletín N° 261 del COEN)"}
#: El del día siguiente, que llega sin los niveles de las zonas si no se tiene la capa del SENAMHI.
COEN_MANANA = {**COEN, **_fila("coen-2", "news-indeci-coen", 0, [CUSCO, MADRE_DE_DIOS], FIN + timedelta(hours=1)), "severity": None,
               "title": COEN["title"]}


@pytest.mark.parametrize("minutos", [1, 40, 59])
def test_de_12_a_1_el_nivel_lo_sostiene_el_boletin_del_coen_y_luego_tampoco_baja(minutos):
    """Así fue: hubo una edición a las 12:53, con los niveles del COEN, y la baja falsa salió en la de la 1:20."""
    filas = _viejo(deps=[MADRE_DE_DIOS]), COEN
    entre = _edicion(FIN + timedelta(minutes=minutos), *filas, previa=_edicion(ANTES, *filas))
    doc = _edicion(DESPUES, *filas, previa=entre)
    assert _cambios(entre) == [] and entre["counts"]["sinPronostico"] == 0
    assert _cambios(doc) == [TERMINO.format("lluvia")] and doc["counts"]["sinPronostico"] == 1


@pytest.mark.parametrize("lluvia_nueva", [_nuevo(2, [PIURA]), _nuevo(1, [MADRE_DE_DIOS])])
def test_los_dos_daban_rojo_y_solo_se_leyo_el_boletin_del_coen_de_uno(lluvia_nueva):
    """El 24 de diciembre el COEN no publicó el de quebradas. A las 12:53 el rojo parecía ser solo de la lluvia, y al llegar la nueva
    salía «baja de rojo a sin avisos», con el pronóstico de quebradas sin llegar."""
    filas = _viejo(deps=[MADRE_DE_DIOS]), _viejo(deps=[MADRE_DE_DIOS], source=QUEBRADAS), COEN
    entre = _edicion(FIN + timedelta(minutes=53), *filas, previa=_edicion(ANTES, *filas))
    doc = _edicion(DESPUES + timedelta(hours=1), *filas, lluvia_nueva, previa=entre)
    assert _cambios(entre) == [] and _cambios(doc) == [TERMINO.format("quebradas")]


def test_el_boletin_del_coen_que_llega_sin_niveles_ni_sube_ni_hace_olvidar_el_rojo():
    """Entraba como «sube a sin nivel», y al llegar el pronóstico con menos se decía «sube a naranja» en vez de «baja de rojo»."""
    antes = _dos(_viejo(), COEN)
    entre = _edicion(DESPUES + timedelta(hours=1), _viejo(), COEN, COEN_MANANA, previa=antes)
    doc = _edicion(DESPUES + timedelta(hours=2), _viejo(), COEN, COEN_MANANA, _nuevo(1, [CUSCO, MADRE_DE_DIOS]), previa=entre)
    assert _cambios(entre) == [] and not any("sube" in c["text"] for c in entre["changes"] + doc["changes"])
    assert _cambios(doc) == [f"Cusco baja de rojo a amarillo.{ERA_ROJO}", f"Madre de Dios baja de rojo a amarillo.{ERA_ROJO}"]


def test_si_la_capa_llega_sin_nivel_vale_el_que_le_da_el_boletin_del_coen():
    """El nivel puede venir solo en sus zonas, sin uno para el boletín entero: así salieron ocho en diciembre."""
    sin_nivel = {**_nuevo(0, [MADRE_DE_DIOS]), "severity": None}
    nuevo = {**_zonas({**COEN_MANANA, "geo": {"places": COEN["geo"]["places"]}}, 1, [MADRE_DE_DIOS]), "severity": None}
    doc = _edicion(FIN + timedelta(hours=3), COEN, sin_nivel, nuevo, previa=_edicion(ANTES, COEN))
    assert _cambios(doc) == ["Madre de Dios baja de rojo a amarillo." + ERA_ROJO.replace("12:00", "13:00")] and doc["lapsed"] == []


def test_el_boletin_del_coen_que_vuelve_a_dar_el_mismo_rojo_no_es_una_subida():
    """La capa llegó sin nivel, y el rojo de la página lo trae el boletín del COEN que la repite: es el que ya se sabía."""
    sin_nivel = {**_nuevo(0, [MADRE_DE_DIOS]), "severity": None}
    doc = _edicion(DESPUES + timedelta(hours=1), _viejo(deps=[MADRE_DE_DIOS]), sin_nivel, _zonas(COEN_MANANA, 3, [MADRE_DE_DIOS]),
                   previa=_dos(_viejo(deps=[MADRE_DE_DIOS])))
    assert doc["state"]["deps"][MADRE_DE_DIOS] == 3 and _cambios(doc) == []


def test_el_pronostico_vencido_de_la_capa_no_tapa_los_niveles_vigentes_del_coen():
    """La capa nueva llegó sin nivel y el feed todavía trae la anterior, en rojo. El COEN ya da los del día nuevo: es una baja, y el
    Boletín la callaba y decía que faltaba el pronóstico, mientras la página mostraba amarillo."""
    sin_nivel = {**_nuevo(0, [MADRE_DE_DIOS]), "severity": None}
    del_coen = {**_zonas({**COEN_MANANA, "geo": {"places": COEN["geo"]["places"]}}, 1, [MADRE_DE_DIOS]), "severity": None}
    viejo = _viejo(deps=[MADRE_DE_DIOS])
    doc = _edicion(FIN + timedelta(hours=3), viejo, sin_nivel, del_coen, previa=_edicion(ANTES, viejo))
    assert doc["state"]["deps"][MADRE_DE_DIOS] == 1 and doc["counts"]["sinPronostico"] == 0 and doc["lapsed"] == []
    assert _cambios(doc) == ["Madre de Dios baja de rojo a amarillo." + ERA_ROJO]


def test_un_boletin_del_coen_sin_hora_de_inicio_no_dice_que_bajo():
    """No se sabe si es el del día siguiente o el que ya se tenía: sigue faltando el pronóstico."""
    viejo, coen = _viejo(deps=[MADRE_DE_DIOS]), _fila("coen-3", "news-indeci-coen", 1, [MADRE_DE_DIOS], FIN + timedelta(hours=1))
    coen = {**coen, "title": COEN["title"], "valid": {"until": coen["valid"]["until"]}}
    doc = _edicion(FIN + timedelta(hours=3), viejo, coen, previa=_edicion(ANTES, viejo))
    assert [a["ranks"] for a in doc["lapsed"]] == [{MADRE_DE_DIOS: 3}] and not any("baja" in c for c in _cambios(doc))


def test_un_aviso_sin_nivel_que_llega_mientras_falta_no_sube_un_departamento_que_estaba_en_rojo():
    sin_nivel = {**NUMERADO, "severity": None}
    doc = _edicion(DESPUES + timedelta(hours=1), _viejo(), sin_nivel, previa=_dos(_viejo()))
    assert doc["state"]["deps"][CUSCO] == 0 and _cambios(doc) == [] and not any("sube" in c["text"] for c in doc["changes"])


def test_si_unos_bajan_a_las_12_y_otros_a_la_1_los_dos_reciben_la_linea():
    """El boletín del COEN solo sostiene a Madre de Dios: a la 1:00 bajaba sin que nada lo dijera, y la página decía «sin cambios»."""
    entre = _edicion(FIN + timedelta(minutes=30), _viejo(), COEN, previa=_edicion(ANTES, _viejo(), COEN))
    doc = _edicion(DESPUES, _viejo(), COEN, previa=entre)
    assert [c["deps"] for d in (entre, doc) for c in d["changes"]] == [[CUSCO], [MADRE_DE_DIOS]] and doc["edition"] == entre["edition"] + 1


def test_el_nivel_que_daba_es_el_de_la_capa_y_no_el_mas_alto_del_boletin_del_coen():
    """El del COEN nombra a todos sus departamentos con un solo nivel, el más alto."""
    coen = {**COEN, **_fila("coen", "news-indeci-coen", 3, [CUSCO, MADRE_DE_DIOS], FIN - timedelta(hours=23)), "title": COEN["title"]}
    doc = _dos(_viejo(deps=[MADRE_DE_DIOS]), _viejo(1, [CUSCO]), coen, NUMERADO)
    assert doc["counts"]["sinPronostico"] == 1 and "Cusco baja de rojo a naranja." in _cambios(doc)


def test_el_fin_del_boletin_del_coen_si_es_una_baja_si_el_pronostico_siguiente_ya_llego():
    """El nuevo salió a las 12:40, y hasta la 1:00 la página seguía en rojo por el boletín del COEN que repite el anterior."""
    coen = {**COEN, "title": "Aviso de corto plazo ante posible activación de quebradas (boletín N° 261 del COEN)"}
    filas = _viejo(deps=[MADRE_DE_DIOS], source=QUEBRADAS), coen, _nuevo(1, [PIURA], QUEBRADAS)
    entre = _edicion(FIN + timedelta(minutes=40), *filas, previa=_edicion(ANTES, *filas[:2]))
    assert _cambios(entre) == [] and _cambios(_edicion(DESPUES, *filas, previa=entre)) == ["Madre de Dios baja de rojo a sin avisos." + ERA_ROJO]


def test_el_boletin_del_coen_del_dia_nuevo_no_es_el_pronostico_siguiente():
    """El COEN avisa que hay otro, pero los niveles por zona solo están en la capa del SENAMHI."""
    nuevo = {**COEN, **_fila("coen-2", "news-indeci-coen", 0, [], FIN + timedelta(hours=1)), "title": COEN["title"]}
    doc = _dos(_viejo(), COEN, luego=[_viejo(), COEN, nuevo])
    assert _cambios(doc) == [TERMINO.format("lluvia")]


@pytest.mark.parametrize("horas", [25.1, 30])
@pytest.mark.parametrize("filas", [(), (COEN,), (COEN, COEN_MANANA)])
def test_si_no_llega_ninguno_deja_de_faltar_y_no_se_inventa_una_baja(horas, filas):
    """Se espera 25 horas, y no 24, por el boletín del COEN: el del día siguiente termina una hora después de cuando terminaría el
    pronóstico que falta, y en esa hora volvían todas las bajas falsas."""
    doc = _dos(*filas, _viejo(), NUMERADO)
    primera, faltan = doc["edition"], []
    for h in (4, 23.9, 24.4, horas):
        doc = _edicion(FIN + timedelta(hours=h), *filas, _viejo(), NUMERADO, previa=doc)
        faltan.append(doc["counts"]["sinPronostico"] > 0)
    assert faltan == [True, True, True, False]
    despues = _edicion(FIN + timedelta(hours=horas + 1), *filas, _viejo(), NUMERADO, NUMERADO_PIURA, previa=doc)
    assert not [c for x in despues["recent"] if x["edition"] > primera for c in x["changes"] if c.get("dep")] and not despues["state"]["told"]


def test_si_no_hubo_ediciones_en_mas_de_un_dia_tampoco_se_inventa_una_baja():
    """El 8 de diciembre no hubo corridas en 40 horas. El de ese día terminó y el siguiente no se ha leído, o no se leyó nunca."""
    antes, ayer = _edicion(ANTES, _viejo()), _nuevo(3, [CUSCO])
    solo_viejo = _edicion(FIN + timedelta(hours=26), _viejo(), previa=antes)
    con_otro = _edicion(FIN + timedelta(hours=25.5), _viejo(), ayer, previa=antes)
    assert _cambios(solo_viejo) == [TERMINO.format("lluvia")]
    assert not any("Cusco baja" in x for x in _cambios(con_otro)) and con_otro["counts"]["sinPronostico"] == 1


def test_si_solo_se_leyo_el_boletin_del_coen_su_fin_tampoco_es_una_baja():
    """Sin la capa del SENAMHI, el nivel lo da el boletín que la repite, y termina a la 1:00."""
    doc = _dos(COEN)
    assert _cambios(doc) == [TERMINO.format("lluvia").replace("12:00", "13:00")] and _espera(doc) == {MADRE_DE_DIOS: 3}
    luego = _edicion(DESPUES + timedelta(hours=1), COEN, _nuevo(3, [PIURA]), previa=doc)
    assert _cambios(luego) == ["Madre de Dios baja de rojo a sin avisos." + ERA_ROJO.replace("12:00", "13:00")]


# --- Lo que encontró la revisión del 28 de diciembre --------------------------------------------------------------------------


def _serie(*pasos: tuple) -> list[dict]:
    """Las ediciones de una lista de (horas desde las 12:00, avisos que se leen)."""
    docs: list[dict] = []
    for horas, filas in pasos:
        docs.append(_edicion(FIN + timedelta(hours=horas), *filas, previa=docs[-1] if docs else None))
    return docs


@pytest.mark.parametrize("nuevas, dice", [(_nuevo(2, [CUSCO], QUEBRADAS), ["Cusco pasó de sin avisos a naranja por otro aviso."]),
                                          (_nuevo(2, [PIURA], QUEBRADAS), [])])
def test_el_rojo_que_el_coen_sostiene_hasta_la_1_no_se_olvida_si_el_nuevo_ya_llego(nuevas, dice):
    """La lluvia nueva salió a las 12:40, sin Cusco; hasta la 1:00 la página seguía en rojo, y después nadie decía que bajó."""
    coen = _zonas({**COEN, "geo": {"places": [{"code": CUSCO, "level": "departamento", "confidence": 0.9}]}}, 3, [CUSCO])
    viejos = _viejo(3, [CUSCO]), _viejo(2, [CUSCO], QUEBRADAS), coen
    docs = _serie((-.25, viejos), (.7, (*viejos, _nuevo(1, [PIURA]))), (1.3, (*viejos, _nuevo(1, [PIURA]))), (3, (*viejos, _nuevo(1, [PIURA]), nuevas)))
    assert _cambios(docs[1]) == [] and _cambios(docs[2]) == ["Cusco baja de rojo a sin avisos." + FALTABA.format("quebradas", "naranja")]
    assert docs[3]["state"]["deps"][CUSCO] == (2 if dice else -1) and not any("Cusco baja" in x for x in _cambios(docs[3]))


def test_la_fecha_es_del_pronostico_y_no_del_departamento():
    """«Hasta las 12:00, estaba en amarillo», de un departamento que hasta esa hora estaba en rojo."""
    viejos = _viejo(3, [CUSCO]), _viejo(1, [CUSCO], QUEBRADAS)
    docs = _serie((-.25, viejos), (1.3, viejos), (3, (*viejos, _nuevo(1, [PIURA]))), (5, (*viejos, _nuevo(1, [PIURA]), _nuevo(1, [PIURA], QUEBRADAS))))
    assert _cambios(docs[2]) == ["Cusco baja de rojo a sin avisos." + FALTABA.format("quebradas", "amarillo")]
    assert not any("Cusco" in x for x in _cambios(docs[3]))  # ya estaba dicho


def test_si_la_pagina_sube_mientras_falta_el_otro_se_avisa_aunque_antes_diera_mas():
    """Falta quebradas (rojo). La lluvia nueva daba amarillo, y el SENAMHI la corrige a naranja: la edición decía «sin cambios»."""
    vieja, naranja = _viejo(3, [CUSCO], QUEBRADAS), _nuevo(2, [PIURA])
    antes, luego = _zonas(naranja, 2, [PIURA]), _zonas(naranja, 2, [PIURA, CUSCO])
    amarillo = {**_nuevo(1, [CUSCO]), "id": "amarillo"}
    docs = _serie((-.25, [vieja]), (2, [vieja, antes, amarillo]), (3, [vieja, luego, amarillo]))
    assert _cambios(docs[2]) == ["Cusco pasó de amarillo a naranja mientras faltaba el nuevo pronóstico de quebradas."] and docs[2]["alert"]


def test_con_un_rojo_anunciado_para_manana_tambien_se_dice_que_falta_el_de_hoy():
    anunciado = _fila("anunciado", "news-senamhi-avisos", 3, [CUSCO], FIN + timedelta(hours=12))
    doc = _dos(_viejo(3, [CUSCO]), anunciado)
    assert [(s["rank"], s["now"]) for s in doc["segments"] if s["code"] == CUSCO] == [(3, False)]
    assert _cambios(doc) == [TERMINO.format("lluvia")] and doc["counts"]["sinPronostico"] == 1


def test_un_pronostico_nuevo_que_nombra_a_un_departamento_sin_nivel_no_dice_que_bajo():
    sin_nivel = {**_nuevo(0, [CUSCO, PIURA]), "id": "sin-nivel", "severity": None}
    viejo = _viejo(3, [CUSCO, MADRE_DE_DIOS])
    doc = _serie((-.25, [viejo]), (1.3, [viejo]), (3, [viejo, _nuevo(2, [PIURA]), sin_nivel]))[-1]
    assert _cambios(doc) == [f"Madre de Dios baja de rojo a sin avisos.{ERA_ROJO}"] and _espera(doc) == {CUSCO: 3}


@pytest.mark.parametrize("nivel, dice", [(1, ["Cusco baja de rojo a sin avisos."]), (3, [])])
def test_la_linea_de_un_aviso_cancelado_solo_cuenta_la_baja_que_pudo_causar(nivel, dice):
    """«Cancelado: Aviso N° 540 (Cusco baja a sin avisos)», y el 540 era amarillo: el rojo era de otro aviso, que terminó a la vez."""
    numerado = {**_fila("num", "news-senamhi-avisos", nivel, [CUSCO], FIN - timedelta(hours=12), 72), "aviso": {"num": 540, "year": 2026}}
    corto = _fila("corto", "news-senamhi-avisos", 3, [CUSCO], FIN - timedelta(hours=12), 12)
    doc = _dos(numerado, corto, luego=[{**numerado, "aviso": {**numerado["aviso"], "cancelled": True}}, corto])
    assert _cambios(doc) == dice and [("Cusco baja" in c["text"]) for c in doc["changes"] if c["rule"] == "aviso-cancelado"] == [nivel == 3]


def test_el_nivel_que_vuelve_con_el_nuevo_sin_una_linea_de_aviso_se_dice_sin_alarma():
    """El aviso ya se conocía, y el SENAMHI le agregó un departamento: la página volvía a naranja y nada lo decía."""
    viejo = _viejo(2, [CUSCO])
    antes, luego = _zonas(_nuevo(2, [PIURA]), 2, [PIURA]), _zonas(_nuevo(2, [PIURA, CUSCO]), 2, [PIURA, CUSCO])
    mudo = {**_nuevo(0, [CUSCO]), "id": "mudo", "severity": None}
    docs = _serie((-.25, [viejo]), (2, [viejo, antes, mudo]), (3, [viejo, luego]))
    assert _cambios(docs[1]) == [TERMINO.format("lluvia")]
    assert _cambios(docs[2]) == ["Cusco pasó de sin nivel a naranja con el nuevo pronóstico de 24 horas."] and not docs[2]["alert"]


def test_un_departamento_que_el_nuevo_nombra_con_un_nivel_y_sin_otro_todavia_no_bajo():
    """Lo que no se leyó puede ser más que lo que sí."""
    sin_nivel = {**_nuevo(0, [CUSCO]), "id": "sin-nivel", "severity": None}
    doc = _serie((-.25, [_viejo(3, [CUSCO])]), (3, [_viejo(3, [CUSCO]), _nuevo(1, [CUSCO]), sin_nivel]))[-1]
    assert not any("Cusco baja" in x for x in _cambios(doc)) and _espera(doc) == {CUSCO: 3}


def test_un_aviso_sin_nivel_del_pronostico_anterior_no_tapa_la_baja():
    mudo = {**_viejo(0, [CUSCO]), "id": "mudo", "severity": None}
    doc = _serie((-.25, [_viejo(3, [CUSCO]), mudo]), (3, [_viejo(3, [CUSCO]), mudo, _nuevo(1, [PIURA])]))[-1]
    assert _cambios(doc)[-1] == "Cusco baja de rojo a sin avisos." + ERA_ROJO


def test_la_baja_dice_el_pronostico_que_faltaba_y_no_solo_la_del_aviso_cancelado():
    """El numerado rojo se canceló, y falta quebradas (naranja): dentro de la línea del cancelado parecía que no quedaba nada."""
    rojo = {**_fila("num", "news-senamhi-avisos", 3, [CUSCO], FIN - timedelta(hours=12), 72), "aviso": {"num": 540, "year": 2026}}
    quebradas = _viejo(2, [CUSCO], QUEBRADAS)
    doc = _dos(rojo, quebradas, luego=[{**rojo, "aviso": {**rojo["aviso"], "cancelled": True}}, quebradas])
    assert _cambios(doc) == ["Cusco baja de rojo a sin avisos." + FALTABA.format("quebradas", "naranja")]


def test_una_baja_no_se_cuenta_dentro_de_un_aviso_nuevo_ni_una_subida_dentro_de_uno_cancelado():
    sube, baja = ({"rule": f"departamento-{r}", "dep": CUSCO, "deps": [CUSCO], "from": a, "rank": b, "tier": "resumen", "text": r}
                  for r, a, b in (("sube", 1, 2), ("baja", 3, 2)))
    nuevo, cancelado = {"rule": "aviso-nuevo", "deps": [CUSCO], "rank": 2, "text": "Nuevo."}, {"rule": "aviso-cancelado", "deps": [CUSCO], "oldRank": 3, "text": "Cancelado."}
    assert B.fold_departments([baja, nuevo]) == [baja, nuevo] and B.fold_departments([sube, cancelado]) == [sube, cancelado]


@pytest.mark.parametrize("quebradas, lluvia, dice", [((2, 24), (2, 0), "lun 28 dic, 12:00, el pronóstico de lluvia le daba naranja"),
                                                     ((2, 0), (2, 24), "lun 28 dic, 12:00, el pronóstico de quebradas le daba naranja"),
                                                     ((2, 24), (1, 0), "dom 27 dic, 12:00, el pronóstico de quebradas le daba naranja"),
                                                     ((2, 0), (2, 0), "lun 28 dic, 12:00, el pronóstico de lluvia y quebradas le daba naranja")])
def test_de_los_que_faltan_se_nombra_el_que_daba_mas_y_si_no_el_ultimo(quebradas, lluvia, dice):
    """``quebradas`` y ``lluvia``: (nivel, cuántas horas antes de las 12:00 del lunes terminó)."""
    filas = [_fila(f"{capa}", capa, nivel, [CUSCO], FIN - timedelta(hours=24 + antes)) for capa, (nivel, antes) in ((QUEBRADAS, quebradas), (LLUVIA, lluvia))]
    corto = _fila("corto", "news-senamhi-avisos", 3, [CUSCO], FIN - timedelta(hours=12), 12)
    doc = _edicion(FIN + timedelta(minutes=30), *filas, corto, previa=_edicion(ANTES, *filas, corto))
    assert _cambios(doc) == [f"Cusco baja de rojo a sin avisos. Hasta {dice}, y el siguiente aún no había llegado."]


def test_si_ya_habia_terminado_en_la_primera_edicion_la_baja_dice_lo_que_daba():
    """La primera edición no lo vio en la página: dice amarillo, por otro aviso, y el pronóstico que terminó daba rojo."""
    corto = _fila("corto", "news-senamhi-avisos", 1, [CUSCO], FIN - timedelta(hours=12), 14)
    doc = _serie((1.3, [_viejo(3, [CUSCO]), corto]), (3, [_viejo(3, [CUSCO]), corto, _nuevo(1, [PIURA])]))[-1]
    assert _cambios(doc)[-1] == "Cusco baja de amarillo a sin avisos." + ERA_ROJO


def test_un_rojo_anunciado_no_tapa_que_termino_el_de_hoy():
    """«Cusco llega a rojo desde mar 29 dic»: quien solo recibe eso no sabe que el naranja de hoy terminó."""
    anunciado = _fila("anunciado", "news-senamhi-avisos", 3, [CUSCO], FIN + timedelta(hours=12))
    doc = _dos(_viejo(2, [CUSCO]), luego=[_viejo(2, [CUSCO]), anunciado])
    assert [c["deps"] for c in doc["changes"] if c["rule"] == "pronostico-termina"] == [[CUSCO]] and "told" not in doc["segments"][0]


def test_el_de_hoy_se_dice_aunque_ya_faltara_el_de_ayer():
    """Un día sin ediciones: esperaba el del domingo, y ahora terminó también el del lunes."""
    ayer, hoy = _fila("de-ayer", LLUVIA, 3, [CUSCO], FIN - timedelta(hours=48)), _viejo(3, [CUSCO])
    docs = _serie((-25, [ayer]), (-23, [ayer]), (1.3, [hoy]))
    assert [_cambios(d) for d in docs[1:]] == [[TERMINO.format("lluvia").replace("lun 28", "dom 27")], [TERMINO.format("lluvia")]]


def test_el_ultimo_nivel_dicho_sigue_a_la_pagina_si_sube_mas():
    filas = _viejo(2, [CUSCO]), _fila("rojo", "news-senamhi-avisos", 3, [CUSCO], FIN + timedelta(hours=2))
    docs = _serie((-.25, filas[:1]), (1.3, filas[:1]), (3, filas))
    assert docs[1]["state"]["told"] == {CUSCO: 2} and docs[2]["state"]["told"] == {} and not any("told" in s for s in docs[2]["segments"])


def test_una_subida_a_amarillo_mientras_falta_no_es_una_alarma():
    """El aviso nuevo es rojo en Piura y amarillo en Cusco: su línea va al momento, y la de Cusco, en el resumen."""
    fila = _zonas(_fila("num", "news-senamhi-avisos", 3, [PIURA, CUSCO], FIN), 3, [PIURA])
    fila["detail"]["zones"][0]["levels"]["1"] = [f"{CUSCO}0101"]
    doc = _edicion(DESPUES + timedelta(hours=1), _viejo(deps=[CUSCO]), fila, previa=_dos(_viejo(deps=[CUSCO])))
    assert _cambios(doc) == [MIENTRAS.format("sin avisos", "amarillo")]
    assert [c["tier"] for c in doc["changes"] if c["rule"] == "pronostico-falta"] == ["resumen"]


def _numero(num: int, rank: int, niveles: dict[str, list[str]], desde: float, horas: int = 24) -> dict:
    """Un aviso numerado por zonas; ``desde``: horas desde las 12:00."""
    fila = _fila(f"num-{num}", "news-senamhi-avisos", rank, [d for ds in niveles.values() for d in ds], FIN + timedelta(hours=desde), horas)
    zona = {**fila["valid"], "levels": {r: [f"{d}0101" for d in ds] for r, ds in niveles.items()}}
    return {**fila, "aviso": {"num": num, "year": 2026}, "detail": {"zones": [zona]}}


@pytest.mark.parametrize("otro", [_numero(543, 3, {"3": [PIURA], "1": [CUSCO]}, 12), _numero(543, 3, {"3": [CUSCO]}, 36)])
def test_un_aviso_que_da_menos_alli_o_que_no_empieza_no_calla_la_subida_a_rojo(otro):
    fila = {**AMARILLO_Y_ROJO}
    doc = _serie((-.25, [_viejo(deps=[CUSCO]), fila]), (1.3, [_viejo(deps=[CUSCO]), fila]), (12.5, [_viejo(deps=[CUSCO]), fila, otro]))[-1]
    assert MIENTRAS.format("amarillo", "rojo") in _cambios(doc) and doc["alert"]
    assert not any("_ranks" in c for c in doc["changes"])


def test_lo_que_vuelve_a_naranja_por_un_aviso_ya_conocido_sale_al_momento():
    """El 540 agrega Cusco cuando llega la lluvia nueva sin Cusco: no hay línea de un aviso, y es una subida de verdad."""
    antes, despues = (_numero(540, 2, {"2": deps}, -12, 72) for deps in ([PIURA], [PIURA, CUSCO]))
    docs = _serie((-.25, [_viejo(2, [CUSCO]), antes]), (1.3, [_viejo(2, [CUSCO]), antes]), (3, [_viejo(2, [CUSCO]), despues, _nuevo(2, [PIURA])]))
    assert _cambios(docs[2]) == ["Cusco pasó de sin avisos a naranja por otro aviso."]
    assert [c["tier"] for c in docs[2]["changes"] if c["rule"] == "pronostico-falta"] == ["inmediata"]


def test_un_aviso_cancelado_que_daba_menos_alli_no_calla_la_baja():
    rojo, corto = _numero(540, 3, {"3": [PIURA], "1": [CUSCO]}, -12, 72), _fila("corto", "news-senamhi-avisos", 2, [CUSCO], FIN - timedelta(hours=12), 14)
    falta = _viejo(deps=[CUSCO])
    doc = _serie((-.25, [falta, rojo, corto]), (1.3, [falta, rojo, corto]), (3, [falta, {**rojo, "aviso": {**rojo["aviso"], "cancelled": True}}, corto]))[-1]
    assert MIENTRAS.format("naranja", "sin avisos") in _cambios(doc)


@pytest.mark.parametrize("horas", [24.3, 25.3, 27])
def test_un_pronostico_que_nombro_sin_nivel_y_termina_al_dia_siguiente_no_es_una_baja(horas):
    """Nadie leyó qué daba a Cusco: decía «Cusco baja de rojo a sin avisos» dos horas antes de volver a rojo."""
    medio = [_nuevo(3, [PIURA]), {**_nuevo(0, [CUSCO]), "id": "sin-nivel", "severity": None}]
    manana = _fila("manana", LLUVIA, 1, [CUSCO], FIN + timedelta(hours=24))
    docs = _serie((-.25, [_viejo(3, [CUSCO])]), (3, [_viejo(3, [CUSCO]), *medio]), (18, [_viejo(3, [CUSCO]), *medio]), (horas, medio), (horas + 2, [*medio, manana]))
    assert not any("Cusco baja" in x for x in _cambios(docs[3])) and docs[3]["state"]["told"][CUSCO] == 3
    assert any(x.startswith("Cusco baja de rojo a amarillo.") for x in _cambios(docs[4]))


def test_al_dejar_de_esperar_uno_que_no_se_pudo_leer_no_se_inventa_una_baja():
    medio = [_nuevo(3, [PIURA]), {**_nuevo(0, [CUSCO]), "id": "sin-nivel", "severity": None}]
    docs = _serie((-.25, [_viejo(3, [CUSCO])]), (3, [_viejo(3, [CUSCO]), *medio]), (27, medio), (49.5, medio))
    assert docs[2]["state"]["told"][CUSCO] == 3 and docs[3]["edition"] == docs[2]["edition"] and docs[3]["state"]["told"] == {}


def test_al_dejar_de_esperar_uno_queda_dicho_lo_que_daba_el_otro():
    """Quebradas (rojo) no volvió a salir; la lluvia (naranja) terminó hace una hora y llega con amarillo."""
    quebradas, lluvia = _viejo(3, [CUSCO], QUEBRADAS), _nuevo(2, [CUSCO])
    manana = _fila("manana", LLUVIA, 1, [CUSCO], FIN + timedelta(hours=24))
    docs = _serie((-.25, [quebradas, _viejo(2, [CUSCO])]), (3, [quebradas, lluvia]), (25.3, [lluvia]), (27, [lluvia, manana]))
    assert docs[2]["state"]["told"] == {CUSCO: 2} and _cambios(docs[3])[-1].startswith("Cusco baja de naranja a amarillo. Hasta mar 29 dic, 12:00")


def test_al_terminar_el_aviso_que_lo_tapaba_no_se_repite_que_termino_el_pronostico():
    rojo = _fila("rojo", "news-senamhi-avisos", 3, [CUSCO], FIN + timedelta(hours=4), 14)
    docs = _serie((-.25, [_viejo(3, [CUSCO])]), (1.3, [_viejo(3, [CUSCO])]), (4.5, [_viejo(3, [CUSCO]), rojo]), (18.5, [_viejo(3, [CUSCO]), rojo]))
    assert _cambios(docs[3]) == [MIENTRAS.format("rojo", "sin avisos")]


def test_una_baja_con_un_aviso_para_otro_dia_no_dice_que_hoy_rige():
    otro_dia = _fila("miercoles", "news-senamhi-avisos", 2, [CUSCO], FIN + timedelta(hours=36))
    doc = _serie((-.25, [_viejo(3, [CUSCO]), otro_dia]), (1.3, [_viejo(3, [CUSCO]), otro_dia]), (3, [_viejo(3, [CUSCO]), otro_dia, _nuevo(1, [PIURA])]))[-1]
    assert "Cusco: sin avisos hoy y naranja desde mié 30 dic, 00:00." + ERA_ROJO in _cambios(doc)


def test_dentro_de_un_aviso_cancelado_tampoco_se_dice_que_hoy_rige_el_de_otro_dia():
    rojo, otro_dia = _numero(540, 3, {"3": [CUSCO]}, -12, 72), _fila("miercoles", "news-senamhi-avisos", 2, [CUSCO], FIN + timedelta(hours=36))
    (c,) = [c for c in _dos(rojo, otro_dia, luego=[{**rojo, "aviso": {**rojo["aviso"], "cancelled": True}}, otro_dia])["changes"]]
    assert c["text"].endswith("(Cusco: sin avisos hoy y naranja desde mié 30 dic, 00:00).")


def test_un_aviso_nuevo_para_otro_dia_dice_en_su_linea_a_quien_lleva_a_rojo():
    (c,) = _dos(luego=[_numero(543, 3, {"3": [CUSCO]}, 36)])["changes"]
    assert c["rule"] == "aviso-nuevo" and c["folded"] == [CUSCO]


def test_si_no_hubo_ediciones_en_un_dia_la_fecha_es_la_del_ultimo_que_dio_ese_nivel():
    manana = _fila("manana", LLUVIA, 1, [CUSCO], FIN + timedelta(hours=24))
    doc = _serie((-.25, [_viejo(3, [CUSCO])]), (27, [_nuevo(3, [CUSCO]), manana]))[-1]
    assert _cambios(doc) == ["Cusco baja de rojo a amarillo." + ERA_ROJO.replace("lun 28", "mar 29")]


def test_la_linea_dice_de_que_edicion_es():
    """El correo que junta varias no las pone en orden: «de amarillo a naranja» salía antes que «de naranja a amarillo»."""
    corto = _fila("corto", "news-senamhi-avisos", 2, [CUSCO], FIN - timedelta(hours=12), 14)
    doc = _serie((-.25, [_viejo(3, [CUSCO]), corto]), (1.3, [_viejo(3, [CUSCO]), corto]), (3, [_viejo(3, [CUSCO]), corto]))[-1]
    assert doc["changes"][-1]["text"].endswith("lluvia (edición de lun 28 dic, 15:00).")


def test_un_pronostico_menor_que_termina_a_la_vez_no_explica_la_baja():
    """Falta la lluvia (rojo). A la 1:00 terminan un aviso naranja y el boletín del COEN que repite quebradas (amarillo)."""
    quebradas = {**COEN, "id": "q", "title": TITULOS[QUEBRADAS], "severity": {"rank": 1, "label": "Nivel 2"}, "geo": {"places": NUMERADO["geo"]["places"]}}
    filas = [_viejo(3, [CUSCO]), quebradas, _fila("corto", "news-senamhi-avisos", 2, [CUSCO], FIN - timedelta(hours=12), 13)]
    doc = _serie((-.25, filas), (.5, filas), (1.3, filas))[-1]
    assert any(x.startswith("Cusco pasó de naranja a sin avisos mientras") for x in _cambios(doc))


def test_varios_que_cambian_igual_mientras_falta_van_en_una_linea():
    corto = _fila("corto", "news-senamhi-avisos", 2, [CUSCO, MADRE_DE_DIOS], FIN - timedelta(hours=12), 24)
    doc = _edicion(FIN + timedelta(hours=13), _viejo(), corto, previa=_dos(_viejo(), corto))
    assert _cambios(doc) == ["Cusco y Madre de Dios pasaron de naranja a sin avisos mientras faltaba el nuevo pronóstico de lluvia."]
    assert [(c["deps"], "dep" in c) for c in doc["changes"]] == [([CUSCO, MADRE_DE_DIOS], False)]  # sin `dep`: el correo la copia tal cual


def test_no_se_repite_lo_que_ya_dice_la_linea_de_un_aviso():
    doc = _edicion(DESPUES + timedelta(hours=1), _viejo(), NUMERADO, previa=_dos(_viejo()))
    assert [c["rule"] for c in doc["changes"]] == ["aviso-nuevo"] and doc["state"]["deps"][CUSCO] == 2


def test_la_fila_del_departamento_dice_el_ultimo_nivel_dicho_solo_mientras_falta():
    """El correo que junta varias ediciones parte de ahí: sin él, una subida a rojo de esa mañana salía como una baja."""
    dichos = lambda doc: {s["code"]: s["told"] for s in doc["segments"] if "told" in s}  # noqa: E731
    espera = _dos(_viejo(), NUMERADO)
    assert dichos(espera) == espera["state"]["told"] == {CUSCO: 3, MADRE_DE_DIOS: 3}
    llega = _edicion(DESPUES + timedelta(hours=2), _viejo(), NUMERADO, _nuevo(3, [CUSCO]), previa=espera)
    assert dichos(_edicion(ANTES, _viejo())) == dichos(llega) == llega["state"]["told"] == {}


def test_la_imagen_que_se_comparte_suelta_dice_que_falta():
    doc = _dos(_viejo(), NUMERADO)
    assert boletin_img.missing_line(doc["counts"]) == "FALTA EL NUEVO PRONOSTICO DE 24 H: EL ANTERIOR DABA MAS EN 2"
    assert boletin_img.share_png(doc) != boletin_img.share_png({**doc, "counts": {**doc["counts"], "sinPronostico": 0}})
    assert boletin_img.missing_line(_edicion(ANTES, _viejo())["counts"]) == ""
    assert boletin_img.Canvas(1, 1, "#ffffff").text_width(boletin_img.missing_line({"sinPronostico": 25}), 2) <= 740  # lo ancho de esa columna


@pytest.mark.parametrize("semilla", range(40))
def test_cada_linea_parte_de_donde_quedo_la_anterior_y_la_pagina_no_cambia_sin_decirlo(semilla):
    """Cuatro días de ediciones armadas al azar, contadas solo con lo que se publicó: quien lee una línea detrás de otra nunca pierde el
    hilo, no lee «baja» mientras falta un pronóstico que daba lo mismo o más, y no ve un color nuevo sin una línea."""
    doc, dicho = None, {}
    for t, filas in _mundo(random.Random(semilla)):
        antes, doc = doc, _edicion(t, *filas, previa=doc)
        dicho = dicho or dict(doc["state"]["deps"])
        for d in dicho:
            dicho[d] = _lee(d, dicho[d], doc, antes or doc)


def _lee(d: str, dicho: int, doc: dict, antes: dict) -> int:
    """El último nivel dicho de un departamento, después de leer lo nuevo de una edición."""
    era, ahora, falta, suyas = antes["state"]["deps"][d], doc["state"]["deps"][d], _falta(d, doc), _nuevas(d, doc, antes)
    assert suyas or ahora == era, doc["cutoff"]
    queda = ahora if _da_su_nivel(d, suyas, dicho, ahora, falta) else dicho
    assert queda == ahora or falta >= queda > ahora, doc["cutoff"]
    return queda


def _da_su_nivel(d: str, suyas: list[dict], dicho: int, ahora: int, falta: int) -> bool:
    """Si alguna de las líneas da el nivel del departamento. La suya parte de lo que se había dicho, y no dice «baja» si falta el
    pronóstico que daba lo mismo o más."""
    propias = [c for c in suyas if "dep" in c]
    assert all((c["from"], c["rank"]) == (dicho, ahora) for c in propias), suyas
    assert not propias or not ahora < dicho <= falta, suyas
    return bool(propias) or any(d in c.get("folded", []) for c in suyas)


def _nuevas(d: str, doc: dict, antes: dict) -> list[dict]:
    return [c for c in doc["changes"] if d in c.get("deps", [])] if doc["edition"] > antes["edition"] else []


def _falta(d: str, doc: dict) -> int:
    return max((a["ranks"].get(d, -1) for a in doc["lapsed"]), default=-1)


def _mundo(azar: random.Random) -> list[tuple[datetime, list[dict]]]:
    """[(hora de la edición, avisos que se leen)]: pronósticos que salen tarde o temprano y con otros niveles cada día, los boletines del
    COEN que los repiten y tres avisos numerados que empiezan, terminan o se cancelan."""
    salen = [x for dia, capa in itertools.product(range(4), DAILY) for x in _de_un_dia(azar, capa, dia)] + [x for n in range(3) for x in _numerado(azar, n)]
    t, out = FIN - timedelta(hours=3), []
    while t < FIN + timedelta(days=3):
        leidos = {x["id"]: x for sale, x in sorted(salen, key=lambda y: y[0]) if sale <= t < B._dt(x["valid"]["until"]) + timedelta(hours=26)}
        out.append((t, list(leidos.values())))
        t += timedelta(hours=azar.choice([.4, .7, 1, 2, 5, 11]))
    return out


def _de_un_dia(azar: random.Random, capa: str, dia: int) -> list[tuple[datetime, dict]]:
    """Una fila por nivel, como la capa, y a veces el boletín del COEN. Una capa sin ningún aviso no se distingue de una que falta (T203)."""
    desde, por_nivel = FIN + timedelta(days=dia - 1), {PIURA: azar.choice([1, 2, 3])}
    por_nivel.update({d: azar.choice([0, 0, 1, 2, 3]) for d in (CUSCO, JUNIN, MADRE_DE_DIOS)})
    niveles = {r: [d for d, x in por_nivel.items() if x == r] for r in (1, 2, 3) if r in por_nivel.values()}
    coen = {**COEN, **_fila(f"coen-{capa}-{dia}", "news-indeci-coen", 3, list(por_nivel), desde + timedelta(hours=1)), "title": TITULOS[capa]}
    coen["detail"] = {"zones": [{**coen["valid"], "levels": {str(r): [f"{d}0101" for d in deps] for r, deps in niveles.items()}}]}
    sale = desde + timedelta(hours=azar.choice([-1, .6, 1.5, 3, 3, 8]))
    return [(sale, _fila(f"{capa}-{dia}-{r}", capa, r, deps, desde)) for r, deps in niveles.items()] + [(sale, coen)] * azar.choice([0, 1])


def _numerado(azar: random.Random, n: int) -> list[tuple[datetime, dict]]:
    desde, deps = FIN + timedelta(hours=azar.choice([-24, -5, 7, 12, 31])), azar.sample([CUSCO, JUNIN, MADRE_DE_DIOS, PIURA], 2)
    fila = _fila(f"num-{n}", "news-senamhi-avisos", azar.choice([1, 2, 3]), deps, desde, azar.choice([12, 30, 48]))
    return [(desde - timedelta(hours=10), {**fila, "aviso": {"num": n, "year": 2026}}),
            (desde + timedelta(hours=azar.choice([6, 20, 99])), {**fila, "aviso": {"num": n, "year": 2026, "cancelled": True}})]


# --- La edición de antes y las piezas -----------------------------------------------------------------------------------------


def test_la_edicion_de_la_manana_ya_lo_dice_cuando_el_pronostico_termine():
    """El sitio pasa solo de un momento al siguiente: a las 12:01 no hay una edición nueva, y el nivel ya bajó."""
    doc = _edicion(ANTES, _viejo(), NUMERADO)
    luego = next(m for m in doc["moments"] if m["at"] > FIN.isoformat())
    # Madre de Dios se quedó sin ningún aviso: lo cuenta la frase de los vencidos.
    assert doc["counts"]["sinPronostico"] == 0 and (luego["counts"]["sinPronostico"], luego["counts"]["vencidos"]) == (1, 1)
    assert f"{FALTA} (lluvia): el anterior daba más nivel en 1 departamento." in luego["summary"] and FALTA in luego["whatsapp"]


def test_cuando_vence_tambien_el_ultimo_aviso_se_dice_solo_que_vencio():
    corto = _fila("corto", "news-senamhi-avisos", 1, [CUSCO], FIN - timedelta(hours=12), 14)  # termina dos horas después
    momentos = _edicion(ANTES, _viejo(deps=[CUSCO]), corto)["moments"]
    assert [(m["counts"]["sinPronostico"], m["counts"]["vencidos"]) for m in momentos if m["at"] > FIN.isoformat()][:2] == [(1, 0), (0, 1)]


@pytest.mark.parametrize("roto", [
    {"daily": None}, {"daily": []}, {"daily": {}, "told": None}, {"daily": {LLUVIA: 3}}, {"daily": {LLUVIA: {"until": "x", "ranks": {CUSCO: 3}}}},
    {"daily": {LLUVIA: {"until": FIN.isoformat(), "ranks": 5}}}, {"daily": {LLUVIA: {"until": FIN.isoformat(), "ranks": {CUSCO: "3"}}}},
    {"daily": {LLUVIA: {"ranks": {CUSCO: 3}}}}, {"daily": {"otra-capa": {"until": FIN.isoformat(), "ranks": {CUSCO: 3}}}},
    {"waits": {LLUVIA: {"until": FIN.isoformat(), "deps": [[CUSCO]]}}}, {"blind": {LLUVIA: 3}},
    {"told": 7}, {"told": {CUSCO: 9}}, {"waits": 7}, {"waits": {LLUVIA: 3}}, {"waits": {LLUVIA: {"until": FIN.isoformat(), "deps": 5}}},
    {"waits": {LLUVIA: {"until": "x", "deps": [CUSCO]}}}])
def test_un_estado_danado_no_detiene_la_edicion_ni_inventa_una_baja(roto):
    previa = _edicion(ANTES, _viejo())
    previa["state"].update(roto)
    assert _cambios(_edicion(DESPUES, _viejo(), previa=previa)) == [TERMINO.format("lluvia")]


def test_un_ultimo_nivel_dicho_que_es_menos_que_el_de_la_pagina_no_cuenta():
    previa = _edicion(ANTES, _viejo())
    previa["state"]["told"] = {CUSCO: 1}
    assert _cambios(_edicion(ANTES + timedelta(minutes=5), _viejo(), NUMERADO_PIURA, previa=previa)) == []


@pytest.mark.parametrize("ya_termino", [False, True])
def test_la_primera_edicion_con_este_codigo_no_cuenta_bajas_ni_subidas_falsas(ya_termino):
    """El estado publicado antes de este cambio no trae ``daily``, ``waits`` ni ``told``, y puede ser el de las 11:46 o el de la 1:20."""
    previa = _dos(_viejo(), NUMERADO) if ya_termino else _edicion(ANTES, _viejo(), NUMERADO)
    for k in ("daily", "waits", "told"):
        del previa["state"][k]
    doc = _edicion(DESPUES + timedelta(minutes=20), _viejo(), NUMERADO, previa=previa)
    assert doc["edition"] == previa["edition"] + 1 and _cambios(doc) == [TERMINO.format("lluvia")]


def test_del_estado_anterior_solo_se_usan_las_capas_que_se_conocen():
    f = {"until": FIN.isoformat(), "ranks": {CUSCO: 3, PIURA: 7}}
    limpio = B.clean_state({"deps": {CUSCO: 3}, "daily": {LLUVIA: f, "otra-capa": f}, "waits": {LLUVIA: {"until": FIN.isoformat(), "deps": [CUSCO, "99", 3]}}})
    assert limpio["daily"] == {LLUVIA: {"until": FIN.isoformat(), "ranks": {CUSCO: 3}}} and limpio["told"] == {}
    assert limpio["waits"] == {LLUVIA: {"until": FIN.isoformat(), "deps": [CUSCO]}}


def test_el_que_todavia_no_empieza_no_es_el_ultimo_pronostico():
    assert _edicion(ANTES, _nuevo(3, [CUSCO]))["state"]["daily"] == {}
    assert _edicion(ANTES, _viejo(1, [CUSCO]), _nuevo(3, [CUSCO]))["state"]["daily"][LLUVIA]["ranks"] == {CUSCO: 1}


@pytest.mark.parametrize("nivel", [{"rank": 3, "label": "Rojo"}, None])
def test_un_aviso_cancelado_no_vuelve_a_bajar_en_la_edicion_siguiente(nivel):
    rojo = {**_fila("rojo", "news-senamhi-avisos", 3, [CUSCO], FIN - timedelta(hours=12), 72), "severity": nivel}
    cerrado = {**rojo, "aviso": {"cancelled": True}}
    baja = _edicion(DESPUES, cerrado, previa=_edicion(ANTES, rojo))
    luego = _edicion(DESPUES + timedelta(hours=1), cerrado, NUMERADO_PIURA, previa=baja)
    assert _cambios(luego) == [] and luego["edition"] == baja["edition"] + 1


def test_solo_es_recien_terminado_lo_que_ya_termino():
    hasta = {"until": FIN.isoformat()}
    assert [pronosticos.just_ended(LLUVIA, "", hasta, FIN + timedelta(seconds=s)) for s in (-1, 0, 1)] == [False, False, True]
    assert not pronosticos.just_ended(LLUVIA, "", None, DESPUES) and not pronosticos.just_ended("news-senamhi-avisos", "", hasta, DESPUES)


def test_lo_que_no_se_pudo_confirmar_tampoco_da_por_actual_lo_que_no_empieza():
    luego = {"code": CUSCO, "name": "Cusco", "rank": 2, "now": False, "since": "2026-12-29T05:00:00+00:00"}
    assert B.dep_change({**luego, "hazards": []}, 3, [], unread=3)["text"].endswith("Con lo que sí se leyó, naranja desde mar 29 dic, 00:00.")


# --- Con una corrección (enso/correcciones.py) --------------------------------------------------------------------------------


def _corregida(fila: dict, decia: str, dice: str, doc: dict) -> dict:
    """La corrección de lo que el Boletín dijo de Cusco por ese aviso hasta esa edición."""
    dicho = doc["editionAt"]
    lugar = {"decia": decia, "dice": dice, "edicion": doc["edition"], "fecha": dicho, "enviado": dicho, "importante": True}
    return {"id": "2026-12-28-fix-x", "clave": B._event_key(fila), "aviso": "aviso N° 540", "institucion": "SENAMHI", "motivo": "lectura",
            "enlace": "https://www.senamhi.gob.pe/", "revisado": dicho, "hasta": dicho, "parcial": False, "lugares": {CUSCO: lugar}}


def _del_540(rank: int) -> dict:
    return _numero(540, rank, {str(rank): [CUSCO]}, -12, 72)


def _con(horas: float, filas: list[dict], previa: dict | None = None, *fijas: dict) -> dict:
    return B.build({"groups": [{"id": "alertas", "items": filas}]}, None, None, FIN + timedelta(hours=horas), previa, corrections=fijas)


def test_corregir_otro_aviso_no_calla_la_baja_de_un_pronostico_que_termino():
    """El naranja del aviso 540 fue un error, y el rojo lo daba el pronóstico que terminó a las 12:00. La baja se cuenta desde el rojo, con su
    porqué, también cuando a la vez se corrige el 540: el pronóstico ya no estaba entre los avisos de la edición anterior."""
    rojo = _viejo(3, [CUSCO])
    falta = _con(1.3, [rojo, _del_540(2)], _con(-.25, [rojo, _del_540(2)]))
    doc = _con(3, [rojo, _nuevo(1, [CUSCO]), _del_540(1)], falta, _corregida(_del_540(2), "naranja", "amarillo", falta))
    assert doc["corrections"] and _cambios(doc) == ["Cusco baja de rojo a amarillo." + ERA_ROJO]


@pytest.mark.parametrize("nuevo", [[], [_nuevo(0, [PIURA])]])
def test_si_el_error_era_del_pronostico_que_termino_no_hubo_baja(nuevo):
    """Leímos rojo y el pronóstico decía amarillo: «baja de rojo a amarillo. Hasta…, le daba rojo» repetía el error que la corrección quita."""
    leido = lambda rank: {**_viejo(rank, [CUSCO]), "id": "viejo"}  # noqa: E731
    sigue = _fila("sigue", "news-senamhi-avisos", 1, [CUSCO], FIN - timedelta(hours=30), 120)
    antes = _con(-.25, [leido(3), sigue], _con(-20, [sigue]))
    falta = _con(1.3, [leido(3), sigue], antes)
    doc = _con(3, [leido(1), sigue, *nuevo], falta, _corregida(leido(3), "rojo", "amarillo", antes))
    assert falta["state"]["told"] == {CUSCO: 3} and doc["corrections"] and _cambios(doc) == []


@pytest.mark.parametrize("orden", [1, -1])
@pytest.mark.parametrize("dice", ["amarillo", "ninguno"])
def test_la_fila_equivocada_se_reconoce_entre_varias_y_aunque_ya_no_venga(orden, dice):
    """El SENAMHI publica una fila por nivel. La de Cusco se leyó mal en rojo; al corregirla dice amarillo o sale del feed (era un simulacro)."""
    mala = lambda rank: {**_viejo(rank, [CUSCO]), "id": "viejo-cusco"}  # noqa: E731
    piura, sigue = _viejo(2, [PIURA]), _fila("sigue", "news-senamhi-avisos", 1, [CUSCO], FIN - timedelta(hours=30), 120)
    antes = _con(-.25, [*[mala(3), piura][::orden], sigue], _con(-20, [sigue]))
    luego = [*[mala(1), piura][::orden]] if dice == "amarillo" else [piura]
    doc = _con(3, [*luego, sigue, _nuevo(2, [PIURA])], antes, _corregida(mala(3), "rojo", dice, antes))
    assert doc["corrections"] and _cambios(doc) == []


def test_con_un_aviso_sin_confirmar_no_se_dice_sin_avisos_hoy():
    """El río que daba amarillo no se pudo volver a leer: hoy puede seguir. Lo que queda, naranja, empieza mañana."""
    rio, otro = _fila("rio", "news-senamhi-avisos", 1, [CUSCO], FIN - timedelta(hours=12), 72), _numero(539, 3, {"3": [CUSCO]}, -12, 72)
    manana = _fila("manana", "news-senamhi-avisos", 2, [CUSCO], FIN + timedelta(hours=12))
    antes = _con(-10, [rio, otro, manana])
    sin_leer = {**rio, "unread": True, "readAt": (FIN - timedelta(hours=10)).isoformat(),
                "valid": {"from": rio["valid"]["from"], "until": (FIN - timedelta(hours=9)).isoformat()}}
    dice = lambda filas: next(c["text"] for c in _con(-8, filas, antes)["changes"] if c.get("dep") == CUSCO)  # noqa: E731
    assert dice([manana]) == "Cusco: sin avisos hoy y naranja desde mar 29 dic, 00:00."
    assert dice([sin_leer, manana]) == "Cusco: no se pudo confirmar si sigue su aviso amarillo; llega a naranja desde mar 29 dic, 00:00."


def test_corregir_el_nivel_que_quedo_no_repite_una_baja_que_ya_se_dijo():
    """«Baja de rojo a naranja» ya salió cuando llegó el siguiente. El naranja era un error del 540: al corregirlo, Cusco no baja otra vez."""
    rojo, amarillo = _viejo(3, [CUSCO]), _nuevo(1, [CUSCO])
    baja = _con(3, [rojo, amarillo, _del_540(2)], _con(-.25, [rojo, _del_540(2)]))
    assert _cambios(baja) == ["Cusco baja de rojo a naranja." + ERA_ROJO]
    doc = _con(5, [rojo, amarillo, _del_540(1)], baja, _corregida(_del_540(2), "naranja", "amarillo", baja))
    assert doc["corrections"] and _cambios(doc) == []
    assert "Cusco baja de rojo a amarillo." + ERA_ROJO in [c["text"] for c in doc["recent"][1]["changes"]]


def test_un_nivel_sin_empezar_se_dice_igual_al_corregir_el_aviso_que_no_se_pudo_leer():
    """La edición guardada seguía diciendo «estaba en rojo y no se pudo confirmar», y el rojo ya se había corregido."""
    otro = _numero(539, 3, {"3": [CUSCO]}, -12, 72)
    manana = _fila("manana", "news-senamhi-avisos", 2, [CUSCO], FIN + timedelta(hours=12))
    antes = _con(-10, [_del_540(3), otro, manana])
    baja = _con(-8, [manana], antes)
    c = next(c for c in baja["changes"] if c.get("dep") == CUSCO)
    assert c["left"] == "naranja desde mar 29 dic, 00:00"
    assert B.drop_from(c, 2)["text"] == "Cusco: sin avisos hoy y naranja desde mar 29 dic, 00:00."
    dudosa = B.dep_change({**next(s for s in baja["segments"] if s["code"] == CUSCO)}, 3, [], unread=3)
    sin_duda = {k: v for k, v in dudosa.items() if k != "unread"}
    assert B.drop_from(sin_duda, 3)["text"] == "Cusco: sin avisos hoy y naranja desde mar 29 dic, 00:00."


@pytest.mark.parametrize("fuente, titulo, capa", [
    (LLUVIA, "lo que sea", LLUVIA), ("news-indeci-coen", COEN["title"], LLUVIA),
    ("news-indeci-coen", "Aviso de corto plazo ante posible activación de quebradas (boletín N° 261 del COEN)", QUEBRADAS),
    ("news-indeci-coen", "Aviso meteorológico ante lluvias intensas en la sierra", None), ("news-senamhi-avisos", "Aviso N° 541", None),
    (None, None, None)])
def test_de_que_pronostico_es_cada_aviso(fuente, titulo, capa):
    assert pronosticos.series(fuente, titulo) == capa


@pytest.mark.parametrize("horas, cabe", [(1, True), (24.9, True), (25.1, False), (-1, True)])
def test_lo_recien_terminado_no_sale_del_feed_por_falta_de_lugar(horas, cabe):
    """Sin él, el Boletín no sabe que terminó. Lo tapaban los reportes más nuevos. Con -1 horas aún rige."""
    fin, vence = datetime(2026, 12, 28, 17, tzinfo=timezone.utc), "vigente" if horas < 0 else "vencida"
    fila = (({"title": "nivel 4"}, SimpleNamespace(id="senamhi-lluvias"), fin), {"phaseAtPublication": vence, "kind": "pronostico", "valid": {"until": fin.isoformat()}})
    reporte = (({"title": "Sismo"}, SimpleNamespace(id="igp"), fin), {"phaseAtPublication": "ocurrido", "kind": "reporte"})
    filas, ahora = [reporte] * 200 + [fila], fin + timedelta(hours=horas)
    salen = sourcefeed._fit(filas, sourcefeed._counted(filas, ahora))
    assert (fila in salen) is cabe and len(salen) == sourcefeed.ALERTS_MAX
