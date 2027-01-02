"""La cuenta de la siembra: que encuentre lo que se puso a mano, que no vea lo que no hay, y que cada condición de la regla baste para callar."""

from __future__ import annotations

import csv
import json
from math import log
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import documento  # noqa: E402
from enso.cadenas import efectos_siembra as s  # noqa: E402
from enso.cadenas import efectos_siembra_panel as sp  # noqa: E402

CAMPANAS = range(2000, 2025)
SIERRA, DE_COSTA = ("08", "12", "21", "10"), ("15", "04")
LLUVIA, CALOR = s.PREGUNTAS["papa-lluvia"], s.PREGUNTAS["papa-calor"]


def _panel(tmp_path: Path, cambia, alimentos=("papa",), lugares=SIERRA + DE_COSTA, semilla: int = 5, ruido: float = 0.0) -> s.Panel:
    """Cada departamento con su tamaño, su tendencia y un escalón entre las dos fuentes. ``cambia(alimento, lugar, campaña, lluvia)``: lo que se le pone encima, en logaritmos."""
    rng, filas = np.random.default_rng(semilla), []
    del_pais = dict(zip(CAMPANAS, rng.normal(0, 0.3, len(CAMPANAS))))
    for alimento in alimentos:
        for n, lugar in enumerate(lugares, 1):
            for c in CAMPANAS:
                lluvia = {k: del_pais[c] + rng.normal(0, 0.1) for k in ("lluvia_antes", "lluvia_siembra")}
                log_ha = 0.01 * n * (c - 2012) + 0.2 * (c >= s.SEGUNDO) + cambia(alimento, lugar, c, sum(lluvia.values())) + rng.normal(0, 1) * ruido
                filas.append({"alimento": alimento, "lugar": lugar, "campana": c, "hectareas": 1000 * n * np.exp(log_ha), **lluvia,
                              **{k: rng.normal(0, 1) for k in ("calor_antes", "calor_siembra")}, "precio": np.exp(rng.normal(0, 0.3))})
    with open(tmp_path / "p.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, sp.COLUMNAS)
        w.writeheader()
        w.writerows(filas)
    return s.lee(tmp_path / "p.csv")


def _palabra(p: s.Panel, q: s.Pregunta = LLUVIA, marzo: s.Panel | None = None) -> str:
    return s.responde(p, marzo or p, q, veces=200).palabra


# --- Leer --------------------------------------------------------------------------------------------------------------------

def test_lo_usual_es_de_cada_fuente_y_el_que_siembra_poco_no_entra(tmp_path):
    """499 hectáreas de papa no alcanzan; 500, sí. En 2016, con otra fuente, lo usual es otro. El salto a diez veces queda en el triple."""
    filas = [("papa", "21", 2000 + n, ha) for n, ha in enumerate((1000, 1000, 10000))] + [("papa", "21", 2016, 4000), ("papa", "12", 2000, 3000), ("papa", "09", 2000, 499), ("papa", "08", 2016, 500)]
    with open(tmp_path / "p.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, sp.COLUMNAS)
        w.writeheader()
        w.writerows({"alimento": a, "lugar": l, "campana": c, "hectareas": ha, "precio": 2 if c == 2016 else ""} for a, l, c, ha in filas)
    p = s.lee(tmp_path / "p.csv")
    assert list(zip(p.lugar, p.campana, np.exp(p.sembrado).round(6))) == [("21", 2000, 1), ("21", 2001, 1), ("21", 2002, 3), ("21", 2016, 1), ("12", 2000, 1), ("08", 2016, 1)]
    assert p.peso.round(4).tolist() == [0.25, 1, 1, 0.8889, 0.75, 0.1111]
    assert np.isnan(p.causas["precio"][:3]).all() and p.causas["precio"][3] == pytest.approx(log(2))
    assert np.isnan(p.causas["sembrado_antes"][[0, 3, 4, 5]]).all() and p.causas["sembrado_antes"][[1, 2]].tolist() == [0, 0]


# --- La cuenta ---------------------------------------------------------------------------------------------------------------

def test_encuentra_el_cambio_que_se_puso_aunque_cada_uno_crezca_a_su_paso_y_cambie_la_fuente(tmp_path):
    """Con 0,06 por cada vez la lluvia de antes y otro tanto por la de la siembra, 30 % menos lluvia en las dos deja 4,2 % menos: 0,7 elevado a 0,12."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.06 * x)
    c = s.Cuenta(p, LLUVIA.causas)
    assert s.Cifra(c.suma(c.X), 0).dice(LLUVIA.por) == pytest.approx(100 * (0.7 ** 0.12 - 1), abs=0.05)


def test_el_que_siembra_mas_pesa_mas(tmp_path):
    """El más grande responde 0,1 y los otros cinco nada. Pesa 6 de 21: la cifra del país queda cerca de 0,1 × 6 / 21 por cada causa, no de 0,1 / 6."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.1 * x * (l == "04"))
    c = s.Cuenta(p, LLUVIA.causas)
    assert c.suma(c.X) == pytest.approx(2 * 0.1 * 6 / 21, rel=0.2)


def test_lo_que_va_al_lado_se_quita_antes_de_medir(tmp_path):
    """La siembra solo sigue al calor, y el precio va con el calor: con el calor al lado, del precio no queda nada."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.0)
    p = p._replace(sembrado=p.sembrado + 0.05 * p.causas["calor_antes"], causas={**p.causas, "precio": p.causas["precio"] + p.causas["calor_antes"]})
    solo, con = s.Cuenta(p, ("precio",)), s.Cuenta(p, ("precio",), ("calor_antes",))
    assert solo.suma(solo.X) > 0.03 and con.suma(con.X) == pytest.approx(0, abs=1e-9)


def test_con_lo_de_cada_campana_aparte_solo_queda_la_diferencia_entre_departamentos(tmp_path):
    """Lo que un año le pasó a todo el país se va entero, aunque sea mucho más que lo de la lluvia."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.05 * x + 0.9 * (c % 3 == 0))
    c = s.Cuenta(p, LLUVIA.causas, por_campana=True)
    assert c.suma(c.X) == pytest.approx(0.1, abs=1e-9)


def test_copiar_cada_departamento_no_hace_mas_seguro_el_resultado(tmp_path):
    """Dos departamentos que dicen lo mismo son una sola noticia. Si el error bajara a 0,7 veces, estaría contando filas y no campañas."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.05 * x, ruido=0.1)
    doble = s.Panel(*(np.concatenate(par) for par in ((p.alimento, p.alimento), (p.lugar, np.char.add(p.lugar, "b")), (p.campana, p.campana), (p.peso, p.peso), (p.sembrado, p.sembrado))),
                    {k: np.concatenate([v, v]) for k, v in p.causas.items()})
    uno, dos = s.Cuenta(p, LLUVIA.causas), s.Cuenta(doble, LLUVIA.causas)
    assert uno.por_grupo() > 0.001 and dos.por_grupo() == pytest.approx(uno.por_grupo())
    assert s.Cuenta(p, LLUVIA.causas[::-1]).por_grupo() == pytest.approx(uno.por_grupo()), "es el error de la suma: da igual qué causa va primero"


def test_lo_que_se_baraja_es_lo_que_queda_de_la_causa_sin_lo_que_va_al_lado(tmp_path):
    """El precio casi repite al calor. Barajar el precio entero daría un azar cinco veces más angosto que lo que de verdad puede fallar la cuenta."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.0, ruido=0.1)
    p = p._replace(causas={**p.causas, "precio": p.causas["calor_antes"] + 0.2 * p.causas["calor_siembra"]})
    c = s.Cuenta(p, ("precio",), ("calor_antes",))
    assert 0.5 < c.barajadas(200).std() / c.por_grupo() < 2


def test_la_campana_sin_lo_sembrado_el_ano_antes_no_entra_en_la_del_precio(tmp_path):
    p = _panel(tmp_path, lambda a, l, c, x: 0.0, ruido=0.05)
    assert s.responde(p, p, s.PREGUNTAS["papa-precio"], veces=5).campanas == 24


def test_al_barajar_ninguna_campana_sale_de_su_fuente(tmp_path):
    """Sin lluvia distinta hasta 2015 y sin cambios de siembra después, barajar dentro de cada tramo no junta nunca una cosa con la otra: siempre cero."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.0, ruido=0.1)
    primero = p.campana < s.SEGUNDO
    p = p._replace(sembrado=np.where(primero, p.sembrado, 0.0), causas={**p.causas, **{k: np.where(primero, 0.0, p.causas[k]) for k in LLUVIA.causas}})
    assert np.abs(s.Cuenta(p, LLUVIA.causas).barajadas(50)).max() < 1e-9


def test_al_barajar_los_departamentos_de_una_campana_van_juntos(tmp_path):
    """Si todo el país siembra según la lluvia del país, el azar tiene que dar tan ancho como con 25 campañas, no como con 150 filas: con cada fila por su cuenta saldría menos de la mitad."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.0)
    del_ano = np.random.default_rng(3).normal(0, 0.1, 30)
    p = p._replace(sembrado=del_ano[p.campana - 2000])
    c = s.Cuenta(p, LLUVIA.causas)
    rng, sueltas = np.random.default_rng(1), []
    for _ in range(300):
        sueltas.append(c.suma(c.X[rng.permutation(len(c.X))]))
    assert c.barajadas(300).std() > 2 * np.std(sueltas)


def test_el_rango_es_el_mas_ancho_de_los_dos(tmp_path, monkeypatch):
    c = s.Cuenta(_panel(tmp_path, lambda a, l, c, x: 0.05 * x, ruido=0.1), LLUVIA.causas)
    for barajar, grupo in ((0.5, 0.2), (0.2, 0.5)):
        monkeypatch.setattr(c, "barajadas", lambda veces, sd=barajar: np.array([-sd, sd]))
        monkeypatch.setattr(c, "por_grupo", lambda se=grupo: se)
        assert c.cifra().error == pytest.approx(0.5)


def test_el_rango_de_algo_que_baja_va_del_menor_al_mayor():
    """A mano: 0,7 elevado a (0,126 ± 1,96 × 0,038). Con 99 de cada 100, ± 2,576."""
    x = s.Cifra(0.126, 0.038)
    assert (x.dice(log(0.7)), x.rango(log(0.7)), x.rango(log(0.7), s.Z99)) == (-4.4, [-6.9, -1.8], [-7.7, -1.0])
    assert s.Cifra(-0.126, 0.038).sin_cero(s.Z99) and not s.Cifra(-0.126, 0.05).sin_cero(s.Z99)


# --- La regla ----------------------------------------------------------------------------------------------------------------

def test_lo_que_aguanta_todo_es_una_asociacion_y_nunca_un_efecto(tmp_path):
    h = s.responde(_panel(tmp_path, lambda a, l, c, x: 0.2 * x, ruido=0.05), _panel(tmp_path, lambda a, l, c, x: 0.2 * x), LLUVIA, veces=200)
    assert (h.palabra, h.casi_igual, h.campanas, h.departamentos) == ("asociacion", False, 25, 6)


def test_sin_cambio_no_se_ve_y_con_rango_angosto_es_casi_lo_mismo(tmp_path):
    """El rango de la lluvia cabe en ± 5 %; con diez veces más ruido, no cabe: no se ve, pero tampoco se puede decir que sea lo mismo."""
    poco, mucho = (s.responde(_panel(tmp_path, lambda a, l, c, x: 0.0, ruido=r), _panel(tmp_path, lambda a, l, c, x: 0.0), LLUVIA, veces=200) for r in (0.05, 0.5))
    assert [(h.palabra, h.casi_igual) for h in (poco, mucho)] == [("no-se-ve", True), ("no-se-ve", False)]


@pytest.mark.parametrize("donde", [
    pytest.param(lambda a, l, c, x: 0.3 * x if c < 2016 else -0.05 * x, id="en la otra fuente va al revés"),
    pytest.param(lambda a, l, c, x: 0.3 * x if l in DE_COSTA else -0.02 * x, id="en la sierra va al revés"),
])
def test_basta_con_que_una_parte_vaya_al_reves_para_callar(tmp_path, donde):
    p = _panel(tmp_path, donde, ruido=0.02)
    assert s.responde(p, p, LLUVIA, veces=200).cifra.sin_cero(s.Z99), "si el rango tocara el cero, callaría por otra razón"
    assert _palabra(p) == "no-se-ve"


def test_si_con_el_ano_cortado_en_marzo_va_al_reves_solo_se_corrio_la_siembra(tmp_path):
    p, al_reves = (_panel(tmp_path, lambda a, l, c, x, v=v: v * x, ruido=0.02) for v in (0.2, -0.2))
    assert (_palabra(p, marzo=p), _palabra(p, marzo=al_reves)) == ("asociacion", "no-se-ve")


def _con_sueltas(tmp_path: Path, sueltas: dict, lo_demas, q: s.Pregunta = LLUVIA) -> s.Panel:
    """En las campañas ``sueltas`` la causa cae mucho, y la siembra se mueve lo que dice cada una; en las otras cambia ``lo_demas(campaña)`` por cada unidad de la causa."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.0, ruido=0.002)
    p = p._replace(sembrado=p.sembrado + np.array([lo_demas(c) for c in p.campana]) * sum(p.causas[k] for k in q.causas))
    la = np.isin(p.campana, list(sueltas))
    return p._replace(sembrado=p.sembrado + np.array([sueltas.get(c, 0.0) for c in p.campana]), causas={**p.causas, **{k: np.where(la, p.causas[k] - 1.5, p.causas[k]) for k in q.causas}})


@pytest.mark.parametrize("q", [LLUVIA, CALOR], ids=["lluvia", "calor"])
def test_si_casi_todo_sale_de_la_campana_mas_seca_se_calla_solo_en_la_lluvia(tmp_path, monkeypatch, q):
    """Ya se sabía que 2022 fue la de menos papa: sin ella tiene que quedar la mitad de lo de la lluvia. Al calor, o si la suelta es otra campaña, no se le pide."""
    monkeypatch.setattr(s.Cifra, "sin_cero", lambda self, z: True)
    en_2022, en_2019 = (_con_sueltas(tmp_path, {c: -0.45}, lambda c: 0.01, q) for c in (2022, 2019))
    assert s._valor(en_2022.sin(2022), q) / s._valor(en_2022, q) < 0.5
    assert [_palabra(en_2022, q), _palabra(en_2019, q)] == ["no-se-ve" if q is LLUVIA else "asociacion", "asociacion"]
    assert _palabra(_con_sueltas(tmp_path, {2022: -0.45}, lambda c: 0.14), LLUVIA) == "asociacion"


@pytest.mark.parametrize("sueltas, desde_2016, al_reves", [
    pytest.param({2019: -0.45}, -0.15, [2019, "sin las dos"], id="una"),
    pytest.param({2019: -0.45, 2018: -0.45}, -0.15, ["sin las dos"], id="solo quitando las dos"),
    pytest.param({2019: -0.45, 2018: 0.35}, 0.01, [2019], id="una, tapada por otra que va al revés")])
def test_si_el_signo_depende_de_una_campana_o_de_las_dos_que_mas_pesan_se_calla(tmp_path, monkeypatch, sueltas, desde_2016, al_reves):
    """Las dos mitades van igual que el total: lo único que avisa es quitar campañas."""
    monkeypatch.setattr(s.Cifra, "sin_cero", lambda self, z: True)
    p = _con_sueltas(tmp_path, sueltas, lambda c: 0.01 if c < s.SEGUNDO else desde_2016)
    van = {"todo": p, "antes": p.con(p.tramo == 0), "desde 2016": p.con(p.tramo == 1), **{c: p.sin(c) for c in CAMPANAS}, "sin las dos": p.sin(2018, 2019)}
    assert [k for k, x in van.items() if s._valor(x, LLUVIA) < 0] == al_reves
    assert _palabra(p) == "no-se-ve"


@pytest.mark.parametrize("valor, error, palabra, casi_igual", [
    (0.1, 0.1 / 2.5, "no-se-ve", False), (0.1, 0.1 / 2.6, "asociacion", False), (0.02, 0.005, "asociacion", False),
    (0.0, 0.02, "no-se-ve", True), (0.0, 0.03, "no-se-ve", False), (0.03, 0.02, "no-se-ve", False), (-0.03, 0.02, "no-se-ve", False)])
def test_se_ve_con_99_de_cada_100_y_es_lo_mismo_si_un_grado_no_mueve_mas_de_5(tmp_path, monkeypatch, valor, error, palabra, casi_igual):
    """Un grado con error 0,03 puede mover 6 %: no es «lo mismo», aunque medio grado mueva 3. Y lo que se ve, por chico que sea, no se dice que sea lo mismo."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.0)
    p = p._replace(sembrado=p.sembrado + 0.1 * (p.causas["calor_antes"] + p.causas["calor_siembra"]))
    monkeypatch.setattr(s.Cuenta, "cifra", lambda self, veces: s.Cifra(valor, error))
    h = s.responde(p, p, CALOR)
    assert (h.palabra, h.casi_igual) == (palabra, casi_igual)


@pytest.mark.parametrize("van, palabra", [(("cebolla", "tomate"), "asociacion"), (("cebolla",), "no-se-ve")])
def test_de_las_verduras_dos_de_tres_tienen_que_ir_como_el_total(tmp_path, van, palabra):
    q = s.Pregunta(s.VERDURAS, LLUVIA.causas, (), 1.0, 1.0)
    p = _panel(tmp_path, lambda a, l, c, x: (0.5 if a in van else -0.03) * x, alimentos=s.VERDURAS, ruido=0.02)
    assert s.responde(p, p, q, veces=200).cifra.sin_cero(s.Z99) and _palabra(p, q) == palabra


# --- La campaña más seca -----------------------------------------------------------------------------------------------------

OTRAS = [c for c in range(2016, 2025) if c not in (2022, 2023)]


def _a_mano(p: s.Panel, lugar: str) -> tuple[float, ...]:
    """Su peso, cuánto se aparta su lluvia antes y al sembrar, lo que se esperaba (0,06 por cada lluvia, sin su recta) y lo sembrado en 2021 y en 2022."""
    k = p.lugar == lugar
    antes, al_sembrar, sembrado = (dict(zip(p.campana[k], v[k])) for v in (p.causas["lluvia_antes"], p.causas["lluvia_siembra"], p.sembrado))
    las_dos = [0.06 * (antes[c] + al_sembrar[c]) for c in (*OTRAS, 2022)]
    return (float(p.peso[k & (p.campana == 2022)][0]), *(x[2022] - sum(x[c] for c in OTRAS) / 7 for x in (antes, al_sembrar)), las_dos[-1] - np.polyval(np.polyfit(OTRAS, las_dos[:-1], 1), 2022), np.exp(sembrado[2021]),
            np.exp(sembrado[2022]))


def test_de_la_campana_mas_seca_se_dice_lo_que_se_esperaba_sin_haberla_visto(tmp_path):
    """La raya pone 0,06 por cada lluvia. A las dos escondidas se les pone encima otra cosa, 0,1 y 0,5 menos: si enseñaran algo, lo esperado cambiaría."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.06 * x - {2022: 0.1, 2023: 0.5}.get(c, 0))
    p.causas["lluvia_antes"][p.lugar == "04"] = np.nan
    peso, antes, lluvia, esperado, en_2021, en_2022 = np.array([_a_mano(p, lugar) for lugar in (*SIERRA, "15")]).T
    x = s.la_mas_seca(p)
    assert x.departamentos == 5
    assert (x.antes, x.lluvia, x.esperado, x.cambio) == pytest.approx((*(np.average(v, weights=peso) for v in (antes, lluvia, esperado)), log(peso @ en_2022 / (peso @ en_2021))), abs=1e-9)
    assert abs(x.esperado) > 0.001 and abs(x.antes - x.lluvia) > 0.01


def test_lo_esperado_es_lo_de_la_raya_que_se_aprende_borrando_las_escondidas(tmp_path):
    """El más grande responde 0,1 y los demás nada. Por el otro camino: se borran las dos campañas, se saca la raya y se pone la lluvia de 2022 de cada uno, sin su propia recta."""
    p = _panel(tmp_path, lambda a, l, c, x: 0.1 * x * (l == "04") - 0.3 * (c in (2022, 2023)))
    c = s.Cuenta(p.sin(2022, 2023), LLUVIA.causas)
    X = c._limpia(c.X * c.raiz[:, None])
    raya, aparte = np.linalg.solve(X.T @ X, X.T @ c.y), np.zeros(2)
    for lugar in SIERRA + DE_COSTA:
        k = (p.lugar == lugar) & (p.campana >= 2016) & ~np.isin(p.campana, (2022, 2023))
        en = (p.lugar == lugar) & (p.campana == 2022)
        aparte += p.peso[en][0] * np.array([p.causas[n][en][0] - np.polyval(np.polyfit(p.campana[k], p.causas[n][k], 1), 2022) for n in LLUVIA.causas])
    assert s.la_mas_seca(p).esperado == pytest.approx(float(aparte @ raya), abs=1e-9)
    assert 0.01 < raya[1] < 0.05


@pytest.mark.parametrize("antes, esperado, cambio, sale", [(5.0, -3.4, -7.0, True), (5.0, -3.5, -7.0, False), (5.0, -0.1, -7.0, True), (5.0, 0.0, -7.0, False), (5.0, 1.0, -7.0, False), (5.0, -2.0, 1.0, False),
                                                           (10.0, -2.0, -7.0, True), (-10.0, -2.0, -7.0, True), (10.1, -2.0, -7.0, False), (-10.1, -2.0, -7.0, False)])
def test_la_frase_de_la_mas_seca_solo_vale_si_antes_llovio_como_siempre_y_se_esperaba_menos_de_la_mitad(antes, esperado, cambio, sale):
    x = s.Seca(log(1 + antes / 100), log(0.58), log(1 + esperado / 100), log(1 + cambio / 100), 13)
    if not sale:
        with pytest.raises(ValueError, match="2022-23"):
            s._dice_la_seca(x)
        return
    dice = s._dice_la_seca(x)
    assert [dice[k] for k in ("campana", "evidencia", "lluviaAntes", "porcentajeDeLluvia", "esperado", "valor", "departamentos")] == ["2022-23", "cuenta", antes, -42.0, esperado, cambio, 13]


# --- Lo que sale -------------------------------------------------------------------------------------------------------------

def _hallado(**otra) -> dict[str, s.Hallado]:
    """Cada pregunta con su cifra, para que ninguna pueda salir en el lugar de otra."""
    return {k: s.Hallado(s.Cifra(0.1 * n, 0.03), otra.get(k.replace("-", "_"), "no-se-ve"), False, 20 + n, 10 + n) for n, k in enumerate(s.PREGUNTAS, 1)}


SECA = s.Seca(log(1.07), log(0.6), log(0.98), log(0.9), 9)


def test_la_pieza_trae_las_frases_de_que_campana_a_cual_y_hasta_cuando_vale():
    """A mano, cada una por lo que dice su frase: 0,1 por medio grado, 0,2 por 30 % menos lluvia, 0,3 por 50 % más cara, 0,4 por medio grado."""
    (x,) = s.arma(_hallado(papa_lluvia="asociacion", verduras_precio="asociacion"), SECA, 2000, 2024)["siembra"]
    assert (x["campanas"], x["vence"], x["lluvia"]["evidencia"], x["calor"]["evidencia"], x["precio"]["evidencia"]) == ("2000-01 a 2024-25", "2027-12-31", "asociacion", "no-se-ve", "no-se-ve")
    assert [(y["valor"], y["campanas"], y["departamentos"]) for y in (x["calor"]["papa"], x["lluvia"], x["precio"], x["calor"]["verduras"])] == [(5.1, 21, 11), (-6.9, 22, 12), (12.9, 23, 13), (22.1, 24, 14)]
    assert [x["seca"][k] for k in ("lluviaAntes", "porcentajeDeLluvia", "esperado", "valor", "departamentos")] == [7.0, -40.0, -2.0, -10.0, 9]


def test_si_el_calor_dice_una_cosa_de_la_papa_y_otra_de_las_verduras_no_hay_pieza():
    with pytest.raises(ValueError, match="dos frases"):
        s.arma(_hallado(papa_calor="asociacion"), SECA, 2000, 2024)


@pytest.mark.parametrize("generado, quedan", [("2028-01-01T04:59:00Z", 1), ("2028-01-01T05:00:00Z", 0)])
def test_pasado_su_dia_en_lima_la_pieza_sale_sola_de_la_pagina(generado, quedan):
    pieza = s.arma(_hallado(), SECA, 2000, 2024)
    assert len(documento.vigente({"datosHasta": "2027-12-30", "generado": generado, "pronosticos": [], **pieza})["siembra"]) == quedan


def test_lo_que_se_publica_es_lo_que_se_midio():
    """A mano, de la tabla de ``efectos-siembra.md``, que Validación repitió con su propio programa."""
    (x,) = json.loads((Path(s.__file__).parents[1] / "data" / "cadenas" / "partes" / "siembra.json").read_text(encoding="utf-8"))["siembra"]
    assert [(y["valor"], y["rango"], y["campanas"], y["departamentos"]) for y in (x["lluvia"], x["calor"]["papa"], x["calor"]["verduras"], x["precio"])] == [
        (-4.4, [-7.0, -1.7], 25, 13), (-1.4, [-3.7, 1.1], 25, 19), (2.8, [-0.2, 5.8], 25, 15), (1.7, [-1.3, 4.7], 22, 19)]
    assert (x["titulo"], x["lluvia"]["frase"], x["calor"]["frase"], x["precio"]["frase"], x["lluvia"]["evidencia"]) == (s.TITULO, s.LLUVIA, s.CALOR, s.PRECIO, "asociacion")
    assert x["seca"] == {"frase": s.SECA, "evidencia": "cuenta", "campana": "2022-23", "lluviaAntes": 4.9, "porcentajeDeLluvia": -42.0, "esperado": -2.3, "valor": -7.1, "departamentos": 13}
