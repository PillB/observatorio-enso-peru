"""Las hectáreas inundadas que ve el radar en Piura. Las respuestas son las del 29 de diciembre de 2026 a las 15:03 UTC, enteras: las
escenas de los últimos 15 días y las cuatro imágenes de la pasada de las 6:01 de ese día."""

import json
import struct
from pathlib import Path

import pytest

from enso.tablero import ext_inundado, ext_ritmo
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso, pedir_de

ARCHIVO = pedir_de(Path(__file__).parent / "fixtures" / "tablero" / "inundado")
AHORA, PASADA = "2026-12-29T15:03:00Z", "2026-12-29T11:01:46Z"
#: Las mismas imágenes, contadas aparte con otra biblioteca: los distritos dibujados como una imagen y sumados con numpy.
CONTADO_APARTE = {"200801": 11223, "200703": 2939, "200507": 1447, "200804": 734, "200114": 610, "200604": 322, "200101": 160, "200504": 153, "200104": 120}


class Satelite:
    """Responde lo archivado y anota qué se le pidió. ``cambia``: clave → función sobre el cuerpo, o una falla."""

    def __init__(self, **cambia):
        self.pedidos, self.cambia = [], cambia

    def __call__(self, clave: str, url: str) -> bytes:
        self.pedidos.append(clave)
        cambio = self.cambia.get(clave.split(".")[0].replace("-", "_"))
        if isinstance(cambio, Exception):
            raise cambio
        cuerpo = ARCHIVO(clave, url)
        return cambio(cuerpo) if cambio else cuerpo


def lee(ahora: str = AHORA, estado: dict | None = None, **cambia):
    satelite = Satelite(**cambia)
    return ext_inundado.inundado(Contexto(desde_iso(ahora), satelite, {} if estado is None else estado)), satelite.pedidos


def por_lugar(lectura) -> dict:
    return {i["ambito"]["codigo"]: i["valor"] for i in lectura.indicadores}


def escenas(cambia):
    """Cambia la lista de escenas, cada una ``(hora, escena)``."""
    def f(cuerpo: bytes) -> bytes:
        d = json.loads(cuerpo)
        d["features"] = [e for e in d["features"] if cambia(e["properties"]) is not False]
        return json.dumps(d).encode()
    return {"inundado_escenas": f}


def test_cada_distrito_da_lo_mismo_que_contado_aparte():
    lectura, _ = lee()
    lugares = por_lugar(lectura)
    total = lugares.pop("20")
    assert set(lugares) == set(CONTADO_APARTE)
    assert all(abs(lugares[c] - v) <= max(5, 0.002 * v) for c, v in CONTADO_APARTE.items()), lugares
    assert total == sum(lugares.values()) and lectura.datos_hasta == desde_iso(PASADA)
    assert {i["nivel"] for i in lectura.indicadores} == {None}, "un área no trae un nivel de peligro"


def test_dice_que_es_un_minimo_y_que_no_ve():
    lectura, _ = lee()
    assert "como mínimo" in lectura.indicadores[0]["nombre"]
    assert "midió 59 de sus 65 distritos y vio inundación en 9" in lectura.detalle and "dentro de las ciudades, ni la altura del agua" in lectura.detalle


def test_una_pasada_ya_medida_no_se_vuelve_a_bajar():
    estado: dict = {}
    antes, _ = lee(estado=estado)
    despues, pedidos = lee("2026-12-29T16:03:00Z", estado=json.loads(json.dumps(estado)))
    assert pedidos == ["inundado-escenas.json"] and por_lugar(despues) == por_lugar(antes)


def test_la_pasada_de_la_noche_no_se_usa():
    """La del 20 de diciembre a las 23:43 cubre Piura y marca el desierto como agua. Sin las de la madrugada del 23 y del 29, vale la del 17."""
    lectura, _ = lee(**escenas(lambda p: p["sensing_date"][:10] not in ("2026-12-23", "2026-12-29")))
    assert f"{lectura.datos_hasta:%Y-%m-%d %H}" == "2026-12-17 11"


def test_un_dia_con_las_dos_pasadas_no_sirve():
    def de_noche(p):
        if p["sensing_date"].startswith("2026-12-20"):
            p["sensing_date"] = "2026-12-23T23:43:19Z"
    lectura, _ = lee(**escenas(lambda p: p["sensing_date"][:10] != "2026-12-29" and de_noche(p)))
    assert f"{lectura.datos_hasta:%Y-%m-%d}" == "2026-12-17", "la imagen del 23 mezclaría la madrugada y la noche"


@pytest.mark.parametrize("falta", ["2026-12-29T11:00:56Z", "2026-12-29T11:01:21Z", "2026-12-29T11:01:46Z"])
def test_una_pasada_que_no_llego_entera_espera(falta):
    """Sin la escena del sur solo falta Sechura, que tiene dos tercios del agua: el total bajaría como si se hubiera ido."""
    lectura, _ = lee(**escenas(lambda p: p["sensing_date"] != falta))
    assert f"{lectura.datos_hasta:%Y-%m-%d}" == "2026-12-23"


def test_por_debajo_del_piso_no_se_nombra_y_sin_nada_el_total_es_cero():
    """Sechura marcó 1 038 ha el 30 de octubre, sin inundación."""
    estado = {"inundado": {"pasada": PASADA, "distritos": {"200801": 1038, "200805": 99, "200804": 100}}}
    assert por_lugar(lee(estado=estado)[0]) == {"20": 100, "200804": 100}
    estado = {"inundado": {"pasada": PASADA, "distritos": {"200801": 1038, "200804": 8}}}
    assert por_lugar(lee(estado=estado)[0]) == {"20": 0}


CORTADA = lambda b: b[:2_000_000]  # noqa: E731
ERROR = b'<?xml version="1.0"?><ServiceExceptionReport><ServiceException>RasterFormatException</ServiceException></ServiceExceptionReport>'


def _con_otro_valor(b: bytes) -> bytes:
    inicio = struct.unpack_from("<I", b, 4)[0] if b[:2] == b"II" else struct.unpack_from(">I", b, 4)[0]
    fin = len(b) - 10 if inicio < len(b) // 2 else inicio - 10
    return b[:fin] + b"\xff" + b[fin + 1:]


@pytest.mark.parametrize("cambio", [CORTADA, lambda b: ERROR, lambda b: b"", _con_otro_valor, FuenteCaida("no respondió a tiempo")])
def test_una_imagen_danada_no_da_un_numero_a_medias(cambio):
    with pytest.raises(FuenteCaida):
        lee(inundado_11=cambio)


def test_si_falla_sigue_la_pasada_anterior_con_su_hora_y_se_avisa():
    estado = {"inundado": {"pasada": "2026-12-23T11:01:48Z", "distritos": {"200801": 11579}}}
    lectura, _ = lee(estado=estado, inundado_11=lambda b: ERROR)
    assert por_lugar(lectura) == {"20": 11579, "200801": 11579} and lectura.datos_hasta == desde_iso("2026-12-23T11:01:48Z")
    assert [c for c, _ in lectura.avisos] == [ext_ritmo.CAIDA]
    assert estado["inundado"]["pasada"] == "2026-12-23T11:01:48Z", "la siguiente corrida la vuelve a pedir"


@pytest.mark.parametrize("ahora, queda", [("2027-01-05T11:00:00Z", "vigente"), ("2027-01-05T12:00:00Z", "atrasado")])
def test_a_los_siete_dias_esta_atrasada(ahora, queda):
    estado = {"inundado": {"pasada": PASADA, "distritos": {"200801": 11221}}}
    lectura, _ = lee(ahora, estado)
    assert {i["estado"] for i in lectura.indicadores} == {queda}


def test_sin_ninguna_pasada_es_una_fuente_caida():
    with pytest.raises(FuenteCaida, match="ninguna pasada"):
        lee(**escenas(lambda p: False))
