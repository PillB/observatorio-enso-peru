"""La red que se promedia con los árboles: que calcule lo mismo que cuando se ajustó, en su celda y a su hora, y que no diga absurdos."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("h5py")

from enso.tormentas import ciclo, documento, goes, malla, modelo, rasgos, red  # noqa: E402

FORMA = (malla.FILAS, malla.COLUMNAS)
Y, X = np.mgrid[:FORMA[0], :FORMA[1]].astype(np.float32)
HORA = datetime(2026, 12, 20, 21, tzinfo=timezone.utc)


def pesos_al_azar(semilla: int = 0) -> red.Red:
    azar = np.random.default_rng(semilla)
    return red.Red({k: (azar.normal(size=f) * 0.05).astype(np.float32) for k, f in red._formas().items()})


def test_da_lo_mismo_que_la_red_con_que_se_ajusta():
    """La referencia es torch: cualquier paso distinto (el borde, la norma, el paso al doble) movería el pronóstico sin avisar."""
    torch = pytest.importorskip("torch")
    pytest.importorskip("sklearn")
    from tools import tormentas_rivales as rivales

    torch.manual_seed(3)
    suya = rivales.u_net(red.CANALES + red.FIJOS).eval()
    x = np.random.default_rng(0).normal(size=(red.CANALES + red.FIJOS, 48, 32)).astype(np.float32)
    with torch.no_grad():
        espera = suya(torch.from_numpy(x[None]))[0].numpy()
    nuestra = red.Red({k: v.numpy() for k, v in suya.state_dict().items()})
    assert espera.std() > 0.05
    np.testing.assert_allclose(nuestra.logitos(x), espera, atol=1e-4)


#: Lo que torch 2.16 da con cada una de las redes publicadas en cuatro celdas, dos de ellas en el borde. Si se vuelven a ajustar, se sacan otra vez.
CON_TORCH = [[-3.508, -2.972, -3.498, -2.892], [-4.466, -2.259, -3.805, -1.568], [-3.701, -2.271, -3.159, -2.012]]


def test_las_redes_publicadas_dan_lo_que_dio_torch(m):
    """La de arriba se salta donde no está torch, que es el caso del CI. Esta corre en todas partes."""
    x = np.random.default_rng(0).normal(size=(red.CANALES + red.FIJOS, 48, 32)).astype(np.float32)
    dan = [[y[celda] for celda in ((0, 0, 0), (1, 20, 31), (2, 47, 5), (3, 24, 16))] for y in (r.logitos(x) for r in m.redes)]
    np.testing.assert_allclose(dan, CON_TORCH, atol=2e-3)


def test_cada_celda_del_documento_recibe_lo_de_su_lugar(monkeypatch):
    """Una red que devuelve la altura que recibe: en el documento tiene que quedar la altura de cada celda, ni corrida ni volteada."""
    altura = red.CANALES + 4
    monkeypatch.setattr(red.Red, "logitos", lambda _, x: np.repeat(x[altura:altura + 1], 4, 0))
    monkeypatch.setattr(red, "canales", lambda ventanas, celdas: np.zeros((red.CANALES, *rasgos.altura()[celdas].shape), np.float16))
    sale = red.del_documento([red.Red({})], [], HORA)
    np.testing.assert_allclose(sale[2] * 4000, documento.en_documento(rasgos.altura()), rtol=1e-4)


def test_los_campos_llegan_en_el_orden_en_que_se_ajusto():
    """Cada ventana con lo suyo y al final lo de la celda misma. En otro orden la red leería una cosa por otra, y daría un número igual."""
    def campos(v):
        valores = {n: 0.01 * (100 * v + i) for i, n in enumerate(red.CAMBIAN)} | {n: 0.01 * (900 + i) for i, n in enumerate(red.QUIETOS)}
        return {n: np.full((4, 4), x) for n, x in valores.items()}
    x = red.canales([campos(v) for v in (1, 2, 3, 4)])
    cambia, distancia = len(red.CAMBIAN), red.CAMBIAN.index("a_fuerte")
    assert x.shape == (red.CANALES, 2, 2)
    assert [x[v * cambia + distancia, 0, 0] * rasgos.LEJOS for v in range(4)] == pytest.approx([0.01 * (100 * v + distancia) for v in (1, 2, 3, 4)], rel=1e-3)
    assert x[4 * cambia + red.QUIETOS.index("aqui_a_lluvia"), 0, 0] * rasgos.LEJOS == pytest.approx(9.09, rel=1e-3)


def test_la_mezcla_es_el_promedio_en_logitos():
    p = np.array([0.5, 0.2, 0.2])
    assert modelo.mezcla(p, np.array([0.0, np.log(0.25), 0.0])) == pytest.approx([0.5, 0.2, 1 / 3])
    assert modelo.mezcla(np.array([0.0, 1.0]), np.array([-50.0, 50.0])).tolist() == [modelo.MINIMA, modelo.MAXIMA]


# --- Lo que se publica ----------------------------------------------------------------------------------------------

def nube(fila: float, columna: float, ancho: float = 6, maximo: float = 30) -> np.ndarray:
    r = maximo * np.exp(-((Y - fila) ** 2 + (X - columna) ** 2) / (2 * ancho**2))
    return np.where(r < 0.1, 0, r).astype(np.float32)


class Tiempo:
    """Un modelo del tiempo que da lo mismo en todas partes."""

    def __init__(self, **valores: float):
        self.valores = valores

    def en(self, _desde, _hasta) -> dict:
        return {k: np.full(FORMA, v, np.float32) for k, v in self.valores.items()}


AMBIENTES = {"gfs": Tiempo(cape=800, agua=45, humedad=75, lluvia=1), "ec": Tiempo(lluvia=1, cape=800, agua=45)}


@pytest.fixture(scope="module")
def m() -> modelo.Modelo:
    return modelo.cargar()


def calcula(m, lluvia, ambientes=AMBIENTES) -> np.ndarray:
    serie = lluvia if isinstance(lluvia, list) else [lluvia] * 4
    return ciclo.calcular([goes.Imagen(HORA - timedelta(minutes=10 * k), x) for k, x in zip((3, 2, 1, 0), serie)], ambientes, m).cruda


def solo_arboles(m) -> modelo.Modelo:
    return modelo.Modelo(m.bosques, m.ficha)


def test_si_falta_un_modelo_del_tiempo_quedan_los_arboles_solos(m):
    """La red se ajustó con los dos: con uno en cero daría un número que nunca se probó."""
    una = nube(150, 160)
    for faltan in ({}, {"gfs": AMBIENTES["gfs"]}, {"ec": AMBIENTES["ec"]}):
        np.testing.assert_array_equal(calcula(m, una, faltan), calcula(solo_arboles(m), una, faltan))
    assert (calcula(m, una) != calcula(solo_arboles(m), una)).any()


def test_una_celda_sin_dato_en_un_modelo_del_tiempo_no_marca_todo_el_peru(m):
    """La red reparte ese hueco por el mapa entero. Los árboles sí saben qué hacer con él."""
    class ConHueco(Tiempo):
        def en(self, desde, hasta) -> dict:
            campos = super().en(desde, hasta)
            campos["cape"][301, 200] = np.nan  # la red mira filas impares y columnas pares
            return campos
    con = {**AMBIENTES, "gfs": ConHueco(**AMBIENTES["gfs"].valores)}
    una = nube(150, 160)
    np.testing.assert_array_equal(calcula(m, una, con), calcula(solo_arboles(m), una, con))


def test_las_redes_se_promedian(monkeypatch):
    monkeypatch.setattr(red, "canales", lambda ventanas, celdas: np.ones((red.CANALES, *rasgos.altura()[celdas].shape), np.float16))
    dos = pesos_al_azar(1), pesos_al_azar(2)
    juntas, *solas = (red.del_documento(r, [], HORA) for r in (dos, dos[:1], dos[1:]))
    np.testing.assert_allclose(juntas, (solas[0] + solas[1]) / 2, atol=1e-5)
    assert np.abs(solas[0] - solas[1]).max() > 1e-3


@pytest.mark.parametrize("lat, lon, region", [(-12.0, -79.0, 0), (-5.19, -80.63, 1), (-13.52, -71.97, 2), (-3.75, -73.25, 3)])
def test_lo_que_no_depende_del_tiempo_llega_en_su_canal(lat, lon, region):
    """A las 18 UTC el reloj da seno −1 y coseno 0; a un cuarto del año, seno 1 y coseno 0. Los pesos están fijos: cambiar un canal de sitio
    cambia el pronóstico sin que nada falle."""
    f, c = malla.celda(lat, lon)
    x = red.fijos(datetime(2026, 4, 1, 18, tzinfo=timezone.utc), (slice(f, f + 1), slice(c, c + 1)))[:, 0, 0]
    assert x[:4].tolist() == [float(i == region) for i in range(4)]
    assert x[5] == pytest.approx(lat / 18, abs=0.002)
    assert x[6:].tolist() == pytest.approx([-1, 0, 1, 0], abs=0.01)


def test_a_cada_ventana_se_le_suma_lo_que_la_red_dijo_de_ella(m, monkeypatch):
    """La red apaga todas las ventanas menos la segunda: cambiadas de lugar, el aviso saldría a otra hora."""
    logitos = np.array([-50.0, 50.0, -50.0, -50.0])[:, None, None] * np.ones((4, *documento.area().shape))
    monkeypatch.setattr(modelo.Modelo, "dice", lambda *_: logitos)
    dentro = documento.en_documento(malla.peru())
    medias = [np.median(x[dentro]) for x in calcula(m, np.zeros(FORMA, np.float32))]
    assert medias[1] == len(documento.PELDANOS) - 1 and max(medias[0], medias[2], medias[3]) <= 1


def _dano(piezas: dict, cual: str) -> None:
    if cual == "falta":
        del piezas["1/entra.bias"]
    elif cual == "otra forma":
        piezas["0/entra.weight"] = piezas["0/entra.weight"][:, :-1]
    else:
        piezas["0/sale.bias"][0] = np.nan


@pytest.mark.parametrize("cual, dice", [("falta", "1/entra.bias"), ("otra forma", "0/entra.weight"), ("sin número", "0/sale.bias")])
def test_un_archivo_que_no_es_el_que_dice_la_ficha_no_se_carga(tmp_path, cual, dice):
    red.guardar([pesos_al_azar(0), pesos_al_azar(1)], tmp_path)
    assert len(red.cargar(tmp_path, 2)) == 2
    with np.load(tmp_path / "redes.npz") as z:
        piezas = {k: z[k].copy() for k in z.files}
    _dano(piezas, cual)
    np.savez(tmp_path / "redes.npz", **piezas)
    with pytest.raises(ValueError, match=dice):
        red.cargar(tmp_path, 2)


def test_la_ficha_dice_cuantas_redes_se_usan(m, tmp_path):
    assert m.ficha["redes"] == len(m.redes) == 3
    modelo.guardar(m, tmp_path)
    ficha = json.loads((tmp_path / "modelo.json").read_text(encoding="utf-8"))
    (tmp_path / "modelo.json").write_text(json.dumps(ficha | {"redes": 2}), encoding="utf-8")
    with pytest.raises(ValueError, match="redes.npz"):
        modelo.cargar.__wrapped__(tmp_path)


# --- Con qué días se ajustó cada una --------------------------------------------------------------------------------

@pytest.fixture()
def fuera() -> dict[date, int]:
    pytest.importorskip("sklearn")
    from tools import tormentas_ajuste as ajuste, tormentas_red as t

    return t.tercios(ajuste._dias("ajuste"))


def test_cada_dia_se_prueba_con_una_red_que_no_vio_ni_a_sus_vecinos(fuera):
    cuantos = np.bincount(list(fuera.values()))
    assert len(cuantos) == 3 and min(cuantos) > len(fuera) / 5
    dias = list(fuera)
    assert all(fuera[a] == fuera[b] for a, b in zip(dias, dias[1:]) if (b - a).days <= 2)


def test_que_redes_opinan_de_cada_dia(fuera):
    """El 24 de diciembre es vecino de los últimos del ajuste: solo la primera red no los vio."""
    from tools import tormentas_red as t

    assert [t.que_redes(d, fuera) for d in fuera] == [(k,) for k in fuera.values()]
    assert t.que_redes(date(2020, 1, 1), fuera) == (0, 1, 2) and t.que_redes(date(2026, 12, 24), fuera) == (0,)
    assert max(d for d in fuera if fuera[d]) < date(2026, 11, 1)


def test_las_lluvias_del_examen_se_cuentan_en_todas_las_celdas(monkeypatch, tmp_path):
    """En una muestra, la costa daba 0 de 8. Aquí se anuncian solo las que la muestra deja fuera: 7 de 10 en la tabla, y 27 de 30 en la costa entera."""
    pytest.importorskip("sklearn")
    from types import SimpleNamespace

    from tools import tormentas_ajuste as ajuste, tormentas_red as t

    def casos(parte, *carpetas):
        n = round((30 if carpetas[-1].name == "costa" else 10) * parte)
        return SimpleNamespace(y=np.ones(n), dice=np.r_[np.full(3, 0.01), np.full(n - 3, 0.9)])
    monkeypatch.setattr(ajuste, "Casos", casos)
    monkeypatch.setattr(t, "en_los_casos", lambda c, *_: np.log(c.dice / (1 - c.dice)))
    monkeypatch.setattr(ajuste, "predice_modelo", lambda c, _m, donde: np.where(donde, c.dice, np.nan))
    monkeypatch.setattr(ajuste, "con_tiempo", lambda c, p, _regiones, umbral: [int((p >= umbral).sum()), c.y.size])
    monkeypatch.setattr(ajuste, "examen", lambda c, *_: {"habilidad": c.y.size, "conTiempo": "la de la parte"})
    sale = t._examen(tmp_path, None, 1)
    assert sale["habilidad"] == 3 and sale["conTiempo"]["peru"][2] == [7, 10] and sale["conTiempo"]["costa"][2] == [27, 30]


def test_un_hueco_cuenta_lo_que_baja_sin_decirlo_y_aparte_lo_que_calla():
    pytest.importorskip("sklearn")
    from tools import tormentas_red as t

    p = {v: i for i, v in enumerate(documento.PELDANOS.tolist())}
    entero = np.array([p[15], p[20], p[40], p[40], p[40], p[60], documento.FUERA], np.uint8)
    tapado = np.array([p[0], p[10], p[25], p[20], documento.SIN_DATO, p[60], documento.FUERA], np.uint8)
    assert t.cuenta_huecos(entero, tapado).tolist() == [5, 2, 1]
    serie = t.con_hueco(np.zeros((4, 20, 30), np.float32), (3, 15), (10, 4))
    assert np.isnan(serie[0]).sum() == np.isnan(serie[3]).sum() == 40 and np.isnan(serie[2, 0, 13])


@pytest.mark.parametrize("lugar, lat, lon", [("Piura", -5.19, -80.63), ("Lima", -12.05, -77.04), ("Cusco", -13.52, -71.97), ("Iquitos", -3.75, -73.25)])
def test_una_tormenta_encima_sube_la_probabilidad_y_una_mas_fuerte_no_la_baja(m, lugar, lat, lon):
    """La red no lleva el sentido impuesto que sí llevan los árboles. En las dos primeras horas el promedio lo respeta. Más allá puede bajar, y en
    los días de prueba tuvo razón: donde ya llovía fuerte y decía de 5 a 10 % para de 3 a 6 horas después, ocurrió 6 de cada 100 veces (T1462)."""
    donde, (fila, columna) = documento.celda_de_probabilidad(lat, lon), malla.celda(lat, lon)
    seco, llueve, diluvia = (calcula(m, x)[(slice(None), *donde)].astype(int) for x in
                             (np.zeros(FORMA, np.float32), nube(fila, columna, 6, 12), nube(fila, columna, 9, 40)))
    assert (llueve[:2] >= seco[:2] + 5).all(), (lugar, seco, llueve)
    assert (diluvia[:2] >= llueve[:2]).all(), (lugar, llueve, diluvia)
