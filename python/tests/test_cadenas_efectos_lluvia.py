"""La lluvia en el campo y en el camino, y cómo se entrega lo medido. Todo con lluvias, provincias y toneladas inventadas."""

from __future__ import annotations

import gzip
import json
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos as juicio  # noqa: E402
from enso.cadenas import efectos_enlaces as enlaces  # noqa: E402
from enso.cadenas import efectos_entrega as entrega  # noqa: E402
from enso.cadenas import efectos_hoy as hoy  # noqa: E402
from enso.cadenas import efectos_lluvia as campo  # noqa: E402
from enso.cadenas import efectos_lp as lp  # noqa: E402
from enso.cadenas import efectos_ruta as ruta  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, lunes_de, semana_de  # noqa: E402

LUNES = date(2019, 1, 7)


# --- El campo --------------------------------------------------------------------------------------------------------------

def test_la_segunda_fuente_se_pasa_de_su_corte_tantas_veces_como_la_primera():
    """La segunda mide el doble: 10 mm de la primera son 20 de la segunda."""
    de = np.random.default_rng(3).permutation(np.arange(100.0))[:, None]
    corte = campo.misma_frecuencia(de, np.sort(2 * de, axis=0), np.array([90.0]))
    assert (2 * de > corte).sum() == 10


def test_parecidas_da_a_cada_una_la_libre_mas_cercana_en_horas_sin_repetir():
    horas = {"a": 10, "b": 10.5, "x": 11, "y": 20, "z": 9.8}
    assert campo.parecidas(["a", "b"], ["x", "y", "z"], horas) == ("z", "x")
    assert campo.parecidas(["a", "b"], ["y", "z"], horas) == ("z", "y")


def test_los_casos_son_las_semanas_con_la_parte_pedida_y_dicen_a_que_alimentos_toco():
    causa = np.zeros((30, 2, 2))
    causa[3, 0, 0], causa[5, 1, 0], causa[20, 1, 0], causa[12, 0, 0], causa[25, 0, 1] = 0.10, 0.5, 0.3, 0.09, 1
    assert campo.casos(causa, 0.10) == [juicio.Episodio(3, 5, (0, 1)), juicio.Episodio(20, 20, (1,))]


# --- El camino -------------------------------------------------------------------------------------------------------------

LUGARES = ("campo", "paso1", "paso2")
SALE = [ruta.Salida("papa", "campo", ("paso1", "paso2"))]


@pytest.mark.parametrize("danina,fuerte,sale", [
    (("paso2",), (), [1, 0, 0, 0]),                    # llueve en el camino y el campo está seco
    (("paso2", "campo"), (), [0, 1, 0, 0]),            # en los dos: es del campo, y no cuenta como camino
    (("campo",), (), [0, 1, 0, 0]),
    ((), ("paso1",), [0, 0, 1, 0]),
    (("paso1",), ("paso2",), [1, 0, 0, 0]),            # la dañina manda sobre la fuerte
    (("paso1",), ("campo",), [1, 0, 0, 1]),            # fuerte sin daño en el campo: sigue siendo del camino, y se descuenta
    ((), (), [0, 0, 0, 0]),
])
def test_en_la_ruta_separa_el_camino_del_campo(danina, fuerte, sale):
    categoria = np.array([[[x in danina, x in fuerte] for x in LUGARES]], dtype=float)
    assert ruta.en_la_ruta(categoria, LUGARES, SALE)[0, 0].tolist() == sale


def test_el_camino_ajeno_no_comparte_provincias_y_dura_lo_mas_parecido():
    caminos = {"campo": (("paso1", ruta.LIMA), 10.0), "vecino": (("paso1", ruta.LIMA), 10.0), "sur": (("s1", "s2", ruta.LIMA), 14.0), "norte": (("n1", ruta.LIMA), 11.0),
               "paso1": (("otro", ruta.LIMA), 10.0), "corto": (("c1", ruta.LIMA), 2.0), "pegado": ((ruta.LIMA,), 10.0)}
    assert ruta.ajena(ruta.Salida("papa", "campo", ("paso1", ruta.LIMA)), caminos) == ("n1",)


def test_las_rutas_son_las_usuales_sin_la_provincia_de_salida_ni_el_callao(tmp_path):
    (tmp_path / "rutas-a-lima.csv").write_text("origen,ruta,orden,provincia,horas\nA,1,1,A,8.5\nA,1,2,B,8.5\nA,1,3,0701,8.5\nA,1,4,1501,8.5\nA,2,1,C,12\n", encoding="utf-8")
    assert ruta.rutas(tmp_path) == {"A": (("B", "1501"), 8.5)}


# --- Cuánto está expuesto ahora --------------------------------------------------------------------------------------------

MANDAN = {"0101": (30, 1), "0201": (20, 60)}


@pytest.fixture(autouse=True)
def solo_papa(monkeypatch):
    """En la carpeta inventada solo hay papa."""
    monkeypatch.setattr(campo, "ALIMENTOS", ("papa",))


def _escribe(ruta_, filas):
    with gzip.open(ruta_, "wt", encoding="utf-8", newline="") as f:
        f.write("serie,lugar,fecha,valor,publicado\n" + "".join(f"{s},{x},{dia},{v},{dia + timedelta(days=1)}\n" for s, x, dia, v in filas))


def _lluvias(fuente, desde, ultima, estacion=0):
    """Milímetros inventados por semana hasta el 21 de diciembre de 2026. ``ultima``: los de esa semana, si se dan. ``estacion``: cuánto más llueve de enero a marzo."""
    lunes = [desde + timedelta(days=7 * k) for k in range((date(2026, 12, 21) - desde).days // 7 + 1)]
    mm = {p: [1 + (k * (7 + j)) % 40 * (1 + estacion * (x.month <= 3)) for k, x in enumerate(lunes)] for j, p in enumerate(MANDAN)}
    for p, v in zip(MANDAN, ultima):
        mm[p][-1] = v
    return [(f"lluvia.total.{fuente}-papa", p, x, mm[p][k]) for p in MANDAN for k, x in enumerate(lunes)]


def _carpeta(d, ultima_mm, estacion=0):
    """Dos provincias de papa. En diciembre la primera manda 30 de cada 100 toneladas de Lima y la segunda 20; el mes de una semana es el de su jueves.
    En la última semana el satélite da ``ultima_mm``."""
    dias = [LUNES + timedelta(days=k) for k in range(7 * 364)]
    _escribe(d / "siea-origen.csv.gz", [("origen.papa", p, x, MANDAN[p][(x + timedelta(days=3 - x.weekday())).month != 12]) for x in dias for p in MANDAN])
    _escribe(d / "siea-ingreso.csv.gz", [("ingreso.papa", "lima-mayor", x, 100) for x in dias])
    _escribe(d / "clima-lluvia-pisco-alimento.csv.gz", _lluvias("pisco", date(1990, 1, 1), (), estacion))
    _escribe(d / "clima-lluvia-imerg-alimento.csv.gz", _lluvias("imerg", date(2000, 1, 3), ultima_mm, estacion))
    (d / "clima-provincias-servibles.csv").write_text("alimento,lugar,pisco\npapa,0101,sirve\npapa,0201,duda\npapa,0301,no\n", encoding="utf-8")
    (d / "clima-umbral-dano.csv").write_text("alimento,lugar,mm_bajo,mm_medio,mm_alto\npapa,0101,20,30,38\npapa,0201,20,30,38\n", encoding="utf-8")


def _a_diario(tmp_path, monkeypatch, mm=(90, 1)):
    """Con la historia se calcula lo fijo; después quedan solo las últimas semanas de lluvia, como a diario."""
    historia, diaria = tmp_path / "historia", tmp_path / "diaria"
    historia.mkdir(), diaria.mkdir()
    monkeypatch.setattr(campo, "ALIMENTOS", ("papa",))
    _carpeta(historia, mm)
    (diaria / hoy.FIJO).write_text(json.dumps(hoy.que_hace_dano(historia)), encoding="utf-8")
    _escribe(diaria / hoy.LLUVIA, [x for x in _lluvias("imerg", date(2000, 1, 3), mm) if x[2] >= date(2026, 11, 23)])
    return historia, diaria


@pytest.mark.parametrize("mm,parte,cuales", [((90, 1), 30, ["0101"]), ((90, 90), 50, ["0101", "0201"]), ((1, 1), 0, [])])
def test_lo_expuesto_hoy_es_lo_que_suele_mandar_en_ese_mes_cada_lugar_con_lluvia_danina(tmp_path, monkeypatch, mm, parte, cuales):
    ahora = hoy.hoy_de_la_lluvia(_a_diario(tmp_path, monkeypatch, mm)[1], date(2026, 12, 27))["papa"]
    assert (ahora["parte"], ahora["provincias"], ahora["desde"], ahora["hasta"]) == (parte, cuales, "2026-12-21", "2026-12-27")
    assert ahora["nuncaVisto"] == (parte > ahora["masVisto"])


@pytest.mark.parametrize("con_tormenta, sale", [("imerg", 50), ("pisco", 0)])
def test_lo_mas_que_se_vio_lo_vio_el_mismo_satelite_que_mira_hoy(tmp_path, monkeypatch, con_tormenta, sale):
    """Una sola tormenta en las dos provincias, en diciembre de 2021, que ve una sola de las dos fuentes. Mandan 30 y 20 de cada 100 toneladas."""
    monkeypatch.setattr(campo, "ALIMENTOS", ("papa",))
    _carpeta(tmp_path, ())
    for fuente, desde in (("pisco", date(1990, 1, 1)), ("imerg", date(2000, 1, 3))):
        lunes = [desde + timedelta(days=7 * k) for k in range((date(2026, 12, 21) - desde).days // 7 + 1)]
        _escribe(tmp_path / f"clima-lluvia-{fuente}-alimento.csv.gz", [(f"lluvia.total.{fuente}-papa", p, x, 90 if fuente == con_tormenta and x == date(2021, 12, 13) else 1) for p in MANDAN for x in lunes])
    assert hoy.que_hace_dano(tmp_path)["papa"]["masVisto"] == sale


def test_a_diario_sale_danina_la_misma_semana_que_en_el_estudio(tmp_path, monkeypatch):
    """Semana por semana de 2020, con una lluvia que en verano es cuatro veces mayor: lo que es raro en agosto no lo es en febrero."""
    monkeypatch.setattr(campo, "ALIMENTOS", ("papa",))
    _carpeta(tmp_path, (), 3)
    (tmp_path / hoy.FIJO).write_text(json.dumps(hoy.que_hace_dano(tmp_path)), encoding="utf-8")
    x, de_2020 = campo.lluvia(tmp_path, "papa", hoy.SATELITE), range(semana_de(date(2020, 1, 6)), semana_de(date(2020, 12, 28)))
    dicen = [hoy.hoy_de_la_lluvia(tmp_path, lunes_de(s) + timedelta(days=6))["papa"]["provincias"] for s in de_2020]
    assert dicen == [[p for p, si in zip(x.provincias, x.categoria[s - x.primera, :, 0]) if si] for s in de_2020]
    assert {len(d) for d in dicen} >= {0, 1}


@pytest.mark.parametrize("mm, sale", [(25, []), (30, []), (30.1, ["0101"]), (60, ["0101"])])
def test_dana_si_llega_a_la_cantidad_del_lugar_y_es_rara_para_ese_dia(tmp_path, mm, sale):
    """Jueves 24 de diciembre de 2026: día 358. Los demás días piden otra cosa, y con 30 justos todavía no es más de lo usual."""
    lugar = {"desde": 28, "sobre": [5.0] * 357 + [30.0] + [99.0] * 8, "parte": [0.9] * 11 + [0.4]}
    (tmp_path / hoy.FIJO).write_text(json.dumps({"papa": {"masVisto": 30, "lugares": {"0101": lugar}}}), encoding="utf-8")
    _escribe(tmp_path / hoy.LLUVIA, [("lluvia.total.imerg-papa", "0101", date(2026, 12, 21), mm)])
    ahora = hoy.hoy_de_la_lluvia(tmp_path, date(2026, 12, 27))["papa"]
    assert ahora["provincias"] == sale and ahora["parte"] == (40 if sale else 0) and ahora["nuncaVisto"] == bool(sale)


@pytest.mark.parametrize("mm", [20, 27.9])
def test_una_lluvia_rara_que_no_llega_a_hacer_dano_no_cuenta(tmp_path, mm):
    lugar = {"desde": 28, "sobre": [5.0] * 366, "parte": [0.4] * 12}
    (tmp_path / hoy.FIJO).write_text(json.dumps({"papa": {"masVisto": 30, "lugares": {"0101": lugar}}}), encoding="utf-8")
    _escribe(tmp_path / hoy.LLUVIA, [("lluvia.total.imerg-papa", "0101", date(2026, 12, 21), mm)])
    assert hoy.hoy_de_la_lluvia(tmp_path, date(2026, 12, 27))["papa"]["provincias"] == []


@pytest.mark.parametrize("corte, desde", [(date(2026, 12, 26), "2026-12-14"), (date(2026, 12, 27), "2026-12-21"), (date(2027, 1, 2), "2026-12-21"), (date(2027, 1, 10), "2026-12-21")])
def test_se_dice_la_ultima_semana_entera_que_ya_llego(tmp_path, monkeypatch, corte, desde):
    assert hoy.hoy_de_la_lluvia(_a_diario(tmp_path, monkeypatch)[1], corte)["papa"]["desde"] == desde


def test_una_lluvia_vieja_o_a_medias_no_se_hace_pasar_por_la_de_hoy(tmp_path, monkeypatch):
    _, diaria = _a_diario(tmp_path, monkeypatch)
    with pytest.raises(DatosNoSirven, match="2 lugares"):
        hoy.hoy_de_la_lluvia(diaria, date(2027, 1, 17))
    filas = _lluvias("imerg", date(2000, 1, 3), (90, 90))
    _escribe(diaria / hoy.LLUVIA, [x for x in filas if x[2] >= date(2026, 12, 14)][:-1])  # falta la segunda provincia en la última semana
    assert hoy.hoy_de_la_lluvia(diaria, date(2026, 12, 27))["papa"]["desde"] == "2026-12-14"


# --- La entrega ------------------------------------------------------------------------------------------------------------

def _hallazgo(valor, ancho, curva, p_azar=0.5):
    r = juicio.Rango(valor, valor - ancho / 2, valor + ancho / 2, valor - ancho, valor + ancho)
    c = {h: juicio.Rango(*[v] * 5) for h, v in curva.items()}
    return juicio.Hallazgo(r, c, r, 0.5, p_azar, (juicio.Prueba("E1", "algo", True),), 11, {}, {}, {})


def test_la_demora_es_la_primera_semana_con_casi_todo_el_cambio():
    assert entrega.demora(_hallazgo(1.0, 0.3, {-1: 1.0, 0: 0.5, 1: 0.79, 2: 0.8, 3: 1.0})) == 14
    assert entrega.demora(_hallazgo(-1.0, 0.3, {0: 0.9, 1: -0.9})) == 7


def test_el_precio_se_lee_en_por_ciento_y_lo_mas_grande_se_redondea_hacia_afuera():
    assert entrega.en_por_ciento(100 * np.log(1.5)) == pytest.approx(50)
    r = juicio.Rango(0.1, -9.0, 9.0, -12.2, 17.9)
    assert entrega._peor(r, -1, float) == 13 and entrega._peor(r, 1, entrega.en_por_ciento) == 20


def test_las_fechas_van_de_lunes_a_domingo():
    primera = semana_de(LUNES)
    assert entrega.episodios([juicio.Episodio(1, 2, (1,))], primera, ["papa", "cebolla"]) == [{"desde": "2019-01-14", "hasta": "2019-01-27", "que": ["cebolla"]}]


FIRMA = {"evidencia": "efecto", "firma": "quien valida", "vence": "2027-06-30", "cifra": {"valor": 1.12, "li95": 0.58, "ls95": 1.66}, "prueba2026": {"valor": 0.82, "responde": "pasa"}}
MEDIDO = {"evidencia": "asociacion", "efecto": {"valor": 1.13, "li95": 0.59, "por": "cada sol"}, "pruebas": []}
BUENO, HOY = entrega.Dicho("asociacion", True, True), date(2027, 6, 30)


def test_una_firma_que_vale_sube_la_palabra_y_publica_la_cifra_de_hoy():
    sale = entrega.con_firma(MEDIDO, BUENO, FIRMA, HOY)
    assert (sale["evidencia"], sale["firma"], sale["vence"]) == ("efecto", "quien valida", "2027-06-30") and {x["id"]: x["pasa"] for x in sale["pruebas"]} == {"E8": True, "E9": True}
    assert sale["efecto"] == MEDIDO["efecto"] and "bajo" not in sale


@pytest.mark.parametrize("medido, dicho, firma, hoy, motivo", [
    (MEDIDO, BUENO, FIRMA, date(2027, 7, 1), "venció el 2027-06-30"),
    ({**MEDIDO, "efecto": {"valor": 1.67}}, BUENO, FIRMA, HOY, "hoy sale 1.67, fuera de lo que se firmó (0.58 a 1.66)"),
    ({**MEDIDO, "efecto": {"valor": 0.57}}, BUENO, FIRMA, HOY, "hoy sale 0.57, fuera"),
    (MEDIDO, BUENO._replace(candidato=False), FIRMA, HOY, "ya no pasa"),
    (MEDIDO, BUENO, {**FIRMA, "prueba2026": {"valor": 0, "responde": "falla"}}, HOY, "2026 lo desmintió"),
])
def test_cuando_la_firma_ya_no_vale_el_vinculo_baja_solo_y_dice_por_que(medido, dicho, firma, hoy, motivo):
    sale = entrega.con_firma(medido, dicho, firma, hoy)
    assert sale["evidencia"] == "asociacion" and motivo in sale["bajo"] and "firma" not in sale and "vence" not in sale


def test_dentro_del_rango_firmado_la_palabra_se_queda_y_se_publica_la_cifra_nueva():
    salen = [entrega.con_firma({**MEDIDO, "efecto": {"valor": v}}, BUENO, FIRMA, HOY) for v in (0.58, 1.3, 1.66)]
    assert [(x["evidencia"], x["efecto"]["valor"]) for x in salen] == [("efecto", 0.58), ("efecto", 1.3), ("efecto", 1.66)]


def test_lo_que_se_firmo_como_asociacion_no_sube_y_trae_su_prueba_de_2026():
    falla = entrega.con_firma(MEDIDO, BUENO, {**FIRMA, "evidencia": "asociacion", "prueba2026": {"valor": 0, "responde": "falla"}}, HOY)
    assert {x["id"]: x["pasa"] for x in falla["pruebas"]} == {"E8": False, "E9": True} and falla["evidencia"] == "asociacion" and "bajo" not in falla


@pytest.mark.parametrize("antes, hoy, queda", [
    ("efecto", "asociacion", "asociacion"), ("asociacion", "no-se-ve", "no-se-ve"), ("no-se-ve", "no-se-ve", "no-se-ve"), (None, "asociacion", "asociacion"), ("asociacion", "efecto", "efecto"),
    ("no-se-ve", "asociacion", "sin-dato"), ("sin-dato", "no-se-ve", "sin-dato"), ("sin-dato", "asociacion", "sin-dato"),
])
def test_una_palabra_baja_sola_y_ninguna_sube_sola(antes, hoy, queda):
    sale = entrega.nunca_sube({"id": "a>b", "signo": 1, "evidencia": hoy, "frase": "algo", "efecto": {"valor": 3}, "curva": [1]}, antes)
    assert sale["evidencia"] == queda and ("efecto" in sale) == (queda == hoy)
    assert queda == hoy or (sale["id"] == "a>b" and f"Salió «{hoy}» y antes era «{antes}»" in sale["motivo"] and not {"frase", "curva"} & set(sale))


def test_sin_frase_escrita_no_se_publica_ni_la_primera_vez():
    assert entrega.nunca_sube({"id": "a>b", "evidencia": "asociacion", "frase": "", "efecto": {}}, None)["evidencia"] == "sin-dato"
    assert entrega.nunca_sube({"id": "a>b", "evidencia": "sin-dato", "motivo": "m"}, "sin-dato") == {"id": "a>b", "evidencia": "sin-dato", "motivo": "m"}


def test_sin_firma_se_queda_en_lo_que_salio_aqui():
    sale = entrega.con_firma(MEDIDO, BUENO._replace(corregido=False), None, HOY)
    assert sale["evidencia"] == "asociacion" and "firma" not in sale and sale["pruebas"] == [{"id": "E9", "que": "corregido por 15 hipótesis", "pasa": False}]


@pytest.fixture
def entregado(monkeypatch, tmp_path):
    return _entrega(monkeypatch, tmp_path)


def _entrega(monkeypatch, tmp_path, **otros):
    """Con cifras inventadas: lo del mayorista al puesto va junto, y la lluvia no se ve."""
    semanas, n, curva = enlaces.muestra().semanas, len(entrega.NOMBRES), {h: 1.0 for h in range(13)}
    vacio = juicio.Encargo(lp.Panel(np.zeros((semanas, n)), np.zeros((semanas, n, 2)), None, (), np.arange(n)), {}, 1, None, [juicio.Episodio(0, 1, (0,))], {}, {}, None, [])
    baja = vacio._replace(signo=-1)
    monkeypatch.setattr(enlaces, "saltos", lambda *a: {"papa": [juicio.Episodio(3, 3, (0,))], "limon": [juicio.Episodio(0, 1, (2,))]})
    lluvia = {a: {"parte": 50.0, "provincias": ["2403"], "masVisto": 5.0 if a == "tomate" else 40.0, "nuncaVisto": True, "hasta": "2026-12-27"} for a in entrega.NOMBRES}
    hallados = {"alzas": (vacio, _hallazgo(1.0, 0.3, curva, 0.001)), "bajas": (vacio, _hallazgo(1.1, 0.5, curva, 0.001)),
                "toneladas": (baja, _hallazgo(-0.6, 11.0, curva)), "precio": (vacio, _hallazgo(0.1, 17.0, curva)), "ruta": (baja, _hallazgo(-6.0, 9.0, curva)), "cortes": (baja._replace(nombres=["papa de 1201"]), _hallazgo(-12.1, 22.94, curva))}
    hallados.update({k: (hallados[k][0], h) for k, h in otros.items()})
    monkeypatch.setattr(entrega, "hasta", lambda *a: None)
    return entrega.arma(tmp_path, hallados, lluvia, {}, HOY)["enlaces"]


def _revisa(tmp_path, cuales):
    """Lo que dice la revisión de la página de un documento con solo esos vínculos."""
    from enso.cadenas import documento
    nodo = {"lugar": "lima-mayor", "unidad": "u", "grupo": "clima", "hoy": {"valor": None, "motivo": "prueba"}, "normal": None, "serie": [], "fuente": None, "maxDias": None}
    nodos = [{**nodo, "id": i, "nombre": i} for i in sorted({x for e in cuales for x in (e["de"], e["a"])})]
    vacias = {k: [] for k in documento.MISMO}
    doc = {"schema": documento.ESQUEMA, "demo": True, "examen": None, "generado": "2027-01-01T00:00:00Z", "datosHasta": "2026-12-27", **vacias, "nodos": nodos, "enlaces": cuales}
    (tmp_path / "doc.json").write_text(json.dumps(doc), encoding="utf-8")
    return documento.revisa(tmp_path / "doc.json")


def test_lo_entregado_pasa_la_revision_de_la_pagina(entregado, tmp_path):
    """De a uno: que dos vínculos unan lo mismo, uno por sentido, lo decide el documento que los junta."""
    assert [_revisa(tmp_path, [e]) for e in entregado] == [""] * 17
    assert [e["evidencia"] for e in entregado] == ["asociacion"] * 2 + (["no-se-ve"] * 3 + ["sin-dato", "no-se-ve"]) * 2 + ["no-se-ve"] * 5 and len({e["id"] for e in entregado}) == 17


def test_la_revision_detiene_un_no_se_ve_con_un_rango_que_ya_no_toca_el_cero(entregado, tmp_path):
    e = entregado[2]
    assert _revisa(tmp_path, [{**e, "efecto": {**e["efecto"], "ls95": -0.1, "ls80": -0.2}}]).startswith("K4")


def test_las_alzas_y_las_bajas_van_aparte_y_ninguna_presume_de_pasar_mejor(entregado):
    assert [e["sentido"] for e in entregado[:2]] == ["alza", "baja"] and all(e["frase"].endswith(entrega.IGUALES) and e["signo"] == 1 for e in entregado[:2])
    assert [(x["desde"], x["que"]) for x in entregado[0]["casos"]] == [("2019-01-07", ["limón"]), ("2019-01-28", ["papa"])]
    assert "cerca de S/ 1 en el puesto" in entregado[0]["frase"] and "S/ 1,1" in entregado[1]["frase"]


def _vinculo(entregado, ident):
    return next(e for e in entregado if e["id"] == ident)


def test_cada_alimento_dice_cuanto_esta_expuesto_hoy(entregado):
    hoy_ = _vinculo(entregado, "lluvia>abasto-limon")["hoy"]
    assert (hoy_["parte"], hoy_["masVisto"], hoy_["nuncaVisto"], hoy_["hasta"]) == (50, 40, True, "2026-12-27")


def test_de_la_lluvia_no_se_dice_hasta_cuanto_y_como_se_midio_va_en_la_nota(entregado):
    """Las dos fuentes de lluvia coinciden poco: el borde del rango haría creer que se sabe lo más que podría caer."""
    for ident, puede in (("lluvia>abasto-limon", "Puede haber una caída y no notarse"), ("lluvia>precio-limon", "Puede haber un alza y no notarse")):
        limon = _vinculo(entregado, ident)
        assert limon["frase"].endswith(puede) and "%" not in limon["frase"] and "comoMucho" not in limon
        assert "cinco alimentos" not in limon["frase"] and "cinco alimentos" in limon["nota"] and "fuentes de lluvia" in limon["nota"]


def test_los_episodios_de_lo_que_llega_se_cuentan_desde_2012_y_los_del_precio_desde_2019(entregado):
    """La semana cero de cada panel es otra: con la del otro, un caso de 2013 saldría en 2019."""
    llega, precio = (_vinculo(entregado, f"lluvia>{x}-papa")["casos"][0]["desde"] for x in ("abasto", "precio"))
    assert llega == "2012-09-10" and precio == "2019-01-07"


def test_un_corte_habla_de_lo_que_manda_un_origen_y_no_de_lo_que_pierde_lima(entregado):
    papa = _vinculo(entregado, "vias>abasto-papa")
    assert "lo que manda de papa a Lima" in papa["frase"] and "menos de 35 %" in papa["frase"] and papa["efecto"]["unidad"] == "% de lo que suele mandar ese origen"
    assert papa["casos"][0]["que"] == ["papa de 1201"]


def test_donde_casi_nunca_llueve_no_se_dice_que_no_se_ve(entregado):
    """El tomate nunca tuvo 10 % de su oferta bajo lluvia dañina: «no se ve» haría creer que se miró."""
    tomate = next(e for e in entregado if e["id"] == "lluvia>abasto-tomate")
    assert tomate["evidencia"] == "sin-dato" and "efecto" not in tomate and "No se puede medir" in tomate["motivo"] and "frase" not in tomate


def test_si_cambia_lo_que_se_ve_la_entrega_sigue_en_pie_y_no_dice_lo_de_antes(monkeypatch, tmp_path):
    """Las bajas dejan de verse y la lluvia empieza a verse: lo primero se dice y lo segundo queda sin frase, para que no se publique solo."""
    bajas, lluvia = _entrega(monkeypatch, tmp_path, bajas=_hallazgo(0.2, 0.5, {0: 0.1}), toneladas=_hallazgo(-30.0, 5.0, {0: -30.0}))[1:3]
    assert bajas["evidencia"] == "no-se-ve" and "no se ve que el puesto siga a las bajas" in bajas["frase"] and _revisa(tmp_path, [bajas]) == ""
    assert lluvia["evidencia"] == "asociacion" and lluvia["frase"] == "" and entrega.nunca_sube(lluvia, None)["evidencia"] == "sin-dato"


def test_la_frase_de_un_efecto_firmado_tambien_pasa(monkeypatch):
    """Una frase con causa solo la puede llevar lo que se firmó."""
    for _, _, frases in entrega.LADOS.values():
        assert set(frases) == {"asociacion", "efecto"} and "suele" in frases["asociacion"] and "suele" not in frases["efecto"]
