"""Lo que suma cada enfermedad desde el 1 de noviembre hasta el último corte del CDC, con confirmados y probables."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from enso.tablero import ext_a_hoy, ext_diaria, ext_salud, ext_serie, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso
from tests.test_tablero_externo_salas import AHORA, RESPUESTAS, _Sesion, _Pagina, alterada, lee

#: Semana 44 (1 de noviembre) a la 52, leídas en la sala el 29 de diciembre: todos los casos y, de ellos, los confirmados.
CASOS = [9743, 11309, 13319, 15973, 19292, 21586, 22231, 11592, 251]
CONFIRMADOS = [6249, 6641, 7909, 8946, 9198, 9052, 7533, 2305, 19]


def _guardada(corte: str, casos: list[int], confirmados: list[int] | None, primera: int = 44) -> dict:
    antes, cero = [0] * (primera - 1), [0] * (primera - 1 + len(casos))
    return {"corte": corte, "confirmadas": 0, "confirmados": None if confirmados is None else antes + confirmados,
            "tablas": {"casos": {"15": antes + casos}, "hospital": {"15": cero}, "muertes": {"15": cero}}}


def _corre(estado: dict, ahora: str) -> dict[str, dict]:
    ctx, filas = Contexto(desde_iso(ahora), None, estado), []
    ext_serie.agrega(estado, filas, ctx.ahora)
    ext_a_hoy.agrega(ctx, filas)
    return {f["id"]: f for f in filas}


def test_suma_todo_hasta_el_corte_y_separa_los_confirmados():
    ids = _corre({"cdc-diaria-dengue": _guardada("2026-12-29", CASOS, CONFIRMADOS)}, "2026-12-29T20:00:00Z")
    total, firmes = ids["dengue-a-hoy:PE"], ids["dengue-a-hoy-confirmados:PE"]
    assert (total["valor"], firmes["valor"], firmes["denominador"]) == (125296, 57852, 125296)
    assert "del 01/11 al 29/12" in total["nombre"] and "puede subir" in total["nombre"] and total["estado"] == "vigente"
    assert total["datosHasta"] == "2026-12-29T13:00:00Z" and total["enlace"].endswith("?enf=dengue")


@pytest.mark.parametrize("en_curso", [[], [3]])
def test_sin_la_semana_en_curso_o_con_menos_de_5_llega_al_sabado(en_curso):
    """Con 3, el total menos la serie de semanas diría que son 3 personas."""
    ids = _corre({"cdc-diaria-dengue": _guardada("2026-12-29", CASOS[:8] + en_curso, CONFIRMADOS[:8] + [0] * len(en_curso))}, "2026-12-29T20:00:00Z")
    assert ids["dengue-a-hoy:PE"]["valor"] == 125296 - 251 and "al 26/12" in ids["dengue-a-hoy:PE"]["nombre"]


def test_en_enero_sigue_sumando_diciembre():
    estado = {"cdc-diaria-dengue": _guardada("2026-12-31", CASOS, CONFIRMADOS)}
    _corre(estado, "2026-12-31T20:00:00Z")
    estado["cdc-diaria-dengue"] = _guardada("2027-01-05", [400], [30], primera=1)
    ids = _corre(estado, "2027-01-05T20:00:00Z")
    assert (ids["dengue-a-hoy:PE"]["valor"], ids["dengue-a-hoy-confirmados:PE"]["valor"]) == (125296 + 400, 57852 + 30)
    assert "al 05/01" in ids["dengue-a-hoy:PE"]["nombre"]


def test_diciembre_a_medio_leer_deja_de_contar_a_los_28_dias():
    """La del 20 al 26 se leyó por última vez el 31, sin completarse: en febrero el total saldría bajo y no se da."""
    estado = {"cdc-diaria-dengue": _guardada("2026-12-31", CASOS, CONFIRMADOS)}
    _corre(estado, "2026-12-31T20:00:00Z")
    estado["cdc-diaria-dengue"] = _guardada("2027-02-02", [400] * 5, [30] * 5, primera=1)
    assert "dengue-a-hoy:PE" not in _corre(estado, "2027-02-02T20:00:00Z")


def test_si_otra_sala_corrigio_los_casos_de_una_semana_los_confirmados_de_antes_no_salen():
    estado = {"cdc-diaria-dengue": _guardada("2026-12-29", CASOS, CONFIRMADOS)}
    _corre(estado, "2026-12-29T20:00:00Z")
    estado["cdc-diaria-dengue"] = _guardada("2027-01-05", [400], [30], primera=1)
    # La edición nueva de la sala semanal trae otro corte. Con los mismos casos, los confirmados siguen siendo de esos casos.
    estado["series"]["cortes"]["dengue-se"]["2026-12-20"] = "2027-01-02"
    assert _corre(estado, "2027-01-05T20:00:00Z")["dengue-a-hoy-confirmados:PE"]["valor"] == 57852 + 30
    estado["series"]["semanas"]["dengue-se:PE"]["2026-12-20"] += 700
    ids = _corre(estado, "2027-01-05T20:00:00Z")
    assert ids["dengue-a-hoy:PE"]["valor"] == 125296 + 400 + 700 and "dengue-a-hoy-confirmados:PE" not in ids


def test_si_falta_una_semana_no_hay_total():
    estado = {"cdc-diaria-dengue": _guardada("2027-01-05", [400], [30], primera=1)}
    assert "dengue-a-hoy:PE" not in _corre(estado, "2027-01-05T20:00:00Z")


def test_sin_la_separacion_queda_el_total():
    ids = _corre({"cdc-diaria-dengue": _guardada("2026-12-29", CASOS, None)}, "2026-12-29T20:00:00Z")
    assert set(ids) == {"dengue-a-hoy:PE", "dengue-a-hoy-muertes:PE"}


def test_un_corte_viejo_lo_dice():
    ids = _corre({"cdc-diaria-dengue": _guardada("2026-12-29", CASOS, CONFIRMADOS)}, "2027-01-08T20:00:00Z")
    assert ids["dengue-a-hoy:PE"]["estado"] != "vigente"


# --- La figura de donde sale la separación ---------------------------------------------------------------------------------

def _con_tipos(cambia=lambda conf, prob: None) -> dict:
    def pone(d):
        pais = ext_diaria.convierte(RESPUESTAS["cdc-diaria-dengue"], "dengue").pais("casos")
        conf, prob = [n // 2 for n in pais], [n - n // 2 for n in pais]
        cambia(conf, prob)
        d["tipos"] = {"Conf.": conf, "Prob.": prob}
    return alterada("cdc-diaria-dengue", pone)


def test_los_confirmados_de_la_semana_cerrada():
    ids, _, _ = lee(ext_salud.dengue, _con_tipos())
    assert ids["dengue-confirmados-se:PE"]["valor"] == 21620 // 2 and "SE 50, del 13/12 al 19/12" in ids["dengue-confirmados-se:PE"]["nombre"]


@pytest.mark.parametrize("cambia", [lambda c, p: c.append(5), lambda c, p: c.__setitem__(3, c[3] + 1), lambda c, p: (c.clear(), p.clear())])
def test_si_no_suma_lo_de_la_tabla_no_se_separa(cambia):
    ids, lectura, _ = lee(ext_salud.dengue, _con_tipos(cambia))
    assert "dengue-confirmados-se:PE" not in ids and ids["dengue-se:PE"]["valor"] == 21620
    assert [c for c, _ in lectura.avisos] == ["tablero-fuente-caida"] and "confirmados y probables" in lectura.avisos[0][1]


def test_con_1_a_4_probables_no_salen_los_confirmados():
    def casi_todos(conf, prob):
        conf[49], prob[49] = conf[49] + prob[49] - 3, 3
    assert "dengue-confirmados-se:PE" not in lee(ext_salud.dengue, _con_tipos(casi_todos))[0]
    ids = _corre({"cdc-diaria-dengue": _guardada("2026-12-29", CASOS, [*CASOS[:8], CASOS[8] - 3])}, "2026-12-29T20:00:00Z")
    assert set(ids) == {"dengue-a-hoy:PE", "dengue-a-hoy-muertes:PE"}


def test_una_semana_de_1_a_4_casos_sin_confirmados_no_tumba_la_lectura():
    """El total se tapa (sin número) y los confirmados son 0: restar rompía toda la enfermedad."""
    leida = ext_diaria.Diaria(date(2026, 12, 29), 2026, {"casos": {"15": [9, 3]}}, 0, [4, 0])
    boletin = ext_salud._Boletin.__new__(ext_salud._Boletin)
    boletin.que, boletin.cerrada, boletin.anterior = "dengue", (2026, 2), (2026, 1)
    boletin.dato = lambda id_, nombre, unidad, codigo, valor, motivo=None, **_: {"id": id_, "valor": valor}
    boletin.personas = lambda id_, nombre, codigo, n, **_: {"id": id_, "valor": None if 0 < n < 5 else n}
    assert boletin.semana("PE", ext_salud.series_de(leida, "casos")["PE"])["valor"] is None
    assert ext_salud.semana_confirmados(boletin, leida) == []


def test_un_numero_tapado_de_una_enfermedad_no_quita_las_demas():
    """De 1 a 4 confirmados la fila va sin número ni hora: no debe frenar a las otras."""
    ids = _corre({"cdc-diaria-dengue": _guardada("2026-12-29", CASOS, [0] * 8 + [3]), "cdc-diaria-leptospirosis": _guardada("2026-12-29", CASOS, CONFIRMADOS)}, "2026-12-29T20:00:00Z")
    assert ids["dengue-a-hoy:PE"]["valor"] == ids["leptospirosis-a-hoy:PE"]["valor"] == 125296 and ids["dengue-a-hoy-confirmados:PE"]["valor"] is None


def test_antes_de_la_hora_del_corte_no_sale_ninguna_hora_futura():
    """El corte es de las 08:00. Una sola hora futura haría rechazar el documento entero."""
    estado = {"cdc-diaria-dengue": _guardada("2026-12-29", CASOS, CONFIRMADOS)}
    assert _corre(estado, "2026-12-29T12:30:00Z") == {} and "dengue-a-hoy:PE" in _corre(estado, "2026-12-29T13:00:00Z")


def _figura(**barras) -> dict:
    return {"x": {"opts": {"series": [{"name": f"2026 {n}.", "data": [{"value": [str(k), v]} for k, v in enumerate(l, 1)]} for n, l in barras.items()]}}}


def test_lee_las_barras_del_anio_y_salta_las_semanas_que_no_llegan():
    assert ext_diaria._tipos(_figura(Conf=[" 2305", "  19", None], Prob=[" 9287", "  232", None]), 2026) == {"Conf.": [2305, 19], "Prob.": [9287, 232]}


@pytest.mark.parametrize("responde", [FuenteCaida("no terminó"), {"x": {"opts": {"series": []}}}, {"x": 1}])
def test_si_la_figura_falla_la_lectura_sigue(responde):
    class Sesion:
        def manda(self, *_):
            pass

        def espera(self, *_):
            if isinstance(responde, Exception):
                raise responde
            return {ext_diaria.FIGURA: responde}
    assert ext_diaria._pide_tipos(Sesion(), 2026) == {}


def test_en_enero_busca_las_barras_del_anio_de_la_tabla():
    """El 4 de enero la página puede seguir con las tablas de 2026."""
    class Sesion(_Sesion):
        def espera(self, cuales, *_):
            return {ext_diaria.FIGURA: _figura(Conf=["2"], Prob=["5"])} if cuales == {ext_diaria.FIGURA} else super().espera()
    crudo = ext_diaria.lector("dengue", Sesion)(_Pagina("04-01-2027"), "x")
    assert json.loads(crudo)["tipos"] == {"Conf.": [2], "Prob.": [5]}


def test_lo_guardado_antes_de_este_cambio_todavia_se_lee():
    vieja = {k: v for k, v in _guardada("2026-12-29", CASOS, None).items() if k != "confirmados"}
    assert ext_diaria._de(json.loads(json.dumps(vieja))) == ext_diaria.Diaria(date(2026, 12, 29), 2026, vieja["tablas"], 0, None)


def test_cada_semana_lleva_sus_confirmados_y_juntas_dan_el_total():
    """Con ellas, «último mes» y «última semana» dicen cuántos son confirmados: 9052 + 7533 + 2305 de las tres que terminan el 26."""
    ids = _corre({"cdc-diaria-dengue": _guardada("2026-12-29", CASOS, CONFIRMADOS)}, "2026-12-29T20:00:00Z")
    assert "dengue-a-hoy:PE" in ids
    semana = {"id": "dengue-confirmados-se:PE"}
    filas = [semana, {"id": "dengue-se:PE", "serie": {"desde": "2026-10-25", "dias": 7, "valores": [9000, *CASOS], "incompletos": 2}}]
    ext_a_hoy._historia(filas, "dengue", {f: n for f, n in zip(ext_a_hoy._domingos(date(2026, 12, 29)), CONFIRMADOS)})
    assert semana["serie"] == {"desde": "2026-10-25", "dias": 7, "valores": [None, *CONFIRMADOS], "incompletos": 2}, "octubre no los tiene"


@pytest.mark.parametrize("firmes, casos, sale", [(100, 100, True), (0, 20, True), (96, 100, False), (4, 100, False), (None, 100, False), (101, 100, False)])
def test_una_semana_con_1_a_4_personas_en_una_de_las_partes_va_vacia(firmes, casos, sale):
    """Con el total al lado, la parte que se calla se sabría restando."""
    assert ext_a_hoy._se_da(firmes, casos) is sale


def test_las_muertes_desde_noviembre_solo_se_dan_en_dengue():
    """Las de leptospirosis son de 1 a 4 casi todas las semanas."""
    def con(enfermedad):
        guardada = _guardada("2026-12-29", CASOS, CONFIRMADOS)
        guardada["tablas"]["muertes"] = {"15": [0] * 43 + [40, 41, 42, 43, 44, 45, 46, 47, 0]}
        return _corre({f"cdc-diaria-{enfermedad}": guardada}, "2026-12-29T20:00:00Z")
    assert con("dengue")["dengue-a-hoy-muertes:PE"]["valor"] == 348
    assert "leptospirosis-a-hoy-muertes:PE" not in con("leptospirosis")


def _hora(corte: str) -> str:
    """Sin hora, el corte es de la sala diaria: las 08:00 de Lima."""
    return corte if "T" in corte else f"{corte}T13:00:00Z"


def _con_avisos(guardados: list[tuple[str, int, str]], valor: int = 216741, corte: str = "2026-12-30") -> tuple[list[dict], list[str]]:
    """La fila del año de hoy y, en ``estado``, lo que las mañanas dejaron: (mañana, valor, corte)."""
    filas = [{"id": "dengue-casos:PE", "nombre": "Casos de dengue de 2026", "valor": valor, "datosHasta": _hora(corte), "anterior": 1, "estado": "vigente"}]
    avisos = ext_a_hoy.corte_anterior({"cortes": {dia: {"dengue-casos:PE": [n, _hora(c)]} for dia, n, c in guardados}}, filas)
    return filas[1:], avisos


def _con_cortes(*datos, **otros) -> list[dict]:
    return _con_avisos(*datos, **otros)[0]


def test_el_corte_anterior_es_el_ultimo_distinto_y_no_el_de_ayer_a_las_07():
    """A las 07:00 del 30 la sala todavía daba el corte del 29; a las 07:00 del 29, el del 28. Por la tarde, «ayer» iba dos cortes atrás."""
    [x] = _con_cortes([("2026-12-29", 206000, "2026-12-28"), ("2026-12-30", 211492, "2026-12-29")])
    assert (x["id"], x["valor"], x["datosHasta"], x["anterior"]) == ("dengue-casos-antes:PE", 211492, "2026-12-29T13:00:00Z", None)
    assert "del 29/12" in x["nombre"]


def test_un_domingo_sin_corte_nuevo_se_compara_con_el_ultimo_distinto():
    [x] = _con_cortes([("2026-12-26", 190000, "2026-12-25"), ("2026-12-27", 195000, "2026-12-26"), ("2026-12-28", 195000, "2026-12-26")], valor=195000, corte="2026-12-26")
    assert (x["valor"], x["datosHasta"][:10]) == (190000, "2026-12-25")


@pytest.mark.parametrize("guardados, valor, por_que", [
    ([], 216741, "todavía no hay mañanas guardadas"),
    ([("2026-12-30", 216741, "2026-12-30")], 216741, "solo está el mismo corte"),
    ([("2026-12-30", 216740, "2026-12-29")], 216741, "1 persona se podría reconocer"),
    ([("2026-12-30", 216737, "2026-12-29")], 216741, "4 también"),
    ([("2026-12-30", 216745, "2026-12-29")], 216741, "y 4 menos"),
])
def test_sin_un_corte_que_se_pueda_comparar_no_hay_fila(guardados, valor, por_que):
    assert _con_cortes(guardados, valor) == [], por_que


def test_un_total_que_no_se_movio_que_subio_5_o_que_bajo_poco_si_sale():
    for antes in (216741, 216736, 217000):
        [x], avisos = _con_avisos([("2026-12-30", antes, "2026-12-29")])
        assert (x["valor"], avisos) == (antes, [])


CAIDO = [("2026-12-29", 211492, "2026-12-28"), ("2026-12-30", 150000, "2026-12-29")]


@pytest.mark.parametrize("cae_a", [207000, 150000, 400])
def test_un_total_que_cae_no_da_un_aumento_y_se_avisa(cae_a):
    """A la tabla le puede faltar un departamento grande. Ni «▼ 29 %» ni «la fuente corrigió su total»: nadie sabe cuál de las dos cosas pasó."""
    filas, [aviso] = _con_avisos([("2026-12-29", 211492, "2026-12-28")], cae_a, "2026-12-29")
    assert filas == []
    assert "dengue bajó de 211492 a " + str(cae_a) in aviso and "2026-12-28" in aviso and "2026-12-29" in aviso


def test_la_vuelta_a_lo_normal_no_se_lee_como_un_salto_y_al_dia_siguiente_todo_sigue():
    assert _con_avisos(CAIDO) == ([], []), "de 150 000 a 216 741 serían «▲ 44 %» en un día"
    [x] = _con_cortes([*CAIDO, ("2026-12-31", 216741, "2026-12-30")], 219000, "2026-12-31")
    assert (x["valor"], x["datosHasta"][:10]) == (216741, "2026-12-30")


def test_en_enero_la_sala_vuelve_a_empezar_sin_aviso_y_al_segundo_corte_ya_compara():
    diciembre = ("2027-01-04", 217000, "2026-12-31")
    assert _con_avisos([diciembre], 100000, "2027-01-04") == ([], [])
    assert len(_con_avisos([diciembre], 120000, "2027-01-04")[1]) == 1, "con más de la mitad no es un año nuevo"
    assert _con_avisos([diciembre], 1500, "2027-01-04") == ([], [])
    [x], avisos = _con_avisos([diciembre, ("2027-01-05", 1500, "2027-01-04")], 2100, "2027-01-05")
    assert (x["valor"], avisos) == (1500, [])


def test_los_dos_cortes_son_de_la_misma_sala():
    """La semanal corta al terminar el sábado y no cuenta igual que la diaria: 3 % de diferencia entre salas no son casos nuevos."""
    semanal = "2026-12-20T04:59:59Z"
    assert _con_cortes([("2026-12-29", 205000, semanal)]) == []
    [x] = _con_cortes([("2026-12-28", 211492, "2026-12-18"), ("2026-12-29", 205000, semanal)])
    assert x["valor"] == 211492
    [x] = _con_cortes([("2026-12-20", 190000, "2026-12-13T04:59:59Z"), ("2026-12-21", 199000, "2026-12-18")], 205000, semanal)
    assert (x["valor"], "del 12/12" in x["nombre"]) == (190000, True), "el sábado terminó en Lima, aunque en UTC ya era domingo"


def _corre_diaria(cruda: bytes, estado: dict):
    return ext_diaria.lee(Contexto(desde_iso(AHORA), lambda *_: cruda, estado), "dengue")


@pytest.mark.parametrize("quien", ["PIURA", "LORETO"])
def test_una_tabla_sin_un_departamento_que_tenia_casos_no_se_usa(quien):
    """La tabla omite al que no tiene casos: uno que falta por error quedaría en cero, y el país con menos, sin que nada lo diga."""
    def sin_el(d):
        datos = d["tablas"]["casos"]["datos"]
        n = datos["Departamento"].index(quien)
        for columna in datos.values():
            del columna[n]
    estado: dict = {}
    entera, _ = _corre_diaria(RESPUESTAS["cdc-diaria-dengue"], estado)
    del estado["cdc-diaria-dengue"]["leido"]  # ya toca releer
    [(_, mala)] = alterada("cdc-diaria-dengue", sin_el).items()
    leida, avisos = _corre_diaria(json.dumps(mala).encode(), estado)
    assert (leida.tablas, estado["cdc-diaria-dengue"]["tablas"]) == (entera.tablas, entera.tablas)
    [dice] = [dice for codigo, dice in avisos if codigo == "tablero-fuente-caida"]
    assert quien.capitalize() in dice and "ya no trae a" in dice


def test_al_que_tenia_pocos_casos_o_en_un_anio_nuevo_si_se_le_cree():
    lista = {"17": [19], "20": [500]}
    diaria = lambda anio, **casos: ext_diaria.Diaria(date(anio, 1, 5), anio, {"casos": casos}, 0)  # noqa: E731
    guardada = {"corte": "2026-12-30", "anio": 2026, "tablas": {"casos": lista}}
    ext_diaria._comprueba_que_esten(diaria(2026, **{"17": [0], "20": [500]}), guardada)
    ext_diaria._comprueba_que_esten(diaria(2027, **{"17": [0], "20": [0]}), guardada)
    ext_diaria._comprueba_que_esten(diaria(2026, **{"17": [0], "20": [0]}), None)
    with pytest.raises(FuenteCaida, match="Piura"):
        ext_diaria._comprueba_que_esten(diaria(2026, **{"17": [0], "20": [0]}), guardada)


def test_el_documento_de_la_corrida_trae_el_corte_anterior():
    """La corrida entera, con la sala guardada en las pruebas: si nadie llama a ``corte_anterior``, la tarjeta se queda sin aumento y sin aviso."""
    def pedir(clave, _url):
        return RESPUESTAS["cdc-diaria-dengue"] if clave == "cdc-diaria-dengue" else (_ for _ in ()).throw(FuenteCaida("no respondió"))
    lectores = [x for x in externo.LECTORES if x[0].id == "cdc-dengue"]
    def corre(estado):
        return {i["id"]: i for i in externo.documento(Contexto(desde_iso(AHORA), pedir, estado), desde_iso(AHORA), lectores)[0]["indicadores"]}
    hoy = corre({})["dengue-casos:PE"]
    antes = (desde_iso(hoy["datosHasta"]) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    fila = corre({"cortes": {antes[:10]: {"dengue-casos:PE": [hoy["valor"] - 5000, antes]}}})["dengue-casos-antes:PE"]
    assert (fila["valor"], fila["datosHasta"]) == (hoy["valor"] - 5000, antes)


def test_la_corrida_avisa_que_el_total_cayo():
    def pedir(clave, _url):
        return RESPUESTAS["cdc-diaria-dengue"] if clave == "cdc-diaria-dengue" else (_ for _ in ()).throw(FuenteCaida("no respondió"))
    antes = "2026-12-20T13:00:00Z"
    estado = {"cortes": {"2026-12-20": {"dengue-casos:PE": [9_000_000, antes]}}}
    doc, eventos, *_ = externo.documento(Contexto(desde_iso(AHORA), pedir, estado), desde_iso(AHORA), [x for x in externo.LECTORES if x[0].id == "cdc-dengue"])
    assert "dengue-casos-antes:PE" not in {i["id"] for i in doc["indicadores"]}
    assert [e for e in eventos if "tablero-total-cayo" in str(e)]
