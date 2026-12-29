"""Carreteras (MTC) y agua (SUNASS) del tablero. Los valores esperados se contaron aparte, sobre los archivos completos del
24 de diciembre de 2026. Del libro del MTC se archivaron solo las columnas que se leen: el original nombra a personas."""

from __future__ import annotations

import contextlib
import gzip
import io
import re
import threading
import time
import zipfile
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from enso.fetch import Fetcher
from enso.tablero import ext_cdc, ext_mtc, ext_sunass
from enso.tablero.ext_base import FuenteCaida, en_claro, enviar
from tests.test_tablero_externo import FIXTURES, contexto

AHORA = "2026-12-24T15:00:00Z"
LIBRO = (FIXTURES / "mtc-reporte.xlsx").read_bytes()
PAGINA = gzip.decompress((FIXTURES / "mtc-pagina.html.gz").read_bytes())
CORTOS = gzip.decompress((FIXTURES / "sunass-cortos.html.gz").read_bytes()).decode()
LARGOS = gzip.decompress((FIXTURES / "sunass-largos.html.gz").read_bytes()).decode()


def con(lector, respuestas: dict, ahora: str = AHORA, estado: dict | None = None):
    """(indicadores por id, lectura, lo que se pidió)."""
    pedidos = []

    def pedir(clave, url):
        pedidos.append(clave)
        r = respuestas[clave]
        if isinstance(r, Exception):
            raise r
        return r.encode() if isinstance(r, str) else r
    ctx = contexto(ahora, estado=estado)
    ctx.pedir = pedir
    lectura = lector(ctx)
    return {i["id"]: i for i in lectura.indicadores}, lectura, pedidos


# --- Carreteras ----------------------------------------------------------------------------------------------------------

#: La página de los reportes de la noche, con uno anterior al libro archivado (24 de diciembre, mañana).
NOCHE_VIEJA = "https://cdn.www.gob.pe/uploads/document/file/1/3449434-reporte-del-coe-mtc-22-12-26-noche.xlsx"
SIN_TABLA = {"vias-mtc.csv": FuenteCaida("sin tabla"), "vias-mtc-reportes.csv": FuenteCaida("HTTP 404"), "mtc-pagina-noche.html": NOCHE_VIEJA}
MTC = {**SIN_TABLA, "mtc-pagina.html": PAGINA, "mtc-reporte.xlsx": LIBRO}


def _libro(cambia) -> bytes:
    """El libro archivado con sus textos cambiados."""
    fuera = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(LIBRO)) as z, zipfile.ZipFile(fuera, "w") as nuevo:
        for n in z.namelist():
            nuevo.writestr(n, cambia(n, z.read(n).decode()))
    return fuera.getvalue()


def test_vias_del_24_de_diciembre():
    ids, lectura, _ = con(ext_mtc.vias, MTC)
    dos = {c: (ids[f"vias:{c}"]["valor"], ids[f"vias:{c}"]["denominador"]) for c in ("PE", "20", "14", "10", "11")}
    assert dos == {"PE": (7, 126), "20": (1, 34), "14": (2, 3), "10": (0, 13), "11": (0, 0)}
    assert ids["vias:PE"]["datosHasta"] == "2026-12-24T05:00:00Z"
    assert "24-12-26" in ids["vias:PE"]["enlace"] and "Solo la red vial nacional" in lectura.detalle


def test_se_lee_el_reporte_mas_nuevo_aunque_no_sea_el_primero():
    enlaces = [f"https://cdn.www.gob.pe/uploads/document/file/{n}/1-reporte-del-coe-mtc-{d}-manana.xlsx"
               for n, d in ((9, "31-12-26"), (8, "02-01-27"), (7, "30-12-26"))]
    assert ext_mtc.ultimo_enlace(" ".join(enlaces)) == (date(2027, 1, 2), enlaces[1])


def test_el_mismo_reporte_no_se_baja_dos_veces():
    estado: dict = {}
    con(ext_mtc.vias, MTC, estado=estado)
    ids, _, pedidos = con(ext_mtc.vias, {**SIN_TABLA, "mtc-pagina.html": PAGINA}, "2026-12-24T16:00:00Z", estado)
    assert (pedidos, ids["vias:PE"]["valor"]) == (["vias-mtc.csv", "mtc-pagina-noche.html", "mtc-pagina.html"], 7)


@pytest.mark.parametrize("ahora, estado", [("2026-12-25T17:00:00Z", "vigente"), ("2026-12-25T17:00:01Z", "atrasado")])
def test_sin_el_reporte_de_hoy_a_mediodia_las_vias_salen_atrasadas(ahora, estado):
    assert con(ext_mtc.vias, MTC, ahora)[0]["vias:PE"]["estado"] == estado


@pytest.mark.parametrize("de, a, porque", [
    ("TRÁNSITO RESTRINGIDO", "TRÁNSITO INTERRUMPIDO", "no coinciden con su resumen"),
    ("TRÁNSITO RESTRINGIDO", "PASO ALTERNADO", "estado desconocido"),
    ("ESTADO", "METRAJE", "cambió de columnas"), ("Vías terrestres", "Carreteras", "vías terrestres"),
    ('name="Transportes"', 'name="Vías"', "cambió de forma"), ("Pasco", "Pascua", "departamento desconocido")])
def test_un_libro_que_cambio_no_da_cifras(de, a, porque):
    with pytest.raises(FuenteCaida, match=porque):
        ext_mtc.lee_libro(_libro(lambda _, texto: texto.replace(de, a)))


@pytest.mark.parametrize("titulo", ["VER MAPA", "FECHA DEL EVENTO", "AFECTACIÓN", "EVENTO - OCURRENCIA"])
def test_si_se_mueve_una_columna_del_libro_no_se_publica_nada(titulo):
    """A su lado están las de nombres y teléfonos: los totales podrían cuadrar igual y el texto ser el de otra columna."""
    with pytest.raises(FuenteCaida, match="cambió de columnas"):
        ext_mtc.lee_libro(_libro(lambda _, texto: texto.replace(titulo, "RESPONSABLE")))


def test_un_tramo_que_volvio_a_la_normalidad_no_cuenta():
    """Los libros del 20 al 22 de diciembre traían tramos en «TRÁNSITO NORMAL», fuera de su propio total."""
    def cambia(nombre: str, t: str) -> str:
        t = t.replace("TRÁNSITO INTERRUMPIDO", "TRÁNSITO NORMAL")
        return re.sub(r'(<c r="G\d+" s="\d+">(?:<f>.*?</f>)?)<v>7</v>', r"\1<v>0</v>", t) if "sheet1" in nombre else t
    libro = _libro(cambia)
    tramos, hechos = ext_mtc.lee_libro(libro)
    assert (tramos["PE"], tramos["15"], len(hechos)) == ([0, 119], [0, 2], 119)
    assert not any(h["familia"] == "tramo" for h in hechos)


def _con_totales(cerradas: int, restringidas: int) -> bytes:
    """El libro con esos totales en su resumen y todos sus tramos ya en «TRÁNSITO NORMAL»."""
    def cambia(nombre: str, t: str) -> str:
        t = t.replace("TRÁNSITO RESTRINGIDO", "TRÁNSITO NORMAL").replace("TRÁNSITO INTERRUMPIDO", "TRÁNSITO NORMAL")
        for de, a in ((7, cerradas), (119, restringidas)):
            t = re.sub(rf'(<c r="[GH]\d+" s="\d+">(?:<f>.*?</f>)?)<v>{de}</v>', rf"\g<1><v>{a}</v>", t) if "sheet1" in nombre else t
        return t
    return _libro(cambia)


def test_un_libro_sin_tramos_exige_un_resumen_en_cero():
    """La fila de diferencia que se tolera entre dos conteos no vale para decir que no hay ninguna vía afectada."""
    assert ext_mtc.lee_libro(_con_totales(0, 0))[0]["PE"] == [0, 0]
    for cerradas, restringidas in ((1, 0), (0, 1)):
        with pytest.raises(FuenteCaida, match="no coinciden con su resumen"):
            ext_mtc.lee_libro(_con_totales(cerradas, restringidas))


@pytest.mark.parametrize("pais, resumen, cuadra", [
    ([1, 0], [0, 0], False), ([0, 0], [0, 1], False), ([0, 0], [0, 0], True), ([1, 0], [1, 1], True), ([1, 0], [1, 2], False), ([1, 0], [1], False)])
def test_cuando_cuadra_un_conteo_con_el_resumen_del_mtc(pais, resumen, cuadra):
    assert ext_mtc._cuadra(pais, resumen, 1) is cuadra


@pytest.mark.parametrize("pagina, ahora, porque", [(b"<html>", AHORA, "ya no enlaza"), (PAGINA, "2026-12-24T04:00:00Z", "futura")])
def test_una_pagina_del_mtc_que_no_sirve(pagina, ahora, porque):
    with pytest.raises(FuenteCaida, match=porque):
        con(ext_mtc.vias, {**MTC, "mtc-pagina.html": pagina, "mtc-pagina-noche.html": FuenteCaida("se cortó")}, ahora)


# --- Agua ----------------------------------------------------------------------------------------------------------------

FICHAS = gzip.decompress((FIXTURES / "cortes-agua.csv.gz").read_bytes()).decode("utf-8-sig")
SIN_FICHAS = {"sunass-cortos.html": CORTOS, "sunass-largos.html": LARGOS}
AGUA = {**SIN_FICHAS, "cortes-agua.csv": FICHAS}


GRAU = {"dep": "20", "ultimo": "2026-12-10T16:00:00Z", "cortes": 37}


@pytest.mark.parametrize("cambia, ahora, calla", [
    ({}, "2026-12-24T16:00:00Z", True), ({}, "2026-12-24T15:59:59Z", False), ({"cortes": 8}, "2026-12-24T16:00:00Z", True),
    ({"cortes": 7}, "2026-12-24T16:00:00Z", False), ({"ultimo": "2025-12-24T16:00:00Z"}, "2026-12-24T16:00:00Z", True),
    ({"ultimo": "2025-12-23T16:00:00Z"}, "2026-12-24T16:00:00Z", False)])
def test_el_cero_de_una_empresa_que_dejo_de_anotar_no_es_un_cero(cambia, ahora, calla):
    """Piura, diciembre de 2026: 0 cortes en el registro y miles de familias sin agua."""
    estado = {}
    con(ext_sunass.cortes_de_agua, AGUA, "2026-12-24T15:00:00Z", estado)
    estado["sunass"]["empresas"]["EPS GRAU"] = {**GRAU, **cambia}
    ids, lectura, _ = con(ext_sunass.cortes_de_agua, AGUA, ahora, estado)
    piura = ids["agua-cortes:20"]
    if calla:
        assert (piura["valor"], piura["estado"]) == (None, "sin_dato") and "EPS GRAU no anota cortes desde el" in piura["motivo"]
        assert "No anotan: EPS GRAU" in lectura.detalle
    else:
        assert piura["valor"] == 0 and "EPS GRAU" not in lectura.detalle
    assert ids["agua-cortes:PE"]["valor"] > 0
    assert estado["sunass"]["empresas"]["EPS GRAU"] == {**GRAU, **cambia}, "la corrida que sigue también debe saberlo"


def test_una_memoria_sin_empresas_se_rehace():
    estado = {}
    con(ext_sunass.cortes_de_agua, AGUA, "2026-12-24T15:00:00Z", estado)
    assert "sunass-largos.html" not in con(ext_sunass.cortes_de_agua, AGUA, "2026-12-24T16:00:00Z", estado)[2]
    del estado["sunass"]["empresas"]
    assert "sunass-largos.html" in con(ext_sunass.cortes_de_agua, AGUA, "2026-12-24T16:00:00Z", estado)[2]


def test_una_empresa_callada_con_un_corte_abierto_o_que_volvio_a_anotar_da_su_numero():
    estado = {}
    vistos = con(ext_sunass.cortes_de_agua, AGUA, "2026-12-24T16:00:00Z", estado)[0]
    con_cortes = next(k[-2:] for k, i in vistos.items() if k.startswith("agua-cortes:") and k[-2:] not in ("PE", "07") and i["valor"])
    estado["sunass"]["empresas"]["OTRA EPS"] = {**GRAU, "dep": con_cortes}
    assert con(ext_sunass.cortes_de_agua, AGUA, "2026-12-24T16:00:00Z", estado)[0][f"agua-cortes:{con_cortes}"]["valor"] > 0
    habla = next(iter(ext_sunass.tabla(CORTOS.encode()).values()))["empresa"].split(", ")[0]
    estado["sunass"]["empresas"][habla] = GRAU
    assert con(ext_sunass.cortes_de_agua, AGUA, "2026-12-24T16:00:00Z", estado)[0]["agua-cortes:20"]["valor"] == 0


def test_de_una_empresa_que_calla_se_recuerda_cuanto_anotaba():
    corte = {"dep": "20", "empresa": "EPS GRAU, Talara", "anotado": "2026-12-11T16:00:00Z"}
    antes = ext_sunass._empresas({}, {"1": {**corte, "anotado": "2026-12-01T16:00:00Z"}, "2": corte, "3": corte})
    assert antes == {"EPS GRAU": {"dep": "20", "ultimo": corte["anotado"], "cortes": 3}}
    assert ext_sunass._empresas(antes, {"2": corte}) == antes and ext_sunass._empresas(antes, {}) == antes
    assert ext_sunass._empresas(antes, {"4": {**corte, "anotado": "2026-12-12T16:00:00Z"}})["EPS GRAU"]["cortes"] == 1


def _cuantos(pagina: str, n: int) -> str:
    return re.sub(r"Mostrando 1 - \d+ de \d+", f"Mostrando 1 - {n} de {n}", pagina)


def test_cortes_en_curso_a_las_10_de_la_manana():
    ids, lectura, _ = con(ext_sunass.cortes_de_agua, AGUA)
    abiertos = {k[-2:]: i["valor"] for k, i in ids.items() if i["valor"] and k.startswith("agua-cortes")}
    assert abiertos == {"PE": 23, "15": 13, "13": 4, "24": 2, "14": 1, "08": 1, "25": 1, "18": 1}
    assert ids["agua-cortes:20"]["valor"] == 0
    assert "sin confirmar" in lectura.detalle


def _de_lima() -> list[str]:
    """Los códigos de los cortes de agua de Lima en curso a esa hora."""
    ctx = contexto(AHORA, estado={})
    ext_sunass.cortes_de_agua(ctx)
    return sorted(k for k, c in ctx.capas["sunass"][0].items() if c["dep"] == "15" and c["servicio"] == "agua potable")


def _tabla(ubigeos: dict[str, str]) -> str:
    """La tabla archivada, con esos cortes en esos distritos y sin los demás de Lima."""
    titulos, *filas = FICHAS.splitlines()
    columnas = titulos.split(",")
    otras = [f for f in filas if f.split(",")[columnas.index("codigo")] not in _de_lima()]
    nuevas = [",".join({"codigo": k, "ubigeo": u}.get(c, "") for c in columnas) for k, u in ubigeos.items()]
    return "\n".join([titulos, *otras, *nuevas])


def test_los_cortes_del_callao_salen_de_lima_y_no_se_cuentan_dos_veces():
    lima = _de_lima()
    assert len(lima) == 13
    ids = con(ext_sunass.cortes_de_agua, {**AGUA, "cortes-agua.csv": _tabla({k: "070106" if n < 2 else "150101" for n, k in enumerate(lima)})})[0]
    assert [ids[f"agua-cortes:{c}"]["valor"] for c in ("07", "15", "PE")] == [2, 11, 23]


@pytest.mark.parametrize("zonal, sin_distrito, dice", [
    ("Callao", False, 0), ("Callao", True, None), ("Equipo De Distribución Primaria", True, None), ("ATE", True, 0)])
def test_el_callao_solo_dice_cero_si_ningun_corte_de_lima_puede_ser_suyo(zonal, sin_distrito, dice):
    """Los 13 cortes de agua de Lima, con uno puesto en esa zonal de SEDAPAL y, según el caso, sin su distrito."""
    ctx, lima = contexto(AHORA, estado={}), _de_lima()
    ext_sunass.cortes_de_agua(ctx)
    en_curso, hasta, _ = ctx.capas["sunass"]
    en_curso[lima[0]] = {**en_curso[lima[0]], "empresa": f"SEDAPAL, {zonal}"}
    ctx.capas["sunass-fichas"] = {k: {"ubigeo": "150101"} for k in lima if not (sin_distrito and k == lima[0])}, []
    cortes, dudosos = ext_sunass._del_callao(ctx, en_curso)
    callao = ext_sunass._callao(list(cortes.values()), dudosos, hasta, None)
    assert (callao["valor"], callao["estado"]) == (dice, "sin_dato" if dice is None else "vigente")
    assert dice is not None or "de 1 de esos cortes" in callao["motivo"]


def test_un_corte_termina_a_la_hora_prevista_mas_tardia():
    """El 079440 de Tumbes va del 21 a las 18:00 al 28 a las 18:00."""
    assert con(ext_sunass.cortes_de_agua, AGUA, "2026-12-28T22:59:59Z")[0]["agua-cortes:24"]["valor"] == 2
    assert con(ext_sunass.cortes_de_agua, AGUA, "2026-12-28T23:00:00Z")[0]["agua-cortes:24"]["valor"] == 0


def test_el_mes_entero_se_pide_una_vez_al_dia_y_los_viejos_abiertos_se_conservan():
    estado: dict = {}
    con(ext_sunass.cortes_de_agua, AGUA, estado=estado)
    ids, _, pedidos = con(ext_sunass.cortes_de_agua, {"sunass-cortos.html": CORTOS, "cortes-agua.csv": FICHAS}, "2026-12-25T14:59:59Z", estado)
    assert pedidos == ["sunass-cortos.html", "cortes-agua.csv"]
    assert ids["agua-cortes:24"]["valor"] == 2
    assert con(ext_sunass.cortes_de_agua, AGUA, "2026-12-25T15:00:00Z", estado)[2][0] == "sunass-largos.html"


def test_un_corte_reciente_que_se_anula_deja_de_contar():
    estado: dict = {}
    con(ext_sunass.cortes_de_agua, AGUA, estado=estado)
    anulados = CORTOS.replace("COMPLETO", "ANULADO")
    ids = con(ext_sunass.cortes_de_agua, {**AGUA, "sunass-cortos.html": anulados}, "2026-12-24T16:00:00Z", estado)
    assert ids[0]["agua-cortes:13"]["valor"] == 0


def test_si_falla_el_mes_entero_se_sigue_con_lo_conocido_y_se_avisa():
    estado: dict = {}
    con(ext_sunass.cortes_de_agua, AGUA, estado=estado)
    caida = {**AGUA, "sunass-largos.html": FuenteCaida("no respondió a tiempo")}
    ids, lectura, _ = con(ext_sunass.cortes_de_agua, caida, "2026-12-25T16:00:00Z", estado)
    assert ids["agua-cortes:24"]["valor"] == 2 and "último mes" in lectura.avisos[0][1]
    with pytest.raises(FuenteCaida, match="no respondió a tiempo"):  # sin memoria faltarían los viejos
        con(ext_sunass.cortes_de_agua, caida)


def test_huaraz_y_chimbote_son_de_ancash():
    for oficina in ("HUARAZ", "CHIMBOTE"):
        ids = con(ext_sunass.cortes_de_agua, {**{k: p.replace("TUMBES", oficina) for k, p in AGUA.items()}, "cortes-agua.csv": FICHAS})[0]
        assert ids["agua-cortes:02"]["valor"] == 2


@pytest.mark.parametrize("cambia, porque", [
    (lambda p: p.replace("REGIÓN", "SEDE"), "cambió de columnas"),
    (lambda p: _cuantos(p, 1388), "dice tener 1388 cortes y llegaron 166"),
    (lambda p: p[:len(p) // 2], "ilegible"),
    (lambda p: p.replace("COMPLETO", "EN PROCESO"), "estado o servicio desconocido"),
    (lambda p: p.replace("LAMBAYEQUE", "NORTE"), "departamento desconocido"),
    (lambda p: re.sub(r"(\d\d)/12/26 (\d\d:\d\d)\b(?!:)", r"2026-12-\1 \2", p), "no se lee"),
    (lambda p: _cuantos(re.sub(r"<tr\b.*?</tr>", lambda m: "" if "<td" in m[0] else m[0], p, flags=re.S), 0), "0 cortes")])
def test_un_registro_que_cambio_no_da_cifras(cambia, porque):
    with pytest.raises(FuenteCaida, match=porque):
        con(ext_sunass.cortes_de_agua, {**AGUA, "sunass-cortos.html": cambia(CORTOS)})


@pytest.mark.parametrize("ahora, estado", [("2026-12-25T19:00:00Z", "vigente"), ("2026-12-26T00:00:00Z", "atrasado")])
def test_un_registro_donde_nadie_anota_se_ve_atrasado(ahora, estado):
    """El último corte se anotó el 24 a las 14:32 de Lima."""
    assert con(ext_sunass.cortes_de_agua, AGUA, ahora)[0]["agua-cortes:PE"]["estado"] == estado


# --- El motivo que lee una persona ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("tecnico, claro", [
    ("ReadTimeout: The read operation timed out", "no respondió a tiempo"),
    ("ConnectError: [Errno 111] Connection refused", "no se pudo conectar con su servidor"),
    ("RemoteProtocolError: Server disconnected", "se cortó la conexión con su servidor"), ("HTTP 403", "no respondió (HTTP 403)")])
def test_el_motivo_de_una_caida_se_dice_en_claro(tecnico, claro):
    assert en_claro(tecnico) == claro


# --- Un servidor que gotea -----------------------------------------------------------------------------------------------

class _Gotea(BaseHTTPRequestHandler):
    """Manda un byte cada décima: ninguna espera suelta es larga y la respuesta entera tarda 3 s."""

    def do_POST(self):  # noqa: N802
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        with contextlib.suppress(OSError):
            for _ in range(30 if self.path.startswith("/lento") else 1):
                self.wfile.write(b"x")
                self.wfile.flush()
                time.sleep(0.1)

    def log_message(self, *_):
        pass


@pytest.fixture
def servidor():
    s = ThreadingHTTPServer(("127.0.0.1", 0), _Gotea)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}"
    s.shutdown()


@pytest.mark.parametrize("cliente, mas", [({"max_seconds": 0.4}, {}), ({"budget_s": 0.4}, {}), ({"max_seconds": 60}, {"segundos": 0.4})])
def test_un_envio_respeta_el_plazo_del_pedido_el_de_la_corrida_y_el_propio(servidor, cliente, mas):
    f = Fetcher(timeout=30, retries=0, robots=False, **cliente)
    antes = time.monotonic()
    with pytest.raises(httpx.ReadTimeout, match="no terminó de llegar"):
        enviar(f, f"{servidor}/lento", data={"a": "1"}, **mas)
    assert time.monotonic() - antes < 1.5


def test_un_envio_que_llega_y_uno_sin_tiempo(servidor):
    assert enviar(Fetcher(retries=0, robots=False), f"{servidor}/ya", data={"a": "1"}).content == b"x"
    f = Fetcher(retries=0, robots=False, budget_s=60)
    f.deadline = time.monotonic() - 1
    with pytest.raises(FuenteCaida, match="se agotó el tiempo"):
        enviar(f, f"{servidor}/ya", data={"a": "1"})


@pytest.mark.parametrize("dialogo", [ext_sunass.DIALOGOS["sunass-cortos.html"], lambda f, _: ext_cdc.Sesion(f)])
def test_ningun_dialogo_se_salta_los_plazos(servidor, monkeypatch, dialogo):
    monkeypatch.setattr(ext_sunass, "BUSCAR", f"{servidor}/lento")
    monkeypatch.setattr(ext_cdc, "PAGINA", f"{servidor}/lento/")
    f = Fetcher(retries=0, robots=False, max_seconds=0.4)
    f.get = lambda *_, **__: None  # la página previa tiene sus propias pruebas
    with pytest.raises(httpx.ReadTimeout, match="no terminó de llegar"):
        dialogo(f, "")
