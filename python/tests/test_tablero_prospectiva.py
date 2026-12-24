"""Prospectiva: lluvia del ECMWF, crecidas (SONICS) y deslizamientos (SILVIA) del SENAMHI.

La verdad de estas pruebas se contó aparte, con un script suelto, sobre respuestas reales del 24-12-2026.
"""

import copy
import gzip
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("eccodes")

from enso.tablero import pro_archivo, pro_ecmwf, pro_lluvia, pro_red, pro_senamhi, prospectiva  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs" / "tablero" / "contrato"))
import validar  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "tablero" / "prospectiva"
UTC = timezone.utc
AHORA = datetime(2026, 12, 24, 19, 30, tzinfo=UTC)  # 14:30 en Lima
HOY = date(2026, 12, 24)
PIURA = (-5.1525, -80.6578)


def _capa(nombre):
    return gzip.decompress((FIX / f"{nombre}.json.gz").read_bytes())


# --- 3.1.1: el número de la celda correcta --------------------------------------------------------------------------

def _mensajes(ruta):
    """Los mensajes de un GRIB archivado, cortados por el largo que cada uno declara en sus bytes 8 a 15."""
    crudo, i = ruta.read_bytes(), 0
    while i < len(crudo):
        largo = int.from_bytes(crudo[i + 8:i + 16], "big")
        yield crudo[i:i + largo]
        i += largo


@pytest.mark.parametrize("archivo, corrida, paso, umbrales, esperado", [
    ("20261221T00z-36-60", datetime(2026, 12, 21, 0, tzinfo=UTC), "36-60", (20, 50, 100), [73.8, 27.0, 5.8]),
    ("20261222T00z-12-36", datetime(2026, 12, 22, 0, tzinfo=UTC), "12-36", (20, 50, 100), [84.5, 41.5, 10.0]),
    ("20261223T12z-12-36", datetime(2026, 12, 23, 12, tzinfo=UTC), "12-36", (20, 50), [36.9, 8.0]),
])
def test_la_celda_de_piura_da_lo_que_se_leyo_aparte(archivo, corrida, paso, umbrales, esperado):
    fila, columna = pro_lluvia.celda(*PIURA)
    leido = [float(pro_ecmwf.recortar(c, pro_ecmwf.Mensaje("240", HOY, u, paso, 0, len(c)), corrida)[fila, columna])
             for c, u in zip(_mensajes(FIX / f"ecmwf-ep-{archivo}.grib2"), umbrales, strict=True)]
    assert [round(v, 1) for v in leido] == esperado


def test_un_mensaje_que_no_es_el_pedido_se_rechaza():
    contenido = next(_mensajes(FIX / "ecmwf-ep-20261221T00z-36-60.grib2"))
    otro = pro_ecmwf.Mensaje("240", HOY, 50, "36-60", 0, len(contenido))
    with pytest.raises(pro_red.FuenteError, match="se pidió"):
        pro_ecmwf.recortar(contenido, otro, datetime(2026, 12, 21, tzinfo=UTC))


@pytest.mark.parametrize("codigo, cuerpo, pedidos", [(200, b"x" * 50, 3), (206, b"x" * 9, 3), (403, b"", 1), (503, b"", 3)])
def test_un_rango_exige_206_y_el_largo_exacto_y_no_insiste_ante_una_negativa(codigo, cuerpo, pedidos):
    hechos = []
    red = httpx.MockTransport(lambda r: hechos.append(r.headers["range"]) or httpx.Response(codigo, content=cuerpo))
    with httpx.Client(transport=red) as c, pytest.raises(pro_red.FuenteError, match=str(codigo)):
        pro_red.pide(c, "https://ejemplo.test/x", (100, 10), espera=lambda s: None)
    assert hechos == ["bytes=100-109"] * pedidos


# --- 3.1.2: solo ventanas de 07:00 a 07:00 --------------------------------------------------------------------------

@pytest.mark.parametrize("hora, paso, dia", [
    (0, "36-60", date(2026, 12, 22)), (0, "12-36", date(2026, 12, 21)), (12, "24-48", date(2026, 12, 22)),
    (12, "12-36", None), (0, "24-48", None), (0, "0-240", None), (0, "36", None),
])
def test_solo_sirve_la_ventana_que_mide_el_senamhi(hora, paso, dia):
    assert pro_ecmwf.dia_de_ventana(datetime(2026, 12, 21, hora, tzinfo=UTC), paso) == dia


def _indice(corrida, quita=()):
    base = {"date": corrida.strftime("%Y%m%d"), "time": corrida.strftime("%H%M"), "_offset": 0, "_length": 1}
    pasos = [f"{h}-{h + 24}" for h in range(0, 337, 12)]
    return "\n".join(json.dumps({**base, "param": f"tpg{u}", "step": p}) for p in pasos for u in pro_ecmwf.UMBRALES if (p, u) not in quita)


def test_un_indice_sin_un_umbral_no_se_publica_a_medias():
    corrida = datetime(2026, 12, 21, tzinfo=UTC)
    pro_ecmwf.comprobar(corrida, pro_ecmwf.leer_indice(corrida, "240", _indice(corrida)))
    with pytest.raises(pro_red.FuenteError, match="2026-12-22"):
        pro_ecmwf.comprobar(corrida, pro_ecmwf.leer_indice(corrida, "240", _indice(corrida, {("36-60", 50)})))


def test_un_indice_de_otra_corrida_se_rechaza():
    vieja, nueva = datetime(2026, 12, 21, tzinfo=UTC), datetime(2026, 12, 22, tzinfo=UTC)
    with pytest.raises(pro_red.FuenteError, match="202612210000"):
        pro_ecmwf.leer_indice(nueva, "240", _indice(vieja))


# --- 3.1.3 y 3.1.4: qué se publica ----------------------------------------------------------------------------------

def _corrida(cuando=datetime(2026, 12, 24, tzinfo=UTC), primer=HOY, dias=15):
    lats, lons = pro_ecmwf.ejes()
    return pro_ecmwf.Corrida(cuando, [primer + timedelta(days=k) for k in range(dias)],
                             np.zeros((dias, 7, len(lats), len(lons)), dtype="uint8"))


def test_el_vecino_se_publica_aparte_y_no_cambia_el_numero_de_la_ciudad():
    c, (fila, columna) = _corrida(), pro_lluvia.celda(*PIURA)
    u20 = pro_ecmwf.UMBRALES.index(20)
    c.p[1, u20, fila, columna], c.p[1, u20, fila + 1, columna - 1], c.p[1, u20, fila + 2, columna] = 27, 60, 99
    p = next(x for x in pro_lluvia.pronosticos(c, HOY) if x["id"] == "lluvia:200101:2026-12-25")
    assert p["probabilidades"][0] == {"evento": "lluvia24h>20mm", "p": 0.27, "pVecindad": 0.6}
    assert p["ambito"] == {"nivel": "distrito", "codigo": "200101", "nombre": "Piura"}
    assert p["lectura"] == "Posible que pase de 20 mm"


def test_un_pico_el_dia_once_no_se_atribuye_a_ese_dia():
    c, (fila, columna) = _corrida(), pro_lluvia.celda(*PIURA)
    c.p[11, pro_ecmwf.UMBRALES.index(20), fila, columna] = 70
    suyos = [x for x in pro_lluvia.pronosticos(c, HOY) if x["ambito"]["codigo"] == "200101"]
    lejos = {x["lectura"] for x in suyos if x["tramo"] == "8-14"}
    assert lejos == {"Tendencia de la semana, no de un día: probable"}
    assert [x["horizonte"] for x in suyos] == list(range(15))
    assert [x["tramo"] for x in suyos] == ["1-3"] * 4 + ["4-7"] * 4 + ["8-14"] * 7


def test_los_dias_que_ya_pasaron_no_se_publican():
    fuera = pro_lluvia.pronosticos(_corrida(primer=date(2026, 12, 22)), HOY)
    assert {x["dia"] for x in fuera} == {(HOY + timedelta(days=k)).isoformat() for k in range(13)}


def test_cada_ciudad_cae_en_una_celda_a_menos_de_media_diagonal():
    lats, lons = pro_ecmwf.ejes()
    zonas = pro_lluvia.zonas()
    assert len(zonas) == 35 and len({z.codigo[:2] for z in zonas}) == 25
    for z in zonas:
        fila, columna = pro_lluvia.celda(z.lat, z.lon)
        assert abs(lats[fila] - z.lat) <= 0.126 and abs(lons[columna] - z.lon) <= 0.126, z


def test_un_lugar_fuera_del_recorte_es_un_error_y_no_la_celda_del_borde():
    with pytest.raises(ValueError, match="fuera del recorte"):
        pro_lluvia.celda(-33.4, -70.6)


# --- 3.1.5: el archivo ----------------------------------------------------------------------------------------------

def test_lo_guardado_rehace_el_mismo_pronostico_y_se_poda_a_180_dias(tmp_path):
    c = _corrida()
    c.p[:] = np.random.default_rng(7).integers(0, 101, c.p.shape, dtype="uint8")
    pro_archivo.guardar(tmp_path, c)
    pro_archivo.guardar(tmp_path, _corrida(AHORA.replace(hour=12, minute=0) - timedelta(days=181)))
    assert pro_lluvia.pronosticos(pro_archivo.abrir(tmp_path, c.corrida), HOY) == pro_lluvia.pronosticos(c, HOY)
    assert len(pro_archivo.podar(tmp_path, AHORA)) == 1
    assert pro_archivo.corridas(tmp_path) == [c.corrida]


def test_una_corrida_que_falla_no_impide_guardar_las_demas(tmp_path):
    mala = datetime(2026, 12, 24, 0, tzinfo=UTC)

    def trae(corrida):
        if corrida == mala:
            raise pro_red.FuenteError("HTTP 404")
        return _corrida(corrida)

    pro_archivo.completar(tmp_path, AHORA, trae, di=lambda t: None)
    assert mala not in pro_archivo.corridas(tmp_path) and len(pro_archivo.corridas(tmp_path)) == 7


@pytest.mark.parametrize("ahora, ultima, estado, dice", [
    ("2026-12-24T19:30", "2026-12-24T00", "ok", None),
    ("2026-12-24T19:30", "2026-12-23T12", "atrasado", "No llegó la corrida del 24/12 00 UTC"),
    ("2026-12-24T09:59", "2026-12-23T12", "ok", None),
    ("2026-12-24T19:30", "2026-12-22T12", "sin_dato", "Ninguna corrida"),
])
def test_la_corrida_anterior_se_usa_rotulada_y_despues_de_48_horas_no(tmp_path, ahora, ultima, estado, dice):
    cuando = datetime.fromisoformat(f"{ultima}:00+00:00")
    pro_archivo.guardar(tmp_path, _corrida(cuando))
    ficha, pronosticos = prospectiva.lluvia(tmp_path, datetime.fromisoformat(f"{ahora}:00+00:00"))
    assert ficha["estado"] == estado and ficha["corrida"] == f"{ultima}:00:00Z"
    assert (ficha["detalle"] or "").startswith(dice or "") and bool(ficha["detalle"]) == bool(dice)
    assert bool(pronosticos) == (estado != "sin_dato")


# --- 3.2: SONICS y SILVIA -------------------------------------------------------------------------------------------

def test_sonics_cuenta_lo_mismo_que_el_conteo_aparte():
    eess = pro_senamhi.salud(pro_senamhi.filas(_capa("sonics-eess-01"), "x", "estubigeo,nivel"))
    pais = [sum(c[n] for c in eess.values()) for n in (3, 2, 1)]
    assert pais == [711, 262, 1396]
    assert [eess["20"][n] for n in (3, 2, 1)] == [10, 30, 53]
    vias = pro_senamhi.vias(pro_senamhi.filas(_capa("sonics-vial-01"), "x", "longitud,coddep,nivel"))
    assert [round(sum(c[n] for c in vias.values()), 1) for n in (3, 2, 1)] == [747.1, 512.7, 1145.8]


@pytest.mark.parametrize("modelo, valor, rango", [("sonics", 1, 1), ("sonics", 2, 2), ("sonics", 3, 3), ("silvia", 1, 0), ("silvia", 3, 2), ("silvia", 4, 3)])
def test_cada_modelo_tiene_su_escala(modelo, valor, rango):
    assert pro_senamhi.nivel(modelo, valor)["rango"] == rango


@pytest.mark.parametrize("texto", ["Nivel 4", "nivel 3", "3", "Rojo", None])
def test_un_nivel_de_sonics_desconocido_detiene_la_lectura(texto):
    with pytest.raises(pro_red.FuenteError, match="escala"):
        pro_senamhi.nivel_sonics(texto)


def _senamhi(cambia=None):
    """El GeoServer con las capas archivadas. La fecha de cada capa se corre un día por número, como en la real."""
    def pide(direccion):
        q = httpx.URL(direccion).params
        capa, k = q["typeName"], int("".join(c for c in q["typeName"] if c.isdigit())[-1])
        if "cuencas" in capa:
            k = int(capa.split("prono")[1][0])
        nombre = next(n for clave, n in (("cuencas", "silvia-1"), ("EESS", "sonics-eess-01"), ("VIAL", "sonics-vial-01"), ("SONICS-PRON", "sonics-rios-01")) if clave in capa)
        doc = json.loads(_capa(nombre))
        inicio = date(2026, 12, 24) if nombre == "silvia-1" else date(2026, 12, 23)
        for f in doc["features"]:
            if "fecha" in f["properties"]:
                f["properties"]["fecha"] = f"{inicio + timedelta(days=k - 1)}Z"
        if cambia:
            doc = cambia(capa, k, doc)
        return json.dumps(doc).encode()
    return pide


def test_la_capa_de_ayer_se_queda_en_ayer():
    m = pro_senamhi.sonics(_senamhi(), HOY, prospectiva.iso(AHORA))
    assert m.ficha["estado"] == "ok" and m.ficha["corrida"] == "2026-12-23T05:00:00Z"
    dias = sorted({p["dia"] for p in m.pronosticos})
    assert dias == [(HOY + timedelta(days=k)).isoformat() for k in range(6)]


def test_el_total_no_cambia_con_las_filas_que_llegan():
    def recorta(capa, k, doc):
        if "EESS" in capa and k == 3:
            doc["features"] = [f for f in doc["features"] if f["properties"]["nivel"] != "Nivel 1"]
        return doc

    m = pro_senamhi.sonics(_senamhi(recorta), HOY, prospectiva.iso(AHORA))
    piura = {(e["dia"], e["total"]) for e in m.expuestos if e["ambito"]["codigo"] == "20" and e["que"] == "establecimientos_salud"}
    assert {t for _, t in piura} == {709} and len(piura) == 6
    # El padrón suma lo que publica el INEI para 2022: 594 hospitales, 2812 centros y 9009 puestos.
    assert sum(pro_senamhi.padrones()["salud"]["total"].values()) == 594 + 2812 + 9009


@pytest.mark.parametrize("daño, dice", [
    (lambda doc: {**doc, "features": []}, "vacía"),
    (lambda doc: {"error": "x"}, "no llegó GeoJSON"),
    (lambda doc: {**doc, "features": [{**f, "properties": {"categoria": "3"}} for f in doc["features"]]}, "ya no trae"),
])
def test_un_dia_danado_se_dice_y_no_se_vuelve_sin_peligro(daño, dice):
    m = pro_senamhi.sonics(_senamhi(lambda capa, k, doc: daño(doc) if "EESS" in capa and k == 3 else doc), HOY, prospectiva.iso(AHORA))
    assert m.ficha["estado"] == "error" and "Faltan 1 de 7 días" in m.ficha["detalle"] and dice in m.ficha["detalle"]
    assert "2026-12-25" not in {p["dia"] for p in m.pronosticos}


def test_dos_capas_con_la_misma_fecha_no_se_publican():
    def repite(capa, k, doc):
        for f in doc["features"]:
            if "fecha" in f["properties"]:
                f["properties"]["fecha"] = "2026-12-24Z"
        return doc

    m = pro_senamhi.silvia(_senamhi(repite), HOY, prospectiva.iso(AHORA))
    assert (m.pronosticos, m.ficha["estado"]) == ([], "error") and "misma fecha" in m.ficha["detalle"]


def test_un_modelo_de_hace_tres_dias_se_dice_atrasado():
    m = pro_senamhi.sonics(_senamhi(), HOY + timedelta(days=3), prospectiva.iso(AHORA))
    assert m.ficha["estado"] == "atrasado" and len({p["dia"] for p in m.pronosticos}) == 3


@pytest.mark.parametrize("niveles, alto", [([4] + [1] * 9, 4), ([4] + [1] * 10, 1), ([4] + [3] + [1] * 18, 3), ([1] * 5, 1), ([2, 2], 2)])
def test_un_departamento_toma_el_nivel_de_una_de_cada_diez_cuencas(niveles, alto):
    assert pro_senamhi.nivel_cuencas(niveles) == alto


def test_silvia_ubica_todas_las_cuencas_y_avisa_si_cambian():
    m = pro_senamhi.silvia(_senamhi(), HOY, prospectiva.iso(AHORA))
    assert len(m.pronosticos) == 25 * 3
    piura = next(p for p in m.pronosticos if p["id"] == "movimiento_masa:20:2026-12-24")
    assert piura["lectura"] == "18 de 127 cuencas en nivel 4 o más" and piura["nivel"]["rango"] == 3
    m = pro_senamhi.silvia(_senamhi(lambda capa, k, doc: {**doc, "features": doc["features"][:-40]}), HOY, prospectiva.iso(AHORA))
    assert m.ficha["estado"] == "error" and "faltan" in m.ficha["detalle"] and not m.pronosticos


# --- El documento entero --------------------------------------------------------------------------------------------

def test_el_documento_cumple_el_contrato_con_todo_y_con_todo_caido(tmp_path):
    def cae(direccion):
        raise pro_red.FuenteError("HTTP 503")

    vacio = prospectiva.documento(tmp_path, AHORA, cae, True, [])
    assert validar.validar("prospectiva", copy.deepcopy(vacio)) == []
    assert [c["estado"] for c in vacio["corridas"]] == ["sin_dato", "error", "error"] and vacio["pronosticos"] == []
    pro_archivo.guardar(tmp_path, _corrida())
    lleno = prospectiva.documento(tmp_path, AHORA, _senamhi(), True, [])
    assert validar.validar("prospectiva", copy.deepcopy(lleno)) == []
    assert {p["peligro"] for p in lleno["pronosticos"]} == {"lluvia", "inundacion_fluvial", "movimiento_masa"}
    assert len(json.dumps(lleno, ensure_ascii=False).encode()) < 700_000
