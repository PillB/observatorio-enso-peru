"""La lluvia en el campo y en el camino, y cómo se entrega lo medido. Todo con lluvias, provincias y toneladas inventadas."""

from __future__ import annotations

import gzip
import json
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import efectos as juicio  # noqa: E402
from enso.cadenas import efectos_azar as azar  # noqa: E402
from enso.cadenas import efectos_enlaces as enlaces  # noqa: E402
from enso.cadenas import efectos_entrega as entrega  # noqa: E402
from enso.cadenas import efectos_lluvia as campo  # noqa: E402
from enso.cadenas import efectos_lp as lp  # noqa: E402
from enso.cadenas import efectos_ruta as ruta  # noqa: E402
from enso.cadenas.pronostico_panel import semana_de  # noqa: E402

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


def _lluvias(fuente, desde, ultima):
    """Milímetros inventados por semana hasta el 21 de diciembre de 2026. ``ultima``: los de esa semana, si se dan."""
    lunes = [desde + timedelta(days=7 * k) for k in range((date(2026, 12, 21) - desde).days // 7 + 1)]
    mm = {p: [1 + (k * (7 + j)) % 40 for k in range(len(lunes))] for j, p in enumerate(MANDAN)}
    for p, v in zip(MANDAN, ultima):
        mm[p][-1] = v
    return [(f"lluvia.total.{fuente}-papa", p, x, mm[p][k]) for p in MANDAN for k, x in enumerate(lunes)]


def _carpeta(d, ultima_mm):
    """Dos provincias de papa. En diciembre la primera manda 30 de cada 100 toneladas de Lima y la segunda 20; el mes de una semana es el de su jueves.
    En la última semana el satélite da ``ultima_mm``."""
    dias = [LUNES + timedelta(days=k) for k in range(7 * 364)]
    _escribe(d / "siea-origen.csv.gz", [("origen.papa", p, x, MANDAN[p][(x + timedelta(days=3 - x.weekday())).month != 12]) for x in dias for p in MANDAN])
    _escribe(d / "siea-ingreso.csv.gz", [("ingreso.papa", "lima-mayor", x, 100) for x in dias])
    _escribe(d / "clima-lluvia-pisco-alimento.csv.gz", _lluvias("pisco", date(1990, 1, 1), ()))
    _escribe(d / "clima-lluvia-imerg-alimento.csv.gz", _lluvias("imerg", date(2000, 1, 3), ultima_mm))
    (d / "clima-provincias-servibles.csv").write_text("alimento,lugar,pisco\npapa,0101,sirve\npapa,0201,duda\npapa,0301,no\n", encoding="utf-8")
    (d / "clima-umbral-dano.csv").write_text("alimento,lugar,mm_bajo,mm_medio,mm_alto\npapa,0101,20,30,38\npapa,0201,20,30,38\n", encoding="utf-8")


@pytest.mark.parametrize("mm,parte,cuales", [((90, 1), 0.30, ("0101",)), ((90, 90), 0.50, ("0101", "0201")), ((1, 1), 0.0, ())])
def test_lo_expuesto_hoy_es_lo_que_suele_mandar_en_ese_mes_cada_lugar_con_lluvia_danina(tmp_path, mm, parte, cuales):
    _carpeta(tmp_path, mm)
    ahora = campo.expuesto_en(tmp_path, "papa", date(2026, 12, 21))
    assert ahora.parte == pytest.approx(parte) and ahora.lugares == cuales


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


def test_los_repartos_se_guardan_y_no_se_repiten(tmp_path, monkeypatch):
    veces = []
    z = azar.Azar(("a", "b"), np.arange(6.0).reshape(3, 2), np.ones((3, 2)))
    monkeypatch.setitem(entrega.PREGUNTAS, "x", entrega.Pregunta(lambda d: veces.append(d) or z, None, "a"))
    uno, otro = entrega.azar("datos", tmp_path, "x"), entrega.azar("datos", tmp_path, "x")
    assert veces == ["datos"] and uno.medidas == otro.medidas == ("a", "b") and otro.valor.tolist() == z.valor.tolist() and otro.error.tolist() == z.error.tolist()


FIRMA = {"evidencia": "efecto", "firma": "quien valida", "vence": "2027-06-30", "cifra": {"valor": 1.12, "li95": 0.58, "anios": "2019-2026"}, "sin2026": {"valor": 1.13}, "prueba2026": {"valor": 0.82, "responde": "pasa"}}
MEDIDO = {"evidencia": "asociacion", "efecto": {"valor": 1.13, "li95": 0.59, "por": "cada sol"}, "pruebas": []}


def test_la_firma_vale_para_la_cifra_que_se_firmo_y_para_lo_que_paso_sus_pruebas():
    bueno = entrega.Dicho("asociacion", True, True)
    sale = entrega.con_firma(MEDIDO, bueno, FIRMA)
    assert (sale["evidencia"], sale["firma"], sale["vence"]) == ("efecto", "quien valida", "2027-06-30") and {x["id"]: x["pasa"] for x in sale["pruebas"]} == {"E8": True, "E9": True}
    assert sale["efecto"] == {"valor": 1.12, "li95": 0.58, "anios": "2019-2026", "por": "cada sol"}  # se publica la cifra firmada, con todos los años
    with pytest.raises(ValueError, match="otra vez"):
        entrega.con_firma({**MEDIDO, "efecto": {"valor": 1.30}}, bueno, FIRMA)
    with pytest.raises(ValueError, match="otra vez"):
        entrega.con_firma(MEDIDO, bueno._replace(candidato=False), FIRMA)
    falla = entrega.con_firma(MEDIDO, bueno, {**FIRMA, "evidencia": "asociacion", "prueba2026": {"valor": 0, "responde": "falla"}})
    assert {x["id"]: x["pasa"] for x in falla["pruebas"]} == {"E8": False, "E9": True} and falla["evidencia"] == "asociacion"


def test_sin_firma_se_queda_en_lo_que_salio_aqui():
    sale = entrega.con_firma(MEDIDO, entrega.Dicho("asociacion", True, False), None)
    assert sale["evidencia"] == "asociacion" and "firma" not in sale and sale["pruebas"] == [{"id": "E9", "que": "corregido por 8 hipótesis", "pasa": False}]


@pytest.fixture
def entregado(monkeypatch, tmp_path):
    """Con cifras inventadas: lo del mayorista al puesto va junto, y la lluvia no se ve."""
    semanas, n, curva = enlaces.muestra().semanas, len(entrega.NOMBRES), {h: 1.0 for h in range(13)}
    vacio = juicio.Encargo(lp.Panel(np.zeros((semanas, n)), np.full((semanas, n, 2), 0.4) * (np.arange(n) != 3)[:, None], None, (), np.arange(n)), {}, 1, None, [juicio.Episodio(0, 1, (0,))], {}, {}, None, [])
    baja = vacio._replace(signo=-1)
    monkeypatch.setattr(enlaces, "saltos", lambda *a: {"papa": [juicio.Episodio(3, 3, (0,))], "limon": [juicio.Episodio(0, 1, (2,))]})
    monkeypatch.setattr(campo, "expuesto_en", lambda d, a, s: campo.Ahora(0.5, ("2403",)))
    hallados = {"alzas": (vacio, _hallazgo(1.0, 0.3, curva, 0.001)), "bajas": (vacio, _hallazgo(1.1, 0.5, curva, 0.001)),
                "toneladas": (baja, _hallazgo(-0.6, 11.0, curva)), "precio": (vacio, _hallazgo(0.1, 17.0, curva)), "ruta": (baja, _hallazgo(-6.0, 9.0, curva))}
    return entrega.arma(tmp_path, hallados, date(2026, 12, 21))["enlaces"]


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
    assert [_revisa(tmp_path, [e]) for e in entregado] == [""] * 12
    assert [e["evidencia"] for e in entregado] == ["asociacion"] * 2 + (["no-se-ve"] * 3 + ["sin-dato", "no-se-ve"]) * 2 and len({e["id"] for e in entregado}) == 12


def test_la_revision_detiene_un_no_se_ve_con_un_rango_que_ya_no_toca_el_cero(entregado, tmp_path):
    e = entregado[2]
    assert _revisa(tmp_path, [{**e, "efecto": {**e["efecto"], "ls95": -0.1, "ls80": -0.2}}]).startswith("K4")


def test_las_alzas_y_las_bajas_van_aparte_y_ninguna_presume_de_pasar_mejor(entregado):
    assert [e["sentido"] for e in entregado[:2]] == ["alza", "baja"] and all(e["frase"].endswith(entrega.IGUALES) and e["signo"] == 1 for e in entregado[:2])
    assert [(x["desde"], x["que"]) for x in entregado[0]["casos"]] == [("2019-01-07", ["limón"]), ("2019-01-28", ["papa"])]
    assert "cerca de S/ 1 en el puesto" in entregado[0]["frase"] and "S/ 1,1" in entregado[1]["frase"]


def test_cada_alimento_dice_cuanto_esta_expuesto_hoy_y_lo_mas_que_podria_ser(entregado):
    limon = next(e for e in entregado if e["id"] == "lluvia>abasto-limon")
    assert limon["hoy"]["parte"] == 50 and limon["hoy"]["masVisto"] == 40 and limon["hoy"]["nuncaVisto"] and limon["hoy"]["hasta"] == "2026-12-27"
    assert limon["comoMucho"] == 12 and "12 % menos" in limon["frase"]


def test_donde_casi_nunca_llueve_no_se_dice_que_no_se_ve(entregado):
    """El tomate nunca tuvo 10 % de su oferta bajo lluvia dañina: «no se ve» haría creer que se miró."""
    tomate = next(e for e in entregado if e["id"] == "lluvia>abasto-tomate")
    assert tomate["evidencia"] == "sin-dato" and "efecto" not in tomate and "No se puede medir" in tomate["motivo"] and "frase" not in tomate


def test_la_frase_de_un_efecto_firmado_tambien_pasa(monkeypatch):
    """Una frase con causa solo la puede llevar lo que se firmó."""
    for _, _, frases in entrega.LADOS.values():
        assert set(frases) == {"asociacion", "efecto"} and "suele" in frases["asociacion"] and "suele" not in frases["efecto"]
