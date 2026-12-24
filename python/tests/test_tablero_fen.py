"""Los datos sobre El Niño del 24-12-2026 (``data/tablero/fen-2026-12-24``) y los indicadores que salen de ellos.

Los valores esperados vienen de lo que publica cada institución (el total de un decreto, de una nota o de un reporte),
no de lo que calcula ``tools.tablero_fen``.
"""

from __future__ import annotations

import json
import re

import pytest
from enso import geo
from tools import tablero_fen as T

TABLAS = {t["id"]: t for t in json.loads((T.BASE / "tablas.json").read_text(encoding="utf-8"))["tablas"]}


def _indicadores() -> dict[str, dict]:
    return {i["id"]: i for d in T.documento()["dimensiones"] for i in d["indicadores"]}


def _suma(nombre: str, columna: str) -> int:
    return sum(int(f[columna] or 0) for f in T.tabla(nombre))


def test_el_anexo_del_decreto_esta_completo():
    # DS 158-2026-PCM: 904 distritos de 19 departamentos (Andina, 14-12-2026).
    deficit = T.tabla("deficit_hidrico_distritos")
    assert (len({(f["ubigeo"], f["distrito"]) for f in deficit}), len({f["ubigeo"][:2] for f in deficit})) == (904, 19)


@pytest.mark.parametrize(("nombre", "columna", "total"), [
    ("riesgo_lluvias", "distritos_muy_alto", 292),  # INDECI, 24-12-2026
    # Defensoría, reporte 272: 150 activos y 42 latentes; fuera de los departamentos, 13 multirregionales (8 activos)
    # y 1 nacional activo. 150 - 8 - 1 = 141 y 42 - 5 = 37.
    ("regiones", "conflictos_activos_oct2026", 141), ("regiones", "conflictos_latentes_oct2026", 37),
])
def test_las_tablas_suman_lo_que_publica_cada_institucion(nombre, columna, total):
    assert _suma(nombre, columna) == total


def test_el_dengue_nacional_cuadra_con_sus_partes():
    # CDC-MINSA, 23-12-2026: 196 562 casos = 125 563 confirmados + 70 999 probables; 393 = 296 + 97 fallecidos.
    d = {k: int(v) for k, v in T.tabla("dengue_nacional")[0].items() if v.isdigit()}
    assert d["casos"] == d["confirmados"] + d["probables"] == 196562
    assert d["fallecidos"] == d["fallecidos_confirmados"] + d["fallecidos_investigacion"] == 393


def test_cada_ubigeo_existe_y_es_del_departamento_que_dice_la_fila():
    gz = geo.gazetteer()
    vistos = 0
    for nombre in TABLAS:
        for f in T.tabla(nombre):
            codigo = f.get("ubigeo")
            if not codigo:
                continue
            vistos += 1
            assert gz.valid(codigo), (nombre, f)
            if f.get("departamento"):
                dep = re.sub(r" (Metropolitana|Provincias)$", "", f["departamento"])
                assert gz.find(dep, "departamento") == [codigo[:2]], (nombre, f)
    assert vistos > 2500


@pytest.mark.parametrize(("valor", "naranja", "rojo", "rango"), [
    ("999.9", "1000", "1300", 0), ("1000", "1000", "1300", 2), ("1299.9", "1000", "1300", 2),
    ("1300", "1000", "1300", 3), ("1360.4", "1000", "1300", 3),
    ("80", "", "", None),          # sin umbral: no es «normal»
    ("110", "106", "105", None),   # umbral de estiaje: pasarlo hacia arriba no es crecida
])
def test_rango_de_un_rio_en_el_borde_de_su_umbral(valor, naranja, rojo, rango):
    assert T.rango_rio(valor, naranja, rojo) == rango


def test_el_rango_coincide_con_el_color_que_da_la_ana():
    color = {"Rojo": 3, "Naranja": 2, "Normal": 0, "Sin umbral": None}
    distintos = [f["departamento"] for f in T.tabla("rios")
                 if T.rango_rio(f["valor"], f["umbral_naranja"], f["umbral_rojo"]) != color[f["estado_ana"]]]
    assert distintos == ["Loreto"] * 4  # umbrales de estiaje: la tabla los trae como «Normal», aquí no tienen rango


@pytest.mark.parametrize(("corte", "max_dias", "esperado"), [
    ("2026-12-23", 1, "vigente"), ("2026-12-22", 1, "atrasado"), ("2026-12-24T17:04:00Z", 0, "vigente"),
    ("1975-02-05", None, "vigente"),
])
def test_estado_en_el_borde_de_su_plazo(corte, max_dias, esperado):
    assert T.estado(corte, "2026-12-24", max_dias) == esperado


@pytest.mark.parametrize(("ahora", "esperado"), [
    ("2026-12-24 07:59", False), ("2026-12-24 08:00", True), ("2026-12-24 10:59", True), ("2026-12-24 11:00", False),
])
def test_un_corte_deja_de_estar_en_curso_a_la_hora_anunciada(ahora, esperado):
    corte = next(f for f in T.tabla("cortes_sunass") if f["codigo"] == "079538")  # Cusco, de 08:00 a 11:00
    assert T.en_curso(corte, ahora) is esperado


def test_las_diez_dimensiones_tienen_un_indicador():
    dims = T.documento()["dimensiones"]
    assert len(dims) == 10 and all(d["indicadores"] for d in dims)


@pytest.mark.parametrize("ident", sorted(_indicadores()))
def test_un_indicador_tiene_dato_o_dice_por_que_falta(ident):
    i = _indicadores()[ident]
    assert i["estado"] in {"vigente", "atrasado", "sin_dato"}
    assert i["estado"] == "vigente" or i["motivo"]
    assert (i["valor"] is None) == (i["estado"] == "sin_dato")


def test_un_dato_viejo_o_dudoso_no_sale_vigente():
    ind = _indicadores()
    # Los conflictos son de octubre y el reporte de noviembre ya debía estar; el operador de Poechos no reporta.
    assert {k for k, i in ind.items() if i["estado"] == "atrasado"} == {"conflictos", "embalse-poechos"}
    assert ind["rios-umbral"]["rangoPorDepartamento"]["20"] == 3  # Chira en Puente Simón Rodríguez: 1360,4 de 1300
    assert "no confirma que el agua volvió" in ind["agua-cortes"]["nota"]


@pytest.mark.parametrize("nombre", ["dengue_departamento", "dengue_provincia_piura", "dengue_distrito"])
def test_los_conteos_de_salud_de_1_a_4_no_estan(nombre):
    conteos = {v for f in T.tabla(nombre) for k, v in f.items() if k.startswith(("casos", "confirmados", "probables"))}
    assert len(conteos) > 5 and not {"1", "2", "3", "4"} & conteos


def test_un_conteo_suprimido_no_se_puede_restar_ni_leer_como_cero():
    # Chochope: 9 casos. Se quitan los dos sumandos, porque el total menos el otro daría el suprimido.
    chochope = next(f for f in T.tabla("dengue_distrito") if f["distrito"] == "Chochope")
    assert (chochope["casos"], chochope["confirmados"], chochope["probables"]) == ("9", "", "")
    # Tacna: suprimido no es 0. Moquegua sí informa 0.
    dep = _indicadores()["dengue-departamento"]["porDepartamento"]
    assert dep["23"] is None and dep["18"] == 0


def test_no_hay_correos_ni_telefonos_de_personas():
    contacto = re.compile(r"[\w.+-]+@[\w-]+\.\w+|\b9\d{2}[ -]?\d{3}[ -]?\d{3}\b")
    for p in sorted(T.BASE.rglob("*.*")):
        texto = re.sub(r"https?://\S+", "", p.read_text(encoding="utf-8"))
        assert not contacto.search(texto), (p.name, contacto.search(texto))


def test_cada_tabla_esta_descrita_y_tiene_de_donde_salio():
    assert {p.stem for p in (T.BASE / "tablas").glob("*.csv")} == set(TABLAS)
    for nombre, meta in TABLAS.items():
        filas = T.tabla(nombre)
        assert filas, nombre
        if nombre != "fuentes" and not meta["url"]:
            assert all(f["url"].startswith("http") for f in filas), nombre


def test_el_documento_publicado_corresponde_a_las_tablas(tmp_path, monkeypatch, capsys):
    assert T.main(["--check"]) == 0
    viejo = tmp_path / "externo.json"
    viejo.write_text(T.OUT.read_text(encoding="utf-8").replace('"valor": 292', '"valor": 291'), encoding="utf-8")
    monkeypatch.setattr(T, "OUT", viejo)
    assert T.main(["--check"]) == 1
    assert "tools.tablero_fen" in capsys.readouterr().err
