"""El desvío que Provías escribe para cada vía cortada: qué se entiende, qué no se publica y qué pasa cuando algo falla a medias.

Las personas, teléfonos y correos de estos textos son inventados."""

import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from enso import desvios_escritos as D
from enso import observatory as obs
from enso.vias_puntos import PROVIAS, NoSeSabe
from tools import peru_collector as pc

HOY = date(2027, 1, 1)
AHORA = datetime(2027, 1, 2, 2, 0, tzinfo=timezone.utc)  # las 21:00 del 1 de enero en Lima
CORTADOS = range(100, 105)


def del_mapa(i: int, estado: str = "02") -> dict:
    return {"IdEmergenciaVial": i, "Longitud": -75.5, "Latitud": -10.3, "ProgresivaInicial": "1+000", "CondicionTransitoCodigo": estado, "CantDias": 2}


def del_panel(i: int, estado: str = "02", **mas) -> dict:
    return {"IdEmergenciaVial": i, "CodigoCondicionTransito": estado, "Ruta": "PE-5NA", "ProgresivaIni": f"{i}+000", "ProgresivaFin": f"{i}+100",
            "Tramo": "HUANCABAMBA - POZUZO", "Sector": "SAN PEDRO", "TipoEmergencia": "HUAICO", "Fecha": "31/12/2026", **mas}


def cuerpo(filas: object) -> bytes:
    return json.dumps({"success": True, "message": "", "data": filas}).encode()


def listas(cortados=CORTADOS, normales: int = 60) -> tuple[bytes, bytes]:
    ids = [(i, "03") for i in cortados] + [(i, "02") for i in range(9000, 9000 + normales)]
    return cuerpo([del_mapa(i, e) for i, e in ids]), cuerpo([del_panel(i, e) for i, e in ids])


def ficha(i: int, ruta: object = "NO SE CUENTA", **mas) -> bytes:
    return cuerpo({"IdEmergenciaVial": i, "RutasAlt": ruta, "FechaActualizacion": "31/12/2026", "Contratista": "CONSORCIO SECRETO",
                   "UltimaActualizacion": "TRABAJA EL ING. RAMIRO SECRETO", "Descripcion": "", **mas})


def bien(body: bytes) -> dict:
    return {"status": 200, "class": "ok", "detected": "json", "body": body}


class Servidor:
    """Lo que responde Provías. ``fichas``: la respuesta de cada número, o una función; lo demás, «no se cuenta»."""

    def __init__(self, cortados=CORTADOS, **fichas):
        self.mapa, self.panel = listas(cortados)
        self.fichas, self.pedidos, self.pausas = {int(k[1:]): v for k, v in fichas.items()}, [], []

    def __call__(self, url: str) -> dict:
        if url in (PROVIAS, D.PANEL):
            return bien(self.mapa if url == PROVIAS else self.panel)
        i = int(url.removeprefix(D.FICHA))
        self.pedidos.append(i)
        return self.fichas.get(i) or bien(ficha(i))

    def noche(self, antes: bytes = b"", ahora: datetime = AHORA, **mas) -> dict:
        self.pedidos, self.pausas = [], []
        self.crudo = D.noche(self, antes, espera=self.pausas.append, ahora=ahora, **mas)
        return json.loads(self.crudo)


def por_id(r: dict) -> dict[int, dict]:
    return {c["id"]: c for c in r["cierres"]}


# --- Lo que dice el campo ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("texto", [
    "NO SE CUENTA", " no se cuenta. ", "No se cuenta con rutas alternas", "NO SE CUENTA CON RUTA ALTERNA POR EL MOMENTO", "NO CUENTA", "no hay", "No existe ruta alterna",
    "NINGUNA", "Ningún desvío", "SIN RUTA ALTERNA", "No tiene", "NO", "No se cuenta con vía alterna", "NO HAY RUTAS ALTERNATIVAS", "Por el momento no se cuenta con desvío",
    "NO SE CUNETA", "NOSE CUENTA", "N0 SE CUENTA", "no se cuenta con ruta altena", "<p>NO SE CUENTA</p>", "NO&nbsp;SE&nbsp;CUENTA", "NO SE&amp;lt;br&amp;gt;CUENTA"])
def test_las_maneras_de_decir_que_no_hay(texto):
    assert D.clase(D.limpia(texto)) == D.NO_HAY


@pytest.mark.parametrize("texto", ["", "   ", "-", "...", "N/A", "S/D", "No aplica", "null", "\u200b", "<br/>", "&nbsp;"])
def test_un_campo_vacio_no_es_decir_que_no_hay(texto):
    d = json.loads(json.dumps(D.lee_ficha(ficha(1, texto), 1, HOY)))
    assert (d["clase"], d["texto"]) == (D.SIN_DATO, None)


@pytest.mark.parametrize("texto", [
    "PE-1S - Dv. Quilca - Matarani", "Por la carretera Camaná - Quilca - Matarani", "Ruta LM-101", "Trocha Cochas / Huancayo", "km 687+800 por Cochas", "VÍA DE EVITAMIENTO ILO",
    "Desvío por Ite"])
def test_un_texto_que_nombra_por_donde_es_escrito(texto):
    assert D.clase(D.limpia(texto)) == D.ESCRITO


@pytest.mark.parametrize("texto", [
    "SE CUENTA CON RUTA ALTERNA", "SI", "Sí se cuenta", "Ruta alterna", "No se cuenta con ruta para pesados; livianos por Quilca", "Ruta PE-34 (cerrada)", "PE-34 en evaluación", "Por confirmar",
    "Se habilitará un desvío por Ite", "Quilca", "asdf", "Por Ite", "Livianos por Quilca", "Tránsito restringido por lluvias", "VIA AFECTADA POR DERRUMBE", "PE-34 (esperar limpieza)", "Vía PE-38 pendiente de rehabilitación", "No por Ite"])
def test_lo_que_no_es_claro_queda_dudoso_y_con_su_texto(texto):
    """«Se cuenta con…» se parece más a «no se cuenta con…» que muchos errores de tecleo, y dice lo contrario."""
    d = D.lee_ficha(ficha(1, texto), 1, HOY)
    assert (d["clase"], d["texto"]) == (D.DUDOSO, texto)


def test_si_el_relato_habla_de_un_desvio_no_se_puede_afirmar_que_no_hay():
    d = D.lee_ficha(ficha(1, UltimaActualizacion="SE HABILITÓ UN PASE PROVISIONAL, informa JUAN SECRETO"), 1, HOY)
    assert d["clase"] == D.NO_HAY and d["otra_mencion"] is True and "SECRETO" not in json.dumps(d)
    assert "otra_mencion" not in D.lee_ficha(ficha(1), 1, HOY)
    assert "otra_mencion" not in D.lee_ficha(ficha(1, "Vía Ite", UltimaActualizacion="SE HABILITÓ UN DESVÍO"), 1, HOY), "el texto ya lo dice"


@pytest.mark.parametrize("secreto, texto", [
    ("987", "Vía Ite, llamar al 987654321"), ("987", "Vía Ite. Cel: +51 987-654-321"), ("654", "Vía Ite (987 654 321)"), ("456", "Vía Ite, 01 4567890"), ("456", "Vía Ite, 01.4567890"),
    ("234", "Vía Ite, 054-234567"), ("RAMIRO", "Vía Ite, coordinar con RAMIRO PAZ"), ("Ramiro", "Vía Ite, a cargo del Ing. Ramiro Paz"), ("Ramiro", "Vía Ite, Ing.Ramiro Paz"),
    ("Ramiro", "Vía Ite, Ramiro Paz 987654321"), ("rpaz", "Vía Ite, rpaz@ejemplo.pe"), ("rpaz", "Vía Ite, rpaz arroba ejemplo.pe"), ("bit", "Vía Ite, ver https://bit.ly/abc"),
    ("wa", "Vía Ite, wa.me/51987654321"), ("0123", "Vía Ite, DNI 01234567"), ("987", "Vía Ite, 9 8 7 6 5 4 3 2 1"), ("987", "Vía Ite, 98<b>7</b>654321"), ("987", "Vía Ite, 987\u200b654\u200b321"),
    ("６", "Vía Ite, ９８７６５４３２１")])
def test_ningun_dato_de_contacto_llega_a_la_rama_publica(secreto, texto):
    d = D.lee_ficha(ficha(1, texto), 1, HOY)
    assert secreto not in d["texto"] and d["retirado"] is True and d["texto"].startswith("Vía Ite") and d["clase"] == D.ESCRITO


@pytest.mark.parametrize("texto", ["PE-1S km 285+100 al 286+300", "Por -12.045612, -77.031234 hasta el puente", "Vía Señor de Luren", "Por Sr. de Luren hasta Ica", "Desde el 31/12/2026 por Ite"])
def test_un_kilometro_una_coordenada_o_una_fecha_no_son_un_telefono(texto):
    assert D.limpia(texto) == texto


def test_un_texto_solo_con_un_contacto_no_dice_que_falte_el_dato():
    assert D.clase(D.limpia("Llamar al 987654321")) == D.DUDOSO


def test_un_texto_larguisimo_o_raro_se_corta_y_lo_dice():
    d = D.lee_ficha(ficha(1, "Por la ruta " + "Ite, " * 400_000), 1, HOY)
    assert d["cortado"] is True and len(d["texto"]) <= D.MAX_TEXTO and d["texto"].endswith("…")
    raro = D.limpia("Vía\x00 Ite\r\n\u202ehacia\u2066 <script>alert(1)</script> &lt;img src=x&gt; Tacna")
    assert raro == "Vía Ite hacia alert(1) Tacna"
    assert "cortado" not in D.lee_ficha(ficha(1, "Vía Ite…"), 1, HOY)
    d = D.lee_ficha(ficha(1, "Vía Ite, llamar al 987654321 " + "a toda hora " * 60), 1, HOY)
    assert d["texto"] == "Vía Ite, [dato retirado]" and d["retirado"] is True and "cortado" not in d, "se retiró un dato; no quedó nada por cortar"


@pytest.mark.parametrize("fecha, da, antiguo", [
    ("31/12/2026", "2026-12-31", False), ("25/12/2026 18:30", "2026-12-25", False), ("24/12/2026", "2026-12-24", True), ("5/3/2024", "2024-03-05", True), ("01-01-2027", "2027-01-01", False),
    ("31/02/2026", None, None), ("15/03/2027", None, None), ("01/01/0001", None, None), ("", None, None), (None, None, None), ("2026-12-31", None, None), (20261231, None, None)])
def test_la_fecha_de_provias_va_con_el_texto_y_una_imposible_no_se_inventa(fecha, da, antiguo):
    d = D.lee_ficha(ficha(1, "Vía Ite", FechaActualizacion=fecha), 1, HOY)
    assert (d["actualizado"], d["antiguo"]) == (da, antiguo)


@pytest.mark.parametrize("body, dice", [
    (b"<html>mantenimiento</html>", "no es un JSON"), (b"", "no es un JSON"), (b"[" * 100_000, "no es un JSON"), (cuerpo(None), "llegó vacía"), (cuerpo({}), "llegó vacía"), (cuerpo([]), "llegó vacía"),
    (b"null", "llegó vacía"), (ficha(2), "de otra emergencia"), (cuerpo({"IdEmergenciaVial": 1}), "ya no trae el campo"), (ficha(1, 5), "ya no trae el campo"), (ficha(1, ["Vía Ite"]), "ya no trae el campo")])
def test_una_ficha_que_no_sirve_no_se_lee_como_que_no_hay_desvio(body, dice):
    with pytest.raises(NoSeSabe, match=dice):
        D.lee_ficha(body, 1, HOY)
    assert D.lee_ficha(ficha(1, None), 1, HOY)["clase"] == D.SIN_DATO, "nulo es un campo sin llenar: la ficha sí lo trae"


# --- Qué es un cierre --------------------------------------------------------------------------------------------------------

def _cierres(mapa: dict, panel: dict, relleno: int = 60) -> D.Cierres:
    filas = {i: "02" for i in range(9000, 9000 + relleno)}
    return D.cierres(cuerpo([del_mapa(i, e) for i, e in {**filas, **mapa}.items()]), cuerpo([del_panel(i, e) for i, e in {**filas, **panel}.items()]), HOY)


@pytest.mark.parametrize("mapa, panel, cortado", [
    ("03", "03", True), ("04", "03", True), ("02", "03", True), ("03", "02", True), ("03", "01", True), ("04", "02", False), ("02", "02", False), ("04", "04", False), ("01", "01", False)])
def test_entre_las_dos_listas_vale_el_peor_estado(mapa, panel, cortado):
    assert bool(_cierres({1: mapa}, {1: panel}).filas) is cortado


def test_lo_que_el_mapa_ya_no_dibuja_no_es_un_cierre_de_hoy_pero_se_cuenta():
    c = _cierres({1: "03"}, {1: "03", 2: "03", 3: "02"})
    assert [f["id"] for f in c.filas] == [1] and c.solo_en_panel == 1


@pytest.mark.parametrize("orden", [["03", "02"], ["02", "03"]])
@pytest.mark.parametrize("repite", ["mapa", "panel"])
def test_el_mismo_numero_repetido_es_un_cierre_y_vale_el_que_dice_que_no_se_pasa(repite, orden):
    relleno = [(i, "02") for i in range(9000, 9060)]
    con, sin = relleno + [(1, e) for e in orden], relleno + [(1, "02")] * 2
    mapa, panel = (con, sin) if repite == "mapa" else (sin, con)
    c = D.cierres(cuerpo([del_mapa(*x) for x in mapa]), cuerpo([del_panel(*x) for x in panel]), HOY)
    assert [f["id"] for f in c.filas] == [1]


def test_el_mismo_lugar_con_dos_numeros_se_lee_dos_veces_y_se_dice():
    s = Servidor([100, 101], f100=bien(ficha(100)), f101=bien(ficha(101, "Vía Ite")))
    filas = json.loads(s.panel)["data"]
    filas[1].update(ProgresivaIni="100+000", ProgresivaFin="100+100")
    s.panel = cuerpo(filas)
    c = por_id(s.noche())
    assert c[101]["mismo_lugar_que"] == 100 and "mismo_lugar_que" not in c[100]
    assert [c[i]["desvio"]["clase"] for i in (100, 101)] == [D.NO_HAY, D.ESCRITO]


def test_dos_cierres_sin_kilometro_no_son_el_mismo_lugar():
    s = Servidor([100, 101])
    s.panel = cuerpo([{**f, "ProgresivaIni": None, "ProgresivaFin": ""} for f in json.loads(s.panel)["data"]])
    assert not any("mismo_lugar_que" in c for c in s.noche()["cierres"])


@pytest.mark.parametrize("cambia, dice", [
    (dict(panel=b"<html>"), "panel no es un JSON"), (dict(panel=b'{"data": null}'), "ya no trae «data»"), (dict(panel=cuerpo([])), "trae 0 filas"), (dict(mapa=cuerpo([])), "trae 0 puntos"),
    (dict(mapa=b"<html>"), "no es un JSON"), (dict(panel=cuerpo([{"Id": i} for i in range(60)])), "cambió de forma"),
    (dict(panel=cuerpo([del_panel(i, "03") for i in range(50_000, 50_060)])), "no son la misma lista")])
def test_sin_las_dos_listas_no_se_dice_nada_y_no_se_pide_ninguna_ficha(cambia, dice):
    s = Servidor()
    vars(s).update(cambia)
    with pytest.raises(NoSeSabe, match=dice):
        s.noche()
    assert not s.pedidos


def test_una_noche_sin_cierres_es_un_resumen_vacio_y_completo():
    r = Servidor([]).noche()
    assert r["cierres"] == [] and r["completo"] is True


# --- La noche ----------------------------------------------------------------------------------------------------------------

def test_cada_cierre_se_pide_una_vez_con_pausa_y_solo_sale_lo_que_hace_falta():
    s = Servidor(f102=bien(ficha(102, "Vía Ite, Ing. Ramiro Secreto")))
    r = s.noche()
    assert sorted(s.pedidos) == list(CORTADOS) and s.pausas == [2.0] * 4
    assert {k: r[k] for k in ("esquema", "completo", "falta", "incompleto_desde", "leidas_hoy")} == {
        "esquema": "enso-desvios/1", "completo": True, "falta": None, "incompleto_desde": None, "leidas_hoy": 5}
    assert "SECRET" not in s.crudo.decode().upper(), "ni el contratista ni el relato ni quien firma"
    assert "No confirma" in r["nota"]
    c = por_id(r)[102]
    assert c["desvio"] == {"clase": D.ESCRITO, "texto": "Vía Ite, [dato retirado]", "actualizado": "2026-12-31", "antiguo": False, "retirado": True}
    assert (c["ruta"], c["km"], c["desde"], c["leido"]) == ("PE-5NA", ["102+000", "102+100"], "2026-12-31", "2027-01-02T02:00:00+00:00")


def test_la_lista_del_mapa_que_la_corrida_ya_bajo_no_se_pide_otra_vez():
    s, urls = Servidor(), []
    D.noche(lambda u: urls.append(u) or s(u), mapa=bien(s.mapa), espera=s.pausas.append, ahora=AHORA)
    assert PROVIAS not in urls and D.PANEL in urls
    urls.clear()
    with pytest.raises(NoSeSabe, match="lista del mapa: HTTP 403"):
        D.noche(lambda u: urls.append(u) or s(u), mapa={"status": 403, "class": "http-403", "body": b""}, espera=s.pausas.append, ahora=AHORA)
    assert urls == [], "la de la corrida falló: no se insiste ni se pide lo demás"


def test_un_cierre_que_termina_sale_con_su_texto():
    antes = Servidor(f100=bien(ficha(100, "Vía Ite")))
    antes.noche()
    r = Servidor(range(101, 105)).noche(antes.crudo, AHORA + timedelta(days=1))
    assert 100 not in por_id(r) and "Ite" not in json.dumps(r)


#: Cada negativa con el motivo que se publica. En la última, el cliente ya no le pregunta a ese servidor: seguir solo gastaría el plazo.
NIEGA = [{"status": 403, "class": "http-403", "body": b""}, {"status": 429, "class": "http-4xx", "body": b""}, {"status": 200, "class": "challenge", "detected": "html", "body": b""},
         {"status": None, "class": "robots", "skipped": "robots", "error": "robots.txt no permite la ruta: no se pide", "body": b""},
         {"status": None, "class": "timeout", "skipped": "servidor", "error": "el servidor no responde", "body": b""}]


@pytest.mark.parametrize("niega", NIEGA)
def test_si_el_servidor_se_niega_no_se_insiste_y_vale_lo_de_ayer(niega):
    ayer = Servidor(f103=bien(ficha(103, "Vía Ite")))
    ayer.noche()
    s = Servidor(**{f"f{i}": niega for i in CORTADOS})
    r = s.noche(ayer.crudo, AHORA + timedelta(days=1))
    assert len(s.pedidos) == 1 and r["completo"] is False and "no se pidió más" in r["falta"] and r["leidas_hoy"] == 0
    c = por_id(r)[103]
    assert c["desvio"]["texto"] == "Vía Ite" and c["leido"] == "2027-01-02T02:00:00+00:00", "con la fecha en que se leyó"
    assert niega["class"] != "challenge" or "una verificación antirobots" in r["falta"]


def test_tres_fallas_seguidas_cortan_y_una_suelta_no():
    cae = {"status": 500, "class": "http-5xx", "body": b""}
    s = Servidor(**{f"f{i}": cae for i in CORTADOS})
    r = s.noche()
    assert len(s.pedidos) == D.MAX_SEGUIDAS and r["falta"] == "3 fichas seguidas fallaron (HTTP 500)"
    r = Servidor(f104=cae, f102=cae).noche()
    assert r["completo"] is True and r["leidas_hoy"] == 3 and por_id(r)[104]["falla"] == "HTTP 500" and por_id(r)[104]["desvio"] is None
    sana = Servidor()
    assert not any("falla" in c for c in sana.noche(json.dumps(r).encode(), AHORA + timedelta(days=1))["cierres"]), "se leyó: la falla de ayer ya no se dice"


def test_varias_fallas_sueltas_si_dejan_la_lectura_incompleta():
    cae = {"status": 200, "class": "parse_error", "detected": "html", "body": b"", "error": "avise a @alguien"}
    r = Servidor(range(100, 106), f105=cae, f103=cae, f101=cae).noche()
    assert r["falta"] == "fallaron 3 de 6 fichas (respondió con html que no es lo pedido)" and "@" not in json.dumps(r)


def test_las_que_fallan_siempre_no_detienen_a_las_demas():
    """Tres fichas rotas que siempre fueran primero cortarían la lectura cada noche."""
    cae = {"status": 500, "class": "http-5xx", "body": b""}
    rotas = {f"f{i}": cae for i in (107, 106, 105)}
    s, antes = Servidor(range(100, 108), **rotas), b""
    for dia in range(3):
        r = s.noche(antes, AHORA + timedelta(days=dia))
        antes = s.crudo
    assert r["leidas_hoy"] == 5 and sorted(s.pedidos[-3:]) == [105, 106, 107]


def test_con_cientos_de_cierres_hay_un_tope_y_todos_tienen_su_noche():
    s, antes, vistos = Servidor(range(1000, 1300)), b"", set()
    for dia in range(4):
        r = s.noche(antes, AHORA + timedelta(days=dia))
        antes = s.crudo
        assert len(s.pedidos) == D.MAX_FICHAS and r["falta"] == "hay 300 cierres y se leen 80 por noche"
        vistos |= set(s.pedidos)
    assert len(vistos) == 300 and all(c["desvio"] for c in r["cierres"])
    assert r["incompleto_desde"] == "2027-01-02T02:00:00+00:00", "desde la primera noche, no desde la última"


def test_si_se_acaba_el_plazo_queda_lo_leido_y_al_otro_dia_sigue():
    s, reloj = Servidor(), iter([9, 9, 0])
    r = s.noche(queda=lambda: next(reloj))
    assert r["leidas_hoy"] == 2 and r["falta"] == "se acabó el plazo con 2 de 5 fichas"
    primeras = set(s.pedidos)
    r = s.noche(s.crudo, AHORA + timedelta(days=1))
    assert r["completo"] is True and not primeras & set(s.pedidos[:3]), "primero las que faltaban"


def test_lo_que_no_se_vuelve_a_leer_en_una_semana_deja_de_valer():
    s = Servidor(f100=bien(ficha(100, "Vía Ite")))
    s.noche()
    ayer, niega = s.crudo, Servidor(**{f"f{i}": NIEGA[0] for i in CORTADOS})
    assert por_id(niega.noche(ayer, AHORA + timedelta(days=7)))[100]["desvio"]
    for otro in (timedelta(days=7, minutes=1), -timedelta(hours=1)):  # también si el reloj del equipo retrocedió: una lectura del futuro no vale
        c = por_id(niega.noche(ayer, AHORA + otro))[100]
        assert c["desvio"] is None and c["leido"] is None


def test_un_numero_que_paso_a_otra_via_no_hereda_el_desvio():
    s = Servidor(f100=bien(ficha(100, "Vía Ite")))
    s.noche()
    niega = Servidor(**{f"f{i}": NIEGA[0] for i in CORTADOS})
    niega.panel = cuerpo([{**f, "Ruta": "PE-1S"} for f in json.loads(niega.panel)["data"]])
    assert por_id(niega.noche(s.crudo))[100]["desvio"] is None


@pytest.mark.parametrize("antes", [b"", b"<html>", b"{}", b"[]", b'{"esquema": "enso-desvios/2", "cierres": []}', b'{"esquema": "enso-desvios/1", "cierres": [5]}',
                                   b'{"esquema": "enso-desvios/1", "cierres": [{"id": 100, "ruta": "PE-5NA", "leido": "2027-01-02T01:00:00+00:00"}]}',
                                   b'{"esquema": "enso-desvios/1", "cierres": [{"id": 100, "ruta": "PE-5NA", "leido": 5, "desvio": "x", "intentado": {}}], "incompleto_desde": 7}'])
def test_un_resumen_anterior_roto_no_cuesta_la_noche(antes):
    r = Servidor().noche(antes)
    assert r["completo"] is True and r["leidas_hoy"] == 5


# --- En el recolector y en la actualización diaria ----------------------------------------------------------------------------

def _provias(s: Servidor, **responde):
    """El servidor de Provías para ``httpx``: ``responde`` da el código y el cuerpo de las fichas."""
    def atiende(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if "GetEmergenciaContent" in req.url.path and responde:
            return httpx.Response(responde["codigo"], content=responde["cuerpo"], headers={"content-type": responde.get("tipo", "application/json")})
        return httpx.Response(200, content=s(str(req.url))["body"], headers={"content-type": "application/json"})
    return httpx.MockTransport(atiende)


@pytest.fixture(autouse=True)
def sin_esperas(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)


def _corre(transporte, publicado=(), fetched=None, plazo=600) -> dict:
    with httpx.Client(transport=transporte) as c:
        [r] = pc.desvios(pc.Session(c, plazo), list(publicado), "t", fetched or {})
    return r


def test_el_recolector_publica_el_resumen_con_su_propia_direccion():
    r = _corre(_provias(Servidor()))
    assert (r["url"], r["status"], r["class"], r["detected"]) == (D.RESUMEN, 200, "ok", "json") and "SECRET" not in repr(r).upper()
    pedidas = []
    _corre(httpx.MockTransport(lambda req: pedidas.append(str(req.url)) or httpx.Response(404)), fetched={PROVIAS: bien(Servidor().mapa)})
    assert D.PANEL in pedidas and PROVIAS not in pedidas, "la lista del mapa ya la bajó la corrida"
    assert json.loads(r["body"])["leidas_hoy"] == 5 and isinstance(r["elapsed_s"], float)


@pytest.mark.parametrize("codigo, cuerpo_, tipo, dice", [
    (403, b"Forbidden", "text/plain", "HTTP 403"), (200, b"<html><title>Mantenimiento</title>" + b"x" * 700 + b"</html>", "text/html", "no es lo pedido"),
    (200, b'{"success": false, "message": "Hable con @alguien"}', "application/json", "no es lo pedido"), (200, b"", "application/json", "no es lo pedido"), (500, b"", "text/html", "HTTP 500")])
def test_lo_que_responde_de_verdad_el_cliente_cuando_la_ficha_falla(codigo, cuerpo_, tipo, dice):
    r = json.loads(_corre(_provias(Servidor(), codigo=codigo, cuerpo=cuerpo_, tipo=tipo))["body"])
    assert r["completo"] is False and dice in r["falta"] and r["leidas_hoy"] == 0 and "@" not in r["falta"]
    assert len(r["cierres"]) == 5 and all(c["desvio"] is None for c in r["cierres"]), "los cierres se saben; su desvío, no"


@pytest.mark.parametrize("plazo", [0, -1])
def test_sin_tiempo_no_se_pide_nada_y_se_dice(plazo):
    r = _corre(httpx.MockTransport(lambda req: pytest.fail("se pidió")), plazo=plazo)
    assert r["status"] is None and not r["body"] and "no se pidió" in r["error"]


def test_un_error_inesperado_no_cuesta_las_demas_fuentes_ni_se_cuenta(monkeypatch):
    monkeypatch.setattr(D, "noche", lambda *a, **k: 1 / 0)
    r = _corre(_provias(Servidor()))
    assert r["error"] == "no se leyeron los desvíos: ZeroDivisionError" and r["body"] == b"" and not pc.usable(r)


def test_parte_del_resumen_publicado_solo_si_es_el_que_dice_ser(monkeypatch):
    import hashlib

    s = Servidor(f100=bien(ficha(100, "Vía Ite")))
    s.noche(ahora=datetime.now(timezone.utc) - timedelta(days=1))
    monkeypatch.setattr(pc, "_published", lambda token, path: httpx.Response(200, content=s.crudo))
    for sha, queda in ((hashlib.sha256(s.crudo).hexdigest(), "Vía Ite"), ("0" * 64, None)):
        e = {"url": D.RESUMEN, "file": "files/a.json", "sha256": sha}
        r = json.loads(_corre(_provias(Servidor(), codigo=403, cuerpo=b""), [e])["body"])
        assert (por_id(r)[100]["desvio"] or {}).get("texto") == queda


def _avisos(tmp_path, body: bytes | None, horas: float = 1, contract: int = pc.COLLECTOR_CONTRACT, plan: dict | None = None, **entrada) -> list[str]:
    hace = (datetime.now(timezone.utc) - timedelta(hours=horas)).isoformat(timespec="seconds")
    e = {"url": D.RESUMEN, "status": 200, "fetched_at": hace, **entrada}
    (tmp_path / "files").mkdir(exist_ok=True)
    if body is not None:
        (tmp_path / "files/0123456789abcdef.json").write_bytes(body)
        e["file"] = "files/0123456789abcdef.json"
    (tmp_path / "index.json").write_text(json.dumps({"schema": "enso-relay/1", "collected_at": datetime.now(timezone.utc).isoformat(), "entries": [e],
                                                     "collector": {"contract": contract}}), encoding="utf-8")
    log = obs.EventLog()
    obs.load_relay(tmp_path, log, plan)
    return [x.message for x in log.events if x.code == "relay-desvios-missing"]


def test_se_avisa_cuando_deja_de_leerse_y_no_antes(tmp_path):
    s, hace = Servidor(), lambda h: datetime.now(timezone.utc) - timedelta(hours=h)
    s.noche(ahora=hace(1))
    bueno = s.crudo
    assert not _avisos(tmp_path, bueno) and not _avisos(tmp_path, bueno, horas=35)
    [a] = _avisos(tmp_path, bueno, horas=37, last_attempt={"status": None, "error": "no se leyeron los desvíos: no se pudo leer la lista del mapa: HTTP 403"})
    assert a.endswith("no se pudo leer la lista del mapa: HTTP 403.")
    assert _avisos(tmp_path, None, status=None, error="no se leyeron los desvíos: KeyError") and _avisos(tmp_path, b"<html>")
    assert not _avisos(tmp_path, None, status=None, contract=D_KIT - 1), "un kit anterior no lo sabe leer, y nada lo muestra: no se pide actualizar"


D_KIT = obs.DESVIOS_CONTRACT


@pytest.mark.parametrize("canales, avisa", [(["peru-server"], True), (["actions", "n8n"], True), ([], False), (None, False)])
def test_si_el_registro_lo_apaga_no_se_avisa(tmp_path, canales, avisa):
    assert bool(_avisos(tmp_path, None, status=None, plan={} if canales is None else {PROVIAS: canales})) is avisa


def test_una_lectura_a_medias_avisa_al_segundo_dia_sin_citar_a_provias(tmp_path):
    s, hace = Servidor(f100=bien(ficha(100, "Vía Ite")), f104=NIEGA[0]), lambda h: datetime.now(timezone.utc) - timedelta(hours=h)
    s.noche(ahora=hace(25))
    assert not _avisos(tmp_path, s.crudo)
    s.noche(ahora=hace(49))
    s.noche(s.crudo, ahora=hace(1))
    [a] = _avisos(tmp_path, s.crudo)
    assert "lo lee a medias: el servidor no dio la ficha y no se pidió más (HTTP 403)" in a and "Ite" not in a


def test_el_kit_que_lo_lee_es_el_de_este_cambio():
    assert obs.DESVIOS_CONTRACT <= pc.COLLECTOR_CONTRACT and obs.MIN_COLLECTOR_CONTRACT < obs.DESVIOS_CONTRACT


def _registro(tmp_path, monkeypatch, *urls: str) -> None:
    fuentes = [{"id": f"v{n}", "group": "vias", "url": u, "expect": "json", "channels": ["peru-server"],
                "by_url": {u: {"status": "suspected-geoblock", "channels": ["peru-server"]}}} for n, u in enumerate(urls)]
    (tmp_path / "registro.json").write_text(json.dumps({"schema": pc.REGISTRY_SCHEMA, "sources": fuentes}), encoding="utf-8")
    monkeypatch.setenv("ENSO_REGISTRY_FILE", str(tmp_path / "registro.json"))
    monkeypatch.setenv("ENSO_PERU_PROBES", "0")
    monkeypatch.setattr(pc, "SOURCES", {"indeci-coen": []})
    for otra in ("enfen_documents", "imarpe_repository", "coen_documents", "coen_pages", "sinadef_totals"):
        monkeypatch.setattr(pc, otra, lambda *_, **__: [])


def _noche_entera(tmp_path, monkeypatch, nombre: str, transporte) -> dict:
    real = httpx.Client
    with monkeypatch.context() as m:
        m.setattr(pc.httpx, "Client", lambda **kw: real(**{**{k: v for k, v in kw.items() if k != "verify"}, "transport": transporte}))
        return pc.collect(tmp_path / nombre)


def _la_del_resumen(idx: dict) -> dict:
    [e] = [e for e in idx["entries"] if e["url"] == D.RESUMEN]
    return e


def test_dos_noches_enteras_la_segunda_sin_las_listas_conserva_el_resumen_de_ayer(tmp_path, monkeypatch):
    """Lo que de verdad se sube: el índice, el archivo, y lo que ``carry_forward`` rescata cuando Provías no responde."""
    _registro(tmp_path, monkeypatch, PROVIAS)
    idx = _noche_entera(tmp_path, monkeypatch, "ayer", _provias(Servidor(f100=bien(ficha(100, "Vía Ite")))))
    e = _la_del_resumen(idx)
    assert idx["summary"][D.GRUPO] == "1/1" and "SECRET" not in "".join(p.read_text(encoding="utf-8").upper() for p in (tmp_path / "ayer").rglob("*.json"))
    assert por_id(json.loads((tmp_path / "ayer" / e["file"]).read_bytes()))[100]["desvio"]["texto"] == "Vía Ite"

    _noche_entera(tmp_path, monkeypatch, "hoy", httpx.MockTransport(lambda req: httpx.Response(404 if req.url.path == "/robots.txt" else 403)))
    assert pc.carry_forward(tmp_path / "hoy", tmp_path / "ayer") == 2
    e = _la_del_resumen(json.loads((tmp_path / "hoy/index.json").read_bytes()))
    assert e["carried"] is True and e["last_attempt"]["error"] == "no se leyeron los desvíos: no se pudo leer la lista del mapa: HTTP 403"
    assert D.lee_resumen((tmp_path / "hoy" / e["file"]).read_bytes())


def test_se_apaga_desde_el_registro_sin_tocar_el_equipo(tmp_path, monkeypatch):
    _registro(tmp_path, monkeypatch)
    assert not _noche_entera(tmp_path, monkeypatch, "hoy", httpx.MockTransport(lambda req: pytest.fail("se pidió")))["entries"]
