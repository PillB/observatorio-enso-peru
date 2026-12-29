"""Dengue del tablero. La verdad es la sala del CDC leída a mano el 24 de diciembre de 2026 (corte del 19, SE 50)."""

from __future__ import annotations

import copy
import contextlib
import gzip
import json
from datetime import date
from pathlib import Path

import httpx
import pytest

from enso.tablero import ext_cdc, ext_salud
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso
from enso.tablero.ext_salud import cambio, casos_semana, dengue, fechas_se, previa, se_de

FIXTURES = Path(__file__).resolve().parent / "fixtures/tablero/externo"
PAGINA = gzip.decompress((FIXTURES / "dengue-pagina.html.gz").read_bytes())
SALA = json.loads(gzip.decompress((FIXTURES / "dengue.json.gz").read_bytes()))
AHORA = "2026-12-24T19:00:00Z"


def lee(sala=SALA, pagina=PAGINA, ahora=AHORA, estado=None):
    pedidos = []

    def pedir(clave, url):
        if clave == "cdc-diaria-dengue":  # aquí se prueba la semanal; la diaria, en test_tablero_externo_salas
            raise FuenteCaida("no respondió")
        pedidos.append(clave)
        return pagina if clave == "dengue-pagina.html" else json.dumps(sala).encode()
    lectura = dengue(Contexto(desde_iso(ahora), pedir, {} if estado is None else estado))
    return {i["id"]: i for i in lectura.indicadores}, lectura, pedidos


def valores(ids: dict, codigo: str) -> list:
    return [ids[f"{f}:{codigo}"]["valor"] for f in ("dengue-casos", "dengue-muertes", "dengue-se", "dengue-cambio")]


# --- 1.2.1 ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("anio, semana, inicio, fin", [
    (2026, 49, date(2026, 12, 6), date(2026, 12, 12)), (2026, 52, date(2026, 12, 27), date(2027, 1, 2)),
    (2027, 1, date(2027, 1, 3), date(2027, 1, 9)), (2025, 53, date(2025, 12, 28), date(2026, 1, 3))])
def test_semana_epidemiologica_de_ida_y_vuelta(anio, semana, inicio, fin):
    assert fechas_se(anio, semana) == (inicio, fin)
    assert se_de(inicio) == se_de(fin) == (anio, semana)


def test_un_anio_de_52_semanas_no_tiene_la_53():
    with pytest.raises(ValueError):
        fechas_se(2026, 53)
    assert previa(2027, 1) == (2026, 52)
    assert previa(2026, 1) == (2025, 53)


# --- 1.2.3 ---------------------------------------------------------------------------------------------------------------

def test_cifras_copiadas_a_mano_de_la_sala():
    ids, lectura, _ = lee()
    assert valores(ids, "20") == [29256, 37, 3021, 2]        # Piura
    assert valores(ids, "14") == [33439, 117, 2741, -14]     # Lambayeque: 3193 → 2741
    assert valores(ids, "15") == [29768, 32, 5836, 32]       # Lima: 4416 → 5836
    assert valores(ids, "PE") == [194106, 358, 20849, 8]
    # 29 256 casos entre 2 194 928 habitantes son 1332,89 por 100 mil, lo que dice la sala.
    assert ids["dengue-casos:20"]["denominador"] == 2194928
    assert ids["dengue-incidencia:PE"]["valor"] == 560.29
    assert lectura.censo == (25, 25)


def test_columnas_corridas_no_se_publican():
    """La población de Lima en la fila de Piura: cada incidencia sería de otro departamento."""
    sala = copy.deepcopy(SALA)
    pob = sala["tabla"]["pob"]
    pob[2], pob[3] = pob[3], pob[2]
    with pytest.raises(FuenteCaida, match="no sale de sus casos"):
        lee(sala)


def test_una_columna_mas_corta_no_se_publica():
    sala = copy.deepcopy(SALA)
    sala["tabla"]["q_def"].pop()
    with pytest.raises(FuenteCaida, match="distinto largo"):
        lee(sala)


def test_de_uno_a_cuatro_personas_no_se_da_el_numero():
    ids, _, _ = lee()
    tacna, moquegua = ids["dengue-casos:23"], ids["dengue-casos:18"]
    assert (tacna["valor"], tacna["denominador"], tacna["estado"]) == (None, None, "sin_dato")
    assert "Menos de 5" in tacna["motivo"]
    assert (moquegua["valor"], moquegua["estado"]) == (0, "vigente")
    # Tumbes tiene 3 muertes: tampoco.
    assert ids["dengue-muertes:24"]["valor"] is None


def test_un_departamento_sin_fila_es_un_hueco_y_no_cero():
    sala = copy.deepcopy(SALA)
    for columna in sala["tabla"].values():
        del columna[3]
    del sala["series"]["PIURA"]
    ids, lectura, _ = lee(sala)
    assert "dengue-casos:20" not in ids
    assert ids["dengue-se:20"]["estado"] == ids["dengue-cambio:20"]["estado"] == "sin_dato"
    assert lectura.censo == (25, 24)


# --- 1.2.4 ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("antes, ahora, pct", [(120, 162, 35), (20, 20, 0), (19, 40, None), (40, 19, None),
                                               (None, 40, None), (40, None, None), (-3, 40, None)])
def test_cambio_semanal(antes, ahora, pct):
    valor, motivo = cambio(antes, ahora)
    assert valor == pct
    assert (motivo is None) == (pct is not None)


def test_el_cambio_no_usa_la_ultima_semana_que_esta_incompleta():
    """La SE 50 iba en 15 540 casos frente a 20 849 de la 49: publicarla diría que el dengue baja 25 %."""
    ids, _, _ = lee()
    assert ids["dengue-cambio:PE"]["valor"] == 8
    assert "SE 49" in ids["dengue-cambio:PE"]["nombre"]
    assert "06/12 al 12/12" in ids["dengue-se:PE"]["nombre"]


def test_la_primera_semana_del_anio_se_compara_con_la_ultima_del_anterior():
    anios = {"2026": [[51, 1000], [52, 1120]], "2027": [[1, 162], [2, None]]}
    assert casos_semana(anios, 2026, 52) == 120
    assert casos_semana(anios, 2027, 1) == 162
    assert casos_semana(anios, 2027, 2) is None
    assert casos_semana(anios, 2026, 51) is None


# --- Atraso y memoria ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("ahora, estado", [("2027-01-02T04:59:59Z", "vigente"), ("2027-01-02T05:00:00Z", "atrasado")])
def test_a_los_trece_dias_del_corte_ya_falta_una_edicion(ahora, estado):
    ids, _, _ = lee(ahora=ahora)
    assert ids["dengue-casos:PE"]["estado"] == estado
    assert ids["dengue-casos:PE"]["valor"] == 194106


def test_la_sala_se_consulta_solo_si_hay_corte_nuevo():
    estado: dict = {}
    assert lee(estado=estado)[2] == ["dengue-pagina.html", "dengue"]
    assert lee(estado=estado, ahora="2026-12-24T21:59:00Z")[2] == [], "a menos de 3 horas ni se mira"
    assert lee(estado=estado, ahora="2026-12-24T22:00:00Z")[2] == ["dengue-pagina.html"]
    nueva = PAGINA.replace(b"19-12-2026 (SE 50)", b"26-12-2026 (SE 51)")
    sala = {**SALA, "hasta": "Casos acumulados hasta la (SE 51)"}
    assert lee(sala, nueva, estado=estado, ahora="2026-12-31T12:00:00Z")[2] == ["dengue-pagina.html", "dengue"]


def _sin(*nombres: str) -> dict:
    return {**SALA, "series": {k: v for k, v in SALA["series"].items() if k not in nombres}}


def _con_pedidos(estado: dict, sala, pagina=PAGINA, ahora=AHORA):
    urls = []

    def pedir(clave, url):
        if clave == "cdc-diaria-dengue":
            raise FuenteCaida("no respondió")
        r = pagina if clave == "dengue-pagina.html" else sala
        urls.append(url.partition("#")[2])
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, bytes) else json.dumps(r).encode()
    lectura = dengue(Contexto(desde_iso(ahora), pedir, estado))
    return {i["id"]: i for i in lectura.indicadores}, lectura, urls


def test_un_departamento_que_no_llego_se_pide_solo_en_la_corrida_siguiente():
    estado: dict = {}
    ids, _, _ = _con_pedidos(estado, _sin("PIURA", "TUMBES"))
    assert ids["dengue-casos:20"]["valor"] and ids["dengue-se:20"]["estado"] == "sin_dato"
    ids, lectura, urls = _con_pedidos(estado, {**SALA, "series": {"PIURA": SALA["series"]["PIURA"]}})
    assert urls[1] == "PIURA,TUMBES" and ids["dengue-se:20"]["valor"] == lee()[0]["dengue-se:20"]["valor"]
    assert _con_pedidos(estado, FuenteCaida("no respondió"))[2][1] == "TUMBES"


def test_se_deja_de_insistir_tras_cinco_corridas():
    estado: dict = {}
    _con_pedidos(estado, _sin("PIURA"))
    pedidos = [len(_con_pedidos(estado, FuenteCaida("no respondió"))[2]) for _ in range(6)]
    assert pedidos == [2, 2, 2, 2, 2, 0], "agotados los intentos, se la mira cada 3 horas, como a una completa"


@pytest.mark.parametrize("pagina", [FuenteCaida("no respondió a tiempo"), PAGINA.replace(b"19-12-2026 (SE 50)", b"26-12-2026 (SE 51)")])
def test_si_la_edicion_nueva_no_llega_sigue_la_anterior_con_su_fecha(pagina):
    estado: dict = {}
    antes = _con_pedidos(estado, SALA)[0]
    ids, lectura, _ = _con_pedidos(estado, FuenteCaida("no respondió a tiempo"), pagina, "2026-12-24T23:00:00Z")
    assert ids == antes and "se sigue con la edición anterior" in lectura.avisos[0][1]
    ids, _, _ = _con_pedidos(estado, FuenteCaida("no respondió a tiempo"), pagina, "2027-01-02T12:00:00Z")
    assert ids["dengue-casos:PE"]["estado"] == "atrasado"


@pytest.mark.parametrize("texto, motivo", [
    (b"19-12-2026 (SE 49)", "es de la semana 50"), (b"26-12-2026 (SE 51)", "su tabla dice"), (b"sin fecha", "fecha de corte"),
    (b"31-02-2026 (SE 9)", "ilegible")])
def test_una_fecha_que_no_cuadra_no_se_publica(texto, motivo):
    with pytest.raises(FuenteCaida, match=motivo):
        lee(pagina=PAGINA.replace(b"19-12-2026 (SE 50)", texto))


# --- El diálogo con la aplicación ----------------------------------------------------------------------------------------

def _figura(nombre: str, valor: int) -> dict:
    return {ext_cdc.SERIE: {"x": {"opts": {"title": [{"subtext": f"DENGUE - {nombre}"}],
                                           "series": [{"name": "2026", "data": [{"value": [49, valor]}]}]}}}}


class Aplicacion:
    """Un servidor Shiny de mentira: guarda lo que le mandan y contesta lo que se le indicó."""

    deadline = max_seconds = None

    def __init__(self, respuestas):
        self.respuestas, self.enviado, self.client = list(respuestas), [], self

    def stream(self, _metodo, url, content="", **_):
        return contextlib.nullcontext(self.post(url, content))

    def post(self, url, content=""):
        if url.endswith("/xhr_send"):
            self.enviado.append(json.loads(content)[0])
            return Respuesta("")
        return Respuesta(self.respuestas.pop(0) if self.respuestas else "h")


class Respuesta:
    status_code, request = 200, None

    def __init__(self, text):
        self.text = text

    def iter_bytes(self):
        yield self.text.encode()


def _msg(valores_: dict) -> str:
    return "a" + json.dumps(["0|m|" + json.dumps({"values": valores_})])


def _sesion(respuestas):
    reloj = iter(range(10_000))
    app = Aplicacion(["o", *respuestas])
    return app, ext_cdc.Sesion(app, reloj=lambda: next(reloj))


def test_descansa_antes_de_cada_consulta_y_no_mas():
    reloj, siestas = iter(range(10_000)), []
    app = Aplicacion(["o", _msg(_figura("PIURA", 1)), _msg(_figura("LIMA", 2))])
    s = ext_cdc.Sesion(app, reloj=lambda: next(reloj), duerme=siestas.append)
    s.manda("init", {"ten-run:shiny.action": 0})
    s.departamento("PIURA")
    s.departamento("LIMA")
    assert siestas == [0.5, 0.5]


def test_la_figura_atrasada_de_otro_departamento_no_se_toma():
    _, s = _sesion(["h", _msg(_figura("PIURA", 1)), _msg(_figura("LIMA", 2))])
    assert s.departamento("LIMA") == {"titulo": "DENGUE - LIMA", "anios": {"2026": [[49, 2]]}}


@pytest.mark.parametrize("respuestas", [['c[3000,"Go away!"]'], ["a" + json.dumps(['0|c|{"code":4503}'])], []])
def test_una_sesion_cerrada_o_muda_es_una_fuente_caida(respuestas):
    _, s = _sesion(respuestas)
    with pytest.raises(FuenteCaida):
        s.departamento("LIMA")


def test_la_sesion_completa_arma_lo_que_lee_el_lector():
    tabla = {"x": {"tag": {"attribs": {"data": {"geo": ["PIURA¹²"]},
                                       "columns": [{"id": "q_cne", "name": "Casos acumulados hasta la (SE 50)"}]}}}}
    app = Aplicacion(["o", _msg({ext_cdc.TABLA: tabla, **_figura("PERÚ", 9)}), _msg(_figura("PIURA", 3))])

    class Fetcher:
        client, deadline, max_seconds = app, None, None

        def get(self, urls, archive):
            return Respuesta(PAGINA.decode())
    d = json.loads(ext_cdc.lee(Fetcher()))
    assert d["hasta"].endswith("(SE 50)")
    assert {k: v["anios"]["2026"] for k, v in d["series"].items()} == {"NACIONAL": [[49, 9]], "PIURA": [[49, 3]]}
    inicio = json.loads(app.enviado[1].partition("|m|")[2])
    assert (inicio["method"], inicio["data"]["ten-fyear"]) == ("init", "2026")


def test_lo_que_no_llega_no_pierde_lo_que_si_llego():
    class Lenta:
        """Contesta PIURA; con los demás se cuelga, como la aplicación real el 24 de diciembre por la tarde."""
        pedidos: list = []

        def __init__(self, _cliente):
            self.pedidos.clear()

        def manda(self, *_):
            pass

        def espera(self, *_):
            data = {"geo": ["PIURA", "LIMA", "ICA", "TACNA"]}
            tabla = {"x": {"tag": {"attribs": {"data": data, "columns": [{"id": "q_cne", "name": "(SE 50)"}]}}}}
            return {ext_cdc.TABLA: tabla, **_figura("PERÚ", 9)}

        def departamento(self, nombre):
            self.pedidos.append(nombre)
            if nombre != "PIURA":
                raise FuenteCaida("no terminó a tiempo")
            return {"titulo": nombre}

    class Fetcher:
        client = None

        def get(self, urls, archive):
            return Respuesta(PAGINA.decode())
    d = json.loads(ext_cdc.lee(Fetcher(), sesion=Lenta))
    assert set(d["series"]) == {"NACIONAL", "PIURA"} and Lenta.pedidos == ["PIURA", "LIMA", "ICA"]
    ext_cdc.lee(Fetcher(), f"{ext_cdc.PAGINA}#TACNA,PIURA", Lenta)
    assert Lenta.pedidos == ["TACNA", "PIURA"]


def test_una_espera_que_el_cliente_corta_no_tumba_la_sesion():
    app, s = _sesion([_msg(_figura("LIMA", 2))])
    original, cortes = app.post, [httpx.ReadTimeout("lento")]

    def post(url, content):
        if url.endswith("/xhr") and cortes:
            raise cortes.pop()
        return original(url, content)
    app.post = post
    assert s.departamento("LIMA")["anios"] == {"2026": [[49, 2]]}
