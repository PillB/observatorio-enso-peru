"""Los avisos de lluvia que empezaron cada día y los días en rojo, desde el 1 de noviembre (``ext_avisos_dias``)."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from enso.tablero import ext_acumulado, ext_avisos_dias as dias, ext_senamhi as s
from enso.tablero.ext_base import desde_iso
from tests.test_tablero_externo import contexto
from tests.test_tablero_externo_senamhi import AHORA, HOY, _mapa

ESQUEMA = Path(__file__).resolve().parents[2] / "docs" / "tablero" / "contrato" / "externo.schema.json"
LUNES = desde_iso("2026-12-07T05:00:00Z")


def _m(k: int, rangos: list[int], cerrado: str | None = None, desde: int = 0, horas: int = 24) -> dict:
    a = LUNES + timedelta(days=k, hours=desde)
    return {"from": a, "until": a + timedelta(hours=horas, seconds=-1), "ranks": rangos, "closed": cerrado, "fen": "1"}


@pytest.fixture
def solo_lo_leido(monkeypatch):
    monkeypatch.setattr(dias, "referencia", dict)


def _cuentas(estado: dict, ahora: str) -> dict[str, dict]:
    dias.suma(estado, desde_iso(ahora))
    return {k.partition("/")[2]: v for k, v in estado["acumulado"].items()}


def _dia(serie: dict, dia: str) -> int:
    return serie["valores"][(date.fromisoformat(dia) - date.fromisoformat(serie["desde"])).days]


@pytest.mark.parametrize("mapas, rojos", [
    ([_m(0, [1]), _m(1, [1, 3]), _m(2, [2, 3])], ["2026-12-08", "2026-12-09"]),
    ([_m(0, [2]), _m(1, [2])], []),
    ([_m(0, [3], "cancelled"), _m(1, [3])], ["2026-12-08"]),
    ([_m(0, [3], desde=10, horas=14)], ["2026-12-07"])],
    ids=["dos-de-tres", "naranja-no-es-rojo", "un-dia-cancelado", "desde-las-10"])
def test_un_aviso_cuenta_el_dia_en_que_empieza_y_cada_dia_que_estuvo_en_rojo(mapas, rojos):
    assert dias.resumen(mapas) == {"desde": "2026-12-07", "rojos": rojos}


@pytest.mark.parametrize("cierre", ["cancelled", "replaced"])
def test_un_aviso_cerrado_entero_no_cuenta_aunque_ya_se_hubiera_anotado(solo_lo_leido, cierre):
    estado: dict = {}
    dias.anota(estado, 2026, 515, [_m(0, [3])])
    assert sum(_cuentas(estado, "2026-12-10T15:00:00Z")["nuevos"]["valores"]) == 1
    dias.anota(estado, 2026, 515, [_m(0, [3], cierre)])
    assert [sum(c["valores"]) for c in _cuentas(estado, "2026-12-10T15:00:00Z").values()] == [0, 0]


def test_dos_avisos_en_rojo_el_mismo_dia_son_un_dia_y_la_cuenta_termina_ayer(solo_lo_leido):
    estado: dict = {}
    for num in (505, 506):
        dias.anota(estado, 2026, num, [_m(0, [3]), _m(1, [3])])
    van = _cuentas(estado, "2026-12-08T15:00:00Z")
    assert (_dia(van["nuevos"], "2026-12-07"), _dia(van["rojos"], "2026-12-07")) == (2, 1)
    assert van["nuevos"]["desde"] == "2026-11-01" and len(van["rojos"]["valores"]) == 37, "hasta el 7: hoy, 8, está a medias"


def test_desde_noviembre_hubo_41_avisos_y_44_dias_en_rojo():
    """Contados aparte, hora por hora, con las zonas de cada mapa y la regla de los avisos cerrados del Tablero."""
    van = _cuentas({}, "2026-12-29T15:00:00Z")
    assert [(sum(van[c]["valores"]), sum(van[c]["valores"][-28:]), sum(van[c]["valores"][-7:])) for c in ("nuevos", "rojos")] == [(41, 22, 6), (44, 25, 5)]
    assert not {"2026-455", "2026-460", "2026-515"} & set(dias.referencia()), "cancelado, friaje y reemplazado"


def test_si_la_lectura_falla_la_cuenta_queda_y_dice_cuantos_dias_le_faltan(solo_lo_leido):
    estado: dict = {}
    dias.anota(estado, 2026, 505, [_m(0, [3])])
    _cuentas(estado, "2026-12-08T15:00:00Z")
    fila = {"id": dias.FILA}
    ext_acumulado.agrega(estado, [fila], date(2026, 12, 11))
    assert fila["acumula"]["nuevos"]["atraso"] == 3


def test_la_fila_del_pais_dice_cuantos_rigen_sin_color_y_cabe_en_el_contrato():
    jsonschema = pytest.importorskip("jsonschema")
    ctx = contexto(AHORA)
    lectura = s.avisos(ctx)
    fila = next(i for i in lectura.indicadores if i["id"] == dias.FILA)
    rigen = lectura.detalle.partition(". ")[0].count("N°")
    assert (fila["valor"], fila["nivel"], fila["dimension"], fila["ambito"]["codigo"]) == (rigen, None, "lluvia", "PE") and rigen
    ext_acumulado.agrega(ctx.estado, [fila], date(2026, 12, 24))
    assert set(fila["acumula"]) == {"nuevos", "rojos"} and "atraso" not in fila["acumula"]["rojos"]
    esquema = json.loads(ESQUEMA.read_text(encoding="utf-8"))
    suyo = esquema["properties"]["indicadores"]["items"]
    jsonschema.Draft202012Validator({**suyo, "$defs": esquema["$defs"]}).validate(fila)


@pytest.mark.parametrize("fen, es_lluvia", [("1", True), ("7", False), ("99", True)])
def test_un_friaje_no_es_un_aviso_de_lluvia(fen, es_lluvia):
    """El 460, del 9 de noviembre en Madre de Dios, era un friaje y habría pintado el mapa de la lluvia. Lo que no se conoce sigue contando."""
    ctx = contexto(AHORA, estado={"avisos": {"2026": {"ultimo": 460, "fin": {}}}})
    vacio = b'{"type":"FeatureCollection","features":[]}'
    ctx.pedir = lambda clave, _url: _mapa(460, 1, HOY, fen=fen) if clave.startswith("avisos/2026-460-1") else vacio
    lluvia, otros, _ = s._separa(ctx)
    assert (len(lluvia), len(otros)) == ((1, 0) if es_lluvia else (0, 1))
    assert ("2026-460" in ctx.estado.get(dias.MEMORIA, {})) is es_lluvia
