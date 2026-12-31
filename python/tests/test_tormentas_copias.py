"""Las dos copias de cada modelo del tiempo: cuándo se pasa a la segunda, qué se exige de ella y qué se dice si ninguna sirve.

Los servidores de mentira contestan por HTTP archivos con la forma real (índice y mensajes GRIB). Los de la primera copia valen 40 y los de la
segunda 50: así se ve de cuál salió cada número. Medido el 30 de diciembre de 2026, los de verdad tienen los mismos bytes.
"""

from __future__ import annotations

import dataclasses
import functools
import json
import re
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

httpx = pytest.importorskip("httpx")
np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("h5py")
pytest.importorskip("eccodes")

from enso.tablero.pro_red import FuenteError, pide  # noqa: E402
from enso.tormentas import ambiente, ciclo, documento, ecmwf, gfs, vuelta  # noqa: E402
from enso.tormentas.intentos import Basta  # noqa: E402
from tests.test_tormentas_comprobacion import un_ciclo  # noqa: E402, F401
from tests.test_tormentas_fuentes import grib, grib_europeo  # noqa: E402

UTC = timezone.utc
CORRIDA = datetime(2026, 12, 24, 18, tzinfo=UTC)
PREVIA = CORRIDA - ambiente.CADA
#: A estas horas ya debía estar la corrida de las 18, y la de las 12 todavía se acepta.
EMISION = {"gfs": datetime(2026, 12, 25, 0, 30, tzinfo=UTC), "ec": datetime(2026, 12, 25, 3, 0, tzinfo=UTC)}
#: Como en los índices de la NOAA; la lluvia instantánea está para que haya un parecido que no se debe tomar.
LINEAS = {"cape": "CAPE:surface:{h} hour fcst", "agua": "PWAT:entire atmosphere (considered as a single layer):{h} hour fcst",
          "humedad": "RH:700 mb:{h} hour fcst", "lluvia": "PRATE:surface:{a}-{h} hour ave fcst"}


@functools.cache
def _archivo_gfs(corrida: datetime, hora: int, valor: float, dice: datetime, es_hora: int, cruzado: bool) -> tuple[bytes, bytes]:
    """El índice y el archivo. ``dice`` y ``es_hora``: lo que lleva adentro. ``cruzado``: la humedad de 700 está donde el índice pone el agua."""
    lineas, cuerpo = [], b""
    for n, (nombre, linea) in enumerate(LINEAS.items(), 1):
        es = {"agua": "humedad", "humedad": "agua"}.get(nombre, nombre) if cruzado else nombre
        lineas.append(f"{n}:{len(cuerpo)}:d={corrida:%Y%m%d%H}:{linea.format(h=hora, a=hora - 6)}:")
        cuerpo += grib(dice, valor / 1000 if es == "lluvia" else valor, es, es_hora, pico=0)
    lineas.append(f"9:{len(cuerpo)}:d={corrida:%Y%m%d%H}:TMP:2 m above ground:{hora} hour fcst:")
    return "\n".join(lineas).encode(), cuerpo + b"GRIB"


@functools.cache
def _archivo_ec(corrida: datetime, hora: int, valor: float, dice: datetime, es_hora: int, cruzado: bool) -> tuple[bytes, bytes]:
    cuerpo = grib_europeo(valor, dataDate=int(f"{dice:%Y%m%d}"), dataTime=dice.hour * 100, endStep=es_hora, shortName="2t" if cruzado else "tcwv")
    indice = {"date": f"{corrida:%Y%m%d}", "time": f"{corrida:%H%M}", "levtype": "sfc", "param": "tcwv", "_offset": 0, "_length": len(cuerpo)}
    return json.dumps(indice).encode(), cuerpo


ARCHIVO = {"gfs": _archivo_gfs, "ec": _archivo_ec}
FORMA = {"gfs": re.compile(r"/gfs\.(\d{8})/(\d\d)/atmos/gfs\.t\d\dz\.pgrb2\.0p25\.f(\d{3})(\.idx)?$"),
         "ec": re.compile(r"/(\d{8})/(\d\d)z/ifs/0p25/oper/\d{14}-(\d+)h-oper-fc(\.index|\.grib2)$")}


class Servidores:
    """``mal[nombre de la copia]``: qué le pasa. ``esperas``: lo que se durmió, que corre el reloj de mentira."""

    def __init__(self, modelo: str, carpeta, **mal):
        self.modelo, self.carpeta, self.mal, self.pedidos, self.esperas, self.avisos = modelo, carpeta, mal, [], [], []
        self.fuente, self.ahora, self.juntos, self.mas_juntos, self._uno = ambiente.FUENTES[modelo], 0.0, 0, 0, threading.Lock()

    def contesta(self, r: httpx.Request) -> httpx.Response:
        copia = next(c for c in self.fuente.copias if str(r.url).startswith(c.base))
        with self._uno:
            self.pedidos.append(copia.nombre)
            self.juntos += 1
            self.mas_juntos = max(self.mas_juntos, self.juntos)
        try:
            time.sleep(0.002)  # para que los que van juntos se vean juntos
            if self.mal.get(copia.nombre) == "callada":
                raise httpx.ReadTimeout("20 segundos sin recibir nada")
            dia, hh, hora, extension = FORMA[self.modelo].search(str(r.url).removeprefix(copia.base)).groups()
            return self._sirve(copia, datetime.strptime(dia + hh, "%Y%m%d%H").replace(tzinfo=UTC), int(hora), extension in (".idx", ".index"), r)
        finally:
            with self._uno:
                self.juntos -= 1

    def _sirve(self, copia, corrida, hora, es_indice, r) -> httpx.Response:
        mal = self.mal.get(copia.nombre)
        if callable(mal):
            mal = mal(corrida)
        if isinstance(mal, httpx.Response):
            return mal
        cruda = ARCHIVO[self.modelo](corrida, hora, 40 if copia is self.fuente.copias[0] else 50, PREVIA if mal == "otra corrida" else corrida,
                                     hora + 6 if mal == "otra hora" else hora, mal == "otro campo")[not es_indice]
        if mal == "página":
            return httpx.Response(200, content=b"<html>Mantenimiento</html>")
        if es_indice:
            return httpx.Response(200, content=cruda)
        desde, hasta = map(int, re.fullmatch(r"bytes=(\d+)-(\d+)", r.headers["Range"]).groups())
        parte = cruda[desde:hasta + 1]
        if mal == "dañada":
            parte = parte[:len(parte) // 2] + bytes(len(parte) - len(parte) // 2)
        return httpx.Response(206, content=parte[:-9] if mal == "cortada" else parte)

    def duerme(self, segundos: float) -> None:
        self.esperas.append(segundos)
        self.ahora += segundos
        assert self.ahora < 10 * ambiente.PLAZO_S, "insiste sin fin"

    def red(self, direccion, tramo) -> bytes:
        with httpx.Client(transport=httpx.MockTransport(self.contesta)) as c:
            return pide(c, direccion, tramo, self.duerme, obedece=True)

    def trae(self, corrida: datetime = CORRIDA):
        return self.guardado()(self.modelo, corrida)

    def guardado(self) -> ambiente.Trae:
        return ambiente.guardado(self.carpeta, self.red, self.avisos.append, self.duerme, lambda: self.ahora)

    def reciente(self):
        return ambiente.reciente(self.modelo, EMISION[self.modelo], self.guardado(), self.avisos.append)


@pytest.fixture(autouse=True)
def europeo_corto(monkeypatch):
    """Del europeo, un solo campo: alcanza para ver de qué copia sale, y el GRIB de los otros dos cambia con la versión de la biblioteca."""
    monkeypatch.setattr(ecmwf, "CAMPOS", {"agua": ecmwf.CAMPOS["agua"]})


def primera(modelo: str) -> str:
    return ambiente.FUENTES[modelo].copias[0].nombre


def segunda(modelo: str) -> str:
    return ambiente.FUENTES[modelo].copias[1].nombre


LOS_DOS = pytest.mark.parametrize("modelo", ["gfs", "ec"])


@LOS_DOS
def test_con_la_primera_copia_bien_la_segunda_no_se_toca(modelo, tmp_path):
    s = Servidores(modelo, tmp_path)
    a = s.trae()
    assert (a.corrida, a.copia, a.campos["agua"].min()) == (CORRIDA, primera(modelo), 40)
    assert set(s.pedidos) == {primera(modelo)} and s.avisos == [] and s.esperas == []


FALTA = httpx.Response(404)


@LOS_DOS
@pytest.mark.parametrize("mal", [FALTA, httpx.Response(500), httpx.Response(503), "página", "cortada", "dañada", "otra corrida", "otra hora",
                                 "otro campo"], ids=lambda m: m if isinstance(m, str) else f"HTTP {m.status_code}")
def test_si_la_primera_falta_o_trae_otra_cosa_se_usa_la_misma_corrida_de_la_segunda(modelo, mal, tmp_path):
    s = Servidores(modelo, tmp_path, **{primera(modelo): mal})
    a = s.trae()
    minimos = [float(v.min()) for n, v in sorted(a.campos.items()) if n != "lluvia"]
    assert (a.corrida, a.copia) == (CORRIDA, segunda(modelo)) and minimos == [50] * len(minimos)
    (aviso,) = s.avisos
    assert f"24/12 18Z: se usó la copia de {segunda(modelo)}" in aviso and f"copia de {primera(modelo)}: " in aviso


@LOS_DOS
def test_un_pedazo_mas_corto_que_el_pedido_se_insiste_y_no_llega_a_abrirse(modelo, tmp_path):
    s = Servidores(modelo, tmp_path, **{primera(modelo): "cortada"})
    assert s.trae().copia == segunda(modelo)
    assert re.search(r"HTTP 206, \d+ bytes", s.avisos[0]) and {2.0, 4.0} <= set(s.esperas)


@LOS_DOS
def test_si_a_la_primera_le_falta_un_solo_archivo_no_se_mezclan_las_dos(modelo, tmp_path):
    """La corrida se está publicando: ya están las primeras horas y la última no."""
    s = Servidores(modelo, tmp_path)
    sirve = s._sirve
    s._sirve = lambda copia, corrida, hora, *r: FALTA if copia.nombre == primera(modelo) and hora == 18 else sirve(copia, corrida, hora, *r)
    a = s.trae()
    assert a.copia == segunda(modelo) and [float(h.min()) for h in a.campos["agua"]] == [50] * len(a.campos["agua"])


@LOS_DOS
def test_de_la_segunda_se_exige_lo_mismo_y_si_ninguna_sirve_se_dice_que_paso_con_cada_una(modelo, tmp_path):
    s = Servidores(modelo, tmp_path, **{primera(modelo): FALTA, segunda(modelo): "otra corrida"})
    with pytest.raises(FuenteError, match=f"copia de {primera(modelo)}: .*HTTP 404.*; copia de {segunda(modelo)}: .*distinta"):
        s.trae()
    assert list(tmp_path.rglob("*.npz")) == []


@LOS_DOS
def test_si_ninguna_tiene_la_corrida_que_toca_se_usa_la_anterior_y_el_documento_dice_cual_falta(modelo, tmp_path):
    def solo_la_previa(corrida):
        return FALTA if corrida == CORRIDA else None
    s = Servidores(modelo, tmp_path, **{primera(modelo): solo_la_previa, segunda(modelo): solo_la_previa})
    a = s.reciente()
    assert (a.corrida, a.copia) == (PREVIA, primera(modelo)) and "corrida 24/12 18Z, no sirve" in s.avisos[0]
    assert ambiente.ficha(modelo, a, EMISION[modelo]) == {"fuente": s.fuente.texto, "corrida": PREVIA, "copia": primera(modelo), "tocaba": CORRIDA}
    s.mal = {primera(modelo): FALTA}
    assert ambiente.ficha(modelo, s.reciente(), EMISION[modelo]) == {"fuente": s.fuente.texto, "corrida": CORRIDA, "copia": segunda(modelo)}


@LOS_DOS
def test_si_ninguna_copia_da_ninguna_corrida_no_hay_modelo_y_se_dice(modelo, tmp_path):
    s = Servidores(modelo, tmp_path, **{primera(modelo): FALTA, segunda(modelo): FALTA})
    assert s.reciente() is None
    assert ambiente.ficha(modelo, None, EMISION[modelo]) == {"fuente": s.fuente.texto, "corrida": None, "tocaba": CORRIDA}


# --- Cuando no contesta -----------------------------------------------------------------------------------------------

@LOS_DOS
def test_a_la_copia_que_no_contesta_no_se_le_pide_nada_mas_en_la_vuelta(modelo, tmp_path):
    """Cada pedido colgado cuesta 66 segundos. Si las dos se cuelgan, son dos veces eso por modelo, y no otra vez por cada archivo y cada corrida: la
    vuelta alcanza a salir sin el modelo."""
    s = Servidores(modelo, tmp_path, **{primera(modelo): "callada", segunda(modelo): "callada"})
    assert s.reciente() is None
    assert s.pedidos.count(primera(modelo)) <= 3 * 6 and s.pedidos.count(segunda(modelo)) <= 3 * ambiente.A_LA_VEZ
    assert "ya había dejado un pedido sin contestar" in s.avisos[-1]


@LOS_DOS
def test_si_solo_la_primera_no_contesta_sale_la_misma_corrida_de_la_segunda(modelo, tmp_path):
    s = Servidores(modelo, tmp_path, **{primera(modelo): "callada"})
    a = s.reciente()
    assert (a.corrida, a.copia) == (CORRIDA, segunda(modelo)) and s.pedidos.count(primera(modelo)) <= 3 * 6


def test_quien_contesta_que_no_lo_tiene_no_es_quien_no_contesta(tmp_path):
    """Un 404 de la corrida nueva no impide pedirle la anterior."""
    s = Servidores("gfs", tmp_path, Amazon=lambda c: FALTA if c == CORRIDA else None, Google=FALTA)
    assert (s.reciente().corrida, s.reciente().copia) == (PREVIA, "Amazon")


def test_a_los_modelos_se_les_corta_antes_y_a_lo_demas_no():
    cortes = []

    def contesta(r):
        cortes.append(r.extensions["timeout"]["read"])
        return httpx.Response(200, content=b"x")
    with httpx.Client(transport=httpx.MockTransport(contesta), timeout=60) as c:
        red = ciclo.de_internet(c)
        assert red.modelo("https://x.test/a", None) == b"x"
        pide(c, "https://x.test/a")
    assert cortes == [ambiente.CALLADO_S, 60] and 2 * 2 * (3 * ambiente.CALLADO_S + 6) < 480 - 80


def test_las_direcciones_de_las_copias():
    """Escritas aparte: con una letra cambiada, la segunda copia parecería no tener nunca la corrida."""
    assert {(n, c.nombre, c.base) for n, f in ambiente.FUENTES.items() for c in f.copias} == {
        ("gfs", "Amazon", "https://noaa-gfs-bdp-pds.s3.amazonaws.com"), ("gfs", "Google", "https://storage.googleapis.com/global-forecast-system"),
        ("ec", "Google", "https://storage.googleapis.com/ecmwf-open-data"), ("ec", "Amazon", "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com")}


# --- Cuando pide esperar ----------------------------------------------------------------------------------------------

def test_si_la_segunda_pide_esperar_se_insiste_con_pausas_y_de_a_dos(tmp_path):
    """La de Amazon contestó 503 a 28 de 48 pedidos el 30 de diciembre de 2026."""
    s = Servidores("ec", tmp_path, Google=FALTA)
    sirve, van = s._sirve, []

    def a_ratos(copia, *r):
        van.append(copia.nombre)
        return httpx.Response(503) if copia.nombre == "Amazon" and van.count("Amazon") <= 10 else sirve(copia, *r)
    s._sirve = a_ratos
    assert s.trae().copia == "Amazon"
    assert ambiente.PAUSA_S in s.esperas and sum(s.esperas) <= ambiente.PLAZO_S


def test_a_la_segunda_nunca_se_le_piden_mas_de_dos_cosas_a_la_vez(tmp_path):
    s = Servidores("gfs", tmp_path, Amazon=FALTA)
    s.trae()
    assert s.mas_juntos == ambiente.A_LA_VEZ == 2


@LOS_DOS
def test_si_siempre_pide_esperar_se_deja_al_cumplirse_el_plazo_y_ese_plazo_es_uno_para_todas_las_corridas(modelo, tmp_path):
    s = Servidores(modelo, tmp_path, **{primera(modelo): FALTA, segunda(modelo): httpx.Response(503)})
    assert s.reciente() is None
    assert ambiente.PLAZO_S / 2 < s.ahora <= ambiente.PLAZO_S + 6 * ambiente.A_LA_VEZ


def test_si_dice_cuanto_esperar_no_se_insiste_antes(tmp_path):
    s = Servidores("ec", tmp_path, Google=FALTA)
    sirve, dichas = s._sirve, []

    def una_vez(copia, *r):
        if copia.nombre == "Amazon" and not dichas:
            dichas.append(1)
            return httpx.Response(429, headers={"Retry-After": "40"})
        return sirve(copia, *r)
    s._sirve = una_vez
    assert s.trae().copia == "Amazon" and s.esperas == [40]


def test_si_pide_esperar_mas_que_el_plazo_no_se_espera(tmp_path):
    s = Servidores("ec", tmp_path, Google=FALTA, Amazon=httpx.Response(503, headers={"Retry-After": "3600"}))
    with pytest.raises(FuenteError, match="HTTP 503"):
        s.trae()
    assert s.esperas == []


def test_la_red_de_verdad_obedece_la_pausa_que_le_piden():
    pedidos = []

    def contesta(r):
        pedidos.append(r)
        return httpx.Response(503, headers={"Retry-After": "40"})
    with httpx.Client(transport=httpx.MockTransport(contesta)) as c, pytest.raises(FuenteError) as e:
        ciclo.de_internet(c).modelo("https://x.test/a", None)
    assert (e.value.estado, e.value.pausa, len(pedidos)) == (503, 40, 1)


@pytest.mark.parametrize("cabecera", [{}, {"Retry-After": "Wed, 30 Dec 2026 23:59:59 GMT"}, {"Retry-After": "2"}, {"Retry-After": "-5"}])
def test_sin_una_pausa_clara_o_con_una_corta_se_insiste_como_siempre(cabecera):
    pedidos, esperas = [], []

    def contesta(r):
        pedidos.append(r)
        return httpx.Response(503, headers=cabecera)
    with httpx.Client(transport=httpx.MockTransport(contesta)) as c, pytest.raises(FuenteError):
        pide(c, "https://x.test/a", None, esperas.append, obedece=True)
    assert len(pedidos) == 3 and esperas == [2, 4]


def test_a_las_demas_fuentes_la_cabecera_no_les_cambia_nada():
    esperas = []
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503, headers={"Retry-After": "40"}))) as c, pytest.raises(FuenteError):
        pide(c, "https://x.test/a", None, esperas.append)
    assert esperas == [2, 4]


@pytest.mark.parametrize("en", ["primera", "segunda"])
def test_si_a_la_vuelta_se_le_acaba_el_tiempo_no_se_toma_por_una_copia_mala(en, tmp_path):
    pedidas = []

    def red(direccion, _tramo):
        pedidas.append(direccion)
        if en == "segunda" and direccion.startswith(gfs.BASE):
            raise FuenteError("HTTP 404", 404)
        raise Basta("se acabó el tiempo")
    with pytest.raises(Basta):
        ambiente.reciente("gfs", EMISION["gfs"], ambiente.guardado(tmp_path, red), print)
    assert len(pedidas) == (1 if en == "primera" else 2)


# --- Lo guardado ------------------------------------------------------------------------------------------------------

def test_de_que_copia_salio_se_recuerda_y_lo_guardado_lo_lee_tambien_la_version_anterior(tmp_path):
    s = Servidores("gfs", tmp_path, Amazon=FALTA)
    s.trae()
    s.pedidos.clear()
    assert s.trae().copia == "Google" and s.pedidos == []
    (ruta,) = (tmp_path / "ambiente/gfs").glob("*.npz")
    with np.load(ruta, allow_pickle=False) as z:
        assert set(z.files) == set(gfs.CAMPOS)  # la anterior toma por campo todo lo que haya aquí


def test_lo_guardado_antes_de_que_hubiera_dos_copias_es_de_la_primera(tmp_path):
    carpeta = tmp_path / "ambiente/ec"
    carpeta.mkdir(parents=True)
    np.savez_compressed(carpeta / f"{CORRIDA:%Y%m%d%H}.npz", agua=np.zeros((2, 3, 3), np.float32))
    assert Servidores("ec", tmp_path).trae().copia == "Google"


def test_si_lo_guardado_se_dana_y_ya_contesta_la_primera_no_queda_la_nota_de_la_otra(tmp_path):
    s = Servidores("gfs", tmp_path, Amazon=FALTA)
    s.trae()
    (ruta,) = (tmp_path / "ambiente/gfs").glob("*.npz")
    ruta.write_bytes(b"")
    s.mal = {}
    assert [s.trae().copia, s.trae().copia] == ["Amazon", "Amazon"]


def test_la_nota_se_borra_con_su_corrida(tmp_path, monkeypatch):
    def bajar(corrida, red):
        red(gfs.direccion(corrida, 6), None)
        return gfs.Ambiente(corrida, {"agua": np.zeros((3, 2, 2), np.float32)})

    def red(direccion, _tramo):
        if direccion.startswith(gfs.BASE):
            raise FuenteError("HTTP 404", 404)
        return b""
    monkeypatch.setitem(ambiente.FUENTES, "gfs", dataclasses.replace(ambiente.FUENTES["gfs"], bajar=bajar))
    trae = ambiente.guardado(tmp_path, red)
    for k in range(4):
        trae("gfs", CORRIDA + timedelta(hours=6 * k))
    quedan = sorted(p.name for p in (tmp_path / "ambiente/gfs").iterdir())
    assert quedan == [f"20261225{h}.{x}" for h in ("00", "06", "12") for x in ("copia", "npz")]


# --- El documento -----------------------------------------------------------------------------------------------------

def test_un_calculo_sin_modelos_dice_la_corrida_que_faltaba(un_ciclo):  # noqa: F811
    """La imagen es de las 22:10: ya debían estar el GFS de las 12 y el europeo de las 12."""
    _, doc, _ = un_ciclo
    assert [(a["corrida"], a["tocaba"]) for a in doc["ambiente"]] == [(None, "2026-12-24T12:00:00Z")] * 2


def test_el_contrato_acepta_lo_que_dicen_las_copias_y_lo_de_antes(tmp_path):
    """El sitio y el programa que calcula se actualizan por separado: conviven documentos con y sin estos datos."""
    doc = json.loads((vuelta.VALIDAR.parent / "ejemplos/tormentas.json").read_bytes())
    ruta, gfs_, ec = tmp_path / "doc.json", *(f.texto for f in ambiente.FUENTES.values())

    def revisa(uno, otro):
        ruta.write_bytes(documento.escribe(doc | {"ambiente": [{"fuente": gfs_, **uno}, {"fuente": ec, **otro}]}))
        vuelta.revisa(ruta)
    h = "2026-12-24T12:00:00Z"
    revisa({"corrida": h}, {"corrida": None})
    revisa({"corrida": h, "copia": "Google"}, {"corrida": h, "copia": "Google", "tocaba": "2026-12-24T18:00:00Z"})
    with pytest.raises(ValueError, match="no cumple el contrato"):
        revisa({"corrida": h, "copia": ""}, {"corrida": None})
