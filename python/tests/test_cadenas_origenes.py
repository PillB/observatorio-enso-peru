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


def _historia(**lugares):
    """Cada lugar con (lo de siempre, lo de la última semana), en cinco años y pico."""
    semanas = [LUNES - k * S for k in range(300)]
    de = {c: {s: (ahora if s == LUNES else siempre) for s in semanas} for c, (siempre, ahora) in ((k[1:], v) for k, v in lugares.items())}
    return de, {s: float(sum(v[s] for c, v in de.items() if len(c) == 2)) for s in semanas}


def _ultimo(lugares):
    return [(x["nombre"], x["serie"][-1], x["usual"][-1]) for x in lugares]


def test_se_ve_quien_dejo_de_mandar_y_lo_usual_de_los_lugares_suma_lo_usual_del_total():
    de, total = _historia(d15=(60, 5), d1502=(50, 1), d1501=(9, 4), d12=(40, 70), d1201=(39, 69), d1202=(1, 1))
    sale = o.arma("papa", de, total)
    assert sale["nodo"] == "abasto-papa" and len(sale["semanas"]) == 26 and sale["semanas"][-1] == "2026-12-27"
    assert _ultimo(sale["departamentos"]) == [("Junín", 70, 40), ("Lima", 5, 60)] and set(sale["sinLugar"]) == {0}
    assert _ultimo(sale["provincias"]) == [("Huancayo", 69, 39), ("Lima", 4, 9), ("Barranca", 1, 50)], "1202 puso 1 de cada 100: queda dentro de Junín"


def test_lo_que_viene_sin_departamento_se_dice_y_un_total_distinto_detiene():
    de, total = _historia(d15=(90, 90))
    assert o.arma("papa", de, {**total, LUNES: 100.0})["sinLugar"][-2:] == [0, 10]
    for otro in (101.0, 88.0):
        with pytest.raises(o.NoCuadra, match=f"papa, semana del 2026-12-21: los departamentos suman 90 t y el total dice {otro:.0f} t"):
            o.arma("papa", de, {**total, LUNES: otro})


def test_una_semana_sin_reporte_del_mercado_no_es_un_cero_de_cada_lugar():
    de, total = _historia(d15=(90, 0))
    sale = o.arma("papa", de, {**total, LUNES: None})
    assert sale["departamentos"][0]["serie"][-2:] == [90, None] and sale["sinLugar"][-1] is None


def test_la_misma_epoca_son_cinco_semanas_de_cinco_anios():
    cuales = o.vecinas(LUNES)
    assert len(set(cuales)) == 25 and all(s.weekday() == 0 for s in cuales)
    assert sorted(cuales)[-5:] == [date(2025, 12, 8), date(2025, 12, 15), date(2025, 12, 22), date(2025, 12, 29), date(2026, 1, 5)]


def test_el_que_ya_no_manda_nada_sigue_a_la_vista_y_el_que_nunca_mando_no():
    """Lleva medio año en cero: por lo que manda hoy no saldría, y es justo el que hay que ver."""
    de, _ = _historia(d15=(60, 60), d1502=(50, 50), d12=(40, 40), d1201=(40, 40), d20=(0, 0))
    hoy = [LUNES - k * S for k in range(26)]
    for lugar in ("15", "1502"):
        de[lugar].update(dict.fromkeys(hoy, 0))
    total = {s: float(sum(de[c][s] for c in ("15", "12"))) for s in de["12"]}
    sale = o.arma("papa", de, total)
    assert [(x["lugar"], x["serie"][-1], x["usual"][-1]) for x in sale["provincias"]] == [("1201", 40, 40), ("1502", 0, 50)]
    assert [x["lugar"] for x in sale["departamentos"]] == ["12", "15"]


# --- Entre cuánto y cuánto suele moverse -----------------------------------------------------------------------------------

def test_cuanto_crecio_se_mide_en_el_anio_que_termina_medio_antes():
    """100 t por semana hasta 2023 y 120 desde 2024: en enero de 2026 las 52 semanas que terminan en julio de 2025 traen 120 y las de los cinco años anteriores, entre 100 y 120. Lo que pasó en el último medio año no cuenta."""
    lunes = date(2026, 1, 5)
    total = {s: 120.0 if s >= date(2024, 1, 1) else 100.0 for s in (lunes - o.SEMANA * n for n in range(420))}
    ventana = [lunes - o.SEMANA * n for n in range(27, 79)]
    antes = [total[x] for n in range(1, 6) for s in ventana if (x := s - timedelta(days=364 * n)) in total]
    assert o.crecio(total, lunes) == pytest.approx(120 * len(antes) / sum(antes)) and 1.1 < o.crecio(total, lunes) < 1.2


def test_la_ventana_de_cuanto_crecio_empieza_y_termina_donde_dice():
    lunes = date(2026, 1, 5)
    total = {lunes - o.SEMANA * n: 100.0 for n in range(420)}
    escasez = {**total, **{lunes - o.SEMANA * n: 1.0 for n in range(27)}}
    assert o.crecio(escasez, lunes) == o.crecio(total, lunes) != o.crecio({**total, lunes - o.SEMANA * 27: 1.0}, lunes)
    assert o.crecio({**total, lunes - o.SEMANA * 78: 1.0}, lunes) < o.crecio(total, lunes) < o.crecio({**total, lunes - o.SEMANA * 79: 1.0}, lunes), "la 78 es del año; la 79, ya de antes"


def test_la_emergencia_no_entra_en_cuanto_crecio():
    """Medio año después del 28 de junio de 2026 la ventana se queda quieta: la escasez de estos meses no se vuelve el tamaño de siempre."""
    lunes = date(2027, 6, 7)
    total = {s: 1.0 if s >= date(2026, 6, 29) else 100.0 for s in (lunes - o.SEMANA * n for n in range(440))}
    assert o.crecio(total, lunes) == pytest.approx(1.0) and o.crecio({**total, date(2026, 6, 22): 1.0}, lunes) < 1


@pytest.mark.parametrize(("semanas", "huecos", "sale"), [(234, 0, True), (226, 0, False), (420, 11, True), (420, 12, False)])
def test_con_poca_historia_no_se_dice_cuanto_crecio(semanas, huecos, sale):
    """Hacen falta 41 de las 52 semanas y 151 de los años anteriores."""
    lunes = date(2026, 1, 5)
    total = {lunes - o.SEMANA * n: None if 27 <= n < 27 + huecos else 5.0 for n in range(semanas)}
    assert (o.crecio(total, lunes) == 1.0) is sale and (o.crecio(total, lunes) is None) is not sale


def test_lo_corriente_se_mide_con_el_tamanio_de_cada_semana(monkeypatch):
    """Si lo que llega creció a la mitad más y llega justo eso, la semana es de lo más corriente. Donde no se sabe cuánto creció, no es un caso."""
    monkeypatch.setattr(o, "CASOS", 20)
    total, desde = _tres_parejos_y_uno([50] * 30)
    monkeypatch.setattr(o, "crecio", lambda total, semana: 1.5 if semana >= desde + o.SEMANA * 10 else None)
    assert o.suele(total, 1, desde + o.SEMANA * 30) == [0, 0] and o.suele(total, 1, desde + o.SEMANA * 29) is None


def _tres_parejos_y_uno(cambios):
    """Tres años de 100 t por semana, justos para que lo usual se pueda decir desde la primera que se pide. Hasta la 50 es 100: solo mira años parejos."""
    desde = date(2022, 1, 3)
    return {desde - o.SEMANA * n: 100.0 for n in range(1, 155)} | {desde + o.SEMANA * n: 100.0 + c for n, c in enumerate(cambios)}, desde


def test_entre_cuanto_y_cuanto_se_aparta_ocho_de_cada_diez_veces(monkeypatch):
    """Cambios de 0, 1, 2… 49 %: el corte de 10 cae en 5 y el de 90 en 44. Juntando dos semanas que suben y bajan 50, el cambio es cero."""
    monkeypatch.setattr(o, "CASOS", 48)
    monkeypatch.setattr(o, "crecio", lambda total, semana: 1.0)
    total, desde = _tres_parejos_y_uno(range(50))
    assert o.suele(total, 1, desde + o.SEMANA * 50) == [5, 44]
    total, desde = _tres_parejos_y_uno([50, -50] * 25)
    assert o.suele(total, 1, desde + o.SEMANA * 50) == [-50, 50] and o.suele(total, 2, desde + o.SEMANA * 50) == [0, 0]


def test_lo_que_se_mira_no_fija_su_propia_vara_y_con_pocos_casos_no_se_dice(monkeypatch):
    monkeypatch.setattr(o, "CASOS", 10)
    monkeypatch.setattr(o, "crecio", lambda total, semana: 1.0)
    total, desde = _tres_parejos_y_uno([0] * 10 + [900] * 30)
    assert o.suele(total, 1, desde + o.SEMANA * 10) == [0, 0]
    assert o.suele(total, 1, desde + o.SEMANA * 9) is None, "nueve casos no dicen qué es lo corriente"
    assert o.suele({**total, desde + o.SEMANA * 3: None}, 1, desde + o.SEMANA * 10) is None, "una semana sin dato no es un caso"


def test_cada_alimento_dice_su_vara_de_una_y_de_cuatro_semanas(monkeypatch):
    """La de cuatro termina antes de las cuatro semanas que se muestran."""
    pedidas = []
    monkeypatch.setattr(o, "CALMA", date(2100, 1, 4))
    monkeypatch.setattr(o, "suele", lambda total, juntas, antes_de: pedidas.append((juntas, antes_de)) or [-1, 1])
    lugares, total = _historia(d15=(1, 1), d1501=(1, 1))
    assert o.arma("papa", lugares, total)["suele"] == {"4": [-1, 1], "1": [-1, 1]}
    assert pedidas == [(4, max(total) - o.SEMANA * 3), (1, max(total))]


@pytest.mark.parametrize(("ultima", "de_cuatro", "de_una"), [
    (date(2026, 6, 29), date(2026, 6, 8), date(2026, 6, 29)), (date(2026, 7, 6), date(2026, 6, 15), date(2026, 6, 29)), (date(2026, 12, 21), date(2026, 6, 29), date(2026, 6, 29))])
def test_los_meses_de_la_emergencia_no_estiran_la_vara(monkeypatch, ultima, de_cuatro, de_una):
    """La última semana que cuenta es la que termina el domingo 28 de junio de 2026."""
    pedidas = {}
    monkeypatch.setattr(o, "suele", lambda total, juntas, antes_de: pedidas.update({juntas: antes_de}))
    de = {c: {ultima - o.SEMANA * n: 1.0 for n in range(300)} for c in ("15", "1501")}
    o.arma("papa", de, {ultima - o.SEMANA * n: 1.0 for n in range(300)})
    assert pedidas == {4: de_cuatro, 1: de_una}
