"""Lo que toca la red en cada ronda, con respuestas de mentira: qué causa se le pone a cada falla, qué se le pasa a cada lector y cuándo la ronda se da por perdida."""
from __future__ import annotations

import gzip
import json
import subprocess
from copy import deepcopy
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

pytest.importorskip("numpy")

from enso.cadenas import datos_duracion, inflacion, limon_lluvia, ronda  # noqa: E402
from enso.cadenas.refresco import Clave, Dato, FuenteCambio  # noqa: E402
from enso.tablero.alimentos_refresco import Falla  # noqa: E402
from enso.tablero.ext_base import FuenteCaida  # noqa: E402
from tools import cadenas_enfen  # noqa: E402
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
    ipc, limon, papa, canal, dura, ultimos, industria, comida, trabajo, vida, vias, diesel = t.otras(httpx.Client(), rama, HOY)
    assert (ipc.id, limon.id, papa.id, canal.id, dura.id, ultimos.id, industria.id, comida.id, trabajo.id, vida.id, vias.id, diesel.id) == ("bcrp-ipc", "bcrp-limon", "midagri-papa", "pechp-riego", "duracion", "ultimos", "ultimos-industria", "ultimos-precios", "ultimos-trabajo", "ultimos-vida", "vias", "diesel") and (vias.marca(), diesel.marca()) == ("entrega de data-vias-mtc 4", "entrega de data-combustibles 4")
    assert vias.hasta({"nodos": [{"hoy": {"fecha": "2026-12-31"}}], "caminos": []}) == "2026-12-31"


def test_la_papa_sigue_de_lo_que_la_rama_ya_tiene_y_la_primera_vez_de_lo_que_viene_con_el_codigo(rama, monkeypatch):
    nueva, vistas = {Clave("cosecha.papa", "15", "2026-11-01"): Dato(900.0, "2027-01-30")}, []
    monkeypatch.setattr(t.cultivos_cosecha, "lee", lambda trae, antes, hoy: vistas.append(antes) or antes | nueva)
    papa = t._papa(httpx.Client(), rama, HOY)
    assert papa.hasta(papa.lee()) == "2026-11-01" and max(k.fecha for k in vistas[0]) == "2026-10-01" and len(vistas[0]) == 1198
    ronda.guarda(rama, papa.id, nueva)
    papa.lee()
    assert vistas[1].keys() == vistas[0].keys() | nueva.keys() and papa.id in ronda.ENTERAS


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
    monkeypatch.setattr(t, "otro_piscot", lambda cliente, hoy: "salió otro PISCOt")
    assert t.main(["--rama", str(tmp_path)]) == sale
    dice = capsys.readouterr().out
    assert "salió otro PISCOt" in dice
    assert all(f"::warning::{i.upper()}: La fuente no responde. x, HTTP 503 (desde 2026-12-31T15:00:00Z). Nadie" in dice for i in fallan) and dice.count("al día, hasta 2026-12-31") == 3 - len(fallan)


LUNES = date(2027, 1, 4)


def _figshare(hasta, codigo=200):
    vistos = []

    def responde(pedido):
        vistos.append(pedido.method)
        nombres = [f"{v}_{q}.nc" for v in ("tmax", "tmin") for q in (f"daily_1981_{hasta}_010", "mean_1991-2020_010", "mean_1991-2020_001")]
        return httpx.Response(codigo, json=[{"id": 7}] if pedido.method == "POST" else {
            "published_date": "2030-05-02T00:00:00Z", "files": [{"name": n, "download_url": "u", "computed_md5": "h"} for n in nombres]})
    return httpx.Client(transport=httpx.MockTransport(responde)), vistos


@pytest.mark.parametrize(("hasta", "codigo", "dice"), [(2029, 200, "::warning::El SENAMHI publicó un PISCOt que llega a 2029 (2030-05-02) y aquí se usa el que llega a 2025"),
                                                       (2025, 200, "PISCOt: no hay uno más nuevo"), (2025, 503, "::warning::No se pudo preguntar si hay otro PISCOt: HTTPStatusError")])
def test_los_lunes_se_pregunta_si_hay_temperatura_mas_larga_y_no_poder_preguntar_no_detiene_la_ronda(hasta, codigo, dice):
    assert t.otro_piscot(_figshare(hasta, codigo)[0], LUNES).startswith(dice)


def test_los_demas_dias_no_se_molesta_a_figshare():
    cliente, vistos = _figshare(2029)
    assert t.otro_piscot(cliente, date(2027, 1, 5)) == "" and not vistos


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


# --- Cuánto puede durar El Niño ------------------------------------------------------------------------------------------------

ENFEN = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "cadenas" / "enfen-duracion.json.gz").read_bytes()))

#: El índice de la costa, inventado: un El Niño de 17 meses desde enero de 2023 y este, desde marzo.
ICEN = {"data": [{"period": f"{2023 + i // 12}-{i % 12 + 1:02d}", "value": 1.0 if i < 17 or i >= 38 else 0.0} for i in range(46)]}


@pytest.fixture
def enfen(tmp_path, monkeypatch):
    """La copia del sitio el 1 de enero de 2027, con el informe 22 y el comunicado 23. Con el código viene el informe 23."""
    firmadas, rama, pedidos, copia, icen = tmp_path / "firmadas", tmp_path / "rama", [], deepcopy(ENFEN["copia"]), deepcopy(ICEN)
    (rama / "partes").mkdir(parents=True), firmadas.mkdir()
    del_23 = datos_duracion.del_sitio(cadenas_enfen.como_el_sitio(ENFEN["comunicado"], ENFEN["informe"], "https://enfen.imarpe.gob.pe/23", date(2027, 1, 1)), lambda _: None)
    (firmadas / "duracion.json").write_text(json.dumps({"duracion": [del_23]}), encoding="utf-8")
    monkeypatch.setattr(t, "FIRMADAS", firmadas)

    def responde(pedido):
        pedidos.append(str(pedido.url))
        cuerpo = icen if pedido.url.path.endswith("igp-icen.json") else copia
        return httpx.Response(200, json=cuerpo) if cuerpo else httpx.Response(503)

    def fuente(hoy=date(2027, 1, 1)):
        return t._duracion(httpx.Client(transport=httpx.MockTransport(responde)), rama, hoy)
    return SimpleNamespace(fuente=fuente, copia=copia, icen=icen, rama=rama, firmadas=firmadas, pedidos=pedidos)


def _sale_el_24(copia):
    """Lo que tendrá la copia del sitio cuando llegue el informe 24: aquí, el 22 con otra fecha."""
    copia["data"]["latest"].update(id="24-2027", issued="2027-01-15")
    copia["data"]["informe"].update(number=24, dataTo="2027-01-13", communique="24-2027")


def test_mientras_el_sitio_siga_con_el_informe_22_vale_el_23_que_vino_con_el_codigo(enfen, capsys):
    f = enfen.fuente()
    assert f.marca().startswith("23 23-2026 ") and capsys.readouterr().out == "", "la pregunta corta no repite el aviso en cada ronda"
    sale = f.lee()
    assert (f.id, sale["duracion"][0]["numero"], f.hasta(sale), f.cuantos(sale)) == ("duracion", 23, "2026-12-29", 1)
    assert "::warning::el ENFEN ya publicó el comunicado 23-2026 y el sitio sigue con el Informe Técnico N.° 22" in capsys.readouterr().out
    assert enfen.pedidos == [f"https://enso-peru.pages.dev/data/sources/{x}.json" for x in ("enfen-comunicados", "igp-icen")], "preguntar y leer es un solo pedido de cada una"


def test_los_meses_calidos_van_con_lo_que_dice_el_ultimo_comunicado(enfen):
    """Y cambian la marca: cuando el IGP da un mes más, la parte se vuelve a escribir."""
    antes, (x,) = enfen.fuente().marca(), enfen.fuente().lee()["duracion"]
    assert (x["termina"], [c["mes"] for c in x["calido"]["siAcaba"]], x["calido"]["hasta"]) == (["2027-07", "2027-08"], ["2027-07", "2027-08"], "2026-10")
    enfen.icen["data"].append({"period": "2026-11", "value": 2.0})
    assert enfen.fuente().marca() != antes and enfen.fuente().lee()["duracion"][0]["calido"]["hasta"] == "2026-11"


@pytest.mark.parametrize("rompe, dice", [(lambda d: d.clear(), "lo que el sitio publica del IGP HTTP 503"), (lambda d: d["data"].pop(3), "le faltan meses"), (lambda d: d.update(data=[]), "ya no trae el ICEN")])
def test_sin_el_icen_la_tabla_del_enfen_sale_igual_y_se_avisa(enfen, capsys, rompe, dice):
    """Y no se queda la cuenta de la ronda anterior, que puede hablar de otro mes."""
    (enfen.rama / "partes" / "duracion.json").write_text(json.dumps(enfen.fuente().lee()), encoding="utf-8")
    (enfen.firmadas / "duracion.json").unlink()
    rompe(enfen.icen)
    (x,) = enfen.fuente().lee()["duracion"]
    assert x["numero"] == 23 and "calido" not in x
    assert "::warning::sin los meses cálidos seguidos: " in (sale := capsys.readouterr().out) and dice in sale


def test_la_marca_cambia_solo_si_cambia_algo_de_lo_que_se_usa(enfen):
    antes = enfen.fuente().marca()
    (enfen.rama / "partes" / "duracion.json").write_text(json.dumps(enfen.fuente().lee()), encoding="utf-8")
    enfen.copia["data"]["latest"]["status"] = "otra cosa"
    assert enfen.fuente().marca() == antes
    _sale_el_24(enfen.copia)
    del_24 = enfen.fuente().marca()
    next(x for x in enfen.copia["data"]["informe"]["probabilities"] if x["region"] == "nino12")["categories"]["calida_fuerte"][-1] += 1
    assert enfen.fuente().marca() != del_24, "el mismo informe, corregido"
    assert del_24.startswith("24 24-2027 ") and enfen.fuente().lee()["duracion"][0]["fecha"] == "2027-01-13"


def test_lo_que_ya_se_tenia_en_la_rama_no_se_pierde_si_el_sitio_vuelve_atras(enfen):
    de_ahora = deepcopy(enfen.copia)
    _sale_el_24(enfen.copia)
    (enfen.rama / "partes" / "duracion.json").write_text(json.dumps(enfen.fuente().lee()), encoding="utf-8")
    enfen.copia.update(de_ahora)
    assert enfen.fuente().lee()["duracion"][0]["numero"] == 24


def test_si_el_ultimo_informe_ya_vencio_el_estado_lo_dice(enfen):
    assert enfen.fuente(date(2027, 2, 2)).marca()
    with pytest.raises(Falla, match="no da un informe nuevo.*N.° 23, con datos al 2026-12-29, y venció el 2027-02-02") as e:
        enfen.fuente(date(2027, 2, 3)).marca()
    assert e.value.causa == "caida"


def test_si_el_sitio_no_responde_o_cambio_de_forma_se_dice_cual_de_las_dos(enfen):
    enfen.copia["data"]["informe"] = None
    with pytest.raises(FuenteCambio, match="ya no trae"):
        enfen.fuente().marca()
    enfen.copia.clear()
    with pytest.raises(Falla, match="lo que el sitio publica del ENFEN. HTTP 503") as e:
        enfen.fuente().marca()
    assert e.value.causa == "caida"
