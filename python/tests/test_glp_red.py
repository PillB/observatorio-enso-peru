"""Cómo se pide la lista de GLP: contra un servidor de verdad en esta máquina, con cada respuesta que puede dar OSINERGMIN.

Ninguna prueba sale a internet. Lo que se mira es qué pidió el programa y cuántas veces: es lo que ve el servidor de la fuente.
"""

from __future__ import annotations

import argparse
import gzip
import json
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

import glp_muestra as m
from enso.tablero import glp, glp_red as red
from enso.tablero.glp_cuenta import ArchivoRaro

LISTA, PAGINA = "/SCOP/GLP-Registro-precios-PIC-PE-V.csv", "/documentos"
GRANDE = m.lista(desde=m.HOY - timedelta(50))
#: Lo que se pide del final en estas pruebas: 45 días de los 50 de la lista inventada.
FINAL = int(len(GRANDE) * .92)


class Servidor(ThreadingHTTPServer):
    """``modo``: qué sabe hacer. Anota cada pedido y cuántos bytes mandó."""

    daemon_threads = True

    def __init__(self, contenido: bytes = GRANDE, **modo):
        super().__init__(("127.0.0.1", 0), Pedido)
        self.contenido, self.modo, self.pedidos, self.mandados = contenido, modo, [], 0
        self.base = f"http://127.0.0.1:{self.server_port}"

    def __enter__(self):
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": .01}, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.shutdown()
        self.server_close()


class Pedido(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def _manda(self, estado: int, cuerpo: bytes = b"", largo: int | None = None, **cabeceras: str) -> None:
        self.send_response(estado)
        for k, v in cabeceras.items():
            self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(cuerpo) if largo is None else largo))
        self.end_headers()
        try:
            self.wfile.write(cuerpo)
        except (BrokenPipeError, ConnectionResetError):
            pass
        self.server.mandados += len(cuerpo)
        if largo is not None:
            self.close_connection = True

    def do_GET(self):  # noqa: N802
        s = self.server
        s.pedidos.append((self.path, self.headers.get("Range"), dict(self.headers)))
        if self.path == PAGINA:
            return self._manda(200, s.modo.get("pagina", b""), Content_Type="text/html")
        return self._la_lista(s.modo)

    def _la_lista(self, modo: dict) -> None:
        if self.path in modo.get("no_estan", ()):
            return self._manda(404)
        if "estado" in modo:
            return self._manda(modo["estado"], b"<html>Su IP 203.0.113.9 fue bloqueada</html>", **modo.get("cabeceras", {}))
        if modo.get("etag") and self.headers.get("If-None-Match") == modo["etag"]:
            return self._manda(304, ETag=modo["etag"])
        marca = {"ETag": modo["etag"]} if modo.get("etag") else {}
        if modo.get("rangos") and self.headers.get("Range"):
            return self._una_parte(marca)
        return self._entera(modo, marca)

    def _entera(self, modo: dict, marca: dict) -> None:
        if modo.get("comprime") and "gzip" in self.headers.get("Accept-Encoding", ""):
            return self._manda(200, gzip.compress(self.server.contenido, 1), Content_Encoding="gzip", **marca)
        if modo.get("calla_el_largo"):
            return self._sin_largo()
        corta = modo.get("corta")
        return self._manda(200, self.server.contenido[:corta], len(self.server.contenido) if corta else None, **marca)

    def _sin_largo(self) -> None:
        self.send_response(200)
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(self.server.contenido)
        except (BrokenPipeError, ConnectionResetError):
            pass
        self.close_connection = True

    def _una_parte(self, marca: dict) -> None:
        todo = self.server.contenido
        desde, hasta = (int(x) for x in self.headers["Range"].removeprefix("bytes=").split("-"))
        hasta = min(hasta, len(todo) - 1)
        self._manda(206, todo[desde:hasta + 1], Content_Range=f"bytes {desde}-{hasta}/{len(todo) + self.server.modo.get('crece', 0) * (len(self.server.pedidos) - 1)}", **marca)


@pytest.fixture
def pide(monkeypatch):
    """Pide la lista a un servidor de prueba. Devuelve (la lectura, las pausas que hizo)."""
    monkeypatch.setattr(red, "FINAL", FINAL)
    monkeypatch.setattr(red, "VECES", 1)

    def _pide(s: Servidor, marca: dict | None = None, quieta: bool = False, **mas):
        pausas: list[float] = []
        con = httpx.Client(headers={"User-Agent": red.UA}, timeout=5)
        lectura = red.descarga(marca, quieta, con=con, archivo=s.base + LISTA, pagina=s.base + PAGINA, espera=pausas.append, **mas)
        return lectura, pausas
    return _pide


def _rangos(s: Servidor) -> list:
    return [(ruta, rango) for ruta, rango, _ in s.pedidos]


PRIMERO = f"bytes=0-{red.PRIMERO - 1}"


def test_si_da_el_archivo_entero_se_lee_esa_misma_respuesta(pide):
    """El caso más probable. Un solo pedido: pedir de nuevo sería bajar dos veces 1,2 GB."""
    with Servidor() as s:
        r, pausas = pide(s)
        assert (_rangos(s), s.mandados, pausas) == ([(LISTA, PRIMERO)], len(GRANDE), [])
    assert (r.como, r.bytes, len(r.lector.registros)) == ("entero", len(GRANDE), 718)


def test_si_da_partes_se_pide_solo_el_final(pide):
    with Servidor(rangos=True) as s:
        r, pausas = pide(s)
        assert _rangos(s) == [(LISTA, PRIMERO), (LISTA, f"bytes={len(GRANDE) - FINAL}-{len(GRANDE) - 1}")]
        assert (s.mandados, pausas) == (red.PRIMERO + FINAL, [red.PAUSA])
    assert r.como == "final" and len(r.lector.registros) == 718
    assert max(r.lector.por_dia) == m.HOY.toordinal()


@pytest.mark.parametrize("por_que, modo, contenido", [
    ("cambió entre un pedido y el otro", {"crece": 7}, GRANDE),
    ("no va ordenado por día", {}, m.lista(desde=m.HOY - timedelta(50), mas=[m.fila(m.TACNA, 1, m.HOY - timedelta(40))])),
])
def test_si_el_final_no_sirve_se_lee_entero_una_vez(por_que, modo, contenido, pide):
    with Servidor(contenido, rangos=True, **modo) as s:
        r, _ = pide(s)
        assert [x for _, x in _rangos(s)][0] == PRIMERO and [x for _, x in _rangos(s)][2:] == [None]
    assert r.como == "entero" and len(r.lector.registros) == 718


def test_una_lista_corta_no_se_parte(pide, monkeypatch):
    """Enero: 100 MB se piden enteros."""
    monkeypatch.setattr(red, "FINAL", len(GRANDE))
    with Servidor(rangos=True) as s:
        assert pide(s)[0].como == "entero"
        assert _rangos(s) == [(LISTA, PRIMERO), (LISTA, None)]


@pytest.fixture
def por_dia(monkeypatch):
    """En la lista inventada un día pesa menos: el final de siete días son nueve de estos."""
    pesa = len(GRANDE) // 50
    monkeypatch.setattr(red, "POR_DIA", pesa)
    return pesa


def test_con_memoria_se_pide_un_final_mas_corto(pide, por_dia):
    with Servidor(rangos=True) as s:
        r, pausas = pide(s, medida=red.Medida(dias=7))
        assert _rangos(s) == [(LISTA, PRIMERO), (LISTA, f"bytes={len(GRANDE) - 9 * por_dia}-{len(GRANDE) - 1}")]
        assert (s.mandados, pausas) == (red.PRIMERO + 9 * por_dia, [red.PAUSA])
    assert r.como == "final" and 7 <= max(r.lector.por_dia) - min(r.lector.por_dia) <= 9


def test_si_el_final_corto_no_alcanza_los_dias_se_pide_el_de_siempre(pide, por_dia, monkeypatch):
    monkeypatch.setattr(red, "POR_DIA", por_dia // 2)
    with Servidor(rangos=True) as s:
        r, _ = pide(s, medida=red.Medida(dias=7))
        assert [x for _, x in _rangos(s)][2:] == [f"bytes={len(GRANDE) - FINAL}-{len(GRANDE) - 1}"]
    assert r.como == "final" and len(r.lector.registros) == 718


def test_lo_que_pesa_mas_de_lo_que_se_puede_bajar_se_corta_antes(pide):
    """Si OSINERGMIN no da partes, dice cuánto pesa la lista entera: se corta ahí, sin recibirla y sin pedirla otra vez."""
    with Servidor() as s, pytest.raises(red.MuyPesada) as e:
        pide(s, medida=red.Medida(tope=len(GRANDE) - 1))
    assert len(s.pedidos) == 1 and str(len(GRANDE)) in str(e.value)
    with Servidor() as s:
        assert pide(s, medida=red.Medida(tope=len(GRANDE)))[0].como == "entero"


def test_el_limite_suma_todos_los_pedidos_de_la_noche(pide):
    """El final no sirvió: lo que ya se bajó cuenta, y la lista entera ya no cabe."""
    with Servidor(rangos=True, crece=7) as s, pytest.raises(red.MuyPesada):
        pide(s, medida=red.Medida(tope=len(GRANDE) + red.PRIMERO - 1))


def test_si_no_dice_cuanto_pesa_se_corta_al_llegar_al_limite(pide):
    with Servidor(calla_el_largo=True) as s:
        with pytest.raises(red.SinTiempo) as e:
            pide(s, medida=red.Medida(tope=len(GRANDE) // 2))
    assert e.value.tope
    with Servidor(calla_el_largo=True) as s:
        assert pide(s, medida=red.Medida(tope=len(GRANDE)))[0].lector.filas > 0


def test_el_limite_mide_lo_que_pasa_por_la_conexion(pide):
    """Comprimida pesa la quinta parte, y eso es lo que baja la casa."""
    with Servidor(comprime=True) as s:
        r, _ = pide(s, medida=red.Medida(tope=len(GRANDE) // 5))
    assert r.bytes == len(GRANDE)


def test_github_no_tiene_limite_de_peso_y_pide_sus_43_dias():
    assert red.Medida() == (red.PLAZO, float("inf"), 43) and red.Medida().finales() == [(200_000_000, 43)]


def test_una_noche_cualquiera_el_peru_pide_54_megas():
    """Siete días y dos de más, a 6 MB. Si perdió tantas noches que ya no es más corto, el de siempre."""
    assert red.Medida(dias=7).finales() == [(54_000_000, 7), (200_000_000, 43)] and len(red.Medida(dias=40).finales()) == 1


def test_se_acepta_comprimida(pide):
    with Servidor(comprime=True) as s:
        r, _ = pide(s)
        assert s.mandados < len(GRANDE) / 5 and len(s.pedidos) == 1
    assert len(r.lector.registros) == 718


def test_si_no_cambio_no_se_baja_nada(pide):
    with Servidor(etag='"abc"') as s:
        primera, _ = pide(s)
        assert primera.marca == {"archivo": s.base + LISTA, "etag": '"abc"', "modificado": None}
        antes = s.mandados
        r, _ = pide(s, primera.marca)
        assert (r.como, r.lector, r.marca, s.mandados - antes) == ("igual", None, primera.marca, 0)


@pytest.mark.parametrize("estado, motivo, pedidos", [(401, "negado", 1), (403, "negado", 1), (429, "negado", 1), (500, "red", 1), (503, "red", 1), (404, "mudado", 2)])
def test_una_negativa_se_respeta_y_no_se_insiste(estado, motivo, pedidos, pide):
    """Un solo pedido, sin probar otro nombre ni otra dirección. Y el mensaje no copia la página, que trae la IP de quien pidió."""
    with Servidor(estado=estado) as s:
        with pytest.raises(red.NoLlego) as e:
            pide(s)
        assert len(s.pedidos) == pedidos
        assert {c["User-Agent"] for *_, c in s.pedidos} == {red.UA}
    assert e.value.motivo == motivo and f"HTTP {estado}" in str(e.value) and "203.0" not in str(e.value)


def test_el_pedido_no_llega_a_la_red_del_equipo():
    with Servidor() as s, red.cliente() as c:
        with pytest.raises(httpx.ConnectError):
            c.get(s.base + LISTA)
        assert s.pedidos == []


def test_el_pedido_no_dice_quien_lo_hace(monkeypatch):
    monkeypatch.setattr(red, "only_public", lambda c: c)  # el servidor de la prueba está en este equipo
    with Servidor() as s, red.cliente() as c, c.stream("GET", s.base + LISTA):
        _, _, cabeceras = s.pedidos[0]
    assert cabeceras["User-Agent"] == red.UA == "proyecto-datos-abiertos/1.0 (programa automatico)"
    assert set(cabeceras) == {"Host", "Accept", "Accept-Encoding", "Connection", "User-Agent"}


def test_una_marca_de_otro_servidor_no_se_pide(pide):
    """La marca viene de una rama del repositorio: si alguien la cambia, no manda a pedir a otro lado."""
    with Servidor() as s:
        with pytest.raises(red.NoLlego) as e:
            pide(s, {"archivo": s.base.replace("127.0.0.1", "localhost") + LISTA})
        assert (e.value.motivo, s.pedidos) == ("mudado", [])


def test_el_cliente_de_verdad_no_sigue_desvios():
    with red.cliente() as c:
        assert c.follow_redirects is False


def test_no_sigue_un_desvio_a_otro_servidor(pide):
    with Servidor(estado=302, cabeceras={"Location": "https://ejemplo.invalid/lista.csv"}, pagina=b"") as s:
        with pytest.raises(red.NoLlego) as e:
            pide(s)
        assert [r for r, _ in _rangos(s)] == [LISTA, PAGINA]
    assert e.value.motivo == "mudado"


def _enlaces(*rutas: str) -> bytes:
    return "".join(f'<li><a class="x" href="{r}">GLP</a></li>' for r in rutas).encode()


NUEVA = "/SCOP/GLP-Registro-precios-PIC-PE-V-2027.csv"


@pytest.mark.parametrize("quieta, no_estan, camino", [(False, [LISTA], [LISTA, PAGINA, NUEVA]), (True, [], [PAGINA, NUEVA])])
def test_si_la_lista_cambia_de_nombre_se_busca_en_la_pagina(quieta, no_estan, camino, pide):
    """El 1 de enero la de siempre puede desaparecer, o quedarse quieta en diciembre mientras la nueva crece con otro nombre."""
    with Servidor(no_estan=no_estan, pagina=_enlaces(LISTA, NUEVA, "https://ejemplo.invalid/GLP-Registro-precios.csv", "/GLP-Planta-precios.csv")) as s:
        r, pausas = pide(s, quieta=quieta)
        assert ([x for x, _ in _rangos(s)], r.marca["archivo"]) == (camino, s.base + NUEVA)
        assert pausas == [red.PAUSA] * (len(camino) - 1)


@pytest.mark.parametrize("enlaces", [[], [LISTA], [LISTA, NUEVA, NUEVA.replace("2027", "2028")]])
def test_sin_un_solo_enlace_nuevo_no_se_adivina(enlaces, pide):
    with Servidor(no_estan=[LISTA], pagina=_enlaces(*enlaces)) as s:
        with pytest.raises(red.NoLlego) as e:
            pide(s)
        assert len(s.pedidos) == 2 and e.value.motivo == "mudado"


def test_no_se_pide_una_direccion_guardada_de_otro_servidor(pide):
    with Servidor() as s:
        with pytest.raises(red.NoLlego):
            pide(s, {"archivo": "https://ejemplo.invalid/x.csv"})
        assert not s.pedidos


def test_si_la_conexion_se_corta_no_vale_lo_leido(pide):
    """Un archivo cortado en un salto de línea parece entero: lo delata el largo que anunció el servidor."""
    corte = GRANDE.rindex(b"\n", 0, len(GRANDE) // 2) + 1
    with Servidor(corta=corte) as s:
        with pytest.raises(red.NoLlego) as e:
            pide(s)
        assert len(s.pedidos) == 1
    assert e.value.motivo == "red"


@pytest.mark.parametrize("cuerpo", [b"", b"\xef\xbb\xbf", b"\xef\xbb\xbf\r\n\r\n"])
def test_un_200_sin_contenido_es_una_lectura_que_no_llego(cuerpo, pide):
    """El 1 de enero de 2027 la computadora del propietario recibió una lista vacía y sin error."""
    with Servidor(cuerpo) as s:
        with pytest.raises(red.NoLlego) as e:
            pide(s)
        assert len(s.pedidos) == 1  # no insiste: se pide otra vez a la noche siguiente
    assert e.value.motivo == "red"
    assert "sin contenido: HTTP 200" in str(e.value) and f"largo {len(cuerpo)}" in str(e.value)


def test_con_un_200_sin_contenido_queda_lo_ultimo_bueno_y_la_noche_siguiente_se_vuelve_a_pedir(pide, tmp_path):
    """De punta a punta: ni un cero, ni una provincia que se borra, ni las cuentas guardadas pisadas."""
    doc, salida = tmp_path / "senal.json", tmp_path / "sitio.json"
    buena = m.lista(callan=m.calla(m.TACNA, .6, m.HOY - timedelta(3), m.HOY))

    def corre(contenido: bytes, noche: int) -> tuple[int, dict]:
        a = argparse.Namespace(doc=doc, salida=salida, archivo=[], forzar=False)
        with Servidor(contenido) as s:
            sale = glp.leer(a, m.ahora(m.HOY + timedelta(noche)), lambda marca, quieta: pide(s, None, quieta)[0])
        glp.sitio(a)
        return sale, json.loads(salida.read_text(encoding="utf-8"))

    sale, antes = corre(buena, 0)
    assert (sale, antes["estado"], m.ubigeos(antes)) == (0, "bien", ["2301"])
    sale, vacia = corre(b"", 1)
    assert sale == 1 and vacia.pop("intento") == {"en": glp.iso(m.ahora(m.HOY + timedelta(1))), "como": "nada", "motivo": "red"}
    assert vacia.pop("lecturas")["github"]["cuenta"] == antes["lecturas"]["github"]["cuenta"]
    assert vacia == {k: v for k, v in antes.items() if k not in ("intento", "lecturas")}
    sale, despues = corre(m.lista(hasta=m.HOY + timedelta(2)), 2)
    assert (sale, despues["estado"], despues["intento"]["motivo"]) == (0, "bien", None)
    assert despues["datosHasta"] > antes["datosHasta"]


ANO_NUEVO = date(2027, 1, 1)


@pytest.fixture
def noche(pide, tmp_path):
    """Una noche entera del lector contra un servidor que entrega ``contenido``. El documento sigue de una noche a la otra."""
    doc = tmp_path / "senal.json"

    def una(dia: date, contenido: bytes) -> dict:
        with Servidor(contenido) as s:
            glp.leer(argparse.Namespace(doc=doc, archivo=[], forzar=False), m.ahora(dia), lambda marca, quieta: pide(s, None, quieta)[0])
        return json.loads(doc.read_text(encoding="utf-8"))

    return una


def _vacia_no_cambia_nada(doc: dict, semilla: dict) -> None:
    assert (doc["dias"], doc["provincias"], doc["datosHasta"]) == (semilla["dias"], semilla["provincias"], "2026-12-29")


def _corta_no_juzga(doc: dict, semilla: dict) -> None:
    desde = doc["dias"][0]["dia"]
    assert (doc["estado"], doc["provincias"], doc["desde"]) == ("sin_historia", [], "2027-01-29")
    assert [x for x in doc["dias"] if x in semilla["dias"]] == [x for x in semilla["dias"] if x["dia"] >= desde]
    assert {x["juzgadas"] for x in doc["dias"] if x["dia"] > "2026-12-29"} == {None}  # sin juzgar, no 0


def test_el_ano_nuevo_con_la_lista_vacia_y_despues_corta_nunca_da_un_cero(noche):
    """Lo que pasó en enero de 2027: la dirección de siempre queda vacía y luego empieza de nuevo, con pocos días."""
    semilla = glp.inicial()
    for d in range(2):
        _vacia_no_cambia_nada(noche(ANO_NUEVO + timedelta(d), b""), semilla)
    for d in range(2, 8):
        hoy = ANO_NUEVO + timedelta(d)
        _corta_no_juzga(noche(hoy, m.lista(desde=ANO_NUEVO, hasta=hoy)), semilla)


@pytest.mark.parametrize("estado", [204, 416])
def test_otras_maneras_de_contestar_que_no_hay_nada(estado, pide):
    """A un pedido de una parte de un archivo vacío, un servidor puede contestar 416."""
    with Servidor(estado=estado) as s, pytest.raises(red.NoLlego) as e:
        pide(s)
    assert (e.value.motivo, len(s.pedidos)) == ("red", 1)


def test_pasado_el_plazo_se_suelta(pide):
    reloj = iter(range(0, 10 ** 6, 10))
    with Servidor() as s, pytest.raises(red.NoLlego) as e:
        pide(s, reloj=lambda: next(reloj), medida=red.Medida(plazo=30))
    assert e.value.motivo == "red" and "plazo" in str(e.value)


def test_sin_servidor_es_una_falla_de_red(pide):
    with Servidor() as s:
        pass
    with pytest.raises(red.NoLlego) as e:
        pide(s)
    assert e.value.motivo == "red"


def test_una_respuesta_que_no_es_la_lista(pide):
    with Servidor(b"<!doctype html>\n<p>Mantenimiento</p>\n") as s, pytest.raises(ArchivoRaro) as e:
        pide(s)
    assert e.value.motivo == "formato"
