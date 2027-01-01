"""El banco de pruebas de los pronósticos: que ningún modelo vea el futuro, que las notas estén bien sacadas y que el examen siga cerrado.

Todos los datos de aquí son sintéticos.
"""

from __future__ import annotations

import csv
import gzip
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_bases as bases  # noqa: E402
from enso.cadenas import pronostico_notas as notas  # noqa: E402
from enso.cadenas import pronostico_rango as rango  # noqa: E402
from enso.cadenas.pronostico_panel import SELLADO, ULTIMO_LIBRE, DatosNoSirven, Tabla, Uso, lee, lunes_entre  # noqa: E402

PAPA, LIMON = ("precio-mayor.papa", "lima-mayor"), ("precio-mayor.limon", "lima-mayor")
PREGUNTA = bases.Pregunta((PAPA, LIMON))
UN_DIA = timedelta(days=1)
ORIGENES = banco.origenes(banco.DESDE)


def _registro(carpeta) -> banco.Registro:
    return banco.Registro(carpeta / "intentos", "prueba", "Q1", "ninguno")


def _al_azar(semilla: int = 3, hasta: date = date(2024, 3, 1), salta_cada: int = 1) -> list[tuple]:
    """Sintético: dos precios que caminan al azar, un dato por día, publicado al día siguiente. Cambian cada ``salta_cada`` días."""
    azar, filas = np.random.default_rng(semilla), []
    for serie, lugar in PREGUNTA.objetivos:
        dias = (hasta - date(2018, 12, 31)).days
        pasos = np.where(np.arange(dias) % salta_cada, 0, azar.normal(0, 0.03, dias))
        for n, x in enumerate(np.cumsum(pasos)):
            dia = date(2018, 12, 31) + n * UN_DIA
            filas.append((serie, lugar, dia, float(np.exp(x)), dia + UN_DIA))
    return filas


@pytest.mark.parametrize("nombre", bases.BASES)
def test_cambiar_todo_lo_publicado_desde_ese_lunes_no_mueve_el_pronostico(nombre):
    lunes, azar, filas = date(2022, 9, 5), np.random.default_rng(1), _al_azar()
    revueltas = [f if f[4] < lunes else (*f[:3], float(azar.lognormal(3, 2)), f[4]) for f in filas]
    modelo = {nombre: bases.BASES[nombre]}
    q, referencia, fallas = banco.corre(Tabla(filas), lunes, modelo, PREGUNTA)
    q2, referencia2, _ = banco.corre(Tabla(revueltas), lunes, modelo, PREGUNTA)
    assert not fallas and np.isfinite(q).all()
    assert np.array_equal(q, q2) and np.array_equal(referencia, referencia2)


@pytest.mark.parametrize("punto", [bases._ultimo, bases._dia, bases._un_anio_antes, bases._de_la_epoca])
def test_el_error_de_antes_tampoco_se_mide_con_datos_de_despues(punto):
    y = np.cumsum(np.random.default_rng(5).normal(size=200))
    despues = y.copy()
    despues[151:] = 99
    for salto in (1, 4):
        antes, luego = (punto(bases.Historia(x, x, x), salto)[:151] for x in (y, despues))
        assert np.isfinite(antes[60:]).all() and np.array_equal(antes, luego, equal_nan=True)


def _dias(lunes: date, valores, serie: str = PAPA[0], publicado=UN_DIA) -> list[tuple]:
    return [(serie, "lima-mayor", lunes + n * UN_DIA, float(v), lunes + n * UN_DIA + publicado) for n, v in enumerate(valores) if v is not None]


def test_lo_publicado_el_mismo_lunes_todavia_no_se_sabe():
    lunes = date(2022, 5, 9)
    antes = _dias(lunes - timedelta(weeks=1), [2, 2, 2, 8])
    tarde = [(*f[:4], lunes) if f[3] == 8 else f for f in antes]
    vispera = [(*f[:4], lunes - UN_DIA) if f[3] == 8 else f for f in antes]
    assert Tabla(tarde).vista(lunes).de(*PAPA)[-1] == 2
    assert Tabla(vispera).vista(lunes).de(*PAPA)[-1] == 3.5  # (2 + 2 + 2 + 8) / 4


def test_de_un_dato_corregido_vale_la_ultima_version_que_ya_se_conocia():
    lunes, dia = date(2022, 5, 9), date(2022, 5, 2)
    filas = [("combustible.diesel", "12", dia, 10.0, date(2022, 5, 3)), ("combustible.diesel", "12", dia, 11.0, date(2022, 5, 6)),
             ("combustible.diesel", "12", dia, 99.0, date(2022, 5, 12))]
    assert Tabla(filas).vista(lunes).de("combustible.diesel", "12")[-1] == 11
    assert Tabla(filas).vista(lunes + timedelta(weeks=1)).de("combustible.diesel", "12")[0] == 99


def test_lo_que_se_mira_tiene_en_cada_semana_los_dias_que_hoy_se_conocen():
    # Publicado dos días después: el lunes 16 se conoce hasta el viernes 13 (el dato del sábado sale ese lunes).
    filas = [*_dias(date(2022, 5, 2), [1, 1, 1, 1, 1, 7], publicado=2 * UN_DIA), *_dias(date(2022, 5, 9), [2, 2, 2, 2, 2, 9], publicado=2 * UN_DIA)]
    vista = Tabla(filas).vista(date(2022, 5, 16))
    assert list(vista.de(*PAPA)) == [2, 2]  # la primera entera: (5 · 1 + 7) / 6
    assert list(vista.como_hoy(*PAPA)) == [1, 2]
    assert list(np.exp(bases.historia_de(vista, *PAPA).dia)) == pytest.approx([1, 2])


def test_si_de_la_ultima_semana_se_sabe_muy_poco_se_mira_desde_la_anterior_entera():
    filas = [*_dias(date(2022, 5, 2), [1, 1, 1, 1, 1, 7]), *_dias(date(2022, 5, 9), [5, 5])]
    vista = Tabla(filas).vista(date(2022, 5, 16))
    for serie in (vista.de(*PAPA), vista.como_hoy(*PAPA)):
        assert serie[0] == 2 and np.isnan(serie[1])


def test_el_ingreso_a_medias_se_completa_igual_en_toda_la_historia():
    # Cada semana entra 60, 30 y 10 por ciento; de la última se conocen dos días. Con esos dos (90 %) hay que llegar al mismo total de siempre.
    ingreso = ("ingreso.papa", "lima-mayor")
    filas = [f for n in range(3) for f in _dias(date(2022, 5, 2) + timedelta(weeks=n), [60, 30, 10, 0, 0, 0, 0], ingreso[0])]
    vista = Tabla([*filas, *_dias(date(2022, 5, 23), [120, 60], ingreso[0])]).vista(date(2022, 5, 30))
    assert vista.de(*ingreso) == pytest.approx([100, 100, 100, 200])
    assert vista.como_hoy(*ingreso)[1:] == pytest.approx([100, 100, 200])  # la primera no tiene semanas anteriores con que completarse


# --- El examen sellado -----------------------------------------------------------------------------------------------------

def test_para_elegir_no_se_lee_ni_se_pronostica_el_examen():
    filas = _al_azar(hasta=date(2025, 1, 1))
    t = Tabla(filas)
    assert ULTIMO_LIBRE == date(2023, 12, 25) and SELLADO == date(2024, 1, 22)
    assert date.fromordinal(int(t.dia.max())) == SELLADO - UN_DIA
    assert banco.origenes(banco.DESDE)[-1] == ULTIMO_LIBRE and len(banco.origenes(banco.DESDE)) == 104
    t.vista(ULTIMO_LIBRE)
    with pytest.raises(DatosNoSirven, match="examen sellado"):
        t.vista(date(2024, 1, 1))
    Tabla(filas, Uso.EXAMEN).vista(date(2024, 1, 1))


def test_una_tabla_para_publicar_pronostica_y_no_pone_notas():
    t = Tabla(_al_azar(hasta=date(2025, 1, 1)), Uso.PUBLICAR)
    c = banco.repite(t, bases.BASES, [date(2024, 12, 2)], PREGUNTA)
    assert np.isfinite(c.cuantiles).all()
    with pytest.raises(DatosNoSirven, match="dejaría ver el examen"):
        banco.pon_notas(c, t)


# --- Las reglas simples ----------------------------------------------------------------------------------------------------

def _pregunta(tabla: Tabla, nombre: str, lunes: date, *objetivos) -> "np.ndarray":
    return bases.BASES[nombre](tabla.vista(lunes), bases.Pregunta(objetivos))


def test_repetir_el_ultimo_da_el_ultimo_y_un_rango_que_se_abre():
    t, lunes = Tabla(_al_azar()), date(2023, 3, 6)
    q = _pregunta(t, "ultimo", lunes, PAPA)[0]
    assert np.allclose(q[:, 9], t.vista(lunes).de(*PAPA)[-1])
    ancho = q[:, 17] / q[:, 1]
    assert (np.diff(ancho) > 0).all()


def test_con_un_anio_que_se_repite_igual_la_regla_estacional_acierta():
    lunes = lunes_entre(date(2019, 1, 1), date(2023, 6, 5))
    filas = [f for n, x in enumerate(lunes) for f in _dias(x, [3 + math.sin(2 * math.pi * n / 52)] * 6)]
    q = _pregunta(Tabla(filas), "estacional", lunes[-1], PAPA)[0]
    n = len(lunes) - 1
    assert np.allclose(q[:, 9], [3 + math.sin(2 * math.pi * (n + h) / 52) for h in range(4)])


def test_una_correccion_a_la_baja_vale_aunque_venga_antes_en_el_archivo():
    dia = date(2022, 5, 2)
    filas = [("combustible.diesel", "12", dia, 8.0, date(2022, 5, 6)), ("combustible.diesel", "12", dia, 10.0, date(2022, 5, 3))]
    assert Tabla(filas).vista(date(2022, 5, 9)).de("combustible.diesel", "12")[-1] == 8


def test_si_la_fuente_se_atrasa_una_semana_el_rango_es_el_de_una_semana_mas():
    lunes, filas = date(2023, 3, 6), _al_azar()
    corte = lunes - timedelta(weeks=1)
    hasta_ahi = Tabla([f for f in filas if f[4] < corte])
    atrasada, al_dia = (_pregunta(hasta_ahi, "ultimo", x, PAPA)[0] for x in (lunes, corte))
    assert np.allclose(atrasada[:3], al_dia[1:])


def test_una_semana_sin_toneladas_no_detiene_las_que_siguen_y_un_precio_en_cero_si():
    lunes = [date(2021, 1, 4) + timedelta(weeks=n) for n in range(60)]
    def tabla(serie):
        return Tabla([f for n, x in enumerate(lunes) for f in _dias(x, [0 if n == 30 else 10 + n % 3] * 7, serie)])
    ingreso = bases.Pregunta((("ingreso.papa", "lima-mayor"),))
    assert np.isfinite(bases.BASES["ultimo"](tabla("ingreso.papa").vista(date(2022, 2, 28)), ingreso)).all()
    with pytest.raises(DatosNoSirven, match="mayor que cero"):
        bases.BASES["ultimo"](tabla(PAPA[0]).vista(date(2022, 2, 28)), bases.Pregunta((PAPA,)))


# --- Las notas -------------------------------------------------------------------------------------------------------------

def test_la_perdida_a_mano():
    q = np.array([1.0] * 19)
    # Pasó 2: cada cuantil t se quedó corto en 1 y paga t. La media de los siete que llevan nota es 0,5.
    assert notas.perdida(q, np.array(2.0)) == pytest.approx((0.05 + 0.10 + 0.25 + 0.50 + 0.75 + 0.90 + 0.95) / 7)
    # Pasó 0: cada uno se pasó en 1 y paga 1 - t.
    assert notas.perdida(q * 1.0, np.array(0.0)) == pytest.approx(0.5)
    asimetrico = np.linspace(0, 1.8, 19)  # el de 5 % en 0, el de 95 % en 1,8
    # Pasó 1,8: 0,05·1,8 + 0,1·1,7 + 0,25·1,4 + 0,5·0,9 + 0,75·0,4 + 0,9·0,1 + 0
    assert notas.perdida(asimetrico, np.array(1.8)) == pytest.approx((0.09 + 0.17 + 0.35 + 0.45 + 0.30 + 0.09) / 7)


def test_el_borde_del_rango_cuenta_como_dentro():
    q = np.arange(1.0, 20.0)  # el de 10 % es 2 y el de 90 %, 18
    assert [float(notas.dentro(q, np.array(x), 0.8)) for x in (1.99, 2, 18, 18.01)] == [0, 1, 1, 0]


def test_una_ventaja_solo_cuenta_las_semanas_con_nota_de_los_dos():
    azar = np.random.default_rng(4)
    modelo, rival = azar.uniform(1, 2, 60), azar.uniform(2, 3, 60)
    con_huecos, con_huecos_rival = modelo.copy(), rival.copy()
    con_huecos[:10], con_huecos_rival[50:] = np.nan, np.nan
    assert notas.ventaja(con_huecos, con_huecos_rival) == notas.ventaja(modelo[10:50], rival[10:50])


def test_si_las_semanas_vecinas_fallan_juntas_el_rango_de_la_ventaja_es_mas_ancho():
    # Cincuenta rachas de ocho semanas iguales son cincuenta casos y no 400: con bloques de ocho que caen donde sea, el rango es √(8 · 2/3) = 2,3 veces
    # el de las mismas semanas barajadas. De a una semana saldría igual.
    azar = np.random.default_rng(4)
    rachas = np.repeat(azar.uniform(0.5, 1.5, 50), 8)
    juntas, barajadas = (notas.ventaja(x, np.ones(400)) for x in (rachas, azar.permutation(rachas)))
    assert (juntas.ls95 - juntas.li95) > 1.7 * (barajadas.ls95 - barajadas.li95)


def test_a_una_serie_que_salta_al_azar_cada_lunes_nadie_le_gana_a_repetir_el_ultimo(tmp_path):
    t = Tabla(_al_azar(salta_cada=7))
    c = banco.repite(t, bases.BASES, ORIGENES, PREGUNTA)
    filas = banco.resultados(c, t, "ultimo", _registro(tmp_path))
    assert filas[0].modelo in ("ultimo", "ultimo-dia") and filas[0].perdida == pytest.approx(filas[1].perdida) and not c.fallas
    assert 0.70 <= filas[0].en80 <= 0.90


def test_si_el_precio_cambia_cada_dia_el_ultimo_dia_le_gana_a_la_ultima_semana(tmp_path):
    t = Tabla(_al_azar())
    c = banco.repite(t, bases.BASES, ORIGENES, PREGUNTA)
    filas = {f.modelo: f for f in banco.resultados(c, t, "ultimo", _registro(tmp_path))}
    assert filas["ultimo-dia"].ventaja.li95 > 0


def test_el_promedio_es_la_media_de_los_cuantiles_y_falta_donde_falta_uno():
    c = banco.repite(Tabla(_al_azar()), bases.BASES, banco.origenes()[:2], PREGUNTA)
    c.cuantiles[0, 1] = np.nan
    q = banco.promedia(c, "dos", ["ultimo", "epoca"]).cuantiles
    assert q.shape[0] == len(bases.BASES) + 1 and np.isnan(q[-1, 1]).all()
    callo = c._replace(fallas=[banco.Falla("epoca", c.origenes[1], "falta un año")])
    assert [f.origen for f in banco.promedia(callo, "dos", ["ultimo", "epoca"]).fallas if f.modelo == "dos"] == [c.origenes[1]], "si le falta uno, la media también falló"
    assert [f.modelo for f in banco.promedia(callo, "una", ["ultimo"]).fallas] == ["epoca"]
    assert q[-1, 0, 1, 2, 3] == pytest.approx((q[0, 0, 1, 2, 3] + q[list(bases.BASES).index("epoca"), 0, 1, 2, 3]) / 2)


def _calla(vista, p):
    raise ValueError("falta la lluvia de Junín")


def _cruza(vista, p):
    return np.ones((2, 4, 19)) * np.arange(19, 0, -1)


def _menos_en_marzo(vista, p):
    return _calla(vista, p) if vista.origen.month == 3 else np.sqrt(bases.BASES["ultimo"](vista, p))


def _corrida_con_fallas():
    t = Tabla(_al_azar())
    return t, banco.repite(t, {"ultimo": bases.BASES["ultimo"], "a-veces": _menos_en_marzo}, ORIGENES, PREGUNTA)


def test_un_modelo_que_calla_lleva_el_pronostico_del_rival_y_no_le_quita_fechas_a_nadie(tmp_path):
    t, c = _corrida_con_fallas()
    en_marzo = np.array([o.month == 3 for o in c.origenes])
    assert [(f.modelo, f.motivo) for f in c.fallas] == [("a-veces", "ValueError: falta la lluvia de Junín")] * int(en_marzo.sum())
    solo = banco.pon_notas(banco.repite(t, {"ultimo": bases.BASES["ultimo"]}, ORIGENES, PREGUNTA), t).perdida[0]
    rival, a_veces = banco.pon_notas(banco.suple(c, "ultimo"), t).perdida
    assert np.array_equal(rival, solo, equal_nan=True)
    assert np.array_equal(a_veces[en_marzo], rival[en_marzo], equal_nan=True) and not np.array_equal(a_veces, rival, equal_nan=True)


def test_sin_suplir_a_quien_callo_no_hay_notas_y_un_rival_que_calla_se_dice():
    t, c = _corrida_con_fallas()
    with pytest.raises(DatosNoSirven, match="suple"):
        banco.pon_notas(c, t)
    with pytest.raises(DatosNoSirven, match="tampoco respondió.*Junín"):
        banco.suple(c, "a-veces")


def test_ver_las_notas_las_deja_escritas_con_casos_y_fallas(tmp_path):
    t, c = _corrida_con_fallas()
    banco.resultados(banco.suple(c, "ultimo"), t, "ultimo", _registro(tmp_path))
    escritas = [(x["quien"], x["modelo"], x["casos"], x["fallas"]) for x in banco.intentos(tmp_path / "intentos")]
    callo = str(sum(o.month == 3 for o in ORIGENES))
    assert sorted(escritas) == [("prueba", "a-veces", "832", callo), ("prueba", "ultimo", "832", "0")]  # 104 lunes · 2 alimentos · 4 semanas


def test_ocho_que_anotan_a_la_vez_no_se_borran_entre_si_ni_tocan_lo_que_ya_estaba(tmp_path):
    carpeta, fila = tmp_path / "intentos", banco.Fila("ets", 0.05, "ultimo", None, 0.5, 0.8, 0.9, 10, 0)
    carpeta.mkdir()
    (carpeta / "0-viejo.csv").write_text("fecha,quien,otra\n2026-12-30,otro,x\n", encoding="utf-8")
    with ThreadPoolExecutor(8) as grupo:
        list(grupo.map(lambda _: banco._anota(_registro(tmp_path), [fila], 104), range(60)))
    escritas = banco.intentos(carpeta)
    assert len(escritas) == 61 and escritas[0] == {"fecha": "2026-12-30", "quien": "otro", "otra": "x"}


def test_el_que_corrige_su_rango_se_mide_con_el_rival_corregido_igual(tmp_path):
    t = Tabla(_al_azar())
    c = banco.repite(t, {n: bases.BASES[n] for n in ("ultimo-dia", "reciente")}, banco.origenes(), PREGUNTA)
    filas = banco.resultados(banco.desde(banco.une(c, rango.que_corrige(c, t))), t, "ultimo-dia", _registro(tmp_path))
    assert {f.modelo: f.contra for f in filas} == {"ultimo-dia": "ultimo-dia", "reciente": "ultimo-dia", "ultimo-dia+corrige": "ultimo-dia+corrige", "reciente+corrige": "ultimo-dia+corrige"}


def test_no_se_juntan_corridas_de_otros_lunes():
    t = Tabla(_al_azar())
    una, otra = (banco.repite(t, {"ultimo": bases.BASES["ultimo"]}, x, PREGUNTA) for x in (ORIGENES[:3], ORIGENES[1:4]))
    assert banco.une(una, una).cuantiles.shape[0] == 2
    with pytest.raises(DatosNoSirven, match="no se puede comparar"):
        banco.une(una, otra)


# --- El ancho de los rangos ------------------------------------------------------------------------------------------------

def _angosto(vista, p):
    """La regla de siempre con el rango a la mitad."""
    q = np.log(bases.BASES["ultimo"](vista, p))
    return np.exp(q[..., 9:10] + (q - q[..., 9:10]) / 2)


def _con_rango(*modelos):
    t = Tabla(_al_azar(salta_cada=7))
    c = banco.repite(t, {n: m for n, m in modelos}, banco.origenes(), PREGUNTA)
    return t, c, rango.que_corrige(c, t)


def test_un_rango_a_la_mitad_se_va_abriendo_y_la_mediana_no_se_mueve():
    t, c, a = _con_rango(("angosto", _angosto))
    assert np.allclose(a.cuantiles[..., 9], c.cuantiles[..., 9]) and np.allclose(a.cuantiles[:, 0], c.cuantiles[:, 0], rtol=1e-12)  # al principio no hay fallas que mirar
    crudo, corregido = (np.nanmean(banco.pon_notas(x, t).en80[0, -52:]) for x in (c, a))
    assert crudo < 0.55 and 0.70 < corregido < 0.90


def test_el_primer_paso_a_mano():
    t, c, a = _con_rango(("angosto", _angosto))
    # El tercer lunes ya se conoce entera la semana del primero a una semana: dos alimentos, así que fallan 0, 1 o 2.
    y = banco.lo_que_paso(t.verdad(), c.origenes[:1], PREGUNTA)[0, :, 0]
    fallan = np.mean([not (q[1] <= v <= q[17]) for q, v in zip(c.cuantiles[0, 0, :, 0], y)])
    ancho = np.log(a.cuantiles[0, 2, 0, 0, 17] / a.cuantiles[0, 2, 0, 0, 9]) / np.log(c.cuantiles[0, 2, 0, 0, 17] / c.cuantiles[0, 2, 0, 0, 9])
    assert ancho == pytest.approx(math.exp(0.10 * (fallan - 0.2)))
    assert np.allclose(a.cuantiles[0, :2, :, 0], c.cuantiles[0, :2, :, 0]) and np.allclose(a.cuantiles[0, :5, :, 3], c.cuantiles[0, :5, :, 3])  # a cuatro semanas, el sexto


def test_el_ancho_no_usa_fallas_que_ese_lunes_no_se_conocian():
    lunes, azar, filas = date(2022, 9, 5), np.random.default_rng(1), _al_azar()
    revueltas = [f if f[4] < lunes else (*f[:3], float(azar.lognormal(3, 2)), f[4]) for f in filas]
    fechas = [o for o in banco.origenes() if o <= lunes]
    a, b = (rango.que_corrige(banco.repite(Tabla(x), {"ultimo": bases.BASES["ultimo"]}, fechas, PREGUNTA), Tabla(x)).cuantiles[:, -1] for x in (filas, revueltas))
    assert np.array_equal(a, b)


def test_el_rango_reciente_sigue_lo_que_cada_alimento_se_mueve_ahora():
    """Dos precios inventados: uno se mueve tres veces más desde 2022 y el otro igual que siempre."""
    def ancho(agita):
        filas = [(s, lugar, d, v ** (agita if s == PAPA[0] else 1) if d >= date(2022, 1, 3) else v, pub) for s, lugar, d, v, pub in _parejas()]
        q = bases.BASES["reciente"](Tabla(filas).vista(date(2023, 6, 5)), PREGUNTA)
        return np.log(q[:, 0, 17] / q[:, 0, 1])
    agitado, igual = ancho(3) / ancho(1)
    assert 2.2 < agitado < 3.5 and 0.8 < igual < 1.6


def test_el_rango_reciente_no_confunde_una_epoca_movida_con_sorpresas():
    """Dos años y medio diez veces más movidos que los otros dos y medio, sin sorpresas dentro de cada época: cada una en su tamaño es una campana."""
    azar, primero = np.random.default_rng(8), date(2018, 12, 31)
    pasos = azar.normal(0, 0.005, 260) * np.where(np.arange(260) < 130, 10, 1)
    filas = [f for n, x in enumerate(np.exp(np.cumsum(pasos))) for f in _dias(primero + timedelta(weeks=n), [x] * 6)]
    q = np.log(bases.BASES["reciente"](Tabla(filas).vista(primero + timedelta(weeks=260)), bases.Pregunta((PAPA,)))[0, 0])
    # El de 95 entre el de 75: en una campana, 1,64 / 0,67 = 2,4, y algo más por las semanas de cambio de época. Mezclando las dos pasa de 8.
    assert 2 < (q[18] - q[9]) / (q[14] - q[9]) < 5


def _parejas():
    """Como ``_al_azar``, y el 3 de enero de 2022 los dos pasan por 1: elevarlos a 3 desde ahí triplica sus movimientos sin dar un salto."""
    filas = _al_azar()
    ahi = {f[0]: f[3] for f in filas if f[2] == date(2022, 1, 3)}
    return [(s, lugar, d, v / ahi[s], pub) for s, lugar, d, v, pub in filas]


# --- La escala no importa --------------------------------------------------------------------------------------------------

def _modelos_propios():
    from enso.cadenas.pronostico_lineal import lineal
    from enso.cadenas.pronostico_var import var
    return {**bases.BASES, "lineal": lineal("PI"), "var": var("PI")}


@pytest.mark.parametrize("nombre", ["ultimo", "ultimo-dia", "reciente", "estacional", "epoca", "suaviza", "lineal", "var"])
def test_una_serie_por_tres_da_el_pronostico_por_tres(nombre):
    """El índice se empalma cada año y toda la serie cambia de nivel con datos de después: nada puede depender de él."""
    filas = _mercado()
    por_tres = [(*f[:3], f[3] * (3 if f[0] == PAPA[0] else 1), f[4]) for f in filas]
    q, q3 = (_modelos_propios()[nombre](Tabla(x).vista(date(2022, 9, 5)), PREGUNTA) for x in (filas, por_tres))
    assert np.allclose(q3[0], 3 * q[0], rtol=1e-7) and np.allclose(q3[1], q[1], rtol=1e-7)


def test_un_alimento_que_se_mueve_el_doble_aprende_igual_y_se_pronostica_al_doble():
    """Sin dividir entre lo que suele moverse cada uno, el limón mandaría en lo que se aprende para el huevo."""
    from enso.cadenas.pronostico_lineal import lineal
    filas, lunes = _mercado(0.5), date(2022, 9, 5)
    al_doble = [(*f[:3], f[3] ** (2 if f[0] == PAPA[0] else 1), f[4]) for f in filas]
    def cambio(x):
        vista = Tabla(x).vista(lunes)
        return np.log(lineal("PI")(vista, PREGUNTA)) - np.array([bases.historia_de(vista, *o).dia[-1] for o in PREGUNTA.objetivos])[:, None, None]
    antes, despues = cambio(filas), cambio(al_doble)
    # Los días de una semana se promedian en soles y no en logaritmo: por eso es «casi» el doble.
    assert np.allclose(despues[0], 2 * antes[0], atol=0.01) and np.allclose(despues[1], antes[1], atol=0.01) and np.abs(antes[0]).max() > 0.05


def _mercado(empuje: float = 0.0, alimentos: int = 8) -> list[tuple]:
    """Sintético: precios que caminan al azar y toneladas que van y vuelven. Con ``empuje``, si esta semana llega menos, la próxima el precio sube."""
    azar, filas, primero = np.random.default_rng(1), [], date(2018, 12, 31)
    nombres = ["papa", "limon", *(f"otro-{n}" for n in range(alimentos - 2))]
    for a in nombres:
        llega, x = 0.0, 0.0
        for semana in range(265):
            antes, llega = llega, 0.6 * llega + azar.normal(0, 0.15)
            for d in range(7):
                dia = primero + timedelta(days=7 * semana + d)
                x += azar.normal(0, 0.02) - empuje * antes / 7
                filas.append((f"precio-mayor.{a}", "lima-mayor", dia, float(np.exp(x)), dia + UN_DIA))
                filas.append((f"ingreso.{a}", "lima-mayor", dia, float(100 * np.exp(llega + azar.normal(0, 0.05))), dia + 2 * UN_DIA))
    return filas


def test_la_regresion_encuentra_un_empuje_que_hay_y_no_inventa_uno_que_no():
    from enso.cadenas.pronostico_lineal import lineal
    modelos = {"ultimo-dia": bases.BASES["ultimo-dia"], "P": lineal("P"), "PI": lineal("PI")}
    def perdidas(empuje):
        t = Tabla(_mercado(empuje))
        return np.nanmean(banco.pon_notas(banco.repite(t, modelos, ORIGENES[::4], PREGUNTA), t).perdida, axis=(1, 2, 3))
    con, sin = perdidas(0.5), perdidas(0.0)
    assert con[2] < 0.85 * con[1] and con[2] < 0.85 * con[0]
    assert sin[2] > 0.97 * sin[0] and sin[1] > 0.97 * sin[0]


def test_en_varios_procesos_sale_lo_mismo():
    t, fechas = Tabla(_al_azar()), banco.origenes()[:5]
    uno, dos = (banco.repite(t, {"ultimo": bases.BASES["ultimo"]}, fechas, PREGUNTA, procesos=n) for n in (1, 2))
    assert np.array_equal(uno.cuantiles, dos.cuantiles) and np.array_equal(uno.referencia, dos.referencia)


def test_unos_cuantiles_cruzados_no_se_acomodan():
    _, _, fallas = banco.corre(Tabla(_al_azar()), date(2022, 9, 5), {"cruza": _cruza}, PREGUNTA)
    assert "cruzados" in fallas[0].motivo


def test_el_detalle_basta_para_volver_a_sacar_la_nota(tmp_path):
    t = Tabla(_al_azar())
    c = banco.repite(t, {"ultimo": bases.BASES["ultimo"]}, ORIGENES[:3], PREGUNTA)
    banco.guarda_detalle(tmp_path / "d.csv", c, t)
    filas = list(csv.DictReader(open(tmp_path / "d.csv", encoding="utf-8")))
    assert len(filas) == 3 * 2 * 4

    def nota(f):
        ref, real = float(f["referencia"]), float(f["real"])
        partes = [(t, (real - float(f[f"p{round(t * 100):02d}"])) / ref) for t in (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)]
        return sum(t * d if d > 0 else (t - 1) * d for t, d in partes) / 7

    assert sum(map(nota, filas)) / len(filas) == pytest.approx(np.nanmean(banco.pon_notas(c, t).perdida), rel=1e-4)


# --- Leer los archivos -----------------------------------------------------------------------------------------------------

def _archivo(carpeta, texto: str):
    ruta = carpeta / "x.csv.gz"
    ruta.write_bytes(gzip.compress(("serie,lugar,fecha,valor,publicado\n" + texto).encode()))
    return ruta


@pytest.mark.parametrize("texto, dice", [
    ("a.b,12,2022-01-03,,2022-01-04\n", "línea 2"),
    ("a.b,12,2022-01-03,nan,2022-01-04\n", "no lleva fila"),
    ("a.b,12,2022-01-03,1,2022-01-02\n", "dejaría ver el futuro"),
    ("a.b,12,2022-01-03,1,2022-01-04\na.b,12,2022-01-03,2,2022-01-04\n", "repiten"),
    ("a.b,12,2024-01-22,1,2024-01-23\n", "no quedó ninguna fila"),
])
def test_un_archivo_que_no_sirve_dice_por_que(tmp_path, texto, dice):
    with pytest.raises(DatosNoSirven, match=dice):
        lee([_archivo(tmp_path, texto)])


@pytest.mark.parametrize("serie, hasta, cuenta", [("ingreso.papa", 6, False), ("ingreso.papa", 7, True), ("precio-mayor.papa", 5, False), ("precio-mayor.papa", 6, True)])
def test_una_semana_sin_terminar_no_pone_nota(serie, hasta, cuenta):
    """Con sábado pero sin domingo, las toneladas alcanzaban el mínimo y se completaban: eso es una estimación, no lo que pasó. Un precio cierra el sábado."""
    primero = date(2023, 1, 2)
    filas = [f for n in range(8) for f in _dias(primero + timedelta(weeks=n), [3.0] * 7, serie=serie)] + _dias(primero + timedelta(weeks=8), [9.0] * hasta, serie=serie)
    y = Tabla(filas).verdad().de(serie, "lima-mayor")
    assert np.isfinite(y[:8]).all() and bool(np.isfinite(y[8])) is cuenta


def test_otras_columnas_no_se_adivinan(tmp_path):
    ruta = tmp_path / "x.csv"
    ruta.write_text("serie,lugar,fecha,valor\na,b,2022-01-03,1\n", encoding="utf-8")
    with pytest.raises(DatosNoSirven, match="se esperaban"):
        lee([ruta])
