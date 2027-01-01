"""La lectura de clima de cada ronda, contra un depósito inventado: lo que sale bien a mano, y cada forma de romperse una fuente."""

from __future__ import annotations

import csv
import functools
import gzip
import json
import sys
import zlib
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
np = pytest.importorskip("numpy")
pytest.importorskip("numcodecs")

from enso.cadenas import cultivos_aeropuertos as aero  # noqa: E402
from enso.cadenas import cultivos_diario as diario  # noqa: E402
from enso.cadenas import cultivos_limites as lim  # noqa: E402
from enso.cadenas import cultivos_receta as receta  # noqa: E402
from enso.cadenas import cultivos_temperatura as temp  # noqa: E402
from enso.cadenas import cultivos_version as version  # noqa: E402
from enso.cadenas.cultivos_rejilla import Distrito, por_provincia  # noqa: E402
from enso.cadenas.datos_base import Fila  # noqa: E402
from enso.tablero.alimentos_refresco import Falla  # noqa: E402
from enso.tablero.pro_red import pide  # noqa: E402

#: Viernes. La última semana entera empezó el lunes 21; la lluvia llega al miércoles 30 y la temperatura al martes 29.
HOY, CERO = date(2027, 1, 1), date(2026, 11, 2)
LAT, LON = [-12.0, -11.5], [-77.5, -76.875, -76.25]
LLUVIA, MINIMA = "lluvia.total.imerg-papa", "temperatura.minima.estimada-papa"
A, B = "-12.000,-77.500", "-11.500,-76.250"
RECETA = {"aprendida_hasta": 2025,
          "aeropuertos": {v: {e: [20.0, 0, 0, 0, 0] for e in aero.ESTACIONES} for v in ("maxima", "minima")},
          "lluvia": {LLUVIA: {"1501": {A: 0.25, B: 0.75}}},
          "temperatura": {MINIMA: {"1501": {"curva": [10.0, 0, 0, 0, 0], "aeropuertos": {"SPJC": 0.5}, "celdas": {A: 0.25}}},
                          "temperatura.maxima.estimada": {"1502": {"curva": [5.0, 0, 0, 0, 0], "aeropuertos": {}, "celdas": {B: 1.0}}}}}


def _dia(k: int, base: float) -> np.ndarray:
    """Distinto cada día y en cada celda, para que una celda o un día cambiados se noten."""
    return base + np.arange(6.0).reshape(2, 3) + 0.5 * (k % 7)


def _catalogo(*dias: tuple[date, str]) -> bytes:
    """Como contesta el de la NASA: el nombre de cada archivo trae su día y su versión."""
    return json.dumps({"feed": {"entry": [{"title": f"GPM_3IMERGDL.{v[:2]}:3B-DAY-L.MS.MRG.3IMERG.{d:%Y%m%d}-S000000-E235959.V{v}.nc4"} for d, v in dias]}}).encode()


class Nasa:
    """Dos depósitos y los aeropuertos, servidos por ``httpx`` de verdad. Cada prueba rompe lo suyo."""

    def __init__(self, llueve_hasta=date(2026, 12, 30), calienta_hasta=date(2026, 12, 29)):
        self.hasta = {diario.LLUVIA: llueve_hasta, "T2M_MAX": calienta_hasta, "T2M_MIN": calienta_hasta}
        self.dias = {c: {CERO + timedelta(k): _dia(k, 10.0) for k in range((h - CERO).days + 1)} for c, h in self.hasta.items()}
        self.unidad, self.estado, self.pedidos = {diario.LLUVIA: "mm/day", "T2M_MAX": "C", "T2M_MIN": "C"}, {}, []
        self.aeropuertos, self.f, self.lon = list(aero.ESTACIONES), {"max_temp_f": 86.0, "min_temp_f": 75.2}, LON
        self.catalogo = _catalogo((llueve_hasta, "07C"))

    def _metas(self, campos) -> bytes:
        def eje(n):
            return {"shape": [n], "chunks": [n], "dtype": "<f8", "order": "C", "compressor": {"id": "zlib", "level": 1}, "filters": None}
        metas = {"time/.zattrs": {"units": f"days since {CERO} 00:00:00"}, "time/.zarray": eje(400), "lat/.zarray": eje(2), "lon/.zarray": eje(3)}
        for c in campos:
            metas |= {f"{c}/.zattrs": {"units": self.unidad[c]}, f"{c}/.zarray": {**eje(0), "shape": [400, 2, 3], "chunks": [1, 2, 3]}}
        return json.dumps({"metadata": metas}).encode()

    def _zarr(self, ruta: str) -> bytes | None:
        campo, trozo = ruta.split("/")[-2:]
        ejes = {"lat": LAT, "lon": self.lon, "time": range(400)}
        if trozo == ".zmetadata":
            return self._metas([diario.LLUVIA] if "imerg" in ruta else ["T2M_MAX", "T2M_MIN"])
        x = ejes[campo] if campo in ejes else self.dias[campo].get(CERO + timedelta(int(trozo.split(".")[0])))
        return None if x is None else zlib.compress(np.asarray(x, "<f8").tobytes())

    def _csv(self, anio: int) -> bytes:
        filas = [f"{e},{date(anio, 1, 1) + timedelta(k)},{self.f['max_temp_f']},{self.f['min_temp_f']}" for e in self.aeropuertos for k in range((date(anio + 1, 1, 1) - date(anio, 1, 1)).days)]
        return "\n".join(["station,day,max_temp_f,min_temp_f", *filas]).encode()

    def __call__(self, r: httpx.Request) -> httpx.Response:
        url = str(r.url)
        self.pedidos.append(url)
        for parte, estado in self.estado.items():
            if parte in url:
                return httpx.Response(estado, content=b"mantenimiento")
        cuerpo = self._csv(int(r.url.params["sts"][:4])) if "iastate" in url else self.catalogo if "cmr.earthdata" in url else self._zarr(url)
        return httpx.Response(404) if cuerpo is None else httpx.Response(200, content=cuerpo, headers={"etag": '"abc"'})

    def cliente(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self))


@pytest.fixture(autouse=True)
def _sin_esperar(monkeypatch):
    monkeypatch.setattr(diario, "pide", functools.partial(pide, espera=lambda s: None))


def _inicio(carpeta: Path, hasta: date) -> Path:
    """Semanas ya leídas, del 2 de noviembre a ``hasta``, todas con 99."""
    semanas = [CERO + timedelta(7 * k) for k in range((hasta - CERO).days // 7 + 1)]
    with gzip.open(carpeta / diario.INICIO, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerows([Fila._fields, *(Fila(s, p, d, 99.0, d + timedelta(9)) for s, p in ((LLUVIA, "1501"), (MINIMA, "1501"), ("temperatura.maxima.estimada", "1502")) for d in semanas)])
    (carpeta / diario.RECETA).write_text(json.dumps(RECETA), "utf-8")
    return carpeta


@pytest.fixture
def fijos(tmp_path):
    diario._receta.cache_clear()
    return _inicio(tmp_path, date(2026, 12, 21))


def _lee(que: str, nasa: Nasa, fijos: Path, desde=date(2026, 12, 7), hoy=HOY) -> dict[str, list[Fila]]:
    with nasa.cliente() as c:
        return {a: list(filas) for a, filas in getattr(diario, f"lee_{que}")(c, desde, hoy, fijos).items()}


# --- lo que sale bien -------------------------------------------------------------------------------------------------------

def test_la_lluvia_suma_los_siete_dias_con_el_peso_de_cada_celda(fijos):
    """Una semana suma 7 × 10 y 0,5 × (0+1+…+6) = 80,5 en la celda A. La B tiene 5 más cada día: 115,5. Con un cuarto y tres cuartos, 106,75."""
    sale = _lee("lluvia", Nasa(), fijos)
    assert sale == {"clima-lluvia-imerg-alimento": [Fila(LLUVIA, "1501", d, 106.8, d + timedelta(8)) for d in (date(2026, 12, 7), date(2026, 12, 14), date(2026, 12, 21))]}


def test_la_temperatura_suma_lo_normal_el_aeropuerto_y_el_modelo(fijos):
    """Mínima: 10 de lo normal, más medio de los 4 °C que Lima se aparta (75,2 °F = 24; lo normal, 20), más un cuarto de los 11,5 del modelo."""
    sale = _lee("temperatura", Nasa(), fijos, desde=date(2026, 12, 21))
    lunes, sabe = date(2026, 12, 21), date(2026, 12, 30)
    assert sale == {"clima-temperatura-estimada-alimento": [Fila(MINIMA, "1501", lunes, 14.9, sabe)],
                    "clima-temperatura-estimada": [Fila("temperatura.maxima.estimada", "1502", lunes, 21.5, sabe)]}     # 5 + 15 + 1,5


def test_la_semana_que_va_a_medias_no_sale_y_el_dia_de_hoy_no_se_pide(fijos):
    nasa = Nasa(llueve_hasta=date(2026, 12, 26))
    assert [f.fecha for f in _lee("lluvia", nasa, fijos, hoy=date(2026, 12, 28))["clima-lluvia-imerg-alimento"]] == [date(2026, 12, 7), date(2026, 12, 14)]
    pedidos = {int(u.split("/")[-1].split(".")[0]) for u in nasa.pedidos if f"/{diario.LLUVIA}/" in u}
    assert max(pedidos) == (date(2026, 12, 27) - CERO).days and min(pedidos) == (date(2026, 12, 7) - CERO).days


def test_la_semana_del_anio_nuevo_junta_los_dos_archivos_de_los_aeropuertos(fijos):
    sale = _lee("temperatura", Nasa(calienta_hasta=date(2027, 1, 4)), fijos, hoy=date(2027, 1, 7))["clima-temperatura-estimada-alimento"]
    assert (sale[-1].fecha, sale[-1].valor) == (date(2026, 12, 28), 14.9)


def test_una_noche_de_helada_en_todas_las_celdas_es_creible(fijos):
    """Que no pase de 1 delata a un día de lluvia vacío, no a una noche fría."""
    nasa = Nasa()
    nasa.dias["T2M_MIN"] = {d: x - 20 for d, x in nasa.dias["T2M_MIN"].items()}
    assert _lee("temperatura", nasa, fijos)["clima-temperatura-estimada-alimento"][-1].valor == 9.9       # 14,9 menos un cuarto de 20


def test_si_se_pide_desde_un_miercoles_empieza_el_lunes_que_sigue(fijos):
    """La ronda no acepta filas de antes de lo que pidió."""
    assert [f.fecha for f in _lee("lluvia", Nasa(), fijos, desde=date(2026, 12, 9))["clima-lluvia-imerg-alimento"]] == [date(2026, 12, 14), date(2026, 12, 21)]


def test_un_dato_que_salio_tarde_no_dice_que_se_supo_despues_de_hoy(fijos):
    filas = _lee("lluvia", Nasa(llueve_hasta=date(2026, 12, 27)), fijos, hoy=date(2026, 12, 28))["clima-lluvia-imerg-alimento"]
    assert (filas[-1].fecha, filas[-1].publicado) == (date(2026, 12, 21), date(2026, 12, 28))


@pytest.mark.parametrize("guardado, viejas", [(date(2026, 12, 21), 3), (date(2026, 11, 9), 2)])
def test_la_primera_vez_las_semanas_viejas_salen_del_archivo_y_las_ultimas_de_la_red(tmp_path, guardado, viejas):
    """Ocho semanas seguidas, sin hueco ni repetidas. Si el archivo se quedó atrás, la red pone todo lo que falta; si no, rehace las últimas cinco."""
    diario._receta.cache_clear()
    filas = _lee("lluvia", Nasa(), _inicio(tmp_path, guardado), desde=date(2018, 12, 31))["clima-lluvia-imerg-alimento"]
    assert [f.fecha for f in filas] == [CERO + timedelta(7 * k) for k in range(8)]
    assert [f.valor for f in filas] == [99.0] * viejas + [106.8] * (8 - viejas)


def test_lee_clima_junta_las_dos(fijos, monkeypatch):
    monkeypatch.setattr(diario, "FIJOS", fijos)
    for que in ("lluvia", "temperatura"):
        monkeypatch.setattr(diario, f"lee_{que}", functools.partial(getattr(diario, f"lee_{que}"), fijos=fijos))
    with Nasa().cliente() as c:
        assert sorted(diario.lee_clima(c, date(2026, 12, 21), HOY)) == ["clima-lluvia-imerg-alimento", "clima-temperatura-estimada", "clima-temperatura-estimada-alimento"]


# --- lo que se rompe: con su nombre, su campo y su día ------------------------------------------------------------------------

def _falla(que, nasa, fijos, **mas) -> tuple[str, str]:
    with pytest.raises(Falla) as e:
        _lee(que, nasa, fijos, **mas)
    return e.value.causa, e.value.detalle


@pytest.mark.parametrize("estado, causa", [(503, "caida"), (403, "rechaza")])
def test_un_solo_dia_que_no_se_pudo_bajar_detiene_la_lectura(fijos, estado, causa):
    nasa = Nasa()
    nasa.estado[f"/{diario.LLUVIA}/{(date(2026, 12, 20) - CERO).days}."] = estado
    dijo = _falla("lluvia", nasa, fijos)
    assert dijo[0] == causa and dijo[1].startswith("NASA IMERG, IMERG_PRECTOT, 2027-01-01:") and str(estado) in dijo[1]


def test_un_deposito_que_ya_no_esta(fijos):
    nasa = Nasa()
    nasa.estado["geosit"] = 404
    causa, dijo = _falla("temperatura", nasa, fijos)
    assert causa == "direccion" and dijo.startswith("NASA GEOS-IT, T2M_MAX, 2027-01-01: no existe geosit/")


@pytest.mark.parametrize("que, hasta, falla", [("lluvia", date(2026, 12, 28), False), ("lluvia", date(2026, 12, 27), True),
                                               ("temperatura", date(2026, 12, 26), False), ("temperatura", date(2026, 12, 25), True)])
def test_un_atraso_mayor_que_el_usual_se_dice(fijos, que, hasta, falla):
    """La lluvia suele llegar a los 2 días y se da por caída al quinto. La temperatura, a los 3 y al séptimo."""
    nasa = Nasa(llueve_hasta=hasta, calienta_hasta=hasta)
    if falla:
        causa, dijo = _falla(que, nasa, fijos)
        assert causa == "caida" and f", {hasta}: es lo último que trae" in dijo
    else:
        assert all(_lee(que, nasa, fijos).values())


def test_sin_ningun_dia_lo_dice(fijos):
    causa, dijo = _falla("lluvia", Nasa(llueve_hasta=CERO), fijos)
    assert causa == "caida" and ", ningún día: " in dijo


@pytest.mark.parametrize("dia", [date(2026, 12, 18), date(2026, 12, 29)])
def test_un_dia_reciente_que_falta_detiene_la_lectura(fijos, dia):
    nasa = Nasa()
    del nasa.dias[diario.LLUVIA][dia]
    assert _falla("lluvia", nasa, fijos) == ("caida", f"NASA IMERG, IMERG_PRECTOT, {dia}: falta ese día y sí están los que siguen")


def test_de_varios_dias_que_faltan_dice_el_primero(fijos):
    nasa = Nasa()
    for dia in (20, 22, 25):
        del nasa.dias[diario.LLUVIA][date(2026, 12, dia)]
    assert "2026-12-20: falta ese día" in _falla("lluvia", nasa, fijos)[1]


def test_el_primer_dia_pedido_tambien_se_echa_de_menos(fijos):
    nasa = Nasa()
    del nasa.dias[diario.LLUVIA][date(2026, 12, 21)]
    assert "2026-12-21: falta ese día" in _falla("lluvia", nasa, fijos, desde=date(2026, 12, 21))[1]


def test_un_dia_viejo_que_nunca_llego_deja_su_semana_en_blanco_y_la_ronda_sigue(fijos):
    nasa = Nasa()
    del nasa.dias[diario.LLUVIA][date(2026, 12, 17)]
    assert [f.fecha for f in _lee("lluvia", nasa, fijos)["clima-lluvia-imerg-alimento"]] == [date(2026, 12, 7), date(2026, 12, 21)]


def test_un_dia_a_medio_escribir_cuenta_como_que_falta(fijos):
    nasa = Nasa()
    nasa.dias[diario.LLUVIA][date(2026, 12, 23)][0, 0] = np.nan
    assert "2026-12-23: falta ese día" in _falla("lluvia", nasa, fijos)[1]


def test_otra_unidad(fijos):
    nasa = Nasa()
    nasa.unidad["T2M_MIN"] = "K"
    causa, dijo = _falla("temperatura", nasa, fijos)
    assert causa == "forma" and dijo.startswith("NASA GEOS-IT, T2M_MIN, 2027-01-01:") and "viene en K y se esperaba C" in dijo


def _cambia(campo, dia, hace):
    nasa = Nasa()
    nasa.dias[campo][dia] = hace(nasa.dias[campo][dia])
    return nasa


@pytest.mark.parametrize("que, campo, hace, dice", [
    ("lluvia", diario.LLUVIA, lambda x: x * 0, "ni una celda del Perú pasa de 0 mm"),
    ("lluvia", diario.LLUVIA, lambda x: x - 99, "va de -"),
    ("lluvia", diario.LLUVIA, lambda x: x * 100, "va de 1"),
    ("temperatura", "T2M_MIN", lambda x: x + 273.15, "va de 28"),
    ("lluvia", diario.LLUVIA, lambda x: x - 0.5, "es copia exacta del día anterior"),
    ("temperatura", "T2M_MAX", lambda x: x - 0.5, "es copia exacta del día anterior")])
def test_un_dia_que_no_es_creible_se_retiene(fijos, que, campo, hace, dice):
    """Cada día tiene 0,5 más que el anterior salvo el lunes: restarle 0,5 a un miércoles lo vuelve copia del martes."""
    causa, dijo = _falla(que, _cambia(campo, date(2026, 12, 23), hace), fijos)
    assert causa == "retenida" and f", {campo}, 2026-12-23: {dice}" in dijo


def test_si_la_rejilla_cambia_no_se_toma_la_celda_de_al_lado(fijos):
    nasa = Nasa()
    nasa.lon = [-77.4, -76.775, -76.15]
    causa, dijo = _falla("lluvia", nasa, fijos)
    assert causa == "forma" and "ya no tiene la celda -11.500,-76.250" in dijo


def test_los_aeropuertos_que_no_informan(fijos):
    """Uno que calla cuenta como normal: sin los 2 °C que ponía Lima quedan 12,9. Con 11 de 23 no se estima."""
    nasa = Nasa()
    nasa.aeropuertos.remove("SPJC")
    (fila,) = _lee("temperatura", nasa, fijos, desde=date(2026, 12, 21))["clima-temperatura-estimada-alimento"]
    assert fila.valor == 12.9
    nasa.aeropuertos = list(aero.ESTACIONES)[:12]
    assert _lee("temperatura", nasa, fijos)
    nasa.aeropuertos.pop()
    assert _falla("temperatura", nasa, fijos) == ("caida", "Aeropuertos (Iowa), max_temp_f, 2026-12-07: esa semana informaron 11 de 23")


@pytest.mark.parametrize("cuerpo", [b"<html>mantenimiento</html>", b"", b"station,day,max_temp_c,min_temp_c\n"])
def test_los_aeropuertos_con_otra_forma(fijos, cuerpo, monkeypatch):
    nasa = Nasa()
    monkeypatch.setattr(nasa, "_csv", lambda anio: cuerpo)
    causa, dijo = _falla("temperatura", nasa, fijos)
    assert causa == "forma" and dijo.startswith("Aeropuertos (Iowa), 2026, 2027-01-01:") and "no trae" in dijo and "min_temp_f" in dijo


def test_la_marca_es_el_ultimo_dia_sin_bajarlo():
    nasa = Nasa()
    with nasa.cliente() as c:
        inicio = {"lluvia": date(1998, 1, 1), "temperatura": date(2019, 12, 31)}
        nasa.dias[diario.LLUVIA] = {CERO + timedelta((date(2026, 12, 30) - inicio["lluvia"]).days): _dia(0, 1.0)}
        nasa.dias["T2M_MIN"] = {CERO + timedelta((date(2026, 12, 28) - inicio["temperatura"]).days): _dia(0, 1.0)}
        assert diario.marca(c, HOY, "lluvia") == '2026-12-30 "abc" 07C' and diario.marca(c, HOY, "temperatura") == '2026-12-28 "abc"'
        nasa.dias[diario.LLUVIA] = {}
        with pytest.raises(Falla, match="caida: NASA IMERG, IMERG_PRECTOT, 2027-01-01: ningún día en el último mes"):
            diario.marca(c, HOY, "lluvia")
        nasa.estado["imerg"] = 503
        with pytest.raises(Falla, match="caida: NASA IMERG, IMERG_PRECTOT, 2026-12-31: HTTP 503"):
            diario.marca(c, HOY, "lluvia")


# --- qué versión del satélite es ---------------------------------------------------------------------------------------------

def _con_un_dia(catalogo: bytes) -> Nasa:
    nasa = Nasa()
    nasa.dias[diario.LLUVIA] = {CERO + timedelta((date(2026, 12, 30) - date(1998, 1, 1)).days): _dia(0, 1.0)}
    nasa.dias["T2M_MIN"] = {CERO + timedelta((date(2026, 12, 29) - date(2019, 12, 31)).days): _dia(0, 1.0)}
    nasa.catalogo = catalogo
    return nasa


def test_si_sale_otra_version_la_lluvia_se_detiene_y_la_temperatura_sigue():
    """Una lluvia de la 08 contra rayas de la 07 marcaría caminos cerrados, o los callaría, sin que nadie lo note."""
    with _con_un_dia(_catalogo((date(2026, 12, 29), "07C"), (date(2026, 12, 30), "08A"))).cliente() as c:
        with pytest.raises(Falla, match="forma: NASA IMERG: salió la versión 08A y las cantidades con que se compara son de la 07"):
            diario.marca(c, HOY, "lluvia")
        assert diario.marca(c, HOY, "temperatura") == '2026-12-29 "abc"'


def test_mientras_salgan_las_dos_versiones_tampoco_se_sabe_cual_se_lee():
    dos = _catalogo((date(2026, 12, 30), "08A"), (date(2026, 12, 30), "07C"))
    with pytest.raises(Falla, match="salió la versión 08A"):
        version.version(lambda _: dos, HOY)


def test_otra_letra_de_la_misma_version_se_anota_y_no_detiene():
    """Así fue el 3 de marzo de 2026: de la 07B a la 07C de un día para otro."""
    marzo = _catalogo((date(2026, 3, 4), "07C"), (date(2026, 3, 3), "07C"), (date(2026, 3, 2), "07B"), (date(2026, 3, 1), "07B"))
    assert version.version(lambda _: marzo, date(2026, 3, 5)) == "07C"


def test_al_catalogo_se_le_piden_los_ultimos_dias_del_satelite_rapido():
    pedido = []
    version.version(lambda u: pedido.append(u) or _catalogo((HOY, "07C")), HOY)
    assert len(pedido) == 1 and "short_name=GPM_3IMERGDL&" in pedido[0] and "temporal=2026-12-22T00:00:00Z,2027-01-01T23:59:59Z" in pedido[0]


@pytest.mark.parametrize("cuerpo", [b"<html>", b"{}", json.dumps({"feed": {"entry": []}}).encode(), json.dumps({"feed": {"entry": [{"title": "otro nombre"}]}}).encode()])
def test_si_el_catalogo_no_dice_nada_util_la_lluvia_sigue_y_queda_dicho(cuerpo):
    with _con_un_dia(cuerpo).cliente() as c:
        assert diario.marca(c, HOY, "lluvia") == '2026-12-30 "abc" versión sin comprobar'


def test_si_el_catalogo_esta_caido_la_lluvia_sigue_y_queda_dicho():
    nasa = _con_un_dia(b"")
    nasa.estado["cmr.earthdata"] = 503
    with nasa.cliente() as c:
        assert diario.marca(c, HOY, "lluvia") == '2026-12-30 "abc" versión sin comprobar'


# --- la receta --------------------------------------------------------------------------------------------------------------

def _modelo_en(malla: np.ndarray, sitios: list[tuple[float, float]]) -> np.ndarray:
    return np.stack([malla[:, np.abs(receta.LAT - y).argmin(), np.abs(receta.LON - x).argmin()] for y, x in sitios], axis=1)


def test_la_receta_da_lo_mismo_que_estimar_cada_distrito():
    """Dos caminos: estimar los seis distritos y promediar, o sumar los pesos antes. Con aeropuertos que callan y tierras desiguales."""
    azar = np.random.default_rng(7)
    lat, lon = azar.uniform(-18, 0, 6), azar.uniform(-81, -69, 6)
    ds = [Distrito(f"15{1 + k // 3:02d}{k:02d}", float(a), float(o)) for k, (a, o) in enumerate(zip(lat, lon))]
    ha = {d.ubigeo: float(h) for d, h in zip(ds, (5, 0, 20, 1, 1, 7))}
    a = temp.Aprendido(*(azar.normal(size=(5, n)) for n in (6, 23, 6)), azar.integers(0, 23, (3, 6)), azar.normal(size=(4, 6)), azar.normal(size=(5, 6)))
    semanas = np.array(["2026-12-07", "2027-06-14"], "M8[D]")
    en_aeropuertos, malla = azar.normal(20, 5, (2, 23)), azar.normal(20, 5, (2, len(receta.LAT), len(receta.LON)))
    en_aeropuertos[0, a.cerca[0, 0]] = np.nan
    largo = por_provincia(temp.aplica(a, semanas, en_aeropuertos, _modelo_en(malla, list(zip(lat, lon))) + temp.armonicos(semanas) @ a.cosido), ds, ha)
    apartan = np.nan_to_num(en_aeropuertos - temp.armonicos(semanas) @ np.array([receta.curvas(a)[e] for e in aero.ESTACIONES]).T)
    for provincia, w in receta.pesos(ds, ha).items():
        r = receta.temperatura(a, ds, w)
        modelo = _modelo_en(malla, [tuple(map(float, c.split(","))) for c in r["celdas"]])
        corto = diario._estima(r, semanas, apartan, {c: k for k, c in enumerate(r["celdas"])}, modelo)
        assert corto == pytest.approx(largo[provincia], abs=0.02)


def test_coser_los_dos_modelos_de_la_nasa():
    """El reciente dice siempre 2 °C menos que el de la historia: eso se le suma. Sin el reciente no se suma nada."""
    semanas = np.arange("2022-01-03", "2026-01-01", 7, "M8[D]")
    nada, viejo = np.zeros((len(semanas), 1)), 20 + temp.armonicos(semanas)[:, 1:2]
    f = temp.Fuentes(semanas, nada, nada, viejo, nada)
    assert temp._cosido(f._replace(geosit=viejo - 2)).ravel() == pytest.approx([2, 0, 0, 0, 0], abs=1e-9)
    assert not temp._cosido(f).any()


def test_que_series_pide_la_pantalla():
    """La media se arma con la máxima y la mínima. Donde hay poco de ese alimento va la de toda la tierra de cultivo. Los valles del nodo del calor van siempre."""
    flor = lim.Regla("flor", "tomate", "media", 25.0, None, None, 0, 4, (), (), None, {"1101": "costa", "1401": "costa"})
    agua = flor._replace(variable="días bajo el agua", lugares={"2001": "costa"})
    valles = {"temperatura.minima.estimada-papa": set(receta.VALLES)}
    noche = flor._replace(variable="minima", alimento="limon", lugares={"2006": "costa"})
    assert receta.de_las_reglas([], {}) == receta.de_las_reglas([agua], {}) == valles
    assert receta.de_las_reglas([noche], {"limon": {"2006"}}) == {**valles, "temperatura.minima.estimada-limon": {"2006"}}
    assert receta.de_las_reglas([flor], {"tomate": {"1101"}}) == {
        **valles, **{f"temperatura.{v}.estimada{de}": {p} for v in ("maxima", "minima") for de, p in (("-tomate", "1101"), ("", "1401"))}}


def test_donde_la_regla_mira_el_valle_se_pide_la_serie_del_valle_o_nada():
    noche = lim.Regla("noche", "papa", "minima", 15.0, None, None, 4, 8, (), (), None, {"1508": "valle", "1101": "costa"})
    pide = receta.de_las_reglas([noche], {"papa": {"1508", "1101"}, "papa-valle": {"1508"}})
    assert pide["temperatura.minima.estimada-papa-valle"] == {"1508"} and "1508" not in pide["temperatura.minima.estimada-papa"] and "1101" in pide["temperatura.minima.estimada-papa"]
    with pytest.raises(ValueError, match="1508: tiene muy pocas hectáreas de papa-valle"):
        receta.de_las_reglas([noche], {"papa": {"1508", "1101"}})


def test_la_celda_del_modelo_es_de_su_malla():
    assert receta._malla(Distrito("150101", -12.2, -77.04)) == "-12.000,-76.875"


def test_la_receta_de_la_lluvia_y_sus_dos_errores():
    lat, lon, vale = np.array([-12.05, -11.95]), np.array([-77.05, -76.95]), np.array([[True, True], [True, False]])
    ds = [Distrito("150101", -12.04, -77.04), Distrito("150102", -11.96, -76.96), Distrito("150103", -12.06, -77.06), Distrito("150104", -5.0, -77.0)]
    w = receta.pesos(ds, {"150101": 1.0, "150102": 2.0, "150103": 1.0})["1501"]
    assert receta.lluvia(lat, lon, vale, ds, w) == {"-12.050,-77.050": 0.5, "-11.950,-77.050": 0.5}
    # La del 150102 no tiene dato. De las otras dos, a 0,09° una al norte y otra al oeste, gana la del oeste: a esta latitud un grado de longitud mide menos.
    with pytest.raises(ValueError, match="150104"):
        receta.lluvia(lat, lon, vale, ds, receta.pesos(ds, {"150104": 1.0})["1501"])
    nada = temp.Aprendido(np.full((5, 4), np.nan), np.zeros((5, 23)), np.zeros((5, 4)), np.zeros((3, 4), int), np.ones((4, 4)), np.zeros((5, 4)))
    with pytest.raises(ValueError, match="1501: un distrito con hectáreas y sin temperatura"):
        receta.temperatura(nada, ds, w)
