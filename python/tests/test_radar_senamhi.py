"""El programa que guarda las imágenes de radar del SENAMHI. El servidor de mentira responde como el de verdad el 24 de diciembre de
2026: la forma de la lista, los nombres y el 404 con mensaje de un radar sin imágenes se copiaron de ahí; el dibujo es inventado."""
from __future__ import annotations

import ast
import http.server
import json
import plistlib
import re
import struct
import sys
import threading
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tools import radar_senamhi as rs

AHORA = datetime(2026, 12, 25, 4, 22, tzinfo=timezone.utc)
CARPETA = {"PIU": "PIU/R05m/PPI/00p5/RadarPIU_{h}_R05m_E00p5_QC_QPE01.png", "ICA": "ICA/R05m/PPI/00p5/RadarICA_{h}_R05m_E00p5_QC_QPE01.png",
           "LIM": "LIM/HRef/PPI/00p0/RadarLima_{h}_HRef_E00p0.png"}


def png(ancho: int, alto: int) -> bytes:
    def parte(tipo: bytes, datos: bytes) -> bytes:
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))
    return rs.FIRMA + parte(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 1, 0, 0, 0, 0)) + parte(b"IDAT", zlib.compress(b"\0" * 64)) + parte(b"IEND", b"")


def entrada(radar: str, hora: datetime, **otra) -> dict:
    return {"id": 0, "label": f"{hora:%d/%m/%Y %H:%M}", "date": f"{hora:%Y-%m-%d}", "time": f"{hora:%H:%M}", "validAt": f"{hora:%Y-%m-%dT%H:%M:%SZ}",
            "url": f"https://{rs.SERVIDOR}{rs.RUTA_IMAGEN}{CARPETA[radar].format(h=f'{hora:%Y%m%d-%H%M}')}", **otra}


#: Lo que responde el SENAMHI por una imagen que no tiene: una página de nginx, 146 bytes (25 de diciembre de 2026).
NO_ESTA = (b"<html>\r\n<head><title>404 Not Found</title></head>\r\n<body>\r\n<center><h1>404 Not Found</h1></center>\r\n"
           b"<hr><center>nginx</center>\r\n</body>\r\n</html>\r\n")


def lista(datos, codigo: int = 200) -> rs.Respuesta:
    return rs.Respuesta(codigo, json.dumps({"status": codigo == 200, "message": "Operación exitosa" if datos else "No hay imágenes de radar", "data": datos}).encode())


class Senamhi:
    """El servidor y el reloj. ``cambia`` reemplaza la respuesta de las direcciones que contienen un texto."""

    def __init__(self, ahora: datetime = AHORA, cuantas: int = 36):
        self.ahora, self.cuantas, self.cambia, self.pedidos, self.siestas = ahora, cuantas, {}, [], []

    def horas(self) -> list[datetime]:
        ultima = self.ahora.replace(minute=self.ahora.minute // 5 * 5, second=0) - timedelta(minutes=5)
        return [ultima - timedelta(minutes=5 * k) for k in reversed(range(self.cuantas))]

    def pide(self, url: str, maximo: int) -> rs.Respuesta:
        self.pedidos.append(url)
        for parte, r in self.cambia.items():
            if parte in url:
                if isinstance(r, Exception):
                    raise r
                return r
        radar = url.split("station=")[1][:3] if "station=" in url else url.split(rs.RUTA_IMAGEN)[1][:3]
        return lista([entrada(radar, h) for h in self.horas()]) if "station=" in url else rs.Respuesta(200, png(*rs.RADARES[radar].medidas))

    def duerme(self, s: float) -> None:
        self.siestas.append(s)
        self.ahora += timedelta(seconds=s)

    def vuelta(self, raiz: Path) -> int:
        self.pedidos.clear()
        return rs.una_vuelta(raiz, pide=self.pide, reloj=lambda: self.ahora.timestamp(), duerme=self.duerme)

    def imagenes(self) -> list[str]:
        return [u.rsplit("/", 1)[-1] for u in self.pedidos if u.endswith(".png")]


@pytest.fixture(autouse=True)
def con_disco(monkeypatch):
    monkeypatch.setattr(rs.shutil, "disk_usage", lambda _: rs.shutil._ntuple_diskusage(5e11, 1e11, 4e11))


def estado(raiz: Path) -> dict:
    return json.loads((raiz / "estado.json").read_text(encoding="utf-8"))


def registro(raiz: Path) -> list[dict]:
    return [json.loads(x) for f in sorted((raiz / "registro").glob("*.jsonl")) for x in f.read_text(encoding="utf-8").splitlines()]


# --- Lo normal --------------------------------------------------------------------------------------------------------

def test_guarda_la_mas_nueva_de_cada_radar_y_despues_las_que_estan_por_salir_de_la_lista(tmp_path):
    s = Senamhi()
    assert s.vuelta(tmp_path) == 0
    pedidas = s.imagenes()
    assert len(pedidas) == rs.POR_VUELTA
    assert [p.split("_")[1] for p in pedidas] == ["20261225-0415"] * 3 + ["20261225-0120"] * 3 + ["20261225-0125"] * 3 + ["20261225-0130"] * 3
    assert (tmp_path / "imagenes/PIU/2026-12-25/0415.png").read_bytes() == png(1204, 1296)
    assert {p.parent.parent.name for p in rs.guardadas(tmp_path)} == {"PIU", "ICA", "LIM"}


def test_se_pone_al_dia_sin_pedir_nada_dos_veces_y_sin_perder_ninguna(tmp_path):
    s, vistas = Senamhi(), []
    ofrecidas = set(s.horas())
    for _ in range(20):
        assert s.vuelta(tmp_path) == 0
        vistas += s.imagenes()
        s.ahora += timedelta(minutes=5) - timedelta(seconds=sum(s.siestas))
        s.siestas.clear()
        ofrecidas |= set(s.horas()[-1:])
    assert len(vistas) == len(set(vistas))
    tiene = {p.parent.name + p.stem for p in rs.guardadas(tmp_path) if p.parent.parent.name == "PIU"}
    assert {f"{h:%Y-%m-%d%H%M}" for h in ofrecidas if h < s.ahora - timedelta(minutes=10)} <= tiene
    assert len(s.pedidos) == 6, "al día, son tres listas y tres imágenes por vuelta"


def test_pide_de_a_uno_y_con_pausa(tmp_path):
    s = Senamhi()
    s.vuelta(tmp_path)
    assert s.siestas == [rs.PAUSA_S] * (len(s.pedidos) - 1) and rs.PAUSA_S >= 1


def test_el_registro_dice_de_donde_salio_cada_imagen_y_que_paso_en_cada_vuelta(tmp_path):
    Senamhi().vuelta(tmp_path)
    *imagenes, vuelta = registro(tmp_path)
    assert imagenes[0]["url"].endswith("RadarPIU_20261225-0415_R05m_E00p5_QC_QPE01.png") and imagenes[0]["hora"] == "2026-12-25T04:15:00Z"
    assert imagenes[0]["bytes"] == len(png(1204, 1296)) and len(imagenes[0]["sha256"]) == 64 and imagenes[0]["medidas"] == [1204, 1296]
    assert vuelta["vuelta"] is True and vuelta["nuevas"] == len(imagenes) == rs.POR_VUELTA


def test_una_vuelta_lenta_termina_antes_de_que_toque_la_siguiente(tmp_path):
    s = Senamhi()
    rapida = s.pide

    def lenta(url, maximo):
        s.ahora += timedelta(seconds=29)
        return rapida(url, maximo)
    s.pide = lenta
    antes = s.ahora
    s.vuelta(tmp_path)
    assert (s.ahora - antes).total_seconds() < rs.CADA_S and 3 < len(s.pedidos) < 3 + rs.POR_VUELTA


# --- El servidor dice que no ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("codigo", [401, 403, 418, 429, 451])
def test_un_no_frena_todo_y_no_se_insiste_hasta_que_pase_la_pausa(tmp_path, codigo):
    s = Senamhi()
    s.cambia = {"station=PIU": rs.Respuesta(codigo, b"no")}
    esperas = []
    for _ in range(4):
        assert s.vuelta(tmp_path) == 1
        assert len(s.pedidos) == 1, "después del no, ni un pedido más a ese servidor"
        hasta = rs._hora(estado(tmp_path)["pausaHasta"])
        esperas.append((hasta - s.ahora).total_seconds() / 3600)
        s.ahora = hasta - timedelta(seconds=1)
        assert s.vuelta(tmp_path) == 0 and s.pedidos == []
        s.ahora = hasta
    assert [round(h) for h in esperas] == [1, 4, 16, 24]


def test_se_respeta_lo_que_el_servidor_pide_esperar(tmp_path):
    s = Senamhi()
    s.cambia = {"station=ICA": rs.Respuesta(429, b"", 7200)}
    s.vuelta(tmp_path)
    assert (rs._hora(estado(tmp_path)["pausaHasta"]) - AHORA).total_seconds() == pytest.approx(7200, abs=5)


def test_una_pagina_en_vez_de_los_datos_es_un_no_aunque_diga_200(tmp_path):
    """Así responden las verificaciones contra robots. No se resuelven ni se reintentan: se deja de pedir."""
    s = Senamhi()
    s.cambia = {".png": rs.Respuesta(200, b"\n<!DOCTYPE html><title>Just a moment...</title>")}
    assert s.vuelta(tmp_path) == 1 and len(s.imagenes()) == 1
    assert "una página en vez de una imagen de Piura" in estado(tmp_path)["motivo"]


def test_despues_de_una_pausa_la_cuenta_vuelve_a_cero_solo_si_llego_algo(tmp_path):
    s = Senamhi()
    s.cambia = {".png": rs.Respuesta(403, b"")}
    s.vuelta(tmp_path)
    s.ahora += timedelta(hours=2)
    s.cambia = {}
    s.vuelta(tmp_path)
    assert estado(tmp_path)["rechazos"] == 0 and estado(tmp_path)["pausaHasta"] is None
    assert rs.reanuda(tmp_path) and estado(tmp_path)["rechazos"] == 0


# --- El servidor falla o no hay internet ------------------------------------------------------------------------------

def test_sin_respuesta_se_espacia_hasta_media_hora_y_nunca_mas(tmp_path):
    s = Senamhi()
    s.cambia = {"station=": OSError("sin red")}
    corridas = []
    for minuto in range(0, 240, 5):
        s.ahora = AHORA + timedelta(minutes=minuto)
        s.vuelta(tmp_path)
        if s.pedidos:
            corridas.append(minuto)
    assert corridas[:6] == [0, 5, 10, 20, 40, 70] and {b - a for a, b in zip(corridas[5:], corridas[6:])} == {30}


def test_lo_que_falla_en_un_radar_no_frena_a_los_otros(tmp_path):
    s = Senamhi()
    s.cambia = {"station=PIU": rs.Respuesta(500, b"error"), "station=ICA": lista(None, 404)}
    assert s.vuelta(tmp_path) == 1
    assert {p.parent.parent.name for p in rs.guardadas(tmp_path)} == {"LIM"}
    assert estado(tmp_path)["fallas"] == [f"{rs.SERVIDOR} respondió 500 a la lista de Piura"]
    assert estado(tmp_path)["avisos"] == ["Ica: el SENAMHI no ofrece imágenes ahora"], "un radar apagado no es una falla"


@pytest.mark.parametrize("cuerpo, dice", [
    (png(1204, 1296)[:-30], "cortado"), (b"GIF89a", "no es un PNG"), (png(1204, 1296).replace(b"IDAT", b"IDAX"), "dañado"), (b"", "no es un PNG")])
def test_una_imagen_mala_no_se_guarda_y_se_pide_tres_veces_como_mucho(tmp_path, cuerpo, dice):
    s = Senamhi(cuantas=1)
    s.cambia = {"RadarPIU": rs.Respuesta(200, cuerpo)}
    veces = 0
    for _ in range(5):
        s.vuelta(tmp_path)
        veces += sum("RadarPIU" in p for p in s.imagenes())
        if veces == 1:
            assert any(dice in f for f in estado(tmp_path)["fallas"])
        s.siestas.clear()
        s.ahora = AHORA
    assert veces == rs.INTENTOS and not (tmp_path / "imagenes/PIU").exists()


def test_una_imagen_que_ya_no_esta_queda_anotada(tmp_path):
    s = Senamhi(cuantas=1)
    s.cambia = {"RadarICA": rs.Respuesta(404, NO_ESTA)}
    assert s.vuelta(tmp_path) == 0
    assert [x["radar"] for x in registro(tmp_path) if "falta" in x] == ["ICA"]


# --- La fuente cambia -------------------------------------------------------------------------------------------------

BUENA = entrada("PIU", AHORA - timedelta(minutes=7))
DERIVAS = {
    "otra raíz": (b'{"items": []}', "cambió de forma"),
    "data ya no es una lista": (json.dumps({"data": {"0": BUENA}}).encode(), "cambió de forma"),
    "sin validAt": (json.dumps({"data": [{k: v for k, v in BUENA.items() if k != "validAt"}]}).encode(), "cambió de forma"),
    "la hora con otro formato": (json.dumps({"data": [{**BUENA, "validAt": "25/12/2026 04:15"}]}).encode(), "cambió de forma"),
    "la hora pasa a ser la del Perú": (json.dumps({"data": [{**BUENA, "validAt": "2026-12-24T23:15:00Z"}]}).encode(), "no dice la misma hora"),
    "la imagen en otro servidor": (json.dumps({"data": [{**BUENA, "url": BUENA["url"].replace(rs.SERVIDOR, "ejemplo.org")}]}).encode(), "en otro lugar"),
    "sin https": (json.dumps({"data": [{**BUENA, "url": BUENA["url"].replace("https", "http")}]}).encode(), "en otro lugar"),
    "otro nombre de archivo": (json.dumps({"data": [{**BUENA, "url": BUENA["url"].replace("RadarPIU_", "../../PIU-")}]}).encode(), "no dice la misma hora"),
    "horas que no llegan": (json.dumps({"data": [entrada("PIU", AHORA + timedelta(hours=5))]}).encode(), "todavía no llega"),
    "no es JSON": (b"Service temporarily down", "cambió de forma"),
}


@pytest.mark.parametrize("nombre", DERIVAS)
def test_si_la_lista_cambia_se_dice_que_cambio_y_no_se_baja_nada_de_ese_radar(tmp_path, nombre):
    cuerpo, dice = DERIVAS[nombre]
    s = Senamhi(cuantas=1)
    s.cambia = {"station=PIU": rs.Respuesta(200, cuerpo)}
    assert s.vuelta(tmp_path) == 1
    assert len(estado(tmp_path)["fallas"]) == 1 and dice in estado(tmp_path)["fallas"][0]
    assert not (tmp_path / "imagenes/PIU").exists() and (tmp_path / "imagenes/ICA").exists()


def test_si_cambia_el_dibujo_la_imagen_se_guarda_y_se_avisa(tmp_path):
    s = Senamhi(cuantas=1)
    s.cambia = {"RadarLima": rs.Respuesta(200, png(1300, 1296))}
    assert s.vuelta(tmp_path) == 0
    assert estado(tmp_path)["avisos"] == ["Lima: la imagen mide 1300×1296 y antes 1226×1296: cambió el dibujo"]
    assert (tmp_path / "imagenes/LIM/2026-12-25/0415.png").exists()


# --- El disco ---------------------------------------------------------------------------------------------------------

def test_al_pasar_el_tope_borra_lo_mas_viejo_y_nada_ajeno(tmp_path):
    for dia, hora in (("2026-12-23", "2355"), ("2026-12-24", "0000"), ("2026-12-24", "0005"), ("2026-12-25", "0415")):
        rs.escribe(tmp_path / "imagenes/PIU" / dia / f"{hora}.png", b"x" * 100)
    ajeno = tmp_path / "imagenes/PIU/2026-12-23/nota.txt"
    ajeno.write_text("mía")
    assert rs.hace_lugar(tmp_path, 400) == 0
    assert rs.hace_lugar(tmp_path, 399) == 1 and ajeno.exists()
    assert [p.stem for p in rs.guardadas(tmp_path)] == ["0000", "0005", "0415"]
    assert rs.hace_lugar(tmp_path, 100) == 2 and not (tmp_path / "imagenes/PIU/2026-12-24").exists()


@pytest.mark.parametrize("libre, baja", [(rs.LIBRE_BYTES - 1, False), (rs.LIBRE_BYTES, True)])
def test_con_el_disco_casi_lleno_no_baja_nada_y_lo_dice(tmp_path, monkeypatch, libre, baja):
    monkeypatch.setattr(rs.shutil, "disk_usage", lambda _: rs.shutil._ntuple_diskusage(5e11, 5e11 - libre, libre))
    s = Senamhi(cuantas=1)
    assert s.vuelta(tmp_path) == int(not baja)
    assert bool(s.pedidos) == baja and ("GB libres" in " ".join(estado(tmp_path)["fallas"])) != baja


def test_si_el_disco_falla_al_escribir_no_queda_media_imagen(tmp_path, monkeypatch):
    def lleno(*_):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(rs.os, "replace", lleno)
    with pytest.raises(OSError, match="No space"):
        rs.escribe(tmp_path / "a/0415.png", b"x")
    assert list((tmp_path / "a").iterdir()) == []


def test_dos_vueltas_a_la_vez_no_piden_lo_mismo(tmp_path):
    s = Senamhi()
    with rs.turno(tmp_path) as mio:
        assert mio and s.vuelta(tmp_path) == 0 and s.pedidos == []
    s.vuelta(tmp_path)
    assert s.pedidos


@pytest.mark.parametrize("texto", ["", "{", "[]", '{"pausaHasta": "mañana", "rechazos": 2}'])
def test_un_estado_ilegible_no_lo_detiene(tmp_path, texto):
    (tmp_path / "estado.json").write_text(texto)
    s = Senamhi(cuantas=1)
    assert s.vuelta(tmp_path) == 0 and len(s.imagenes()) == 3


# --- Lo que se le dice a una persona ----------------------------------------------------------------------------------

def test_el_estado_dice_si_un_radar_se_quedo_atras_y_termina_mal(tmp_path):
    s = Senamhi(cuantas=1)
    s.vuelta(tmp_path)
    ultima = datetime(2026, 12, 25, 4, 15, tzinfo=timezone.utc)
    assert rs.informe(tmp_path, ultima + rs.VIEJO)[1] is True
    lineas, bien = rs.informe(tmp_path, ultima + rs.VIEJO + timedelta(minutes=1))
    assert bien is False and lineas[0] == "FALTA  Piura: última imagen hace 41 min"
    vacio, bien = rs.informe(tmp_path / "nada", AHORA)
    assert bien is False and vacio[2] == "FALTA  Lima: ninguna imagen"


def test_el_estado_dice_la_pausa_en_hora_del_peru(tmp_path):
    s = Senamhi()
    s.cambia = {"station=PIU": rs.Respuesta(403, b"")}
    s.vuelta(tmp_path)
    texto = "\n".join(rs.informe(tmp_path, AHORA)[0])
    assert "EN PAUSA hasta 25/12 00:22 (hora del Perú)" in texto and "respondió 403" in texto


# --- La red de verdad, contra un servidor de esta máquina ---------------------------------------------------------------

class _Local(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.server.agentes.append(self.headers["User-Agent"])
        if self.path == "/desvia":
            self.send_response(302)
            self.send_header("Location", "http://ejemplo.invalid/x")
            self.end_headers()
        elif self.path == "/no":
            self.send_response(429)
            self.send_header("Retry-After", "90")
            self.end_headers()
        else:
            cuerpo = b"x" * 1000
            self.send_response(200)
            self.send_header("Content-Length", "5000" if self.path == "/corta" else "1000")
            self.end_headers()
            self.wfile.write(cuerpo)


@pytest.fixture
def local():
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Local)
    servidor.agentes = []
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}", servidor
    servidor.shutdown()
    servidor.server_close()


def test_la_red_respeta_el_tope_el_desvio_y_la_espera_y_dice_quien_pide(local):
    url, servidor = local
    assert rs.pide(f"{url}/bien", 1000) == rs.Respuesta(200, b"x" * 1000)
    with pytest.raises(rs.Cambio, match="respuesta de más de"):
        rs.pide(f"{url}/bien", 999)
    with pytest.raises(rs.Cambio, match="desvía a otro servidor"):
        rs.pide(f"{url}/desvia", 1000)
    assert rs.pide(f"{url}/no", 1000)[::2] == (429, 90)
    with pytest.raises(OSError, match="cortó la respuesta"):
        rs.pide(f"{url}/corta", 9000)
    assert set(servidor.agentes) == {rs.UA}


def test_se_presenta_como_programa_y_no_dice_de_quien_es():
    """Corre en la computadora de una persona: ni su nombre, ni su cuenta, ni una dirección que lleve a ellos."""
    assert "automatico" in rs.UA and rs.UA.isascii()
    assert not re.search(r"https?:|www\.|github|pillb|observatorio|enso|@", rs.UA, re.I)


# --- La instalación ---------------------------------------------------------------------------------------------------

def test_instalar_programa_la_copia_cada_5_minutos_y_quitar_deja_las_imagenes(tmp_path, monkeypatch):
    dichos = []
    monkeypatch.setattr(rs.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(rs, "_launchctl", lambda *a: dichos.append(a[0]) or rs.subprocess.CompletedProcess(a, 0, "", ""))
    raiz = tmp_path / "radar"
    rs.escribe(raiz / "imagenes/PIU/2026-12-25/0415.png", b"x")
    rs.instala(raiz)
    assert (raiz / "programa/radar_senamhi.py").read_bytes() == Path(rs.__file__).read_bytes()
    assert dichos == ["bootout", "bootstrap"]
    x = plistlib.loads(rs.ruta_plist().read_bytes())
    assert x["StartCalendarInterval"] == [{"Minute": m} for m in range(0, 60, 5)] and x["ProgramArguments"] == [sys.executable, str(raiz / "programa/radar_senamhi.py")]
    assert x["EnvironmentVariables"]["ENSO_RADAR"] == str(raiz) and x["Label"] != "io.github.pillb.observatorio-enso.recolector"
    rs.quita(raiz)
    assert not rs.ruta_plist().exists() and len(rs.guardadas(raiz)) == 1


@pytest.mark.parametrize("fallan, carga", [(4, True), (5, False)])
def test_si_la_tarea_anterior_todavia_no_termino_se_insiste_y_si_no_carga_se_dice(tmp_path, monkeypatch, fallan, carga):
    veces, esperas = [], []

    def launchctl(que, *_):
        veces.append(que)
        mal = que == "bootstrap" and veces.count("bootstrap") <= fallan
        return rs.subprocess.CompletedProcess(que, 5 if mal else 0, "", "Bootstrap failed: 5: Input/output error" if mal else "")
    monkeypatch.setattr(rs.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(rs, "_launchctl", launchctl)
    monkeypatch.setattr(rs.time, "sleep", esperas.append)
    if carga:
        rs.programa_tarea("x.prueba", b"")
    else:
        with pytest.raises(RuntimeError, match="no cargó la tarea: Bootstrap failed: 5"):
            rs.programa_tarea("x.prueba", b"")
    assert esperas == [1, 2, 4, 8] and veces[0] == "bootout"


def test_no_necesita_instalar_nada_y_corre_con_el_python_del_sistema():
    """macOS trae Python 3.9: ni bibliotecas de afuera (certifi es opcional) ni sintaxis más nueva."""
    arbol = ast.parse(Path(rs.__file__).read_text(encoding="utf-8"), feature_version=(3, 9))
    modulos = {n.name.split(".")[0] for x in ast.walk(arbol) if isinstance(x, ast.Import) for n in x.names}
    modulos |= {x.module.split(".")[0] for x in ast.walk(arbol) if isinstance(x, ast.ImportFrom)}
    assert modulos - set(sys.stdlib_module_names) == {"certifi"}
