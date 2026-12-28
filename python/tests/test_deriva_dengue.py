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
    casos = [d.Caso("enero", "sin-PUNO", *v[:2], v[2] + 1), d.Caso("enero", "sin-PUNO", *v), d.Caso("enero", "otro", SILENT, "", 0), d.Caso("enero", "x", LOUD, "", 99)]
    assert (v[0], v[2]) == (SILENT, 3) and d.malos(casos) == [casos[0], casos[2]]


def test_de_las_dos_corridas_del_dia_cuenta_la_que_menos_avisa():
    """Así pasó: un departamento que perdía casi todos sus casos se avisaba en la primera corrida, y en la segunda ya no. Falla si basta con que una avise,
    o si las dos se comparan con la primera de antes."""
    otra = {**DOC, "alto": []}
    avisada = {**otra, "avisos": [*DOC["avisos"], {"codigo": "b", "texto": "u"}]}
    assert [d.el_peor([DOC, DOC], x)[0] for x in ([avisada, otra], [otra, avisada], [avisada, avisada], [avisada, DOC], [DOC, DOC])] == [SILENT, SILENT, LOUD, LOUD, BENIGN]
    assert d.el_peor([DOC, otra], [DOC, otra])[0] == BENIGN


def test_el_simulador_corre_dos_veces_sobre_lo_que_guardo_la_primera(tmp_path, monkeypatch):
    """Falla si la segunda corrida parte otra vez del archivo de ayer, si se repite la respuesta de la primera, o si lo de un cambio llega al siguiente."""
    def arma(m, carpeta, hoy):
        (carpeta / "corridas").write_text(antes := (carpeta / "corridas").read_text() + m)
        return antes
    monkeypatch.setattr(d.dengue, "arma", arma)
    (tmp_path / "corridas").write_text("ayer ")
    assert [d._con_lo_guardado(tmp_path, None, m) for m in "ab"] == [["ayer a", "ayer aa"], ["ayer b", "ayer bb"]]


def _por(veces: int, casos: dict) -> dict:
    return {c: [n * veces for n in v] if c[:4] == "1501" else v for c, v in casos.items()}


def test_una_provincia_falta_en_todas_las_tablas_que_la_suman():
    """La fila «San Luis» de Lima trae juntos el de la capital y el de Cañete. Falla si la sala deja de cuadrar, que se notaría por otra cosa, o si se
    lleva casos de otra provincia."""
    m, sin_, doble = (den_sala.matriz(d._bytes(f(d._muestra()))).casos for f in (dict, d._de_provincia("1501", 0), d._de_provincia("1501", 2)))
    assert m["150514"] and doble == _por(2, m) and {c: v for c, v in _por(0, m).items() if any(v)} == {c: v for c, v in sin_.items() if any(v)}


def test_lo_que_se_ve_a_medias_hecho_a_mano():
    """Un tercio de los casos de cada semana, y el doble de todas menos una. Falla si la casilla impar no queda, o si es una de las que se tapan, que lo vería la comprobación de los múltiplos, si se
    cambia otro departamento o si el total del país se queda como estaba: el cambio se notaría por no cuadrar."""
    casos = {"150101": [7, 7, 7, 7], "200101": [10, 0, 6, 9], "200601": [4, 2, 1, 5]}
    m = den_sala.Lectura(date(2026, 12, 24), 2026, casos, [21, 9, 14, 21], [])
    tercio, casi = (d._solo_en(m, "20", d.A_MEDIAS[n]) for n in ("a-un-tercio", "doble-salvo-uno"))
    assert (tercio.casos, tercio.pais) == ({"150101": [7] * 4, "200101": [3, 0, 2, 3], "200601": [2, 1, 0, 2]}, [12, 8, 9, 12])
    assert casi.casos == {"150101": [7] * 4, "200101": [21, 0, 12, 18], "200601": [8, 4, 2, 10]} and casi.pais == [36, 11, 21, 35]
    assert d.A_MEDIAS["doble-salvo-uno"]({"200101": [0, 1, 4], "200601": [2, 3, 1]}) == {"200101": [0, 2, 9], "200601": [4, 6, 2]}
    todos = {"200101": [10, 3, 6, 9], "200601": [4, 3, 3, 5]}
    assert [len(d._solo_en(m._replace(casos=todos), "20", f).avisos) for f in (d.A_MEDIAS["doble-salvo-uno"], lambda c: {k: [2 * n for n in v] for k, v in c.items()})] == [0, 1]


@pytest.mark.parametrize("escena, quinto, tercio, doble", [("diciembre", (5, 3), (5, 3), (6, 7)), ("enero", (5, 5), (7, 6), (15, 12))])
def test_hasta_donde_se_nota_un_departamento_a_medias(escena, quinto, tercio, doble):
    """Son las cifras de ``docs/tablero/dengue.md``. Falla si se ve menos de lo que dice, o más y nadie lo corrige."""
    son = zip(("a-un-quinto", "a-un-tercio", "doble-salvo-uno"), (quinto, tercio, doble))
    assert d.a_medias(escena) == {n: {"callan": f"{callan} de 23", "mueven": mueven} for n, (callan, mueven) in son}


SEMANAS = [(2026, s) for s in range(1, 14)]


def test_la_cuenta_de_avisos_sobre_la_historia_hecha_a_mano():
    """Trece semanas de 2026: en la 12 un distrito de Piura pasa de 20 a 110 casos, y ese aviso dura dos; en la 13 no trae ninguno y el país baja
    de 120 a 60. Falla si se salta la última semana o si el mayor cambio se busca solo hacia arriba."""
    r = d.umbrales(SEMANAS, {"200101": [20] * 11 + [110, 0], "150101": [100 - s for s in range(11)] + [10, 60]})
    assert r.pop("loVe").keys() == d.FACTORES.keys() and r.pop("conFeriados")["0.5"] == "0 de 0"
    assert r.pop("sinEseAnio")[0].endswith(" de 12") and r.pop("dobles").keys() == {"departamentos", "provincias"}
    assert r.pop("cruzaElAnio")["provincias"]["entero"] == ["0 de 0"] * 4
    enero = r.pop("callaEnFeriados")["0.5"], *r.pop("noEmpiezan").values(), r.pop("traenPoco")["seguidas"]["provincias"]["entero"]
    assert enero == ("0 de 0",) * 4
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


def test_cuantos_departamentos_callarian_en_feriados_hecho_a_mano():
    """Lima pasa de 100 casos a 70 y Piura de 200 a 90; Tumbes no se mira, con 99. Con todos los casos calla Piura, y con el 70 %, también Lima: 49. Falla
    si se compara con la última semana del año, que no se leyó (en Piura trae 90), o con otra que no sea la primera."""
    casos = {"150101": [5, 100, 70, 70], "200101": [5, 200, 90, 90], "240101": [5, 99, 99, 1]}
    assert d.calla_en_feriados([(2025, 50), (2025, 51), (2025, 52), (2026, 1)], casos) == {"1": "1 de 2", "0.8": "1 de 2", "0.7": "2 de 2", "0.6": "2 de 2", "0.5": "2 de 2"}


def test_cuantos_no_empezarian_el_anio_hecho_a_mano():
    """Piura termina el año con 10 casos por semana en Sullana y 30 en la capital, y en enero Sullana trae el primero en la tercera. Con una semana solo
    se mira a la capital y al departamento; con dos y con tres, también a Sullana, que falta en una de las dos. Falla si el promedio sale de otras
    semanas o si se cuenta a las que no se miran."""
    semanas = [(2025, 48), (2025, 49), (2025, 50), (2025, 51), (2025, 52), (2026, 1), (2026, 2), (2026, 3)]
    casos = {"200101": [0] + [30] * 7, "200601": [900] + [10] * 4 + [0, 0, 1]}
    assert d.no_empiezan(semanas, casos) == {"departamentos": "0 de 3", "provincias": "1 de 5"}


def test_cuantos_traerian_poco_en_enero_hecho_a_mano():
    """Lima y Áncash traen 100 cada semana; Tacna, 9, y no se mira. Piura sube de 100 a 200 en la última de diciembre y baja a 155: un tercio son 50, con la
    casilla que se tapa contada como 2, menos de la mitad de 200 y justo la mitad de 100. Sullana trae 40, 30 y 10: con la última no se mira, y con la de antes parece que faltan casos. Falla si se compara con
    otra semana, si la parte se le quita a todos o si se cuenta a los que no se miran."""
    semanas = [(2025, 49), (2025, 50), (2025, 51), (2025, 52), (2026, 1), (2026, 2), (2026, 3)]
    casos = {"150101": [100] * 7, "020101": [100] * 7, "230101": [9] * 7, "200101": [7, 7, 60, 170, 145, 7, 7], "200601": [7, 7, 40, 30, 10, 7, 7]}
    assert d.traen_poco(semanas, casos) == {
        "seguidas": {"departamentos": {"entero": "0 de 3", "un tercio": "3 de 3", "un quinto": "3 de 3"},
                     "provincias": {"entero": "0 de 3", "un tercio": "3 de 3", "un quinto": "3 de 3"}},
        "con una sin leer": {"departamentos": {"entero": "0 de 3", "un tercio": "2 de 3", "un quinto": "3 de 3"},
                             "provincias": {"entero": "1 de 4", "un tercio": "3 de 4", "un quinto": "4 de 4"}}}


def test_cuantos_lugares_que_faltaban_se_seguirian_diciendo_hecho_a_mano():
    """Piura traía 100 por semana y en enero trae 85, 85 y 810, mientras en el departamento del medio casi se duplican: con una y con dos semanas parece que
    falta, y con tres ya no. Su quinta parte no llega a la mitad de lo que tocaba en cuatro semanas, 358 de 360, y con cinco sí. Loreto pasa en la
    tercera, y en la cuarta otra vez no: ya se olvidó. Lima e Ica traen todo desde la primera. A Tumbes, que tuvo 40 casos y ninguno en las cuatro
    últimas, no se le espera nada; Tacna, con 39, no se mira. Si Lima trae la cuarta parte, la del medio baja, y un quinto de Piura o de Ica pasa antes por
    todo. Con la mitad de los casos en todo el país no le falta a nadie más."""
    semanas = [(2025, s) for s in range(41, 53)] + [(2026, s) for s in range(1, 9)]
    casos = {"110101": [100] * 12 + [180] * 8, "150101": [1000] * 12 + [2000] * 8, "160101": [100] * 12 + [85, 85, 190] + [0] * 5,
             "200101": [500] * 8 + [100] * 4 + [85, 85] + [810] * 6, "230101": [39] + [0] * 19, "240101": [40] + [0] * 19}
    esperado = {"entero": ["2 de 5", "2 de 5", "0 de 5", "0 de 5"], "a un quinto": ["4 de 5", "4 de 5", "4 de 5", "3 de 5"],
                "a un quinto, y el mayor a un cuarto": ["4 de 5", "4 de 5", "3 de 5", "1 de 5"],
                "entero, y llega 0.8": ["2 de 5"], "entero, y llega 0.7": ["2 de 5"], "entero, y llega 0.5": ["2 de 5"]}
    assert d.cruza_el_anio(semanas, casos) == {"departamentos": esperado, "provincias": esperado}
    for corta in (slice(1, None), slice(None, -1)):  # sin doce semanas antes, u ocho después, ese año no se mira
        assert d.cruza_el_anio(semanas[corta], {c: v[corta] for c, v in casos.items()})["departamentos"]["entero"] == ["0 de 0"] * 4


def test_un_quinto_de_los_casos_es_un_quinto():
    """Diez distritos con un caso, y uno con 90. Falla si se divide cada casilla: de los diez no quedaría ninguno, y no se sabría cuánto se perdió."""
    casos = {**{f"20010{n}": [1, 0] for n in range(10)}, "200201": [90, 4]}
    quinto = d._parte(casos, 1, 5)
    assert [sum(v) for v in zip(*quinto.values())] == [20, 1] and sum(v[0] for v in list(quinto.values())[:10]) == 2
    assert d._parte(casos, 1, 1) == casos


def test_cuantas_veces_avisaria_el_pais_con_un_limite_que_no_lo_vio_hecho_a_mano(monkeypatch):
    """El límite de una semana es 2,2 veces y lo más que cambió fueron 2, en 2021: un margen de 1,1. Sin 2021 lo más fue 1,5, y el límite sería 1,65: ese
    año habría avisado una vez. Falla si el año se mira con un límite que ya lo contaba, que nunca avisa, o si no se guarda el margen."""
    monkeypatch.setattr(d.den_lista, "SALTA_PAIS", (2.2,))
    semanas = [(a, s) for a in (2020, 2021, 2022) for s in (1, 2, 3)]
    assert d.sin_ese_anio(semanas, [100, 150, 150, 150, 300, 300, 300, 200, 200]) == ["1 de 8"]
    assert d.sin_ese_anio(semanas, [100, 150, 150, 150, 240, 240, 240, 160, 160]) == ["0 de 8"]


def test_cuantas_tablas_del_anio_parecerian_contadas_dos_veces_hecho_a_mano():
    """Cuatro distritos de Piura: 6, 8, 10 y 12 casos cada semana, y en la tercera uno trae 7. Con ocho casillas o más hay una tabla de dos semanas, que
    parecería doble, y una de tres, que ya no. En 2027 empieza otra tabla. Falla si se juntan los años, si se mira cada semana por su cuenta o si se
    cuentan las casillas tapadas: con ellas, una sola semana ya tendría ocho."""
    casos = {"200101": [6, 6, 7, 6, 6], "200102": [8] * 5, "200103": [10] * 5, "200601": [12] * 5, **{f"20060{i}": [3] * 5 for i in range(2, 6)}}
    semanas = [(2026, 1), (2026, 2), (2026, 3), (2027, 1), (2027, 2)]
    assert d.dobles(semanas, casos) == {"departamentos": "2 de 3", "provincias": "0 de 1"}


def test_cuanto_se_aparta_la_sala_de_los_libros_hecho_a_mano():
    """Ocho semanas de 2026, y en la última el libro trae 80 casos donde la sala trae 100: 20 de 600, de 700 y de 800. Falla si se mezclan los
    años, si se compara antes de tapar o si el último tramo no se mira."""
    m = den_sala.Lectura(date(2026, 3, 10), 2026, {"150101": [100] * 8, "150102": [1] * 8}, [101] * 8, [])
    libros = {"150101": [7] * 2 + [100] * 7 + [80], "150102": [9] * 2 + [3] * 8}
    r = d.contra_la_sala([(2025, 52), (2025, 53), *((2026, s) for s in range(1, 9))], libros, m)
    assert r == {"tramos": 3, "aparta": [0.0, round(20 / (8 * 102), 3)]}
