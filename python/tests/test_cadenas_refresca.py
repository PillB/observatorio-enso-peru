"""Lo que toca la red en cada ronda, con respuestas de mentira: qué causa se le pone a cada falla, qué se le pasa a cada lector y cuándo la ronda se da por perdida."""
from __future__ import annotations

import json
import subprocess
from datetime import date
from pathlib import Path

import httpx
import pytest

pytest.importorskip("numpy")

from enso.cadenas import inflacion, limon_lluvia, ronda  # noqa: E402
from enso.cadenas.refresco import Clave, Dato, FuenteCambio  # noqa: E402
from enso.tablero.alimentos_refresco import Falla  # noqa: E402
from enso.tablero.ext_base import FuenteCaida  # noqa: E402
from tools import cadenas_refresca as t  # noqa: E402

HOY = date(2026, 12, 31)


def _falla(e):
    def lee():
        raise e
    with pytest.raises(Exception) as sale:
        t.con_causa(lee)()
    return sale.value


@pytest.mark.parametrize(("tecnico", "causa"), [("HTTP 503", "caida"), ("", "caida"), ("HTTP 403", "rechaza"), ("HTTP 404", "direccion"), ("HTTP 200, KeyError('models')", "forma")])
def test_la_causa_dice_si_lo_arregla_el_tiempo_o_el_equipo(tecnico, causa):
    sale = _falla(FuenteCaida("el SIEA no respondió", tecnico))
    assert isinstance(sale, Falla) and sale.causa == causa and sale.detalle == f"el SIEA no respondió. {tecnico}".strip(" .")


def test_git_que_no_contesta_es_una_fuente_caida_y_un_cambio_de_forma_sigue_siendolo():
    assert _falla(subprocess.TimeoutExpired("git ls-remote", 60)).causa == "caida"
    cambio = FuenteCambio("el SIEA ya no tiene Papa")
    assert _falla(cambio) is cambio and t.con_causa(lambda: 7)() == 7


def _ipc(valores, nombre=inflacion.NOMBRE, de=inflacion):
    vistos = []

    def responde(pedido):
        vistos.append(str(pedido.url))
        meses = [{"name": f"{m}.2026", "values": [str(v)]} for m, v in zip(("Sep", "Oct", "Nov"), valores)]
        return httpx.Response(200, json={"config": {"series": [{"name": nombre}]}, "periods": meses})
    return t.otras(httpx.Client(transport=httpx.MockTransport(responde)), Path("x"), HOY)[0 if de is inflacion else 1], vistos


def test_el_indice_de_precios_se_pide_una_vez_y_su_marca_cambia_si_corrigen_un_mes_viejo():
    fuente, vistos = _ipc((115, 116, 116.5))
    marca, leido = fuente.marca(), fuente.lee()
    assert vistos == [f"{inflacion.URL}2026-12"] and fuente.hasta(leido) == "2026-11-01" and fuente.cuantos(leido) == 3
    assert marca == _ipc((115, 116, 116.5))[0].marca() != _ipc((115.1, 116, 116.5))[0].marca()
    with pytest.raises(FuenteCambio, match="se pidió el índice de precios de Lima"):
        _ipc((1, 1, 1), "Tipo de cambio")[0].marca()


def _sin_bcrp(monkeypatch, responde, del_inei):
    def inei(cliente):
        if isinstance(del_inei, Exception):
            raise del_inei
        return del_inei
    monkeypatch.setattr(t.cadenas_respaldo, "lee_ipc", inei)
    return t.otras(httpx.Client(transport=httpx.MockTransport(responde)), Path("x"), HOY)[0]


def _no_contesta(pedido):
    raise httpx.ConnectTimeout("x")


@pytest.mark.parametrize("responde", [_no_contesta, lambda pedido: httpx.Response(503), lambda pedido: httpx.Response(200, text="<title>Just a moment...</title>"),
                                      lambda pedido: httpx.Response(200, text="<html>Estamos en mantenimiento</html>")])
def test_si_el_bcrp_no_contesta_el_indice_va_del_inei_y_se_avisa(monkeypatch, capsys, responde):
    """El 1 de enero de 2027 el BCRP pidió comprobar que no éramos un programa. No se rodea: se le pregunta a quien calcula el índice."""
    del_bcrp, _ = _ipc((115, 116, 116.5))
    del_bcrp.marca()
    fuente = _sin_bcrp(monkeypatch, responde, del_bcrp.lee()["filas"])
    assert fuente.marca() == del_bcrp.marca() and fuente.lee() == del_bcrp.lee(), "las mismas cifras no cuentan como algo nuevo"
    assert "va el del INEI" in capsys.readouterr().out


def test_si_callan_los_dos_se_dice_la_causa_del_primero_y_un_cambio_de_forma_no_se_tapa_con_el_segundo(monkeypatch):
    with pytest.raises(Falla, match="HTTP 503; y el INEI: FuenteCambio: otra base") as e:
        _sin_bcrp(monkeypatch, lambda pedido: httpx.Response(503), FuenteCambio("otra base")).marca()
    assert e.value.causa == "caida"
    with pytest.raises(FuenteCambio, match="se pidió el índice de precios de Lima"):
        _sin_bcrp(monkeypatch, lambda pedido: httpx.Response(200, json={"config": {"series": [{"name": "Tipo de cambio"}]}, "periods": []}), {}).marca()


def test_la_cosecha_de_limon_se_pide_por_su_propio_numero():
    fuente, vistos = _ipc((23.9, 24.7, 25), limon_lluvia.NOMBRE, limon_lluvia)
    assert fuente.hasta(fuente.lee() | {"filas": limon_lluvia.filas({"config": {"series": [{"name": limon_lluvia.NOMBRE}]}, "periods": [{"name": "Oct.2026", "values": ["24.7"]}]})}) == "2026-10-01"
    assert fuente.marca() and vistos == [f"{limon_lluvia.URL}2026-12"] and "PN01788AM" in vistos[0]


@pytest.fixture
def rama(tmp_path):
    for archivo in ("siea-ingreso", "siea-origen"):
        ronda.guarda(tmp_path, archivo, {Clave("ingreso.papa", "15", "2026-12-29"): Dato(3.0, "2026-12-30")})
    return tmp_path


def test_las_vias_se_leen_con_la_historia_de_la_rama_y_los_caminos_van_en_la_misma_parte(rama, monkeypatch):
    def lee(trae, historia, hoy):
        assert sorted(x.name for x in historia.iterdir()) == ["siea-ingreso.csv.gz", "siea-origen.csv.gz"] and (trae, hoy) == ("trae", HOY)
        return {"vias": {"nodos": [{"id": "vias"}]}, "caminos": {"caminos": [{"nodo": "abasto-papa"}]}}
    monkeypatch.setattr(t.cadenas_hoy, "caminos_y_vias", lee)
    assert t._vias("trae", rama, HOY) == {"nodos": [{"id": "vias"}], "caminos": [{"nodo": "abasto-papa"}]}


def test_el_diesel_sigue_de_la_parte_de_ayer_y_la_primera_vez_empieza_sola(rama, monkeypatch):
    monkeypatch.setattr(t.cadenas_hoy, "diesel", lambda trae, hoy, antes: {"diesel": {"nodos": [antes]}})
    assert t._diesel("trae", rama, HOY) == {"nodos": [None]}
    (rama / "partes").mkdir()
    (rama / "partes" / "diesel.json").write_text('{"nodos": ["ayer"]}', encoding="utf-8")
    assert t._diesel("trae", rama, HOY) == {"nodos": [{"nodos": ["ayer"]}]}


def test_cada_fuente_pregunta_por_su_rama_y_dice_hasta_que_dia_llega(rama, monkeypatch):
    monkeypatch.setattr(t, "_cuenta", lambda archivos: len(archivos))
    monkeypatch.setattr(t.cadenas_hoy, "_entrega", lambda de: f"entrega de {de}")
    ipc, limon, enfen, vias, diesel = t.otras(httpx.Client(), rama, HOY)
    assert (ipc.id, limon.id, enfen.id, vias.id, diesel.id) == ("bcrp-ipc", "bcrp-limon", "enfen-nino12", "vias", "diesel") and (vias.marca(), diesel.marca()) == ("entrega de data-vias-mtc 4", "entrega de data-combustibles 4")
    assert vias.hasta({"nodos": [{"hoy": {"fecha": "2026-12-31"}}], "caminos": []}) == "2026-12-31"


def test_lo_que_espera_el_enfen_se_suma_a_los_informes_de_antes(tmp_path):
    """El sitio solo muestra el último. Si cada uno borrara al anterior, nunca se sabría cuánto acierta."""
    informe = json.loads((Path(__file__).parent / "fixtures/reports/enfen-publicado-20261222.json").read_text("utf-8"))["informe"]
    pedidos, dia = [], {"dataTo": "2027-01-12"}

    def responde(pedido):
        pedidos.append((str(pedido.url), pedido.headers["User-Agent"]))
        return httpx.Response(200, json={"official": {"enfen": {"informe": {**informe, **dia}}}})
    fuente = t._enfen(httpx.Client(transport=httpx.MockTransport(responde)), tmp_path)
    assert fuente.marca() == "2027-01-12" and pedidos == [("https://enso-peru.pages.dev/data/dashboard.json", t.UA)], "sin ese nombre Cloudflare responde 403"
    ronda.guarda(tmp_path, fuente.id, fuente.lee()["filas"])
    dia["dataTo"] = "2027-01-28"
    assert fuente.marca() == fuente.hasta(fuente.lee()) == "2027-01-28"
    assert {"2026-12-11", "2027-01-12", "2027-01-28"} <= {d.publicado for d in fuente.lee()["filas"].values()}


def test_si_cambia_el_programa_que_calcula_una_parte_se_calcula_otra_vez(tmp_path):
    """El 1 de enero de 2027 cambió cuánto suele mandar cada provincia y el documento siguió con las partes de antes: la fuente no había entregado nada nuevo."""
    uno, otro = tmp_path / "origenes.py", tmp_path / "caminos.py"
    uno.write_text("ANIOS = 5"), otro.write_text("x")
    antes = t._cuenta((uno, otro))
    assert t._cuenta((uno, otro)) == antes
    uno.write_text("ANIOS = 4")
    assert t._cuenta((uno, otro)) != antes and {x.name for x in t.CUENTAN} == {"origenes.py", "datos_caminos.py", "datos_hoy.py", "cadenas_hoy.py"}


def test_un_lugar_nuevo_en_la_receta_se_lee_en_la_misma_ronda(monkeypatch, tmp_path):
    """Islay entró el 1 de enero de 2027: la NASA no tenía nada nuevo, así que no se leyó, y la lista del calor se detuvo por falta de ese lugar."""
    assert [x.name for x in t.DEL_CLIMA] == ["cultivos_diario.py", "clima-receta.json"] and all(x.exists() for x in t.DEL_CLIMA)
    monkeypatch.setattr(t.cultivos_diario, "marca", lambda cliente, hoy, que: f"{que} de ayer")
    receta = tmp_path / "receta.json"
    receta.write_text('["0401"]')
    monkeypatch.setattr(t, "DEL_CLIMA", (receta,))
    _, temperatura, lluvia = t.de_dias(httpx.Client(), HOY)
    antes = temperatura.marca(), lluvia.marca()
    receta.write_text('["0401", "0407"]')
    assert antes[0].startswith("temperatura de ayer ") and all(a != b for a, b in zip(antes, (temperatura.marca(), lluvia.marca())))


def test_la_firma_se_revisa_con_los_sellos_de_la_rama_y_queda_en_ella(tmp_path, monkeypatch):
    pedidos = []
    monkeypatch.setattr(t.firma_viva, "deja", lambda *x: pedidos.append(x))
    t.firma(tmp_path / "datos", tmp_path / "rama", date(2027, 1, 4))
    assert pedidos == [(tmp_path / "datos", tmp_path / "rama/sellos", tmp_path / "rama/firma.json", date(2027, 1, 4))]


FALLA = {"que": "La fuente no responde", "detalle": "x, HTTP 503", "desde": "2026-12-31T15:00:00Z", "quien": "Nadie"}


@pytest.mark.parametrize(("fallan", "sale"), [((), 0), (("siea",), 0), (("siea", "vias"), 1), (("documento",), 1)])
def test_una_caida_no_pierde_la_ronda_y_sin_documento_o_sin_ninguna_fuente_si(fallan, sale, tmp_path, monkeypatch, capsys):
    estado = {"fuentes": [{"id": i, "nombre": i.upper(), "hasta": "2026-12-31", "falla": FALLA if i in fallan else None} for i in ("siea", "vias", "documento")]}
    monkeypatch.setattr(t.ronda, "corre", lambda rama, piezas, ahora: estado if rama == tmp_path else {})
    assert t.main(["--rama", str(tmp_path)]) == sale
    dice = capsys.readouterr().out
    assert all(f"::warning::{i.upper()}: La fuente no responde. x, HTTP 503 (desde 2026-12-31T15:00:00Z). Nadie" in dice for i in fallan) and dice.count("al día, hasta 2026-12-31") == 3 - len(fallan)


def test_cada_fuente_con_historia_sabe_que_pedir_y_cuanto_puede_cambiar(monkeypatch):
    pedidos = []
    for modulo, nombre in ((t.cadenas_datos, "lee_siea"), (t.cultivos_diario, "lee_temperatura"), (t.cultivos_diario, "lee_lluvia")):
        monkeypatch.setattr(modulo, nombre, lambda cliente, *x, nombre=nombre: pedidos.append((nombre, *x)) or {})
    de_dias = t.de_dias(httpx.Client(), HOY)
    assert [f.lee(date(2026, 11, 26), HOY) for f in de_dias] == [{}] * 3
    assert pedidos == [(x, date(2026, 11, 26), HOY) for x in ("lee_siea", "lee_temperatura", "lee_lluvia")]
    assert [(f.id, f.hace_falta, f.reescritas) for f in de_dias] == [("siea", True, 0.2), ("temperatura", True, 1.0), ("lluvia", False, 1.0)]
    assert set(de_dias[1].archivos) == {"clima-temperatura-estimada", "clima-temperatura-estimada-alimento"} and "clima-lluvia-imerg-alimento" in de_dias[2].archivos


def test_las_piezas_usan_los_archivos_que_vienen_con_el_codigo(rama):
    p = t.piezas(httpx.Client(), rama, HOY)
    assert p.fijos.is_dir() and p.firmadas.parent == p.fijos and (p.firma, p.sella) == (t.firma, t.pronostico_sello.en_la_rama)
