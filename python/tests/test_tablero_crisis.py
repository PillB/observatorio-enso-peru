"""Combustible, medicinas y precios por ciudad.

Las respuestas son las reales del 26 de diciembre de 2026. Lo esperado se leyó a mano en las normas, las notas y el PDF.
"""

from __future__ import annotations

import gzip
import json
import re
from datetime import timedelta
from pathlib import Path

import pytest
from enso.tablero import ext_contraloria, ext_inei, ext_minem
from enso.tablero.ext_base import HORAS_HECHO, FuenteCaida, desde_iso, horas, iso, pedir_de
from tests.test_tablero_externo import FIXTURES, contexto

AHORA = "2026-12-26T00:30:00Z"
ETIQUETAS = json.loads((FIXTURES.parent / "contraloria-etiquetadas.json").read_text(encoding="utf-8"))


def _crudo(clave: str) -> str:
    return gzip.decompress((FIXTURES / f"{clave}.gz").read_bytes()).decode()


def leida_antes(ahora: str = AHORA, horas: int = 1) -> dict:
    """La memoria del robot tras una lectura de las normas del MINEM hecha esas horas antes. Las que halló no importan aquí."""
    return {ext_minem.MEMORIA: {"leido": iso(desde_iso(ahora) - timedelta(hours=horas)), "normas": {}}}


def _ctx(cambios: dict | None = None, ahora: str = AHORA):
    ctx, base = contexto(ahora, estado=leida_antes(ahora)), pedir_de(FIXTURES)
    ctx.pedir = lambda clave, url: (cambios or {})[clave].encode() if clave in (cambios or {}) else base(clave, url)
    return ctx


def _norma(dia: int, texto: str) -> dict:
    return {"titulo": f"N{dia}", "texto": texto, "enlace": f"https://www.gob.pe/institucion/minem/normas-legales/{dia}-x", "hora": desde_iso(f"2026-12-{dia:02}T05:00:00Z")}


def test_las_emergencias_abiertas_son_las_que_ninguna_norma_termino():
    ctx = _ctx()
    (pais,) = ext_minem.emergencias(ctx).indicadores
    una = {i["ambito"]["nombre"]: i for i in ext_minem.una_por_una(ctx).indicadores}
    assert pais["valor"] == 2 and set(una) == {"Arequipa", "Moquegua", "Tacna", "Perú"}
    assert una["Tacna"]["nombre"].startswith("Suministro de gas natural en emergencia") and una["Tacna"]["datosHasta"] == "2026-12-24T05:00:00Z"
    assert una["Perú"]["nombre"].startswith("Suministro de combustibles en emergencia") and una["Perú"]["datosHasta"] == "2026-11-13T05:00:00Z"


@pytest.mark.parametrize("producto, nombre", [("Diésel B5", "diésel"), ("gasohol regular", "gasohol"), ("gasolinas", "gasolina"),
                                              ("combustibles líquidos, incluido el diésel", "combustibles")])
def test_una_declaratoria_de_un_solo_combustible_se_muestra(producto, nombre):
    ahora = desde_iso("2026-12-25T00:00:00Z")
    (una,) = ext_minem.abiertas([_norma(18, f"Declarar en emergencia el suministro de {producto} en Loreto")], ahora)
    (fila,) = ext_minem._filas(una, ahora, None)
    assert fila["nombre"].startswith(f"Suministro de {nombre} en emergencia") and fila["ambito"]["nombre"] == "Loreto"


@pytest.mark.parametrize("donde, lugar, avisa", [
    ("en Iquitos", "Loreto", False), ("de la Concesión Norte", "Perú", True), ("a nivel nacional", "Perú", False), ("en Piura", "Piura", False)])
def test_una_emergencia_de_lugar_desconocido_no_se_da_por_nacional(donde, lugar, avisa):
    normas, ahora = [_norma(18, f"Declarar en emergencia el suministro de gas natural {donde}")], desde_iso("2026-12-20T00:00:00Z")
    (fila,) = ext_minem._filas(ext_minem.abiertas(normas, ahora)[0], ahora, None)
    assert fila["ambito"]["nombre"] == lugar and ("(lugar no precisado)" in fila["nombre"]) is avisa
    assert bool(ext_minem.avisos(normas, ahora)) is avisa


DECLARA = "Declarar en emergencia el suministro de GLP en Piura"
TERMINA = "Disponer la terminación de la declaratoria de emergencia del suministro de GLP en Piura"


@pytest.mark.parametrize("normas, abiertas", [
    ([_norma(10, DECLARA)], 1),
    ([_norma(12, TERMINA), _norma(10, DECLARA)], 0),
    ([_norma(12, TERMINA.replace("Piura", "Ica")), _norma(10, DECLARA)], 1),
    ([_norma(12, TERMINA.replace("GLP", "gas natural")), _norma(10, DECLARA)], 1),
    ([_norma(10, f"{DECLARA} por treinta (30) días")], 1),
    ([_norma(10, f"{DECLARA} por diez (10) días")], 0),
    ([_norma(10, f"{DECLARA}, hasta el 25 de diciembre de 2026")], 1),
    ([_norma(10, f"{DECLARA}, hasta el 24 de diciembre de 2026")], 1),
    ([_norma(10, f"{DECLARA}, hasta el 23 de diciembre de 2026")], 0),
    ([_norma(10, "Modificar la declaratoria de emergencia del suministro de GLP en Piura")], 0),
])
def test_una_emergencia_se_cierra_con_su_norma_o_con_su_plazo(normas, abiertas):
    assert len(ext_minem.abiertas(normas, desde_iso("2026-12-25T00:00:00Z"))) == abiertas


AMPLIA = "Ampliar por treinta (30) días la declaratoria de emergencia del suministro de GLP"


@pytest.mark.parametrize("ampliacion, vence", [
    (f"{AMPLIA} en Piura", "2027-01-19T05:00:00Z"),
    (AMPLIA, "2027-01-19T05:00:00Z"),
    ("Prorrogar la emergencia del suministro de GLP en Piura hasta el 31 de diciembre de 2026", "2027-01-01T05:00:00Z"),
])
def test_una_ampliacion_mueve_el_plazo_y_la_hora_y_guarda_la_fecha_de_la_declaratoria(ampliacion, vence):
    """Declarada el 10 por diez días, vencía el 20: treinta más llegan al 19 de enero."""
    (una,) = ext_minem.abiertas([_norma(18, ampliacion), _norma(10, f"{DECLARA} por diez (10) días")], desde_iso("2026-12-25T00:00:00Z"))
    assert (una["vence"], una["titulo"], una["hora"].day, una["desde"]) == (desde_iso(vence), "N10", 18, "10/12/2026")
    (fila,) = ext_minem._filas(una, desde_iso("2026-12-25T00:00:00Z"), None)
    assert fila["datosHasta"] == "2026-12-18T05:00:00Z" and fila["nombre"].endswith("(declarada el 10/12/2026 y ampliada el 18/12/2026)")


def test_una_declaratoria_de_hace_dos_anios_no_frena_el_documento():
    ahora = desde_iso("2028-12-25T00:00:00Z")
    (una,) = ext_minem.abiertas([_norma(10, DECLARA)], ahora)
    (fila,) = ext_minem._filas(una, ahora, None)
    assert horas(ahora, desde_iso(fila["datosHasta"])) < HORAS_HECHO and fila["nombre"].endswith("(declarada el 10/12/2026)")


def test_una_ampliacion_sin_su_declaratoria_a_la_vista_abre_la_emergencia():
    (una,) = ext_minem.abiertas([_norma(18, f"{AMPLIA} en Piura")], desde_iso("2026-12-25T00:00:00Z"))
    assert una["titulo"] == "N18"


@pytest.mark.parametrize("texto, avisa", [
    (AMPLIA, True),  # hay dos abiertas de GLP y no dice cuál
    ("Modificar la declaratoria de emergencia del suministro de GLP en Piura", True),
    ("Declarar en emergencia el abastecimiento de un producto nuevo", True),
    ("Declarar en emergencia el suministro eléctrico de Tumbes", False),
    ("Activar el mecanismo de racionamiento durante la declaratoria de emergencia", False),
    ("Ampliar el plazo de una concesión", False),
])
def test_una_norma_de_emergencia_que_no_se_entiende_se_avisa_unos_dias(texto, avisa):
    normas = [_norma(18, texto), _norma(10, DECLARA), _norma(9, DECLARA.replace("Piura", "Ica"))]
    assert [("N18" in m) for _, m in ext_minem.avisos(normas, desde_iso("2026-12-20T00:00:00Z"))] == [True] * avisa
    assert ext_minem.avisos(normas, desde_iso("2026-12-27T00:00:00Z")) == []


SIN_LUGAR = "Disponer la terminación de la declaratoria de emergencia del suministro de GLP, declarada por la Resolución 10"


@pytest.mark.parametrize("lugares, quedan, avisa", [(["Piura"], 0, False), (["Piura", "Ica"], 2, True), ([], 0, False)])
def test_una_terminacion_sin_lugar_cierra_la_unica_abierta_o_se_avisa(lugares, quedan, avisa):
    normas = [_norma(18, SIN_LUGAR), *(_norma(10 - k, DECLARA.replace("Piura", x)) for k, x in enumerate(lugares))]
    ahora = desde_iso("2026-12-20T00:00:00Z")
    assert len(ext_minem.abiertas(normas, ahora)) == quedan and bool(ext_minem.avisos(normas, ahora)) is avisa


def test_si_la_busqueda_no_responde_la_emergencia_sigue_con_la_fecha_de_su_ultima_lectura():
    estado = leida_antes()

    def lee(ahora: str, cambios=None):
        ctx = _ctx(cambios, ahora)
        ctx.estado = estado
        return ext_minem.emergencias(ctx), ext_minem.una_por_una(ctx).indicadores
    antes = lee(AHORA)[1]
    json.dumps(estado)  # la memoria se guarda como JSON
    caida = {"minem-emergencias.xml": "<html>Un momento</html>"}
    conteo, despues = lee("2026-12-27T00:30:00Z", caida)
    assert [i["id"] for i in despues] == [i["id"] for i in antes] and {i["estado"] for i in despues} == {"atrasado"}
    assert conteo.indicadores[0]["datosHasta"] == AHORA and conteo.avisos and "25/12" in conteo.indicadores[0]["motivo"]
    with pytest.raises(FuenteCaida):
        lee("2026-12-29T01:30:00Z", caida)


def test_las_normas_reales_no_dejan_ninguna_sin_entender():
    assert ext_minem.emergencias(_ctx()).avisos == []


LUZ = {**_norma(27, "Decreto Supremo que declara en emergencia el sistema eléctrico nacional y establece medidas excepcionales y temporales "
                    "para garantizar la continuidad del suministro eléctrico ante el Fenómeno El Niño 2026-2027."),
       "titulo": "034-2026-EM", "enlace": "https://www.gob.pe/institucion/minem/normas-legales/8978220-034-2026-em"}


@pytest.mark.parametrize("ahora, abierta", [("2026-12-28T00:00:00Z", True), ("2027-06-01T04:59:59Z", True), ("2027-06-01T05:00:00Z", False)])
def test_la_emergencia_del_sistema_electrico_sale_con_su_plazo_y_en_todo_el_pais(ahora, abierta):
    normas = [LUZ, _norma(24, "Declarar en emergencia el suministro de GLP en Loreto")]
    suyas = [n for n in ext_minem.abiertas(normas, desde_iso(ahora)) if n["producto"] == "electricidad"]
    assert len(suyas) == abierta and ext_minem.avisos(normas, desde_iso(ahora)) == []
    if abierta:
        (fila,) = ext_minem._filas(suyas[0], desde_iso(ahora), None)
        assert fila["nombre"] == "Suministro de electricidad en emergencia, 034-2026-EM (rige del 01/01/2027 al 31/05/2027)"
        assert fila["ambito"]["codigo"] == "PE" and fila["enlace"] == LUZ["enlace"]


@pytest.mark.parametrize("ahora, rigen, familia", [("2027-01-01T04:59:59Z", 0, "emergencia-anunciada"), ("2027-01-01T05:00:00Z", 1, "emergencia-suministro")])
@pytest.mark.parametrize("cae", [False, True])
def test_una_emergencia_que_empieza_otro_dia_se_lista_y_no_cuenta_hasta_ese_dia_de_lima(monkeypatch, ahora, rigen, familia, cae):
    """El D. S. 034-2026-EM rige «del 1 de enero al 31 de mayo de 2027»: ni una hora antes, aunque la búsqueda no responda ese día."""
    ctx = _ctx(ahora="2026-12-31T23:00:00Z")
    monkeypatch.setattr(ext_minem, "entradas", lambda *_: [LUZ])
    ext_minem.emergencias(ctx)
    ctx.ahora = desde_iso(ahora)
    if cae:
        monkeypatch.setattr(ext_minem, "entradas", lambda *_: (_ for _ in ()).throw(FuenteCaida("no responde")))
    (cuenta,), (fila,) = ext_minem.emergencias(ctx).indicadores, ext_minem.una_por_una(ctx).indicadores
    assert (cuenta["valor"], fila["id"].split(":")[0]) == (rigen, familia)


@pytest.mark.parametrize("ahora, abiertas", [("2027-07-19T04:59:59Z", 1), ("2027-07-19T05:00:00Z", 0)])
def test_la_emergencia_de_combustibles_de_noviembre_dura_ocho_meses_desde_el_dia_siguiente_a_su_publicacion(ahora, abiertas):
    """Publicada el 18/11/2026; el artículo 1 dice «hasta ocho (8) meses, contado a partir del día siguiente»."""
    norma = {**_norma(13, "Declarar en situación de emergencia las actividades de hidrocarburos vinculadas al abastecimiento de combustibles a nivel nacional"),
             "hora": desde_iso("2026-11-13T05:00:00Z"), "enlace": "https://www.gob.pe/institucion/minem/normas-legales/8840724-490-2026-minem-dm"}
    suyas = ext_minem.abiertas([norma], desde_iso(ahora))
    assert len(suyas) == abiertas
    if abiertas:
        assert "(rige del 19/11/2026 al 18/07/2027)" in ext_minem._filas(suyas[0], desde_iso(ahora), None)[0]["nombre"]


@pytest.mark.parametrize("texto", ["Otorgar la calificación como Sistema Eléctrico Rural al proyecto X", "Declarar en emergencia la red eléctrica de una obra",
                                   "Declarar FUNDADO EN PARTE el recurso de la Empresa de Electricidad"])
def test_una_norma_de_electricidad_que_no_declara_no_abre_nada(texto):
    assert ext_minem.abiertas([_norma(18, texto)], desde_iso("2026-12-28T00:00:00Z")) == []


def test_del_mismo_dia_vale_la_norma_mas_nueva():
    """La búsqueda da primero la más nueva: termina la anterior y declara otra el mismo día, o al revés."""
    ahora = desde_iso(AHORA)
    assert len(ext_minem.abiertas([_norma(12, DECLARA), _norma(12, TERMINA)], ahora)) == 1
    assert ext_minem.abiertas([_norma(12, TERMINA), _norma(12, DECLARA)], ahora) == []


@pytest.mark.parametrize("cambia", [lambda x: x[:len(x) // 2], lambda x: "<html>Un momento</html>", lambda x: x.replace("/institucion/minem/", "/institucion/otra/")])
def test_una_busqueda_cortada_es_una_falla(cambia):
    clave = "minem-emergencias.xml"
    with pytest.raises(FuenteCaida):
        ext_minem.emergencias(_ctx({clave: cambia(_crudo(clave))}))


def test_la_regla_de_medicinas_acierta_en_lo_etiquetado_a_mano():
    """Umbral de publicación del tablero: 85 de cada 100 de lo que elige."""
    elegidas = [e for e in ETIQUETAS if ext_contraloria.falta_medicina(e["titulo"], e["texto"])]
    buenas = [e for e in elegidas if e["falta"]]
    assert len(ETIQUETAS) == 42 and len(buenas) / len(elegidas) >= 0.85
    assert len(buenas) == sum(e["falta"] for e in ETIQUETAS)


@pytest.mark.parametrize("titulo", [
    "Pacientes sin atención por falta de medicamentos en hospital de Loreto",
    "Hospital sin insumos por problemas de abastecimiento de medicamentos",
    "Hospital no presenta atención completa por falta de medicamentos",
    "Hospital de Puno sin medicamentos ante problemas de abastecimiento de medicamentos",
])
def test_negar_la_atencion_no_es_negar_el_faltante(titulo):
    assert ext_contraloria.falta_medicina(titulo, "")


@pytest.mark.parametrize("frase, falta", [
    ("verificó el adecuado abastecimiento de medicamentos", False),
    ("destacó el abastecimiento oportuno de medicinas", False),
    ("verificó que atiende sin problemas de abastecimiento de medicamentos", False),
    ("no encontró deficiencias en el abastecimiento de medicamentos", False),
    ("no halló desabastecimiento de medicamentos", False),
    ("no encontró deficiencias en el abastecimiento de vacunas, pero sí falta de medicamentos", True),
    ("halló problemas de abastecimiento de medicamentos", True),
    ("advirtió que no se garantiza el abastecimiento de medicamentos", True),
    ("alertó del limitado abastecimiento de medicinas", True),
])
def test_un_buen_abastecimiento_no_es_un_faltante(frase, falta):
    assert ext_contraloria.falta_medicina("Visita de control", f"Puno.– La Contraloría {frase} en el Hospital de Puno.") is falta


def test_cada_faltante_dice_donde_que_y_cuando():
    ctx = _ctx()
    (pais,) = ext_contraloria.medicinas(ctx).indicadores
    notas = ext_contraloria.una_por_una(ctx).indicadores
    assert pais["valor"] == 3
    assert [(i["ambito"]["nombre"], i["datosHasta"][:10]) for i in notas] == [("Lima", "2026-12-17"), ("La Libertad", "2026-12-17"), ("Lima", "2026-12-16")]
    assert notas[0]["nombre"].endswith("Hospital de Barranca: desabastecimiento y stock insuficiente de 153 productos farmacéuticos")


def test_las_notas_de_mas_de_30_dias_no_cuentan():
    assert ext_contraloria.medicinas(_ctx(ahora="2027-01-16T12:00:00Z")).indicadores[0]["valor"] == 2
    assert ext_contraloria.medicinas(_ctx(ahora="2027-02-01T12:00:00Z")).indicadores[0]["valor"] == 0


def test_los_precios_son_los_del_cuadro_del_inei_ciudad_por_ciudad():
    lectura = ext_inei.precios(_ctx())
    v = {i["ambito"]["codigo"]: i["valor"] for i in lectura.indicadores}
    assert len(v) == 27 and (v["PE"], v["1701"], v["1901"], v["1501"]) == (5.86, 9.99, 7.66, 6.27)
    assert {i["datosHasta"] for i in lectura.indicadores} == {"2026-12-01T04:59:59Z"}


def test_el_informe_de_precios_se_baja_una_vez_y_vencido_lo_dice():
    ctx, pedidas = _ctx(), []
    pedir = ctx.pedir
    ctx.pedir = lambda clave, url: pedidas.append(clave) or pedir(clave, url)
    ext_inei.precios(ctx)
    ext_inei.precios(ctx)
    assert pedidas.count("inei-informe.pdf") == 1
    assert {i["estado"] for i in ext_inei.precios(_ctx(ahora="2027-01-10T00:00:00Z")).indicadores} == {"atrasado"}


def test_las_medicinas_de_cada_periodo_cuentan_lugares_y_no_notas():
    """Leídas a mano: Hualmay (16/12), Barranca y Trujillo (17/12), y Tumbes (16/11), que ya salió de los 30 días. Hualmay viene en las dos búsquedas."""
    ctx = _ctx()
    (pais,) = ext_contraloria.medicinas(ctx).indicadores
    assert {p: x["valor"] for p, x in pais["periodos"].items()} == {"temporada": 4, "mes": 3, "semana": 0}
    assert "minimo" not in pais["periodos"]["temporada"], "las dos búsquedas llegan a antes de noviembre"
    otra = {**next(iter(ctx.estado[ext_contraloria.CGR.id]["notas"].values()))}
    ctx.estado[ext_contraloria.CGR.id]["notas"] = {**ctx.estado[ext_contraloria.CGR.id]["notas"], "999": otra}
    assert ext_contraloria.periodos(ctx.estado[ext_contraloria.CGR.id], ext_contraloria.dia_de(ctx.ahora))["temporada"]["valor"] == 4, "dos notas del mismo hospital son un lugar"


def test_dos_notas_del_mismo_hospital_son_un_lugar_y_sin_hospital_cada_una_es_el_suyo():
    def sitio(titulo, numero, donde="Tumbes"):
        return ext_contraloria._sitio({"titulo": titulo, "texto": f"{donde}.- La Contraloría informó.", "enlace": f"https://www.gob.pe/institucion/contraloria/noticias/{numero}-x"})
    uno = sitio("Hospital Regional: faltan medicinas", 111)
    assert uno == sitio("HOSPITAL REGIONAL: siguen sin antibióticos", 222)
    assert uno != sitio("Hospital Regional: faltan medicinas", 333, "Piura"), "el mismo nombre en otro departamento es otro"
    assert sitio("Faltan medicinas en la región", 444) != sitio("Faltan medicinas en la región", 555)


def test_el_robot_y_la_pantalla_reconocen_el_establecimiento_con_la_misma_regla():
    js = (Path(__file__).resolve().parents[2] / "public/assets/js/tablero/temas.js").read_text(encoding="utf-8")
    assert re.search(r"ESTABLECIMIENTO = /(.+)/i;", js)[1] == ext_contraloria._ESTABLECIMIENTO.pattern
