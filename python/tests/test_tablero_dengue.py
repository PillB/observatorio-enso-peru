"""Dengue por distrito: la lectura de la sala diaria del CDC. Las listas y el archivo tienen sus propias pruebas.

La muestra y de dónde salen sus cifras: ``dengue_muestra.py``. Cada prueba dice qué cambio del código la hace fallar.
"""

from __future__ import annotations

import contextlib
import copy
import itertools
import json
from datetime import date

import pytest

from dengue_muestra import CODIGOS, SALA, crudo, leida
from enso.tablero import den_sala, dengue
from enso.tablero.ext_base import FuenteCaida


@pytest.fixture(scope="module")
def lectura():
    return leida()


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


def test_si_son_muchos_los_que_no_se_reconocen_se_nombran_diez():
    """Una respuesta rota puede traer miles de nombres. Falla si el aviso no cabe en la incidencia, si se callan los que más casos tienen o si no se dice
    cuántos faltan nombrar."""
    avisos = den_sala._avisa_perdidos([(f"LUGAR {n}", n) for n in range(1, 13)], 10_000)
    assert [a["texto"].partition(":")[0] for a in avisos[:10]] == [f"LUGAR {n}" for n in range(12, 2, -1)]
    assert [a["texto"] for a in avisos[10:]] == ["Otros nombres que no están en la lista de distritos y no entran en el orden: 2."]
    with pytest.raises(FuenteCaida) as e:
        den_sala._avisa_perdidos([("LUGAR", 1)] * 20_000, 100)
    assert str(e.value).count("LUGAR") == 10


def test_en_el_borde_de_los_nombres_y_de_los_casos_que_se_dicen():
    """Con diez nombres no falta ninguno; con once se dice que falta uno. De 1 a 4 casos no se dice cuántos. Falla si se mueve uno de los dos límites."""
    assert [len(den_sala._avisa_perdidos([("X", 1)] * n, 10_000)) for n in (10, 11)] == [10, 11]
    assert ["menos de 5 casos" in den_sala._avisa_perdidos([("X", n)], 10_000)[0]["texto"] for n in (4, 5)] == [True, False]


def test_si_lo_que_no_se_reconoce_pesa_se_rechaza(sala):
    d = sala["tablas"]["LIMA"]["datos"]["Distrito"]
    d[d.index("COMAS")] = "COMAS NORTE"
    with pytest.raises(FuenteCaida, match="COMAS NORTE"):
        den_sala.matriz(crudo(sala))


def _sin_semana(s):
    del s["tablas"]["TODOS"]["datos"]["20"]


def _sin_ninguna(s):
    s["tablas"]["TODOS"]["datos"] = {"Departamento": s["tablas"]["TODOS"]["datos"]["Departamento"]}


def _semana_54(s):
    s["tablas"]["TODOS"]["datos"]["54"] = s["tablas"]["TODOS"]["datos"]["1"]


def _otro_anio(s):
    s["tablas"]["PIURA"]["titulo"] = s["tablas"]["PIURA"]["titulo"].replace("2026", "2025")


def _texto(s):
    s["tablas"]["PIURA"]["datos"]["50"][0] = "215"


def _vacia(s):
    s["tablas"]["TODOS"]["datos"]["Departamento"] = []


@pytest.mark.parametrize("dano, motivo", [(_sin_semana, "no son seguidas"), (_sin_ninguna, "no son seguidas"), (_semana_54, "no son seguidas"), (_otro_anio, "años distintos"),
                                          (_texto, "no trae un número"), (_vacia, "llegó vacía")])
def test_una_tabla_que_cambio_de_forma_se_rechaza(sala, dano, motivo):
    dano(sala)
    with pytest.raises(FuenteCaida, match=motivo):
        den_sala.matriz(crudo(sala))


def test_el_error_de_una_casilla_no_repite_el_nombre_como_vino(sala):
    """Va al registro público de la corrida. Falla si un nombre de la fuente lleva un enlace, una orden o tres mil letras."""
    d = sala["tablas"]["PIURA"]["datos"]
    d["Distrito"][0], d["50"][0] = "\x1b[31m http://a.b " + "Y" * 3000, "215"
    with pytest.raises(FuenteCaida) as e:
        den_sala.matriz(crudo(sala))
    assert len(str(e.value)) < 120 and not {"\x1b", "/", "["} & set(str(e.value))


def _de_semanas(sala: dict, corte: str, anio: int, semanas: int) -> dict:
    """La sala con ese corte, ese año en los títulos y solo sus primeras semanas (o más: las que falten repiten la 49, con un caso más)."""
    def deja(d):
        return {k: v for k, v in d.items() if not k.isdigit() or int(k) <= semanas} | {str(s): d["49"] for s in range(52, semanas + 1) if "49" in d}
    return {"corte": corte, "tablas": {n: {"titulo": t["titulo"].replace("2026", str(anio)), "datos": deja(t["datos"])} for n, t in sala["tablas"].items()}}


@pytest.mark.parametrize("corte, anio, semanas, sirve", [
    ("2027-01-04", 2027, 1, True), ("2027-01-02", 2027, 1, False),   # la primera de 2027 empieza el domingo 3
    ("2027-01-09", 2027, 2, False), ("2027-01-10", 2027, 2, True),
    ("2027-01-04", 2027, 51, False), ("2027-01-04", 2026, 51, True)])
def test_una_semana_que_no_habia_empezado_el_dia_del_corte_se_rechaza(sala, corte, anio, semanas, sirve):
    """En enero la página puede decir 2027 sobre la tabla de 2026. Falla si diciembre pasa por el año nuevo."""
    s = crudo(_de_semanas(sala, corte, anio, semanas))
    if sirve:
        assert (den_sala.matriz(s).anio, len(den_sala.matriz(s).pais)) == (anio, semanas)
    else:
        with pytest.raises(FuenteCaida, match=f"trae hasta la semana {semanas} de {anio} y su corte es del {corte}"):
            den_sala.matriz(s)


def test_una_semana_53_en_un_anio_de_52_se_rechaza(sala):
    """Con las semanas que empiezan en lunes, 2026 tiene 53; con las del CDC, que empiezan en domingo, 52. Falla si la primera semana de 2027
    entra como la última de 2026: la lista la perdería sin decirlo."""
    with pytest.raises(FuenteCaida, match="trae hasta la semana 53 de 2026"):
        den_sala.matriz(crudo(_de_semanas(sala, "2027-01-05", 2026, 53)))


@pytest.mark.parametrize("semana", ["52", "53"])
def test_un_caso_con_la_fecha_mal_escrita_no_cuenta_ni_detiene_la_lista(sala, semana):
    """El corte es de la 51; la 53 deja además un hueco. Falla si un solo caso de más deja a todos sin lista, si entra al cálculo como una semana
    casi vacía o si no se dice."""
    for tabla, columna in (("TODOS", "Departamento"), ("TUMBES", "Distrito")):
        d = sala["tablas"][tabla]["datos"]
        d[semana] = [int(n == "TUMBES") for n in d[columna]]
    m = den_sala.matriz(crudo(sala))
    assert [a["codigo"] for a in m.avisos] == ["den-semana-futura"] and {len(m.pais), *map(len, m.casos.values())} == {51}


@pytest.mark.parametrize("pais, dia, sirve", [([99, 1], 3, True), ([98, 1], 3, False), ([0, 0, 99], 3, False), ([0], 2, False)])
def test_cuantos_casos_de_mas_se_dejan_pasar(pais, dia, sirve):
    """Hasta el 1 % del total. La primera semana de 2027 empieza el 3. Falla si se mueve el límite, o si el día antes entra un año sin semanas."""
    with contextlib.nullcontext() if sirve else pytest.raises(FuenteCaida, match="trae hasta la semana"):
        assert den_sala._en_fecha(2027, pais, date(2027, 1, dia))[0] == 1


def _multiplica(sala: dict, n: int, menos: int = 0) -> bytes:
    """Todas las casillas por ``n``; ``menos``: un caso que se quita en Tumbes, en la tabla nacional y en la suya."""
    for nombre, t in sala["tablas"].items():
        t["datos"].update({k: [x * n for x in v] for k, v in t["datos"].items() if k.isdigit()})
    i = sala["tablas"]["TODOS"]["datos"]["Departamento"].index("TUMBES")
    sala["tablas"]["TODOS"]["datos"]["49"][i] -= menos
    propias = sala["tablas"]["TUMBES"]["datos"]["49"]
    propias[propias.index(max(propias))] -= menos
    return crudo(sala)


@pytest.mark.parametrize("veces", [2, 3])
def test_los_casos_contados_varias_veces_se_rechazan(sala, veces):
    """Todas las sumas cuadran. Falla si un cruce que repite cada fila publica el doble de casos, o si basta con que casi todas las casillas
    sean pares."""
    with pytest.raises(FuenteCaida, match="son múltiplos de un mismo número"):
        den_sala.matriz(_multiplica(copy.deepcopy(sala), veces))
    assert den_sala.matriz(_multiplica(sala, veces, menos=1)).anio == 2026


@pytest.mark.parametrize("piura, sullana, dobles", [
    ([8, 6] * 2, [8, 6] * 2, ["Piura"]), ([8, 6] * 2, [8, 6, 8, 0], []), ([8, 6] * 2, [8, 6, 8, 5], []), ([8] * 4, [8] * 4, []), ([9, 6] * 2, [9, 6] * 2, ["Piura"]),
    ([7, 8] * 4, [8, 6] * 4, ["Provincia de Sullana, Piura"]), ([8, 6] * 4, [8, 6] * 4, ["Piura"]), ([8, 6] * 2, [8, 6, 8, 4], []), ([8, 6] * 2, [8, 6] * 2 + [3, 1], ["Piura"]),
    ([8, 6] * 2, [8, 6] * 2 + [5], [])])
def test_un_departamento_o_una_provincia_que_se_cuenta_varias_veces_se_avisa(piura, sullana, dobles):
    """Desde ocho casillas de 5 casos o más. Falla si se mueve el límite, si un número repetido pasa por múltiplo, si una provincia sola no se nota, si sale
    además de su departamento, o si se miran las de 1 a 4: entonces, con 6, 9 y 12 a la vista, el aviso diría que cada casilla tapada es un 3."""
    avisos = den_sala._avisa_dobles({"150101": [7, 8] * 4, "200101": piura, "200601": sullana})
    assert [a["texto"].partition(":")[0] for a in avisos] == dobles and {c for a in avisos for c in a["texto"] if c.isdigit()} <= {"5"}


def test_un_caso_con_la_fecha_mal_escrita_no_tapa_que_el_departamento_viene_doble(sala):
    """Falla si se mira la tabla con las semanas que no cuentan."""
    d = {t: sala["tablas"][t]["datos"] for t in ("TODOS", "TUMBES")}
    for k in filter(str.isdigit, d["TODOS"]):
        d["TODOS"][k][d["TODOS"]["Departamento"].index("TUMBES")] *= 2
        d["TUMBES"].update({k: [2 * n for n in d["TUMBES"].get(k, [])]} if k in d["TUMBES"] else {})
    for t, columna in (("TODOS", "Departamento"), ("TUMBES", "Distrito")):
        d[t]["52"] = [int(n == "TUMBES") for n in d[t][columna]]
    avisos = {a["codigo"]: a["texto"].partition(":")[0] for a in den_sala.matriz(crudo(sala)).avisos}
    assert avisos.keys() == {"den-doble", "den-semana-futura"} and avisos["den-doble"] == "Tumbes"


def test_el_departamento_doble_llega_a_los_avisos(sala):
    """Cuadra con la tabla nacional. Falla si se calcula y no se dice."""
    d = sala["tablas"]
    for tabla in ("LORETO", *(n for n in d if n.startswith("LORETO - "))):
        d[tabla]["datos"].update({k: [2 * n for n in v] for k, v in d[tabla]["datos"].items() if k.isdigit()})
    i = d["TODOS"]["datos"]["Departamento"].index("LORETO")
    for k in filter(str.isdigit, d["TODOS"]["datos"]):
        d["TODOS"]["datos"][k][i] *= 2
    assert [(a["codigo"], a["texto"][:6]) for a in den_sala.matriz(crudo(sala)).avisos] == [("den-doble", "Loreto")]


@pytest.mark.parametrize("distritos, sirve", [(11, True), (12, False)])
def test_con_pocas_casillas_no_se_juzga_si_la_tabla_se_conto_varias_veces(distritos, sirve):
    """La semana con menos distritos con casos, desde 2018, tuvo 12. Falla si se mueve el límite."""
    with contextlib.nullcontext() if sirve else pytest.raises(FuenteCaida):
        den_sala._contada_una_vez({str(i): [6 + 2 * (i % 2), 0, 3] for i in range(distritos)})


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
    return lambda fetcher: den_sala.Sala(fetcher, reloj=lambda: next(reloj), duerme=lambda _: None)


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


# --- La sala: datos que nadie revisó ----------------------------------------------------------------------------------------

def test_un_nombre_raro_no_llega_entero_a_los_avisos(sala):
    """El aviso va a la página, al registro de la corrida y a una incidencia. Falla si pasa un enlace, una mención o un salto
    de línea, con el que un texto de la fuente podría dar órdenes a la corrida."""
    d = sala["tablas"]["PUNO"]["datos"]
    d["Distrito"][0] = "NUEVA\n::error::[x](http://a.b) @alguien `rm` " + "Y" * 200
    nombre = den_sala.matriz(crudo(sala)).avisos[0]["texto"].partition(": no está")[0]
    assert nombre.startswith("NUEVA") and len(nombre) <= 60 and not set("\n:[]@`/.") & set(nombre)


@pytest.mark.parametrize("dano", [
    lambda s: s.pop("tablas"), lambda s: s.update(tablas=[]), lambda s: s["tablas"]["TODOS"].update(datos=None),
    lambda s: s["tablas"]["PIURA"]["datos"]["50"].pop(), lambda s: s["tablas"]["PIURA"].update(titulo=None), lambda s: s.update(corte="24/12/2026"),
    lambda s: [t.update(titulo=t["titulo"].replace("2026", "0000")) for t in s["tablas"].values()],
    lambda s: [t.update(titulo=t["titulo"].replace("2026", "9999")) for t in s["tablas"].values()]])
def test_una_lectura_con_otra_forma_es_una_fuente_caida_y_no_un_error_del_programa(sala, tmp_path, dano):
    """Falla si un cambio de forma sale como ``KeyError`` o ``TypeError``: la corrida acabaría sin código y sin explicación."""
    dano(sala)
    (tmp_path / "sala.json").write_bytes(crudo(sala))
    with pytest.raises(FuenteCaida) as e:
        dengue._lectura(tmp_path / "sala.json")
    assert str(e.value) and len(str(e.value)) <= 300


@pytest.mark.parametrize("cuerpo", [b"<html>", b"[" * 200_000])
def test_una_lectura_que_no_es_json_es_una_fuente_caida(tmp_path, cuerpo):
    """Falla si una lista dentro de otra, doscientas mil veces, sale como un error del programa."""
    (tmp_path / "sala.json").write_bytes(cuerpo)
    with pytest.raises(FuenteCaida, match="no tiene la forma"):
        dengue._lectura(tmp_path / "sala.json")
