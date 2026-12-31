"""Lectores del SENAMHI para el tablero, contra las respuestas archivadas del 24 de diciembre de 2026."""

from __future__ import annotations

import gzip
import json
from collections import Counter
from datetime import timedelta
from pathlib import Path

import pytest

from enso.tablero import ext_senamhi as s
from enso.tablero.ext_base import FuenteCaida, departamentos, desde_iso, distritos
from tests.test_tablero_externo import FIXTURES, contexto

AHORA = "2026-12-24T15:19:00Z"  # 10:19 de Lima, cuando se guardaron las respuestas


def leido(lector, ahora: str = AHORA, estado: dict | None = None) -> dict[str, dict]:
    return {i["id"]: i for i in lector(contexto(ahora, estado=estado)).indicadores}


def filas_de(archivo: str) -> list[dict]:
    return json.loads(gzip.decompress((FIXTURES / f"{archivo}.json.gz").read_bytes()))["features"]


def con_filas(tmp_path: Path, archivo: str, filas: list[dict], ahora: str = AHORA, estado: dict | None = None):
    """Un contexto cuya única respuesta es ``archivo`` con esas filas."""
    (tmp_path / f"{archivo}.json").write_text(json.dumps({"type": "FeatureCollection", "features": filas}), encoding="utf-8")
    return contexto(ahora, tmp_path, estado)


# --- 1.1.1: encontrar los avisos nuevos --------------------------------------------------------------------------------------

def _mapa(num: int, k: int, dia: str, nivel: str = "Nivel 2", fen: str = "1") -> bytes:
    d = desde_iso(f"{dia}T05:00:00Z")
    p = {"nro_aviso": num, "nro_mapa": k, "nivel": nivel, "cod_fen": fen, "fech_ini": d.isoformat(),
         "fech_fin": (d + timedelta(days=1, seconds=-1)).isoformat()}
    return json.dumps({"type": "FeatureCollection", "features": [{"properties": p, "geometry": None}]}).encode()


class Servidor:
    """Un GeoServer que solo conoce los avisos dados: {(año, número): día}. Anota lo que se le pide."""

    def __init__(self, avisos: dict):
        self.avisos, self.pedidos = avisos, []

    def __call__(self, clave: str, url: str) -> bytes:
        self.pedidos.append(clave)
        anio, num, k = map(int, clave.removeprefix("avisos/").removesuffix("-geom").split("-"))
        dia = self.avisos.get((anio, num))
        return _mapa(num, 1, dia) if dia and k == 1 else b'{"type":"FeatureCollection","features":[]}'


def _numeros(servidor, ahora: str, estado: dict, anio: int = 2026) -> list[int]:
    ctx = contexto(ahora, estado=estado)
    ctx.pedir = servidor
    return sorted(s._Avisos(ctx, anio).leer())


HOY = "2026-12-24"


def test_encuentra_los_avisos_nuevos_despues_del_ultimo_conocido():
    estado = {"avisos": {"2026": {"ultimo": 533, "fin": {}}}}
    assert _numeros(Servidor({(2026, 533): HOY, (2026, 534): HOY}), AHORA, estado) == [533, 534]
    assert estado["avisos"]["2026"]["ultimo"] == 534


def test_un_numero_saltado_no_esconde_al_siguiente():
    estado = {"avisos": {"2026": {"ultimo": 534, "fin": {}}}}
    # 541 está a 5 de 536: solo se ve si la búsqueda sigue desde el último hallado
    servidor = Servidor({(2026, n): HOY for n in (533, 534, 536, 541)})
    assert _numeros(servidor, AHORA, estado) == [533, 534, 536, 541]


def test_sin_memoria_encuentra_el_ultimo_numero_con_pocas_preguntas():
    servidor = Servidor({(2026, n): HOY for n in range(1, 535) if n != 300})
    ctx = contexto(AHORA, estado={})
    ctx.pedir = servidor
    assert s._Avisos(ctx, 2026).primer_ultimo() == 534
    assert len(servidor.pedidos) < 45


def test_la_capa_que_olvida_los_avisos_conocidos_no_es_ningun_aviso():
    with pytest.raises(FuenteCaida, match="ya no devuelve"):
        _numeros(Servidor({}), AHORA, {"avisos": {"2026": {"ultimo": 534, "fin": {}}}})


def test_no_encontrar_ningun_aviso_no_es_ningun_peligro():
    ctx = contexto(AHORA, estado={})
    ctx.pedir = Servidor({(2026, 534): HOY})  # sin memoria y con la numeración rota, no se llega al 534
    with pytest.raises(FuenteCaida, match="no se encontró ningún aviso"):
        s.avisos(ctx)


def test_en_ano_nuevo_se_ven_los_avisos_de_los_dos_anos():
    # 1 de enero de 2027 a las 00:30 de Lima: el 545 de 2026 sigue vigente y el año nuevo empieza en 1.
    estado = {"avisos": {"2026": {"ultimo": 545, "fin": {}}}}
    ctx = contexto("2027-01-01T05:30:00Z", estado=estado)
    ctx.pedir = Servidor({(2026, 545): "2027-01-01", (2027, 1): "2027-01-01"})
    lluvia, _, _ = s._separa(ctx)
    assert [(a, n) for a, n, _ in lluvia] == [(2026, 545), (2027, 1)]


def test_los_avisos_terminados_no_se_vuelven_a_pedir():
    ctx = contexto(AHORA)
    s.avisos(ctx)
    pedir, claves = ctx.pedir, []
    ctx.pedir = lambda clave, url: claves.append(clave) or pedir(clave, url)
    s.avisos(ctx)
    assert "avisos/2026-529-1" not in claves  # terminó el 23
    assert "avisos/2026-532-1" in claves  # sigue vigente


# --- 1.1.2: el color de hoy ---------------------------------------------------------------------------------------------------

def test_los_niveles_reales_de_hoy_y_de_manana():
    hoy, manana = leido(s.avisos), leido(s.avisos, "2026-12-25T15:19:00Z")
    assert hoy["aviso-lluvia:20"]["nivel"]["rango"] == 3 and hoy["aviso-lluvia:20"]["valor"] == 4
    assert hoy["aviso-lluvia:16"]["nivel"]["rango"] == 0  # Loreto: ninguna zona de lluvia
    assert {f"aviso-lluvia:{c}" for c in departamentos()} <= set(hoy)
    assert "aviso-lluvia:2001" in hoy and "aviso-lluvia:1601" not in hoy  # Loreto entero está sin aviso: basta el 16
    assert any(hoy[k]["valor"] != manana[k]["valor"] for k in set(hoy) & set(manana))  # el mapa del 25 no es el del 24


def test_a_medianoche_de_lima_y_no_antes_cambia_el_mapa():
    maps = [{"k": 1, "from": desde_iso("2026-12-24T05:00:00Z"), "until": desde_iso("2026-12-25T04:59:59Z"), "ranks": [0, 2]},
            {"k": 2, "from": desde_iso("2026-12-25T05:00:00Z"), "until": desde_iso("2026-12-26T04:59:59Z"), "ranks": [0, 3]}]
    assert max(s.mapa_de_hoy(maps, desde_iso("2026-12-25T04:59:59Z"))["ranks"]) == 2  # 23:59:59
    assert max(s.mapa_de_hoy(maps, desde_iso("2026-12-25T05:00:00Z"))["ranks"]) == 3  # 00:00:00
    assert s.mapa_de_hoy(maps, desde_iso("2026-12-26T05:00:00Z")) is None


def test_un_aviso_de_frio_o_de_viento_no_pinta_la_lluvia():
    lectura = s.avisos(contexto(AHORA))
    # El 530 y el 531 son de temperatura y rojos en la sierra sur; el 534, de viento.
    assert lectura.detalle == ("Avisos de lluvia vigentes: N° 532, N° 533. Vigentes que no son de lluvia: "
                               "N° 530 (temperatura), N° 531 (temperatura), N° 534 (viento)")


def _retoca(cuerpo: bytes, cambia) -> bytes:
    """La misma respuesta con las propiedades de cada elemento cambiadas; el dibujo no se toca."""
    doc = json.loads(cuerpo)
    doc["features"] = [{**f, "properties": {**f["properties"], **cambia(f["properties"])}} for f in doc["features"]]
    return json.dumps(doc).encode()


def _con_cierres(pub: dict[int, str], nuevos: dict[int, dict]):
    """Las respuestas del 24 de diciembre, con el estado (``pub``) que el SENAMHI pone a los avisos que cierra y con avisos
    nuevos que dibujan lo mismo que el 533, en otro nivel (``nivel``) o de otro fenómeno (``cod_fen``)."""
    ctx = contexto(AHORA)
    pedir = ctx.pedir

    def servidor(clave: str, url: str) -> bytes:
        num = int(clave.split("-")[1])
        if num in nuevos:
            otro = {"nro_aviso": num, **nuevos[num]}
            return _retoca(pedir(clave.replace(f"-{num}-", "-533-"), url),
                           lambda p: {**otro, "nivel": otro.get("nivel", p["nivel"]) if p["nivel"] != "Nivel 1" else "Nivel 1"})
        return _retoca(pedir(clave, url), lambda p: {"pub": pub.get(num, "1")})

    ctx.pedir = servidor
    return s.avisos(ctx)


def _piura(lectura) -> int:
    return next(i["nivel"]["rango"] for i in lectura.indicadores if i["id"] == "aviso-lluvia:20")


AMARILLO = {"nivel": "Nivel 2"}


def test_el_aviso_que_el_senamhi_reemplazo_no_pinta_encima_del_nuevo():
    """El 28 de diciembre de 2026 el 541 reemplazó al 540 desde ese día; el 29, 274 distritos tenían en el 540 más nivel que en
    el 541, y el tablero contaba los dos."""
    antes, despues = _con_cierres({}, {535: AMARILLO}), _con_cierres({533: "5"}, {535: AMARILLO})
    assert _piura(antes) == 3 and _piura(despues) == 1
    assert "lluvia vigentes: N° 532, N° 535." in despues.detalle and despues.avisos == []


def test_el_aviso_cancelado_no_pinta_aunque_no_haya_otro():
    lectura = _con_cierres({533: "4"}, {})
    assert _piura(lectura) == 0 and "N° 533" not in lectura.detalle and lectura.avisos == []  # el 532 no pinta Piura


def test_un_aviso_reemplazado_por_otro_que_luego_se_cancelo_no_vuelve():
    """El sitio ya lo hacía así: el 533 dejó de regir cuando salió el 535, y cancelar el 535 no lo devuelve."""
    lectura = _con_cierres({533: "5"}, {535: {**AMARILLO, "pub": "4"}})
    assert _piura(lectura) == 0 and "lluvia vigentes: N° 532." in lectura.detalle and lectura.avisos == []


@pytest.mark.parametrize("nuevos", [{}, {535: {**AMARILLO, "cod_fen": "2"}}, {528: AMARILLO}],
                         ids=["no se ve ninguno", "el nuevo es de otro fenómeno", "el otro es anterior"])
def test_un_aviso_reemplazado_sigue_contando_si_no_se_ve_el_que_lo_reemplaza(nuevos):
    lectura = _con_cierres({533: "5"}, nuevos)
    assert _piura(lectura) == 3 and "N° 533" in lectura.detalle
    assert [c for c, _ in lectura.avisos] == ["tablero-reemplazo-sin-ver"] and "533-2026" in lectura.avisos[0][1]


def test_un_aviso_nuevo_en_otra_zona_no_reemplaza_al_que_se_cerro():
    """El 533 es posterior al 532 y del mismo fenómeno, pero no cubre ni la mitad de sus distritos."""
    lectura = _con_cierres({532: "5"}, {})
    assert "N° 532" in lectura.detalle and [c for c, _ in lectura.avisos] == ["tablero-reemplazo-sin-ver"]


def test_un_aviso_de_viento_reemplazado_no_se_cita():
    assert "N° 534" in _con_cierres({}, {}).detalle and "N° 534" not in _con_cierres({534: "5"}, {}).detalle


def test_una_semana_sin_avisos_nuevos_no_se_muestra_como_calma():
    estado = {"avisos": {"2027": {"ultimo": 1, "fin": {}}}}
    ctx = contexto("2027-02-20T15:00:00Z", estado=estado)
    ctx.pedir = Servidor({(2027, 1): "2027-02-10"})
    fila = s.avisos(ctx).indicadores[0]
    assert (fila["estado"], fila["valor"]) == ("atrasado", 1) and "7 días" in fila["motivo"]


# --- 1.1.3: umbrales de lluvia ----------------------------------------------------------------------------------------------

def test_dos_estaciones_superan_su_umbral_aunque_control_diga_atraso():
    filas = leido(s.umbrales)
    estaciones = sorted(k for k in filas if k.startswith("umbral-estacion:"))
    assert estaciones == ["umbral-estacion:PUENTE-SIMON-RODRIGUEZ-AMOTAPE", "umbral-estacion:SALITRAL-EHA-SALITRAL"]
    assert filas["umbral-estacion:SALITRAL-EHA-SALITRAL"]["valor"] == 36.2
    # De 218, dos leyeron por última vez a las 04:00 y tres a las 08:00 (2 h 19 min): las cinco salen del denominador.
    assert (filas["umbral-lluvia:PE"]["valor"], filas["umbral-lluvia:PE"]["denominador"]) == (2, 213)
    assert filas["umbral-lluvia-atrasadas:PE"]["valor"] == 5
    assert filas["umbral-lluvia:20"]["valor"] == 2


@pytest.mark.parametrize("pp, acum, espera", [(0, 30, True), (0, 29.9, False), (10, 0, True), (9.9, 0, False),
                                              (None, 30, True), (None, None, None), (-999, 0, False), (-999, -999, None)])
def test_la_lluvia_en_el_borde_del_umbral(pp, acum, espera):
    assert s.superada({"pp": pp, "umbral": 10, "pp_acum": acum, "umb_acum": 30, "control": 1}) is espera


def _una_estacion(**cambios) -> dict:
    base = next(f for f in filas_de("umbrales") if f["properties"]["nombre"] == "SALITRAL EHA")
    return {**base, "id": cambios.get("nombre", base["id"]), "properties": {**base["properties"], **cambios}}


def test_dos_horas_de_atraso_es_el_limite(tmp_path):
    fila = _una_estacion(hora="08:00:00")
    en = {i["id"]: i for i in s.umbrales(con_filas(tmp_path, "umbrales", [fila], "2026-12-24T15:00:00Z")).indicadores}
    assert en["umbral-lluvia:20"]["valor"] == 1  # 10:00 − 08:00 = 2 h exactas
    ctx = con_filas(tmp_path, "umbrales", [fila], "2026-12-24T15:00:01Z")
    en = {i["id"]: i for i in s.umbrales(ctx).indicadores}
    assert en["umbral-lluvia:20"]["estado"] == "sin_dato"
    # La estación que llegó a su umbral y calló no desaparece: se ve, y se ve atrasada.
    assert en["umbral-estacion:SALITRAL-EHA-SALITRAL"]["estado"] == "atrasado"


def test_si_la_capa_pasa_a_hora_utc_no_se_publica(tmp_path):
    with pytest.raises(FuenteCaida, match="hora futura"):
        s.umbrales(con_filas(tmp_path, "umbrales", [_una_estacion(hora="15:00:00", nombre=n) for n in "ABC"]))


@pytest.mark.parametrize("ahora, hasta, al_dia", [
    ("2026-12-24T12:57:09Z", "2026-12-24T12:57:09Z", 1), ("2026-12-24T12:45:00Z", "2026-12-24T12:45:00Z", 1), ("2026-12-24T12:44:59Z", None, 0)])
def test_una_estacion_con_el_reloj_adelantado_no_frena_el_envio(tmp_path, ahora, hasta, al_dia):
    """El 24 de diciembre Arequipa mandó lo de las 15:00 a las 14:57: el contrato rechazaba el documento entero."""
    normal = _una_estacion(hora="06:00:00", nombre="OTRA")
    ctx = con_filas(tmp_path, "umbrales", [_una_estacion(hora="08:00:00"), normal], ahora)
    lectura = s.umbrales(ctx)
    en = {i["id"]: i for i in lectura.indicadores}
    assert (en["umbral-lluvia:PE"]["denominador"], lectura.censo) == (1 + al_dia, (2, 1 + al_dia))
    assert en["umbral-lluvia:PE"]["datosHasta"] == (hasta or "2026-12-24T11:00:00Z")
    assert bool(lectura.avisos) is not bool(al_dia), "la que se descarta se dice"


# --- 1.1.4: ríos -------------------------------------------------------------------------------------------------------------

def test_un_rio_en_nivel_0_con_dato_viejo_no_es_normal():
    filas = leido(s.rios)
    assert filas["rio-estacion:47E01126"]["estado"] == "atrasado"  # Cabo Inga, 22 de diciembre
    assert filas["rio-estacion:230801"]["estado"] == "atrasado"  # Pallanga, 21 de diciembre
    puente = filas["rio-estacion:47E0B1DE"]  # Pte. Simón Rodríguez
    assert (puente["estado"], puente["nivel"]["rango"], puente["nivel"]["texto"]) == ("vigente", 2, "Umbral naranja")
    assert filas["rio-umbral:20"]["nivel"]["rango"] == 2 and filas["rio-umbral:20"]["valor"] == 1
    # En el país: naranja la de Piura y amarillas Santa María de Nanay y Requena.
    assert (filas["rio-umbral:PE"]["valor"], filas["rio-umbral:PE"]["nivel"]["texto"]) == (3, "1 en umbral naranja, 2 en umbral amarillo")
    # Tumbes: cuenta solo las que están al día (Cabo Inga no).
    assert filas["rio-umbral:24"]["denominador"] < sum(1 for f in filas_de("estaciones")
                                                       if f["properties"]["nom_departamento"] == "TUMBES")


def test_el_atraso_permitido_sale_del_ritmo_de_cada_estacion():
    cada_hora = [f"2026-12-24T{h:02d}:00:00Z" for h in range(8, 14)]
    cuatro_al_dia = [f"2026-12-{d}T{h}:00:00Z" for d in (22, 23) for h in ("11", "15", "19", "23")]
    assert s.max_atraso("230801", cada_hora) == 3  # convencional por su código, pero lee cada hora: 1 + 2
    assert s.max_atraso("47E01126", cuatro_al_dia) == 14  # de 23:00 a 11:00 son 12, + 2
    assert s.max_atraso("230801", ["2026-12-20T11:00:00Z", "2026-12-24T11:00:00Z"] * 1) == 26  # poco historial: por tipo
    assert s.max_atraso("47E01126", []) == 3
    # Una estación que calló cuatro días no gana por eso el derecho a callar cuatro días.
    assert s.max_atraso("47E01126", ["2026-12-10T11:00:00Z", *cuatro_al_dia]) == 26


def test_una_estacion_inactiva_no_cuenta_como_normal(tmp_path):
    base = next(f for f in filas_de("estaciones") if f["id"].endswith("47E0B1DE"))
    fila = {**base, "properties": {**base["properties"], "nivel": -1}}
    en = {i["id"]: i for i in s.rios(con_filas(tmp_path, "estaciones", [fila])).indicadores}
    assert en["rio-estacion:47E0B1DE"]["nivel"]["rango"] is None
    assert en["rio-umbral:20"]["estado"] == "sin_dato"


# --- 1.1.5: embalses y quebradas ----------------------------------------------------------------------------------------------

def test_embalses():
    filas = leido(s.embalses)
    poechos = filas["embalse:N_POE001"]
    assert (poechos["valor"], poechos["datosHasta"], poechos["estado"]) == (12.22, "2026-12-23T05:00:00Z", "vigente")
    # A más de 7 días: Sistema de Lagunas (30 nov), Jarumas (15 dic) y Lagunillas (17 dic, 7 d 10 h). El Frayle (12 nov) lo da
    # la AUTODEMA.
    viejos = sorted(i["ambito"]["nombre"].split(" (")[0] for i in filas.values() if i["estado"] == "atrasado")
    assert viejos == ["Jarumas", "Lagunillas", "Sistema De Lagunas"]


def test_un_distrito_escrito_de_otra_forma_por_el_senamhi_tiene_su_codigo():
    """Los cinco que el 28 de diciembre salieron sin código; el nombre cortado solo vale si es el único de su provincia."""
    casos = {("02", "HUARAZ", "PAMPAS GRANDE"): "020109", ("06", "CONTUMAZA", "SANTA CRUZ DE TOLED"): "060506",
             ("08", "LA CONVENCION", "KIMBIRI"): "080907", ("10", "LEONCIO PRADO", "DANIEL ALOMIA ROBLES"): "100602",
             ("23", "TARATA", "HEROES ALBARRACIN"): "230402", ("06", "CONTUMAZA", "SANTA CRUZ"): None,
             ("06", "CUTERVO", "SANTO DOMINGO DE LA CAP"): "060612", ("02", "HUARAZ", "DISTRITO INVENTADO"): None,
             ("03", "CHINCHEROS", "ANCO_HUALLO"): "030602"}
    assert {d: s._codigo_quebradas(*d) for d in casos} == casos


def test_el_callao_muestra_los_rios_que_llegan_a_el():
    ids = leido(s.rios)
    assert (ids["rio-umbral:07"]["denominador"], ids["rio-umbral:07"]["estado"]) == (5, "vigente")
    assert "Rímac" in ids["rio-umbral:07"]["nombre"] and ids["rio-umbral:19"]["estado"] == "sin_dato"


def test_una_crecida_en_chosica_sube_el_nivel_del_callao(tmp_path):
    filas = [{**f, "properties": {**f["properties"], "nivel": 3 if f["properties"]["nom_estacion"] == "CHOSICA" else 0}}
             for f in filas_de("estaciones") if f["properties"]["nom_cuenca"] == "Cuenca Rímac"]
    ids = {i["id"]: i for i in s.rios(con_filas(tmp_path, "estaciones", filas)).indicadores}
    assert (ids["rio-umbral:07"]["valor"], ids["rio-umbral:07"]["nivel"]["rango"]) == (1, 3)


def test_una_estacion_sin_ninguna_lectura_lo_dice(tmp_path):
    filas = filas_de("estaciones")
    filas[0] = {**filas[0], "properties": {**filas[0]["properties"], "fecha_hora": None}}
    motivos = [i["motivo"] for i in s.rios(con_filas(tmp_path, "estaciones", filas)).indicadores if i["ambito"]["nivel"] == "estacion" and i["estado"] == "sin_dato"]
    assert "El SENAMHI la lista sin ninguna lectura" in motivos


def _lector(id_: str):
    return next(leer for f, leer in s.LECTORES if f.id == f"senamhi-{id_}")


def test_lo_expuesto_a_las_quebradas_con_su_total():
    vias, salud = leido(_lector("expuestos-vias")), leido(_lector("expuestos-salud"))
    # 909 391,7 m en nivel 3 más 397 237,7 m en nivel 4, de 2 228 756,9 m en aviso: los totales que declara la capa.
    assert (vias["expuestos-vias:PE"]["valor"], vias["expuestos-vias:PE"]["denominador"]) == (1306.6, 2228.8)
    assert (salud["expuestos-salud:PE"]["valor"], salud["expuestos-salud:PE"]["denominador"]) == (403, 633)  # 201 + 202
    for id_ in ("expuestos-vias", "expuestos-salud", "expuestos-escuelas", "expuestos-ccpp"):
        assert all(i["valor"] <= i["denominador"] for i in leido(_lector(id_)).values())


def test_una_respuesta_cortada_no_se_toma_por_el_total(tmp_path):
    filas = filas_de("expuestos-salud")
    with pytest.raises(FuenteCaida, match="declara un total"):
        _lector("expuestos-salud")(con_filas(tmp_path, "expuestos-salud", filas[:len(filas) // 2]))


def _rangos_a_mano() -> dict[tuple, int]:
    """Distrito → nivel más alto, sumado aquí aparte del lector. Son 1060 filas; varias por distrito."""
    out: dict[tuple, int] = {}
    for f in filas_de("quebradas"):
        p = f["properties"]
        donde = (p["nombdep"], p["nombprov"], p["nombdist"])
        out[donde] = max(out.get(donde, 0), int(p["nivel"][-1]) - 1)
    return out


def test_quebradas_cuenta_distritos_y_no_filas():
    filas, a_mano = leido(s.quebradas, "2026-12-18T18:00:00Z"), _rangos_a_mano()
    pais = filas["quebradas-distritos:PE"]
    assert (pais["valor"], pais["estado"]) == (sum(r > 0 for r in a_mano.values()), "vigente")
    por_distrito = [i["nivel"]["rango"] for k, i in filas.items() if k.startswith("aviso-quebradas:")]
    assert sorted(por_distrito) == sorted(r for r in a_mano.values() if r)  # todos los nombres tienen su UBIGEO
    imaza = filas["aviso-quebradas:010205"]
    assert (imaza["ambito"]["nombre"], imaza["nivel"]["rango"]) == ("Imaza", a_mano[("AMAZONAS", "BAGUA", "IMAZA")])


def test_la_fila_de_quebradas_no_pone_a_todos_en_el_color_del_peor():
    """«Nivel 4 (rojo). 738 distritos» se leía como 738 en rojo, y eran 152 (29-12-2026)."""
    pais, hay = leido(s.quebradas, "2026-12-18T18:00:00Z")["quebradas-distritos:PE"], Counter(_rangos_a_mano().values())
    dice, *vale = pais["nivel"]["texto"].split(". ")
    assert dice == f"{hay[3]} en nivel 4 (rojo), {hay[2]} en nivel 3 (naranja), {hay[1]} en nivel 2 (amarillo)"
    assert vale == ["Vale hasta el 19/12 a las 13:00"]  # el aviso es del 18/12
    assert (pais["nivel"]["rango"], pais["valor"]) == (3, hay[3] + hay[2] + hay[1])


def test_un_distrito_nuevo_lleva_el_aviso_del_que_se_separo_sin_sumar_al_total(tmp_path):
    """El 28-12-2026 las quebradas en aviso dentro de La Morada iban a nombre de Cholón, y el mapa decía «sin aviso» en La Morada."""
    def fila(dep, prov, dist, nivel):
        f = {**json.loads(json.dumps(filas_de("quebradas")[0])), "id": dist}
        f["properties"].update(nombdep=dep, nombprov=prov, nombdist=dist, nivel=f"Nivel {nivel}")
        return f

    filas = [fila("HUANUCO", "MARAÑON", "CHOLON", 4), fila("HUANUCO", "LEONCIO PRADO", "JOSE CRESPO Y CASTILLO", 4),
             fila("HUANUCO", "LEONCIO PRADO", "PUCAYACU", 2)]
    lectura = s.quebradas(con_filas(tmp_path, "quebradas", filas, "2026-12-18T18:00:00Z"))
    por = {i["id"]: i for i in lectura.indicadores}
    assert por["aviso-quebradas-origen:100704"]["nivel"]["rango"] == 3  # La Morada, de Cholón
    assert por["quebradas-distritos:PE"]["valor"] == 3  # lo que dice el SENAMHI, sin los nuevos
    assert "aviso-quebradas-origen:100607" not in por, "a Pucayacu el SENAMHI sí lo nombra: manda lo suyo"
    assert "aviso-quebradas-origen:250307" not in por, "Padre Abad no está en aviso"


def test_los_distritos_nuevos_y_su_origen_existen_y_son_del_mismo_departamento():
    todos = set(distritos())
    for nuevo, de in s.ORIGEN.items():
        assert {nuevo, *de} <= todos and nuevo not in de and {o[:2] for o in de} == {nuevo[:2]}, nuevo


def test_el_aviso_de_quebradas_de_hace_seis_dias_no_dice_como_esta_hoy():
    """El 24 de diciembre lo expuesto era de un aviso de ese día: el del 18 no «venció» y ya, hay otro que no se lee."""
    with pytest.raises(FuenteCaida, match=r"más nuevo que el del 18/12, y su nivel por distrito no llegó$") as falla:
        leido(s.quebradas)
    assert falla.value.tecnico == "lo dice expuestos-vias", "el nombre interno no va en la pantalla"
    # Con lo expuesto también vencido, el aviso terminó y no hay otro.
    assert {(i["estado"], i["motivo"]) for i in leido(s.quebradas, "2026-12-26T15:00:00Z").values()} == {("atrasado", s.TARDE_QUEBRADAS)}


@pytest.mark.parametrize("ahora, estado, dice", [
    ("2026-12-19T17:59:59Z", "vigente", "Vale hasta el 19/12 a las 13:00"),
    ("2026-12-19T18:00:00Z", "vigente", "Valió hasta el 19/12 a las 13:00"),  # la hora de margen: el nuevo puede tardar
    ("2026-12-19T18:59:59Z", "vigente", "Valió hasta el 19/12 a las 13:00"),
    ("2026-12-19T19:00:01Z", "atrasado", "")])
def test_el_aviso_de_quebradas_vence_al_dia_siguiente(ahora, estado, dice):
    ctx = contexto(ahora)
    ctx.capas.update({e[0]: [] for e in s.EXPUESTOS})  # sin nada expuesto: no hay otro aviso
    pais = next(i for i in s.quebradas(ctx).indicadores if i["id"] == "quebradas-distritos:PE")
    assert pais["nivel"]["texto"].partition(". ")[2] == dice, "de uno vencido no se dice que vale"
    assert pais["estado"] == estado  # 18 dic 00:00 + 38 h = 19 dic 14:00


def test_si_no_se_pudo_mirar_lo_expuesto_no_se_dice_que_el_aviso_vencio():
    ctx = contexto("2026-12-24T15:19:02Z")
    pedir = ctx.pedir

    def solo_la_primera(clave, url):
        if clave.startswith("expuestos-"):
            raise FuenteCaida("no respondió")
        return pedir(clave, url)
    ctx.pedir = solo_la_primera
    with pytest.raises(FuenteCaida, match="del 18/12 ya terminó y no se pudo comprobar si hay uno más nuevo"):
        s.quebradas(ctx)


# --- 1.4.1: vías en ríos con crecida (modelo) -----------------------------------------------------------------------------------

def test_los_km_son_los_del_dia_de_hoy_y_no_los_de_la_capa_01():
    """El 24 de diciembre la capa 01 seguía siendo la del 23: 747,1 km. La del 24 era la 02, con 634,8 (a mano)."""
    ayer, hoy = leido(s.vias, "2026-12-24T04:59:59Z"), leido(s.vias, "2026-12-24T05:00:00Z")
    assert [(d["vias-crecida:PE"]["valor"], d["vias-crecida:PE"]["datosHasta"]) for d in (ayer, hoy)] == [
        (747.1, "2026-12-23T05:00:00Z"), (634.8, "2026-12-24T05:00:00Z")]
    assert abs(sum(i["valor"] for k, i in hoy.items() if k != "vias-crecida:PE") - 634.8) < 1.5
    assert hoy["vias-crecida:PE"]["nivel"] is None and "modelo" in hoy["vias-crecida:PE"]["nombre"]


def test_un_modelo_sin_el_dia_de_hoy_es_un_hueco():
    ctx = contexto("2026-12-26T15:00:00Z")
    ctx.capas.update({f"sonics-dia-{k}": [{"fecha": f"2026-12-{16 + k}Z"}] for k in range(1, 8)})
    with pytest.raises(FuenteCaida, match="no trae el día de hoy: sus capas son del 2026-12-17, .*, 2026-12-23$"):
        s.vias(ctx)


@pytest.mark.parametrize("empieza, motivo", [(26, None), (25, None), (24, "Modelo atrasado, del 24/12"), (23, "Modelo atrasado, del 23/12"), (20, "Modelo atrasado, del 20/12")])
def test_un_modelo_sin_renovar_da_el_dia_de_hoy_y_dice_de_cuando_es(empieza, motivo):
    """El 29 de diciembre la corrida era del 26: hoy estaba en la cuarta capa. Aquí salía sin dato y «Lo que viene» sí lo daba."""
    ctx = contexto("2026-12-26T15:00:00Z")
    ctx.capas.update({f"sonics-dia-{k}": [{"fecha": f"2026-12-{empieza + k - 1}Z"}] for k in range(1, 8)})
    ctx.capas[f"sonics-vial-{27 - empieza}"] = [{"longitud": 1500, "coddep": "16", "departamen": "LORETO", "nivel": "Nivel 3"}]
    pais = next(i for i in s.vias(ctx).indicadores if i["id"] == "vias-crecida:PE")
    assert (pais["valor"], pais["motivo"], pais["estado"]) == (1.5, motivo, "atrasado" if motivo else "vigente")
    assert (pais["datosHasta"], s.VIAS_ATRASO) == ("2026-12-26T05:00:00Z", 1)


# --- 1.6.2: los dos ceros -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("archivo, lector", [("umbrales", s.umbrales), ("estaciones", s.rios), ("embalses", s.embalses),
                                             ("sonics-vial-2", s.vias)])
def test_un_inventario_vacio_es_una_capa_rota(tmp_path, archivo, lector):
    with pytest.raises(FuenteCaida):
        lector(con_filas(tmp_path, archivo, []))


def test_cero_avisos_con_la_capa_respondiendo_es_normal(tmp_path):
    # El 27 a las 06:00 de Lima ya terminaron el 532 y el 533: la capa sigue contestando y no hay aviso de lluvia.
    filas = leido(s.avisos, "2026-12-27T11:00:00Z")
    assert filas.pop("avisos-lluvia:PE")["valor"] == 0
    assert {(i["estado"], i["nivel"]["rango"]) for i in filas.values()} == {("vigente", 0)}
    ctx = con_filas(tmp_path, "quebradas", [])
    ctx.capas["expuestos-vias"] = []
    vacio = {i["id"]: i for i in s.quebradas(ctx).indicadores}
    assert (vacio["quebradas-distritos:PE"]["estado"], vacio["quebradas-distritos:PE"]["valor"]) == ("vigente", 0)


# --- Hallazgos del red team (puerta A) ---------------------------------------------------------------------------------------

def test_un_distrito_con_otro_nivel_que_su_provincia_se_dice_aparte():
    """El 24 de diciembre la provincia de Chiclayo estaba en rojo por sus distritos altos; Chiclayo distrito, en amarillo."""
    ids = leido(s.avisos)
    assert (ids["aviso-lluvia:1401"]["nivel"]["rango"], ids["aviso-lluvia:140101"]["nivel"]["rango"]) == (3, 1)
    assert ids["aviso-lluvia:140101"]["ambito"] == {"nivel": "distrito", "codigo": "140101", "nombre": "Chiclayo"}
    finos = [i for i in ids if len(i) == len("aviso-lluvia:140101")]
    assert len(finos) == 519
    # El nivel de una provincia es el más alto de los suyos: un distrito aparte siempre está por debajo.
    assert all(ids[i]["nivel"]["rango"] < ids[i[:-2]]["nivel"]["rango"] for i in finos)


def _estaciones_con(cambia) -> list[dict]:
    filas = filas_de("estaciones")
    cambia(next(f for f in filas if f["id"].endswith(".47E0415A"))["properties"])  # Puente Ñácara, Piura
    return filas


@pytest.mark.parametrize("hora, esperado", [
    ("2026-12-24T08:00:00Z", (3, "atrasado", 2)),   # calló hace 7 h en rojo: su departamento no baja a naranja
    ("2026-12-21T15:00:00Z", (2, "vigente", 1))])   # hace más de 3 días: ya no dice nada de hoy
def test_una_estacion_que_calla_en_rojo_no_baja_a_su_departamento(tmp_path, hora, esperado):
    filas = _estaciones_con(lambda p: p.update(nivel=3, fecha_hora=hora))
    lectura = s.rios(con_filas(tmp_path, "estaciones", filas))
    piura = next(i for i in lectura.indicadores if i["id"] == "rio-umbral:20")
    assert (piura["nivel"]["rango"], piura["estado"], piura["valor"]) == esperado
    assert ("1 callaron sobre su umbral" in lectura.detalle) == (esperado[1] == "atrasado")


def test_quebradas_vacia_con_vias_expuestas_hoy_no_es_sin_aviso(tmp_path):
    con_filas(tmp_path, "expuestos-vias", filas_de("expuestos-vias"))
    with pytest.raises(FuenteCaida, match="aviso vigente según expuestos-vias"):
        s.quebradas(con_filas(tmp_path, "quebradas", []))
    # Al día siguiente, ya vencido lo expuesto, una capa vacía sí es «ningún aviso».
    mas_tarde = s.quebradas(con_filas(tmp_path, "quebradas", [], ahora="2026-12-25T20:00:00Z"))
    assert mas_tarde.indicadores[0]["valor"] == 0


def test_quebradas_vacia_sin_poder_comprobarlo_es_un_hueco(tmp_path):
    with pytest.raises(FuenteCaida, match="no se pudo comprobar"):
        s.quebradas(con_filas(tmp_path, "quebradas", []))


@pytest.mark.parametrize("cambio", [{"nivel": None}, {"fecha_hora": None}, {"nom_departamento": "OTRO"}])
def test_una_estacion_ilegible_no_apaga_a_las_demas(tmp_path, cambio):
    lectura = s.rios(con_filas(tmp_path, "estaciones", _estaciones_con(lambda p: p.update(cambio))))
    ids = {i["id"]: i for i in lectura.indicadores}
    assert (ids["rio-estacion:47E0415A"]["estado"], ids["rio-estacion:47E0415A"]["valor"]) == ("sin_dato", None)
    assert sum(i.startswith("rio-estacion:") for i in ids) == 143
    assert lectura.censo[0] == 143
    assert [c for c, _ in lectura.avisos] == ["tablero-fila-ilegible"]


def test_un_nivel_fuera_de_escala_si_apaga_la_capa(tmp_path):
    with pytest.raises(FuenteCaida, match="fuera de la escala"):
        s.rios(con_filas(tmp_path, "estaciones", _estaciones_con(lambda p: p.update(nivel=4))))


def test_muchas_filas_ilegibles_son_una_capa_que_cambio(tmp_path):
    filas = filas_de("estaciones")
    for f in filas[:8]:  # el 5 % de 143 es 7,15
        f["properties"]["fecha_hora"] = None
    with pytest.raises(FuenteCaida, match="8 de 143"):
        s.rios(con_filas(tmp_path, "estaciones", filas))
    filas[7]["properties"]["fecha_hora"] = "2026-12-24T14:00:00Z"
    assert len(s.rios(con_filas(tmp_path, "estaciones", filas)).indicadores) == 26 + 143


@pytest.mark.parametrize("valor", [None, 131, "12,22"])
def test_un_embalse_imposible_queda_sin_dato_y_los_otros_siguen(tmp_path, valor):
    filas = filas_de("embalses")
    malo = next(f for f in filas if f["id"].endswith("N_POE001"))
    malo["properties"]["porcentaje"] = valor
    ids = {i["id"]: i for i in s.embalses(con_filas(tmp_path, "embalses", filas)).indicadores}
    assert (len(ids), ids["embalse:N_POE001"]["estado"]) == (24, "sin_dato")


def test_filas_repetidas_cuentan_una_vez(tmp_path):
    filas = filas_de("umbrales")
    ids = {i["id"]: i for i in s.umbrales(con_filas(tmp_path, "umbrales", filas + filas)).indicadores}
    assert (ids["umbral-lluvia:PE"]["valor"], ids["umbral-lluvia-atrasadas:PE"]["denominador"]) == (2, 218)
    otra = json.loads(json.dumps(filas[0]))
    otra["properties"]["pp"] = 99
    with pytest.raises(FuenteCaida, match="dos elementos distintos"):
        s.umbrales(con_filas(tmp_path, "umbrales", [*filas, otra]))


# --- Un error del servidor no es un aviso que no existe ----------------------------------------------------------------------

@pytest.mark.parametrize("cuerpo", [b'<?xml version="1.0"?><ServiceExceptionReport><ServiceException>x</ServiceException>',
                                    b"<html>404</html>", b"", b'{"error":1}'])
def test_un_error_del_servidor_en_un_aviso_no_lo_borra(cuerpo):
    servidor = Servidor({(2026, 533): "2026-12-24", (2026, 534): "2026-12-24"})
    estado = {"avisos": {"2026": {"ultimo": 533, "fin": {}}}}
    ctx = contexto(AHORA, estado=estado)
    ctx.pedir = lambda clave, url: cuerpo if clave == "avisos/2026-534-1" else servidor(clave, url)
    with pytest.raises(FuenteCaida):
        s._Avisos(ctx, 2026).leer()


VACIA = b'{"type":"FeatureCollection","features":[]}'


def _con_capas(respuestas: dict):
    def pedir(clave: str, url: str) -> bytes:
        if clave not in respuestas:
            raise FuenteCaida("no respondió")
        return respuestas[clave]
    ctx = contexto(AHORA)
    ctx.pedir = pedir
    return ctx


def test_nada_expuesto_con_un_aviso_vigente_es_una_capa_rota():
    vias = gzip.decompress((FIXTURES / "expuestos-vias.json.gz").read_bytes())
    with pytest.raises(FuenteCaida, match="según expuestos-vias"):
        _lector("expuestos-salud")(_con_capas({"expuestos-salud": VACIA, "expuestos-vias": vias}))


def test_sin_aviso_en_ninguna_capa_lo_expuesto_es_cero():
    ctx = _con_capas({k: VACIA for k in s._testigos()})
    [pais] = _lector("expuestos-salud")(ctx).indicadores
    assert (pais["id"], pais["valor"], pais["estado"]) == ("expuestos-salud:PE", 0, "vigente")


def test_un_numero_que_no_existe_se_pregunta_una_sola_vez():
    servidor = Servidor({(2026, 533): "2026-12-24"})
    _numeros(servidor, AHORA, {"avisos": {"2026": {"ultimo": 533, "fin": {}}}})
    assert len(servidor.pedidos) == len(set(servidor.pedidos))
