"""El mercado mayorista según su operador: qué sale, qué se quita y cuándo se pudo saber. Con respuestas reales de su consulta; las cifras esperadas, leídas a mano."""
from __future__ import annotations

import copy
import gzip
import json
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

from enso.cadenas import datos_emmsa as e
from enso.cadenas.datos_base import lee
from enso.cadenas.refresco import FuenteCambio
from enso.tablero.ext_base import FuenteCaida
from tools import cadenas_emmsa as t

FIX = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "cadenas" / "emmsa.json.gz").read_bytes()))
CRUDOS = {date.fromisoformat(d): x for d, x in FIX["crudos"].items()}
BLANCA, ROJA, UN_DIA = ("38", "02"), ("14", "02"), timedelta(days=1)
VISPERA, NAVIDAD = date(2017, 12, 24), date(2017, 12, 25)


def del_anio(anio, cuales=None):
    """Los precios de un año entero; en la fixture van en columnas, una por variedad."""
    columnas = {tuple(k.split("-")): v for k, v in FIX["anios"][str(anio)].items() if cuales is None or k in cuales}
    largo = len(next(iter(columnas.values())))
    return {date(anio, 1, 1) + UN_DIA * n: e.Dia({k: v[n] for k, v in columnas.items() if v[n] is not None}, {}) for n in range(largo)}


def por_serie(filas):
    salen = {}
    for f in filas:
        salen.setdefault(f.serie, {})[f.fecha] = f
    return salen


# --- Leer un día --------------------------------------------------------------------------------------------------------------

def test_un_dia_trae_el_precio_promedio_y_las_toneladas_de_lo_que_se_sigue():
    dia = e.dia(CRUDOS[date(2014, 2, 1)])
    assert (dia.precio[BLANCA], dia.toneladas[BLANCA], dia.precio[ROJA]) == (0.58, 395, 0.5)
    assert ("01", "01") not in dia.precio, "la acelga no está en la tabla"


def test_un_codigo_que_cambia_de_nombre_detiene_la_lectura():
    crudo = copy.deepcopy(CRUDOS[date(2014, 2, 1)])
    next(f for f in crudo["volumen"]["data"] if (f["codpro"], f["coddet"]) == BLANCA)["variedad"] = "PAPA NATIVA   "
    with pytest.raises(FuenteCambio, match="38-02 de EMMSA era «PAPA BLANCA/VALLE/OTROS» y ahora es «PAPA NATIVA»"):
        e.dia(crudo)


def test_los_espacios_que_sobran_al_final_de_un_nombre_no_son_otro_nombre():
    crudo = copy.deepcopy(CRUDOS[date(2014, 2, 1)])
    for f in crudo["precio"]["data"]:
        f["variedad"] += "   "
    assert e.dia(crudo).precio[BLANCA] == 0.58


@pytest.mark.parametrize("mala", [{"success": False, "data": []}, {"success": True}, {"success": True, "data": None}])
def test_una_respuesta_sin_lista_es_un_error_y_no_un_dia_sin_mercado(mala):
    with pytest.raises(FuenteCambio, match="no trae «volumen»"):
        e.dia({**CRUDOS[date(2014, 2, 1)], "volumen": mala})


def test_un_precio_en_cero_es_que_nadie_lo_tomo_y_cero_toneladas_si_es_un_dato():
    crudo = copy.deepcopy(CRUDOS[date(2014, 2, 1)])
    for cual, columna in (("precio", "precio_prom"), ("volumen", "volumen")):
        next(f for f in crudo[cual]["data"] if (f["codpro"], f["coddet"]) == BLANCA)[columna] = "0"
    dia = e.dia(crudo)
    assert BLANCA not in dia.precio and dia.toneladas[BLANCA] == 0


# --- Lo que se quita de los precios -------------------------------------------------------------------------------------------

def test_en_2015_y_2016_los_meses_vienen_mezclados_y_en_2014_no():
    dias = {**del_anio(2014), **del_anio(2015), **del_anio(2016)}
    assert dias[date(2015, 4, 23)].precio[BLANCA] == dias[date(2015, 5, 23)].precio[BLANCA] == 1.26
    assert e.mezclados(dias) == {2015, 2016}
    assert [round(100 * e.mezcla(dias, a), 1) for a in (2014, 2015, 2016)] == [0.1, 8.7, 1.3]


def test_los_precios_que_no_se_mueven_no_son_una_mezcla():
    """Todo a un sol todo el año: cada día es igual al mismo día de los otros meses, y también a cualquiera."""
    quieto = {d: e.Dia(dict.fromkeys(x.precio, 1.0), {}) for d, x in del_anio(2014).items()}
    assert e.mezcla(quieto, 2014) == 0 and not e.mezclados(quieto)


def test_dos_meses_seguidos_se_parecen_de_verdad_y_no_cuentan():
    """Febrero es enero otra vez, día por día, y abril es marzo: un mes y el que sigue no se comparan."""
    dias = del_anio(2014)
    dias |= {d.replace(month=d.month + 1): x for d, x in dias.items() if d.month in (1, 3) and d.day <= 28}
    assert e.mezcla(dias, 2014) < e.MEZCLA
    assert e.mezcla({**dias, **{d.replace(month=7): x for d, x in dias.items() if d.month in (1, 5)}}, 2014) > e.MEZCLA, "con dos meses de por medio, sí"


def test_con_pocos_precios_no_se_dice_que_un_anio_venga_mezclado():
    tres_meses = {d: x for d, x in del_anio(2015).items() if d.month <= 3}
    assert e.mezcla(tres_meses, 2015) == 0 and e.mezcla({d: x for d, x in del_anio(2015).items() if d.month <= 6}, 2015) > e.MEZCLA


def test_del_anio_mezclado_no_sale_ningun_precio_y_del_otro_si():
    sale = por_serie(e.series({**del_anio(2014), **del_anio(2015)}.items()))["emmsa-precio.papa.blanca"]
    assert {d.year for d in sale} == {2014} and len(sale) > 350


def test_las_toneladas_del_anio_mezclado_salen():
    dias = del_anio(2015) | {date(2015, 4, 23): e.dia(CRUDOS[date(2015, 4, 23)])}
    sale = por_serie(e.series(dias.items()))
    assert sale["emmsa-ingreso.papa.blanca"][date(2015, 4, 23)].valor == 1288 and "emmsa-precio.papa.blanca" not in sale


def test_un_precio_que_se_triplica_un_dia_y_vuelve_no_sale():
    """La cebolla roja del 2 de febrero de 2014: 0,50, 1,75 y 0,55. Ese mismo 1,75 sale el 2 de enero y el 2 de marzo."""
    sale = por_serie(e.series((d, e.dia(x)) for d, x in CRUDOS.items() if d.year == 2014))
    assert sorted(d.day for d in sale["emmsa-precio.cebolla.roja"]) == [1, 3] and len(sale["emmsa-precio.papa.blanca"]) == 3


def test_el_dia_que_repite_los_precios_de_la_vispera_no_trae_precios_y_si_toneladas():
    dias = {d: e.dia(x) for d, x in CRUDOS.items() if d.year == 2017}
    assert e.copiados(dias) == {NAVIDAD}
    sale = por_serie(e.series(dias.items()))
    assert NAVIDAD not in sale["emmsa-precio.papa.blanca"] and VISPERA in sale["emmsa-precio.papa.blanca"] and sale["emmsa-ingreso.papa.blanca"][NAVIDAD].valor == 60


MARZO = [date(2017, 3, d) for d in (13, 14, 15, 16, 18)]
LIMON = ("30", "02")


def _del_limon(dias):
    return {d.day: f.valor for d, f in por_serie(e.series(dias.items()))["emmsa-precio.limon.bolsa"].items() if d.month == 3}


def test_no_sale_el_precio_que_pisaron_desde_un_mes_posterior():
    """El 15 de marzo de 2017 el limón trae un máximo de 5,11, que es el del 15 de julio, entre días de 1,25 y 1,33. Sin julio a la vista no hay cómo saberlo."""
    dias = {d: e.dia(CRUDOS[d]) for d in MARZO}
    julio = {date(2017, 7, 15): e.dia(CRUDOS[date(2017, 7, 15)])}
    assert dias[MARZO[2]].extremos[LIMON] == (1.22, 5.11) and julio[date(2017, 7, 15)].extremos[LIMON] == (2.67, 5.11)
    assert _del_limon(dias) == {13: 1.47, 14: 1.25, 15: 2.31, 16: 1.33, 18: 17.78}
    assert _del_limon(dias | julio) == {13: 1.47, 14: 1.25, 16: 1.33, 18: 17.78}


@pytest.mark.parametrize("otro, extremos, sale", [
    (date(2017, 7, 15), (1.22, 9.0), False), (date(2017, 7, 15), (9.0, 5.11), False), (date(2017, 7, 15), (5.11, 1.22), True),
    (date(2017, 7, 16), (1.22, 5.11), True), (date(2018, 7, 15), (1.22, 5.11), True), (date(2017, 2, 15), (1.22, 5.11), True),
])
def test_lo_pisan_solo_el_mismo_dia_de_un_mes_que_sigue_en_el_anio_y_en_el_mismo_extremo(otro, extremos, sale):
    dias = {d: e.dia(CRUDOS[d]) for d in MARZO} | {otro: e.Dia({}, {}, {LIMON: extremos})}
    assert (15 in _del_limon(dias)) is sale


@pytest.mark.parametrize("precios, desentonan", [((1, 1, 1, 1.6, 1.6, 1, 1, 1), [4, 5]), ((1, 1, 0.6, 1, 1), [3]), ((1, 1, 1.25, 1, 1), []), ((1.6, 1, 1, 1, 1), [1])])
def test_que_dia_no_se_parece_a_los_de_al_lado(precios, desentonan):
    """Contra la mediana de cinco días; en las puntas, de los que haya."""
    assert [d.day for d in e._aparte({date(2017, 3, n): v for n, v in enumerate(precios, 1)})] == desentonan


def test_un_precio_igual_al_de_otro_mes_que_no_desentona_se_queda():
    """El 14 de marzo también repite el mínimo de otro mes, y no se aparta de sus vecinos: los precios son redondos y se repiten."""
    dias = {d: e.dia(CRUDOS[d]) for d in MARZO}
    assert 14 in _del_limon(dias | {date(2017, 9, 14): e.Dia({}, {}, {LIMON: dias[MARZO[1]].extremos[LIMON]})})


@pytest.mark.parametrize("cuantos, distintos, copia", [(20, 1, True), (19, 0, False), (20, 2, False)])
def test_con_cuantos_precios_iguales_es_una_copia(cuantos, distintos, copia):
    claves = list(e.VARIEDADES)[:cuantos]
    uno = dict.fromkeys(claves, 1.0)
    otro = {**uno, **dict.fromkeys(claves[:distintos], 2.0)}
    assert bool(e.copiados({VISPERA: e.Dia(uno, {}), NAVIDAD: e.Dia(otro, {})})) is copia


# --- Las filas ----------------------------------------------------------------------------------------------------------------

def test_el_precio_se_sabe_ese_dia_y_las_toneladas_al_siguiente():
    sale = por_serie(e.series([(date(2014, 2, 1), e.dia(CRUDOS[date(2014, 2, 1)]))]))
    precio, ingreso = sale["emmsa-precio.papa.blanca"][date(2014, 2, 1)], sale["emmsa-ingreso.papa.blanca"][date(2014, 2, 1)]
    assert (precio.valor, precio.publicado, precio.lugar) == (0.58, date(2014, 2, 1), "lima-mayor") and (ingreso.valor, ingreso.publicado) == (395, date(2014, 2, 2))


def test_un_alimento_suma_tambien_las_variedades_que_entran_poco():
    """El 2 de febrero de 2014 entraron 1 047 t de papa blanca y 1 369 de papa en total: 32 eran de papa negra andina, que no va aparte."""
    sale = por_serie(e.series([(date(2014, 2, 2), e.dia(CRUDOS[date(2014, 2, 2)]))]))
    papa = sale["emmsa-ingreso.papa"][date(2014, 2, 2)]
    assert (papa.valor, papa.publicado) == (1369, date(2014, 2, 3))
    assert sum(x[date(2014, 2, 2)].valor for s, x in sale.items() if s.startswith("emmsa-ingreso.papa.")) == 1337
    assert not [s for s in sale if s.startswith("emmsa-precio.") and s.count(".") != 2], "de las que entran poco no sale el precio"


def test_el_tomate_sale_desde_que_llega_todo_a_este_mercado():
    """En diciembre de 2013 entraban 69 t por día y desde julio de 2014, unas 200: la subida es del mercado y no de la cosecha."""
    junio, julio = date(2014, 6, 30), date(2014, 7, 1)
    sale = por_serie(e.series((d, e.Dia({}, {("48", "06"): 150.0, BLANCA: 900.0})) for d in (junio, julio)))
    assert set(sale["emmsa-ingreso.tomate"]) == set(sale["emmsa-ingreso.tomate.katia"]) == {julio} and set(sale["emmsa-ingreso.papa"]) == {junio, julio}


def test_cada_codigo_esta_en_una_sola_de_las_dos_tablas():
    assert not e.VARIEDADES.keys() & e.MENORES.keys() and set(e.ALIMENTO.values()) == {a for a, _, _ in e.VARIEDADES.values()}


# --- Bajar --------------------------------------------------------------------------------------------------------------------

@pytest.fixture
def red():
    """La consulta de EMMSA: responde siempre el 1 de febrero de 2014, salvo que se le diga otra cosa."""
    pedidos, estado = [], {"codigo": 200, "cuerpo": None}

    def atiende(pide: httpx.Request) -> httpx.Response:
        operacion, cuerpo = pide.url.params["op"], parse_qs(pide.content.decode())
        pedidos.append((operacion, cuerpo))
        suyo = CRUDOS[date(2014, 2, 1)]["volumen" if operacion == "consultar_volumen" else "precio"]
        return httpx.Response(estado["codigo"], json=suyo) if estado["cuerpo"] is None else httpx.Response(estado["codigo"], text=estado["cuerpo"])
    with httpx.Client(transport=httpx.MockTransport(atiende)) as cliente:
        yield cliente, pedidos, estado


def test_cada_dia_se_pide_en_sus_dos_consultas_con_todos_los_productos(red, tmp_path):
    cliente, pedidos, _ = red
    assert t.baja(cliente, tmp_path, date(2026, 12, 31), date(2026, 12, 31), pausa=0) == 1
    todos = {"productos[]": [f"{n:02}" for n in range(1, 100)]}
    assert pedidos == [("consultar_precios", {"anoenc": ["2026"], "mesenc": ["12"], "numero": ["31"], **todos}), ("consultar_volumen", {"ano": ["2026"], "mes": ["12"], "dia": ["31"], **todos})]


def test_pide_lo_que_falta_y_vuelve_a_pedir_los_ultimos_tres(red, tmp_path):
    cliente, pedidos, _ = red
    desde = date(2026, 12, 25)
    assert t.baja(cliente, tmp_path, desde, date(2026, 12, 31), pausa=0) == 7
    pedidos.clear()
    assert t.baja(cliente, tmp_path, desde, date(2027, 1, 1), pausa=0) == 3
    assert {cuerpo["numero"][0] for operacion, cuerpo in pedidos if operacion == "consultar_precios"} == {"30", "31", "01"}


@pytest.mark.parametrize("codigo, cuerpo", [(403, '{"success": true, "data": []}'), (200, "<html>espere</html>")])
def test_si_emmsa_responde_otra_cosa_se_dice_y_no_se_guarda(red, tmp_path, codigo, cuerpo):
    cliente, _, estado = red
    estado.update(codigo=codigo, cuerpo=cuerpo)
    with pytest.raises(FuenteCaida) as que:
        t.baja(cliente, tmp_path, t.DESDE, t.DESDE, pausa=0)
    assert f"HTTP {codigo}" in que.value.tecnico and not list(tmp_path.iterdir())


def test_una_respuesta_que_no_se_entiende_no_queda_guardada(red, tmp_path):
    cliente, _, estado = red
    estado["cuerpo"] = json.dumps({"success": False})
    with pytest.raises(FuenteCambio):
        t.baja(cliente, tmp_path, t.DESDE, t.DESDE, pausa=0)
    assert not list(tmp_path.iterdir())


def _guarda(carpeta, dias):
    carpeta.mkdir(exist_ok=True)
    for d, x in dias.items():
        (carpeta / f"{d}.json.gz").write_bytes(gzip.compress(json.dumps(x).encode()))


def test_si_emmsa_no_responde_se_rehace_con_lo_que_habia_y_termina_con_error(tmp_path, monkeypatch, capsys):
    _guarda(tmp_path / "crudos", CRUDOS)

    def cae(*_, **__):
        raise FuenteCaida("EMMSA no dio su consulta", "HTTP 503")
    monkeypatch.setattr(t, "baja", cae)
    assert t.main(["--crudos", str(tmp_path / "crudos"), "--sale", str(tmp_path)]) == 1
    sale = capsys.readouterr()
    assert "HTTP 503" in sale.err and f"{len(CRUDOS)} días" in sale.out
    assert {f.fecha for f in lee(tmp_path / "emmsa.csv.gz") if f.serie.startswith("emmsa-ingreso.")} == set(CRUDOS)


@pytest.mark.parametrize("pide, primero", [([], date(2005, 10, 1)), (["--desde", "2024-01-01"], date(2024, 1, 1))])
def test_se_puede_pedir_solo_desde_un_dia(tmp_path, monkeypatch, pide, primero):
    _guarda(tmp_path / "crudos", CRUDOS)
    desde = []
    monkeypatch.setattr(t, "baja", lambda _, __, primer_dia, hoy: desde.append(primer_dia) or 0)
    assert t.main(["--crudos", str(tmp_path / "crudos"), "--sale", str(tmp_path), *pide]) == 0 and desde == [primero]


def test_sin_fallas_termina_bien_y_con_un_crudo_cambiado_deja_la_serie_anterior(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(t, "baja", lambda *_, **__: 0)
    _guarda(tmp_path / "crudos", CRUDOS)
    ordenes = ["--crudos", str(tmp_path / "crudos"), "--sale", str(tmp_path)]
    assert t.main(ordenes) == 0
    antes = (tmp_path / "emmsa.csv.gz").read_bytes()
    _guarda(tmp_path / "crudos", {date(2018, 1, 1): {"precio": {"success": False}, "volumen": {}}})
    assert t.main(ordenes) == 1 and "queda la anterior" in capsys.readouterr().err and (tmp_path / "emmsa.csv.gz").read_bytes() == antes


def test_dice_que_anio_viene_mezclado(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(t, "_dias", lambda _: iter(del_anio(2015).items()))
    monkeypatch.setattr(t, "escribe", lambda ruta, filas: len(list(filas)))
    t.rehace(tmp_path, tmp_path)
    assert "Los precios de 2015 vienen mezclados entre meses (8.7 puntos)" in capsys.readouterr().out
