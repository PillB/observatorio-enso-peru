"""El precio en el puesto con el mayorista: que lo use cuando sirve, que no invente cuando no, y que no mire adelante. Datos sintéticos."""

from __future__ import annotations

import csv
import gzip
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from test_cadenas_pronostico_sello import _escribe  # noqa: E402

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_consumo as k  # noqa: E402
from enso.cadenas import pronostico_cuestiones as cuestiones  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Tabla, Uso, semana_de  # noqa: E402

INICIO, UN_DIA, LUNES = date(2018, 12, 31), timedelta(days=1), date(2022, 6, 6)
CINCO = list(k.PAREJAS)


def _precios(cierra: float, dias: int, semilla: int = 3) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Un mayorista que camina al azar y un puesto que cada semana cierra esa parte de la distancia a «mayorista más S/ 1,50». Con cero, no le hace caso."""
    azar, salen = np.random.default_rng(semilla), {}
    for a in CINCO:
        mayor = 1.5 * np.exp(np.cumsum(azar.normal(0, 0.03, dias)))
        puesto, x = np.empty(dias), mayor[0] + 1.5
        for d in range(dias):
            x = max(x + (1 - (1 - cierra) ** (1 / 7)) * (mayor[d] + 1.5 - x) + azar.normal(0, 0.01 if cierra else 0.05), 0.5)
            puesto[d] = x
        salen[a] = mayor, puesto
    return salen


def _filas(precios, mayor_por: float = 1.0, puesto_por: float = 1.0) -> list[tuple]:
    """El mayorista, de lunes a sábado; el puesto, lunes, miércoles y viernes. Se publican al día siguiente, y lo del viernes y el sábado del mayorista, el lunes."""
    salen = []
    for a, (mayor, puesto) in precios.items():
        for n, (m, c) in enumerate(zip(mayor, puesto)):
            dia = INICIO + n * UN_DIA
            if dia.weekday() < 6:
                salen.append((f"{k.MAYOR}.{a}", k.AQUI, dia, mayor_por * m, dia + UN_DIA * {4: 3, 5: 2}.get(dia.weekday(), 1)))
            if dia.weekday() in (0, 2, 4):
                salen.append((f"{k.CONSUMO}.{a}", k.AQUI, dia, puesto_por * c, dia + UN_DIA))
    return salen


@pytest.fixture(scope="module")
def sigue():
    return _precios(0.5, (date(2024, 1, 21) - INICIO).days + 1)


def _gana(t: Tabla) -> float:
    """Cuánta pérdida menos tiene la brecha con mayorista que sin él, en un lunes de cada cuatro."""
    c = banco.repite(t, {"con": k.brecha(), "sin": k.brecha(False)}, banco.origenes(banco.DESDE)[::4], k.pregunta())
    con, sin = np.nanmean(banco.pon_notas(c, t).perdida, axis=(1, 2, 3))
    return 1 - con / sin


def test_si_el_puesto_sigue_al_mayorista_saberlo_ayuda_y_si_no_lo_sigue_no(sigue):
    assert _gana(Tabla(_filas(sigue))) > 0.05
    assert abs(_gana(Tabla(_filas(_precios(0.0, len(sigue["papa"][0])))))) < 0.03


def test_un_salto_del_mayorista_que_no_llego_al_puesto_sube_el_pronostico_poco_a_poco(sigue):
    """El mayorista del limón sube S/ 2 el jueves anterior y el puesto todavía no. Cierra la mitad cada semana: sube cada semana, y nunca más de esos S/ 2."""
    jueves = (LUNES - 4 * UN_DIA - INICIO).days
    salta = {a: (m.copy(), c) for a, (m, c) in sigue.items()}
    salta["limon"][0][jueves:] += 2
    antes, despues = (k.brecha()(Tabla(_filas(p)).vista(LUNES), k.pregunta())[..., 9] for p in (sigue, salta))
    sube = despues[CINCO.index("limon")] - antes[CINCO.index("limon")]
    assert 0.3 < sube[0] < sube[1] < sube[2] < sube[3] < 2.1
    assert np.allclose(np.delete(despues, CINCO.index("limon"), 0), np.delete(antes, CINCO.index("limon"), 0), rtol=0.01)


@pytest.mark.parametrize("modelo", [k.brecha(), k.brecha(False)], ids=["con", "sin"])
def test_cambiar_lo_publicado_desde_ese_lunes_no_mueve_el_pronostico(sigue, modelo):
    filas = _filas(sigue)
    otras = [(*f[:3], 9 * f[3], f[4]) if f[4] >= LUNES else f for f in filas]
    assert np.array_equal(modelo(Tabla(filas).vista(LUNES), k.pregunta()), modelo(Tabla(otras).vista(LUNES), k.pregunta()))
    vispera = [(*f[:3], 9 * f[3], f[4]) if f[4] == LUNES - 2 * UN_DIA else f for f in filas]
    assert not np.array_equal(modelo(Tabla(filas).vista(LUNES), k.pregunta()), modelo(Tabla(vispera).vista(LUNES), k.pregunta()))


def test_con_otra_moneda_sale_lo_mismo_en_esa_moneda(sigue):
    """Los dos precios por tres dan el pronóstico por tres. Uno solo por tres es otro margen, no otra moneda."""
    q, q3 = (k.brecha()(Tabla(_filas(sigue, x, x)).vista(LUNES), k.pregunta()) for x in (1.0, 3.0))
    assert np.allclose(q3, 3 * q, rtol=1e-6)


def test_medianas_no_se_deja_llevar_por_una_semana_desbocada():
    azar = np.random.default_rng(1)
    x = azar.normal(size=(300, 2))
    y = x @ [0.5, -0.2] + azar.normal(0, 0.01, 300)
    y[:10] += 50
    assert k.medianas(x, y) == pytest.approx([0.5, -0.2], abs=0.01)


def test_sin_los_dos_precios_de_la_ultima_semana_se_calla_y_dice_de_quien(sigue):
    filas = [f for f in _filas(sigue) if not (f[0] == f"{k.MAYOR}.tomate" and LUNES - 7 * UN_DIA <= f[2] < LUNES)]
    with pytest.raises(DatosNoSirven, match="no tiene los dos precios de precio-consumidor.tomate"):
        k.brecha()(Tabla(filas).vista(LUNES), k.pregunta())
    assert np.isfinite(k.brecha(False)(Tabla(filas).vista(LUNES), k.pregunta())).all()


def _archivo(ruta, filas) -> None:
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])


def test_cada_puesto_se_junta_con_el_mayorista_de_su_variedad_y_solo_el_de_lima(tmp_path):
    def filas(grupo, lado, lugar, suma=0.0):
        return [(f"{grupo}.{par[lado]}", lugar, date(2022, 1, 3), 1 + n + suma, date(2022, 1, 4)) for n, par in enumerate(k.PARES.values())]
    _archivo(tmp_path / "siea-precio-ciudad.csv.gz", [*filas("precio-consumidor", 0, "15"), *filas("precio-consumidor", 0, "04", 50), *filas("precio-mayor", 1, "15", 70)])
    _archivo(tmp_path / "siea-precio-lima.csv.gz", [*filas("precio-mayor", 1, "lima-mayor", 0.5), ("precio-mayor.papa", "lima-mayor", date(2022, 1, 3), 99.0, date(2022, 1, 4))])
    t = k.tabla(tmp_path, Uso.ELEGIR)
    dice = {t.claves[c][0]: v for c, v in zip(t.clave, t.valor)}
    assert dice == {**{f"precio-consumidor.{a}": 1 + n for n, a in enumerate(k.PARES)}, **{f"precio-mayor.{a}": 1.5 + n for n, a in enumerate(k.PARES)}}
    _archivo(tmp_path / "siea-precio-lima.csv.gz", [f for f in filas("precio-mayor", 1, "lima-mayor") if "roja" not in f[0]])
    with pytest.raises(DatosNoSirven, match="siea-precio-lima.csv.gz no trae precio-mayor.cebolla.cebolla-cabeza-roja de «lima-mayor»"):
        k.tabla(tmp_path, Uso.ELEGIR)


def _de_cada_uno(t: Tabla) -> dict[str, float]:
    return {t.claves[c][0]: v for c, v in zip(t.clave, t.valor)}


def _numerados(carpeta) -> None:
    """Un solo día: en el puesto todo cuesta 5, y cada mayorista cuesta su número de orden."""
    dia, publicado = date(2022, 1, 3), date(2022, 1, 4)
    _archivo(carpeta / "siea-precio-ciudad.csv.gz", [(f"precio-consumidor.{par[0]}", "15", dia, 5.0, publicado) for par in k.PARES.values()])
    _archivo(carpeta / "siea-precio-lima.csv.gz", [(f"precio-mayor.{par[1]}", "lima-mayor", dia, 1.0 + n, publicado) for n, par in enumerate(k.PARES.values())])


def test_girado_cada_alimento_lleva_el_mayorista_de_otro_y_el_puesto_no_cambia(tmp_path):
    _numerados(tmp_path)
    salen = [_de_cada_uno(k.tabla(tmp_path, Uso.ELEGIR, gira)) for gira in range(5)]
    lleva = np.array([[dice[f"precio-mayor.{a}"] for a in CINCO] for dice in salen])
    assert lleva[0].tolist() == [1, 2, 3, 4, 5]
    assert np.sort(lleva, 0).tolist() == [[n] * 5 for n in range(1, 6)], "en cinco giros, cada alimento lleva los cinco, uno por vez"
    assert {(dice["precio-mayor.ajo"], dice["precio-consumidor.papa"]) for dice in salen} == {(1 + list(k.PARES).index("ajo"), 5)}


def test_una_semana_con_una_sola_visita_no_lleva_nota_pero_los_modelos_la_ven(sigue):
    filas = [f for f in _filas(sigue) if not (f[0].endswith(".papa") and LUNES < f[2] < LUNES + 7 * UN_DIA)]
    t, papa = k.TablaDelPuesto(filas), (f"{k.CONSUMO}.papa", k.AQUI)
    semana = semana_de(LUNES) - t.primera
    assert np.isnan(t.verdad().de(*papa)[semana]) and np.isfinite(np.delete(t.verdad().de(*papa), semana)).all()
    assert np.isfinite(t.vista(LUNES + 7 * UN_DIA).de(*papa)[semana])
    assert np.isfinite(t.verdad().dias(f"{k.MAYOR}.papa", k.AQUI)[semana]).sum() == 1, "la regla de las visitas es solo del puesto"


@pytest.mark.parametrize("nombre", ["brecha", "lineal", "var", "arboles"])
def test_sin_mayorista_es_sin_mayorista_ni_una_cifra_cambia_si_ahi_hay_ruido(sigue, nombre):
    if nombre == "arboles":
        pytest.importorskip("lightgbm")
    azar, filas = np.random.default_rng(5), _filas(sigue)
    ruido = [(*f[:3], float(azar.uniform(0.5, 50)), f[4]) if f[0].startswith(k.MAYOR) else f for f in filas]
    lunes = LUNES + 364 * UN_DIA  # la recta pide más filas que las que hay antes
    con, sin = ([k.modelos()[nombre + cual](Tabla(x).vista(lunes), k.pregunta()) for x in (filas, ruido)] for cual in ("", k.SIN))
    assert np.array_equal(*sin) and not np.array_equal(*con)


def test_cada_modelo_va_con_y_sin_mayorista_y_se_compara_consigo_mismo(sigue):
    nombres = list(k.modelos())
    assert [n for n in nombres if n.endswith(k.SIN)] == [n + k.SIN for n in nombres if not n.endswith(k.SIN)]
    t = Tabla(_filas(sigue))
    c = banco.repite(t, {n + banco.CORRIGE: m for n, m in k.modelos().items() if n.startswith("brecha")}, banco.origenes(banco.DESDE)[::4], k.pregunta())
    assert list(v := k.conexion(c, banco.pon_notas(c, t))) == ["brecha"] and v["brecha"].valor > 0.05


def test_el_margen_de_siempre_es_el_de_las_semanas_anteriores_sin_la_de_ahora():
    sale = k._usual(np.arange(40.0))
    assert np.isnan(sale[:13]).all() and sale[13] == 6 and sale[30] == np.arange(4, 30).mean()


def test_la_brecha_es_cero_cuando_el_puesto_cobra_su_margen_de_siempre_sea_cual_sea():
    """Dos puestos quietos, uno gana S/ 1 y el otro S/ 4: ninguno tiene nada por cerrar. Si el mayorista sube S/ 1 el último día, los dos tienen S/ 1."""
    dias = (LUNES - INICIO).days
    quieto = {a: (np.full(dias, 2.0), np.full(dias, 2 + g)) for a, g in (("papa", 1.0), ("limon", 4.0))}
    sube = {a: (np.r_[m[:-4], m[-4:] + 1], c) for a, (m, c) in quieto.items()}
    brechas = [[k.lado(Tabla(_filas(p)).vista(LUNES), f"{k.CONSUMO}.{a}", k.AQUI, True).x[-1, 2] * p[a][1][-1] for a in p] for p in (quieto, sube)]
    assert np.allclose(brechas, [[0, 0], [1, 1]], atol=1e-9)


def _como_vienen(carpeta, precios) -> None:
    """Los dos archivos con sus nombres de verdad. Los alimentos que solo enseñan llevan una fila."""
    otros = [(f"{g}.{a}", k.AQUI, INICIO, 1.0, INICIO) for g in k.ARCHIVOS for a in k.ENSENAN]
    for lado, (grupo, lugar) in enumerate(((k.CONSUMO, "15"), (k.MAYOR, "lima-mayor"))):
        suyas = (f for f in [*_filas(precios), *otros] if f[0].startswith(grupo))
        _archivo(carpeta / k.ARCHIVOS[grupo], [(f"{grupo}.{k.PARES[s.split('.')[1]][lado]}", lugar, *resto) for s, _, *resto in suyas])


@pytest.fixture
def pocos(monkeypatch) -> dict:
    """Pocos lunes, los simples que no piden otra biblioteca, y la brecha."""
    bases, todos = {n: k.simples()[n] for n in ("ultimo", "ultimo-dia", "reciente", "epoca")}, k.modelos()
    monkeypatch.setattr(k, "simples", lambda: bases)
    monkeypatch.setattr(k, "CUATRO", tuple(bases))
    monkeypatch.setattr(k, "modelos", lambda: {n: todos[n] for n in ("brecha", "brecha" + k.SIN)})
    monkeypatch.setattr(banco, "origenes", lambda: banco.lunes_entre(date(2021, 7, 5), date(2022, 9, 26)))
    return bases


def test_la_corrida_entera_pone_nota_deja_constancia_y_dice_cuanto_sirve_la_conexion(tmp_path, sigue, pocos, capsys):
    _como_vienen(tmp_path, sigue)
    assert k.main([str(tmp_path), str(tmp_path / "intentos")]) == 0
    dice, hechos = capsys.readouterr().out, banco.intentos(tmp_path / "intentos")
    assert {f["modelo"].removesuffix(banco.CORRIGE) for f in hechos} == {*pocos, "promedio-4", "brecha", "brecha" + k.SIN, "junta", "junta" + k.SIN}
    assert {f["origenes"] for f in hechos} == {"39"}, "los lunes de 2021 preparan el rango y no llevan nota"
    assert float(dice.split("sin él:\nbrecha")[1].split("%")[0]) > 5


#: Lo que respondía el código que examinó la validación (1f349ca3) el 25 de diciembre de 2023 con precios inventados, para la primera y la última semana: p05, p10, p50, p90 y p95.
FIRMADO = {"papa": [[2.5303, 2.5417, 2.5943, 2.653, 2.6686], [2.425, 2.4464, 2.5526, 2.6894, 2.7309]],
           "limon": [[2.5981, 2.608, 2.6593, 2.7129, 2.727], [2.502, 2.5275, 2.6412, 2.773, 2.8141]]}


def test_la_junta_firmada_sigue_siendo_la_que_se_firmo(tmp_path, monkeypatch):
    """Si falla, cambió alguno de los cuatro modelos, un rasgo o una versión de LightGBM, y la firma del 1 de enero de 2027 ya no vale: hay que pedir otra. Copiar
    aquí los números nuevos sin esa firma es publicar algo que nadie revisó."""
    pytest.importorskip("lightgbm")
    lunes = date(2023, 12, 25)
    _escribe(tmp_path, lunes - UN_DIA)
    monkeypatch.setattr(banco, "PREVIO", date(2023, 11, 27))
    c = cuestiones.corridas(cuestiones.tabla(tmp_path, k.CONSUMO, Uso.ELEGIR), k.CONSUMO, lunes, ["junta+corrige"])
    q = c.cuantiles[c.modelos.index("junta+corrige"), -1][:, [0, 3]][..., [list(c.pregunta.niveles).index(x) for x in (0.05, 0.1, 0.5, 0.9, 0.95)]]
    assert q[[CINCO.index(a) for a in FIRMADO]].tolist() == [[pytest.approx(x, rel=5e-4) for x in semanas] for semanas in FIRMADO.values()]
