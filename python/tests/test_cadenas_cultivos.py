"""Clima por provincia para los alimentos que llegan a Lima. Rejillas inventadas y cuentas a mano: nada sale a internet."""
from __future__ import annotations

import csv
import gzip
import json
import zlib

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import cultivos as prog  # noqa: E402
from enso.cadenas import cultivos_aeropuertos as aero  # noqa: E402
from enso.cadenas import cultivos_aparatos as apa  # noqa: E402
from enso.cadenas import cultivos_censo as censo  # noqa: E402
from enso.cadenas import cultivos_limites as lim  # noqa: E402
from enso.cadenas import cultivos_nasa as nasa  # noqa: E402
from enso.cadenas import cultivos_rejilla as rej  # noqa: E402
from enso.cadenas import cultivos_temperatura as temp  # noqa: E402
from enso.cadenas import cultivos_umbral as umb  # noqa: E402

D = np.datetime64


def dias(desde, n):
    return D(desde) + np.arange(n).astype("timedelta64[D]")


# --- rejilla -----------------------------------------------------------------------------------------------------------

def test_la_semana_va_de_lunes_a_domingo():
    """El 31-12-2026 es jueves: su semana empezó el lunes 28. Y el domingo 27 todavía es de la anterior."""
    assert list(rej.lunes(np.array(["2026-12-31", "2026-12-28", "2026-12-27"], "M8[D]")).astype(str)) == ["2026-12-28", "2026-12-28", "2026-12-21"]


def test_una_semana_incompleta_o_con_un_hueco_no_sale():
    """16 días desde el domingo 6: sobran el primero y los dos últimos."""
    d, x = dias("2026-12-06", 17), np.arange(17.0)
    semanas, suma = rej.por_semana(d, x, media=False)
    assert list(semanas.astype(str)) == ["2026-12-07", "2026-12-14"] and list(suma) == [28.0, 77.0]   # 1+…+7 y 8+…+14
    assert list(rej.por_semana(d, x, media=True)[1]) == [4.0, 11.0]
    x[3] = np.nan
    suma = rej.por_semana(d, x, media=False)[1]
    assert np.isnan(suma[0]) and suma[1] == 77.0
    with pytest.raises(ValueError, match="seguidos"):
        rej.por_semana(np.delete(d, 5), np.delete(x, 5), media=False)


def test_la_celda_es_la_mas_cercana_que_tiene_dato():
    """Al sur hay 0,09° y al este 0,091°, que a 12° del ecuador miden como 0,089: gana la del este."""
    lat, lon, vale = np.array([-12.0, -12.09]), np.array([-77.0, -76.909]), np.ones((2, 2), bool)
    d = rej.Distrito("150101", -12.0, -77.0)
    assert rej.celda(lat, lon, vale, d) == (0, 0)
    vale[0, 0] = False
    assert rej.celda(lat, lon, vale, d) == (0, 1)
    vale[0, 1] = False
    assert rej.celda(lat, lon, vale, d) == (1, 0)
    assert rej.celda(lat, lon, vale, rej.Distrito("150101", -14.0, -77.0)) is None


def test_la_provincia_pesa_por_hectareas():
    ds = [rej.Distrito(u, 0, 0) for u in ("150101", "150102", "150201", "150301")]
    x = np.array([[10.0, 20.0, 5.0, 7.0]])
    sale = rej.por_provincia(x, ds, {"150101": 1.0, "150102": 3.0, "150201": 2.0})
    assert {p: float(v[0]) for p, v in sale.items()} == {"1501": 17.5, "1502": 5.0}     # (10·1 + 20·3) / 4
    assert float(rej.por_provincia(x, ds, {}, iguales=True)["1501"][0]) == 15.0


def test_la_temperatura_del_valle_no_lleva_las_hectareas_de_la_sierra():
    """Abajo, 50 ha a 15 °C; arriba, 150 a 7. Toda la papa de la provincia va a 9, y la del valle, a 15. La provincia que no tiene sierra no lleva otra serie."""
    c = prog.Campo([rej.Distrito(u, 0, 0) for u in ("150801", "150804", "150201")], {"papa": {"150801": 50.0, "150804": 150.0, "150201": 80.0}}, frozenset({"150801"}))
    lunes, x = dias("2026-12-14", 1), np.array([[15.0, 7.0, 14.0]])
    sale = {(nombre, p): float(v[0]) for nombre, p, _, v, _ in prog.reparte("t", lunes, x, c, lunes, ("papa", "papa-valle"), prog.MINIMO_HA)}
    assert sale == {("t-papa", "1508"): 9, ("t-papa", "1502"): 14, ("t-papa-valle", "1508"): 15}
    assert list(prog._pesos(c, ["temperatura.minima.estimada-papa-valle"])["temperatura.minima.estimada-papa-valle"]["1508"]) == [1, 0, 0]


def test_los_valles_son_de_las_provincias_que_la_tabla_mira_asi():
    """Cada distrito con su altura y su fuente, y de cada provincia, alguno: sin ellos la ronda se quedaría sin su temperatura."""
    with open(prog.VALLES, encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
    piden = {lugar for r in lim.reglas() for lugar, altura in r.lugares.items() if altura == "valle"}
    assert {x["ubigeo"][:4] for x in filas} == piden and all(0 < int(x["metros"]) < 1700 and x["fuente"] for x in filas)


def test_lo_que_falta_no_se_escribe(tmp_path):
    f = np.array(["2026-12-14", "2026-12-21"], "M8[D]")
    assert rej.escribe(tmp_path / "x.csv.gz", [("lluvia.total.imerg", "1501", f, np.array([np.nan, 0.0]), f + np.timedelta64(8, "D"))]) == 1
    with gzip.open(tmp_path / "x.csv.gz", "rt", encoding="utf-8", newline="") as g:
        assert list(csv.reader(g)) == [["serie", "lugar", "fecha", "valor", "publicado"], ["lluvia.total.imerg", "1501", "2026-12-21", "0.0", "2026-12-29"]]


# --- censo -------------------------------------------------------------------------------------------------------------

def _tabla(ubigeo, *filas):
    return f"AREA # {ubigeo}<table>" + "".join(f"<tr><td>{n}</td><td>1</td><td>{v}</td></tr>" for n, v in filas) + "</table>"


def test_el_censo_se_corta_en_el_total_y_no_suma_asociados():
    pagina = _tabla("120101", ("Papa Blanca", "1,000.5"), ("Papa Nativa", "2"), ("Papa - Maíz", "50"), ("Papaya", "9"), ("Total", "1,061.5"),
                    ("Papa Blanca", "99,999")) + _tabla("120102", ("Lim&oacute;n Sutil", "3"), ("Total", "3"))
    assert censo.lee(pagina, "12") == {("papa", "120101"): 1002.5, ("limon", "120102"): 3.0}


def test_el_censo_rechaza_la_tabla_de_otro_departamento():
    """Pasó el 31-12-2026: Cajamarca traía Huancavelica, y Junín se quedó sin hortalizas."""
    with pytest.raises(censo.OtroPedido, match="06 y llegó 09"):
        censo.lee(_tabla("090101", ("Papa", "1")), "06")
    with pytest.raises(censo.OtroPedido, match="vacía"):
        censo.lee("<html>error</html>", "06")


# --- NASA --------------------------------------------------------------------------------------------------------------

def _deposito(falta=()):
    """Tres días, 2 × 3 celdas, trozos de 2 × 2 × 2. El valor es 100·día + 10·fila + columna, guardado al doble en enteros."""
    pytest.importorskip("numcodecs")
    comprime, escala = {"id": "zlib", "level": 1}, {"id": "fixedscaleoffset", "scale": 2.0, "offset": 0.0, "dtype": "<f8", "astype": "<i2"}
    todo = np.fromfunction(lambda t, i, j: 100 * t + 10 * i + j, (3, 2, 3))
    archivos, metas = {}, {"time/.zattrs": {"units": "days since 2026-12-01 00:00:00"}}

    def eje(nombre, x):
        metas[f"{nombre}/.zarray"] = {"shape": [len(x)], "chunks": [len(x)], "dtype": "<f8", "order": "C", "compressor": comprime, "filters": None}
        archivos[f"z/{nombre}/0"] = zlib.compress(np.asarray(x, "<f8").tobytes())

    eje("lat", [-12.0, -11.0]), eje("lon", [-90.0, -77.0, -76.0]), eje("time", [0, 1, 2])
    metas["P/.zarray"] = {"shape": [3, 2, 3], "chunks": [2, 2, 2], "dtype": "<f8", "order": "C", "compressor": comprime, "filters": [escala]}
    for t, j in ((0, 0), (0, 1), (1, 0), (1, 1)):
        trozo = np.zeros((2, 2, 2))
        parte = todo[2 * t:2 * t + 2, :, 2 * j:2 * j + 2]
        trozo[:parte.shape[0], :, :parte.shape[2]] = parte
        if (t, j) not in falta:
            archivos[f"z/P/{t}.0.{j}"] = zlib.compress((trozo * 2).astype("<i2").tobytes())
    archivos["z/.zmetadata"] = json.dumps({"metadata": metas}).encode()
    return archivos.get


def test_nasa_deshace_el_filtro_y_recorta_el_peru():
    r = nasa.recorta("z", "P", "2026-12-02", "2026-12-03", _deposito())
    assert list(r.lon) == [-77.0, -76.0] and list(r.dias.astype(str)) == ["2026-12-02", "2026-12-03"]
    assert r.valores.tolist() == [[[101, 102], [111, 112]], [[201, 202], [211, 212]]]


def test_nasa_un_trozo_que_falta_es_un_hueco_y_un_dia_vacio_no_sale():
    r = nasa.recorta("z", "P", "2026-12-01", "2026-12-03", _deposito(falta={(0, 1), (1, 0), (1, 1)}))
    assert list(r.dias.astype(str)) == ["2026-12-01", "2026-12-02"]
    assert r.valores[0, 0, 0] == 1.0 and np.isnan(r.valores[0, 0, 1])


# --- aeropuertos -------------------------------------------------------------------------------------------------------

def test_aeropuertos_pasa_a_celsius_y_pide_seis_dias():
    def filas(estacion, n):
        return "".join(f"{estacion},{d},{50 + 18 * (k % 2)},,PE__ASOS\n" for k, d in enumerate(dias("2026-12-21", n)))

    texto = "station,day,max_temp_f,min_temp_f,network\n" + filas("SPJC", 6) + filas("SPSO", 5) + filas("XXXX", 7)
    x = aero.por_semana([texto], np.array(["2026-12-21"], "M8[D]"), "maxima")
    columna = list(aero.ESTACIONES)
    assert x[0, columna.index("SPJC")] == pytest.approx(15.0)      # tres días de 10 °C y tres de 20 °C
    assert np.isnan(x[0, columna.index("SPSO")]) and np.isfinite(x).sum() == 1
    assert np.isnan(aero.por_semana([texto], np.array(["2026-12-21"], "M8[D]"), "minima")).all()


# --- temperatura -------------------------------------------------------------------------------------------------------

def _fuentes(extra=0.0):
    """Cuatro años. El distrito es su estación del año más la mitad de lo que se aparta el primer aeropuerto. En 2023 no hay dato del distrito."""
    s = D("2020-01-06") + (7 * np.arange(208)).astype("timedelta64[D]")
    azar = np.random.default_rng(7)
    estacion, aparta = temp.armonicos(s) @ np.array([20, 4, 1, 0, 0]), azar.normal(size=(208, 4))
    aparta[temp.anio(s) == 2023] += extra
    distrito = (estacion + 0.5 * aparta[:, 0])[:, None]
    distrito[temp.anio(s) == 2023] = np.nan
    lejos = np.array([[1.0], [2.0], [3.0], [900.0]])
    return temp.Fuentes(s, distrito, 15 + aparta, 10 + azar.normal(size=(208, 1)), lejos), estacion + 0.5 * aparta[:, 0]


def test_estima_un_anio_que_no_vio_a_partir_de_los_aeropuertos():
    f, verdad = _fuentes(extra=4.0)
    este = temp.anio(f.semanas) == 2023
    sale = temp.todos_los_anios(f, 2022)[este, 0]
    assert np.abs(sale - verdad[este]).max() < 0.35
    assert np.mean(sale - temp.armonicos(f.semanas[este]) @ np.array([20, 4, 1, 0, 0])) == pytest.approx(2.0, abs=0.25), "4 grados más arriba, la mitad"


def test_ningun_anio_se_estima_con_su_propio_dato():
    """Cambiar por completo el dato de 2021 no mueve lo que se estima para 2021, y sí lo de los demás."""
    f, _ = _fuentes()
    antes, y = temp.todos_los_anios(f, 2022), temp.anio(f.semanas)
    f.distritos[y == 2021] += 50
    despues = temp.todos_los_anios(f, 2022)
    assert np.allclose(antes[y == 2021], despues[y == 2021]) and np.abs(antes - despues)[y == 2020].max() > 1
    with pytest.raises(ValueError, match="a la vez"):
        temp.estima(f, y == 2021, y <= 2021)


def test_a_nivel_corrige_el_nivel_y_conserva_lo_que_se_aparta_cada_semana():
    """Un archivo que en agosto da 6 °C de menos y en enero nada: queda en su normal, y un agosto 3 °C más cálido sigue siéndolo."""
    s = D("1991-01-07") + (7 * np.arange(52 * 32)).astype("timedelta64[D]")
    dia = (s - s.astype("datetime64[Y]")).astype("timedelta64[D]").astype(int)
    verdad = 17.5 + 2.5 * np.cos(2 * np.pi * (dia - 45) / 365.25)
    calido = (s >= D("1997-08-01")) & (s < D("1997-09-01"))
    verdad = verdad + 3.0 * calido
    malo = verdad - 6.0 * np.exp(-(((dia - 227) / 40.0) ** 2))
    mes = (s + temp.MEDIO).astype("datetime64[M]").astype(int) % 12
    usa = temp.anio(s) <= 2020
    normal_mes = np.array([verdad[usa & (mes == m)].mean() for m in range(12)])[:, None]
    sale = temp.a_nivel(s, malo[:, None], normal_mes)[:, 0]
    assert np.abs(malo - verdad).max() > 5.5 and np.abs(sale - verdad).max() < 0.9
    assert [sale[usa & (mes == m)].mean() for m in range(12)] == pytest.approx(normal_mes[:, 0].tolist(), abs=0.05)
    agosto = mes == 7
    assert sale[agosto & calido].mean() - sale[agosto & ~calido].mean() == pytest.approx(3.0, abs=0.15)
    assert np.abs(np.diff(sale - malo)).max() < 1.2, "sin escalones al cambiar de mes"


def test_un_grado_de_diferencia_aleja_treinta_kilometros():
    sale = temp.lejania(np.array([[40.0], [0.0]]), np.array([20.0, 24.0]), np.array([21.0]))
    assert sale[:, 0].tolist() == [50.0, 90.0]


# --- umbral de deslizamientos ------------------------------------------------------------------------------------------

def test_umbral_va_de_la_menor_a_la_mayor_de_las_dos_lecturas():
    """Con b = 0 la curva es a·7: 2,1 · 7 = 14,7. Con b = −1, a·7 / 7 = a."""
    assert umb.umbral(4.23, 2.10, 0.0) == pytest.approx((4.23, 9.465, 14.7))
    assert umb.umbral(40.0, 30.0, -1.0) == pytest.approx((30.0, 35.0, 40.0))
    assert len(umb.ESTUDIO) == 11 and np.mean([v[0] for v in umb.ESTUDIO.values()]) == pytest.approx(33, abs=0.5), "el artículo dice que la media es 33 mm"


def test_region_con_mas_hectareas():
    assert umb.region_de({"Pacific 1": 30.0, "Andes 2": 70.0}) == ("Andes 2", 0.7)


def test_inunda_respeta_el_muro_aunque_el_otro_lado_este_mas_lejos():
    """El muro está pegado a la semilla 1: si no frenara, la 1 lo cruzaría antes de que llegue la 2."""
    muro = np.zeros((5, 9), int)
    muro[:, 1] = 255
    semillas = np.zeros((5, 9), int)
    semillas[2, 0], semillas[2, 8] = 1, 2
    for hueco in (255, 150):        # 150: un hueco a medias, como los puntos que tapan el borde en la figura
        muro[2, 1] = hueco
        sale = umb.inunda(muro, semillas)
        assert (sale[:, 0] == 1).all() and (sale[:, 2:] == 2).all()


# --- satélite contra aparatos ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("control,veredicto,mostrar", [
    ((21, 19.5, 9.0, 0.54), "no sirve", "sin-cifra"),        # Huarochirí, 13 al 29 de diciembre de 2026: ve el 46 %
    ((7, 128.1, 126.2, 0.81), "sirve", "cifra"),             # Sullana
    ((3, 28.8, 27.9, 0.48), "no sirve", "aviso"),            # Abancay: acierta el total y no los días
    ((4, 8.1, 17.5, 0.9), "no sirve", "aviso"),              # exagera: el aviso, no el silencio
    ((1, 50.0, 1.0, 0.9), "sin comprobar", "aviso"),
    ((9, 4.9, 0.0, None), "sin comprobar", "aviso"),
    ((2, 10.0, 10.0, None), "no sirve", "aviso"),
])
def test_que_se_muestra_del_satelite(control, veredicto, mostrar):
    c = apa.Control(*control)
    assert (apa.veredicto(c), apa.mostrar(c)) == (veredicto, mostrar)


# --- el programa -------------------------------------------------------------------------------------------------------

def test_cuando_se_pudo_conocer_cada_semana():
    """La lluvia, toda de la versión rápida: el martes que sigue al domingo en que termina la semana, también en los años en que ya hay definitiva."""
    s = np.array(["2017-03-06", "2026-09-14"], "M8[D]")
    assert list(prog.publicado_lluvia(s).astype(str)) == ["2017-03-14", "2026-09-22"]
    assert list(prog.publicado_temperatura(np.array(["2020-01-06", "2026-12-07"], "M8[D]"), np.datetime64("2026-12-11")).astype(str)) == ["2026-12-11", "2026-12-16"]


def test_la_lluvia_llega_al_archivo_pesada_por_alimento(tmp_path, monkeypatch):
    """Dos distritos: en uno llueve 1 mm al día y en el otro 3. La papa está toda en el primero; con el tomate del segundo, juntos pesan mitad y mitad."""
    lugares = tmp_path / "ubigeo.json"
    lugares.write_text(json.dumps({"districts": [{"ubigeo": "150101", "lat": -12.0, "lon": -77.0}, {"ubigeo": "150102", "lat": -12.0, "lon": -76.0},
                                                 {"ubigeo": "150103", "lat": None, "lon": None}]}), "utf-8")
    monkeypatch.setattr(prog.campo, "__defaults__", (lugares,))
    (tmp_path / "hectareas.csv").write_text("alimento,ubigeo,hectareas\npapa,150101,10\ntomate,150102,10\n", "utf-8")
    np.savez(tmp_path / "imerg.npz", lat=np.array([-12.0]), lon=np.array([-77.0, -76.0]), dias=dias("2026-12-14", 9), valores=np.tile([[[1.0, 3.0]]], (9, 1, 1)))
    assert prog.main(["lluvia", str(tmp_path), str(tmp_path)]) == 0
    salen = {}
    for nombre in ("clima-lluvia-imerg.csv.gz", "clima-lluvia-imerg-alimento.csv.gz"):
        with gzip.open(tmp_path / nombre, "rt", encoding="utf-8", newline="") as g:
            salen |= {(r["serie"], r["lugar"], r["fecha"]): r["valor"] for r in csv.DictReader(g)}
    assert salen == {("lluvia.total.imerg", "1501", "2026-12-14"): "14.0", ("lluvia.total.imerg-papa", "1501", "2026-12-14"): "7.0",
                     ("lluvia.total.imerg-tomate", "1501", "2026-12-14"): "21.0"}


def test_un_distrito_sin_celda_detiene_el_programa(tmp_path):
    np.savez(tmp_path / "imerg.npz", lat=np.array([-12.0]), lon=np.array([-77.0]), dias=dias("2026-12-14", 7), valores=np.ones((7, 1, 1)))
    with pytest.raises(ValueError, match="250101"):
        prog.lluvia_por_distrito(tmp_path, prog.Campo([rej.Distrito("250101", -8.0, -74.0)], {}))


def test_sin_orden_conocida_explica_el_uso(capsys):
    assert prog.main(["nieve", "a", "b"]) == 2 and "CARPETA" in capsys.readouterr().err
