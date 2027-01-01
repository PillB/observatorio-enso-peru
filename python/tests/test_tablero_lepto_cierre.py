"""Las semanas de leptospirosis del año anterior, completadas con el Observatorio del CDC (``tools.lepto_cierre``). Las hojas de Loreto y Tacna son las que
respondió el 30 de diciembre de 2026, con la edición del 16."""

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from enso.tablero import ext_boletines, ext_serie, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso
from tests.test_tablero_externo_salas import RESPUESTAS, diaria, lee
from tests.test_tablero_robot import _flujo, _paso
from tools import dengue_fuentes, lepto_cierre

HOJAS = Path(__file__).parent / "fixtures/tablero/externo-salas"
LORETO, TACNA = (json.loads((HOJAS / f"observatorio-lepto-{d}.json").read_text(encoding="utf-8")) for d in ("loreto", "tacna"))


def _pais(filas):
    return [[nombre, *f[1:]] for nombre in dengue_fuentes.DEPARTAMENTOS for f in filas]


def test_la_hoja_se_lee_hasta_la_ultima_semana_publicada():
    """La sala diaria dice lo mismo, con 2 % de diferencia, hasta la semana 46: después todavía llegaban casos."""
    casos = lepto_cierre.por_departamento(_pais(LORETO), 2026)
    d = json.loads(RESPUESTAS["cdc-diaria-leptospirosis"])["tablas"]["casos"]["datos"]
    suyos = sum(d[str(s)][d["Departamento"].index("LORETO")] for s in range(1, 47))
    assert len(casos) == 25 and len(casos["16"]) == 49 and sum(casos["16"]) == 5608
    assert abs(sum(casos["16"][:46]) - suyos) < 0.02 * suyos


def test_los_confirmados_y_probables_no_se_suman_al_total():
    """El libro del país los trae en filas aparte: 15, 774 y 789 en la semana 49."""
    aparte = [[f[0], 2026, 49, tipo, n] for f in _pais(LORETO)[::52] for tipo, n in (("CONFIRMADO", 15), ("PROBABLE", 774))]
    assert lepto_cierre.por_departamento(_pais(LORETO) + aparte, 2026) == lepto_cierre.por_departamento(_pais(LORETO), 2026)


def test_una_semana_sin_casos_es_un_cero_y_no_un_hueco():
    """Tacna tuvo casos en 10 semanas del año: las otras vienen sin tipo de caso, igual que las que aún no se publican."""
    casos = lepto_cierre.por_departamento([f for f in _pais(LORETO) if f[0] != "TACNA"] + TACNA, 2026)
    assert sum(casos["23"]) == 10 and casos["23"][42] == 1 and casos["23"][0] == 0 and len(casos["23"]) == 49


@pytest.mark.parametrize("filas", [
    _pais(LORETO)[52:], [f for f in _pais(LORETO) if f[:3] != ["TACNA", 2026, 40]], [[*f[:4], None] if f[:3] == ["TACNA", 2026, 40] else f for f in _pais(LORETO)], []],
    ids=["falta un departamento", "falta una semana", "una semana sin número", "nada"])
def test_un_hueco_no_es_un_cero(filas):
    with pytest.raises(FuenteCaida, match="incompletos"):
        lepto_cierre.por_departamento(filas, 2026)


@pytest.fixture
def baja(monkeypatch):
    """El Observatorio de mentira: 100 casos por semana y departamento, las 52 semanas."""
    monkeypatch.setattr(lepto_cierre, "libro", lambda *_: [[n, 2026, s, "TOTAL", 100] for n in dengue_fuentes.DEPARTAMENTOS for s in range(1, 53)])
    pedidos = []

    def _baja(carpeta, anio, sirve):
        fecha = date.fromisoformat(_baja.fecha)
        if not sirve(fecha):
            return None
        pedidos.append(anio)
        (carpeta / "PAIS_TOTAL.xlsx").touch()
        return fecha
    _baja.fecha, _baja.pedidos = "2027-01-20", pedidos
    return _baja


@pytest.mark.parametrize("hoy, fecha, guardado, semanas, pide", [
    (date(2026, 12, 31), "2026-12-30", None, 0, 0),            # el año no terminó
    (date(2027, 1, 5), "2026-12-30", None, 0, 0),              # esa edición no trae la última semana
    (date(2027, 1, 12), "2027-01-10", None, 0, 1),             # ya completa las del 13 y del 20 de diciembre
    (date(2027, 1, 21), "2027-01-20", "2027-01-10", 52, 1),
    (date(2027, 1, 21), "2027-01-10", "2027-01-10", 52, 0),     # la misma edición no se baja dos veces
    (date(2027, 2, 1), "2027-01-30", "2027-01-16", 52, 0),      # ya estaba completo: ni se mira la página
    (date(2027, 2, 1), "2027-01-30", "2027-01-20", 49, 1),      # salió tarde, pero sin las últimas semanas
    (date(2027, 7, 5), "2027-07-01", None, 0, 0)])
def test_solo_se_baja_una_edicion_que_haga_falta(baja, hoy, fecha, guardado, semanas, pide):
    baja.fecha = fecha
    memoria = {"lepto-observatorio": {"anio": 2026, "corte": guardado, "casos": {"16": [1] * semanas}}, "lepto-observatorio-visto": guardado} if guardado else {}
    lepto_cierre.cierra(memoria, hoy, baja)
    assert len(baja.pedidos) == pide
    assert not pide or memoria["lepto-observatorio"]["corte"] == fecha


def test_una_edicion_rota_no_borra_la_anterior_ni_se_baja_dos_veces(baja, monkeypatch):
    memoria = {}
    baja.fecha = "2027-01-10"
    lepto_cierre.cierra(memoria, date(2027, 1, 12), baja)
    monkeypatch.setattr(lepto_cierre, "libro", lambda *_: [])
    baja.fecha = "2027-01-20"
    with pytest.raises(FuenteCaida):
        lepto_cierre.cierra(memoria, date(2027, 1, 21), baja)
    assert "todavía no pasa del 2027-01-20" in lepto_cierre.cierra(memoria, date(2027, 1, 22), baja)
    assert memoria["lepto-observatorio"]["corte"] == "2027-01-10" and len(baja.pedidos) == 2


def test_si_no_responde_se_dice_y_la_memoria_del_boletin_queda(tmp_path, monkeypatch, capsys):
    memoria = tmp_path / "lento.json"
    memoria.write_text('{"boletin":1}')

    def cae(*_):
        raise FuenteCaida("no respondió\n::error::x")
    monkeypatch.setattr(lepto_cierre.cierra, "__defaults__", (cae,))
    assert lepto_cierre.main(["--memoria", str(memoria), "--ahora", "2027-01-21T12:00:00Z"]) == 1
    assert "no respondió ::error::x" in capsys.readouterr().err and json.loads(memoria.read_text()) == {"boletin": 1}


def test_al_observatorio_se_le_pide_leptospirosis_y_dengue_sigue_igual():
    assert {dengue_fuentes.controles(2026, 2026)[k] for k in ("tendencias-sel_enfermedad", "mapa-sel_enfer_mapa")} == {"dengue"}
    assert dengue_fuentes.controles(2026, 2026, "lepto")["tendencias-sel_enfermedad"] == "lepto"


# --- En la historia ------------------------------------------------------------------------------------------------------

def _enero(factor: float = 1.0) -> tuple[dict, list[dict], dict]:
    """La serie del país el 25 de enero, los eventos de esa corrida y las cifras hasta hoy: la diaria de 2026 se leyó hasta el 31 de diciembre y el Observatorio es del 20."""
    estado = {}
    lee(ext_boletines.leptospirosis, diaria("leptospirosis", "2026-12-31", 52), "2026-12-31T23:00:00Z", estado)
    ext_serie.anota(estado, [], desde_iso("2026-12-31T23:00:00Z"))
    casos = {c: [round(n * factor) for n in v[:48]] + [60] * 4 for c, v in estado["cdc-diaria-leptospirosis"]["tablas"]["casos"].items()}
    if factor:
        estado["lepto-observatorio"] = {"anio": 2026, "corte": "2027-01-20", "casos": casos}
    ids, _, _ = lee(ext_boletines.leptospirosis, diaria("leptospirosis", "2027-01-25", 4, 2027), "2027-01-25T23:00:00Z", estado)
    eventos = externo._con_historia(Contexto(desde_iso("2027-01-25T23:00:00Z"), None, estado), filas := list(ids.values()))
    return ids["leptospirosis-se:PE"]["serie"], eventos, {f["id"]: f["valor"] for f in filas if "a-hoy" in f["id"]}


def _semanas(serie: dict, *domingos: str) -> list:
    return [serie["valores"][(date.fromisoformat(d) - date.fromisoformat(serie["desde"])).days // 7] for d in domingos]


DICIEMBRE = ("2026-12-13", "2026-12-20", "2026-12-27")


def test_en_enero_leptospirosis_recupera_diciembre_y_su_total():
    serie, eventos, _ = _enero()
    assert not eventos and _semanas(serie, *DICIEMBRE) == [1500, 1500, 1500] and None not in serie["valores"]
    primera = date.fromisoformat(serie["desde"]) + timedelta(weeks=len(serie["valores"]) - serie["incompletos"])
    assert primera == date(2027, 1, 10), "solo pueden subir las de enero"


def test_el_total_hasta_hoy_vuelve_pero_no_cuantos_estan_confirmados():
    """El Observatorio da casos y no cuáles tienen laboratorio: con los de otra lectura, los confirmados saldrían cortos."""
    serie, _, hoy = _enero()
    assert date.fromisoformat(serie["desde"]) + timedelta(weeks=3) == date(2026, 11, 1)
    assert hoy == {"leptospirosis-a-hoy:PE": sum(serie["valores"][3:]) + 1461}, "1461, los de la semana en curso"
    assert _enero(0)[2] == {}, "sin diciembre no hay total"


def test_sin_el_observatorio_esa_semana_no_se_sabe():
    assert _semanas(_enero(0)[0], "2026-12-13") == [None] and not _enero(0)[1]


def test_un_observatorio_que_no_cuadra_con_lo_leido_no_se_usa_y_se_avisa():
    """Con su código: así abre una incidencia. Si solo se escribiera en el registro, diciembre faltaría sin que nadie lo viera."""
    serie, eventos, _ = _enero(0.5)
    assert _semanas(serie, "2026-12-13") == [None]
    assert [(e["code"], e["severity"]) for e in eventos] == [("tablero-historia-no-cuadra", "warning")] and "del 2027-01-20" in eventos[0]["message"]


def test_el_flujo_guarda_aunque_uno_de_los_dos_falle():
    trabajo = _flujo("tablero-lento.yml")["jobs"]["boletines"]
    pasos = trabajo["steps"]
    cierra, guarda = pasos[_paso(pasos, "tools.lepto_cierre")], pasos[_paso(pasos, "cache/save")]
    assert "!cancelled()" in cierra["if"] and "!cancelled()" in guarda["if"] and "refs/heads/main" in guarda["if"]
    assert cierra["shell"] == "bash" and pasos.index(cierra) < pasos.index(guarda)
    assert cierra["timeout-minutes"] + 40 <= trabajo["timeout-minutes"], "los 40 del boletín"
