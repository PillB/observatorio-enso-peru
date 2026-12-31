"""La vigilancia de fuentes (docs/vigilancia-fuentes.md): qué se lee de cada respuesta, cuándo se deja de pedir y cómo se juzga.

Las respuestas de las fuentes de hoy, y la de los rayos del satélite, son las que contestaron de verdad (tests/fixtures). De las demás
candidatas no hay ninguna guardada: se prueban con esas mismas, cambiadas en lo que cada prueba dice.
"""

from __future__ import annotations

import copy
import gzip
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso import vigilancia as V
from enso.nombre import UA
from enso.tablero.ext_base import iso

FIX = Path(__file__).parent / "fixtures"
CONFIG = json.loads((Path(__file__).resolve().parents[2] / "data/vigilancia/fuentes.json").read_text(encoding="utf-8"))
FUENTES = {f["id"]: f for f in CONFIG["fuentes"]}
AHORA = datetime(2026, 12, 24, 15, 0, tzinfo=timezone.utc)
VIAS = gzip.decompress((FIX / "tablero/externo/expuestos-vias.json.gz").read_bytes())
ESTACIONES = gzip.decompress((FIX / "tablero/externo/estaciones.json.gz").read_bytes())
SISMOS = (FIX / "sources/news-usgs-sismos.json").read_bytes()
FOCOS = (FIX / "sources/news-firms-focos.csv").read_bytes()
#: Lo que contestó la NOAA el 31 de diciembre de 2026 a las 03:20:58 UTC, pedido como lo pide la vigilancia.
RAYOS, HORA_RAYOS = gzip.decompress((FIX / "vigilancia/rayos-goes19-20261231.xml.gz").read_bytes()), datetime(2026, 12, 31, 3, 20, 58, tzinfo=timezone.utc)
VACIA = b'{"type": "FeatureCollection", "totalFeatures": 0, "features": []}'
JSON = {"Content-Type": "application/json"}


def capa(*filas: tuple, total=None) -> bytes:
    """Una capa con (propiedades, [longitud, latitud] o None) por fila."""
    return json.dumps({"totalFeatures": len(filas) if total is None else total, "features": [
        {"properties": p, "geometry": q and {"type": "Point", "coordinates": q}} for p, q in filas]}).encode()


def pedidor(respuestas: dict, resto=None):
    """Contesta por el id de la fuente y anota cada pedido. Lo que no está en ``respuestas`` contesta ``resto``."""
    pedidos = []

    def pedir(url: str, cabeceras: dict) -> V.Respuesta:
        quien = next((i for i, f in FUENTES.items() if url == V.direccion(f, AHORA) or url.startswith(f["url"].partition("{desde}")[0])))
        pedidos.append((quien, url, cabeceras))
        r = respuestas.get(quien, resto or V.Respuesta(500, b"{}", JSON))
        return r(url) if callable(r) else r
    return pedir, pedidos


def ok(cuerpo: bytes, tipo="application/json", **cabeceras) -> V.Respuesta:
    return V.Respuesta(200, cuerpo, {"content-type": tipo, **cabeceras}, ms=12)


def una_ronda(respuestas: dict, estado=None, ahora=AHORA):
    estado = estado if estado is not None else V.nuevo_estado(CONFIG, ahora)
    pedir, pedidos = pedidor(respuestas)
    filas, muestras = V.ronda(CONFIG, estado, ahora, pedir)
    return {f["id"]: f for f in filas}, estado, pedidos, muestras


# --- El plan ---------------------------------------------------------------------------------------------------------------

CANDIDATAS = [f for f in CONFIG["fuentes"] if f["rol"] == "candidata"]


@pytest.mark.parametrize("f", CANDIDATAS, ids=lambda f: f["id"])
def test_cada_candidata_dice_antes_de_empezar_que_se_le_pide_y_con_quien_se_compara(f):
    criterio = f["criterio"]
    assert criterio["contesta_min"] == 0.95 and set(criterio) <= set(V.CRITERIOS) and len(f["porque"]) > 40
    # Un criterio frente a la de hoy sin decir cuál es la de hoy no se podría medir nunca.
    assert "base" in f or "base" not in " ".join(criterio)
    assert "base" not in f or FUENTES[f["base"]]["rol"] == "base"
    assert "cobertura_min" not in criterio or "cobertura" in f


@pytest.mark.parametrize("f", CANDIDATAS, ids=lambda f: f["id"])
def test_un_techo_de_edad_o_de_atraso_lleva_su_piso(f):
    """Sin el piso, una fecha del futuro pasa por una fuente al día."""
    criterio = f["criterio"]
    assert ("edad_p90_max_h" in criterio) == ("edad_p10_piso_h" in criterio)
    assert ("atraso_base_p90_max_h" in criterio) == ("atraso_base_p10_piso_h" in criterio)
    assert all(v < 0 for k, v in criterio.items() if k.endswith("_piso_h"))
    assert ("vigentes_p10_min" in criterio) == ("vigente_h" in f) and f.get("zona") in (None, "Lima", "UTC")


def test_el_plan_son_doce_candidatas_cuatro_de_hoy_y_catorce_dias():
    assert len(CANDIDATAS) == 12 and len(FUENTES) == len(CONFIG["fuentes"]) == 16
    assert {f.get("cobertura") for f in CANDIDATAS} == {None, *V.COBERTURAS}
    assert (CONFIG["dias"], CONFIG["rondas_min"]) == (14, 250)


def test_solo_se_llama_como_la_de_hoy_a_la_que_se_compara_entera_con_ella():
    """Un complemento, una capa sin hora o una página no reemplazan a nadie aunque cumplan todo."""
    dicen = {f["id"]: f["si_cumple"] for f in CANDIDATAS if "si_cumple" in f}
    assert dicen == {"rios-pronostico": "sirve de complemento", "rayos-30-minutos": "cambia; falta saber de qué hora es",
                     "rayos-60-minutos": "cambia; falta saber de qué hora es", "rayos-satelite": "sirve para mostrar rayos observados",
                     "vias-mtc-mapa": "contesta; faltan sus datos",
                     "vias-provias-mapa": "contesta; faltan sus datos"}
    assert all("cobertura_min" in f["criterio"] and "base" in f for f in CANDIDATAS if "si_cumple" not in f)


def test_no_se_vigila_a_la_sutran_ni_se_manda_una_llave():
    direcciones = " ".join(f["url"] for f in CONFIG["fuentes"]).lower()
    assert "sutran" not in direcciones
    assert not [x for x in ("token", "apikey", "map_key", "password", "@") if x in direcciones]


# --- Lo que se lee ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("texto, hora", [
    ("2026-12-24Z", "2026-12-24T05:00:00Z"), ("2026-12-24", "2026-12-24T05:00:00Z"),       # un día es el de Lima, con o sin «Z»
    ("2026-12-24T14:00:00Z", "2026-12-24T14:00:00Z"), ("2026-12-24T14:00:00", "2026-12-24T19:00:00Z"),
    ("24/12/2026 14:30", "2026-12-24T19:30:00Z"), ("24/12/2026", "2026-12-24T05:00:00Z"),
    ("2026-13-40", None), ("PIURA", None), ("", None), ("150101", None), ("2026-12-24 y algo", None)])
def test_fecha(texto, hora):
    assert (iso(d) if (d := V.fecha(texto)) else None) == hora


@pytest.mark.parametrize("texto, calla", [
    ("2026-12-24T14:00:00", True), ("2026-12-24 14:00", True), ("24/12/2026 14:30", True), ("2026-12-24T14:00:00.123", True),
    ("2026-12-24T14:00:00Z", False), ("2026-12-24T14:00:00-05:00", False), ("2026-12-24", False), ("2026-12-24Z", False)])
def test_una_hora_que_no_dice_su_zona_queda_marcada(texto, calla):
    assert V.leer_capa(capa(({"hora": texto, "otra": "2026-12-01"}, None)), AHORA)["sin_zona"] is calla


def test_la_capa_de_hoy_dice_su_dia_su_total_y_sus_campos():
    lectura = V.leer_capa(VIAS, AHORA)
    assert lectura["fecha"] == lectura["desde"] == "2026-12-24T05:00:00Z"
    assert lectura["filas"] == json.loads(VIAS)["totalFeatures"] and "nombdep" in lectura["campos"]
    assert lectura["ubicadas"] == 0.0            # se pidió sin geometría: no ubica nada


def test_el_total_es_el_que_declara_la_capa_aunque_se_pidan_pocas_filas():
    assert V.leer_capa(capa(({"a": 1}, [-77, -12]), total=3575), AHORA)["filas"] == 3575


def test_las_estaciones_quedan_por_su_lugar_y_dentro_del_peru():
    lectura = V.leer_capa(ESTACIONES, AHORA)
    assert lectura["filas"] == 143 and lectura["ubicadas"] == 1.0 and 135 < len(lectura["claves"]) <= 143
    assert "-5.77,-79.40" in lectura["claves"]
    al_reves = capa(({"a": 1}, [-12, -77]), ({"a": 1}, [-77, -12]))      # latitud y longitud intercambiadas
    assert V.leer_capa(al_reves, AHORA)["ubicadas"] == 0.5


def test_una_linea_se_ubica_por_su_primer_vertice():
    lineas = {"features": [{"properties": {}, "geometry": {"type": "MultiLineString", "coordinates": [[[-77.1, -12.2], [0, 0]]]}}]}
    assert V.leer_capa(json.dumps(lineas).encode(), AHORA)["claves"] == ["-12.20,-77.10"]


def test_sismos_la_fecha_es_cuando_se_armo_y_solo_se_comparan_los_de_magnitud_4_5():
    d = json.loads(SISMOS)
    armado = datetime.fromtimestamp(d["metadata"]["generated"] / 1000, timezone.utc)
    recientes = {f["id"] for f in d["features"] if f["properties"]["mag"] >= 4.5
                 and armado.timestamp() - f["properties"]["time"] / 1000 < 7 * 86400 - 3600}
    lectura = V.leer_sismos(SISMOS, armado)
    assert (lectura["filas"], lectura["fecha"], lectura["claves"]) == (14, iso(armado), sorted(recientes))


@pytest.mark.parametrize("hace_h, mag, lon, entra", [
    (2, 4.5, -77, True), (2, 4.4, -77, False), (0.9, 6, -77, False), (166, 6, -77, True), (167.1, 6, -77, False), (2, 6, 140, False)])
def test_que_sismos_se_comparan(hace_h, mag, lon, entra):
    s = {"id": "x", "properties": {"mag": mag, "time": (AHORA.timestamp() - hace_h * 3600) * 1000}, "geometry": {"coordinates": [lon, -12, 30]}}
    cuerpo = json.dumps({"metadata": {"generated": AHORA.timestamp() * 1000}, "features": [s]}).encode()
    assert V.leer_sismos(cuerpo, AHORA)["claves"] == (["x"] if entra else [])


def test_focos_cuenta_los_del_peru_y_toma_la_ultima_pasada():
    lineas = FOCOS.decode().splitlines()
    ultima = max(tuple(x.split(",")[5:7]) for x in lineas[1:])
    lectura = V.leer_focos(FOCOS, AHORA)
    assert lectura["fecha"] == f"{ultima[0]}T{ultima[1][:2]}:{ultima[1][2:]}:00Z"
    dentro = [x for x in lineas[1:] if -18.5 <= float(x.split(",")[0]) <= 0.1 and -81.5 <= float(x.split(",")[1]) <= -68.5]
    assert lectura["filas"] == len(dentro) and 0 < len(dentro) < len(lineas) - 1


def test_los_rayos_del_satelite_dicen_hasta_que_segundo_hay_datos_sin_bajar_ningun_archivo():
    lectura = V.leer_rayos(RAYOS, HORA_RAYOS)
    assert lectura == {"filas": 30, "fecha": "2026-12-31T03:20:20Z"}
    assert V.COBERTURAS["archivos"](lectura, None) == 1.0


def test_un_archivo_que_falta_se_nota_y_uno_que_viene_en_camino_no():
    uno = b"OR_GLM-L2-LCFA_G19_s20263650315"
    assert RAYOS.count(b"/" + uno) == 3
    sin_un_minuto = RAYOS.replace(uno, b"OTRA_COSA_s20263650315")
    assert V.leer_rayos(sin_un_minuto, HORA_RAYOS)["filas"] == 27 and V.COBERTURAS["archivos"]({"filas": 27}, None) == 0.9
    # El último cierra 38 segundos antes de pedir: si falta, los diez minutos que se miran siguen enteros.
    sin_el_ultimo = RAYOS.replace(b"_G19_s2026365032000", b"_G19_x2026365032000")
    assert V.leer_rayos(sin_el_ultimo, HORA_RAYOS) == {"filas": 30, "fecha": "2026-12-31T03:20:00Z"}
    # Dos veces el mismo comienzo es un archivo rehecho, no dos.
    assert V.leer_rayos(RAYOS + RAYOS, HORA_RAYOS)["filas"] == 30


def test_la_ventana_de_rayos_empieza_incluida_y_termina_sin_incluir():
    """Con la hora en punto, la ventana de diez minutos trae treinta archivos, no veintinueve ni treinta y uno."""
    assert V.leer_rayos(RAYOS, datetime(2026, 12, 31, 3, 20, 40, tzinfo=timezone.utc))["filas"] == 30
    assert V.leer_rayos(RAYOS, datetime(2026, 12, 31, 3, 19, 40, tzinfo=timezone.utc))["filas"] == 29     # empieza antes de lo que se pidió


def test_si_el_satelite_calla_la_lista_vacia_se_lee_y_si_cambian_los_nombres_no():
    vacia = b'<?xml version="1.0"?><ListBucketResult><KeyCount>0</KeyCount></ListBucketResult>'
    assert V.leer_rayos(vacia, HORA_RAYOS) == {"filas": 0, "fecha": None}
    for otra in (b"<Error><Code>AccessDenied</Code></Error>", RAYOS.replace(b"LCFA_G19", b"LCFA_G20")):
        with pytest.raises(ValueError):
            V.leer_rayos(otra, HORA_RAYOS)


@pytest.mark.parametrize("ahora, desde", [
    (HORA_RAYOS, "2026/365/03/OR_GLM-L2-LCFA_G19_s20263650309"),
    (datetime(2027, 1, 1, 0, 5, tzinfo=timezone.utc), "2026/365/23/OR_GLM-L2-LCFA_G19_s20263652354"),     # otra hora, otro día y otro año
    (datetime(2026, 12, 30, 22, 20, 58, tzinfo=timezone(timedelta(hours=-5))), "2026/365/03/OR_GLM-L2-LCFA_G19_s20263650309")])
def test_los_rayos_se_piden_desde_el_minuto_en_que_empieza_la_ventana(ahora, desde):
    pedida = V.direccion(FUENTES["rayos-satelite"], ahora)
    assert f"&start-after=GLM-L2-LCFA/{desde}&" in pedida and "{" not in pedida


def test_a_las_demas_se_les_pide_su_direccion_tal_cual():
    assert all(V.direccion(f, AHORA) == f["url"] for f in CONFIG["fuentes"] if f["id"] != "rayos-satelite")


def test_una_ronda_anota_los_rayos_que_no_comparan_con_nadie():
    filas, _, pedidos, _ = una_ronda({"rayos-satelite": ok(RAYOS, "application/xml")}, ahora=HORA_RAYOS)
    f = filas["rayos-satelite"]
    assert (f["contesta"], f["filas"], f["cobertura"], f["edad_h"], f["atraso_base_h"]) == (True, 30, 1.0, 0.01, None)
    assert [url for quien, url, _ in pedidos if quien == "rayos-satelite"] == [V.direccion(FUENTES["rayos-satelite"], HORA_RAYOS)]


def _vista(orden: int, hora: str, *nombres: str) -> bytes:
    """La misma capa como la manda el GeoServer cada vez: con otro ``id`` por fila y la hora en que contestó."""
    return json.dumps({"timeStamp": hora, "features": [{"id": f"vista.fid-{hora}-{n}", "properties": {"nivel": n}, "geometry": {
        "type": "Point", "coordinates": [-77, -12]}} for n in nombres[::orden]]}).encode()


def test_el_contenido_no_cambia_si_solo_cambia_lo_que_inventa_el_servidor():
    """Una capa sin fecha y detenida trae un ``id`` nuevo en cada respuesta: con la huella parecería viva."""
    marca = lambda cuerpo: V.leer_capa(cuerpo, AHORA)["contenido"]
    assert marca(_vista(1, "10:00", "a", "b")) == marca(_vista(-1, "11:00", "a", "b")) != marca(_vista(1, "10:00", "a", "c"))
    movida = _vista(1, "10:00", "a", "b").replace(b"-77", b"-76")
    assert marca(movida) != marca(_vista(1, "10:00", "a", "b"))
    r = una_ronda({"rayos-30-minutos": ok(movida)})[0]["rayos-30-minutos"]
    assert r["contenido"] == marca(movida) != r["huella"]


def test_vigentes_cuenta_lugares_y_no_filas_ni_lo_viejo_ni_lo_del_futuro():
    def fila(cuando: str, lon: float) -> tuple:
        return {"fecha": cuando, "creada": "2020-01-01"}, [lon, -12]
    rios = capa(fila("2026-12-23Z", -77), fila("2024-08-01Z", -77), fila("2026-12-24T15:30:00Z", -76), fila("2024-08-01Z", -75),
                fila("2026-12-24T16:30:00Z", -74), fila("2026-12-22Z", -73), ({"fecha": "2026-12-24Z"}, None), ({"nota": "sin fecha"}, [-72, -12]))
    filas, estado, _, _ = una_ronda({"rios-pronostico": ok(rios)})
    assert filas["rios-pronostico"]["vigentes"] == 2                       # la del 22 tiene 58 horas; una fecha puede ir hasta una por delante
    # Si contesta que nada cambió, la cuenta igual envejece: la del 23 cumple 48 horas a las 05 UTC del 25.
    for h, quedan in ((14, 3), (15, 2)):
        sigue = una_ronda({"rios-pronostico": V.Respuesta(304)}, copy.deepcopy(estado), AHORA + timedelta(hours=h))[0]["rios-pronostico"]
        assert (sigue["contesta"], sigue["vigentes"]) == (True, quedan)


def test_vigentes_solo_se_cuenta_donde_se_pide():
    filas = una_ronda({"rios-estaciones": ok(ESTACIONES), "rios-pronostico": V.Respuesta(500)})[0]
    assert filas["rios-estaciones"]["vigentes"] is filas["rios-pronostico"]["vigentes"] is None


# --- Una ronda ----------------------------------------------------------------------------------------------------------------

def test_cada_fila_dice_si_contesto_la_fecha_las_filas_el_peso_y_la_diferencia_con_la_de_hoy():
    ayer = capa(({"fecha": "2026-12-23Z", "nivel": 3}, [-77, -12]), total=40)
    filas, _, _, _ = una_ronda({"quebradas-via-nacional": ok(VIAS), "vias-departamentales": ok(ayer)})
    f, total = filas["vias-departamentales"], json.loads(VIAS)["totalFeatures"]
    assert {k: f[k] for k in ("contesta", "estado", "clase", "filas", "fecha", "edad_h", "bytes", "ms", "atraso_base_h",
                              "filas_mas_que_base", "cobertura")} == {
        "contesta": True, "estado": 200, "clase": "ok", "filas": 40, "fecha": "2026-12-23T05:00:00Z", "edad_h": 34.0, "bytes": len(ayer),
        "ms": 12, "atraso_base_h": 24.0, "filas_mas_que_base": 40 - total, "cobertura": 1.0}
    assert filas["quebradas-via-nacional"]["atraso_base_h"] is None and len(f["huella"]) == 12


def test_las_de_hoy_se_piden_primero_y_cada_una_una_sola_vez():
    _, _, pedidos, _ = una_ronda({})
    ids = [p[0] for p in pedidos]
    assert len(ids) == len(set(ids)) == 16
    assert {FUENTES[i]["rol"] for i in ids[:4]} == {"base"}


def test_un_fallo_se_anota_sin_inventar_datos_y_no_detiene_la_fuente():
    caida = V.Respuesta(error="ReadTimeout: tardó", ms=60000)
    filas, estado, _, _ = una_ronda({"rayos-30-minutos": caida, "vias-vecinales": ok(b"<html>mantenimiento</html>" * 50, "text/html"),
                                     "colegios-expuestos": ok(b'{"features": [null]}'), "sismos-resumen": ok(b'{"features": []}'),
                                     "fuego-noaa21": ok(b"latitude,longitude\n1,2\n", "text/csv")})
    assert (filas["rayos-30-minutos"]["clase"], filas["rayos-30-minutos"]["estado"]) == ("timeout", None)
    for i in ("rayos-30-minutos", "vias-vecinales", "colegios-expuestos", "sismos-resumen", "fuego-noaa21"):
        assert filas[i]["contesta"] is False and filas[i]["filas"] is filas[i]["fecha"] is filas[i]["cobertura"] is None, i
        assert filas[i]["motivo"]
    assert filas["colegios-expuestos"]["clase"] == filas["sismos-resumen"]["clase"] == filas["fuego-noaa21"]["clase"] == "ilegible"
    assert estado["detenidas"] == {}


@pytest.mark.parametrize("respuesta, motivo", [
    (V.Respuesta(401, b""), "contestó que no está autorizado"), (V.Respuesta(407, b""), "contestó que no está autorizado"),
    (V.Respuesta(403, b"Usuario no autorizado"), "contestó que no está autorizado"),
    (ok(b"<html><body>Usuario no autorizado</body></html>", "text/html"), "contestó que no está autorizado"),
    (V.Respuesta(500, b"Usuario no autorizado"), "contestó que no está autorizado"),
    (V.Respuesta(negada="su robots.txt lo prohíbe"), "su robots.txt lo prohíbe")])
def test_un_no_definitivo_termina_la_vigilancia_de_esa_fuente_y_queda_anotado(respuesta, motivo):
    filas, estado, _, _ = una_ronda({"rios-pronostico": respuesta})
    assert estado["por_probar"] == {}
    assert estado["detenidas"] == {"rios-pronostico": {"hora": "2026-12-24T15:00:00Z", "motivo": motivo}}
    assert filas["rios-pronostico"]["contesta"] is False
    otra = una_ronda({}, estado, AHORA + timedelta(hours=1))[0]
    assert "rios-pronostico" not in otra and "rayos-30-minutos" in otra      # siguen las otras, nunca la que dijo que no


RECHAZO = {"rios-pronostico": V.Respuesta(403, b"Forbidden")}


@pytest.mark.parametrize("respuesta, motivo", [
    (V.Respuesta(403, b"Forbidden"), "HTTP 403"), (V.Respuesta(451, b""), "HTTP 451"),
    (V.Respuesta(200, b"<h1>Access denied</h1>", {"content-type": "text/html"}), "contestó que no permite el acceso")])
def test_un_rechazo_visto_solo_desde_la_nube_no_termina_la_vigilancia(respuesta, motivo):
    """OSINERGMIN se dio por perdida por un 403 cuya causa era el nombre del programa, no el lugar."""
    filas, estado, _, _ = una_ronda({"rios-pronostico": respuesta})
    assert estado["detenidas"] == {} and filas["rios-pronostico"]["contesta"] is False
    assert estado["por_probar"] == {"rios-pronostico": {"hora": iso(AHORA), "ultima": iso(AHORA), "motivo": motivo, "lugar": "la nube", "nombre": UA}}
    assert veredicto("rios-pronostico", [], estado) == f"falta probar desde el Perú: {motivo} desde la nube"


def _horas_en_que_se_pide(estado: dict, cuantas: int) -> list[int]:
    return [h for h in range(cuantas) if "rios-pronostico" in una_ronda(RECHAZO, estado, AHORA + timedelta(hours=h))[0]]


def test_a_la_que_rechaza_se_le_pide_una_vez_al_dia_y_si_contesta_vuelve_a_cada_hora():
    estado = V.nuevo_estado(CONFIG, AHORA)
    assert _horas_en_que_se_pide(estado, 60) == [0, 24, 48]
    assert estado["por_probar"]["rios-pronostico"]["hora"] == iso(AHORA)       # la primera vez: desde ahí cuenta el aviso
    for h in (72, 73):
        assert una_ronda({"rios-pronostico": ok(capa(({"a": 1}, None)))}, estado, AHORA + timedelta(hours=h))[0]["rios-pronostico"]["contesta"]
        assert estado["por_probar"] == {}


def _tras_probar_en_el_peru(**cambios) -> dict:
    """El estado una hora después de un rechazo desde la nube, con una prueba desde el Perú escrita en la lista."""
    estado = una_ronda(RECHAZO)[1]
    prueba = {"id": "rios-pronostico", "hora": iso(AHORA + timedelta(minutes=30)), "nombre": UA, "rechaza": True, "motivo": "HTTP 403"}
    V.desde_el_peru({**CONFIG, "desde_peru": [{**prueba, **cambios}]}, estado, AHORA + timedelta(hours=1))
    return estado


def test_si_tambien_rechaza_desde_el_peru_se_detiene():
    estado = _tras_probar_en_el_peru()
    motivo = "HTTP 403 desde la nube y HTTP 403 desde el Perú"
    assert estado["detenidas"] == {"rios-pronostico": {"hora": iso(AHORA + timedelta(hours=1)), "motivo": motivo}} and estado["por_probar"] == {}


@pytest.mark.parametrize("cambios", [{"nombre": "curl/8"}, {"hora": iso(AHORA - timedelta(hours=1))}, {"id": "rayos-30-minutos"}])
def test_una_prueba_con_otro_nombre_de_antes_o_de_otra_fuente_no_cuenta(cambios):
    estado = _tras_probar_en_el_peru(**cambios)
    assert estado["detenidas"] == {} and veredicto("rios-pronostico", [], estado).startswith("falta probar desde el Perú")


def test_si_desde_el_peru_contesta_se_dice_y_no_se_detiene():
    estado = _tras_probar_en_el_peru(rechaza=False)
    assert estado["detenidas"] == {} and veredicto("rios-pronostico", [], estado) == "contesta desde el Perú: HTTP 403 desde la nube"


def test_lo_probado_desde_el_peru_se_aplica_en_la_ronda_y_nombra_fuentes_de_la_lista():
    estado = una_ronda(RECHAZO)[1]
    prueba = {"id": "rios-pronostico", "hora": iso(AHORA), "nombre": UA, "rechaza": True, "motivo": "HTTP 403"}
    V.ronda({**CONFIG, "desde_peru": [prueba]}, estado, AHORA + timedelta(hours=1), pedidor({})[0])
    assert set(estado["detenidas"]) == {"rios-pronostico"}
    assert all(set(x) == set(prueba) and x["id"] in FUENTES for x in CONFIG["desde_peru"])


@pytest.mark.parametrize("cuerpo", [b"<h1>403 Forbidden</h1> upstream", b"Access denied for user 'geo'"])
def test_un_servidor_caido_no_es_un_servidor_que_dice_que_no(cuerpo):
    filas, estado, _, _ = una_ronda({"rios-pronostico": V.Respuesta(502, cuerpo)})
    assert filas["rios-pronostico"]["contesta"] is False and estado["detenidas"] == estado["por_probar"] == {}


@pytest.mark.parametrize("ya_leyo, codigo, donde", [
    (False, 401, "detenidas"), (True, 401, "detenidas"), (False, 403, "por_probar"), (True, 403, "por_probar")])
def test_dos_negativas_de_un_servidor_que_nunca_dejo_leer_nada_valen_por_todo_el_servidor(ya_leyo, codigo, donde):
    estado = V.nuevo_estado(CONFIG, AHORA)
    if ya_leyo:
        una_ronda({"rayos-30-minutos": ok(capa(({"a": 1}, None)))}, estado, AHORA - timedelta(hours=1))
    pedidos = [p for h in range(6) for p in una_ronda(
        {i: V.Respuesta(codigo) for i, f in FUENTES.items() if "senamhi" in f["url"]}, estado, AHORA + timedelta(hours=h))[2]
        if "senamhi" in p[1]]
    assert (len(pedidos), len(estado[donde])) == ((2, 9) if not ya_leyo else (6, 6))


def test_la_que_ya_se_detuvo_no_vuelve_a_quedar_por_probar():
    estado = una_ronda({"rios-estaciones": V.Respuesta(401)})[1]
    una_ronda(RECHAZO, estado, AHORA + timedelta(hours=1))
    assert set(estado["detenidas"]) == {"rios-estaciones"} and len(estado["por_probar"]) == 8 and "rios-estaciones" not in estado["por_probar"]


def test_tras_una_negativa_no_se_le_pide_nada_mas_a_ese_servidor_en_esa_ronda():
    ids = [p[0] for p in una_ronda({"rios-pronostico": V.Respuesta(403, b"")})[2]]
    despues = ids[ids.index("rios-pronostico") + 1:]
    assert despues == ["rayos-satelite", "fuego-noaa21", "sismos-resumen", "vias-mtc-mapa", "vias-provias-mapa"]


def test_una_verificacion_antirobots_detiene_todo_lo_de_ese_servidor():
    reto = V.Respuesta(403, b"<html>Just a moment...</html>", {"cf-mitigated": "challenge", "content-type": "text/html"})
    _, estado, _, _ = una_ronda({"rios-estaciones": reto})
    suyas = {i for i, f in FUENTES.items() if "senamhi" in f["url"]}
    assert set(estado["detenidas"]) == suyas and len(suyas) == 9
    assert estado["detenidas"]["colegios-expuestos"]["motivo"] == "verificación antirobots" and estado["por_probar"] == {}
    en_robots = una_ronda({"rios-estaciones": V.Respuesta(negada="verificación antirobots en lugar de su robots.txt")})[1]
    assert set(en_robots["detenidas"]) == suyas


def test_demasiados_pedidos_calla_al_servidor_esa_ronda_sin_darlo_por_negado():
    _, estado, pedidos, _ = una_ronda({"quebradas-via-nacional": V.Respuesta(429, b"")})
    assert estado["detenidas"] == estado["por_probar"] == {}
    assert [p[0] for p in pedidos if "senamhi" in p[1]] == ["quebradas-via-nacional"]


def test_unos_datos_que_mencionan_la_palabra_no_autorizado_no_son_una_negativa():
    filas, estado, _, _ = una_ronda({"colegios-expuestos": ok(capa(({"nota": "local no autorizado"}, [-77, -12])))})
    assert filas["colegios-expuestos"]["contesta"] and estado["detenidas"] == {}


def con_focos():
    focos = ok(FOCOS, "text/csv", ETag='"a1"', **{"Last-Modified": "Thu, 24 Dec 2026 10:00:00 GMT"})
    return una_ronda({"fuego-noaa21": focos, "fuego-noaa20": focos})[:2]


def test_lo_que_no_cambio_se_pide_con_su_marca_y_un_304_vale_por_lo_anterior():
    antes, estado = con_focos()
    filas, estado, pedidos, _ = una_ronda({"fuego-noaa21": V.Respuesta(304), "fuego-noaa20": V.Respuesta(304)}, estado, AHORA + timedelta(hours=1))
    assert [p[2] for p in pedidos if p[0] == "fuego-noaa21"] == [{"If-None-Match": '"a1"', "If-Modified-Since": "Thu, 24 Dec 2026 10:00:00 GMT"}]
    f, a = filas["fuego-noaa21"], antes["fuego-noaa21"]
    assert f["contesta"] and (f["filas"], f["fecha"], f["bytes"], f["motivo"]) == (a["filas"], a["fecha"], 0, "sin cambios")
    assert f["edad_h"] == round(a["edad_h"] + 1, 2) and f["cobertura"] == 1.0


def test_un_304_no_borra_la_marca():
    estado = con_focos()[1]
    una_ronda({"fuego-noaa21": V.Respuesta(304)}, estado, AHORA + timedelta(hours=1))
    pedidos = una_ronda({}, estado, AHORA + timedelta(hours=2))[2]
    assert next(p[2] for p in pedidos if p[0] == "fuego-noaa21")["If-None-Match"] == '"a1"'


def test_un_304_que_nadie_pidio_no_cuenta_como_respuesta():
    filas, _, _, _ = una_ronda({"fuego-noaa21": V.Respuesta(304)})
    assert filas["fuego-noaa21"]["contesta"] is False


# --- La muestra ------------------------------------------------------------------------------------------------------------------

def test_se_guarda_una_muestra_solo_cuando_aparecen_campos_nuevos():
    r = {"rayos-60-minutos": ok(capa(({"hora": "2026-12-24T14:50:00Z"}, [-77, -12]))), "rayos-30-minutos": ok(VACIA)}
    _, estado, _, muestras = una_ronda(r)
    assert muestras == {"rayos-60-minutos": {"campos": {"hora": ["str"]}, "fechas": {"hora": ["2026-12-24T14:50:00Z"]}, "dibuja": ["Point"]}}
    assert una_ronda(r, estado, AHORA + timedelta(hours=1))[3] == {}


def test_la_muestra_dice_los_campos_y_las_fechas_pero_no_los_demas_valores():
    cuerpo = capa(({"director": "Persona Inventada", "telefono": 999888777, "fecha_reg": 1798700000000, "visto": "24/12/2026 14:30"}, None),
                  ({"director": None, "telefono": "999888777", "fecha_reg": None, "visto": "nunca"}, [-77, -12]))
    m = V.muestra(cuerpo)
    assert m == {"campos": {"director": ["NoneType", "str"], "telefono": ["int", "str"], "fecha_reg": ["NoneType", "int"], "visto": ["str"]},
                 "fechas": {"fecha_reg": [1798700000000], "visto": ["24/12/2026 14:30"]}, "dibuja": ["Point", "nada"]}


# --- Cobertura -------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("clase, candidata, base, vale", [
    ("ubicadas", {"filas": 5, "ubicadas": 0.8}, {"filas": 9}, 0.8), ("ubicadas", {"filas": 0, "ubicadas": None}, {"filas": 9}, 0.0),
    ("ubicadas", {"filas": 0, "ubicadas": None}, {"filas": 0}, None), ("ubicadas", {"filas": 0, "ubicadas": None}, None, None),
    ("claves", {"claves": ["a", "c"]}, {"claves": ["a", "b"]}, 0.5), ("claves", {"claves": ["a"]}, {"claves": []}, None),
    ("claves", {"claves": ["a"]}, None, None), ("focos", {"filas": 30}, {"filas": 60}, 0.5), ("focos", {"filas": 90}, {"filas": 60}, 1.0),
    ("focos", {"filas": 9}, {"filas": 0}, None)])
def test_cobertura(clase, candidata, base, vale):
    assert V.COBERTURAS[clase](candidata, base) == vale


# --- El veredicto -----------------------------------------------------------------------------------------------------------------

def serie(quien: str, n=336, falla=0, **cambios) -> list[dict]:
    """``n`` rondas buenas, las ``falla`` primeras sin respuesta."""
    buena = {"id": quien, "contesta": True, "edad_h": 1.0, "atraso_base_h": 0.0, "cobertura": 1.0, "sin_zona": False,
             "duda_base_h": 0, "vigentes": 34, "contenido": "a"}
    nada = {"id": quien, "contesta": False, "edad_h": None, "atraso_base_h": None, "cobertura": None, "fecha": None,
            "sin_zona": False, "duda_base_h": None, "vigentes": None, "contenido": None}
    dias = lambda i: iso(AHORA + timedelta(days=i // 24))
    return [nada if i < falla else {**buena, "fecha": dias(i), **{k: v(i) if callable(v) else v for k, v in cambios.items()}} for i in range(n)]


#: Una candidata que no está en el plan: se mide sola, y su fecha tiene que ser de la última hora.
CON_HORA = {"id": "con-hora", "rol": "candidata", "nombre": "Con hora", "criterio": {
    "contesta_min": 0.95, "edad_p90_max_h": 1, "edad_p10_piso_h": -1, "fechas_min": 100, "cobertura_min": 0.5}}
CON_OTRA = {**CONFIG, "fuentes": [*CONFIG["fuentes"], CON_HORA]}


def veredicto(quien: str, filas: list[dict], estado=None) -> str:
    estado = estado or V.nuevo_estado(CONFIG, AHORA)
    return next(f["veredicto"] for f in V.resumen(CON_OTRA, estado, filas) if f["id"] == quien)


BASE = serie("quebradas-via-nacional")


@pytest.mark.parametrize("cambios, dice", [
    ({}, "como la de hoy"),
    ({"falla": 6}, "como la de hoy"), ({"falla": 7}, "no alcanza"),                       # dos puntos menos que la de hoy
    ({"n": 250}, "no alcanza"), ({"n": 249}, "faltan datos"),                            # 250 rondas son 11 de los 14 días de la de hoy
    ({"cobertura": 0.98}, "como la de hoy"), ({"cobertura": 0.97}, "no alcanza"), ({"cobertura": None}, "faltan datos"),
    ({"atraso_base_h": lambda i: 24.0 if i < 33 else 0.0}, "como la de hoy"),              # nueve de cada diez veces, el mismo día
    ({"atraso_base_h": lambda i: 24.0 if i < 34 else 0.0}, "no alcanza"),
    ({"fecha": lambda i: f"dia-{min(i // 24, 12)}"}, "como la de hoy"), ({"fecha": lambda i: f"dia-{min(i // 24, 11)}"}, "no alcanza")])
def test_veredicto_de_una_capa_de_exposicion(cambios, dice):
    assert veredicto("vias-departamentales", BASE + serie("vias-departamentales", **cambios)) == dice


def test_una_fuente_que_falla_tanto_como_la_de_hoy_no_es_peor_que_ella_pero_igual_necesita_95_de_cada_100():
    juntas = lambda n: serie("quebradas-via-nacional", falla=n) + serie("vias-vecinales", falla=n)
    assert veredicto("vias-vecinales", juntas(16)) == "como la de hoy"
    assert veredicto("vias-vecinales", juntas(17)) == "no alcanza"


@pytest.mark.parametrize("quien, base, cambio, dice", [
    ("con-hora", None, {"fecha": lambda i: f"t{i % 100}"}, "como la de hoy"), ("con-hora", None, {"fecha": lambda i: f"t{i % 99}"}, "no alcanza"),
    ("con-hora", None, {"fecha": str, "edad_h": 1.01}, "no alcanza"),
    ("con-hora", None, {"fecha": str, "edad_h": lambda i: 5 if i < 34 else 0.5}, "no alcanza"),
    ("rios-pronostico", "rios-estaciones", {"edad_h": 48, "cobertura": 0.23, "vigentes": 10}, "sirve de complemento"),
    ("rios-pronostico", "rios-estaciones", {"edad_h": 48.1}, "no alcanza"), ("rios-pronostico", "rios-estaciones", {"edad_h": -1.1}, "faltan datos"),
    ("rios-pronostico", "rios-estaciones", {"vigentes": 9}, "no alcanza"), ("rios-pronostico", "rios-estaciones", {"vigentes": None}, "faltan datos"),
    ("rios-pronostico", "rios-estaciones", {"vigentes": lambda i: 0 if i < 33 else 10}, "sirve de complemento"),      # nueve de cada diez veces
    ("rios-pronostico", "rios-estaciones", {"vigentes": lambda i: 0 if i < 34 else 10}, "no alcanza"),
    ("rayos-30-minutos", None, {"contenido": lambda i: str(i % 100), "fecha": None, "edad_h": None, "cobertura": 0.2}, "cambia; falta saber de qué hora es"),
    ("rayos-60-minutos", None, {"contenido": lambda i: str(i % 99)}, "no alcanza"), ("rayos-60-minutos", None, {"n": 249, "contenido": str}, "faltan datos"),
    ("con-hora", None, {"fecha": str, "edad_h": -1}, "como la de hoy"), ("con-hora", None, {"fecha": str, "edad_h": -1.1}, "faltan datos"),
    ("con-hora", None, {"fecha": str, "edad_h": lambda i: -9 if i < 33 else 0.5}, "como la de hoy"),
    ("con-hora", None, {"fecha": str, "edad_h": lambda i: -9 if i < 34 else 0.5}, "faltan datos"),
    ("vias-vecinales", "quebradas-via-nacional", {"atraso_base_h": -24}, "como la de hoy"),
    ("vias-vecinales", "quebradas-via-nacional", {"atraso_base_h": -306816}, "faltan datos"),
    ("vias-vecinales", "quebradas-via-nacional", {"atraso_base_h": lambda i: -25 if i < 34 else 0}, "faltan datos"),
    ("fuego-noaa21", "fuego-noaa20", {"edad_h": 12, "atraso_base_h": 3, "cobertura": 0.5}, "como la de hoy"),
    ("fuego-noaa21", "fuego-noaa20", {"edad_h": 12.1}, "no alcanza"), ("fuego-noaa21", "fuego-noaa20", {"atraso_base_h": 3.1}, "no alcanza"),
    ("sismos-resumen", "sismos-consulta", {"edad_h": 0.5}, "como la de hoy"), ("sismos-resumen", "sismos-consulta", {"edad_h": 0.5, "cobertura": 0.98}, "no alcanza"),
    ("vias-mtc-mapa", None, {}, "contesta; faltan sus datos"),
    ("vias-mtc-mapa", None, {"falla": 17}, "no alcanza")])
def test_veredicto_de_cada_clase_de_fuente(quien, base, cambio, dice):
    assert veredicto(quien, (serie(base) if base else []) + serie(quien, **cambio)) == dice


@pytest.mark.parametrize("edad, zona, dice, dudas", [
    (0.0, None, "faltan datos", ["edad_p90_max_h"]),      # al día si es hora de Lima; cinco horas vieja si es UTC
    (0.0, "Lima", "como la de hoy", []), (0.0, "UTC", "no alcanza", ["edad_p90_max_h"]),
    (-4.8, None, "faltan datos", ["edad_p10_piso_h"]), (-4.8, "UTC", "como la de hoy", []), (-4.8, "Lima", "faltan datos", ["edad_p10_piso_h"]),
    (3.0, None, "no alcanza", ["edad_p90_max_h"])])      # vieja de las dos maneras
def test_una_hora_sin_zona_se_juzga_de_las_dos_maneras_hasta_saber_cual_es(edad, zona, dice, dudas):
    config = copy.deepcopy(CON_OTRA)
    next(f for f in config["fuentes"] if f["id"] == "con-hora").update({"zona": zona} if zona else {})
    f = next(f for f in V.resumen(config, V.nuevo_estado(config, AHORA), serie("con-hora", fecha=str, edad_h=edad, sin_zona=True))
             if f["id"] == "con-hora")
    assert (f["veredicto"], [c["criterio"] for c in f["criterios"] if not c["cumple"]]) == (dice, dudas)


def test_el_atraso_tambien_duda_solo_si_una_de_las_dos_no_dice_su_zona():
    hora, dia = capa(({"f": "2026-12-24T10:00:00"}, [-77, -12])), capa(({"f": "2026-12-24T15:00:00Z"}, [-77, -12]))
    for base, suya, duda in ((dia, hora, 5), (hora, hora, 0), (hora, dia, -5), (dia, dia, 0)):
        f = una_ronda({"quebradas-via-nacional": ok(base), "vias-vecinales": ok(suya)})[0]["vias-vecinales"]
        assert (f["atraso_base_h"], f["duda_base_h"], f["sin_zona"]) == (0.0, duda, suya is hora)
    f = next(f for f in V.resumen(CONFIG, V.nuevo_estado(CONFIG, AHORA), BASE + serie("vias-vecinales", duda_base_h=5)) if f["id"] == "vias-vecinales")
    assert f["veredicto"] == "faltan datos" and [c["duda"] for c in f["criterios"] if c["duda"]] == ["la hora no dice su zona"]


def test_si_se_detiene_la_de_hoy_sus_candidatas_lo_dicen_y_se_avisa_ese_mismo_dia():
    estado = V.nuevo_estado(CONFIG, AHORA)
    estado["detenidas"] = {"quebradas-via-nacional": {"hora": iso(AHORA), "motivo": "no"}, "rayos-30-minutos": {"hora": iso(AHORA), "motivo": "x"}}
    assert veredicto("vias-vecinales", BASE + serie("vias-vecinales"), estado) == "sin comparación: la de hoy, detenida: no"
    aviso = ["quebradas-via-nacional, detenida: no. Se quedan sin comparación: vias-departamentales, vias-vecinales, pueblos-expuestos, colegios-expuestos"]
    assert V.por_avisar(CONFIG, estado, AHORA + timedelta(hours=23)) == aviso
    assert V.por_avisar(CONFIG, estado, AHORA + timedelta(hours=24)) == []


def test_una_candidata_por_probar_desde_el_peru_tambien_se_avisa():
    assert V.por_avisar(CONFIG, una_ronda(RECHAZO)[1], AHORA) == ["rios-pronostico, falta probar desde el Perú: HTTP 403 desde la nube"]


def test_la_diferencia_con_la_de_hoy_se_mide_en_puntos():
    filas = serie("quebradas-via-nacional", falla=168) + serie("vias-vecinales", falla=252)
    f = next(f for f in V.resumen(CONFIG, V.nuevo_estado(CONFIG, AHORA), filas) if f["id"] == "vias-vecinales")
    assert next(c["medido"] for c in f["criterios"] if c["criterio"] == "contesta_frente_base_min") == -0.25


def test_una_fuente_que_dijo_que_no_queda_detenida_aunque_antes_contestara_bien():
    estado = V.nuevo_estado(CONFIG, AHORA)
    estado["detenidas"]["vias-departamentales"] = {"hora": "x", "motivo": "HTTP 403"}
    assert veredicto("vias-departamentales", BASE + serie("vias-departamentales"), estado) == "detenida: HTTP 403"


def test_la_tabla_dice_tambien_lo_que_no_se_pudo_saber():
    estado = V.nuevo_estado(CONFIG, AHORA)
    tabla = V.en_tabla(estado, V.resumen(CON_OTRA, estado, serie("con-hora", fecha=str, edad_h=-300000.0)))
    assert "| faltan datos | `edad_p10_piso_h` -300000.0 (fecha demasiado adelantada) |" in tabla
    assert "`cobertura_min` None (sin medir)" in tabla


def test_sin_ninguna_ronda_faltan_datos_y_la_tabla_dice_lo_que_no_cumple():
    estado = V.nuevo_estado(CONFIG, AHORA)
    assert {f["veredicto"] for f in V.resumen(CONFIG, estado, [])} == {"faltan datos"}
    tabla = V.en_tabla(estado, V.resumen(CONFIG, estado, serie("vias-mtc-mapa", falla=100)))
    assert "| Mapa de vías del MTC | 336 | 0.7024 | no alcanza | `contesta_min` 0.7024 (se pide 0.95) |" in tabla
    assert "del 2026-12-24T15:00:00Z al 2027-01-07T15:00:00Z" in tabla


@pytest.mark.parametrize("valores, p, vale", [([], .9, None), ([5], .9, 5), (list(range(1, 11)), .9, 9), ([3, 1, 2], .5, 2)])
def test_percentil(valores, p, vale):
    assert V.percentil(valores, p) == vale


def test_toca_una_vez_por_hora_y_nunca_despues_del_ultimo_dia():
    estado = V.nuevo_estado(CONFIG, AHORA)
    assert V.le_toca(estado, AHORA)
    una_ronda({}, estado)
    assert not V.le_toca(estado, AHORA + timedelta(minutes=59)) and V.le_toca(estado, AHORA + timedelta(minutes=60))
    fin = AHORA + timedelta(days=14)
    assert V.le_toca(estado, fin - timedelta(seconds=1)) and not V.le_toca(estado, fin)


def test_una_ronda_no_cambia_el_plan():
    antes = copy.deepcopy(CONFIG)
    una_ronda({"quebradas-via-nacional": ok(VIAS), "rios-estaciones": ok(ESTACIONES)})
    assert CONFIG == antes
