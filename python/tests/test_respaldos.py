"""Una copia de los avisos de 24 horas del SENAMHI sirve mientras rige su aviso; después, la fuente falta y el sitio lo dice.

Se comprueba con las 13 lecturas reales de la copia del INDECI (GEOSINPAD) del 23 al 29 de diciembre de 2026, como las lee el sitio cuando
el GeoServer del SENAMHI no responde. La verdad de cada una se saca aquí de los números del archivo, sin ``hazardparse`` ni ``severity``.
"""

import gzip
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso import boletin, catalogo, news as N, respaldos, severity, sourcefeed

FIX = Path(__file__).parent / "fixtures" / "respaldos"
QUEBRADAS, LLUVIAS, RIOS, INCENDIOS = (f"senamhi-{x}" for x in ("quebradas", "lluvias", "hidrologicos", "incendios"))
LECTURAS = [(datetime.fromisoformat(t), f"senamhi-{capa}", archivo) for t, capa, archivo in json.loads((FIX / "lecturas.json").read_text())]
DIARIAS = [x for x in LECTURAS if x[1] in (QUEBRADAS, LLUVIAS)]
#: Las que ya habían terminado: lo que el sitio tomaba por una lectura al día.
VENCIDAS = {("24-1850", QUEBRADAS), ("25-0200", QUEBRADAS), ("25-0324", QUEBRADAS), ("25-0346", QUEBRADAS), ("25-0516", QUEBRADAS),
            ("28-2125", QUEBRADAS), ("28-2125", LLUVIAS), ("28-2351", QUEBRADAS), ("28-2351", LLUVIAS),
            ("29-0200", QUEBRADAS), ("29-0200", LLUVIAS)}
CAIDO = (None, b"", "", "ConnectTimeout: timed out")
UTC = timezone.utc


def _cuerpo(archivo: str) -> bytes:
    return gzip.open(FIX / archivo).read()


def _clave(t: datetime, feed: str) -> tuple:
    return t.strftime("%d-%H%M"), feed


def _lee(feed: str, cuerpo: bytes, now: datetime, principal=CAIDO) -> tuple:
    """Lo que el sitio lee con el GeoServer del SENAMHI caído y esa respuesta del INDECI, que trajo el recolector del Perú."""
    f = N.FEED_BY_ID[feed]
    copia = (200, cuerpo, "application/json", "", {"channel": "relay-peru", "copyAt": now.isoformat()})
    st, notas, _ = N._read_feed(f, lambda url: principal if url == f.url else copia, now)
    return st, notas


def _publica(estados: list, notas: list, now: datetime) -> dict:
    return sourcefeed.build({}, {}, None, {}, news_items=notas, now=now, feed_status=estados)


def _fila(feed: dict, fid: str) -> dict:
    return next(s for s in feed["groups"][0]["sources"] if s["id"] == fid)


def _dia_escrito(cuerpo: bytes) -> datetime:
    """El mediodía de Lima (17:00 UTC) del día más nuevo que llevan las filas."""
    dias = [f["attributes" if "attributes" in f else "properties"]["FECHA"] for f in json.loads(cuerpo)["features"]]
    return datetime.fromtimestamp(max(dias) / 1000, UTC) + timedelta(hours=17)


def _del_senamhi() -> bytes:
    """Las primeras 30 filas de lo que dio el GeoServer del SENAMHI el 28 a las 21:27 UTC."""
    capa = json.loads(_cuerpo("senamhi-quebradas-2026-12-28T2127Z.json.gz"))
    return json.dumps(capa | {"features": capa["features"][:30], "totalFeatures": 30, "numberMatched": 30, "numberReturned": 30}).encode()


def _capa(*dias) -> bytes:
    """Una copia de quebradas con una fila por día («2026-12-28», o ``None``: sin fecha)."""
    ms = [None if d is None else int(datetime.fromisoformat(d).replace(tzinfo=UTC).timestamp() * 1000) for d in dias]
    lugar = {"NOMBDEP": "PIURA", "NOMBPROV": "AYABACA", "NOMBDIST": "PACAIPAMPA"}
    return json.dumps({"features": [{"attributes": {**lugar, "NIVEL": "Nivel 4", "FECHA": m, "N": 1}} for m in ms]}).encode()


@pytest.mark.parametrize("t,feed,archivo", DIARIAS, ids=lambda x: _clave(x, "")[0] if isinstance(x, datetime) else str(x)[:17])
def test_cada_copia_real_sirve_solo_si_su_aviso_no_ha_terminado(t, feed, archivo):
    cuerpo = _cuerpo(archivo)
    st, notas = _lee(feed, cuerpo, t)
    if "error" in json.loads(cuerpo):  # el 30 a las 02:00 UTC el INDECI respondió un error, no una capa
        assert not st["ok"] and not notas
        return
    al_dia = t <= _dia_escrito(cuerpo) + timedelta(hours=24)
    assert st["ok"] is al_dia and al_dia is (_clave(t, feed) not in VENCIDAS)
    fila = _fila(_publica([st], notas, t), feed)
    assert fila["ok"] is al_dia and fila["copyFrom"] == "INDECI" and fila["noticeDay"] == _dia_escrito(cuerpo).date().isoformat()
    assert bool(fila.get("copyRejected")) is not al_dia


def test_estan_todas_las_vencidas_y_todas_las_que_sirven():
    claves = {_clave(t, f) for t, f, _ in DIARIAS}
    assert VENCIDAS < claves and len(claves) == 26 and {k for k, _ in claves} >= {"24-0200", "26-0200", "27-0200", "28-0200"}


def _distritos(archivo: str, campos: str, *lugar) -> set:
    return {tuple(f[campos][k] for k in lugar) for f in json.loads(_cuerpo(archivo))["features"]}


def _de(clave: str, feed: str) -> tuple:
    """La hora y el archivo de una lectura real."""
    return next((t, archivo) for t, f, archivo in DIARIAS if _clave(t, f) == (clave, feed))


def _textos(doc: dict) -> list[str]:
    """Lo que se comparte y lo que se manda por correo, sin y con formato."""
    return [f(doc, "https://x.pe") for f in (boletin.whatsapp_text, boletin.email_text, boletin.email_html)]


def test_a_la_copia_del_28_de_diciembre_le_faltaban_438_distritos():
    suya = _distritos("senamhi-quebradas-2026-12-28T2127Z.json.gz", "properties", "nombdep", "nombprov", "nombdist")
    assert len(suya - _distritos(_de("28-2125", QUEBRADAS)[1], "attributes", "NOMBDEP", "NOMBPROV", "NOMBDIST")) == 438


def test_con_la_copia_terminada_el_boletin_y_el_correo_dicen_que_falta_la_fuente():
    t, archivo = _de("28-2125", QUEBRADAS)
    st, notas = _lee(QUEBRADAS, _cuerpo(archivo), t)
    doc = boletin.build(_publica([st], notas, t), {}, None, t)
    assert not doc["events"]  # nada rige según la copia: sin decir lo que falta, se leería como calma
    nombre = N.FEED_BY_ID[QUEBRADAS].name
    assert doc["sources"]["failed"] == [nombre] and "copies" not in doc["sources"]
    for texto in _textos(doc):
        assert "puede faltar algún aviso" in texto and "activación de quebradas" in texto


def test_una_copia_que_sirve_se_dice_en_el_boletin_y_en_el_correo():
    t, archivo = _de("26-0200", QUEBRADAS)
    st, notas = _lee(QUEBRADAS, _cuerpo(archivo), t)
    doc = boletin.build(_publica([st], notas, t), {}, None, t)
    dice = ("El servidor del SENAMHI no respondió y esto se leyó de una copia: avisos de activación de quebradas "
            "(copia del INDECI con el aviso del 25 de diciembre de 2026).")
    assert doc["events"] and not doc["sources"]["failed"]
    assert dice in [x["text"] for x in doc["headline"]]
    for texto in _textos(doc):
        assert dice in texto


def test_leido_del_senamhi_el_boletin_no_habla_de_copias():
    now = datetime(2026, 12, 28, 21, 27, tzinfo=UTC)
    cuerpo = _del_senamhi()
    st, notas = _lee(QUEBRADAS, b"", now, principal=(200, cuerpo, "application/json", ""))
    doc = boletin.build(_publica([st], notas, now), {}, None, now)
    assert st["ok"] and not {"copyFrom", "noticeDay", "copyRejected"} & set(_fila(_publica([st], notas, now), QUEBRADAS))
    assert "copies" not in doc["sources"] and "copia" not in {x["id"] for x in doc["headline"]}


#: El aviso del 27 rige del 27 a las 12:00 al 28 a las 12:00 de Lima (17:00 UTC).
@pytest.mark.parametrize("now,sirve", [
    (datetime(2026, 12, 27, 16, 59, 59, tzinfo=UTC), True),   # salió antes del mediodía: es el próximo
    (datetime(2026, 12, 28, 4, 59, 59, tzinfo=UTC), True),    # 23:59:59 del 27 en Lima
    (datetime(2026, 12, 28, 5, 0, tzinfo=UTC), True),         # medianoche: el de «ayer» es el que rige
    (datetime(2026, 12, 28, 16, 59, 59, tzinfo=UTC), True),
    (datetime(2026, 12, 28, 17, 0, tzinfo=UTC), True),        # las 12:00 en punto
    (datetime(2026, 12, 28, 17, 0, 1, tzinfo=UTC), False),
    (datetime(2026, 12, 29, 5, 0, tzinfo=UTC), False),        # la medianoche siguiente
    (datetime(2026, 12, 29, 17, 0, tzinfo=UTC), False),       # dos días
])
def test_la_copia_sirve_hasta_las_12_y_no_hasta_la_medianoche(now, sirve):
    st, notas = _lee(QUEBRADAS, _capa("2026-12-27"), now)
    assert st["ok"] is sirve and notas
    fases = {severity.assess(QUEBRADAS, i["title"], i["summary"], i["published"], now)["phaseAtPublication"] for i in notas}
    assert (fases == {"vencida"}) is not sirve  # la copia y sus avisos nunca se contradicen


def test_manda_el_aviso_mas_nuevo_de_la_copia():
    now = datetime(2026, 12, 28, 21, 25, tzinfo=UTC)
    st, _ = _lee(QUEBRADAS, _capa("2026-12-27", "2026-12-28", "2026-12-26"), now)
    assert st["ok"] and st["noticeDay"] == "2026-12-28"


@pytest.mark.parametrize("cuerpo,motivo", [
    (_capa(), "vacía"),
    (_capa(None), "no dice de qué día"),
    (_capa("2026-12-31"), "aún no llega"),
    (_capa("2026-12-26"), "terminó el 27 de diciembre a las 12:00"),
], ids=["vacía", "sin fecha", "futura", "de hace dos días"])
def test_una_copia_que_no_dice_que_rige_no_se_lee_como_calma(cuerpo, motivo):
    now = datetime(2026, 12, 28, 21, 25, tzinfo=UTC)
    st, notas = _lee(QUEBRADAS, cuerpo, now)
    fila = _fila(_publica([st], notas, now), QUEBRADAS)
    assert not fila["ok"] and motivo in fila["copyRejected"] and fila["copyFrom"] == "INDECI"


def test_una_copia_al_dia_con_todo_en_verde_si_dice_que_no_hay_aviso():
    now = datetime(2026, 12, 28, 21, 25, tzinfo=UTC)
    dia = int(datetime(2026, 12, 28, tzinfo=UTC).timestamp() * 1000)
    st, notas = _lee(LLUVIAS, json.dumps({"features": [{"properties": {"NIVEL": "Nivel 1", "FECHA": dia}, "geometry": None}]}).encode(), now)
    assert st["ok"] and not notas and _fila(_publica([st], notas, now), LLUVIAS)["ok"]


def _guardada(feed: str, cuerpo: bytes, now: datetime) -> dict:
    """Lo que un recolector guardó del propio SENAMHI, con la copia del INDECI caída."""
    f = N.FEED_BY_ID[feed]
    copia = (200, cuerpo, "application/json", "", {"channel": "relay-n8n", "copyAt": now.isoformat()})
    return N._read_feed(f, lambda url: copia if url == f.url else CAIDO, now)[0]


def test_lo_que_guardo_un_recolector_del_senamhi_sigue_la_misma_regla():
    cuerpo = _del_senamhi()
    assert _guardada(QUEBRADAS, cuerpo, datetime(2026, 12, 29, 17, 0, tzinfo=UTC))["ok"]
    st = _guardada(QUEBRADAS, cuerpo, datetime(2026, 12, 29, 17, 0, 1, tzinfo=UTC))
    assert not st["ok"] and st["error"].startswith("la copia guardada del SENAMHI no sirve") and "copyFrom" not in st


def test_una_lectura_directa_del_senamhi_no_la_juzga_esta_regla():
    now = datetime(2026, 12, 29, 17, 20, tzinfo=UTC)
    cuerpo = _del_senamhi()
    st, _ = _lee(QUEBRADAS, b"", now, principal=(200, cuerpo, "application/json", ""))
    assert st["ok"] and "copyRejected" not in st


@pytest.mark.parametrize("t,archivo", [(t, a) for t, f, a in LECTURAS if f == RIOS and not a.endswith("00b5aece5a74.json.gz")],
                         ids=lambda x: _clave(x, "")[0] if isinstance(x, datetime) else "")
def test_los_rios_conservan_su_regla(t, archivo):
    st, notas = _lee(RIOS, _cuerpo(archivo), t)
    assert st["ok"] and notas and not st.get("copyRejected")
    assert not _fila(_publica([st], notas, t), RIOS)["ok"]  # ``rios.sin_leer``: la copia no dice a qué hora midió


def test_los_rios_con_la_copia_vacia_tampoco_se_leen_como_calma():
    now = datetime(2026, 12, 28, 21, 25, tzinfo=UTC)
    st, notas = _lee(RIOS, b'{"features": []}', now)
    assert "vacía" in _fila(_publica([st], notas, now), RIOS)["copyRejected"] and not st["ok"]


def test_el_aviso_de_incendios_ya_no_tiene_una_copia_que_siempre_llega_vacia():
    vacias = [t for t, f, a in LECTURAS if f == INCENDIOS and "00b5aece5a74" not in a and not json.loads(_cuerpo(a))["features"]]
    assert len(vacias) == 12
    now = vacias[-1]
    st, notas = _lee(INCENDIOS, b'{"type":"FeatureCollection","features":[]}', now)
    assert not N.FEED_BY_ID[INCENDIOS].alt and not st["ok"] and not notas
    assert not _fila(_publica([st], notas, now), INCENDIOS)["ok"]


def test_el_catalogo_llama_copia_a_lo_que_viene_del_indeci():
    t, archivo = _de("26-0200", QUEBRADAS)
    f = N.FEED_BY_ID[QUEBRADAS]
    st, _, _ = N._read_feed(f, lambda url: CAIDO if url == f.url else (200, _cuerpo(archivo), "application/json", ""), t)
    assert "channel" not in st and catalogo._feed_state(st)["state"] == "copy"


def test_de_dos_copias_que_no_sirven_queda_la_del_aviso_mas_nuevo():
    vieja, nueva = (({"noticeDay": d}, [d], d.encode()) for d in ("2026-12-26", "2026-12-27"))
    assert respaldos.mas_nueva([vieja, nueva]) == respaldos.mas_nueva([nueva, vieja]) == (["2026-12-27"], b"2026-12-27")
