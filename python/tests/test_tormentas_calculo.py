"""Tormentas: movimiento, rasgos, seguimiento, árboles y documento, con tormentas inventadas cuya respuesta se sabe."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")

from enso.tormentas import arboles, celulas, documento, malla, modelo, movimiento, rasgos  # noqa: E402

UTC = timezone.utc
HORA = datetime(2026, 12, 24, 22, 10, tzinfo=UTC)
FORMA = (malla.FILAS, malla.COLUMNAS)
Y, X = np.mgrid[0:malla.FILAS, 0:malla.COLUMNAS]


def nube(fila: float, columna: float, ancho: float = 6, maximo: float = 30) -> np.ndarray:
    r = maximo * np.exp(-((Y - fila) ** 2 + (X - columna) ** 2) / (2 * ancho**2))
    return np.where(r < 0.1, 0, r).astype(np.float32)


def horas(n: int) -> list[datetime]:
    return [HORA - timedelta(minutes=10 * k) for k in range(n - 1, -1, -1)]


# --- Malla y región -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("nombre, lat, lon, espera", [
    ("Piura", -5.19, -80.63, "costa"), ("Chiclayo", -6.77, -79.84, "costa"), ("Lima", -12.05, -77.04, "costa"),
    ("Cusco", -13.52, -71.97, "sierra"), ("Ayacucho", -13.16, -74.22, "sierra"), ("Iquitos", -3.75, -73.25, "selva"),
    ("Puerto Maldonado", -12.59, -69.19, "selva"), ("frente a Paita", -5.0, -82.5, "mar")])
def test_cada_ciudad_cae_en_su_region(nombre, lat, lon, espera):
    assert rasgos.REGIONES[rasgos.region()[malla.celda(lat, lon)]] == espera
    assert malla.peru()[malla.celda(lat, lon)] == (espera != "mar")


def test_el_peru_de_la_malla_mide_lo_que_mide_el_peru():
    """1 285 216 km² (INEI). La máscara sale de otro dibujo: un corrimiento o un eje invertido lo cambiaría mucho."""
    area = malla.peru().sum(1) * (111.2 * malla.PASO) ** 2 * np.cos(np.radians(malla.latitudes()))
    assert area.sum() == pytest.approx(1285216, rel=0.02)
    assert not malla.peru()[malla.celda(-2.9, -79.0)] and not malla.peru()[malla.celda(-16.5, -68.15)]  # Cuenca, La Paz


# --- Movimiento -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("este, sur", [(1.5, 0), (-1.2, 0.8), (0, -1.0)])
def test_mide_hacia_donde_se_mueve_la_lluvia(este, sur):
    serie = [nube(250 + sur * k, 200 + este * k) for k in range(4)]
    v = movimiento.flujo(horas(4), serie)
    assert v[int(250 + 3 * sur), int(200 + 3 * este)] == pytest.approx((este, sur), abs=0.25)


def test_una_imagen_que_falta_no_duplica_la_velocidad():
    """Con un hueco de 20 minutos la nube avanza el doble entre imágenes, pero no va al doble de rápido."""
    h = horas(4)
    serie = [nube(250, 200 + 1.5 * k) for k in range(4)]
    v = movimiento.flujo([h[0], h[2], h[3]], [serie[0], serie[2], serie[3]])
    assert v[250, 204, 0] == pytest.approx(1.5, abs=0.25)


def test_una_tormenta_que_nace_lejos_no_es_una_que_salto():
    """Se apaga una y nace otra a 90 km en 10 minutos: serían 540 km/h."""
    v = movimiento.flujo(horas(2), [nube(250, 200), nube(250, 220)])
    assert movimiento.rapidez(v)[200:300, 150:270].max() < movimiento.VELOCIDAD_MAXIMA


def test_lo_que_viene_llega_a_donde_va_y_no_al_reves():
    """El arrastre hacia atrás se equivoca de signo con facilidad: la nube va al oeste y al norte."""
    v = np.zeros((*FORMA, 2), np.float32)
    v[...] = (-2, -1)
    movida = movimiento.arrastra(nube(250, 200), movimiento.origenes(v, 6)[5])
    assert np.unravel_index(np.argmax(movida), FORMA) == (244, 188)


# --- Rasgos ---------------------------------------------------------------------------------------------------------

def test_las_ventanas_cubren_seis_horas_sin_huecos_y_la_ultima_empieza_tres_horas_despues_de_publicar():
    bordes = [rasgos.limites(HORA, n) for n in rasgos.VENTANAS]
    assert all(a[1] == b[0] for a, b in zip(bordes, bordes[1:]))
    publicado = HORA + timedelta(minutes=rasgos.DEMORA_MIN)
    assert bordes[0][0] == publicado and bordes[-1][1] == publicado + timedelta(hours=6)
    assert bordes[rasgos.CON_TIEMPO - 1][0] - publicado == timedelta(hours=3)


def test_lo_que_llega_sube_donde_va_a_estar_y_lo_quieto_donde_esta():
    v = np.zeros((*FORMA, 2), np.float32)
    v[..., 0] = 2  # al este: 2 celdas por 10 minutos, 12 en la hora de la mitad de la primera ventana
    ahora = nube(250, 200)
    primera = next(rasgos.ventanas(ahora, ahora, v, HORA, {}))
    assert primera.campos["fuerte_10"][250, 212] == 1 and primera.campos["aqui_fuerte_10"][250, 212] < 0.5
    assert primera.campos["aqui_fuerte_10"][250, 200] == 1
    assert primera.campos["hora_local"][0, 0] == pytest.approx(18 + 10 / 60)  # 23:10 UTC son las 18:10 de Lima


def test_si_la_lluvia_crece_el_cambio_es_positivo_y_si_mengua_negativo():
    quieta = np.zeros((*FORMA, 2), np.float32)
    for antes, ahora, signo in ((10, 30, 1), (30, 10, -1)):
        w = next(rasgos.ventanas(nube(250, 200, 6, ahora), nube(250, 200, 6, antes), quieta, HORA, {}))
        assert np.sign(w.campos["cambio"][250, 200]) == signo


def test_donde_falta_la_imagen_no_se_sabe_ni_alli_ni_a_donde_va_ese_aire():
    """Un hueco de 80 celdas y viento al este: 12 celdas en la primera ventana. Al oeste del hueco sí se sabe."""
    v = np.zeros((*FORMA, 2), np.float32)
    v[..., 0] = 2
    con_hueco = np.zeros(FORMA, np.float32)
    con_hueco[210:290, 160:240] = np.nan
    w = next(rasgos.ventanas(con_hueco, con_hueco, v, HORA, {}))
    assert [bool(w.se_sabe[250, c]) for c in (150, 200, 243, 249, 262)] == [True, False, False, False, True]
    assert all(np.isfinite(x).all() for x in w.campos.values())


def test_un_hueco_chico_dentro_de_una_tormenta_no_la_parte_en_dos():
    """Se rellena con lo de alrededor (10 km): con cero, el centro de la tormenta parecería seco."""
    lluvia = nube(250, 200)
    lluvia[249:252, 199:202] = np.nan
    llena = rasgos.rellena(lluvia)
    assert llena[250, 200] > 20 and np.isfinite(llena).all()
    np.testing.assert_array_equal(llena[~np.isnan(lluvia)], lluvia[~np.isnan(lluvia)])


def test_cerca_quiere_decir_a_10_km():
    uno = np.zeros(FORMA, np.float32)
    uno[250, 200] = 9
    cerca = rasgos.maximo_cerca(uno) > 0
    lejos = np.hypot(Y - 250, X - 200)[cerca].max() * malla.KM
    assert 8 <= lejos <= rasgos.RADIO_KM and cerca[250, 202] and not cerca[250, 203]


def test_sin_lluvia_la_distancia_es_lejos_y_no_cero():
    assert (rasgos.distancia(np.zeros(FORMA, bool)) == rasgos.LEJOS).all()


# --- Tormentas ------------------------------------------------------------------------------------------------------

def seguidas(cuadros: list[np.ndarray]) -> list[celulas.Tormenta]:
    h = horas(len(cuadros))
    return celulas.tormentas(h, cuadros, movimiento.flujo(h[-4:], cuadros[-4:]))


def test_una_tormenta_que_avanza_se_sigue_y_dice_su_rumbo():
    (t,) = seguidas([nube(250, 200 - 1.2 * k) for k in range(7)])
    assert len(t.pasado) == 6 and t.rumbo == "oeste" and t.tendencia(HORA) == "estable"
    assert t.rapidez == pytest.approx(1.2 * malla.KM * 6, rel=0.2)
    assert t.dentro_de(60) == pytest.approx((250, 200 - 1.2 * 12), abs=2)


def test_una_que_muere_y_otra_que_nace_al_lado_no_son_la_misma():
    (t,) = seguidas([nube(250, 200)] * 3 + [nube(300, 260)] * 4)
    assert len(t.pasado) == 3
    assert t.tendencia(HORA) == "estable"
    (nueva,) = seguidas([nube(250, 200)] * 5 + [nube(300, 260)] * 2)
    assert nueva.tendencia(HORA) is None  # hace media hora no existía: ni crece ni se debilita


@pytest.mark.parametrize("cambio, dice", [(1.35, "crece"), (1.25, "estable"), (0.8, "estable"), (0.75, "se debilita")])
def test_crece_o_se_debilita_se_decide_en_el_borde(cambio, dice):
    t = celulas.Tormenta((0, 0), 10, 20, cambio * 100, (0, 0), [(HORA - timedelta(minutes=30), (0, 0), 100.0)])
    assert t.tendencia(HORA) == dice


def test_si_falta_la_imagen_de_hace_media_hora_se_compara_con_la_de_al_lado():
    """Hace 40 minutos llovía la mitad: crece. Si la más cercana es de hace 50, ya no dice nada de la última media hora."""
    def t(minutos):
        return celulas.Tormenta((0, 0), 10, 20, 100, (0, 0), [(HORA - timedelta(minutes=10), (0, 0), 98.0), (HORA - timedelta(minutes=minutos), (0, 0), 50.0)])
    assert (t(40).tendencia(HORA), t(50).tendencia(HORA)) == ("crece", None)


def test_una_mancha_de_cinco_celdas_es_ruido_y_una_de_seis_no():
    lluvia = np.zeros(FORMA, np.float32)
    lluvia[10, 10:15] = 9
    assert not celulas.manchas(lluvia).datos
    lluvia[10, 15] = rasgos.FUERTE  # justo en el umbral cuenta
    assert [d[1] for d in celulas.manchas(lluvia).datos.values()] == [6]


@pytest.mark.parametrize("velocidad, rumbo", [((0, -2), "norte"), ((2, 0), "este"), ((2, 2), "sureste"), ((-2, 2), "suroeste"),
                                              ((-2, -2), "noroeste"), ((0.1, 0.1), None)])
def test_el_rumbo_es_hacia_donde_va(velocidad, rumbo):
    assert celulas.Tormenta((0, 0), 6, 9, 50, velocidad).rumbo == rumbo


# --- Árboles --------------------------------------------------------------------------------------------------------

def test_los_arboles_guardados_dan_lo_mismo_que_los_ajustados():
    """La referencia es la biblioteca con que se ajustan, también con datos ausentes y justo en los umbrales."""
    ensemble = pytest.importorskip("sklearn.ensemble")
    azar = np.random.default_rng(3)
    x = np.round(azar.normal(size=(4000, 5)), 2).astype(np.float32)
    x[azar.random(x.shape) < 0.05] = np.nan
    y = (np.nan_to_num(x[:, 0]) + azar.normal(size=4000) * 0.5 > 0.6).astype(int)
    m = ensemble.HistGradientBoostingClassifier(max_iter=30, random_state=0).fit(x, y)
    bosque = arboles.de_sklearn(m)
    bosque.comprobar(5)
    en_umbral = np.repeat(bosque.nodos["umbral"][bosque.nodos["rasgo"] >= 0][:300, None], 5, 1)
    prueba = np.concatenate([x, en_umbral, np.full((1, 5), np.nan, np.float32)])
    np.testing.assert_allclose(bosque.logito(prueba), m.decision_function(prueba), atol=1e-5)


def test_un_arbol_que_da_vueltas_o_mira_un_rasgo_que_no_existe_no_se_carga():
    n = np.zeros(3, arboles.TIPO)
    n["rasgo"], n["izquierda"], n["derecha"] = [0, -1, -1], [1, 0, 0], [2, 0, 0]
    arboles.Bosque(0, np.array([0]), n).comprobar(1)
    for campo, valor in (("izquierda", 0), ("derecha", 3), ("rasgo", 1)):
        malo = n.copy()
        malo[campo][0] = valor
        with pytest.raises(ValueError, match="mal formado"):
            arboles.Bosque(0, np.array([0]), malo).comprobar(1)


# --- El modelo que se publica ---------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def m() -> modelo.Modelo:
    return modelo.cargar()


#: Hasta dónde llega cada rasgo en la prueba de abajo (los demás son proporciones, de 0 a 1).
HASTA = {"a_fuerte": 300, "a_lluvia": 300, "maximo": 40, "lluvia_50": 5, "lluvia_100": 5, "media_100": 5, "altura": 4000, "gfs_cape": 3000,
         "gfs_agua": 60, "gfs_humedad": 100, "ec_cape": 3000, "ec_agua": 60}


@pytest.mark.parametrize("juego", modelo.JUEGOS)
def test_mas_lluvia_cerca_nunca_baja_la_probabilidad(m, juego):
    """Se sube cada rasgo con sentido impuesto en 200 situaciones inventadas: ninguna curva puede ir al revés. Es lo que
    evita que un capricho del ajuste diga «menos riesgo» porque llueve más cerca o porque el modelo del tiempo da más lluvia."""
    azar = np.random.default_rng(0)
    base = {k: (azar.uniform(0, HASTA.get(k.removeprefix("aqui_"), 1), 200)).astype(np.float32) for k in modelo.sentidos(juego)}
    base["region"], base["hora_local"] = np.repeat([0, 1, 2, 3], 50).astype(np.float32), np.tile(np.arange(0, 24, 0.48), 4).astype(np.float32)
    for k, sentido in modelo.sentidos(juego).items():
        if sentido:
            sube = {**base, k: base[k] * 1.5 + 0.05}
            for numero in rasgos.VENTANAS:
                cambio = m.probabilidad(sube, numero) - m.probabilidad(base, numero)
                assert (cambio * sentido >= -1e-9).all(), (k, numero)


@pytest.mark.parametrize("en_el_examen, sale", [(54.9, "examen"), (55.0, "validacion"), (90.0, "validacion")])
def test_si_el_examen_desmiente_a_la_validacion_se_publica_el_examen(en_el_examen, sale):
    """La regla se escribió antes de dar el examen: gana el peor, no el que conviene. En el borde del intervalo todavía coinciden."""
    def filas(pct):
        return [{"desdePct": d, "vistasPct": pct if d == documento.MARCA else 1.0, "vistasRango": [55, 64], "de": pct} for d in (10, 20, 30)]
    ficha = {"conTiempo": {"peru": filas(59.3), "costa": filas(70.2)}, "examen": {"conTiempo": {"peru": filas(en_el_examen), "costa": filas(80.0)}}}
    publicado = documento._aciertos(ficha)
    assert publicado["peru"] is {"examen": ficha["examen"], "validacion": ficha}[sale]["conTiempo"]["peru"]
    assert publicado["costa"] is ficha["conTiempo"]["costa"]  # cada zona por su cuenta


def test_una_ficha_de_otro_codigo_no_se_usa(tmp_path, m):
    modelo.guardar(m, tmp_path)
    assert modelo.cargar.__wrapped__(tmp_path).ficha["version"] == m.ficha["version"]
    ficha = json.loads((tmp_path / "modelo.json").read_text(encoding="utf-8"))
    ficha["rasgos"] = dict(reversed(ficha["rasgos"].items()))  # los mismos en otro orden: cada árbol miraría otra columna
    (tmp_path / "modelo.json").write_text(json.dumps(ficha), encoding="utf-8")
    with pytest.raises(ValueError, match="volver a ajustar"):
        modelo.cargar.__wrapped__(tmp_path)


# --- Documento ------------------------------------------------------------------------------------------------------

def test_comprimir_y_descomprimir_devuelve_lo_mismo_con_tramos_largos():
    a = np.zeros((30, 40), np.uint8)
    a[3, 5:9], a[20:, :] = 255, 7  # 400 seguidas: más de un par
    np.testing.assert_array_equal(documento.descomprime(documento.comprime(a), 30, 40), a)
    with pytest.raises(ValueError, match="1200 celdas y se esperaban 1240"):
        documento.descomprime(documento.comprime(a), 31, 40)


def test_las_clases_de_lluvia_en_sus_bordes_y_sin_dato_aparte():
    lluvia = np.zeros(FORMA, np.float32)
    lluvia[25, 50:57] = [0.99, 1, 4.99, 5, 39.9, 40, np.nan]
    assert documento.clases_de_lluvia(lluvia)[0, :7].tolist() == [0, 1, 2, 3, 5, 6, documento.SIN_DATO]


def test_la_probabilidad_va_al_peldano_mas_cercano():
    p = np.array([0, 0.004, 0.006, 0.174, 0.176, 0.97])
    assert documento.en_peldanos(p).tolist() == [0, 0, 1, 15, 20, 95]


def test_un_distrito_entra_a_la_lista_desde_10_por_ciento():
    vacia = np.zeros((250, 190), np.uint8)
    donde = documento.celda_de_probabilidad(-5.197, -80.627)
    for valor, entra in ((7, False), (10, True)):
        p = vacia.copy()
        p[donde] = valor
        lista, cuentas = documento.distritos([vacia, vacia, vacia, p])
        assert ("Castilla" in [d["nombre"] for d in lista]) == entra, valor
        assert len(cuentas) == 25 and sum(c["total"] for c in cuentas.values()) == len(documento.capitales())
        assert not any(c["sinDato"] for c in cuentas.values())


def _los_que_faltan(cuentas):
    return {departamento: x["sinDato"] for departamento, x in cuentas.items() if x["sinDato"]}


def test_un_distrito_sin_dato_en_una_hora_se_cuenta_en_su_departamento_y_no_aparece_como_cero():
    vacia, hueco = np.zeros((250, 190), np.uint8), np.zeros((250, 190), np.uint8)
    donde = documento.celda_de_probabilidad(-5.197, -80.627)
    seguro = vacia.copy()
    hueco[donde], seguro[donde] = documento.SIN_DATO, 40
    aqui = sum(documento.celda_de_probabilidad(lat, lon) == donde for _, _, lat, lon in documento.capitales())
    lista, cuentas = documento.distritos([vacia, hueco, vacia, seguro])
    assert aqui >= 1 and _los_que_faltan(cuentas) == {"20": {"2": aqui}}  # Piura, y ningún otro
    assert [d["p"] for d in lista if d["nombre"] == "Castilla"] == [[0, None, 0, 40]]
    assert documento.distritos([vacia, hueco, vacia, vacia]) == ([], cuentas)
    assert _los_que_faltan(documento.distritos([vacia, vacia, hueco, hueco])[1]) == {"20": {"34": aqui}}


def test_la_correccion_no_toca_lo_que_no_se_sabe_ni_lo_de_fuera():
    veinte, treinta = (int(np.searchsorted(documento.PELDANOS, v)) for v in (20, 30))
    publicada = np.arange(len(documento.PELDANOS), dtype=np.uint8)
    publicada[veinte] = treinta
    cruda = np.array([veinte, documento.SIN_DATO, documento.FUERA], np.uint8)
    assert documento.en_porcentaje(cruda, publicada).tolist() == [30, documento.SIN_DATO, documento.FUERA]
