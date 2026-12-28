"""Ningún cambio de la fuente publica otra lista de dengue sin que nadie se entere (``tools/deriva_dengue.py``)."""

from __future__ import annotations

from datetime import date

import pytest

from enso.tablero import den_sala
from tools import deriva_dengue as d
from tools.deriva_tablero import BENIGN, LOUD, SILENT

DOC = {"corte": "x", "semana": 1, "periodo": 1, "pais": 1, "alto": [1], "entra": [2], "otros": [3], "avisos": [{"codigo": "a", "texto": "t"}]}
#: Lo único que da la misma lista: con una sola semana del año, sus acumulados son los mismos casos, y Huancavelica tiene ocho.
IGUALES = {"diciembre": set(), "enero": {"acumulados"}, "enero-seguido": {"sin-HUANCAVELICA"}, "enero-tarde": set(), "cierre": {"sin-cambio"}}
DEPARTAMENTOS = {f"{que}-{x}" for x in d._muestra()["tablas"]["TODOS"]["datos"]["Departamento"] for que in ("sin", "doble")}
SIEMPRE = {*d.CUADRAN, *DEPARTAMENTOS, "semanas-corridas", "semanas-adelantadas", "semanas-corridas-y-cortadas", "misma-tabla-otra-fecha", "cortado",
           "pagina-web", "nada", "vacia", *(f"renombra:{x}" for x in ("1", "PIURA", "TODOS", "Departamento", "Distrito", "tablas", "titulo", "datos"))}
DEBEN = {**dict.fromkeys(IGUALES, SIEMPRE), "cierre": {"sin-cambio", *d.DEL_ANIO}}


def _con(casos: list, *veredictos: str) -> set[str]:
    return {c.cambio for c in casos if c.veredicto in veredictos}


@pytest.mark.parametrize("escena", IGUALES)
def test_ningun_cambio_pasa_callado(escena):
    """Cada guarda de la lectura tiene aquí el cambio que la hizo falta. Falla si uno pasa en silencio, si una excepción ya no hace falta y queda
    escrita (taparía el mismo cambio el día en que vuelva), si uno deja de tocar la lectura y parece inofensivo, o si dejan de correr."""
    casos = d.corridas()[escena]()
    assert _con(casos, SILENT) == {c for e, c in d.ALLOWLIST if e == escena}, d.malos(casos)
    assert _con(casos, BENIGN) == IGUALES[escena] and _con(casos, LOUD, BENIGN, SILENT) >= DEBEN[escena]


def test_las_escenas_son_las_que_se_prueban():
    assert set(d.corridas()) == set(IGUALES) and len(DEPARTAMENTOS) == 2 * 23


def test_ningun_cambio_deja_la_respuesta_como_estaba():
    """Falla si vuelven a contarse los que no cambian nada: la primera versión daba por probados 87 de 140 que eran la misma lectura."""
    e = d.escenas()["diciembre"]
    todos = d.cambios(e)
    assert all(c != d._bytes(e.ahora) for _, c in todos) and len({n for n, _ in todos}) == len(todos)


def test_la_muestra_con_numeros_inventados_cuadra_y_no_son_multiplos():
    """Con un 5 en cada casilla tapada, cualquier departamento chico parecería contado cinco veces, y el simulador vería avisos que no son suyos."""
    m = den_sala.matriz(d._bytes(d._muestra()))
    assert m.avisos == [] and {n for v in m.casos.values() for n in v} >= {1, 2, 3, 4, 5}


def test_una_lista_que_cambia_sin_aviso_es_silenciosa():
    otra, avisada = {**DOC, "entra": [9]}, {**DOC, "avisos": [*DOC["avisos"], {"codigo": "b", "texto": "u"}]}
    assert [d.veredicto(DOC, x)[0] for x in (otra, {**otra, "avisos": avisada["avisos"]}, avisada, {**DOC, "nota": 1}, {**otra, "avisos": []})] == [
        SILENT, LOUD, LOUD, BENIGN, SILENT]


SEMANAS = [(2026, s) for s in range(1, 14)]


def test_la_cuenta_de_avisos_sobre_la_historia_hecha_a_mano():
    """Trece semanas de 2026: en la 12 un distrito de Piura pasa de 20 a 110 casos, y ese aviso dura dos; en la 13 no trae ninguno y el país baja
    de 120 a 60. Falla si se salta la última semana o si el mayor cambio se busca solo hacia arriba."""
    r = d.umbrales(SEMANAS, {"200101": [20] * 11 + [110, 0], "150101": [100 - s for s in range(11)] + [10, 60]})
    assert r.pop("loVe").keys() == d.FACTORES.keys() and r.pop("conFeriados")["0.5"] == "0 de 0"
    assert r == {"semanas": 2, "den-pais-salta": 1, "den-silencio": 1, "den-salto": 2, "copiada": 0,
                 "elPaisCambio": [2.0, 1.83, 1.85], "menosCasos": 60, "menosDistritos": 1}


def test_cuanto_ve_el_salto_del_pais_hecho_a_mano():
    """Lima, 100 casos cada semana, y cien distritos con uno, que la sala tapa y se cuentan como 2. Al triplicarse, los tapados siguen contando 2 y
    Lima 300: el país pasa de 300 a 500 y no llega a 1,8 veces. Falla si se cambia después de tapar, que daría tres veces, o si no se cuentan
    todas las semanas que lo sufrirían."""
    llano = {"150101": [100] * 4}
    assert d.cuanto_ve(llano) == {"triple": ["3 de 3", "2 de 2"], "doble": ["3 de 3", "0 de 2"], "mitad": ["3 de 3", "0 de 2"],
                                  "tercio": ["3 de 3", "2 de 2"], "acumulados": ["3 de 3", "0 de 2"]}
    assert d.cuanto_ve({**llano, **{f"20{n:04}": [1] * 4 for n in range(100)}})["triple"] == ["0 de 3", "0 de 2"]
    assert d.cuanto_ve({"150101": [100, 300, 100]})["triple"] == ["1 de 2", "1 de 1"]  # con una sin leer, contra la de dos semanas atrás


def test_cuantas_veces_los_feriados_darian_un_aviso_sin_motivo_hecho_a_mano():
    """Dos cambios de año: de 100 a 120 casos y de 100 a 90; el tercero no se mira, con 99. Con el 60 % son 72 y 54, y el límite es 55,6. Falla si se
    mira otra semana o si se cuentan los años con pocos casos."""
    semanas = [(2020, 1), (2020, 52), (2021, 1), (2021, 52), (2022, 1), (2022, 52), (2023, 1)]
    assert d.con_feriados(semanas, [500, 100, 120, 100, 90, 99, 1]) == {"0.8": "0 de 2", "0.7": "0 de 2", "0.6": "1 de 2", "0.5": "1 de 2"}


def test_cuanto_se_aparta_la_sala_de_los_libros_hecho_a_mano():
    """Ocho semanas de 2026, y en la última el libro trae 80 casos donde la sala trae 100: 20 de 600, de 700 y de 800. Falla si se mezclan los
    años, si se compara antes de tapar o si el último tramo no se mira."""
    m = den_sala.Lectura(date(2026, 3, 10), 2026, {"150101": [100] * 8, "150102": [1] * 8}, [101] * 8, [])
    libros = {"150101": [7] * 2 + [100] * 7 + [80], "150102": [9] * 2 + [3] * 8}
    r = d.contra_la_sala([(2025, 52), (2025, 53), *((2026, s) for s in range(1, 9))], libros, m)
    assert r == {"tramos": 3, "aparta": [0.0, round(20 / (8 * 102), 3)]}
