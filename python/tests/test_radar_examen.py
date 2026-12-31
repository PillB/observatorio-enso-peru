"""El examen del radar: a quien sabe le da buena nota, a quien no sabe no, y con pocos días no deja decir ningún porcentaje."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy", reason="necesita requirements-tormentas.txt")
pytest.importorskip("cv2", reason="necesita requirements-tormentas.txt")

from enso.radar import pronostico as pr, rejilla as rj  # noqa: E402
from tests.radar_de_mentira import Mancha, lluvia, png  # noqa: E402
from tools import radar_archivo, radar_examen as ex, radar_plan as plan  # noqa: E402

HORA = datetime(2026, 12, 27, 20, 0, tzinfo=timezone.utc)
MINUTO = timedelta(minutes=1)


def serie(cada: list[int], mojadas: set[int] = frozenset(), clave: str = "LIM") -> ex.Serie:
    """Imágenes a esos minutos; en las mojadas llueve 10 mm/h en todas partes."""
    forma = (rj.REJILLAS[clave].filas, rj.REJILLAS[clave].columnas)
    return ex.Serie(clave, [HORA + m * MINUTO for m in cada], [np.full(forma, 10.0 if m in mojadas else 0.0, np.float32) for m in cada],
                    [m not in mojadas for m in cada])


@pytest.mark.parametrize("cada, mojadas, sale", [
    ([0, 5, 10, 15, 20, 25, 30], {15}, 10.0),  # una sola imagen mojada alcanza
    ([0, 5, 10, 15, 20, 25, 30], set(), 0.0),
    ([0, 30], set(), 0.0),  # dos secas a media hora: siguió seco
    ([0, 60], set(), 0.0),  # y a una hora: así quedan los días que se recuperan del SENAMHI
    ([0, 70], set(), None),
    ([0, 30], {30}, None),  # empezó a llover en algún momento del medio
    ([0, 5, 25, 30], {5, 25}, None),  # 20 minutos sin imagen, lloviendo
    ([0, 5, 10], {5}, None),  # todavía no hay imagen después
    ([10, 15, 20, 30], {15}, None),  # no hay ninguna antes
])
def test_lo_que_paso_en_un_rato_se_sabe_solo_si_hay_imagenes_para_saberlo(cada, mojadas, sale):
    vio = ex.paso(serie(cada, mojadas), HORA + 5 * MINUTO, HORA + 25 * MINUTO)
    assert (vio is None) if sale is None else float(vio.max()) == sale


@pytest.mark.parametrize("clave", list(rj.REJILLAS))
def test_se_examinan_solo_celdas_que_el_radar_ve_y_la_de_la_ciudad(clave):
    r, celdas = rj.REJILLAS[clave], ex.celdas_de(clave)
    ciudad = np.ravel_multi_index(r.celda(*r.ciudad[1:]), (r.filas, r.columnas))
    assert rj.alcanza(clave).ravel()[celdas].all() and ciudad in celdas


def test_una_emision_por_media_hora_y_ninguna_con_una_imagen_vieja():
    """A los 0 y 30 minutos hay una; a los 60, la última es de hace 13, lloviendo; a los 90, de hace 43; a los 120, de hace 11."""
    s = serie([0, 5, 28, 47, 109, 130], {47, 109})
    assert [round((s.horas[i] - HORA) / MINUTO) for i in ex.emisiones(s)] == [0, 28, 109]


def test_seco_vale_una_imagen_de_hace_media_hora_porque_se_guarda_una_cada_media():
    s = serie([5, 35, 65, 140], {140})
    assert [round((s.horas[i] - HORA) / MINUTO) for i in ex.emisiones(s, 30 * MINUTO)] == [5, 35, 65], "a los 30, 60 y 90; a los 120 la última es de hace 55"


@pytest.mark.parametrize("llovio_despues", [False, True])
def test_un_rato_seco_se_examina_igual_si_despues_llovio_o_no(llovio_despues):
    """Un día recuperado: una imagen por hora mientras está seco y, si llueve, todas las de esa media hora y la anterior. A la hora 1 no se sabía cuál iba a ser."""
    lluvia_ = range(120, 200, 5)
    s = serie([0, 60, *(range(90, 200, 5) if llovio_despues else (120, 180, 240))], set(lluvia_) if llovio_despues else set())
    a_la_hora_1 = dict(ex._de_una(s, 1, ex.celdas_de("LIM")))[("lluvia", 1)]
    assert a_la_hora_1.si.size > 100 and not a_la_hora_1.si.any()


def test_un_eco_chico_en_la_imagen_de_partida_no_se_da_por_acertado():
    """Seco es que casi no hay lluvia. Con una imagen por hora, nadie vio si ese eco siguió ahí a la media hora: decir que sí sería corregirse con la respuesta propia."""
    s, r, celdas = serie([0, 60, 120, 180]), rj.REJILLAS["LIM"], ex.celdas_de("LIM")
    f, c = r.celda(*r.ciudad[1:])
    s.lluvia[1][f - 2:f + 3, c - 2:c + 3] = 3
    cerca = celdas[pr.cerca(s.lluvia[1], r.cerca, r.km).ravel()[celdas] > 0]
    assert cerca.size > 3 and ("lluvia", 1) not in {k for k, x in ex._de_una(s, 1, cerca) if x.si.size}
    lejos = dict(ex._de_una(s, 1, celdas))[("lluvia", 1)]
    assert lejos.si.size > 100 and not lejos.si.any()


def test_lo_que_no_se_vio_no_se_da_por_seco():
    """Una imagen sola con lluvia, una seca después de la lluvia, una seca después de una hora y media sin nada, y una seca entre secas."""
    s = serie([0, 50, 140, 200], {0})
    assert [len(ex._cuadros(s, i)) for i in range(4)] == [1, 1, 1, 2]


def test_un_radar_sin_ensayo_con_satelite_lo_dice(tmp_path):
    assert ex._partida(ex.PESOS, "ICA", "lluvia") == {} and set(ex._partida(ex.PESOS, "PIU", "lluvia")) == {"1", "2", "3", "4"}


def casos_de(dias: int, sabe: bool, movida_sabe: bool = True, por_dia: int = 40) -> ex.Casos:
    """Llueve o no, y los rasgos lo dicen (``sabe``) o son ruido. La mitad de las celdas, junto a la ciudad."""
    azar = np.random.default_rng(7)
    dia = np.repeat(np.arange(date(2026, 9, 1).toordinal(), date(2026, 9, 1).toordinal() + dias), por_dia)
    si = azar.random(dia.size) < 0.3
    ruido, senal = azar.normal(size=(2, dia.size, 4))
    senal[:, :3] += np.where(si, 0.7, -0.7)[:, None]
    return ex.Casos(dia, np.arange(dia.size) % 2 == 0, (senal if sabe and movida_sabe else ruido).astype(np.float32), (senal if sabe and not movida_sabe else ruido[:, ::-1]).astype(np.float32), si)


def test_quien_sabe_gana_y_puede_hablar_y_quien_no_sabe_no():
    sabe, no = ex.puntua(casos_de(40, True), None), ex.puntua(casos_de(40, False), None)
    assert sabe["sobreQuieta"][1][0] > 20 and sabe["sobreFrecuencia"][1][0] > 20 and abs(sabe["dijoPct"] - sabe["acertadasPct"]) < 6
    assert no["sobreFrecuencia"][1][0] < 0
    assert ex.habla({1: sabe, 2: sabe, 3: no, 4: sabe}) == 2 and ex.habla({1: no, 2: sabe}) == 0 and ex.habla({}) == 0


def test_si_la_lluvia_no_se_mueve_la_mezcla_se_da_cuenta():
    v = ex.puntua(casos_de(100, True, movida_sabe=False), None)
    assert v["soloMover"][0] < -50 and v["sobreQuieta"][1][0] > -ex.PEOR and ex.habla({1: v}) == 1


def test_la_marca_de_50_contada_a_mano():
    """Cinco casos: marca dos (50 % y 80 %), llovió en uno de ellos y en uno que decía 49 %."""
    r = ex._marcas(np.array([0.05, 0.2, 0.49, 0.5, 0.8]), np.array([False, False, True, False, True]))
    assert (r["marcasDe50"], r["vistasPct"], r["dijoPct"], r["acertadasPct"]) == (2, 50, 65, 50)
    assert r["tabla"] == [[5, 0, 1], [20, 0, 1], [49, 100, 1], [50, 0, 1], [80, 100, 1]]


@pytest.mark.parametrize("dias, habla", [(7, 0), (8, 1)])
def test_con_menos_de_8_dias_de_lluvia_no_hay_porcentaje(dias, habla):
    v = ex.puntua(casos_de(dias, True), None)
    assert v["diasConLluvia"] == dias
    bien = {"sobreQuieta": [9, [5, 12]], "sobreFrecuencia": [50, [40, 60]], "dijoPct": 80, "acertadasPct": 80}
    assert ex.habla({1: {**v, **bien, "ciudad": {**v["ciudad"], **bien}}}) == habla


@pytest.mark.parametrize("cambio", [{"sobreFrecuencia": [5, [-0.1, 9]]}, {"sobreQuieta": [0, [-1.1, 2]]}, {"dijoPct": 80, "acertadasPct": 69}, {"dijoPct": 60, "acertadasPct": 71}])
def test_cada_condicion_alcanza_para_callar(cambio):
    bien = {"diasConLluvia": 8, "sobreFrecuencia": [50, [40, 60]], "sobreQuieta": [0, [-0.9, 2]], "dijoPct": 70, "acertadasPct": 79}
    assert ex.habla({1: {**bien, "ciudad": bien}}) == 1
    assert ex.habla({1: {**bien, **cambio, "ciudad": bien}}) == 0 and ex.habla({1: {**bien, "ciudad": {**bien, **cambio}}}) == 0


def test_si_acierta_en_los_cerros_y_no_en_la_ciudad_no_da_un_porcentaje():
    """Una celda de cada diez es de la ciudad, y ahí la lluvia que parece venir se deshace dos de cada tres veces. En el promedio no se nota."""
    c, azar = casos_de(40, True, por_dia=200), np.random.default_rng(3)
    ciudad = np.arange(c.si.size) % 10 == 0
    v = ex.puntua(c._replace(ciudad=ciudad, si=c.si & ~(ciudad & (azar.random(c.si.size) < 0.67))), None)
    assert ex._cumple(v) and v["ciudad"]["acertadasPct"] < v["ciudad"]["dijoPct"] - ex.CUMPLE and ex.habla({1: v}) == 0


def test_la_nota_se_pone_en_dias_que_no_se_usaron_para_ajustar():
    """Un rasgo que solo dice qué día es acierta en los días que ya vio y en ninguno más."""
    c = casos_de(40, False)
    por_dia = np.random.default_rng(1).normal(size=c.dia.max() - c.dia.min() + 1)
    si = por_dia[c.dia - c.dia.min()] > 0.5
    x = np.column_stack([np.eye(40, dtype=np.float32)[c.dia - c.dia.min()]])
    p = ex.sin_verlo(c._replace(si=si), x, None)
    assert np.mean((p - si) ** 2) > 0.9 * np.mean((si.mean() - si) ** 2)
    dentro = pr.probabilidad(x, list(ex.ajusta(c.dia, x, si)))
    assert np.mean((dentro - si) ** 2) < 0.2 * np.mean((si.mean() - si) ** 2)


def test_las_llegadas_se_cuentan_a_mano():
    #        día, dijo, llegó
    t = np.array([[1, 30, 40], [1, 60, -1], [1, 90, 60], [2, -1, 50], [2, -1, -1], [2, 40, 10], [3, 10, 45], [3, 10, -1], [3, 60, 90]])
    assert ex.cuenta_llegadas(t, 15) == {"lugaresYHoras": 8, "dias": 3, "diasConLlegadas": 3, "dijo": 6, "dijoYLlego": 4, "llegaron": 5, "minutosDeError": [30, 32], "enElRato": 2}
    assert ex.cuenta_llegadas(t, 41)["dijoYLlego"] == 3, "la que llegó a los 40 minutos, con más demora ya no se podía avisar"


def test_lo_que_se_anuncio_y_nunca_llego_cuenta_aunque_ahi_no_haya_llovido_nunca():
    """La lluvia va hacia Lima y se deshace antes: en la ciudad no marcó ni una vez, y son los avisos que fallaron."""
    horas = list(range(-40, 181, 5))
    viva = [lluvia("LIM", [Mancha(25, 0, -20, 0, 12, 3)], m) * (m <= 0) for m in horas]
    s = ex.Serie("LIM", [HORA + m * MINUTO for m in horas], viva, [m > 0 for m in horas])
    t = ex.llegadas(s, 1.0)
    assert t["dijo"] > t["dijoYLlego"] + 5, t


def test_el_ensayo_no_usa_los_dias_del_examen_ni_toma_por_seco_lo_que_falta(tmp_path, monkeypatch):
    from enso.tormentas import malla

    vistos = []
    monkeypatch.setattr(ex, "_casos_del_satelite", lambda x: vistos.append(x[0].stem) or {})
    monkeypatch.setattr(ex, "ProcessPoolExecutor", ThreadPoolExecutor)
    imagenes = np.full((193, malla.FILAS, malla.COLUMNAS), -1, np.int16)
    imagenes[5:40] = 0
    for dia in ("2026-10-31", "2026-11-01"):
        np.savez_compressed(tmp_path / f"{dia}.npz", imagenes=imagenes)
    ex.previo(tmp_path, tmp_path / "sale.json", ["LIM"], 1)
    assert vistos == ["2026-10-31"]
    s = ex._del_satelite((tmp_path / "2026-10-31.npz", "LIM"))
    assert len(s.horas) == len(s.lluvia) == 35 and (s.horas[1] - s.horas[0]) == 10 * MINUTO


def test_comprueba_con_las_imagenes_lo_que_el_relieve_da_por_tapado():
    marca = np.where(rj.tapado("LIM"), 0.02, 0.5)
    assert [(x["tapadoPct"], x["librePct"]) for x in ex.detras_del_cerro("LIM", marca)] == [(0.0, 100.0)] * 3


def _guarda_lluvia(tmp_path) -> list[datetime]:
    """Casi cuatro horas de lluvia despareja que cruza Lima de este a oeste, guardada como la guarda el programa de la Mac."""
    archivo, radar = radar_archivo.Archivo(tmp_path), plan.RADARES["LIM"]
    manchas = [Mancha(24 + 6 * np.cos(a), 6 * np.sin(a), -15, 0, mm, 2.5) for a, mm in zip(range(6), (12, 5, 9, 15, 6, 10))]
    horas = [HORA - timedelta(hours=1) + 5 * k * MINUTO for k in range(44)]
    for h in horas:
        archivo.pone("LIM", h, png("LIM", lluvia("LIM", manchas, (h - HORA) / MINUTO)), h, radar.escala, radar.ancho_mapa)
    archivo.cierra()
    return horas


def test_de_las_imagenes_guardadas_a_la_nota(tmp_path):
    horas = _guarda_lluvia(tmp_path)
    serie_, malas = ex.lee(tmp_path, "LIM", [HORA.date(), HORA.date() + timedelta(days=1)], 1)
    assert malas == 0 and serie_.horas == horas
    nota = ex.juzga(serie_)
    assert nota["parteDelSatelite"] is True
    assert json.loads(json.dumps(nota))["imagenes"] == 44
    assert nota["lluvia"]["hablaHasta"] == 0 and nota["lluvia"]["ventanas"][1]["diasConLluvia"] == 1
    ll = nota["lluvia"]["llegadas"]
    assert ll["llegaron"] > 0 and ll["dijoYLlego"] >= 0.6 * ll["dijo"] and ll["dijoYLlego"] >= 0.5 * ll["llegaron"], ll
