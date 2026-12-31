"""Las listas de los mapas viales de Provías Nacional y del MTC: lo que no se puede leer es «no se sabe», nunca cero cortes."""

from __future__ import annotations

import json

import pytest

from enso import reach, registry
from enso import vias_puntos as V
from tools import probe_sources

# Con la forma de las dos respuestas del 30 de diciembre de 2026; los lugares y los números son inventados.
CODIGOS_PROVIAS = ("03", "02", "04", "01")
CODIGOS_MTC = ("COD-001", "COD-006", "COD-005")


def provias(n: int = 40, **cambio) -> dict:
    filas = [{"IdEmergenciaVial": 100 + i, "Longitud": -75.5 + i / 100, "Latitud": -9.25, "ProgresivaInicial": "104+615",
              "ProgresivaFinal": "104+640", "CondicionTransitoCodigo": CODIGOS_PROVIAS[i % 4], "CantDias": i, "EsPuente": "0",
              "Tadm": 2, "TPeli": 4} for i in range(n)]
    return {"success": True, "message": None, "locationhref": None, "data": filas, "validateData": None, "url": None} | cambio


def mtc(n: int = 40, **cambio) -> dict:
    filas = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [-74.5 + i / 100, -11.25]},
              "properties": {"intIdEventoGeneral": 900 + i, "actual": "NO", "estado": 3, "strCodEstado": CODIGOS_MTC[i % 3], "intIdGeneral": 0}}
             for i in range(n)]
    return {"type": "FeatureCollection", "features": filas} | cambio


LISTAS = pytest.mark.parametrize("arma, lee, clave", [(provias, V.lee_provias, "data"), (mtc, V.lee_mtc, "features")], ids=["provias", "mtc"])


def _bytes(d: object) -> bytes:
    return json.dumps(d).encode()


def test_cada_punto_sale_con_su_estado_y_su_lugar():
    puntos = V.lee_provias(_bytes(provias())).puntos
    assert puntos[0] == (100, "interrumpido", -9.25, -75.5, "104+615", 0)
    assert [p.estado for p in puntos[:4]] == ["interrumpido", "restringido", "por confirmar", "normal"]
    puntos = V.lee_mtc(_bytes(mtc())).puntos
    assert puntos[1] == (901, "restringido", -11.25, -74.49, None, None)
    assert [p.estado for p in puntos[:3]] == ["interrumpido", "restringido", "normal"]


@LISTAS
def test_una_lista_vacia_o_corta_no_dice_que_no_hay_cortes(arma, lee, clave):
    for n in (0, 1, V.MINIMO - 1):
        with pytest.raises(V.NoSeSabe, match=f"trae {n} puntos"):
            lee(_bytes(arma(n)))
    assert len(lee(_bytes(arma(V.MINIMO))).puntos) == V.MINIMO


@LISTAS
@pytest.mark.parametrize("cuerpo", [b"", b"<html>Mantenimiento</html>", b"[]", b"null", b'{"success":false}', b"[" * 100_000])
def test_lo_que_no_es_la_lista_no_se_lee_como_cero(arma, lee, clave, cuerpo):
    with pytest.raises(V.NoSeSabe):
        lee(cuerpo)


@LISTAS
def test_si_cambia_de_forma_se_dice_y_no_se_cuenta_lo_que_quedo(arma, lee, clave):
    d = arma()
    for x in d[clave][:5]:  # 5 de 40: más de la décima parte
        x.clear()
    with pytest.raises(V.NoSeSabe, match="5 de 40"):
        lee(_bytes(d))


def test_un_estado_nuevo_no_desaparece_en_silencio():
    d = provias()
    d["data"][0]["CondicionTransitoCodigo"] = "05"
    leida = V.lee_provias(_bytes(d))
    assert (len(leida.puntos), leida.ilegibles) == (39, 1)


@pytest.mark.parametrize("lon, lat", [(0, 0), (-9.25, -75.5), (None, -9.25), ("NaN", -9.25), ("-75,5", -9.25)])
def test_un_punto_sin_lugar_en_el_peru_no_se_dibuja(lon, lat):
    d = provias()
    d["data"][3].update(Longitud=lon, Latitud=lat)
    leida = V.lee_provias(_bytes(d))
    assert leida.ilegibles == 1 and 103 not in {p.id for p in leida.puntos}


def test_un_punto_repetido_se_cuenta_una_vez():
    d = provias()
    d["data"].append(dict(d["data"][0]))
    assert len(V.lee_provias(_bytes(d)).puntos) == 40
    with pytest.raises(V.NoSeSabe, match="trae 1 puntos"):
        V.lee_provias(_bytes(provias(data=provias()["data"][:1] * 40)))


def test_si_github_no_las_alcanza_las_pide_el_recolector_del_peru_y_nunca_el_detalle():
    """Van por allá sin que ese equipo tenga que actualizarse. El detalle de un evento trae nombres y correos: no está entre lo que se pide."""
    corte = {"class": "timeout", "at": "2026-12-31T19:00:00+00:00", "vantage": "github-actions"}
    medido = {u: {"actions": {"github-actions": corte}} for u in (V.PROVIAS, V.MTC)}
    suyas = {s["url"]: s for s in registry.build(medido)["sources"] if s["group"] == "vias"}
    assert set(suyas) == {V.PROVIAS, V.MTC}
    for s in suyas.values():
        assert (s["channels"], s["expect"], list(s["by_url"])) == (["peru-server"], "json", [s["url"]])


@LISTAS
def test_el_recolector_acepta_las_dos_respuestas(arma, lee, clave):
    assert reach.judge(200, _bytes(arma()), "application/json", "json")[0] == "ok"


def test_se_puede_medir_solo_una_fuente_y_un_nombre_mal_escrito_no_pasa_por_medido():
    reg = registry.build({})
    todas, una = probe_sources._direcciones(reg, ["mtc-eventos-viales"])
    assert una == [V.MTC] and V.PROVIAS in todas
    assert probe_sources._direcciones(reg, ["mtc-visor"])[1] == ["https://saecoe.mtc.gob.pe/visor"]  # una candidata
    with pytest.raises(SystemExit, match="mtc-eventos$"):
        probe_sources._direcciones(reg, ["mtc-eventos"])
