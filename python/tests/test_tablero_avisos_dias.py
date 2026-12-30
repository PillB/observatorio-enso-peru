"""Los avisos de lluvia que empezaron cada día y los días en rojo, desde el 1 de noviembre (``ext_avisos_dias``)."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from enso.tablero import ext_acumulado, ext_avisos_dias as dias, ext_senamhi as s
from enso.tablero.ext_base import FuenteCaida, desde_iso
from tests.test_tablero_externo import contexto
from tests.test_tablero_externo_senamhi import AHORA, HOY, Servidor, _mapa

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
    assert bool(ctx.estado[dias.MEMORIA]["2026-460"]) is es_lluvia


def _con(servidor, ahora: str, estado: dict):
    ctx = contexto(ahora, estado=estado)
    ctx.pedir = servidor
    return ctx


def _falla_en(num: int, avisos: dict):
    """El servidor de siempre, que se cae al pedirle ese número."""
    servidor = Servidor(avisos)

    def pedir(clave: str, url: str) -> bytes:
        if f"-{num}-" in clave:
            raise FuenteCaida("se cayó")
        return servidor(clave, url)
    return pedir


def test_un_aviso_leido_antes_de_una_falla_no_se_pierde_de_la_cuenta():
    """Se guardaba como terminado y su resumen no: a la siguiente corrida nadie lo volvía a pedir, y contaba cero."""
    avisos = {(2026, n): HOY for n in range(545, 556)}
    estado = {"avisos": {"2026": {"ultimo": 555, "fin": {}}}}
    with pytest.raises(FuenteCaida):
        s.avisos(_con(_falla_en(551, avisos), "2026-12-26T15:00:00Z", estado))
    s.avisos(_con(Servidor(avisos), "2026-12-26T15:00:00Z", estado))
    antes, ahora = (_dia(_cuentas(e, "2026-12-26T15:00:00Z")["nuevos"], HOY) for e in ({}, estado))
    assert ahora - antes == 11


def test_uno_ya_terminado_que_nadie_anoto_se_vuelve_a_pedir():
    """Lo que dejó en la memoria la versión anterior, que no llevaba esta cuenta."""
    estado = {"avisos": {"2026": {"ultimo": 555, "fin": {"547": "2026-12-25T04:59:59Z"}}}}
    s.avisos(_con(Servidor({(2026, n): HOY for n in range(545, 556)}), "2026-12-26T15:00:00Z", estado))
    assert estado[dias.MEMORIA]["2026-547"]["desde"] == HOY


def test_sin_memoria_en_enero_no_hay_cuenta_hasta_leer_los_que_faltan():
    """Con la memoria perdida solo se leen los 15 últimos del año: los demás no son días sin avisos."""
    avisos = {**{(2026, n): "2026-12-30" for n in range(1, 571) if n != 560}, **{(2027, n): "2027-01-19" for n in range(1, 31)}}
    estado: dict = {}
    corridas = [s.avisos(_con(Servidor(avisos), "2027-01-20T15:00:00Z", estado)) for _ in range(4)]
    dichos = [[c for c, _ in r.avisos] for r in corridas]
    assert dichos == [["tablero-avisos-sin-contar"]] * 2 + [[]] * 2
    van = _cuentas(estado, "2027-01-21T15:00:00Z")["nuevos"]
    assert (_dia(van, "2026-12-30"), _dia(van, "2027-01-19")) == (28, 30), "del 542 al 570 sin el 560, que no existe"


def test_mientras_falta_uno_la_cuenta_no_sale_y_los_avisos_de_hoy_si():
    avisos = {(2026, n): "2026-12-23" for n in range(545, 581)}
    estado = {"avisos": {"2026": {"ultimo": 580, "fin": {}}}}
    lectura = s.avisos(_con(_falla_en(550, avisos), AHORA, estado))
    assert [c for c, _ in lectura.avisos] == ["tablero-avisos-sin-contar"] and "acumulado" not in estado
    assert next(i["valor"] for i in lectura.indicadores if i["id"] == dias.FILA) == 0


def test_lo_que_el_archivo_no_trae_despues_de_su_ultimo_numero_queda_pendiente():
    """El límite estaba escrito aparte, en 544, y el archivo termina en el 541: el 542 y el 543, de lluvia, habrían contado cero."""
    ultimo = max(int(k[5:]) for k in dias.referencia())
    assert dias.pendientes({}, 2026, ultimo + 3) == [ultimo + 1, ultimo + 2, ultimo + 3]
    assert dias.pendientes({}, 2026, ultimo) == []
