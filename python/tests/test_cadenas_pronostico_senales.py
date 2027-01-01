"""Cuánto ayuda cada señal, de una en una. Los datos son inventados, y cada caso dice de antemano qué señal sirve."""

from __future__ import annotations

from datetime import date, timedelta
from functools import partial
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_rivales as rivales  # noqa: E402
from enso.cadenas import pronostico_senales as senales  # noqa: E402
from enso.cadenas.pronostico_cuestiones import pregunta  # noqa: E402
from enso.cadenas.pronostico_notas import Ventaja  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Tabla, Uso  # noqa: E402

UN_DIA, SEMANA = timedelta(days=1), timedelta(weeks=1)
INICIO, SEMANAS = date(2018, 12, 31), 220
ALIMENTOS = [s.split(".")[1] for s, _ in pregunta("ingreso").objetivos]
TODOS = [*ALIMENTOS, *(f"otro-{n}" for n in range(4))]


def _filas(pega: float) -> list[tuple]:
    """Cada cierre en el camino de un alimento quita ``pega`` de lo que llega la semana siguiente. La lluvia y el diésel no le hacen nada a nadie."""
    azar, filas = np.random.default_rng(3), []
    for a in TODOS:
        cierres, llueve, fijo = azar.poisson(0.5, SEMANAS), azar.normal(0, 10, SEMANAS), azar.normal(0, 0.05, SEMANAS)
        for s in range(SEMANAS):
            lunes = INICIO + s * SEMANA
            llega = 100 * np.exp(fijo[s] - pega * cierres[s - 1] * (s > 0))
            filas += [("causa.cortes", a, lunes, float(cierres[s]), lunes + 6 * UN_DIA), ("causa.lluvia", a, lunes, llueve[s], lunes + 6 * UN_DIA)]
            filas += [x for d in range(7) for x in ((f"ingreso.{a}", "lima-mayor", lunes + d * UN_DIA, llega, lunes + (d + 1) * UN_DIA),
                                                    (f"precio-mayor.{a}", "lima-mayor", lunes + d * UN_DIA, float(np.exp(azar.normal(0, 0.05))), lunes + (d + 1) * UN_DIA))]
    filas += [("causa.diesel", "lima-mayor", INICIO + s * SEMANA, 15 + float(azar.normal()), INICIO + s * SEMANA + 6 * UN_DIA) for s in range(SEMANAS)]
    return filas


def _tabla(pega: float) -> Tabla:
    return Tabla(_filas(pega))


LUNES = [INICIO + s * SEMANA for s in range(170, 216)]
CORRIDOS = ("P", "PI", "lluvia", "cortes", "diesel", "testigo", "testigo-fino", *(f"cortes-girada{k}" for k in senales.GIROS))


@pytest.fixture(scope="module")
def hecho(tmp_path_factory):
    """Los cierres sí pegan. Corre ``lineal`` con cada señal, con el testigo y con los cierres de cada uno de los otros alimentos."""
    carpeta, filas, repite = tmp_path_factory.mktemp("senales"), _filas(0.3), banco.repite
    with pytest.MonkeyPatch.context() as parche:
        parche.setattr(rivales, "filas", lambda _: filas)
        parche.setattr(banco, "origenes", lambda: LUNES)
        parche.setattr(banco, "repite", lambda *a: repite(*a[:4], 1))
        parche.setattr(banco, "desde", lambda c: c)
        parche.setattr(senales, "FAMILIAS", {"lineal": senales.lineal})
        parche.setattr(senales, "RUIDO", {"ingreso": {"testigo": 0.2, "testigo-fino": 0.2}})
        senales.corre(carpeta, carpeta, "ingreso", [f"lineal-{j}" for j in CORRIDOS])
        salen = senales.compara(carpeta, carpeta, "ingreso", carpeta / "intentos")
        t = Tabla(filas).solo_de(pregunta("ingreso").objetivos)
        c = rivales.con_rango(rivales.lee(carpeta, "ingreso"), t, "ingreso", "lineal-P")
        propias = senales.propias(c, banco.pon_notas(c, t))
    return {a.senal: a for a in salen}, salen, banco.intentos(carpeta / "intentos"), propias


def test_solo_ayuda_la_senal_que_de_verdad_empuja(hecho, monkeypatch):
    monkeypatch.setattr(senales, "FAMILIAS", {"lineal": senales.lineal})
    assert senales.ayudan(hecho[1]) == ["cortes", "testigo", "testigo-fino"]


def test_los_cierres_de_otro_alimento_no_sirven_y_se_dice_contra_la_media_de_los_cuatro(hecho):
    """Con los de otro, el modelo pierde lo mismo que sin cierres: lo que ayuda es todo suyo."""
    suya = hecho[3]["cortes"]["lineal"]
    assert list(hecho[3]) == ["cortes"] and suya.li95 > 0.05 and suya.valor == pytest.approx(hecho[0]["cortes"].toda.valor, abs=0.02)


def test_la_senal_de_otro_es_la_media_de_los_cuatro_giros_y_con_tres_no_se_dice(monkeypatch):
    """Un giro cae en el alimento que más se le parece y pierde casi igual: solo, diría que da lo mismo de quién es la señal."""
    monkeypatch.setattr(senales, "FAMILIAS", {"lineal": senales.lineal})
    pierden = {"lineal-cortes": 0.5, **{f"lineal-cortes{senales.GIRADA}{k}": x for k, x in zip(senales.GIROS, (0.6, 1.0, 1.0, 1.4))}}

    def dice(quienes):
        c, n = SimpleNamespace(modelos=[f"{q}+propio" for q in quienes]), SimpleNamespace(perdida=np.stack([np.full((104, 5, 4), pierden[q]) for q in quienes]))
        return senales.propias(c, n)

    assert dice(list(pierden))["cortes"]["lineal"].valor == pytest.approx(0.5)
    assert dice(list(pierden)[:-1]) == {}


@pytest.mark.parametrize("con, sin", [("PI", "P"), ("lluvia", "PI"), ("cortes", "PI"), ("diesel", "PI"), ("testigo", "PI"), ("testigo-fino", "PI")])
def test_cada_senal_se_mide_contra_el_mismo_modelo_sin_ella(hecho, con, sin):
    pierde = {x["modelo"]: float(x["perdida"]) for x in hecho[2]}
    assert hecho[0]["mitad" if con == "PI" else con].toda.valor == pytest.approx(1 - pierde[f"lineal-{con}+propio"] / pierde[f"lineal-{sin}+propio"], abs=1e-4)


def test_se_ve_a_una_semana_y_no_despues(hecho):
    """El cierre de la semana que terminó pega en la que empieza, y nada más."""
    primera, *otras = (v.valor for v in hecho[0]["cortes"].semanas)
    assert primera > 0.3 and max(map(abs, otras)) < 0.05


def test_ayuda_mas_cuando_esta_encendida(hecho):
    cortes = hecho[0]["cortes"]
    assert cortes.encendida.valor > cortes.apagada.valor and 0 < cortes.casos < 0.3 * len(LUNES) * 5


def test_todo_lo_que_recibio_nota_queda_anotado(hecho):
    assert {x["modelo"] for x in hecho[2]} == {f"lineal-{j}+propio" for j in CORRIDOS}


def _dos(senal, *li, ls=(0.05, 0.05)):
    """Lo que midió cada familia: desde dónde y hasta dónde llega su intervalo."""
    return [senales.Ayuda(f, senal, v := Ventaja(0.02, x, y, 104), (v,), v, v, 9) for f, x, y in zip(senales.FAMILIAS, li, ls)]


def test_una_senal_ayuda_si_mejora_a_las_dos_familias_y_no_a_una():
    assert senales.ayudan([*_dos("lluvia", 0.001, 0.002), *_dos("cortes", 0.01, -0.001)]) == ["lluvia"]


@pytest.mark.parametrize("testigo, cortes, dice", [
    ((0.001, 0.001), _dos("cortes", 0.001, 0.001), "ayuda"), ((-0.001, 0.001), _dos("cortes", 0.001, 0.001), "ayuda"),
    ((-0.001, 0.001), _dos("cortes", -0.01, 0.001), "sin dato: la prueba tampoco vio al testigo"),
    ((0.001, 0.001), _dos("cortes", -0.01, 0.001, ls=(0.012, 0.034)), "no se ve; si ayuda, es menos de 3.4 %"),
    ((0.001, 0.001), _dos("cortes", -0.03, -0.03, ls=(-0.01, -0.02)), "empeora")])
def test_no_se_dice_que_una_senal_no_ayuda_si_la_prueba_no_vio_a_la_que_si(testigo, cortes, dice):
    """Y cuando la vio, se dice lo más que podría ayudar."""
    assert senales.veredicto([*cortes, *_dos("testigo", *testigo)], "cortes") == dice


def test_el_veredicto_sirve_tambien_para_una_senal_que_solo_tiene_otra_pregunta():
    """El mayorista es señal de lo básico y no de estas. El 1 de enero de 2027 ayudaba en las dos familias y se imprimió «no se ve»."""
    assert senales.veredicto([*_dos("mayorista", 0.01, 0.02), *_dos("testigo", 0.001, 0.001)], "mayorista") == "ayuda"


@pytest.mark.parametrize("ve, dice", [("testigo", "no se ve; si ayuda, es menos de 2.0 %"), ("testigo-fino", "sin dato: la prueba tampoco vio al testigo")])
def test_manda_el_testigo_que_se_ve_bien_y_el_fino_solo_informa(ve, dice):
    salen = [a for t in ("testigo", "testigo-fino") for a in _dos(t, *((0.001, 0.001) if t == ve else (-0.001, -0.001)))]
    assert senales.veredicto([*_dos("cortes", -0.01, 0.001, ls=(0.01, 0.02)), *salen], "cortes") == dice


def test_el_testigo_dice_lo_que_paso_despues_y_se_conoce_antes_que_la_respuesta():
    """Sin ruido, el cambio de esa semana a la media de las cuatro que siguen. Las cuatro últimas no lo tienen."""
    t = Tabla([("ingreso.papa", "lima-mayor", INICIO + (7 * s + d) * UN_DIA, 2.0 ** s, INICIO + (7 * s + d + 1) * UN_DIA) for s in range(8) for d in range(7)])
    filas = senales.testigo(t, {("ingreso.papa", "lima-mayor"): "papa"}, senales._lo_que_viene, 0.0, 11)
    assert [(f[0], f[1], f[2], f[4]) for f in filas] == [("causa.testigo", "papa", INICIO + s * SEMANA, INICIO + s * SEMANA + 6 * UN_DIA) for s in range(4)]
    assert [f[3] for f in filas] == pytest.approx([np.log((2 + 4 + 8 + 16) / 4)] * 4)


def test_el_ruido_del_testigo_va_en_veces_lo_que_se_mueve_la_respuesta():
    t, clave = _tabla(0.0), {("ingreso.papa", "lima-mayor"): "papa"}
    limpio, sucio = (np.array([f[3] for f in senales.testigo(t, clave, senales._lo_que_viene, r, 11)]) for r in (0.0, 3.0))
    assert np.std(sucio - limpio) / np.std(limpio) == pytest.approx(3.0, rel=0.15)


def test_el_testigo_solo_lo_ve_quien_lo_pide(monkeypatch):
    """Con el giro, cada señal es la de otro alimento; sin él, la tabla de siempre."""
    monkeypatch.setattr(rivales, "filas", lambda _: _filas(0.0))
    tablas = {n: senales.tabla_de(None, "ingreso", n) for n in ("lineal-cortes", "arboles-testigo-fino", "lineal-cortes-girada2")}
    assert {n: m for n, (_, m) in tablas.items()} == {"lineal-cortes": "lineal-cortes", "arboles-testigo-fino": "arboles-testigo-fino", "lineal-cortes-girada2": "lineal-cortes"}
    assert [("causa.testigo", "limon") in t.claves for t, _ in tablas.values()] == [False, True, False]
    vistas = [tablas[n][0].vista(LUNES[0]) for n in ("lineal-cortes-girada2", "lineal-cortes")]
    cinco = sorted(ALIMENTOS)
    assert np.array_equal(vistas[0].de("causa.cortes", cinco[0]), vistas[1].de("causa.cortes", cinco[2]))


def test_los_dos_testigos_van_con_sorteos_distintos(monkeypatch):
    """Con el mismo serían casi la misma señal (0,98), y uno no diría nada que no diga el otro."""
    monkeypatch.setattr(rivales, "filas", lambda _: _filas(0.0))
    v = senales.con_testigos(None, "ingreso").vista(LUNES[0])
    limon = np.array([v.de(f"causa.{t}", "limon") for t in senales.SORTEO])
    assert abs(np.corrcoef(limon[:, np.isfinite(limon).all(0)])[0, 1]) < 0.8


def test_la_tabla_del_examen_trae_lo_que_la_de_elegir_no(monkeypatch):
    """Quien valida repite una vez, con las mismas funciones, las señales que pasen."""
    tarde = ("ingreso.papa", "lima-mayor", date(2026, 3, 2), 1.0, date(2026, 3, 3))
    monkeypatch.setattr(rivales, "filas", lambda _: [*_filas(0.0), tarde])
    largos = [len(senales.tabla_de(None, "ingreso", f"lineal-{n}", uso)[0].verdad().semanas) for uso in (Uso.ELEGIR, Uso.EXAMEN) for n in ("cortes", "testigo")]
    assert largos[0] == largos[1] < largos[2] == largos[3]


def test_el_ruido_se_ajusta_con_lunes_que_no_llevan_nota():
    """Un modelo que acierta en todo contra uno que se equivoca siempre en lo mismo, y un lunes en que uno calla no cuenta."""
    p, t = pregunta("ingreso"), _tabla(0.0)
    vistos = []
    def corto(falta, vista, p):
        vistos.append(vista.origen)
        if falta and vista.origen == date(2021, 3, 1):
            raise DatosNoSirven("hoy no")
        return np.full((5, 4, len(p.niveles)), 700.0 + 350 * falta)
    assert 0.5 < senales.mejora(t, {"sin": partial(corto, True), "con": partial(corto, False)}, p, 1) < 1
    assert (min(vistos), max(vistos)) == (date(2021, 2, 1), date(2021, 12, 27)) and max(vistos) < banco.DESDE


def test_lo_parecidas_que_son_dos_senales_se_mide_como_las_mira_el_modelo():
    """Papa y cebolla suben y bajan la misma semana, pero la cebolla va además sobre una ola larga: casi iguales de una semana a otra, y nada iguales en la media de varias."""
    ola = {"papa": 0.0, "cebolla": 0.2}
    filas = [f for f in _filas(0.0) if not (f[0] == "causa.cortes" and f[1] in ola)]
    suyos = [("causa.cortes", a, INICIO + s * SEMANA, s % 2 + alto * np.sin(s / 6), INICIO + s * SEMANA + 6 * UN_DIA) for a, alto in ola.items() for s in range(SEMANAS)]
    r = sorted(senales.parecido(Tabla([*filas, *suyos]), "ingreso", "cortes"))
    assert len(r) == 10 and r[-1] > 0.9 and max(map(abs, r[:-1])) < 0.4


@pytest.mark.parametrize("ultimo, prende", [(0.0, False), (2.0, False), (4.0, True), (-4.0, True)])
def test_encendida_es_lejos_de_su_media_del_anio_para_cualquier_lado(ultimo, prende):
    """Un año con 36 semanas a 1 de la media y 16 a 3: hay que apartarse más de 3 para pasar a cuatro de cada cinco."""
    anio = [1.0, -1.0] * 18 + [3.0, -3.0] * 8
    assert senales.encendida(np.array([50.0] * 5 + anio + [ultimo, np.nan])) is prende  # lo de hace más de un año no cuenta, y un hueco tampoco


def test_cada_alimento_mira_su_ruta_y_el_diesel_es_uno_para_todos():
    lunes = LUNES[-1]
    filas = [("causa.cortes", a, INICIO + s * SEMANA, 9.0 if (a, INICIO + s * SEMANA) == ("limon", lunes - SEMANA) else float(s % 2), lunes - UN_DIA) for a in ALIMENTOS for s in range(216)]
    filas += [("causa.diesel", "lima-mayor", INICIO + s * SEMANA, 9.0 if INICIO + s * SEMANA == lunes - SEMANA else float(s % 2), lunes - UN_DIA) for s in range(216)]
    t = Tabla(filas)
    assert senales.encendidas(t, "ingreso", "cortes", [lunes]).tolist() == [[a == "limon" for a in ALIMENTOS]]
    assert senales.encendidas(t, "ingreso", "diesel", [lunes]).all()


def test_con_menos_de_un_anio_no_se_dice_que_este_encendida():
    assert senales.encendida(np.array([0.0] * 51 + [9.0])) is False


def test_cada_caso_pesa_lo_mismo_aunque_caigan_juntos_en_un_lunes():
    con, sin = np.ones((40, 2, 1)), np.ones((40, 2, 1))
    prendida = np.zeros((40, 2), bool)
    prendida[0], prendida[1, 0] = True, True
    con[0] = 0.0  # dos de los tres casos encendidos salen perfectos
    a = senales.ayuda(con, sin, prendida, "lineal", "cortes")
    assert a.encendida.valor == pytest.approx(2 / 3) and a.apagada.valor == 0 and a.toda.valor == pytest.approx(2 / 80) and a.casos == 3


def test_con_la_mitad_girada_el_precio_ve_las_toneladas_de_otro():
    t = _tabla(0.0)
    g, antes = senales.girada(t, "precio-mayor", "mitad", 1).vista(LUNES[0]), t.vista(LUNES[0])
    def de_quien(grupo, a):
        return [b for b in TODOS if np.array_equal(g.de(f"{grupo}.{a}", "lima-mayor"), antes.de(f"{grupo}.{b}", "lima-mayor"))]
    for suyos in (sorted(ALIMENTOS), sorted(set(TODOS) - set(ALIMENTOS))):  # los cinco entre ellos, y los que solo enseñan, entre ellos
        assert [de_quien("ingreso", a) for a in suyos] == [[b] for b in (*suyos[1:], suyos[0])]
    assert all(de_quien("precio-mayor", a) == [a] for a in TODOS)


@pytest.mark.parametrize("pide", [[], ["corre", "a", "b", "ingreso"], ["borra", "a", "b", "ingreso", "x"], ["corre", "a", "b", "precio-chacra", "x"]])
def test_con_otra_orden_dice_como_se_usa(capsys, pide):
    assert senales.main(pide) == 2 and "compara datos/" in capsys.readouterr().out
