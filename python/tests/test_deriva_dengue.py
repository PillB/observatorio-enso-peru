"""Ningún cambio de la fuente publica otra lista de dengue sin que nadie se entere (``tools/deriva_dengue.py``)."""

from __future__ import annotations

from datetime import date

import pytest

from enso.tablero import den_sala
from tools import deriva_dengue as d
from tools.deriva_tablero import BENIGN, LOUD, SILENT

DOC = {"corte": "x", "semana": 1, "periodo": 1, "pais": 1, "alto": [{"codigo": "150101"}], "entra": [{"codigo": "200101"}], "otros": [3], "avisos": [{"codigo": "a", "texto": "t"}]}
#: Lo único que da la misma lista: con una sola semana del año, sus acumulados son los mismos casos, y Huancavelica tiene ocho.
IGUALES = {"diciembre": set(), "enero": {"acumulados"}, "enero-seguido": {"sin-HUANCAVELICA"}, "enero-tarde": set(), "cierre": {"sin-cambio"}}
LUGARES = {f"{que}-{x}" for x in [*d._muestra()["tablas"]["TODOS"]["datos"]["Departamento"], "provincia-de-LIMA", "provincia-de-PIURA"] for que in ("sin", "doble")}
SIEMPRE = {*d.CUADRAN, *LUGARES, "semanas-corridas", "semanas-adelantadas", "semanas-corridas-y-cortadas", "misma-tabla-otra-fecha", "cortado",
           "pagina-web", "nada", "vacia", *(f"renombra:{x}" for x in ("1", "PIURA", "TODOS", "Departamento", "Distrito", "tablas", "titulo", "datos"))}
DEBEN = {**dict.fromkeys(IGUALES, SIEMPRE), "cierre": {"sin-cambio", *d.DEL_ANIO}}


def _con(casos: list, *veredictos: str) -> set[str]:
    return {c.cambio for c in casos if c.veredicto in veredictos}


@pytest.mark.parametrize("escena", IGUALES)
def test_ningun_cambio_pasa_callado(escena):
    """Cada guarda de la lectura tiene aquí el cambio que la hizo falta. Falla si uno pasa en silencio, si una excepción mueve más distritos de los que
    se aceptaron, si ya no hace falta y queda escrita (taparía el mismo cambio el día en que vuelva), si uno deja de tocar la lectura y parece
    inofensivo, o si dejan de correr."""
    casos = d.corridas()[escena]()
    assert d.malos(casos) == [] and _con(casos, SILENT) == {c for e, c in d.ALLOWLIST if e == escena}
    assert _con(casos, BENIGN) == IGUALES[escena] and _con(casos, LOUD, BENIGN, SILENT) >= DEBEN[escena]


def test_las_escenas_son_las_que_se_prueban():
    assert set(d.corridas()) == set(IGUALES) and len(LUGARES) == 2 * (23 + 2)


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
    otra, avisada = {**DOC, "entra": [{"codigo": "200102"}]}, {**DOC, "avisos": [*DOC["avisos"], {"codigo": "b", "texto": "u"}]}
    assert [d.veredicto(DOC, x)[0] for x in (otra, {**otra, "avisos": avisada["avisos"]}, avisada, {**DOC, "nota": 1}, {**otra, "avisos": []})] == [
        SILENT, LOUD, LOUD, BENIGN, SILENT]


def test_una_excepcion_no_cubre_un_efecto_mayor_que_el_que_se_acepto():
    """Salen dos distritos y entra uno: son tres. Falla si se cuenta uno de los dos lados, o si basta con estar en la lista."""
    v = d.veredicto(DOC, {**DOC, "alto": [], "entra": [{"codigo": "150102"}]})
    casos = [d.Caso("enero", "sin-PUNO", *v), d.Caso("enero", "sin-PUNO", SILENT, "", 2), d.Caso("enero", "otro", SILENT, "", 0), d.Caso("enero", "x", LOUD, "", 99)]
    assert (v[0], v[2]) == (SILENT, 3) and d.malos(casos) == [casos[0], casos[2]]


def _por(veces: int, casos: dict) -> dict:
    return {c: [n * veces for n in v] if c[:4] == "1501" else v for c, v in casos.items()}


def test_una_provincia_falta_en_todas_las_tablas_que_la_suman():
    """La fila «San Luis» de Lima trae juntos el de la capital y el de Cañete. Falla si la sala deja de cuadrar, que se notaría por otra cosa, o si se
    lleva casos de otra provincia."""
    m, sin_, doble = (den_sala.matriz(d._bytes(f(d._muestra()))).casos for f in (dict, d._de_provincia("1501", 0), d._de_provincia("1501", 2)))
    assert m["150514"] and doble == _por(2, m) and {c: v for c, v in _por(0, m).items() if any(v)} == {c: v for c, v in sin_.items() if any(v)}


def test_lo_que_se_ve_a_medias_hecho_a_mano():
    """Un tercio de cada casilla, y el doble de todas menos una. Falla si la casilla impar no queda, que lo vería la comprobación de los múltiplos, si se
    cambia otro departamento o si el total del país se queda como estaba: el cambio se notaría por no cuadrar."""
    casos = {"150101": [7, 7, 7, 7], "200101": [10, 0, 6, 9], "200601": [4, 2, 1, 5]}
    m = den_sala.Lectura(date(2026, 12, 24), 2026, casos, [21, 9, 14, 21], [])
    tercio, casi = (d._solo_en(m, "20", d.A_MEDIAS[n]) for n in ("a-un-tercio", "doble-salvo-uno"))
    assert (tercio.casos, tercio.pais) == ({"150101": [7] * 4, "200101": [3, 0, 2, 3], "200601": [1, 0, 0, 1]}, [11, 7, 9, 11])
    assert casi.casos == {"150101": [7] * 4, "200101": [21, 0, 12, 18], "200601": [8, 4, 2, 10]} and casi.pais == [36, 11, 21, 35]
    todos = {"200101": [10, 2, 6, 9], "200601": [4, 2, 1, 5]}
    assert [len(d._solo_en(m._replace(casos=todos), "20", f).avisos) for f in (d.A_MEDIAS["doble-salvo-uno"], lambda c: {k: [2 * n for n in v] for k, v in c.items()})] == [0, 1]


def test_en_diciembre_casi_todos_los_departamentos_a_medias_se_notan():
    """Son las cifras de ``docs/tablero/dengue.md``. Falla si se ve menos de lo que dice, o más y nadie lo corrige."""
    assert d.a_medias("diciembre") == {"a-un-tercio": {"callan": "5 de 23", "mueven": 3}, "doble-salvo-uno": {"callan": "6 de 23", "mueven": 7}}


SEMANAS = [(2026, s) for s in range(1, 14)]


def test_la_cuenta_de_avisos_sobre_la_historia_hecha_a_mano():
    """Trece semanas de 2026: en la 12 un distrito de Piura pasa de 20 a 110 casos, y ese aviso dura dos; en la 13 no trae ninguno y el país baja
    de 120 a 60. Falla si se salta la última semana o si el mayor cambio se busca solo hacia arriba."""
    r = d.umbrales(SEMANAS, {"200101": [20] * 11 + [110, 0], "150101": [100 - s for s in range(11)] + [10, 60]})
    assert r.pop("loVe").keys() == d.FACTORES.keys() and r.pop("conFeriados")["0.5"] == "0 de 0"
    assert r.pop("sinEseAnio")[0].endswith(" de 12") and r.pop("dobles").keys() == {"departamentos", "provincias"}
    assert r == {"semanas": 2, "den-pais-salta": 1, "den-silencio": 1, "den-salto": 2, "semana-rara": 0, "pais-doble": 0,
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


def test_cuantas_veces_avisaria_el_pais_con_un_limite_que_no_lo_vio_hecho_a_mano(monkeypatch):
    """El límite de una semana es 2,2 veces y lo más que cambió fueron 2, en 2021: un margen de 1,1. Sin 2021 lo más fue 1,5, y el límite sería 1,65: ese
    año habría avisado una vez. Falla si el año se mira con un límite que ya lo contaba, que nunca avisa, o si no se guarda el margen."""
    monkeypatch.setattr(d.den_lista, "SALTA_PAIS", (2.2,))
    semanas = [(a, s) for a in (2020, 2021, 2022) for s in (1, 2, 3)]
    assert d.sin_ese_anio(semanas, [100, 150, 150, 150, 300, 300, 300, 200, 200]) == ["1 de 8"]
    assert d.sin_ese_anio(semanas, [100, 150, 150, 150, 240, 240, 240, 160, 160]) == ["0 de 8"]


def test_cuantas_tablas_del_anio_parecerian_contadas_dos_veces_hecho_a_mano():
    """Cuatro distritos de Piura: 2, 4, 6 y 8 casos cada semana, y en la tercera uno trae 3. Con ocho casillas o más hay una tabla de dos semanas, que
    parecería doble, y una de tres, que ya no. En 2027 empieza otra tabla. Falla si se juntan los años o si se mira cada semana por su cuenta."""
    casos = {"200101": [2, 2, 3, 2, 2], "200102": [4] * 5, "200103": [6] * 5, "200601": [8] * 5}
    semanas = [(2026, 1), (2026, 2), (2026, 3), (2027, 1), (2027, 2)]
    assert d.dobles(semanas, casos) == {"departamentos": "2 de 3", "provincias": "0 de 1"}


def test_cuanto_se_aparta_la_sala_de_los_libros_hecho_a_mano():
    """Ocho semanas de 2026, y en la última el libro trae 80 casos donde la sala trae 100: 20 de 600, de 700 y de 800. Falla si se mezclan los
    años, si se compara antes de tapar o si el último tramo no se mira."""
    m = den_sala.Lectura(date(2026, 3, 10), 2026, {"150101": [100] * 8, "150102": [1] * 8}, [101] * 8, [])
    libros = {"150101": [7] * 2 + [100] * 7 + [80], "150102": [9] * 2 + [3] * 8}
    r = d.contra_la_sala([(2025, 52), (2025, 53), *((2026, s) for s in range(1, 9))], libros, m)
    assert r == {"tramos": 3, "aparta": [0.0, round(20 / (8 * 102), 3)]}
