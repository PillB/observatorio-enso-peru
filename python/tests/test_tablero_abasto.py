"""Combustibles, GLP, gas natural y electricidad por separado (enso/tablero/ext_abasto.py).

Las normas son las 25 que dio la búsqueda del MINEM el 26 de diciembre de 2026 y lo esperado se leyó a mano en su texto. Los títulos de las notas son reales;
la respuesta que los envuelve está escrita aquí con la forma de la de las normas, porque la de OSINERGMIN no se pudo archivar desde donde se escribió esto.
"""

from __future__ import annotations

import gzip
import json
from datetime import date
from html import escape

import jsonschema
import pytest
from enso.tablero import ext_abasto, ext_minem, externo
from enso.tablero.ext_base import FuenteCaida, desde_iso, pedir_de
from tests.test_tablero_crisis import AHORA, _ctx, _norma
from tests.test_tablero_externo import CONTRATO, FIXTURES, contexto
from tools import deriva_tablero

ESQUEMA = json.loads((CONTRATO / "externo.schema.json").read_text(encoding="utf-8"))
VALIDA = jsonschema.Draft202012Validator({"$ref": "#/$defs/abasto", "$defs": ESQUEMA["$defs"]})
OSI, MIN = "abasto-notas-osinergmin.xml", "abasto-notas-minem.xml"
SUR = ["04", "18", "23"]


def _rss(entidad: str, *notas: tuple[str, str, str]) -> str:
    items = "".join(f"<item><title>{escape(t)}</title><description>{escape(x)}</description><pubDate>{cuando}</pubDate>"
                    f"<link>https://www.gob.pe/institucion/{entidad}/noticias/{k}-x</link></item>" for k, (t, x, cuando) in enumerate(notas, 1))
    return f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Gob.pe</title>{items}</channel></rss>'


CINCO = "Osinergmin adopta medidas excepcionales para garantizar abastecimiento de GLP en cinco regiones del sur"
SISTEMA = "MINEM declara en emergencia el Sistema Eléctrico Nacional para garantizar el suministro de electricidad ante el Fenómeno El Niño 2026-2027"
BALONES = "Osinergmin inmovilizó más de 4 mil balones de gas que presentaban condiciones de riesgo"
NOTAS = {OSI: _rss("osinergmin", (CINCO, "Las medidas rigen por treinta días.", "Tue, 22 Dec 2026 09:00:00 -0500"), (BALONES, "", "Tue, 22 Dec 2026 08:00:00 -0500"),
                   ("Osinergmin supervisa abastecimiento de combustibles en Ucayali", "", "Mon, 07 Dec 2026 09:00:00 -0500")),
         MIN: _rss("minem", (SISTEMA, "El decreto rige desde enero.", "Thu, 24 Dec 2026 10:00:00 -0500"))}


def arma(cambios: dict | None = None, ahora: str = AHORA, estado: dict | None = None, caidas=()):
    """(lo que queda en la fila, los avisos): el lector del MINEM y después el agregado, como en una corrida."""
    ctx = _ctx({**NOTAS, **(cambios or {})}, ahora)
    ctx.estado, pide = {} if estado is None else estado, ctx.pedir

    def pedir(clave, url):
        if clave in caidas:
            raise FuenteCaida("no responde (HTTP 503)")
        return pide(clave, url)
    ctx.pedir = pedir
    filas = externo.lee_fuente(ext_minem.MINEM, ext_minem.emergencias, ctx)[1]
    avisos = ext_abasto.agrega(ctx, filas)
    VALIDA.validate(filas[0]["abasto"])
    return filas[0]["abasto"], avisos


def productos(abasto: dict) -> dict[str, dict]:
    return {p["id"]: p for p in abasto["emergencias"]["lista"]}


def en(producto: dict, dia: str):
    serie = producto["dias"]
    return serie["valores"][(date.fromisoformat(dia) - date.fromisoformat(serie["desde"])).days]


# --- Emergencias ---------------------------------------------------------------------------------------------------------

def test_cada_producto_con_su_emergencia_su_lugar_y_su_causa():
    p = productos(arma()[0])
    assert list(p) == ["combustibles", "glp", "gas-natural", "electricidad"]
    (gas,) = p["gas-natural"]["abiertas"]
    assert gas == {"norma": "040-2026-MINEM-VMH", "enlace": "https://www.gob.pe/institucion/minem/normas-legales/8975513-040-2026-minem-vmh", "desde": "2026-12-25",
                   "hasta": None, "lugares": SUR, "causa": "Los camiones cisterna no pueden pasar", "preventiva": False, "rige": True}
    for k in ("combustibles", "glp"):  # la R. M. 490 cubre los dos, aunque su resumen solo diga «combustibles»
        (una,) = p[k]["abiertas"]
        assert (una["norma"], una["desde"], una["hasta"], una["lugares"], una["preventiva"]) == ("490-2026-MINEM/DM", "2026-11-19", "2027-07-18", ["PE"], True)
    assert p["electricidad"]["abiertas"] == []


@pytest.mark.parametrize("dia, vale", [
    ("2026-12-01", 0), ("2026-12-02", 3), ("2026-12-10", 3),  # la 033 rige desde el 2 y la 209 la termina el 11
    ("2026-12-11", 0), ("2026-12-12", None), ("2026-12-20", None),  # la 221 termina una que la búsqueda no trae
    ("2026-12-21", 0), ("2026-12-24", 0)])  # la 040 sale el 24 y rige «a partir del 25»
def test_el_gas_natural_dia_por_dia(dia, vale):
    assert en(productos(arma()[0])["gas-natural"], dia) == vale


def test_una_serie_va_hasta_ayer_y_no_pasa_de_ocho_semanas():
    serie = productos(arma()[0])["gas-natural"]["dias"]
    assert (serie["desde"], len(serie["valores"])) == ("2026-10-30", 56)  # en Lima era el 25 de diciembre: el último es el 24


def test_en_setiembre_se_ven_la_de_todo_el_pais_y_la_terminada_un_dia_antes():
    ctx = _ctx()
    ext_minem.emergencias(ctx)
    normas = [n for n in ctx.capas["minem-normas"] if n["hora"] <= desde_iso("2026-09-05T00:00:00Z")]
    dias = ext_abasto.por_dia(normas, date(2026, 9, 5))
    assert dias["gas-natural"]["desde"] == "2026-08-18"  # antes de la primera norma no se sabe
    # 18 al 26 de agosto: tres; la 140 sale el 28 «con eficacia a partir del 27»; del 31 al 2 de setiembre, los 25
    assert dias["gas-natural"]["valores"] == [3] * 9 + [0] * 4 + [25] * 3 + [0] * 2
    assert dias["glp"]["valores"] == [0] * 3 + [5] * 15


def test_las_preventivas_no_suben_la_cuenta():
    p = productos(arma()[0])
    assert set(p["combustibles"]["dias"]["valores"]) == set(p["glp"]["dias"]["valores"]) == {0}


def test_una_norma_que_nombra_dos_productos_va_en_los_dos():
    ahora = desde_iso("2026-12-20T00:00:00Z")
    p = {x["id"]: x["abiertas"] for x in ext_abasto.por_producto([_norma(18, "Declarar en emergencia el suministro de combustibles líquidos y GLP en Loreto")], ahora)}
    assert [len(p[k]) for k in ext_abasto.PRODUCTOS] == [1, 1, 0, 0]
    assert p["glp"][0]["causa"] is None  # no la dice: no se inventa


def test_todo_producto_que_reconoce_el_lector_de_normas_tiene_su_lugar():
    assert {nombre for _, nombre in ext_minem._PRODUCTOS} == set(ext_abasto._PRODUCTO)
    assert set(ext_abasto._PRODUCTO.values()) == set(ext_abasto.PRODUCTOS) == set(ext_abasto._NOMBRA)


@pytest.mark.parametrize("texto, dia", [
    ("a partir del 20 de diciembre de 2026", 20), ("a partir del 20 de Diciembre 2026", 20), ("a partir del día siguiente", 18),
    ("a partir del 31 de febrero de 2026", 18), ("a partir del 20 de diciembre de 2062", 18), ("a partir del 20 de brumario de 2026", 18)])
def test_desde_que_dia_rige(texto, dia):
    assert ext_abasto.rige_desde(_norma(18, f"Declarar en emergencia el suministro de GLP en Piura {texto}")) == date(2026, 12, dia)


def test_una_anunciada_se_ve_pero_todavia_no_rige():
    normas = [_norma(18, "Declarar en emergencia el suministro de GLP en Piura a partir del 22 de diciembre de 2026")]
    def glp(ahora):
        return ext_abasto.por_producto(normas, desde_iso(ahora))[1]
    assert [glp(f"2026-12-{d}T12:00:00Z")["abiertas"][0]["rige"] for d in (21, 22)] == [False, True]
    assert glp("2026-12-24T12:00:00Z")["dias"]["valores"] == [0, 0, 0, 0, 1, 1]


def test_si_una_no_dice_el_lugar_ese_dia_no_se_sabe_en_cuantos():
    normas = [_norma(18, "Declarar en emergencia el suministro de gas natural de la Concesión Norte")]
    gas = ext_abasto.por_producto(normas, desde_iso("2026-12-20T12:00:00Z"))[2]
    assert gas["abiertas"][0]["lugares"] is None and gas["dias"]["valores"] == [None, None]


DECLARA, TERMINA = "Declarar en emergencia el suministro de GLP", "Disponer la terminación de la declaratoria de emergencia del suministro de GLP"


@pytest.mark.parametrize("normas, sabidas", [
    ([(10, f"{DECLARA} en Piura"), (15, f"{TERMINA} en Piura")], []),
    ([(10, f"{DECLARA} en Piura"), (15, TERMINA)], []),  # sin lugar, termina la única que hay
    ([(15, f"{TERMINA} en Piura")], [None]),
    ([(10, f"{DECLARA} en Ica"), (15, f"{TERMINA} en Piura")], [None]),
    ([(8, f"{DECLARA} en Piura"), (10, f"{TERMINA} en Piura"), (15, f"{TERMINA} en Piura")], [date(2026, 12, 10)])])
def test_que_terminaciones_no_tienen_comienzo(normas, sabidas):
    assert [d for _, _, d in ext_abasto.sin_comienzo([_norma(*n) for n in reversed(normas)])] == sabidas


def test_la_norma_que_falta_se_avisa_con_su_nombre_y_solo_una_semana():
    assert [m for _, m in arma()[1]] == ["la búsqueda del MINEM trae la norma que termina una emergencia y no la que la empezó: 221-2026-MINEM/DGH"]
    assert arma(ahora="2026-12-29T00:00:00Z")[1] == []


# --- Notas ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("titulo, de", [
    (CINCO, ("glp",)), (SISTEMA, ("electricidad",)), (BALONES, ()),
    ("Osinergmin verifica stock de combustibles en 71 grifos de 21 regiones ante protestas y bloqueos", ("combustibles",)),
    ("Osinergmin establece que grifos reporten sus inventarios de combustibles de manera digital", ("combustibles",)),
    ("Osinergmin monitorea abastecimiento de GLP ante cierre de puertos por oleajes anómalos", ("glp",)),
    ("Osinergmin continúa monitoreando el abastecimiento de hidrocarburos a nivel nacional", ("combustibles",)),
    ("Osinergmin publica 16 conjuntos de datos abiertos sobre energía", ()),
    ("Osinergmin intensifica fiscalización de la infraestructura eléctrica, de hidrocarburos y minera ante la llegada del FEN", ()),
    ("Osinergmin supervisa abastecimiento de gas licuado y gas natural en Ica", ("glp", "gas-natural")),
])
def test_de_que_producto_habla_una_nota(titulo, de):
    assert ext_abasto.habla_de(titulo) == de


def test_un_comunicado_sin_titulo_se_lee_en_su_primer_parrafo_y_los_demas_no():
    assert ext_abasto.habla_de("🚨Comunicado🚨", "El abastecimiento de GLP continúa en Lima") == ("glp",)
    assert ext_abasto.habla_de(BALONES, "Recordó que el abastecimiento de GLP continúa") == ()


def test_las_notas_van_con_su_titulo_sin_cambiar_y_solo_dos_semanas():
    """La de Ucayali tiene 18 días y la de los balones no habla de abastecimiento."""
    notas = arma()[0]["notas"]
    assert [(n["entidad"], n["titulo"], n["productos"]) for n in notas["lista"]] == [("MINEM", SISTEMA, ["electricidad"]), ("OSINERGMIN", CINCO, ["glp"])]
    assert notas["motivo"] is None


def test_leer_y_no_hallar_ninguna_es_una_lista_vacia():
    vieja = ("Osinergmin supervisa abastecimiento de GLP", "En Lima.", "Mon, 02 Nov 2026 09:00:00 -0500")
    notas = arma({OSI: _rss("osinergmin", vieja), MIN: _rss("minem", vieja)})[0]["notas"]
    assert (notas["lista"], notas["motivo"]) == ([], None)


# --- Lo que falla se dice ------------------------------------------------------------------------------------------------

def test_si_una_entidad_no_responde_se_muestra_la_otra_y_se_dice_cual_falta():
    abasto, avisos = arma(caidas=[OSI])
    assert [n["entidad"] for n in abasto["notas"]["lista"]] == ["MINEM"]
    assert abasto["notas"]["motivo"].startswith("faltan las notas de OSINERGMIN") and "MINEM (" not in abasto["notas"]["motivo"]
    assert ("tablero-fuente-caida", abasto["notas"]["motivo"]) in avisos


def test_si_nada_responde_queda_lo_ultimo_leido_con_su_hora_y_a_las_72_horas_no_se_sabe():
    estado: dict = {}
    antes = arma(estado=estado)[0]
    todo = ["minem-emergencias.xml", OSI, MIN]
    luego = arma(ahora="2026-12-27T00:30:00Z", estado=estado, caidas=todo)[0]
    for parte in ("emergencias", "notas"):
        assert (luego[parte]["lista"], luego[parte]["hasta"]) == (antes[parte]["lista"], AHORA) and luego[parte]["motivo"]
    pasado = arma(ahora="2026-12-29T01:30:00Z", estado=estado, caidas=todo)[0]
    assert [pasado[k]["lista"] for k in ("emergencias", "notas")] == [None, None]


def test_un_error_del_agregado_no_toca_la_cuenta_de_emergencias_y_se_registra(monkeypatch):
    monkeypatch.setattr(ext_abasto, "por_producto", lambda *a: 1 / 0)
    ctx = _ctx(NOTAS)
    filas = externo.lee_fuente(ext_minem.MINEM, ext_minem.emergencias, ctx)[1]
    (evento,) = externo._con_abasto(ctx, filas)
    assert evento["code"] == "tablero-lector-roto" and "ZeroDivisionError" in evento["message"]
    assert filas[0]["valor"] == 2 and "abasto" not in filas[0]


def test_sin_la_fila_del_pais_se_avisa():
    ((codigo, dicho),) = ext_abasto.agrega(contexto(AHORA, estado={}), [])
    assert codigo == "tablero-fila-ilegible" and ext_abasto.FILA in dicho


def _cambia(de: str, a: str):
    return lambda crudo: gzip.compress(gzip.decompress(crudo).decode().replace(de, a).encode()) if crudo[:2] == b"\x1f\x8b" else crudo.decode().replace(de, a).encode()


#: Lo que una página del Estado suele cambiar sin avisar, además de los cambios de ``tools.deriva_tablero``.
PROPIOS = [("titulo-renombrado", _cambia("title>", "titulo>")), ("texto-renombrado", _cambia("description>", "resumen>")), ("enlace-renombrado", _cambia("<link>https://www.gob.pe/institucion", "<link>https://otro.gob.pe/x")),
           ("sin-entradas", _cambia("item>", "entrada>")), ("fecha-ilegible", _cambia(" 2026 ", " veintiséis "))]


@pytest.mark.parametrize("clave", ["minem-emergencias.xml", OSI, MIN])
def test_si_una_respuesta_cambia_de_forma_no_se_calla(clave):
    """Lo que se pierde deja un motivo o un aviso: nunca un «no hay» en silencio. Con la memoria de la corrida anterior, como en producción."""
    crudo = NOTAS[clave].encode() if clave in NOTAS else pedir_de(FIXTURES)(clave, "")
    estado: dict = {}
    antes, de_siempre = arma(estado=estado)
    guardado, callados = json.dumps(estado), []
    for nombre, cambia in [*deriva_tablero.cambios(crudo), *PROPIOS]:
        ctx = _ctx(NOTAS)
        pide, ctx.estado = ctx.pedir, json.loads(guardado)
        ctx.pedir = lambda c, url, f=cambia, p=pide: f(p(c, url)) if c == clave else p(c, url)
        _, filas, _ = externo.lee_fuente(ext_minem.MINEM, ext_minem.emergencias, ctx)
        avisos = ext_abasto.agrega(ctx, filas)
        ahora = filas[0]["abasto"]
        VALIDA.validate(ahora)
        dicho = [m for m in avisos if m not in de_siempre] or ahora["emergencias"]["motivo"] or ahora["notas"]["motivo"]
        callados += [nombre] if ahora != antes and not dicho else []
    assert callados == []


# --- En el documento -----------------------------------------------------------------------------------------------------

def test_va_en_el_documento_sin_agregar_filas_y_no_sale_en_el_publico(tmp_path):
    from enso.tablero import ext_publico
    from tests.test_tablero_externo import corre, por_id, validar
    salida, doc = corre(tmp_path)
    assert salida == 0 and validar.validar("externo", doc) == []
    fila = por_id(doc)[ext_abasto.FILA]
    assert [p["id"] for p in fila["abasto"]["emergencias"]["lista"]] == list(ext_abasto.PRODUCTOS)
    assert len(json.dumps(fila["abasto"], ensure_ascii=False).encode()) < 6_000
    assert '"abasto"' not in json.dumps(ext_publico.parte(doc))


def test_el_contrato_rechaza_lo_que_haria_pasar_un_hueco_por_un_cero():
    abasto = arma()[0]
    for ruta, malo in ((("emergencias", "lista"), []), (("notas", "lista"), "s/d")):
        roto = json.loads(json.dumps(abasto))
        roto[ruta[0]][ruta[1]] = malo
        assert not VALIDA.is_valid(roto)


def test_dos_pedidos_por_corrida_y_ninguno_mas():
    pedidas, ctx = [], _ctx(NOTAS)
    pide = ctx.pedir
    filas = ext_minem.emergencias(ctx).indicadores
    ctx.pedir = lambda c, url: (pedidas.append((c, url)), pide(c, url))[1]
    ext_abasto.agrega(ctx, filas)
    assert [c for c, _ in pedidas] == [OSI, MIN] and all("abastecimiento" in u and "noticias" in u for _, u in pedidas)
