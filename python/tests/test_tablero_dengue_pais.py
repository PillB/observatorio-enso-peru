"""La proyección de casos de dengue del país: qué regla se usa, con qué se probó y cuándo no se da (``den_pais``, ``tools/dengue_pais``)."""

from __future__ import annotations

import csv
import io
import json
import re
import shutil
import zipfile
from datetime import date, datetime, timedelta, timezone
from itertools import chain
from math import exp, log, pi, sin

import pytest

from dengue_muestra import AHORA, leida, validar
from enso.tablero import den_aciertos, den_lista, den_modelo as dm, den_pais as dp, dengue
from enso.tablero.den_lista import Ventana
from test_tablero_dengue_archivo import con_modelo, registro, sin_lugar
from tools import dengue_pais as t

HOY, SEMANA = date(2026, 12, 30), timedelta(weeks=1)
FICHA = json.loads(dp.DATOS.read_text(encoding="utf-8"))
HISTORIA = dp.Historia.de(FICHA["historia"])


def ventana(ultimas: list, semana=(2026, 50), leidas=(1, 1, 1)) -> Ventana:
    """Doce semanas con todos los casos del país en un distrito; ``leidas`` son las tres últimas."""
    codigos = [d.codigo for d in dm.distritos()]
    casos = [1000.0] * 9 + ultimas
    pais = [1000] * 9 + [round(n) if si else None for n, si in zip(ultimas, leidas)]
    return Ventana(semana, {c: casos if i == 0 else [0.0] * 12 for i, c in enumerate(codigos)}, {}, pais, [])


# --- La regla ---------------------------------------------------------------------------------------------------------------

def historia(casos=lambda d: 1000.0, desde=date(2016, 1, 3), semanas=52 * 6 + 20) -> dp.Historia:
    return dp.Historia({desde + i * SEMANA: casos(desde + i * SEMANA) for i in range(semanas)})


def test_la_cuenta_hecha_a_mano():
    """Época que duplica en la primera semana y sigue igual; ritmo de 10 % por semana. Falla si cambia un peso, el apagado o el logaritmo."""
    camino = dp.combina(log(1000), log(1.1), [log(2), log(2), log(2)])
    a = [0.7, 0.7 + 0.49, 0.7 + 0.49 + 0.343]
    assert camino == pytest.approx([1000 * 2 ** 0.5 * 1.1 ** (x / 2) for x in a])


def test_la_epoca_es_la_mediana_y_no_deja_que_un_anio_mande():
    """Cinco temporadas: en cuatro, julio y agosto suben 20 % por semana; en una se triplica cada semana. Falla con el promedio."""
    def casos(d: date) -> float:
        return 1000 * {2018: 3}.get(d.year, 1.2) ** min(9, max(0, (d - date(d.year, 7, 1)).days / 7))
    assert dp.habitual(historia(casos), date(2021, 7, 25), 1) == pytest.approx([log(1.2)], abs=0.001)


def test_la_epoca_no_mira_hacia_adelante():
    """Falla si la prueba hacia atrás usa lo que todavía no había pasado: es la trampa que hace parecer bueno a cualquier modelo."""
    d = date(2020, 3, 1)
    futuro = dp.Historia({k: n if k < d else 7 * n for k, n in HISTORIA.casos.items()})
    assert dp.habitual(futuro, d, 9) == dp.habitual(HISTORIA, d, 9) is not None


def test_el_mismo_domingo_de_otro_anio_nunca_queda_lejos():
    """Todos los domingos de 2020 a 2035, con sus años bisiestos y de 53 semanas, contra cada uno de los treinta años de antes."""
    for domingo in (date(2020, 1, 5) + i * SEMANA for i in range(52 * 16)):
        for anios in range(1, 31):
            otro = dp._mismo_domingo(domingo, anios)
            fecha = date(domingo.year - anios, domingo.month, min(domingo.day, 28) if domingo.month == 2 else domingo.day)
            assert otro.isoweekday() == 7 and abs((otro - fecha).days) <= 4, (domingo, anios, otro)


@pytest.mark.parametrize("domingo", [date(2026, 12, 6), date(2027, 1, 3), date(2026, 3, 1)])
def test_la_epoca_compara_la_misma_fecha_de_cada_anio_y_no_se_corre(domingo):
    """Los casos dependen solo del día del año: lo habitual tiene que ser lo que cambia en esas fechas. De 52 en 52 semanas, el año 2000 quedaba un mes más adelante."""
    def casos(d: date) -> float:
        return 5000 * (1.5 + sin(2 * pi * (d - date(d.year, 1, 1)).days / 365.25)) ** 3
    domingos = [date(2000, 1, 2) + timedelta(weeks=i) for i in range((domingo - date(2000, 1, 2)).days // 7 + 1)]
    cambio = dp.habitual(dp.Historia({d: casos(d) for d in domingos}), domingo, 5)
    de_verdad = [log((casos(domingo + timedelta(weeks=i)) + 1) / (casos(domingo) + 1)) for i in range(1, 6)]
    assert cambio == pytest.approx(de_verdad, abs=0.03)


def test_sin_tres_temporadas_con_casos_no_hay_epoca():
    assert dp.habitual(historia(lambda d: 29.0), date(2021, 1, 3), 4) is None
    assert dp.habitual(historia(), date(2018, 6, 3), 4) is None


# --- La prueba --------------------------------------------------------------------------------------------------------------

def test_lo_guardado_es_lo_que_da_la_prueba():
    """Falla si alguien cambia la regla, la historia o un número del archivo sin rehacer la prueba: lo que se dice de su acierto sería de otra."""
    assert t.texto(t.prueba(FICHA)) == dp.DATOS.read_text(encoding="utf-8")


@pytest.mark.parametrize("semilla", range(5))
def test_se_publica_un_mes_y_no_dos_con_cualquier_atraso(semilla, monkeypatch):
    """La decisión no puede salir del azar con que se simula el atraso."""
    monkeypatch.setattr(t.origenes, "__defaults__", (semilla,))
    este, segundo = t.prueba(FICHA)["bloques"]
    assert este["publica"] and not segundo["publica"]
    assert este["comparadas"]["crece8"]["contraIgual"] > 1 > este["comparadas"]["mitad"]["contraIgual"]


def test_el_rango_se_calcula_con_temporadas_que_ya_terminaron():
    """Falla si la temporada que se prueba, o una posterior, entra a su propio rango."""
    errores = {a: [0.1, -0.1] for a in range(2000, 2009)}
    notas = t.hacia_adelante({**errores, 2009: [5.0]})
    assert sorted(notas) == [2008, 2009] and notas[2009].cubre == 0.0 and notas[2009].ancho == pytest.approx(0.2)


def test_cada_temporada_pesa_igual():
    """Una epidemia larga con errores de 1 y nueve temporadas cortas con errores de 0,1. Contando fechas sueltas, el rango sería 10 veces mayor."""
    q = t.cuantiles({0: [1.0] * 90, **{a: [0.1] for a in range(1, 10)}})
    assert q == pytest.approx([-0.1, -0.1, -0.1, 0, 0.1, 0.1, 0.1])


def test_el_error_de_intervalos_hecho_a_mano():
    """Bracher y otros (2021). Dentro cuesta el ancho; fuera, además, lo que se pasó."""
    q = [-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0]
    assert t.wis(0, q) == pytest.approx((0.05 * 6 + 0.1 * 4 + 0.25 * 2) / 3.5)
    assert t.wis(4, q) == pytest.approx((0.5 * 4 + 0.05 * 6 + 0.1 * 4 + 0.25 * 2 + 1 + 2 + 3) / 3.5)


@pytest.mark.parametrize("r, anidada, margen, sale", [
    ({"contraIgual": 0.90, "cobertura80": 0.70}, 0.90, log(5) / 2, True), ({"contraIgual": 0.91, "cobertura80": 0.9}, 0.8, 0.1, False),
    ({"contraIgual": 0.8, "cobertura80": 0.69}, 0.8, 0.1, False), ({"contraIgual": 0.8, "cobertura80": 0.9}, 0.91, 0.1, False),
    ({"contraIgual": 0.8, "cobertura80": 0.9}, 0.8, log(5.1) / 2, False)])
def test_cada_regla_para_publicar_basta_para_frenar(r, anidada, margen, sale):
    assert t._publica(r, {"contraIgual": anidada}, margen) is sale


# --- La historia ------------------------------------------------------------------------------------------------------------

def _fila(dia: str, casos, distrito="PIURA", pais="PERU", cada="Week") -> dict:
    return {"adm_0_name": pais, "adm_2_name": distrito, "calendar_start_date": dia, "dengue_total": casos, "T_res": cada}


def test_de_opendengue_se_suman_los_distritos_y_no_la_fila_del_pais(tmp_path):
    filas = [_fila("2020-01-05", 3), _fila("2020-01-05", 4, "SULLANA"), _fila("2020-01-05", 90, "NA"), _fila("2020-01-05", 8, pais="CHILE"),
             _fila("2020-01-01", 500, cada="Year"), _fila("2020-01-12", 5)]
    texto = io.StringIO()
    w = csv.DictWriter(texto, filas[0])
    w.writeheader()
    w.writerows(filas)
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as z:
        z.writestr("a.csv", texto.getvalue())
    assert t.une(t._del_zip(tmp_path / "a.zip"), t._sigue("2020-01-19=6,7")) == {"desde": "2020-01-05", "valores": [7, 5, 6, 7]}


@pytest.mark.parametrize("dias", [["2020-01-05", "2020-01-19"], ["2020-01-06", "2020-01-13"], ["2020-01-05", "2020-01-12", "2020-01-15"]])
def test_una_historia_con_huecos_o_corrida_no_se_acepta(dias):
    """Un hueco correría un año entero contra la semana equivocada sin que nada fallara."""
    with pytest.raises(ValueError, match="semana tras otra"):
        t.une({date.fromisoformat(d): 1.0 for d in dias}, {})


def test_la_historia_guardada_dice_de_donde_sale_y_con_que_licencia():
    assert "10.1038/s41597-024-03120-7" in FICHA["fuente"]["hasta2025"] and "CC BY-SA" in FICHA["licencia"]
    assert HISTORIA.casos[date(2026, 12, 6)] == 21567 and max(HISTORIA.casos) == date(2026, 12, 6), "solo semanas que ya se completaron"


# --- Lo que se publica -------------------------------------------------------------------------------------------------------

def test_el_centro_va_en_su_rango_y_el_rango_es_el_de_la_prueba():
    p = dp.proyecta(date(2026, 12, 13), [19000.0, 21000.0, 22000.0])
    b = FICHA["bloques"][0]
    camino = dp.trayectoria(HISTORIA, date(2026, 12, 13), [19000.0, 21000.0, 22000.0], 5)
    assert p.esperado == pytest.approx(sum(camino[1:])), "de la segunda a la quinta semana, como el pronóstico por distrito"
    assert (p.rango[0] / p.esperado, p.rango[1] / p.esperado) == pytest.approx((exp(-b["margen"]), exp(b["margen"])))


@pytest.mark.parametrize("nivel, sin", [(21567, False), (21700, True)])
def test_se_dice_si_el_pais_nunca_estuvo_en_ese_nivel(nivel, sin):
    maximo = max(HISTORIA.casos.values())
    assert maximo == 21628 and dp.proyecta(date(2026, 12, 13), [9000.0, 9000.0, float(nivel)]).sin_precedente is sin


def _publicada() -> tuple[dict, list[dict]]:
    return dp.publica(ventana([19000.0, 21000.0, 22000.0]), HOY)


def _que_dice_el_validador(**cambia) -> list[str]:
    return validar.reglas_dengue_resumen({"pais": {**_publicada()[0], **cambia}, "alto": {"total": 0, "codigos": []}, "entra": {"total": 0, "codigos": []}})


def test_lo_publicado_va_redondeado_y_dice_por_que_no_hay_segundo_mes():
    pais, avisos = _publicada()
    p = pais["proyeccion"]
    assert avisos == [] and pais["sinProyeccion"] is None and p["segundoMes"] == {"seDa": False, "veces": 9.7}
    numeros = [p["rango"][0], p["esperado"], p["rango"][1]]
    assert numeros == sorted(numeros) == [den_lista.redondo(n) for n in numeros]


def test_lo_publicado_cumple_el_contrato_y_lo_que_se_contradice_no():
    p = _publicada()[0]["proyeccion"]
    assert _que_dice_el_validador() == []
    assert "D7" in _que_dice_el_validador(proyeccion={**p, "esperado": p["rango"][1] + 1})[0]
    assert "D6" in _que_dice_el_validador(proyeccion=None, sinProyeccion=None)[0]
    assert "D6" in _que_dice_el_validador(sinProyeccion="por algo")[0]


@pytest.mark.parametrize("ultimas, leidas, dice, codigos", [
    ([19000.0, 21000.0, 22000.0], (1, 1, 0), "le falta la última semana", ["den-sin-proyeccion"]),
    ([19000.0, 21000.0, 22000.0], (0, 1, 1), "le falta la última semana", ["den-sin-proyeccion"]),
    ([19000.0, 21000.0, 0.0], (1, 1, 1), "no trae casos", ["den-sin-proyeccion"]),
    ([400.0, 480.0, 510.0], (1, 1, 1), "500 casos por semana o más", [])])
def test_sin_con_que_no_hay_proyeccion_y_dice_por_que(ultimas, leidas, dice, codigos):
    """Con pocos casos es lo normal y no se avisa: un aviso de todos los días deja de leerse."""
    pais, avisos = dp.publica(ventana(ultimas, leidas=leidas), HOY)
    assert pais["proyeccion"] is None and dice in pais["sinProyeccion"] and [a["codigo"] for a in avisos] == codigos


def test_en_enero_la_semana_52_sin_leer_no_quita_la_proyeccion():
    """La sala deja de mostrar 2026 antes de que cierre su última semana. Falla si por eso se pierde justo cuando más se mira."""
    v = ventana([22000.0, 21000.0, 20000.0], (2027, 1), (1, 0, 1))
    assert dp.publica(v, date(2027, 1, 14))[0]["proyeccion"]["esperado"] > 0


def test_una_prueba_que_ya_no_pasa_o_vieja_se_dice():
    no_pasa = {**FICHA, "bloques": [{**FICHA["bloques"][0], "publica": False}, FICHA["bloques"][1]]}
    pais, avisos = dp.publica(ventana([19000.0, 21000.0, 22000.0]), HOY, no_pasa)
    assert pais["proyeccion"] is None and [a["codigo"] for a in avisos] == ["den-sin-proyeccion"]
    ajustada = date.fromisoformat(FICHA["ajustadoEl"])
    assert [[a["codigo"] for a in dp.publica(ventana([19000.0, 21000.0, 22000.0]), ajustada + timedelta(days=d))[1]] for d in (400, 401)] == [[], ["den-proyeccion-vieja"]]


#: Lo que falta hacer, revisar o aprobar va en docs/operaciones.md. ``dengue-pie.js`` pone cada aviso y cada fuente en la página tal como vienen.
PARA_ADENTRO = re.compile(r"\btoca\b|revis|prob(?:ó|ado|ar)|prueba|aprob|aprueb|pendiente|todavía|hasta que|no la use|falta (?:que|rehacer)|provisional|borrador|\bregla\b|ajust|se cierra|se pierden", re.I)


def _en_cada_caso() -> list[tuple[dict, list[dict]]]:
    """La proyección vieja y una por cada motivo para no darla."""
    alta, falla = [19000.0, 21000.0, 22000.0], {**FICHA, "bloques": [{**FICHA["bloques"][0], "publica": False}, FICHA["bloques"][1]]}
    sin_pasado = {**FICHA, "historia": {"desde": "2026-01-04", "valores": [100] * 48}}
    return [dp.publica(ventana(alta), date(2028, 12, 30)), dp.publica(ventana(alta, leidas=(1, 1, 0)), HOY), dp.publica(ventana([19000.0, 21000.0, 0.0]), HOY),
            dp.publica(ventana([400.0, 480.0, 510.0]), HOY), dp.publica(ventana(alta), HOY, falla), dp.publica(ventana(alta), HOY, sin_pasado),
            dp.publica(ventana([18000.0] * 3), HOY, ausentes={"Lima": _falta(5000)})]


def _avisos(casos: list) -> dict[str, str]:
    p = den_aciertos.comprueba(_sellada({"esperado": 200, "rango": [100, 300]}), {"150101": 1.0})
    dichos = [*den_aciertos.juzga(den_aciertos.Registro([p] * 6, [], [])), *chain.from_iterable(d for _, d in casos)]
    return {a["codigo"]: a["texto"] for a in dichos}


def test_lo_que_se_lee_no_habla_de_lo_que_falta_hacer_ni_revisar():
    casos = _en_cada_caso()
    razones, avisos = {pais["sinProyeccion"] for pais, _ in casos} - {None}, _avisos(casos)
    fuente = {f["id"]: f["que"] for f in dengue.FUENTES}["opendengue"]
    assert len(razones) == 6, "una por cada motivo de den_pais"
    assert list(filter(PARA_ADENTRO.search, [*razones, avisos["den-proyeccion-vieja"], avisos["den-sin-proyeccion"], avisos["den-proyeccion-fuera"], fuente])) == []


def test_si_la_proyeccion_falla_se_dice_cuanto_y_por_que_guiarse_y_nada_mas():
    """Sin el consejo, quien planifica tendría que adivinar qué hacer con «acertó 0 de 6»."""
    assert _avisos([])["den-proyeccion-fuera"] == (
        "La proyección de casos del país acertó su rango 0 de las últimas 6 veces. Es mejor guiarse por los casos ya notificados.")


def test_los_avisos_del_modelo_y_las_fuentes_tampoco(tmp_path, monkeypatch):
    """Son de la lista por distrito y los pone la misma página. Qué hacer con cada uno va en docs/operaciones.md."""
    monkeypatch.setattr(dengue.den_archivo, "sin_cerrar", lambda *_: True)
    febrero = date(2028, 2, 1)
    dichos = {a["codigo"]: a["texto"] for a in [*dengue._avisos_de_fecha(febrero, febrero, False), *dengue._aviso_de_cierre(tmp_path, 2026, date(2027, 2, 10)),
                                                *den_aciertos.juzga(registro(*[con_modelo(100)] * 6))]}
    assert set(dichos) == {"den-modelo-viejo", "den-anio-sin-cerrar", "den-peor-que-el-mapa"}
    assert list(filter(PARA_ADENTRO.search, [*dichos.values(), *(f["que"] for f in dengue.FUENTES)])) == []
    assert "12/12/2026" in dichos["den-modelo-viejo"] and "2026 siguen incompletas" in dichos["den-anio-sin-cerrar"] and dichos["den-peor-que-el-mapa"].endswith("Use el mapa.")


def test_la_proyeccion_vieja_dice_hasta_cuando_llega_su_historia():
    """Quien la lee ve la fecha; qué hacer está en docs/operaciones.md, adonde manda la incidencia que abre este código."""
    (dicho,) = dp.publica(ventana([19000.0, 21000.0, 22000.0]), date(2028, 12, 30))[1]
    assert dicho["codigo"] == "den-proyeccion-vieja" and "12/12/2026" in dicho["texto"]


# --- Lo dicho contra lo que pasó ----------------------------------------------------------------------------------------------

def _sellada(pais) -> dict:
    v = ventana([19000.0, 21000.0, 22000.0])
    return den_aciertos.emitido(v, den_lista.pronostico(v), HOY, datetime(2026, 12, 30, tzinfo=timezone.utc).isoformat(), pais)


@pytest.mark.parametrize("hubo, acerto", [(99.0, False), (100.0, True), (300.0, True), (301.0, False)])
def test_la_proyeccion_se_sella_y_se_comprueba(hubo, acerto):
    doc = _sellada({"esperado": 200, "rango": [100, 300], "sinPrecedente": False})
    assert doc["pais"] == {"esperado": 200, "rango": [100, 300]}
    assert den_aciertos.comprueba(doc, {"150101": hubo}).pais is acerto


def test_las_listas_selladas_antes_no_cuentan_como_fallo():
    """Las de diciembre no traen proyección. Falla si se toman como un cero o si tumban la corrida."""
    vieja = _sellada(None)
    assert [den_aciertos.comprueba(d, {"150101": 5.0}).pais for d in (vieja, {k: v for k, v in vieja.items() if k != "pais"})] == [None, None]


@pytest.mark.parametrize("dentro, fuera, avisa", [(4, 2, False), (3, 3, True), (2, 3, False)])
def test_se_avisa_si_la_proyeccion_no_acierta(dentro, fuera, avisa):
    p = den_aciertos.comprueba(_sellada({"esperado": 200, "rango": [100, 300]}), {"150101": 200.0})
    r = den_aciertos.Registro([p] * dentro + [p._replace(pais=False)] * fuera, [], [])
    assert den_aciertos.resumen(r, HOY)["pais"] == {"comprobadas": dentro + fuera, "dentro": dentro}
    assert ("den-proyeccion-fuera" in [a["codigo"] for a in den_aciertos.juzga(r)]) is avisa


def test_la_corrida_la_publica_la_sella_igual_y_lleva_sus_avisos(tmp_path, monkeypatch):
    """La corrida entera: cada cuenta puede estar bien y nadie usarla. Lo sellado tiene que ser lo que se publicó, o se comprobaría otra cosa."""
    monkeypatch.setitem(dp.ficha(), "ajustadoEl", "2025-01-01")
    doc = dengue.arma(leida(), tmp_path, AHORA)
    sellado = json.loads(next((tmp_path / "emitidos").glob("*.json")).read_text(encoding="utf-8"))["pais"]
    dicho = doc["pais"]["proyeccion"]
    assert dicho and sellado == {k: dicho[k] for k in ("esperado", "rango")}
    assert dicho["rango"][0] < dicho["esperado"] < dicho["rango"][1]
    assert "den-proyeccion-vieja" in [a["codigo"] for a in doc["avisos"]]


def _falta(casos: int, semanas=range(46, 51)) -> dict:
    return {"semanas": {str(s): casos for s in semanas}}


@pytest.mark.parametrize("ausentes, sale", [
    ({}, True),
    ({"Piura": _falta(723)}, True),  # con los 13 750 que hay por semana, 4,996 % del país
    ({"Piura": _falta(724)}, False),  # 5,002 %
    ({"Piura": _falta(400), "Provincia de Maynas, Loreto": _falta(400)}, False),
    ({"Lima": _falta(5000)}, False),
    ({"Lima": {"semanas": {"9": 9000, "10": 0, "11": 0, "12": 0, "13": 0}}}, True),
])
def test_sin_un_lugar_que_pesa_no_hay_proyeccion(ausentes, sale):
    """Cuentan las cuatro últimas semanas que traía, en orden de semana y no de texto: «9» va antes que «13»."""
    pais, avisos = dp.publica(ventana([18000.0] * 3), HOY, ausentes=ausentes)
    assert (pais["proyeccion"] is not None, [a["codigo"] for a in avisos]) == (sale, [] if sale else ["den-sin-proyeccion"])


def test_si_a_la_sala_le_falta_lima_no_se_proyecta_un_pais_sin_lima_salvo_que_alguien_lo_compruebe(tmp_path):
    """El total de un país sin Lima baja un tercio, y la proyección salía con él y se sellaba. El aviso solo llegaba a quien mantiene el robot."""
    dengue.arma(leida(), tmp_path / "a", AHORA)
    manana = leida()._replace(corte=date(2026, 12, 25))
    sin_lima = sin_lugar(manana, "15")

    def corre(carpeta, m):
        return dengue.arma(m, carpeta, AHORA + timedelta(days=1))["pais"]
    for copia in "bcd":
        shutil.copytree(tmp_path / "a", tmp_path / copia)
    assert corre(tmp_path / "b", manana)["proyeccion"]
    dicho = corre(tmp_path / "c", sin_lima)
    assert dicho["proyeccion"] is None and "Lima" in dicho["sinProyeccion"]
    (tmp_path / "d" / "comprobados.json").write_text('{"15": "2026-12-25"}', encoding="utf-8")
    assert corre(tmp_path / "d", sin_lima)["proyeccion"]
