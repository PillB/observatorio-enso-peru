"""Los paquetes de radar en Google Drive: la puerta de verdad (``tools/drive_puerta.js``) corre en node contra un Drive de mentira (``drive_google.mjs``) y
la computadora hace vueltas enteras. Lo que no se prueba aquí es el Google de verdad: eso lo hace ``--drive`` antes de prenderse."""
from __future__ import annotations

import hashlib
import http.server
import json
import os
import subprocess
import sys
import threading
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso import disco
from tests import radar_mentira as mentira
from tests.drive_mentira import CLAVE, LEE, URL, Google
from tests.radar_mentira import Senamhi, deja
from tools import drive, equipo, radar_archivo as ra, radar_drive as rd, radar_senamhi as rs

DIA = datetime(2026, 12, 22, tzinfo=timezone.utc)
EN_DRIVE = "Observatorio ENSO/radar/PIU/2026/12/"
FLUJO = Path(__file__).parents[2] / ".github/workflows/radar-desde-drive.yml"
SEIS = EN_DRIVE + "2026-12-22_06.xz"


@pytest.fixture
def google(monkeypatch):
    g = Google()
    monkeypatch.setattr(drive, "_manda", g.manda)
    monkeypatch.setenv(drive.ESCRIBE, CLAVE)
    yield g
    g.cierra()


@pytest.fixture
def dichos(monkeypatch):
    """Lo avisado en pantalla."""
    salen = []
    monkeypatch.setattr(equipo, "avisa_en_pantalla", salen.append)
    return salen


@pytest.fixture
def mudanza(tmp_path, monkeypatch, google, dichos):
    """Una computadora con cuatro paquetes de Piura por pasar y la puerta puesta: (su carpeta, el SENAMHI, el Google)."""
    mentira.achica(monkeypatch)
    monkeypatch.setattr(rs.shutil, "disk_usage", lambda _: rs.shutil._ntuple_diskusage(5e11, 1e11, 4e11))
    raiz, s = tmp_path / "radar", Senamhi(guarda=0)
    deja(raiz, "PIU", [DIA + timedelta(minutes=30 * k) for k in range(48)])
    s.vuelta(raiz), s.vuelta(raiz)
    assert rd.pone(raiz, URL).startswith("Listo")
    google.pedidos.clear()
    google.reloj = lambda: s.ahora.timestamp()
    assert cuantos(raiz) == (4, 0)
    return raiz, s, google


def cuantos(raiz: Path) -> tuple[int, int]:
    a = ra.Archivo(raiz)
    salen = len(a.paquetes("aquí", "copiado")), len(a.paquetes("disco"))
    a.cierra()
    return salen


def aqui(raiz: Path) -> list[str]:
    return sorted(p.name for p in (raiz / "paquetes").rglob("*.xz"))


def paquetes_en(g: Google) -> list[str]:
    return sorted(k for k, f in g.hay().items() if k.startswith(EN_DRIVE) and k.endswith(".xz") and not f["trashed"])


def sacadas(raiz: Path) -> int:
    return int(rs.saca(raiz, "PIU", "2026-12-22").split()[0])


def pasan(s: Senamhi, raiz: Path, vueltas: int, cada: timedelta = timedelta(minutes=5)) -> None:
    for _ in range(vueltas):
        s.ahora += cada
        s.vuelta(raiz)


# --- Nada se borra de aquí hasta que Drive dice que lo tiene entero ---------------------------------------------------

DANOS = {"nada": lambda g: None, "lo borran": lambda g: g.borra(SEIS), "llegó distinto": lambda g: g.toca(SEIS, texto="otra cosa"),
         "va a la papelera": lambda g: g.toca(SEIS, trashed=True), "su carpeta va a la papelera": lambda g: g.toca(EN_DRIVE, trashed=True),
         "borran su carpeta": lambda g: g.borra(EN_DRIVE)}


@pytest.mark.parametrize("que_pasa", DANOS)
def test_lo_de_aqui_se_borra_recien_cuando_otra_vuelta_le_pregunta_a_drive(mudanza, que_pasa):
    raiz, s, g = mudanza
    s.vuelta(raiz)
    assert (len(aqui(raiz)), cuantos(raiz), len(paquetes_en(g))) == (4, (4, 0), 4), "subió y todavía no se borra"
    DANOS[que_pasa](g)
    s.vuelta(raiz)
    quedan = {"nada": 0, "su carpeta va a la papelera": 4, "borran su carpeta": 4}.get(que_pasa, 1)
    avisos = [a for a in equipo.lee_estado(raiz)["avisos"] if "no quedó bien en Google Drive" in a]
    assert (len(aqui(raiz)), len(avisos)) == (quedan, quedan)
    pasan(s, raiz, 4, timedelta(hours=7))
    assert (aqui(raiz), cuantos(raiz)[0], sacadas(raiz)) == ([], 0, 48)


def test_si_un_dia_drive_deja_de_dar_la_huella_se_baja_y_se_compara(mudanza):
    raiz, s, g = mudanza
    s.vuelta(raiz)
    g.cambia(sinHuella=True)
    g.toca(SEIS, texto="otra cosa")
    s.vuelta(raiz)
    assert "2026-12-22_06.xz" in " ".join(aqui(raiz)).replace("-2.xz", ".xz") and len(aqui(raiz)) == 1 and "baja" in g.pedidos


def test_lo_que_ya_hay_en_drive_no_se_pisa_y_el_otro_toma_otro_nombre(mudanza):
    raiz, s, g = mudanza
    pasan(s, raiz, 2)
    antes = {k: f["sha256"] for k, f in g.hay().items()}
    (raiz / "indice.sqlite").unlink()
    deja(raiz, "PIU", [DIA + timedelta(hours=1)], manchas=[(5, 5, 8, 4)])
    pasan(s, raiz, 3)
    ahora = {k: f["sha256"] for k, f in g.hay().items()}
    assert antes.items() <= ahora.items() and ahora.keys() - antes.keys() == {EN_DRIVE + "2026-12-22_00-2.xz"} and aqui(raiz) == []


def test_con_drive_parado_el_tope_no_borra_nada_y_se_avisa(mudanza, monkeypatch, dichos):
    """Con un disco externo sí borra lo más viejo; aquí la regla es que nada se borra sin haber subido."""
    raiz, s, g = mudanza
    monkeypatch.setattr(ra, "TOPE_BYTES", 1)
    monkeypatch.setattr(drive, "_manda", lambda *_: (200, b"<title>Error</title>"))
    pasan(s, raiz, 3)
    assert (len(aqui(raiz)), equipo.lee_estado(raiz)["borradas"]) == (4, 0) and any("No se borra ninguna" in d for d in dichos)


# --- Lo que puede salir mal, y lo que se le dice a la persona ---------------------------------------------------------

PAGINA = b"<!DOCTYPE html><html><head><title>%s</title></head></html>"
SALE_MAL = [
    # (qué contesta, código, qué dice, si solo la persona lo arregla)
    ("sin internet", OSError("[Errno 8] nodename nor servname provided"), "sin-red", "¿hay internet?", False),
    ("se corta", ConnectionResetError("cortada"), "sin-red", "¿hay internet?", False),
    ("se demora", TimeoutError("timed out"), "sin-red", "TimeoutError", False),
    ("la borraron", (404, PAGINA % "No se encontró la página".encode()), "no-esta", "--drive", True),
    ("perdió el permiso", (200, PAGINA % b"Authorization needed"), "no-esta", "Authorization needed", True),
    ("pide iniciar sesión", (403, PAGINA % b"Access denied"), "acceso", "(Anyone)", True),
    ("se cayó Google", (500, PAGINA % b"Error"), "google", "error suyo", False),
    ("no acepta el pedido", (405, PAGINA % b"Error"), "google", "HTTP 405", False),
    ("vacío", (200, b""), "no-esta", "HTTP 200", True),
    ("no es lo que se espera", (200, b"[]"), "forma", "no entiende", False),
    ("otra versión", (200, b'{"bien": true, "version": 99}'), "version", "99 en vez de 1", True),
    ("sin el dato del espacio", (200, b'{"bien": true, "version": 1, "carpeta": "%s"}'), "forma", "espacio sin", False),
    ("clave que no es", (200, b'{"bien": false, "version": 1, "codigo": "clave", "dice": "x"}'), "clave", "no reconoce la clave", True),
    ("demasiados pedidos", (200, b'{"bien": false, "version": 1, "codigo": "drive-userRateLimitExceeded", "dice": "x"}'), "drive-userRateLimitExceeded", "suele pasar solo", False),
    ("se acabó lo del día", (200, '{"bien": false, "version": 1, "codigo": "error", "dice": "Service invoked too many times for one day: urlfetch."}'.encode()), "error", "too many times", False),
]


def _con_su_carpeta(responde, raiz: Path):
    if isinstance(responde, Exception):
        return responde
    return responde[0], responde[1].replace(b"%s", equipo.lee_estado(raiz)["disco"]["id"][6:].encode())


@pytest.mark.parametrize("responde, codigo, texto, de_la_persona", [x[1:] for x in SALE_MAL], ids=[x[0] for x in SALE_MAL])
def test_cada_falla_se_dice_con_lo_que_hay_que_hacer_no_pierde_nada_y_despues_sigue(mudanza, dichos, responde, codigo, texto, de_la_persona):
    raiz, s, g = mudanza
    g.pasa = [_con_su_carpeta(responde, raiz)] * 3
    assert s.vuelta(raiz) == 1
    como = equipo.lee_estado(raiz)["drive"]
    assert (como["codigo"], texto in como["motivo"], equipo.lee_estado(raiz)["fallas"]) == (codigo, True, [como["motivo"]])
    assert (len(aqui(raiz)), len(dichos)) == (4, int(de_la_persona))
    linea = next(x for x in rs.informe(raiz, s.ahora)[0] if "Google Drive" in x)
    assert [x in linea for x in ("FALTA  Google Drive, desde el 2", texto, "4 por pasar")] == [True] * 3
    g.pasa.clear()
    pasan(s, raiz, 2, timedelta(hours=7))
    assert (aqui(raiz), equipo.lee_estado(raiz)["drive"], sacadas(raiz)) == ([], {}, 48)


def test_la_espera_crece_hasta_seis_horas_y_no_vale_la_de_un_reloj_adelantado(mudanza, dichos):
    raiz, s, g = mudanza
    g.pasa = [OSError("sin red")] * 1000
    veces = []
    for _ in range(12 * 30):
        antes = len(g.pedidos)
        pasan(s, raiz, 1)
        if len(g.pedidos) > antes:
            veces.append(s.ahora)
    entre = [(b - a).total_seconds() / 60 for a, b in zip(veces, veces[1:])]
    assert [round(x / 5) * 5 for x in entre[:4]] == [5, 10, 20, 40] and 355 <= max(entre) <= 365 and len(dichos) == 1, "se avisa una vez, pasado un día"
    g.pasa.clear()
    s.ahora -= timedelta(days=30)
    s.vuelta(raiz)
    assert "sube" in g.pedidos


def test_si_algo_alcanzo_a_pasar_la_espera_vuelve_a_cinco_minutos(mudanza):
    raiz, s, g = mudanza
    g.pasa = [OSError("sin red")] * 3
    pasan(s, raiz, 3, timedelta(hours=1))
    assert equipo.lee_estado(raiz)["drive"]["veces"] == 3
    g.pasa = [None, None, None, OSError("sin red")]  # estado, mira, sube uno y se corta en el segundo
    pasan(s, raiz, 1, timedelta(hours=1))
    assert (len(paquetes_en(g)), equipo.lee_estado(raiz)["drive"]["veces"]) == (1, 1)


def test_si_la_respuesta_se_pierde_no_queda_repetido(mudanza):
    raiz, s, g = mudanza
    g.pasa = [None, None, "se pierde"]  # estado, mira y el primero que sube
    s.vuelta(raiz)
    assert g.pedidos == ["estado", "mira", "sube"] and len(paquetes_en(g)) == 1
    pasan(s, raiz, 3)
    assert (aqui(raiz), len([f for f in g.orden("hay")["archivos"] if f["name"].endswith(".xz")])) == ([], 4)


def test_recien_creado_puede_no_aparecer_en_las_busquedas_y_no_se_hace_otra_carpeta(mudanza):
    raiz, s, g = mudanza
    g.cambia(demora=6)
    pasan(s, raiz, 3)
    carpetas = [f["donde"] for f in g.orden("hay")["archivos"] if "size" not in f]
    assert len(carpetas) == len(set(carpetas)) and sacadas(raiz) == 48
    g.cambia(demora=0)
    pasan(s, raiz, 2)
    assert aqui(raiz) == []


def test_un_paquete_demasiado_grande_no_deja_esperando_a_los_demas(mudanza, monkeypatch):
    raiz, s, _ = mudanza
    pesos = sorted(p.stat().st_size for p in (raiz / "paquetes").rglob("*.xz"))
    monkeypatch.setattr(drive, "MAXIMO", pesos[-1] - 1)
    pasan(s, raiz, 2)
    assert len(aqui(raiz)) == pesos.count(pesos[-1]) < 4 and any("más grande de lo que Google acepta" in a for a in equipo.lee_estado(raiz)["avisos"])


@pytest.mark.parametrize("libre, sube", [(drive.RESERVA - 1, False), (drive.RESERVA, True)])
def test_deja_lugar_para_gmail(mudanza, dichos, libre, sube):
    raiz, s, g = mudanza
    g.cambia(limite=15e9, usado=15e9 - libre)
    s.vuelta(raiz)
    assert bool(paquetes_en(g)) == sube and any("Gmail" in d for d in dichos) != sube


def test_una_cuenta_sin_limite_sirve(mudanza):
    raiz, s, g = mudanza
    g.cambia(limite=0)
    pasan(s, raiz, 2)
    assert aqui(raiz) == [] and "sin límite de espacio" in "\n".join(rs.informe(raiz, s.ahora)[0])


def test_con_la_carpeta_en_la_papelera_se_para_y_al_restaurarla_sigue(mudanza, dichos):
    raiz, s, g = mudanza
    s.vuelta(raiz)
    g.toca("Observatorio ENSO/", trashed=True)
    s.vuelta(raiz)
    assert len(aqui(raiz)) == 4 and "conviene restaurarla" in dichos[0]
    g.toca("Observatorio ENSO/", trashed=False)
    pasan(s, raiz, 1)
    assert aqui(raiz) == []


def test_la_persona_puede_mover_y_renombrar_la_carpeta(mudanza):
    raiz, s, g = mudanza
    s.vuelta(raiz)
    g.toca("Observatorio ENSO/", name="Mis radares", parents=["otra"])
    pasan(s, raiz, 1)
    assert aqui(raiz) == [] and sacadas(raiz) == 48


def test_lo_que_no_entra_en_una_vuelta_sigue_en_la_otra(mudanza, monkeypatch):
    raiz, s, g = mudanza

    def despacio(*con):
        s.ahora += timedelta(seconds=70)
        return g.manda(*con)
    monkeypatch.setattr(drive, "_manda", despacio)
    for _ in range(8):
        antes = s.ahora
        s.vuelta(raiz)
        assert s.ahora - antes < timedelta(seconds=rs.DURA_S + 2 * 70 + 10), "lo que ya empezó termina: a lo más, preguntar por uno y subirlo"
        s.ahora = antes + timedelta(minutes=5)
    assert aqui(raiz) == []


# --- Lo que se pide de vuelta -----------------------------------------------------------------------------------------

def test_si_falta_uno_en_drive_el_estado_y_sacar_lo_dicen(mudanza):
    raiz, s, g = mudanza
    pasan(s, raiz, 2)
    lineas = rs.informe(raiz, s.ahora)[0]
    assert any("Google Drive, bien: 4 paquetes allá y 0 por pasar; quedan 15.0 GB" in x for x in lineas) and not any("ya no están" in x for x in lineas)
    g.toca(SEIS, trashed=True)
    assert any("FALTA  1 paquetes que ya no están en Google Drive: PIU/2026-12-22_06.xz" in x for x in rs.informe(raiz, s.ahora)[0])
    with pytest.raises(LookupError, match="papelera de Drive"):
        rs.saca(raiz, "PIU", "2026-12-22")


def test_lo_que_baja_danado_no_pasa_por_bueno(mudanza):
    raiz, s, g = mudanza
    pasan(s, raiz, 2)
    g.toca(SEIS, texto="otra cosa")
    with pytest.raises(LookupError, match="no es el que se guardó"):
        rs.saca(raiz, "PIU", "2026-12-22")


def test_una_primera_pagina_vacia_no_quiere_decir_que_no_haya_nada(mudanza):
    """Una búsqueda de Drive puede dar una página vacía y seguir en otra: quedarse en la primera haría otra carpeta y subiría todo otra vez."""
    raiz, s, g = mudanza
    elegido = g.elegido()
    g.cambia(primeraVacia=True)
    pasan(s, raiz, 2)
    assert (cuantos(raiz), len(paquetes_en(g)), g.elegido()) == ((0, 4), 4, elegido)


def test_la_copia_de_las_tormentas_lleva_tambien_lo_de_drive(tmp_path):
    """El pronóstico de radar corre desde esa copia. Sin OpenCV, así también se nota donde la prueba entera se salta (tests/test_radar_vivo.py)."""
    te = pytest.importorskip("tools.tormentas_equipo")
    te.copia_programa(te.PYTHON.parent, tmp_path / "programa")
    orden = "import sys; sys.path.insert(0, 'programa/python'); from tools import radar_archivo; print(radar_archivo.drive.__file__)"
    r = subprocess.run([sys.executable, "-I", "-c", orden], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert r.stdout.strip().endswith("programa/python/tools/drive.py"), r.stderr


def test_otra_computadora_trae_unos_dias_solo_con_la_clave_que_lee(mudanza, tmp_path, monkeypatch, capsys):
    """Así pasa de Drive a GitHub: queda un archivo como el de la computadora, y lo entero no se baja dos veces."""
    raiz, s, g = mudanza
    pasan(s, raiz, 2)
    monkeypatch.delenv(drive.ESCRIBE)
    monkeypatch.setenv(drive.LEE, LEE)
    monkeypatch.setenv("ENSO_DRIVE_URL", URL)
    g.cambia(pagina=3)
    g.pedidos.clear()
    for nuevos in (4, 0):
        assert rd.main([str(tmp_path / "otra"), "PIU", "2026-12-22", "2026-12-23"]) == 0
        assert f"4 paquetes de PIU en {tmp_path / 'otra'}, {nuevos} recién bajados. Sin ninguno: 2026-12-23" in capsys.readouterr().out
    assert g.pedidos.count("baja") == 4
    a = ra.Archivo(tmp_path / "otra")
    assert len(list(a.saca("PIU", "2026-12-22"))) == 48
    a.cierra()


@pytest.mark.parametrize("url, pide, sale, dice", [(URL, ("PIU", "2026-12-23", "2026-12-22"), 1, "después de"), (URL, ("ICA", "2026-12-22", "2026-12-23"), 1, "ningún paquete de ICA"),
                                                   ("", ("PIU", "2026-12-22", "2026-12-23"), 2, "falta ENSO_DRIVE_URL en el entorno")])
def test_si_no_hay_que_traer_lo_dice_y_no_termina_bien(google, tmp_path, monkeypatch, capsys, url, pide, sale, dice):
    google.elegido()
    monkeypatch.setenv("ENSO_DRIVE_URL", url)
    monkeypatch.setenv(drive.LEE, LEE)
    with pytest.raises(SystemExit) as x:
        sys.exit(rd.main([str(tmp_path / "otra"), *pide]))
    assert x.value.code == sale and dice in capsys.readouterr().err


# --- La puerta --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("clave, pueden", [(CLAVE, {"prepara", "sube", "estado", "mira", "lista", "baja"}), (LEE, {"estado", "mira", "lista", "baja"}), ("x" * 64, set()), ("", set())])
def test_que_puede_hacer_cada_clave(google, tmp_path, clave, pueden):
    e = google.elegido()
    f = google.drive(e)._sube("prueba/a.txt", b"hola", hashlib.sha256(b"hola").hexdigest())
    con = {"sube": {"ruta": "prueba/b.txt", "datos": "aG9sYQ==", "sha256": f.sha256}, "mira": {"rutas": ["prueba/a.txt"]}, "baja": {"id": f.id}}
    logra = set()
    for hace in ("prepara", "sube", "estado", "mira", "lista", "baja"):
        r = json.loads(google.manda(URL, json.dumps({"clave": clave, "hace": hace, "carpeta": e["id"][6:], **con.get(hace, {})}).encode())[1])
        assert r["bien"] or r["codigo"] == "clave"
        logra |= {hace} if r["bien"] else set()
    assert logra == pueden


@pytest.mark.parametrize("pedido, codigo", [
    ({"hace": "constructor"}, "pedido"), ({"hace": "borra"}, "pedido"), ({"hace": "mira", "rutas": ["radar/../x"]}, "pedido"),
    ({"hace": "mira", "rutas": ["a' or name contains '"]}, "pedido"), ({"hace": "mira", "rutas": ["radar/a"] * 51}, "pedido"),
    ({"hace": "baja", "id": "../about?x=aaaaaaaaaaaaa"}, "pedido"), ({"hace": "sube", "ruta": "radar/a", "datos": "aG9sYQ==", "sha256": "0"}, "llego-mal"),
    ({"hace": "estado", "carpeta": "noexistenoexiste"}, "carpeta")])
def test_la_puerta_no_acepta_cualquier_cosa(google, pedido, codigo):
    e = google.elegido()
    with pytest.raises(drive.Falla) as x:
        drive._entiende(*google.manda(URL, json.dumps({"clave": CLAVE, "carpeta": e["id"][6:], **pedido}).encode()))
    assert x.value.codigo == codigo and not [k for k in google.hay() if k != "Observatorio ENSO/"]


def test_la_puerta_no_pone_otro_archivo_distinto_con_el_mismo_nombre(google):
    """El programa pregunta antes, y entre la pregunta y la subida puede haber entrado otro: la puerta tiene la última palabra."""
    d = google.drive(google.elegido())
    d._sube("prueba/a.txt", b"hola", hashlib.sha256(b"hola").hexdigest())
    with pytest.raises(drive.Falla) as x:
        d._sube("prueba/a.txt", b"chau", hashlib.sha256(b"chau").hexdigest())
    assert x.value.codigo == "otro" and google.hay()["Observatorio ENSO/prueba/a.txt"]["sha256"] == hashlib.sha256(b"hola").hexdigest()


def test_dos_a_la_vez_esperan_y_la_cuenta_llena_se_dice(google):
    e, suma = google.elegido(), hashlib.sha256(b"hola").hexdigest()
    for con, codigo in (({"ocupada": True}, "ocupada"), ({"ocupada": False, "limite": 3}, "lleno"), ({"limite": 0, "motivo": [401, "authError"]}, "no-esta")):
        google.cambia(**con)
        with pytest.raises(drive.Falla) as x:
            google.drive(e)._sube("prueba/a.txt", b"hola", suma)
        assert x.value.codigo == codigo


def test_la_puerta_solo_pide_permiso_para_lo_que_ella_crea():
    m = json.loads(drive.MANIFIESTO.read_text(encoding="utf-8"))
    assert {p.rsplit("/", 1)[1] for p in m["oauthScopes"]} == {"drive.file", "script.external_request"}
    assert all(u.startswith("https://www.googleapis.com/") for u in m["urlFetchWhitelist"]) and m["webapp"] == {"executeAs": "USER_DEPLOYING", "access": "ANYONE_ANONYMOUS"}


# --- La red -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("a_donde, codigo", [
    ("https://script.googleusercontent.com/macros/echo?x=1", None), ("https://accounts.google.com/ServiceLogin", "acceso"),
    ("http://script.googleusercontent.com/macros/echo", "forma"), ("https://script.googleusercontent.com.ejemplo.invalid/", "forma")])
def test_solo_sigue_desvios_a_google_y_no_vuelve_a_mandar_la_clave(a_donde, codigo):
    pedido = urllib.request.Request(URL, data=b"la clave", headers={"User-Agent": "x"})
    if codigo:
        with pytest.raises(drive.Falla) as x:
            drive._SoloGoogle().redirect_request(pedido, None, 302, "", {}, a_donde)
        assert x.value.codigo == codigo
    else:
        nuevo = drive._SoloGoogle().redirect_request(pedido, None, 302, "", {}, a_donde)
        assert (nuevo.data, nuevo.get_method()) == (None, "GET")


class _Local(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        """Callado."""

    def do_POST(self):
        self.server.visto = self.path, self.headers["User-Agent"], self.headers["Content-Type"], self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(500 if self.path == "/mal" else 200)
        self.send_header("Content-Length", "4")
        self.end_headers()
        self.wfile.write(b"hola")


def test_la_clave_va_adentro_del_pedido_y_se_presenta_sin_decir_de_quien_es():
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Local)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        donde = f"http://127.0.0.1:{servidor.server_port}"
        assert drive._manda(f"{donde}/exec", b'{"clave": "x"}') == (200, b"hola") and servidor.visto == ("/exec", drive.UA, "text/plain; charset=utf-8", b'{"clave": "x"}')
        assert drive._manda(f"{donde}/mal", b"") == (500, b"hola")
    finally:
        servidor.shutdown()
        servidor.server_close()


# --- Ponerlo ----------------------------------------------------------------------------------------------------------

@pytest.fixture
def paso_a_paso(monkeypatch, google):
    """Lo copiado, lo abierto y lo que se le dice a la persona, que al final pega la URL."""
    copiado, abierto, dicho = [], [], []
    monkeypatch.setattr(rd, "_copia", copiado.append)
    monkeypatch.setattr(rd.subprocess, "run", lambda orden, **_: abierto.append(orden))
    monkeypatch.setattr("builtins.input", lambda texto: dicho.append(texto) or (URL if "4 de 4" in texto else ""))
    monkeypatch.setenv(drive.LEE, LEE)
    return copiado, abierto, dicho


def test_el_paso_a_paso_copia_la_puerta_con_las_huellas_y_sin_las_claves(tmp_path, paso_a_paso):
    copiado, abierto, dicho = paso_a_paso
    assert "se comprobó y se volvió a bajar" in rd.pone(tmp_path)
    puerta, manifiesto = copiado
    assert [puerta.count(hashlib.sha256(c.encode()).hexdigest()) for c in (CLAVE, LEE)] == [1, 1] and json.loads(manifiesto)
    a_la_vista = "".join(copiado + dicho) + (tmp_path / "estado.json").read_text()
    assert not [x for x in (CLAVE, LEE, "__HUELLA") if x in a_la_vista]
    assert abierto == [["open", rd.NUEVA]] and "Nueva implementación" in dicho[2]


def test_la_segunda_vez_cambia_la_puerta_que_habia_y_se_puede_dejar(tmp_path, paso_a_paso):
    """Con otra puerta no se podría leer lo de antes: Google le da a cada una solo lo que ella creó."""
    _, abierto, dicho = paso_a_paso
    rd.pone(tmp_path)
    antes = equipo.lee_estado(tmp_path)["disco"]
    assert "OJO" not in rd.pone(tmp_path) and equipo.lee_estado(tmp_path)["disco"] == antes
    assert abierto[1] == ["open", rd.PUERTAS] and "(New version)" in dicho[5]
    rd.pone(tmp_path, "no")
    assert equipo.lee_estado(tmp_path)["disco"] is None


def test_a_github_va_solo_la_clave_que_lee_y_el_portapapeles_queda_vacio(tmp_path, paso_a_paso):
    copiado, abierto, dicho = paso_a_paso
    with pytest.raises(RuntimeError, match="primero va"):
        rd.pone(tmp_path, "github")
    rd.pone(tmp_path)
    del copiado[:], abierto[:], dicho[:]
    antes = equipo.lee_estado(tmp_path)
    assert "Run workflow" in rd.pone(tmp_path, "github")
    assert (copiado, abierto, equipo.lee_estado(tmp_path)) == ([URL, LEE, ""], [["open", rd.SECRETOS]], antes)
    assert ["Name, ENSO_DRIVE_URL." in dicho[0], "Name, ENSO_DRIVE_CLAVE_LEE." in dicho[1], LEE in "".join(dicho)] == [True, True, False]


@pytest.mark.parametrize("url, pasa, dice", [
    ("https://script.google.com/d/abc/edit", [], "no es la URL"), ("http://script.google.com/macros/s/" + "x" * 30 + "/exec", [], "no es la URL"),
    (URL, [(403, b"<title>Access denied</title>")], "(Anyone)"), (URL, [None, None, (500, b"<title>Error</title>")], "error suyo")])
def test_si_la_prueba_no_sale_bien_no_se_prende(tmp_path, google, url, pasa, dice):
    google.pasa = pasa
    with pytest.raises((RuntimeError, OSError), match=dice):
        rd.pone(tmp_path, url)
    assert "disco" not in equipo.lee_estado(tmp_path)


def test_instalar_lleva_tambien_lo_que_se_pega(tmp_path, monkeypatch):
    monkeypatch.setattr(equipo, "programa_tarea", lambda *_: None)
    rs.instala(tmp_path)
    for que in (drive.PUERTA, drive.MANIFIESTO):
        assert (tmp_path / "programa/tools" / que.name).read_bytes() == que.read_bytes()


@pytest.mark.skipif(sys.platform != "darwin", reason="el llavero es de macOS")
def test_la_clave_se_guarda_en_el_llavero_de_verdad(monkeypatch):
    monkeypatch.setattr(drive, "SERVICIO", f"prueba.{uuid.uuid4().hex}")
    monkeypatch.delenv(drive.ESCRIBE, raising=False)
    assert drive.lee_clave() == ""
    clave = drive.asegura_clave(drive.ESCRIBE)
    try:
        assert len(clave) == 64 and drive.asegura_clave(drive.ESCRIBE) == drive.lee_clave() == clave
    finally:
        subprocess.run(["security", "delete-generic-password", "-s", drive.SERVICIO], capture_output=True, timeout=30)
    assert drive.lee_clave() == ""


def test_la_clave_no_va_como_argumento_y_un_llavero_cerrado_se_dice(monkeypatch):
    ordenes, guardada = [], []

    def security(orden, entrada=None):
        ordenes.append(orden)
        guardada.extend([entrada.split()[-1]] if entrada else [])
        return subprocess.CompletedProcess(orden, 0 if guardada or entrada else 44, f"{guardada[-1]}\n" if guardada else "", "")
    monkeypatch.delenv(drive.ESCRIBE, raising=False)
    monkeypatch.setattr(drive.sys, "platform", "darwin")
    monkeypatch.setattr(drive, "_llavero", security)
    clave = drive.asegura_clave(drive.ESCRIBE)
    assert clave == guardada[0] and clave not in str(ordenes)
    monkeypatch.setattr(drive, "_llavero", lambda *_: subprocess.CompletedProcess([], 36, "", "User interaction is not allowed."))
    with pytest.raises(drive.Falla, match="el llavero no entregó la clave.*not allowed"):
        drive.lee_clave()


# --- Una carpeta que se sincroniza no es un disco externo -------------------------------------------------------------

@pytest.mark.parametrize("nube", ["Library/CloudStorage/GoogleDrive-x/Mi unidad", "Library/CloudStorage/OneDrive-x", "Library/Mobile Documents/com~apple~CloudDocs", "enlace"])
def test_una_carpeta_de_la_nube_no_sirve_como_disco_ni_la_que_ya_estaba_elegida(tmp_path, nube):
    """Releer la copia ahí lee la de esta computadora: parecía guardada sin haber subido, y lo original se borraba."""
    donde = tmp_path / nube
    if nube == "enlace":
        (tmp_path / "Library/CloudStorage/x").mkdir(parents=True)
        donde.symlink_to(tmp_path / "Library/CloudStorage/x")
    else:
        donde.mkdir(parents=True)
    with pytest.raises(OSError, match="se sincroniza con la nube.*--drive"):
        disco.elige(donde, "Radar SENAMHI")
    (donde / disco.MARCA).write_text('{"id": "a"}')
    with pytest.raises(OSError, match="se sincroniza con la nube"):
        disco.puesto({"ruta": str(donde), "id": "a"})


# --- GitHub -----------------------------------------------------------------------------------------------------------

#: En vez de Python: anota con qué lo llaman, y falla la orden que se le diga.
SIN_PYTHON = """#!/bin/bash
echo "$@" >> "$ANOTA"
case "$*" in *"$FALLA"*) echo "no se pudo: sin red" >&2; exit 1;; esac
"""


@pytest.mark.skipif(sys.platform == "darwin", reason="date -d es el de Linux, donde corre este flujo")
@pytest.mark.parametrize("falla, corren", [("nada", 2), ("radar_drive", 1)])
def test_el_flujo_trae_los_mismos_dias_que_examina_y_si_no_los_trae_falla(tmp_path, falla, corren):
    yaml = pytest.importorskip("yaml")
    (paso,) = [s for s in yaml.safe_load(FLUJO.read_text(encoding="utf-8"))["jobs"]["examen"]["steps"] if "radar_drive" in s.get("run", "")]
    (tmp_path / "python").write_text(SIN_PYTHON)
    (tmp_path / "python").chmod(0o755)
    con = {"PATH": f"{tmp_path}:{os.environ['PATH']}", "ANOTA": str(tmp_path / "anota"), "FALLA": falla, "RUNNER_TEMP": str(tmp_path),
           "GITHUB_STEP_SUMMARY": str(tmp_path / "resumen"), "RADAR": "ICA", "DIAS": "3", "HASTA": "2027-01-02"}
    como = {"bash": ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c"], None: ["bash", "-e", "-c"]}[paso.get("shell")]  # como los llama GitHub
    r = subprocess.run([*como, paso["run"]], env=con, capture_output=True, text=True, timeout=30)
    ordenes = (tmp_path / "anota").read_text().splitlines()
    assert (r.returncode == 0, len(ordenes)) == (falla == "nada", corren), r.stderr
    assert ordenes[0].endswith("/radar ICA 2026-12-30 2027-01-02")
    assert corren == 1 or ordenes[1].endswith("--radar ICA --dias 3 --hasta 2027-01-02")


def test_el_flujo_no_guarda_ni_publica_las_imagenes():
    """El repositorio es público y las imágenes son del SENAMHI: ni artefacto, ni caché, ni rama, y solo a pedido."""
    yaml = pytest.importorskip("yaml")
    flujo = yaml.safe_load(FLUJO.read_text(encoding="utf-8"))
    usa = [s["uses"].split("@")[0] for s in flujo["jobs"]["examen"]["steps"] if "uses" in s]
    assert (usa, set(flujo[True]), flujo["permissions"]) == (["actions/checkout", "actions/setup-python"], {"workflow_dispatch"}, {"contents": "read"})
    assert "permissions" not in flujo["jobs"]["examen"]
