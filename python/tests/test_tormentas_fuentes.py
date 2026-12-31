"""Tormentas: lo que se acepta del satélite y del GFS, y qué se dice cuando la fuente cambia (docs/tormentas.md).

Los archivos se arman aquí con la forma real (leída de la NOAA el 24 de diciembre de 2026) y se les hace, uno por uno, un
cambio que una fuente puede hacer sin avisar. Lo que se exige es siempre lo mismo: una falla que diga qué cambió, nunca una
lluvia en otro lugar, de otro tamaño o de otra hora.
"""

from __future__ import annotations

import dataclasses
import io
import json
from datetime import datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
h5py = pytest.importorskip("h5py")

from enso.tablero.pro_red import FuenteError  # noqa: E402
from enso.tormentas import ambiente, ecmwf, gfs, goes, malla  # noqa: E402
from enso.tormentas.rasgos import DEMORA_MIN, VENTANAS  # noqa: E402

UTC = timezone.utc
HORA = datetime(2026, 12, 24, 22, 10, tzinfo=UTC)
CLAVE = "G19/ABI-L2-FLDK-RRQPE-AWIPS/2026/12/24/22/RRQPEF_v3r0_g19_s202612242210221_e202612242219529_c202612242221050.nc"


def nc(cambia=lambda h: None, crudo=0, calidad=0, forma=(5424, 5424), inicio="2026-12-24T22:10:22Z") -> bytes:
    """Un archivo como los de la NOAA: mismos nombres, tipos, escalas y proyección; ``crudo`` llena el disco (0,1 mm/h)."""
    buf = io.BytesIO()
    with h5py.File(buf, "w") as h:
        for nombre, valor, tipo in (("RRQPE", crudo, "i2"), ("DQF", calidad, "i1")):
            h.create_dataset(nombre, shape=forma, dtype=tipo, chunks=(226, 226), compression="gzip", compression_opts=1, fillvalue=valor)
        h["DQF"].attrs["long_name"] = np.bytes_("Rainfall Rate - QPE output quality flags (0-No/1-Yes): Bit 0 : Bad rain rate retrieval; "
                                                "Bit 6 : Retrieval coefficients missing; Bit 7 : Focal plane temperature above threshold")
        h["RRQPE"].attrs.update(units=np.bytes_("mm h-1"), scale_factor=np.float32([0.1]), add_offset=np.float32([0]))
        for eje, borde in (("x", -0.15184399), ("y", 0.15184399)):
            h.create_dataset(eje, data=np.arange(4, dtype="i2")).attrs["add_offset"] = np.float32([borde])
        p = h.create_dataset("goes_imager_projection", data=np.int32(0))
        p.attrs.update(longitude_of_projection_origin=np.float64([-75.0]), perspective_point_height=np.float64([35786023.0]))
        h.attrs["time_coverage_start"] = np.bytes_(inicio)
        cambia(h)
    return buf.getvalue()


def pon(h, donde, nombre, valor):
    h[donde].attrs[nombre] = valor


def test_el_angulo_del_satelite_cae_donde_dice_la_noaa():
    """El ejemplo resuelto de la guía del GOES-R (PUG, vol. 3, 5.1.2.8.1): una cuenta hecha por otros."""
    lat, lon = malla.lat_lon_del_disco(np.array([-0.024052]), np.array([0.095340]))
    assert (lat[0, 0], lon[0, 0]) == pytest.approx((33.846162, -84.690932), abs=2e-5)


def pixel(lat: float, lon: float) -> tuple[int, int]:
    """El píxel del disco que mira a un punto, con la fórmula inversa de la guía (el programa usa la directa)."""
    lat, lon = np.radians(lat), np.radians(lon)
    e2 = 1 - (malla.RADIO_POLO / malla.RADIO_ECUADOR) ** 2
    gc = np.arctan((1 - e2) * np.tan(lat))
    r = malla.RADIO_POLO / np.sqrt(1 - e2 * np.cos(gc) ** 2)
    d = np.radians(-75.0)
    sx = malla.ALTURA + malla.RADIO_ECUADOR - r * np.cos(gc) * np.cos(lon - d)
    sy, sz = -r * np.cos(gc) * np.sin(lon - d), r * np.sin(gc)
    y, x = np.arctan(sz / sx), np.arcsin(-sy / np.sqrt(sx**2 + sy**2 + sz**2))
    return round((malla.BORDE - y) / malla.ANGULO), round((x + malla.BORDE) / malla.ANGULO)


def test_un_pixel_del_disco_cae_en_su_celda_y_no_en_la_vecina():
    """Se enciende el píxel del disco que mira a Piura (5,19 S, 80,63 O)."""
    fila, columna = pixel(-5.19, -80.63)

    def enciende(h):
        h["RRQPE"][fila - 1:fila + 2, columna - 1:columna + 2] = 250

    lluvia = goes.leer(nc(enciende), CLAVE).lluvia
    f, c = np.unravel_index(np.argmax(lluvia), lluvia.shape)
    assert (f, c) == malla.celda(-5.19, -80.63)
    assert lluvia[f, c] == pytest.approx(25.0)
    assert lluvia[f - 4:f + 5, c - 4:c + 5].sum() == pytest.approx(lluvia.sum())


def test_la_hora_del_nombre_manda_y_el_ultimo_creado_reemplaza():
    otra = CLAVE.replace("_c202612242221050", "_c202612242230000")
    lista = f"<ListBucketResult><Key>{otra}</Key><Key>{CLAVE}</Key></ListBucketResult>"
    assert goes.leer_lista(lista) == {HORA: otra}


def test_una_hora_todavia_sin_archivos_no_es_una_falla():
    assert goes.leer_lista("<ListBucketResult><KeyCount>0</KeyCount></ListBucketResult>") == {}


@pytest.mark.parametrize("texto, dice", [
    ("<html>Attention Required!</html>", "se esperaba la lista"),
    ("<ListBucketResult><Key>G19/ABI/lluvia_v4.nc</Key></ListBucketResult>", "ya no se llaman"),
    (f"<ListBucketResult><Key>{CLAVE.replace('_g19_', '_g20_')}</Key></ListBucketResult>", "no se reconoce la hora"),
])
def test_una_lista_que_cambio_se_dice(texto, dice):
    with pytest.raises(FuenteError, match=dice):
        goes.leer_lista(texto)


#: Cada cambio y la palabra que tiene que aparecer en la falla: decir «falló» sin decir qué no sirve para arreglarlo.
DERIVAS = {
    "otra unidad": (dict(cambia=lambda h: pon(h, "RRQPE", "units", np.bytes_("kg m-2 s-1"))), "unidad"),
    "otra escala": (dict(cambia=lambda h: pon(h, "RRQPE", "scale_factor", np.float32([0.01]))), "escala"),
    "un desplazamiento nuevo": (dict(cambia=lambda h: pon(h, "RRQPE", "add_offset", np.float32([-9]))), "suma"),
    "el satélite se movió": (dict(cambia=lambda h: pon(h, "goes_imager_projection", "longitude_of_projection_origin", np.float64([-137.0]))), "longitud"),
    "otra resolución": (dict(forma=(2712, 2712)), "forma"),
    "el disco empieza en otro borde": (dict(cambia=lambda h: pon(h, "x", "add_offset", np.float32([-0.1518160]))), "borde x"),
    "el contenido es de otra hora": (dict(inicio="2026-12-24T21:10:22Z"), "contenido 2026-12-24T21:10:22Z"),
    "cambió lo que dice cada bit": (dict(cambia=lambda h: pon(h, "DQF", "long_name", np.bytes_("Bit 6 : Bad rain rate retrieval"))), "bit 6 de la marca"),
    "renombraron la variable": (dict(cambia=lambda h: h.move("RRQPE", "RainRate")), "no se pudo leer"),
    "todo marcado como malo": (dict(calidad=1), "tiene dato bueno"),
    "todo sin dato": (dict(crudo=-1), "tiene dato bueno"),
    "valores imposibles": (dict(crudo=1010), "máximo del producto"),
}


@pytest.mark.parametrize("nombre", DERIVAS)
def test_un_cambio_en_el_archivo_del_satelite_se_dice(nombre):
    cambio, dice = DERIVAS[nombre]
    with pytest.raises(FuenteError, match=dice):
        goes.leer(nc(**cambio), CLAVE)


def test_un_archivo_cortado_o_una_pagina_web_no_se_leen_como_lluvia():
    entero = nc()
    for contenido in (entero[:len(entero) // 2], b"<html>403</html>", b""):
        with pytest.raises(FuenteError, match="no se pudo leer"):
            goes.leer(contenido, CLAVE)


def test_seco_y_sin_dato_no_son_lo_mismo():
    """Una franja marcada como mala queda sin dato; el resto, cero. En el borde del mínimo, la imagen sirve; pasado, no."""
    def franja(parte):
        filas = malla.RECORTE[0]
        alto = int((filas.stop - filas.start) * parte)
        return lambda h: h["DQF"].__setitem__((slice(filas.start, filas.start + alto), slice(None)), 1)

    imagen = goes.leer(nc(franja(0.12)), CLAVE)
    assert np.isnan(imagen.lluvia[0]).all() and (imagen.lluvia[-1] == 0).all()
    assert goes.MINIMO_VALIDO <= imagen.valida < 1
    with pytest.raises(FuenteError, match="tiene dato bueno"):
        goes.leer(nc(franja(0.3)), CLAVE)


@pytest.mark.parametrize("calidad, sirve", [(0, True), (64, True), (1, False), (65, False), (32, False), (-128, False), (-64, False)])
def test_la_marca_de_calidad_es_de_bits_y_la_de_coeficientes_vecinos_no_borra_el_nucleo(calidad, sirve):
    """El 25 de diciembre de 2026 a las 01:30 UTC, la tormenta sobre Piura llevaba la marca 64 en todo su centro: leerla como
    «malo» dejaba un hueco donde más llovía. -128 y -64 son los bits 7 y 7+6 en un entero con signo, como viene el archivo."""
    def nucleo(h):
        h["RRQPE"][3380:3420, 2560:2600] = 300
        h["DQF"][3380:3420, 2560:2600] = calidad
    lluvia = goes.leer(nc(nucleo), CLAVE).lluvia
    assert (np.nanmax(lluvia) == 30) == sirve and np.isnan(lluvia).any() != sirve


def test_una_imagen_mala_no_impide_usar_las_demas_y_se_avisa_cual():
    claves = [CLAVE.replace("s20261224221", f"s2026122422{m}") for m in (1, 2, 3)]
    contenido = {k: nc(inicio=f"2026-12-24T22:{m}0:22Z") for k, m in zip(claves, (1, 2, 3))}
    contenido[claves[1]] = b"cortado"
    dichos = []
    salen = goes.bajar(lambda u: contenido[u.removeprefix(goes.BASE)], claves, dichos.append)
    assert [i.hora.minute for i in salen] == [10, 30]
    assert len(dichos) == 1 and claves[1] in dichos[0]


# --- GFS ------------------------------------------------------------------------------------------------------------

INDICE = """1:0:d=2026122418:PRMSL:mean sea level:6 hour fcst:
2:1000:d=2026122418:PWAT:entire atmosphere (considered as a single layer):6 hour fcst:
3:1800:d=2026122418:PRATE:surface:6 hour fcst:
4:2500:d=2026122418:PRATE:surface:0-6 hour ave fcst:
5:3300:d=2026122418:CAPE:180-0 mb above ground:6 hour fcst:
6:4000:d=2026122418:CAPE:surface:6 hour fcst:
7:4900:d=2026122418:RH:700 mb:6 hour fcst:
8:5600:d=2026122418:TMP:2 m above ground:6 hour fcst:"""


def test_del_indice_se_toma_el_campo_y_no_su_parecido():
    """Hay dos PRATE (instantánea y promedio) y dos CAPE: tomar la otra daría números creíbles y equivocados."""
    assert {n: gfs.tramo(INDICE, n) for n in gfs.CAMPOS} == {
        "cape": (4000, 900), "agua": (1000, 800), "humedad": (4900, 700), "lluvia": (2500, 800)}


def test_si_el_indice_ya_no_trae_el_campo_se_dice_cual():
    with pytest.raises(FuenteError, match="PWAT"):
        gfs.tramo(INDICE.replace("PWAT", "TCWV"), "agua")


@pytest.mark.parametrize("fuente, emision, corrida", [
    ("gfs", "2026-12-24T22:59", "2026-12-24T12"), ("gfs", "2026-12-24T23:00", "2026-12-24T18"),
    ("gfs", "2026-12-25T04:59", "2026-12-24T18"), ("gfs", "2026-12-25T05:00", "2026-12-25T00"),
    ("ec", "2026-12-25T01:59", "2026-12-24T12"), ("ec", "2026-12-25T02:00", "2026-12-24T18")])
def test_la_corrida_es_la_ultima_que_ya_estaba_publicada(fuente, emision, corrida):
    """En el borde de la demora (5 horas el GFS, 8 el europeo): usar una que aún no existía haría trampa en las pruebas con
    días pasados. El 24 de diciembre de 2026 la europea de las 18 UTC apareció a las 00:27."""
    assert ambiente.FUENTES[fuente].corrida_para(datetime.fromisoformat(emision).replace(tzinfo=UTC)) == datetime.fromisoformat(f"{corrida}:00").replace(tzinfo=UTC)


#: Lo que dicen de sí mismos los mensajes de la NOAA (sección 4 de los archivos del 30 de diciembre de 2026, corrida de las 12 UTC): disciplina,
#: categoría, número, superficie y nivel.
SON = {"cape": (0, 7, 6, 1, 0), "agua": (0, 1, 3, 200, 0), "humedad": (0, 1, 1, 100, 700), "lluvia": (0, 1, 7, 1, 0)}


def grib(corrida: datetime, valor: float, nombre: str = "agua", hora: int = 6, pico: float = 7, promedio=None, **cambia) -> bytes:
    """``promedio``: si es el de las 6 horas que terminan en ``hora``; si no se dice, lo es la lluvia. ``cambia``: claves con otro valor."""
    ec = pytest.importorskip("eccodes")
    g = ec.codes_grib_new_from_samples("regular_ll_sfc_grib2")
    try:
        for k, v in {"Ni": 1440, "Nj": 721, "latitudeOfFirstGridPointInDegrees": 90, "longitudeOfFirstGridPointInDegrees": 0,
                     "latitudeOfLastGridPointInDegrees": -90, "longitudeOfLastGridPointInDegrees": 359.75,
                     "iDirectionIncrementInDegrees": 0.25, "jDirectionIncrementInDegrees": 0.25,
                     "dataDate": int(f"{corrida:%Y%m%d}"), "dataTime": corrida.hour * 100}.items():
            ec.codes_set(g, k, v)
        es_promedio = nombre == "lluvia" if promedio is None else promedio
        de_que = dict(zip(("discipline", "parameterCategory", "parameterNumber", "typeOfFirstFixedSurface", "level"), SON[nombre]))
        for k, v in (({"productDefinitionTemplateNumber": 8, "typeOfStatisticalProcessing": 0} if es_promedio else {}) | de_que
                     | {"stepRange": f"{hora - 6}-{hora}" if es_promedio else f"{hora}"} | cambia).items():
            ec.codes_set(g, k, v)
        valores = np.full((721, 1440), valor)
        valores[round((90 + 5) / 0.25), round((360 - 80) / 0.25)] = valor + pico  # 5 S, 80 O
        ec.codes_set_values(g, valores.ravel())
        return ec.codes_get_message(g)
    finally:
        ec.codes_release(g)


CORRIDA = datetime(2026, 12, 24, 18, tzinfo=UTC)


def test_el_campo_del_modelo_queda_en_su_lugar():
    campo = gfs.a_malla(gfs.leer(grib(CORRIDA, 40), "agua", CORRIDA, 6))
    f, c = np.unravel_index(np.argmax(campo), campo.shape)
    assert abs(malla.latitudes()[f] + 5) <= malla.PASO and abs(malla.longitudes()[c] + 80) <= malla.PASO
    assert campo.min() == pytest.approx(40, abs=0.01)


def test_una_corrida_distinta_o_un_valor_imposible_se_dicen():
    with pytest.raises(FuenteError, match="corrida o grilla distinta"):
        gfs.leer(grib(CORRIDA - timedelta(hours=6), 40), "agua", CORRIDA, 6)
    with pytest.raises(FuenteError, match="fuera de 0 a 90"):
        gfs.leer(grib(CORRIDA, 84), "agua", CORRIDA, 6)  # 84 + 7


@pytest.mark.parametrize("nombre", gfs.CAMPOS)
def test_cada_campo_del_gfs_se_reconoce_por_lo_que_dice_de_si_mismo(nombre):
    assert gfs.leer(grib(CORRIDA, 0.05, nombre, 12, pico=0), nombre, CORRIDA, 12).max() == pytest.approx(0.05, abs=1e-3)


@pytest.mark.parametrize("cambia", [
    {"parameterNumber": 1}, {"parameterCategory": 7}, {"discipline": 2}, {"typeOfFirstFixedSurface": 1}, {"hora": 12}, {"promedio": True}])
def test_un_mensaje_entero_del_gfs_que_no_es_el_pedido_se_dice(cambia):
    """Los valores caben en los límites físicos: sin mirar qué es, se usaría la humedad de otra hora o de otra altura."""
    with pytest.raises(FuenteError, match="agua: campo u hora distinta"):
        gfs.leer(grib(CORRIDA, 40, **cambia), "agua", CORRIDA, 6)


def test_la_lluvia_de_las_doce_horas_no_es_la_de_las_ultimas_seis():
    with pytest.raises(FuenteError, match="lluvia: campo u hora distinta"):
        gfs.leer(grib(CORRIDA, 0.05, "lluvia", 12, pico=0, stepRange="0-12"), "lluvia", CORRIDA, 12)


def test_la_humedad_de_otro_nivel_no_es_la_de_700():
    with pytest.raises(FuenteError, match="humedad: campo u hora distinta: llegó .* 850,"):
        gfs.leer(grib(CORRIDA, 40, "humedad", level=850), "humedad", CORRIDA, 6)


def test_si_la_corrida_que_toca_falla_se_usa_la_anterior_y_si_no_ninguna():
    emision, dichos = datetime(2026, 12, 25, 0, 30, tzinfo=UTC), []

    def trae(buena):
        def f(nombre, corrida):
            if corrida != buena:
                raise FuenteError(f"HTTP 404 {corrida:%H}")
            return gfs.Ambiente(corrida, {})
        return f

    previa = CORRIDA - timedelta(hours=6)
    assert ambiente.reciente("gfs", emision, trae(previa), dichos.append).corrida == previa
    assert len(dichos) == 1 and "HTTP 404 18" in dichos[0]
    # Las de hace más de 17 horas no se piden: a las 00:30 quedan la de las 18, la de las 12 y no la de las 06.
    dichos.clear()
    assert ambiente.reciente("gfs", emision, trae(CORRIDA - timedelta(hours=12)), dichos.append) is None
    assert len(dichos) == 2


def test_una_corrida_se_baja_una_vez_y_solo_quedan_las_tres_ultimas(tmp_path, monkeypatch):
    pedidas = []

    def bajar(corrida, red):
        pedidas.append(corrida)
        return gfs.Ambiente(corrida, {"agua": np.full((3, 2, 2), corrida.hour, np.float32)})

    monkeypatch.setitem(ambiente.FUENTES, "gfs", dataclasses.replace(ambiente.FUENTES["gfs"], bajar=bajar))
    trae = ambiente.guardado(tmp_path, None)
    corridas = [CORRIDA + timedelta(hours=6 * k) for k in range(4)]
    for c in [*corridas, corridas[-1]]:
        leida = trae("gfs", c)
        assert leida.corrida == c and leida.campos["agua"][0, 0, 0] == c.hour
    assert pedidas == corridas
    assert sorted(f.name for f in (tmp_path / "ambiente/gfs").iterdir()) == ["2026122500.npz", "2026122506.npz", "2026122512.npz"]


def test_el_ambiente_se_interpola_a_la_mitad_de_la_ventana():
    campo = np.stack([np.full((gfs.FILAS, gfs.COLUMNAS), v, np.float32) for v in (10, 20, 60)])
    a = gfs.Ambiente(CORRIDA, {"agua": campo})
    for horas, espera in ((6, 10), (9, 15), (12, 20), (15, 40), (18, 60), (3, 10), (30, 60)):
        medio = CORRIDA + timedelta(hours=horas)
        assert a.en(medio - timedelta(hours=1), medio + timedelta(hours=1))["agua"].mean() == pytest.approx(espera), horas


# --- ECMWF ----------------------------------------------------------------------------------------------------------

def indice_europeo(**cambia) -> str:
    filas = [{"date": "20261224", "time": "1800", "levtype": "sfc", "param": p, "_offset": i * 1000, "_length": 900 + i} | cambia
             for i, p in enumerate(("cp", "tp", "tcw", "tcwv", "mucape"))]
    return "\n".join(json.dumps(f) for f in filas)


def test_del_indice_europeo_se_toma_el_campo_la_corrida_y_la_superficie():
    assert {n: ecmwf.tramo(indice_europeo(), n, CORRIDA) for n in ecmwf.CAMPOS} == {"tp": (1000, 901), "cape": (4000, 904), "agua": (3000, 903)}
    with pytest.raises(FuenteError, match="corrida 20261224 1200 y se pidió 20261224 1800"):
        ecmwf.tramo(indice_europeo(time="1200"), "tp", CORRIDA)
    with pytest.raises(FuenteError, match="no trae «tp»"):
        ecmwf.tramo(indice_europeo(levtype="pl"), "tp", CORRIDA)


@pytest.mark.parametrize("dana", [lambda m: m[:len(m) // 2] + bytes(len(m) - len(m) // 2), lambda m: m[:-4] + bytes(4), lambda m: m + b"7777",
                                  lambda m: m[:-9] + b"7777", lambda m: b"<htm" + m[4:]],
                         ids=["la segunda mitad en blanco", "sin su final", "le sobra", "le falta un pedazo del medio", "empieza con otra cosa"])
def test_un_mensaje_que_no_esta_entero_no_se_abre(dana):
    """El 30 de diciembre de 2026, en una Mac, ``eccodes`` abrió sin quejarse un mensaje del europeo con la segunda mitad en blanco."""
    with pytest.raises(FuenteError, match="GFS, agua: mensaje incompleto o dañado"):
        gfs.leer(dana(grib(CORRIDA, 40)), "agua", CORRIDA, 6)
    with pytest.raises(FuenteError, match="ECMWF, agua: mensaje incompleto o dañado"):
        ecmwf.leer(dana(grib_europeo(40)), "agua", CORRIDA, 12)


def grib_europeo(valor: float, **cambia) -> bytes:
    ec = pytest.importorskip("eccodes")
    g = ec.codes_grib_new_from_samples("regular_ll_sfc_grib2")
    try:
        for k, v in ({"Ni": 1440, "Nj": 721, "latitudeOfFirstGridPointInDegrees": 90, "longitudeOfFirstGridPointInDegrees": 180,
                      "latitudeOfLastGridPointInDegrees": -90, "longitudeOfLastGridPointInDegrees": 179.75, "iDirectionIncrementInDegrees": 0.25,
                      "jDirectionIncrementInDegrees": 0.25, "dataDate": 20261224, "dataTime": 1800, "shortName": "tcwv", "endStep": 12} | cambia).items():
            ec.codes_set(g, k, v)
        valores = np.full((721, 1440), valor)
        valores[round((90 + 5) / 0.25), round((180 - 80) / 0.25)] = valor + 7  # 5 S, 80 O, contando desde 180°
        ec.codes_set_values(g, valores.ravel())
        return ec.codes_get_message(g)
    finally:
        ec.codes_release(g)


def test_el_europeo_queda_en_el_mismo_lugar_que_el_gfs_aunque_su_grilla_empiece_en_otro_meridiano():
    europeo = ecmwf.leer(grib_europeo(40), "agua", CORRIDA, 12)
    assert np.argmax(europeo) == np.argmax(gfs.leer(grib(CORRIDA, 40), "agua", CORRIDA, 6))


@pytest.mark.parametrize("cambia, dice", [
    ({"longitudeOfFirstGridPointInDegrees": 0, "longitudeOfLastGridPointInDegrees": 359.75}, "grilla o unidad distinta"),
    ({"dataTime": 1200}, "corrida, grilla o unidad distinta"), ({"endStep": 15}, "distinta"), ({"shortName": "2t"}, "llegó .'2t'")])
def test_un_mensaje_europeo_que_no_es_el_pedido_se_dice(cambia, dice):
    with pytest.raises(FuenteError, match=dice):
        ecmwf.leer(grib_europeo(40, **cambia), "agua", CORRIDA, 12)


def test_un_campo_europeo_en_otra_unidad_no_se_lee(monkeypatch):
    campo = ecmwf.CAMPOS["agua"]
    monkeypatch.setitem(ecmwf.CAMPOS, "agua", (*campo[:3], "g m**-2"))
    with pytest.raises(FuenteError, match=r"unidad distinta: llegó .*'kg m\*\*-2'"):
        ecmwf.leer(grib_europeo(40), "agua", CORRIDA, 12)


def test_la_lluvia_europea_acumulada_se_vuelve_mm_por_hora_de_la_ventana():
    """Cae toda entre las horas 12 y 15: 9 mm en 3 horas. Una ventana de 12:30 a 13:30 tiene 3 mm/h; de 14 a 17, un tercio."""
    horas = ecmwf.CAMPOS["tp"][1]
    tp = np.stack([np.full((gfs.FILAS, gfs.COLUMNAS), 0.004 if h <= 12 else 0.013, np.float32) for h in horas])
    otros = np.zeros((2, gfs.FILAS, gfs.COLUMNAS), np.float32)
    a = ecmwf.Ambiente(CORRIDA, {"tp": tp, "cape": otros, "agua": otros})

    def lluvia(desde, hasta):
        return a.en(CORRIDA + timedelta(hours=desde), CORRIDA + timedelta(hours=hasta))["lluvia"].mean()

    assert lluvia(12.5, 13.5) == pytest.approx(3, abs=1e-3)
    assert lluvia(14, 17) == pytest.approx(1, abs=1e-3)
    assert lluvia(18, 21) == 0


def test_la_corrida_del_gfs_mas_vieja_que_se_acepta_todavia_llega_a_la_mitad_de_la_ultima_ventana():
    """Más vieja, su última hora (la 18) se repetiría hacia adelante como si fuera un pronóstico."""
    desde, hasta = VENTANAS[4]
    mitad = timedelta(minutes=(desde + hasta) / 2 - DEMORA_MIN)
    assert gfs.MAXIMO + mitad == timedelta(hours=gfs.HORAS[-1])


def test_la_corrida_europea_mas_vieja_que_se_acepta_todavia_cubre_la_ultima_ventana():
    fin = max(hasta for _, hasta in VENTANAS.values()) - DEMORA_MIN  # minutos desde la emisión
    assert ecmwf.MAXIMO + timedelta(minutes=fin) <= timedelta(hours=ecmwf.CAMPOS["tp"][1][-1])
