"""La historia corta de un indicador (``ext_serie``), con las respuestas archivadas del 28 de diciembre de 2026."""

import json
from datetime import date, timedelta

import pytest

from enso.tablero import ext_boletines, ext_camas, ext_serie, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, departamentos, desde_iso
from enso.tablero.ext_salud import dengue
from tests.test_tablero_externo_salas import AHORA, RESPUESTAS, lee


@pytest.fixture(scope="module")
def filas() -> dict:
    estado, todas = {}, {}
    for lector in (dengue, ext_boletines.leptospirosis, ext_boletines.diarreas, ext_boletines.respiratorias, ext_camas.lee):
        todas |= lee(lector, estado=estado)[0]
    ext_serie.agrega(estado, list(todas.values()), desde_iso(AHORA))
    return todas


def _en(serie: dict, domingo: str, clave: str = "valores"):
    return serie[clave][(date.fromisoformat(domingo) - date.fromisoformat(serie["desde"])).days // serie["dias"]]


@pytest.mark.parametrize("id_, domingo", [
    ("dengue-se:PE", "2026-12-13"), ("dengue-se:20", "2026-12-13"), ("dengue-hospital-se:PE", "2026-12-13"), ("leptospirosis-se:PE", "2026-12-13"),
    ("diarreas-se:PE", "2026-12-06"), ("diarreas-se:20", "2026-12-06"), ("respiratorias-se:PE", "2026-12-06"), ("neumonias-se:PE", "2026-12-06")])
def test_la_serie_dice_lo_mismo_que_su_fila_en_la_semana_que_la_fila_nombra(filas, id_, domingo):
    fila = filas[id_]
    assert f"del {domingo[8:]}/12 al" in fila["nombre"], fila["nombre"]
    assert _en(fila["serie"], domingo) == fila["valor"] > 0


def test_una_semana_de_dengue_esta_completa_a_los_14_dias(filas):
    """Corte del lunes 28: la del 6 al 12 cerró hace 16 días; la del 13 al 19, hace 9."""
    serie = filas["dengue-se:PE"]["serie"]
    ultima = date.fromisoformat(serie["desde"]) + timedelta(weeks=len(serie["valores"]) - 1)
    completas = ultima - timedelta(weeks=serie["incompletos"])
    assert completas == date(2026, 12, 6) and ultima == date(2026, 12, 20), "la que empezó el 27 está en curso y no entra"
    assert filas["diarreas-se:PE"]["serie"]["incompletos"] == 1 and filas["neumonias-se:PE"]["serie"]["incompletos"] == 1


@pytest.mark.parametrize("hasta, incompletas", [("2026-12-25", 3), ("2026-12-26", 2), ("2027-01-02", 1), ("2027-01-09", 0)])
def test_cuantas_semanas_de_dengue_faltan_completar(hasta, incompletas):
    semanas = [date(2026, 11, 1) + timedelta(weeks=n) for n in range(8)]
    assert ext_serie._incompletas("dengue-se:PE", semanas, date.fromisoformat(hasta), {}) == incompletas


def _enero(hoy: str, semanal: str = "") -> dict:
    """La diaria se leyó por última vez el 31 de diciembre. En enero ya es la de 2027; la semanal, si acaso, trae los dos años."""
    estado = {}
    tablas = lambda v: {q: {c: v for c in departamentos()} for q in ("casos", "hospital", "muertes")}  # noqa: E731
    estado["cdc-diaria-dengue"] = {"corte": "2026-12-31", "confirmadas": 0, "tablas": tablas([10] * 52)}
    ext_serie.anota(estado, [], desde_iso("2026-12-31T20:00:00Z"))
    estado["cdc-diaria-dengue"] = {"corte": hoy, "anio": 2027, "confirmadas": 0, "tablas": tablas([20, 20, 20])}
    if semanal:
        sala = json.loads(RESPUESTAS["dengue"])
        for lugar, s in sala["series"].items():
            casos = 750 if lugar == "NACIONAL" else 30
            s["anios"] = {"2026": [[n, casos * n] for n in range(1, 53)], "2027": [[n, casos * n] for n in range(1, 3)]}
        estado["dengue"] = {"corte": semanal, "sala": sala}
    return ext_serie.anota(estado, [], desde_iso(f"{hoy}T20:00:00Z"))


def _pais(memoria: dict, hoy: str, id_: str = "dengue-se:PE") -> dict:
    return ext_serie.semanal(id_, memoria["semanas"][id_], date.fromisoformat(hoy), memoria["cortes"])


def test_las_ultimas_semanas_de_2026_no_pasan_por_completas():
    """El 31 de diciembre, la del 13 al 19 llevaba 12 días cerrada: le faltaban casos, y la diaria de 2027 ya no los trae."""
    serie = _pais(_enero("2027-01-09"), "2027-01-09")
    primera = date.fromisoformat(serie["desde"]) + timedelta(weeks=len(serie["valores"]) - serie["incompletos"])
    assert primera == date(2026, 12, 13) and _en(serie, "2026-12-13") == 250


def test_a_los_28_dias_una_semana_que_nadie_completo_no_se_sabe():
    serie = _pais(_enero("2027-01-19"), "2027-01-19", "dengue-hospital-se:PE")
    assert _en(serie, "2026-12-06") == 250, "cerró el 12 y se leyó a los 19 días"
    assert _en(serie, "2026-12-13") is None and _en(serie, "2026-12-20") == 250, "cerraron hace 31 y 24 días"


def test_la_sala_semanal_completa_diciembre_y_no_toca_lo_que_leyo_antes_que_la_diaria():
    memoria = _enero("2027-01-19", semanal="2027-01-16")
    serie = _pais(memoria, "2027-01-19")
    assert [_en(serie, d) for d in ("2026-12-13", "2026-12-20", "2026-12-27", "2027-01-03")] == [750, 750, 750, 500]
    assert serie["incompletos"] == 2, "la del 27 cerró 14 días antes del corte de la semanal: solo faltan las de enero"
    assert _pais(memoria, "2027-01-19", "dengue-hospital-se:PE")["incompletos"] == 4, "de hospitalizados no hay otra fuente"


def test_una_semana_que_nadie_va_a_completar_se_nombra_para_que_el_total_la_descuente():
    """El 26 de enero la del 13 y la del 20 de diciembre ya no son «puede subir»: su número salió bajo para siempre."""
    memoria = _enero("2027-01-26", semanal="2027-01-23")
    hospital = _pais(memoria, "2027-01-26", "dengue-hospital-se:PE")
    assert hospital["perdidas"] == ["2026-12-13", "2026-12-20"] and [_en(hospital, d) for d in hospital["perdidas"]] == [None, None]
    assert "perdidas" not in _pais(memoria, "2027-01-26"), "los casos los completó la semanal"
    assert "perdidas" not in _pais(_enero("2027-01-09", semanal="2026-12-19"), "2027-01-09"), "todavía pueden subir"


def test_en_enero_una_semanal_atrasada_no_reemplaza_la_ultima_diaria_de_2026():
    assert _en(_pais(_enero("2027-01-09", semanal="2026-12-19"), "2027-01-09"), "2026-12-06") == 250, "la semanal del 19 decía 750"


def test_una_semanal_mas_vieja_no_reemplaza_a_la_diaria():
    estado = {}
    lee(dengue, estado=estado)
    assert estado["dengue"]["corte"] < estado["cdc-diaria-dengue"]["corte"]
    memoria = ext_serie.anota(estado, [], desde_iso(AHORA))
    assert memoria["semanas"]["dengue-se:PE"]["2026-12-13"] == 21620, "la semanal dice 15540"


def test_una_semana_que_le_falta_a_un_departamento_no_cuenta_como_leida():
    estado = {}
    lee(dengue, estado=estado)
    estado["cdc-diaria-dengue"]["corte"] = "2026-12-01"  # más vieja que la semanal: todo lo que esta traiga completo la reemplaza
    estado["dengue"]["sala"]["series"]["PIURA"]["anios"]["2026"] = [p for p in estado["dengue"]["sala"]["series"]["PIURA"]["anios"]["2026"] if p[0] < 50]
    memoria = ext_serie.anota(estado, [], desde_iso(AHORA))
    assert [memoria["cortes"]["dengue-se"][d] for d in ("2026-12-06", "2026-12-13")] == ["2026-12-19", "2026-12-01"]


def test_la_semanal_sola_no_empieza_una_historia():
    """Con la historia solo en dengue, su cifra queda corrida frente a las otras enfermedades."""
    estado = {}
    ids, _, _ = lee(dengue, {"cdc-diaria-dengue": FuenteCaida("no respondió")}, estado=estado)
    ext_serie.agrega(estado, list(ids.values()), desde_iso(AHORA))
    assert estado["dengue"] and "serie" not in ids["dengue-se:PE"]


def test_el_anio_pasado_sale_de_la_sala_o_de_la_referencia(filas):
    """Diarreas trae los dos años; el dengue de 2025 sale del Observatorio del CDC: 325 casos en la SE 51."""
    eda = json.loads(RESPUESTAS["sala-eda"])["series"]["PERÚ"]
    assert _en(filas["diarreas-se:PE"]["serie"], "2026-12-06", "haceUnAno") == eda["2025-50"], "del 7 al 13 de diciembre, no del 30 de noviembre al 6"
    assert ext_serie.referencia()["dengue-se:PE"]["2025-12-14"] == 325
    assert _en(filas["dengue-se:PE"]["serie"], "2026-12-13", "haceUnAno") == 325
    assert "haceUnAno" not in filas["leptospirosis-se:PE"]["serie"], "de 2025 no hay fuente: no se inventa"


@pytest.mark.parametrize("semana, antes", [
    ("2026-10-11", "2025-10-12"),  # antes del 4 de enero, 2025 le lleva una semana de más: el mismo número queda a 371 días
    ("2026-12-27", "2025-12-28"),  # la 52 contra la 53, que en 2024 no existe
    ("2027-01-03", "2026-01-04"),  # pasado el cambio de año, el mismo número y los 364 días coinciden
    ("2027-01-31", "2026-02-01")])
def test_el_anio_pasado_es_la_semana_de_364_dias_antes(monkeypatch, semana, antes):
    domingo, de_antes = date.fromisoformat(semana), date.fromisoformat(antes)
    monkeypatch.setattr(ext_serie, "referencia", dict)
    vistas = {semana: 900, **{(de_antes + timedelta(weeks=n)).isoformat(): 100 + n for n in (-1, 0, 1)}}
    serie = ext_serie.semanal("diarreas-se:PE", vistas, domingo + timedelta(days=8))
    assert (serie["valores"][-1], serie["haceUnAno"][-1]) == (900, 100)


def test_de_una_a_cuatro_personas_va_como_null_y_en_el_pais_no():
    estado = {"cdc-diaria-dengue": {"corte": "2026-12-28", "confirmadas": 0, "tablas": {
        q: {"20": [0] * 50 + [n], "24": [0] * 51} for q, n in (("casos", 4), ("hospital", 5), ("muertes", 3))}}}
    semanas = ext_serie.anota(estado, [], desde_iso(AHORA))["semanas"]
    assert [semanas[k]["2026-12-20"] for k in ("dengue-se:20", "dengue-se:PE", "dengue-se:24", "dengue-hospital-se:20", "dengue-muertes:PE")] == [None, 4, 0, 5, 3]
    assert "dengue-muertes:20" not in semanas


@pytest.mark.usefixtures("sin_copia_de_diciembre")
def test_en_enero_diciembre_sigue_en_la_serie():
    estado = {}
    vieja = {"tablas": {q: {"20": [10] * 51} for q in ("casos", "hospital", "muertes")}, "confirmadas": 0}
    estado["cdc-diaria-dengue"] = {"corte": "2026-12-28", **vieja}
    ext_serie.anota(estado, [], desde_iso(AHORA))
    estado["cdc-diaria-dengue"] = {"corte": "2027-01-18", "confirmadas": 0, "tablas": {q: {"20": [7, 8]} for q in ("casos", "hospital", "muertes")}}
    semanas = ext_serie.anota(estado, [], desde_iso("2027-01-18T20:00:00Z"))["semanas"]["dengue-se:PE"]
    assert (semanas["2026-12-20"], semanas["2027-01-03"], semanas["2027-01-10"]) == (10, 7, 8)
    serie = ext_serie.semanal("dengue-se:PE", semanas, date(2027, 1, 18))
    assert serie["valores"][-3:] == [None, 7, 8], "la SE 52, que nadie leyó, no se sabe"


def _dia(id_: str, valor, hora: str) -> dict:
    return {"id": id_, "valor": valor, "estado": "vigente", "datosHasta": hora}


def test_del_dia_vale_la_lectura_mas_cercana_al_mediodia_y_hoy_no_entra():
    estado, id_ = {}, "agua-cortes:PE"
    for valor, hora in ((9, "2026-12-29T13:00:00Z"), (30, "2026-12-29T17:10:00Z"), (4, "2026-12-30T03:00:00Z")):  # 08:00, 12:10 y 22:00 de Lima
        ext_serie.agrega(estado, [_dia(id_, valor, hora)], desde_iso(hora))
    fila = _dia(id_, 5, "2026-12-30T16:00:00Z")
    ext_serie.agrega(estado, [fila], desde_iso("2026-12-30T16:00:00Z"))
    serie = fila["serie"]
    assert serie["desde"] == "2026-11-01" and len(serie["valores"]) == 59 == len(serie["haceUnAno"]) and serie["valores"][-1] == 30
    ref = ext_serie.referencia()[id_]
    assert serie["valores"][0] == ref["2026-11-01"] and serie["haceUnAno"][0] == ref["2025-11-02"]
    assert serie["valores"][-2] is None, "el 28 nadie lo leyó"


@pytest.mark.parametrize("hoy, desde, dias", [(date(2026, 12, 1), "2026-10-06", 56), (date(2027, 3, 1), "2026-11-01", 120), (date(2028, 6, 1), "2027-06-03", 364)])
def test_la_serie_diaria_va_desde_noviembre_y_nunca_trae_menos_de_dos_meses(hoy, desde, dias):
    serie = ext_serie.diaria("agua-cortes:PE", {(hoy - timedelta(1)).isoformat(): [9, 0]}, hoy)
    assert (serie["desde"], len(serie["valores"]), serie["valores"][-1]) == (desde, dias, 9)


def test_las_camas_libres_llevan_cuantas_habia_cada_dia():
    """Sin el total del mismo día, el promedio de la ocupación usaría las camas de hoy para todos los días."""
    estado, id_ = {}, "camas-uviclin-libres:PE"
    fila = {**_dia(id_, 5, "2026-12-29T17:00:00Z"), "denominador": 20}
    ext_serie.agrega(estado, [fila], desde_iso("2026-12-29T17:00:00Z"))
    fila = {**_dia(id_, 6, "2026-12-30T17:00:00Z"), "denominador": 21}
    ext_serie.agrega(estado, [fila], desde_iso("2026-12-30T17:00:00Z"))
    serie, ref = fila["serie"], ext_serie.referencia()["camas-uviclin-libres-total:PE"]
    assert (serie["valores"][-1], serie["totales"][-1]) == (5, 20) and serie["totales"][0] == ref["2026-11-01"] and len(serie["totales"]) == len(serie["valores"])


def test_un_valor_atrasado_no_se_anota_como_de_ese_dia():
    estado = {}
    ext_serie.agrega(estado, [{**_dia("agua-cortes:PE", 9, "2026-12-29T17:00:00Z"), "estado": "atrasado"}], desde_iso("2026-12-29T17:00:00Z"))
    assert estado["series"]["dias"] == {}


def test_las_camas_de_dengue_van_en_promedios_de_semanas_terminadas(filas):
    serie, ref = filas["camas-dengue-ocupadas:PE"]["serie"], ext_serie.referencia()["camas-dengue-ocupadas:PE"]
    assert (serie["desde"], serie["dias"], len(serie["valores"])) == ("2026-11-01", 7, 8)
    ultima = [ref[f"2026-12-{d}"] for d in range(20, 27)]
    assert serie["valores"][-1] == round(sum(ultima) / 7, 1)
    assert filas["camas-disponibles:PE"]["serie"]["dias"] == 1


@pytest.mark.parametrize("leidos, sale", [(5, 2.0), (4, None)])
def test_una_semana_con_pocos_dias_no_tiene_promedio(leidos, sale):
    dias = {f"2027-02-{7 + n:02d}": [2, 0] for n in range(leidos)}
    assert ext_serie._promedio("camas-dengue-ocupadas:PE", dias, date(2027, 2, 7)) == sale


def test_sin_un_grupo_de_edad_no_hay_serie_de_neumonia():
    d = json.loads(RESPUESTAS["sala-ira"])
    d["otros"].popitem()
    semanas = ext_serie.anota({"sala-ira": {"datos": d}}, [], desde_iso(AHORA))["semanas"]
    assert "respiratorias-se:PE" in semanas and "neumonias-se:PE" not in semanas


def test_lo_leido_hace_un_anio_sigue_en_la_memoria_y_vale_mas_que_la_referencia():
    id_ = "agua-cortes:PE"
    estado = {"series": {"semanas": {}, "dias": {id_: {"2025-11-02": [77, 0], "2024-12-01": [1, 0]}}}}
    fila = _dia(id_, 5, "2026-12-30T16:00:00Z")
    ext_serie.agrega(estado, [fila], desde_iso("2026-12-30T16:00:00Z"))
    assert fila["serie"]["haceUnAno"][0] == 77 and "2024-12-01" not in estado["series"]["dias"][id_]


def test_si_la_historia_falla_el_documento_sale_igual_y_lo_dice():
    """Pasó en las pruebas: una semana mal escrita en la memoria tumbaba las 34 fuentes."""
    estado: dict = {}
    lee(ext_boletines.diarreas, estado=estado)
    estado["sala-eda"]["datos"]["series"]["PERÚ"]["2025-512"] = 1
    ctx = Contexto(desde_iso(AHORA), lambda clave, url: RESPUESTAS[clave], estado)
    doc, eventos = externo.documento(ctx, ctx.ahora, [(ext_boletines.EDA, ext_boletines.diarreas)])
    assert any(i["id"] == "diarreas-se:PE" and i["valor"] for i in doc["indicadores"])
    assert not any("serie" in i for i in doc["indicadores"])
    assert [(e["source"], e["code"]) for e in eventos if "historia" in e["message"]] == [("serie", "tablero-lector-roto")]


def test_un_departamento_con_menos_de_5_en_la_ultima_semana_conserva_las_anteriores(filas):
    """Tumbes, 28 de diciembre: su última semana de leptospirosis no se dice, y antes tuvo 23 casos en dos semanas completas."""
    tumbes, pais = filas["leptospirosis-se:24"], filas["leptospirosis-se:PE"]
    assert (tumbes["valor"], tumbes["datosHasta"]) == (None, None)
    assert {k: tumbes["serie"][k] for k in ("desde", "incompletos")} == {k: pais["serie"][k] for k in ("desde", "incompletos")}
    assert len(tumbes["serie"]["valores"]) == len(pais["serie"]["valores"])
    assert _en(tumbes["serie"], "2026-11-29") + _en(tumbes["serie"], "2026-12-06") == 23
    assert not {1, 2, 3, 4} & set(tumbes["serie"]["valores"])


def test_si_tampoco_hay_fecha_del_pais_no_hay_serie():
    estado = {"series": {"semanas": {"dengue-se:24": {"2026-12-06": 9}}, "dias": {}}}
    fila = {"id": "dengue-se:24", "datosHasta": None, "estado": "sin_dato", "valor": None}
    ext_serie.agrega(estado, [fila, {**fila, "id": "dengue-se:PE"}], desde_iso(AHORA))
    assert "serie" not in fila


@pytest.mark.parametrize("id_", ["vias:PE", "camas-dengue-uci:PE"])
def test_fotos_pronostico_acumulan_una_lectura_por_dia_sin_imputar_faltantes(id_):
    estado, inicio = {}, date(2027, 1, 1)
    for n in range(56):
        dia = inicio + timedelta(n)
        hora = f"{dia}T17:00:00Z"
        fila = _dia(id_, 30, hora)
        if n == 5:
            fila["estado"] = "atrasado"
        if n == 6:
            fila["valor"] = None
        ext_serie.agrega(estado, [fila], desde_iso(hora))
    serie = fila["serie"]
    assert (serie["dias"], serie["incompletos"]) == (1, 0)
    assert _en(serie, "2027-01-06") is None and _en(serie, "2027-01-07") is None
    assert serie["valores"][-48:] == [30] * 48
    assert _en(serie, "2027-01-01") == 30
    # Nacional, no se amplía por defecto a provincias ni a series de acumulados.
    assert "totales" not in serie


def test_previos_son_las_semanas_seguidas_de_antes_y_solo_en_el_pais():
    # 2026-10-11 menos 3 semanas = 2026-09-20. La del 27 de septiembre no llegó: solo va la de después de ese hueco.
    vistas = {"2026-09-20": 30, "2026-10-04": 32, "2026-10-11": 40, "2026-10-18": 41}
    serie = ext_serie.semanal("respiratorias-se:PE", vistas, date(2026, 11, 8))
    assert serie["previos"] == [32]
    sin_la_ultima = ext_serie.semanal("respiratorias-se:PE", {k: v for k, v in vistas.items() if k != "2026-10-04"}, date(2026, 11, 8))
    assert "previos" not in sin_la_ultima, "un hueco pegado a la temporada: nada de antes sirve"
    assert (serie["desde"], serie["valores"]) == ("2026-10-11", [40, 41])
    assert "previos" not in ext_serie.semanal("diarreas-se:15", vistas, date(2026, 11, 8))


def test_previos_nunca_pasan_de_medio_anio():
    muchas = {(date(2026, 10, 18) - timedelta(weeks=n)).isoformat(): 100 + n for n in range(60)}
    serie = ext_serie.semanal("respiratorias-se:PE", muchas, date(2026, 11, 8))
    # la del 11 de octubre es n = 1; la anterior, n = 2; la más vieja de las 26, n = 27
    assert (len(serie["previos"]), serie["previos"][0], serie["previos"][-1]) == (26, 127, 102)
