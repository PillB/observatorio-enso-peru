"""De quién es el atraso de una fuente (enso/tablero/ext_ritmo.py). Los casos son del 28 de diciembre de 2026, cuando diez
filas decían «Atrasada» sin decir por qué, y de lo que puede pasar después: feriados, cambio de año, páginas que cambian."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from enso.tablero import ext_boletines, ext_ritmo, externo
from enso.tablero.ext_base import PERU, Contexto, FuenteCaida, Lectura, desde_iso, en_claro, indicador, iso, pedir_de

FIXTURES = Path(__file__).parent / "fixtures" / "tablero" / "externo"
FUENTES = {f.id: f for f, _ in externo.LECTORES}
CONTINUAS = {"senamhi-avisos", "senamhi-umbrales", "senamhi-rios", "senamhi-embalses", "autodema-embalses", "senamhi-sonics-vias", "sunass-cortes",
             "enfen", "titulares", "declaraciones", "inaigem-lagunas",
             # Se consultan en cada corrida: un día sin hechos nuevos no es un atraso. Si dejan de llegar lo dice su plazo.
             "minem-emergencias", "minem-emergencia", "contraloria-medicinas", "contraloria-faltantes", "ayuda-alimentaria", "ayuda-alimentaria-lugares", "defensoria-notas",
             "defensoria-protestas", "sunass-detalle", "agua-notas", "mtc-tramos", "mtc-notas", "sutran-alertas", "osinergmin-luz", "osinergmin-cortes"}


def atraso(id_: str, hasta: str, ahora: str, avisos=()):
    return ext_ritmo.explica(FUENTES[id_], Lectura([], desde_iso(hasta), avisos=list(avisos)), desde_iso(ahora))


def ficha(id_: str, estado: str, **mas) -> dict:
    f = FUENTES[id_]
    return {"id": id_, "institucion": f.institucion, "producto": f.producto, "url": f.url, "clase": f.clase, "estado": estado,
            "datosHasta": None, "detalle": None, **mas}


def avisa(fichas, atrasos=None, estado=None, ahora="2026-12-28T20:00:00Z") -> list[tuple]:
    ctx = Contexto(desde_iso(ahora), None, {} if estado is None else estado)
    return [(a["fuente"], a["causa"], a["desde"]) for a in ext_ritmo.por_avisar(ctx, fichas, atrasos or {})]


# --- Calendario ----------------------------------------------------------------------------------------------------------

def test_los_feriados_que_se_mueven_y_los_fijos():
    # Domingos de Pascua publicados: 2024, 2025, 2026, 2027 y 2038 (el más tardío posible)
    for dia in ("2024-03-31", "2025-04-20", "2026-04-05", "2027-03-28", "2038-04-25"):
        pascua = date.fromisoformat(dia)
        assert [ext_ritmo.feriado(pascua - timedelta(days=n)) for n in (4, 3, 2, 1, 0)] == [False, True, True, False, False], dia
    assert ext_ritmo.feriado(date(2026, 12, 25)) and not ext_ritmo.feriado(date(2026, 12, 24))


@pytest.mark.parametrize("ultimo, debe", [
    ("2026-12-14T11:00:00Z", "2026-12-18T04:59:59Z"),  # lunes: el del martes, hasta el jueves
    ("2026-12-23T11:00:00Z", "2026-12-30T04:59:59Z"),  # Navidad y fin de semana: el del 24, hasta el martes 29
    ("2026-12-30T11:00:00Z", "2027-01-06T04:59:59Z"),  # Año Nuevo: el del 31, hasta el martes 5
])
def test_el_mercado_no_se_espera_en_feriados(ultimo, debe):
    antes, despues = iso(desde_iso(debe)), iso(desde_iso(debe) + timedelta(hours=1))
    assert getattr(atraso("midagri-mercado", ultimo, antes), "desde", None) is None, "todavía no toca"
    assert iso(atraso("midagri-mercado", ultimo, despues).desde) == debe


def test_en_semana_santa_vence_antes_de_que_toque_el_siguiente():
    # el del miércoles 24 de marzo de 2027 vale 6 días y el siguiente se espera hasta el miércoles 31
    a = atraso("midagri-mercado", "2027-03-24T11:00:00Z", "2027-03-30T12:00:00Z")
    assert a.causa == "institucion" and a.desde is None and "se espera hasta el 31/03" in a.dice


# --- De quién es ---------------------------------------------------------------------------------------------------------

def test_las_fuentes_del_28_de_diciembre():
    ahora = "2026-12-28T19:32:00Z"
    casos = {"senamhi-quebradas": ("2026-12-27T05:00:00Z", "28/12 a las 13:00"), "mtc-vias": ("2026-12-27T05:00:00Z", "28/12 a las 00:00"),
             "cdc-leptospirosis-boletin": ("2026-12-06T04:59:59Z", "24/12")}
    for id_, (hasta, cuando) in casos.items():
        a = atraso(id_, hasta, ahora)
        assert a.causa == "institucion" and a.dice.endswith(f"debía estar el {cuando}"), a
        assert FUENTES[id_].institucion in a.dice


def test_las_vias_tienen_dos_reportes_al_dia():
    noche, manana = "2026-12-27T17:00:00Z", "2026-12-28T05:00:00Z"
    assert atraso("mtc-vias", noche, "2026-12-28T13:00:00Z") is None and atraso("mtc-vias", manana, "2026-12-29T05:00:00Z") is None
    assert atraso("mtc-vias", noche, "2026-12-28T19:00:00Z").dice.endswith("debía estar el 28/12 a las 08:00")
    assert atraso("mtc-vias", manana, "2026-12-29T05:01:00Z").dice.endswith("debía estar el 29/12 a las 00:00")


@pytest.mark.parametrize("id_", ["mtc-vias", "mtc-tramos"])
def test_la_ficha_de_vias_no_dice_al_dia_si_ya_debia_haber_otro_reporte(id_):
    """El del 27 en la noche seguía «Al día» a las 9 PM del 28. Sus cifras no se quitan: valen hasta las 36 horas."""
    def lee(ahora):
        hasta = desde_iso("2026-12-27T17:00:00Z")
        fila = indicador(f"{'vias' if id_ == 'mtc-vias' else 'tramo'}:PE", "transporte", "x", "tramos", FUENTES[id_], PERU, 6, hasta)
        ctx = Contexto(desde_iso(ahora), None, {})
        f, [i], _ = externo.lee_fuente(FUENTES[id_], lambda _: Lectura([fila], hasta, None, "Reporte de la noche del 27/12"), ctx)
        return f["estado"], f["detalle"], i["estado"], i["valor"]
    assert lee("2026-12-28T15:59:00Z") == ("ok", "Reporte de la noche del 27/12", "vigente", 6)
    assert lee("2026-12-28T16:00:00Z") == ("atrasado", "Reporte de la noche del 27/12. Ya debía haber otro reporte desde el 28/12 a las 08:00", "vigente", 6)


def test_una_fuente_sin_dos_turnos_no_cambia():
    hasta = desde_iso("2026-12-01T05:00:00Z")
    assert ext_ritmo.sin_el_siguiente(FUENTES["inei-precios"], Lectura([], hasta), desde_iso("2026-12-28T20:00:00Z")) is None


def test_nadie_esta_atrasado_antes_de_que_toque():
    assert atraso("senamhi-quebradas", "2026-12-27T05:00:00Z", "2026-12-28T18:00:00Z") is None
    assert atraso("senamhi-quebradas", "2026-12-27T05:00:00Z", "2026-12-28T18:00:01Z") is not None
    assert atraso("cdc-diarreas", "2026-12-20T04:59:59Z", "2027-01-02T04:00:00Z").desde == desde_iso("2027-01-01T04:59:59Z"), "doce días"
    assert atraso("cdc-leptospirosis", "2026-12-28T13:00:00Z", "2026-12-30T04:59:00Z") is None
    assert atraso("cdc-leptospirosis", "2026-12-28T13:00:00Z", "2026-12-30T05:00:00Z").dice.endswith("debía estar el 29/12 a las 23:59")
    assert atraso("minsa-camas-dengue", "2026-12-28T14:00:00Z", "2026-12-29T20:00:00Z") is None
    assert atraso("cdc-diarreas", "2027-01-03T04:59:59Z", "2027-01-14T12:00:00Z") is None  # una semana que cruza el año


@pytest.mark.parametrize("codigo, causa", [("tablero-fuente-caida", "lectura"), ("tablero-edicion-pendiente", "nuestro"),
                                           ("tablero-fila-ilegible", "institucion")])
def test_lo_que_no_pudimos_leer_no_se_le_achaca_a_la_institucion(codigo, causa):
    a = atraso("cdc-diarreas", "2026-12-06T04:59:59Z", "2026-12-28T19:32:00Z", [(codigo, "se sigue con la anterior: el texto cambió")])
    assert a.causa == causa and ("el texto cambió" in a.dice) == (causa != "institucion")


def test_lo_que_trae_nuestro_equipo_es_nuestro():
    assert atraso("defunciones", "2026-12-24T05:00:00Z", "2026-12-28T19:32:00Z").causa == "nuestro"


def test_cada_fuente_tiene_ritmo_o_se_sabe_que_es_continua():
    automaticas = {f.id for f in FUENTES.values() if f.clase != "manual"}
    assert set(ext_ritmo.RITMOS) | CONTINUAS == automaticas and not set(ext_ritmo.RITMOS) & CONTINUAS


def test_el_documento_dice_la_causa_y_no_cambia_el_plazo():
    fuente, hasta = FUENTES["cdc-diarreas"], desde_iso("2026-12-06T04:59:59Z")
    fila = indicador("x:PE", "salud", "n", "u", fuente, dict(PERU), 1, hasta, atrasado="El último boletín llega hasta el 05/12")
    ctx = Contexto(desde_iso("2026-12-28T19:32:00Z"), None, {})
    f, _, _ = externo.lee_fuente(fuente, lambda _: Lectura([fila], hasta, detalle="otra cosa"), ctx)
    assert (f["estado"], f["maxAtrasoHoras"]) == ("atrasado", 312) and f["detalle"].startswith("MINSA, CDC Perú no muestra nada más nuevo")
    ctx.ahora = desde_iso("2026-12-10T12:00:00Z")
    assert externo.lee_fuente(fuente, lambda _: Lectura([{**fila, "estado": "ok"}], hasta, detalle="otra cosa"), ctx)[0]["detalle"] == "otra cosa"


# --- Leptospirosis: la edición que ya salió y no se bajó -----------------------------------------------------------------

def _lepto(pagina) -> list[tuple[str, str]]:
    estado = json.loads((FIXTURES / "estado-inicial.json").read_text())
    pedir = (lambda n, u: pagina.encode()) if pagina else pedir_de(Path("/no-existe"))
    return ext_boletines.boletin_lepto(Contexto(desde_iso("2026-12-24T12:00:00Z"), pedir, estado)).avisos


def test_leptospirosis_mira_si_ya_salio_otra_edicion():
    enlace = "https://www.dge.gob.pe/portal/docs/vigilancia/sala/{}/leptospirosis.pdf"
    assert _lepto(enlace.format("2026/SE48")) == []
    for nueva in ("2026/SE49", "2027/SE01"):  # el año manda sobre la semana
        [(codigo, dice)] = _lepto(enlace.format(nueva))
        assert codigo == "tablero-edicion-pendiente" and f"SE {int(nueva[-2:])} de {nueva[:4]}" in dice
    assert _lepto("la página cambió")[0][0] == _lepto(None)[0][0] == "tablero-fuente-caida"


# --- A quién se avisa ----------------------------------------------------------------------------------------------------

def test_se_avisa_desde_que_toca_mas_un_margen():
    hasta = "2026-12-27T05:00:00Z"  # debía estar a las 18:00 UTC del 28; margen de un cuarto de día
    f = [ficha("senamhi-quebradas", "atrasado", datosHasta=hasta)]
    for ahora, n in (("2026-12-28T23:59:59Z", 0), ("2026-12-29T00:00:00Z", 1)):
        assert len(avisa(f, {"senamhi-quebradas": atraso("senamhi-quebradas", hasta, ahora)}, ahora=ahora)) == n


def test_una_falla_se_avisa_a_las_tres_horas_y_se_olvida_al_volver():
    estado: dict = {}
    mala, buena = [ficha("sunass-cortes", "error", detalle="no respondió")], [ficha("sunass-cortes", "ok")]
    assert avisa(mala, estado=estado, ahora="2026-12-28T12:00:00Z") == []
    assert avisa(mala, estado=estado, ahora="2026-12-28T14:59:00Z") == []
    assert avisa(mala, estado=estado, ahora="2026-12-28T15:00:00Z") == [("sunass-cortes", "lectura", "2026-12-28T12:00:00Z")]
    assert avisa(buena, estado=estado, ahora="2026-12-28T16:00:00Z") == [] and estado["fallas"] == {}
    assert avisa(mala, estado=estado, ahora="2026-12-28T17:00:00Z") == [], "una falla nueva empieza a contar de cero"


def test_una_edicion_nueva_que_no_se_lee_se_avisa_aunque_la_anterior_no_haya_vencido():
    ahora = "2026-12-12T12:00:00Z"
    for codigo, tras, causa in (("tablero-fuente-caida", 3, "lectura"), ("tablero-edicion-pendiente", 30, "nuestro")):
        a = {"cdc-leptospirosis-boletin": atraso("cdc-leptospirosis-boletin", "2026-12-06T04:59:59Z", ahora, [(codigo, "x")])}
        estado: dict = {}
        f = [ficha("cdc-leptospirosis-boletin", "ok")]
        despues = [iso(desde_iso(ahora) + timedelta(hours=h)) for h in (0, tras - 0.1, tras)]
        assert [[c for _, c, _ in avisa(f, a, estado, h)] for h in despues] == [[], [], [causa]]


def test_lo_manual_no_se_avisa_y_lo_nuestro_dice_que_es_nuestro():
    estado = {"fallas": {i: "2026-12-20T00:00:00Z" for i in ("indeci-impacto", "defunciones", "titulares")}}
    dicho = avisa([ficha("indeci-impacto", "sin_dato"), ficha("defunciones", "sin_dato"), ficha("titulares", "atrasado")], estado=estado)
    assert [(i, c) for i, c, _ in dicho] == [("defunciones", "nuestro"), ("titulares", "nuestro")]


def test_la_corrida_guarda_desde_cuando_falla_cada_una(tmp_path):
    """Todas menos la lista de la SUTRAN: antes de la primera entrega del equipo no hay nada que avisar."""
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    a = ["--fixtures", str(vacia), "--out", str(tmp_path / "d.json"), "--estado", str(tmp_path / "e.json"), "--reporte", str(tmp_path / "r.json")]
    for hora, avisadas in (("12", 0), ("15", sum(f.clase != "manual" and f.id != "sutran-alertas" for f in FUENTES.values()))):
        assert externo.main([*a, "--ahora", f"2026-12-28T{hora}:00:00Z"]) == 1
        assert len(json.loads((tmp_path / "r.json").read_text())["atrasos"]) == avisadas


# --- Lo que lee una persona ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tecnico, claro", [
    ("TooSlow: la respuesta no terminó de llegar a tiempo (30 s)", "su respuesta no terminó de llegar a tiempo"),
    ("omitido: se agotó el tiempo de la corrida para estos pedidos", "no alcanzó el tiempo de nuestra lectura; se vuelve a intentar en la siguiente"),
    ("omitido: el servidor suma 3 fallos seguidos en esta corrida", "su servidor falló varias veces seguidas"),
    ("HTTP 403 <html>…", "no respondió (HTTP 403)"), ("ValueError_raro x", "no respondió"), ("ReadTimeout: ", "no respondió a tiempo")])
def test_lo_tecnico_se_queda_en_el_registro(tecnico, claro):
    assert en_claro(tecnico) == claro
