"""El reporte diario del MIDAGRI en lugar del SIEA mientras calla: cuándo se le pregunta, qué cambia en la página y qué no. Sin red; las cifras, inventadas, y las cuentas a mano."""
from __future__ import annotations

from datetime import date, timedelta

import httpx
import pytest

pytest.importorskip("numpy")

from test_cadenas_documento import carpeta  # noqa: E402, F401 — fixture
from test_cadenas_ronda import AHORA, UN_DIA, Mundo, mundo  # noqa: E402, F401 — fixture

from enso.cadenas import documento, reemplazo  # noqa: E402
from enso.cadenas import ronda as r  # noqa: E402
from enso.cadenas.refresco import Clave, Dato, lee  # noqa: E402
from enso.tablero.alimentos_refresco import Falla  # noqa: E402
from enso.tablero.ext_base import FuenteCaida  # noqa: E402
from tools import cadenas_refresca as t  # noqa: E402

MARTES, JUEVES = date(2026, 12, 29), date(2026, 12, 31)
ID = "siea-reemplazo"


# --- Cuándo se le pregunta --------------------------------------------------------------------------------------------------

def _falla(desde):
    return {"desde": desde}


@pytest.mark.parametrize(("ingreso", "precio", "falla", "hoy", "pregunta"), [
    (MARTES, MARTES, None, JUEVES, False),                                    # falta el miércoles: el SIEA informa al día siguiente, y puede ser más tarde
    (MARTES, MARTES, None, JUEVES + UN_DIA, True),                            # faltan miércoles y jueves, aunque responda
    (MARTES, MARTES, _falla("2026-12-31T04:59:00Z"), JUEVES, True),           # calla desde las 23:59 de ayer en Lima
    (MARTES, MARTES, _falla("2026-12-31T05:00:00Z"), JUEVES, False),          # calla desde la medianoche: es de hoy
    (date(2026, 12, 30), date(2026, 12, 30), _falla("2026-12-30T12:00:00Z"), JUEVES, False),  # calla desde ayer y ya había dado todo
    (date(2026, 12, 27), date(2026, 12, 26), None, MARTES, False),            # el martes, con el precio hasta el sábado: el domingo nunca hay, falta uno
    (date(2026, 12, 28), date(2026, 12, 25), None, MARTES, True),             # las toneladas al día y el precio no: faltan el del sábado y el del lunes
    (date(2026, 12, 26), date(2026, 12, 28), None, MARTES, True),             # y al revés: de toneladas faltan domingo y lunes
])
def test_se_pregunta_si_calla_desde_ayer_o_si_faltan_dos_dias(ingreso, precio, falla, hoy, pregunta):
    assert reemplazo.hace_falta({"siea-ingreso": ingreso, "siea-precio-lima": precio}, falla, hoy) is pregunta


def test_se_usa_solo_lo_que_sigue_al_ultimo_dia_de_cada_archivo():
    """Lo que el SIEA calló dentro de un día que sí dio (una variedad que no se vendió) no lo llena el reporte."""
    precio, ingreso = ({Clave(s, "lima-mayor", f"2026-12-{dia}"): Dato(1.0, "2026-12-31") for dia in (28, 29, 30)} for s in ("precio-mayor.papa", "ingreso.papa"))
    salen = reemplazo.despues({"siea-precio-lima": precio, "siea-ingreso": ingreso}, {"siea-precio-lima": MARTES, "siea-ingreso": date(2026, 12, 28)})
    assert {a: [k.fecha for k in filas] for a, filas in salen.items()} == {"siea-precio-lima": ["2026-12-30"], "siea-ingreso": ["2026-12-29", "2026-12-30"]}


def test_se_pide_desde_el_archivo_mas_atrasado_y_lo_que_trae_de_mas_no_entra():
    """El reporte cuenta también las toneladas de cada variedad, que nadie usa."""
    pedidos, hasta = [], {"siea-ingreso": date(2026, 12, 27), "siea-precio-lima": MARTES}
    trae = {"siea-ingreso": [], "siea-precio-lima": [], "siea-ingreso-variedad": [("ingreso.papa.blanca", "lima-mayor", date(2026, 12, 30), 1.0, JUEVES)]}
    f = reemplazo.fuente(reemplazo.Reemplazo(ID, "", "", lambda *x: pedidos.append(x) or "m", lambda *x: pedidos.append(x) or trae), hasta, dict.fromkeys(hasta, {}), JUEVES)
    assert (f.marca(), f.lee()["filas"]) == ("m", dict.fromkeys(hasta, {})) and pedidos == [(date(2026, 12, 28), JUEVES)] * 2


# --- La ronda ---------------------------------------------------------------------------------------------------------------

def _no_responde(*_):
    raise Falla("caida", "el SIEA no respondió, HTTP 503")


class ConReporte(Mundo):
    """El mundo de la ronda con otros días: ``verdad`` es lo que el SIEA habría dicho, y el reporte dice lo mismo sin los sábados ni los precios del domingo."""

    def __init__(self, carpeta, tmp, hasta):  # noqa: F811
        super().__init__(carpeta, tmp)
        self.calla, self.con_reporte, self.pedidos_al_reporte, self.sale, self.atraso = False, True, [], "uno", 0
        for a, filas in self.dice.items():
            martes = [f for f in filas if f[2] == MARTES]
            dias = [MARTES + UN_DIA * n for n in range(1, (hasta - MARTES).days + 1)]
            filas += [(s, lugar, dia, v + n / 4, dia) for n, dia in enumerate(dias, 1) for s, lugar, _, v, _ in martes]

    def lee(self, desde, hoy):
        return super().lee(desde, hoy - self.atraso * UN_DIA)

    def reporte(self, desde, hoy):
        self.pedidos_al_reporte.append((desde, hoy))
        return {a: [f for f in self.dice[a] if desde <= f[2] < hoy and f[2].weekday() not in callan] for a, callan in (("siea-ingreso", (5,)), ("siea-precio-lima", (5, 6)))}

    def piezas(self):
        p = super().piezas()
        siea = p.de_dias[0]._replace(marca=_no_responde if self.calla else lambda: self.marca)
        suyo = reemplazo.Reemplazo(ID, "MIDAGRI, reporte diario", "cada día hábil", lambda desde, hoy: self.sale, lambda *x: self.reporte(*x))
        return p._replace(de_dias=[siea, p.de_dias[1]], reemplazo=suyo if self.con_reporte else None)

    def historia(self):
        return {k: v for k, v in self.archivos().items() if k.startswith(("historia", "revisiones"))}


@pytest.fixture
def dos(carpeta, tmp_path, monkeypatch):  # noqa: F811
    """Dos ramas iguales con el SIEA hasta el martes 29 y una ronda hecha el miércoles. En una el SIEA va a callar."""
    monkeypatch.setattr(r.cultivos_pantalla, "arma", lambda datos, corte: [])
    sano, roto = (ConReporte(carpeta, tmp_path / x, date(2027, 1, 12)) for x in ("sano", "roto"))
    for m in (sano, roto):
        m.corre(AHORA - UN_DIA)
    roto.calla = True
    return sano, roto


def _cuentas_de_semanas(m):
    return _semanas(m), m.doc()["origenes"], m.doc()["aportes"]


def _pasa(m, dias, desde=AHORA):
    """Una ronda al día. Devuelve el estado de la última."""
    for n in range(dias):
        m.marca = m.sale = str(n)
        estado = m.corre(desde + n * UN_DIA)
    return estado


def _nodos(m):
    return {n["id"]: n for n in m.doc()["nodos"]}


def _semanas(m):
    return {i: [n.get(k) for k in ("hoy", "serie", "normal", "usuales")] for i, n in _nodos(m).items() if n["serie"]}


def test_si_el_siea_calla_el_precio_y_los_dias_sueltos_siguen_con_las_mismas_cifras(dos):
    sano, roto = dos
    _pasa(sano, 2), _pasa(roto, 2)
    a, b = _nodos(sano), _nodos(roto)
    for alimento in documento.ALIMENTOS:
        assert b[f"precio-{alimento}"]["reciente"] == a[f"precio-{alimento}"]["reciente"] and b[f"precio-{alimento}"]["reciente"]["fecha"] == "2026-12-31"
        assert b[f"abasto-{alimento}"]["sueltos"] == a[f"abasto-{alimento}"]["sueltos"]
    assert [x["fecha"][-2:] for x in b["abasto-papa"]["sueltos"]] == ["28", "29", "30", "31"]
    assert documento.revisa(roto.rama / "cadenas.json") == ""


def test_la_pagina_dice_de_donde_salieron_esos_dias_y_solo_de_lo_que_sale_de_ahi(dos):
    _, roto = dos
    _pasa(roto, 2)
    fuentes = {i: n["fuente"]["institucion"] for i, n in _nodos(roto).items() if n["fuente"]}
    del_reporte = {i for i, dice in fuentes.items() if "desde el 30 de diciembre, su reporte diario del Gran Mercado" in dice}
    assert del_reporte == {f"{x}-{a}" for x in ("abasto", "precio") for a in documento.ALIMENTOS}, "los precios del puesto no los dice el reporte"


@pytest.fixture
def callan_el_domingo(dos):
    """El SIEA calla el domingo 3, con el sábado 2 ya dado, y pasan tres rondas: una rama con el reporte y otra sin él."""
    con, sin = dos
    sin.con_reporte = False
    for calla, dias, desde in ((False, 4, AHORA), (True, 3, AHORA + 4 * UN_DIA)):
        for m in dos:
            m.calla = calla
            _pasa(m, dias, desde)
    assert max(k.fecha for k in r.historia(con.rama, "siea-ingreso")) == "2027-01-02"
    return con, sin


def test_una_semana_con_dias_del_reporte_no_se_cierra_ni_mueve_ninguna_cuenta_de_semanas(callan_el_domingo):
    """Al ingreso le falta un día y el reporte lo trae. Sumaría siete, sin que nadie diga de dónde vino lo del domingo."""
    con, sin = callan_el_domingo
    papa = _nodos(con)["abasto-papa"]
    assert _cuentas_de_semanas(con) == _cuentas_de_semanas(sin) and papa["hoy"]["fecha"] == "2026-12-27"
    assert [x["fecha"] for x in papa["sueltos"]][-3:] == ["2027-01-03", "2027-01-04", "2027-01-05"]
    assert [_nodos(m)["precio-papa"]["reciente"]["fecha"] for m in (con, sin)] == ["2027-01-05", "2027-01-02"]


def test_cinco_dias_de_precio_cierran_una_semana_y_con_tres_del_reporte_no(dos):
    """El SIEA calla el miércoles 30. De esa semana dio dos días de precio, y el reporte los otros tres: con cinco ya se cerraría, a medias de cada uno."""
    con, sin = dos
    con.calla, sin.con_reporte = True, False
    _pasa(con, 6), _pasa(sin, 6)
    assert _nodos(con)["precio-papa"]["reciente"]["fecha"] == "2027-01-04" and _semanas(con) == _semanas(sin)
    assert _semanas(con)["precio-cinco"][1][-1] == ["2027-01-03", None], "la semana existe y no se sabe a cuánto estuvo"


def test_si_el_siea_vuelve_con_un_dia_menos_ese_dia_sigue_saliendo_del_reporte(dos):
    """Falta uno solo, que es lo de siempre, y no se vuelve a preguntar. Pero la página ya lo había dicho: no retrocede."""
    _, roto = dos
    _pasa(roto, 3)
    assert _nodos(roto)["precio-papa"]["reciente"]["fecha"] == "2027-01-01"
    roto.calla, roto.atraso, roto.marca, antes = False, 1, "volvió", len(roto.pedidos_al_reporte)
    estado = roto.corre(AHORA + 2 * UN_DIA + timedelta(hours=3))
    assert (estado["siea"]["hasta"], estado[ID]["enEspera"], len(roto.pedidos_al_reporte)) == ("2026-12-31", True, antes)
    assert _nodos(roto)["precio-papa"]["reciente"]["fecha"] == "2027-01-01"


def test_lo_del_reporte_no_entra_en_la_historia_y_cuando_el_siea_vuelve_no_queda_nada_suyo(dos):
    sano, roto = dos
    antes = roto.historia()
    _pasa(sano, 6), _pasa(roto, 5)
    assert roto.historia() == antes and {k.fecha for k in r.historia(roto.rama / "respaldo", "siea-precio-lima")} == {"2026-12-30", "2026-12-31", "2027-01-01"}, "sin el sábado 2 ni el domingo 3"
    roto.calla = False
    roto.marca = "volvió"
    estado = roto.corre(AHORA + 5 * UN_DIA)
    assert estado["siea"]["falla"] is None and estado[ID]["enEspera"] is True and not (roto.rama / "revisiones.csv").exists()
    a, b = sano.doc(), roto.doc()
    assert a["nodos"] == b["nodos"] and a["origenes"] == b["origenes"]


def test_quien_pronostica_y_quien_firma_no_ven_lo_del_reporte(dos, monkeypatch):
    """El lunes 4, con el SIEA callado desde el 30: la carpeta que reciben llega al martes 29. Lo mismo quien calcula las alzas, el calor y el flete."""
    _, roto = dos
    vistas = {}

    def mira(quien):
        def f(datos, rama, *_):
            vistas[quien] = max(k.fecha for k in lee(datos / "siea-precio-lima.csv.gz"))
            return "x"
        return f
    monkeypatch.setattr(r, "CADA_RONDA", tuple((i, n, mira(i)) for i, n, _ in r.CADA_RONDA))
    piezas = roto.piezas
    monkeypatch.setattr(roto, "piezas", lambda: piezas()._replace(firma=mira("firma"), sella=mira("sello")))
    _pasa(roto, 5)
    assert vistas == dict.fromkeys(["firma", "sello", "limites", "calendario", "alzas", "limon-lluvia", "flete", "sustitutos", "riego", "caras"], "2026-12-29")
    assert _nodos(roto)["precio-papa"]["reciente"]["fecha"] == "2027-01-01"


# --- Su renglón en el estado ------------------------------------------------------------------------------------------------

def test_mientras_el_siea_responde_no_se_le_pregunta_y_no_es_una_falla(dos):
    sano, _ = dos
    estado = _pasa(sano, 3)
    assert sano.pedidos_al_reporte == [] and estado[ID]["enEspera"] is True and estado[ID]["falla"] is None and not (sano.rama / "respaldo").exists()
    assert t._renglon(estado[ID]) == "MIDAGRI, reporte diario: no hizo falta preguntarle"


def test_si_el_reporte_tampoco_responde_lo_dice_en_su_renglon_y_la_pagina_sigue_con_lo_ultimo(dos, monkeypatch):
    _, roto = dos
    _pasa(roto, 2)
    monkeypatch.setattr(roto, "reporte", _no_responde)
    roto.sale = "tres"
    estado = roto.corre(AHORA + 2 * UN_DIA)
    assert estado[ID]["falla"]["causa"] == "caida" and estado[ID]["hasta"] == "2026-12-31" and "enEspera" not in estado[ID]
    assert estado["documento"]["falla"] is None and _nodos(roto)["precio-papa"]["reciente"]["fecha"] == "2026-12-31"


def test_los_reportes_se_bajan_otra_vez_solo_si_salio_uno_mas(dos):
    """Ocho rondas al día con el SIEA caído no son ocho descargas. Tampoco un feriado largo en que el reporte no trae nada nuevo."""
    _, roto = dos
    roto.dice["siea-ingreso"] = [f for f in roto.dice["siea-ingreso"] if f[2] <= MARTES]
    roto.dice["siea-precio-lima"] = [f for f in roto.dice["siea-precio-lima"] if f[2] <= MARTES]
    for horas in (24, 27, 30):
        estado = roto.corre(AHORA + timedelta(hours=horas))
    assert roto.pedidos_al_reporte == [(MARTES + UN_DIA, date(2027, 1, 1))] and estado[ID]["falla"] is None and estado[ID]["hasta"] == "2026-12-29"
    roto.sale = "salió otro"
    roto.corre(AHORA + timedelta(hours=33))
    assert len(roto.pedidos_al_reporte) == 2


def test_cada_dia_conserva_cuando_se_supo_y_vale_lo_que_dice_el_ultimo_reporte(dos):
    _, roto = dos
    _pasa(roto, 2)
    papa = Clave("precio-mayor.papa", "lima-mayor", "2026-12-31")
    primero = r.historia(roto.rama / "respaldo", "siea-precio-lima")[papa]
    roto.dice["siea-precio-lima"] = [(s, lugar, dia, 9.0 if (s, str(dia)) == (papa.serie, papa.fecha) else v, p) for s, lugar, dia, v, p in roto.dice["siea-precio-lima"]]
    roto.sale = "tres"
    roto.corre(AHORA + 2 * UN_DIA)
    assert primero.publicado == "2027-01-01" and r.historia(roto.rama / "respaldo", "siea-precio-lima")[papa] == Dato(9.0, "2027-01-01")


def test_sin_la_historia_del_siea_no_hay_a_que_seguir(carpeta, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(r.cultivos_pantalla, "arma", lambda datos, corte: [])
    m = ConReporte(carpeta, tmp_path / "m", date(2027, 1, 2))
    m.calla = True
    estado = m.corre()
    assert ID not in estado and "todavía no hay historia de siea" in estado["documento"]["falla"]["detalle"]


def test_si_ninguna_fuente_responde_la_ronda_se_da_por_perdida_aunque_sus_cuentas_salgan(dos, monkeypatch):
    """Con la historia guardada, el documento, el calor y las alzas se arman igual: eso no dice que alguien haya respondido."""
    sano, _ = dos
    p = sano.piezas()
    callan = p._replace(de_dias=[f._replace(marca=_no_responde) for f in p.de_dias], otras=[f._replace(marca=_no_responde) for f in p.otras])
    estado = r.corre(sano.rama, callan, AHORA)
    bien = [x["id"] for x in estado["fuentes"] if not x["falla"]]
    assert {"documento", "alzas", ID} <= set(bien) and t.sirve(estado) is False
    una = callan._replace(otras=p.otras)
    assert t.sirve(r.corre(sano.rama, una, AHORA)) is True


# --- La red -----------------------------------------------------------------------------------------------------------------

def test_lo_que_se_le_pasa_al_lector_del_reporte_y_la_causa_si_no_responde(monkeypatch, capsys):
    pedidos = []
    monkeypatch.setattr(t.cadenas_respaldo, "lee_boletin", lambda cliente, desde, hoy, avisa: pedidos.append((desde, hoy)) or avisa("una variedad nueva") or {"x": []})

    def rechaza(*_):
        raise FuenteCaida("www.gob.pe no respondió", "HTTP 403, 9 bytes")
    monkeypatch.setattr(t.cadenas_respaldo, "marca_boletin", rechaza)
    con = t.piezas(httpx.Client(), None, JUEVES).reemplazo
    assert con.lee(MARTES, JUEVES) == {"x": []} and pedidos == [(MARTES, JUEVES)] and capsys.readouterr().out == "::warning::una variedad nueva\n"
    monkeypatch.setattr(t.cadenas_respaldo, "lee_boletin", rechaza)
    for pregunta in (con.marca, con.lee):
        with pytest.raises(Falla) as e:
            pregunta(MARTES, JUEVES)
        assert e.value.causa == "rechaza"
