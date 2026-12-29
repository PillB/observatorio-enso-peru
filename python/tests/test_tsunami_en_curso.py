"""Una alerta de tsunami de la DHN está en curso hasta que la cancela.

Hasta el 25-12-2026 todo boletín de la DHN era un «reporte» de algo ya ocurrido: una alerta de tsunami no contaba como
vigente en el mapa, en «Mi zona» ni en el Boletín. Lo halló una revisión. Los boletines son los reales del sismo de
Kamchatka (8,8 Mw, 29 de julio de 2025), en la copia de la página de la DHN: del 31-2025-1 («no genera tsunami») al
31-2025-6 (cancelación).
"""

import gzip
import json
import re
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from enso import boletin, geo, hazardparse as H, news as N, observatory as O, severity as SV, sourcefeed, tsunami
from enso.fetch import Fetcher
from enso.news import FEED_BY_ID

PAGINA = Path(__file__).parent / "fixtures" / "sources" / "news-dhn-tsunamis.html"
SISMO = datetime(2025, 7, 29, 23, 24, 56, tzinfo=timezone.utc)
COSTA = {"02", "04", "07", "11", "13", "14", "15", "18", "20", "23", "24"}


def _boletines(sismo: str, hasta: int) -> list[dict]:
    """Los boletines 1 a ``hasta`` de un sismo, como quedan guardados en el histórico de noticias."""
    de = {tuple(i["link"].split("#")[1].rsplit("-", 1)): i for i in H.parse_dhn(PAGINA.read_bytes()).items}
    return [_nota(i) for (num, n), i in de.items() if num == sismo and int(n) <= hasta]


def _nota(i: dict) -> dict:
    g = geo.locate_item(i, FEED_BY_ID["dhn-tsunamis"])
    return {**i, "id": i["link"], "feed": "dhn-tsunamis", "first_seen": SISMO.isoformat(), "hazards": ["sismo"], "geo": g,
            "places": (g or {}).get("places") or []}


def _en_curso(hasta: int, horas: float, sismo: str = "31-2025") -> list[tuple]:
    now = SISMO + timedelta(hours=horas)
    got = sourcefeed.alerts(_boletines(sismo, hasta), now)
    assert len(got) == hasta
    return [(a["url"].split("#")[1], (a["severity"] or {}).get("label") or a["levelStatus"]["code"],
             {p["code"][:2] for p in (a["geo"] or {}).get("places", [])}) for a in got if a["phaseAtPublication"] == "en-curso"]


@pytest.mark.parametrize("hasta, espera", [
    (1, []),
    (2, [("31-2025-2", "en-evaluacion", set())]),
    (3, [("31-2025-3", "en-evaluacion", set())]),
    (4, [("31-2025-4", "Alerta de tsunami", COSTA)]),
    (5, [("31-2025-5", "Alerta de tsunami", COSTA)]),
    (6, []),
])
def test_cada_boletin_real_reemplaza_al_anterior(hasta, espera):
    assert _en_curso(hasta, 6) == espera


def test_una_alerta_sin_cancelacion_dura_48_horas_y_una_evaluacion_30():
    assert _en_curso(5, 47.9) and not _en_curso(5, 48.1)
    assert _en_curso(3, 29.9) and not _en_curso(3, 30.1)


def test_el_navegador_recibe_las_mismas_horas():
    def leido(hasta, n):
        return {a["url"][-1]: a for a in sourcefeed.alerts(_boletines("31-2025", hasta), SISMO + timedelta(hours=1))}[n]

    assert (leido(5, "5")["kind"], leido(5, "5")["currentHours"]) == ("en-curso", 48)
    assert (leido(3, "3")["kind"], leido(3, "3")["currentHours"]) == ("en-curso", 30)
    vieja = leido(5, "4")
    assert vieja["note"] == "Reemplazado: el boletín N° 5, del mismo sismo, dice «Alerta de tsunami»."
    assert leido(6, "5")["note"] == "Terminó: el boletín N° 6, del mismo sismo, dice «Cancelación de la alerta de tsunami»."
    assert leido(3, "2")["note"] == "Reemplazado: el boletín N° 3, del mismo sismo, dice «En evaluación»."
    assert vieja["phaseAtPublication"] == boletin.phase(vieja, SISMO + timedelta(hours=1)) == "terminado"
    # Un «reporte» es un reporte de daños, y el Boletín lo contaría como una emergencia que informó el INDECI.
    assert vieja["ended"] is True and vieja["kind"] != "reporte" and vieja["currentHours"] < 0.1


def test_un_boletin_cuyo_nivel_no_se_lee_no_termina_la_alerta():
    """Sintético: el quinto boletín, que confirma la alerta, con otra redacción («continúa la alerta por tsunami»)."""
    raros = [{**b, **({"title": "DHN · Boletín de sismo N° 31-2025-5", "summary": "Se continúa en alerta por tsunami en el litoral."}
                      if b["link"].endswith("-5") else {})} for b in _boletines("31-2025", 5)]
    got = {a["url"][-1]: a for a in sourcefeed.alerts(raros, SISMO + timedelta(hours=6))}
    assert got["5"]["levelStatus"]["code"] == "no-leido"
    assert got["4"]["phaseAtPublication"] == "en-curso" and got["3"]["phaseAtPublication"] == "terminado"


def test_un_boletin_cuyo_nivel_no_se_lee_tampoco_termina_una_evaluacion():
    """Sintético: el N° 4, el que dio la alerta, con otra redacción. La DHN sigue diciendo que vigila la costa."""
    *antes, cuarto = sorted(_boletines("31-2025", 4), key=lambda i: i["link"])
    raro = {**cuarto, "title": "DHN · Boletín de sismo N° 31-2025-4", "summary": "Se activa el protocolo por tsunami en el litoral."}
    got = {a["url"][-1]: a for a in sourcefeed.alerts([*antes, raro], SISMO + timedelta(hours=6))}
    assert got["4"]["levelStatus"]["code"] == "no-leido"
    assert got["3"]["phaseAtPublication"] == "en-curso" and got["2"]["phaseAtPublication"] == "terminado"


def test_un_sismo_no_termina_la_alerta_de_otro():
    otro = [dict(b, link=b["link"].replace("#31-2025-", "#32-2025-"), id="x" + b["id"]) for b in _boletines("31-2025", 6) if b["link"].endswith("-6")]
    vivos = [a["url"].split("#")[1] for a in sourcefeed.alerts(_boletines("31-2025", 5) + otro, SISMO + timedelta(hours=6)) if a["phaseAtPublication"] == "en-curso"]
    assert vivos == ["31-2025-5"]


# --- La página real, con un boletín cambiado (sintético) --------------------------------------------------------
def _pagina(num: str, estado=None, datos="", antes="", despues="", pdf="", suelto=None) -> bytes:
    """La copia de la página de la DHN con otro texto en un boletín: su ``estado``; una frase después de los ``datos`` del sismo,
    justo ``antes`` del estado, ``despues`` o tras el enlace al ``pdf``; o todo lo que dice después de la presentación (``suelto``), como el 31-2025-5."""
    pagina = PAGINA.read_text(encoding="utf-8")
    i = pagina.index(f"{num}<") if f"{num}<" in pagina else pagina.index(num)
    luego = pagina.index("Luego de un an", i)
    dice = re.compile(r"este evento\s+(?P<estado>[^.<]+)\.").search(pagina, luego)
    if suelto is not None:
        return (pagina[:pagina.index("El día", i)] + suelto + pagina[pagina.index("PDF", i):]).encode()
    a, b = dice.span("estado")
    return (pagina[:luego] + datos + pagina[luego:pagina.index("se comunica", luego)] + antes + pagina[pagina.index("se comunica", luego):a]
            + (estado or pagina[a:b]) + ". " + despues + _tras_el_pdf(pagina[b + 1:], pdf)).encode()


def _tras_el_pdf(resto: str, frase: str) -> str:
    fin = resto.index("PDF") + 3
    return resto[:fin] + (" " + frase if frase else "") + resto[fin:]


def _con(num: str, viejo: str, nuevo: str) -> bytes:
    """La copia de la página con otras palabras en un boletín."""
    pagina = PAGINA.read_text(encoding="utf-8")
    i = pagina.index(viejo, pagina.index(f"{num}<"))
    return (pagina[:i] + nuevo + pagina[i + len(viejo):]).encode()


def _dice(num: str, pagina: bytes = b"", **cambios) -> dict:
    """El boletín cambiado, como sale en el sitio seis horas después del sismo, y los de su sismo que siguen en curso."""
    hasta = [f"#31-2025-{n}" for n in range(1, int(num[-1]) + 1)]
    items = [i for i in H.parse_dhn(pagina or _pagina(num, **cambios)).items if i["link"].endswith(tuple(hasta))]
    got = {a["url"][-1]: a for a in sourcefeed.alerts([_nota(i) for i in items], SISMO + timedelta(hours=6))}
    suyo = got[num[-1]]
    return {"dice": _que_dice(suyo), "costa": _costa(suyo),
            "sigue": {n: _que_dice(a) for n, a in got.items() if a["phaseAtPublication"] == "en-curso"}, "titulo": suyo["title"]}


def _costa(a: dict) -> set:
    return {p["code"][:2] for p in (a["geo"] or {}).get("places", [])}


def _que_dice(a: dict) -> str:
    return (a["severity"] or {}).get("label") or a["levelStatus"]["code"]


ALERTA, NO_LEIDO, LEVES = "Alerta de tsunami", "no-leido", "Para el Perú, olas de menos de 0,3 m"


def test_la_pagina_sin_cambios_dice_lo_de_siempre():
    assert _dice("31-2025-6")["sigue"] == {} and _dice("31-2025-1")["sigue"] == {}
    assert (_dice("31-2025-4")["dice"], _dice("31-2025-4")["costa"]) == (ALERTA, COSTA)


#: Lo que un oficial de turno podría agregar. Ninguna está en la copia de la página: las escribieron las revisiones.
FRASES = ["Tacna y Moquegua siguen en ALERTA DE TSUNAMI. ", "Continúa vigente en Tacna y Moquegua. ", "Se mantiene la alerta para Tacna. ",
          "Solo para el litoral norte. ", "La primera ola llegará a las 05:10. ", "El PTWC emitió alerta de tsunami para Rusia y Japón. ",
          "Salvo para Tacna, ", "No se requiere evacuar. ", "La alarma continúa en el sur. ", "Alerta de tsunami: No. ",
          "Se emitió ALERTA DE TSUNAMI para el litoral peruano. ", "Alarma de tsunami: se espera una inundación. "]


@pytest.mark.parametrize("donde", ["datos", "antes", "despues", "pdf"])
@pytest.mark.parametrize("frase", FRASES)
def test_un_formulario_con_una_frase_de_mas_no_termina_la_alerta_ni_la_inventa(donde, frase):
    """El estado empieza después de los 600 caracteres que se guardan del boletín: una frase puesta justo antes no se veía, y «Tacna
    y Moquegua siguen en ALERTA DE TSUNAMI» apagaba la alerta de toda la costa. La regla no busca palabras: es el formulario o no."""
    seis = _dice("31-2025-6", **{donde: frase})
    assert seis["sigue"] == {"5": ALERTA, "6": NO_LEIDO} and seis["titulo"].endswith("Estado sin leer, vea el boletín")
    uno = _dice("31-2025-1", **{donde: frase})
    assert uno["sigue"] == {"1": NO_LEIDO}


@pytest.mark.parametrize("viejo, nuevo", [
    ("Petropavlovsk-Kamchatsky, Russia con", "Petropavlovsk-Kamchatsky, Russia. Tacna sigue en alerta con"),
    ("RUSSIA<", "RUSSIA. TACNA SIGUE EN ALERTA<"),
    ("recibida por USGS.", "recibida por USGS y la alerta sigue en Tacna."),
    ("Petropavlovsk-Kamchatsky, Russia con", "Petropavlovsk-Kamchatsky, Russia; continúa la ALERTA DE TSUNAMI en Tacna con"),
    ("RUSSIA<", "RUSSIA (se mantiene la ALERTA DE TSUNAMI para Tacna)<"),
])
def test_los_datos_del_sismo_tampoco_admiten_otra_oracion(viejo, nuevo):
    assert _dice("31-2025-6", _con("31-2025-6", viejo, nuevo))["sigue"] == {"5": ALERTA, "6": NO_LEIDO}


def test_otra_agencia_y_otro_lugar_siguen_siendo_el_formulario():
    for viejo, nuevo in [("recibida por USGS.", "recibida por el IGP."), ("Petropavlovsk-Kamchatsky, Russia con", "Yauca, Arequipa, Perú con"), ("8.8 Mw", "8.8 Ms")]:
        assert _dice("31-2025-6", _con("31-2025-6", viejo, nuevo))["sigue"] == {}, nuevo


@pytest.mark.parametrize("estado, dice", [
    ("CANCELACIÓN DE ALERTA DE TSUNAMI EN EL LITORAL PERUANO", None), ("SE CANCELA LA ALERTA DE TSUNAMI EN EL LITORAL PERUANO", None),
    ("QUEDA SIN EFECTO LA ALERTA DE TSUNAMI", None), ("NO GENERA TSUNAMI EN EL LITORAL PERUANO", None), ("NO HAY ALERTA DE TSUNAMI", None),
    ("CANCELACIÓN DE ALERTA DE TSUNAMI EN EL LITORAL NORTE Y CENTRO", NO_LEIDO), ("SE CANCELA LA ALERTA DE TSUNAMI EN PAITA Y TALARA", NO_LEIDO),
    ("CANCELACIÓN DE ALERTA DE TSUNAMI EN CHILE", NO_LEIDO), ("LA ALERTA DE TSUNAMI EN EL LITORAL PERUANO QUEDA CANCELADA", NO_LEIDO),
    ("NO SE CANCELA LA ALERTA DE TSUNAMI", NO_LEIDO), ("SE CANCELARÁ LA ALERTA DE TSUNAMI CUANDO PASE LA ÚLTIMA OLA", NO_LEIDO),
    ("NO GENERA TSUNAMI EN EL LITORAL NORTE", NO_LEIDO), ("NO GENERA TODAVÍA TSUNAMI", NO_LEIDO), ("NO HAY CONFIRMACIÓN DE TSUNAMI", NO_LEIDO),
    ("INFORMACIÓN - SE INTENSIFICA VIGILANCIA", "en-evaluacion"),
    ("SE MANTIENE LA ALERTA DE TSUNAMI EN EL LITORAL PERUANO", ALERTA), ("SE CONTINÚA EN ALERTA DE TSUNAMI", ALERTA),
    ("GENERA ALARMA DE TSUNAMI EN EL LITORAL PERUANO", "Alarma de tsunami"),
    ("SE MANTIENE LA ALERTA DE TSUNAMI HASTA LAS 18:00, HORA EN QUE QUEDÓ CANCELADA", NO_LEIDO),
    ("SE MANTIENE LA ALERTA DE TSUNAMI HASTA LA CANCELACIÓN DE LA ALERTA DE TSUNAMI", ALERTA),
    ("GENERA ALERTA DE TSUNAMI EN RUSIA Y JAPÓN", NO_LEIDO), ("PODRÍA GENERAR ALERTA DE TSUNAMI", NO_LEIDO),
    ("SE EVALÚA SI GENERA ALERTA DE TSUNAMI EN EL LITORAL PERUANO", NO_LEIDO), ("TAMPOCO GENERA ALERTA DE TSUNAMI", NO_LEIDO),
])
def test_el_estado_del_formulario(estado, dice):
    """Lo que queda en curso después del sexto boletín, con otro estado. Los dos primeros y el de «intensifica» son reales."""
    esperado = {} if dice is None else {"6": dice} if dice.startswith("Al") else {"5": ALERTA, "6": dice}
    assert _dice("31-2025-6", estado=estado)["sigue"] == esperado


def test_un_boletin_fuera_del_formulario_puede_dar_una_alerta_y_nunca_terminarla():
    real = "esta Dirección Técnica luego del análisis y evaluación correspondiente comunica, que se continúa en ALERTA DE TSUNAMI."
    for texto, sigue in [
        (real, {"6": ALERTA}),
        # El 31-2025-5 real, con una frase larga delante: su alerta quedaba después de los 600 caracteres.
        ("Debido a la última actualización, " + "y al pronóstico de olas de 1 a 3 metros recibido del PTWC, " * 12 + "; " + real, {"6": ALERTA}),
        (real + " Población costera deberá EVACUAR hasta la cancelación de ALERTA de tsunamis.", {"6": ALERTA}),
        # No se sabe si habla de una réplica o de este sismo: la alerta que había sigue, y esta no se da por leída.
        ("La réplica de magnitud 6.2 no genera tsunami. " + real, {"5": ALERTA, "6": NO_LEIDO}),
        ("Este evento genera ALERTA DE TSUNAMI en el litoral peruano, a fin de que la población costera evacúe.", {"6": ALERTA}),
        ("La ALERTA DE TSUNAMI para el litoral peruano se mantiene vigente.", {"6": ALERTA}),
        ("La ALERTA DE TSUNAMI se mantiene en Rusia y Japón.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Se cancela la ALERTA DE TSUNAMI en el litoral peruano.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Cancelación de la alerta de tsunami en el litoral peruano. Se mantiene la alerta de tsunami.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Se cancela la alarma de tsunami y se mantiene la alerta de tsunami.", {"5": ALERTA, "6": NO_LEIDO}),
        # Lo que se guarda termina antes de la cancelación: con eso solo, parecería una alerta.
        ("Se continúa en ALERTA DE TSUNAMI. " + "Se recibió el pronóstico de olas del PTWC. " * 15 + "Se cancela la ALERTA DE TSUNAMI en el litoral peruano.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Este evento no genera tsunami en el litoral peruano.", {"5": ALERTA, "6": NO_LEIDO}),
        ("El PTWC emitió ALERTA DE TSUNAMI para Rusia y Japón.", {"5": ALERTA, "6": NO_LEIDO}),
        # En voz pasiva, quién la da y para dónde vienen después: «por…», «debido a…» y «ante…» aceptaban lo que fuera.
        ("Se ha emitido ALERTA DE TSUNAMI por el PTWC para las costas de Rusia y Japón.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Se generó ALERTA DE TSUNAMI debido al sismo en las costas de Kamchatka.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Se emite ALERTA DE TSUNAMI ante el pronóstico del PTWC para Chile.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Se emite ALERTA DE TSUNAMI en el litoral peruano, por lo que la población costera debe evacuar.", {"6": ALERTA}),
        ("Se emite ALERTA DE TSUNAMI en el litoral norte, centro y sur.", {"6": ALERTA}),
        ("Se emite ALARMA DE TSUNAMI en el litoral sur. Se emite ALERTA DE TSUNAMI en el litoral norte.", {"6": "Alarma de tsunami"}),
        # Una alerta que terminó, un rótulo y una definición no dan una: el sitio la ponía en rojo sin que nadie la diera.
        ("Se emitió ALERTA DE TSUNAMI para el litoral peruano. Finalizada la evaluación, se cancela la ALERTA DE TSUNAMI.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Se emitió ALERTA DE TSUNAMI para el litoral peruano.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Alerta de tsunami: Finalizada.", {"5": ALERTA, "6": NO_LEIDO}), ("Alerta de tsunami: No.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Alerta de tsunami: se espera una inundación. Alarma de tsunami: se espera una inundación en minutos.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Se emite ALERTA DE TSUNAMI en el litoral peruano. Este evento no genera tsunami.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Se emite ALERTA DE TSUNAMI en el litoral peruano. El estado anterior queda sin efecto.", {"5": ALERTA, "6": NO_LEIDO}),
        # Después de «:» y de «;» puede hablar otro: la alerta de otra agencia o de otro país salía en toda la costa del Perú.
        ("El PTWC informa: se mantiene la ALERTA DE TSUNAMI para la costa.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Japón: se emite ALERTA DE TSUNAMI en la costa norte.", {"5": ALERTA, "6": NO_LEIDO}),
        ("El PTWC informa lo siguiente: se mantiene la ALERTA DE TSUNAMI para la costa.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Según el PTWC no hay cambios; se mantiene la ALERTA DE TSUNAMI para la costa.", {"5": ALERTA, "6": NO_LEIDO}),
        # Lo que sigue en la misma oración puede terminarla.
        *((f"Se continúa en ALERTA DE TSUNAMI hasta las 18:00 horas{fin}", {"5": ALERTA, "6": NO_LEIDO}) for fin in (
            "; a esa hora quedó cancelada.", ", hora en que quedó cancelada.", ", por lo que ya no es necesario evacuar.")),
        ("Se mantiene la ALERTA DE TSUNAMI en el litoral peruano; se recomienda evacuar la zona costera.", {"6": ALERTA}),
        ("Se mantiene la ALERTA DE TSUNAMI en el litoral peruano, se recomienda evacuar hasta la cancelación de la ALERTA DE TSUNAMI.", {"6": ALERTA}),
        ("Último boletín: la DHN comunica que se mantiene la ALERTA DE TSUNAMI en el litoral peruano.", {"6": ALERTA}),
        *((f"Se continúa en ALERTA DE TSUNAMI. {fin}", {"5": ALERTA, "6": NO_LEIDO}) for fin in (
            "El peligro ya terminó.", "Se descarta el peligro.", "Se levanta la medida.", "Se desactiva el protocolo.", "La emergencia culminó.",
            "Concluye la vigilancia.", "Finalizó el evento.", "El estado de emergencia se cancela.", "No existe peligro.", "No hay peligro.",
            "No representa peligro.")),
        ("Se continúa en ALERTA DE TSUNAMI. Ya no es necesario evacuar.", {"5": ALERTA, "6": NO_LEIDO}),
        (real + " Población costera deberá EVACUAR hasta la cancelación de ALERTA de tsunamis, dada a las 18:00.", {"5": ALERTA, "6": NO_LEIDO}),
        ("Se intensifica la vigilancia del evento.", {"5": ALERTA, "6": "en-evaluacion"}),
        # Habla de una alerta que no se entiende: «en evaluación» diría que todavía no la hay.
        ("Se intensifica la vigilancia del evento y la alerta en los puertos.", {"5": ALERTA, "6": NO_LEIDO}),
    ]:
        assert _dice("31-2025-6", suelto=texto)["sigue"] == sigue, texto


@pytest.mark.parametrize("texto, espera", [
    ("Este evento genera ALERTA DE TSUNAMI en el litoral sur.", {"11", "04", "18", "23"}),
    ("Se emite ALARMA DE TSUNAMI en el litoral peruano.", COSTA),
    ("Se emite ALERTA DE TSUNAMI en el litoral norte y centro del país.", {"24", "20", "14", "13", "02", "15", "07", "11"}),
    ("Este evento genera ALERTA DE TSUNAMI en el litoral peruano. Hora de arribo estimada al litoral sur: 05:10 h.", COSTA),
    ("Se continúa en ALERTA DE TSUNAMI. Se espera la primera ola en el litoral sur.", COSTA),
    # Con «principalmente el litoral sur» quedaban fuera del aviso ocho departamentos.
    ("Se emite ALERTA DE TSUNAMI en el litoral peruano, principalmente en el litoral sur.", COSTA),
    ("Se emite ALERTA DE TSUNAMI en todo el litoral, principalmente en el litoral sur.", COSTA),
    ("Se emite ALERTA DE TSUNAMI en la costa peruana, especialmente en el litoral sur.", COSTA),
    ("Se emite ALERTA DE TSUNAMI en el litoral nacional, principalmente en el litoral norte y centro.", COSTA),
    ("Se emite ALERTA DE TSUNAMI en el litoral norte y Arequipa.", COSTA), ("Se emite ALERTA DE TSUNAMI en el litoral norte, centro y sur.", COSTA),
    ("Se emite ALERTA DE TSUNAMI en el litoral norte y en toda la costa.", COSTA),
    ("Se emite ALERTA DE TSUNAMI en el litoral norte y centro, a fin de que la población costera evacúe.", {"24", "20", "14", "13", "02", "15", "07", "11"}),
    ("Se emite ALERTA DE TSUNAMI en el litoral norte. Se emite ALERTA DE TSUNAMI en el litoral peruano.", COSTA),
    ("Se emite ALARMA DE TSUNAMI en el litoral sur. Se emite ALERTA DE TSUNAMI en el litoral centro.", {"13", "02", "15", "07", "11", "04", "18", "23"}),
    ("La ALERTA DE TSUNAMI para el litoral sur se mantiene vigente.", {"11", "04", "18", "23"}),
    # No se sabe qué dice de la alerta, y puede ser para cualquier puerto.
    ("Este evento no representa ALERTA DE TSUNAMI en el litoral peruano.", COSTA),
    ("Se activa el protocolo por tsunami en el litoral.", set()),
])
def test_a_que_costa_alcanza(texto, espera):
    assert _dice("31-2025-6", suelto=texto)["costa"] == espera


@pytest.mark.parametrize("estado, costa", [("GENERA ALERTA DE TSUNAMI EN EL LITORAL SUR", {"11", "04", "18", "23"}), ("GENERA ALERTA DE TSUNAMI", COSTA),
                                           ("GENERA ALERTA DE TSUNAMI EN EL LITORAL PERUANO", COSTA)])
def test_a_que_costa_alcanza_el_formulario(estado, costa):
    assert _dice("31-2025-6", estado=estado)["costa"] == costa


@pytest.mark.parametrize("cinco, seis, sigue", [
    ("GENERA ALERTA DE TSUNAMI", "CANCELACIÓN DE ALARMA DE TSUNAMI", {"5": ALERTA, "6": NO_LEIDO}),
    ("INFORMACIÓN - SE INTENSIFICA VIGILANCIA", "CANCELACIÓN DE ALARMA DE TSUNAMI", {"4": ALERTA, "6": NO_LEIDO}),
    ("GENERA ALARMA DE TSUNAMI", "CANCELACIÓN DE ALARMA DE TSUNAMI", {}), ("GENERA ALARMA DE TSUNAMI", "CANCELACIÓN DE ALERTA DE TSUNAMI", {}),
])
def test_cancelar_la_alarma_no_termina_una_alerta(cinco, seis, sigue):
    """La alarma es más que la alerta. Si lo dado era una alerta, cancelar una «alarma» no dice qué pasa con ella."""
    def bloque(pagina, num):
        return next(m[0] for m in H._DHN_BLOCK_RE.finditer(pagina) if m["num"] == num)

    pagina = PAGINA.read_text(encoding="utf-8")
    for n, estado in (("5", cinco), ("6", seis)):  # el quinto real no usa el formulario: se pone el del primero, con su número
        nuevo = bloque(_pagina("31-2025-1", estado=estado).decode(), "31-2025-1").replace("31-2025-1", f"31-2025-{n}")
        pagina = pagina.replace(bloque(pagina, f"31-2025-{n}"), nuevo)
    got = _dice("31-2025-6", pagina.encode())
    vivos = {n: d for n, d in got["sigue"].items() if d != "en-evaluacion"}
    assert vivos == sigue and got["costa"] == (COSTA if sigue else set())


@pytest.mark.parametrize("al_reves", [False, True])
def test_dos_cancelaciones_de_la_alarma_tampoco_terminan_la_alerta(al_reves):
    """Sintético: la alerta en el 5 y «cancelación de ALARMA» en el 6 y en el 7. La página trae primero el más nuevo, y con ese
    orden el 7 se comparaba con el 6 antes de marcarlo: la alerta terminaba. Con el orden contrario, no."""
    cinco = next(i for i in H.parse_dhn(PAGINA.read_bytes()).items if i["link"].endswith("#31-2025-5"))
    otros = [{**cinco, "link": f"{cinco['link'][:-1]}{n}", "title": f"DHN N° 31-2025-{n}: Cancelación de alarma de tsunami en el litoral peruano"} for n in "67"]
    todos = sorted([cinco, *otros], key=lambda i: i["link"], reverse=not al_reves)
    H._cancels_another(todos)
    assert [i["title"].rpartition(": ")[2] for i in todos if i["link"][-1] in "67"] == [tsunami.DHN_LIBRE["no-leido"]] * 2


def test_un_numero_de_boletin_muy_largo_no_detiene_la_lectura():
    """Sintético: se contaba hacia atrás desde el número, uno por uno."""
    pagina = PAGINA.read_text(encoding="utf-8").replace("31-2025-6", "31-2025-20250730232456")
    assert len(H.parse_dhn(pagina.encode()).items) == 213


def test_lo_que_no_es_una_alerta_no_lleva_lugar():
    for n in "1236":
        assert _dice(f"31-2025-{n}")["costa"] == set(), n


def test_una_alerta_de_la_dhn_dice_que_es_para_el_litoral():
    """En «Mi zona» de Huaraz salía la alerta de Kamchatka sin decirlo: el sitio la pone en departamentos enteros."""
    notas = {a["url"][-1]: a.get("note", "") for a in sourcefeed.alerts(_boletines("31-2025", 5), SISMO + timedelta(hours=6))}
    assert notas["5"] == "La DHN la da para el litoral, no para todo el departamento." and "litoral" not in notas["1"]


def test_un_sismo_sin_tsunami_sigue_siendo_un_reporte():
    for i in H.parse_dhn(PAGINA.read_bytes()).items:
        sev = SV.severity("dhn-tsunamis", i["title"], i["summary"])
        if sev and sev["rank"] == 0:
            assert SV.kind_of("dhn-tsunamis", i["title"], i["summary"]) == "reporte", i["title"]
            assert "geo" not in i


# --- PTWC: el mensaje que termina la amenaza --------------------------------------------------------------------
MENSAJE = (PAGINA.parent / "news-ptwc-wepa40.txt").read_text(encoding="utf-8")
EMITIDO = datetime(2026, 10, 9, 19, 39, tzinfo=timezone.utc)


def _ptwc(num: int, texto: str) -> dict:
    """El mensaje final real del PTWC del 9-10-2026, llevado a la costa del Perú (sintético: el real fue en Panamá)."""
    b = texto.replace("PANAMA", "NEAR THE COAST OF CENTRAL PERU").replace("MESSAGE NUMBER 4", f"MESSAGE NUMBER {num}")
    i = H.parse_ptwc_text(b.encode(), "https://tgftp.nws.noaa.gov/data/raw/we/wepa40.pheb.tsu.pac.txt").items[0]
    return {**i, "id": i["link"], "feed": "ptwc-wepa40", "first_seen": i["published"], "hazards": ["sismo"], "places": []}


KAMCHATKA = {n: (PAGINA.parents[1] / "ptwc" / f"2025-07-31-kamchatka-{n}.txt").read_text(encoding="utf-8") for n in (23, 24)}


def _nivel_ptwc(texto: str) -> int:
    i = H.parse_ptwc_text(texto.encode()).items[0]
    return SV.severity("ptwc-wepa40", i["title"], i["summary"])["rank"]


def test_el_mensaje_final_de_kamchatka_termina_la_amenaza_y_el_anterior_no():
    """Los dos últimos mensajes internacionales reales (ITIC, 31-7-2025). El N° 24 dice «THE TSUNAMI THREAT HAS NOW LARGELY
    PASSED» y salía 24 horas más como una amenaza en rojo."""
    assert (_nivel_ptwc(KAMCHATKA[23]), _nivel_ptwc(KAMCHATKA[24])) == (3, 0)
    etiqueta = {t: SV.severity("ptwc-wepa40", "", t)["label"] for t in ("THE TSUNAMI THREAT HAS NOW LARGELY PASSED.", "THERE IS NO LONGER A TSUNAMI THREAT.")}
    assert list(etiqueta.values()) == ["La amenaza de tsunami pasó en su mayor parte", "Fin de la amenaza de tsunami"]
    # Sintético: el fin para dos países y, para el Perú, la frase con que el N° 23 da las olas que espera.
    olas = "TSUNAMI WAVES REACHING 1 TO 3 METERS ABOVE THE TIDE LEVEL ARE POSSIBLE ALONG SOME COASTS OF"
    assert olas in " ".join(KAMCHATKA[23].split())
    fin = "THE TSUNAMI THREAT HAS NOW LARGELY PASSED."
    a, b = KAMCHATKA[24].split(f"  * {fin}\n")
    assert _nivel_ptwc(f"{a}  * THERE IS NO LONGER A TSUNAMI THREAT FOR RUSSIA AND JAPAN.\n  * {olas} PERU.\n{b}") == 3


AMENAZA = (MENSAJE.replace("PTWC FINAL TSUNAMI THREAT MESSAGE", "PTWC TSUNAMI THREAT MESSAGE").replace("1939 UTC", "1810 UTC")
           .replace("THERE IS NO LONGER A TSUNAMI THREAT FROM THIS EARTHQUAKE.", "HAZARDOUS TSUNAMI WAVES ARE POSSIBLE FOR COASTS OF PERU."))


def _vigentes(items: list[dict]) -> list[tuple]:
    return [(a["severity"]["rank"], a["url"][-1]) for a in sourcefeed.alerts(items, EMITIDO + timedelta(hours=1)) if a["phaseAtPublication"] == "vigente"]


def test_el_mensaje_final_del_ptwc_no_es_una_amenaza_y_termina_la_anterior():
    assert _vigentes([_ptwc(3, AMENAZA)]) == [(3, "3")]
    assert _vigentes([_ptwc(4, MENSAJE)]) == [(0, "4")]
    assert _vigentes([_ptwc(3, AMENAZA), _ptwc(4, MENSAJE)]) == [(0, "4")]
    notas = {a["url"][-1]: a["note"] for a in sourcefeed.alerts([_ptwc(3, AMENAZA), _ptwc(4, MENSAJE)], EMITIDO + timedelta(hours=1))}
    assert notas["3"] == "Terminó: el mensaje N° 4, del mismo sismo, dice «Fin de la amenaza de tsunami»."


def _lee_wepa40(texto: str, sigue: tuple = ()) -> list[dict]:
    f = replace(FEED_BY_ID["ptwc-wepa40"], follow=sigue)
    return N.collect(lambda url: (200, texto.encode(), "text/plain", ""), EMITIDO + timedelta(hours=1), feeds=[f])[0]


@pytest.mark.parametrize("lugar", ["OFF THE EAST COAST OF KAMCHATKA RUSSIA", "OFF THE COAST OF CENTRAL CHILE"])
def test_el_mensaje_final_de_un_sismo_lejano_termina_la_amenaza_aunque_no_nombre_al_peru(lugar):
    """El mensaje final no repite la lista de costas, y el sitio descartaba los que no nombran al Perú: la amenaza seguía en
    rojo hasta cumplir 24 horas. Sintético: el mensaje real de Panamá con el lugar cambiado."""
    lejos = [t.replace("PANAMA", lugar) for t in (AMENAZA, MENSAJE)]
    tres = _lee_wepa40(lejos[0].replace("MESSAGE NUMBER 4", "MESSAGE NUMBER 3"))
    now = EMITIDO + timedelta(hours=1)
    publicado = {"groups": [{"id": "alertas", "items": sourcefeed.alerts(tres, now)}]}
    assert [a["severity"]["rank"] for a in publicado["groups"][0]["items"]] == [3]
    assert _lee_wepa40(lejos[1]) == [], "un sismo lejano que nunca amenazó al Perú no interesa"
    final = _lee_wepa40(lejos[1], sourcefeed.open_quakes(publicado))
    assert _vigentes(tres + final) == [(0, "4")]
    # Uno que sigue la amenaza y ya no nombra al Perú no dice nada de él: no se publica, y vale el último que lo nombró.
    assert _lee_wepa40(re.sub("PERU", "ECUADOR", lejos[0]), sourcefeed.open_quakes(publicado)) == []


# --- Los 356 mensajes reales para el Pacífico, del 1-1-2016 al 28-12-2026 ----------------------------------------
#: Archivo de productos del servicio meteorológico de los Estados Unidos que guarda la Universidad Estatal de Iowa
#: (mesonet.agron.iastate.edu, producto TSUPAC), sin los simulacros. Son de dominio público.
REALES = gzip.decompress((PAGINA.parents[1] / "ptwc" / "wepa40-2016-2026.txt.gz").read_bytes()).decode().split("\x03\n")


def _sismo_de(texto: str) -> str:
    return " ".join(re.search(r"ORIGIN TIME +(.+)", texto)[1].split()) if "ORIGIN TIME" in texto else ""


def _para_el_peru(texto: str) -> str:
    """Contado aparte, sin las formas de ``tsunami``: en qué viñeta del pronóstico está el Perú."""
    pronostico = texto.partition("TSUNAMI THREAT FORECAST")[2].split("RECOMMENDED ACTIONS")[0]
    en = [" ".join(v.split()) for v in pronostico.split("  * ") if "PERU" in v]
    return "" if not en else "leves" if all("LESS THAN 0.3 METERS" in v for v in en) else "olas"


def _nivel(texto: str) -> str:
    i = H.parse_ptwc_text(texto.encode()).items[0]
    return (SV.severity("ptwc-wepa40", i["title"], i["summary"]) or {}).get("label", NO_LEIDO)


DICE_QUE_SIGUE = re.compile(r"EXCEPT\s+FOR\s+THE\s+IMMEDIATE|STILL\s+UNDER\s+A\s+TSUNAMI|REMAINS\s+IN\s+EFFECT")


def test_los_mensajes_reales_del_ptwc():
    """Ninguna amenaza se lee como su fin, y 82 de los 91 finales se leen. Los otros nueve dicen algo que hay que leer («EXCEPT FOR
    THE IMMEDIATE EPICENTRAL AREA», «SOME COASTS… ARE STILL UNDER A TSUNAMI WARNING») o llegaron mal: con ellos la amenaza sigue."""
    amenazas = [t for t in REALES if "...PTWC TSUNAMI THREAT MESSAGE..." in t]
    finales = [t for t in REALES if "...PTWC FINAL TSUNAMI" in t]
    assert (len(REALES), len(amenazas), len(finales)) == (356, 263, 91)
    assert Counter(map(_nivel, amenazas)) == {AMENAZA_DICE: 232, LEVES: 31}
    assert Counter(map(_nivel, finales)) == {FIN: 55, CASI: 25, SIN: 2, NO_LEIDO: 9}
    sigue = list(map(_nivel, filter(DICE_QUE_SIGUE.search, finales)))
    assert sigue == [NO_LEIDO] * 4


def test_el_peru_con_olas_de_menos_de_30_centimetros_no_es_una_amenaza():
    """El PTWC lista las costas por altura, y llama amenaza a 0,3 m o más. El sitio miraba solo si el mensaje nombraba al Perú: 31 de
    los 80 que lo traen en su pronóstico salían en rojo con olas menores (el sismo de Panamá, el 9-10-2026)."""
    con_peru = [t for t in REALES if "...PTWC TSUNAMI THREAT MESSAGE..." in t and _para_el_peru(t)]
    assert Counter(map(_para_el_peru, con_peru)) == {"olas": 48, "leves": 32}
    for t in con_peru:
        # Uno de Alaska (29-7-2021) agrega «WE ARE CONTINUING TO EVALUATE BASED ON STILL ARRIVING DATA»: ese sigue en rojo.
        leves = _para_el_peru(t) == "leves" and "CONTINUING TO EVALUATE" not in " ".join(t.split())
        assert _nivel(t) == (LEVES if leves else AMENAZA_DICE), " ".join(t.split())[:200]


@pytest.mark.parametrize("sismo, niveles", [
    ("1756 UTC OCT 9 2026", [3, 0, 0, 0]),               # Panamá: «possible within the next three hours», y luego menos de 0,3 m
    ("1805 UTC SEP 19 2022", [None, 0, 0, 0, 0, 0, 0]),    # Michoacán: los tres que siguen al N° 3 ya no nombran al Perú
    ("0919 UTC JAN 14 2018", [3, 3, 0]),                  # Lomas, Arequipa: una amenaza de verdad, y su final
    ("2325 UTC JUL 29 2025", [None, None] + [3] * 21 + [0]),  # Kamchatka
])
def test_un_sismo_real_mensaje_por_mensaje(sismo, niveles):
    """Lo que el sitio mostraría para el Perú después de cada mensaje, como llegaron: el nivel del que está vigente."""
    guardados, publicado, vistos = [], None, []
    for texto in [t for t in REALES if _sismo_de(t) == sismo]:
        emitido = datetime.fromisoformat(H._ptwc_issued(texto).replace("Z", "+00:00"))
        f = replace(FEED_BY_ID["ptwc-wepa40"], follow=sourcefeed.open_quakes(publicado))
        guardados += N.collect(lambda url: (200, texto.encode(), "text/plain", ""), emitido, feeds=[f])[0]
        alertas = sourcefeed.alerts(guardados, emitido)
        publicado = {"groups": [{"id": "alertas", "items": alertas}]}
        vigentes = [a["severity"]["rank"] for a in alertas if a["phaseAtPublication"] == "vigente"]
        assert len(vigentes) <= 1, "un mensaje reemplazado sigue vigente"
        vistos += vigentes or [None]
    assert vistos == niveles


def test_la_corrida_sigue_los_sismos_que_ya_mostro_el_sitio(tmp_path, monkeypatch):
    """La publicación entera, con el PTWC respondiendo el mensaje final de un sismo lejano (sin red: ``MockTransport``)."""
    lejos = [t.replace("PANAMA", "OFF THE EAST COAST OF KAMCHATKA RUSSIA") for t in (AMENAZA, MENSAJE)]
    real, now = httpx.Client, EMITIDO + timedelta(hours=1)
    responde = httpx.MockTransport(lambda req: httpx.Response(200, text=lejos[1]))
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(**{**kw, "transport": responde}))
    monkeypatch.setattr(N, "FEEDS", [FEED_BY_ID["ptwc-wepa40"]])
    tres = _lee_wepa40(lejos[0].replace("MESSAGE NUMBER 4", "MESSAGE NUMBER 3"))
    (tmp_path / "news").mkdir()
    (tmp_path / "news" / "feeds.json").write_text(json.dumps({"feeds": [], "history": {"items": 1}}), encoding="utf-8")
    (tmp_path / "news" / "items.jsonl").write_text("".join(json.dumps(i) + "\n" for i in tres), encoding="utf-8")
    (tmp_path / "feed.json").write_text(json.dumps({"groups": [{"id": "alertas", "items": sourcefeed.alerts(tres, now)}]}), encoding="utf-8")
    caido, log = Fetcher(polite_delay=0), O.EventLog()
    noticias = O.acquire_news(caido, None, O.PreviousPublication(str(tmp_path), caido), log, now, None)
    assert _vigentes(noticias["items"]) == [(0, "4")]


@pytest.mark.parametrize("antes", [None, {}, {"groups": None}, {"groups": [{"id": "alertas"}]},
                                   {"groups": [{"id": "alertas", "items": [{"source": "news-ptwc-wepa40", "text": None}]}]}])
def test_sin_una_publicacion_anterior_no_se_sigue_ningun_sismo(antes):
    assert sourcefeed.open_quakes(antes) == ()


def test_una_replica_sin_amenaza_en_el_mismo_lugar_no_apaga_la_del_sismo_grande():
    replica = _ptwc(4, MENSAJE.replace("1756 UTC OCT 9 2026", "1905 UTC OCT 9 2026"))
    assert (3, "3") in _vigentes([_ptwc(3, AMENAZA), replica])


FINAL = "THERE IS NO LONGER A TSUNAMI THREAT FROM THIS EARTHQUAKE."


def _pronostico(texto: str, evaluacion: str = "", titular: str = "PTWC FINAL TSUNAMI THREAT MESSAGE") -> str:
    """Lo que el sitio lee en el mensaje final real de Panamá con otro pronóstico, y otra oración en su evaluación (sintético)."""
    otro = MENSAJE.replace(FINAL, texto).replace("TSUNAMI THREAT FORECAST...", f"  * {evaluacion}\n\n\nTSUNAMI THREAT FORECAST..." if evaluacion else "TSUNAMI THREAT FORECAST...", 1)
    i = H.parse_ptwc_text(otro.replace("PTWC FINAL TSUNAMI THREAT MESSAGE", titular).encode()).items[0]
    sev = SV.severity("ptwc-wepa40", i["title"], i["summary"])
    return sev["label"] if sev else SV.level_status("ptwc-wepa40", "pronostico", i["title"], i["summary"], None)["code"]


FIN, CASI, SIN, AMENAZA_DICE = ("Fin de la amenaza de tsunami", "La amenaza de tsunami pasó en su mayor parte", "Sin amenaza de tsunami", "Amenaza de tsunami")


@pytest.mark.parametrize("texto, dice", [
    (FINAL, FIN), ("THE TSUNAMI THREAT HAS NOW LARGELY PASSED.", CASI), ("BASED ON ALL AVAILABLE DATA... THE TSUNAMI THREAT HAS NOW LARGELY PASSED.", CASI),
    ("BASED ON ALL AVAILABLE DATA... THE TSUNAMI THREAT FROM THIS EARTHQUAKE HAS NOW PASSED.", FIN), ("THE TSUNAMI THREAT HAS NOW PASSED FOR ALL COASTS.", FIN),
    ("THE TSUNAMI THREAT HAS PASSED FOR PERU.", FIN), ("THERE IS NO LONGER A TSUNAMI THREAT. HAZARDOUS TSUNAMI WAVES WERE OBSERVED.", FIN),
    ("THERE IS NO LONGER A TSUNAMI THREAT.\n\n  * HAZARDOUS TSUNAMI WAVES ARE NO LONGER POSSIBLE.", FIN),
    # Olas por llegar, digan lo que digan las otras oraciones.
    ("HAZARDOUS TSUNAMI WAVES FROM THIS EARTHQUAKE ARE POSSIBLE.", AMENAZA_DICE),
    ("THE TSUNAMI THREAT HAS PASSED FOR HAWAII. HAZARDOUS TSUNAMI WAVES ARE STILL POSSIBLE FOR COASTS OF PERU.", AMENAZA_DICE),
    ("THE TSUNAMI THREAT HAS PASSED FOR HAWAII. A TSUNAMI THREAT CONTINUES FOR THE COASTS OF PERU.", AMENAZA_DICE),
    ("THE TSUNAMI THREAT HAS NOW LARGELY PASSED. TSUNAMI WAVES REACHING 0.3 TO 1 METERS ABOVE THE TIDE LEVEL ARE POSSIBLE FOR PERU.", AMENAZA_DICE),
    ("HAZARDOUS TSUNAMI WAVES ARE STILL POSSIBLE FOR COASTS OF PERU... THE TSUNAMI THREAT HAS NOW LARGELY PASSED FOR ALL AREAS.", AMENAZA_DICE),
    ("NO TSUNAMI THREAT FOR HAWAII. HAZARDOUS TSUNAMI WAVES ARE POSSIBLE FOR PERU BUT NOT FOR JAPAN.", AMENAZA_DICE),
    # No se sabe: no termina la anterior, y no se inventa una.
    ("THE TSUNAMI THREAT HAS PASSED FOR HAWAII.", NO_LEIDO), ("THE TSUNAMI THREAT HAS NOW LARGELY PASSED EXCEPT FOR COASTS OF PERU AND CHILE.", NO_LEIDO),
    ("EXCEPT FOR THE COASTS OF CHILE AND PERU... THE TSUNAMI THREAT HAS NOW LARGELY PASSED.", NO_LEIDO),
    ("THE TSUNAMI THREAT HAS NOW PASSED. SOME COASTS OF PERU MAY STILL EXPERIENCE WAVES.", NO_LEIDO),
    ("THERE IS NO LONGER A TSUNAMI THREAT. SOME THREAT REMAINS FOR PERU.", NO_LEIDO),
    ("THERE IS NO LONGER A TSUNAMI THREAT. TSUNAMI AMPLITUDES OF 1 TO 3 METERS ARE FORECAST FOR PERU.", NO_LEIDO),
    ("THERE IS NO TSUNAMI THREAT BECAUSE THE EARTHQUAKE IS LOCATED TOO DEEP INSIDE THE EARTH.", NO_LEIDO),
    ("HAZARDOUS TSUNAMI WAVES WERE OBSERVED.", NO_LEIDO), ("", NO_LEIDO),
    ("TSUNAMI WAVES ARE FORECAST TO BE LESS THAN 0.3 METERS ABOVE THE TIDE LEVEL FOR PERU.", NO_LEIDO),
])
def test_lo_que_dice_el_pronostico_del_ptwc(texto, dice):
    assert _pronostico(texto) == dice


def test_la_evaluacion_del_ptwc_tambien_cuenta():
    """El pronóstico del N° 24 de Kamchatka es una sola oración: una amenaza dicha en la evaluación no se veía, y salía en verde."""
    assert _pronostico(FINAL, "HAZARDOUS TSUNAMI WAVES ARE STILL POSSIBLE FOR COASTS OF PERU.") == AMENAZA_DICE
    # Una oración que no se conoce puede ser una amenaza sin decir «THREAT» ni «WAVES»: esas dos salían en verde.
    for otra in ("SOME THREAT REMAINS FOR THE COASTS OF PERU.", "STRONG SURGES OF 1 TO 2 METERS ARE STILL ARRIVING ALONG COASTS OF PERU.",
                 "A TSUNAMI OF 1 TO 3 METERS IS STILL EXPECTED ALONG COASTS OF PERU.", "THE EARTHQUAKE WAS WIDELY FELT.",
                 "AN EARTHQUAKE WITH A PRELIMINARY MAGNITUDE OF 7.6 OCCURRED IN PANAMA AND TSUNAMI WAVES ARE ARRIVING IN PERU AT 1756 UTC ON FRIDAY OCTOBER 9 2026."):
        assert _pronostico(FINAL, otra) == NO_LEIDO, otra


def test_cada_oracion_de_evaluacion_de_los_mensajes_reales_se_conoce():
    """Las de los tres mensajes reales, menos las que dan una amenaza (N° 23). Una que falte deja la amenaza anterior en rojo."""
    for texto in (MENSAJE, KAMCHATKA[24]):
        oraciones = tsunami._oraciones_ptwc(H._ptwc_section(texto, "EVALUATION"))
        assert len(oraciones) >= 2 and None not in tsunami._frases_ptwc(oraciones), oraciones


@pytest.mark.parametrize("cambio", [
    ("PERU", "PERU EXCEPT TACNA WHERE STRONG SURGES ARE EXPECTED"), ("PERU", "PERU EXCEPT TACNA"), ("PERU", "PERU BUT TACNA"),
    ("LESS THAN 0.3 METERS", "LESS THAN 3 METERS"),
    ("FOR OTHER AREAS", "SOME COASTS OF PERU ARE AT RISK. FOR OTHER AREAS"), ("$$", ""), ("ECUADOR.", "ECUADOR... AND PERU."),
])
def test_las_olas_leves_se_creen_solo_si_se_conoce_todo_el_mensaje(cambio):
    """Sintético: el N° 2 real del sismo de Panamá, que pone al Perú con olas de menos de 0,3 m, con otras palabras o cortado."""
    segundo = [t for t in REALES if _sismo_de(t) == "1756 UTC OCT 9 2026"][1]
    assert _nivel(segundo) == LEVES and cambio[0] in segundo
    assert _nivel(segundo.replace(*cambio)) == AMENAZA_DICE


@pytest.mark.parametrize("hasta", ["REMAIN OBSERVANT", "THERE IS NO LONGER A TSUNAMI THREAT", "$$"])
def test_un_mensaje_cortado_del_ptwc_no_termina_nada(hasta):
    """Sintético: el mensaje final real, cortado. Lo que falta puede ser la amenaza para otras costas."""
    cortado = MENSAJE[:MENSAJE.index(hasta) + len("THERE IS NO LONGER A TSUNAMI THREAT") * (hasta[0] == "T")]
    i = H.parse_ptwc_text(cortado.encode()).items[0]
    assert SV.severity("ptwc-wepa40", i["title"], i["summary"]) is None and "llegó cortado" in i["summary"]
    assert "llegó cortado" not in H.parse_ptwc_text(MENSAJE.encode()).items[0]["summary"]
    cuarto = {**_ptwc(4, MENSAJE), "title": i["title"], "summary": i["summary"]}
    quedan = [a["url"][-1] for a in sourcefeed.alerts([_ptwc(3, AMENAZA), cuarto], EMITIDO + timedelta(hours=1)) if a["phaseAtPublication"] == "vigente"]
    assert "3" in quedan, "el mensaje cortado terminó la amenaza"


def test_el_titular_del_ptwc_anuncia_una_amenaza_aunque_el_pronostico_no_se_entienda():
    assert _pronostico("PLEASE SEE THE TABLE BELOW.", titular="PTWC TSUNAMI THREAT MESSAGE") == AMENAZA_DICE
    assert _pronostico("PLEASE SEE THE TABLE BELOW.") == NO_LEIDO
    # Un titular que anuncia una amenaza y un pronóstico que dice que pasó no se creen: la anterior sigue.
    assert _pronostico(FINAL, titular="PTWC TSUNAMI THREAT MESSAGE") == AMENAZA_DICE


@pytest.mark.parametrize("nota, rango", [("", None), ("THERE IS NO TSUNAMI THREAT FROM THIS EARTHQUAKE.", 0), ("HAZARDOUS TSUNAMI WAVES ARE POSSIBLE FOR PERU.", 3),
                                         ("THERE IS NO TSUNAMI THREAT TO THE COASTS OF PERU AND CHILE.", None)])
def test_la_lista_atom_del_ptwc_solo_trae_una_nota(nota, rango):
    """La nota real viene vacía. Con cualquier texto que dijera «TSUNAMI THREAT», también para negarla, salía una amenaza en rojo."""
    resumen = f"Category: Information Bulletin Issue Time: 2026.10.20 04:31:12 UTC Affected Region: PERU Note: {nota} Definition: View bulletin"
    assert (SV.severity("ptwc-mensajes", "NEAR THE COAST OF PERU", resumen) or {}).get("rank") == rango


@pytest.mark.parametrize("cambio", [
    ("EVALUATION\n----------", "TSUNAMI EVALUATION\n------------------"), ("EVALUATION\n----------", "ANALYSIS\n--------"), ("EVALUATION\n----------", ""),
    ("RECOMMENDED ACTIONS\n-------------------", "REGIONAL THREAT\n---------------\n\n  * SEE THE MAP.\n\n\nRECOMMENDED ACTIONS\n-------------------"),
])
def test_un_final_del_ptwc_con_otras_secciones_no_termina_nada(cambio):
    """Sintético: el final real de Panamá con otro título de sección, o una de más. Sin la evaluación, salía «Fin de la amenaza»."""
    assert MENSAJE.count(cambio[0]) == 1 and (_nivel(MENSAJE), _nivel(MENSAJE.replace(*cambio))) == (FIN, NO_LEIDO)
    olas = "HAZARDOUS TSUNAMI WAVES ARE STILL POSSIBLE FOR COASTS OF PERU."
    otra = MENSAJE.replace(*cambio).replace("TSUNAMI THREAT FORECAST...", f"  * {olas}\n\n\nTSUNAMI THREAT FORECAST...", 1)
    assert _nivel(otra) == AMENAZA_DICE
    segundo = [t for t in REALES if _sismo_de(t) == "1756 UTC OCT 9 2026"][1]
    assert cambio[0] in segundo and (_nivel(segundo), _nivel(segundo.replace(*cambio))) == (LEVES, AMENAZA_DICE)


@pytest.mark.parametrize("seccion", ["RECOMMENDED ACTIONS", "POTENTIAL IMPACTS", "NEXT UPDATE AND ADDITIONAL INFORMATION", "ESTIMATED TIMES OF ARRIVAL"])
def test_una_amenaza_cuenta_en_cualquier_seccion(seccion):
    """Sintético: el N° 2 real del sismo de Panamá pone al Perú con olas de menos de 0,3 m. Con olas peligrosas para el Perú en otra
    sección se contradice, y el sitio se quedaba con lo leve: ponía verde y daba por terminada la amenaza del N° 1."""
    titulo = re.compile(rf"^({seccion}\n-+\n)", re.M)
    for real, dice in ((([t for t in REALES if _sismo_de(t) == "1756 UTC OCT 9 2026"][1]), LEVES), (MENSAJE, FIN)):
        if titulo.search(real):
            assert (_nivel(real), _nivel(titulo.sub(r"\1\n  * HAZARDOUS TSUNAMI WAVES ARE STILL POSSIBLE FOR COASTS OF PERU.\n", real))) == (dice, AMENAZA_DICE)


def test_se_conocen_las_secciones_de_los_mensajes_reales():
    """Los cuatro que no: uno con «SEVALUATION», dos sin secciones y uno sin pronóstico."""
    textos = ["\n".join(linea.rstrip() for linea in t.split("\n")) for t in REALES]
    assert sum(map(H._ptwc_known_sections, textos)) == 352 and len(textos) == 356


def test_de_dos_frases_del_fin_del_ptwc_vale_la_mas_prudente():
    varias = "THE TSUNAMI THREAT HAS NOW LARGELY PASSED. HAZARDOUS TSUNAMI WAVES ARE NO LONGER EXPECTED. NO TSUNAMI THREAT."
    assert (_pronostico(varias), _pronostico(varias.split(". ", 1)[1])) == (CASI, FIN)


def test_un_final_del_ptwc_con_una_lista_larga_se_lee_entero():
    """Sintético: el resumen se corta a los 600 caracteres, y lo que sigue puede ser el Perú."""
    paises = " ".join(f"COASTS OF COUNTRY {n}." for n in range(60))
    assert _pronostico(f"{FINAL}\n\n  * {paises} HAZARDOUS TSUNAMI WAVES ARE POSSIBLE FOR PERU.") == AMENAZA_DICE


# --- Lo que hay alrededor: la lista llena y una fecha que no se lee ---------------------------------------------
def _reportes(n: int) -> list[dict]:
    """Reportes de daños del COEN posteriores al sismo (sintéticos): lo que llenó la lista el 25-12-2026."""
    return [{"id": f"r{k}", "feed": "indeci-coen", "title": f"Reporte complementario N° {k} - Lluvias intensas en Áncash",
             "link": f"https://portal.indeci.gob.pe/r{k}", "summary": "", "hazards": ["lluvias"], "places": [], "geo": None,
             "published": (SISMO + timedelta(hours=2, minutes=k)).isoformat(), "first_seen": SISMO.isoformat()} for k in range(n)]


def test_la_cancelacion_que_no_cabe_en_la_lista_termina_la_alerta(monkeypatch):
    llena = _reportes(sourcefeed.ALERTS_MAX + 5)
    monkeypatch.setattr(sourcefeed, "PAST_MIN", 0)  # sin lugares reservados para lo pasado: la lista queda llena
    # El sismo mayor de la semana no se recorta (``sourcefeed._counted``): se agrega uno más fuerte para que la cancelación sí.
    llena[0]["title"] = "Sismo de magnitud 9.1 a 10 km al O de Ica (sintético)"
    got = sourcefeed.alerts(_boletines("31-2025", 6) + llena, SISMO + timedelta(hours=6))
    assert not [a["url"] for a in got if a["url"].endswith("#31-2025-6")], "la lista no está llena: la prueba no mide nada"
    assert [a["url"] for a in got if a["phaseAtPublication"] == "en-curso"] == []


def test_un_boletin_numerado_sin_guion_no_deja_sin_leer_a_los_demas():
    """Sintético: «N° 33». Un solo título así detenía la lectura de los 213, y el sitio seguía con los de la edición anterior."""
    pagina = PAGINA.read_text(encoding="utf-8")
    todos, leidos = ({i["link"].split("#")[1]: i["title"] for i in H.parse_dhn(p.encode()).items} for p in (pagina, pagina.replace("31-2025-6", "33")))
    assert todos.pop("31-2025-6") and leidos.pop("33")
    assert leidos == todos and len(todos) == 212


def test_un_boletin_sin_fecha_lleva_la_de_su_sismo():
    pagina = PAGINA.read_text(encoding="utf-8")
    antes, resto = pagina.split("31-2025-5", 1)
    sin_dia = re.sub(r"El d[ií]a (?=\d)", "Fecha: ", resto, count=1, flags=re.I)
    items = H.parse_dhn(f"{antes}31-2025-5{sin_dia}".encode()).items
    assert sin_dia != resto
    fechas = {i["link"].rsplit("-", 1)[1]: i["published"] for i in items if "#31-2025-" in i["link"]}
    assert fechas == {str(n): SISMO.strftime("%Y-%m-%dT%H:%M:%SZ") for n in range(1, 7)}


@pytest.mark.parametrize("quake, ultimo", [("31-2025", 6), ("21-2024", 2)])
def test_las_dos_cancelaciones_reales_terminan_su_alerta(quake, ultimo):
    def rangos(n):
        return [(SV.severity("dhn-tsunamis", i["title"], i["summary"]) or {}).get("rank") for i in _boletines(quake, n) if i["link"].endswith(f"-{n}")]

    assert (rangos(ultimo - 1), rangos(ultimo)) == ([2], [0])
    for hasta, quedan in ((ultimo - 1, 1), (ultimo, 0)):
        notas = _boletines(quake, hasta)
        now = datetime.fromisoformat(notas[0]["published"].replace("Z", "+00:00")) + timedelta(hours=1)
        assert sum(a["phaseAtPublication"] == "en-curso" for a in sourcefeed.alerts(notas, now)) == quedan


def test_los_boletines_archivados_conservan_su_nivel():
    """Los 213 de la copia. Al estrenar las frases conocidas, 54 quedaban sin leer: el resumen corta el nombre del Centro Nacional de
    Alerta de Tsunamis, y dos dicen «litorial»."""
    cuenta = Counter((SV.severity("dhn-tsunamis", i["title"], i["summary"]) or {}).get("label") for i in H.parse_dhn(PAGINA.read_bytes()).items)
    assert cuenta == {"No genera tsunami": 188, None: 20, "Alerta de tsunami": 3, "Cancelación de la alerta de tsunami": 2}


def test_un_boletin_informativo_reemplazado_no_se_marca_como_terminado():
    """El boletín 1 («no genera tsunami») nunca estuvo en curso: al llegar el 5 sigue siendo el reporte que era."""
    uno, = [a for a in sourcefeed.alerts(_boletines("31-2025", 5), SISMO + timedelta(hours=1)) if a["url"].endswith("-1")]
    assert uno["kind"] == "reporte" and "ended" not in uno
