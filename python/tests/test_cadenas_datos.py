"""La forma de los archivos de «cadenas» y las cuentas del SIEA. Cifras inventadas, con cada resultado sacado a mano."""
from __future__ import annotations

import gzip
import math
from datetime import date, datetime, timedelta

import pytest

from enso.cadenas import datos_base as b
from enso.cadenas import datos_canasta as k
from enso.cadenas import datos_siea as s
from enso.tablero.ext_base import FuenteCaida
from tools import cadenas_datos as t

LUNES = date(2026, 11, 2)
DIA = timedelta(days=1)


def _fila(**cambia):
    return b.Fila("precio-mayor.papa", "15", LUNES, 1.5, LUNES)._replace(**cambia)


# --- La forma -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cambia,que", [({"serie": "papa"}, "nombre de la serie"), ({"serie": "precio.Papa Blanca"}, "nombre de la serie"), ({"lugar": "Lima"}, "el lugar"),
                                        ({"valor": math.nan}, "el valor"), ({"publicado": LUNES - 2 * DIA}, "anterior a la fecha")])
def test_una_fila_que_no_cumple_detiene_todo_y_dice_que_le_falta(tmp_path, cambia, que):
    with pytest.raises(ValueError, match=que):
        b.escribe(tmp_path / "x.csv.gz", [_fila(), _fila(fecha=LUNES - DIA, **cambia)])
    assert not (tmp_path / "x.csv.gz").exists()


def test_dos_valores_para_un_mismo_dia_o_ninguno_no_se_escriben(tmp_path):
    with pytest.raises(ValueError, match="dos valores"):
        b.escribe(tmp_path / "x.csv.gz", [_fila(), _fila(valor=9.0)])
    with pytest.raises(ValueError, match="saldría vacío"):
        b.escribe(tmp_path / "x.csv.gz", [])


def test_el_archivo_sale_ordenado_y_es_el_mismo_con_las_mismas_filas(tmp_path):
    uno, otro = _fila(), _fila(fecha=LUNES - DIA, valor=0.0)
    assert b.escribe(tmp_path / "a" / "x.csv.gz", [uno, otro]) == 2
    b.escribe(tmp_path / "y.csv.gz", [otro, uno])
    crudo = (tmp_path / "a" / "x.csv.gz").read_bytes()
    assert crudo == (tmp_path / "y.csv.gz").read_bytes() and crudo[4:8] == bytes(4), "el gzip no lleva la hora: si no, cada corrida sería un archivo distinto"
    assert gzip.decompress((tmp_path / "y.csv.gz").read_bytes()).decode().split("\n")[:2] == ["serie,lugar,fecha,valor,publicado", "precio-mayor.papa,15,2026-11-01,0,2026-11-02"]
    assert list(b.lee(tmp_path / "y.csv.gz")) == [otro, uno]


def test_un_archivo_con_otras_columnas_no_se_lee(tmp_path):
    (tmp_path / "x.csv.gz").write_bytes(gzip.compress(b"serie,fecha,lugar,valor,publicado\n"))
    with pytest.raises(ValueError, match="columnas"):
        list(b.lee(tmp_path / "x.csv.gz"))


def test_los_lugares_se_reconocen_sin_tildes_y_no_se_adivinan():
    assert [b.codigo("ANCASH"), b.codigo("Áncash", "huaylas"), b.codigo("Madre de Dios"), b.codigo("Lima", "Cusco"), b.codigo("Bolivia")] == ["02", "0212", "17", None, None]
    assert len(b.departamentos()) == 25


# --- Lo que entra a Lima ---------------------------------------------------------------------------------------------------

def _carga(dia, mercado, t, prov="Huancayo", dep="Junin", variedad="Papa Blanca"):
    return s.Carga(dia, mercado, "Papa", variedad, dep, prov, t)


def _valores(filas, serie):
    return {(f.lugar, f.fecha): f.valor for f in filas if f.serie == serie}


def test_el_dia_en_que_falta_un_mercado_habitual_no_hay_cifra_y_el_que_informo_sin_papa_es_cero():
    otra = s.Carga(LUNES + 2 * DIA, "B", "Zanahoria", "Zanahoria", "Junin", "Tarma", 5.0)
    cargas = [_carga(LUNES, "A", 60.0), _carga(LUNES, "B", 40.0), _carga(LUNES + DIA, "A", 70.0), otra, otra._replace(mercado="A"), _carga(LUNES + 3 * DIA, "A", 1.0), _carga(LUNES + 3 * DIA, "B", 1.0)]
    hay = _valores(s.ingresos(s.Ingreso(cargas, LUNES + 3 * DIA)), "ingreso.papa")
    assert hay == {("lima-mayor", LUNES): 100.0, ("lima-mayor", LUNES + 2 * DIA): 0.0}, "el martes no informó B; el miércoles, sí y sin papa; el jueves es hoy"


def test_lo_del_31_de_diciembre_se_supo_despues_del_feriado_y_del_fin_de_semana():
    """Jueves 31 de diciembre de 2026: el viernes es feriado. El precio, al día hábil siguiente, es del lunes 4; las toneladas, a dos, del martes 5."""
    jueves = date(2026, 12, 31)
    assert [f.publicado for f in s.ingresos(s.Ingreso([_carga(jueves, "A", 1.0)], jueves + DIA))] == [date(2027, 1, 5)]
    assert s._habil(jueves, 1) == date(2027, 1, 4)


def test_los_origenes_y_sus_restos_suman_lo_que_entro():
    cargas = [_carga(LUNES, "A", 900.0), _carga(LUNES, "A", 95.0, "Tarma"), _carga(LUNES, "A", 3.0, "Yauli"), _carga(LUNES, "A", 2.0, "No Determinado", "Chile")]
    filas = list(s.origenes(s.Ingreso(cargas, LUNES + DIA)))
    assert _valores(filas, "origen.papa") == {("12", LUNES): 998.0, ("1201", LUNES): 900.0, ("1207", LUNES): 95.0}
    assert _valores(filas, "origen.papa.resto") == {("12", LUNES): 3.0, ("PE", LUNES): 2.0}


def test_la_cebolla_de_cabeza_y_la_china_no_son_la_misma():
    assert [s.alimento("Cebolla", "Cebolla Cabeza Roja"), s.alimento("Cebolla", "Cebolla China"), s.alimento("Ají", "Ají Amarillo")] == ["cebolla", "cebolla-otras", "aji"]


# --- Los precios -----------------------------------------------------------------------------------------------------------

def _precios(dia, mercado="M", **cuanto):
    return [s.Precio(dia, mercado, "Papa", v, p) for v, p in cuanto.items()]


def test_un_dia_que_repite_a_la_vispera_es_una_copia_y_uno_con_un_cambio_no():
    ayer, hoy = {"a": 1.0, "b": 2.0, "c": 3.0}, {"a": 1.0, "b": 2.0, "c": 3.1}
    assert s.dias_copiados(_precios(LUNES, **ayer) + _precios(LUNES + DIA, **ayer) + _precios(LUNES + 2 * DIA, **hoy)) == {("M", LUNES + DIA)}
    assert s.dias_copiados(_precios(LUNES, a=1.0, b=2.0) + _precios(LUNES + DIA, a=1.0, b=2.0)) == set(), "con dos precios no se puede decir"


def _base(precio_a, precio_b, dias=10):
    return {date(2020, 1, 1) + n * DIA: {"a": precio_a, "b": precio_b} for n in range(dias)}


def test_la_canasta_no_salta_cuando_un_dia_falta_la_variedad_cara():
    """Con «a» a 1 y «b» a 4 el precio es su media geométrica, 2. Un día solo con «a», que no cambió, sigue en 2; un promedio simple diría 1."""
    dias = _base(1.0, 4.0) | {LUNES: {"a": 1.0}, LUNES + DIA: {"a": 2.0, "b": 8.0}, LUNES + 2 * DIA: {"nueva": 50.0}}
    sale = k.en_soles(dias, k.de_base(dias, {}))
    assert sale[LUNES] == pytest.approx(2.0) and sale[LUNES + DIA] == pytest.approx(4.0)
    assert LUNES + 2 * DIA not in sale, "una variedad sin base no dice cuánto cambió el alimento"


def _encadenada(dias, pesos):
    return k.en_soles(dias, k.encadenada(dias, pesos))


def _mes(anio, mes, **precios):
    return {date(anio, mes, 1) + n * DIA: precios for n in range(28)}


def test_la_serie_encadenada_pesa_cada_variedad_por_lo_que_entro_el_anio_anterior():
    """Solo sube «b», al doble, en enero de 2020. Si «b» fue tres cuartos de lo que entró, el alimento sube 2^0,75; si fue un cuarto, 2^0,25. Ni antes
    ni al empalmar 2021, que se compara con otro año y con otros pesos, se mueve nada."""
    for de_a, de_b, sube in ((1.0, 3.0, 2 ** 0.75), (3.0, 1.0, 2 ** 0.25)):
        sale = _encadenada(_mes(2019, 12, a=1.0, b=4.0) | _mes(2020, 1, a=1.0, b=8.0) | _mes(2021, 1, a=1.0, b=8.0), {2019: {"a": de_a, "b": de_b}, 2020: {"a": 1.0, "b": 1.0}})
        assert sale[date(2020, 1, 1)] / sale[date(2019, 12, 28)] == pytest.approx(sube)
        assert sale[date(2019, 12, 1)] == pytest.approx(sale[date(2019, 12, 28)]) and sale[date(2021, 1, 1)] == pytest.approx(sale[date(2020, 1, 28)])


def test_la_variedad_que_dejo_de_informarse_no_apaga_la_serie():
    """«b» era tres cuartos de lo que entraba y en 2020 ya no se informa: el precio sigue con «a», que subió una quinta parte."""
    sale = _encadenada(_mes(2019, 12, a=1.0, b=4.0) | _mes(2020, 1, a=1.2), {2019: {"a": 1.0, "b": 3.0}})
    assert sale[date(2020, 1, 1)] / sale[date(2019, 12, 28)] == pytest.approx(1.2)


def test_al_empezar_2027_nada_cambia_de_escala_ni_de_peso():
    """El mismo precio el 31 de diciembre y el 2 de enero es el mismo índice, y lo de 2026 no se mueve al llegar enero. En 2026 la emergencia hizo entrar casi
    solo «b»; aun así, cuando «a» se duplica en enero, pesa la mitad que tuvo en 2025."""
    hasta_2026 = _mes(2025, 12, a=1.0, b=4.0) | _mes(2026, 1, a=1.0, b=4.0) | _mes(2026, 12, a=2.0, b=9.0) | {date(2026, 12, 31): {"a": 2.0, "b": 9.0}}
    hasta_2026 |= {date(2019 + n, 6, 1): {"a": 1.0, "b": 4.0} for n in range(6)}
    enero = {date(2027, 1, 2): {"a": 2.0, "b": 9.0}, date(2027, 1, 4): {"a": 4.0, "b": 9.0}}
    pesos = {n: {"a": 1.0, "b": 1.0} for n in range(2019, 2026)} | {2026: {"a": 1.0, "b": 99.0}, 2027: {"b": 1.0}}
    antes, despues = _encadenada(hasta_2026, pesos), _encadenada(hasta_2026 | enero, pesos)
    sin_a = _encadenada(hasta_2026 | _mes(2027, 1, b=9.0), pesos)
    for sale in (despues, sin_a):
        assert antes == pytest.approx({d: p for d, p in sale.items() if d.year < 2027}), "aunque «a» deje de informarse en 2027"
    assert despues[date(2027, 1, 2)] == pytest.approx(despues[date(2026, 12, 31)]) and despues[date(2027, 1, 4)] / despues[date(2027, 1, 2)] == pytest.approx(2 ** 0.5)


def test_los_mercados_habituales_de_un_anio_nuevo_son_los_del_anterior():
    """El 2 de enero de 2027 solo informó «B»: falta «A», por donde entra la mitad. Con los mercados de ese mismo día parecería que no falta nadie."""
    miercoles, sabado = date(2026, 12, 30), date(2027, 1, 2)
    suma = s.Ingreso([_carga(miercoles, "A", 50.0), _carga(miercoles, "B", 50.0), _carga(sabado, "B", 50.0)], date(2027, 1, 3))
    assert suma.dias("papa") == [miercoles] and not suma.abrio_el_principal("papa", sabado)


def test_la_variedad_que_falta_los_primeros_dias_del_anio_no_sale_de_la_canasta():
    """El 2 de enero solo hay precio de «a», que pesa un cuarto: ese día no dice el precio del alimento. El 3 vuelven las dos y todo sigue igual."""
    hasta_el_2, pesos = _mes(2019, 12, a=1.0, b=4.0) | {date(2020, 1, 2): {"a": 1.0}}, {2019: {"a": 1.0, "b": 3.0}}
    sale = _encadenada(hasta_el_2, pesos)
    assert date(2020, 1, 2) not in sale and sale[date(2019, 12, 28)] == pytest.approx(4 ** 0.75)
    assert _encadenada(hasta_el_2 | {date(2020, 1, 3): {"a": 1.0, "b": 4.0}}, pesos)[date(2020, 1, 3)] == pytest.approx(4 ** 0.75)


def _lima(precios, cargas, hasta):
    filas = list(s.series(s.Leido(cargas, precios, []), hasta)[1]["siea-precio-lima"])
    return _valores(filas, "precio-mayor.papa"), {f.publicado - f.fecha for f in filas}


def test_el_precio_de_lima_sale_los_dias_en_que_hubo_mercado():
    """Lunes 1; martes, todo copiado del lunes; miércoles 2, pero no informó el mercado por el que entra la papa; jueves 3; viernes, un precio imposible."""
    lunes = date(2019, 3, 4)

    def dia(n, x, mercado="M"):
        return _precios(lunes + n * DIA, mercado, a=x, b=x, c=x)
    cargas = [_carga(lunes + n * DIA, "P", 10.0 + n, variedad=v) for n in (0, 1, 3, 4) for v in "abc"] + [_carga(lunes + 2 * DIA, "Q", 0.1)]
    precios = dia(0, 1.0) + dia(1, 1.0) + dia(2, 2.0) + dia(3, 3.0) + dia(4, 1e6) + dia(3, 9.0, "otro") + dia(5, 5.0)
    hay, tarda = _lima(precios, cargas, lunes + 5 * DIA)
    assert hay == {("lima-mayor", lunes): pytest.approx(1.0), ("lima-mayor", lunes + 3 * DIA): pytest.approx(3.0)} and tarda == {DIA}


def test_el_dia_de_la_semana_sin_carga_el_precio_sale_solo_si_cambio():
    """Los domingos solo entró zanahoria. Con una sola variedad no se puede decir que el día sea copia; que sea domingo y repita, sí."""
    lunes = date(2019, 3, 4)
    dias = [lunes + n * DIA for n in range(70)]
    domingos, sube = dias[6::7], lunes + 13 * DIA
    cargas = [s.Carga(d, "P", "Zanahoria", "z", "Junin", "Tarma", 1.0) if d in domingos else _carga(d, "P", 10.0, variedad="a") for d in dias]
    hay, _ = _lima([_precios(d, a=2.0 if d >= sube else 1.0)[0] for d in dias], cargas, dias[-1] + DIA)
    assert {d for _, d in hay} & set(domingos) == {sube} and len(hay) == 61


def test_el_precio_de_una_ciudad_es_del_consumidor_o_del_mayorista_y_llega_con_su_atraso():
    def precio(mercado, dia, cuanto=2.0):
        return s.Precio(dia, mercado, "Papa", "Papa Blanca", cuanto)
    crudos = [precio(m, d) for m in ("120000/1", "030201/2") for d in (date(2020, 1, 6), LUNES)] + [precio("120000/1", date(2020, 1, 8), 2000.0)]
    assert {(f.serie, f.lugar, f.fecha.isoformat(), (f.publicado - f.fecha).days) for f in s.series(s.Leido([], [], crudos), LUNES)[1]["siea-precio-ciudad"]} == {
        ("precio-mayor.papa", "12", "2020-01-06", 7), ("precio-consumidor.papa", "0302", "2020-01-06", 3)}, "el lunes es hoy, y a 2 000 soles el kilo no se vende papa"


def test_el_relevo_de_una_variedad_no_es_un_cambio_de_precio():
    """«Tomate» reemplazó a «Tomate Marzano» y cuesta el doble en todas las ciudades: eso es la variedad. Lo que sube después, sí es precio."""
    def ciudad(base, despues):
        antes = {date(2023, 12, 1) + n * DIA: {"Tomate Marzano": base} for n in range(5)}
        return antes | {date(2024, 1, 10) + n * DIA: {"Tomate": p} for n, p in enumerate(despues)}
    ciudades = [ciudad(1.0, [2.0] * 4 + [3.0]), ciudad(2.0, [4.0] * 5), ciudad(3.0, [6.0] * 5)]
    saltos = k.saltos_de_relevo(ciudades)
    assert saltos == {"Tomate": pytest.approx(math.log(2))}
    relevos = k.de_base(ciudades[0], saltos).relevos
    assert [k.releva(ciudades[0][date(2024, 1, d)], relevos) for d in (10, 14)] == [{"Tomate Marzano": pytest.approx(x)} for x in (1.0, 1.5)]


def test_una_variedad_que_llega_mucho_despues_no_releva_a_nadie():
    dias = {date(2023, 1, 1): {"Tomate Marzano": 1.0}, date(2024, 1, 10): {"Tomate": 2.0}}
    assert k.saltos_de_relevo([dias]) == {} and k.de_base(dias, {"Tomate": 0.7}).relevos == {}


def test_el_precio_del_viernes_se_supo_el_lunes_en_lima_y_en_las_ciudades():
    viernes = date(2026, 12, 18)
    lima, ciudad = ([s.Precio(viernes, m, "Papa", v, 2.0) for v in ("Papa Blanca", "Papa Amarilla")] for m in ("2", "150000/1"))
    salen = s.series(s.Leido([], lima, ciudad), viernes + DIA)[1]
    assert [[f.publicado for f in salen[x]] for x in ("siea-precio-lima", "siea-precio-ciudad")] == [[date(2026, 12, 21)] * 2] * 2


def test_cada_region_del_siea_es_su_departamento_o_su_provincia():
    assert [s.lugar_de_region("120000"), s.lugar_de_region("030201")] == ["12", "0302"]


def test_una_carga_sin_toneladas_y_un_precio_sin_mercado_no_entran():
    assert [c.toneladas for c in s.cargas([(LUNES, "A", "Papa", "x", "Junin", "Tarma", t) for t in (None, -1, 0, "2.5")])] == [0.0, 2.5]
    assert [p.mercado for p in s.precios([(LUNES, "120000", 1, "Papa", "x", "K", 2), (LUNES, None, 1, "Papa", "x", "K", 2), (LUNES, "120000", 2, "Papa", "x", "K", None)])] == ["120000/1"]


def test_los_envases_de_una_variedad_se_promedian_y_un_casillero_en_cero_no_baja_el_precio():
    saco, malla, vacio = ((LUNES, "1", "Papa", "x", envase, p) for envase, p in (("S", "2.0"), ("M", "4.0"), ("C", "0")))
    assert list(s.precios([saco, malla, vacio])) == [s.Precio(LUNES, "1", "Papa", "x", 3.0)]


# --- Bajar y rehacer ---------------------------------------------------------------------------------------------------------

AHORA = datetime(2019, 3, 14, 9, 30, tzinfo=t.LIMA)


def _fuente(toneladas=10.0, variedades=("Papa Blanca", "Papa Amarilla"), hasta=AHORA.date()):
    """Una fuente de mentira: dos papas de Huancayo todos los días, a 1 sol en Lima y a 2 en Huancayo."""
    campos = {t.INGRESO_LIMA: lambda v: ["M", "Papa", v, "JUNIN", "HUANCAYO", toneladas], t.PRECIOS_LIMA: lambda v: ["1", "Papa", v, "S", 1.0],
              t.CIUDADES: lambda v: ["120000", 1, "Papa", v, "S", 2.0]}
    pedidos = []

    def pregunta(tabla, desde, fin):
        pedidos.append((tabla, desde, fin))
        return [[desde + n * DIA, *campos[tabla](v)] for n in range((fin - desde).days) if desde + n * DIA <= hasta for v in variedades]
    return pregunta, pedidos


def _dias_pedidos(pedidos, tabla):
    return sorted(d + n * DIA for q, d, h in pedidos for n in range((h - d).days) if q == tabla)


def test_la_primera_vez_pide_cada_dia_una_vez_y_despues_solo_lo_reciente(tmp_path):
    pregunta, pedidos = _fuente(hasta=AHORA.date() + 60 * DIA)
    t.baja(tmp_path, pregunta, AHORA)
    for tabla in t.DIAS:
        assert _dias_pedidos(pedidos, tabla) == [s.DESDE + n * DIA for n in range(73)], "del 1 de enero al 14 de marzo, sin huecos ni repetidos"
    pedidos.clear()
    assert t.baja(tmp_path, pregunta, AHORA + 60 * DIA) > 0
    assert min(_dias_pedidos(pedidos, t.CIUDADES)) == date(2019, 3, 12), "60 días antes del 13 de mayo es el 14 de marzo, que cae en ese tramo"


def test_lo_que_la_fuente_corrige_se_guarda_y_lo_anterior_queda_con_su_hora(tmp_path):
    t.baja(tmp_path, _fuente()[0], AHORA)
    assert t.baja(tmp_path, _fuente(variedades=("Papa Amarilla", "Papa Blanca"))[0], AHORA) == 0, "las mismas filas en otro orden no son un cambio"
    assert t.baja(tmp_path, _fuente(toneladas=12.0)[0], AHORA) == 3
    viejo = tmp_path / "abasto" / "antes" / "2019-02-26@2019-03-14T0930.csv.gz"
    assert next(t._lineas(viejo))[-1] == "10" and next(t._lineas(tmp_path / "abasto" / "2019-02-26.csv.gz"))[-1] == "12"


def test_una_lectura_mas_corta_no_borra_lo_que_ya_habia(tmp_path):
    t.baja(tmp_path, _fuente()[0], AHORA)
    antes = {a: a.read_bytes() for a in tmp_path.rglob("*.csv.gz")}
    for corta, que in ((_fuente(variedades=["Papa Blanca"]), "menos de lo que ya había"), (_fuente(variedades=[]), "no trajo nada de unos días que ya pasaron")):
        with pytest.raises(FuenteCaida, match=que):
            t.baja(tmp_path, corta[0], AHORA)
    assert {a: a.read_bytes() for a in tmp_path.rglob("*.csv.gz")} == antes


@pytest.fixture
def rehace(tmp_path):
    """Baja de una fuente de mentira y rehace las series. Devuelve lo que responde el comando."""
    def corre(fuente):
        t.baja(tmp_path / "crudo", fuente[0], AHORA)
        return t.main(["--crudo", str(tmp_path / "crudo"), "--sale", str(tmp_path / "sale"), "--sin-bajar", "--hasta", "2019-03-14"])
    return corre


def test_salen_las_cinco_series_sin_el_dia_de_hoy(tmp_path, rehace):
    assert rehace(_fuente()) == 0
    hay = {a.name: list(b.lee(a)) for a in (tmp_path / "sale").iterdir() if a.name != t.FIJO.name}
    assert set(hay) == {f"siea-{x}.csv.gz" for x in ("ingreso", "ingreso-variedad", "origen", "precio-ciudad", "precio-lima")}
    assert {max(filas, key=lambda f: f.fecha).fecha for filas in hay.values()} == {date(2019, 3, 13)} and {f.valor for f in hay["siea-ingreso.csv.gz"]} == {20.0}


def test_la_edicion_anterior_de_una_serie_queda_aparte_solo_si_cambio(tmp_path, rehace, capsys):
    rehace(_fuente())
    assert rehace(_fuente()) == 0 and "igual que antes" in capsys.readouterr().out and not (tmp_path / "sale" / "antes").exists()
    assert rehace(_fuente(toneladas=12.0)) == 0 and len(list((tmp_path / "sale" / "antes").glob("siea-ingreso@*"))) == 1


def test_el_tablero_sin_nada_de_esos_dias_no_es_un_cambio_de_forma():
    """La respuesta real a los días que todavía no llegan, del 1 de enero de 2027."""
    vacia = {"results": [{"result": {"data": {"dsr": {"Version": 2, "MinorVersion": 1, "DS": [{"N": "DS0", "PH": [{"DM0": []}], "IC": True, "HAD": True}]}}}}]}
    assert t._vacia(vacia) and not t._vacia({"results": []})


def test_sin_nada_bajado_lo_dice_y_no_escribe(tmp_path, capsys):
    assert t.main(["--crudo", str(tmp_path / "no"), "--sale", str(tmp_path / "sale"), "--sin-bajar"]) == 1
    assert "no hay nada bajado" in capsys.readouterr().err and not (tmp_path / "sale").exists()
