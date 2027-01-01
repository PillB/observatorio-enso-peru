"""El cambio de año de la sala diaria del CDC: desde el 4 de enero solo trae 2027 (``ext_fin_de_anio``)."""

from __future__ import annotations

import json
from datetime import date

import pytest

from enso.tablero import ext_boletines, ext_diaria, ext_fin_de_anio, ext_salud, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, departamentos, desde_iso
from tests.test_tablero_externo_salas import diaria, lee
from tools import semanas_anio

LECTORES = {"dengue": ext_salud.dengue, "leptospirosis": ext_boletines.leptospirosis}
VACIA = {"Departamento": [], "Total": []}


def _corre(estado: dict, enfermedad: str, corte: str, semanas: int, cambia=lambda sala: None, anio: int = 2027) -> tuple[dict, list[str]]:
    """Una corrida entera de esa enfermedad: lo que sale en pantalla y lo que se avisa. Como en ``externo``: si el lector falla, la historia sigue."""
    cambios = {**diaria(enfermedad, corte, semanas, anio), "dengue-pagina.html": FuenteCaida("no respondió")}
    cambia(cambios[f"cdc-diaria-{enfermedad}"])
    ahora = f"{corte}T23:00:00Z"
    try:
        ids, lectura, _ = lee(LECTORES[enfermedad], cambios, ahora, estado)
        filas, avisos = list(ids.values()), [dicho for _, dicho in lectura.avisos]
    except FuenteCaida as exc:
        filas, avisos = [], [str(exc)]
    assert not [e for e in externo._con_historia(Contexto(desde_iso(ahora), None, estado), filas) if e["code"] == "tablero-lector-roto"]
    return {f["id"]: f for f in filas}, avisos


def _con_memoria(enfermedad: str) -> dict:
    estado: dict = {}
    _corre(estado, enfermedad, "2026-12-31", 52, anio=2026)
    return estado


def _sin(que: str):
    def cambia(sala):
        sala["tablas"][que]["datos"] = VACIA
    return cambia


def _solo_ocho(que: str):
    def cambia(sala):
        datos = sala["tablas"][que]["datos"]
        sala["tablas"][que]["datos"] = {k: v[:8] for k, v in datos.items()}
    return cambia


def _familia(ids: dict, familia: str) -> set[tuple]:
    """Lo que dicen todas sus filas."""
    return {(f["valor"], f["estado"]) for i, f in ids.items() if i.startswith(familia)}


def _avisa(avisos: list[str], *partes: str) -> bool:
    return any(all(p in a for p in partes) for a in avisos)


def _valor(fila: dict, domingo: str):
    serie = fila["serie"]
    return serie["valores"][(date.fromisoformat(domingo) - date.fromisoformat(serie["desde"])).days // 7]


# --- El 4 de enero, con solo filas de 2027 --------------------------------------------------------------------------------

@pytest.mark.parametrize("enfermedad", LECTORES)
def test_el_4_de_enero_sin_memoria_el_total_desde_noviembre_sigue(enfermedad):
    """La memoria de la corrida es una caché. Sin la copia, noviembre y diciembre no se podían volver a leer."""
    ids, _ = _corre({}, enfermedad, "2027-01-04", 1)
    semanas = ext_fin_de_anio.copia()[enfermedad]["semanas"][f"{enfermedad}-se:PE"]
    enero = diaria(enfermedad, "2027-01-04", 1, 2027)[f"cdc-diaria-{enfermedad}"]["tablas"]["casos"]["datos"]
    assert ids[f"{enfermedad}-a-hoy:PE"]["valor"] == sum(n for d, n in semanas.items() if d >= "2026-11-01") + sum(enero["Total"])


@pytest.mark.parametrize("enfermedad", LECTORES)
def test_el_4_de_enero_con_memoria_vale_la_ultima_de_2026_con_su_fecha(enfermedad):
    ids, _ = _corre(_con_memoria(enfermedad), enfermedad, "2027-01-04", 1)
    for id_ in (f"{enfermedad}-se:PE", f"{enfermedad}-hospital-se:PE"):
        assert ids[id_]["valor"] > 0 and ids[id_]["datosHasta"] == "2026-12-31T13:00:00Z" and "SE 50, del 13/12 al 19/12" in ids[id_]["nombre"]


@pytest.mark.parametrize("enfermedad", LECTORES)
def test_sin_memoria_las_semanas_de_diciembre_vuelven_a_la_serie_de_enero(enfermedad):
    ids, _ = _corre({}, enfermedad, "2027-01-18", 3)
    copia = ext_fin_de_anio.copia()[enfermedad]["semanas"]
    for id_ in (f"{enfermedad}-se:PE", f"{enfermedad}-se:16", f"{enfermedad}-hospital-se:PE"):
        assert _valor(ids[id_], "2026-12-06") == copia[id_]["2026-12-06"] > 0
        assert _valor(ids[id_], "2026-12-13") is None and "2026-12-13" in ids[id_]["serie"]["perdidas"], "se leyó sin cumplir 14 días: no pasa por completa"


def test_sin_memoria_tambien_vuelven_los_confirmados_y_sin_la_copia_no_hay_ni_total(monkeypatch):
    def separa(sala):
        sala["tipos"] = {"Conf.": [100], "Prob.": [sum(sala["tablas"]["casos"]["datos"]["Total"]) - 100]}
    ids, _ = _corre({}, "dengue", "2027-01-04", 1, separa)
    assert ids["dengue-a-hoy-confirmados:PE"]["valor"] == 100 + sum(n for n, _ in ext_fin_de_anio.copia()["dengue"]["confirmados"].values())
    monkeypatch.setattr(ext_fin_de_anio, "copia", dict)
    assert not [i for i in _corre({}, "dengue", "2027-01-04", 1)[0] if "a-hoy" in i], "no se sabe: ni cero ni un total cortado"


def test_una_lectura_mas_nueva_que_la_copia_manda_y_en_2026_la_copia_no_entra():
    propia = {"semanas": {"dengue-se:PE": {"2026-12-13": 7, "2026-12-20": 8}}, "dias": {}, "cortes": {"dengue-se": {"2026-12-13": "2027-01-02", "2026-12-20": "2026-12-22"}}}
    ext_fin_de_anio.siembra(propia, "dengue", 2026)
    assert propia["semanas"] == {"dengue-se:PE": {"2026-12-13": 7, "2026-12-20": 8}}
    ext_fin_de_anio.siembra(propia, "dengue", 2027)
    pais, copia = propia["semanas"]["dengue-se:PE"], ext_fin_de_anio.copia()["dengue"]
    assert pais["2026-12-13"] == 7 and pais["2026-12-20"] == copia["semanas"]["dengue-se:PE"]["2026-12-20"]
    assert propia["cortes"]["dengue-se"]["2026-12-20"] == copia["corte"]


# --- Una tabla vacía o corta no es cero -----------------------------------------------------------------------------------

@pytest.mark.parametrize("memoria", [True, False])
@pytest.mark.parametrize("enfermedad", LECTORES)
def test_si_en_enero_la_tabla_de_hospitalizados_viene_vacia_no_se_sabe_y_los_casos_siguen(enfermedad, memoria):
    """Antes salía «0 hospitalizados», vigente. La segunda vuelta mira que la marca no se pierda al releer."""
    estado = _con_memoria(enfermedad) if memoria else {}
    for corte, semanas in (("2027-01-18", 3), ("2027-01-19", 3)):
        ids, avisos = _corre(estado, enfermedad, corte, semanas, _sin("hospital"))
        assert _familia(ids, f"{enfermedad}-hospital") == {(None, "sin_dato")}
        assert ids[f"{enfermedad}-se:PE"]["valor"] > 0 and ids[f"{enfermedad}-se:PE"]["estado"] == "vigente"
        assert _avisa(avisos, "hospitalizados", "ningún departamento")
    assert "2027-01-03" not in estado["series"]["semanas"].get(f"{enfermedad}-hospital-se:PE", {}), "tampoco queda un cero en la historia"


def test_si_al_dia_siguiente_la_pagina_no_responde_sigue_sin_saberse():
    def no_responde(sala):
        sala.clear()
    estado = _con_memoria("dengue")
    _corre(estado, "dengue", "2027-01-18", 3, _sin("hospital"))
    ids, _ = _corre(estado, "dengue", "2027-01-19", 3, no_responde)
    assert ids["dengue-se:PE"]["valor"] > 0 and ids["dengue-hospital-se:PE"]["valor"] is None


def test_se_compara_con_las_cuatro_ultimas_semanas_completas_y_no_con_las_que_todavia_subian():
    """Con corte del 30 de diciembre, la última completa es la SE 50."""
    pais = ext_fin_de_anio.copia()["dengue"]["semanas"]["dengue-se:PE"]
    cuatro = sum(pais[d] for d in ("2026-11-22", "2026-11-29", "2026-12-06", "2026-12-13"))
    assert ext_fin_de_anio.ultimas("dengue", 2027, "casos")["PE"] == cuatro and ext_fin_de_anio.ultimas("dengue", 2028, "casos") == {}


def test_cuando_los_hospitalizados_vuelven_salen_y_el_aviso_se_va():
    estado = _con_memoria("dengue")
    _corre(estado, "dengue", "2027-01-18", 3, _sin("hospital"))
    ids, avisos = _corre(estado, "dengue", "2027-01-19", 3)
    assert ids["dengue-hospital-se:PE"]["valor"] > 0 and not _avisa(avisos, "hospitalizados")


def test_sin_la_tabla_de_muertes_no_se_dice_que_no_hubo():
    def cambia(sala):
        _sin("muertes")(sala)
        sala["detalle"] = dict.fromkeys(sala["detalle"], [0])
    ids, avisos = _corre(_con_memoria("dengue"), "dengue", "2027-01-18", 3, cambia)
    assert _familia(ids, "dengue-muertes") == {(None, "sin_dato")} and _avisa(avisos, "tabla de muertes")


@pytest.mark.parametrize("enfermedad", LECTORES)
def test_una_lista_corta_de_departamentos_en_enero_no_baja_el_total_del_pais(enfermedad):
    ids, avisos = _corre(_con_memoria(enfermedad), enfermedad, "2027-01-18", 3, _solo_ocho("casos"))
    assert _avisa(avisos, "ya no trae a", "Amazonas")
    assert ids[f"{enfermedad}-se:PE"]["datosHasta"] == "2026-12-31T13:00:00Z"


@pytest.mark.parametrize("enfermedad", LECTORES)
def test_sin_otra_lectura_la_lista_corta_tampoco_se_usa(enfermedad):
    """Sin memoria se compara con la copia. Antes el país salía con lo de ocho departamentos."""
    ids, _ = _corre({}, enfermedad, "2027-01-18", 3, _solo_ocho("casos"))
    assert not _familia(ids, f"{enfermedad}-se")


def test_antes_de_cerrar_la_semana_1_un_departamento_puede_no_tener_ninguno():
    """El 30 de diciembre la SE 51 llevaba cuatro días cerrada y el Callao todavía no tenía ninguno de leptospirosis, con más de 20 en las cuatro anteriores."""
    estado = _con_memoria("leptospirosis")
    _corre(estado, "leptospirosis", "2027-01-12", 2, _solo_ocho("casos"))
    assert estado["cdc-diaria-leptospirosis"]["corte"] == "2027-01-12"


def test_en_el_mismo_anio_un_departamento_que_deja_la_tabla_de_hospitalizados_tampoco_pasa_a_cero():
    """El mismo error que ya se cuidaba en los casos, sin cambio de año."""
    estado = _con_memoria("dengue")
    for _ in range(2):  # y la segunda vez se compara con una lectura en la que ya faltaban
        ids, avisos = _corre(estado, "dengue", "2026-12-31", 52, _solo_ocho("hospital"), anio=2026)
        assert ids["dengue-hospital-se:PE"]["valor"] is None and _avisa(avisos, "tabla de hospitalizados", "Ica")


# --- La semana 53 ----------------------------------------------------------------------------------------------------------

def _diaria(corte: str, anio: int, **casos: list[int]) -> dict:
    return {"corte": corte, "anio": anio, "confirmadas": 0, "tablas": {"casos": casos}}


def test_2025_tuvo_semana_53_y_cuenta_entre_las_cuatro_ultimas():
    """La SE 53 de 2025 fue del 28 de diciembre al 3 de enero. Quien tuvo sus 20 casos en ella no puede faltar en 2026."""
    guardada = _diaria("2026-01-20", 2025, **{"20": [0] * 52 + [20], "15": [0] * 48 + [20] + [0] * 4})
    nueva = ext_diaria.Diaria(date(2026, 1, 21), 2026, {"casos": {"20": [0, 0], "15": [0, 0], "17": [3, 1]}}, 0)
    assert ext_diaria._faltan(nueva, guardada, "dengue", "casos") == ["20"]


def test_una_semana_53_en_2026_que_solo_tuvo_52_no_cuenta_ni_pisa_la_1_de_2027():
    """Un caso con la fecha mal escrita. Su domingo sería el 3 de enero, el de la SE 1 de 2027."""
    guardada = _diaria("2027-01-20", 2026, **{"20": [0] * 52 + [20], "15": [0] * 48 + [20, 0, 0, 0, 0]})
    nueva = ext_diaria.Diaria(date(2027, 1, 21), 2027, {"casos": {"20": [0, 0], "15": [0, 0], "17": [3, 1]}}, 0)
    assert ext_diaria._faltan(nueva, guardada, "dengue", "casos") == ["15"]
    sala = diaria("dengue", "2027-01-05", 52)["cdc-diaria-dengue"]
    for tabla in sala["tablas"].values():
        datos = tabla["datos"]
        datos["53"] = [1] * len(datos["Total"])
        datos["Total"] = [n + 1 for n in datos["Total"]]
    muertes = sum(sala["tablas"]["muertes"]["datos"]["Total"])
    sala["detalle"][ext_diaria.FALLECIDOS] = [muertes]
    copia = semanas_anio.de("dengue", json.dumps(sala).encode())
    assert {max(v) for v in copia["semanas"].values()} == {"2026-12-27"}


# --- La copia --------------------------------------------------------------------------------------------------------------

COPIADAS = [(enfermedad, familia) for enfermedad in ext_diaria.ENFERMEDADES for familia in ("se", "hospital-se")]


def _filas(enfermedad: str, familia: str) -> dict[str, dict]:
    prefijo = f"{enfermedad}-{familia}:"
    return {i.removeprefix(prefijo): v for i, v in ext_fin_de_anio.copia()[enfermedad]["semanas"].items() if i.startswith(prefijo)}


def test_la_copia_solo_tiene_pais_y_departamentos_de_la_41_a_la_52():
    esperadas = {f"{e}-{f}:{c}" for e, f in COPIADAS for c in ("PE", *departamentos())} | {f"{e}-muertes:PE" for e in ext_diaria.ENFERMEDADES}
    semanas = {i: v for suya in ext_fin_de_anio.copia().values() for i, v in suya["semanas"].items()}
    assert set(semanas) == esperadas
    assert {(len(v), min(v), max(v)) for v in semanas.values()} == {(12, "2026-10-11", "2026-12-27")}


@pytest.mark.parametrize("enfermedad, familia", COPIADAS)
def test_en_la_copia_no_hay_un_departamento_con_menos_de_5_ni_sale_restando(enfermedad, familia):
    filas = _filas(enfermedad, familia)
    del filas["PE"]
    valores = {n for v in filas.values() for n in v.values()}
    assert None in valores and not valores & {1, 2, 3, 4}
    ocultos = [sum(n is None for n in semana) for semana in zip(*(v.values() for v in filas.values()))]
    assert 1 not in ocultos


@pytest.mark.parametrize("enfermedad", ext_diaria.ENFERMEDADES)
def test_los_confirmados_de_la_copia_son_de_los_mismos_casos(enfermedad):
    pares, pais = ext_fin_de_anio.copia()[enfermedad]["confirmados"], _filas(enfermedad, "se")["PE"]
    assert pares and {d: casos for d, (_, casos) in pares.items()} == {d: pais[d] for d in pares}
    assert not {n for firmes, casos in pares.values() for n in (firmes, casos - firmes)} & {1, 2, 3, 4}


def test_la_herramienta_escribe_lo_que_dijo_la_sala_y_nada_mas(tmp_path, capsys):
    for e in ext_diaria.ENFERMEDADES:
        sala = diaria(e, "2026-12-31", 52)[f"cdc-diaria-{e}"]
        casos = [sum(sala["tablas"]["casos"]["datos"].get(str(s), [])) for s in range(1, 53)]
        probables = [min(n, 2 if s == 52 else 10) for s, n in enumerate(casos, 1)]
        sala["tipos"] = {"Conf.": [n - p for n, p in zip(casos, probables)], "Prob.": probables}
        (tmp_path / f"{e}.json").write_text(json.dumps(sala), encoding="utf-8")
    assert semanas_anio.main([str(tmp_path), "--salida", str(tmp_path / "copia.json")]) == 0
    copia = json.loads((tmp_path / "copia.json").read_text(encoding="utf-8"))
    datos = diaria("dengue", "2026-12-31", 52)["cdc-diaria-dengue"]["tablas"]["hospital"]["datos"]
    assert copia["dengue"]["semanas"]["dengue-hospital-se:PE"]["2026-12-06"] == sum(datos["49"])
    assert max(copia["dengue"]["confirmados"]) == "2026-12-20", "la 52 tenía 2 probables"
    assert "dengue: corte 2026-12-31" in capsys.readouterr().out
