"""Un aviso de río rige hasta que el SENAMHI lo reemplaza o lo saca de su lista, no 72 horas fijas.

Hasta el 28-12-2026 el sitio dejaba cada aviso hidrológico «en curso» tres días: en la edición del 28-12 a las 02:20 UTC
seguían en rojo los N° 1964, 1970, 1974, 1978 y 1982 (Tumbes, Piura y Lambayeque), y la lista del SENAMHI de esa hora no
tenía ninguno en rojo. Se comprueba con las 23 copias reales de esa lista (rama ``data-archive``) y los boletines reales del
COEN del 23 al 28 de diciembre, corrida por corrida, como los lee y los guarda el sitio.
"""

import gzip
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from enso import boletin, documentos, geo, geo_overrides, news as N, observatory as O, rios, sourcefeed
from enso.fetch import Fetcher
from enso.news import FEED_BY_ID
from enso.textnorm import fold

REAL = json.loads(gzip.open(Path(__file__).parent / "fixtures" / "rios" / "2026-12-23-a-28.json.gz", "rt", encoding="utf-8").read())
CAPA = FEED_BY_ID[rios.CAPA]
RANGO = {"AMARILLO": 1, "NARANJA": 2, "ROJO": 3}


def _hora(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


def _anotada(numeros, hora: str) -> dict:
    """El estado que deja una lista entera leída a esa hora."""
    return {"id": rios.CAPA, "seen": {str(n): hora for n in numeros}, "listedAt": hora}


SIN_RESPUESTA = (None, b"", "", "ConnectTimeout: timed out")


def _lee(capa, now: datetime, copia: str = "", espejo=None) -> tuple[list[dict], list[dict]]:
    """Las notas y el estado del feed con esa respuesta del GeoServer (``None``: no respondió). ``copia``: la trajo un
    recolector a esa hora. ``espejo``: lo que responde entonces la copia del INDECI (GEOSINPAD)."""
    got = (200, json.dumps(capa).encode(), "application/json", "") if capa else SIN_RESPUESTA
    otro = (200, json.dumps(espejo).encode(), "application/json", "") if espejo else SIN_RESPUESTA
    got += ({"channel": "relay-n8n", "copyAt": copia},) if copia else ()
    found, status, _ = N.collect(lambda url: got if url == CAPA.url else otro, now, feeds=[CAPA])
    return found, status


def _coen(now: datetime) -> list[dict]:
    """Los boletines del COEN vistos hasta entonces, con lo que se leyó de su PDF (``documentos.apply``)."""
    notas = [dict(c) for c in REAL["coen"] if _hora(c["first_seen"]) <= now]
    documentos.apply(notas, REAL["pdf"])
    return notas


def _corridas(lecturas=REAL["lecturas"]):
    """Cada lectura con lo que el sitio sabía entonces: ``(hora, capa, historico, estados)``."""
    historico, antes = [], []
    for x in lecturas:
        now = _hora(x["leida"])
        found, estados = _lee(x["capa"], now)
        rios.hereda_lista(estados, {"feeds": antes})
        historico = historico + N.new_lines(historico, found)
        yield now, x["capa"], historico + _coen(now), estados
        antes = estados


def _en_curso(notas, estados, now) -> dict[int, set]:
    """Número → niveles con los que el sitio lo muestra en curso, sea de la capa o del COEN."""
    out: dict[int, set] = {}
    for a in sourcefeed.alerts(notas, now, None, None, estados):
        n = rios.numero(a["title"])
        if n is not None and a["phaseAtPublication"] == "en-curso":
            out.setdefault(n, set()).add((a["severity"] or {}).get("rank", 0))
    return out


def _filas(capa) -> dict[int, dict]:
    return {f["properties"]["num_aviso"]: f["properties"] for f in capa["features"]}


def _vigencias(notas, now) -> set[int]:
    """Los que el COEN imprime con una vigencia que aún no termina, leída aquí del texto y sin ``severity``."""
    out = set()
    for i in notas:
        m = re.search(r"N° (\d+) del SENAMHI: .*al (\d+)-(\d+)-(\d+) \((\d+):00 h\)\)$", i["title"])
        if m:
            n, d, mes, a, h = map(int, m.groups())
            if now <= datetime(a, mes, d, tzinfo=timezone.utc) + timedelta(hours=h + 5):
                out.add(n)
    return out


def _solo_del_coen(notas, now) -> set[int]:
    """Los que nunca salieron en la capa y cuyo boletín no dice río, estación ni vigencia: no se sabe qué los reemplaza, y
    duran las 24 horas de cualquier aviso del COEN (T190)."""
    capa = {rios.numero(i["title"]) for i in notas if i["feed"] == rios.CAPA}
    return {n for i in notas if (n := rios.numero(i["title"])) and n not in capa and " río " not in i["title"]
            and now - _hora(i["published"]) <= timedelta(hours=24)}


#: La lectura vacía tiene su propia prueba.
LLENAS = [c for c in _corridas() if c[1]["features"]]


@pytest.mark.parametrize("caso", LLENAS, ids=lambda c: c[0].strftime("%d-%H%M"))
def test_en_cada_lectura_real_rigen_los_de_la_lista_con_su_nivel(caso):
    now, capa, notas, estados = caso
    filas, rigen = _filas(capa), _en_curso(notas, estados, now)
    assert {n: r for n, r in rigen.items() if n in filas} == {n: {RANGO[p["color_text"]]} for n, p in filas.items()}


@pytest.mark.parametrize("caso", LLENAS, ids=lambda c: c[0].strftime("%d-%H%M"))
def test_en_cada_lectura_real_no_rige_ninguno_que_ya_salio(caso):
    now, capa, notas, estados = caso
    filas = _filas(capa)
    fuera = set(_en_curso(notas, estados, now)) - set(filas)
    assert fuera <= _vigencias(notas, now) | _solo_del_coen(notas, now), "sigue en curso uno que ya salió de la lista"
    nombres = " · ".join(fold(i["title"]) for i in notas if rios.numero(i["title"]) in fuera)
    assert not [p["nom_estacion"] for p in filas.values() if fold(p["nom_estacion"]) in nombres], "dos avisos de una estación"


def _ultima():
    return list(_corridas())[-1]


def test_la_edicion_del_28_de_diciembre_no_deja_ningun_rio_en_rojo():
    now, _, notas, estados = _ultima()
    assert {n for n, r in _en_curso(notas, estados, now).items() if 3 in r} == set()
    reemplazado = next(a for a in sourcefeed.alerts(notas, now, None, None, estados) if rios.numero(a["title"]) == 1978)
    assert reemplazado["note"] == "Terminó: lo reemplazó el aviso N° 1995, de la misma estación."
    assert (reemplazado["phaseAtPublication"], reemplazado["ended"], reemplazado["severity"]["rank"]) == ("terminado", True, 3)


def _publicados(caso):
    """Los avisos hidrológicos que se publicaron en esa lectura."""
    now, _, notas, estados = caso
    return [a for a in sourcefeed.alerts(notas, now, None, None, estados) if rios.numero(a["title"]) is not None]


@pytest.mark.parametrize("caso", LLENAS, ids=lambda c: c[0].strftime("%d-%H%M"))
def test_ningun_aviso_de_rio_cuenta_como_dano_y_el_boletin_dice_la_misma_fase(caso):
    """Un aviso terminado salía como «reporte de daños» y el Boletín lo sumaba a las emergencias que reportó el INDECI
    (de 13 a 15 en la edición del 28-12). El Boletín lee la fase por su cuenta: tiene que ser la misma."""
    now, filas = caso[0], _publicados(caso)
    activos, danos, _ = boletin.events({"groups": [{"id": "alertas", "items": filas}]}, now)
    assert danos == []
    assert [boletin.phase(a, now) for a in filas] == [a["phaseAtPublication"] for a in filas]
    assert len(activos) == [a["phaseAtPublication"] for a in filas].count("en-curso") > 0


def test_uno_que_sigue_en_la_lista_no_se_apaga_a_las_72_horas_ni_a_los_siete_dias():
    now, _, notas, estados = _ultima()
    assert _en_curso(notas, estados, now)[1951] == {1}  # medido el 23-12 a las 11:00 UTC: 111 horas
    primera = REAL["lecturas"][0]  # el N° 1924, del 14-12, seguía en la lista el 23-12
    found, estados = _lee(primera["capa"], _hora(primera["leida"]))
    assert 1924 in _en_curso(found, estados, _hora(primera["leida"]))


def test_una_lista_vacia_o_que_no_respondio_no_apaga_ni_enciende_nada():
    casos = {c[0].isoformat(): c for c in _corridas()}
    antes, vacia = casos["2026-12-24T22:31:54+00:00"], casos["2026-12-25T01:39:17+00:00"]
    assert vacia[1]["features"] == [] and set(_en_curso(*vacia[2:], vacia[0])) == set(_en_curso(*antes[2:], antes[0])) == {1955, 1951}
    now, _, notas, estados = _ultima()
    caida = now + timedelta(hours=9)
    _, sin_leer = _lee(None, caida)
    rios.hereda_lista(sin_leer, {"feeds": estados})
    assert _en_curso(notas, sin_leer, caida) == _en_curso(notas, estados, now)
    assert _en_curso(notas, sin_leer, now + timedelta(hours=23.9)) and not _en_curso(notas, sin_leer, now + timedelta(hours=24.1))


def test_los_que_quedan_sin_confirmar_dicen_cuando_se_leyeron():
    """El Boletín lo usa si se corrige uno: un rojo leído después de la comprobación no es el error (``enso.correcciones``)."""
    now, _, notas, estados = _ultima()
    tarde = [a for a in sourcefeed.alerts(notas, now + timedelta(hours=24.1), None, None, estados) if a.get("unread")]
    assert tarde and {_hora(a["readAt"]) for a in tarde} == {now.replace(microsecond=0)}
    assert not [a for a in sourcefeed.alerts(notas, now, None, None, estados) if "readAt" in a]


def _sin_1964(capa, como: str):
    """La lectura con la fila del N° 1964, rojo, dañada; o sin ella, y el total del GeoServer dice que falta una."""
    filas = [f for f in capa["features"] if f["properties"]["num_aviso"] != 1964]
    suya, = [f for f in capa["features"] if f["properties"]["num_aviso"] == 1964]
    rota = {"sin número": [{**suya, "properties": {**suya["properties"], "num_aviso": None}}],
            "fila vacía": [{**suya, "properties": {}}], "falta la fila": [], "se la sacó": []}[como]
    return {**capa, "features": filas + rota, "totalFeatures": len(filas) + (como != "se la sacó")}


@pytest.mark.parametrize("como, sigue", [("sin número", True), ("fila vacía", True), ("falta la fila", True), ("se la sacó", False)])
def test_una_lista_que_no_llego_entera_no_termina_a_los_que_le_faltan(como, sigue):
    """La lectura real del 25-12 a las 11:31, dos horas después y con la fila del rojo del río Chira ilegible: el sitio decía
    «el SENAMHI ya no lo tenía en su lista», y no era cierto."""
    now, capa, notas, antes = _corrida("2026-12-25T11:31")
    luego = now + timedelta(hours=2)
    found, estados = _lee(_sin_1964(capa, como), luego)
    assert bool(estados[0].get("truncated")) is sigue  # queda anotado: si se repite, abre una incidencia (``persistent``)
    assert "listedAt" not in estados[0] if sigue else estados[0]["listedAt"]
    rios.hereda_lista(estados, {"feeds": antes})
    assert (_en_curso(notas + N.new_lines(notas, found), estados, luego).get(1964) == {3}) is sigue


@pytest.mark.parametrize("hora", ["basura", "2026-12-25T12:00:00", None])
def test_la_copia_de_un_recolector_sin_una_hora_que_se_lea_da_los_avisos_y_no_vale_de_lista(hora):
    """No se sabe de cuándo es: sus avisos se leen, y sigue mandando la lista anterior."""
    now, capa, _, antes = _corrida("2026-12-25T11:31")
    got = (200, json.dumps(capa).encode(), "application/json", "", {"channel": "relay-n8n", "copyAt": hora})
    found, estados, _ = N.collect(lambda url: got if url == CAPA.url else SIN_RESPUESTA, now + timedelta(hours=2), feeds=[CAPA])
    assert len(found) == len(capa["features"]) and not {"seen", "listedAt"} & set(estados[0])
    rios.hereda_lista(estados, {"feeds": antes})
    assert rios.lecturas(estados) == rios.lecturas(antes)


@pytest.mark.parametrize("dias, esta", [(59, True), (61, False)])
def test_un_numero_de_la_lista_es_el_aviso_de_estos_dos_meses_y_no_el_del_anio_anterior(dias, esta):
    hora = _hora("2026-12-28T02:33:20+00:00")
    leida, cuando = rios.Lecturas({1995: hora}, hora), (hora - timedelta(days=dias)).isoformat()
    assert rios.en_lista(rios.CAPA, "SENAMHI · aviso hidrológico N° 1995 (nivel naranja): río Chira", cuando, leida) is esta


def test_el_boletin_de_un_aviso_que_ya_termino_no_va_dentro_de_nada():
    """El N° 1978 terminó: su fila de la capa y su boletín se ven como lo que son, dos entradas terminadas."""
    _, _, notas, _ = caso = _ultima()
    suyos = [a for a in _publicados(caso) if rios.numero(a["title"]) == 1978]
    assert sorted(a["source"] for a in suyos) == ["news-indeci-coen", f"news-{rios.CAPA}"]
    assert not any(a.get("copies") for a in suyos)


def test_el_que_falta_en_la_lista_rige_hasta_la_vigencia_que_imprime_el_indeci():
    """El N° 1986 del río Chira (del 27-12 a las 00:00 al 28-12 a las 00:00) nunca salió en la capa."""
    now, capa, notas, estados = next(c for c in _corridas() if c[0].isoformat() == "2026-12-27T11:47:23+00:00")
    notas = notas + [i for i in _coen(now + timedelta(days=1)) if "N° 1986 " in i["title"]]
    assert 1986 not in _filas(capa) and _en_curso(notas, estados, now)[1986] == {2}
    fin = datetime(2026, 12, 28, 5, tzinfo=timezone.utc)
    assert 1986 in _en_curso(notas, estados, fin)
    assert 1986 not in _en_curso(notas, estados, fin + timedelta(minutes=1))


def test_un_pdf_con_la_plantilla_sin_llenar_no_borra_la_vigencia():
    """El PDF del N° 1989 trae «VIGENCIA: [Vigencia]»; el RSS, del 27-12 a las 04:00 a las 10:00."""
    crudo, = [c for c in REAL["coen"] if "N° 1989 " in c["title"]]
    assert REAL["pdf"][crudo["link"]]["when"] == "[Vigencia]"
    leido, = [i for i in _coen(_ultima()[0]) if "N° 1989 " in i["title"]]
    assert leido["title"] == crudo["title"]
    assert "Vigencia: del 27-12-2026 (04:00 h) al 27-12-2026 (10:00 h). " in leido["summary"]
    assert "PDF del COEN: amarillo." in leido["summary"]


def test_la_hora_de_la_medicion_decide_cual_es_el_ultimo():
    """El mismo 24-12 hubo un rojo a las 16:00 UTC (N° 1956) y un naranja a las 19:00 (N° 1957) en la estación Simón
    Rodríguez; la hora se perdía al leer la capa."""
    now, _, notas, _ = next(c for c in _corridas() if c[0].isoformat() == "2026-12-24T20:36:33+00:00")
    horas = {rios.numero(i["title"]): i["published"] for i in notas if i["feed"] == rios.CAPA}
    assert (horas[1956], horas[1957]) == ("2026-12-24T16:00:00Z", "2026-12-24T19:00:00Z")
    rigen = _en_curso(notas, None, now)  # sin lista: decide la medición
    assert 1956 not in rigen and rigen[1957] == {2}


def test_el_boletin_del_coen_que_repite_un_aviso_va_dentro_de_el():
    now, _, notas, estados = _ultima()
    filas = [a for a in sourcefeed.alerts(notas, now, None, None, estados) if rios.numero(a["title"]) == 1995]
    assert [a["source"] for a in filas] == ["news-senamhi-hidrologicos"]
    assert [c["institution"] for c in filas[0]["copies"]] == ["INDECI"]


def _sin_red(req):
    raise httpx.ConnectTimeout("timed out", request=req)


@pytest.mark.parametrize("corrida", ["con noticias", "sin noticias"])
def test_si_el_senamhi_no_responde_vale_la_lista_de_la_publicacion_anterior(corrida, tmp_path, monkeypatch):
    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(**{**kw, "transport": httpx.MockTransport(_sin_red)}))
    monkeypatch.setattr(N, "FEEDS", [CAPA])
    antes = _anotada([1951, 1995], "2026-12-28T02:33:20+00:00")
    (tmp_path / "news").mkdir()
    (tmp_path / "news" / "feeds.json").write_text(json.dumps({"feeds": [antes], "history": {"items": 0}}), encoding="utf-8")
    (tmp_path / "news" / "items.jsonl").write_text("", encoding="utf-8")
    caido, log, now = Fetcher(polite_delay=0), O.EventLog(), _hora("2026-12-28T13:00:00+00:00")
    prev = O.PreviousPublication(str(tmp_path), caido)
    if corrida == "con noticias":
        estados = O.acquire_news(caido, None, prev, log, now, None)["feeds"]["feeds"]
    else:
        estados = O._previous_alerts(caido, None, True, prev, log)[1]
    hora = _hora("2026-12-28T02:33:20+00:00")
    assert rios.lecturas(estados) == rios.Lecturas({1951: hora, 1995: hora}, hora)


def test_una_lista_leida_ahora_no_la_pisa_la_anterior():
    leida = rios.lecturas(_estado([_anotada([1995], "2026-12-28T02:33:20+00:00")], [_anotada([1978], "2026-12-27T02:28:15+00:00")]))
    assert leida.lista == _hora("2026-12-28T02:33:20+00:00")
    assert leida.lo_tenia(1995) and not leida.lo_tenia(1978)


def test_dos_estaciones_de_un_distrito_no_se_reemplazan():
    """El Tigre (rojo) y Cabo Inga (amarillo, medido después) están en San Jacinto, Tumbes."""
    now, _, notas, estados = next(c for c in _corridas() if c[0].isoformat() == "2026-12-26T14:23:29+00:00")
    rigen = _en_curso(notas, estados, now)
    assert (rigen[1974], rigen[1979]) == ({3}, {1})


def test_el_numero_de_otro_anio_no_revive():
    titulo = "SENAMHI · aviso hidrológico N° 7 (nivel rojo): situación actual del caudal del río Chira - estación La Ardilla"
    leida = rios.Lecturas({7: datetime(2027, 1, 3, tzinfo=timezone.utc)}, datetime(2027, 1, 3, tzinfo=timezone.utc))
    assert rios.en_lista(rios.CAPA, titulo, "2027-01-02T10:00:00+00:00", leida)
    assert not rios.en_lista(rios.CAPA, titulo, "2026-01-02T10:00:00+00:00", leida)


# --- Lo que hallaron las revisiones del 28-12: cuatro maneras de apagar un rojo que seguía vigente ----------------------
def _corrida(iso: str) -> tuple:
    return next(c for c in _corridas() if c[0].isoformat().startswith(iso))


def _estado(estados, antes) -> list[dict]:
    rios.hereda_lista(estados, {"feeds": antes})
    return estados


def test_la_copia_vieja_de_un_recolector_no_pisa_una_lista_mas_nueva():
    now, _, notas, estados = _corrida("2026-12-25T11:31")
    vieja = _corrida("2026-12-25T10:32")
    assert _en_curso(notas, estados, now)[1964] == {3} and 1964 not in _filas(vieja[1])
    luego = now + timedelta(hours=2)
    _, con_copia = _lee(vieja[1], luego, copia=vieja[0].isoformat())
    assert rios.lecturas(con_copia).lista == vieja[0]
    rigen = _en_curso(notas, _estado(con_copia, estados), luego)
    assert rigen[1964] == {3} and rigen == _en_curso(notas, estados, now)  # tampoco los que están en las dos


def test_la_copia_vieja_tampoco_enciende_un_rojo_que_ya_bajo():
    now, _, notas, estados = _corrida("2026-12-27T11:47")
    vieja = _corrida("2026-12-27T02:28")
    assert 1978 in _filas(vieja[1]) and 1978 not in _en_curso(notas, estados, now)
    luego = now + timedelta(hours=2)
    _, con_copia = _lee(vieja[1], luego, copia=vieja[0].isoformat())
    assert 1978 not in _en_curso(notas, _estado(con_copia, estados), luego)


def test_uno_que_solo_trae_una_copia_vieja_nace_terminado_si_una_lista_posterior_no_lo_tiene():
    """El mismo caso si el sitio nunca había visto el N° 1978: lo conoce hoy por una copia de anoche, y hace dos horas la
    lista ya no lo tenía."""
    now, _, notas, estados = _corrida("2026-12-27T11:47")
    vieja, luego = _corrida("2026-12-27T02:28"), now + timedelta(hours=2)
    otras = [i for i in notas if rios.numero(i["title"]) != 1978]
    found, con_copia = _lee(vieja[1], luego, copia=vieja[0].isoformat())
    nuevas = N.new_lines(otras, found)
    assert 1978 in {rios.numero(i["title"]) for i in nuevas}
    assert _notas_de(otras + nuevas, _estado(con_copia, estados), luego)[1978][0] == "terminado"


def test_un_aviso_mas_viejo_no_reemplaza_a_uno_nuevo_por_tener_solo_el_dia():
    """El histórico de antes del 28-12 y la copia del INDECI guardan el día a mediodía de Lima: el N° 1963 «medido» a las
    17:00 UTC parecía posterior al N° 1964, rojo, medido a las 10:00."""
    now, _, notas, estados = _corrida("2026-12-25T11:31")
    solo_dia = [{**i, "published": i["published"][:10] + "T17:00:00Z"} if i["feed"] == rios.CAPA and rios.numero(i["title"]) < 1964
                else i for i in notas]
    horas = {rios.numero(i["title"]): i["published"] for i in solo_dia if i["feed"] == rios.CAPA}
    assert horas[1963] > horas[1964]
    for leida in (estados, None):
        assert _en_curso(solo_dia, leida, now)[1964] == {3}


CUATRO = json.loads(gzip.open(Path(__file__).parent / "fixtures" / "rios" / "2026-12-04-geosinpad.json.gz", "rt", encoding="utf-8").read())


def _cuatro():
    """La lectura del 4-12 como si la lista fuera la del SENAMHI (llegó por la copia del INDECI)."""
    now = _hora(CUATRO["leida"])
    found, estados = _lee(None, now, espejo=CUATRO["capa"])
    return now, found, [{**estados[0], **_anotada(_numeros(CUATRO["capa"]), now.isoformat())}]


def test_un_aviso_sin_nivel_leido_no_apaga_un_rojo_que_sigue_en_la_lista():
    """4-12-2026: el INDECI difundió el N° 1791 del río Chira a las 01:05 UTC y su PDF, donde va el nivel, aún no se leía;
    a las 02:44 la lista seguía con el N° 1781 en rojo."""
    now, found, estados = _cuatro()
    rigen = _en_curso(found + CUATRO["coen"], estados, now)
    assert rigen[1781] == {3} and rigen[1791] == {0}
    assert 1781 in _en_curso(found + CUATRO["coen"], None, now)


def test_un_boletin_anterior_a_la_lista_no_apaga_lo_que_la_lista_tiene_en_curso():
    """El mismo caso con el nivel del N° 1791 ya leído (sintético): la lista, leída después, manda y se ven los dos."""
    now, found, estados = _cuatro()
    leido = [{**i, "summary": i["summary"] + " Umbral de la estación según el PDF del COEN: naranja."} for i in CUATRO["coen"]]
    rigen = _en_curso(found + leido, estados, now)
    assert (rigen[1781], rigen[1791]) == ({3}, {2})


def test_un_boletin_posterior_a_la_lista_reemplaza_a_uno_que_estaba_en_ella():
    """23-12-2026, río Chira: la lista de las 12:32 UTC tenía el N° 1950 en amarillo; el COEN difundió el N° 1952, naranja, a
    las 13:29. Si a las 14:30 la lista no responde, rige el naranja solo."""
    _, _, notas, estados = _corrida("2026-12-23T12:32")
    luego = _hora("2026-12-23T14:30:00+00:00")
    _, caida = _lee(None, luego)
    nuevo = [i for i in _coen(_ultima()[0]) if rios.numero(i["title"]) == 1952]
    assert _en_curso(notas, _estado(caida, estados), luego)[1950] == {1}
    rigen = _en_curso(notas + nuevo, _estado(caida, estados), luego)
    assert rigen[1952] == {2} and 1950 not in rigen
    # Sintético: ya lo había difundido antes de esa lectura, y lo repite después. Vale el último boletín.
    antes = {**nuevo[0], "id": "antes", "link": nuevo[0]["link"] + "?1", "published": "2026-12-23T11:00:00+00:00",
             "first_seen": "2026-12-23T11:00:00+00:00"}
    assert 1950 in _en_curso([*notas, antes], _estado(caida, estados), luego)
    assert 1950 not in _en_curso([*notas, antes, *nuevo], _estado(caida, estados), luego)


def test_una_vigencia_de_otro_anio_no_deja_un_aviso_en_curso_un_anio():
    """Sintético: el N° 1986, que nunca estuvo en la lista, con la vigencia de 2027. Le queda el plazo de su fuente."""
    now = _hora("2026-12-27T11:47:23+00:00")
    bien, = [i for i in _coen(now + timedelta(days=1)) if rios.numero(i["title"]) == 1986]
    mal = {**bien, **{k: bien[k].replace("27-12-2026", "27-12-2027").replace("28-12-2026", "28-12-2027") for k in ("title", "summary")}}
    assert mal["title"] != bien["title"]
    fila, = sourcefeed.alerts([mal], now)
    assert fila["phaseAtPublication"] == "en-curso" and not fila["valid"]
    assert not _en_curso([mal], None, _hora(bien["published"]) + timedelta(hours=24, minutes=1))


@pytest.mark.parametrize("hora", ["17:30", "20:30"])
def test_un_rojo_del_dia_que_trae_la_copia_del_indeci_no_nace_terminado(hora):
    """Sintético: el SENAMHI responde por la tarde y después cae; la copia del INDECI, que da solo el día, trae un rojo nuevo
    (N° 2001). La lista de la tarde no lo tenía, y no se sabe si es posterior: sigue. La lista del día
    siguiente ya puede decir que terminó."""
    _, _, notas, _ = _corrida("2026-12-25T11:31")
    capa = {**CUATRO["capa"], "features": [
        {**f, "attributes": {**f["attributes"], "NUM_AVISO": 2001, "FECHA_HORA": "25-DIC-26"}} for f in CUATRO["capa"]["features"]
        if f["attributes"]["NUM_AVISO"] == 1781]}
    lista = [_anotada([1964], f"2026-12-25T{hora}:00+00:00")]
    luego = _hora("2026-12-25T23:00:00+00:00")
    nuevo, _ = _lee(None, luego, espejo=capa)
    assert _en_curso([*notas, *nuevo], lista, luego)[2001] == {3}
    lista = [_anotada([1964], "2026-12-26T11:00:00+00:00")]
    assert 2001 not in _en_curso([*notas, *nuevo], lista, _hora("2026-12-26T11:05:00+00:00"))


def test_la_copia_del_indeci_no_es_la_lista_del_senamhi():
    """La copia (GEOSINPAD) va atrasada y no dice cuánto: aquí responde con su lista del 4-12 dos horas y un día después de
    leer la del SENAMHI. No apaga ni enciende nada, ni se presenta como «la lista del SENAMHI»: el N° 1781, rojo del 2-12, no
    vuelve, y los rojos ya bajados no dicen que el SENAMHI se leyó hoy."""
    now, _, notas, estados = _corrida("2026-12-25T11:31")
    for horas in (2, 25):
        luego = now + timedelta(hours=horas)
        viejas, del_espejo = _lee(None, luego, espejo=CUATRO["capa"])
        _, caida = _lee(None, luego)
        assert set(del_espejo[0]["mirror"]) == set(map(str, _numeros(CUATRO["capa"])))  # se leyó: no es la lista de hoy
        assert rios.lecturas(_estado(del_espejo, estados)).lista == rios.lecturas(estados).lista
        sin_copia = _en_curso(notas, _estado(caida, estados), luego)
        assert _en_curso(notas + viejas, _estado(del_espejo, estados), luego) == sin_copia
        assert 1781 not in sin_copia
    assert not rios.lecturas(_estado(_lee(None, now, espejo=CUATRO["capa"])[1], [])).lista


def _numeros(capa) -> list[int]:
    return [f["attributes"]["NUM_AVISO"] for f in capa["features"]]


@pytest.mark.parametrize("numero, bien, mal", [
    (1995, "del 27-12-2026", "del 27-12-2025"),
    (1995, "al 28-12-2026", "al 28-12-2027"),
    (1986, "del 27-12-2026 (00:00 h) al 28-12-2026", "del 27-12-2027 (00:00 h) al 28-12-2027"),
])
def test_un_anio_mal_escrito_en_un_boletin_no_apaga_ni_alarga_ningun_aviso(numero, bien, mal):
    """Sintético: el año cambiado en la vigencia de boletines reales (N° 1995 y N° 1986, río Chira)."""
    now, _, notas, estados = _ultima()
    antes = _en_curso(notas, estados, now)
    malas = [{**i, "title": i["title"].replace(bien, mal), "summary": i["summary"].replace(bien, mal)}
             if i["feed"].startswith("indeci") and rios.numero(i["title"]) == numero else i for i in notas]
    assert malas != notas, "la prueba no cambió ningún boletín"
    assert _en_curso(malas, estados, now) == antes
    for a in sourcefeed.alerts(malas, now, None, None, estados):
        assert (a.get("currentHours") or 0) < 24 * 30, a["title"]


def test_sin_leer_la_lista_un_dia_rige_la_vigencia_impresa_si_es_mas_larga():
    """Sintético: la vigencia del N° 1995 llevada a tres días, que es la más larga que ha impreso el INDECI."""
    now, _, notas, estados = _ultima()
    largo = [{**i, **{k: re.sub(r"al \d+-12-2026 \(\d+:00 h\)", "al 30-12-2026 (07:00 h)", i[k]) for k in ("title", "summary")}}
             if i["feed"].startswith("indeci") and rios.numero(i["title"]) == 1995 else i for i in notas]
    luego = now + timedelta(hours=25)
    assert 1995 not in _en_curso(notas, estados, luego) and _en_curso(largo, estados, luego)[1995] == {2}
    assert 1995 not in _en_curso(largo, estados, datetime(2026, 12, 30, 13, tzinfo=timezone.utc))


def _otro_boletin(i: dict, horas: int, hasta: str) -> dict:
    """El mismo aviso en otro boletín del COEN, publicado ``horas`` después y con otro fin de vigencia (sintético)."""
    titulo = re.sub(r" al \d+-\d+-\d+ \(\d+:00 h\)", f" al {hasta}", i["title"])
    sale = (_hora(i["published"]) + timedelta(hours=horas)).isoformat()
    return {**i, "id": f"otro{horas}", "link": f"{i['link']}?{horas}", "title": titulo, "published": sale, "first_seen": sale}


@pytest.mark.parametrize("al_reves", [False, True], ids=["nuevo-primero", "viejo-primero"])
def test_de_dos_boletines_del_mismo_aviso_vale_la_vigencia_del_ultimo(al_reves):
    """Sintético: el INDECI repite el N° 1986 con una vigencia más larga. Con la del boletín viejo se apagaba antes."""
    now, _, notas, estados = _ultima()
    viejo = next(i for i in notas if rios.numero(i["title"]) == 1986 and i["feed"] != rios.CAPA)
    otros = [i for i in notas if rios.numero(i["title"]) not in (1986, 1995)]
    nuevo = _otro_boletin(viejo, 6, "30-12-2026 (00:00 h)")
    par = [viejo, nuevo] if al_reves else [nuevo, viejo]
    luego = _hora("2026-12-29T12:00:00+00:00")
    assert 1986 not in _en_curso([*otros, viejo], estados, luego)
    assert 1986 in _en_curso([*otros, *par], estados, luego)


def test_un_boletin_que_llega_despues_de_su_vigencia_no_se_ve_en_curso():
    """Sintético: el N° 1989 (hasta las 15:00 UTC) difundido a las 15:30. Con ``currentHours`` 0 las vistas leían 24 horas."""
    now = datetime(2026, 12, 27, 16, tzinfo=timezone.utc)
    tarde = [{**i, "published": "2026-12-27T15:30:00+00:00"} for i in _coen(_ultima()[0]) if rios.numero(i["title"]) == 1989]
    fila, = sourcefeed.alerts(tarde, now)
    assert fila["currentHours"] > 0
    assert (fila["phaseAtPublication"], boletin.phase(fila, now)) == ("terminado", "terminado")


def test_en_enero_el_numero_uno_reemplaza_al_ultimo_de_diciembre():
    """Sintético: el SENAMHI vuelve a numerar cada enero."""
    def aviso(n, nivel, cuando):
        return {"id": f"a{n}", "feed": rios.CAPA, "title": f"SENAMHI · aviso hidrológico N° {n} (nivel {nivel}): situación actual del "
                "caudal del río Chira, estación La Ardilla", "summary": "", "link": f"https://x/{n}", "published": cuando,
                "first_seen": cuando, "hazards": ["inundacion"], "places": [], "geo": None}
    dos = [aviso(2050, "rojo", "2026-12-31T20:00:00Z"), aviso(3, "amarillo", "2027-01-01T08:00:00Z")]
    assert _en_curso(dos, None, _hora("2027-01-01T10:00:00+00:00")) == {3: {1}}


def _notas_de(notas, estados, now) -> dict[int, tuple[str, str]]:
    return {rios.numero(a["title"]): (a["phaseAtPublication"], a.get("note", ""))
            for a in sourcefeed.alerts(notas, now, None, None, estados) if rios.numero(a["title"]) is not None}


def test_cada_aviso_dice_hasta_cuando_rige_o_por_que_termino():
    """«Mi zona» mostraba un aviso medido hace cinco días sin decir por qué seguía allí, y uno de INDECI sin su vigencia."""
    now, _, notas, estados = _ultima()
    dice = _notas_de(notas, estados, now)
    lista = "El SENAMHI lo tenía en su lista pública de avisos hidrológicos el 27-12 a las 21:33 h"
    impresa = "El INDECI le dio vigencia hasta el 28-12 a las 11:00 h."
    assert dice[1951] == ("en-curso", f"{lista}.")
    assert dice[1995] == ("en-curso", f"{lista}. {impresa}")
    assert dice[1989] == ("terminado", "Terminó: el INDECI le dio vigencia hasta el 27-12 a las 10:00 h.")
    luego = _notas_de(notas, estados, now + timedelta(hours=30))  # la lista no se volvió a leer
    assert luego[1995] == ("reciente", f"{lista}; desde entonces no se pudo leer esa lista. {impresa}")


def test_un_recolector_con_el_reloj_adelantado_no_apaga_los_rojos_que_llegan_despues():
    """La copia dice que es de mañana: esa lista ganaba a las lecturas siguientes y el N° 1964, rojo nuevo, salía terminado."""
    antes, now = _corrida("2026-12-25T10:32"), _corrida("2026-12-25T11:31")
    _, adelantada = _lee(antes[1], antes[0], copia=(antes[0] + timedelta(days=1)).isoformat())
    assert rios.lecturas(adelantada).lista == antes[0]
    _, ahora = _lee(now[1], now[0])
    assert _en_curso(now[2], _estado(ahora, adelantada), now[0])[1964] == {3}


def test_un_rojo_nuevo_en_una_respuesta_cortada_no_termina_por_faltar_en_la_lista_anterior():
    """24-12-2026: el N° 1956 (rojo, medido a las 16:00 UTC) llega en una respuesta cortada, que no vale como lista. La que
    vale es la anterior, leída antes de esa medición: que no lo tenga no dice nada."""
    antes, now = _corrida("2026-12-24T12:40"), _corrida("2026-12-24T17:34")
    assert 1956 in _filas(now[1]) and 1956 not in _filas(antes[1])
    _, cortada = _lee(now[1], now[0])
    del cortada[0]["listedAt"]
    assert _en_curso(now[2], _estado(cortada, antes[3]), now[0])[1956] == {3}


def _falta_una(capa, *sin: int) -> dict:
    """La misma respuesta sin esos avisos y con el total del GeoServer una fila por encima de las que trae."""
    filas = [f for f in capa["features"] if f["properties"]["num_aviso"] not in sin]
    return {**capa, "features": filas, "totalFeatures": len(filas) + 1}


@pytest.mark.parametrize("despues", ["no responde", "copia de antes", "copia sin hora", "otra incompleta, sin él"])
def test_un_rojo_que_llego_tarde_no_termina_por_faltar_en_una_lista_de_antes(despues):
    """25-12-2026: el N° 1964, rojo, se midió a las 10:00 UTC, faltaba en la lista de las 10:32 y estaba en la de las 11:31.
    Si esa respuesta llega incompleta (sintético), no reemplaza a la lista; a las 13:01, con otra respuesta que tampoco sirve,
    el sitio lo daba por terminado: «el SENAMHI ya no lo tenía […] el 25-12 a las 05:32 h», una hora antes de verlo en ella."""
    antes, now = _corrida("2026-12-25T10:32"), _corrida("2026-12-25T11:31")
    assert 1964 not in _filas(antes[1]) and 1964 in _filas(now[1])
    luego = now[0] + timedelta(minutes=90)
    _, estados = _lee(_falta_una(now[1]), now[0])
    _estado(estados, antes[3])
    sigue = {"no responde": lambda: _lee(None, luego), "copia de antes": lambda: _lee(antes[1], luego, copia=antes[0].isoformat()),
             "copia sin hora": lambda: _lee(antes[1], luego, copia="basura"),
             "otra incompleta, sin él": lambda: _lee(_falta_una(now[1], 1964), luego)}[despues]()[1]
    assert _en_curso(now[2], _estado(sigue, estados), luego)[1964] == {3}


def test_un_rojo_que_solo_trajo_una_copia_sin_hora_no_termina_por_la_lista_de_antes():
    """No se sabe si la copia es de antes o de después de la lista: sigue hasta que otra lista entera salga sin él."""
    antes, now = _corrida("2026-12-25T10:32"), _corrida("2026-12-25T11:31")
    _, estados = _lee(now[1], now[0], copia="basura")
    assert _en_curso(now[2], _estado(estados, antes[3]), now[0])[1964] == {3}
    luego = now[0] + timedelta(hours=1)
    _, entera = _lee({**now[1], **_falta_una(now[1], 1964), "totalFeatures": len(now[1]["features"]) - 1}, luego)
    assert 1964 not in _en_curso(now[2], _estado(entera, estados), luego)


def test_en_una_respuesta_incompleta_siguen_los_que_trae_aunque_nunca_se_leyo_una_entera():
    """El N° 1924, medido nueve días antes y aún en la lista del 23-12: por su plazo de 72 horas no se vería."""
    primera = REAL["lecturas"][0]
    now = _hora(primera["leida"])
    found, estados = _lee(_falta_una(primera["capa"]), now)
    assert "listedAt" not in estados[0] and 1924 in _en_curso(found, estados, now)


def test_de_cada_aviso_se_recuerda_la_ultima_vez_durante_una_semana():
    hora = _hora("2026-12-28T12:00:00+00:00")
    viejas = {"1": "2026-12-21T12:00:00Z", "2": "2026-12-21T11:59:00Z", "3": "2026-12-28T11:00:00Z"}
    previo = {**_anotada([], "2026-12-28T11:00:00Z"), "seen": viejas}
    leidas = rios.lecturas(_estado([_anotada([3, 4], hora.isoformat())], [previo]))
    assert (leidas.vistos, leidas.lista) == ({1: hora - timedelta(days=7), 3: hora, 4: hora}, hora)


def test_uno_que_solo_difundio_el_indeci_no_termina_por_faltar_en_la_lista():
    """Sintético: el N° 1986, que nunca estuvo en la lista, sin vigencia en su boletín: nada dice que terminó."""
    now, _, notas, estados = _ultima()
    i = next(i for i in notas if rios.numero(i["title"]) == 1986 and i["feed"] != rios.CAPA)
    calla = lambda t: re.sub(r"(?i)\W*vigencia: del .*? al \S+ \(\d\d:00 h\)\)?", "", t)  # noqa: E731
    sin = {**i, "title": calla(i["title"]), "summary": calla(i["summary"]), "published": (now - timedelta(hours=3)).isoformat()}
    otros = [x for x in notas if rios.numero(x["title"]) not in (1986, 1995)]
    assert _notas_de([*otros, sin], estados, now)[1986] == ("en-curso", "")


def test_el_boletin_del_coen_con_otro_nivel_no_va_dentro_del_aviso():
    """Si las dos fuentes no dan el mismo nivel, se ven las dos."""
    capa = {"title": "Aviso hidrológico N° 7: río Piura", "source": f"news-{rios.CAPA}", "phaseAtPublication": "en-curso"}
    coen = {"title": "SENAMHI · Aviso hidrológico N° 7: río Piura", "source": "news-indeci-coen", "phaseAtPublication": "en-curso"}
    assert rios.junta_copias([dict(capa), dict(coen)], lambda a: a["source"]) == [{**capa, "copies": ["news-indeci-coen"]}]
    distinto = {**coen, "levelConflict": {"label": "Rojo"}}
    assert rios.junta_copias([dict(capa), distinto], lambda a: a["source"]) == [capa, distinto]


# ------------------------------------------------------------------ a quién avisa: el distrito de la estación y los del INDECI
def _ubicadas(notas):
    """Las notas con su lugar, como las deja la corrida."""
    out = []
    for i in notas:
        g = geo_overrides.relocate(i, FEED_BY_ID)
        out.append({**i, "geo": g, **geo.legacy_fields(g)})
    return out


def _al_publicarse(caso):
    """La misma lectura, con cada boletín del COEN visto a la hora en que salió y no horas después."""
    now, capa, notas, estados = caso
    coen = [dict(c) for c in REAL["coen"] if _hora(c["published"]) <= now]
    documentos.apply(coen, REAL["pdf"])
    return now, capa, _ubicadas([i for i in notas if i["feed"] == rios.CAPA] + coen), estados


def _nombra(boletin) -> set[str]:
    """Los distritos de la tabla del PDF, leídos aquí de su texto."""
    return {fold(re.match(r"distrito de (.+?), provincia", t)[1]) for t in (boletin.get("geoHint") or {}).get("geo") or []}


def _de_la_estacion(nombre: str, notas) -> list[dict]:
    """Los boletines del COEN de esa estación: la nombra su titular o el del aviso de la capa con el mismo número."""
    suyos = {rios.numero(i["title"]) for i in notas if fold(nombre) in fold(i["title"])}
    return [i for i in notas if i["feed"] != rios.CAPA and rios.numero(i["title"]) in suyos]


def _de_la_capa(caso) -> dict[int, dict]:
    """Los avisos de la lista del SENAMHI que el sitio muestra en curso, por número."""
    return {rios.numero(a["title"]): a for a in _publicados(caso)
            if a["source"] == f"news-{rios.CAPA}" and a["phaseAtPublication"] == "en-curso"}


def _lugares(caso) -> dict[int, set]:
    return {n: {fold(p["name"]) for p in a["geo"]["places"]} for n, a in _de_la_capa(caso).items()}


@pytest.mark.parametrize("caso", LLENAS, ids=lambda c: c[0].strftime("%d-%H%M"))
def test_cada_aviso_llega_a_su_distrito_y_a_los_que_nombra_el_indeci_y_a_ninguno_mas(caso):
    """El COEN avisa por la estación El Tigre a San Jacinto y también a Tumbes, la capital, que está río abajo. Al juntar los
    dos avisos la capital se quedaba sin ninguno, y «Mi zona» decía que ninguna fuente tenía un aviso para ella."""
    now, capa, notas, _ = caso = _al_publicarse(caso)
    semana = [i for i in notas if now - _hora(i["published"]) <= timedelta(days=7) or i["feed"] == rios.CAPA]
    esperado = {n: {fold(f["nom_distrito"])}.union(*map(_nombra, _de_la_estacion(f["nom_estacion"], semana)))
                for n, f in _filas(capa).items()}
    visto = _lugares(caso)
    assert {n: visto[n] for n in esperado} == esperado


def test_el_departamento_que_se_dedujo_del_nombre_del_rio_no_agranda_el_aviso():
    """Con el PDF aún sin leer, el lugar del boletín sale de su titular: «río Piura» es todo Piura. Eso no lo dijo el INDECI."""
    now, capa, notas, estados = _al_publicarse(_ultima())
    sin_pdf = _ubicadas([i if i["feed"] == rios.CAPA else {**i, "geoHint": {}} for i in notas])
    en_curso = _de_la_capa((now, capa, sin_pdf, estados))
    assert set(en_curso) == set(_filas(capa)) and {p["level"] for a in en_curso.values() for p in a["geo"]["places"]} == {"distrito"}


@pytest.mark.parametrize("lectura, numero", [("2026-12-26T18:15", 1982), ("2026-12-27T11:47", 1989)])
def test_la_ciudad_de_tumbes_no_se_queda_sin_el_aviso_de_su_rio(lectura, numero):
    now, capa, notas, estados = caso = _al_publicarse(_corrida(lectura))
    aviso = _de_la_capa(caso)[numero]
    assert _lugares(caso)[numero] == {"san jacinto", "tumbes"} and aviso["where"] == ["San Jacinto (Tumbes)", "Tumbes (Tumbes)"]
    assert aviso["note"].endswith(" En sus boletines de esta estación, el INDECI avisa también a: Tumbes.")
    # Con ese aviso en la lista y su boletín aún sin salir, vale lo que el INDECI dijo de la misma estación.
    sin = [i for i in notas if i["feed"] == rios.CAPA or rios.numero(i["title"]) != numero]
    assert _lugares((now, capa, sin, estados))[numero] == {"san jacinto", "tumbes"}


def _sin_estacion(notas) -> list[dict]:
    return [{**i, "title": re.split(r"(?i),? (?:en la )?estaci[óo]n ", i["title"])[0]} for i in notas]


def test_dos_avisos_que_no_dicen_su_estacion_no_son_de_la_misma():
    """Sintético: los titulares sin el nombre de la estación. A cada aviso le quedan sus lugares, no los de otro río."""
    now, capa, notas, estados = _al_publicarse(_ultima())
    callan = _sin_estacion(i for i in notas if i["feed"] == rios.CAPA or rios.numero(i["title"]) not in _filas(capa))
    assert len(callan) > len(_filas(capa)) and {rios.estacion(i["title"]) for i in callan} == {""}
    assert _lugares((now, capa, callan, estados)) == {n: {fold(f["nom_distrito"])} for n, f in _filas(capa).items()}


# ------------------------------------------------------------------ más de un día sin una lista entera
def _fuente(estados, now) -> dict:
    """Cómo dice el sitio que se leyó la lista de ríos, entre las fuentes de avisos."""
    return next(r for r in sourcefeed.alert_sources(estados, now=now) if r["id"] == rios.CAPA)


def test_un_rojo_que_sigue_llegando_en_una_lista_con_una_fila_danada_no_se_apaga_al_dia():
    """La lectura real del 25-12 a las 11:31, 25 horas después y con una fila más, sin número: el N° 1964, rojo, venía en esa
    respuesta y el sitio decía «desde entonces no se pudo leer esa lista», con la portada en «ninguno está en rojo»."""
    now, capa, notas, antes = _corrida("2026-12-25T11:31")
    luego = now + timedelta(hours=25)
    rota = {**capa, "features": [*capa["features"], {**capa["features"][0], "properties": {}}]}
    found, estados = _lee(rota, luego)
    estados = _estado(estados, antes)
    todas = notas + N.new_lines(notas, found)
    assert _en_curso(todas, estados, luego)[1964] == {3} == _en_curso(notas, antes, now)[1964]
    assert _notas_de(todas, estados, luego)[1964][1].startswith("El SENAMHI lo tenía en su lista pública de avisos hidrológicos el 26-12 a las 07:")
    # Y se dice que puede faltar otro: la fila que no se pudo leer es un aviso.
    fuente = _fuente(estados, luego)
    assert not fuente["ok"] and fuente["error"].startswith("llegó incompleta: ")


def test_la_ultima_lectura_de_un_aviso_sin_confirmar_puede_ser_la_de_la_copia():
    """Sintético: como la de abajo, pasado otro día sin la lista ni la copia."""
    now = _hora("2026-12-04T12:00:00+00:00")
    luego = now + timedelta(hours=25)
    notas = _lee(None, now, espejo=CUATRO["capa"])[0]
    estados = _estado(_lee(None, luego, espejo=CUATRO["capa"])[1], [_anotada(_numeros(CUATRO["capa"]), now.isoformat())])
    tarde = sourcefeed.alerts(notas, luego + timedelta(hours=24.1), None, None, estados)
    assert [a["readAt"] for a in tarde if rios.numero(a["title"]) == 1781] == [luego.isoformat(timespec="seconds")]


def test_un_rojo_de_la_ultima_lista_que_la_copia_del_indeci_aun_trae_no_se_apaga_al_dia():
    """Sintético: la capa del 4-12 como última lista del SENAMHI, que deja de responder, y la copia del INDECI con los mismos."""
    now = _hora("2026-12-04T12:00:00+00:00")
    notas, estados = _lee(None, now, espejo=CUATRO["capa"])
    antes = [_anotada(_numeros(CUATRO["capa"]), now.isoformat())]
    luego = now + timedelta(hours=25)
    con_copia, sin_nada = _estado(_lee(None, luego, espejo=CUATRO["capa"])[1], antes), _estado(_lee(None, luego)[1], antes)
    assert _en_curso(notas, sin_nada, luego) == {} and _en_curso(notas, con_copia, luego) == _en_curso(notas, _estado(estados, antes), now)
    assert _en_curso(notas, con_copia, luego)[1781] == {3}
    dice = _notas_de(notas, con_copia, luego)[1781][1]
    assert "; desde entonces no se pudo leer esa lista. La copia del INDECI aún lo traía el 05-12 a las 08:00 h." in dice
    # La copia va atrasada: con la lista del SENAMHI de hace más de un día, puede faltar un aviso nuevo.
    assert not _fuente(con_copia, luego)["ok"] and _fuente(_estado(estados, antes), now)["ok"]


@pytest.mark.parametrize("copia, duda", [("2026-12-25T11:31:47+00:00", "lo último que se tiene del SENAMHI es del 25-12 a las 06:31 h"),
                                         ("2026-12-25T12:32:00+00:00", ""), ("basura", "no se sabe de cuándo es la copia que se leyó")])
def test_una_copia_de_hace_mas_de_un_dia_no_dice_lo_que_hay_ahora(copia, duda):
    """La lectura real del 25-12 a las 11:31, publicada 25 horas después: el N° 1964, rojo, ya no se muestra en curso, y la
    portada decía «ninguno de los avisos que leyó este sitio está en rojo», sin decir que esa lectura era de ayer."""
    capa, luego = _corrida("2026-12-25T11:31")[1], _hora("2026-12-26T12:31:48+00:00")
    _, estados = _lee(capa, luego, copia=copia)
    publicado = sourcefeed.build({}, {}, None, {}, news_items=[], now=luego, feed_status=estados)
    fuente, = [s for g in publicado["groups"] if g["id"] == "alertas" for s in g["sources"]]
    assert (fuente["ok"], fuente["error"]) == (not duda, duda)


def test_la_portada_da_por_vieja_una_copia_a_las_mismas_horas_que_el_aviso():
    """El sitio se lee horas después de publicarse: la cuenta la repite el navegador (``franjaHoy``)."""
    js = (Path(__file__).parents[2] / "public" / "assets" / "js" / "avisos-hoy.js").read_text(encoding="utf-8")
    assert f"'{rios.CAPA}': {rios.LECTURA_HORAS} }}" in js


def test_la_capa_vacia_es_una_duda_solo_mientras_vale_una_lista_con_avisos():
    """Fuera de la temporada de lluvias la capa puede estar vacía semanas: «puede faltar alguno» no sería cierto."""
    now, capa, _, antes = _corrida("2026-12-25T11:31")
    vacia = {**capa, "features": [], "totalFeatures": 0}
    pronto, luego = now + timedelta(hours=9), now + timedelta(hours=24.1)
    fuente = _fuente(_estado(_lee(vacia, pronto)[1], antes), pronto)
    assert (fuente["ok"], fuente["error"]) == (False, f"llegó vacía, y el 25-12 a las 06:31 h tenía {len(_filas(capa))} avisos")
    fuente = _fuente(_estado(_lee(vacia, luego)[1], antes), luego)
    assert (fuente["ok"], fuente["error"]) == (True, "")
    assert _fuente(_estado(_lee(None, luego)[1], antes), luego)["error"] == "ConnectTimeout: timed out"
    # Solo la lista de ríos termina avisos por lo que no trae: en las demás fuentes, lo que se rescató vale como siempre.
    cortada = {"id": "indeci-coen", "ok": True, "items": 0, "truncated": "se cortó"}
    assert [r["ok"] for r in sourcefeed.alert_sources([cortada], now=now)] == [True]


def _por_turnos(*respuestas):
    """Lo que responde la capa cada vez que se le pregunta; la copia del INDECI no responde."""
    quedan = [(200, json.dumps(r).encode(), "application/json", "") if r else SIN_RESPUESTA for r in respuestas]
    return quedan, lambda url: quedan.pop(0) if url == CAPA.url else SIN_RESPUESTA


@pytest.mark.parametrize("antes_de_llegar", ["v", "vv", "v.", "vvv"])
def test_una_capa_vacia_se_vuelve_a_pedir(antes_de_llegar):
    """28-12-2026: la edición de las 11:21 salió sin los avisos de ríos del día porque la capa respondió vacía a las 16:20
    UTC. A las 16:28:03 también, y diez segundos después tenía 14. ``v``: vacía; ``.``: no respondió."""
    now, capa, _, _ = _corrida("2026-12-25T11:31")
    vacia = {**capa, "features": [], "totalFeatures": 0}
    turnos, fetch = _por_turnos(*[vacia if c == "v" else None for c in antes_de_llegar], capa, capa)
    found, estados, cuerpos = N.collect(fetch, now, feeds=[CAPA])
    assert set(rios.lecturas(estados).vistos) == set(_filas(capa)) == {rios.numero(i["title"]) for i in found}
    assert json.loads(cuerpos[rios.CAPA]) == capa and len(turnos) == 1, "con la lista en la mano no se pide más"


def test_una_capa_que_sigue_vacia_se_cree_a_la_cuarta_y_una_llena_se_pide_una_vez():
    now, capa, _, _ = _corrida("2026-12-25T11:31")
    vacia = {**capa, "features": [], "totalFeatures": 0}
    turnos, fetch = _por_turnos(*[vacia] * 6)
    _, estados, _ = N.collect(fetch, now, feeds=[CAPA])
    assert (estados[0]["ok"], estados[0]["items"], len(turnos)) == (True, 0, 2)
    turnos, fetch = _por_turnos(capa, capa)
    N.collect(fetch, now, feeds=[CAPA])
    assert len(turnos) == 1


def _boletin(notas, estados, now, antes=None) -> dict:
    items = sourcefeed.alerts(notas, now, None, None, estados)
    return boletin.build({"groups": [{"id": "alertas", "items": items}]}, None, None, now, previous=antes)


def test_un_aviso_de_rio_no_se_anuncia_como_lluvias():
    """28-12-2026, edición de las 11:46: siete de los trece avisos de ríos del día se llamaban «situación actual del caudal (o del
    nivel) del río…», y el Boletín y su correo decían «lluvias en curso en Piura» de tres. Es «caudal de ríos», e
    «inundaciones» solo si el SENAMHI habla de desborde."""
    que, antes = {}, None
    for now, _, notas, estados in _corridas():
        b = _boletin(notas, estados, now, antes)
        assert "lluvias en curso" not in json.dumps([b["events"], b["segments"], b["changes"], b["headline"]], ensure_ascii=False)
        que |= {rios.numero(e["title"]) or e["title"]: e["what"] for e in b["events"]}
        antes = b
    assert (que[1995], que[1987], que[1982]) == ("caudal de ríos", "caudal de ríos", "inundaciones")


def test_del_boletin_del_indeci_que_solo_da_el_numero_se_dice_caudal():
    """El histórico tiene 21 así del 22 y 23 de diciembre: sin río en el titular, salían como «inundaciones»."""
    solo = next(c for c in REAL["coen"] if c["title"] == "Aviso hidrológico N° 1946 del SENAMHI")
    assert boletin.hazard_words([], solo["title"]) == ["caudal de ríos"]


def test_dos_avisos_de_una_estacion_en_la_misma_lista_se_ven_los_dos():
    """Sintético (en 73 copias no pasó): la lista trae a la vez el N° 1995 y otro posterior de su estación, con menos nivel. El que
    decide qué rige es el SENAMHI, y los tiene a los dos."""
    capa = _corrida("2026-12-28T02")[1]
    fila = next(f for f in capa["features"] if f["properties"]["num_aviso"] == 1995)
    otra = {**fila, "properties": {**fila["properties"], "num_aviso": 1999, "nivel": 1, "color_text": "AMARILLO", "fecha_hora": "2026-12-27T22:00:00Z"}}
    now = _hora("2026-12-28T02:20:00+00:00")
    found, estados = _lee({**capa, "features": [*capa["features"], otra], "totalFeatures": len(capa["features"]) + 1}, now)
    rigen = _en_curso(found, estados, now)
    assert (rigen[1995], rigen[1999]) == ({2}, {1})


def test_al_volver_a_pedir_la_capa_no_queda_nada_de_la_copia_vacia():
    """Primero vacía; después, vacía y de un recolector; por fin entera y del SENAMHI: el sitio no dice que es una copia."""
    now, capa, _, _ = _corrida("2026-12-25T11:31")
    vacia = json.dumps({**capa, "features": [], "totalFeatures": 0}).encode()
    copia = {"channel": "relay-n8n", "copyAt": "2026-12-24T11:00:00Z", "directError": "HTTP 503", "upstreamDown": "HTTP 500"}
    turnos = [(200, vacia, "application/json", ""), (200, vacia, "application/json", "", copia), (200, json.dumps(capa).encode(), "application/json", "")]
    _, (estado,), _ = N.collect(lambda url: turnos.pop(0) if url == CAPA.url else SIN_RESPUESTA, now, feeds=[CAPA])
    assert estado["items"] == len(_filas(capa)) and not set(copia) & set(estado)


def test_un_aviso_que_no_es_de_un_rio_conserva_su_emergencia():
    """«Emergencia» se quita solo del titular de un aviso de río; en otro aviso puede ser lo único que se leyó."""
    assert sourcefeed._alert_hazards({"title": "Declaran en emergencia el distrito de Yauca", "hazards": ["emergencia"]}) == ["emergencia"]
    assert sourcefeed._alert_hazards({"title": "Aviso hidrológico N° 2017 del SENAMHI: situación actual del caudal del río Chira", "hazards": ["emergencia"]}) == []


@pytest.mark.parametrize("dias, duda", [(0, ""), (9, ""), (11, "no trae ningún aviso posterior al 25-12 a las 05:00 h: puede haberse quedado sin actualizar"),
                                        (20, "no trae ningún aviso posterior al 25-12 a las 05:00 h: puede haberse quedado sin actualizar")])
def test_una_lista_que_responde_siempre_lo_mismo_no_cuenta_como_leida(dias, duda):
    """La lectura real del 25-12, repetida días después: el N° 1964 sigue en rojo, porque nada dice que terminó, y el sitio
    decía además que la fuente estaba bien."""
    now, capa, notas, antes = _corrida("2026-12-25T11:31")
    luego = now + timedelta(days=dias)
    estados = _estado(_lee(capa, luego)[1], antes)
    fuente = _fuente(estados, luego)
    assert (fuente["ok"], fuente["error"]) == (not duda, duda)
    assert _en_curso(notas, estados, luego)[1964] == {3}


def test_una_copia_del_indeci_que_no_cambia_no_mantiene_un_rojo_sin_fin():
    """Sintético: la capa del 4-12, el SENAMHI deja de responder y la copia del INDECI trae los mismos cuatro meses enteros."""
    now = _hora("2026-12-04T12:00:00+00:00")
    notas, _ = _lee(None, now, espejo=CUATRO["capa"])
    antes = [_anotada(_numeros(CUATRO["capa"]), now.isoformat())]
    rojo = {d: 1781 in _en_curso(notas, _estado(_lee(None, now + timedelta(days=d), espejo=CUATRO["capa"])[1], antes), now + timedelta(days=d))
            for d in (1.5, 6.9, 7.5, 30, 100)}
    assert rojo == {1.5: True, 6.9: True, 7.5: False, 30: False, 100: False}


@pytest.mark.parametrize("copia, capa", [(2, 3), (3, 2)])
def test_dos_niveles_del_mismo_numero_se_ven_los_dos(copia, capa):
    """Sintético: la copia del INDECI trajo el N° 1781 con un nivel y el SENAMHI lo da con otro. Uno guardaba al otro, y un
    naranja podía esconder un rojo."""
    def alerta(clave, rango, fuente=rios.CAPA):
        return {"id": clave, "source": f"news-{fuente}", "title": "Aviso hidrológico N° 1781", "phaseAtPublication": "en-curso",
                "severity": {"rank": rango}}
    los_dos = rios.junta_copias([alerta("copia", copia), alerta("capa", capa)], dict)
    assert {a["id"]: a["severity"]["rank"] for a in los_dos} == {"copia": copia, "capa": capa}
    # Con el mismo nivel es una repetición, y el boletín del COEN va dentro del más alto.
    juntos = rios.junta_copias([alerta("copia", capa), alerta("capa", capa), alerta("coen", capa, "indeci-coen")], dict)
    assert len(juntos) == 1 and len(juntos[0]["copies"]) == 2


def test_la_vigencia_impresa_que_ya_paso_se_dice_junto_a_que_sigue_en_la_lista():
    """En la lectura del 28-12 a las 02:33 UTC, cuatro avisos seguían en la lista después de la vigencia que imprimió el INDECI:
    dos frases sueltas se leían como que el aviso ya no valía."""
    now, _, notas, estados = _corrida("2026-12-28T02:33")
    dice = {n: t[1] for n, t in _notas_de(notas, estados, now).items()}
    assert ("El INDECI le dio vigencia hasta el 27-12 a las 13:00 h; después de esa hora seguía en la lista del SENAMHI."
            in dice[1987])
    assert not [t for t in dice.values() if t.endswith("seguía en la lista del SENAMHI..")]


def _edicion(notas, estados, t, previa=None) -> dict:
    return boletin.build(sourcefeed.build({}, {}, None, {}, news_items=notas, now=t, feed_status=estados), None, None, t, previa)


def _bajan(doc) -> list[str]:
    return [c["text"] for c in doc["changes"] if c["rule"] == "departamento-baja"]


SIN_CONFIRMAR = "no se pudo confirmar si el aviso sigue"
FALTA = "No hay una lectura completa y al día de SENAMHI · avisos hidrológicos (GeoServer IDESEP del SENAMHI): puede faltar algún aviso."


def test_un_nivel_que_nadie_pudo_volver_a_leer_no_baja_en_el_boletin():
    """La lectura real del 28-12 a las 02:33 UTC y 25 horas sin que respondan el SENAMHI ni la copia del INDECI: el correo decía
    «baja de … a sin avisos» de departamentos cuyo aviso nadie terminó, y no decía qué fuente faltó."""
    now, _, notas, antes = _corrida("2026-12-28T02:33")
    luego = now + timedelta(hours=25)
    ayer = _edicion(notas, antes, now)
    hoy = _edicion(notas, _estado(_lee(None, luego)[1], antes), luego, ayer)
    assert len(_bajan(hoy)) == 5 and [t for t in _bajan(hoy) if SIN_CONFIRMAR not in t] == []
    assert [FALTA in t for t in (hoy["whatsapp"], hoy["email"]["html"], hoy["email"]["text"])] == [True] * 3


def test_un_aviso_que_termino_si_baja_en_el_boletin():
    now, _, notas, antes = _corrida("2026-12-28T02:33")
    luego = now + timedelta(hours=25)
    leida = {**_anotada([1995], luego.isoformat()), "ok": True, "items": 1, "latest": luego.isoformat()}
    hoy = _edicion(notas, [leida], luego, _edicion(notas, antes, now))
    assert "Loreto baja de amarillo a sin avisos." in _bajan(hoy) and [t for t in _bajan(hoy) if SIN_CONFIRMAR in t] == []
    assert "No hay una lectura" not in hoy["whatsapp"] and "confirmar" not in hoy["email"]["subject"] + hoy["summary"]


def test_con_un_aviso_sin_confirmar_ni_el_asunto_ni_el_resumen_dicen_que_no_hay_avisos():
    now, _, notas, antes = _corrida("2026-12-28T02:33")
    luego = now + timedelta(hours=25)
    hoy = _edicion(notas, _estado(_lee(None, luego)[1], antes), luego, _edicion(notas, antes, now))
    assert hoy["email"]["subject"].endswith(": sin avisos rojos ni naranjas; 5 sin confirmar")
    assert "En 5 departamentos había un aviso que no se pudo confirmar" in hoy["summary"]
    assert "En 5 departamentos había un aviso que no se pudo confirmar" in hoy["whatsapp"]


PIURA = {"code": "20", "name": "Piura", "rank": -1, "hazards": [], "now": True}


def _cambios(antes: int, segmento: dict, visto: dict, *cerrados) -> list[str]:
    """Sintético: Piura pasa de ``antes`` a ``segmento`` con el N° 1964 (naranja, río Chira) sin leer; ``visto``: los avisos de
    la edición anterior."""
    doc = {"cutoff": "2026-12-28T12:00:00+00:00", "segments": [segmento], "events": list(cerrados),
           "unconfirmed": [{"key": "chira", "rank": 2, "deps": ["20"]}]}
    previo = {"enfen": {}, "deps": {"20": antes}, "events": visto}
    return [c["text"] for c in boletin.diff(previo, {"enfen": {}}, doc)]


RIO = {"chira": {"rank": 2, "phase": "en-curso", "title": "Río Chira"}}
LLUVIA = {"530": {"rank": 3, "phase": "vigente", "title": "Lluvias"}}


@pytest.mark.parametrize("antes, ahora, visto, dice", [
    (2, {}, RIO, "Piura: estaba en naranja y no se pudo confirmar si el aviso sigue."),
    # Un río que se dejó de leer hace días no explica la lluvia que terminó hoy.
    (1, {}, LLUVIA, "Piura baja de amarillo a sin avisos."),
    # Se dejó de leer con la lluvia en rojo, que lo tapaba: nadie lo dijo hasta que terminó la lluvia.
    (3, {}, LLUVIA, "Piura estaba en rojo, y no se pudo confirmar si sigue su aviso naranja."),
    # Terminó el rojo de la lluvia; el naranja del río nadie lo leyó.
    (3, {}, {**RIO, **LLUVIA}, "Piura estaba en rojo, y no se pudo confirmar si sigue su aviso naranja."),
    # Lo que sí se leyó, y un rojo que llega en los próximos días, no se callan.
    (2, {"rank": 1, "rankLater": 3, "labelLater": "Rojo", "coming": "llega a rojo en los próximos días"}, RIO,
     "Piura: estaba en naranja y no se pudo confirmar si el aviso sigue. Con lo que sí se leyó, amarillo. En los próximos días, rojo."),
    (3, {"rank": 2}, {**RIO, **LLUVIA}, "Piura baja de rojo a naranja.")])
def test_lo_que_se_dice_de_un_departamento_con_un_aviso_sin_confirmar(antes, ahora, visto, dice):
    assert _cambios(antes, {**PIURA, **ahora}, visto) == [dice]


def test_un_departamento_sin_confirmar_no_va_dentro_del_aviso_cancelado():
    cancelado = {"key": "530", "phase": "cancelado", "rank": 3, "deps": ["20"], "title": "Aviso N° 530", "institution": "SENAMHI"}
    dicen = _cambios(3, PIURA, {**RIO, **LLUVIA}, cancelado)
    assert len(dicen) == 2 and "Piura estaba en rojo, y no se pudo confirmar si sigue su aviso naranja." in dicen


def test_un_aviso_sin_leer_que_no_es_de_el_nino_no_deja_nada_sin_confirmar():
    aviso = {"id": "x", "title": "Aviso de heladas", "hazards": ["helada"], "unread": True, "severity": {"rank": 2},
             "geo": {"places": [{"code": "20"}]}}
    grupo = lambda *items: {"groups": [{"id": "alertas", "items": list(items)}]}  # noqa: E731
    rio = {**aviso, "id": "y", "title": "Aviso de lluvias", "hazards": ["lluvias"]}
    assert [a["key"] for a in boletin.unconfirmed(grupo(aviso, rio, {**rio, "id": "z", "unread": False}))] == ["y"]


def test_de_dos_avisos_sin_leer_de_un_departamento_se_dice_el_mas_alto():
    dos = [{"key": "chira", "rank": 2, "deps": ["20"]}, {"key": "piura", "rank": 1, "deps": ["20", "14"]}]
    assert boletin.unconfirmed_deps(dos) == boletin.unconfirmed_deps(dos[::-1]) == {"20": 2, "14": 1}


def test_cuando_vence_lo_que_tapaba_a_un_aviso_sin_confirmar_se_cuenta():
    """Sintético: un río naranja sin leer en Piura y, encima, una lluvia roja que vence seis horas después del corte."""
    now = _hora("2026-12-28T12:00:00+00:00")
    piura = {"institution": "SENAMHI", "hazards": ["lluvias"], "geo": {"places": [{"code": "20", "level": "departamento", "name": "Piura"}]}}
    rio = {**piura, "id": "rio", "kind": "en-curso", "title": "Aviso hidrológico N° 1964", "date": "2026-12-27T10:00:00Z",
           "currentHours": 24, "phaseAtPublication": "reciente", "unread": True, "severity": {"rank": 2}}
    agua = {**piura, "id": "agua", "kind": "pronostico", "title": "Lluvias en la costa norte", "date": "2026-12-28T10:00:00Z", "severity": {"rank": 3},
            "valid": {"from": "2026-12-28T11:00:00Z", "until": "2026-12-28T18:00:00Z"}}
    doc = boletin.build({"groups": [{"id": "alertas", "items": [rio, agua], "sources": []}]}, None, None, now)
    luego = doc["moments"][-1]
    assert (doc["counts"]["sinConfirmar"], luego["counts"]["sinConfirmar"]) == (0, 1)
    assert "confirmar" not in doc["summary"] and "En 1 departamento había un aviso que no se pudo confirmar" in luego["summary"]
