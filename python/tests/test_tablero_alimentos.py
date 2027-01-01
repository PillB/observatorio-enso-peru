"""Los lugares a donde va la ayuda en alimentos. Las respuestas son las cuatro búsquedas de gob.pe del 29 de diciembre de 2026, enteras."""

import gzip
import json
from pathlib import Path

import pytest

from enso.tablero import ext_alimentos
from enso.tablero.ext_base import Contexto, FuenteCaida, ListaAtrasada, desde_iso, pedir_de
from enso.tablero.ext_gobpe import entradas, identificador

CARPETA = Path(__file__).parent / "fixtures" / "tablero" / "ayuda"
ARCHIVO = pedir_de(CARPETA)
AHORA = "2026-12-29T15:00:00Z"
#: Leídas una por una: las del 25 de noviembre en adelante que cuentan que hay alimentos para gente afectada.
SON = {"1492603", "1492141", "1492101", "1491807", "1491578", "1491349", "1491280", "1491001", "1490886", "1490098", "1490051", "1489590", "1489062", "1489058",
       "1488445", "1488268", "1487730", "1487257", "1487239", "1487102", "1486918", "1486581", "1486517", "1485672", "1483278", "1483043", "1482182", "1482129", "1484404", "1482731"}
#: La que la regla no ve: un discurso de diez mil letras que nombra las canastas a la mitad, sin decir dónde.
SE_ESCAPA = {"1484404"}


def contexto(ahora: str = AHORA, **cambia):
    def pedir(clave: str, url: str) -> bytes:
        cambio = cambia.get(clave.removesuffix(".xml").replace("-", "_"))
        if cambio:
            raise cambio
        return ARCHIVO(clave, url)
    return Contexto(desde_iso(ahora), pedir, {})


def notas() -> dict:
    ctx = contexto()
    return {identificador(n["enlace"]): n for i, t in ext_alimentos.BUSQUEDAS
            for n in entradas(ctx, f"alimentos-{i}-{t}.xml", "", i) if n["hora"] >= desde_iso("2026-11-25T00:00:00Z")}


def guardadas(archivo: str) -> dict:
    """Notas de otras búsquedas y de otros años, con lo que dijo quien las leyó. Los nombres de personas que no son autoridades se quitaron."""
    return json.loads(gzip.decompress((CARPETA / archivo).read_bytes()))


def errores(notas: dict) -> tuple[set, set]:
    """(las que la regla no ve, las que elige sin serlo)."""
    elige = {c for c, n in notas.items() if ext_alimentos.lleva_alimentos(n["titulo"], n["texto"], n["enlace"].split("/")[4])}
    son = {c for c, n in notas.items() if n["alimentosParaAfectados"]}
    return son - elige, elige - son


def test_elige_las_notas_que_una_persona_eligio():
    todas = {c: {**n, "alimentosParaAfectados": c in SON} for c, n in notas().items()}
    assert len(todas) > len(SON & set(todas)) + 10, "la prueba necesita también notas que no son"
    assert errores(todas) == (SE_ESCAPA, set())


def test_en_notas_que_no_se_usaron_para_ajustarla_ve_21_de_23():
    """Las etiquetas se escribieron antes de pasar la regla, y la regla no se cambió por lo que falló aquí. Cambiarla mirando estas notas obliga a
    pasarlas a las de ajuste y a apartar otras."""
    apartadas = guardadas("apartadas.json.gz")
    assert sum(n["alimentosParaAfectados"] for n in apartadas.values()) == 23 and len(apartadas) == 174
    assert not set(apartadas) & (set(guardadas("ajuste.json.gz")) | set(notas())), "una nota apartada no puede estar entre las de ajuste"
    faltan, sobran = errores(apartadas)
    assert faltan == {"734146", "1135517"}
    assert sobran == {"573581", "728064", "899118", "1156351", "1459261"}


def test_en_las_notas_de_ajuste_no_empeora():
    faltan, sobran = errores(guardadas("ajuste.json.gz"))
    assert faltan == {"565130", "1373024"}
    assert sobran == {"1131725", "1145713", "1467407", "1468597", "302886", "840879", "1430368", "1430674", "1447544"}


@pytest.mark.parametrize("institucion, titulo, texto", [
    ("midis", "Midis inicia entrega de kits de cocina a comedores en Piura", "Ante el fenómeno El Niño, entregó utensilios a los comedores."),
    ("indeci", "INDECI movilizó donaciones no alimentarias a Piura", "Botas y frazadas para las familias afectadas por la emergencia."),
    ("indeci", "INDECI brinda recomendaciones de preparación ante la visita del papa León XIV al Perú",
     "Ante un sismo, se debe mantener la calma. También se recomienda llevar agua en botella descartable, alimentos ligeros, gorro y bloqueador solar."),
    ("pae", "PAE verifica los alimentos del servicio escolar 2027", "El desayuno escolar llegará a tiempo a las escuelas de Puno."),
])
def test_lo_que_no_es_comida_para_afectados_no_cuenta(institucion, titulo, texto):
    assert not ext_alimentos.lleva_alimentos(titulo, texto, institucion)


def test_la_misma_frase_cuenta_en_el_indeci_y_en_el_midis_solo_con_los_afectados_cerca():
    titulo, texto = "Entregan víveres en Piura", "Hay lluvias en la región. El ministro saludó. Llegaron a las familias damnificadas."
    assert ext_alimentos.lleva_alimentos(titulo, texto, "indeci")
    assert not ext_alimentos.lleva_alimentos(titulo, texto, "midis")
    assert ext_alimentos.lleva_alimentos(titulo, "Llegaron a las familias damnificadas.", "midis")
    assert not ext_alimentos.lleva_alimentos("Entregan víveres en las escuelas de Piura", "Llegaron a las familias damnificadas.", "midis")


def test_los_lugares_son_los_que_nombran_las_notas():
    """Escritos a mano, con el distrito que se lee en cada nota."""
    ctx = contexto()
    (pais,), sueltos = ext_alimentos.ayuda(ctx).indicadores, ext_alimentos.lugar_por_lugar(ctx).indicadores
    assert {i["ambito"]["nombre"] for i in sueltos} == {
        "Nuevo Chimbote", "Ascensión", "Mórrope", "Castilla", "Montero", "Tambo Grande", "Veintiseis de Octubre", "Sapillica", "Chulucanas", "Marcavelica",
        "Tumbes", "La Cruz", "Zarumilla", "Aguas Verdes"}
    assert pais["valor"] == len(sueltos) == 14
    assert {i["ambito"]["nivel"] for i in sueltos} == {"distrito"}


def test_de_cada_lugar_queda_su_nota_mas_nueva_con_su_enlace():
    ctx = contexto()
    ext_alimentos.ayuda(ctx)
    (tambogrande,) = [i for i in ext_alimentos.lugar_por_lugar(ctx).indicadores if i["ambito"]["codigo"] == "200114"]
    assert "/1492603-" in tambogrande["enlace"] and tambogrande["datosHasta"].startswith("2026-12-28")


def test_no_se_dice_que_falte_comida_ni_que_sobre():
    lectura = ext_alimentos.ayuda(contexto())
    assert lectura.detalle.endswith("Dicen a dónde va la ayuda") and lectura.indicadores[0]["nivel"] is None


def test_la_nota_dice_cuantas_de_las_leidas_a_mano_entraron():
    """Las del último mes que una persona eligió, sin la que la regla no ve."""
    del_mes = [c for c, n in notas().items() if c in SON - SE_ESCAPA and n["hora"] >= desde_iso("2026-11-29T15:00:00Z")]
    assert ext_alimentos.ayuda(contexto()).detalle.startswith(f"{len(del_mes)} notas oficiales")


def test_un_mes_despues_ya_no_cuentan():
    assert ext_alimentos.ayuda(contexto("2027-01-29T15:00:00Z")).indicadores[0]["valor"] == 0
    assert ext_alimentos.ayuda(contexto("2027-01-23T04:00:00Z")).indicadores[0]["valor"] == 4, "Castilla, Montero, Mórrope y Tambogrande"


def test_si_solo_nombra_el_departamento_se_dice_el_departamento():
    assert ext_alimentos.lugares("INDECI envía más de 5 toneladas de donaciones a Huancavelica", "Van desde Lima por tierra.") == ["09"]
    assert ext_alimentos.lugares("Midis entregará canastas", "Son para las familias afectadas.") == []


def test_un_lugar_de_otro_departamento_que_nombra_el_texto_no_cuenta():
    assert ext_alimentos.lugares("INDECI envía víveres a Huancavelica", "Salieron del almacén del distrito de San Borja, en Lima, para el distrito de Ascensión.") == ["090118"]


def test_cada_departamento_del_titulo_queda_aunque_solo_uno_diga_su_distrito():
    assert ext_alimentos.lugares("INDECI envía víveres a Piura y Lambayeque",
                                 "Para el distrito de Tambo Grande en Piura y las familias de Lambayeque.") == ["14", "200114"]


def test_un_departamento_solo_se_lista_y_con_un_distrito_suyo_no_se_repite():
    solo = {"titulo": "INDECI envía víveres a Huancavelica", "texto": "", "hora": desde_iso("2026-12-18T00:00:00Z")}
    distrito = {**solo, "titulo": "INDECI entrega víveres en el distrito de Ascensión, Huancavelica"}
    assert set(ext_alimentos._por_lugar([solo])) == {"09"}
    assert set(ext_alimentos._por_lugar([solo, distrito])) == {"090118"}


def test_si_falla_una_busqueda_no_se_publica_una_cuenta_a_medias():
    ctx = contexto(alimentos_indeci_donaciones=FuenteCaida("no respondió a tiempo"))
    with pytest.raises(FuenteCaida):
        ext_alimentos.ayuda(ctx)
    with pytest.raises((FuenteCaida, ListaAtrasada)):
        ext_alimentos.lugar_por_lugar(ctx)


# --- La historia por periodos -------------------------------------------------------------------------------------------

def _rss(institucion: str, *notas: tuple) -> bytes:
    """Una búsqueda de gob.pe con notas (número, día, título); la hora es el mediodía de Lima."""
    items = "".join(f"<item><title>{t}</title><description>Para las familias damnificadas.</description><link>https://www.gob.pe/institucion/{institucion}/noticias/{n}-x</link>"
                    f"<pubDate>{desde_iso(dia + 'T17:00:00Z'):%a, %d %b %Y %H:%M:%S} +0000</pubDate></item>" for n, dia, t in notas)
    return f"<rss><channel>{items}</channel></rss>".encode()


VIEJA = (1, "2026-10-20", "Sesión de trabajo")  # hasta aquí llega la búsqueda


def periodos(ahora: str, *indeci: tuple, estado: dict | None = None, desde: tuple = VIEJA) -> tuple[dict, dict]:
    """Los periodos con esas notas del INDECI; las otras búsquedas no traen ninguna que cuente. Devuelve también la memoria."""
    ctx = contexto(ahora)
    ctx.estado = estado or {}
    ctx.pedir = lambda clave, url: _rss(clave.split("-")[1], *(indeci if clave == "alimentos-indeci-alimentos.xml" else ()), desde)
    return ext_alimentos.ayuda(ctx).indicadores[0]["periodos"], ctx.estado


def test_en_cada_periodo_se_cuentan_otra_vez_los_lugares_leidos_a_mano():
    """Contados a mano en las notas guardadas. En diciembre están los 14 distritos; en noviembre se suman la ciudad de Piura y Junín (entero)."""
    p = ext_alimentos.ayuda(contexto()).indicadores[0]["periodos"]
    assert p == {"temporada": {"valor": 16, "desde": "2026-11-01", "hasta": "2026-12-29"},
                 "mes": {"valor": 14, "desde": "2026-12-02", "hasta": "2026-12-29"},
                 "semana": {"valor": 6, "desde": "2026-12-23", "hasta": "2026-12-29"}}


def test_un_lugar_con_dos_notas_cuenta_una_vez_y_los_bordes_son_dias_de_lima():
    p, _ = periodos("2026-12-29T15:00:00Z", (9, "2026-12-23", "INDECI entrega víveres en el distrito de Ascensión, Huancavelica"),
                    (8, "2026-12-22", "INDECI entrega víveres en el distrito de Sapillica, Piura"), (7, "2026-12-02", "INDECI entrega víveres en el distrito de Ascensión, Huancavelica"),
                    (6, "2026-12-01", "INDECI entrega víveres en Tumbes"), (5, "2026-11-01", "INDECI entrega víveres en Cusco"), (4, "2026-10-31", "INDECI entrega víveres en Puno"))
    assert [p[k]["valor"] for k in ("semana", "mes", "temporada")] == [1, 2, 4]
    # a las 11 de la noche del 28 en Lima ya es 29 en UTC: la semana sigue siendo la del 28
    assert periodos("2026-12-29T04:00:00Z")[0]["semana"] == {"valor": 0, "desde": "2026-12-22", "hasta": "2026-12-28"}


def test_un_departamento_no_se_repite_si_el_distrito_salio_en_el_mismo_periodo():
    p, _ = periodos("2026-12-29T15:00:00Z", (9, "2026-12-28", "INDECI envía víveres a Huancavelica"),
                    (8, "2026-12-10", "INDECI entrega víveres en el distrito de Ascensión, Huancavelica"))
    assert (p["semana"]["valor"], p["mes"]["valor"]) == (1, 1)


CUSCO, TUMBES = (5, "2026-11-10", "INDECI entrega víveres en Cusco"), (6, "2026-12-20", "INDECI entrega víveres en Tumbes")


def test_lo_que_la_busqueda_ya_no_trae_sale_de_la_memoria():
    _, estado = periodos("2026-12-21T15:00:00Z", TUMBES, CUSCO)
    corta = (2, "2026-12-19", "Sesión de trabajo")
    p, estado = periodos("2026-12-22T15:00:00Z", TUMBES, estado=estado, desde=corta)
    assert p["temporada"] == {"valor": 2, "desde": "2026-11-01", "hasta": "2026-12-22"}
    # y lo que todavía trae se vuelve a leer: si la nota se retiró o la regla cambió, deja de contar
    assert periodos("2026-12-22T16:00:00Z", estado=estado, desde=corta)[0]["temporada"]["valor"] == 1


def test_sin_memoria_o_con_un_hueco_es_un_minimo_y_dice_desde_cuando():
    corta = (2, "2026-12-19", "Sesión de trabajo")
    minimo = {"valor": 1, "desde": "2026-12-20", "hasta": "2026-12-29", "minimo": True}
    p, _ = periodos("2026-12-29T15:00:00Z", TUMBES, desde=corta)
    assert (p["temporada"], p["mes"]) == (minimo, minimo) and "minimo" not in p["semana"]
    _, vieja = periodos("2026-12-10T15:00:00Z", CUSCO)  # entre el 10 y el 20 nadie leyó: lo de antes no se junta
    assert periodos("2026-12-29T15:00:00Z", TUMBES, estado=vieja, desde=corta)[0]["temporada"] == minimo


def test_la_historia_empieza_donde_llegan_las_cuatro_busquedas():
    ctx = contexto()
    ctx.pedir = lambda clave, url: _rss(clave.split("-")[1], (2, "2026-12-19" if "canastas" in clave else "2026-10-20", "Sesión de trabajo"))
    assert ext_alimentos.ayuda(ctx).indicadores[0]["periodos"]["mes"]["desde"] == "2026-12-20"


@pytest.mark.parametrize("ahora_dice, cuenta", [("INDECI entrega víveres en Cusco y Tumbes", 2), ("INDECI recomienda llevar víveres a la feria de Cusco", 0)])
def test_una_nota_que_otra_busqueda_todavia_trae_se_vuelve_a_leer(ahora_dice, cuenta):
    """La del PAE ya llega solo al 19 de diciembre y la del INDECI trae todavía la nota de noviembre: vale lo que dice hoy, no lo guardado."""
    _, estado = periodos("2026-12-28T15:00:00Z", CUSCO)
    ctx = contexto()
    ctx.estado = estado
    ctx.pedir = lambda clave, url: _rss("pae", (2, "2026-12-19", "Sesión de trabajo")) if "canastas" in clave else _rss(clave.split("-")[1], (5, "2026-11-10", ahora_dice), VIEJA)
    assert ext_alimentos.ayuda(ctx).indicadores[0]["periodos"]["temporada"] == {"valor": cuenta, "desde": "2026-11-01", "hasta": "2026-12-29"}


def test_sin_memoria_no_cuenta_lo_que_una_sola_busqueda_trae_de_antes():
    ctx = contexto()
    ctx.pedir = lambda clave, url: _rss("pae", (2, "2026-12-19", "Sesión de trabajo")) if "canastas" in clave else _rss(clave.split("-")[1], CUSCO, VIEJA)
    assert ext_alimentos.ayuda(ctx).indicadores[0]["periodos"]["temporada"] == {"valor": 0, "desde": "2026-12-20", "hasta": "2026-12-29", "minimo": True}
