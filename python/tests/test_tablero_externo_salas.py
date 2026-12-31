"""Las salas del CDC (diarreas, respiratorias, dengue y leptospirosis de cada día) y las camas del MINSA. Las respuestas son las
del 28 de diciembre de 2026; los valores esperados se leyeron ese día en las páginas, no en el lector."""

from __future__ import annotations

import gzip
import json
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from enso.tablero import ext_boletines, ext_camas, ext_cdc, ext_diaria, ext_salas, ext_salud, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso
from tests.test_tablero_externo import FIXTURES, validar

SALAS = Path(__file__).resolve().parent / "fixtures/tablero/externo-salas"
AHORA = "2026-12-28T23:40:00Z"


def crudo(nombre: str) -> bytes:
    carpeta = SALAS if (SALAS / f"{nombre}.gz").exists() else FIXTURES
    return gzip.decompress((carpeta / f"{nombre}.gz").read_bytes())


RESPUESTAS = {"sala-eda.html": crudo("sala-eda.html"), "sala-eda": crudo("sala-eda.json"), "sala-ira.html": crudo("sala-ira.html"),
              "sala-ira": crudo("sala-ira.json"), "cdc-diaria-dengue": crudo("cdc-diaria-dengue.json"),
              "cdc-diaria-leptospirosis": crudo("cdc-diaria-leptospirosis.json"), "camas-dengue.json": crudo("camas-dengue.json"),
              "dengue-pagina.html": crudo("dengue-pagina.html"), "dengue": crudo("dengue.json")}


def lee(lector, cambios: dict | None = None, ahora: str = AHORA, estado: dict | None = None):
    respuestas, pedidos = {**RESPUESTAS, **(cambios or {})}, []

    def pedir(clave, url):
        pedidos.append((clave, url.partition("#")[2]))
        r = respuestas.get(clave, FuenteCaida("no respondió"))
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, bytes) else json.dumps(r).encode()
    lectura = lector(Contexto(desde_iso(ahora), pedir, {} if estado is None else estado))
    return {i["id"]: i for i in lectura.indicadores}, lectura, pedidos


def alterada(clave: str, cambia) -> dict:
    d = json.loads(RESPUESTAS[clave])
    cambia(d)
    return {clave: d}


def _recortada(datos: dict, semanas: int) -> dict:
    cortas = [k for k in datos if k.isdigit() and int(k) <= semanas]
    filas = [(nombre, *valores, sum(valores)) for nombre, *valores in zip(datos["Departamento"], *(datos[k] for k in cortas))]
    con_casos = [f for f in filas if f[-1]]
    return {k: [f[n] for f in con_casos] for n, k in enumerate(["Departamento", *cortas, "Total"])}


def diaria(enfermedad: str, corte: str, semanas: int, anio: int = 2026) -> dict:
    """La respuesta archivada de la sala diaria, como si llegara solo hasta esa semana. Una tabla sin casos no trae filas."""
    d = json.loads(RESPUESTAS[f"cdc-diaria-{enfermedad}"])
    for t in d["tablas"].values():
        t["titulo"], t["datos"] = t["titulo"].replace("2026", str(anio)), _recortada(t["datos"], semanas)
    muertes = sum(d["tablas"]["muertes"]["datos"]["Total"])
    d.update(corte=corte, detalle={ext_diaria.CONFIRMADAS: [0], ext_diaria.FALLECIDOS: [muertes]})
    return {f"cdc-diaria-{enfermedad}": d}


# --- Diarreas y respiratorias --------------------------------------------------------------------------------------------

def test_diarreas_hasta_la_semana_50():
    ids, lectura, _ = lee(ext_boletines.diarreas)
    assert {k: ids[f"{k}:PE"]["valor"] for k in ("diarreas-casos", "diarreas-muertes", "diarreas-hospital", "diarreas-se")} == {
        "diarreas-casos": 1496224, "diarreas-muertes": 32, "diarreas-hospital": 13578, "diarreas-se": 31205}
    assert ids["diarreas-se:20"]["valor"] == 1902 and "SE 49, del 06/12 al 12/12" in ids["diarreas-se:20"]["nombre"]
    assert ids["diarreas-cambio:PE"]["valor"] == 13.9 and lectura.censo == (25, 25) and not lectura.avisos


def test_la_neumonia_de_todos_suma_los_cinco_grupos_de_edad():
    ids, _, _ = lee(ext_boletines.respiratorias)
    assert ids["neumonias-casos:PE"]["valor"] == 25820 + 12178 + 8065 + 22669 + 42213 == 110945
    assert "toda la población" in ids["neumonias-casos:PE"]["nombre"]
    assert ids["neumonias-cambio:PE"]["valor"] == round((110945 / (29475 + 15456 + 10027 + 27042 + 45088) - 1) * 100, 1)


@pytest.mark.parametrize("grupo", list(ext_salas.IRA.otros))
def test_si_falta_un_grupo_de_edad_no_hay_total_de_todos(grupo):
    ids, _, _ = lee(ext_boletines.respiratorias, alterada("sala-ira", lambda d: d["otros"].pop(grupo)))
    assert not [i for i in ids if i.startswith(("neumonias-casos", "neumonias-se", "neumonias-muertes", "neumonias-hospital"))]
    assert ids["respiratorias-casos:PE"]["valor"] == 1740291


def test_respiratorias_por_departamento_es_una_razon_de_menores_de_5():
    ids, _, _ = lee(ext_boletines.respiratorias)
    assert ids["respiratorias-razon:13"]["valor"] == 4870.82 and ids["respiratorias-razon:PE"]["valor"] == 7790.28
    assert len([i for i in ids if i.startswith("respiratorias-razon:")]) == 26
    assert all("menores de 5 años" in f["nombre"] for i, f in ids.items() if i.startswith("respiratorias") and not i.endswith("se-cambio:PE"))


@pytest.mark.parametrize("clave, lector, cambia, dice", [
    ("sala-ira", ext_boletines.respiratorias, lambda d: d["razones"].pop("PIURA"), "trae 24 de 25"),
    ("sala-ira", ext_boletines.respiratorias, lambda d: d["razones"].update({"PERÚ": 7000}), "no es la misma"),
    ("sala-ira", ext_boletines.respiratorias, lambda d: d["series"]["PERÚ"].update({"2026-07": 1}), "no suma los episodios"),
    ("sala-ira", ext_boletines.respiratorias, lambda d: d.update(hasta=49), "su figura llega a la 49"),
    ("sala-eda", ext_boletines.diarreas, lambda d: d["series"].update(PIURA=d["series"]["LIMA"]), "los departamentos suman"),
    ("sala-eda", ext_boletines.diarreas, lambda d: d["series"]["PERÚ"].pop("2026-07"), "le falta la 2026-07"),
    ("sala-eda", ext_boletines.diarreas, lambda d: d["series"]["LIMA"].update({"2025-512": 1}), "una semana que no existe"),
    ("sala-ira", ext_boletines.respiratorias, lambda d: d["otros"]["neumonias-60"]["serie"].update({"2025": 1}), "una semana que no existe")])
def test_una_sala_que_no_cuadra_no_se_publica(clave, lector, cambia, dice):
    with pytest.raises(FuenteCaida, match="ya no enlaza|no respondió"):  # tampoco hay PDF: dice por qué cayó
        lee(lector, alterada(clave, cambia))
    sala = ext_salas.SALAS[clave]
    with pytest.raises(FuenteCaida, match=dice):
        lee(lambda ctx: ext_salas.edicion(ctx, sala, ext_salud._corte), alterada(clave, cambia))


def test_lo_que_falto_se_pide_solo_y_se_deja_de_insistir():
    estado: dict = {}

    def faltan(d):
        d["series"].pop("PIURA")
        d["series"].pop("TUMBES")
    lectura = lee(ext_boletines.diarreas, alterada("sala-eda", faltan), estado=estado)[1]
    assert lectura.censo == (25, 23) and "le faltan 2 partes" in lectura.avisos[0][1]
    for _ in range(ext_salas.MAX_INTENTOS):
        _, _, pedidos = lee(ext_boletines.diarreas, {"sala-eda": FuenteCaida("no respondió")}, estado=estado)
        assert pedidos[1] == ("sala-eda", "PIURA,TUMBES")
    assert len(lee(ext_boletines.diarreas, ahora="2026-12-29T02:40:00Z", estado=estado)[2]) == 1


def test_la_sala_se_consulta_una_vez_por_edicion_y_si_calla_sigue_con_su_fecha():
    estado: dict = {}
    antes = lee(ext_boletines.diarreas, estado=estado)[0]
    assert lee(ext_boletines.diarreas, ahora="2026-12-29T02:30:00Z", estado=estado)[2] == [], "a menos de 3 horas ni se mira"
    assert lee(ext_boletines.diarreas, ahora="2026-12-29T02:45:00Z", estado=estado)[2] == [("sala-eda.html", "")]
    assert lee(ext_boletines.diarreas, ahora="2026-12-29T03:45:00Z", estado=estado)[2] == [], "la mirada anterior también cuenta"
    ids, lectura, _ = lee(ext_boletines.diarreas, {"sala-eda.html": FuenteCaida("no respondió")}, "2026-12-29T06:00:00Z", estado)
    assert ids == antes and "se sigue con la edición anterior" in lectura.avisos[0][1]
    ids, _, _ = lee(ext_boletines.diarreas, {"sala-eda.html": FuenteCaida("x")}, "2027-01-03T12:00:00Z", estado)
    assert {i["estado"] for i in ids.values()} == {"atrasado"}


# --- Dengue y leptospirosis de cada día ----------------------------------------------------------------------------------

class _Pagina:
    """El cliente, con la página de la sala diaria y su corte."""

    def __init__(self, corte: str):
        self.text = f"<b>Corte diario: {corte} 08:00</b>"

    def get(self, urls, archive):
        return self


class _Sesion:
    """La sesión con el CDC, con las tablas archivadas. ``abiertas`` cuenta cuántas se abrieron."""
    abiertas = 0

    def __init__(self, *_, **__):
        type(self).abiertas += 1

    def manda(self, *_):
        pass

    def espera(self, *_):
        d = json.loads(RESPUESTAS["cdc-diaria-dengue"])

        def tabla(datos):
            return {"x": {"tag": {"attribs": {"data": datos}}}}
        return {ext_diaria.DETALLE: tabla(d["detalle"]), **{
            s: v for k, (t, titulo, _) in ext_diaria.SALIDAS.items()
            for s, v in ((t, tabla(d["tablas"][k]["datos"])), (titulo, d["tablas"][k]["titulo"]))}}


def test_la_sala_diaria_se_lee_una_vez_por_corte_y_cada_seis_horas(monkeypatch):
    monkeypatch.setattr(_Sesion, "abiertas", 0)
    estado, dialogo = {}, ext_diaria.lector("dengue", _Sesion)

    def corrida(ahora: str, corte: str = "28-12-2026"):
        ctx = Contexto(desde_iso(ahora), lambda _, url: dialogo(_Pagina(corte), url), estado)
        return ext_diaria.lee(ctx, "dengue"), _Sesion.abiertas
    primera, abiertas = corrida("2026-12-28T14:00:00Z")
    assert abiertas == 1 and sum(primera[0].pais("casos")) == 207064
    otra, abiertas = corrida("2026-12-28T19:59:00Z")
    assert abiertas == 1 and otra == primera, "el mismo corte: lo guardado, con su fecha y sin aviso"
    assert corrida("2026-12-28T20:00:00Z")[1] == 2, "a las 6 horas se relee, por si el CDC corrigió una tabla"
    nueva, abiertas = corrida("2026-12-28T21:00:00Z", "29-12-2026")
    assert abiertas == 3 and "todavía no llega" in nueva[1][0][1], "con otro corte se lee sin esperar"
    nueva, abiertas = corrida("2026-12-29T14:00:00Z", "29-12-2026")
    assert abiertas == 4 and nueva[0].corte == date(2026, 12, 29)


def test_un_igual_que_nadie_pidio_no_se_cree():
    with pytest.raises(FuenteCaida, match="cambió de forma"):
        lee(lambda ctx: ext_diaria.lee(ctx, "dengue"), {"cdc-diaria-dengue": {"corte": "2026-12-28", "igual": True}})


def test_dengue_usa_la_sala_diaria_si_es_mas_nueva():
    ids, lectura, _ = lee(ext_salud.dengue)
    assert {k: ids[f"{k}:PE"]["valor"] for k in ("dengue-se", "dengue-casos", "dengue-muertes", "dengue-muertes-confirmadas", "dengue-hospital-se")} == {
        "dengue-se": 21620, "dengue-casos": 207064, "dengue-muertes": 470, "dengue-muertes-confirmadas": 331, "dengue-hospital-se": 1907}
    assert ids["dengue-casos:PE"]["datosHasta"] == "2026-12-28T13:00:00Z" and "SE 50, del 13/12 al 19/12" in ids["dengue-se:PE"]["nombre"]
    assert not lectura.avisos


DIARIA = "https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf="
SEMANAL = "https://app7.dge.gob.pe/maps2/shiny_metaxenicas_web/"


def _paginas(lector, fuente, *ids, cambios=None) -> dict:
    """Id → la página que abre su enlace en la pantalla: la suya o la de la ficha."""
    filas, lectura, _ = lee(lector, cambios)
    ficha = externo._ficha(fuente, "ok", desde_iso(AHORA), lectura, None)
    return {k: filas[k]["enlace"] or ficha["url"] for k in ids or filas}


def test_cada_cifra_enlaza_la_sala_de_donde_salio():
    """La diaria abre en la enfermedad de su enlace: con el de dengue, quien busca leptospirosis ve otras cifras."""
    ids = ("dengue-casos:15", "dengue-se:PE", "dengue-muertes:15", "dengue-pico:15")
    assert list(_paginas(ext_salud.dengue, ext_salud.DENGUE, *ids).values()) == [*[f"{DIARIA}dengue"] * 3, SEMANAL]
    assert set(_paginas(ext_boletines.leptospirosis, ext_boletines.LEPTO).values()) == {f"{DIARIA}leptospirosis"}
    assert set(_paginas(ext_salud.dengue, ext_salud.DENGUE, cambios={"cdc-diaria-dengue": FuenteCaida("no respondió")}).values()) == {SEMANAL}


def test_con_la_diaria_mas_vieja_solo_lo_que_sale_de_ella_la_enlaza():
    vieja = diaria("dengue", "2026-12-18", 50)
    ids = ("dengue-casos:15", "dengue-pico:15", "dengue-hospital-se:PE", "dengue-muertes-confirmadas:PE")
    assert list(_paginas(ext_salud.dengue, ext_salud.DENGUE, *ids, cambios=vieja).values()) == [SEMANAL, SEMANAL, *[f"{DIARIA}dengue"] * 2]


def test_dengue_vuelve_a_la_semanal_si_la_diaria_calla():
    ids, lectura, _ = lee(ext_salud.dengue, {"cdc-diaria-dengue": FuenteCaida("no respondió")})
    assert ids["dengue-casos:PE"]["valor"] == 194106 and ids["dengue-casos:PE"]["datosHasta"] == "2026-12-20T04:59:59Z"
    assert not [i for i in ids if "confirmadas" in i or "hospital" in i] and lectura.avisos


@pytest.mark.parametrize("corte, semanas, sirve", [("2027-01-05", 1, False), ("2027-01-15", 2, False), ("2027-01-16", 2, True), ("2027-01-25", 4, True)])
def test_la_diaria_de_enero_sirve_cuando_cierra_su_primera_semana(corte, semanas, sirve):
    """La 1 termina el sábado 9 de enero y se dice a los siete días."""
    leida = ext_diaria.convierte(json.dumps(diaria("dengue", corte, semanas, 2027)["cdc-diaria-dengue"]).encode(), "dengue")
    assert leida.anio == 2027 and ext_salud.sirve(leida) is sirve


@pytest.mark.parametrize("corte, semanas, anio", [("2027-01-05", 52, 2027), ("2027-02-02", 52, 2026)])
def test_diciembre_no_pasa_por_el_anio_nuevo(corte, semanas, anio):
    with pytest.raises(FuenteCaida):
        ext_diaria.convierte(json.dumps(diaria("dengue", corte, semanas, anio)["cdc-diaria-dengue"]).encode(), "dengue")


def _cambio_de_anio(lector, enfermedad, corte, semanas, **otras):
    """Se lee el 31 de diciembre y otra vez en enero, con la memoria de la primera."""
    estado = {}
    lee(lector, diaria(enfermedad, "2026-12-31", 52), "2026-12-31T23:00:00Z", estado)
    ids, lectura, _ = lee(lector, {**diaria(enfermedad, corte, semanas, 2027), **otras}, f"{corte}T23:00:00Z", estado)
    return ids, lectura, estado


@pytest.mark.parametrize("corte, semanas", [("2027-01-05", 1), ("2027-01-12", 2)])
def test_leptospirosis_no_se_queda_sin_dato_en_enero(corte, semanas):
    """El boletín en PDF tampoco responde: vale la última lectura de 2026, con su fecha."""
    ids, _, _ = _cambio_de_anio(ext_boletines.leptospirosis, "leptospirosis", corte, semanas)
    assert ids["leptospirosis-casos:PE"]["valor"] == 24810 and "2026" in ids["leptospirosis-casos:PE"]["nombre"]
    assert ids["leptospirosis-casos:PE"]["datosHasta"] == "2026-12-31T13:00:00Z" == ids["leptospirosis-se:PE"]["datosHasta"]
    assert ids["leptospirosis-casos:PE"]["estado"] == ("atrasado" if corte == "2027-01-12" else "vigente"), "a los siete días sale como atrasada"


def test_leptospirosis_pasa_a_2027_con_la_semana_1_sin_compararla():
    ids, _, _ = _cambio_de_anio(ext_boletines.leptospirosis, "leptospirosis", "2027-01-19", 3)
    primera = sum(json.loads(RESPUESTAS["cdc-diaria-leptospirosis"])["tablas"]["casos"]["datos"]["1"])
    assert ids["leptospirosis-se:PE"]["valor"] == primera and "SE 1, del 03/01 al 09/01" in ids["leptospirosis-se:PE"]["nombre"]
    assert ids["leptospirosis-se-cambio:PE"]["valor"] is None and ids["leptospirosis-se-cambio:PE"]["estado"] == "sin_dato"


def test_en_enero_dengue_y_sus_hospitalizados_siguen_con_la_ultima_lectura_de_2026():
    """La sala semanal archivada llega al 19 de diciembre: la diaria del 31 es más nueva."""
    ids, _, _ = _cambio_de_anio(ext_salud.dengue, "dengue", "2027-01-05", 1)
    assert {ids[i]["datosHasta"] for i in ("dengue-se:PE", "dengue-hospital-se:PE", "dengue-muertes-confirmadas:PE")} == {"2026-12-31T13:00:00Z"}
    assert ids["dengue-casos:PE"]["valor"] == 207064


def test_si_en_enero_la_pagina_sigue_en_2026_vale_con_su_corte():
    ids, _, _ = lee(ext_boletines.leptospirosis, diaria("leptospirosis", "2027-01-05", 52), "2027-01-05T23:00:00Z")
    assert ids["leptospirosis-se:PE"]["valor"] > 0 and "SE 51, del 20/12 al 26/12" in ids["leptospirosis-se:PE"]["nombre"]
    assert "2026" in ids["leptospirosis-casos:PE"]["nombre"] and ids["leptospirosis-casos:PE"]["datosHasta"] == "2027-01-05T13:00:00Z"


def test_si_el_1_de_enero_la_tabla_nueva_viene_vacia_vale_la_de_diciembre():
    ids, _, estado = _cambio_de_anio(ext_boletines.leptospirosis, "leptospirosis", "2027-01-03", 0)
    assert ids["leptospirosis-casos:PE"]["valor"] == 24810 and estado["cdc-diaria-leptospirosis"]["corte"] == "2026-12-31"


def test_una_tabla_sin_filas_llega_como_error_y_no_deja_esperando():
    """Lo que respondió el 30 de diciembre de 2026 para Tacna, que no tuvo muertes por leptospirosis."""
    m = {"errors": {"tab-tbl_def_sem": {"message": "No se presentan defunciones en la selección actual.", "call": "NULL",
                                        "type": ["shiny.silent.error", "validation"]}}}
    assert ext_cdc._vacias(m) == {"tab-tbl_def_sem": None}
    assert ext_cdc._vacias({"errors": {"tab-tbl_def_sem": {"message": "se cayó"}}}) == {}, "otro error no es una tabla sin filas"
    assert ext_diaria._tabla({"titulo": "", "datos": ext_diaria._o_vacia(None)}, 2)["15"] == [0, 0]


def test_el_pico_de_los_tres_anios_anteriores():
    ids, _, _ = lee(ext_salud.dengue)
    assert ids["dengue-pico:PE"]["valor"] == 21628 and ids["dengue-pico:15"]["valor"] == 10256
    assert ids["dengue-pico:PE"]["nombre"].endswith("entre 2023 y 2025: la SE 14 de 2024")
    sin = alterada("dengue", lambda d: d["series"]["PIURA"]["anios"].pop("2023"))
    assert lee(ext_salud.dengue, sin)[0]["dengue-pico:20"]["estado"] == "sin_dato"


def test_leptospirosis_del_dia():
    ids, _, _ = lee(ext_boletines.leptospirosis)
    assert {k: ids[f"leptospirosis-{k}:PE"]["valor"] for k in ("casos", "muertes", "muertes-confirmadas", "se")} == {
        "casos": 24810, "muertes": 107, "muertes-confirmadas": 83, "se": 1125}


@pytest.mark.parametrize("lector", [ext_boletines.leptospirosis, ext_salud.dengue, ext_camas.lee])
def test_de_una_a_cuatro_personas_nunca_sale_el_numero(lector):
    ids, _, _ = lee(lector)
    assert {i["valor"] for i in ids.values() if "Menos de 5" in str(i["motivo"])} == {None}
    # Las camas libres no son personas: esas sí pueden ser pocas.
    con_numero = {i["valor"] for k, i in ids.items() if i["unidad"] == "personas" or k.startswith("camas-dengue")}
    assert not con_numero & {1, 2, 3, 4}


@pytest.mark.parametrize("cambia, dice", [
    (lambda d: d["tablas"]["casos"].update(titulo=d["tablas"]["casos"]["titulo"].replace("leptospirosis", "dengue")), "no es la de leptospirosis"),
    (lambda d: d["detalle"]["Total de fallecidos"].append(1), "no suman las de las semanas"),
    (lambda d: d.update(corte="2026-12-30"), "todavía no llega"),
    (lambda d: d["tablas"]["casos"]["datos"]["Total"].pop(), "departamentos y"),
    (lambda d: d["tablas"]["hospital"]["datos"].update(Total=[]), "y 0 totales"),
    (lambda d: d["tablas"]["casos"]["datos"]["1"].clear(), "cambió de forma"),
    (lambda d: d["tablas"]["casos"]["datos"].pop("10"), "no son seguidas"),
    (lambda d: d["tablas"].pop("muertes"), "cambió de forma")])
def test_una_sala_diaria_que_no_cuadra_no_se_publica(cambia, dice):
    with pytest.raises(FuenteCaida, match=dice):
        lee(lambda ctx: ext_diaria.lee(ctx, "leptospirosis"), alterada("cdc-diaria-leptospirosis", cambia))


@pytest.mark.parametrize("este, antes, compara", [(0, 0, False), (50, 0, False), (19, 30, False), (20, 20, True)])
def test_en_enero_un_anio_anterior_en_cero_no_rompe_la_lectura(este, antes, compara):
    d = json.loads(RESPUESTAS["sala-eda"])
    s = ext_boletines._Sala(Contexto(desde_iso(AHORA), None, {}), ext_boletines.EDA, ext_salas.EDA, (date(2026, 12, 28), 2026, 50), d)
    filas = s.anual("diarreas-hospital", "Hospitalizados por diarrea", "personas", (este, antes))
    assert len(filas) == 1 + compara and filas[0]["id"].startswith("diarreas-hospital")


# --- Camas ---------------------------------------------------------------------------------------------------------------

def test_camas_como_las_muestra_el_panel():
    ids, lectura, _ = lee(ext_camas.lee)
    assert {k: (ids[k]["valor"], ids[k]["denominador"]) for k in (
        "camas-dengue-ocupadas:PE", "camas-dengue-uci:PE", "camas-uviclin:PE", "camas-uviclin-libres:PE", "camas-disponibles:PE",
        "camas-dengue-ocupadas:13", "camas-uviclin-libres:20", "camas-disponibles:23")} == {
        "camas-dengue-ocupadas:PE": (1919, None), "camas-dengue-uci:PE": (70, None), "camas-uviclin:PE": (820, None),
        "camas-uviclin-libres:PE": (820 - 622, 820), "camas-disponibles:PE": (4219, 14330), "camas-dengue-ocupadas:13": (333, None),
        "camas-uviclin-libres:20": (132 - 116, 132), "camas-disponibles:23": (9, 189)}
    assert ids["camas-dengue-ocupadas:PE"]["datosHasta"] == "2026-12-28T14:18:27Z", "9:18 de Lima"
    assert "sin EsSalud" in lectura.detalle


def test_un_departamento_que_no_declara_no_es_cero():
    ids, _, _ = lee(ext_camas.lee)
    for k in ("camas-dengue-ocupadas:17", "camas-disponibles:17"):
        assert (ids[k]["valor"], ids[k]["estado"]) == (None, "sin_dato") and "Ningún hospital" in ids[k]["motivo"]
    assert ids["camas-dengue-ocupadas:23"]["valor"] == 0, "Tacna sí declaró, y tiene cero"
    assert "Menos de 5" in ids["camas-dengue-ocupadas:04"]["motivo"]


def test_si_declaran_unas_camas_y_no_las_otras_no_dice_que_nadie_declaro():
    """Tumbes, el 29 de diciembre: 30 camas ocupadas por dengue y ninguna fila de camas de hospital."""
    donde, hasta = ["TUMBES", "TUMBES", "TUMBES", "HOSPITAL", "00000001"], desde_iso(AHORA)
    dengue, libres = [[*donde, 30, 32, 21]], [["TUMBES", 100, 60, 40, 4, 1]]

    def dice(*partes):
        ids = {i["id"]: i for i in ext_camas._departamentos(*partes, hasta)}
        return [ids[f"{k}:24"]["valor"] if ids[f"{k}:24"]["valor"] is not None else ids[f"{k}:24"]["motivo"] for k in ("camas-dengue-ocupadas", "camas-disponibles")]
    assert dice(dengue, []) == [30, "Sus hospitales no declararon ese día las camas libres; sí las ocupadas por dengue"]
    assert dice([], libres) == ["Sus hospitales no declararon ese día las camas ocupadas por dengue; sí las libres", 40]
    assert dice([], []) == ["Ningún hospital de este departamento declaró sus camas ese día"] * 2
    pocas = dice([[*donde, 3, 0, 0]], [])
    assert pocas == ["Menos de 5 personas: no se da el número", ext_camas.FALTAN["camas-disponibles"]] and "3" not in pocas[1]


def test_cada_hospital_dice_su_distrito_y_solo_desde_cinco():
    ids, _, _ = lee(ext_camas.lee)
    hospitales = {k: i for k, i in ids.items() if k.startswith("camas-dengue-hospital:")}
    h = hospitales["camas-dengue-hospital:150133:00005987"]
    assert h["valor"] == 98 and h["ambito"]["nombre"] == "Hospital Maria Auxiliadora (San Juan de Miraflores, Lima)"
    assert len(hospitales) == 80 and min(i["valor"] for i in hospitales.values()) == 5
    assert all(len(k.split(":")[1]) == 6 for k in hospitales), "todos con su distrito"


def _dia(n: int, hospitales: int, camas: int = 9) -> list:
    return [n * 86_400_000, hospitales, n * 86_400_000 + 1, camas, 0, 0, 0]


@pytest.mark.parametrize("ultimo, elegido", [(209, 4), (210, 5), (0, 4)])
def test_un_dia_a_medio_declarar_no_se_usa(ultimo, elegido):
    dias = [_dia(n, 300) for n in range(5)] + [_dia(5, ultimo)]
    assert ext_camas.elige_dia(dias[::-1]) == _dia(elegido, 300 if elegido == 4 else ultimo)


def test_una_respuesta_partida_o_que_no_suma_no_se_publica():
    def cambia(d):
        d["dias"]["DS"][0]["PH"][0]["DM0"][-1]["C"][-4] += 1
    with pytest.raises(FuenteCaida, match="no suman el total"):
        lee(ext_camas.lee, alterada("camas-dengue.json", cambia))
    with pytest.raises(FuenteCaida, match="no mandó todas"):
        lee(ext_camas.lee, alterada("camas-dengue.json", lambda d: d["hospitales"]["DS"][0].update(RT=[["x"]])))
    with pytest.raises(FuenteCaida, match="cambió de forma"):
        lee(ext_camas.lee, alterada("camas-dengue.json", lambda d: d.pop("pais")))


def test_las_mascaras_de_power_bi():
    dm0 = [{"S": [{"N": "G0", "DN": "D0"}, {"N": "M0"}, {"N": "M1"}], "C": [1, 7, 8]}, {"C": [0, 9], "R": 4}, {"C": [5], "R": 1, "Ø": 4}]
    ds = {"DS": [{"PH": [{"DM0": dm0}], "ValueDicts": {"D0": ["LIMA", "PIURA"]}}]}
    assert ext_camas.filas(ds) == [["PIURA", 7, 8], ["LIMA", 9, 8], ["LIMA", 5, None]]


class _Panel:
    """Responde como el panel, con lo archivado, y guarda cada consulta."""
    deadline, max_seconds = None, 60

    def __init__(self, modelo: int = ext_camas.MODELO):
        self.modelo, self.consultas = modelo, []
        self.client = httpx.Client(transport=httpx.MockTransport(self.responde))

    def responde(self, pedido: httpx.Request) -> httpx.Response:
        if pedido.method == "GET":
            return httpx.Response(200, json={"models": [{"id": self.modelo}]})
        q = json.loads(pedido.content)
        self.consultas.append(q)
        if q["modelId"] != self.modelo:
            return httpx.Response(404)
        orden = q["queries"][0]["Query"]["Commands"][0]["SemanticQueryDataShapeCommand"]["Query"]
        texto = json.dumps(orden["Select"], ensure_ascii=False)
        parte = "dias" if '"Date"' in texto else "hospitales" if "ESTABLECIMIENTO" in texto else "departamentos" if "Departamento" in texto or "DISA" in texto else "pais"
        dsr = json.loads(RESPUESTAS["camas-dengue.json"])[parte]
        return httpx.Response(200, json={"results": [{"result": {"data": {"dsr": dsr}}}]})


@pytest.mark.parametrize("modelo", [ext_camas.MODELO, 999])
def test_el_dialogo_sigue_al_panel_si_lo_vuelven_a_publicar(modelo):
    panel = _Panel(modelo)
    respondio = json.loads(ext_camas.dialogo(panel, ""))
    assert respondio.pop("diris"), "Lima por dirección de salud, desde el 30 de diciembre: lo archivado es de antes"
    assert respondio == json.loads(RESPUESTAS["camas-dengue.json"])
    assert {q["modelId"] for q in panel.consultas[-3:]} == {modelo}
    assert "2026-12-28T00:00:00" in json.dumps(panel.consultas[-1])


def test_nunca_se_pide_un_dato_personal():
    """Ese panel también guarda nombres, documentos y teléfonos. Solo salen los campos escritos aquí, uno por uno."""
    camas = {"Date", "FECHA_HORA", "COL_COD_CAT_ESTABLECIMIENTO", "DEPARTAMENTO", "PROVINCIA", "DISTRITO", "ESTABLECIMIENTO",
             "TIENE_REGISTROS_HISTORICOS", "Departamento", "DISA", "TOTAL_CAMAS_DENGUE", "TOTAL_UCI", "UVICLIN_CAMAS_OFERTADASS",
             "UVICLIN_CAMAS_OCUPADAS", "HOSP_OPE", "HOSP_OCUP", "HOSP_DISP", "UCI_OPE", "UCI_DISP"}

    def nombres(x) -> set[str]:
        if isinstance(x, list):
            return set().union(*map(nombres, x))
        if not isinstance(x, dict):
            return set()
        return ({x["Property"]} if "Property" in x else set()).union(*map(nombres, x.values()))
    panel = _Panel()
    ext_camas.dialogo(panel, "")
    assert nombres(panel.consultas) == camas
    entidades = {f["Entity"] for q in panel.consultas for f in q["queries"][0]["Query"]["Commands"][0]["SemanticQueryDataShapeCommand"]["Query"]["From"]}
    assert entidades == {"OPENLINE", "RENIPRESS", "MEDIDAS", "Calendario"}
    with pytest.raises(ValueError, match="no está en la lista"):
        ext_camas._campo("o", "TELEFONO")


# --- El documento entero -------------------------------------------------------------------------------------------------

def test_con_las_salas_el_documento_cumple_el_contrato_y_cabe(tmp_path):
    todo = tmp_path / "todo"
    shutil.copytree(FIXTURES, todo)
    shutil.copytree(SALAS, todo, dirs_exist_ok=True)
    salida = externo.main(["--out", str(tmp_path / "doc.json"), "--fixtures", str(todo), "--corte", "2026-12-28T23:00:00Z",
                           "--estado", str(tmp_path / "e.json"), "--lento", str(FIXTURES / "estado-inicial.json")])
    doc = json.loads((tmp_path / "doc.json").read_text())
    assert salida == 0 and validar.validar("externo", doc) == []
    fichas = {f["id"]: f["estado"] for f in doc["fuentes"]}
    assert {fichas[i] for i in ("cdc-diarreas", "cdc-respiratorias", "cdc-leptospirosis", "cdc-dengue", "minsa-camas-dengue")} == {"ok"}
    assert fichas["cdc-leptospirosis-boletin"] == "atrasado", "el PDF llega al 5 de diciembre"
    assert (tmp_path / "doc.json").stat().st_size < externo.TOPE_BYTES - 300_000


# --- La semana que todavía recibe casos ----------------------------------------------------------------------------------

@pytest.mark.parametrize("lector, enfermedad, valor, semana", [
    (ext_salud.dengue, "dengue", 7510, "SE 51, del 20/12 al 26/12"), (ext_boletines.leptospirosis, "leptospirosis", 372, "SE 51, del 20/12 al 26/12"),
    (ext_boletines.diarreas, "diarreas", 31619, "SE 50, del 13/12 al 19/12"), (ext_boletines.respiratorias, "respiratorias", 31095, "SE 50, del 13/12 al 19/12"),
    (ext_boletines.respiratorias, "neumonias", 2053, "SE 50, del 13/12 al 19/12")])
def test_lo_que_va_de_la_semana_siguiente_dice_que_puede_subir(lector, enfermedad, valor, semana):
    """Valores leídos en las salas el 28 de diciembre. Es otra semana que la de la fila cerrada, y no trae cambio ni departamentos."""
    ids, *_ = lee(lector)
    fila = ids[f"{enfermedad}-avance:PE"]
    assert fila["valor"] == valor and semana in fila["nombre"] and fila["nombre"].endswith("puede subir")
    assert semana not in ids[f"{enfermedad}-se:PE"]["nombre"]
    assert [i for i in ids if i.startswith(f"{enfermedad}-avance")] == [f"{enfermedad}-avance:PE"]


def test_en_enero_no_se_inventa_el_avance_de_una_semana_que_la_sala_no_trae():
    b = ext_salud._Boletin(ext_salud.DENGUE, "dengue", date(2027, 1, 13), desde_iso(AHORA), "2027", None)
    assert ext_salud.siguiente(*b.cerrada) == (2027, 1) and ext_salud.siguiente(2025, 53) == (2026, 1)
    assert b.avance({"2026": [[51, 10], [52, 20]]}) == []


def test_la_ocupacion_sale_de_las_mismas_camas_que_las_libres():
    """El país: 14 330 menos 4219 libres. Tacna: 180 de 189."""
    ids, _, _ = lee(ext_camas.lee)
    assert (ids["camas-ocupacion:PE"]["valor"], ids["camas-ocupacion:PE"]["denominador"], ids["camas-ocupacion:23"]["valor"]) == (70.6, 14330, 95.2)
    for id_, i in ids.items():
        if id_.startswith("camas-ocupacion:"):
            libres = ids[id_.replace("ocupacion", "disponibles")]
            assert i["valor"] == round(100 * (libres["denominador"] - libres["valor"]) / libres["denominador"], 1), id_


def test_lima_por_direccion_de_salud():
    hasta = datetime(2026, 12, 30, 21, 20, tzinfo=timezone.utc)
    sale = ext_camas._diris([["LIMA SUR", 581, 529, 52, 0, 0], ["LIMA", 465, 304, 161, 0, 0], ["PIURA", 100, 50, 50, 0, 0], ["LIMA ESTE", 0, 0, 0, 0, 0]], hasta)
    assert [(i["id"], i["ambito"]["nombre"], i["valor"], i["denominador"]) for i in sale] == [
        ("camas-ocupacion-diris:lima-sur", "Lima Sur", 91.0, 581), ("camas-ocupacion-diris:lima", "Lima (región)", 65.4, 465)]
    with pytest.raises(FuenteCaida):
        ext_camas._diris([["LIMA SUR", 581, 529, 50, 0, 0]], hasta)


@pytest.mark.parametrize("falla", [lambda: httpx.Response(500), lambda: (_ for _ in ()).throw(httpx.ReadTimeout("tarde"))])
def test_si_no_llega_lima_por_direccion_siguen_las_demas_camas(falla):
    panel = _Panel()
    normal = panel.responde
    panel.client = httpx.Client(transport=httpx.MockTransport(lambda p: falla() if b"DISA" in p.content else normal(p)))
    respondio = json.loads(ext_camas.dialogo(panel, ""))
    assert respondio["diris"] is None
    ids, _, _ = lee(ext_camas.lee, {"camas-dengue.json": respondio})
    assert ids["camas-disponibles:PE"]["valor"] == 4219 and not [k for k in ids if "diris" in k]


def test_una_direccion_que_no_suma_no_borra_el_pais():
    def con(libres):
        dm0 = [{"S": [{"N": f"G{n}"} for n in range(6)], "C": ["LIMA SUR", 581, 529, libres, 0, 0]}]
        return {i for i in lee(ext_camas.lee, alterada("camas-dengue.json", lambda d: d.update(diris={"DS": [{"PH": [{"DM0": dm0}]}]})))[0]}
    bien, mal = con(52), con(50)
    assert bien - mal == {"camas-ocupacion-diris:lima-sur"} and "camas-disponibles:PE" in mal

@pytest.mark.parametrize("valores, esperadas", [
    (["LIMA SUR", 10, 8], 0),
    (["LIMA SUR", 10, 8, 2, 0, 0], 1),
])
def test_diris_opcional_valida_el_ancho_de_la_respuesta(valores, esperadas):
    columnas = [{"N": str(n)} for n in range(len(valores))]
    respuesta = {"DS": [{"PH": [{"DM0": [{"S": columnas, "C": valores}]}]}]}
    assert len(ext_camas._diris_o_nada(respuesta, datetime.fromisoformat(AHORA))) == esperadas
