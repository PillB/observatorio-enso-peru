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
from enso.cadenas.firma_cuentas import MOVIDOS, PRIMERO, SELLO, Cuenta  # noqa: E402
from enso.cadenas.pronostico_firma import FIRMA, con_firma  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Tabla, Uso  # noqa: E402
from enso.cadenas.pronostico_sello import _firme  # noqa: E402

SEMANA = timedelta(days=7)
#: El primer lunes de la firma en estos casos. Ese día, y cada trece semanas, se mira si el modelo todavía le gana a la regla simple.
LUNES = PRIMERO + 60 * SEMANA
MODELO, SIMPLE = "junta", "reciente"
TRES = ("papa", "cebolla", "limon")


def base(**cambia) -> dict:
    ahora = {"desde": "2026-11-30", "hasta": "2026-12-27", "casos": 10, "cobertura80": 20.0}
    firma = {"modelo": MODELO, "clase": "modelo", "codigo": "abc", "firma": "Validación, 1 de enero de 2027", "origenes": 150,
             "rangos": {"cada": dict.fromkeys(TRES, 80), "cumple": True}, "crisis": {}, "finDeAnio": {},
             "ahora": dict.fromkeys((*TRES, "juntos"), ahora), "dibuja": [50, 80, 90], "vence": "2027-01-25", "freno": 1.6,
             "firmados": list(TRES), "sinFirma": {}, "empieza": LUNES.isoformat()}
    return {**firma, "simple": {"modelo": SIMPLE, "clase": "simple", "origenes": 149}, **cambia}


def pasaron(hasta: date, tramos: list[tuple[int, int]], regla: str = MODELO, perdida: float = 1.0, en50: int = 5, alimentos=TRES) -> list[Cuenta]:
    """``tramos``: (semanas, cuántos de diez contuvo el de 80 %), del más viejo al de la semana pasada."""
    cada = [en80 for n, en80 in tramos for _ in range(n)]
    return [Cuenta("p", regla, a, hasta - (len(cada) - k) * SEMANA, SELLO, 10, perdida, en50, en80, 9) for k, en80 in enumerate(cada) for a in alimentos]


def decide(todas, semanas: int = 0, malos=None, **cambia) -> dict:
    """La firma de ``semanas`` lunes después del primero."""
    return viva.decide(base(**cambia), todas, malos or {}, LUNES + semanas * SEMANA)


def hizo(todas, semanas: int = 0, **cambia) -> tuple[str, str]:
    f = decide(todas, semanas, **cambia)
    return f["viva"]["hizo"], f["modelo"]


# --- Renueva, retira y vuelve ----------------------------------------------------------------------------------------------

def test_lo_que_sigue_siendo_cierto_se_renueva_por_dos_semanas_y_dice_sus_cifras():
    f = decide(pasaron(LUNES, [(44, 8), (8, 7)]))
    assert (f["viva"]["hizo"], f["vence"], f["firma"]) == ("renueva", (LUNES + timedelta(days=14)).isoformat(), "Validación, 1 de enero de 2027")
    # (18 × 8 + 8 × 7) / 26 = 7,69
    assert "contuvo 76,9 de cada 100 valores en las últimas 26 semanas y 70,0 de cada 100 valores en las últimas 8" in f["viva"]["porque"]


@pytest.mark.parametrize("tramos, motivo", [
    ([(44, 8), (8, 4)], "en las últimas 8 semanas el rango de 80 % contuvo 40,0 de cada 100 valores, y se piden 50"),
    ([(26, 9), (18, 6), (8, 7)], "en las últimas 26 semanas el rango de 80 % contuvo 63,1 de cada 100 valores, y se piden 65"),
    ([(26, 10), (26, 9)], "en el último año el rango de 80 % contuvo 95,0 de cada 100 valores, y se piden de 70 a 90"),
])
def test_lo_que_dejo_de_ser_cierto_se_retira_con_su_motivo(tramos, motivo):
    f = decide(pasaron(LUNES, tramos))
    assert f["viva"]["hizo"] == "retira" and f["firma"] is None and f["rechazados"] == [{"modelo": MODELO, "motivo": motivo}]


def test_el_motivo_no_se_contradice_cuando_falta_medio_punto():
    """64,6 redondeado diría «contuvo 65 y se piden 65»."""
    justo = [c._replace(casos=1000, en50=400, en80=646, en90=900) for c in pasaron(LUNES, [(26, 8)])]
    assert "contuvo 64,6 de cada 100 valores, y se piden 65" in decide(justo)["viva"]["porque"]


def test_una_racha_mala_de_ocho_semanas_no_basta_para_retirar():
    """Un rango cierto contiene 60 en ocho semanas más de una vez al año: retirarlo por eso lo apagaría sin motivo."""
    assert hizo(pasaron(LUNES, [(44, 8), (8, 6)])) == ("renueva", MODELO)


def despues(*tramos: tuple[int, int]) -> tuple[dict, int]:
    """Cuarenta y cuatro semanas buenas y ocho malas: se retira el primer lunes. Después, ``tramos``."""
    n = sum(semanas for semanas, _ in tramos)
    return decide(pasaron(LUNES + n * SEMANA, [(44, 8), (8, 4), *tramos]), n), n


@pytest.mark.parametrize("tramos, hizo", [
    ([(7, 8)], "sigue retirada"), ([(8, 7)], "sigue retirada"), ([(8, 8)], "vuelve"),
    # Uno que no falla nunca tampoco dice la verdad: no vuelve hasta que las doce contienen 90.
    ([(8, 10)], "sigue retirada"), ([(8, 10), (3, 7)], "sigue retirada"), ([(8, 10), (4, 7)], "vuelve"),
])
def test_retirada_vuelve_sola_si_desde_entonces_contiene_lo_que_dice(tramos, hizo):
    f, n = despues(*tramos)
    assert f["viva"]["hizo"] == hizo
    assert f"desde el {LUNES}" in f["viva"]["porque"]
    assert (f["firma"] is None) == (hizo == "sigue retirada") and (hizo != "vuelve" or f["vence"] == (LUNES + (n + 2) * SEMANA).isoformat())


def test_al_volver_las_semanas_malas_de_antes_ya_no_pesan():
    """Con las veintiséis malas adentro, el año contendría 60: no se dibujaría el de 80 % y la semana siguiente se volvería a retirar."""
    vuelta, otra = (decide(pasaron(LUNES + n * SEMANA, [(18, 8), (26, 5), (n, 8)]), n) for n in (8, 9))
    assert (vuelta["viva"]["hizo"], vuelta["dibuja"]) == ("vuelve", [50, 80, 90]) and otra["viva"]["hizo"] == "renueva"


@pytest.mark.parametrize("malas, buenas", [(4, 23), (5, 22)])
def test_para_volver_se_miran_las_ultimas_veintiseis_semanas(malas, buenas):
    """Veinte malas después de retirarse. Curada, vuelve cuando las 26 contienen 75. Contando todo desde que se retiró, tardaba 46 y 44. Y no se va el lunes siguiente."""
    todas = pasaron(LUNES + 60 * SEMANA, [(44, 8), (8, 4), (20, malas), (40, 8)])
    salen = list(viva.cada_lunes(base(), todas, {}, LUNES + 60 * SEMANA))
    vuelve = 20 + buenas
    assert [f["viva"]["hizo"] for f in salen] == ["retira", *["sigue retirada"] * (vuelve - 1), "vuelve", *["renueva"] * (60 - vuelve)]
    assert f"desde el {LUNES + (vuelve - 26) * SEMANA} el rango" in salen[vuelve]["viva"]["porque"]


def test_lo_que_pasa_desde_este_lunes_no_cuenta():
    buenas, futuras = pasaron(LUNES, [(52, 8)]), pasaron(LUNES + 4 * SEMANA, [(4, 0)])
    assert decide(buenas + futuras) == decide(buenas)


def test_la_firma_de_un_lunes_es_la_misma_aunque_los_anteriores_no_corrieran():
    """No hay un archivo del que dependa: lo que se retiró y volvió sale otra vez de los sellos."""
    todas = pasaron(LUNES + 20 * SEMANA, [(44, 8), (8, 4), (20, 8)])
    seguidas = list(viva.cada_lunes(base(), todas, {}, LUNES + 20 * SEMANA))
    assert [f["viva"]["hizo"] for f in seguidas] == ["retira", *["sigue retirada"] * 7, "vuelve", *["renueva"] * 12]
    assert [decide(todas, n) for n in range(21)] == seguidas


# --- Baja, rangos y alimentos ----------------------------------------------------------------------------------------------

def parejas(del_modelo: float, simple: int = 7, luego: tuple = (), luego_simple: tuple = ()) -> list[Cuenta]:
    """Un año en que el modelo perdió ``del_modelo`` y la regla simple 1. ``luego``: lo que pasó después del primer lunes, con el modelo perdiendo mucho menos."""
    n = sum(semanas for semanas, _ in luego)
    return (pasaron(LUNES, [(52, 8)], perdida=del_modelo) + pasaron(LUNES, [(52, simple)], SIMPLE, perdida=1.0)
            + pasaron(LUNES + n * SEMANA, list(luego), perdida=0.1) + pasaron(LUNES + n * SEMANA, list(luego_simple), SIMPLE, perdida=1.0))


def test_un_modelo_que_ya_no_gana_baja_a_la_regla_simple_y_no_vuelve_solo():
    f = decide(parejas(1.01))
    assert (f["viva"]["hizo"], f["viva"]["es"], f["modelo"], f["clase"], f["origenes"]) == ("baja", "bajada", SIMPLE, "simple", 149)
    sigue = decide(parejas(1.01, luego=[(13, 8)], luego_simple=[(13, 7)]), 13)
    assert (sigue["viva"]["hizo"], sigue["modelo"]) == ("renueva", SIMPLE) and "contuvo 70,0 de cada 100" in sigue["viva"]["porque"]


def test_bajada_retirada_y_de_vuelta_sigue_bajada():
    """Con cuatro semanas de 1, las últimas ocho de la simple contienen 45. Vuelve ella: el modelo que no ganaba no compitió."""
    suyas = [(4, 1), (8, 8)]
    todas = parejas(1.01, simple=8, luego=[(12, 8)], luego_simple=suyas)
    assert [hizo(todas, n) for n in (3, 4, 11, 12)] == [("renueva", SIMPLE), ("retira", MODELO), ("sigue retirada", MODELO), ("vuelve", SIMPLE)]
    assert decide(todas, 4)["rechazados"][0]["modelo"] == SIMPLE and [decide(todas, n)["viva"]["es"] for n in (4, 12)] == ["retirada", "bajada"]


def test_no_baja_a_una_regla_simple_cuyo_rango_tampoco_es_cierto():
    """La retiraría el lunes siguiente, y se apagaría el pronóstico."""
    assert hizo(parejas(1.01, simple=6)) == ("renueva", MODELO)


def test_al_bajar_solo_salen_los_alimentos_que_la_simple_tiene_firmados():
    f = decide(parejas(1.01), simple={"modelo": SIMPLE, "sinFirma": {"limon": "no pasó su examen"}})
    assert (f["viva"]["hizo"], f["firmados"], f["sinFirma"]) == ("baja", ["papa", "cebolla"], {"limon": "no pasó su examen"})


def test_solo_se_mira_si_gana_una_vez_por_trimestre():
    todas = parejas(0.99, luego=[(14, 8)], luego_simple=[(14, 7)])
    peor = [c._replace(perdida=9.0) if c.regla == MODELO and c.semana >= LUNES else c for c in todas]
    assert [hizo(peor, n)[0] for n in (0, 1, 12, 13, 14)] == ["renueva", "renueva", "renueva", "baja", "renueva"]


def sin_publicar(c: Cuenta) -> Cuenta:
    """La misma semana, si el freno no dejó salir nada."""
    return c._replace(casos=0, perdida=0.0, en50=0, en80=0, en90=0)


def test_empatar_no_es_ganar_y_hacen_falta_veintiseis_semanas_publicadas():
    assert hizo(parejas(1.0)) == ("baja", SIMPLE)
    def con_publicadas(n: int) -> list[Cuenta]:
        return [c if c.semana >= LUNES - n * SEMANA else sin_publicar(c) for c in parejas(1.5, simple=8)]
    assert hizo(con_publicadas(26))[0] == "baja" and hizo(con_publicadas(25))[0] == "renueva"


def test_gana_o_pierde_sobre_los_mismos_casos():
    # La simple solo respondió en las veinte semanas fáciles: no alcanza para comparar, y el modelo no paga por las difíciles.
    faciles = pasaron(LUNES, [(52, 8)], perdida=3.0) + pasaron(LUNES, [(20, 8)], SIMPLE, perdida=1.0)
    assert hizo(faciles) == ("renueva", MODELO)
    # Respondió en todas, pero en las difíciles solo la mitad de los casos: la mitad de la pérdida no es perder menos.
    a_medias = [c._replace(casos=5, en50=2, en80=4, en90=4, perdida=c.perdida / 2) if c.regla == SIMPLE else c for c in parejas(0.9)]
    assert hizo(a_medias) == ("renueva", MODELO)


def test_un_rango_que_se_salio_de_sus_limites_no_se_dibuja_y_los_otros_siguen():
    assert decide(pasaron(LUNES, [(52, 8)], en50=7))["dibuja"] == [80, 90]
    assert decide(pasaron(LUNES, [(52, 8)], en50=6))["dibuja"] == [50, 80, 90]


def test_un_rango_falso_no_se_dibuja_otra_vez_por_haberse_ido_y_vuelto():
    """El de 90 contiene 79 todo el año. Al volver, lo de antes se le olvida al de 80, que es el que se miró para volver, y no a él."""
    todas = [c._replace(en90=7.9) for c in pasaron(LUNES + 9 * SEMANA, [(44, 8), (8, 4), (9, 8)])]
    assert [(f["viva"]["hizo"], f["dibuja"]) for f in (decide(todas, n) for n in (8, 9))] == [("vuelve", [50, 80]), ("renueva", [50, 80])]


def test_con_menos_de_tres_alimentos_no_se_juzgan_juntos_las_semanas_cortas():
    """Con dos, ocho semanas de 40 pasan por azar: uno bueno se retiraría 21 de cada 100 años. Cada uno sigue con lo suyo."""
    todas = pasaron(LUNES, [(44, 8), (8, 4)])
    def con(n: int) -> str:
        return hizo([c for c in todas if c.alimento in TRES[:n]], firmados=list(TRES[:n]))[0]
    callado = hizo([sin_publicar(c) if c.alimento == "limon" else c for c in todas])[0]
    assert (con(3), con(2), callado) == ("retira", "renueva", "renueva")


@pytest.mark.parametrize("casos, sale", [(13, "renueva"), (14, "retira")])
def test_de_unos_pocos_casos_que_el_freno_dejo_salir_no_se_acusa_a_nadie(casos, sale):
    """Una semana publicada en ocho, de tres alimentos, y todo cayó fuera: 39 casos no bastan y 42 sí."""
    calla = [sin_publicar(c) for c in pasaron(LUNES - SEMANA, [(44, 8), (7, 8)]) if c.semana >= LUNES - 8 * SEMANA]
    fallo = [c._replace(casos=casos, en50=0, en80=0, en90=0) for c in pasaron(LUNES, [(1, 0)])]
    assert hizo(pasaron(LUNES - 8 * SEMANA, [(44, 8)]) + calla + fallo)[0] == sale


def con_limon(semanas: int, *tramos: tuple[int, int]) -> list[Cuenta]:
    """La papa y la cebolla siempre contienen 80; el limón, lo que digan ``tramos``."""
    lunes = LUNES + semanas * SEMANA
    return pasaron(lunes, [(sum(n for n, _ in tramos), 8)], alimentos=("papa", "cebolla")) + pasaron(lunes, list(tramos), alimentos=("limon",))


def test_un_solo_alimento_que_falla_se_aparta_y_vuelve_con_semanas_nuevas():
    f = decide(con_limon(0, (26, 8), (26, 4)))
    assert f["viva"]["hizo"] == "renueva" and f["firmados"] == ["papa", "cebolla"] and "menos de 45" in f["sinFirma"]["limon"]
    assert decide(con_limon(7, (26, 8), (26, 4), (7, 8)), 7)["firmados"] == ["papa", "cebolla"]
    assert decide(con_limon(8, (26, 8), (26, 4), (8, 8)), 8)["firmados"] == list(TRES)


def test_al_volver_un_alimento_sus_semanas_malas_de_antes_no_retiran_a_los_demas():
    """Con sus veintiséis semanas de 0 adentro, las últimas 26 de los tres contendrían 62."""
    f = decide(con_limon(9, (26, 8), (26, 0), (9, 8)), 9)
    assert (f["viva"]["hizo"], f["firmados"]) == ("renueva", list(TRES))


def test_un_alimento_curado_vuelve_con_sus_ultimas_veintiseis_y_lo_de_antes_no_cuenta_contra_nadie():
    """Veinte semanas más de 0 después de apartarse, y luego 80. Con ellas adentro, el año de los tres contendría 69 y se retirarían todos."""
    def a_las(buenas: int) -> tuple[str, list[str]]:
        f = decide(con_limon(20 + buenas, (26, 8), (26, 0), (20, 0), (buenas, 8)), 20 + buenas)
        return f["viva"]["hizo"], f["firmados"]
    assert [a_las(n) for n in (24, 25, 26)] == [("renueva", ["papa", "cebolla"]), ("renueva", list(TRES)), ("renueva", list(TRES))]


def test_lo_malo_que_ya_se_pago_no_se_cuenta_otra_vez():
    """El limón se aparta el primer lunes y a las cuatro semanas se retiran todos. La firma vuelve a las doce y el limón a las veinte, contando desde la retirada: los demás
    contienen 80, y él 75. Las cuatro de 0 de antes ya lo sacaron una vez; con ellas, todos juntos contendrían 74."""
    lunes, otros = LUNES + 20 * SEMANA, ("papa", "cebolla", "tomate")
    todas = pasaron(lunes, [(52, 8), (4, 0), (16, 8)], alimentos=otros) + pasaron(lunes, [(26, 8), (26, 4), (8, 0), (12, 10)], alimentos=("limon",))
    como = {"firmados": [*otros, "limon"]}
    assert [hizo(todas, n, **como)[0] for n in (4, 12, 20)] == ["retira", "vuelve", "renueva"]
    assert [decide(todas, n, **como)["firmados"] for n in (19, 20)] == [[*otros], [*otros, "limon"]]
    assert "contuvo 78,8 de cada 100 valores en las últimas 26" in decide(todas, 20, **como)["viva"]["porque"]


def test_el_que_ya_se_aparto_no_cuenta_contra_los_demas():
    """Los tres juntos contienen 53: antes se retiraban también la papa y la cebolla, que contienen 80."""
    f = decide(con_limon(0, (26, 8), (26, 0)))
    assert (f["viva"]["hizo"], f["firmados"], f["ahora"]["juntos"]["cobertura80"]) == ("renueva", ["papa", "cebolla"], 80.0)


def test_si_fallan_todos_se_retira_y_lo_dice():
    f = decide(pasaron(LUNES, [(26, 8), (26, 4)]))
    assert f["viva"]["hizo"] == "retira" and "ningún alimento" in f["viva"]["porque"]


def test_un_alimento_que_la_fuente_deja_de_traer_se_aparta_y_los_demas_siguen():
    def hace_semanas(n: int) -> dict:
        return decide(pasaron(LUNES, [(52, 8)], alimentos=("papa",)) + pasaron(LUNES - n * SEMANA, [(40, 8)], alimentos=("limon",)))
    assert hace_semanas(4)["firmados"] == ["papa", "limon"]
    callado = hace_semanas(5)
    assert (callado["viva"]["hizo"], callado["firmados"]) == ("renueva", ["papa"]) and "en 3 de las últimas 8 semanas" in callado["sinFirma"]["limon"]


def test_lo_que_el_freno_no_dejo_publicar_no_es_una_fuente_callada():
    frenadas = [sin_publicar(c) if c.alimento == "limon" and c.semana >= LUNES - 8 * SEMANA else c for c in pasaron(LUNES, [(52, 8)])]
    assert decide(frenadas)["firmados"] == list(TRES)


def test_para_volver_cuentan_las_semanas_publicadas():
    """Ocho semanas nuevas, y en la primera el freno no dejó salir nada: son siete."""
    ocho = pasaron(LUNES + 8 * SEMANA, [(44, 8), (8, 4), (8, 8)])
    siete = [sin_publicar(c) if c.semana == LUNES else c for c in ocho]
    assert (hizo(ocho, 8)[0], hizo(siete, 8)[0]) == ("vuelve", "sigue retirada")


def test_uno_apartado_por_fallar_sigue_apartado_aunque_la_fuente_calle_un_tiempo():
    """Falla hasta el primer lunes, calla ocho semanas y vuelve con cuatro: le faltan otras cuatro para volver."""
    def limon(buenas: int) -> dict:
        n = 8 + buenas
        suyas = pasaron(LUNES, [(26, 8), (26, 4)], alimentos=("limon",)) + pasaron(LUNES + n * SEMANA, [(buenas, 8)], alimentos=("limon",))
        return decide(pasaron(LUNES + n * SEMANA, [(52 + n, 8)], alimentos=("papa",)) + suyas, n)
    assert limon(4)["firmados"] == ["papa"] and "menos de 45" in limon(4)["sinFirma"]["limon"] and limon(8)["firmados"] == ["papa", "limon"]


ANCHA = {"modelo": "ancha", "masDe": 1.6, "hasta": 2.5}


def con_ancha(contuvo: int, usados: int = 0, dentro: int = 0) -> dict:
    """``usados``: cuántos casos agitados tuvo en el año la regla de rango más ancho, y cuántos contuvo."""
    agitados = [Cuenta("p", "ancha" + MOVIDOS, "papa", LUNES - 20 * SEMANA, SELLO, usados, 1.0, 0, dentro, dentro)]
    return decide(pasaron(LUNES, [(52, 8)]) + pasaron(LUNES, [(52, contuvo)], "ancha") + agitados, movidas=ANCHA)["movidas"]


def test_el_rango_mas_ancho_se_quita_si_su_propia_regla_no_se_sostiene():
    assert con_ancha(8) == ANCHA and con_ancha(4) is None


def test_el_rango_mas_ancho_se_quita_si_falla_donde_se_usa():
    """En todos sus casos contiene 80. En los agitados, que son los únicos que se publican, puede fallar siempre."""
    assert con_ancha(8, 20, 11) is None and con_ancha(8, 20, 12) == ANCHA and con_ancha(8, 19, 0) == ANCHA


def test_el_rango_mas_ancho_se_juzga_con_todos_sus_alimentos():
    """Es el de los que se mueven mucho: los que se apartan de la otra regla son justo los suyos. Con el limón contiene 60; sin él, 80."""
    suyas = pasaron(LUNES, [(52, 8)], "ancha", alimentos=("papa", "cebolla")) + pasaron(LUNES, [(52, 2)], "ancha", alimentos=("limon",))
    f = decide(con_limon(0, (26, 8), (26, 0)) + suyas, movidas=ANCHA)
    assert f["firmados"] == ["papa", "cebolla"] and f["movidas"] is None


def test_lo_de_las_ultimas_cuatro_semanas_se_vuelve_a_contar():
    f = decide([c for a, cuantos in zip(TRES, (6, 8, 10)) for c in pasaron(LUNES, [(48, 8), (4, cuantos)], alimentos=(a,))])
    assert {a: (x["casos"], x["cobertura80"]) for a, x in f["ahora"].items()} == {"papa": (40, 60.0), "limon": (40, 100.0), "cebolla": (40, 80.0), "juntos": (120, 80.0)}
    assert (f["ahora"]["papa"]["desde"], f["ahora"]["papa"]["hasta"]) == ((LUNES - 4 * SEMANA).isoformat(), (LUNES - timedelta(days=1)).isoformat())


# --- Cuando no se puede saber ----------------------------------------------------------------------------------------------

def test_sin_tres_de_los_ultimos_cuatro_sellos_no_renueva_y_la_anterior_vence_sola():
    todas = pasaron(LUNES + SEMANA, [(53, 8)])
    def sin(*cuales: int) -> dict:
        return decide(todas, 1, {LUNES + (1 - n) * SEMANA: "falta" for n in cuales})
    f = sin(1, 2, 4)
    assert (f["viva"]["hizo"], f["vence"]) == ("no renueva", (LUNES + 2 * SEMANA).isoformat()) and "no cuentan 3 de los últimos 4 sellos" in f["viva"]["porque"]
    assert sin(1, 2, 5)["viva"]["hizo"] == "renueva"


def test_si_la_fuente_dejo_de_decir_lo_que_paso_con_todos_no_renueva():
    """Aciertos viejos no dicen nada de hoy: sin la mitad de las ocho últimas semanas no se decide."""
    f = decide(pasaron(LUNES - 5 * SEMANA, [(47, 8)]))
    assert f["viva"]["hizo"] == "no renueva" and "con ningún alimento" in f["viva"]["porque"]


def test_una_firma_nueva_no_espera_las_ocho_semanas_pero_no_borra_una_mala_racha():
    """Las últimas ocho contienen 65: a la que se retiró hace cinco semanas le faltan tres; una nueva no espera. Con tres buenas contienen 55, y las 26, 61: no pasa."""
    def nueva(buenas: int) -> tuple[str, str]:
        todas = pasaron(LUNES + buenas * SEMANA, [(44 - 2 * buenas, 8), (18 - 2 * buenas, 4), (buenas, 8)])
        return hizo(todas, buenas)[0], hizo(todas, buenas, empieza=(LUNES + buenas * SEMANA).isoformat())[0]
    assert (nueva(5), nueva(3)) == (("sigue retirada", "renueva"), ("sigue retirada", "retira"))
    todas = pasaron(LUNES, [(52, 8)])
    assert decide(todas, -1) == base()


def test_la_pregunta_que_nadie_firmo_sigue_sin_firma():
    sin = {"firma": None, "rechazados": [{"modelo": "arima", "motivo": "x"}]}
    f = viva.renueva({"p": base(), "ingreso": sin}, pasaron(LUNES, [(52, 8)]), {}, LUNES)
    assert f["ingreso"] == sin and f["p"]["viva"]["hizo"] == "renueva"


# --- Los sellos ------------------------------------------------------------------------------------------------------------

def sello(lunes: date = PRIMERO, hecho: str = "2027-01-04T10:00:00Z", **suyo) -> dict:
    """La papa parte de 2 soles el sábado; las tres semanas siguientes se dijo lo mismo: de 1,8 a 2,2 en el rango de 80 %."""
    q = [1.7, 1.8, 1.9, 2.0, 2.1, 2.2, 2.3]
    papa = {"regla": MODELO, "serie": "precio-mayor.papa", "lugar": "lima-mayor", "parteDe": {"fecha": "2027-01-02", "valor": 2.0}, "semanas": [q, q, q], **suyo}
    s = {"lunes": lunes.isoformat(), "hecho": hecho, "respuestas": [papa]}
    return {**s, "huella": _firme(s)}


@pytest.mark.parametrize("hecho, sirve", [("2027-01-04T05:00:00Z", True), ("2027-01-06T04:59:00Z", True),
                                          ("2027-01-04T04:59:00Z", False), ("2027-01-06T05:00:00Z", False)])
def test_un_sello_vale_si_se_hizo_ese_lunes_en_lima_o_el_martes(tmp_path, hecho, sirve):
    (tmp_path / f"{PRIMERO}.json").write_text(json.dumps(sello(hecho=hecho)))
    buenos, malos = cuentas.sellos(tmp_path, PRIMERO + SEMANA, {})
    assert (PRIMERO in buenos, PRIMERO in malos) == (sirve, not sirve)


def test_un_sello_tocado_copiado_o_ilegible_no_cuenta_y_se_dice_por_que(tmp_path):
    tocado = sello()
    tocado["respuestas"][0]["semanas"][0][0] = 0.1
    textos = [json.dumps(tocado), json.dumps(sello()), "{"]
    for n, texto in enumerate(textos):
        (tmp_path / f"{PRIMERO + n * SEMANA}.json").write_text(texto)
    buenos, malos = cuentas.sellos(tmp_path, PRIMERO + 4 * SEMANA, {})
    assert not buenos and list(malos.values()) == ["no coincide con su huella", "dice que es del 2027-01-04", "no se puede leer (JSONDecodeError)", "falta"]


def test_un_sello_que_no_dice_cuanto_se_movia_el_precio_no_cuenta(tmp_path):
    """De eso depende si se publicó. Tomarlo como quieto contaría contra los demás lo que nadie vio."""
    (tmp_path / f"{PRIMERO}.json").write_text(json.dumps(sello()))
    con_freno = viva.tramos({"precio-mayor": base()})
    assert cuentas.sellos(tmp_path, PRIMERO + SEMANA, con_freno)[1] == {PRIMERO: "no dice cuánto se movía precio-mayor.papa"}
    (tmp_path / f"{PRIMERO}.json").write_text(json.dumps(sello(movido=0.4)))
    assert list(cuentas.sellos(tmp_path, PRIMERO + SEMANA, con_freno)[0]) == [PRIMERO]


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


def test_una_correccion_de_un_solo_dia_no_mueve_lo_que_se_dijo():
    """La fuente cambia solo el sábado de partida, de 2 a 3. Llevar lo sellado a 3 haría fallar a las tres semanas; el cambio del medio de los últimos días es 1."""
    ultimos = [[d.isoformat(), 2.0] for d in dias(PRIMERO - SEMANA, 2.0)]
    parte = {"fecha": "2027-01-02", "valor": 2.0, "ultimos": ultimos}
    paso = {**dias(PRIMERO - SEMANA, 2.0), **dias(PRIMERO, 2.15), date(2027, 1, 2): 3.0}
    assert ultimos[-1][0] == parte["fecha"]
    def contuvo(parte: dict) -> list[int]:
        return [c.en80 for c in cuentas.de_sellos({PRIMERO: sello(parteDe=parte)}, {"precio-mayor": verdad(paso)}, {})]
    assert contuvo(parte) == [1] and contuvo({k: parte[k] for k in ("fecha", "valor")}) == [0]


def test_si_la_fuente_deja_de_traer_un_alimento_los_demas_se_cuentan():
    papa = sello()["respuestas"][0]
    dos = {**sello(), "respuestas": [{**papa, "serie": "precio-mayor.olluco"}, papa]}
    paso = {**dias(PRIMERO - SEMANA, 2.0), **dias(PRIMERO, 2.15)}
    assert [c.alimento for c in cuentas.de_sellos({PRIMERO: dos}, {"precio-mayor": verdad(paso)}, {})] == ["papa"]


@pytest.mark.parametrize("movido, regla, cuentan", [(1.6, MODELO, {MODELO: 1}), (1.61, MODELO, {MODELO: 0}), (1.6, "ancha", {"ancha": 1, "ancha" + MOVIDOS: 0}),
                                                    (2.5, "ancha", {"ancha": 1, "ancha" + MOVIDOS: 1}), (2.51, "ancha", {"ancha": 1, "ancha" + MOVIDOS: 0})])
def test_lo_que_el_freno_no_dejo_publicar_queda_con_cero_casos(movido, regla, cuentan):
    como = viva.tramos({"precio-mayor": base(movidas=ANCHA), "ingreso": {"firma": None}})
    paso = {**dias(PRIMERO - SEMANA, 2.0), **dias(PRIMERO, 2.15)}
    salen = cuentas.de_sellos({PRIMERO: sello(movido=movido, regla=regla)}, {"precio-mayor": verdad(paso)}, como)
    assert {c.regla: c.casos for c in salen} == cuentan


@pytest.mark.parametrize("salto, regla, cuentan", [
    ({"salto": 2.0}, MODELO, {MODELO: 1}), ({"salto": 2.01}, MODELO, {MODELO: 0}), ({}, MODELO, {MODELO: 1}), ({"salto": 2.01}, "simple", {"simple": 0}),
    ({"salto": 2.0}, "ancha", {"ancha": 1, "ancha" + MOVIDOS: 1}), ({"salto": 2.01}, "ancha", {"ancha": 1, "ancha" + MOVIDOS: 0})])
def test_lo_que_calla_por_un_salto_tampoco_cuenta_ni_para_la_firmada_ni_para_la_simple(salto, regla, cuentan):
    """Sin saberse cuánto saltó, la pantalla lo publica: cuenta. Con la de rango más ancho, lo que de verdad usa es lo que el freno manda y no saltó."""
    como = viva.tramos({"precio-mayor": base(movidas=ANCHA, simple={"modelo": "simple"})})
    paso = {**dias(PRIMERO - SEMANA, 2.0), **dias(PRIMERO, 2.15)}
    salen = cuentas.de_sellos({PRIMERO: sello(movido=1.7 if regla == "ancha" else 0.4, regla=regla, **salto)}, {"precio-mayor": verdad(paso)}, como)
    assert {c.regla: c.casos for c in salen} == cuentan


@pytest.mark.parametrize("salto, cuentan", [(5.0, {"dia+salto": 1, SIMPLE: 0}), (5.01, {"dia+salto": 0, SIMPLE: 0}), (2.0, {"dia+salto": 1, SIMPLE: 1})])
def test_la_regla_que_mira_el_salto_cuenta_hasta_cinco_y_la_simple_a_la_que_bajaria_hasta_dos(salto, cuentan):
    """Cada una calla donde se acaba su propio examen. Con un solo límite, la firmada perdería casos que sí mostró, o la simple ganaría otros que nunca mostró."""
    como, paso = viva.tramos({"precio-mayor": base(modelo="dia+salto")}), {**dias(PRIMERO - SEMANA, 2.0), **dias(PRIMERO, 2.15)}
    una = sello(movido=0.4, salto=salto, regla="dia+salto")
    las_dos = {**{k: v for k, v in una.items() if k != "huella"}, "respuestas": [*una["respuestas"], {**una["respuestas"][0], "regla": SIMPLE}]}
    salen = cuentas.de_sellos({PRIMERO: {**las_dos, "huella": _firme(las_dos)}}, {"precio-mayor": verdad(paso)}, como)
    assert {c.regla: c.casos for c in salen} == cuentan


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


@pytest.fixture
def sin_fuente(monkeypatch):
    """El primer lunes todavía no hay nada que comparar."""
    monkeypatch.setattr(viva, "verdades", lambda carpeta, preguntas: {})


def test_el_primer_lunes_deja_una_firma_que_el_pronostico_sabe_leer(tmp_path, sin_fuente):
    salida = tmp_path / "firma.json"
    assert viva.main([str(tmp_path), str(tmp_path), str(salida), PRIMERO.isoformat()]) == 0
    for f in (x for p, x in json.loads(salida.read_text(encoding="utf-8")).items() if x["firma"] and p != "canasta"):
        prueba = {"modelo": f["modelo"], "clase": f["clase"], "acierto": {a: {} for a in f["firmados"]}}
        assert f["viva"]["hizo"] == "renueva" and con_firma(prueba, f, PRIMERO)["firma"] and "firma" not in con_firma(prueba, f, PRIMERO + 2 * SEMANA)


def test_un_archivo_a_medias_no_detiene_la_firma_del_lunes(tmp_path, sin_fuente):
    salida = tmp_path / "firma.json"
    salida.write_text('{"precio-mayor": {"mod')
    viva.deja(tmp_path, tmp_path, salida, PRIMERO)
    assert json.loads(salida.read_text(encoding="utf-8"))["precio-mayor"]["firma"] and [x.name for x in tmp_path.iterdir()] == ["firma.json"]


def test_nunca_se_escribe_encima_de_la_firma_de_quien_valida(tmp_path, sin_fuente, monkeypatch):
    """Una retirada guardada ahí sería para siempre: sin firma en la primera, nadie vuelve a mirar."""
    with pytest.raises(ValueError, match="lo escribe quien valida"):
        viva.deja(tmp_path, tmp_path, tmp_path / FIRMA.name, PRIMERO)
    usada = tmp_path / "usada.json"
    viva.deja(tmp_path, tmp_path, usada, PRIMERO)
    monkeypatch.setattr(viva, "FIRMA", usada)
    with pytest.raises(ValueError, match="lo escribe quien valida"):
        viva.deja(tmp_path, tmp_path, tmp_path / "otra.json", PRIMERO)


def test_un_dia_que_no_es_lunes_no_toca_la_firma(tmp_path, capsys):
    salida = tmp_path / "firma.json"
    salida.write_text("{}")
    assert viva.main([str(tmp_path), str(tmp_path), str(salida), "2027-01-05"]) == 1
    assert salida.read_text() == "{}" and "no lo es" in capsys.readouterr().out


def test_si_no_se_puede_leer_una_pregunta_la_otra_sigue(tmp_path, monkeypatch, capsys):
    from enso.cadenas import pronostico_cuestiones
    def tabla(carpeta, grupo, uso):
        if grupo == "precio-consumidor":
            raise DatosNoSirven("no trae la papa")
        return Tabla([("precio-mayor.papa", "lima-mayor", PRIMERO, 2.0, PRIMERO)], uso)
    monkeypatch.setattr(pronostico_cuestiones, "tabla", tabla)
    assert list(viva.verdades(tmp_path, ["precio-consumidor", "precio-mayor"])) == ["precio-mayor"] and "no trae la papa" in capsys.readouterr().out
