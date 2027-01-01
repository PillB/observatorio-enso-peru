"""La cuenta de muertes sobre el archivo del SINADEF, y lo que el recolector del Perú deja de ella. Las personas de estos archivos
son inventadas: el archivo de verdad trae una línea por cada muerte y no se guarda en ninguna parte."""

from __future__ import annotations

import contextlib
import csv
import gzip
import hashlib
import io
import itertools
import json
import socket
import struct
import threading
import time
import tracemalloc
import zipfile
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from enso import sinadef
from enso.observatory import MIN_COLLECTOR_CONTRACT
from tests.test_zip_corrido import como_el_del_minsa
from tools import peru_collector as pc

#: Las 37 columnas del archivo oficial del 24 de diciembre de 2026, en su orden.
CABECERA = ("N DEPARTAMENTO_FALLECIMIENTO PROVINCIA_FALLECIMIENTO DISTRITO_FALLECIMIENTO TIPO_CDEF TIPO_SEGURO SEXO TIEMPO_EDAD EDAD "
            "ESTADO_CIVIL NIVEL_DE_INSTRUCCION ETNIA OCUPACIÓN COD_UBIGEO_DOMICILIO PAIS_DOMICILIO DEPARTAMENTO_DOMICILIO "
            "PROVINCIA_DOMICILIO DISTRITO_DOMICILIO FECHA ANIO MES TIPO_LUGAR INSTITUCION MUERTE_VIOLENTA NECROPSIA DEBIDO_CAUSA_A CAUSA_A_CIEX "
            "DEBIDO_CAUSA_B CAUSA_B_CIEX DEBIDO_CAUSA_C CAUSA_C_CIEX DEBIDO_CAUSA_D CAUSA_D_CIEX DEBIDO_CAUSA_E CAUSA_E_CIEX "
            "DEBIDO_CAUSA_F CAUSA_F_CIEX").split()
#: Algo que solo está en la línea de una persona: si aparece fuera del archivo, se filtró.
SECRETO = "CAUSA-DE-UNA-PERSONA"


def tabla(muertes, cabecera=CABECERA) -> io.StringIO:
    """Un archivo como el del Minsa, con una línea por muerte: (fecha, departamento)."""
    f = io.StringIO()
    escribe = csv.writer(f)
    escribe.writerow(cabecera)
    for k, (dia, lugar) in enumerate(muertes):
        fila = {"N": k, "FECHA": dia, "DEPARTAMENTO_FALLECIMIENTO": lugar, "DEBIDO_CAUSA_A": f'{SECRETO}, con "comas"\ny otra línea'}
        escribe.writerow([fila.get(c, "x") for c in cabecera])
    f.seek(0)
    return f


def comprimido(muertes, nombre="SINADEF/SINADEF_DATOS_ABIERTOS.csv", cabecera=CABECERA, **mas) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n in (nombre, *mas):
            z.writestr(n, tabla(muertes, cabecera).getvalue().encode("utf-8-sig"))
    return b.getvalue()


MUERTES = [("2026-12-23", "LIMA"), ("2026-12-01", "LIMA"), ("2026-11-30", "LIMA"), ("2026-11-02", "ANCASH"), ("2025-11-30", "ANCASH"),
           ("2026-12-02", ""), ("2022-01-01", "PUNO"), ("2021-12-31", "PUNO")]


# --- La cuenta -----------------------------------------------------------------------------------------------------------

def test_cuenta_por_mes_y_departamento():
    assert sinadef.totales([comprimido(MUERTES)]) == {
        "esquema": "enso-defunciones/1", "fuente": sinadef.URL, "hasta": "2026-12-23", "filas": 8, "ilegibles": 0,
        # Cinco años contando el último: la de 2021 está en «filas» y no en las series.
        "series": {"ANCASH": {"2025-11": 1, "2026-11": 1}, "LIMA": {"2026-11": 1, "2026-12": 2}, "PUNO": {"2022-01": 1},
                   "SIN REGISTRO": {"2026-12": 1}}}


def test_ninguna_linea_sale_de_la_cuenta():
    """Ni siquiera la celda del departamento: en una línea corrida trae otra cosa, y la rama ``data-peru`` es pública."""
    c = sinadef.totales([comprimido([*MUERTES, ("2026-12-23", f"{SECRETO}, DNI 01234567"), ("2026-12-23", f"LIMA {SECRETO}"),
                                     (f"2026-12-23 {SECRETO}", "LIMA")])])
    assert c["series"]["OTRO LUGAR"] == {"2026-12": 2} and (c["filas"], c["ilegibles"], c["hasta"]) == (11, 1, "2026-12-23")
    assert SECRETO not in json.dumps(c) and set(c["series"]) <= {*sinadef.LUGARES, "OTRO LUGAR"}


def test_los_nombres_se_reconocen_con_tilde_minusculas_o_espacios():
    c = sinadef.cuenta(tabla([("2026-12-23", x) for x in (" Áncash ", "ANCASH", "La  Libertad", "", "  ", "Sin registro", "Junín")]))
    assert {k: v["2026-12"] for k, v in c["series"].items()} == {"ANCASH": 2, "JUNIN": 1, "LA LIBERTAD": 1, "SIN REGISTRO": 3}


def test_los_lugares_son_los_25_departamentos_del_tablero():
    from enso.tablero import ext_defunciones as d
    from enso.tablero.ext_base import departamentos
    assert {d._codigo(x) for x in sinadef.LUGARES} == {*departamentos(), "SIN REGISTRO", "EXTRANJERO"} and len(sinadef.LUGARES) == 27


def test_las_lineas_sin_fecha_se_cuentan_aparte():
    """Cuántas son demasiadas lo decide el tablero, que se corrige sin actualizar el equipo del Perú."""
    c = sinadef.cuenta(tabla([("2026-12-23", "LIMA")] * 3 + [("23/12/2026", "LIMA")] * 5 + [("", "LIMA"), ("2026-13-01", "LIMA")]))
    assert (c["filas"], c["ilegibles"], c["series"]) == (10, 7, {"LIMA": {"2026-12": 3}})


@pytest.mark.parametrize("del_dia_raro, hasta", [(1, "2026-12-23"), (2, "2027-12-03")])
def test_una_fecha_del_ano_que_viene_no_mueve_el_ultimo_dia(del_dia_raro, hasta):
    """El promedio de los tres días es de unas 14 muertes: con 1 el día no está cargado y con 2, sí."""
    c = sinadef.cuenta(tabla([("2026-12-23", "LIMA")] * 20 + [("2026-12-22", "LIMA")] * 20 + [("2027-12-03", "LIMA")] * del_dia_raro))
    assert (c["hasta"], c["filas"], c["ilegibles"]) == (hasta, 40 + del_dia_raro, 0)
    assert c["series"]["LIMA"] == {"2026-12": 40} | ({"2027-12": 2} if del_dia_raro == 2 else {})


@pytest.mark.parametrize("lineas, dice", [
    (tabla(MUERTES, [c for c in CABECERA if c != "DEPARTAMENTO_FALLECIMIENTO"]), "ya no trae la columna DEPARTAMENTO_FALLECIMIENTO"),
    (tabla(MUERTES, [c for c in CABECERA if c != "FECHA"]), "ya no trae la columna FECHA"),
    (io.StringIO(tabla(MUERTES).getvalue().replace(",", "\t")), "ya no trae la columna"),
    (io.StringIO(""), "ya no trae la columna"), (tabla([]), "ninguna de sus 0 líneas")])
def test_un_archivo_que_cambio_no_da_cuentas(lineas, dice):
    with pytest.raises(ValueError, match=dice):
        sinadef.cuenta(lineas)


@pytest.mark.parametrize("separador", [",", "|", ";"])
def test_el_separador_se_toma_de_la_cabecera(separador):
    """Los departamentos y las causas traen comas: solo cuenta la primera línea."""
    f = io.StringIO()
    csv.writer(f, delimiter=separador).writerows([CABECERA, *([dia if c == "FECHA" else "LIMA" if c == "DEPARTAMENTO_FALLECIMIENTO" else "a,b|c;d"
                                                              for c in CABECERA] for dia, _ in MUERTES)])
    f.seek(0)
    c = sinadef.cuenta(f)
    assert (c["filas"], c["ilegibles"], list(c["series"])) == (8, 0, ["LIMA"])


def test_una_linea_cortada_despues_de_la_fecha_no_se_cuenta():
    """Un archivo cortado termina así: esa línea todavía tiene fecha y departamento, y no es una línea entera."""
    entera = ",".join("2026-12-23" if c == "FECHA" else "LIMA" for c in CABECERA)
    c = sinadef.cuenta([",".join(CABECERA), *[entera] * 1999, entera[:entera.index("2026-12-23") + 10]])
    assert (c["filas"], c["ilegibles"], c["series"]) == (2000, 1, {"LIMA": {"2026-12": 1999}})


def test_la_marca_del_principio_no_tapa_la_primera_columna():
    """El archivo puede empezar con la marca de UTF-8 de Excel: sin quitarla, la primera columna tendría otro nombre."""
    assert sinadef.totales([comprimido(MUERTES, cabecera=["FECHA", "DEPARTAMENTO_FALLECIMIENTO"])])["filas"] == 8


@pytest.mark.parametrize("de_a", [1, 7, 4096])
@pytest.mark.parametrize("fin", ["\r\n", "\n", ""])
def test_da_lo_mismo_por_donde_se_corte_lo_que_llega(de_a, fin):
    """También en medio de una letra con tilde, de un salto de línea o de la última línea, que puede no tener salto."""
    muertes = [("2026-12-23", "ÁNCASH"), ("2026-12-22", "ÁNCASH"), ("2026-12-21", "SAN MARTÍN")]
    texto = tabla(muertes).getvalue().rstrip("\r\n").replace("\r\n", fin or "\n") + fin
    zip_ = io.BytesIO()
    with zipfile.ZipFile(zip_, "w") as z:
        z.writestr("a.csv", texto.encode("utf-8-sig"))
    zip_ = zip_.getvalue()
    c = sinadef.totales(zip_[i:i + de_a] for i in range(0, len(zip_), de_a))
    assert (c["filas"], c["ilegibles"], c["series"]) == (3, 0, {"ANCASH": {"2026-12": 2}, "SAN MARTIN": {"2026-12": 1}})


def test_una_letra_mal_escrita_no_detiene_la_cuenta():
    """Un byte que no es UTF-8 en la causa de una persona no puede costar la cuenta de todas."""
    zip_ = io.BytesIO()
    with zipfile.ZipFile(zip_, "w") as z:
        z.writestr("a.csv", tabla(MUERTES).getvalue().encode().replace(SECRETO.encode(), b"NEUMON\xcdA"))
    assert sinadef.totales([zip_.getvalue()])["filas"] == 8


@pytest.mark.parametrize("celda", ["NEUMONIA\rGRAVE", "NEUMONIA\r", '"NEUMONIA\r\nGRAVE"', '"NEUMONIA\rGRAVE"', "NEUMONIA\0GRAVE"])
@pytest.mark.parametrize("de_a", [1, 2, 3, 10**6])
def test_un_salto_raro_en_la_celda_de_una_persona_no_detiene_la_cuenta(celda, de_a):
    """``csv`` se niega a leer un retorno de carro suelto fuera de comillas, y una celda costaba la cuenta de todas las noches."""
    texto = f"FECHA,CAUSA,DEPARTAMENTO_FALLECIMIENTO\r\n2026-12-23,x,LIMA\r\n2026-12-23,{celda},PUNO\r\n2026-12-23,x,ICA\r\n".encode()
    c = sinadef.cuenta(sinadef._lineas(texto[i:i + de_a] for i in range(0, len(texto), de_a)))
    assert (c["filas"], c["ilegibles"], list(c["series"])) == (3, 0, ["ICA", "LIMA", "PUNO"])


@pytest.mark.parametrize("fin", ["x\ry,ICA", "x,ICA\r"])
def test_un_salto_raro_en_la_ultima_linea_tampoco(fin):
    """La última línea puede no acabar en un salto."""
    c = sinadef.cuenta(sinadef._lineas([f"FECHA,CAUSA,DEPARTAMENTO_FALLECIMIENTO\r\n2026-12-23,{fin}".encode()]))
    assert (c["filas"], c["ilegibles"], list(c["series"])) == (1, 0, ["ICA"])


def test_un_zip_con_otra_cosa_no_da_cuentas():
    with pytest.raises(sinadef.NoSeCuenta, match="no trae ningún archivo CSV"):
        sinadef.totales([comprimido(MUERTES, "leeme.txt")])
    with pytest.raises(sinadef.NoSeCuenta, match="trae más de un archivo CSV"):
        sinadef.totales([comprimido(MUERTES, **{"otro.CSV": 1})])


def test_una_linea_que_no_acaba_se_deja_de_leer():
    """Sin un salto de línea, la fila llegaría entera a la memoria antes de que nadie la mida."""
    leidas = []

    def partes():
        for k in range(1000):
            leidas.append(k)
            yield b"x" * 10_000
    with pytest.raises(sinadef.NoSeCuenta, match="una de sus filas pasa de 100000 letras"):
        sinadef.cuenta(sinadef._lineas(partes()))
    assert len(leidas) == 10


@pytest.mark.parametrize("de_mas, vale", [(-1, True), (0, False)])
def test_una_fila_interminable_no_se_lee_entera(de_mas, vale):
    """Ni en una sola línea ni repartida en muchas: entre comillas, un salto de línea sigue la misma fila. Cada fila empieza de cero."""
    entera = ",".join("2026-12-23" if c == "FECHA" else "LIMA" for c in CABECERA) + "\n"
    falta = sinadef.MAX_FILA + de_mas - len(entera) - 4
    for larga in (entera.replace("LIMA", '"' + "x" * (falta + 2) + 'LIMA"', 1),
                  entera.replace("LIMA", '"' + "x\n" * (falta // 2) + "x" * (falta % 2 + 2) + 'LIMA"', 1)):
        assert len(larga) == sinadef.MAX_FILA + de_mas
        with contextlib.nullcontext() if vale else pytest.raises(ValueError, match="una de sus filas pasa de 100000 letras"):
            assert sinadef.cuenta(io.StringIO(",".join(CABECERA) + "\n" + larga + larga))["filas"] == 2


def _pico(muertes: int, celda) -> int:
    """Cuánta memoria pide contar un archivo con ``celda(k)`` en el departamento de cada línea."""
    lineas = (f"2026-12-23,{celda(k)}\n" for k in range(muertes))
    tracemalloc.start()
    try:
        c = sinadef.cuenta(itertools.chain(["FECHA,DEPARTAMENTO_FALLECIMIENTO\n"], lineas))
        assert c["series"] == {"OTRO LUGAR": {"2026-12": muertes}}
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


@pytest.mark.parametrize("muertes, celda", [(300, lambda k: f"{k}" + "\N{SNOWMAN}" * 90_000), (40_000, lambda k: f"LUGAR {k}")])
def test_un_departamento_distinto_en_cada_linea_no_se_guarda(muertes, celda):
    """Guardadas todas, las 300 celdas largas ocupan 54 MB y las 40 000 cortas, 9 MB."""
    assert _pico(muertes, celda) < 3_000_000


def test_la_memoria_no_crece_con_el_archivo():
    """400 000 muertes, unos 60 MB de texto, del ZIP a los totales."""
    zip_ = io.BytesIO()
    with zipfile.ZipFile(zip_, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z, z.open("a.csv", "w") as f:
        f.write(b"FECHA,DEPARTAMENTO_FALLECIMIENTO,CAUSA\n")
        for _ in range(400):
            f.write((b"2026-12-23,LIMA," + b"x" * 130 + b"\n") * 1000)
    zip_ = zip_.getvalue()
    tracemalloc.start()
    try:
        c = sinadef.totales(zip_[i:i + 65_536] for i in range(0, len(zip_), 65_536))
        assert c["series"] == {"LIMA": {"2026-12": 400_000}} and tracemalloc.get_traced_memory()[1] < 3_000_000
    finally:
        tracemalloc.stop()


# --- El recolector del Perú ----------------------------------------------------------------------------------------------

class _Minsa(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.server.pedidos.append(self.path)
        codigo, cuerpo, pausa = (404, b"", 0) if self.path == "/robots.txt" else self.server.responde
        self.send_response(codigo)
        self.send_header("content-type", "application/zip" if cuerpo[:2] == b"PK" else "text/html")
        self.send_header("last-modified", self.server.cambio)
        self.end_headers()
        try:
            paso = 1000 if pausa else len(cuerpo) or 1
            for i in range(0, len(cuerpo), paso):
                self.wfile.write(cuerpo[i:i + paso])
                threading.Event().wait(pausa)  # time.sleep está anulado en una de estas pruebas
        except OSError:
            pass

    def log_message(self, *_):
        pass


@pytest.fixture
def minsa(monkeypatch):
    s = ThreadingHTTPServer(("127.0.0.1", 0), _Minsa)
    s.pedidos, s.responde, s.cambio = [], (200, comprimido(MUERTES), 0), "Thu, 24 Dec 2026 13:00:04 GMT"
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(sinadef, "URL", f"http://127.0.0.1:{s.server_port}/descarga")
    monkeypatch.setattr(sinadef, "TOTALES", f"{sinadef.URL}#totales-por-mes")
    yield s
    s.shutdown()


def bajo_entero(r: dict, zip_: bytes) -> bool:
    """Si la descarga trajo todos los archivos del ZIP. Lo último es su índice, y el lector no lo pide: lo que ``downloaded`` cuenta de
    él depende de en cuántos pedazos lo entregue la red."""
    with zipfile.ZipFile(io.BytesIO(zip_)) as z:
        return z.start_dir <= r["downloaded"] <= len(zip_)


def pide(segundos: float = 60, antes=None, **cliente) -> dict:
    with httpx.Client(**cliente) as c:
        [r] = pc.sinadef_totals(pc.Session(c, segundos), antes)
    return r


def del_minsa(*respuestas) -> dict:
    """Un servidor que manda cada respuesta por partes: así se ve cuánto llegó a pedírsele."""
    quedan = iter(respuestas)
    return {"transport": httpx.MockTransport(lambda pedido: httpx.Response(404) if pedido.url.path == "/robots.txt" else next(quedan))}


def test_el_recolector_deja_los_totales_y_no_el_archivo(minsa):
    r = pide()
    assert json.loads(r["body"])["series"]["LIMA"] == {"2026-11": 1, "2026-12": 2} and r["detected"] == "json"
    assert r["url"] == sinadef.TOTALES and r["bytes"] == len(r["body"]) and bajo_entero(r, minsa.responde[1])
    assert SECRETO.encode() not in repr(r).encode() and b"PK" not in r["body"]
    assert minsa.pedidos == ["/robots.txt", "/descarga"], "una sola descarga por noche, después de leer su robots.txt"


@pytest.mark.parametrize("responde, dice", [
    ((200, b"PK\x03\x04" + bytes(4) + b"\x09" + bytes(60), 0), "no se pudo contar: el ZIP usa una compresión o una clave"),
    ((200, b"PK\x03\x04" + bytes(60), 0), "no se pudo contar: el ZIP está dañado o incompleto"),
    ((200, comprimido([("23/12/2026", SECRETO)]), 0), "ninguna de sus 1 líneas"),
    ((200, b"<html>" + b"x" * 600 + b"</html>", 0), "se esperaba un ZIP"), ((403, b"", 0), "")])
def test_si_no_se_puede_contar_no_queda_nada_del_archivo(minsa, responde, dice):
    minsa.responde = responde
    r = pide()
    assert not r["body"] and r["class"] != "ok" and dice in r.get("error", "") and SECRETO not in repr(r)
    assert r["status"] == responde[0], "respondió: que no se pudiera contar no es lo mismo que no contestar"


def test_lo_que_escribe_el_archivo_no_llega_a_la_incidencia(minsa, monkeypatch):
    """El motivo se publica en una incidencia a nombre del proyecto, y ahí un «@» avisa a una persona. El ZIP escribe los nombres de
    lo que trae. De un error que no se esperaba, solo sale su nombre."""
    malo = "ALERTA ROJA evacue ya @PillB.csv"
    minsa.responde = (200, comprimido(MUERTES, malo, **{f"2 {malo}": 1}), 0)
    r = pide()
    assert r["error"] == "no se pudo contar: el ZIP trae más de un archivo CSV y se esperaba uno" and "ALERTA" not in repr(r)

    def falla(*_):
        raise ValueError(malo)
    monkeypatch.setattr(sinadef, "totales", falla)
    r = pide()
    assert r["error"] == "no se pudo contar: ValueError" and "ALERTA" not in repr(r)


def _marcado(cabecera: int, indice: int, byte: int) -> bytes:
    """Un ZIP con un byte cambiado en la cabecera de su tabla y en el índice: ahí se dice cómo está comprimida y si lleva clave."""
    b = bytearray(comprimido(MUERTES))
    b[cabecera] = b[b.index(b"PK\x01\x02") + indice] = byte
    return bytes(b)


def _datos_rotos() -> bytes:
    b = bytearray(comprimido(MUERTES, "a.csv"))
    b[30 + len("a.csv")] = 0xFF  # el primer byte comprimido, después de la cabecera de 30 y el nombre
    return bytes(b)


@pytest.mark.parametrize("roto, dice", [
    (_datos_rotos(), "el ZIP está dañado"), (comprimido(MUERTES)[:-110], "el ZIP está dañado"),
    (_marcado(8, 10, 9), "una compresión o una clave que no se sabe leer"), (_marcado(6, 8, 1), "una compresión o una clave que no se sabe leer")])
def test_un_zip_que_no_se_abre_dice_por_que(roto, dice):
    with pytest.raises(sinadef.NoSeCuenta, match=dice):
        sinadef.totales([roto])


@pytest.mark.parametrize("entrada, dice", [
    ({"status": 403, "class": "http-403"}, "HTTP 403"), ({}, "no se pidió"), ({"status": 200, "file": "files/a.json"}, "no se pidió"),
    ({"status": 200, "file": "files/a.json", "last_attempt": {"status": 503}}, "HTTP 503"),
    ({"status": 200, "error": "no se pudo contar: el archivo ya no trae la columna FECHA"},
     "no se pudo contar: el archivo ya no trae la columna FECHA"),
    ({"status": 302, "error": "redirige a https://otro.example/ALERTA/@PillB y no se pide: robots.txt no lo permite"},
     "redirige a otra dirección y no se pide: robots.txt no lo permite"),
    ({"error": "RemoteProtocolError: illegal status line: bytearray(b'ALERTA\n@PillB')"}, "RemoteProtocolError"),
    ({"error": "x \ud800 y"}, "x \\ud800 y"), ({"error": "x" * 161}, "x" * 160)])
def test_el_motivo_dice_que_paso_sin_repetir_a_quien_responde(entrada, dice):
    assert sinadef.motivo(entrada) == dice


def test_una_descarga_que_gotea_se_corta(minsa, monkeypatch):
    """Sin plazo propio, a los 45 minutos el vigilante detendría la corrida y se perdería la copia de todas las fuentes. Y con el
    plazo vencido no se vuelve a intentar."""
    monkeypatch.setattr(pc, "SINADEF_S", 0.3)
    minsa.responde = (200, comprimido(MUERTES * 9000), 0.05)
    antes = time.monotonic()
    r = pide()
    assert time.monotonic() - antes < 3 and not r["body"] and r["error"] == "no se pudo contar: se acabó el plazo con 0 MB bajados"
    assert minsa.pedidos == ["/robots.txt", "/descarga"] and 0 < r["downloaded"] < len(minsa.responde[1]) and r["status"] == 200


def test_si_a_la_noche_le_queda_poco_tiempo_el_plazo_es_ese(minsa):
    minsa.responde = (200, comprimido(MUERTES * 9000), 0.05)
    antes = time.monotonic()
    assert not pide(0.3)["body"] and time.monotonic() - antes < 3


@pytest.mark.parametrize("de_mas, vale", [(0, True), (1, False)])
def test_un_archivo_enorme_no_se_lee(minsa, monkeypatch, de_mas, vale):
    monkeypatch.setattr(sinadef, "MAX_BYTES", len(minsa.responde[1]) - de_mas)
    r = pide()
    assert bool(r["body"]) == vale and (vale or r["error"] == "no se pudo contar: la descarga pasa de 0 MB")


def _de_a_poco(dato: bytes, pedidas: list, falla_en: int | None = None):
    for k, i in enumerate(range(0, len(dato), 65_536)):
        if k == falla_en:
            raise httpx.ReadError("se cortó")
        pedidas.append(k)
        yield dato[i:i + 65_536]


@pytest.fixture(scope="module")
def grande() -> bytes:
    """Unos 3 MB sin comprimir, con la forma del que manda el Minsa."""
    return como_el_del_minsa({"S/": b"", "S/DICCIONARIO.xlsx": b"PK", "S/SINADEF.csv": tabla(MUERTES * 1500).getvalue().encode()})


def test_el_archivo_del_minsa_se_cuenta_mientras_baja(grande):
    pedidas: list = []
    r = pide(**del_minsa(httpx.Response(200, content=_de_a_poco(grande, pedidas), headers={"last-modified": "ayer"})))
    assert json.loads(r["body"])["filas"] == 12_000 and len(pedidas) == len(grande) // 65_536 + 1 > 20
    assert (r["class"], r["status"], r["downloaded"], r["last_modified"]) == ("ok", 200, len(grande), "ayer") and r["counted_at"][:2] == "20"
    assert SECRETO not in repr(r)


@pytest.mark.parametrize("cola", [22, 106])
def test_se_cuenta_igual_si_el_indice_llega_aparte(grande, cola):
    """El 29 de diciembre de 2026 la red de GitHub entregó aparte los últimos 106 bytes, y una prueba tomó la descarga por incompleta."""
    r = pide(**del_minsa(httpx.Response(200, content=iter([grande[:-cola], grande[-cola:]]))))
    assert json.loads(r["body"])["filas"] == 12_000 and r["downloaded"] == len(grande) - cola and bajo_entero(r, grande)


def test_lo_que_baja_no_sale_de_donde_se_cuenta(minsa, monkeypatch):
    """A ``fetch``, que sirve a todas las fuentes y guarda lo que recibe, solo le llega la firma del ZIP."""
    de_verdad, recibido = pc.fetch, []
    monkeypatch.setattr(pc, "fetch", lambda *a: recibido.append(de_verdad(*a)) or dict(recibido[0]))
    minsa.responde = (200, como_el_del_minsa({"a.csv": tabla(MUERTES).getvalue().encode()}), 0)
    assert pide()["body"] and recibido[0]["body"] == b"PK\x03\x04"


def test_el_principio_puede_llegar_en_pedacitos():
    zip_ = comprimido(MUERTES)
    r = pide(**del_minsa(httpx.Response(200, content=iter([zip_[:2], zip_[2:5], zip_[5:]]))))
    assert json.loads(r["body"])["filas"] == 8


def test_un_zip_con_otro_codigo_no_se_cuenta():
    r = pide(**del_minsa(httpx.Response(500, content=iter([comprimido(MUERTES)]))))
    assert not r["body"] and r["status"] == 500 and r["class"] != "ok"


def test_se_pide_sin_comprimir_y_no_se_abre_si_llega_comprimido(grande):
    """``httpx`` lo descomprime antes de que se pueda mirar el plazo: 64 kB pueden volverse 60 MB de una vez."""
    pedidos = []

    def servidor(pedido):
        pedidos.append(pedido)
        return httpx.Response(404) if pedido.url.path == "/robots.txt" else httpx.Response(200, content=iter([gzip.compress(grande)]),
                                                                                          headers={"content-encoding": "gzip"})
    r = pide(transport=httpx.MockTransport(servidor))
    assert pedidos[-1].headers["accept-encoding"] == "identity" and not r["body"] and "se esperaba un ZIP" in r["error"]


@pytest.mark.parametrize("corta", [lambda zip_: _de_a_poco(zip_, [], falla_en=20), lambda zip_: _de_a_poco(zip_[:1_300_000], [])])
def test_si_se_corta_a_la_mitad_se_baja_otra_vez_desde_el_principio(grande, monkeypatch, corta):
    """Con un error de conexión, o acabando antes de tiempo como si hubiera terminado: el servidor no dice cuánto pesa."""
    monkeypatch.setattr(pc.time, "sleep", lambda s: None)
    r = pide(**del_minsa(httpx.Response(200, content=corta(grande)), httpx.Response(200, content=_de_a_poco(grande, []))))
    assert json.loads(r["body"])["filas"] == 12_000 and "error" not in r
    r = pide(**del_minsa(*[httpx.Response(200, content=corta(grande)) for _ in range(3)]))
    assert not r["body"] and r["class"] != "ok"
    assert sinadef.motivo(r) == r["error"] and r["error"].startswith("la descarga se cortó con 1 MB bajados (R")


def _carpeta_sin_su_peso(zip_: bytes) -> bytes:
    """La carpeta del principio dice que pesa 1 GB: el lector sigue de largo hasta el final, como el 28 de diciembre."""
    return zip_[:22] + struct.pack("<L", 2**30) + zip_[26:]


@pytest.mark.parametrize("de_a", [65_536, 10, 1])
def test_si_llego_entero_y_no_se_supo_leer_se_dice_y_no_se_baja_otra_vez(de_a):
    """El servidor no dice cuánto pesa, pero un ZIP entero acaba con su cierre."""
    zip_ = _carpeta_sin_su_peso(como_el_del_minsa({"S/": b"", "S/SINADEF.csv": tabla(MUERTES).getvalue().encode()}))
    r = pide(**del_minsa(httpx.Response(200, content=(zip_[i:i + de_a] for i in range(0, len(zip_), de_a)))))  # una sola respuesta
    assert not r["body"] and r["class"] != "ok" and r["downloaded"] == len(zip_) and SECRETO not in repr(r)
    assert r["error"] == "no se pudo contar: llegaron sus 0 MB completos y no se supo leer el ZIP"


def test_el_error_de_la_conexion_no_repite_una_linea_del_archivo(monkeypatch):
    """Si el servidor cuenta mal un pedazo, ``httpx`` cita en su error lo que encontró: ahí iba la línea de una persona, y de ahí
    pasaba al índice, que es público."""
    monkeypatch.setattr(pc.time, "sleep", lambda s: None)
    enchufe = socket.create_server(("127.0.0.1", 0))
    monkeypatch.setattr(sinadef, "URL", f"http://127.0.0.1:{enchufe.getsockname()[1]}/descarga")
    zip_ = como_el_del_minsa({"a.csv": tabla(MUERTES * 1500).getvalue().encode()})
    corte = zip_.index(SECRETO.encode(), 200_000)

    def atiende():
        with contextlib.suppress(OSError):
            while True:
                c, _ = enchufe.accept()
                with c, contextlib.suppress(OSError):
                    robots = c.recv(4096).startswith(b"GET /robots.txt")
                    c.sendall(b"HTTP/1.1 404 No\r\nContent-Length: 0\r\nConnection: close\r\n\r\n" if robots else
                              b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n%x\r\n" % (corte - 2) + zip_)
    threading.Thread(target=atiende, daemon=True).start()
    try:
        r = pide()
    finally:
        enchufe.close()
    assert not r["body"] and r["error"] == "la descarga se cortó con 0 MB bajados (RemoteProtocolError)" and SECRETO not in repr(r)


ANTES = {"body": b'{"filas": 1}', "last_modified": "ayer", "counted_at": "2026-12-24T02:00:00+00:00"}


@pytest.mark.parametrize("cambio, igual", [("ayer", True), ("hoy", False), (None, False)])
def test_si_el_archivo_no_cambio_no_se_baja(grande, cambio, igual):
    """El servidor dice cuándo cambió el archivo antes de mandarlo: con el mismo, se cierra y vale la cuenta ya publicada."""
    pedidas: list = []
    r = pide(antes=ANTES, **del_minsa(httpx.Response(200, content=_de_a_poco(grande, pedidas), headers={"last-modified": cambio} if cambio else {})))
    assert (r["body"] == ANTES["body"]) == igual and (r["counted_at"] == ANTES["counted_at"]) == igual
    assert (len(pedidas) == 1) == igual and r["class"] == "ok" and r["fetched_at"] > ANTES["counted_at"]


def test_sin_fecha_de_cambio_ni_antes_ni_ahora_se_cuenta(grande):
    r = pide(antes={**ANTES, "last_modified": ""}, **del_minsa(httpx.Response(200, content=_de_a_poco(grande, []))))
    assert json.loads(r["body"])["filas"] == 12_000


def test_una_pagina_de_error_con_la_misma_fecha_no_vale_como_el_archivo():
    r = pide(antes=ANTES, **del_minsa(httpx.Response(200, content=iter([b"<html>" + b"x" * 600]), headers={"last-modified": "ayer"})))
    assert not r["body"] and "se esperaba un ZIP" in r["error"]


def test_de_una_pagina_interminable_solo_se_lee_el_principio():
    pedidas: list = []
    r = pide(**del_minsa(httpx.Response(200, content=_de_a_poco(b"<html>" + b"x" * 5_000_000, pedidas), headers={"content-type": "text/html"})))
    assert not r["body"] and len(pedidas) == 1


def _publicada(monkeypatch, **cambia) -> list[dict]:
    """El índice de la rama data-peru con una cuenta de hace un día, y su archivo."""
    cuerpo = b"{}"
    e = {"url": sinadef.TOTALES, "file": "files/a.json", "sha256": hashlib.sha256(cuerpo).hexdigest(), "last_modified": "ayer",
         "counted_at": "2026-12-24T02:00:00+00:00", "counter": pc.CONTADOR, **cambia}
    monkeypatch.setattr(pc, "_published", lambda token, path: {"files/a.json": httpx.Response(200, content=cuerpo)}[path])
    return [{"url": "https://otra.example"}, {k: v for k, v in e.items() if v is not None}]


AHORA = datetime(2026, 12, 25, 2, tzinfo=timezone.utc)


def test_la_cuenta_publicada_se_vuelve_a_usar_tres_dias(monkeypatch):
    publicado = _publicada(monkeypatch)
    assert pc.sinadef_held(publicado, "t", AHORA) == {"body": b"{}", "last_modified": "ayer", "counted_at": "2026-12-24T02:00:00+00:00"}
    assert pc.sinadef_held(publicado, "t", AHORA + timedelta(hours=47, minutes=59))
    assert not pc.sinadef_held(publicado, "t", AHORA + timedelta(hours=48))


@pytest.mark.parametrize("cambia", [{"file": None}, {"sha256": "0"}, {"sha256": None}, {"counter": "otro"}, {"counter": None}, {"counted_at": None},
                                    {"counted_at": "ayer"}, {"last_modified": None}, {"url": "https://otra.example"}])
def test_una_cuenta_publicada_que_no_se_puede_comprobar_no_se_usa(monkeypatch, cambia):
    """Tampoco una hecha con otra versión del programa: después de corregirlo, volvería a salir la cuenta mala."""
    assert pc.sinadef_held(_publicada(monkeypatch, **cambia), "t", AHORA) == {}


@pytest.mark.parametrize("modulo", [sinadef, pc.zip_corrido])
def test_corregir_cualquiera_de_los_dos_programas_cambia_la_huella(monkeypatch, tmp_path, modulo):
    corregido = tmp_path / "corregido.py"
    corregido.write_bytes(Path(modulo.__file__).read_bytes() + b"# corregido")
    monkeypatch.setattr(modulo, "__file__", str(corregido))
    assert pc._contador() != pc.CONTADOR


def test_si_github_no_responde_se_baja_el_archivo(monkeypatch, capsys):
    publicado = _publicada(monkeypatch)

    def caido(*_, **__):
        raise httpx.ConnectError("no hay conexión")
    monkeypatch.undo()
    monkeypatch.setattr(pc.httpx, "get", caido)
    assert pc.sinadef_held(publicado, "t", AHORA) == {} and "se baja el archivo entero" in capsys.readouterr().out
    assert pc.published_entries("t") == [] and "se baja de nuevo lo que ya tiene" in capsys.readouterr().out


@pytest.mark.parametrize("token, otra_rama", [("", None), ("t", "file:///tmp/prueba.git")])
def test_sin_token_o_en_una_prueba_no_se_lee_la_copia_publicada(monkeypatch, token, otra_rama):
    monkeypatch.setenv("ENSO_RELAY_REMOTE", otra_rama) if otra_rama else monkeypatch.delenv("ENSO_RELAY_REMOTE", raising=False)
    monkeypatch.setattr(pc, "_published", lambda *_: pytest.fail("se pidió a GitHub"))
    assert pc.published_entries(token) == []


@pytest.fixture
def solo_minsa(minsa, tmp_path, monkeypatch):
    """La recolección entera, sin las demás fuentes."""
    monkeypatch.setattr(pc, "SOURCES", {"indeci-coen": []})
    monkeypatch.setattr(pc, "only_public", lambda client: client)  # el servidor de la prueba está en este equipo
    monkeypatch.setenv("ENSO_REGISTRY_FILE", str(tmp_path / "sin-registro.json"))
    for otra in ("enfen_documents", "imarpe_repository", "coen_documents"):
        monkeypatch.setattr(pc, otra, lambda *_, **__: [])


@pytest.mark.parametrize("donde, que", [(pc._Contador, "get"), (sinadef, "totales")])
def test_si_no_cabe_en_la_memoria_la_noche_se_guarda_igual(solo_minsa, tmp_path, monkeypatch, donde, que):
    """Cuando el archivo se bajaba entero a la memoria, uno que no cabía terminaba la recolección sin guardar ninguna fuente."""
    def llena(*_, **__):
        raise MemoryError
    monkeypatch.setattr(donde, que, llena)
    pc.collect(tmp_path / "copia")
    [e] = json.loads((tmp_path / "copia" / "index.json").read_text(encoding="utf-8"))["entries"]
    assert (e["url"], e["class"], e["error"]) == (sinadef.TOTALES, "empty", "no se pudo contar: MemoryError")


def test_si_el_sistema_pide_terminar_no_se_toma_por_una_falla_del_archivo(minsa, monkeypatch):
    """Al apagar o cerrar la sesión en plena descarga, la corrida seguía y se anotaba como buena."""
    from tools.collector_service import Stopped

    def apagan(*_):
        raise Stopped("señal 15")
    monkeypatch.setattr(sinadef, "totales", apagan)
    with pytest.raises(Stopped):
        pide()


def test_la_recoleccion_la_incluye_y_el_sitio_la_exige(solo_minsa, tmp_path):
    idx = pc.collect(tmp_path / "copia")
    [e] = [e for e in idx["entries"] if e["group"] == "minsa-defunciones"]
    assert pc.usable(e) and json.loads((tmp_path / "copia" / e["file"]).read_text(encoding="utf-8"))["filas"] == 8
    for f in (tmp_path / "copia").rglob("*"):
        assert f.is_dir() or SECRETO.encode() not in f.read_bytes(), "la rama data-peru es pública"
    assert pc.COLLECTOR_CONTRACT >= MIN_COLLECTOR_CONTRACT == 6


def test_la_segunda_corrida_del_dia_no_baja_otra_vez_el_mismo_archivo(solo_minsa, minsa, grande, tmp_path, monkeypatch):
    minsa.responde = (200, grande, 0)

    def corrida(nombre: str) -> tuple[dict, bytes]:
        [e] = pc.collect(tmp_path / nombre)["entries"]
        return e, (tmp_path / nombre / e["file"]).read_bytes()
    una, cuerpo = corrida("una")
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setattr(pc, "_published", lambda token, path: httpx.Response(200, content=(tmp_path / "una" / path).read_bytes()))
    otra, mismo = corrida("otra")
    assert mismo == cuerpo and bajo_entero(una, grande) and len(grande) > 10 * otra["downloaded"]
    minsa.cambio = "Fri, 25 Dec 2026 13:00:04 GMT"
    assert bajo_entero(corrida("tercera")[0], grande)
