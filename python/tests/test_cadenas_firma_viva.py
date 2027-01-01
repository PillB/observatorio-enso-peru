"""La firma que se renueva sola. Cada caso está contado a mano: diez valores por semana y alimento, para que «contuvo 6» se lea «60 de cada 100»."""

from __future__ import annotations

import json
from collections import Counter
from datetime import date, timedelta

import pytest

pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import firma_cuentas as cuentas  # noqa: E402
from enso.cadenas import firma_viva as viva  # noqa: E402
from enso.cadenas.firma_cuentas import PRIMERO, SELLO, Cuenta  # noqa: E402
from enso.cadenas.pronostico_firma import FIRMA, con_firma  # noqa: E402
from enso.cadenas.pronostico_panel import Tabla, Uso  # noqa: E402
from enso.cadenas.pronostico_sello import _firme  # noqa: E402

SEMANA = timedelta(days=7)
#: Un lunes que no es de los que miran si el modelo todavía le gana a la regla simple.
LUNES = PRIMERO + 60 * SEMANA
TRIMESTRE = PRIMERO + 65 * SEMANA
MODELO, SIMPLE = "junta", "reciente"


def base(**cambia) -> dict:
    ahora = {"desde": "2026-11-30", "hasta": "2026-12-27", "casos": 10, "cobertura80": 20.0}
    firma = {"modelo": MODELO, "clase": "modelo", "codigo": "abc", "firma": "Validación, 1 de enero de 2027", "origenes": 150,
             "rangos": {"cada": {"papa": 80, "limon": 80}, "cumple": True}, "crisis": {}, "finDeAnio": {},
             "ahora": {"papa": ahora, "limon": ahora, "juntos": ahora}, "dibuja": [50, 80, 90], "vence": "2027-01-25", "freno": 1.6,
             "firmados": ["papa", "limon"], "sinFirma": {}}
    return {**firma, "simple": {"modelo": SIMPLE, "clase": "simple", "origenes": 149}, **cambia}


def pasaron(hasta: date, tramos: list[tuple[int, int]], regla: str = MODELO, perdida: float = 1.0, en50: int = 5, alimentos=("papa", "limon")) -> list[Cuenta]:
    """``tramos``: (semanas, cuántos de diez contuvo el de 80 %), del más viejo al de la semana pasada."""
    cada = [en80 for n, en80 in tramos for _ in range(n)]
    return [Cuenta("p", regla, a, hasta - (len(cada) - k) * SEMANA, SELLO, 10, perdida, en50, en80, 9) for k, en80 in enumerate(cada) for a in alimentos]


def decide(todas, anterior=None, malos=None, lunes=LUNES, **cambia) -> dict:
    return viva.decide(base(**cambia), anterior, todas, malos or {}, lunes)


# --- Renueva, retira y vuelve ----------------------------------------------------------------------------------------------

def test_lo_que_sigue_siendo_cierto_se_renueva_por_dos_semanas_y_dice_sus_cifras():
    f = decide(pasaron(LUNES, [(44, 8), (8, 7)]))
    assert (f["viva"]["hizo"], f["vence"], f["firma"]) == ("renueva", (LUNES + timedelta(days=14)).isoformat(), "Validación, 1 de enero de 2027")
    # (18 × 8 + 8 × 7) / 26 = 7,69
    assert "contuvo 77 de cada 100 valores en las últimas 26 semanas y 70 en las últimas 8" in f["viva"]["porque"]


@pytest.mark.parametrize("tramos, motivo", [
    ([(44, 8), (8, 4)], "en las últimas 8 semanas el rango de 80 % contuvo 40 de cada 100 valores, y se piden 50"),
    ([(26, 9), (18, 6), (8, 7)], "en las últimas 26 semanas el rango de 80 % contuvo 63 de cada 100 valores, y se piden 65"),
    ([(26, 10), (26, 9)], "en el último año el rango de 80 % contuvo 95 de cada 100 valores, y se piden de 70 a 90"),
])
def test_lo_que_dejo_de_ser_cierto_se_retira_con_su_motivo(tramos, motivo):
    f = decide(pasaron(LUNES, tramos))
    assert f["viva"]["hizo"] == "retira" and f["firma"] is None and f["rechazados"] == [{"modelo": MODELO, "motivo": motivo}]


def test_una_racha_mala_de_ocho_semanas_no_basta_para_retirar():
    """Un rango cierto contiene 60 en ocho semanas más de una vez al año: retirarlo por eso lo apagaría sin motivo."""
    assert decide(pasaron(LUNES, [(44, 8), (8, 6)]))["viva"]["hizo"] == "renueva"


def test_retirada_vuelve_sola_con_ocho_semanas_nuevas_y_las_viejas_ya_no_pesan():
    caida = decide(pasaron(LUNES, [(44, 8), (8, 4)]))
    def despues(semanas: int, contuvo: int) -> dict:
        return decide(pasaron(LUNES + semanas * SEMANA, [(44, 8), (8, 4), (semanas, contuvo)]), caida, lunes=LUNES + semanas * SEMANA)
    assert despues(7, 8)["viva"]["hizo"] == despues(8, 7)["viva"]["hizo"] == "sigue retirada"
    vuelta = despues(8, 8)
    assert vuelta["viva"]["hizo"] == "vuelve" and vuelta["vence"] == (LUNES + 10 * SEMANA).isoformat()
    # Ni ese mismo día: con las 26 malas adentro, el año contendría 60 y no se dibujaría el de 80 %.
    larga = pasaron(LUNES + 8 * SEMANA, [(18, 8), (26, 4), (8, 8)])
    assert decide(larga, caida, lunes=LUNES + 8 * SEMANA)["dibuja"] == [50, 80, 90]
    # A la semana siguiente las ocho malas siguen entre las últimas 26, y no la vuelven a retirar.
    otra = LUNES + 9 * SEMANA
    assert decide(pasaron(otra, [(18, 8), (26, 4), (9, 8)]), vuelta, lunes=otra)["viva"]["hizo"] == "renueva"


def test_lo_que_pasa_desde_este_lunes_no_cuenta():
    buenas, futuras = pasaron(LUNES, [(52, 8)]), pasaron(LUNES + 4 * SEMANA, [(4, 0)])
    assert decide(buenas + futuras) == decide(buenas)


# --- Baja, rangos y alimentos ----------------------------------------------------------------------------------------------

def parejas(lunes: date, del_modelo: float) -> list[Cuenta]:
    return pasaron(lunes, [(52, 8)], perdida=del_modelo) + pasaron(lunes, [(52, 7)], SIMPLE, perdida=1.0)


def test_un_modelo_que_ya_no_gana_baja_a_la_regla_simple_y_no_vuelve_solo():
    f = decide(parejas(TRIMESTRE, 1.01), lunes=TRIMESTRE)
    assert (f["viva"]["hizo"], f["modelo"], f["clase"], f["origenes"]) == ("baja", SIMPLE, "simple", 149)
    luego = TRIMESTRE + 13 * SEMANA
    sigue = decide(parejas(luego, 0.5), f, lunes=luego)
    assert (sigue["viva"]["hizo"], sigue["modelo"]) == ("renueva", SIMPLE) and "contuvo 70 de cada 100" in sigue["viva"]["porque"]


def test_solo_se_mira_si_gana_una_vez_por_trimestre_y_con_las_mismas_semanas():
    assert decide(parejas(LUNES, 1.5))["modelo"] == MODELO
    assert decide(parejas(TRIMESTRE, 0.99), lunes=TRIMESTRE)["modelo"] == MODELO
    # La simple solo respondió en las veinte semanas fáciles: no alcanza para comparar, y el modelo no paga por las difíciles.
    faciles = pasaron(TRIMESTRE, [(52, 8)], perdida=3.0) + pasaron(TRIMESTRE, [(20, 8)], SIMPLE, perdida=1.0)
    assert decide(faciles, lunes=TRIMESTRE)["modelo"] == MODELO
    # Respondió en todas, pero en las difíciles solo la mitad de los casos: la mitad de la pérdida no es perder menos.
    a_medias = [c._replace(casos=5, perdida=c.perdida / 2) if c.regla == SIMPLE else c for c in parejas(TRIMESTRE, 0.9)]
    assert decide(a_medias, lunes=TRIMESTRE)["modelo"] == MODELO


def test_un_rango_que_se_salio_de_sus_limites_no_se_dibuja_y_los_otros_siguen():
    assert decide(pasaron(LUNES, [(52, 8)], en50=7))["dibuja"] == [80, 90]
    assert decide(pasaron(LUNES, [(52, 8)], en50=6))["dibuja"] == [50, 80, 90]


def test_un_solo_alimento_que_falla_se_queda_sin_pronostico_y_vuelve_con_semanas_nuevas():
    def con_limon(lunes: date, tramos) -> list[Cuenta]:
        return pasaron(lunes, [(sum(n for n, _ in tramos), 10)], alimentos=("papa",)) + pasaron(lunes, tramos, alimentos=("limon",))
    f = decide(con_limon(LUNES, [(26, 8), (26, 4)]))
    assert f["viva"]["hizo"] == "renueva" and f["firmados"] == ["papa"] and "menos de 45" in f["sinFirma"]["limon"]
    pronto, luego = LUNES + 7 * SEMANA, LUNES + 8 * SEMANA
    assert decide(con_limon(pronto, [(26, 8), (26, 4), (7, 8)]), f, lunes=pronto)["firmados"] == ["papa"]
    assert decide(con_limon(luego, [(26, 8), (26, 4), (8, 8)]), f, lunes=luego)["firmados"] == ["papa", "limon"]


def test_el_rango_mas_ancho_se_quita_si_su_propia_regla_no_se_sostiene():
    ancha = {"modelo": "ancha", "masDe": 1.6, "hasta": 2.5}
    def con_ancha(contuvo: int) -> dict:
        return decide(pasaron(LUNES, [(52, 8)]) + pasaron(LUNES, [(52, contuvo)], "ancha"), movidas=ancha)
    assert con_ancha(8)["movidas"] == ancha and con_ancha(4)["movidas"] is None


def test_lo_de_las_ultimas_cuatro_semanas_se_vuelve_a_contar():
    f = decide(pasaron(LUNES, [(48, 8), (4, 6)], alimentos=("papa",)) + pasaron(LUNES, [(48, 8), (4, 10)], alimentos=("limon",)))
    assert {a: (x["casos"], x["cobertura80"]) for a, x in f["ahora"].items()} == {"papa": (40, 60.0), "limon": (40, 100.0), "juntos": (80, 80.0)}
    assert (f["ahora"]["papa"]["desde"], f["ahora"]["papa"]["hasta"]) == ((LUNES - 4 * SEMANA).isoformat(), (LUNES - timedelta(days=1)).isoformat())


# --- Cuando no se puede saber ----------------------------------------------------------------------------------------------

def test_sin_tres_sellos_no_renueva_y_la_anterior_vence_sola():
    buenas, hace = pasaron(LUNES, [(52, 8)]), decide(pasaron(LUNES - SEMANA, [(52, 8)]), lunes=LUNES - SEMANA)
    faltan = {LUNES - n * SEMANA: "falta" for n in (1, 2, 13)}
    f = decide(buenas, hace, faltan)
    assert (f["viva"]["hizo"], f["vence"]) == ("no renueva", (LUNES + SEMANA).isoformat()) and "no cuentan 3 sellos" in f["viva"]["porque"]
    viejo = {LUNES - n * SEMANA: "falta" for n in (1, 2, 14)}
    assert decide(buenas, hace, viejo)["viva"]["hizo"] == "renueva"


def test_si_la_fuente_dejo_de_decir_lo_que_paso_no_renueva():
    """Aciertos viejos no dicen nada de hoy: sin la mitad de las ocho últimas semanas no se decide."""
    f = decide(pasaron(LUNES - 5 * SEMANA, [(47, 8)]))
    assert f["viva"]["hizo"] == "no renueva" and "en 3 de las últimas 8 semanas" in f["viva"]["porque"]


def test_una_firma_nueva_de_quien_valida_empieza_de_cero():
    caida = decide(pasaron(LUNES, [(44, 8), (8, 4)]))
    buenas = pasaron(LUNES + SEMANA, [(52, 8)])
    assert decide(buenas, caida, lunes=LUNES + SEMANA)["viva"]["hizo"] == "sigue retirada"
    assert decide(buenas, caida, lunes=LUNES + SEMANA, codigo="otro")["viva"]["hizo"] == "renueva"


def test_la_pregunta_que_nadie_firmo_sigue_sin_firma():
    sin = {"firma": None, "rechazados": [{"modelo": "arima", "motivo": "x"}]}
    f = viva.renueva({"p": base(), "ingreso": sin}, {}, pasaron(LUNES, [(52, 8)]), {}, LUNES)
    assert f["ingreso"] == sin and f["p"]["viva"]["hizo"] == "renueva"


# --- Los sellos ------------------------------------------------------------------------------------------------------------

def sello(lunes: date = PRIMERO, hecho: str = "2027-01-04T10:00:00Z", **suyo) -> dict:
    """La papa parte de 2 soles el sábado; las tres semanas siguientes se dijo lo mismo: de 1,8 a 2,2 en el rango de 80 %."""
    q = [1.7, 1.8, 1.9, 2.0, 2.1, 2.2, 2.3]
    papa = {"regla": MODELO, "serie": "precio-mayor.papa", "lugar": "lima-mayor", "parteDe": {"fecha": "2027-01-02", "valor": 2.0}, "semanas": [q, q, q], **suyo}
    s = {"lunes": lunes.isoformat(), "hecho": hecho, "respuestas": [papa]}
    return {**s, "huella": _firme(s)}


@pytest.mark.parametrize("hecho, sirve", [("2027-01-04T05:00:00Z", True), ("2027-01-05T03:00:00Z", True),
                                          ("2027-01-04T04:59:00Z", False), ("2027-01-05T05:00:00Z", False)])
def test_un_sello_vale_si_se_hizo_ese_lunes_en_lima(tmp_path, hecho, sirve):
    (tmp_path / f"{PRIMERO}.json").write_text(json.dumps(sello(hecho=hecho)))
    buenos, malos = cuentas.sellos(tmp_path, PRIMERO + SEMANA)
    assert (PRIMERO in buenos, PRIMERO in malos) == (sirve, not sirve)


def test_un_sello_tocado_copiado_o_ilegible_no_cuenta_y_se_dice_por_que(tmp_path):
    tocado = sello()
    tocado["respuestas"][0]["semanas"][0][0] = 0.1
    textos = [json.dumps(tocado), json.dumps(sello()), "{"]
    for n, texto in enumerate(textos):
        (tmp_path / f"{PRIMERO + n * SEMANA}.json").write_text(texto)
    buenos, malos = cuentas.sellos(tmp_path, PRIMERO + 4 * SEMANA)
    assert not buenos and list(malos.values()) == ["no coincide con su huella", "dice que es del 2027-01-04", "no se puede leer (JSONDecodeError)", "falta"]


def verdad(precios: dict[date, float]):
    return Tabla([("precio-mayor.papa", "lima-mayor", d, v, d) for d, v in precios.items()], Uso.PUBLICAR).verdad()


def dias(lunes: date, valor: float, cuantos: int = 6) -> dict[date, float]:
    return {lunes + timedelta(days=n): valor for n in range(cuantos)}


def test_lo_sellado_se_compara_con_lo_que_paso_y_solo_con_semanas_terminadas():
    paso = {**dias(PRIMERO - SEMANA, 2.0), **dias(PRIMERO, 2.15), **dias(PRIMERO + SEMANA, 2.25), **dias(PRIMERO + 2 * SEMANA, 9.0, cuantos=2)}
    una, otra = cuentas.de_sellos({PRIMERO: sello()}, {"precio-mayor": verdad(paso)}, {})
    assert (una.alimento, una.semana, una.casos, una.en50, una.en80, una.en90) == ("papa", PRIMERO, 1, 0, 1, 1)
    # 2,25 está entre el 90 y el 95: fuera del rango de 80 % y dentro del de 90 %.
    assert (otra.semana, otra.en50, otra.en80, otra.en90) == (PRIMERO + SEMANA, 0, 0, 1)
    # Contra 2,15: 0,45×0,05 + 0,35×0,1 + 0,25×0,25 + 0,15×0,5 + 0,05×0,75 + 0,05×0,1 + 0,15×0,05 = 0,245; entre siete, y en partes de 2 soles.
    assert una.perdida == pytest.approx(0.245 / 7 / 2)


def test_si_la_fuente_cambia_la_escala_de_toda_la_serie_la_nota_es_la_misma():
    """Cada enero el índice se vuelve a empalmar. Comparar lo sellado en la escala vieja con precios en la nueva haría fallar a todos a la vez."""
    paso = {**dias(PRIMERO - SEMANA, 2.0), **dias(PRIMERO, 2.15), **dias(PRIMERO + SEMANA, 2.5)}
    antes, despues = (cuentas.de_sellos({PRIMERO: sello()}, {"precio-mayor": verdad({d: k * v for d, v in paso.items()})}, {}) for k in (1, 1.3))
    assert [c._replace(perdida=round(c.perdida, 9)) for c in antes] == [c._replace(perdida=round(c.perdida, 9)) for c in despues] and len(antes) == 2


@pytest.mark.parametrize("movido, regla, cuenta", [(1.6, MODELO, 1), (1.61, MODELO, 0), (2.4, "ancha", 1)])
def test_lo_que_el_freno_no_dejo_publicar_no_cuenta_contra_los_demas(movido, regla, cuenta):
    bases = {"precio-mayor": base(movidas={"modelo": "ancha"}), "ingreso": {"firma": None}}
    paso = {**dias(PRIMERO - SEMANA, 2.0), **dias(PRIMERO, 2.15)}
    assert len(cuentas.de_sellos({PRIMERO: sello(movido=movido, regla=regla)}, {"precio-mayor": verdad(paso)}, viva.frenos(bases))) == cuenta


# --- Con lo de verdad ------------------------------------------------------------------------------------------------------

def firmadas() -> list[tuple[str, str]]:
    """(pregunta, regla) de todo lo que hoy lleva firma, con la de rango más ancho."""
    con_ella = {p: f for p, f in json.loads(FIRMA.read_text(encoding="utf-8")).items() if f.get("firma")}
    return [(p, r["modelo"]) for p, f in con_ella.items() for r in (f, f.get("movidas")) if r]


def test_el_examen_guardado_trae_un_anio_de_cada_regla_firmada():
    semanas = {(c.pregunta, c.regla, c.semana) for c in cuentas.del_examen() if c.semana >= PRIMERO - 53 * SEMANA}
    hay = Counter((p, r) for p, r, _ in semanas)
    assert firmadas() and min(hay[x] for x in firmadas()) >= 50


def test_en_el_examen_guardado_los_rangos_van_uno_dentro_de_otro_y_no_hay_nada_de_despues():
    todas = cuentas.del_examen()
    assert [c for c in todas if not 0 <= c.en50 <= c.en80 <= c.en90 <= c.casos <= 4] == []
    assert [c for c in todas if c.semana.weekday() or c.semana >= PRIMERO] == []


def test_el_primer_lunes_deja_una_firma_que_el_pronostico_sabe_leer(tmp_path, monkeypatch):
    monkeypatch.setattr(viva, "verdades", lambda carpeta: {})
    salida = tmp_path / "firma.json"
    assert viva.main([str(tmp_path), str(tmp_path), str(salida), PRIMERO.isoformat()]) == 0
    f = json.loads(salida.read_text(encoding="utf-8"))["precio-mayor"]
    prueba = {"modelo": f["modelo"], "clase": f["clase"], "acierto": {a: {} for a in f["firmados"]}}
    assert con_firma(prueba, f, PRIMERO)["firma"] and "firma" not in con_firma(prueba, f, PRIMERO + 2 * SEMANA)


def test_un_dia_que_no_es_lunes_no_toca_la_firma(tmp_path, capsys):
    salida = tmp_path / "firma.json"
    salida.write_text("{}")
    assert viva.main([str(tmp_path), str(tmp_path), str(salida), "2027-01-05"]) == 1
    assert salida.read_text() == "{}" and "no lo es" in capsys.readouterr().out
