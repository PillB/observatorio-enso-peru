"""Fallecidos por lluvias y huaicos, de los reportes del COEN. Los textos son de nueve reportes reales del 24 al 28 de diciembre de
2026, cortados antes de la lista de víctimas; los valores esperados se leyeron en los PDF, no en el lector."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from enso.tablero import ext_coen, ext_coen_noviembre, ext_corte, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso, pedir_de
from tests.test_tablero_externo import validar

COEN = Path(__file__).resolve().parent / "fixtures/tablero/externo-coen"
AHORA = "2026-12-29T00:30:00Z"
INDICE = json.loads((COEN / "coen-indice.json").read_text())


@pytest.fixture(autouse=True)
def _solo_el_coen(monkeypatch):
    """Aquí se prueba el lector de los reportes; lo anterior a ellos, en ``test_tablero_coen_noviembre``."""
    monkeypatch.setattr(ext_coen_noviembre, "datos", lambda: {"hechos": [], "aparte": []})


NUMEROS = [re.search(r"(1[78]\d{3})", e["url"])[1] for e in INDICE["entries"] if re.search(r"(1[78]\d{3})", e["url"])]


def clave(numero: str) -> str:
    return next(f"coen/{e['file'].rpartition('/')[2]}" for e in INDICE["entries"] if numero in e["url"])


def crudo(numero: str) -> str:
    return pedir_de(COEN)(clave(numero), "").decode()


def lee(cambios: dict | None = None, ahora: str = AHORA, estado: dict | None = None, historia: dict | None = {}):  # noqa: B006 (no se cambia)
    """``historia``: los reportes que hubo antes en la rama. Con ``None``, el robot todavía no tiene esa lista."""
    pedidos, estado = [], {} if estado is None else estado
    if historia is not None:
        estado.setdefault(ext_coen.HISTORIA, dict(historia))

    def pedir(k, url):
        pedidos.append(k)
        r = (cambios or {}).get(k)
        if isinstance(r, Exception):
            raise r
        return r if r is not None else pedir_de(COEN)(k, url)
    lectura = ext_coen.lee(Contexto(desde_iso(ahora), pedir, estado))
    return {i["id"]: i["valor"] for i in lectura.indicadores}, lectura, pedidos


def test_cuenta_por_pais_departamento_y_distrito_cada_emergencia_una_vez():
    v, lectura, _ = lee()
    son = {"fallecidos-huaicos:PE": 90, "fallecidos-huaicos:21": 64, "fallecidos-huaicos:210309": 64, "fallecidos-huaicos:09": 25,
           "fallecidos-huaicos:200208": 1, "fallecidos-lluvias:PE": 3, "fallecidos-lluvias:200110": 2, "fallecidos-lluvias:200208": 1,
           "desaparecidos-huaicos:PE": 44, "desaparecidos-lluvias:PE": 0, "damnificados-lluvias:24": 356,
           "heridos-huaicos:21": 58}  # el reporte 18 corrige los 60 del 12
    assert {k: v[k] for k in son} == son and not lectura.avisos


def test_por_distrito_van_solo_fallecidos_y_desaparecidos():
    v, _, _ = lee()
    assert not [k for k in v if k.startswith(("heridos", "damnificados", "afectados")) and len(k.partition(":")[2]) == 6]


def test_dice_que_es_un_minimo_y_desde_cuando():
    _, lectura, _ = lee()
    con_dia = {i["id"] for i in lectura.indicadores if i["id"].startswith("viviendas") and not i["id"].endswith(":PE")}
    assert all(i["nombre"].startswith("Al menos: ") for i in lectura.indicadores)
    assert {i["id"] for i in lectura.indicadores if not i["nombre"].endswith("desde el 24/12")} == con_dia
    assert lectura.datos_hasta == desde_iso("2026-12-28T20:10:00Z")


def test_viviendas_destruidas_por_lugar_con_el_dia_de_su_reporte():
    """Leídas en el cuadro de cada PDF. Las inhabitables y las afectadas van en otra columna y no se suman: Ascensión tiene 11 y 5."""
    _, lectura, _ = lee()
    son = {i["id"].removeprefix("viviendas-destruidas-"): (i["valor"], i["nombre"].rpartition("del COEN ")[2])
           for i in lectura.indicadores if i["unidad"] == "viviendas"}
    assert son == {"huaicos:PE": (110, "desde el 24/12"), "huaicos:09": (50, "del 24/12"), "huaicos:090118": (50, "del 24/12"),
                   "huaicos:20": (41, "del 24/12"), "huaicos:200208": (41, "del 24/12"),
                   "huaicos:21": (19, "del 28/12"), "huaicos:210309": (19, "del 28/12"),  # dos reportes de San Gabán, una vez
                   "lluvias:PE": (3, "desde el 24/12"), "lluvias:24": (3, "del 26/12"), "lluvias:240101": (1, "del 26/12"),
                   "lluvias:240301": (2, "del 26/12")}
    assert {i["unidad"] for i in lectura.indicadores if not i["id"].startswith("viviendas")} == {"personas"}


def test_dos_emergencias_de_un_distrito_dicen_los_dos_dias_y_sin_distrito_vale_el_departamento():
    def de(hora, lugares):
        return {**r(hora=hora, total={"viviendas-destruidas": 4}), "lugares": lugares}
    dias = ext_coen._dias_viviendas([de("2026-12-29T02:00:00Z", {"210309": {"viviendas-destruidas": 4}}), de("2026-12-27T12:00:00Z", {"210309": {"viviendas-destruidas": 4}}),
                                     de("2026-12-26T12:00:00Z", {"": {"viviendas-destruidas": 4}, "210301": {"fallecidos": 1}})])
    assert {k[2]: v.rpartition("del ")[2] for k, v in dias.items()} == {"21": "26/12, 27/12, 28/12", "210309": "27/12, 28/12"}


def test_un_incendio_no_es_una_lluvia():
    assert ext_coen.lee_reporte(crudo("17839")) is None
    assert "17839" not in str(lee()[2]) and clave("17839") not in lee()[2]


def test_las_victimas_ni_se_leen_ni_se_guardan():
    lista = ("\n         Persona Fallecida\n         Actualizado al 14 de diciembre de 2026, a las 11:50 horas\n"
             "           N°     Apellidos y Nombres            Edad Sexo Lugar / Dirección de fallecimiento    Fuente\n"
             "           1     PERSONA DE PRUEBA       90    F          Sector Pampa Verde         COES MININTER\n")
    estado: dict = {}
    v, _, _ = lee({clave("17814"): (crudo("17814") + lista).encode()}, estado=estado)
    assert v["fallecidos-huaicos:200208"] == 1
    assert "PRUEBA" not in json.dumps(estado).upper()


def test_un_reporte_leido_no_se_vuelve_a_bajar_y_lo_que_falto_si():
    estado: dict = {}
    v, lectura, _ = lee({clave("17810"): FuenteCaida("no respondió")}, estado=estado)
    assert v["fallecidos-huaicos:PE"] == 65 and "1 reportes del COEN no llegaron" in lectura.avisos[0][1]
    v, _, pedidos = lee(estado=estado)
    assert v["fallecidos-huaicos:PE"] == 90 and pedidos == ["coen-indice", clave("17810")]


#: Los cuatro que se perdían de los 71 del 24 al 28 de diciembre: el final de su dirección, su título tal como sale del PDF y el que se guarda.
TITULOS = [
    ("INUNDACION-POR-SATURACION-DEL-SUELO-EN-EL-DISTRITO-DE-VILLA-MARIA-DEL-TRIUNFO-LIMA-1", " INUNDACIÓN POR SATURACIÓN DEL\n SUELO PARA DRENAJE (PLUVIAL) EN EL\n"
     " DISTRITO DE VILLA MARÍA DEL TRIUNFO\n   - LIMA", "inundacion por saturacion del suelo para drenaje (pluvial) en el distrito de villa maria del triunfo - lima"),
    ("INUNDACION-POR-SATURACION-DE-SUELO-PARA-DRENAJE-EN-EL-DISTRITO-DE-PIURA-PIURA-18", "  INUNDACIÓN POR SATURACIÓN DE\n   SUELO PARA DRENAJE EN EL DISTRITO\n"
     "     DE PIURA - PIURA", "inundacion por saturacion de suelo para drenaje en el distrito de piura - piura"),
    ("LLUVIAS-INTENSAS-EN-EL-DISTRITO-DE-LURIGANCHO-CHOSICA-LIMA", "    LLUVAS INTENSAS EN EL DISTRITO DE\n       LURIGANCHO CHOSICA - LIMA",
     "lluvas intensas en el distrito de lurigancho chosica - lima"),
    ("LLUVIAS-INTENSAS-EN-EL-DISTRITO-DE-TAMBOGRANDE-PIURA-1", "     EROSIÓN EN EL DISTRITO DE\n       TAMBOGRANDE - PIURA", "erosion en el distrito de tambogrande - piura"),
]


@pytest.mark.parametrize("direccion, titulo, queda", TITULOS)
@pytest.mark.parametrize("aire", ["\n\n", ""], ids=["con espacio", "pegado"])
def test_un_titulo_partido_o_sin_el_peligro_no_pierde_el_reporte(direccion, titulo, queda, aire):
    t = f"\n REPORTE COMPLEMENTARIO N.º 17892 - 27/12/2026 / COEN - INDECI / 13:15 HORAS\n    (Reporte N.º 18)\n{aire}{titulo}\n1. HECHOS:\n"
    leido = ext_coen.lee_reporte(t, f"https://portal.indeci.gob.pe/wp-content/uploads/2026/12/REPORTE-{direccion}.pdf")
    assert (leido["grupo"], leido["titulo"]) == ("lluvias", queda)


def test_el_peligro_del_reporte_manda_sobre_el_de_su_direccion_y_sin_ninguno_se_avisa():
    assert ext_coen.lee_reporte(crudo("17810"), "https://x/LLUVIAS-INTENSAS-EN-EL-DISTRITO.pdf")["grupo"] == "huaicos"
    assert "en 2 reportes del COEN no se reconoció el peligro" in ext_coen._avisos([], {"a": {"grupo": None}, "b": {"grupo": None}, "c": r()})[0][1]


OTRA = {"id": "otra:PE", "nombre": "Otra", "valor": 1, "datosHasta": "2026-12-29T12:00:00Z"}


@pytest.fixture
def sin_memoria(monkeypatch):
    """La memoria se perdió el 29 por la mañana: {corte: con los 90 fallecidos del 28, estado: lo leído, parte: sus filas sin los últimos 3}."""
    corte: dict = {}
    assert ext_corte.congela(corte, lee()[1].indicadores, desde_iso("2026-12-28T12:30:00Z"))
    estado: dict = {}
    with monkeypatch.context() as m:
        m.setattr(ext_coen, "POR_CORRIDA", 5)
        parte = lee(ahora="2026-12-29T12:30:00Z", estado=estado)[1].indicadores
    return {"corte": corte, "estado": estado, "parte": parte}


def test_mientras_falten_reportes_cada_fila_lo_dice(sin_memoria):
    assert sin_memoria["parte"] and all(i["nombre"].startswith("Al menos (faltan 3 reportes por leer): ") for i in sin_memoria["parte"])


def test_una_cuenta_a_medias_no_se_compara_con_ayer_ni_sirve_para_comparar_manana(sin_memoria):
    """Contra los 90 de ayer, sus fallecidos parecerían bajar, y al día siguiente, subir."""
    corte, parte, hoy = sin_memoria["corte"], sin_memoria["parte"], desde_iso("2026-12-29T12:30:00Z")
    ext_corte.compara(corte, parte, hoy)
    assert {i["id"] for i in parte if i["anterior"]} == set()
    assert ext_corte.congela(corte, [*parte, OTRA], hoy) and list(corte["cortes"]["2026-12-29"]) == ["otra:PE"]


def test_leidos_todos_se_compara_otra_vez(sin_memoria):
    todo = lee(ahora="2026-12-29T13:30:00Z", estado=sin_memoria["estado"])[1].indicadores
    ext_corte.compara(sin_memoria["corte"], todo, desde_iso("2026-12-29T13:30:00Z"))
    huaicos = next(i for i in todo if i["id"] == "fallecidos-huaicos:PE")
    assert (huaicos["valor"], huaicos["anterior"]["valor"]) == (90, 90) and huaicos["nombre"].startswith("Al menos: ")


def test_uno_que_no_llega_tambien_falta_y_uno_de_otro_lector_no(monkeypatch):
    estado: dict = {}
    _, lectura, _ = lee({clave("17810"): FuenteCaida("no respondió")}, estado=estado)
    assert all(i["nombre"].startswith("Al menos (falta 1 reporte por leer): ") for i in lectura.indicadores)
    lee(estado=estado)
    monkeypatch.setattr(ext_coen, "lector", lambda: "otra")
    monkeypatch.setattr(ext_coen, "POR_CORRIDA", 2)
    assert all(i["nombre"].startswith("Al menos: ") for i in lee(estado=estado)[1].indicadores), "la lectura anterior sigue contando"


@pytest.mark.parametrize("ahora, dice, compara", [
    ("2026-12-31T12:29:59Z", "Al menos (falta 1 reporte por leer): ", False), ("2026-12-31T12:30:00Z", "Al menos (falta 1 reporte que no llegó): ", True)])
def test_un_reporte_que_nunca_llega_no_quita_la_comparacion_para_siempre(ahora, dice, compara):
    """Los dos días cuentan desde la primera vez que se pidió. Se sigue pidiendo y, si llega, el nombre vuelve al de siempre."""
    roto, estado = {clave("17810"): FuenteCaida("no respondió")}, {}
    lee(roto, ahora="2026-12-29T12:30:00Z", estado=estado)
    _, lectura, _ = lee(roto, ahora=ahora, estado=estado)
    assert lectura.indicadores and all(i["nombre"].startswith(dice) for i in lectura.indicadores)
    assert ext_corte._comparable(lectura.indicadores[0]) == compara
    assert all(i["nombre"].startswith("Al menos: ") for i in lee(ahora=ahora, estado=estado)[1].indicadores) and estado[ext_coen.NO_LLEGAN] == {}


def test_uno_perdido_y_otro_por_leer_siguen_siendo_una_cuenta_a_medias():
    assert [ext_coen._al_menos(*x) for x in ((1, 1), (0, 2), (0, 0))] == ["Al menos (faltan 2 reportes por leer)", "Al menos (faltan 2 reportes que no llegaron)", "Al menos"]


def test_baja_por_partes_y_lo_dice(monkeypatch):
    monkeypatch.setattr(ext_coen, "POR_CORRIDA", 5)
    estado: dict = {}
    _, lectura, pedidos = lee(estado=estado)
    assert ("tablero-edicion-pendiente", "quedan 3 reportes del COEN para la corrida siguiente") in lectura.avisos and len(pedidos) == 6
    assert not lee(estado=estado)[1].avisos


def test_si_el_ultimo_cuadro_no_se_entiende_vale_el_anterior():
    roto = crudo("17922").replace("DIST. SAN GABÁN        52          64            58        44", "DIST. SAN GABÁN        52          64            58        44        9")
    assert roto != crudo("17922")
    v, _, _ = lee({clave("17922"): roto.encode()})
    assert (v["fallecidos-huaicos:21"], v["heridos-huaicos:21"]) == (64, 60)
    _, lectura, _ = lee({clave("17922"): roto.encode(), clave("17841"): roto.encode()})
    assert lectura.censo[0] - lectura.censo[1] == 1 and "no se entendió el cuadro de 1 emergencias: huaico" in lectura.avisos[0][1]


def r(titulo="huaico en x - puno", hora="2026-12-28T00:00:00Z", ocurrio=None, sinpad=None, nombra=None, total=None):
    return {"grupo": "huaicos", "titulo": titulo, "hora": hora, "ocurrio": ocurrio, "sinpad": sinpad, "nombra": nombra, "dep": "21",
            "total": total or {}, "lugares": {}}


@pytest.mark.parametrize("a, b, juntas", [
    (r(sinpad="1", ocurrio="2026-12-01"), r(sinpad="1", ocurrio="2026-12-25"), True),
    (r(sinpad="1"), r(sinpad="2"), False),
    (r(ocurrio="2026-12-21"), r(ocurrio="2026-12-24"), True),
    (r(ocurrio="2026-12-21"), r(ocurrio="2026-12-25"), False),
    (r(ocurrio="2026-12-21", nombra="7"), r(ocurrio="2026-12-25", nombra="7"), True),
    (r(titulo="huaico en x - puno"), r(titulo="huaico en y - puno"), False),
])
def test_cuando_dos_reportes_son_de_la_misma_emergencia(a, b, juntas):
    assert len(ext_coen.emergencias([a, b])) == (1 if juntas else 2)


def test_el_codigo_de_otra_emergencia_no_separa_ni_se_toma_como_propio():
    leido = ext_coen.lee_reporte(crudo("17927"))
    assert leido["sinpad"] is None and ext_coen.lee_reporte(crudo("17922"))["sinpad"] == "277863"
    antes = ext_coen.lee_reporte(crudo("17810"))
    assert (antes["sinpad"], antes["ocurrio"]) == ("277587", "2026-12-16"), "con antecedentes, sus secciones van corridas en uno"


def test_una_emergencia_cuenta_toda_la_temporada_y_de_la_vieja_queda_un_reporte():
    """Con el límite de 30 días, los 25 de Ascensión desaparecían el 24 de enero, y el nombre seguía diciendo «desde»."""
    estado: dict = {}
    lee(estado=estado)
    vacio, gaban = {"coen-indice": json.dumps({"entries": []}).encode()}, lambda: [r["hora"] for r in estado["coen-reportes"].values() if r["dep"] == "21"]
    assert lee(vacio, "2027-01-20T00:00:00Z", estado)[0]["fallecidos-huaicos:PE"] == 90 and len(gaban()) == 2
    _, lectura, _ = lee(vacio, "2027-03-20T00:00:00Z", estado)
    assert {i["id"]: i["valor"] for i in lectura.indicadores}["fallecidos-huaicos:PE"] == 90 and gaban() == ["2026-12-28T19:14:00Z"], "queda el último"
    assert lectura.datos_hasta == desde_iso("2026-12-28T20:10:00Z"), "y su fecha dice que es viejo"
    with pytest.raises(FuenteCaida, match="ningún reporte"):
        lee(vacio, "2027-02-20T00:00:00Z")


def test_sin_el_programa_de_los_pdf_lo_dice(monkeypatch):
    def falta(*_, **__):
        raise FileNotFoundError("pdftotext")
    monkeypatch.setattr(subprocess, "run", falta)
    with pytest.raises(FuenteCaida) as cae:
        ext_coen.texto(b"%PDF-1.7")
    assert "poppler" in cae.value.tecnico


# --- Si el robot pierde su memoria -------------------------------------------------------------------------------------------

def sin(*numeros: str) -> dict:
    """La rama de hoy, sin esos reportes."""
    return {"coen-indice": json.dumps({"entries": [e for e in INDICE["entries"] if not any(n in e["url"] for n in numeros)]}).encode()}


def direccion(numero: str) -> str:
    return next(e["url"] for e in INDICE["entries"] if numero in e["url"])


HUBO = {direccion("17814"): f"abc123/files/{clave('17814').rpartition('/')[2]}"}


def test_un_reporte_que_ya_salio_de_la_rama_se_pide_de_la_version_que_lo_tuvo():
    """Sapillica (17814): el 30 de diciembre ya no estaba, y leída desde cero la cuenta daba 89 fallecidos, no 90, sin decirlo."""
    direcciones = []

    def pedir(k, url):
        direcciones.append(url)
        return sin("17814").get(k) or pedir_de(COEN)(k, url)
    estado = {ext_coen.HISTORIA: HUBO}
    lectura = ext_coen.lee(Contexto(desde_iso(AHORA), pedir, estado))
    assert {i["id"]: i["valor"] for i in lectura.indicadores}["fallecidos-huaicos:PE"] == 90 and not lectura.avisos
    assert direcciones[-1] == f"https://raw.githubusercontent.com/PillB/observatorio-enso-peru/{HUBO[direccion('17814')]}"


def test_uno_viejo_que_ya_no_vale_no_se_vuelve_a_bajar_en_cada_corrida():
    """El 17841 de San Gabán lo corrige el 17922. A los 30 días se olvidaba, y con la lista se pediría cada hora toda la temporada."""
    estado, hubo = {}, {direccion("17841"): f"abc123/files/{clave('17841').rpartition('/')[2]}"}
    assert clave("17841") in lee(sin("17841"), estado=estado, historia=hubo)[2]
    for ahora in ("2027-03-20T00:00:00Z", "2027-03-20T01:00:00Z"):
        assert lee(sin("17841"), ahora, estado, historia=hubo)[2] == ["coen-indice"]


def test_sin_memoria_ni_lista_la_cuenta_dice_que_esta_a_medias_hasta_que_la_lista_llega():
    """La memoria se llena con lo de hoy en la primera corrida: la segunda no puede darse por completa."""
    estado: dict = {}
    for ahora in (AHORA, "2026-12-29T01:30:00Z"):
        v, lectura, _ = lee(sin("17814"), ahora, estado, historia=None)
        assert v["fallecidos-huaicos:PE"] == 89 and ("tablero-coen-incompleto", ext_coen.SE_RECUPERAN) in lectura.avisos
        assert lectura.detalle.startswith(ext_coen.SE_RECUPERAN) and not any(map(ext_corte._comparable, lectura.indicadores))
    v, lectura, _ = lee(sin("17814"), "2026-12-29T02:30:00Z", estado, historia=HUBO)
    assert v["fallecidos-huaicos:PE"] == 90 and not lectura.avisos and all(map(ext_corte._comparable, lectura.indicadores))


@pytest.mark.parametrize("pagina, cuenta", [("reporte-complementario-n-o-1", True), ("eporte-complementario-n-o-17211", True), ("rreporte-complementario-n-o-17813", True),
                                            ("reporte-preliminar-n-o-1", True), ("informe-de-emergencia-n-o-2744", True),
                                            ("reporte-de-peligro-inminente-n-o-0162", False), ("boletin-informativo-de-aviso-de-corto-plazo", False)])
def test_un_reporte_cuya_pagina_esta_mal_escrita_tambien_cuenta(pagina, cuenta):
    """La del 17906 empieza con «eporte». Un peligro inminente todavía no trae daños, y un boletín nunca."""
    entrada = {"url": direccion("17814"), "file": "files/a.pdf", "coen_page": f"https://portal.indeci.gob.pe/emergencias/{pagina}-lluvias/"}
    assert bool(ext_coen._publicados({"entries": [entrada]})) is cuenta


def test_con_la_memoria_completa_no_hace_falta_la_lista():
    """La primera corrida con este código: la memoria trae todo, y la lista llega al día siguiente."""
    estado: dict = {}
    lee(estado=estado)
    del estado[ext_coen.HISTORIA]
    v, lectura, _ = lee(sin("17814"), estado=estado, historia=None)
    assert v["fallecidos-huaicos:PE"] == 90 and not lectura.avisos


def test_un_reporte_de_antes_no_se_relee_al_cambiar_el_lector(monkeypatch):
    estado: dict = {}
    lee(sin("17814"), estado=estado, historia=HUBO)
    monkeypatch.setattr(ext_coen, "lector", lambda: "otra")
    pedidos = lee(sin("17814"), estado=estado, historia=HUBO)[2]
    assert len(pedidos) > 1 and clave("17814") not in pedidos


@pytest.mark.parametrize("falla", [subprocess.TimeoutExpired("pdftotext", 30), subprocess.CalledProcessError(1, "pdftotext")])
def test_un_pdf_que_no_se_pudo_convertir_se_vuelve_a_pedir(monkeypatch, falla):
    def cae(*_, **__):
        raise falla
    monkeypatch.setattr(subprocess, "run", cae)
    estado: dict = {}
    v, lectura, _ = lee({clave("17810"): b"%PDF-1.7"}, estado=estado)
    assert v["fallecidos-huaicos:PE"] == 65 and "1 reportes del COEN no llegaron" in lectura.avisos[0][1]
    assert lee(estado=estado)[0]["fallecidos-huaicos:PE"] == 90


def test_sin_ningun_cuadro_leido_no_se_dice_cero_fallecidos():
    sin_cuadro = {clave(n): re.sub(r"(EVALUACI|DAÑOS).*", "", crudo(n), flags=re.S).encode() for n in NUMEROS}
    with pytest.raises(FuenteCaida, match="ningún reporte") as cae:
        lee(sin_cuadro)
    assert "no se entendió el cuadro" in cae.value.tecnico


def test_un_lector_corregido_vuelve_a_leer_lo_que_sigue_en_la_rama(monkeypatch):
    estado: dict = {}
    lee(estado=estado)
    url = next(u for u in estado["coen-reportes"] if "17810" in u)
    estado["coen-reportes"][url]["total"] = {"fallecidos": 1}
    assert lee(estado=estado)[0]["fallecidos-huaicos:PE"] == 66, "con el mismo lector no se vuelve a pedir"
    monkeypatch.setattr(ext_coen, "lector", lambda: "otra")
    caido = lee({clave("17810"): FuenteCaida("no respondió")}, estado=estado)[0]
    assert caido["fallecidos-huaicos:PE"] == 66, "si no llega, sigue la lectura anterior"
    v, _, pedidos = lee(estado=estado)
    assert v["fallecidos-huaicos:PE"] == 90 and pedidos == ["coen-indice", clave("17810")]


def test_el_documento_cumple_el_contrato():
    ahora = desde_iso(AHORA)
    doc = externo.documento(Contexto(ahora, pedir_de(COEN), {}), ahora, ext_coen.LECTORES)[0]
    assert validar.validar("externo", doc) == [] and {i["estado"] for i in doc["indicadores"]} == {"vigente"}


# --- La cabecera y el título como los escribe una persona --------------------------------------------------------------------

#: Dos reportes reales del 29 de diciembre de 2026 que se perdían, hasta su cuadro: al 17955 le falta una barra en la cabecera; al 17977, el «EN».
PASCO = """       REPORTE COMPLEMENTARIO N.º 17955 - 29/12/2026 COEN - INDECI / 07:30 HORAS
                               (Reporte N.º 1)


  INUNDACIÓN POR DESBORDE DE RÍO EN
  EL DISTRITO DE HUANCABAMBA - PASCO
1. HECHOS:

            28/12/2026              materiales (viviendas) y daños a sectores diversos
           07:00 horas

2. UBICACIÓN:

      DEPARTAMENTO                  PROVINCIA                   DISTRITO                    SECTOR
            PASCO                   OXAPAMPA                HUANCABAMBA                PAVOPAMPA


3. EVALUACIÓN DE DAÑOS:

   3.1 Reporte de daños

                                                                     DAÑOS A
                                                       DAÑOS
                                        VIDA Y                      SECTORES
                                                     MATERIALES
                                        SALUD                       DIVERSOS
                                      (PERSONA)                    PRODUCCIÓN
                                                      VIVIENDA
                  UBICACIÓN                                         AGRÍCOLA

                                                                    CULTIVO
                                      AFECTADA       AFECTADA      AFECTADO
                                                                      (ha)

          DPTO. PASCO
            PROV. OXAPAMPA
             DIST. HUANCABAMBA           24               6             30
         Nota: emergencia en proceso de actualización en el SINPAD

   3.2 Información contextual
"""
TACNA = """ REPORTE COMPLEMENTARIO N.º 17977 - 29/12/2026 / COEN-INDECI / 14:50 HORAS
                            (Reporte N.° 1)


         LLUVIAS INTENSAS EL DISTRITO DE
                LOCUMBA - TACNA
1. HECHOS:

           26/12/2026
          19:03 horas

2. UBICACIÓN:

      DEPARTAMENTO                     PROVINCIA                   DISTRITO
             TACNA                 JORGE BASADRE                   LOCUMBA


3. EVALUACIÓN DE DAÑOS:

   3.1 Evaluación preliminar

         • Vivienda
"""


def test_los_dos_que_se_perdian_se_leen_con_sus_cifras_su_hora_y_su_lugar():
    pasco, tacna = ext_coen.lee_reporte(PASCO), ext_coen.lee_reporte(TACNA)
    assert (pasco["grupo"], pasco["hora"], pasco["dep"], pasco["total"]) == ("lluvias", "2026-12-29T12:30:00Z", "19", {"afectados": 24})
    assert pasco["lugares"] == {"190303": {"afectados": 24}}
    assert (tacna["grupo"], tacna["hora"], tacna["dep"], tacna["titulo"]) == ("lluvias", "2026-12-29T19:50:00Z", "23", "lluvias intensas el distrito de locumba - tacna")


#: Cómo puede cambiar mañana la misma cabecera, y lo que nunca debe pasar por una.
CABECERAS = ["29/12/2026 / COEN - INDECI / 07:30", "29/12/2026 COEN-INDECI 07:30", "29 / 12 / 2026 - COEN – INDECI - 07:30", "29/12/2026/COEN/INDECI/07:30"]


@pytest.mark.parametrize("cabeza", CABECERAS)
def test_la_cabecera_se_lee_con_cualquier_separador(cabeza):
    otro = PASCO.replace("29/12/2026 COEN - INDECI / 07:30", cabeza)
    assert ext_coen.lee_reporte(otro) == ext_coen.lee_reporte(PASCO)


@pytest.mark.parametrize("quita, pone", [("29/12/2026 COEN", "COEN"), ("07:30 HORAS", "HORAS"), ("COEN - INDECI", "COER - PASCO"), ("1. HECHOS:", "HECHOS:")])
def test_sin_fecha_sin_hora_de_otra_institucion_o_sin_secciones_se_dice_que_no_se_entiende(quita, pone):
    """Con la cabecera más tolerante, lo que no es de un reporte del COEN sigue sin contarse, y el aviso de la corrida lo nombra."""
    raro = PASCO.replace("EN\n  EL DISTRITO", "\n  EL DISTRITO").replace(quita, pone)
    assert ext_coen.lee_reporte(raro) == {"grupo": None, "ilegible": True}


def test_un_titulo_por_su_sitio_no_se_lleva_la_cabecera_ni_los_hechos():
    titulo = ext_coen.lee_reporte(PASCO.replace("DESBORDE DE RÍO EN", "DESBORDE DE RÍO"))["titulo"]
    assert titulo == "inundacion por desborde de rio el distrito de huancabamba - pasco"
