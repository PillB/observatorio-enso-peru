"""El programa que rehace la temperatura de cada distrito cuando el SENAMHI publica otro PISCOt. Fichas, rejillas y servidores inventados: nada sale a internet."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
from datetime import date
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
h5py = pytest.importorskip("h5py")
pytest.importorskip("numcodecs")

from enso.cadenas import cultivos as prog  # noqa: E402
from enso.cadenas import cultivos_aeropuertos as aero  # noqa: E402
from enso.cadenas import cultivos_nasa as nasa  # noqa: E402
from enso.cadenas import cultivos_piscot as pis  # noqa: E402
from enso.cadenas import cultivos_temperatura as temp  # noqa: E402
from enso.cadenas.cultivos_rejilla import Distrito  # noqa: E402

D, SEMANA = np.datetime64, np.timedelta64(7, "D")
LIMA, CANTA = Distrito("150101", -12.0, -77.0), Distrito("150401", -11.5, -76.6)


# --- qué edición hay ----------------------------------------------------------------------------------------------------------

def ficha(publicada, *nombres):
    return {"published_date": f"{publicada}T10:00:00Z", "files": [{"name": n, "download_url": f"{publicada}/{n}", "computed_md5": "x"} for n in nombres]}


def gruesos(hasta):
    return [f"{v}_{q}" for v in ("tmax", "tmin") for q in (f"daily_1981_{hasta}_010.nc", "mean_1991-2020_010.nc", f"daily_1981_{hasta}_005.nc")]


FICHAS = {1: ficha("2026-12-15", "tmax_mean_1991-2020_001.nc", "tmax_daily_2025.nc"), 2: ficha("2026-12-11", *gruesos(2025)), 3: ficha("2023-05-30", *gruesos(2020)),
          4: ficha("2026-12-16", "tmin_mean_1991-2020_001.nc"), 5: ficha("2023-05-30", "tmin_mean_1991-2020_001.nc"), 6: ficha("2026-12-07", "estaciones.csv")}


def figshare(fichas):
    def pide(url, **busca):
        return [{"id": k} for k in fichas] if busca else fichas[int(url.rsplit("/", 1)[1])]
    return pide


def test_se_toma_la_edicion_que_llega_mas_lejos_con_su_rejilla_de_diez_kilometros():
    e = pis.ultima(figshare(FICHAS))
    assert (e.hasta, e.publicada) == (2025, "2026-12-11")
    assert {k: a.url for k, a in e.archivos.items()} == {
        "tmax-diario": "2026-12-11/tmax_daily_1981_2025_010.nc", "tmin-diario": "2026-12-11/tmin_daily_1981_2025_010.nc",
        "tmax-gruesa": "2026-12-11/tmax_mean_1991-2020_010.nc", "tmin-gruesa": "2026-12-11/tmin_mean_1991-2020_010.nc",
        "tmax-fina": "2026-12-15/tmax_mean_1991-2020_001.nc", "tmin-fina": "2026-12-16/tmin_mean_1991-2020_001.nc"}


@pytest.mark.parametrize("usado, avisa", [(2025, False), (2020, True)])
def test_solo_avisa_si_hay_una_edicion_mas_larga_que_la_usada(usado, avisa):
    assert ("llega a 2025 (2026-12-11)" in pis.hay_otro(figshare(FICHAS), usado)) == avisa


@pytest.mark.parametrize("sin, dice", [((2, 3), "ningún PISCOt diario"), ((4, 5), "le falta: tmin-fina")])
def test_sin_un_archivo_no_sigue_y_dice_cual_falta(sin, dice):
    with pytest.raises(ValueError, match=dice):
        pis.ultima(figshare({k: f for k, f in FICHAS.items() if k not in sin}))


def test_los_nombres_de_hoy_se_reconocen():
    """Como están en https://doi.org/10.6084/m9.figshare.35281606.v1 y 35335756: los de medio kilómetro y los anuales no se confunden con estos."""
    nombres = ["tmin_daily_1981_2025_005.nc", "tmin_mean_1991-2020_005.nc", "tmin_daily_1981.nc", "readme.txt", "tmin_daily_1981_2025_010.nc", "tmin_mean_1991-2020_010.nc", "tmin_mean_1991-2020_001.nc"]
    assert {k: a.nombre for k, a in pis._papeles(ficha("2026-12-11", *nombres)).items()} == {"tmin-diario": nombres[4], "tmin-gruesa": nombres[5], "tmin-fina": nombres[6]}


# --- bajar --------------------------------------------------------------------------------------------------------------------

def test_lo_ya_bajado_no_se_pide_y_lo_que_quedo_a_medias_si(tmp_path):
    a, pedidos = pis.Archivo("x.nc", "u", hashlib.md5(b"entero").hexdigest()), []

    def trozos(url):
        pedidos.append(url)
        return [b"ent", b"ero"]
    (tmp_path / "x.nc").write_bytes(b"ent")
    for _ in range(2):
        assert pis.baja(a, tmp_path, trozos).read_bytes() == b"entero"
    assert pedidos == ["u"]


def test_un_archivo_que_no_es_el_publicado_detiene_el_programa(tmp_path):
    with pytest.raises(ValueError, match="huella"):
        pis.baja(pis.Archivo("x.nc", "u", "otra"), tmp_path, lambda url: [b"entero"])


class Iowa:
    """Contesta 429 las veces que se le diga antes de cada archivo."""

    def __init__(self, niega):
        self.niega, self.van, self.dio, self.pausas = niega, 0, [], []

    def __call__(self, url):
        self.van += 1
        if self.van % (self.niega + 1):
            return SimpleNamespace(status_code=429, raise_for_status=self._falla)
        self.dio.append(url[url.index("sts=") + 4:][:4])
        return SimpleNamespace(status_code=200, raise_for_status=lambda: None, text=f"{self.dio[-1]} entrega {len(self.dio)}")

    def _falla(self):
        raise OSError("429")


def test_los_aeropuertos_se_piden_con_calma_y_un_anio_cerrado_una_sola_vez(tmp_path):
    iowa = Iowa(niega=2)
    primera = pis.anuarios(iowa, tmp_path, date(2014, 3, 1), iowa.pausas.append)
    assert iowa.dio == ["2012", "2013", "2014"] and iowa.pausas == [*pis.PAUSAS[:3]] * 3
    segunda = pis.anuarios(iowa, tmp_path, date(2014, 3, 8), iowa.pausas.append)
    assert iowa.dio[3:] == ["2014"] and segunda[:2] == primera[:2] and segunda[2] != primera[2]


def test_si_iowa_no_cede_se_dice_en_vez_de_seguir_sin_ese_anio(tmp_path):
    with pytest.raises(OSError, match="429"):
        pis.anuarios(Iowa(niega=99), tmp_path, date(2012, 3, 1), lambda s: None)


# --- el PISCOt por distrito ---------------------------------------------------------------------------------------------------

LAT, LON = np.array([-11.5, -12.0]), np.array([-77.1, -77.0, -76.6])
TIEMPO = np.arange(D("1991-01-07"), D("1996-01-01"))


def netcdf(ruta, campo, lat, lon, tiempo, x, vacio=-9999.0):
    with h5py.File(ruta, "w") as h:
        h["latitude"], h["longitude"], h["time"] = lat, lon, tiempo
        h[campo] = np.where(np.isnan(x), vacio, x).astype("float32")
        h[campo].attrs["_FillValue"] = np.array([vacio], "float32")
    return ruta


def rejillas(tmp_path, ruido):
    """El mar está donde cae Lima: su celda de tierra más cercana es la de al lado. El diario dice 8 grados menos que su propia normal, todos los meses."""
    mes = TIEMPO.astype("M8[M]").astype(int) % 12
    gruesa = np.broadcast_to((15 + np.arange(12.0))[:, None, None], (12, 2, 3)).copy()
    diario = gruesa[mes] - 8 + ruido[:, None, None] * np.array([[1, 1, 3], [2, 1, 1]])
    diario[:, 1, 1] = np.nan
    lat, lon = np.arange(-12.05, -11.4, 0.01), np.arange(-77.05, -76.5, 0.01)
    fina = np.broadcast_to((20 + np.arange(12.0))[:, None, None], (12, len(lat), len(lon))).copy()
    fina[:, :, lon < -77.005] = np.nan                                            # al oeste de la capital, el mar
    fina[:, :, lon > -76.995] += 1                                                # y las dos celdas al este, un grado más
    return (netcdf(tmp_path / "d.nc", "tmin", LAT, LON, TIEMPO.astype(int), diario), netcdf(tmp_path / "g.nc", "layer", LAT, LON, np.arange(12), gruesa),
            netcdf(tmp_path / "f.nc", "tmin", lat, lon, np.arange(12), fina, np.nan))


def test_cada_distrito_queda_en_su_normal_y_conserva_lo_que_cada_semana_se_aparta(tmp_path):
    ruido = np.repeat(np.random.default_rng(4).normal(0, 1, len(TIEMPO) // 7), 7)
    semanas, x = pis.por_distrito(*rejillas(tmp_path, ruido), [LIMA, CANTA], tanda=100)
    assert (semanas[0], len(semanas)) == (D("1991-01-07"), len(TIEMPO) // 7)
    mes = (semanas + np.timedelta64(3, "D")).astype("M8[M]").astype(int) % 12
    salen = np.array([x[mes == m].mean(axis=0) for m in range(12)])
    # Lima: una celda en 20 y dos en 21, sin contar el mar. Canta, lejos de la orilla: todas en 21.
    assert np.abs(salen - (20 + np.arange(12.0))[:, None] - [[2 / 3, 1]]).max() < 0.02
    quita = np.column_stack([x[:, k] - np.array([x[mes == m, k].mean() for m in range(12)])[mes] for k in (0, 1)])
    suave = ruido[::7] - np.array([ruido[::7][mes == m].mean() for m in range(12)])[mes]
    assert [round(float(np.polyfit(suave, quita[:, k], 1)[0]), 1) for k in (0, 1)] == [2.0, 3.0]


# --- el modelo de la NASA -----------------------------------------------------------------------------------------------------

def test_una_semana_a_la_que_le_falta_un_dia_queda_sin_dato_y_no_corre_las_demas():
    todos = np.arange(D("2026-11-30"), D("2026-12-21"))
    hay = todos != D("2026-12-09")
    x = np.repeat([1.0, 2.0, 3.0], 7)[:, None, None] * np.ones((1, 2, 3))
    r = nasa.Recorte(LAT, LON, todos[hay], x[hay])
    sale = pis.modelo(r, [LIMA], np.arange(D("2026-11-30"), D("2026-12-28"), SEMANA))
    assert [None if np.isnan(v) else v for v in sale[:, 0]] == [1.0, None, 3.0, None]


def test_los_dias_recientes_se_cosen_con_lo_que_los_dos_modelos_suelen_diferir():
    """GEOS-IT sale 2 grados más frío en enero y 4 en julio. Una semana nueva muy caliente sigue siéndolo."""
    s = np.arange(D("2022-01-03"), D("2026-12-28"), SEMANA)
    suele = 3 - np.cos((s - s.astype("M8[Y]")).astype("m8[D]").astype(int) * 2 * np.pi / 365.25)
    merra2 = np.random.default_rng(3).normal(20, 2, (len(s), 1))
    geosit, recorta = merra2 - suele[:, None], merra2.copy()
    recorta[-20:] = np.nan
    geosit[-1] += 6
    sale = pis.cose(s, recorta, geosit)
    assert np.array_equal(sale[:-20], merra2[:-20]) and np.abs(sale[-20:-1] - merra2[-20:-1]).max() < 1e-6 and sale[-1, 0] - merra2[-1, 0] == pytest.approx(6)


# --- de punta a punta ---------------------------------------------------------------------------------------------------------

def _csv(ruta):
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def entrega(tmp_path, monkeypatch):
    """Cinco años; el SENAMHI llega a 2015 y lo demás a 2016. Las noches de Lima siguen al aeropuerto y a la NASA."""
    lugares = tmp_path / "ubigeo.json"
    lugares.write_text(json.dumps({"districts": [{"ubigeo": d.ubigeo, "lat": d.lat, "lon": d.lon} for d in (LIMA, CANTA)]}), "utf-8")
    monkeypatch.setattr(prog.campo, "__defaults__", (lugares,))
    (tmp_path / "hectareas.csv").write_text("alimento,ubigeo,hectareas\npapa,150101,90\npapa,150401,60\n", "utf-8")
    semanas = np.arange(D("2012-01-02"), D("2017-01-02"), SEMANA)
    azar = np.random.default_rng(8)
    aparta = azar.normal(0, 1, (len(semanas), 1))
    noche = 15 + aparta + np.array([[0, -5]])
    senamhi = np.where((temp.anio(semanas) <= 2015)[:, None], noche, np.nan)
    aeropuertos = 16 + aparta + azar.normal(0, 0.1, (len(semanas), len(aero.ESTACIONES)))

    def deja(hasta=2015):
        f = pis.fuentes(semanas, senamhi, aeropuertos, np.repeat(12 + aparta, 2, axis=1), np.repeat(10 + aparta, 2, axis=1), [LIMA, CANTA])
        np.savez(tmp_path / "temperatura.npz", hasta=hasta, publicada="2026-12-11", semanas=semanas, piscot_semanas=semanas[:208],
                 **{f"piscot_{v}": noche[:208].astype("float32") + mas for v, mas in (("maxima", 9), ("minima", 0))},
                 **{f"{v}_{k}": getattr(f, k) for v in ("maxima", "minima") for k in temp.Fuentes._fields[1:]})
        assert prog.main(["temperatura", str(tmp_path), str(tmp_path)]) == 0
        return {(x["serie"], x["lugar"], x["fecha"]): (float(x["valor"]), x["publicado"]) for n in ("pisco", "estimada") for s in ("", "-alimento") for x in _csv(tmp_path / f"clima-temperatura-{n}{s}.csv.gz")}
    return SimpleNamespace(deja=deja, noche=noche, semanas=semanas)


def test_sale_la_medida_hasta_donde_llega_y_la_estimada_hasta_hoy(entrega):
    sale = entrega.deja()
    medida, estimada = ({f: v for (s, p, f), v in sale.items() if s == f"temperatura.minima.{c}-papa" and p == "1501"} for c in ("pisco", "estimada"))
    assert (max(medida), max(estimada)) == ("2015-12-21", "2016-12-26") and medida["2013-01-07"] == (round(float(entrega.noche[53, 0]), 1), "2026-12-11")
    assert max(abs(estimada[str(s)][0] - n) for s, n in zip(entrega.semanas, entrega.noche[:, 0])) < 0.5
    assert sale["temperatura.media.pisco", "1501", "2013-01-07"][0] == pytest.approx(entrega.noche[53, 0] + 4.5, abs=0.06)


def test_lo_que_se_aprende_termina_donde_termina_el_senamhi(entrega):
    """Mutante: un año fijo en el código. Con «hasta 2014», lo estimado de 2012 ya no aprende de 2015 y cambia."""
    con, sin = entrega.deja(), entrega.deja(hasta=2014)
    clave = [k for k in con if k[0] == "temperatura.minima.estimada" and k[2] < "2013"]
    assert clave and any(con[k] != sin[k] for k in clave)
