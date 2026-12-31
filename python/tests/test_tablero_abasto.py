"""Combustibles, GLP, gas natural y electricidad por separado (enso/tablero/ext_abasto.py).

Las normas son las 25 que dio la búsqueda del MINEM el 26 de diciembre de 2026 y lo esperado se leyó a mano en su texto. Los títulos de las notas son reales;
la respuesta que los envuelve está escrita aquí con la forma de la de las normas, porque la de OSINERGMIN no se pudo archivar desde donde se escribió esto.
"""

from __future__ import annotations

import gzip
import json
import re
import shutil
from datetime import date
from html import escape

import jsonschema
import pytest
from enso.tablero import ext_abasto, ext_minem, externo
from enso.tablero.ext_base import FuenteCaida, desde_iso, pedir_de
from tests.test_tablero_crisis import AHORA, _crudo, _ctx, _norma, leida_antes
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
    ctx.estado, pide = ctx.estado if estado is None else estado, ctx.pedir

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


def test_las_preventivas_no_suben_la_cuenta():
    p = productos(arma()[0])
    assert set(p["combustibles"]["dias"]["valores"]) == set(p["glp"]["dias"]["valores"]) == {0}


def test_en_dos_emergencias_solo_dice_la_causa_de_la_que_la_da():
    dice = {17: "ante el cierre de puertos por oleajes anómalos", 18: "ante la situación"}
    normas = [_norma(d, f"Declarar en emergencia el suministro de GLP en {donde} {dice[d]}") for d, donde in ((18, "Piura"), (17, "Ica"))]
    glp = ext_abasto.por_producto(normas, desde_iso("2026-12-20T00:00:00Z"))[1]
    assert [n["causa"] for n in glp["abiertas"]] == [None, "Puertos cerrados por oleaje"]


def test_la_norma_que_falta_se_avisa_con_su_nombre_y_solo_una_semana():
    assert [m for _, m in arma()[1]] == ["una norma del MINEM cambia una emergencia que la búsqueda no mostró empezar: 221-2026-MINEM/DGH"]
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
    ("Osinergmin supervisa restablecimiento del suministro eléctrico en Piura", ("electricidad",)),
    ("Osinergmin exige a Enosa reponer el servicio eléctrico", ("electricidad",)),
    ("Interrupción del suministro de energía en Ica", ("electricidad",)),
    ("Aseguran suministro de luz en Piura", ("electricidad",)),
    ("Osinergmin garantiza suministro de petróleo", ("combustibles",)),
    ("Desabastecimiento de gas en Arequipa", ("glp", "gas-natural")),  # «gas» a secas: puede ser cualquiera
    ("Osinergmin sanciona a empresa por suministro de combustible adulterado", ()),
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


def _suya(titulo: str, cuando: str, texto: str = "En Lima.") -> str:
    return _rss("osinergmin", (titulo, texto, cuando))


@pytest.mark.parametrize("cuando, sale", [("Fri, 25 Dec 2026 20:00:00 -0500", 0), ("Fri, 25 Dec 2026 19:00:00 -0500", 1),  # en Lima son las 19:30 del 25
                                          ("Fri, 11 Dec 2026 20:00:00 -0500", 1), ("Fri, 11 Dec 2026 19:00:00 -0500", 0)])
def test_una_nota_sale_desde_su_hora_y_por_catorce_dias(cuando, sale):
    notas = arma({OSI: _suya(CINCO, cuando), MIN: _suya(CINCO, cuando).replace("/osinergmin/", "/minem/")})[0]["notas"]
    assert len(notas["lista"]) == 2 * sale


def test_de_ocho_notas_salen_las_seis_mas_nuevas_y_se_dice_cuantas_no():
    ocho = [(f"Osinergmin supervisa abastecimiento de GLP, parte {k}", "En Lima.", f"Mon, 21 Dec 2026 {k + 8:02}:00:00 -0500") for k in range(8)]
    notas = arma({OSI: _rss("osinergmin", *ocho, (BALONES, "", "Tue, 22 Dec 2026 08:00:00 -0500")), MIN: _rss("minem", ("Otra cosa", "En Lima.", "Tue, 22 Dec 2026 08:00:00 -0500"))})[0]["notas"]
    assert [n["titulo"][-1] for n in notas["lista"]] == list("765432")
    assert notas["otras"] == 4  # dos de GLP que no entran, la de los balones y la del MINEM


def test_una_lectura_a_medias_no_borra_la_ultima_completa():
    estado = leida_antes()
    completa = arma(estado=estado)[0]["notas"]
    arma(ahora="2026-12-26T01:30:00Z", estado=estado, caidas=[OSI])
    luego = arma(ahora="2026-12-26T02:30:00Z", estado=estado, caidas=[OSI, MIN])[0]["notas"]
    assert (luego["lista"], luego["hasta"]) == (completa["lista"], AHORA)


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
    estado = leida_antes()
    antes = arma(estado=estado)[0]
    todo = ["minem-emergencias.xml", OSI, MIN]
    luego = arma(ahora="2026-12-27T00:30:00Z", estado=estado, caidas=todo)[0]
    for parte in ("emergencias", "notas"):
        assert (luego[parte]["lista"], luego[parte]["hasta"]) == (antes[parte]["lista"], AHORA) and luego[parte]["motivo"]
    pasado = arma(ahora="2026-12-29T01:30:00Z", estado=estado, caidas=todo)[0]
    assert [pasado[k]["lista"] for k in ("emergencias", "notas")] == [None, None]


def _entrada(crudo: str, cual: str) -> str:
    return next(i for i in re.findall(r"<item>.*?</item>", crudo, re.S) if cual in i)


def _rota(campo: str, valor: str) -> str:
    """Las normas archivadas, con un campo de la 040 (gas natural, 24 de diciembre) cambiado."""
    crudo = _crudo("minem-emergencias.xml")
    suya = _entrada(crudo, "040-2026")
    return crudo.replace(suya, re.sub(rf"<{campo}>.*?</{campo}>", f"<{campo}>{valor}</{campo}>", suya, flags=re.S))


def _sin(*cuales: str) -> str:
    crudo = _crudo("minem-emergencias.xml")
    for cual in cuales:
        crudo = crudo.replace(_entrada(crudo, cual), "")
    return crudo


@pytest.mark.parametrize("titulo", ["", "R" * 90])
def test_una_norma_con_el_titulo_roto_se_llama_como_dice_su_direccion_y_el_documento_sale(tmp_path, titulo):
    from tests.test_tablero_externo import corre, por_id, validar
    copia = tmp_path / "fuentes"
    shutil.copytree(FIXTURES, copia)
    (copia / "minem-emergencias.xml.gz").write_bytes(gzip.compress(_rota("title", titulo).encode()))
    salida, doc = corre(tmp_path, copia)
    assert salida == 0 and validar.validar("externo", doc) == []
    gas = por_id(doc)[ext_abasto.FILA]["abasto"]["emergencias"]["lista"][2]
    assert [n["norma"] for n in gas["abiertas"]] == ["040-2026-MINEM-VMH"]


def test_lo_que_no_cumple_el_contrato_no_llega_al_documento_y_se_dice_donde(monkeypatch):
    monkeypatch.setattr(ext_abasto, "nombre_de", lambda n: "")
    ctx = _ctx(NOTAS)
    filas = externo.lee_fuente(ext_minem.MINEM, ext_minem.emergencias, ctx)[1]
    ((codigo, dicho),) = ext_abasto.agrega(ctx, filas)
    assert codigo == "tablero-lector-roto" and "emergencias/lista/0/abiertas/0/norma" in dicho
    assert "abasto" not in filas[0] and filas[0]["valor"] == 2


@pytest.mark.parametrize("campo, valor", [("description", ""), ("pubDate", "ayer"), ("pubDate", "Thu, 24 Dec 2062 00:00:00 -0500")])
def test_la_primera_vez_que_llega_una_norma_rota_no_se_dice_que_no_hay_nada(campo, valor):
    abasto, avisos = arma({"minem-emergencias.xml": _rota(campo, valor)})
    assert abasto["emergencias"]["motivo"] == "no se entiende lo que dice una norma del MINEM: 040-2026-MINEM-VMH"
    assert "una norma del MINEM no se entiende: 040-2026-MINEM-VMH" in [m for _, m in avisos]


def test_desde_la_norma_sin_texto_ningun_cero_se_da_por_cierto():
    p = productos(arma({"minem-emergencias.xml": _rota("description", "")})[0])
    assert [en(p[k], "2026-12-23") for k in p] == [0, 0, 0, 0] and [en(p[k], "2026-12-24") for k in p] == [None] * 4


@pytest.mark.parametrize("roto", [_rota("description", ""), _rota("title", ""), _rota("pubDate", "ayer"), _sin("040-2026"), _sin("040-2026", "221-2026", "209-2026")])
def test_una_norma_que_ya_se_leyo_no_se_pierde_si_hoy_llega_rota_o_no_llega(roto):
    """La emergencia del gas natural sigue abierta en los dos sitios que la cuentan."""
    estado = leida_antes()
    antes = arma(estado=estado)[0]["emergencias"]["lista"]
    estado = json.loads(json.dumps(estado))  # como la guarda el robot entre dos corridas
    luego = arma({"minem-emergencias.xml": roto}, ahora="2026-12-26T01:30:00Z", estado=estado)[0]["emergencias"]
    assert (luego["lista"], luego["motivo"]) == (antes, None)


def _lee(estado: dict, ahora: str, crudo: str | None = None):
    ctx = _ctx({"minem-emergencias.xml": crudo} if crudo else None, ahora)
    ctx.estado = estado
    lectura = ext_minem.emergencias(ctx)
    return lectura.indicadores[0]["valor"], [m for _, m in lectura.avisos if "dejó de traer" in m]


def test_la_busqueda_que_deja_de_traer_normas_nuevas_se_avisa_y_la_cuenta_del_pais_no_baja():
    estado = leida_antes()
    assert _lee(estado, AHORA) == (2, [])
    assert _lee(estado, "2026-12-26T01:30:00Z", _sin("040-2026")) == (2, ["la búsqueda del MINEM dejó de traer normas que ya se leyeron: 040-2026-MINEM-VMH"])
    _lee(estado, "2027-01-03T00:30:00Z", _sin("040-2026"))
    assert _lee(estado, "2027-01-03T01:30:00Z", _sin("040-2026")) == (2, [])  # a la semana ya se dijo


def test_la_mas_vieja_que_ya_no_cabe_en_la_busqueda_se_guarda_sin_aviso():
    estado = leida_antes()
    _lee(estado, AHORA)
    assert _lee(estado, "2026-12-26T01:30:00Z", _sin("8742366-026-2026")) == (2, [])
    assert "8742366" in estado[ext_minem.MEMORIA]["normas"]


def test_si_la_busqueda_no_responde_un_plazo_que_vence_igual_se_cierra():
    estado = leida_antes()
    corta = _rss("minem", ("050-2026-MINEM/DM", "Declarar en emergencia el suministro de GLP en Piura por tres (3) días", "Fri, 25 Dec 2026 08:00:00 -0500")).replace("noticias", "normas-legales")
    assert [n["hasta"] for n in productos(arma({"minem-emergencias.xml": corta}, estado=estado)[0])["glp"]["abiertas"]] == ["2026-12-27"]
    luego = arma(ahora="2026-12-28T12:00:00Z", estado=estado, caidas=["minem-emergencias.xml"])[0]["emergencias"]
    assert luego["lista"][1]["abiertas"] == [] and luego["motivo"] == "no llegaron las normas del MINEM"


# --- La primera lectura, que no tiene con qué compararse -------------------------------------------------------------------

NORMAS, FILA_MINEM = "minem-emergencias.xml", {"minem-emergencias": [[ext_abasto.FILA, "transporte", "Emergencias abiertas", "declaratorias", {"nivel": "pais", "codigo": "PE", "nombre": "Perú"}, None]]}
SIN_EMERGENCIAS = _rss("minem", ("050-2026-MINEM/DM", "Aprobar el plan anual de suministro de información", "Fri, 25 Dec 2026 08:00:00 -0500"),
                       ("011-2026-MINEM/DM", "Designar a un representante", "Mon, 05 Oct 2026 08:00:00 -0500")).replace("noticias", "normas-legales")


def _cuenta(estado: dict, crudo: str, ahora: str = AHORA):
    """(la cifra ya publicada, su motivo, el bloque por producto) de una corrida, con lo que el robot guardó en las anteriores."""
    ctx = _ctx({**NOTAS, NORMAS: crudo}, ahora)
    ctx.estado = estado
    (fila,) = externo.lee_fuente(ext_minem.MINEM, ext_minem.emergencias, ctx)[1]
    ext_abasto.agrega(ctx, [fila])
    VALIDA.validate(fila["abasto"])
    return fila["valor"], fila["motivo"], fila["abasto"]["emergencias"]


def test_la_primera_lista_que_llega_sin_su_norma_mas_nueva_no_dice_cero():
    """La 040 es la única que abre la emergencia del gas natural. Sin ella la lista se ve bien formada, y contarla daría un cero en gas y una de menos en el país."""
    estado: dict = {}
    valor, motivo, porque = _cuenta(estado, _sin("040-2026"))
    assert (valor, porque["lista"]) == (None, None) and "primera lectura" in motivo and porque["motivo"] == motivo
    estado = json.loads(json.dumps(estado))
    valor, motivo, porque = _cuenta(estado, _crudo(NORMAS), "2026-12-26T01:30:00Z")
    assert (valor, motivo) == (2, None) and [n["norma"] for n in porque["lista"][2]["abiertas"]] == ["040-2026-MINEM-VMH"]


@pytest.mark.parametrize("crudo, dice", [(_crudo(NORMAS)[:20_000], "no devolvió su lista entera"), ("", "no devolvió su lista entera"), (_rss("minem"), "no trajo ninguna publicación")])
def test_si_la_primera_lista_llega_cortada_o_no_llega_no_se_sabe_y_se_dice_por_que(crudo, dice):
    valor, motivo, porque = _cuenta({"catalogo": FILA_MINEM}, crudo)
    assert (valor, porque["lista"], porque["motivo"]) == (None, None, "no llegaron las normas del MINEM") and dice in motivo


def test_una_lista_entera_y_sin_emergencias_es_un_cero_de_verdad():
    valor, motivo, porque = _cuenta(leida_antes(), SIN_EMERGENCIAS)
    assert (valor, motivo, porque["motivo"]) == (0, None, None) and [p["abiertas"] for p in porque["lista"]] == [[]] * 4
    assert all(set(p["dias"]["valores"]) == {0} for p in porque["lista"])


@pytest.mark.parametrize("horas, sabe", [(72, True), (73, False)])
def test_tras_mas_de_tres_dias_sin_leer_hace_falta_otra_lectura(horas, sabe):
    """Lo que salió en esos días puede faltar en la lista sin que se note, como en la primera."""
    estado = leida_antes(horas=horas)
    assert (_cuenta(estado, _crudo(NORMAS))[0] is not None) is sabe
    assert _cuenta(estado, _crudo(NORMAS), "2026-12-26T01:30:00Z")[0] == 2


def test_si_la_segunda_lectura_falla_la_primera_sigue_sin_confirmar():
    estado: dict = {}
    _cuenta(estado, _sin("040-2026"))
    valor, motivo, porque = _cuenta(estado, "", "2026-12-26T01:30:00Z")
    assert (valor, porque["lista"]) == (None, None) and "primera lectura" in motivo


def test_lo_que_guardo_el_robot_antes_de_llevar_esta_cuenta_se_da_por_confirmado():
    """La memoria que ya está en uso no trae «confirmada». Si la búsqueda falla justo después de cambiar el código, la cifra no desaparece."""
    estado = leida_antes()
    _cuenta(estado, _crudo(NORMAS))
    del estado[ext_minem.MEMORIA]["confirmada"]
    valor, motivo, porque = _cuenta(estado, "", "2026-12-26T01:30:00Z")
    assert valor == 2 and motivo.startswith("La última lectura") and porque["lista"][2]["abiertas"]


def test_sin_confirmar_las_que_se_hallaron_igual_salen_una_por_una():
    ctx = _ctx()
    ctx.estado = {}
    assert ext_minem.emergencias(ctx).indicadores[0]["valor"] is None
    assert {f["ambito"]["nombre"] for f in ext_minem.una_por_una(ctx).indicadores} == {"Arequipa", "Moquegua", "Tacna", "Perú"}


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
    estado = leida_antes()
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


# --- El registro de la corrida -------------------------------------------------------------------------------------------

def _resumen(cambios: dict | None = None, caidas=(), estado: dict | None = None) -> str:
    estado = leida_antes() if estado is None else estado
    abasto, _ = arma(cambios, estado=estado, caidas=caidas)
    ctx = _ctx()
    ctx.estado = estado
    return ext_abasto.resumen(ctx, [{"id": "otra"}, {"id": ext_abasto.FILA, "abasto": abasto}])


def test_el_registro_dice_cuanto_se_leyo_y_que_dias_no_se_saben():
    assert _resumen() == ("abastecimiento: 25 normas, de 2026-08-18 a 2026-12-24; combustibles 0 rigen de 1, 0 de 56 días sin saber; "
                          "glp 0 rigen de 1, 0 de 56 días sin saber; gas-natural 1 rigen de 1, 9 de 56 días sin saber; "
                          "electricidad 0 rigen de 0, 0 de 56 días sin saber; 2 notas y 1 fuera; falta: nada / nada")


def test_el_registro_no_llama_cero_a_las_notas_que_no_llegaron():
    dicho = _resumen(caidas=(OSI, MIN))
    assert "; sin notas; falta: nada / faltan las notas de OSINERGMIN (no responde (HTTP 503))" in dicho


def test_el_registro_dice_que_la_primera_lectura_no_se_puede_comprobar():
    dicho = _resumen(estado={})
    assert "; sin lista; 2 notas y 1 fuera; falta: es la primera lectura de las normas del MINEM" in dicho and " 0 rigen" not in dicho


def test_el_registro_dice_que_no_hay_bloque():
    assert ext_abasto.resumen(_ctx(), [{"id": ext_abasto.FILA}]) == "abastecimiento: sin bloque"
