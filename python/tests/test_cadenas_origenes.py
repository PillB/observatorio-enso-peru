"""De dónde sale lo que llega a Lima. Cifras inventadas, cuentas a mano."""
from __future__ import annotations

import csv
import gzip
from datetime import date, timedelta

import pytest

from enso.cadenas import origenes as o

LUNES = date(2026, 12, 21)
S = o.SEMANA


def _archivo(carpeta, filas):
    with gzip.open(carpeta / o.ARCHIVO, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])


def test_junta_por_semana_y_por_lugar_solo_lo_pedido(tmp_path):
    _archivo(tmp_path, [["origen.papa", "15", LUNES, 3, LUNES], ["origen.papa", "15", LUNES + timedelta(days=6), 4, LUNES], ["origen.papa", "15", LUNES + S, 9, LUNES],
                        ["origen.papa", "1502", LUNES, 2, LUNES], ["origen.papaya", "15", LUNES, 100, LUNES]])
    assert o.lee(tmp_path, ["papa"]) == {"papa": {"15": {LUNES: 7.0, LUNES + S: 9.0}, "1502": {LUNES: 2.0}}}
    with pytest.raises(ValueError, match="el origen de limon"):
        o.lee(tmp_path, ["papa", "limon"])


def test_lo_usual_cuenta_las_semanas_en_que_un_lugar_no_mando_nada():
    """Tres años, una semana válida de cada uno: mandó 9 y 3, y el otro año nada. Son 4 y no 6."""
    hace = [LUNES - timedelta(days=364 * n) for n in (1, 2, 3)]
    assert o.usual({hace[0]: 9.0, hace[1]: 3.0}, LUNES, set(hace)) == 4.0
    assert o.usual({hace[0]: 9.0}, LUNES, set(hace[:2])) is None, "con dos años no se dice"
    assert o.usual({}, LUNES, {hace[0] + k * S for k in (-2, -1, 0, 1, 2)}) is None, "cinco semanas de un mismo año son un año"


#: Lunes de veinte años en que lo que llega ni crece ni baja.
IGUAL = {LUNES + o.SEMANA * n: 1.0 for n in range(-700, 300)}


def _historia(**lugares):
    """Cada lugar con (lo de siempre, lo de la última semana), en cinco años y pico."""
    semanas = [LUNES - k * S for k in range(300)]
    de = {c: {s: (ahora if s == LUNES else siempre) for s in semanas} for c, (siempre, ahora) in ((k[1:], v) for k, v in lugares.items())}
    return de, {s: float(sum(v[s] for c, v in de.items() if len(c) == 2)) for s in semanas}


def _ultimo(lugares):
    return [(x["nombre"], x["serie"][-1], x["usual"][-1]) for x in lugares]


def test_se_ve_quien_dejo_de_mandar_y_lo_usual_de_los_lugares_suma_lo_usual_del_total():
    de, total = _historia(d15=(60, 5), d1502=(50, 1), d1501=(9, 4), d12=(40, 70), d1201=(39, 69), d1202=(1, 1))
    sale = o.arma("papa", de, total, IGUAL)
    assert sale["nodo"] == "abasto-papa" and len(sale["semanas"]) == 26 and sale["semanas"][-1] == "2026-12-27"
    assert _ultimo(sale["departamentos"]) == [("Junín", 70, 40), ("Lima", 5, 60)] and set(sale["sinLugar"]) == {0}
    assert _ultimo(sale["provincias"]) == [("Huancayo", 69, 39), ("Lima", 4, 9), ("Barranca", 1, 50)], "1202 puso 1 de cada 100: queda dentro de Junín"


def test_lo_que_viene_sin_departamento_se_dice_y_un_total_distinto_detiene():
    de, total = _historia(d15=(90, 90))
    assert o.arma("papa", de, {**total, LUNES: 100.0}, IGUAL)["sinLugar"][-2:] == [0, 10]
    for otro in (101.0, 88.0):
        with pytest.raises(o.NoCuadra, match=f"papa, semana del 2026-12-21: los departamentos suman 90 t y el total dice {otro:.0f} t"):
            o.arma("papa", de, {**total, LUNES: otro}, IGUAL)


def test_una_semana_sin_reporte_del_mercado_no_es_un_cero_de_cada_lugar():
    de, total = _historia(d15=(90, 0))
    sale = o.arma("papa", de, {**total, LUNES: None}, IGUAL)
    assert sale["departamentos"][0]["serie"][-2:] == [90, None] and sale["sinLugar"][-1] is None


def test_la_misma_epoca_son_cinco_semanas_de_cinco_anios():
    cuales = o.vecinas(LUNES)
    assert len(set(cuales)) == 25 and all(s.weekday() == 0 for s in cuales)
    assert sorted(cuales)[-5:] == [date(2025, 12, 8), date(2025, 12, 15), date(2025, 12, 22), date(2025, 12, 29), date(2026, 1, 5)]


@pytest.mark.parametrize(("semana", "con"), [
    (date(2026, 12, 21), [date(2021, 12, 20), date(2022, 12, 19), date(2023, 12, 25), date(2024, 12, 23), date(2025, 12, 22)]),
    (date(2026, 12, 28), [date(2021, 12, 27), date(2022, 12, 26), date(2024, 1, 1), date(2024, 12, 30), date(2025, 12, 29)])])
def test_la_navidad_se_compara_con_navidades_y_el_anio_nuevo_con_los_suyos(semana, con):
    """Las de Navidad traen el 25: la del 20 de diciembre de 2021 cayó en sábado y la de 2022, en domingo."""
    assert sorted(o.iguales(semana)) == con


def test_cada_lugar_se_compara_con_las_mismas_navidades_que_el_total():
    assert o.usual({s: 50.0 if o.fiesta(s) else 100.0 for s in o.vecinas(LUNES)}, LUNES, set(o.vecinas(LUNES))) == 50


def test_las_semanas_de_al_lado_no_cargan_con_la_fiesta():
    cuales = o.iguales(date(2026, 12, 14))
    assert len(cuales) == 25 - 5 - 5 and not any(o.fiesta(s) for s in cuales), "las cinco Navidades y los cinco Años Nuevos que caían a una y dos semanas"
    assert o.iguales(date(2026, 7, 27)) == o.vecinas(date(2026, 7, 27)), "de los otros feriados no se ve que llegue menos"


def test_el_que_ya_no_manda_nada_sigue_a_la_vista_y_el_que_nunca_mando_no():
    """Lleva medio año en cero: por lo que manda hoy no saldría, y es justo el que hay que ver."""
    de, _ = _historia(d15=(60, 60), d1502=(50, 50), d12=(40, 40), d1201=(40, 40), d20=(0, 0))
    hoy = [LUNES - k * S for k in range(26)]
    for lugar in ("15", "1502"):
        de[lugar].update(dict.fromkeys(hoy, 0))
    total = {s: float(sum(de[c][s] for c in ("15", "12"))) for s in de["12"]}
    sale = o.arma("papa", de, total, IGUAL)
    assert [(x["lugar"], x["serie"][-1], x["usual"][-1]) for x in sale["provincias"]] == [("1201", 40, 40), ("1502", 0, 50)]
    assert [x["lugar"] for x in sale["departamentos"]] == ["12", "15"]


# --- Entre cuánto y cuánto suele moverse -----------------------------------------------------------------------------------

def test_lo_corriente_se_mide_con_el_tamanio_de_cada_semana(monkeypatch):
    """Si lo que llega creció a la mitad más y llega justo eso, la semana es de lo más corriente. Donde no se sabe cuánto creció, no es un caso."""
    monkeypatch.setattr(o, "CASOS", 20)
    total, desde = _tres_parejos_y_uno([50] * 30)
    crece = {desde + o.SEMANA * n: 1.5 for n in range(10, 30)}
    assert o.suele(total, 1, desde + o.SEMANA * 30, crece) == [0, 0] and o.suele(total, 1, desde + o.SEMANA * 29, crece) is None


def test_las_mismas_semanas_de_otros_anios_salen_como_llegaron(monkeypatch):
    """Dos años: 7 t hace uno, 3 hace dos. La semana sin dato completo sale en blanco; en la que Lima sí tiene dato y el lugar no mandó, cero. Lo que creció no las toca."""
    una, dos = (LUNES - timedelta(days=364 * n) for n in (1, 2))
    semanas = [LUNES - o.SEMANA, LUNES]
    validas = {una, dos, dos - o.SEMANA}
    assert o.atras({una: 7.4, dos: 3.0, una - o.SEMANA: 99.0}, semanas, validas) == [[None, 7], [0, 3]] and o.atras({}, semanas, set()) == []


def _suma(de_lugares):
    """Año por año y semana por semana, lo de todos los lugares."""
    return [[sum(semana) for semana in zip(*de_un_ano)] for de_un_ano in zip(*de_lugares)]


def test_los_otros_anios_de_los_lugares_suman_los_del_total():
    de, total = _historia(d15=(60, 5), d1501=(60, 5), d12=(40, 70), d1201=(40, 70))
    sale = o.arma("papa", de, total, {s: 2.0 for s in IGUAL})
    suyos = [x["atras"] for x in sale["departamentos"]]
    assert sale["atras"] == _suma(suyos) and len(sale["atras"]) >= 3
    assert {len(x) for x in sale["atras"]} == {o.SEMANAS} and {x["nombre"]: x["atras"][0][-1] for x in sale["departamentos"]} == {"Lima": 60, "Junín": 40}


def _tres_parejos_y_uno(cambios):
    """Tres años de 100 t por semana, justos para que lo usual se pueda decir desde la primera que se pide. Hasta la 50 es 100: solo mira años parejos."""
    desde = date(2022, 1, 3)
    return {desde - o.SEMANA * n: 100.0 for n in range(1, 155)} | {desde + o.SEMANA * n: 100.0 + c for n, c in enumerate(cambios)}, desde


def test_entre_cuanto_y_cuanto_se_aparta_ocho_de_cada_diez_veces(monkeypatch):
    """Cambios de 0, 1, 2… 49 %: el corte de 10 cae en 5 y el de 90 en 44. Juntando dos semanas que suben y bajan 50, el cambio es cero."""
    monkeypatch.setattr(o, "CASOS", 48)
    total, desde = _tres_parejos_y_uno(range(50))
    assert o.suele(total, 1, desde + o.SEMANA * 50, IGUAL) == [5, 44]
    total, desde = _tres_parejos_y_uno([50, -50] * 25)
    assert o.suele(total, 1, desde + o.SEMANA * 50, IGUAL) == [-50, 50] and o.suele(total, 2, desde + o.SEMANA * 50, IGUAL) == [0, 0]


def test_lo_que_se_mira_no_fija_su_propia_vara_y_con_pocos_casos_no_se_dice(monkeypatch):
    monkeypatch.setattr(o, "CASOS", 10)
    total, desde = _tres_parejos_y_uno([0] * 10 + [900] * 30)
    assert o.suele(total, 1, desde + o.SEMANA * 10, IGUAL) == [0, 0]
    assert o.suele(total, 1, desde + o.SEMANA * 9, IGUAL) is None, "nueve casos no dicen qué es lo corriente"
    assert o.suele({**total, desde + o.SEMANA * 3: None}, 1, desde + o.SEMANA * 10, IGUAL) is None, "una semana sin dato no es un caso"


def test_cada_alimento_dice_su_vara_de_una_y_de_cuatro_semanas(monkeypatch):
    """La de cuatro termina antes de las cuatro semanas que se muestran."""
    pedidas = []
    monkeypatch.setattr(o, "CALMA", date(2100, 1, 4))
    monkeypatch.setattr(o, "suele", lambda total, juntas, antes_de, crece: pedidas.append((juntas, antes_de)) or [-1, 1])
    lugares, total = _historia(d15=(1, 1), d1501=(1, 1))
    assert o.arma("papa", lugares, total, IGUAL)["suele"] == {"4": [-1, 1], "1": [-1, 1]}
    assert pedidas == [(4, max(total) - o.SEMANA * 3), (1, max(total))]


@pytest.mark.parametrize(("ultima", "de_cuatro", "de_una"), [
    (date(2026, 6, 29), date(2026, 6, 8), date(2026, 6, 29)), (date(2026, 7, 6), date(2026, 6, 15), date(2026, 6, 29)), (date(2026, 12, 21), date(2026, 6, 29), date(2026, 6, 29))])
def test_los_meses_de_la_emergencia_no_estiran_la_vara(monkeypatch, ultima, de_cuatro, de_una):
    """La última semana que cuenta es la que termina el domingo 28 de junio de 2026."""
    pedidas = {}
    monkeypatch.setattr(o, "suele", lambda total, juntas, antes_de, crece: pedidas.update({juntas: antes_de}))
    de = {c: {ultima - o.SEMANA * n: 1.0 for n in range(300)} for c in ("15", "1501")}
    o.arma("papa", de, {ultima - o.SEMANA * n: 1.0 for n in range(300)}, IGUAL)
    assert pedidas == {4: de_cuatro, 1: de_una}
