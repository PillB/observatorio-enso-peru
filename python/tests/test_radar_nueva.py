"""La lluvia nueva: que cada forma de avisar se cuente con lo que se sabía a esa hora, y que un aviso acierte solo si después llovió."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

import pytest

np = pytest.importorskip("numpy", reason="necesita requirements-tormentas.txt")
pytest.importorskip("cv2", reason="necesita requirements-tormentas.txt")

from tests.radar_de_mentira import Mancha, dibujos, lluvia, png  # noqa: E402
from tools import radar_archivo, radar_examen as ex, radar_nueva as rn, radar_plan as plan, tormentas_ajuste as ajuste  # noqa: E402

HORA = datetime(2026, 12, 29, 18, 0, tzinfo=timezone.utc)
MINUTO = timedelta(minutes=1)
LUGARES = list(ex.capitales_del_radar("PIU"))
#: Nace a los 50 minutos, quieta, sobre la costa de Piura.
NACE = [Mancha(10, 0, 0, 0, 20, 6)]


@lru_cache(maxsize=None)
def serie(hasta: int = 360) -> ex.Serie:
    campos = [lluvia("PIU", NACE, m) * (m >= 50) for m in range(-120, hasta, 10)]
    return ex.Serie("PIU", [HORA + m * MINUTO for m in range(-120, hasta, 10)], campos, [float(np.nanmax(c)) < 0.1 for c in campos])


@lru_cache(maxsize=None)
def moja() -> np.ndarray:
    """En cuáles lugares llueve cuando nace."""
    s = serie()
    todo = ex._primera(s, s.horas.index(HORA), 1.0)
    assert todo is not None
    return np.array([todo[c] >= 0 for c in ex.capitales_del_radar("PIU").values()])


def satelite(dice, minutos=range(-180, 360, 30)) -> rn.Satelite:
    """``dice(minuto)``: el porcentaje de cada lugar en el pronóstico hecho con la imagen de ese minuto."""
    return rn.Satelite("PIU", [HORA + m * MINUTO for m in minutos], LUGARES, np.stack([np.full(len(LUGARES), 1) * dice(m) for m in minutos]).astype(np.uint8))


def test_la_lluvia_que_todavia_no_existe_la_avisa_el_satelite_y_no_moverla():
    donde = moja()
    r = rn.cuenta(rn.filas(serie(), satelite(lambda m: np.where(donde, 80, 5)), 1.0))
    movida, avisa = r["avisos"]["movida"], r["avisos"]["satelite30"]
    assert donde.sum() > 5 and r["llegaron"] >= donde.sum() and movida["dijo"] == 0
    assert avisa["dijoYLlego"] == r["llegaron"] and r["cuandoDecia"]["0"][1] == 0
    assert avisa["dijo"] > avisa["dijoYLlego"], "lo que avisó más de dos horas antes, y no pasó en esas dos horas, es un error"


def test_un_satelite_que_dice_que_si_en_todas_partes_no_acierta_mas_seguido():
    r = rn.cuenta(rn.filas(serie(), satelite(lambda m: 90), 1.0))
    assert r["avisos"]["satelite30"]["dijo"] == r["lugaresYHoras"] > 3 * r["llegaron"] > 0


@pytest.mark.parametrize("minuto, toca", [(60, 30), (69, 30), (70, 60), (89, 60), (100, 90), (150, 90), (151, None)])
def test_solo_se_usa_el_pronostico_que_ya_habia_salido(minuto, toca):
    """El de una imagen sale 10 minutos después que el del radar de la misma hora."""
    x = satelite(lambda m: m + 60, range(0, 91, 30))
    p = rn._el_que_habia(x, HORA + minuto * MINUTO)
    assert (p is None) if toca is None else (p == toca + 60).all()


def test_ni_lo_que_llega_enseguida_ni_los_lugares_sin_dato_entran():
    s, donde = serie(), moja()
    todas = rn.filas(s, satelite(lambda m: 50), 1.0)
    assert set(todas.llego[todas.llego >= 0]) == {50, 80, 110}, "a los 20 minutos de la emisión de las 18:30 ninguno la podía avisar"
    sin = rn.filas(s, satelite(lambda m: np.where(donde, rn.SIN_DATO, 50)), 1.0)
    assert (sin.llego < 0).all() and 0 < sin.dia.size < todas.dia.size


def test_la_cuenta_hecha_a_mano():
    f = rn.Filas(dia=np.array([5, 5, 5, 6, 6]), llego=np.array([40, -1, 100, 60, -1]), movida=np.array([1, 1, 0, 0, 0]), satelite=np.array([35, 5, 29, 100, 45]),
                 radar=np.zeros((5, 4)))
    r = rn.cuenta(f)
    assert (r["lugaresYHoras"], r["llegaron"], r["llegaronPorDia"], r["dias"]) == (5, 3, [2, 1], ["0001-01-05", "0001-01-06"])
    assert r["avisos"]["movida"] == {"dijo": 2, "dijoYLlego": 1, "minutosAntes": 40, "porDia": [[2, 1], [0, 0]]}
    assert r["avisos"]["satelite30"] == {"dijo": 3, "dijoYLlego": 2, "minutosAntes": 50, "porDia": [[1, 1], [2, 1]]}
    assert r["avisos"]["cualquiera"]["porDia"] == [[2, 1], [2, 1]]
    assert r["cuandoDecia"] == {"0": [1, 0], "20": [1, 1], "30": [1, 1], "40": [1, 0], "90": [1, 1]}


def _inventadas(dias: int, manda: str) -> rn.Filas:
    """800 casos por día. La lluvia llega según lo que diga ``manda``; lo otro es azar."""
    azar, n = np.random.default_rng(7), 800 * dias
    radar, satelite = azar.normal(size=(n, 4)).astype(np.float32), azar.integers(1, 97, n)
    contra = (100 - satelite) / satelite
    p = {"radar": 1 / (1 + np.exp(1.5 - 2 * radar[:, 0])), "satelite": satelite / 300, "satelite que exagera": 1 / (1 + 4.5 * contra)}[manda]
    return rn.Filas(np.repeat(740000 + 3 * np.arange(dias), 800), np.where(azar.random(n) < p, 60, -1), np.zeros(n, int), satelite, radar)


@pytest.mark.parametrize("manda, otro", [("radar", "satelite"), ("satelite", "radar")])
def test_el_porcentaje_con_los_dos_aprende_de_cual_fiarse(manda, otro):
    r = rn.porcentaje(_inventadas(8, manda))
    sobre = {"radar": r["sobreRadar"], "satelite": r["sobreSatelite"]}
    assert r["sobrePromedio"][1][0] > 0 and sobre[otro][1][0] > 0, "le gana al que no sabe, con todo el intervalo"
    assert abs(sobre[manda][0]) < 1, "y sumarle el que no sabe no mejora ni estropea al que sabe"


@pytest.mark.parametrize("manda, tramos", [("satelite", 2), ("satelite que exagera", 5)])
def test_un_satelite_que_exagera_queda_corregido_en_todos_los_tramos(manda, tramos):
    """El primero dice 90 % y pasa el 30 %; el segundo dice 80 % y pasa el 47 %. Con los pesos de otros días, lo que dice y lo que pasa se parecen."""
    tabla = rn.porcentaje(_inventadas(8, manda))["satelite"]["tabla"]
    assert len(tabla) >= tramos and all(abs(dijo - paso) <= 5 for dijo, paso, _ in tabla), tabla


def test_solo_cuentan_los_dias_en_que_llego_lluvia():
    """La regla escrita pide ocho días con lluvia: uno seco no puede completar la cuenta."""
    f = _inventadas(8, "radar")
    seco = np.where(f.dia == f.dia[-1], -1, f.llego)
    assert rn.porcentaje(f)["diasConLlegadas"] == 8 and rn.porcentaje(f._replace(llego=seco))["diasConLlegadas"] == 7


def test_con_un_solo_grupo_de_dias_no_hay_porcentaje():
    f = _inventadas(8, "radar")
    assert "falta" in rn.porcentaje(f._replace(dia=np.full(f.dia.size, 740000)))
    assert "falta" in rn.porcentaje(f._replace(llego=np.full(f.dia.size, -1)))


def _guarda_lluvia_que_nace(tmp_path):
    """Tres días de imágenes secas y una lluvia que nace en el minuto 50."""
    archivo, radar = radar_archivo.Archivo(tmp_path / "radar"), plan.RADARES["PIU"]
    seca, mojada = (png("PIU", lluvia("PIU", manchas, 0)) for manchas in ([], NACE))
    for m in [*range(-66 * 60, -60, 120), *range(-60, 240, 10)]:
        archivo.pone("PIU", HORA + m * MINUTO, mojada if m >= 50 else seca, HORA + (m + 9) * MINUTO, radar.escala, radar.ancho_mapa)
    archivo.cierra()


def test_de_las_imagenes_guardadas_a_la_cuenta(tmp_path, capsys):
    _guarda_lluvia_que_nace(tmp_path)
    donde = moja()
    rn.guarda(satelite(lambda m: np.where(donde, 80, 5), range(-60, 180, 30)), tmp_path / "p.npz")
    assert rn.main(["cuenta", "--archivo", str(tmp_path / "radar"), "--satelite", str(tmp_path / "p.npz"), "--procesos", "1"]) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["ilegibles"] == 0 and r["lluvia"]["llegaron"] > 0 and r["lluvia"]["avisos"]["movida"]["dijoYLlego"] == 0
    assert r["lluvia"]["avisos"]["satelite30"]["dijoYLlego"] == r["lluvia"]["llegaron"] and r["lluvia"]["dias"] == ["2026-12-29"]
    assert [*r["lluvia"]["porcentaje"], *r["fuerte"]["porcentaje"]] == ["falta", "falta"], "con un solo día lo dice, no lo calla"


def test_una_lluvia_de_un_dia_entero_no_pasa_por_cerro_ese_dia_y_un_cerro_si():
    """Dos días de 15 a 15 UTC. En el primero llueve sin parar en un sitio: es la mitad de las horas, y mirando todo junto sería un cerro."""
    horas = range(-3, 45)
    junto, aparte = (ex.arma("PIU", dibujos(range(-3, 21), horas, HORA), como) for como in (ex.de_todas, ex.de_los_otros_dias))
    assert np.nanmax(junto.lluvia[10]) == 0 and np.nanmax(aparte.lluvia[10]) > 1
    cerro = ex.arma("PIU", dibujos(horas, horas, HORA), ex.de_los_otros_dias)
    assert max(float(np.nanmax(x)) for x in cerro.lluvia) == 0


def test_con_un_solo_dia_no_se_sabe_que_es_cerro_y_lo_dice():
    with pytest.raises(SystemExit, match="sin contar el 2026-12-29 hay imágenes de 0 horas"):
        ex.arma("PIU", dibujos(range(0), range(0, 20), HORA), ex.de_los_otros_dias)


def test_la_cuenta_con_imagenes_de_un_solo_dia_se_niega(tmp_path):
    archivo, radar, seca = radar_archivo.Archivo(tmp_path / "radar"), plan.RADARES["PIU"], png("PIU", lluvia("PIU", [], 0))
    for h in (0, 1):
        archivo.pone("PIU", HORA + timedelta(hours=h), seca, HORA + timedelta(hours=h, minutes=9), radar.escala, radar.ancho_mapa)
    archivo.cierra()
    rn.guarda(satelite(lambda m: 40, range(0, 60, 30)), tmp_path / "p.npz")
    with pytest.raises(SystemExit, match="sin contar el 2026-12-29"):
        rn.main(["cuenta", "--archivo", str(tmp_path / "radar"), "--satelite", str(tmp_path / "p.npz"), "--procesos", "1"])


def test_un_pronostico_hecho_con_otra_lista_de_lugares_no_se_usa(tmp_path):
    x = satelite(lambda m: 40)
    rn.guarda(x, tmp_path / "bien.npz")
    leido = rn.abre(tmp_path / "bien.npz")
    assert leido[:3] == x[:3] and (leido.p == x.p).all()
    rn.guarda(x._replace(lugares=x.lugares[::-1]), tmp_path / "otra.npz")
    with pytest.raises(SystemExit, match="otra lista de lugares"):
        rn.abre(tmp_path / "otra.npz")


@pytest.fixture
def un_dia(tmp_path, monkeypatch):
    """Un día de satélite con una tormenta quieta en Piura, sin modelos del tiempo, y un pronóstico cada cinco horas. ``despues``: por cuánto se multiplica la lluvia
    desde las 12:00 UTC."""
    f, c = ajuste.malla.celda(-5.194, -80.633)  # la Plaza de Armas de Piura
    y, x = np.mgrid[0:ajuste.malla.FILAS, 0:ajuste.malla.COLUMNAS]
    tormenta = (30 * np.exp(-((y - f) ** 2 + (x - c) ** 2) / 18)).astype(np.float32)
    monkeypatch.setattr(ajuste.ambiente, "FUENTES", {})
    monkeypatch.setattr(rn, "CADA", 30)

    def _un_dia(despues: float) -> dict[datetime, np.ndarray]:
        todo = np.stack([tormenta] * ajuste.IMAGENES)
        todo[[h.hour >= 12 for h in ajuste.horas_del_dia(date(2026, 12, 29))]] *= despues
        monkeypatch.setattr(ajuste, "abrir_dia", lambda _: (todo, {}))
        return dict(rn._de_un_dia((tmp_path / "2026-12-29.npz", "PIU")))
    return _un_dia


def test_el_pronostico_por_satelite_sale_en_su_lugar_y_sin_mirar_lo_que_vino_despues(un_dia):
    sigue, para = un_dia(1), un_dia(0)
    antes = datetime(2026, 12, 29, 10, tzinfo=timezone.utc)
    assert [h.hour for h in sigue] == [0, 5, 10, 15, 20] and LUGARES[int(np.argmax(sigue[antes]))] == "200101" and sigue[antes].max() > 50
    assert (sigue[antes] == para[antes]).all() and para[antes + timedelta(hours=5)].max() < 10


def test_un_dia_que_el_modelo_ya_vio_no_se_usa(tmp_path):
    with pytest.raises(SystemExit, match="acertaría de más"):
        rn._de_un_dia((tmp_path / "2026-12-23.npz", "PIU"))
