"""La cuenta de muertes sobre el archivo del SINADEF, y lo que el recolector del Perú deja de ella. Las personas de estos archivos
son inventadas: el archivo de verdad trae una línea por cada muerte y no se guarda en ninguna parte."""

from __future__ import annotations

import contextlib
import csv
import io
import itertools
import json
import threading
import time
import tracemalloc
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from enso import sinadef
from enso.observatory import MIN_COLLECTOR_CONTRACT
from tools import peru_collector as pc

#: Las columnas del archivo de diciembre de 2026 (36), en su orden.
CABECERA = ("N DEPARTAMENTO_FALLECIMIENTO PROVINCIA_FALLECIMIENTO DISTRITO_FALLECIMIENTO TIPO_CDEF TIPO_SEGURO SEXO TIEMPO_EDAD EDAD "
            "ESTADO_CIVIL NIVEL_DE_INSTRUCCION ETNIA COD_UBIGEO_DOMICILIO PAIS_DOMICILIO DEPARTAMENTO_DOMICILIO PROVINCIA_DOMICILIO "
            "DISTRITO_DOMICILIO FECHA ANIO MES TIPO_LUGAR INSTITUCION MUERTE_VIOLENTA NECROPSIA DEBIDO_CAUSA_A CAUSA_A_CIEX "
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
    assert sinadef.totales(io.BytesIO(comprimido(MUERTES)), 60) == {
        "esquema": "enso-defunciones/1", "fuente": sinadef.URL, "hasta": "2026-12-23", "filas": 8, "ilegibles": 0,
        # Cinco años contando el último: la de 2021 está en «filas» y no en las series.
        "series": {"ANCASH": {"2025-11": 1, "2026-11": 1}, "LIMA": {"2026-11": 1, "2026-12": 2}, "PUNO": {"2022-01": 1},
                   "SIN REGISTRO": {"2026-12": 1}}}


def test_ninguna_linea_sale_de_la_cuenta():
    """Ni siquiera la celda del departamento: en una línea corrida trae otra cosa, y la rama ``data-peru`` es pública."""
    c = sinadef.totales(io.BytesIO(comprimido([*MUERTES, ("2026-12-23", f"{SECRETO}, DNI 01234567"), ("2026-12-23", f"LIMA {SECRETO}")])), 60)
    assert c["series"]["OTRO LUGAR"] == {"2026-12": 2} and (c["filas"], c["ilegibles"]) == (10, 0)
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
    assert sinadef.totales(io.BytesIO(comprimido(MUERTES, cabecera=["FECHA", "DEPARTAMENTO_FALLECIMIENTO"])), 60)["filas"] == 8


def test_un_zip_con_otra_cosa_no_da_cuentas():
    with pytest.raises(ValueError, match="trae 0 archivos CSV"):
        sinadef.totales(io.BytesIO(comprimido(MUERTES, "leeme.txt")), 60)
    with pytest.raises(ValueError, match="trae 2 archivos CSV"):
        sinadef.totales(io.BytesIO(comprimido(MUERTES, **{"otro.csv": 1})), 60)


def test_un_zip_chico_no_puede_llenar_la_memoria(monkeypatch):
    """Un ZIP de 1 MB puede traer 1 GB. Si el equipo se queda sin memoria se pierde la copia de todas las fuentes de esa noche."""
    zip_ = comprimido(MUERTES)
    with zipfile.ZipFile(io.BytesIO(zip_)) as z:
        pesa = z.infolist()[0].file_size
    monkeypatch.setattr(sinadef, "MAX_TABLA", pesa)
    assert sinadef.totales(io.BytesIO(zip_), 60)["filas"] == 8
    monkeypatch.setattr(sinadef, "MAX_TABLA", pesa - 1)
    with pytest.raises(ValueError, match="su tabla pasa de"):
        sinadef.totales(io.BytesIO(zip_), 60)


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


def test_contar_tambien_tiene_un_plazo():
    with pytest.raises(sinadef.NoSeCuenta, match="pasó su plazo"):
        sinadef.totales(io.BytesIO(comprimido(MUERTES)), -0.001)


# --- El recolector del Perú ----------------------------------------------------------------------------------------------

class _Minsa(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.server.pedidos.append(self.path)
        codigo, cuerpo, pausa = (404, b"", 0) if self.path == "/robots.txt" else self.server.responde
        self.send_response(codigo)
        self.send_header("content-type", "application/zip" if cuerpo[:2] == b"PK" else "text/html")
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
    s.pedidos, s.responde = [], (200, comprimido(MUERTES), 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(sinadef, "URL", f"http://127.0.0.1:{s.server_port}/descarga")
    monkeypatch.setattr(sinadef, "TOTALES", f"{sinadef.URL}#totales-por-mes")
    yield s
    s.shutdown()


def pide(segundos: float = 60) -> dict:
    with httpx.Client() as cliente:
        [r] = pc.sinadef_totals(pc.Session(cliente, segundos))
    return r


def test_el_recolector_deja_los_totales_y_no_el_archivo(minsa):
    r = pide()
    assert json.loads(r["body"])["series"]["LIMA"] == {"2026-11": 1, "2026-12": 2} and r["detected"] == "json"
    assert r["url"] == sinadef.TOTALES and r["bytes"] == len(r["body"]) and r["archive_bytes"] == len(minsa.responde[1])
    assert SECRETO.encode() not in repr(r).encode() and b"PK" not in r["body"]
    assert minsa.pedidos == ["/robots.txt", "/descarga"], "una sola descarga por noche, después de leer su robots.txt"


@pytest.mark.parametrize("responde, dice", [
    ((200, b"PK\x03\x04 cortado a la mitad", 0), "no se pudo contar"),
    ((200, comprimido(MUERTES)[:-30], 0), "no se pudo contar"),
    ((200, comprimido([("23/12/2026", SECRETO)]), 0), "ninguna de sus 1 líneas"),
    ((200, b"<html>" + b"x" * 600 + b"</html>", 0), "se esperaba un ZIP"), ((403, b"", 0), "")])
def test_si_no_se_puede_contar_no_queda_nada_del_archivo(minsa, responde, dice):
    minsa.responde = responde
    r = pide()
    assert not r["body"] and r["class"] != "ok" and dice in r.get("error", "") and SECRETO not in repr(r)


def test_lo_que_escribe_el_archivo_no_llega_a_la_incidencia(minsa, monkeypatch):
    """El motivo se publica en una incidencia a nombre del proyecto, y ahí un «@» avisa a una persona. Este ZIP nombra su tabla de una
    forma en el índice y de otra en la cabecera: el error de ``zipfile`` repite las dos. De un error que no se esperaba, solo sale
    su nombre."""
    malo = "ALERTA ROJA evacue ya @PillB.csv"
    bueno = "x" * (len(malo) - 4) + ".csv"
    minsa.responde = (200, comprimido(MUERTES, bueno).replace(bueno.encode(), malo.encode(), 1), 0)
    r = pide()
    assert r["error"] == "no se pudo contar: el ZIP está dañado" and "ALERTA" not in repr(r)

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
    (_datos_rotos(), "el ZIP está dañado"), (comprimido(MUERTES)[:-30], "el ZIP está dañado"),
    (_marcado(8, 10, 9), "una compresión o una clave que no se sabe leer"), (_marcado(6, 8, 1), "una compresión o una clave que no se sabe leer")])
def test_un_zip_que_no_se_abre_dice_por_que(roto, dice):
    with pytest.raises(sinadef.NoSeCuenta, match=dice):
        sinadef.totales(io.BytesIO(roto), 60)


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
    """Sin plazo propio, a los 45 minutos el vigilante detendría la corrida y se perdería la copia de todas las fuentes."""
    monkeypatch.setattr(pc, "SINADEF_S", 0.3)
    monkeypatch.setattr(pc.time, "sleep", lambda s: None)
    minsa.responde = (200, comprimido(MUERTES * 500) + bytes(200_000), 0.05)
    antes = time.monotonic()
    r = pide()
    assert time.monotonic() - antes < 3 and not r["body"] and "ReadTimeout" in r["error"]


def test_si_a_la_noche_le_queda_poco_tiempo_el_plazo_es_ese(minsa, monkeypatch):
    monkeypatch.setattr(pc.time, "sleep", lambda s: None)
    minsa.responde = (200, comprimido(MUERTES * 500) + bytes(200_000), 0.05)
    antes = time.monotonic()
    assert not pide(0.3)["body"] and time.monotonic() - antes < 3


def test_bajar_y_contar_comparten_el_plazo(minsa, monkeypatch):
    dado = []
    monkeypatch.setattr(sinadef, "totales", lambda archivo, segundos: dado.append(segundos) or {})
    monkeypatch.setattr(pc, "SINADEF_S", 5)
    minsa.responde = (200, comprimido(MUERTES) + bytes(3000), 0.1)  # unas cinco partes de 1000 bytes: medio segundo
    assert pide()["body"] == b"{}" and 3 < dado[0] < 4.8


@pytest.mark.parametrize("de_mas, vale", [(0, True), (1, False)])
def test_un_archivo_enorme_no_se_lee(minsa, monkeypatch, de_mas, vale):
    monkeypatch.setattr(sinadef, "MAX_BYTES", len(minsa.responde[1]) - de_mas)
    assert bool(pide()["body"]) == vale


def test_una_descarga_que_pasa_del_tope_se_deja_a_la_mitad(minsa):
    """No basta con descartarla al final: 5 GB no caben en la memoria del equipo."""
    minsa.responde = (200, bytes(5_000_000), 0)
    with httpx.Client() as cliente:
        assert 1_000 < len(pc._Bounded(cliente, 60, 1_000).get(sinadef.URL).content) < 1_000_000


@pytest.fixture
def solo_minsa(minsa, tmp_path, monkeypatch):
    """La recolección entera, sin las demás fuentes."""
    monkeypatch.setattr(pc, "SOURCES", {"indeci-coen": []})
    monkeypatch.setenv("ENSO_REGISTRY_FILE", str(tmp_path / "sin-registro.json"))
    for otra in ("enfen_documents", "imarpe_repository", "coen_documents"):
        monkeypatch.setattr(pc, otra, lambda *_, **__: [])


@pytest.mark.parametrize("donde, que", [(pc._Bounded, "get"), (sinadef, "totales")])
def test_si_no_cabe_en_la_memoria_la_noche_se_guarda_igual(solo_minsa, tmp_path, monkeypatch, donde, que):
    """Con 350 MB libres y un ZIP de 150 MB la descarga no cabe, y la recolección terminaba sin guardar ninguna fuente."""
    def llena(*_, **__):
        raise MemoryError
    monkeypatch.setattr(donde, que, llena)
    pc.collect(tmp_path / "copia")
    [e] = json.loads((tmp_path / "copia" / "index.json").read_text(encoding="utf-8"))["entries"]
    assert (e["url"], e["class"], e["error"]) == (sinadef.TOTALES, "empty", "no se pudo contar: MemoryError")


def test_la_recoleccion_la_incluye_y_el_sitio_la_exige(solo_minsa, tmp_path):
    idx = pc.collect(tmp_path / "copia")
    [e] = [e for e in idx["entries"] if e["group"] == "minsa-defunciones"]
    assert pc.usable(e) and json.loads((tmp_path / "copia" / e["file"]).read_text(encoding="utf-8"))["filas"] == 8
    for f in (tmp_path / "copia").rglob("*"):
        assert f.is_dir() or SECRETO.encode() not in f.read_bytes(), "la rama data-peru es pública"
    assert pc.COLLECTOR_CONTRACT == MIN_COLLECTOR_CONTRACT == 5
