"""Las vías del MTC según la tabla del equipo (``ext_mtc_tabla``).

La tabla es la real de la rama ``data-vias-mtc``, al reporte de la mañana del 26 de diciembre de 2026. Las cifras esperadas son las del
resumen que el propio MTC puso en ese libro: 6 interrumpidas y 118 restringidas.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import re
import zipfile
from collections import Counter

import jsonschema
import pytest
from enso import limites
from enso.tablero import ext_mtc, ext_mtc_tabla
from enso.tablero.ext_base import FuenteCaida
from tests.test_tablero_externo import FIXTURES, contexto
from tests.test_tablero_externo_servicios import NOCHE_VIEJA, PAGINA, con

CUERPO = gzip.decompress((FIXTURES / "vias-mtc-2026-12-26.csv.gz").read_bytes())
AHORA = "2026-12-27T01:00:00Z"
ENLACE = "https://cdn.www.gob.pe/uploads/document/file/1/1-reporte-del-coe-mtc-{}-manana.xlsx"
CAIDO = FuenteCaida("se cortó la conexión")
SIN_LISTA = FuenteCaida("no respondió (HTTP 404)")
LIBRO = (FIXTURES / "mtc-reporte.xlsx").read_bytes()


def _resumen(cerradas: int, restringidas: int) -> bytes:
    """El libro archivado (7 y 119) con otros totales en su hoja de resumen."""
    fuera = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(LIBRO)) as z, zipfile.ZipFile(fuera, "w") as nuevo:
        for n in z.namelist():
            texto = z.read(n).decode()
            if "sheet1" in n:
                for de, a in ((7, cerradas), (119, restringidas)):
                    texto = re.sub(rf'(<c r="[GH]\d+" s="\d+">(?:<f>.*?</f>)?)<v>{de}</v>', rf"\g<1><v>{a}</v>", texto)
            nuevo.writestr(n, texto)
    return fuera.getvalue()


RESUMEN = _resumen(6, 118)


def _tabla(cambia=lambda f: f) -> bytes:
    filas = list(csv.DictReader(io.StringIO(CUERPO.decode("utf-8-sig"))))
    salida = io.StringIO()
    out = csv.DictWriter(salida, filas[0].keys())
    out.writeheader()
    out.writerows(filter(None, (cambia(dict(f)) for f in filas)))
    return salida.getvalue().encode()


def _de_noche(f: dict) -> dict:
    return f | {"ultimo_reporte": f["ultimo_reporte"].replace("26 dia", "26 noche")}


def _vias(cuerpo=CUERPO, pagina=ENLACE.format("26-12-26"), ahora=AHORA, estado=None, resumen=RESUMEN, reportes=SIN_LISTA, noche=NOCHE_VIEJA):
    return con(ext_mtc.vias, {ext_mtc_tabla.CLAVE: cuerpo, ext_mtc_tabla.CLAVE_REPORTES: reportes, "mtc-pagina-noche.html": noche, "mtc-pagina.html": pagina, "mtc-resumen.xlsx": resumen, "mtc-reporte.xlsx": LIBRO}, ahora, {} if estado is None else estado)


def _hechos(cuerpo=CUERPO) -> dict[str, dict]:
    estado: dict = {}
    _vias(cuerpo, estado=estado)
    return {h["id"]: h for h in estado["mtc"]["hechos"]}


def test_la_tabla_cuadra_con_el_resumen_del_mtc_y_el_libro_no_se_baja():
    ids, lectura, pedidos = _vias()
    assert (ids["vias:PE"]["valor"], ids["vias:PE"]["denominador"], lectura.avisos) == (6, 124, [])
    assert [ids[f"vias:{c}"]["valor"] for c in ("04", "21", "14", "20", "15")] == [2, 2, 1, 1, 0]
    assert pedidos == ["vias-mtc.csv", "vias-mtc-reportes.csv", "mtc-pagina-noche.html", "mtc-pagina.html", "mtc-resumen.xlsx"]
    assert Counter(h["familia"] for h in _hechos().values()) == {"tramo": 6, "via-limitada": 16, "via-demora": 102}


def test_de_un_tramo_salen_su_ruta_su_kilometro_y_desde_cuando_esta_asi():
    atico, quiroz = _hechos()["VIALES-006971"], _hechos()["VIALES-007033"]
    assert (atico["lugar"], atico["codigo"], atico["via"], atico["km"]) == ("Atico (Arequipa)", "040303", "Panamericana Sur", "km 722+800 a 735+000")
    assert (atico["dia"], atico["libro"]) == ("2026-12-26", "2026-12-01")  # estaba restringida y volvió a cerrarse
    assert (quiroz["dia"], quiroz["alterna"], quiroz["tramo"]) == ("2026-12-08", "Pte Quiroz - Jambur", "Tambo Grande - Puente Macará")


def test_dos_kilometrajes_del_mismo_punto_no_se_mezclan():
    """``km_inicio`` y ``km_fin`` decían 41,7 y 1074,32: un tramo de mil kilómetros."""
    assert _hechos()["VIALES-007009"]["km"] == "km 41+700 a 41+900"


@pytest.mark.parametrize("inicio, fin, dicho", [("255.66", "256.2", "km 255+660 a 256+200"), ("780.05", "", "km 780+050"), ("", "", "sin kilómetro en el reporte")])
def test_sin_kilometro_en_el_sector_valen_las_columnas(inicio, fin, dicho):
    cuerpo = _tabla(lambda f: f | {"sector": "Chacaneque", "km_inicio": inicio, "km_fin": fin})
    assert _hechos(cuerpo)["VIALES-007136"]["km"] == dicho


@pytest.mark.parametrize("ubigeo, codigo", [("210308", "210308"), ("", "21"), ("219999", "21"), ("040206", "21")])
def test_un_distrito_que_no_existe_o_es_de_otro_departamento_no_se_usa(ubigeo, codigo):
    cuerpo = _tabla(lambda f: f | ({"ubigeo": ubigeo} if f["codigo"] == "VIALES-007136" else {}))
    assert _hechos(cuerpo)["VIALES-007136"]["codigo"] == codigo


def test_lo_que_entendio_el_modelo_no_cambia_nada():
    assert _hechos(_tabla(lambda f: f | {"paso_texto": "libre", "revisar": "si"})) == _hechos()


@pytest.mark.parametrize("cuerpo, libro, hasta", [
    (CUERPO, "26-12-26", "2026-12-26T05:00:00Z"), (_tabla(_de_noche), "26-12-26", "2026-12-26T17:00:00Z"), (CUERPO, "25-12-26", "2026-12-26T05:00:00Z")])
def test_vale_la_tabla_si_su_reporte_es_igual_o_mas_nuevo(cuerpo, libro, hasta):
    ids, _, pedidos = _vias(cuerpo, ENLACE.format(libro))
    assert ids["vias:PE"]["datosHasta"] == hasta and "mtc-reporte.xlsx" not in pedidos


def test_si_el_libro_es_mas_nuevo_vale_el_libro():
    libro = (FIXTURES / "mtc-reporte.xlsx").read_bytes()
    ids, lectura, _ = con(ext_mtc.vias, {ext_mtc_tabla.CLAVE_REPORTES: SIN_LISTA, "mtc-pagina-noche.html": NOCHE_VIEJA, ext_mtc_tabla.CLAVE: _tabla(_de_noche), "mtc-pagina.html": ENLACE.format("27-12-26"), "mtc-resumen.xlsx": RESUMEN, "mtc-reporte.xlsx": libro},
                          "2026-12-27T14:00:00Z", {})
    assert (ids["vias:PE"]["valor"], ids["vias:PE"]["datosHasta"], lectura.avisos) == (7, "2026-12-27T05:00:00Z", [])


def test_el_libro_toma_de_la_tabla_desde_cuando_esta_cerrada_una_via():
    """Sin memoria de la corrida anterior, el libro solo da la fecha del primer daño: decía 1 de diciembre."""
    estado: dict = {}
    pagina = ENLACE.format("27-12-26")
    libro = (FIXTURES / "mtc-reporte.xlsx").read_bytes()
    con(ext_mtc.vias, {ext_mtc_tabla.CLAVE_REPORTES: SIN_LISTA, "mtc-pagina-noche.html": NOCHE_VIEJA, ext_mtc_tabla.CLAVE: CUERPO, "mtc-pagina.html": pagina, "mtc-resumen.xlsx": RESUMEN, "mtc-reporte.xlsx": libro}, "2026-12-27T14:00:00Z", estado)
    assert next(h for h in estado["mtc"]["hechos"] if h["id"] == "VIALES-006971")["dia"] == "2026-12-26"


@pytest.mark.parametrize("cuerpo, libro", [(CAIDO, "26-12-26"), (CUERPO, "26-12-26"), (CAIDO, "25-12-26")])
def test_si_la_tabla_falla_no_se_vuelve_a_un_reporte_mas_viejo(cuerpo, libro):
    """Se había leído el de la noche; la corrida siguiente solo ofrece el de la mañana."""
    estado: dict = {}
    _vias(_tabla(_de_noche), estado=estado)
    antes = [dict(h) for h in estado["mtc"]["hechos"]]
    ids, lectura, pedidos = _vias(cuerpo, ENLACE.format(libro), estado=estado)
    assert ids["vias:PE"]["datosHasta"] == "2026-12-26T17:00:00Z" and "mtc-reporte.xlsx" not in pedidos
    assert estado["mtc"]["hechos"] == antes and bool(lectura.avisos) == (cuerpo is CAIDO)
    assert _vias(CAIDO, ahora="2026-12-28T05:00:01Z", estado=estado)[0]["vias:PE"]["estado"] == "atrasado"


@pytest.mark.parametrize("quedan, vale", [(122, True), (121, False), (40, False)])
def test_una_tabla_con_filas_de_menos_no_pasa_como_completa(quedan, vale):
    """El resumen del MTC dice 124. Con 40 filas, Áncash, Callao e Ica salían en cero."""
    vistas = [f["codigo"] for f in csv.DictReader(io.StringIO(CUERPO.decode("utf-8-sig"))) if f["vigente"] == "si"][:quedan]
    ids, lectura, _ = _vias(_tabla(lambda f: f if f["codigo"] in vistas else None))
    assert ids["vias:PE"]["denominador"] == (quedan if vale else 126)
    assert vale or "el resumen del MTC dice [6, 118]" in lectura.avisos[0][1]


def test_si_no_se_puede_comprobar_la_tabla_vale_el_libro():
    ids, lectura, _ = _vias(resumen=CAIDO)
    assert ids["vias:PE"]["denominador"] == 126 and "se cortó" in lectura.avisos[0][1]
    ids, lectura, _ = _vias(resumen=b"no es un libro")
    assert ids["vias:PE"]["denominador"] == 126 and "cambió de forma" in lectura.avisos[0][1]


def test_el_resumen_de_un_mismo_reporte_se_baja_una_vez_y_sigue_mandando():
    estado: dict = {}
    _vias(estado=estado)
    assert "mtc-resumen.xlsx" not in _vias(estado=estado)[2]
    ids, lectura, _ = _vias(_tabla(lambda f: f if f["departamento"] != "Puno" else None), estado["mtc"]["url"], estado=estado)
    assert ids["vias:PE"]["denominador"] == 124 and lectura.avisos


def _con_atico(reporte: str, estado: str) -> bytes:
    """La tabla a ese reporte, con Atico en ese estado desde el 20."""
    atico = {"estado": estado, "estado_desde": "2026-12-20 dia", "estado_anterior": "restringido"}
    return _tabla(lambda f: f | {"ultimo_reporte": reporte if f["vigente"] == "si" else "2026-12-24 dia"} | (atico if f["codigo"] == "VIALES-006971" else {}))


def _atico(estado: dict) -> str:
    return next(h for h in estado["mtc"]["hechos"] if h["id"] == "VIALES-006971")["dia"]


@pytest.mark.parametrize("guardada, ofrecida", [("2026-12-25 noche", "2026-12-26 dia"), ("2026-12-26 dia", "2026-12-25 noche")])
def test_el_libro_compara_con_el_mas_nuevo_entre_lo_guardado_y_la_tabla(guardada, ofrecida):
    """En el más nuevo de los dos Atico estaba restringida, y el libro del 27 la da por cerrada: se cerró el 27."""
    estado: dict = {}
    for reporte, pagina, ahora in ((guardada, CAIDO, AHORA), (ofrecida, ENLACE.format("27-12-26"), "2026-12-27T14:00:00Z")):
        _vias(_con_atico(reporte, "restringido" if reporte == "2026-12-26 dia" else "interrumpido"), pagina, ahora, estado, _resumen(5, 119))
    assert estado["mtc"]["dia"] == "2026-12-27" and _atico(estado) == "2026-12-27"


def test_el_libro_no_se_compara_con_un_reporte_posterior():
    """La tabla de la noche no cuadra y queda el libro de esa mañana: lo que pasó después no le cambia la fecha."""
    estado: dict = {}
    _vias(_con_atico("2026-12-26 noche", "restringido"), estado=estado, resumen=_resumen(1, 11))
    assert estado["mtc"]["turno"] == "dia" and _atico(estado) == "2026-12-01"


@pytest.mark.parametrize("con_memoria", [True, False])
def test_una_tabla_rechazada_no_cambia_ninguna_fecha_del_libro(con_memoria):
    """La tabla del 26 no cuadra con su resumen y el libro del 27 es válido: queda lo mismo que si la tabla no hubiera llegado."""
    def hechos(cuerpo) -> list[dict]:
        estado: dict = {}
        if con_memoria:
            _vias(_con_atico("2026-12-25 noche", "interrumpido"), CAIDO, estado=estado, resumen=_resumen(5, 119))
        _, lectura, _ = _vias(cuerpo, ENLACE.format("27-12-26"), "2026-12-27T14:00:00Z", estado, _resumen(1, 11))
        assert lectura.avisos and estado["mtc"]["dia"] == "2026-12-27"
        return estado["mtc"]["hechos"]
    assert hechos(_con_atico("2026-12-26 noche", "restringido")) == hechos(CAIDO)


def _reportes(ultimo="2026-12-26 dia", fuente=None, totales=(6, 118)) -> bytes:
    fuente = fuente or next(f["fuente"] for f in csv.DictReader(io.StringIO(CUERPO.decode("utf-8-sig"))) if f["vigente"] == "si")
    return f"reporte,fuente,interrumpidos,restringidos\n2026-12-25 noche,https://x.pe/,5,119\n{ultimo},{fuente},{totales[0]},{totales[1]}\n".encode()


def _sin_vigentes(f: dict) -> dict:
    return f | {"vigente": "no"}


def test_con_su_lista_de_reportes_la_tabla_da_lo_mismo():
    assert _vias(reportes=_reportes())[0] == _vias()[0]


def test_un_reporte_sin_ningun_tramo_deja_todo_en_cero():
    """Solo lo dice la lista de reportes, y su libro lo confirma."""
    cero = _reportes("2026-12-26 noche", ENLACE.format("26-12-26").replace("manana", "noche"), (0, 0))
    ids, lectura, _ = _vias(_tabla(_sin_vigentes), resumen=_resumen(0, 0), reportes=cero)
    assert (ids["vias:PE"]["valor"], ids["vias:PE"]["denominador"], ids["vias:PE"]["datosHasta"], lectura.avisos) == (0, 0, "2026-12-26T17:00:00Z", [])
    ids, lectura, _ = _vias(_tabla(_sin_vigentes), reportes=cero)  # el libro dice 6 y 118
    assert ids["vias:PE"]["denominador"] == 126 and "resumen del MTC" in lectura.avisos[0][1]


@pytest.mark.parametrize("quedan, resumen, vale", [(0, (0, 0), True), (0, (1, 0), False), (0, (0, 2), False), (1, (0, 0), False), (1, (1, 1), True)])
def test_un_cero_exige_que_la_tabla_y_el_resumen_digan_lo_mismo(quedan, resumen, vale):
    """Entre dos conteos con tramos se tolera una diferencia de dos; entre ninguno y alguno, no."""
    vistas = [f["codigo"] for f in csv.DictReader(io.StringIO(CUERPO.decode("utf-8-sig"))) if f["vigente"] == "si"][:quedan]
    cuerpo = _tabla(lambda f: f if f["codigo"] in vistas else f | {"vigente": "no"})
    ids, lectura, _ = _vias(cuerpo, resumen=_resumen(*resumen), reportes=_reportes(totales=resumen))
    assert (ids["vias:PE"]["denominador"], lectura.avisos == []) == ((quedan, True) if vale else (126, False))


@pytest.mark.parametrize("cuerpo, reportes, porque", [
    (_tabla(_sin_vigentes), _reportes(), "a medias"), (CUERPO, _reportes("2026-12-26 noche"), "a medias"),
    (CUERPO, _reportes(totales=(0, 0), ultimo="2026-12-26 noche"), "a medias"), (CUERPO, _reportes(fuente=ENLACE.format("26-12-26")), "a medias"),
    (CUERPO, b"reporte,fuente\n", "ya no trae"), (CUERPO, _reportes(totales=("", 118)), "no se lee"), (CUERPO, CAIDO, "se cortó"),
    (_tabla(lambda f: f | ({"fuente": ENLACE.format("25-12-26")} if f["codigo"] == "VIALES-007136" else {})), SIN_LISTA, "un mismo reporte")])
def test_una_tabla_que_no_es_del_ultimo_reporte_de_su_lista_no_se_usa(cuerpo, reportes, porque):
    ids, lectura, _ = _vias(cuerpo, reportes=reportes)
    assert ids["vias:PE"]["denominador"] == 126 and porque in lectura.avisos[0][1]


def test_si_la_tabla_salto_reportes_el_cierre_lleva_el_dia_en_que_ocurrio():
    """Atico estaba restringida en lo guardado del 25; la tabla del 26 por la noche dice que se cerró el 20, no el 26."""
    estado: dict = {}
    _vias(_con_atico("2026-12-25 noche", "restringido"), CAIDO, estado=estado, resumen=_resumen(5, 119))
    _vias(_con_atico("2026-12-26 noche", "interrumpido"), CAIDO, estado=estado)
    assert _atico(estado) == "2026-12-20"


def test_un_telefono_en_la_causa_no_se_publica():
    cuerpo = _tabla(lambda f: f | {"evento": "Derrumbe, llamar al 987 654 321"})
    assert {h["que"] for h in _hechos(cuerpo).values()} == {"causa no dicha", "causa no dicha (hubo huaicos)"}


def test_se_dice_que_hubo_huaicos_aunque_el_mtc_marque_otra_causa():
    """Atico, 26 de diciembre: el MTC marcó «Derrumbe» y contó en el relato «generando huaicos de lodo y piedras». El tablero no lo sumaba."""
    hechos = _hechos()
    assert {k: h["que"] for k, h in hechos.items() if "(hubo" in h["que"]} == {
        "VIALES-006971": "Derrumbe (hubo huaicos)", "VIALES-006969": "Derrumbe (hubo huaicos)", "VIALES-007133": "Erosión de plataforma (hubo huaicos)"}
    assert Counter(h["que"] for h in hechos.values())["Huaico"] == sum(f["evento"] == "Huaico" and f["vigente"] == "si" for f in csv.DictReader(io.StringIO(CUERPO.decode("utf-8-sig"))))


@pytest.mark.parametrize("relato, hubo", [
    ("se produjo el ingreso de HUAICOS en el sector Ocoña", True), ("bajó un huayco", True), ("limpieza producto del huaico.", True),
    ("Sin nuevos huaicos. El día 26 cayó un huaico", True), ("sin pase debido al huaico", True), ("no hay paso por huaico", True),
    ("Hay riesgo de lluvias. Cayó un huaico", True),
    ("vigilancia ante posibles deslizamientos, derrumbes y huaicos", False), ("probables huaicos", False), ("un eventual huaico", False),
    ("riesgo de caída de huaicos", False), ("peligro de huaicos", False), ("amenaza de huaicos", False), ("prevención de huaicos", False),
    ("trabajos para evitar huaicos", False), ("zona propensa a huaicos", False), ("podrían generarse huaicos", False), ("en caso de huaicos", False),
    ("se descarta huaico", False), ("sin nuevos huaicos", False), ("sin derrumbes ni huaicos", False), ("no se registraron huaicos", False),
    ("sin que se hayan reportado nuevos huaicos", False), ("no se han presentado huaicos", False), ("no se produjo huaico", False),
    ("Quebrada del Huayco km 3", False), ("Sector Huayco", False), ("Puente Huayco", False), ("Río Huayco", False), ("Caserío El Huayco", False), ("Quebrada Los Huaycos", False),
    ("Ruta alterna: Tambo - Huayco - Sivia", False), ("trabajos en Huaycoloro", False), ("se activó la quebrada", False)])
def test_solo_un_huaico_que_ocurrio_cambia_la_causa(relato, hubo):
    assert ext_mtc_tabla.con_huaicos("Derrumbe", relato) == ("Derrumbe (hubo huaicos)" if hubo else "Derrumbe")
    assert ext_mtc_tabla.con_huaicos("Huaico", relato) == "Huaico"


NOCHE = ENLACE.replace("manana", "noche")


def test_el_reporte_de_la_noche_se_lee_aunque_la_tabla_no_lo_tenga():
    """28 de diciembre, 8 PM: la tabla seguía en la noche del 27, el MTC no había subido el de esa mañana y el de la noche traía 15 cerradas."""
    ids, lectura, pedidos = _vias(noche=NOCHE.format("26-12-26"))
    assert (ids["vias:PE"]["valor"], ids["vias:PE"]["datosHasta"], ids["vias:PE"]["enlace"]) == (7, "2026-12-26T17:00:00Z", NOCHE.format("26-12-26"))
    assert "Reporte de la noche del 26/12" in lectura.detalle and lectura.avisos == [] and pedidos.count("mtc-reporte.xlsx") == 1


def test_una_via_que_se_cerro_entre_la_manana_y_la_noche_se_cerro_ese_dia():
    estado: dict = {}
    _vias(_con_atico("2026-12-26 dia", "restringido"), estado=estado, resumen=_resumen(5, 119))
    _, _, pedidos = _vias(CAIDO, estado=estado, noche=NOCHE.format("26-12-26"))
    assert "mtc-reporte.xlsx" in pedidos and (estado["mtc"]["turno"], _atico(estado)) == ("noche", "2026-12-26")
    assert "mtc-reporte.xlsx" not in _vias(CAIDO, estado=estado, noche=NOCHE.format("26-12-26"))[2]


def test_sin_la_pagina_de_la_noche_vale_el_libro_de_la_manana():
    ids, lectura, _ = _vias(CAIDO, noche=CAIDO)
    assert ids["vias:PE"]["datosHasta"] == "2026-12-26T05:00:00Z" and "(noche)" in lectura.avisos[1][1]


def test_si_el_libro_de_la_noche_no_sirve_vale_el_de_la_manana():
    dado = {"noche": b"roto", "manana": LIBRO}
    ctx = contexto(AHORA, estado={})
    paginas = {"mtc-pagina-noche.html": NOCHE.format("26-12-26"), "mtc-pagina.html": ENLACE.format("26-12-26")}

    def pedir(clave, url):
        if clave == "mtc-reporte.xlsx":
            return dado[url.rsplit("-", 1)[1].removesuffix(".xlsx")]
        if clave not in paginas:
            raise CAIDO
        return paginas[clave].encode()
    ctx.pedir = pedir
    lectura = ext_mtc.vias(ctx)
    assert (lectura.indicadores[0]["datosHasta"], ctx.estado["mtc"]["turno"]) == ("2026-12-26T05:00:00Z", "dia")
    assert "no se usa el libro del MTC (noche)" in lectura.avisos[-1][1]


def _sin(columna: str) -> bytes:
    return CUERPO.replace(columna.encode(), b"otra", 1)


@pytest.mark.parametrize("cuerpo, porque", [
    (CAIDO, "se cortó"), (_sin("estado_desde"), "ya no trae"), (_tabla(lambda f: f | {"ultimo_reporte": "ayer"}), "de qué reporte"),
    (_tabla(lambda f: f | ({"ultimo_reporte": "2026-12-26 noche"} if f["codigo"] == "VIALES-007136" else {})), "a medias"),
    (_tabla(lambda f: f | {"vigente": "no"}), "a medias"), (_tabla(lambda f: f | {"estado": "normal"}), "a medias"),
    (_tabla(lambda f: f | {"fuente": "https://otro.pe/x.xlsx"}), "no enlazan"), (_tabla(lambda f: f | {"departamento": "Atlántida"}), "desconocido"),
    (_tabla(lambda f: f | {"ultimo_reporte": "2026-12-30 dia"}), "futura")])
def test_una_tabla_que_no_sirve_deja_el_libro_y_lo_avisa(cuerpo, porque):
    libro = (FIXTURES / "mtc-reporte.xlsx").read_bytes()
    ids, lectura, _ = con(ext_mtc.vias, {ext_mtc_tabla.CLAVE_REPORTES: SIN_LISTA, "mtc-pagina-noche.html": NOCHE_VIEJA, ext_mtc_tabla.CLAVE: cuerpo, "mtc-pagina.html": PAGINA, "mtc-reporte.xlsx": libro}, "2026-12-24T14:00:00Z", {})
    assert ids["vias:PE"]["valor"] == 7 and porque in lectura.avisos[0][1]


def test_si_falla_la_pagina_del_mtc_basta_con_la_tabla():
    ids, lectura, _ = _vias(pagina=CAIDO)
    assert ids["vias:PE"]["valor"] == 6 and "no llegó la página" in lectura.avisos[0][1]
    with pytest.raises(FuenteCaida, match="se cortó"):
        _vias(CAIDO, CAIDO, noche=CAIDO)


def test_si_fallan_las_dos_siguen_los_tramos_del_reporte_guardado_con_su_fecha():
    estado: dict = {}
    antes, _, _ = _vias(estado=estado)
    ids, lectura, _ = _vias(CAIDO, CAIDO, estado=estado)
    assert [ids["vias:PE"][c] for c in ("valor", "denominador", "datosHasta")] == [6, 124, antes["vias:PE"]["datosHasta"]]
    assert Counter(h["familia"] for h in estado["mtc"]["hechos"]) == {"tramo": 6, "via-limitada": 16, "via-demora": 102}
    assert [porque in texto for porque, (_, texto) in zip(("no se usa la tabla", "no llegó la página"), lectura.avisos, strict=True)] == [True, True]


@pytest.mark.parametrize("ahora, estado", [("2026-12-28T05:00:00Z", "vigente"), ("2026-12-28T05:00:01Z", "atrasado")])
def test_con_mas_de_36_horas_la_tabla_sale_atrasada(ahora, estado):
    """El reporte de la noche cuenta desde el mediodía: el MTC no dice su hora."""
    assert _vias(_tabla(_de_noche), ahora=ahora)[0]["vias:PE"]["estado"] == estado


def test_cada_nombre_de_ruta_es_el_que_escribe_el_mtc():
    """En los reportes del 24 al 26 de diciembre; la vista por ruta los busca con ese nombre."""
    rutas = Counter(h["via"] for h in _hechos().values() if not h["via"].startswith("PE-"))
    assert rutas == {"Panamericana Norte": 10, "Panamericana Sur": 4, "Carretera Central": 2, "Corredor Vial Interoceánico Sur": 11}


def test_el_libro_tambien_dice_que_hubo_huaicos():
    """Es el camino del 28 de diciembre: la tabla no tenía ese reporte."""
    fila = ["1", "V-1", "46382", "Arequipa\nCamaná / Ocoña", "Red Vial Nacional: PE-1S (Panamericana Sur),\nTramo: Atico - Ocoña,\nSector: Km 762+900 - Km 762+950", "TRÁNSITO INTERRUMPIDO", "50",
            "Precipitaciones pluviales - Pérdida de plataforma\nSe continúa la limpieza con maquinaria pesada producto del huaico."]
    assert ext_mtc._hecho(fila)["que"] == "Pérdida de plataforma (hubo huaicos)"


def test_un_reporte_de_la_noche_mal_fechado_no_borra_el_ultimo_bueno():
    """Pasada la medianoche, la página enlaza uno con la fecha del día que empieza: antes dejaba las vías sin ningún valor."""
    estado: dict = {}
    _vias(CAIDO, estado=estado, noche=NOCHE.format("26-12-26"))
    ids, lectura, _ = _vias(CAIDO, ahora="2026-12-27T05:40:00Z", estado=estado, noche=NOCHE.format("27-12-26"))
    assert (ids["vias:PE"]["datosHasta"], ids["vias:PE"]["valor"]) == ("2026-12-26T17:00:00Z", 7) and "futura" in lectura.avisos[-1][1]
    ids, _, _ = _vias(CAIDO, ENLACE.format("27-12-26"), "2026-12-27T13:00:00Z", estado, noche=NOCHE.format("26-12-26"))
    assert ids["vias:PE"]["datosHasta"] == "2026-12-27T05:00:00Z"


# --- Las sumas ------------------------------------------------------------------------------------------------------------

def _conteo(lectura, familia: str) -> dict[str, tuple[int, int]]:
    """Lugar → (interrumpidos, afectados), como los publica el robot."""
    return {i["ambito"]["codigo"]: (i["valor"], i["denominador"]) for i in lectura.indicadores if i["id"].startswith(f"{familia}:")}


def _suma(cuentas) -> tuple[int, int]:
    return sum(c[0] for c in cuentas), sum(c[1] for c in cuentas)


def _de(cuentas: dict, depto: str) -> list:
    return [v for c, v in cuentas.items() if c.startswith(depto)]


def _sin_provincia(unos: list, depto: str) -> list:
    return [u for h, u in unos if h["codigo"].startswith(depto) and not h["provincia"]]


@pytest.mark.parametrize("tabla", [CUERPO, CAIDO])
def test_el_pais_sus_departamentos_sus_provincias_y_la_lista_dan_lo_mismo(tabla):
    """El 30 de diciembre Piura decía 48 y sus provincias sumaban 9. Por la tabla y por el libro, la cuenta es una sola."""
    estado: dict = {}
    lectura = _vias(tabla, estado=estado)[1]
    deptos, provincias = _conteo(lectura, "vias"), _conteo(lectura, "vias-provincia")
    pais, unos = deptos.pop("PE"), [(h, (int(h["familia"] == "tramo"), 1)) for h in estado["mtc"]["hechos"]]
    assert provincias and _suma(deptos.values()) == pais == _suma([u for _, u in unos])
    assert {d: _suma(_de(provincias, d) + _sin_provincia(unos, d)) for d in deptos} == deptos


@pytest.mark.parametrize(("celda", "provincia"), [
    ("Piura\nAyabaca / Suyo", "2002"), ("Piura\nSullana / Querotillo", "2006"), ("Piura\nMorrropón / Santo Domingo", "2004"),
    ("Piura\nMorrropón / Querotillo", ""), ("Piura", ""),
])
def test_con_un_nombre_mal_escrito_la_provincia_sale_del_otro_y_sin_ninguno_no_se_adivina(celda, provincia):
    """Los tres primeros son del reporte del 30 de diciembre de 2026."""
    assert ext_mtc._lugar(celda)[2] == provincia


@pytest.mark.parametrize(("codigo", "nombres", "provincia"), [
    ("2006", ("Sullana", "Querotillo"), "2006"), ("", ("Sullana", "Querotillo"), "2006"), ("1501", ("Sullana", "x"), "2006"), ("20", ("x", "y"), ""),
])
def test_la_provincia_de_la_tabla_sale_de_su_codigo_y_si_no_de_su_nombre(codigo, nombres, provincia):
    fila = {"departamento": "Piura", "ubigeo": codigo, "provincia": nombres[0], "distrito": nombres[1]}
    assert ext_mtc_tabla._provincia(fila) == provincia


def test_un_reporte_guardado_sin_la_provincia_la_da_por_su_distrito():
    hechos = [{"codigo": "200210", "familia": "tramo"}, {"codigo": "20", "familia": "via-demora"}]
    assert ext_mtc.por_provincia(hechos) == {"2002": [1, 0]}


@pytest.mark.parametrize("relato, dicho", [
    ("Se realizó el relleno, habiéndose restablecido temporalmente un (01) carril, lo que permite el paso vehicular de manera restringida.", "un solo carril"),
    ("La concesionaria habilitó el pase restringido, se mantiene el paso vehicular de manera controlada y por turnos, por lo que se recomienda precaución.", "no pasa todo el tránsito"),
    ("El personal de mantenimiento trabaja por turnos en la limpieza. Se dio tránsito vehicular restringido.", ""),
    ("Se restableció el pase en un carril.", "un solo carril"), ("Se restablecerá un carril en las próximas horas.", ""),
    ("Paso vehicular restablecido con normalidad y el personal labora por turnos.", ""),
    ("Se produjo erosión del carril derecho de la vía.", ""), ("Se habilitó ambos carriles.", ""),
    ("Aún no se restablece un carril.", "no pasa todo el tránsito"), ("No se ha habilitado un carril.", "no pasa todo el tránsito"),
    ("Tránsito restringido mientras el equipo atiende por turnos.", ""), ("Tránsito restringido; los operarios atienden por turnos.", ""),
    ("Paso restringido con operarios en la vía, que atienden por turnos.", ""), ("El equipo pesado limpia y hay paso vehicular por turnos.", "no pasa todo el tránsito")])
def test_un_carril_o_por_turnos_es_paso_limitado_y_no_solo_demora(relato, dicho):
    """La Brea (Piura, km 1082+830) y Olmos (Lambayeque, km 103) salían entre las que solo demoran, el 30 de diciembre de 2026."""
    assert ext_mtc._limite(f"Pérdida de plataforma\n{relato}") == dicho


@pytest.mark.parametrize("ruta, departamento, nombre", [
    ("PE-1N", "20", "Panamericana Norte"), ("PE-1N", "04", "Panamericana Sur"), ("PE-1S", "04", "Panamericana Sur"), ("PE-1S", "24", "Panamericana Norte"),
    ("PE-1N", "15", "Panamericana Norte"), ("PE-1S", "15", "Panamericana Sur"), ("PE-1NJ", "14", "PE-1NJ"), ("", "14", "Vía nacional")])
def test_chala_no_queda_en_la_panamericana_norte(ruta, departamento, nombre):
    """El MTC escribió PE-1N en Chala (Arequipa); la 1N va de Lima a Tumbes."""
    assert ext_mtc_tabla._via(ruta, departamento) == nombre


@pytest.mark.parametrize("cambia, punto", [
    ({}, [-16.4364, -73.1176]), ({"latitud": "-12.05", "longitud": "-77.04"}, None), ({"latitud": "-73.1176", "longitud": "-16.4364"}, None),
    ({"latitud": ""}, None), ({"longitud": "s/d"}, None), ({"latitud": "nan"}, None), ({"latitud": "0", "longitud": "0"}, None),
    ({"ubigeo": "04"}, None), ({"ubigeo": "0402"}, [-16.4364, -73.1176]), ({"ubigeo": "040299"}, None)])
def test_el_punto_de_un_tramo_vale_solo_si_cae_en_su_distrito(cambia, punto):
    """Ocoña, distrito 040206: el punto es el que trae el reporte del 31 de diciembre de 2026."""
    fila = {"latitud": "-16.43640", "longitud": "-73.11760", "ubigeo": "040206"} | cambia
    assert ext_mtc_tabla._punto(fila) == punto


def test_un_punto_junto_al_borde_de_su_distrito_vale_y_uno_a_medio_kilometro_no():
    """La Panamericana Sur en Ocoña va junto al mar: con la costa simplificada, un punto de la vía puede caer apenas fuera."""
    todos, lon, fuera = limites.limits(), -73.2126, -16.4016
    assert todos.containing(6, lon * todos.scale, fuera * todos.scale) is None
    assert ext_mtc_tabla._punto({"latitud": str(fuera), "longitud": str(lon), "ubigeo": "040206"}) == [fuera, lon]
    assert ext_mtc_tabla._punto({"latitud": "-16.4061", "longitud": str(lon), "ubigeo": "040206"}) is None
    assert not todos.touches("999999", fuera, lon)


def _lista(cuerpo: bytes) -> dict[str, dict]:
    """Los tramos uno por uno, como salen en el documento."""
    def los_dos(ctx):
        ext_mtc.vias(ctx)
        return ext_mtc.uno_por_uno(ctx)
    return con(los_dos, {ext_mtc_tabla.CLAVE: cuerpo, ext_mtc_tabla.CLAVE_REPORTES: SIN_LISTA, "mtc-pagina-noche.html": NOCHE_VIEJA,
                         "mtc-pagina.html": ENLACE.format("26-12-26"), "mtc-resumen.xlsx": RESUMEN, "mtc-reporte.xlsx": LIBRO}, AHORA, {})[0]


def test_el_punto_llega_al_documento_como_lo_pide_el_contrato():
    sin = next(k for k, h in _hechos().items() if h["familia"] == ext_mtc.CERRADA)
    lista = _lista(_tabla(lambda f: f | {"latitud": "" if f["codigo"] == sin else f["latitud"]}))
    ambitos = [i["ambito"] for i in lista.values()]
    con_punto = [a for a in ambitos if "punto" in a]
    assert "punto" not in lista[f"tramo:{sin}"]["ambito"] and len(con_punto) > 0.9 * len(ambitos)
    contrato = json.loads((FIXTURES.parents[4] / "docs/tablero/contrato/externo.schema.json").read_text(encoding="utf-8"))
    valida = jsonschema.Draft202012Validator({"$ref": "#/$defs/ambito", "$defs": contrato["$defs"]})
    assert all(map(valida.is_valid, ambitos)) and not valida.is_valid(con_punto[0] | {"punto": [-16.4]})
