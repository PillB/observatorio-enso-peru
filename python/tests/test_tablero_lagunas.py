"""El semáforo de las lagunas. Las respuestas son las del 28 de diciembre de 2026 a las 23:25 de Lima, enteras."""

import json
from pathlib import Path

import pytest

from enso.limites import locate
from enso.tablero import ext_lagunas, ext_ritmo, externo
from enso.tablero.ext_base import Contexto, EscalaCambiada, FuenteCaida, desde_iso

CARPETA = Path(__file__).parent / "fixtures" / "tablero" / "lagunas"
AHORA = "2026-12-29T04:30:00Z"
#: Latitud y longitud que da la propia lista, leídas a mano.
PUNTOS = {e["codigo"]: (e["latitud"], e["longitud"]) for e in json.loads((CARPETA / "lagunas-estaciones.json").read_text())["estaciones"]}


def lee(ahora: str = AHORA, estado: dict | None = None, **cambia):
    """``cambia``: nombre del archivo, sin extensión y con «_», → función sobre su JSON, o una falla."""
    def pedir(clave: str, url: str) -> bytes:
        cambio = cambia.get(clave.removesuffix(".json").replace("-", "_"))
        if isinstance(cambio, Exception):
            raise cambio
        d = json.loads((CARPETA / clave).read_text())
        return json.dumps(cambio(d) if cambio else d).encode()
    return ext_lagunas.lagunas(Contexto(desde_iso(ahora), pedir, {} if estado is None else estado))


def filas(lectura) -> dict:
    return {i["ambito"]["nombre"]: i for i in lectura.indicadores}


def estaciones(cambia):
    return {"lagunas_estaciones": lambda d: {"estaciones": cambia(d["estaciones"])}}


def test_las_cinco_con_el_color_del_inaigem_y_su_nivel():
    lectura = lee()
    assert {n: i["nivel"]["texto"] for n, i in filas(lectura).items()} == {
        "Palcacocha (Áncash)": "Verde: sin nivel publicado", "Carhuacocha (Huánuco)": "Verde: sin nivel publicado",
        "Gangrajanca (Huánuco)": "Amarillo: 4204,64 m s. n. m., a 3,54 m de su umbral crítico, medido el 28/12 a las 23:08",
        "Lazohuntay (Junín)": "Naranja: 4646,02 m s. n. m., 2 cm sobre su umbral crítico, medido el 28/12 a las 23:25",
        "Upiscocha (Cusco)": "Verde: 4547,69 m s. n. m., a 1,10 m de su umbral crítico"}
    assert (lectura.censo, lectura.avisos) == ((5, 5), [])


def test_cada_laguna_esta_en_el_distrito_donde_cae_su_punto():
    assert {c: x.distrito for c, x in ext_lagunas.LAGUNAS.items()} == {c: locate(*p)["code"] for c, p in PUNTOS.items()}


def test_una_que_deja_la_lista_es_un_hueco_y_no_un_verde():
    lectura = lee(**estaciones(lambda l: [e for e in l if "PALC" not in e["codigo"]]))
    falta = filas(lectura)["Palcacocha (Áncash)"]
    assert (falta["estado"], falta["valor"], lectura.censo) == ("sin_dato", None, (5, 4))


def test_una_inactiva_tampoco_es_un_verde():
    assert filas(lee(**estaciones(lambda l: [{**e, "activa": False} for e in l])))["Upiscocha (Cusco)"]["estado"] == "sin_dato"


def test_un_color_desconocido_en_una_no_borra_las_demas():
    """Una en rojo no puede desaparecer porque otra estrena un color."""
    lectura = lee(**estaciones(lambda l: [{**e, "semaforo": "gris" if "PALC" in e["codigo"] else "rojo" if "LAZUN" in e["codigo"] else e["semaforo"]} for e in l]))
    assert {n.split(" ")[0]: i["valor"] for n, i in filas(lectura).items()} == {"Palcacocha": None, "Carhuacocha": 0, "Gangrajanca": 1, "Lazohuntay": 3, "Upiscocha": 0}
    assert [c for c, _ in lectura.avisos] == ["tablero-fila-ilegible"] and lectura.censo == (5, 4)


def test_una_nueva_se_avisa():
    lectura = lee(**estaciones(lambda l: [*l, {**l[0], "codigo": "HID-ANC-PARON01-2027"}]))
    assert [c for c, _ in lectura.avisos] == ["tablero-laguna-nueva"] and len(lectura.indicadores) == 5


def test_un_verde_con_medicion_vieja_queda_atrasado():
    fila = filas(lee("2026-12-29T12:00:00Z"))["Upiscocha (Cusco)"]
    assert (fila["estado"], fila["datosHasta"][:10]) == ("atrasado", "2026-12-29")


def test_un_color_alto_sigue_aunque_su_estacion_calle_y_dice_de_cuando_es_la_medicion():
    """La estación puede dejar de transmitir justo durante el evento."""
    fila = filas(lee("2026-12-29T12:00:00Z", **estaciones(lambda l: [{**e, "semaforo": "rojo"} if "GANG" in e["codigo"] else e for e in l])))["Gangrajanca (Huánuco)"]
    assert (fila["estado"], fila["valor"]) == ("vigente", 3)
    assert "medido el 28/12 a las 23:08; la estación no manda nada más nuevo" in fila["nivel"]["texto"]


def test_un_color_alto_no_se_vence_en_el_navegador_por_la_hora_de_su_medicion():
    """Con 2,9 horas al leerse, en seis minutos pasaría de las 3 y saldría del mapa y de la cinta, aunque el INAIGEM siga en alerta."""
    fila = filas(lee("2026-12-29T07:19:00Z"))["Lazohuntay (Junín)"]
    assert (fila["estado"], desde_iso(fila["datosHasta"])) == ("vigente", desde_iso("2026-12-29T07:19:00Z"))
    assert fila["nivel"]["texto"].endswith("medido el 28/12 a las 23:25")


def test_sin_su_nivel_queda_el_semaforo_y_lo_dice():
    lectura = lee(laguna_lazohuntay=FuenteCaida("no respondió"))
    fila = filas(lectura)["Lazohuntay (Junín)"]
    assert (fila["valor"], fila["nivel"]["texto"]) == (2, "Naranja: no se pudo leer su nivel")
    assert [c for c, _ in lectura.avisos] == ["tablero-fila-ilegible"]


def test_un_verde_que_no_se_pudo_leer_no_queda_en_verde():
    """La estación pudo quedar muda hace días: sin su medición no se sabe."""
    lectura = lee(laguna_upiscocha=FuenteCaida("no respondió"))
    fila = filas(lectura)["Upiscocha (Cusco)"]
    assert (fila["estado"], fila["valor"], lectura.censo) == ("sin_dato", None, (5, 4))
    assert [c for c, _ in lectura.avisos] == ["tablero-fila-ilegible"]


ROJA = estaciones(lambda l: [{**e, "semaforo": "rojo" if "LAZUN" in e["codigo"] else "verde"} for e in l])


@pytest.mark.parametrize("despues", [
    estaciones(lambda l: [{**e, "activa": "LAZUN" not in e["codigo"], "semaforo": "verde"} for e in l]),
    estaciones(lambda l: [{**e, "semaforo": "verde"} for e in l if "LAZUN" not in e["codigo"]]),
    {**estaciones(lambda l: [{**e, "semaforo": "verde"} for e in l]), "laguna_lazohuntay": FuenteCaida("no respondió")},
    {**estaciones(lambda l: [{**e, "semaforo": "verde"} for e in l]), "laguna_lazohuntay": lambda d: {**d, "value": None}},
    {"lagunas_estaciones": FuenteCaida("no respondió")},
], ids=["inactiva", "fuera de la lista", "verde sin comprobar", "verde sin nivel", "nada responde"])
def test_una_que_estaba_en_rojo_no_se_olvida_si_deja_de_leerse(despues):
    """El aluvión puede dañar la estación: sin esto, la cinta decía que no hay rojos."""
    estado: dict = {}
    lee(AHORA, estado, **ROJA)
    fila = filas(lee("2026-12-29T05:30:00Z", estado, **despues))["Lazohuntay (Junín)"]
    assert (fila["estado"], fila["valor"], fila["nivel"]["rango"], desde_iso(fila["datosHasta"])) == ("atrasado", 3, 3, desde_iso(AHORA))
    assert fila["motivo"].startswith("Estaba en rojo el 28/12 a las 23:30. ")


def test_la_que_estaba_en_rojo_se_olvida_a_los_tres_dias_o_con_un_verde_comprobado():
    estado: dict = {}
    lee(AHORA, estado, **ROJA)
    with pytest.raises(FuenteCaida):
        lee("2027-01-01T05:00:00Z", dict(estado), lagunas_estaciones=FuenteCaida("no respondió"))
    lee("2026-12-29T05:30:00Z", estado, **estaciones(lambda l: [{**e, "semaforo": "verde"} for e in l]))
    with pytest.raises(FuenteCaida):
        lee("2026-12-29T06:30:00Z", estado, lagunas_estaciones=FuenteCaida("no respondió"))


def test_un_rojo_cuyo_nivel_no_se_pudo_leer_tampoco_se_borra_con_un_verde_sin_nivel():
    """No haberlo podido leer no es lo mismo que no publicarlo."""
    estado: dict = {}
    lee(AHORA, estado, **ROJA, laguna_lazohuntay=FuenteCaida("no respondió"))
    verdes = estaciones(lambda l: [{**e, "semaforo": "verde"} for e in l])
    fila = filas(lee("2026-12-29T05:30:00Z", estado, **verdes, laguna_lazohuntay=lambda d: {**d, "value": None}))["Lazohuntay (Junín)"]
    assert (fila["estado"], fila["valor"]) == ("atrasado", 3)


@pytest.mark.parametrize("fallas", [(False,), (False, True), (True, False)], ids=["siempre se leyó", "una falla después", "una falla antes"])
def test_la_que_nunca_publico_su_nivel_si_baja_con_un_verde_sin_nivel(fallas):
    """Palcacocha no lo publica ni en verde: si no, un amarillo suyo duraría 72 horas."""
    estado: dict = {}
    amarilla = estaciones(lambda l: [{**e, "semaforo": "amarillo" if "PALC" in e["codigo"] else e["semaforo"]} for e in l])
    for falla in fallas:
        lee(AHORA, estado, **amarilla, **({"laguna_palcacocha": FuenteCaida("no respondió")} if falla else {}))
    fila = filas(lee("2026-12-29T05:30:00Z", estado))["Palcacocha (Áncash)"]
    assert (fila["estado"], fila["valor"]) == ("vigente", 0)


def test_si_solo_queda_la_memoria_la_incidencia_no_culpa_al_inaigem():
    estado: dict = {}
    lee(AHORA, estado, **ROJA)
    despues = "2026-12-29T09:30:00Z"
    lectura = lee(despues, estado, lagunas_estaciones=FuenteCaida("no respondió"))
    atraso = ext_ritmo.explica(ext_lagunas.INAIGEM, lectura, desde_iso(despues))
    assert (atraso.causa, atraso.dice) == ("lectura", "No se pudo leer: no respondió")


@pytest.mark.parametrize("falla, tecnico", [
    ({"lagunas_estaciones": FuenteCaida("no respondió (HTTP 403)", "HTTP 403 text/html")}, "[HTTP 403 text/html]"),
    (estaciones(lambda l: [{**e, "semaforo": "morado"} for e in l]), "['morado']")], ids=["rechazo", "color nuevo"])
def test_el_registro_dice_que_fallo_y_la_pantalla_no_muestra_lo_que_mando_la_fuente(falla, tecnico):
    estado: dict = {}
    lee(AHORA, estado, **ROJA)
    lectura = lee("2026-12-29T05:30:00Z", estado, **falla)
    assert lectura.avisos[0][0] == "tablero-lagunas-por-memoria" and lectura.avisos[0][1].endswith(tecnico)
    assert tecnico not in lectura.detalle + "".join(i["motivo"] or "" for i in lectura.indicadores)


@pytest.mark.parametrize("nivel, dice", [(4646.0, ", justo en su umbral crítico"), (4645.99, ", a 1 cm de su umbral crítico"), (4647.5, ", 1,50 m sobre su umbral crítico")])
def test_cuanto_falta_para_el_umbral(nivel, dice):
    fila = filas(lee(laguna_lazohuntay=lambda d: {**d, "value": nivel}))["Lazohuntay (Junín)"]
    assert fila["nivel"]["texto"].removesuffix(", medido el 28/12 a las 23:25").endswith(f"m s. n. m.{dice}")


def test_sin_umbrales_publicados_dice_su_nivel_y_no_avisa():
    lectura = lee(laguna_lazohuntay=lambda d: {**d, "thresholds": None})
    assert filas(lectura)["Lazohuntay (Junín)"]["nivel"]["texto"] == "Naranja: 4646,02 m s. n. m., medido el 28/12 a las 23:25"
    assert lectura.avisos == []


@pytest.mark.parametrize("umbrales", [{}, {"umbral_min": 4643.0, "critico": 4646.0}])
def test_si_los_umbrales_vienen_sin_el_critico_se_avisa(umbrales):
    lectura = lee(laguna_lazohuntay=lambda d: {**d, "thresholds": umbrales})
    assert filas(lectura)["Lazohuntay (Junín)"]["valor"] == 2
    assert [c for c, _ in lectura.avisos] == ["tablero-fila-ilegible"]


@pytest.mark.parametrize("cambia, falla", [
    (lambda l: [], FuenteCaida), (lambda l: [{**e, "semaforo": "morado"} for e in l], EscalaCambiada),
    (lambda l: [{**e, "codigo": f"X{n}"} for n, e in enumerate(l)], FuenteCaida)])
def test_si_la_lista_cambio_no_se_publica_nada(cambia, falla):
    with pytest.raises(falla):
        lee(**estaciones(cambia))


def test_se_piden_al_final_para_no_quitar_tiempo_a_las_demas():
    """Son hasta seis pedidos: con el INAIGEM colgado se irían unos 150 de los 300 segundos de la corrida."""
    assert [f.id for f, _ in externo.LECTORES if f.clase != "manual"][-1] == "inaigem-lagunas"
