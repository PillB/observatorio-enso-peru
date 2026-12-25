"""Dengue por distrito: la lectura de la sala diaria, el modelo, las dos listas y la comprobación.

``fixtures/tablero/dengue/sala-2026-12-24.json.gz`` es lo que respondió la sala del CDC el 24 de diciembre de 2026, con un
cambio: cada casilla de 1 a 4 casos vale 5 y los totales están rehechos, porque el tablero no da esos números. Las cifras
que se comparan a mano salen del Excel que baja el botón de la misma página.

Cada prueba dice qué cambio del código la hace fallar.
"""

from __future__ import annotations

import contextlib
import copy
import gzip
import itertools
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from enso.tablero import den_aciertos, den_lista, den_modelo as dm, den_sala, dengue
from enso.tablero.den_lista import Anio, periodo, ultima, ventana
from enso.tablero.ext_base import FuenteCaida

SALA = json.loads(gzip.decompress((Path(__file__).parent / "fixtures/tablero/dengue/sala-2026-12-24.json.gz").read_bytes()))
CODIGOS = [d.codigo for d in dm.distritos()]
AHORA = datetime(2026, 12, 25, 3, 0, tzinfo=timezone.utc)


def crudo(sala: dict) -> bytes:
    return json.dumps(sala, ensure_ascii=False).encode()


@pytest.fixture(scope="module")
def lectura():
    return den_sala.matriz(crudo(SALA))


@pytest.fixture
def sala():
    return copy.deepcopy(SALA)


def cambia(sala: dict, tabla: str, distrito: str, semana: int, suma: int) -> None:
    d = sala["tablas"][tabla]["datos"]
    d[str(semana)][d["Distrito"].index(distrito)] += suma


# --- La sala: convertir y comprobar --------------------------------------------------------------------------------------

@pytest.mark.parametrize("codigo, casos", [
    ("200114", [199, 159, 214, 191, 215, 73]), ("200601", [136, 214, 265, 397, 333, 51]), ("200104", [313, 363, 422, 403, 386, 31])])
def test_cifras_del_excel_de_la_sala(lectura, codigo, casos):
    """SE 46 a 51 de Tambo Grande, Sullana y Castilla. Falla si se corre una semana o se confunde un distrito."""
    assert (lectura.corte, lectura.anio, len(lectura.pais)) == (date(2026, 12, 24), 2026, 51)
    assert lectura.casos[codigo][45:] == casos


def test_dos_distritos_con_el_mismo_nombre_no_se_juntan(lectura):
    """Salitral de Morropón y Salitral de Sullana. Falla si se toma la fila del departamento, que los suma: 99 casos en la SE 50."""
    uno, otro = lectura.casos["200406"][49], lectura.casos["200608"][49]
    junto = SALA["tablas"]["PIURA"]["datos"]
    assert uno and otro and uno + otro == junto["50"][junto["Distrito"].index("SALITRAL")]


def test_si_los_homonimos_no_suman_lo_junto_no_se_reparten(sala):
    """Falla si se publican dos cifras que no dan la del departamento."""
    cambia(sala, "PIURA - Sullana", "SALITRAL", 50, 40)
    m = den_sala.matriz(crudo(sala))
    assert [a["codigo"] for a in m.avisos] == ["den-sin-codigo"] and "dos distritos con ese nombre" in m.avisos[0]["texto"]
    assert not {"200406", "200608"} & set(m.casos)


def test_un_distrito_recien_creado_vuelve_al_de_su_historia(lectura):
    """Santa Rosa de Loreto salió de Yavarí. Falla si se publica con un código que la serie de casos no tiene."""
    assert "160405" not in lectura.casos and sum(lectura.casos["160403"]) >= 50
    assert set(lectura.casos) <= set(CODIGOS)


def test_una_suma_que_no_cuadra_se_rechaza(sala):
    """Falla si se quita la comparación con la tabla nacional."""
    cambia(sala, "LIMA", "COMAS", 50, 3000)
    with pytest.raises(FuenteCaida, match="no suman.*LIMA"):
        den_sala.matriz(crudo(sala))


def test_una_diferencia_chica_se_avisa_y_no_tumba_la_lectura(sala):
    cambia(sala, "LIMA", "COMAS", 50, 7)
    m = den_sala.matriz(crudo(sala))
    assert [(a["codigo"], "7 casos" in a["texto"]) for a in m.avisos] == [("den-suma", True)]


def test_un_distrito_que_no_se_reconoce_se_avisa_con_su_nombre(sala):
    """Falla si el nombre se busca por parecido o si el hueco se calla."""
    d = sala["tablas"]["PUNO"]["datos"]
    casos = sum(d[s][0] for s in d if s.isdigit())
    d["Distrito"][0] = "NUEVA JULIACA"
    avisos = den_sala.matriz(crudo(sala)).avisos
    assert [a["codigo"] for a in avisos] == ["den-sin-codigo"]
    assert "NUEVA JULIACA (PUNO)" in avisos[0]["texto"] and f"({casos} casos en el año)" in avisos[0]["texto"]


def test_si_lo_que_no_se_reconoce_pesa_se_rechaza(sala):
    d = sala["tablas"]["LIMA"]["datos"]["Distrito"]
    d[d.index("COMAS")] = "COMAS NORTE"
    with pytest.raises(FuenteCaida, match="COMAS NORTE"):
        den_sala.matriz(crudo(sala))


def _sin_semana(s):
    del s["tablas"]["TODOS"]["datos"]["20"]


def _otro_anio(s):
    s["tablas"]["PIURA"]["titulo"] = s["tablas"]["PIURA"]["titulo"].replace("2026", "2025")


def _texto(s):
    s["tablas"]["PIURA"]["datos"]["50"][0] = "215"


def _vacia(s):
    s["tablas"]["TODOS"]["datos"]["Departamento"] = []


@pytest.mark.parametrize("dano, motivo", [(_sin_semana, "no son seguidas"), (_otro_anio, "años distintos"),
                                          (_texto, "no trae un número"), (_vacia, "llegó vacía")])
def test_una_tabla_que_cambio_de_forma_se_rechaza(sala, dano, motivo):
    dano(sala)
    with pytest.raises(FuenteCaida, match=motivo):
        den_sala.matriz(crudo(sala))


# --- La sala: el diálogo --------------------------------------------------------------------------------------------------

class Respuesta:
    status_code, request = 200, None

    def __init__(self, text):
        self.text = text

    def iter_bytes(self):
        yield self.text.encode()


class Aplicacion:
    """La sala de mentira: contesta a cada «Consultar» con la tabla del lugar elegido, como la real."""

    deadline = max_seconds = None

    def __init__(self, sala, tarde=()):
        self.sala, self.tarde, self.client = sala, list(tarde), self
        self.elegido, self.cola, self.pedidos = {}, ["o"], []

    def get(self, urls, archive):
        return Respuesta("<span>Corte diario: 24-12-2026</span>")

    def stream(self, _metodo, url, content="", **_):
        if url.endswith("/xhr_send"):
            self._recibe(json.loads(content)[0])
            return contextlib.nullcontext(Respuesta(""))
        return contextlib.nullcontext(Respuesta(self.cola.pop(0) if self.cola else "h"))

    def _recibe(self, mensaje: str) -> None:
        canal, _, resto = mensaje.partition("|m|")
        datos = json.loads(resto)["data"] if resto else {}
        self.elegido.update({k: v for k, v in datos.items() if k.startswith("tab-sel_")})
        if "tab-run:shiny.action" in datos:
            lugar = [v for k in ("tab-sel_dep", "tab-sel_prov") if (v := self.elegido[k]) not in ("TODOS", "TODAS")]
            self.pedidos.append(" - ".join(lugar) or "TODOS")
            self.cola += [*self.tarde, self._tabla(self.pedidos[-1])]

    def _tabla(self, lugar: str) -> str:
        t = next((t for k, t in self.sala["tablas"].items() if den_sala._en_mayusculas(k) == lugar), None)
        if t is None:
            titulo = f"Casos de dengue según semana epidemiológica - {lugar}, 2026*"
            return _msg({den_sala.TITULO: titulo}, {den_sala.TABLA: {"message": "No se presentan casos en la selección actual."}})
        return _msg({den_sala.TITULO: t["titulo"], den_sala.TABLA: {"x": {"tag": {"attribs": {"data": t["datos"]}}}}})


def _msg(valores: dict, errores=()) -> str:
    return "a" + json.dumps(["0|m|" + json.dumps({"values": valores, "errors": dict(errores)})])


def _con_reloj():
    """Una sesión cuyo reloj avanza 50 ms cada vez que se mira: la espera se agota sin esperar de verdad."""
    reloj = itertools.count(0, 0.05)
    return lambda fetcher: den_sala.Sala(fetcher, reloj=lambda: next(reloj))


def test_el_dialogo_entero_llega_a_la_misma_lectura(lectura):
    """Pide el país, sus departamentos con casos y las provincias de los homónimos. Falla si se salta una de esas provincias."""
    app = Aplicacion(SALA)
    leido = den_sala.matriz(den_sala.lee(app, _con_reloj()))
    assert leido == lectura
    assert {"PIURA - MORROPON", "PIURA - SULLANA", "LIMA - CAÑETE"} <= set(app.pedidos) and "TACNA" not in app.pedidos


def test_una_provincia_sin_casos_es_una_tabla_vacia(sala):
    """La sala contesta con un error, no con una tabla. Falla si se espera la tabla hasta agotar el tiempo."""
    huaylas = next(k for k in sala["tablas"] if k == "ANCASH - Huaylas")
    quitados = sala["tablas"].pop(huaylas)["datos"]
    for s in [s for s in quitados if s.isdigit()]:
        if "HUALLANCA" in quitados["Distrito"]:
            n = quitados[s][quitados["Distrito"].index("HUALLANCA")]
            cambia(sala, "ANCASH", "HUALLANCA", int(s), -n)
            nac = sala["tablas"]["TODOS"]["datos"]
            nac[s][nac["Departamento"].index("ANCASH")] -= n
    assert den_sala.matriz(den_sala.lee(Aplicacion(sala), _con_reloj())).avisos == []


def test_la_tabla_atrasada_de_otro_lugar_no_se_toma(lectura):
    """Falla si se acepta lo primero que llega sin mirar su título."""
    otra = _msg({den_sala.TITULO: "Casos de dengue según semana epidemiológica - TACNA, 2026*",
                 den_sala.TABLA: {"x": {"tag": {"attribs": {"data": {"Distrito": ["TACNA"], "50": [9999]}}}}}})
    assert den_sala.matriz(den_sala.lee(Aplicacion(SALA, tarde=[otra]), _con_reloj())) == lectura


def test_una_sala_muda_o_sin_corte_es_una_fuente_caida():
    app = Aplicacion(SALA)
    app._tabla = lambda _lugar: "h"
    with pytest.raises(FuenteCaida, match="no llegó la tabla de Perú"):
        den_sala.lee(app, _con_reloj())
    app.get = lambda urls, archive: Respuesta("<html></html>")
    with pytest.raises(FuenteCaida, match="corte diario"):
        den_sala.lee(app, _con_reloj())


# --- El modelo ------------------------------------------------------------------------------------------------------------

def test_la_probabilidad_de_un_brote_es_la_de_la_binomial_negativa():
    """Valores de referencia de ``scipy.stats.nbinom.sf(29, k, k / (k + mu))``. Falla si se cuenta 30 como «menos de 30»."""
    for mu, k, espera in ((30, 1.0, 0.373927), (10, 0.5, 0.088403), (5, 2.0, 0.000395), (30, 1e6, 0.524282)):
        assert dm.llega_a(30, mu, k) == pytest.approx(espera, abs=1e-6)


def test_la_aptitud_termica_en_sus_bordes():
    """0 en 17,8 °C y en 34,6 °C, 1 en 29 °C y máximo cerca de 30 °C. Falla si se mueve un límite o pasa un valor negativo."""
    assert [dm.aptitud(t) for t in (5, 17.8, 34.6, 40)] == [0, 0, 0, 0]
    assert dm.aptitud(29) == 1 and 29 < max(range(15, 38), key=dm.aptitud) <= 30
    assert 0 < dm.aptitud(17.9) < 0.02


def test_los_vecinos_son_los_de_menos_de_60_km():
    """Contra la cuenta directa de todos los pares. Falla si el recorrido por latitud corta antes de tiempo."""
    lugares = dm.distritos()[::7]
    directo = {(i, j) for i, j in itertools.permutations(range(len(lugares)), 2) if dm.distancia_km(lugares[i], lugares[j]) < 60}
    assert {(i, j) for i, v in enumerate(dm.vecinos(lugares)) for j, _ in v} == directo


def test_la_distancia_entre_piura_y_lima():
    """Unos 850 km en línea recta. Falla si se confunde latitud con longitud o si falta el coseno."""
    d = {x.codigo: x for x in dm.distritos()}
    assert dm.distancia_km(d["200101"], d["150101"]) == pytest.approx(850, abs=20)


def _tres():
    calor = (27.0, 0, 0, 0, 0)
    return [dm.Distrito("200101", -5.0, -80.0, 100_000, 1.0, calor), dm.Distrito("200102", -5.1, -80.0, 50_000, 0.0, calor),
            dm.Distrito("230101", -18.0, -70.0, 100_000, 0.0, calor)]


def test_los_rasgos_de_un_caso_hecho_a_mano():
    """El vecino aporta su tasa por la población propia. Falla si se cuenta al distrito como vecino de sí mismo."""
    d = _tres()
    casos = [[0] * 8 + [10, 10, 20, 20], [0] * 12, [0] * 12]
    a, b, lejos = dm.rasgos(casos, 50, d, dm.vecinos(d))
    assert (a.ult2, a.ult4, a.ult12, a.antes4) == (40, 60, 60, 0)
    assert a.fuentes[:5] == pytest.approx((80, 60, 20, 0, 100_000 * 60 / 150_000))
    assert b.fuentes[3] == pytest.approx(50_000 * 60 / 100_000)  # la tasa del vecino, 60 por 100 000, en 50 000 personas
    assert lejos.fuentes[3] == lejos.fuentes[4] == 0
    assert a.propio[0] == pytest.approx(math.log(81 / 61))       # ritmo entero: tiene más de 20 casos


def test_lo_esperado_sube_con_los_casos_y_con_los_vecinos():
    """Falla si un coeficiente cambia de lado o si los aportes no suman el total."""
    d, m = _tres(), dm.modelo()

    def espera(propios, vecinos):
        return m.espera(dm.rasgos([[propios] * 12, [vecinos] * 12, [0] * 12], 50, d, dm.vecinos(d))[0])
    nada, uno, varios, rodeado = espera(0, 0), espera(1, 0), espera(20, 0), espera(1, 40)
    assert nada.casos < uno.casos < varios.casos and uno.casos < rodeado.casos and uno.p_brote < rodeado.p_brote
    assert sum(varios.aportes) == pytest.approx(varios.casos, abs=1e-3)


def test_el_frio_frena_la_entrada():
    d = [x._replace(temperatura=(12.0, 0, 0, 0, 0)) for x in _tres()]
    casos = [[0] * 12, [40] * 12, [0] * 12]
    frio = dm.modelo().espera(dm.rasgos(casos, 50, d, dm.vecinos(d))[0]).casos
    assert frio < 0.6 * dm.modelo().espera(dm.rasgos(casos, 50, _tres(), dm.vecinos(d))[0]).casos


def test_la_base_tiene_a_todo_el_pais():
    """El total del censo es el de la fila TOTAL de la tabla del INEI. Falla si se pierde o se repite un distrito."""
    base = dm.base()["distritos"]
    assert len(base) == 1891 and sum(b["poblacion"] for b in base.values()) == 32_706_028
    partes = [b[k] for b in base.values() for k in ("guarda", "sinRed", "cisterna", "noDiario", "pocasHoras")]
    assert 0 <= min(partes) and max(partes) <= 100


def test_la_temperatura_habitual_de_enero_distingue_puna_costa_y_selva():
    """Cerro de Pasco, Lima, Iquitos y Piura. Falla si las columnas de temperatura se cruzan entre distritos."""
    lugares = {d.codigo: d for d in dm.distritos()}
    pasco, lima, iquitos, piura = (dm.temperatura(lugares[c], 3) for c in ("190101", "150101", "160101", "200101"))
    assert pasco < 10 < 20 < lima < iquitos and piura > 25


def test_el_modelo_publicado_gana_al_mapa_de_casos_hacia_atras():
    """Un reajuste que no mejore al mapa de casos no se publica. Falla con un ``den_modelo.json`` así."""
    r = dm.ficha()["retroprueba"]
    assert r["origenes"] >= 60 and r["alto"]["50"]["mapa"] < r["alto"]["50"]["modelo"] < r["alto"]["50"]["tope"]
    assert r["diferencia"]["alto50"]["mapa"][1] > 0 and r["diferencia"]["entra50"]["mapa"][1] > 0
    marcados = [b["empezaron"] / b["marcados"] for b in r["probabilidad"]]
    assert marcados == sorted(marcados)


# --- La ventana de semanas ------------------------------------------------------------------------------------------------

def anio(corte: date, semanas: int, casos=None) -> Anio:
    return Anio(corte, semanas, casos or {})


@pytest.mark.parametrize("dia, semana", [(22, 49), (23, 50), (24, 50), (29, 50), (30, 51)])
def test_la_ultima_semana_cerro_hace_cuatro_dias(dia, semana):
    """La SE 50 terminó el sábado 19. Falla con tres días o con cinco."""
    assert ultima({2026: anio(date(2026, 12, dia), 52)}) == (2026, semana)


def test_el_periodo_son_las_cuatro_semanas_completas_que_siguen():
    assert periodo((2026, 50)) == (date(2026, 12, 27), date(2027, 1, 23))


def test_cada_semana_se_completa_segun_los_dias_que_pasaron():
    """El 24 de diciembre la SE 50 tiene 5 días (72 %) y la SE 49, 12 (95,5 %). Falla si se corrige toda la ventana igual."""
    v = ventana({2026: anio(date(2026, 12, 24), 51, {"200101": [191] * 51})}, ["200101", "200104"])
    assert v.casos["200101"][-3:] == pytest.approx([191, 200, 191 / 0.72])
    assert v.casos["200104"] == [0] * 12 and v.avisos == []


def test_enero_usa_el_archivo_del_anio_anterior():
    """La lectura de 2027 trae solo 2027. Una casilla tapada vale 2. Falla si diciembre se toma como cero."""
    viejo = anio(date(2027, 1, 11), 52, {"200101": [30] * 51 + [None]})
    v = ventana({2027: anio(date(2027, 1, 27), 3, {"200101": [40, 41, 42]}), 2026: viejo}, ["200101"])
    assert v.semana == (2027, 3)
    assert v.casos["200101"][-5:] == pytest.approx([30 / 0.98, 2 / 0.89, 40, 41 / 0.945, 42 / 0.64])


def test_una_semana_que_no_se_leyo_cerrada_se_estima_y_se_dice():
    """El CDC pasó a 2027 antes de que cerrara la SE 52. Falla si queda en cero o si no se avisa."""
    viejo = anio(date(2026, 12, 31), 52, {"200101": [30] * 50 + [20, 1]})
    v = ventana({2027: anio(date(2027, 1, 13), 1, {"200101": [70]}), 2026: viejo}, ["200101"])
    esperada = (20 / 0.72 + 70 / 0.64) / 2
    assert v.casos["200101"][-2] == pytest.approx(esperada) and v.vistos["200101"][-2] is None
    assert [a["codigo"] for a in v.avisos] == ["den-semana-hueco"] and "SE 52 de 2026" in v.avisos[0]["texto"]


def test_sin_el_archivo_del_anio_anterior_no_hay_lista():
    """Falla si las semanas que faltan se completan con ceros."""
    with pytest.raises(FuenteCaida, match="faltan semanas anteriores: SE 44 de 2026"):
        ventana({2027: anio(date(2027, 1, 27), 3, {"200101": [40, 41, 42]})}, ["200101"])


@pytest.mark.parametrize("antes, ahora, avisa", [(100, 49, True), (100, 50, False), (99, 0, False)])
def test_un_departamento_que_se_calla_se_avisa(antes, ahora, avisa):
    """Falla si una caída a menos de la mitad pasa por mejora, o si se avisa con pocos casos."""
    casos = {"200101": [0] * 10 + [antes - 40, ahora], "200601": [0] * 10 + [40, 0], "150101": [500] * 12}
    avisos = den_lista.silencios(den_lista.Ventana((2026, 50), casos, {}, []))
    assert [a["texto"].partition(":")[0] for a in avisos] == ["Piura"] * avisa


def test_el_silencio_de_un_departamento_llega_al_documento(lectura, tmp_path):
    """La lectura real, sin la SE 50 de Lambayeque. Falla si el aviso se calcula y no se publica."""
    sin = {c: [n if c[:2] != "14" or i != 49 else 0 for i, n in enumerate(v)] for c, v in lectura.casos.items()}
    avisos = dengue.arma(lectura._replace(casos=sin), tmp_path, AHORA)["avisos"]
    assert [(a["codigo"], a["texto"].partition(":")[0]) for a in avisos] == [("den-silencio", "Lambayeque")]


# --- Las listas -----------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def corrida(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("dengue")
    return dengue.arma(den_sala.matriz(crudo(SALA)), carpeta, AHORA), carpeta


def test_el_24_de_diciembre_lima_va_primero(corrida):
    """En diciembre de 2026 el brote crecía en Lima. El mapa de casos ponía primero a Chiclayo. Falla si se ordena por casos."""
    doc, _ = corrida
    assert {f["provincia"] for f in doc["alto"][:5]} == {"Lima"}
    assert doc["alto"][0]["nombre"] == "San Juan de Lurigancho" and doc["alto"][0]["direccion"] == "sube"
    por_casos = max(doc["alto"], key=lambda f: f["ultimas4"]["casos"])
    assert por_casos["nombre"] == "Chiclayo" and por_casos["direccion"] == "baja"


def test_las_dos_listas_cumplen_su_definicion(corrida, lectura):
    doc, _ = corrida
    esperados = [f["esperado"] for f in doc["alto"]]
    assert len(esperados) == 50 and esperados == sorted(esperados, reverse=True)
    assert 0 < len(doc["entra"]) <= 50 <= doc["entraTotal"]
    assert max(sum(lectura.casos.get(f["codigo"], [0] * 51)[46:50]) for f in doc["entra"]) < 10


def test_cada_fila_dice_por_que_y_entre_que_y_que(corrida):
    doc, _ = corrida
    filas = doc["alto"] + doc["entra"]
    assert all(f["razones"] and f["rango"][0] <= f["esperado"] <= f["rango"][1] for f in filas)
    assert not {f["codigo"] for f in filas} & set(doc["otrosConCasos"])


@pytest.mark.parametrize("codigo, dice", [
    ("200114", "Unas 39 000 viviendas, el 98 %, tienen que guardar agua (sin red 50 %, no todos los días 42 %)."),
    ("150132", "Unas 41 000 viviendas, el 13 %, tienen que guardar agua (sin red 8 %, con cisterna 7 %, no todos los días 4 %)."),
    ("150122", "Casi todas las viviendas reciben agua de red todos los días, más de seis horas.")])
def test_lo_que_dice_el_censo_del_agua(codigo, dice):
    """Tambo Grande, San Juan de Lurigancho (poco porcentaje y muchas viviendas) y Miraflores. Falla si la cisterna se cuenta dos veces, dentro y fuera de «sin red»."""
    assert den_lista.agua(dm.base()["distritos"][codigo]) == dice


def _numeros_de_casos(doc: dict) -> list:
    return [f[k]["casos"] for f in doc["alto"] for k in ("ultimas4", "anteriores4")]


def _chicos():
    """La lectura de la muestra con 40 distritos que vuelven a tener casillas de 1 a 4."""
    m = den_sala.matriz(crudo(SALA))
    casos = {c: list(v) for c, v in m.casos.items()}
    for i, c in enumerate(sorted(casos, key=lambda c: -sum(casos[c][46:50]))[:40]):
        casos[c][46 + i % 4] = 1 + i % 4
    return m._replace(casos=casos)


def test_ningun_archivo_publica_un_conteo_de_1_a_4(tmp_path):
    """Falla si se guarda o se publica una casilla sin tapar."""
    doc = dengue.arma(_chicos(), tmp_path, AHORA)
    casillas = set(itertools.chain(*json.loads((tmp_path / "casos/2026.json").read_text())["casos"].values()))
    assert None in casillas and not casillas & {1, 2, 3, 4}
    assert not set(_numeros_de_casos(doc)) & {1, 2, 3, 4} and any(f["ultimas4"]["oMas"] for f in doc["alto"])


def test_restar_no_revela_lo_que_se_tapo(tmp_path):
    """Dos lecturas que solo difieren en una casilla tapada (1 o 4) publican las mismas cifras de casos. Falla si la suma
    de cuatro semanas incluye la casilla que se ocultó."""
    una, otra = _chicos(), _chicos()
    distrito = next(c for c, v in una.casos.items() if v[46] == 1)
    otra.casos[distrito][46] = 4
    docs = [dengue.arma(m, tmp_path / n, AHORA) for n, m in (("a", una), ("b", otra))]
    cifras = [{f["codigo"]: (f["ultimas4"], f["anteriores4"]) for f in d["alto"]} for d in docs]
    assert distrito in cifras[0] and cifras[0] == cifras[1]
    assert (tmp_path / "a/casos/2026.json").read_text() == (tmp_path / "b/casos/2026.json").read_text()


@pytest.mark.parametrize("razon, dice", [(1.25, "sube"), (1.24, "sin-direccion"), (0.81, "sin-direccion"), (0.8, "baja")])
def test_la_direccion_en_sus_bordes(razon, dice):
    f = den_lista.Fila(None, dm.Rasgos(0, 100.0, 0, 0, (), (), ()), dm.Esperado(100 * razon, 1, (), 0))
    assert den_lista.direccion(f) == dice


@pytest.mark.parametrize("x, dice", [(7.4, 7), (54.6, 55), (1234, 1200), (99.6, 100), (7470, 7500), (0.2, 0)])
def test_lo_esperado_se_da_con_dos_cifras(x, dice):
    assert den_lista.redondo(x) == dice


# --- Sellar y comprobar -----------------------------------------------------------------------------------------------------

def test_la_primera_lista_de_la_semana_no_se_reescribe(corrida, tmp_path):
    """Falla si la corrida del día siguiente, con más datos, reemplaza lo que se dijo primero."""
    m = den_sala.matriz(crudo(SALA))
    dengue.arma(m, tmp_path, AHORA)
    sello = (tmp_path / "emitidos/2026-50.json").read_text()
    dengue.arma(m._replace(corte=date(2026, 12, 28), casos={c: [n * 2 for n in v] for c, v in m.casos.items()}, pais=[n * 2 for n in m.pais]),
                tmp_path, AHORA)
    assert (tmp_path / "emitidos/2026-50.json").read_text() == sello
    assert [p.name for p in (tmp_path / "emitidos").iterdir()] == ["2026-50.json"]


def _sello(**cambios) -> dict:
    return {"semana": [2026, 40], "listas": {"modelo": ["a", "b"], "mapa": ["b"], "mapaDos": ["c"]},
            "inicios": {"modelo": ["c", "d"], "mapa": ["d"], "mapaDos": []}, "conCasos": ["a"], "esperado": {"a": 100.0, "b": 40.0, "c": 3.0}, **cambios}


def test_la_comprobacion_de_un_caso_hecho_a_mano():
    """``a`` ya tenía casos: no cuenta como brote que empieza. Falla si se cuenta, o si el umbral de 30 se mueve."""
    p = den_aciertos.comprueba(_sello(), {"a": 100, "b": 300, "c": 30, "d": 29})
    assert (p.casos, p.captados) == (459, {"modelo": 400, "mapa": 300, "mapaDos": 30, "tope": 459})
    assert (p.inicios, p.encontrados) == (2, {"modelo": 1, "mapa": 0, "mapaDos": 0})  # empezaron b y c; el modelo tenía a c
    assert (p.dentro, p.con_rango) == (1, 2)  # 100 cabe en su rango; 300 no cabe en el de 40


def test_se_comprueba_dos_semanas_despues_de_que_termina():
    """El periodo de la SE 40 es de la SE 42 a la 45, que terminó el 14 de noviembre. Falla si se compara con casos a medio llegar."""
    casos = {"a": [0] * 41 + [1, 2, 3, 4] + [50] * 6}
    assert den_aciertos.ocurrido(_sello(), {2026: anio(date(2026, 11, 27), 47, casos)}) is None
    assert den_aciertos.ocurrido(_sello(), {2026: anio(date(2026, 11, 28), 47, casos)}) == {"a": 10}


def test_un_periodo_que_cruza_el_anio_suma_los_dos():
    viejo, nuevo = anio(date(2027, 1, 11), 52, {"a": [0] * 51 + [7]}), anio(date(2027, 2, 8), 5, {"a": [1, 1, 1, 90, 90]})
    d = _sello(semana=[2026, 50])
    assert den_aciertos.ocurrido(d, {2026: viejo}) is None
    assert den_aciertos.ocurrido(d, {2026: viejo._replace(corte=date(2027, 1, 18)), 2027: nuevo}) == {"a": 10}


@pytest.mark.parametrize("semanas, modelo, codigos", [(5, 0.5, []), (6, 0.5, ["den-peor-que-el-mapa"]), (6, 0.61, [])])
def test_se_avisa_si_el_mapa_de_casos_acierta_mas(semanas, modelo, codigos):
    r = {"comprobadas": semanas, "alto50": {"modelo": modelo, "mapa": 0.6}, "dentroDelRango": 0.8}
    assert [a["codigo"] for a in den_aciertos.juzga(r)] == codigos


def test_noviembre_de_2026_con_lo_que_se_sabia(lectura):
    """Desde la SE 45 y contra lo que pasó en las SE 47 a 50, cuando el brote entró a media Lima. Es una prueba con datos ya
    corregidos, no como se veían ese día. Falla si el modelo deja de mejorar al mapa de casos justo cuando hace falta."""
    v = ventana({2026: Anio(date(2026, 12, 24), 45, {c: n[:45] for c, n in lectura.casos.items()})}, CODIGOS)
    assert v.semana == (2026, 45)
    filas = den_lista.pronostico(v)
    y = {c: sum(n[46:50]) for c, n in lectura.casos.items()}
    p = den_aciertos.comprueba(den_aciertos.emitido(v, filas, date(2026, 11, 20), "x"), y)
    assert p.captados["modelo"] > 1.08 * p.captados["mapa"]
    lima = [f for f in filas if f.distrito.codigo.startswith("1501")]
    assert sum(f.esperado.casos for f in lima) > 3 * sum(f.rasgos.ult4 for f in lima)


# --- La corrida -------------------------------------------------------------------------------------------------------------

def corre(tmp_path, sala: dict, capsys) -> tuple[int, str]:
    (tmp_path / "sala.json").write_bytes(crudo(sala))
    codigo = dengue.main(["--archivo", str(tmp_path / "a"), "--salida", str(tmp_path / "s"), "--sala", str(tmp_path / "sala.json")])
    c = capsys.readouterr()
    return codigo, c.out + c.err


def _escala(sala: dict, corte: str, factor: float) -> dict:
    s = copy.deepcopy(sala)
    s["corte"] = corte
    for t in s["tablas"].values():
        for k in [k for k in t["datos"] if k.isdigit()]:
            t["datos"][k] = [n if n < 500 else int(n * factor) for n in t["datos"][k]]
    return s


def _pais_con(m, factor):
    return m._replace(pais=[int(n * factor) for n in m.pais])


@pytest.mark.parametrize("factor, dia, resultado", [(0.79, 28, "rechazada"), (0.9, 28, ["den-total-baja"]), (0.98, 28, []), (1, 23, "rechazada")])
def test_una_lectura_que_no_es_creible_no_toca_nada(corrida, lectura, tmp_path, factor, dia, resultado):
    """Contra el corte anterior: un total que baja 21 % o un corte más viejo. Falla si el archivo se escribe antes de comparar."""
    dengue.arma(lectura, tmp_path, AHORA)
    antes = {p: p.read_text() for p in tmp_path.rglob("*.json")}
    nueva = _pais_con(lectura, factor)._replace(corte=date(2026, 12, dia))
    if resultado == "rechazada":
        with pytest.raises(dengue.Rechazada):
            dengue.arma(nueva, tmp_path, AHORA)
        assert {p: p.read_text() for p in tmp_path.rglob("*.json")} == antes
    else:
        assert [a["codigo"] for a in dengue.arma(nueva, tmp_path, AHORA)["avisos"]] == resultado


def test_el_archivo_no_guarda_la_semana_que_corre(lectura, tmp_path):
    """Al corte del jueves 24 la SE 51 no ha terminado. Falla si se guarda: con pocos distritos, el total del país descubre las
    casillas tapadas. Y a comienzos de enero, sin ninguna semana cerrada, la lectura del día siguiente se acepta."""
    dengue.arma(lectura, tmp_path, AHORA)
    casos, cortes = (json.loads((tmp_path / n).read_text()) for n in ("casos/2026.json", "cortes.json"))
    assert casos["semanas"] == 50 and {len(v) for v in casos["casos"].values()} == {50}
    assert list(cortes["2026-12-24"]["semanas"])[-1] == "50" and cortes["2026-12-24"]["total"] == sum(lectura.pais[:50])
    enero = lectura._replace(corte=date(2027, 1, 5), anio=2027, pais=[40], casos={"200101": [40]})
    dengue.archiva(tmp_path, enero, cortes)
    assert cortes["2027-01-05"]["total"] == 0 and dengue.compara(enero._replace(corte=date(2027, 1, 6)), cortes) == []


def test_la_corrida_escribe_los_dos_documentos_y_dice_que_hizo(tmp_path, capsys):
    codigo, dicho = corre(tmp_path, SALA, capsys)
    lista, resumen = (json.loads((tmp_path / "s" / n).read_text()) for n in ("lista.json", "resumen.json"))
    assert codigo == 0 and "SE 50: 50 con más casos" in dicho and "0 de 1 semanas comprobadas" in dicho
    assert resumen["alto"]["codigos"] == [f["codigo"] for f in lista["alto"]] and resumen["entra"]["total"] == lista["entraTotal"]
    assert (lista["periodo"], resumen["corte"]) == ({"desde": "2026-12-27", "hasta": "2027-01-23"}, "2026-12-24")


def test_el_resumen_es_corto_y_lleva_los_avisos(tmp_path, capsys):
    """Los avisos del resumen abren la incidencia. Falla si se quedan solo en la lista larga."""
    corre(tmp_path, SALA, capsys)
    assert (tmp_path / "s/resumen.json").stat().st_size < 4000
    viejo = den_sala.aviso("den-modelo-viejo", "Toca reajustarlo.")
    lista = json.loads((tmp_path / "s/lista.json").read_text())
    assert dengue.resumen({**lista, "avisos": [viejo]})["avisos"] == [viejo]


def test_con_la_sala_caida_quedan_los_documentos_de_ayer(tmp_path, sala, capsys):
    """Falla si una lectura dañada sale con código 0 o borra lo publicado."""
    corre(tmp_path, SALA, capsys)
    antes = (tmp_path / "s/lista.json").read_text()
    _sin_semana(sala)
    codigo, dicho = corre(tmp_path, sala, capsys)
    assert codigo == 2 and "::error::den-sala-caida: las semanas" in dicho
    assert (tmp_path / "s/lista.json").read_text() == antes


@pytest.mark.parametrize("hoy, codigos", [(date(2026, 12, 29), []), (date(2026, 12, 30), ["den-corte-viejo"]),
                                          (date(2028, 2, 1), ["den-corte-viejo", "den-modelo-viejo"])])
def test_un_corte_o_un_modelo_viejo_se_avisa(hoy, codigos):
    assert [a["codigo"] for a in dengue._avisos_de_fecha(date(2026, 12, 24), hoy)] == codigos
