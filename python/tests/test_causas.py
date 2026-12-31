"""Por qué no responde una fuente (``enso.causas``), qué ruta usa (``enso.rutas``, ``enso.candidatas``) y dónde se dice."""

from __future__ import annotations

import json
import time

import httpx
import pytest

from enso import candidatas, causas, mudanza, observatory, registry, rutas
from enso.causas import DIRECCION, FALLA, FORMATO, FUERA, NOMBRE, PERMISO, ROBOTS, SIN
from tools import build_registry, peru_collector, probe_sources

PE, OTRA = "https://www.osinergmin.gob.pe/scop", "https://ejemplo.org/datos"
OK = {"class": "ok", "http": 200}


def m(clase: str, http=None) -> dict:
    return {"class": clase, "http": http}


# --- La causa sale de comparar los dos lugares ---------------------------------------------------------------------------------

@pytest.mark.parametrize("fuera, peru, causa", [
    (OK, None, ""), (OK, m("http-403", 403), ""),          # responde fuera: no hay nada que explicar
    (m("http-403", 403), OK, FUERA), (m("http-4xx", 418), OK, FUERA), (m("timeout"), OK, FUERA), (m("dns"), OK, FUERA),
    (m("challenge", 200), OK, FUERA), (m("http-5xx", 503), OK, FALLA), (m("http-4xx", 404), OK, SIN), (None, OK, SIN),
    (m("http-403", 403), m("http-403", 403), NOMBRE),       # también rechaza en el Perú
    (m("http-403", 403), m("challenge", 403), ROBOTS), (m("http-4xx", 401), m("http-4xx", 401), PERMISO),
    (m("dns"), m("dns"), DIRECCION), (m("http-4xx", 404), m("http-4xx", 404), DIRECCION),
    (m("empty", 200), m("empty", 200), FORMATO), (m("http-5xx", 503), m("timeout"), FALLA), (m("http-4xx", 429), None, FALLA)])
def test_la_causa_compara_los_dos_lugares(fuera, peru, causa):
    assert causas.diagnostica(PE, fuera, peru) == causa


@pytest.mark.parametrize("una", [m("http-403", 403), m("http-4xx", 418), m("challenge", 200), m("timeout"), m("connect"), m("dns")])
def test_medio_diagnostico_no_cierra_una_fuente_peruana(una):
    """Lo de OSINERGMIN: un rechazo visto desde un solo lugar se dio por definitivo."""
    assert causas.diagnostica(PE, una, None) == causas.diagnostica(PE, None, una) == SIN
    assert (causas.falta(una, None), causas.falta(None, una)) == ("desde el Perú", "desde fuera del Perú")


@pytest.mark.parametrize("fuera, peru, causa", [
    (m("http-403", 403), m("timeout"), FALLA), (m("http-403", 403), m("http-5xx", 503), FALLA),
    (m("http-403", 403), m("http-4xx", 404), DIRECCION), (m("http-403", 403), m("empty", 200), FORMATO),
    (m("challenge", 200), m("timeout"), FALLA),
    (m("timeout"), m("http-403", 403), SIN), (m("timeout"), m("challenge", 200), ROBOTS),
    (m("http-4xx", 401), m("timeout"), PERMISO), (m("robots"), m("timeout"), NOMBRE)])
def test_una_mala_noche_en_el_peru_no_cierra_una_fuente_que_rechaza_a_la_nube(fuera, peru, causa):
    """El SENAMHI rechaza fuera del Perú y responde en el Perú: si una noche se cae, no es que rechace nuestro nombre."""
    assert causas.diagnostica(PE, fuera, peru) == causa


@pytest.mark.parametrize("ok_at, causa", [("2026-12-30T02:00:00+00:00", SIN), ("2026-11-30T02:00:00+00:00", NOMBRE), ("ayer", NOMBRE), (None, NOMBRE)])
def test_un_rechazo_de_una_noche_no_borra_que_esa_semana_abria_en_el_peru(ok_at, causa):
    peru = {**m("http-403", 403), "at": "2026-12-31T02:00:00+00:00", "ok_at": ok_at}
    assert causas.diagnostica(PE, m("http-403", 403), peru) == causa


@pytest.mark.parametrize("fuera, causa", [(m("timeout"), FALLA), (m("connect"), FALLA), (m("http-5xx", 503), FALLA), (m("dns"), SIN), (m("http-403", 403), FUERA)])
def test_un_servidor_extranjero_que_calla_en_github_no_es_de_los_que_solo_responden_en_el_peru(fuera, causa):
    assert causas.diagnostica("https://web.archive.org/cdx/", fuera, OK) == causa


def test_un_servidor_de_fuera_que_calla_es_una_falla_y_uno_que_rechaza_no_se_sabe():
    assert causas.diagnostica(OTRA, m("timeout"), None) == FALLA
    assert causas.diagnostica(OTRA, m("http-403", 403), None) == SIN
    assert causas.diagnostica(OTRA, None, None) == SIN


# --- Una corrida ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("intento, causa", [
    ({"status": 403}, FUERA), ({"error": "ConnectTimeout: "}, FUERA),
    ({"status": 200, "class": "challenge", "error": "página de verificación antirobots (imunify360)"}, FUERA)])
def test_lo_que_falla_en_github_y_abre_en_el_peru_dice_que_es_el_lugar(intento, causa):
    assert causas.de_corrida([{"url": PE, **intento}], OK) == causa


@pytest.mark.parametrize("intento, causa", [
    ({"error": "ConnectTimeout: "}, FALLA), ({"status": 503}, FALLA), ({"status": 404}, DIRECCION),
    ({"status": 200, "note": "contenido vacío o tipo inesperado"}, FORMATO),
    ({"status": 403}, FUERA)])  # callar puede ser de un día; un rechazo nuevo, solo aquí, sí es por el lugar
def test_una_que_ayer_respondia_en_github_y_hoy_calla_no_se_da_por_cerrada_fuera_del_peru(monkeypatch, intento, causa):
    """Decir «solo responde en el Perú» de un servidor caído mandaría a mover al recolector algo que vuelve solo."""
    en = {"at": "2026-12-28T02:00:00+00:00"}
    monkeypatch.setattr(causas, "_medido", lambda: {PE: {"actions": {"github-actions": {**OK, **en}}, "peru": {"peru-server": {**OK, **en}}}})
    assert f"[{causa}]" in causas.en_la_corrida([{"url": PE, **intento}])


@pytest.mark.parametrize("intento, causa", [
    ({"status": 403}, NOMBRE), ({"status": 200, "class": "challenge"}, ROBOTS), ({"status": 404}, DIRECCION),
    ({"status": 200, "note": "contenido vacío o tipo inesperado"}, FORMATO), ({"status": 503}, FALLA),
    ({"error": "TooSlow: la respuesta no terminó de llegar a tiempo (30 s)"}, FALLA),
    ({"note": "robots.txt no permite la ruta: no se pide"}, NOMBRE)])
def test_la_causa_de_un_intento_que_en_el_peru_falla_igual(intento, causa):
    assert causas.de_corrida([{"url": PE, **intento}], causas.de_intento(intento)) == causa


def test_una_copia_del_recolector_o_lo_que_no_se_pidio_no_es_la_respuesta_de_la_fuente():
    pedido = {"url": PE, "status": 403}
    ruido = [{"url": PE, "channel": "relay-peru", "error": "copia vieja"},
             {"url": PE, "error": "omitido: se agotó el tiempo de la corrida para estos pedidos"}]
    assert causas.de_corrida([pedido, *ruido], m("http-403", 403)) == NOMBRE
    assert causas.en_la_corrida(ruido).startswith("Causa: no se alcanzó a pedir")


def test_el_aviso_dice_la_causa_a_quien_le_toca_y_que_hacer(monkeypatch):
    monkeypatch.setattr(causas, "_medido", lambda: {PE: {"peru": {"peru-server": {**OK, "at": "2026-12-31T02:00:00+00:00"}}}})
    dicho = causas.en_la_corrida([{"url": PE, "status": 403}])
    assert f"[{FUERA}]" in dicho and "el recolector del Perú" in dicho
    dicho = causas.en_la_corrida([{"url": "https://otra.gob.pe/", "status": 403}])  # nadie la midió en el Perú
    assert f"[{SIN}]" in dicho and "medirla desde el Perú antes de darla por perdida" in dicho


def test_una_fuente_caida_dice_su_causa_en_los_avisos_de_la_corrida(monkeypatch):
    from enso.fetch import FetchError

    class Rechaza:
        def get(self, urls, **_):
            raise FetchError("sin respuesta válida", [{"url": urls[0], "status": 403}])

    src = next(s for s in observatory.SOURCES if not s.fetch)
    monkeypatch.setattr(causas, "_medido", lambda: {u: {"peru": {"peru-server": {**OK, "at": "2026-12-31T02:00:00+00:00"}}} for u in src.urls})
    log = observatory.EventLog()
    got = observatory.acquire(src, Rechaza(), None, observatory.PreviousPublication(None), log)
    assert not got.ok
    dicho = next(e.message for e in log.events if e.code == "unreachable")
    assert f"[{FUERA}]" in dicho and '"status": 403' in dicho


def test_el_latido_de_la_mac_dice_la_causa_de_cada_falla():
    entradas = [{"url": PE, "status": 404, "class": "http-4xx"}, {"url": OTRA, "status": 403, "class": "http-403"}]
    fallas = peru_collector.heartbeat({"entries": entradas}, "sin-fuentes")["failures"]
    assert [f["causa"] for f in fallas] == [DIRECCION, SIN]


# --- Las que están fuera del registro ------------------------------------------------------------------------------------------

BUENA = {"id": "x", "fuente": "X", "medida": "m", "url": PE, "expect": "html", "sonda": True, "ruta": "r", "respaldo": "b", "nota": "n"}


@pytest.mark.parametrize("cambio, dice", [
    ({}, None), ({"ruta": ""}, "falta «ruta»"), ({"url": "http://x.pe/"}, "https"), ({"url": PE + "despachos.XLSX"}, "no un archivo"), ({"causa": ROBOTS, "prueba": "p"}, "no se escribe"),
    ({"sonda": False}, "tiene que decir una causa"), ({"sonda": False, "causa": ROBOTS}, "con qué prueba"),
    ({"sonda": False, "causa": ROBOTS, "prueba": "p"}, None), ({"sonda": False, "causa": "porque-si", "prueba": "p"}, "una causa de enso.causas")])
def test_una_candidata_sin_su_prueba_no_entra(cambio, dice):
    faltas = candidatas.valida([{**BUENA, **cambio}])
    assert (faltas == []) if dice is None else any(dice in f for f in faltas)


def test_las_candidatas_del_repositorio_son_validas_y_lo_que_ya_esta_en_el_registro_no_se_mide_dos_veces():
    todas = candidatas.carga()
    assert candidatas.valida(todas) == [] and candidatas.valida(todas * 2)
    en_registro = {u for s in registry.build(reach={})["sources"] for u in s["by_url"]}
    assert not en_registro & set(candidatas.por_medir(todas))


def test_las_candidatas_se_miden_solas_desde_los_dos_lugares():
    """La semanal de GitHub y la de cada noche en el Perú piden lo mismo, y saben qué esperar."""
    reg = registry.build(reach={})
    medibles = candidatas.por_medir(candidatas.carga())
    assert medibles and {c["url"]: c["expect"] for c in reg["candidatas"]} == medibles
    assert medibles.items() <= probe_sources._expects(reg).items()
    publicado = json.loads(json.dumps(reg))
    assert set(medibles) <= set(peru_collector.probe_targets(publicado, set()))
    pedida = next(iter(medibles))
    assert pedida not in peru_collector.probe_targets(publicado, {pedida}), "lo que la noche ya pidió no se mide otra vez"


def test_un_registro_viejo_sin_candidatas_se_sigue_leyendo():
    assert peru_collector.candidatas({"sources": []}) == {} == peru_collector.candidatas({"candidatas": ["x", {"url": 3}]})


# --- La tabla ------------------------------------------------------------------------------------------------------------------

def _registro(**urls) -> dict:
    return {"sources": [{"name": n, "url": u, "by_url": {u: {"channels": c}}} for n, (u, c) in urls.items()]}


def _medida(**por_lugar) -> dict:
    lugares = {"actions": "github-actions", "peru": "peru-server"}
    return {k: {lugares[k]: {**v, "at": f"2026-12-{dia:02d}T02:00:00+00:00", "vantage": lugares[k]}} for k, (v, dia) in por_lugar.items()}


def test_la_tabla_dice_ruta_ultima_buena_causa_y_a_quien_le_toca():
    reg = _registro(Abre=("https://a.gob.pe/", ["actions"]), Lugar=("https://b.gob.pe/", ["peru-server"]), Nada=("https://c.gob.pe/", []))
    reach = {"https://a.gob.pe/": _medida(actions=(OK, 28)), "https://b.gob.pe/": _medida(actions=(m("http-403", 403), 28), peru=(OK, 30)),
             "https://c.gob.pe/": _medida(actions=(m("http-403", 403), 28), peru=(m("http-403", 403), 30))}
    dicho = rutas.escribe(reg, reach, [])
    assert "https://a.gob.pe/" not in dicho and "De 3 direcciones del registro, 1 responden fuera del Perú" in dicho
    fila = {n: next(x for x in dicho.splitlines() if x.startswith(f"| [{n}]")) for n in ("Lugar", "Nada")}
    assert "recolector del Perú | 2026-12-30 desde el Perú" in fila["Lugar"] and causas.CAUSAS[FUERA].dice in fila["Lugar"]
    assert "| ninguna | nunca, desde que se mide" in fila["Nada"] and causas.CAUSAS[NOMBRE].dice in fila["Nada"]


def test_una_mala_noche_no_borra_el_ultimo_dia_que_respondio():
    """Sin guardarlo, una fuente que abría ayer salía «nunca, desde que se mide»."""
    data = {"urls": {}}
    for dia, r in ((28, OK), (29, m("timeout")), (30, m("http-5xx", 503))):
        probe_sources._put(data, PE, {**r, "at": f"2026-12-{dia}T02:00:00+00:00", "vantage": "peru-server"})
    probe_sources._put(data, PE, {**m("http-403", 403), "at": "2026-12-30T03:00:00+00:00", "vantage": "github-actions"})
    dicho = rutas.escribe(_registro(Una=(PE, ["peru-server"])), data["urls"], [])
    assert "2026-12-28 desde el Perú" in dicho and causas.CAUSAS[FALLA].dice in dicho
    probe_sources._put(data, PE, {**OK, "at": "2026-12-31T02:00:00+00:00", "vantage": "peru-server"})
    assert "ok_at" not in data["urls"][PE]["peru"]["peru-server"]


def test_lo_medido_manda_sobre_lo_anotado_a_mano():
    c = {**BUENA, "medido": {"fuera": {**OK, "at": "2026-12-01T00:00:00+00:00"}}}
    assert "su página responde a nuestro programa" in rutas.escribe({"sources": []}, {}, [c])
    reach = {PE: _medida(actions=(m("http-403", 403), 28), peru=(m("http-403", 403), 30))}
    assert causas.CAUSAS[NOMBRE].dice in rutas.escribe({"sources": []}, reach, [c])


def test_el_registro_avisa_si_la_tabla_quedo_vieja(tmp_path, capsys):
    out = tmp_path / "sources.json"
    assert build_registry.main(["--out", str(out)]) == 0 == build_registry.main(["--check", "--out", str(out)])
    (tmp_path / "RUTAS.md").write_text("a mano", encoding="utf-8")
    assert build_registry.main(["--check", "--out", str(out)]) == 1 and "RUTAS.md no está al día" in capsys.readouterr().out


# --- Las que se mudaron --------------------------------------------------------------------------------------------------------

VIEJA, NUEVA = "https://spij.ejemplo.gob.pe/", "https://spijweb.ejemplo.gob.pe/inicio"


@pytest.mark.parametrize("cuerpo, a", [
    ('<html><head><meta http-equiv="refresh" content="0; url=/spij-ext-web/"></head></html>', VIEJA + "spij-ext-web/"),
    (f"<META HTTP-EQUIV='Refresh' CONTENT=\"5;URL='{NUEVA}'\">", NUEVA),
    ('<meta http-equiv=refresh content="0;url=/ver?a=1&amp;b=2">', VIEJA + "ver?a=1&b=2"),
    (f'<script>window.location.href = "{NUEVA}";</script>', NUEVA), (f"<script>location.replace('{NUEVA}')</script>", NUEVA),
    (f"<script>top.location='{NUEVA}'</script>", NUEVA),
    ('<meta http-equiv="refresh" content="300">', None),                     # se recarga sola: no se mudó
    (f'<!-- <meta http-equiv="refresh" content="0; url={NUEVA}"> -->', None),  # anulado por quien la escribió
    ('<script>location.href="mailto:mesa@ejemplo.gob.pe"</script>', None), ('<script>location.href="javascript:void(0)"</script>', None),
    ('<meta http-equiv="refresh" content="0; url=http://[mal/">', None), (f'<meta http-equiv="refresh" content="0; url={VIEJA}">', None),
    (f"<script>location='{NUEVA}'</script>" + "x" * mudanza.CORTA, None), ("", None)])
def test_una_pagina_que_solo_lleva_a_otra_parte_dice_a_donde(cuerpo, a):
    assert mudanza.a_donde(VIEJA, VIEJA, cuerpo.encode()) == a


@pytest.mark.parametrize("pedida, final, mudada", [
    ("https://www.indeci.gob.pe/", "https://portal.indeci.gob.pe/", True), ("http://a.gob.pe/x", "https://a.gob.pe/y", False),
    ("https://www.a.gob.pe/", "https://a.gob.pe/", False), ("https://a.gob.pe/", "https://www.a.gob.pe/inicio", False)])
def test_mudarse_es_cambiar_de_servidor(pedida, final, mudada):
    assert mudanza.a_donde(pedida, final, b"<html>" + b"x" * 5000) == (final if mudada else None)


def test_una_pagina_corta_llena_de_aperturas_no_demora():
    antes = time.perf_counter()
    for trozo in (b"<meta ", b"<!--", b"refresh url", b"location=", b"location.replace("):
        mudanza.a_donde(VIEJA, VIEJA, (trozo * mudanza.CORTA)[:mudanza.CORTA])
    assert time.perf_counter() - antes < 1


def _sonda(monkeypatch, paginas: dict, lugar: str) -> dict:
    """``probe_sources.probe`` sin red: ``paginas`` es {url: (código, cabeceras, cuerpo)}."""
    def red(pedido):
        codigo, cabeceras, cuerpo = paginas.get(str(pedido.url), (404, {}, ""))
        return httpx.Response(codigo, headers={"content-type": "text/html", **cabeceras}, text=cuerpo)

    real = httpx.Client
    monkeypatch.setattr(probe_sources.httpx, "Client", lambda **kw: real(**{**kw, "transport": httpx.MockTransport(red)}))
    monkeypatch.setattr(probe_sources.time, "sleep", lambda s: None)
    return probe_sources.probe([VIEJA], lugar, expect={VIEJA: "html"})[VIEJA]


LLENA = "<html><body>" + "datos " * 200 + "</body></html>"


@pytest.mark.parametrize("vieja, lleva_a, clase", [
    ((200, {}, f'<meta http-equiv="refresh" content="0; url={NUEVA}?sesion=9">'), NUEVA, "empty"),  # lo que va tras el «?» no se publica
    ((302, {"location": NUEVA}, ""), NUEVA, "ok"), ((200, {}, LLENA), None, "ok"),
    ((200, {}, '<script>location="http://192.168.1.1/bloqueado"</script>'), None, "empty")])
def test_la_medicion_anota_a_donde_lleva_y_nunca_un_equipo_de_la_casa(monkeypatch, vieja, lleva_a, clase):
    got = _sonda(monkeypatch, {VIEJA: vieja, NUEVA: (200, {}, LLENA)}, "peru-server")
    assert (got.get("lleva_a"), got["class"]) == (lleva_a, clase) and "192.168" not in str(got) and "sesion" not in str(got)


def test_la_tabla_dice_a_donde_se_mudo_antes_de_que_la_apaguen():
    """El SPIJ: calla fuera del Perú y ahí contesta con una página que solo redirige. El portal del INDECI llevaba al nuevo hasta que lo apagaron."""
    corta, lleva = {**m("empty", 200), "lleva_a": NUEVA}, {**OK, "lleva_a": "https://portal.ejemplo.gob.pe/"}
    otra = "https://www.ejemplo.gob.pe/"
    assert causas.diagnostica(VIEJA, m("timeout"), corta) == DIRECCION and causas.diagnostica(VIEJA, m("timeout"), m("empty", 200)) == FORMATO
    reg = _registro(Spij=(VIEJA, []), Portal=(otra, []))
    reach = {VIEJA: _medida(actions=(m("timeout"), 28), peru=(corta, 30)), otra: _medida(actions=(lleva, 28))}
    dicho = rutas.escribe(reg, reach, [])
    assert f"probar {NUEVA}, a donde lleva ahora" in next(x for x in dicho.splitlines() if x.startswith("| [Spij]"))
    assert f"- [Portal]({otra}) lleva a https://portal.ejemplo.gob.pe/" in dicho
    assert "Ninguna." in rutas.escribe(_registro(Portal=(otra, [])), {otra: _medida(actions=(OK, 28))}, [])
