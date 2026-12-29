"""Los lugares a donde va la ayuda en alimentos. Las respuestas son las cuatro búsquedas de gob.pe del 29 de diciembre de 2026, enteras."""

from pathlib import Path

import pytest

from enso.tablero import ext_alimentos
from enso.tablero.ext_base import Contexto, FuenteCaida, ListaAtrasada, desde_iso, pedir_de
from enso.tablero.ext_gobpe import entradas, identificador

ARCHIVO = pedir_de(Path(__file__).parent / "fixtures" / "tablero" / "ayuda")
AHORA = "2026-12-29T15:00:00Z"
#: Leídas enteras, una por una, antes de escribir la regla: las del 25 de noviembre en adelante que cuentan que hay alimentos para gente afectada.
SON = {"1492603", "1492141", "1492101", "1491807", "1491578", "1491349", "1491280", "1491001", "1490886", "1490098", "1490051", "1489590", "1489062", "1489058",
       "1488445", "1488268", "1487730", "1487257", "1487239", "1487102", "1486918", "1486581", "1486517", "1485672", "1483278", "1483043", "1482182", "1482129", "1484404"}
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


def test_elige_las_notas_que_una_persona_eligio():
    todas = notas()
    elige = {c for c, n in todas.items() if ext_alimentos.lleva_alimentos(n["titulo"], n["texto"])}
    assert len(todas) > len(SON & set(todas)) + 10, "la prueba necesita también notas que no son"
    assert elige == (SON - SE_ESCAPA) & set(todas)


@pytest.mark.parametrize("titulo, texto", [
    ("Midis inicia entrega de kits de cocina a comedores en Piura", "Ante el fenómeno El Niño, entregó utensilios a los comedores."),
    ("INDECI movilizó donaciones no alimentarias a Piura", "Botas y frazadas para las familias afectadas por la emergencia."),
    ("PAE verifica los alimentos del servicio escolar 2027", "El desayuno escolar llegará a tiempo a las escuelas de Puno."),
])
def test_lo_que_no_es_comida_para_afectados_no_cuenta(titulo, texto):
    assert not ext_alimentos.lleva_alimentos(titulo, texto)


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
    assert "no dónde falta comida" in lectura.detalle and lectura.indicadores[0]["nivel"] is None


def test_un_mes_despues_ya_no_cuentan():
    assert ext_alimentos.ayuda(contexto("2027-01-29T15:00:00Z")).indicadores[0]["valor"] == 0
    assert ext_alimentos.ayuda(contexto("2027-01-23T04:00:00Z")).indicadores[0]["valor"] == 4, "Castilla, Montero, Mórrope y Tambogrande"


def test_si_solo_nombra_el_departamento_se_dice_el_departamento():
    assert ext_alimentos.lugares("INDECI envía más de 5 toneladas de donaciones a Huancavelica", "Van desde Lima por tierra.") == ["09"]
    assert ext_alimentos.lugares("Midis entregará canastas", "Son para las familias afectadas.") == []


def test_un_lugar_de_otro_departamento_que_nombra_el_texto_no_cuenta():
    assert ext_alimentos.lugares("INDECI envía víveres a Huancavelica", "Salieron del almacén del distrito de San Borja, en Lima, para el distrito de Ascensión.") == ["090118"]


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
