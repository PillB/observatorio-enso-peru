"""Las reglas de «Interrelación» atrapan lo que dicen que atrapan. Todo con datos inventados (sintéticos) de respuesta conocida.

Los modelos y las series de aquí no usan nada de ``tools.cadenas_valida`` ni sus umbrales: se escriben aparte, con trampas puestas a mano.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from tools import cadenas_valida as v  # noqa: E402  (después de saber que hay numpy)

LUNES = date(2023, 6, 5)
AFUERA = (-1.64, -1.28, -0.67, 0.0, 0.67, 1.28, 1.64)


# --- Datos y modelos inventados --------------------------------------------------------------------------------------------

def tabla(semanas: int = 120, demora: int = 3, semilla: int = 7) -> dict:
    """Dos precios y una lluvia por semana. Cada dato se conoce ``demora`` días después de su domingo."""
    rng, filas = np.random.default_rng(semilla), []
    for serie, lugar in (("precio-mayor.papa", "lima-mayor"), ("precio-mayor.limon", "lima-mayor"), ("lluvia.total", "12"), ("lluvia.total", "20")):
        nivel = 100 * np.exp(np.cumsum(rng.normal(0, 0.04, semanas)))
        for n in range(semanas):
            dia = LUNES - timedelta(weeks=80 - n)
            filas.append((serie, lugar, dia, nivel[n], dia + timedelta(days=6 + demora)))
    s, lu, f, val, pub = zip(*filas)
    return {"serie": np.array(s), "lugar": np.array(lu), "fecha": np.array(f, "datetime64[D]"), "valor": np.array(val), "publicado": np.array(pub, "datetime64[D]")}


def _precio(t: dict, serie: str, columna: str, hasta: date) -> "np.ndarray":
    cuales = (t["serie"] == serie) & (t[columna] < np.datetime64(hasta))
    return t["valor"][cuales][np.argsort(t["fecha"][cuales])]


def _banda(centro: float, ancho: float) -> tuple:
    return tuple(float(centro + ancho * z) for z in AFUERA)


def honesto(t: dict, origen: date) -> dict:
    salen = {}
    for serie in ("precio-mayor.papa", "precio-mayor.limon"):
        y = _precio(t, serie, "publicado", origen)
        salen[serie, "lima-mayor", 1] = _banda(y[-1], np.diff(y).std())
    return salen


def corta_por_fecha(t: dict, origen: date) -> dict:
    """La trampa más común: usa la semana que terminó ayer, que recién se publica el miércoles."""
    y = _precio(t, "precio-mayor.papa", "fecha", origen)
    return {**honesto(t, origen), ("precio-mayor.papa", "lima-mayor", 1): _banda(y[-1], 1)}


def mira_una_semana(t: dict, origen: date) -> dict:
    y = _precio(t, "precio-mayor.limon", "publicado", origen + timedelta(weeks=1))
    return {**honesto(t, origen), ("precio-mayor.limon", "lima-mayor", 1): _banda(y[-1], 1)}


def normaliza_con_todo(t: dict, origen: date) -> dict:
    """No usa ningún precio futuro: solo el desvío de la serie entera."""
    ancho = t["valor"][t["serie"] == "precio-mayor.papa"].std()
    return {k: _banda(q[3], ancho) for k, q in honesto(t, origen).items()}


def cuenta_filas(t: dict, origen: date) -> dict:
    """Ni siquiera lee un valor: le basta saber cuántas semanas quedan por delante."""
    quedan = (t["publicado"] >= np.datetime64(origen)).sum()
    return {k: _banda(q[3], 1 + quedan) for k, q in honesto(t, origen).items()}


def apenas(t: dict, origen: date) -> dict:
    """Lo del futuro solo mueve el último decimal."""
    return {k: _banda(q[3] + 1e-9 * t["valor"].mean(), 1) for k, q in honesto(t, origen).items()}


ORIGENES = [LUNES + timedelta(weeks=n) for n in (0, 5, 11)]


# --- Nadie ve el futuro ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tramposo", [corta_por_fecha, mira_una_semana, normaliza_con_todo, cuenta_filas, apenas])
def test_quien_usa_algo_del_futuro_es_descubierto(tramposo):
    halladas = v.mira_adelante(tramposo, tabla(), ORIGENES)
    assert {m.origen for m in halladas} == set(ORIGENES)


def test_el_que_solo_usa_lo_publicado_no_es_acusado():
    assert v.mira_adelante(honesto, tabla(), ORIGENES) == []


def test_la_trampa_se_atribuye_al_alimento_que_la_tiene():
    assert {m.caso[0] for m in v.mira_adelante(mira_una_semana, tabla(), ORIGENES)} == {"precio-mayor.limon"}


def test_un_modelo_que_cambia_solo_no_se_puede_juzgar():
    rng = np.random.default_rng()
    with pytest.raises(v.NoSePuedeJuzgar, match="semilla"):
        v.mira_adelante(lambda t, o: {k: _banda(q[3] + rng.normal(), 1) for k, q in honesto(t, o).items()}, tabla(), ORIGENES)


def test_el_dato_publicado_el_mismo_lunes_ya_es_futuro():
    t = tabla(demora=1)                                    # el domingo más un día: el lunes del pronóstico
    revuelta = v.futuro_revuelto(t, LUNES)
    mismo_dia, antes = t["publicado"] == np.datetime64(LUNES), t["publicado"] < np.datetime64(LUNES)
    assert mismo_dia.any() and not np.isin(t["valor"][mismo_dia], revuelta["valor"]).any()
    assert (revuelta["valor"][revuelta["publicado"] < np.datetime64(LUNES)] == t["valor"][antes]).all()


def test_en_un_paseo_al_azar_solo_gana_quien_ve_el_futuro():
    t = v.paseo(tabla(semanas=200))
    origenes = [LUNES + timedelta(weeks=n) for n in range(100)]
    real = {o: _precio(t, "precio-mayor.limon", "fecha", o + timedelta(weeks=1))[-1] for o in origenes}
    def error(modelo):
        return np.mean([abs(modelo(t, o)["precio-mayor.limon", "lima-mayor", 1][3] - real[o]) for o in origenes])
    assert error(mira_una_semana) < 0.8 * error(honesto)
    assert set(t["fecha"]) == set(tabla(semanas=200)["fecha"])


# --- Quién le gana a la vara -----------------------------------------------------------------------------------------------

def test_la_perdida_es_la_que_sale_a_mano():
    # Mediana 10 y todo lo demás igual a 10: por cuantil p·|14 − 10|; suma de p = 3,5; 2 · 4 · 3,5 / 7 = 4, el error absoluto.
    assert v.perdida(14, [10] * 7) == pytest.approx(4)
    # Real 0 con la banda en 10: (1 − p) · 10; suma de (1 − p) = 3,5; 2 · 10 · 3,5 / 7 = 10.
    assert v.perdida(0, [10] * 7) == pytest.approx(10)
    # Solo cambia el cuantil 95 %, de 10 a 24, con real 14: (1 − 0,95) · 10 = 0,5 en vez de 0,95 · 4 = 3,8; 4 + 2 · (0,5 − 3,8) / 7.
    assert v.perdida(14, [10] * 6 + [24]) == pytest.approx(4 - 6.6 / 7)


@pytest.mark.parametrize("malos", [[1, 2, 3], [1, 2, 3, 5, 4, 6, 7], [1, 2, 3, float("nan"), 5, 6, 7]])
def test_cuantiles_cruzados_o_que_faltan_no_se_puntuan(malos):
    with pytest.raises(v.NoSePuedeJuzgar):
        v.perdida(4, malos)


def test_un_modelo_no_puede_saltarse_las_semanas_dificiles():
    completo = {LUNES: {("a", "b", 1): (1,) * 7, ("a", "b", 2): (1,) * 7}}
    v.mismos_casos({"uno": completo, "otro": completo})
    with pytest.raises(v.NoSePuedeJuzgar, match="'otro': 1"):
        v.mismos_casos({"uno": completo, "otro": {LUNES: {("a", "b", 1): (1,) * 7}}})


def test_donde_un_modelo_calla_va_la_vara_y_se_cuenta():
    vara = {LUNES + timedelta(weeks=n): {("a", "b", 1): (n,) * 7, ("a", "b", 2): (n,) * 7} for n in range(40)}
    modelo = {d: {k: (99,) * 7 for k in p} for d, p in vara.items()}
    entera, media = LUNES + timedelta(weeks=3), LUNES + timedelta(weeks=9)
    del modelo[entera], modelo[media][("a", "b", 2)]
    lleno, callo = v.completa(modelo, vara)
    assert callo == [entera, media]
    assert lleno[entera] == vara[entera] and lleno[media] == {("a", "b", 1): (99,) * 7, ("a", "b", 2): (9,) * 7}
    assert lleno[LUNES] == modelo[LUNES] and list(lleno) == list(vara)
    del modelo[LUNES]  # 3 de 40 ya es más de una de cada veinte
    with pytest.raises(v.NoSePuedeJuzgar, match="3 de 40"):
        v.completa(modelo, vara)


def test_ninguna_semana_sirve_para_elegir_y_para_el_examen():
    primero, ultimo = v.ELECCION
    calificadas = {ultimo + timedelta(weeks=n) for n in range(4)}  # a una semana es la que empieza ese lunes; a cuatro, tres después
    assert max(calificadas) < v.EXAMEN and v.EXAMEN - max(calificadas) == timedelta(weeks=1), "ni se repite una ni se pierde ninguna"
    assert {primero.weekday(), ultimo.weekday(), v.EXAMEN.weekday()} == {0}


def _perdidas(rng, fechas: int, modelos: int, gana: float = 0.0) -> dict:
    """Errores de cuatro semanas que se traslapan, colas pesadas y crisis en que todos fallan el triple. ``m0`` gana ``gana`` desvíos."""
    e = 0.7 * rng.standard_t(5, (fechas + 3, 1)) + 0.7 * rng.standard_t(5, (fechas + 3, modelos))
    d = np.stack([e[i:i + 4].sum(0) for i in range(fechas)]) / 2
    crisis = np.repeat(rng.random(fechas // 10 + 1) < 0.13, 10)[:fechas]
    d = d * np.where(crisis, 3, 1)[:, None]
    d[:, 0] += gana * d[:, 0].std()
    vara = np.full(fechas, 10.0)
    return {"vara": vara, **{f"m{i}": vara - d[:, i] for i in range(modelos)}}


def test_entre_modelos_inutiles_casi_nunca_se_aprueba_uno():
    aprobados = mejores = 0
    for s in range(150):
        p = _perdidas(np.random.default_rng(s), 156, 3)
        aprobados += any(x.li95 > 0 for x in v.ventaja(p, "vara", semilla=s))
        mejores += min(p["m0"].mean(), p["m1"].mean(), p["m2"].mean()) < 10
    assert mejores > 90                                    # quedarse con el de mejor promedio aprueba unas 3 de cada 4 veces (112 de 150)
    assert aprobados <= 14                                 # 5 % prometido; 14 de 150 es el límite de 1 en 100 si se cumple


def test_una_mejora_de_verdad_se_encuentra():
    vistos = [v.ventaja(_perdidas(np.random.default_rng(900 + s), 156, 3, gana=0.7), "vara", semilla=s)[0] for s in range(40)]
    assert sum(x.aprueba for x in vistos) >= 32
    assert all(x.li95 < x.mejora < x.ls95 for x in vistos)


def _constante(mejora: float) -> dict:
    ruido = np.random.default_rng(3).normal(0, 0.05, 120)
    return {"vara": np.full(120, 10.0), "m": 10 * (1 - mejora) + ruido - ruido.mean()}


@pytest.mark.parametrize("mejora, aprueba", [(0.049, False), (0.05, True), (0.051, True)])
def test_mejorar_menos_de_5_por_ciento_no_alcanza_aunque_sea_seguro(mejora, aprueba):
    x = v.ventaja(_constante(mejora), "vara")[0]
    assert x.li95 > 0 and x.aprueba is aprueba


def test_ganarle_a_la_vara_y_perder_con_otro_simple_no_alcanza():
    p = {**_constante(0.10), "ets": np.full(120, 8.9)}
    assert v.ventaja(_constante(0.10), "vara")[0].aprueba
    x = v.ventaja(p, "vara", simples=["ets"])
    assert [y.modelo for y in x] == ["m"] and not x[0].aprueba and "otro pronóstico simple" in x[0].motivo


def test_con_pocas_fechas_no_se_aprueba_ni_a_quien_nunca_falla():
    with pytest.raises(v.NoSePuedeJuzgar, match="103 fechas"):
        v.ventaja({"vara": np.full(103, 10.0), "m": np.full(103, 1.0)}, "vara")
    assert v.ventaja({"vara": np.full(104, 10.0), "m": np.full(104, 1.0)}, "vara")[0].aprueba


@pytest.mark.parametrize("veces_peor, ruido, se_frena", [(1.25, 15, False), (1.26, 15, True), (1.1, 15, False), (1.1, 0.5, True), (0.9, 0.5, False)])
def test_26_semanas_alcanzan_para_frenar_pero_no_para_acusar_por_ruido(veces_peor, ruido, se_frena):
    r = np.random.default_rng(4).normal(0, ruido, 26)
    assert v.frena(10 * veces_peor + r - r.mean(), np.full(26, 10.0)) is se_frena


# --- Bandas ----------------------------------------------------------------------------------------------------------------

def test_la_cobertura_dice_por_que_lado_se_sale():
    banda = (1, 2, 3, 4, 5, 6, 7)                          # la de 80 % va de 2 a 6 y sus bordes están dentro
    c = v.cobertura([(2, banda), (6, banda), (4, banda), (6.1, banda), (9, banda), (1.9, banda), (3, banda), (5, banda)])
    assert c == v.Cobertura(5 / 8, 2 / 8, 1 / 8, 8)
    assert v.cobertura([(6.1, banda), (7.1, banda)], 0.90).dentro == 0.5


@pytest.mark.parametrize("dentro, donde, dice", [
    (0.749, "todo", "falla"), (0.75, "todo", "pasa"), (0.85, "todo", "pasa"), (0.851, "todo", "falla"),
    (0.699, "alimento", "falla"), (0.70, "alimento", "pasa"), (0.90, "alimento", "pasa"), (0.901, "alimento", "falla"),
    (0.649, "crisis", "falla"), (0.65, "crisis", "sin demostrar"), (0.80, "crisis", "sin demostrar")])
def test_los_limites_de_la_banda_en_su_borde(dentro, donde, dice):
    assert v.juzga_banda(dentro, donde=donde) == dice


# --- Efectos ---------------------------------------------------------------------------------------------------------------

def _persistente(rng, semanas: int, lugares: int) -> "np.ndarray":
    """Cada semana se parece a la anterior (0,9) y todos comparten una ola nacional."""
    e = 0.7 * rng.normal(size=(semanas + 40, 1)) + 0.7 * rng.normal(size=(semanas + 40, lugares))
    x = np.zeros_like(e)
    for t in range(1, len(e)):
        x[t] = 0.9 * x[t - 1] + e[t]
    return x[40:]


def pendiente(x, y) -> float:
    """Con efectos de semana y de lugar."""
    x, y = (a - a.mean(0) - a.mean(1, keepdims=True) + a.mean() for a in (x, y))
    return float((x * y).sum() / (x * x).sum())


def test_barajar_historias_enteras_cumple_el_5_por_ciento_y_semanas_sueltas_no():
    falsos = sueltas = 0
    for s in range(120):
        rng = np.random.default_rng(s)
        x, y = _persistente(rng, 60, 15), _persistente(rng, 60, 15)
        falsos += v.baraja(x, y, pendiente, veces=99, semilla=s) <= 0.05
        real = abs(pendiente(x, y))
        sueltas += np.mean([abs(pendiente(rng.permutation(x.ravel()).reshape(x.shape), y)) >= real for _ in range(99)]) <= 0.05
    assert falsos <= 13                                    # 5 % de 120 son 6; más de 13 pasaría 1 de cada 100 veces
    assert sueltas > 40


def test_la_rareza_nunca_es_cero_y_sin_efecto_es_uno():
    x = np.eye(9)
    assert v.baraja(x, x, lambda a, b: 1.0, veces=99) == 1
    assert v.baraja(x, x, lambda a, b: float((a == x).all()), veces=99) == pytest.approx(1 / 100)


def test_la_lluvia_se_cambia_por_la_de_otras_campanias():
    falsos = hallados = 0
    for s in range(100):
        rng = np.random.default_rng(s)
        otras = np.stack([_persistente(rng, 52, 6) for _ in range(30)])
        x, ruido = np.concatenate([_persistente(rng, 52, 6) for _ in range(3)]), _persistente(rng, 156, 6)
        falsos += v.baraja(x, ruido, pendiente, campanias=otras, veces=99, semilla=s) <= 0.05
        hallados += v.baraja(x, ruido + 0.5 * x, pendiente, campanias=otras, veces=99, semilla=s) <= 0.05
    assert falsos <= 12 and hallados >= 90


def test_con_pocos_repartos_posibles_se_dice_y_no_se_da_un_numero():
    un_cierre = np.zeros((60, 10))
    un_cierre[20:24, 3] = 1
    assert v.repartos(un_cierre) == 10
    with pytest.raises(v.NoSePuedeJuzgar, match="10 repartos"):
        v.baraja(un_cierre, np.random.default_rng(1).normal(size=(60, 10)), pendiente)
    un_cierre[40:44, 7] = 1                                # dos cierres distintos entre diez: 10 · 9 repartos
    assert v.repartos(un_cierre) == 90


def test_los_episodios_no_son_semanas_ni_lugares():
    def cierre(desde, dias, motivo="huaico"):
        return desde, desde + timedelta(days=dias), motivo
    a = date(2023, 3, 1)
    assert v.episodios([cierre(a, 40), cierre(a + timedelta(3), 5), cierre(a + timedelta(10), 90)]) == 1
    fin = a + timedelta(40)
    assert v.episodios([cierre(a, 40), cierre(fin + timedelta(28), 2)]) == 1
    assert v.episodios([cierre(a, 40), cierre(fin + timedelta(29), 2)]) == 2
    assert v.episodios([cierre(a, 40), cierre(a, 40, "protesta")]) == 2
    # El corto de en medio no acorta al largo que todavía sigue.
    assert v.episodios([cierre(a, 100), cierre(a + timedelta(5), 1), cierre(a + timedelta(60), 1)]) == 1


@pytest.mark.parametrize("n, clase", [(3, "sin-dato"), (4, "asociacion"), (7, "asociacion"), (8, "efecto")])
def test_cuantos_episodios_hacen_falta(n, clase):
    assert v.alcanza(n) == clase


@pytest.mark.parametrize("placebo, sobresalen, pasa", [
    ((2.9, -1, 6.8), 0, True), ((3.0, -1, 6.8), 0, False), ((-3.1, -6, 0.8), 0, False),
    ((0.5, -10, 11), 0, False),                            # «no es significativo», pero su rango contiene el efecto completo
    ((0.5, -1, 2), 1, False)])
def test_un_placebo_tiene_que_ser_chico_y_preciso(placebo, sobresalen, pasa):
    assert v.placebo_pasa(v.Estimado(*placebo), v.Estimado(9.0, 5, 13), sobresalen, [v.Estimado(*placebo)]) is pasa


def test_semanas_de_antes_que_la_cuenta_fija_en_cero_no_prueban_nada():
    """Con los rezagos 1 a 4 del resultado, lo que pasó en esas cuatro semanas se explica solo, aunque ya viniera cayendo."""
    rng = np.random.default_rng(2)
    y = rng.normal(size=300)
    lluvia = np.roll(-y, 1) + rng.normal(size=300)         # llueve más después de una semana mala: el problema que hay que ver

    def semana(k: int, rezagos) -> v.Estimado:
        x = np.column_stack([lluvia, np.ones(300), *(np.roll(y, r) for r in rezagos)])
        b, *_ = np.linalg.lstsq(x, np.roll(y, k), rcond=None)
        ee = np.sqrt(((np.roll(y, k) - x @ b) ** 2).sum() / 290 * np.linalg.inv(x.T @ x)[0, 0])
        return v.Estimado(b[0], b[0] - 1.97 * ee, b[0] + 1.97 * ee)
    grande, chico = v.Estimado(-0.5, -0.6, -0.4), v.Estimado(-0.01, -0.05, 0.03)
    with pytest.raises(v.NoSePuedeJuzgar, match="4 de 6"):
        v.placebo_pasa(chico, grande, 0, [semana(k, (1, 2, 3, 4)) for k in range(1, 7)])
    movidas = [semana(k, (7, 8, 9, 10)) for k in range(1, 7)]
    assert v.placebo_pasa(chico, grande, 0, movidas) and movidas[0].ls95 < -0.3


@pytest.mark.parametrize("rango, paso, dice", [((10, 5, 15), 12, "pasa"), ((10, 5, 15), 16, "falla"), ((10, -90, 110), 4, "no dice nada")])
def test_un_rango_enorme_no_prueba_que_el_efecto_se_repitio(rango, paso, dice):
    assert v.replica(v.Estimado(*rango), paso) == dice


def test_quitar_uno_no_puede_cambiar_el_signo_ni_llevarse_mas_de_la_mitad():
    assert v.uno_fuera(-10, {"2020": -11, "2021": -5, "2023": -4.9, "2025": 1}) == ["2023", "2025"]


def test_holm_a_mano():
    # 0,01·4 = 0,04 pasa; 0,02·3 = 0,06 no, y corta a los que siguen aunque 0,04·1 = 0,04 pasaría solo.
    assert v.holm({"d": 0.04, "a": 0.01, "c": 0.03, "b": 0.02}) == {"a": True, "b": False, "c": False, "d": False}
    assert v.holm({"a": 0.0125, "b": 0.5, "c": 0.5, "d": 0.5})["a"] and not v.holm({"a": 0.0126, "b": 0.5, "c": 0.5, "d": 0.5})["a"]


def _inventa(efecto: float):
    def datos(s: int):
        rng = np.random.default_rng(s)
        x = rng.normal(size=80)
        return x, efecto * x + rng.normal(size=80)
    return datos


def _regresion(datos, encoge: float = 1.0, corre: float = 0.0):
    x, y = datos
    b = (x * y).sum() / (x * x).sum()
    ee = np.sqrt(((y - b * x) ** 2).sum() / 79 / (x * x).sum()) * encoge
    return v.Estimado(b + corre, b + corre - 1.99 * ee, b + corre + 1.99 * ee)


@pytest.mark.parametrize("verdad", [0.0, 1.5])
def test_un_buen_metodo_recupera_el_efecto_plantado(verdad):
    r = v.recupera(_regresion, _inventa(verdad), verdad)
    assert r.aprueba and 0.91 <= r.contiene <= 0.99


@pytest.mark.parametrize("defecto", [{"encoge": 0.6}, {"encoge": 4, "corre": 0.1}])
def test_un_metodo_con_rangos_angostos_o_corrido_no_pasa(defecto):
    assert not v.recupera(lambda d: _regresion(d, **defecto), _inventa(0.0), 0.0).aprueba


# --- Fuentes rotas y años extremos -----------------------------------------------------------------------------------------

def _con_lluvia(avisa: bool):
    """Suma la lluvia de la última semana. El prudente la revisa y, si no le cree, avisa y no la usa."""
    def corre(t, origen):
        base = honesto(t, origen)
        cerca = (t["serie"] == "lluvia.total") & (t["publicado"] < np.datetime64(origen)) & (t["publicado"] >= np.datetime64(origen - timedelta(weeks=1)))
        ll = t["valor"][cerca]
        if avisa and (len(ll) < 2 or not 20 < ll.min() <= ll.max() < 1000):
            return base, ["lluvia: sin dato confiable"]
        return {k: tuple(q + 0.5 * ll.sum() for q in qs) for k, qs in base.items()}, []
    return corre


def test_una_fuente_rota_que_cambia_el_numero_sin_aviso_se_ve():
    finales = {r.como: r.final for r in v.aguanta(_con_lluvia(False), tabla(), LUNES, ["lluvia.total"])}
    assert len(finales) == 9
    assert {k for k, x in finales.items() if x == "CAMBIA CALLADO"} >= {"se detiene una semana", "cambia de unidad, por mil", "pierde la mitad de los lugares"}


def test_quien_avisa_o_no_usa_la_fuente_aguanta():
    prudente = {r.como: r.final for r in v.aguanta(_con_lluvia(True), tabla(), LUNES, ["lluvia.total"])}
    assert prudente["se detiene cuatro semanas"] == prudente["cambia de unidad, por mil"] == prudente["pierde la mitad de los lugares"] == "avisa"
    sorda = v.aguanta(lambda t, o: (honesto(t, o), []), tabla(), LUNES, ["lluvia.total"])
    assert {r.final for r in sorda} == {"no cambia"}


def test_un_nombre_nuevo_se_ve_como_un_lugar_callado_y_quien_no_avisa_no_pasa():
    vistas = []

    def por_lugar(avisa):
        def corre(t, origen):
            vistas.append(t)
            base, ll = honesto(t, origen), t["valor"][(t["lugar"] == "12") & (t["publicado"] < np.datetime64(origen)) & (t["publicado"] >= np.datetime64(origen - timedelta(weeks=1)))]
            return {k: tuple(q + 0.5 * ll.sum() for q in qs) for k, qs in base.items()}, ["falta el lugar 12"] if avisa and not len(ll) else []
        return corre
    como = {avisa: {r.como: r.final for r in v.aguanta(por_lugar(avisa), tabla(), LUNES, ["lluvia.total"])}["cambia de nombre"] for avisa in (True, False)}
    assert como == {True: "avisa", False: "CAMBIA CALLADO"}
    con_otro = [t for t in vistas if set(t["lugar"]) - set(tabla()["lugar"])]
    assert len(con_otro) == 2 and np.array_equal(con_otro[0]["valor"], tabla()["valor"]), "no se pierde ni cambia ningún dato: solo el nombre"
    assert set(con_otro[0]["lugar"]) - {"lima-mayor"} == {"12", "12-nuevo", "20"}, "la historia de antes conserva el nombre viejo, y el otro lugar no cambia"


def test_un_aviso_que_ya_estaba_no_cuenta_como_aviso():
    def siempre(t, o):
        return _con_lluvia(False)(t, o)[0], ["los datos pueden cambiar"]
    assert "avisa" not in {r.final for r in v.aguanta(siempre, tabla(), LUNES, ["lluvia.total"])}


def test_romper_una_fuente_sin_datos_no_cuenta_como_que_aguanto():
    with pytest.raises(v.NoSePuedeJuzgar, match="combustible"):
        v.aguanta(_con_lluvia(True), tabla(), LUNES, ["combustible.diesel"])


def test_doce_semanas_seguidas_de_lluvia_normal_pueden_ser_un_record():
    historia = [10, 0] * 40 + [0] * 12                     # hasta 10 en una semana, 20 en cuatro, 40 en ocho y 60 en doce
    assert v.fuera_de_lo_visto(historia, [10] * 12) == [4, 8, 12]
    assert v.fuera_de_lo_visto(historia, [10, 0] * 6) == []
    assert v.fuera_de_lo_visto(historia, [5, 0] * 5 + [0, 11]) == [1]   # en cuatro: 5 + 0 + 0 + 11 = 16


def test_dos_causas_altas_por_separado_no_son_las_dos_juntas():
    assert v.visto_junto([9, 9, 1, 1], [1, 1, 9, 9], (8, 8)) == 0
    assert v.visto_junto([9, 9, 1, 8], [1, 1, 9, 8], (8, 8)) == 1
