"""Cuánto subirá lo básico en cada departamento. Los datos son inventados, y cada caso dice qué número tiene que salir."""

from __future__ import annotations

import csv
import gzip
import math
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_canasta as canasta  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Tabla  # noqa: E402

UN_DIA, SEMANA = timedelta(days=1), timedelta(weeks=1)
COLUMNAS = ["serie", "lugar", "fecha", "valor", "publicado"]
INICIO, HOY = date(2018, 1, 1), date(2022, 6, 6)
PESOS = {d: {"papa": 6.0, "arroz": 4.0, "leche": 2.0} for d in ("03", "04", "15", "20")}


@pytest.fixture(autouse=True)
def _pocos(monkeypatch):
    """Cuatro departamentos y tres alimentos."""
    monkeypatch.setattr(canasta, "pesos", lambda: PESOS)


def _filas(precio, hasta=HOY + 6 * SEMANA, mayor=lambda a, d: 1.0):
    """El puesto de cada ciudad los lunes, miércoles y viernes, y el mayorista de Lima los mismos días. Cada precio se publica al día siguiente."""
    dias = [INICIO + n * UN_DIA for n in range((hasta - INICIO).days) if n % 7 in (0, 2, 4)]
    for a in ("papa", "arroz", "leche"):
        yield from ((f"precio-consumidor.{a}", c, d, precio(a, c, d), d + UN_DIA) for c in ("03", "04", "0402", "0403", "15", "20") for d in dias)
        yield from ((f"precio-mayor.{a}", "lima-mayor", d, mayor(a, d), d + UN_DIA) for d in dias)


def _tabla(*args, **kwargs):
    filas = list(_filas(*args, **kwargs))
    return Tabla([*filas, *canasta.resultados(Tabla(filas))])


def _ondas(a, c, d):
    """Cada ciudad y alimento sube y baja a su ritmo, para que haya algo que aprender."""
    fase = sum(map(ord, a + c))
    return 3 + math.sin((d - INICIO).days / (40 + fase % 30) + fase) + 0.3 * math.sin((d - INICIO).days / 9 + fase)


# --- Lo que cuestan juntos -------------------------------------------------------------------------------------------------

def test_los_kilos_son_los_de_la_pantalla_y_el_envase_se_pasa_a_kilos(monkeypatch):
    monkeypatch.undo()
    with open(canasta.KILOS, encoding="utf-8", newline="") as f:
        kilos = {(x["departamento"], x["alimento"]): float(x["kilos"]) for x in csv.DictReader(f)}
    salen = canasta.pesos()
    assert len(salen) == 19 and sum(map(len, salen.values())) == len(kilos)
    assert salen["15"]["papa"] == pytest.approx(kilos["15", "papa"] / 12)
    assert salen["15"]["leche"] == pytest.approx(kilos["15", "leche"] / 12 / 0.395) and salen["15"]["aceite"] == pytest.approx(kilos["15", "aceite"] / 12 / 0.83)


def test_el_mes_es_la_media_de_cuatro_semanas_y_con_una_sola_no_hay_mes():
    nan = float("nan")
    sale = canasta.del_mes(np.array([[2.0, nan, nan, nan, 4.0, 6.0, nan, nan]]))[0]
    assert np.isnan(sale[:5]).all() and sale[5:].tolist() == [5, 5, 5]


def test_el_cambio_pesa_cada_alimento_por_lo_que_se_paga_por_el():
    antes, despues = np.array([[[2.0], [5.0]]]), np.array([[[3.0], [5.0]]])
    # 6 kg de 2 y 4 kg de 5 son 32; con la primera a 3, son 38.
    assert math.exp(canasta.cambio(antes, despues, np.array([6.0, 4.0]))[0]) == pytest.approx(38 / 32)


@pytest.mark.parametrize("sin_precio, hay", [(2, True), (3, False)])
def test_con_menos_de_cuatro_de_cada_cinco_alimentos_no_hay_cambio(sin_precio, hay):
    antes = np.full((1, 10, 1), 2.0)
    despues = antes * 1.1
    despues[:, :sin_precio] = np.nan
    sale = canasta.cambio(antes, despues, np.ones(10))[0]
    assert sale == pytest.approx(math.log(1.1)) if hay else np.isnan(sale)


def test_la_fila_de_una_semana_compara_sus_cuatro_con_las_cuatro_de_antes_y_se_conoce_con_el_ultimo_precio():
    desde = date(2022, 3, 7)
    filas = list(_filas(lambda a, c, d: 3.0 if (a, c[:2]) == ("papa", "03") and d >= desde else 2.0))
    salen = {f[2]: f[3:] for f in canasta.resultados(Tabla(filas)) if f[1] == "03"}
    # 6, 4 y 2 kg a 2 soles son 24. Con la papa a 3 en una, dos… cuatro de las cuatro semanas suma 1,5 cada vez.
    assert [round(salen[desde + n * SEMANA][0], 6) for n in (-1, 0, 1, 2, 3)] == [round(100 * (24 + 1.5 * k) / 24, 6) for k in range(5)]
    assert salen[desde + 7 * SEMANA][0] == pytest.approx(100)
    # El viernes se publica el sábado, pero la semana termina el domingo.
    assert salen[desde][1] == desde + 6 * UN_DIA


def test_un_precio_que_llega_tarde_atrasa_las_ocho_semanas_que_lo_usan_y_ninguna_mas():
    cual, tarde = date(2022, 1, 3), date(2022, 5, 20)
    filas = [(*f[:4], tarde) if f[2] == cual and f[:2] == ("precio-consumidor.papa", "20") else f for f in _filas(lambda *_: 2.0)]
    salen = {f[2]: f[4] for f in canasta.resultados(Tabla(filas)) if f[1] == "20"}
    assert [n for n in range(-3, 12) if salen[cual + n * SEMANA] == tarde] == list(range(8))


def test_con_varias_ciudades_va_la_del_medio():
    """La papa sube a 4 en dos de las tres: la del medio pasa de 3 a 4. Con la media pasaría de 4,67 a 5,67."""
    antes, despues = np.array([2.0, 3.0, 9.0]), np.array([4.0, 4.0, 9.0])
    assert math.exp(canasta.cambio(antes[:, None, None], despues[:, None, None], np.ones(1))[0]) == pytest.approx(4 / 3)


def test_las_ciudades_de_provincia_cuentan_como_la_capital():
    """En «04» la capital no se mueve y las otras dos duplican sus precios: la del medio se duplica."""
    sube = date(2021, 9, 6)
    salen = {f[2]: f[3] for f in canasta.resultados(Tabla(list(_filas(lambda a, c, d: 4.0 if c in ("0402", "0403") and d >= sube else 2.0)))) if f[1] == "04"}
    assert salen[sube - SEMANA] == pytest.approx(100) and salen[sube + 3 * SEMANA] == pytest.approx(200)


def test_una_ciudad_que_entra_o_sale_no_cambia_el_costo():
    """Ningún precio cambió. La ciudad cara dejó de informar una semana y volvió cinco después."""
    sale = date(2021, 9, 6)
    filas = [f for f in _filas(lambda a, c, d: {"04": 2.0, "0402": 3.0, "0403": 9.0}.get(c, 2.0)) if f[1] != "0403" or not sale <= f[2] < sale + 5 * SEMANA]
    assert {round(f[3], 9) for f in canasta.resultados(Tabla(filas)) if f[1] == "04"} == {100.0}
    m = canasta.mira(Tabla([*filas, *canasta.resultados(Tabla(filas))]).vista(HOY))
    assert np.nanmax(np.abs(m.x[1, :, [canasta.RASGOS.index(n) for n in ("impulso", "mes", "anio")]])) < 1e-9


# --- Lo que se mira --------------------------------------------------------------------------------------------------------

def _rasgo(m, nombre, departamento="03"):
    return m.x[sorted(PESOS).index(departamento), :, canasta.RASGOS.index(nombre)] * m.mueve[sorted(PESOS).index(departamento)]


def test_el_impulso_es_el_precio_de_hoy_contra_su_mes():
    ultimo = HOY - 3 * UN_DIA
    m = canasta.mira(_tabla(lambda a, c, d: 4.0 if (a, c, d) == ("arroz", "03", ultimo) else 2.0).vista(HOY))
    # El arroz quedó en 4. Su última semana fue 2, 2 y 4, y las tres anteriores 2: en el mes, 2 y 1/6.
    assert _rasgo(m, "impulso")[-1] == pytest.approx(math.log((6 * 2 + 4 * 4 + 2 * 2) / (6 * 2 + 4 * (2 + 1 / 6) + 2 * 2)))
    assert _rasgo(m, "impulso", "15")[-1] == pytest.approx(0)
    assert _rasgo(m, "otros", "15")[-1] == pytest.approx(_rasgo(m, "impulso")[-1] / 4)


def test_una_ciudad_que_dejo_de_informar_no_tuerce_el_precio_de_hoy():
    """De las tres ciudades de «04», la más cara calló hace cinco semanas. Nada cambió de precio en las otras dos: el impulso es cero."""
    filas = [f for f in _filas(lambda a, c, d: {"04": 2.0, "0402": 3.0, "0403": 9.0}.get(c, 2.0)) if f[1] != "0403" or f[2] < HOY - 5 * SEMANA]
    m = canasta.mira(Tabla([*filas, *canasta.resultados(Tabla(filas))]).vista(HOY))
    assert _rasgo(m, "impulso", "04")[-1] == pytest.approx(0)


def test_lo_de_la_epoca_es_lo_que_paso_en_esas_mismas_semanas_de_otros_anios():
    """Todos los años, desde la semana 24, la papa cuesta el doble por diez semanas."""
    def precio(a, c, d):
        semana = (d - INICIO).days // 7 % 52
        return 4.0 if a == "papa" and 24 <= semana < 34 else 2.0
    vista = _tabla(precio).vista(INICIO + (52 * 4 + 24) * SEMANA)
    epoca = _rasgo(canasta.mira(vista), "epoca")[-1]
    # Las cuatro siguientes contra las cuatro de antes: de 24 a 36. Con una semana de juego a cada lado, 3 de las 4 semanas son caras; o las 4, pero 1 de las de antes también.
    cada = [math.log(33 / 24), math.log(36 / 24), math.log(36 / 27)]
    assert epoca == pytest.approx(sum(cada) / 3)


def test_lo_que_paso_despues_solo_lo_llevan_las_semanas_que_ya_lo_saben():
    m = canasta.mira(_tabla(_ondas).vista(HOY))
    assert np.isnan(m.z[:, -canasta.MES:]).all() and np.isfinite(m.z[:, -canasta.MES - 1]).all()


def test_el_mayorista_pesa_por_lo_que_se_gasta_en_cada_alimento():
    ultimo = HOY - 3 * UN_DIA
    m = canasta.mira(_tabla(lambda a, c, d: {"papa": 1.0, "arroz": 3.0, "leche": 5.0}[a], mayor=lambda a, d: 2.0 if (a, d) == ("papa", ultimo) else 1.0).vista(HOY))
    # De 6, 12 y 10 soles, 6 son de papa. El mayorista quedó en 2 y su mes fue 1 y 1/12.
    assert _rasgo(m, "mayorista")[-1] == pytest.approx(6 / 28 * math.log(2 / (1 + 1 / 12)))


# --- Los modelos -----------------------------------------------------------------------------------------------------------

def _corre(t, cuales):
    hay = canasta.MODELOS
    q, _, fallas = banco.corre(t, HOY, {m: hay[m] for m in cuales}, canasta.pregunta())
    assert not fallas
    return dict(zip(cuales, q[:, :, 0]))


@pytest.fixture(scope="module")
def con_ondas():
    return list(_filas(_ondas, mayor=lambda a, d: _ondas(a, "15", d + 5 * UN_DIA)))


@pytest.mark.parametrize("modelo", ["nada", "ultimo", "lineal", "arboles"])
def test_lo_que_se_publica_desde_ese_lunes_no_cambia_el_pronostico(con_ondas, modelo):
    if modelo == "arboles":
        pytest.importorskip("lightgbm")
    otras = [(*f[:3], f[3] * (7 if f[4] >= HOY else 1), f[4]) for f in con_ondas]
    una, otra = (_corre(Tabla([*fs, *canasta.resultados(Tabla(fs))]), [modelo])[modelo] for fs in (con_ondas, otras))
    assert np.array_equal(una, otra)
    assert np.ptp(una[:, 9]) > 0.01 and (np.diff(una, axis=-1) >= 0).all()


def test_sin_mayorista_no_lo_mira_y_con_el_si(con_ondas):
    otras = [(*f[:3], f[3] * (1 + (f[2].toordinal() % 11) / 10), f[4]) if f[0].startswith("precio-mayor") else f for f in con_ondas]
    una, otra = (_corre(Tabla([*fs, *canasta.resultados(Tabla(fs))]), ["lineal", "lineal-sin-mayorista"]) for fs in (con_ondas, otras))
    assert np.array_equal(una["lineal-sin-mayorista"], otra["lineal-sin-mayorista"]) and not np.allclose(una["lineal"], otra["lineal"])


def test_girada_cada_alimento_lleva_el_mayorista_de_otro_y_el_puesto_no_cambia():
    vista = canasta.girada(_tabla(_ondas, mayor=lambda a, d: {"arroz": 1.0, "leche": 2.0, "papa": 3.0}[a])).vista(HOY)
    assert [vista.de(f"precio-mayor.{a}", "lima-mayor")[-1] for a in ("arroz", "leche", "papa")] == [2, 3, 1]
    assert np.array_equal(vista.de("precio-consumidor.papa", "03"), _tabla(_ondas).vista(HOY).de("precio-consumidor.papa", "03"))


def test_con_ultimo_se_queda_el_alza_de_hoy_y_con_nada_no():
    """La papa de «03» pasa de 2 a 3 tres semanas antes: de las cuatro últimas, tres ya son caras."""
    sube = HOY - 3 * SEMANA
    def precio(a, c, d):
        return (3.0 if (a, c) == ("papa", "03") and d >= sube else 2.0) * (1 + 0.001 * math.sin(d.toordinal()))
    sale = _corre(_tabla(precio), ["nada", "ultimo"])
    ya = 100 * 30 / (24 + 6 * 0.75)
    assert sale["ultimo"][0, 9] == pytest.approx(ya, abs=0.3) and sale["nada"][0, 9] == pytest.approx(100, abs=0.3)
    assert sale["ultimo"][2, 9] == pytest.approx(100, abs=0.3)


def test_lineal_aprende_que_un_mes_caro_vuelve_a_lo_de_siempre():
    """Cada semana, al azar, una de cada cuatro ciudades tiene la papa a 4 en vez de 2, y a la semana vuelve. Quien mira el año sabe que tras un mes caro viene uno normal."""
    azar = np.random.default_rng(1).random((6, 260)) < 0.25
    fila = {c: n for n, c in enumerate(("03", "04", "0402", "0403", "15", "20"))}
    t = _tabla(lambda a, c, d: 4.0 if a == "papa" and azar[fila[c], (d - INICIO).days // 7] else 2.0)
    lunes = [HOY - 2 * n * SEMANA for n in range(12, -1, -1)]
    c = banco.repite(t, {m: canasta.MODELOS[m] for m in ("nada", "ultimo", "lineal")}, lunes, canasta.pregunta())
    nada, ultimo, lineal = np.nanmean(banco.pon_notas(c, t).perdida, axis=(1, 2, 3))
    # Con semanas al azar, la teoría da 0,71 de lo que falla «nada».
    assert lineal < 0.85 * nada and lineal < 0.85 * ultimo


def test_la_corrida_trae_los_dos_anchos_y_las_medias_de_tres(con_ondas):
    pytest.importorskip("lightgbm")
    t = Tabla([*con_ondas, *canasta.resultados(Tabla(con_ondas))])
    c = canasta.corre(t, [HOY - SEMANA, HOY], procesos=1)
    hechos = {m: c.cuantiles[k, ..., 9] for k, m in enumerate(c.modelos)}
    assert set(hechos) == {m + como for m in (*canasta.MODELOS, *canasta.MEDIAS) for como in ("+corrige", "+propio")}
    for cual in ("", "-sin-mayorista"):
        tres = [hechos[m + "+propio"] for m in ("ultimo", "lineal" + cual, "arboles" + cual)]
        assert np.allclose(hechos[f"junta{cual}+propio"], np.mean(tres, axis=0))


def test_con_poca_historia_lo_dice():
    with pytest.raises(DatosNoSirven, match="casos para aprender; hacen falta 500"):
        canasta.MODELOS["nada"](_tabla(_ondas).vista(INICIO + 60 * SEMANA), canasta.pregunta())


# --- La probabilidad de pasar ----------------------------------------------------------------------------------------------

def test_la_probabilidad_se_lee_de_los_cuantiles():
    niveles = canasta.pregunta().niveles
    medio, alto = (100 * np.exp(c + 0.1 * (np.array(niveles) - 0.5)) for c in (math.log(1.05), 0.2))
    assert canasta.pasa(medio, niveles, 5) == pytest.approx(0.5) and canasta.pasa(medio, niveles, 7) == pytest.approx(0.5 - 10 * math.log(1.07 / 1.05))
    assert canasta.pasa(np.array([medio, alto]), niveles, 5).shape == (2,)


def test_mas_alla_del_ultimo_cuantil_la_probabilidad_baja_a_la_mitad_con_cada_paso_y_es_igual_de_los_dos_lados():
    """De 90 a 95 hay un punto: un punto más allá queda 2,5 %, y dos más allá, 1,25."""
    niveles = canasta.pregunta().niveles
    sube = lambda c: 100 * np.exp(np.log(1.1) + c + (np.array(niveles) - 0.5) / 5)  # noqa: E731
    assert [round(float(canasta.pasa(sube(c), niveles, 10)), 6) for c in (-0.09, -0.10, -0.11)] == [0.05, 0.025, 0.0125]
    assert [round(float(canasta.pasa(sube(c), niveles, 10)), 6) for c in (0.09, 0.10, 0.11)] == [0.95, 0.975, 0.9875]


def _cara(d):
    """«03» sube 25 % cada 13 semanas y vuelve a las cuatro."""
    return 2.5 if (d - INICIO).days // 7 % 13 < 4 else 2.0


def _media(lunes, semanas):
    return sum(_cara(lunes + k * SEMANA) for k in semanas) / 4


def test_un_aviso_bueno_le_gana_a_decir_siempre_la_frecuencia_y_uno_ciego_no():
    t = _tabla(lambda a, c, d: _cara(d) if c == "03" else 2.0)
    lunes = [HOY - n * SEMANA for n in range(30, 4, -1)]
    y = banco.lo_que_paso(t.verdad(), lunes, canasta.pregunta())
    ancho = (np.array(canasta.pregunta().niveles) - 0.5) * 0.02
    q = np.stack([y[..., None] + ancho, np.full_like(y, 100)[..., None] + ancho])
    c = banco.Corrida(["sabe", "ciego"], lunes, canasta.pregunta(), q, np.full(y.shape[:2], 100.0), [])
    sabe, ciego = (a for a in canasta.avisos(c, t) if a.corte == 10)
    pasaron = [o for o in lunes if _media(o, range(4)) / _media(o, range(-4, 0)) >= 1.1]
    assert [sabe.pasaron, ciego.pasaron, sabe.casos] == [len(pasaron), len(pasaron), 4 * len(lunes)] and len(pasaron) > 3
    assert sabe.brier < 1e-4 and sabe.ventaja.li95 > 0.5 > ciego.ventaja.valor


def test_la_frecuencia_de_antes_es_la_que_se_sabia_ese_lunes():
    """Un solo departamento dobla su precio una vez, y siete semanas seguidas salen más de 10 % sobre las cuatro de antes. La semana anterior al alza nadie lo sabía."""
    sube = HOY - 10 * SEMANA
    t = _tabla(lambda a, c, d: 4.0 if c == "15" and d >= sube else 2.0)
    casos = ((HOY - INICIO).days // 7 - 5) * len(PESOS)  # la primera fila es la sexta semana: dos con precio de un lado y cuatro del otro
    assert canasta._frecuencia(t, sube, 10) == 0 and canasta._frecuencia(t, HOY, 10) == pytest.approx(7 / casos)


# --- Del archivo -----------------------------------------------------------------------------------------------------------

def _guarda(ruta, filas):
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([COLUMNAS, *filas])


def _claves(grupo, alimentos, lugares):
    return {(f"{grupo}.{a}", c) for a in alimentos for c in lugares}


def test_la_tabla_lee_los_dos_archivos_y_suma_las_series_de_cada_departamento(tmp_path):
    """El camote no está en la canasta de Apurímac y se lee igual: es de los que dicen si el precio se actualiza. La quinua, no."""
    cuando = (date(2018, 2, 5), 1.0, date(2018, 2, 6))
    filas = [*_filas(lambda *_: 2.0, hasta=date(2018, 6, 4)), *((f"precio-consumidor.{a}", "03", *cuando) for a in ("camote", "quinua")), ("precio-mayor.papa", "otro", *cuando)]
    _guarda(tmp_path / "siea-precio-ciudad.csv.gz", [x for x in filas if x[0].startswith("precio-consumidor")])
    _guarda(tmp_path / "siea-precio-lima.csv.gz", [x for x in filas if x[0].startswith("precio-mayor")])
    basicos, puestos = ("papa", "arroz", "leche"), ("03", "04", "0402", "0403", "15", "20")
    esperan = _claves("precio-consumidor", basicos, puestos) | _claves("precio-consumidor", ["camote"], ["03"]) | _claves("precio-mayor", basicos, ["lima-mayor"])
    assert set(canasta.tabla(tmp_path).claves) == esperan | {(f"canasta.{d}", d) for d in PESOS}
