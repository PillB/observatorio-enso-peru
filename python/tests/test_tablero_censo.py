"""Las filas que el tablero traía y ya no trae (``enso.tablero.ext_censo``). El repaso son 41 lecturas de verdad; lo que debía avisarse
en ellas se buscó a mano, sin usar el programa (``fixtures/tablero/censo/LEEME.md``)."""

from __future__ import annotations

import importlib.util
import json
from datetime import timedelta
from pathlib import Path

import pytest

from enso.tablero import ext_censo, ext_senamhi, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, Lectura, ambito, departamentos, desde_iso, indicador, iso
from tools import deriva_tablero

AQUI = Path(__file__).resolve().parent
REPASO = json.loads((AQUI / "fixtures/tablero/censo/repaso.json").read_text(encoding="utf-8"))
CONTRATO = AQUI.parents[1] / "docs/tablero/contrato/validar.py"
RIOS, T0 = ext_senamhi.RIOS, desde_iso("2026-12-29T14:00:00Z")


# --- El repaso de dos días -----------------------------------------------------------------------------------------------

def _catalogo(ids: set[str]) -> dict[str, list]:
    out: dict[str, list] = {}
    for i in sorted(ids):
        fuente, dimension, nombre, unidad = REPASO["familias"][i.split(":")[0]]
        out.setdefault(fuente, []).append([i, dimension, nombre, unidad, {"nombre": i}, None])
    return out


def _repasa() -> list[tuple[str, dict]]:
    estado, ids, avisos = {}, set(), []
    for lectura in REPASO["lecturas"]:
        antes = _catalogo(ids)
        ids = ids - set(lectura["salen"].split()) | set(lectura["entran"].split())
        ctx = Contexto(desde_iso(lectura["hora"]), None, estado)
        filas = [{"id": i, "valor": None, "datosHasta": None} for i in ids]
        ext_censo.faltantes(ctx, antes, filas)
        fichas = [dict.fromkeys(("institucion", "producto", "url"), "") | {"id": f} for f in {v[0] for v in REPASO["familias"].values()}]
        avisos += [(lectura["hora"], a) for a in ext_censo.por_avisar(ctx, fichas, filas)]
    return avisos


def test_en_dos_dias_de_verdad_avisa_las_seis_filas_que_se_perdieron_y_ninguna_mas():
    salieron = sum(len(x["salen"].split()) for x in REPASO["lecturas"])
    assert salieron > 1000, "el repaso tiene cientos de avisos y cortes que terminaron, y esos no se avisan"
    avisadas = {cual.split(", ")[-1] for _, a in _repasa() for cual in a["cuales"]}
    assert avisadas == {"rio-estacion:47E1A052", "rio-estacion:111302", "camas-uci-disponibles:24", "camas-uci-disponibles:08",
                        "camas-uviclin:08", "camas-uviclin-libres:08"}


def test_la_estacion_que_salio_a_las_10_30_se_avisa_esa_tarde():
    hora, primero = _repasa()[0]
    assert (primero["fuente"], primero["desde"]) == ("senamhi-rios", "2026-12-29T15:30:11Z")
    assert timedelta(hours=3) <= desde_iso(hora) - desde_iso(primero["desde"]) < timedelta(hours=5)


# --- En el documento -----------------------------------------------------------------------------------------------------

def _estacion(codigo: str, hora) -> dict:
    return indicador(f"rio-estacion:{codigo}", "rios", "Umbral del río en la estación", "nivel", RIOS,
                     {"nivel": "estacion", "codigo": codigo, "nombre": f"Estación {codigo}"}, 0, hora)


def _corre(estado: dict, ahora, codigos, *, hora=None) -> tuple[dict, list, list]:
    """Una corrida con una sola fuente: (documento por id, eventos, lo que se avisa)."""
    def lector(_ctx):
        if codigos is None:
            raise FuenteCaida("no respondió")
        return Lectura([_estacion(c, hora or ahora) for c in codigos], hora or ahora)
    ctx = Contexto(ahora, None, estado)
    doc, eventos = externo.documento(ctx, ahora, [(RIOS, lector)])
    return doc, eventos, externo._filas_por_avisar(ctx, doc, eventos)


def _ids(doc: dict) -> dict[str, dict]:
    return {i["id"]: i for i in doc["indicadores"]}


def test_la_fila_que_falta_sale_sin_dato_con_su_motivo_y_se_avisa_a_las_tres_horas():
    estado: dict = {}
    _corre(estado, T0, "AB")
    doc, eventos, avisa = _corre(estado, T0 + timedelta(hours=1), "A")
    b = _ids(doc)["rio-estacion:B"]
    assert (b["estado"], b["valor"]) == ("sin_dato", None)
    assert b["motivo"] == "SENAMHI dejó de darla: no viene desde la lectura del 29/12 a las 10:00"
    assert [e["code"] for e in eventos] == ["tablero-fila-perdida"] and avisa == []
    doc, _, avisa = _corre(estado, T0 + timedelta(hours=5), "A")
    assert _ids(doc)["rio-estacion:B"]["motivo"] == b["motivo"], "la hora es la de la primera falta"
    assert [(a["que"], a["cuantas"], a["cuales"]) for a in avisa] == [("ya no viene", 1, ["Umbral del río en la estación, Estación B"])]


def test_si_vuelve_se_olvida_y_a_los_siete_dias_se_da_por_retirada():
    estado: dict = {}
    _corre(estado, T0, "AB")
    _corre(estado, T0 + timedelta(hours=1), "A")
    doc, eventos, avisa = _corre(estado, T0 + timedelta(hours=6), "AB")
    assert _ids(doc)["rio-estacion:B"]["estado"] == "vigente" and (eventos, avisa) == ([], [])
    _corre(estado, T0 + timedelta(hours=7), "A")
    assert "rio-estacion:B" in _ids(_corre(estado, T0 + timedelta(days=7), "A")[0])
    doc, eventos, avisa = _corre(estado, T0 + timedelta(days=7, hours=8), "A")
    assert "rio-estacion:B" not in _ids(doc) and (eventos, avisa) == ([], [])


def test_una_fuente_caida_no_son_filas_perdidas_y_lo_perdido_sigue_a_la_vista():
    estado: dict = {}
    _corre(estado, T0, "ABC")
    _corre(estado, T0 + timedelta(hours=1), "AB")
    doc, eventos, _ = _corre(estado, T0 + timedelta(hours=2), None)
    motivos = {i: f["motivo"] for i, f in _ids(doc).items()}
    assert motivos["rio-estacion:A"] == motivos["rio-estacion:B"] == "SENAMHI: no respondió"
    assert motivos["rio-estacion:C"].startswith("SENAMHI dejó de darla")
    assert _corre(estado, T0 + timedelta(hours=9), "AB")[2][0]["cuantas"] == 1


def test_lo_que_quita_nuestro_codigo_no_se_avisa_y_lo_que_quita_la_fuente_si(monkeypatch):
    def pierde_todas(antes: str, despues: str):
        estado: dict = {}
        monkeypatch.setenv("GITHUB_SHA", antes)
        _corre(estado, T0, "AB")
        monkeypatch.setenv("GITHUB_SHA", despues)
        doc, eventos, _ = _corre(estado, T0 + timedelta(hours=1), "")
        return len(doc["indicadores"]), [e["code"] for e in eventos]
    assert pierde_todas("a1", "b2") == (0, ["tablero-familia-retirada"])
    assert pierde_todas("a1", "a1") == (2, ["tablero-fila-perdida"])


def test_con_otro_codigo_una_sola_fila_perdida_si_se_avisa(monkeypatch):
    estado: dict = {}
    monkeypatch.setenv("GITHUB_SHA", "a1")
    _corre(estado, T0, "AB")
    monkeypatch.setenv("GITHUB_SHA", "b2")
    assert "rio-estacion:B" in _ids(_corre(estado, T0 + timedelta(hours=1), "A")[0])


def test_una_copia_vieja_se_avisa_aunque_traiga_todas_las_filas():
    estado: dict = {}
    _corre(estado, T0, "AB")
    vieja = T0 - timedelta(hours=16)
    assert _corre(estado, T0 + timedelta(hours=1), "AB", hora=vieja)[2] == []
    avisa = _corre(estado, T0 + timedelta(hours=5), "AB", hora=vieja + timedelta(hours=1))[2]
    assert [(a["que"], a["cuantas"], a["desde"]) for a in avisa] == [("volvió a una fecha anterior", 2, iso(T0 + timedelta(hours=1)))]
    assert _corre(estado, T0 + timedelta(hours=6), "AB")[2] == []


def test_una_fuente_diaria_leida_varias_veces_con_la_misma_fecha_no_retrocede():
    estado: dict = {}
    for h in (0, 2, 6):
        assert _corre(estado, T0 + timedelta(hours=h), "AB", hora=T0)[2] == []


def test_dos_perdidas_van_juntas_desde_la_primera():
    estado: dict = {}
    _corre(estado, T0, "ZAB")
    _corre(estado, T0 + timedelta(hours=1), "AB")
    _corre(estado, T0 + timedelta(hours=2), "B")
    avisa = _corre(estado, T0 + timedelta(hours=4, minutes=30), "B")[2]
    assert [(a["cuantas"], a["desde"]) for a in avisa] == [(1, "2026-12-29T15:00:00Z")], "la segunda aún no cumple tres horas"
    avisa = _corre(estado, T0 + timedelta(hours=6), "B")[2]
    assert [(a["cuantas"], a["desde"]) for a in avisa] == [(2, "2026-12-29T15:00:00Z")]


def test_la_corrida_deja_en_el_reporte_lo_que_lee_la_incidencia(tmp_path):
    reporte = tmp_path / "r.json"
    assert externo.main(["--fixtures", str(AQUI / "fixtures/tablero/externo"), "--corte", "2026-12-24T15:00:00Z", "--out", str(tmp_path / "d.json"),
                         "--estado", str(tmp_path / "e.json"), "--reporte", str(reporte)]) == 0
    assert json.loads(reporte.read_text(encoding="utf-8"))["filas"] == [], "el día archivado sus departamentos suman el país y no falta nada"


def test_si_la_revision_falla_el_documento_sale_y_no_dice_que_todo_esta_bien():
    estado: dict = {}
    _corre(estado, T0, "AB")
    estado["censo"]["perdidas"] = {"x": "roto"}
    doc, eventos, avisa = _corre(estado, T0 + timedelta(hours=1), "AB")
    assert {i for i, f in _ids(doc).items() if f["estado"] == "vigente"} == {"rio-estacion:A", "rio-estacion:B"}
    assert avisa is None and {e["code"] for e in eventos} == {"tablero-lector-roto"}


def test_el_documento_con_filas_perdidas_cumple_el_contrato():
    spec = importlib.util.spec_from_file_location("validar_contrato", CONTRATO)
    validar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validar)
    estado: dict = {}
    _corre(estado, T0, "AB")
    doc, eventos, _ = _corre(estado, T0 + timedelta(hours=1), "A")
    externo.recorta(doc, eventos)
    assert validar.validar("externo", doc) == []


# --- El país y sus departamentos -----------------------------------------------------------------------------------------

def _cuentas(nombre: str, pais: float, deps: dict[str, float]) -> list[dict]:
    lugares = {"PE": {"nivel": "pais", "codigo": "PE", "nombre": "Perú"}, **{c: ambito(c) for c in deps}}
    return [indicador(f"{nombre}:{c}", "x", nombre, "n", RIOS, lugares[c], v, T0) for c, v in {"PE": pais, **deps}.items()]


TODOS = dict.fromkeys(departamentos(), 2)


@pytest.mark.parametrize("nombre, pais, deps, cuadra", [
    ("vias", 50, TODOS, True),
    ("vias", 52, TODOS, False),                                   # no falta ningún departamento y aun así falta un tramo
    ("vias", 49, TODOS, False),
    ("vias", 52, {c: 2 for c in departamentos()[1:]}, True),      # falta uno: no se sabe cuánto tenía
    ("conflictos", 60, TODOS, True),                              # hay conflictos de varias regiones
    ("conflictos", 49, TODOS, False),
    ("expuestos-vias", 51.1, {c: 2.04 for c in TODOS}, True),     # el redondeo de los kilómetros
    ("expuestos-vias", 49.0, {c: 2.1 for c in TODOS}, False),
    ("rio-umbral", 49, TODOS, True),                              # el Callao cuenta estaciones que son de Lima
])
def test_el_pais_contra_la_suma_de_sus_departamentos(nombre, pais, deps, cuadra):
    assert (ext_censo.no_suman(_cuentas(nombre, pais, deps)) == []) is cuadra


def test_lo_que_no_suma_dice_las_dos_cifras():
    assert ext_censo.no_suman(_cuentas("vias", 52, TODOS)) == [("senamhi-rios", "vias: el país dice 52 y 25 departamentos suman 50")]


# --- Simulación: la fuente retira una fila, con su total corregido -------------------------------------------------------

def _sin_una(cuerpo: bytes, n: int) -> bytes:
    """La capa sin su fila ``n``. El total que declara también baja: si no, ya avisaba el lector («dice 143 y llegaron 142»)."""
    capa = json.loads(cuerpo)
    del capa["features"][n]
    capa.update({k: len(capa["features"]) for k in ("totalFeatures", "numberMatched", "numberReturned") if k in capa})
    return json.dumps(capa).encode()


# Identificadores leídos directamente de los GeoJSON archivados, sin pasar por el lector que se prueba.
@pytest.mark.parametrize("capa, n, esperada", [
    ("estaciones", 0, "rio-estacion:105136"),
    ("estaciones", 7, "rio-estacion:47E08444"),
    ("estaciones", 23, "rio-estacion:472A571A"),
    ("embalses", 0, "embalse:N_POE001"),
    ("embalses", 7, "embalse:C_SIS001"),
    ("embalses", 23, "embalse:C_CUC001"),
])
def test_si_la_capa_llega_entera_con_una_fila_menos_se_dice_cual(capa, n, esperada):
    lectores = [par for par in externo.LECTORES if par[0].id == {"estaciones": "senamhi-rios", "embalses": "senamhi-embalses"}[capa]]
    estado = deriva_tablero._estado()

    def corre(cambia):
        def pedir(clave, url):
            cuerpo = deriva_tablero._archivada(clave, url)
            return cambia(cuerpo) if clave == capa else cuerpo
        return externo.documento(Contexto(deriva_tablero.AHORA, pedir, estado), deriva_tablero.AHORA, lectores)
    antes, _ = corre(lambda b: b)
    despues, eventos = corre(lambda b: _sin_una(b, n))
    _comprueba_fila_perdida(antes, despues, eventos, esperada)


def _comprueba_fila_perdida(antes, despues, eventos, esperada):
    perdidas = [i for i in despues["indicadores"] if "dejó de darla" in (i["motivo"] or "")]
    assert [(i["id"], i["valor"]) for i in perdidas] == [(esperada, None)]
    assert set(_ids(antes)) == set(_ids(despues)), "ninguna fila se va sin dejar su hueco"
    assert "tablero-fila-perdida" in {e["code"] for e in eventos}
