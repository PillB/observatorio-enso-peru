"""La cuenta de muertes sobre el archivo del SINADEF, y lo que el recolector del Perú deja de ella. Las personas de estos archivos
son inventadas: el archivo de verdad trae una línea por cada muerte y no se guarda en ninguna parte."""

from __future__ import annotations

import csv
import io
import json
import threading
import time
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
    assert sinadef.totales(io.BytesIO(comprimido(MUERTES))) == {
        "esquema": "enso-defunciones/1", "fuente": sinadef.URL, "hasta": "2026-12-23", "filas": 8, "ilegibles": 0,
        # Cinco años contando el último: la de 2021 está en «filas» y no en las series.
        "series": {"ANCASH": {"2025-11": 1, "2026-11": 1}, "LIMA": {"2026-11": 1, "2026-12": 2}, "PUNO": {"2022-01": 1},
                   "SIN REGISTRO": {"2026-12": 1}}}


def test_ninguna_linea_sale_de_la_cuenta():
    assert SECRETO not in json.dumps(sinadef.totales(io.BytesIO(comprimido(MUERTES))))


@pytest.mark.parametrize("malas, vale", [(1, True), (2, False)])
def test_una_linea_rota_de_cada_mil_no_detiene_la_cuenta_y_dos_si(malas, vale):
    lineas = tabla([("2026-12-23", "LIMA")] * (1000 - malas) + [("23/12/2026", "LIMA")] * malas)
    if vale:
        assert (sinadef.cuenta(lineas)["ilegibles"], sinadef.cuenta(tabla(MUERTES))["ilegibles"]) == (1, 0)
        return
    with pytest.raises(ValueError, match="no se leen 2 de 1000 líneas"):
        sinadef.cuenta(lineas)


@pytest.mark.parametrize("del_dia_raro, hasta", [(1, "2026-12-23"), (2, "2027-12-03")])
def test_una_fecha_del_ano_que_viene_no_mueve_el_ultimo_dia(del_dia_raro, hasta):
    """El promedio de los tres días es de unas 14 muertes: con 1 el día no está cargado y con 2, sí."""
    c = sinadef.cuenta(tabla([("2026-12-23", "LIMA")] * 20 + [("2026-12-22", "LIMA")] * 20 + [("2027-12-03", "LIMA")] * del_dia_raro))
    assert (c["hasta"], c["filas"], c["ilegibles"]) == (hasta, 40 + del_dia_raro, 0)
    assert c["series"]["LIMA"] == {"2026-12": 40} | ({"2027-12": 2} if del_dia_raro == 2 else {})


@pytest.mark.parametrize("lineas, dice", [
    (tabla(MUERTES, [c for c in CABECERA if c != "DEPARTAMENTO_FALLECIMIENTO"]), "ya no trae la columna DEPARTAMENTO_FALLECIMIENTO"),
    (tabla(MUERTES, [c for c in CABECERA if c != "FECHA"]), "ya no trae la columna FECHA"),
    (io.StringIO(tabla(MUERTES).getvalue().replace(",", ";")), "ya no trae la columna"),
    (io.StringIO(""), "ya no trae la columna"), (tabla([]), "no se leen 0 de 0")])
def test_un_archivo_que_cambio_no_da_cuentas(lineas, dice):
    with pytest.raises(ValueError, match=dice):
        sinadef.cuenta(lineas)


def test_una_linea_cortada_despues_de_la_fecha_no_se_cuenta():
    """La copia de Zenodo tiene 24 004 así: no se sabe qué más le falta al archivo, y pasarían por muertes completas."""
    entera = ",".join("2026-12-23" if c == "FECHA" else "LIMA" for c in CABECERA)
    c = sinadef.cuenta([",".join(CABECERA), *[entera] * 1999, entera[:entera.index("2026-12-23") + 10]])
    assert (c["filas"], c["ilegibles"], c["series"]) == (2000, 1, {"LIMA": {"2026-12": 1999}})


def test_la_marca_del_principio_no_tapa_la_primera_columna():
    """El archivo puede empezar con la marca de UTF-8 de Excel: sin quitarla, la primera columna tendría otro nombre."""
    assert sinadef.totales(io.BytesIO(comprimido(MUERTES, cabecera=["FECHA", "DEPARTAMENTO_FALLECIMIENTO"])))["filas"] == 8


def test_un_zip_con_otra_cosa_no_da_cuentas():
    with pytest.raises(ValueError, match="trae 0 archivos CSV"):
        sinadef.totales(io.BytesIO(comprimido(MUERTES, "leeme.txt")))
    with pytest.raises(ValueError, match="trae 2 archivos CSV"):
        sinadef.totales(io.BytesIO(comprimido(MUERTES, **{"otro.csv": 1})))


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


def pide() -> dict:
    with httpx.Client() as cliente:
        [r] = pc.sinadef_totals(pc.Session(cliente, 60))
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
    ((200, comprimido([("23/12/2026", SECRETO)]), 0), "no se leen 1 de 1 líneas"),
    ((200, b"<html>" + b"x" * 600 + b"</html>", 0), "se esperaba un ZIP"), ((403, b"", 0), "")])
def test_si_no_se_puede_contar_no_queda_nada_del_archivo(minsa, responde, dice):
    minsa.responde = responde
    r = pide()
    assert not r["body"] and r["class"] != "ok" and dice in r.get("error", "") and SECRETO not in repr(r)


def test_una_descarga_que_gotea_se_corta(minsa, monkeypatch):
    """Sin plazo propio, a los 45 minutos el vigilante detendría la corrida y se perdería la copia de todas las fuentes."""
    monkeypatch.setattr(pc, "SINADEF_S", 0.3)
    monkeypatch.setattr(pc.time, "sleep", lambda s: None)
    minsa.responde = (200, comprimido(MUERTES * 500) + bytes(200_000), 0.05)
    antes = time.monotonic()
    r = pide()
    assert time.monotonic() - antes < 3 and not r["body"] and "ReadTimeout" in r["error"]


@pytest.mark.parametrize("de_mas, vale", [(0, True), (1, False)])
def test_un_archivo_enorme_no_se_lee(minsa, monkeypatch, de_mas, vale):
    monkeypatch.setattr(sinadef, "MAX_BYTES", len(minsa.responde[1]) - de_mas)
    assert bool(pide()["body"]) == vale


def test_una_descarga_que_pasa_del_tope_se_deja_a_la_mitad(minsa):
    """No basta con descartarla al final: 5 GB no caben en la memoria del equipo."""
    minsa.responde = (200, bytes(5_000_000), 0)
    with httpx.Client() as cliente:
        assert 1_000 < len(pc._Bounded(cliente, 60, 1_000).get(sinadef.URL).content) < 1_000_000


def test_la_recoleccion_la_incluye_y_el_sitio_la_exige(minsa, tmp_path, monkeypatch):
    monkeypatch.setattr(pc, "SOURCES", {"indeci-coen": []})
    monkeypatch.setenv("ENSO_REGISTRY_FILE", str(tmp_path / "sin-registro.json"))
    for otra in ("enfen_documents", "imarpe_repository", "coen_documents"):
        monkeypatch.setattr(pc, otra, lambda *_, **__: [])
    idx = pc.collect(tmp_path / "copia")
    [e] = [e for e in idx["entries"] if e["group"] == "minsa-defunciones"]
    assert pc.usable(e) and json.loads((tmp_path / "copia" / e["file"]).read_text(encoding="utf-8"))["filas"] == 8
    for f in (tmp_path / "copia").rglob("*"):
        assert f.is_dir() or SECRETO.encode() not in f.read_bytes(), "la rama data-peru es pública"
    assert pc.COLLECTOR_CONTRACT == MIN_COLLECTOR_CONTRACT == 5
