"""El canal de Poechos a Piura al lado del limón: qué informes se piden, cuándo sale y qué dice. La historia es la que viene con el código y los informes son los del PECHP; las cifras
esperadas salieron de otro programa o se leyeron a mano."""
from __future__ import annotations

import gzip
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

pytest.importorskip("numpy")

from enso.cadenas import datos_riego as r  # noqa: E402
from enso.cadenas import documento  # noqa: E402
from enso.cadenas.refresco import Clave, Dato, FuenteCambio, escribe  # noqa: E402
from enso.cadenas.refresco import lee as lee_filas  # noqa: E402
from enso.nombre import UA  # noqa: E402
from enso.tablero.alimentos_refresco import Falla  # noqa: E402
from enso.tablero.ext_base import FuenteCaida  # noqa: E402
from test_cadenas_documento import carpeta  # noqa: E402, F401
from tools import cadenas_refresca as t  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "cadenas" / "riego-pechp.json.gz"
INFORMES = {date.fromisoformat(d): texto.encode() for d, texto in json.loads(gzip.decompress(FIX.read_bytes())).items()}
HISTORIA = lee_filas(t.FIJOS / f"{r.ARCHIVO}.csv.gz")
MEDIDOS = r._medidos(HISTORIA)
UN_DIA = timedelta(days=1)
#: El 1 de enero de 2027 el último informe era el del 30 de diciembre, que habla del 29.
HOY, VISTO = date(2027, 1, 1), date(2026, 12, 29)


def hasta(dia, filas=HISTORIA):
    return {k: d for k, d in filas.items() if k.fecha <= dia.isoformat()}


def con(cambia, medidos=MEDIDOS):
    """La historia con otros valores en esos días; ``None`` lo borra."""
    return {d: v for d, v in {**medidos, **cambia}.items() if v is not None}


def sale(medidos, hoy):
    """Lo que iría a la pantalla, con una lluvia cualquiera."""
    c = r.corte(medidos, hoy)
    return [r._a_la_pantalla(medidos, c, {"desde": "2026-12-07", "hasta": "2026-12-27", "mm": 390.1}, "otro programa")] if c else []


# --- Qué informes se piden ----------------------------------------------------------------------------------------------------

class Red:
    """Lo que el PECHP tiene publicado, y lo que se le pidió."""

    def __init__(self, informes):
        self.informes, self.pedidos = dict(informes), []

    def __call__(self, dia):
        self.pedidos.append(dia)
        return self.informes.get(dia)


def test_se_piden_los_dias_que_faltan_y_cada_informe_habla_del_dia_anterior():
    red, hoy = Red(INFORMES), date(2026, 12, 11)
    filas = r.lee(red, hasta(date(2026, 12, 6)), hoy)
    assert {k.fecha: d for k, d in filas.items() if k.fecha > "2026-12-06"} == {f"2026-12-{dia:02}": Dato(v, "2026-12-11") for dia, v in ((7, 12.40), (8, 0.81), (9, 0.99))}
    assert red.pedidos == [hoy, date(2026, 12, 10), date(2026, 12, 8), date(2026, 12, 9)], "el de hoy no ha salido; los de noviembre ya estaban"


def test_con_el_canal_al_dia_solo_se_mira_el_ultimo_informe():
    red = Red(INFORMES)
    assert r.lee(red, hasta(date(2026, 12, 9)), date(2026, 12, 10)) == hasta(date(2026, 12, 9)) and red.pedidos == [date(2026, 12, 10)]


def test_un_informe_que_no_estaba_se_vuelve_a_pedir_diez_dias_y_lo_que_sigue_a_la_historia_siempre():
    sin = con({date(2026, 12, 20): None, date(2026, 12, 19): None})
    assert r.faltan(sin, date(2026, 12, 30)) == [date(2026, 12, 21)] and r.faltan(sin, date(2026, 12, 29)) == [date(2026, 12, 20), date(2026, 12, 21)]
    veinte = r.faltan(MEDIDOS, date(2027, 1, 20))
    assert (veinte[0], veinte[-1], len(veinte)) == (date(2026, 12, 31), date(2027, 1, 19), 20), "la ronda estuvo tres semanas sin correr"


def test_el_informe_sin_ese_canal_deja_el_dia_en_blanco_y_no_en_cero():
    """Del 28 al 31 de octubre de 2024 el kilómetro 29,9 vino vacío: vale lo último medido, el 27, con su fecha."""
    filas = r.lee(Red(INFORMES), hasta(date(2024, 10, 26)), date(2024, 11, 1))
    assert max(filas).fecha == "2024-10-27" and filas[Clave(r.SERIE, r.LUGAR, "2024-10-27")].valor == 0.90


def test_si_los_informes_siguen_y_el_canal_no_vuelve_lo_dice():
    """A los cinco días lo último medido ya no se muestra: desde ahí la fuente lo cuenta como falla, con la fecha."""
    vacio = {date(2024, 11, 1) + UN_DIA * n: INFORMES[date(2024, 10, 30)].replace(b"30/10/2024", f"{date(2024, 11, 1) + UN_DIA * n:%d/%m/%Y}".encode()) for n in range(2)}
    antes = hasta(date(2024, 10, 27))
    assert r.lee(Red({**INFORMES, **vacio}), antes, date(2024, 11, 1)) == antes
    with pytest.raises(FuenteCambio, match="llegan hasta el 2024-11-02 y no traen el canal desde el 2024-10-27"):
        r.lee(Red({**INFORMES, **vacio}), antes, date(2024, 11, 2))


def test_sin_ningun_informe_en_cinco_dias_no_respondio():
    red = Red(INFORMES)
    assert r.el_ultimo(red, date(2026, 12, 15))[0] == date(2026, 12, 10)
    with pytest.raises(FuenteCaida) as e:
        r.el_ultimo(red, date(2026, 12, 16))
    assert e.value.tecnico == "ninguno del 2026-12-11 al 2026-12-16"


def test_un_informe_viejo_roto_no_se_lleva_a_los_demas_y_el_ultimo_roto_se_dice():
    roto, antes, avisos = b"<html>en mantenimiento</html>", hasta(date(2026, 12, 6)), []
    filas = r.lee(Red({**INFORMES, date(2026, 12, 9): roto}), antes, date(2026, 12, 10), avisos.append)
    assert sorted(k.fecha for k in filas if k.fecha > "2026-12-06") == ["2026-12-07", "2026-12-09"] and len(avisos) == 1 and "2026-12-09" in avisos[0]
    with pytest.raises(FuenteCaida):
        r.lee(Red({**INFORMES, date(2026, 12, 10): roto}), antes, date(2026, 12, 10), avisos.append)


def test_la_ultima_cifra_corregida_entra_y_conserva_el_dia_en_que_se_supo():
    k = Clave(r.SERIE, r.LUGAR, "2026-12-09")
    antes = hasta(date(2026, 12, 8)) | {k: Dato(40.65, "2026-12-10")}
    assert r.lee(Red(INFORMES), antes, date(2026, 12, 11))[k] == Dato(0.99, "2026-12-10")


# --- Cuánto suele llevar ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("dia", "de", "a", "anos"), [(VISTO, 9.2, 17.1, 10), (date(2027, 3, 1), 45.0, 48.3, 10), (date(2026, 6, 15), 18.2, 48.2, 10), (date(2026, 12, 15), 9.6, 17.8, 9)])
def test_lo_usual_es_lo_de_ocho_de_los_diez_anos_anteriores_en_esas_semanas(dia, de, a, anos):
    """Las cifras son de otro programa. En diciembre de 2023 faltaron 23 días de informes: para el 15 ese año no cuenta, y para el 29 sí."""
    assert r.usual(MEDIDOS, dia) == {"desde": de, "hasta": a, "anos": anos, "dentro": anos - 2}


def test_lo_que_lleva_este_ano_no_cambia_lo_usual():
    assert r.usual(con({VISTO - UN_DIA * n: 90.0 for n in range(60)}), VISTO) == r.usual(MEDIDOS, VISTO)


def test_con_menos_de_ocho_anos_no_hay_usual():
    """El 29 de diciembre de 2023 había siete con la mitad de los días o más: de 2016 a 2022."""
    assert r.usual(MEDIDOS, date(2023, 12, 29)) is None and r.usual(MEDIDOS, date(2024, 12, 29))["anos"] == 8


def test_el_29_de_febrero_tambien_tiene_usual():
    assert r.usual(MEDIDOS, date(2028, 2, 29)) == r.usual(MEDIDOS, date(2028, 2, 28))


# --- Cuándo sale ----------------------------------------------------------------------------------------------------------------

def test_el_corte_del_8_de_diciembre_de_2026():
    """La lluvia son las tres semanas de la serie: 204,7, 34,5 y 150,8 mm."""
    x, = r.arma(t.FIJOS, HOY, "otro programa")["riego"]
    assert (x["hoy"], x["bajo"], x["vence"]) == ({"valor": 1.86, "fecha": "2026-12-29"}, {"de": 5, "desde": "2026-12-08", "dias": 22}, "2027-01-03")
    assert x["serie"][0] == ["2026-11-08", 24.49] and x["serie"][-23:-20] == [["2026-12-07", 12.4], ["2026-12-08", 0.81], ["2026-12-09", 0.99]] and len(x["serie"]) == 52
    assert {k: x["lluvia"][k] for k in ("desde", "hasta", "mm")} == {"desde": "2026-12-07", "hasta": "2026-12-27", "mm": 390.0}
    assert x["frases"] == {
        "lleva": "El canal que trae agua de Poechos a Piura llevó 1,9 m³/s el 29 de diciembre, y menos de 5 desde el 8: barro y palizada taparon la toma. "
                 "En estas semanas, en 8 de los 10 años anteriores, llevó de 9 a 17.",
        "riega": "De él riegan los limoneros de Cieneguillo, en Sullana, donde del 7 al 27 de diciembre llovieron cerca de 390 mm. San Lorenzo, el valle de Piura con más limón, riega de otra represa."}


def test_un_corte_que_nadie_firmo_no_sale_y_se_dice(monkeypatch):
    monkeypatch.setattr(r, "CORTES", {})
    with pytest.raises(ValueError, match="desde el 2026-12-08 y nadie firmó"):
        r.arma(t.FIJOS, HOY, None)
    assert r.arma(t.FIJOS, VISTO + 6 * UN_DIA, None) == {"riego": []}, "sin corte que contar no hace falta firma"


def test_la_firma_de_un_corte_vale_solo_para_ese_y_su_causa_se_va_con_el(monkeypatch):
    suyo = r.CORTES[date(2026, 12, 8)]
    monkeypatch.setattr(r, "CORTES", {date(2026, 12, 8): suyo._replace(firma="la de ese corte")})
    assert r.arma(t.FIJOS, HOY, None)["riego"][0]["firma"] == "la de ese corte" and r.quien_firma(date(2027, 3, 1), None) is None and r.quien_firma(date(2027, 3, 1), "general") == "general"
    otro, = sale(con({date(2026, 12, 20): 5.0}), HOY)
    assert otro["causa"] is None and "y menos de 5 desde el 21. En estas" in otro["frases"]["lleva"]


# --- La lluvia que va al lado ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("desde", "corte", "son"), [(date(2026, 12, 8), date(2026, 12, 26), ("2026-12-07", "2026-12-20", 239.2)), (date(2026, 12, 7), date(2026, 12, 27), ("2026-12-07", "2026-12-27", 390.0)),
                                                     (date(2026, 12, 20), date(2026, 12, 31), ("2026-12-14", "2026-12-27", 185.3))])
def test_la_lluvia_va_en_semanas_enteras_desde_la_del_primer_dia_del_corte(desde, corte, son):
    x = r._llovio(t.FIJOS, desde, corte)
    assert (x["desde"], x["hasta"], x["mm"]) == son


def test_sin_la_lluvia_de_esas_semanas_no_sale():
    with pytest.raises(ValueError, match="semana del 2026-12-28: sin ella no sale"):
        r._llovio(t.FIJOS, date(2026, 12, 29), date(2027, 1, 6))


def test_si_a_la_lluvia_le_falta_una_semana_del_medio_no_se_suma_lo_demas(monkeypatch):
    de_verdad = r.limon_lluvia._lluvia

    def sin_una(*x):
        sale = de_verdad(*x)
        return sale._replace(mm={d: v for d, v in sale.mm.items() if d != date(2026, 12, 14)})
    monkeypatch.setattr(r.limon_lluvia, "_lluvia", sin_una)
    with pytest.raises(ValueError, match="semana del 2026-12-14"):
        r.arma(t.FIJOS, HOY, "otro programa")


@pytest.mark.parametrize(("mm", "desde", "dice"), [(9.9, "2026-12-07", "donde del 7 al 27 de diciembre casi no llovió."), (10, "2026-12-07", "donde del 7 al 27 de diciembre llovieron cerca de 10 mm."),
                                                   (394.9, "2026-11-30", "donde del 30 de noviembre al 27 de diciembre llovieron cerca de 390 mm.")])
def test_como_se_dice_la_lluvia(mm, desde, dice):
    assert dice in r._riega({"desde": desde, "hasta": "2026-12-27", "mm": mm})


# --- Cuándo no sale -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("dias", "salen"), [(7, 0), (8, 1)])
def test_la_limpieza_de_una_semana_no_sale(dias, salen):
    corte = date(2026, 12, 8)
    dia = corte + UN_DIA * (dias - 1)
    assert len(sale({d: v for d, v in MEDIDOS.items() if d <= dia}, dia + UN_DIA)) == salen


def test_en_cuanto_vuelve_el_agua_se_va_y_el_corte_empieza_de_nuevo():
    assert sale(con({VISTO: 5.0}), HOY) == []
    assert sale(con({date(2026, 12, 20): 5.0}), HOY)[0]["bajo"] == {"de": 5, "desde": "2026-12-21", "dias": 9}


@pytest.mark.parametrize(("faltan", "desde"), [(3, "2026-12-08"), (4, "2026-12-19")])
def test_tres_dias_sin_medir_no_cortan_la_cuenta_y_cuatro_si(faltan, desde):
    """Con cuatro días sin dato no se sabe si el agua volvió: se cuenta desde que se volvió a medir."""
    x, = sale(con({date(2026, 12, 18) - UN_DIA * n: None for n in range(faltan)}), HOY)
    assert x["bajo"]["desde"] == desde and [v for f, v in x["serie"] if f == "2026-12-18"] == [None]


def test_si_suele_llevar_asi_de_poco_no_es_noticia():
    """A mediados de noviembre de 2026, dos de los diez años anteriores llevaban menos de 5: lo usual empieza en 2,9."""
    dia = date(2026, 11, 15)
    poca = con({dia - UN_DIA * n: 1.0 for n in range(20)}, {d: v for d, v in MEDIDOS.items() if d <= dia})
    assert r.usual(poca, dia)["desde"] == 2.9 and sale(poca, dia) == []


@pytest.mark.parametrize(("hoy", "salen"), [(date(2027, 1, 3), 1), (date(2027, 1, 4), 0)])
def test_a_los_cinco_dias_de_lo_ultimo_medido_ya_no_habla_de_hoy(hoy, salen):
    assert len(sale(MEDIDOS, hoy)) == salen


def test_casi_cinco_no_se_redondea_a_cinco():
    assert "llevó 4,9 m³/s el 29 de diciembre, y menos de 5" in sale(con({VISTO: 4.97}), HOY)[0]["frases"]["lleva"]


def test_lo_usual_que_se_dibuja_cambia_con_las_semanas():
    """De diciembre a febrero se triplica: una sola banda diría que en febrero son normales 9."""
    seco = con({VISTO + UN_DIA * n: 1.0 for n in range(1, 50)})
    x, = sale(seco, VISTO + UN_DIA * 50)
    assert x["usuales"][-1] == [x["hoy"]["fecha"], x["normal"]["desde"], x["normal"]["hasta"]] == ["2027-02-16", 42.6, 48.3]
    assert [f for f, *_ in x["usuales"]][-2:] == ["2027-02-09", "2027-02-16"] and min(de for _, de, _ in x["usuales"]) < 12 and x["usuales"][0][0] >= x["serie"][0][0]


# --- En la ronda y en la página -------------------------------------------------------------------------------------------------

def _responde(publicados, pedidos):
    def atiende(peticion):
        dia = date.fromisoformat(peticion.url.path.rsplit("/", 1)[-1])
        pedidos.append((dia, peticion.headers["user-agent"]))
        return httpx.Response(200, content=publicados[dia]) if dia in publicados else httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(atiende))


@pytest.fixture
def sin_pausa(monkeypatch):
    monkeypatch.setattr(t.cadenas_agua.time, "sleep", lambda s: None)


def test_la_ronda_pide_cada_informe_una_vez_y_sigue_de_lo_que_ya_tiene(tmp_path, sin_pausa):
    pedidos, hoy = [], date(2026, 12, 11)
    fuente = t._riego(_responde(INFORMES, pedidos), tmp_path, hoy)
    marca, dato = fuente.marca(), fuente.lee()
    assert marca.startswith("2026-12-10 ") and fuente.hasta(dato) == "2026-12-29" and fuente.id in t.ronda.ENTERAS
    assert [d for d, _ in pedidos] == [hoy, date(2026, 12, 10)] and {ua for _, ua in pedidos} == {UA}
    t.ronda.guarda(tmp_path, r.ARCHIVO, {Clave(r.SERIE, r.LUGAR, "2026-12-30"): Dato(3.3, "2026-12-31")})
    assert t._riego(_responde(INFORMES, pedidos), tmp_path, hoy).lee()["filas"][Clave(r.SERIE, r.LUGAR, "2026-12-30")].valor == 3.3


def test_si_corrigen_el_ultimo_informe_la_ronda_lo_vuelve_a_leer(tmp_path, sin_pausa):
    dia = date(2026, 12, 10)
    marcas = {t._riego(_responde({dia: c}, []), tmp_path, dia).marca() for c in (INFORMES[dia], INFORMES[dia].replace(b"0.99", b"0.98"))}
    assert len(marcas) == 2


@pytest.mark.parametrize(("codigo", "causa"), [(403, "rechaza"), (503, "caida")])
def test_si_no_responde_lo_dice_y_no_insiste_en_la_misma_ronda(codigo, causa, tmp_path):
    """Con tres intentos por informe, un servidor caído se llevaba los treinta minutos de la ronda."""
    pedidos = []
    cliente = httpx.Client(transport=httpx.MockTransport(lambda p: pedidos.append(p.extensions["timeout"]["read"]) or httpx.Response(codigo)))
    with pytest.raises(Falla) as e:
        t._riego(cliente, tmp_path, HOY).marca()
    assert f"HTTP {codigo}" in e.value.detalle and e.value.causa == causa and pedidos == [30]


def _documento(carpeta, tmp, hoy, generado):  # noqa: F811
    escribe(tmp / f"{r.ARCHIVO}.csv.gz", HISTORIA)
    (tmp / "partes").mkdir()
    (tmp / "partes" / "riego.json").write_text(json.dumps(r.arma(tmp, hoy, "otro programa")), encoding="utf-8")
    return documento.con_partes(documento.arma(carpeta, date(2026, 12, 27), generado), tmp / "partes")


def test_pasa_la_revision_de_la_pagina_y_caduca_solo(carpeta, tmp_path):  # noqa: F811
    doc = _documento(carpeta, tmp_path, HOY, datetime(2027, 1, 1, 15, tzinfo=timezone.utc))
    (tmp_path / "salida.json").write_text(json.dumps(doc), encoding="utf-8")
    assert documento.revisa(tmp_path / "salida.json") == "" and len(doc["riego"]) == 1
    quedan = [len(documento.vigente({**doc, "generado": f"2027-01-04T{hora}:00Z"})["riego"]) for hora in ("04:59", "05:00")]
    assert quedan == [1, 0], "vale hasta el 3 de enero en Lima"
