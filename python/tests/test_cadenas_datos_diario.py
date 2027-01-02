"""La lectura de todos los días: las mismas cifras que con toda la historia, y qué pasa cuando la fuente cambia o falla. Cargas y precios inventados;
los errores y los nombres que cambiaron, reales."""
from __future__ import annotations

import gzip
import json
import random
from datetime import date, timedelta
from functools import lru_cache

import httpx
import pytest

from enso.cadenas import datos_diario as d
from enso.cadenas import datos_siea as s
from enso.cadenas.refresco import FuenteCambio
from enso.tablero.ext_base import FuenteCaida
from tools import cadenas_datos as t

DIA = timedelta(days=1)
HOY = date(2027, 1, 20)
DESDE = HOY - 35 * DIA
GRANDE, SANTA_ANITA = "Gran Mercado Mayorista De Lima", "Mcdo Prod. Santa Anita"
#: alimento → variedad → (toneladas, precio)
LIMA = {"Papa": {"Papa Blanca": (100.0, 1.2), "Papa Amarilla": (40.0, 2.5), "Papa Peruanita": (6.0, 3.0)}, "Limon": {"Limon Sutil Bolsa": (50.0, 2.0)},
        "Zanahoria": {"Zanahoria": (80.0, 0.9)}, "Lenteja Grano Seco": {"Lenteja": (3.0, 7.0)}}
ORIGEN = {"Papa": ("JUNIN", "HUANCAYO"), "Limon": ("PIURA", "SULLANA"), "Zanahoria": ("JUNIN", "TARMA"), "Lenteja Grano Seco": ("PUNO", "SAN ROMAN")}


def _dias():
    """De 2019 a 2026, un día sí y dos no; las últimas semanas, todos."""
    dia = s.DESDE
    while dia <= HOY:
        yield dia
        dia += DIA if dia >= date(2026, 10, 1) else 3 * DIA


def _cargas(n, dia, azar):
    """El limón no entra los domingos, Santa Anita falta uno de cada once días, y de Cañete viene tan poco que va a «resto»."""
    for grupo, variedades in LIMA.items():
        if (dia.weekday(), grupo) == (6, "Limon"):
            continue
        for v, (usual, _) in variedades.items() if grupo != "Lenteja Grano Seco" or dia.toordinal() % 3 == 0 else ():
            hoy = usual * azar.uniform(0.6, 1.4)
            yield s.Carga(dia, GRANDE, grupo, v, *ORIGEN[grupo], 0.7 * hoy)
            yield s.Carga(dia, GRANDE, grupo, v, "LIMA", "CAÑETE", 0.002 * hoy)
            yield from [s.Carga(dia, SANTA_ANITA, grupo, v, *ORIGEN[grupo], 0.3 * hoy)] if n % 11 else []


def _de_lima(dia, azar, ayer):
    """El domingo el limón repite el precio del sábado, y el 7 de enero de 2027 lo repite todo."""
    repite = set(LIMA) if dia == date(2027, 1, 7) else {"Limon"} if dia.weekday() == 6 and ayer else set()
    yield from (p._replace(dia=dia) for p in ayer if p.grupo in repite)
    for grupo in LIMA.keys() - repite:
        yield from (s.Precio(dia, "2", grupo, v, round(usual * _sube(dia) * azar.uniform(0.8, 1.2), 2)) for v, (_, usual) in LIMA[grupo].items())


def _de_huancayo(dia, azar):
    """Lunes, miércoles y viernes. En enero de 2024 el tomate cambió de nombre y costaba el doble."""
    tomate, usual = ("Tomate Marzano", 1) if dia < date(2024, 1, 10) else ("Tomate", 2)
    if dia.weekday() in (0, 2, 4) or dia < date(2026, 10, 1):
        yield s.Precio(dia, "120000/1", "Tomate", tomate, round(usual * _sube(dia) * azar.uniform(0.9, 1.1), 2))
        yield s.Precio(dia, "120000/2", "Papa", "Papa Blanca", round(2 * _sube(dia), 2))


def _sube(dia):
    return 1 + 0.1 * (dia.year - 2019)


@lru_cache(maxsize=None)
def _historia() -> s.Leido:
    """Ocho años con las mañas de la fuente."""
    azar, sale, ayer = random.Random(7), s.Leido([], [], []), []
    for n, dia in enumerate(_dias()):
        ayer = list(_de_lima(dia, azar, ayer))
        sale.lima.extend(ayer)
        sale.abasto.extend(_cargas(n, dia, azar))
        sale.ciudades.extend(_de_huancayo(dia, azar))
    return sale


@lru_cache(maxsize=None)
def _completa():
    fijo, series = s.series(_historia(), HOY)
    return json.dumps(d.a_json(fijo, d.nombres(_historia()), HOY)), {n: list(filas) for n, filas in series.items()}


def _semanas(**cambia) -> s.Leido:
    """Lo mismo que daría la fuente si solo se piden las últimas semanas."""
    recientes = s.Leido(*([x for x in filas if x.dia >= DESDE - d.MARGEN] for filas in _historia()))
    return recientes._replace(**{cual: [y for x in getattr(recientes, cual) for y in cambio(x)] for cual, cambio in cambia.items()})


def _revisa(leido, hoy=HOY):
    return d.revisa(leido, json.loads(_completa()[0]), DESDE - d.MARGEN, hoy)


def _series(leido):
    return {n: [f for f in filas if f.fecha >= DESDE] for n, filas in s.series(leido, HOY, _revisa(leido)[0])[1].items()}


# --- Las mismas cifras -------------------------------------------------------------------------------------------------------

def test_cinco_semanas_dan_lo_mismo_que_ocho_anios():
    """Fila por fila, con el fin de año en medio."""
    recientes, completa = _series(_semanas()), _completa()[1]
    for nombre, filas in recientes.items():
        assert sorted(filas) == sorted(f for f in completa[nombre] if f.fecha >= DESDE), nombre
    series = {f.serie for filas in recientes.values() for f in filas}
    assert {"ingreso.papa", "ingreso.papa.papa-peruanita", "origen.papa.resto", "precio-mayor.papa", "precio-mayor.papa.papa-amarilla", "precio-mayor.tomate"} <= series


def test_lo_fijo_cabe_en_un_archivo_y_vuelve_igual():
    fijo = d.de_json(json.loads(_completa()[0]))
    entero = s.series(_historia(), HOY)[0]
    assert fijo.mercado == entero.mercado and fijo.varias_ciudades == entero.varias_ciudades and fijo.habitos["papa"].origenes == entero.habitos["papa"].origenes
    assert fijo.lima["papa"].tramos[2026] == entero.lima["papa"].tramos[2026] and fijo.ciudades["120000/1", "tomate"].relevos == entero.ciudades["120000/1", "tomate"].relevos


def test_lo_fijo_que_se_publica_conoce_los_alimentos_de_la_pantalla():
    """El archivo real, hecho con la historia hasta el 30 de diciembre de 2026: la papa pesa por más de una variedad y el miércoles no hay limón."""
    fijo = d.de_json(json.loads(gzip.decompress(t.FIJO.read_bytes())))
    assert {"papa", "limon", "cebolla", "tomate", "zanahoria"} <= fijo.lima.keys() & fijo.habitos.keys() and len(fijo.lima["papa"].tramos[2026].pesos) > 3
    assert 2 in fijo.habitos["limon"].flojos and GRANDE in fijo.habitos["papa"].mercados[2026]


# --- Ceros que no lo son -----------------------------------------------------------------------------------------------------

JUEVES = date(2027, 1, 14)


def _ingreso(leido, dia, que="papa"):
    return [f.valor for f in _series(leido)["siea-ingreso"] if f.fecha == dia and f.serie == f"ingreso.{que}"]


@pytest.mark.parametrize("cambio", [
    lambda c: [] if (c.dia, c.mercado) == (JUEVES, GRANDE) else [c],
    lambda c: [c._replace(toneladas=0.0)] if (c.dia, c.mercado) == (JUEVES, GRANDE) else [c],
], ids=["no vino", "vino en cero"])
def test_un_mercado_que_no_informo_no_es_un_cero(cambio):
    assert _ingreso(_semanas(), JUEVES) != [] and _ingreso(_semanas(abasto=cambio), JUEVES) == []


def test_el_mercado_que_repite_las_cargas_de_la_vispera_no_informo():
    def repite(c):
        return [] if c.dia == JUEVES else [c, c._replace(dia=JUEVES)] if c.dia == JUEVES - DIA else [c]
    assert _ingreso(_semanas(abasto=repite), JUEVES) == [] and _ingreso(_semanas(abasto=repite), JUEVES - DIA) == _ingreso(_semanas(), JUEVES - DIA)


def test_el_alimento_que_no_llego_un_dia_con_todos_los_mercados_si_es_un_cero():
    assert _ingreso(_semanas(abasto=lambda c: [] if (c.dia, c.grupo) == (JUEVES, "Zanahoria") else [c]), JUEVES, "zanahoria") == [0.0]


# --- La fuente cambia --------------------------------------------------------------------------------------------------------

def _renombra(viejo, nuevo, desde, campo="variedad"):
    return lambda x: [x._replace(**{campo: nuevo})] if getattr(x, campo) == viejo and x.dia >= desde else [x]


def test_una_variedad_de_lima_que_cambia_de_nombre_detiene_todo_y_dice_las_dos():
    cambio = _renombra("Papa Blanca", "Papa Blanca Comercial", HOY - 4 * DIA)
    for cual in ("abasto", "lima"):
        with pytest.raises(FuenteCambio, match="«Papa Blanca Comercial» y dejó de venir «Papa Blanca»"):
            _revisa(_semanas(**{cual: cambio}))


def test_en_una_ciudad_solo_se_queda_fuera_ese_alimento():
    """Como en enero de 2024, cuando «Tomate Marzano» pasó a «Tomate» ciudad por ciudad."""
    fijo, avisos = _revisa(leido := _semanas(ciudades=_renombra("Tomate", "Tomate Katya", HOY - 9 * DIA)))
    assert ("120000/1", "tomate") not in fijo.ciudades and ("120000/2", "papa") in fijo.ciudades
    assert avisos == ["precios de ciudades 120000/1 tomate: apareció «Tomate Katya» y dejó de venir «Tomate»"]
    assert {f.serie for f in _series(leido)["siea-precio-ciudad"]} == {"precio-consumidor.papa"}


@pytest.mark.parametrize("campo,viejo,nuevo", [("mercado", SANTA_ANITA, "Mercado de Santa Anita"), ("provincia", "TARMA", "TARMA Y YAULI")])
def test_un_mercado_o_una_provincia_con_otro_nombre_tambien_detiene(campo, viejo, nuevo):
    with pytest.raises(FuenteCambio, match=f"«{nuevo}» y dejó de venir «{viejo}»"):
        _revisa(_semanas(abasto=_renombra(viejo, nuevo, HOY - 5 * DIA, campo)))


def test_en_los_puestos_de_lima_si_detiene():
    """De ahí sale el pronóstico del precio en el puesto."""
    def en_lima(p):
        return _renombra("Tomate", "Tomate Katya", HOY - 9 * DIA)(p._replace(mercado="150000/1"))[0]
    with pytest.raises(FuenteCambio, match="ciudades 150000/1 tomate: apareció «Tomate Katya» y dejó de venir «Tomate»"):
        _revisa(_semanas(ciudades=lambda p: [p, en_lima(p)] if p.grupo == "Tomate" else [p]))


def test_una_variedad_nueva_se_avisa_y_no_entra_en_las_cuentas():
    """Aparece «Papa Huayro» y las demás siguen; o «Papa Blanca» lleva solo dos días callada: todavía no se sabe si es otro nombre."""
    nueva = _semanas(lima=lambda p: [p, p._replace(variedad="Papa Huayro", precio=9.0)] if p.variedad == "Papa Blanca" and p.dia > HOY - 9 * DIA else [p])
    assert _revisa(nueva)[1] == ["precios de Lima papa: apareció «Papa Huayro», que la historia no tiene"]
    assert sorted(_series(nueva)["siea-precio-lima"]) == sorted(_series(_semanas())["siea-precio-lima"])
    assert len(_revisa(_semanas(lima=_renombra("Papa Blanca", "Papa Blanca Comercial", HOY - DIA)))[1]) == 1


def test_la_que_venia_de_vez_en_cuando_no_es_la_que_cambio_de_nombre():
    """La papa peruanita vino un día de cada tres y se calla al aparecer la huayro: solo se avisa."""
    def huayro(p):
        if p.variedad == "Papa Blanca" and p.dia > HOY - 9 * DIA:
            return [p, p._replace(variedad="Papa Huayro")]
        return [p] if p.variedad != "Papa Peruanita" or (p.dia <= HOY - 9 * DIA and p.dia.toordinal() % 3 == 0) else []
    assert _revisa(_semanas(lima=huayro))[1] == ["precios de Lima papa: apareció «Papa Huayro», que la historia no tiene"]


def _sin_papa(desde, otro_nombre="Papas"):
    return lambda x: [x._replace(grupo=otro_nombre)] if x.grupo == "Papa" and x.dia >= desde else [x]


def test_la_papa_con_otro_nombre_no_sale_en_cero():
    """Si «Papa» pasa a «Papas», no queda ninguna variedad suya que comparar. Dos días: se espera. Tres: se detiene."""
    dos = _semanas(abasto=_sin_papa(HOY - 2 * DIA))
    assert _revisa(dos)[1] == ["no trae papa en lo que entra a Lima en los últimos 2 días: será un cero cuando vuelva"]
    assert [_ingreso(dos, HOY - n * DIA) for n in (1, 2)] == [[], []] and _ingreso(dos, HOY - 3 * DIA) == _ingreso(_semanas(), HOY - 3 * DIA)
    assert not [f for f in _series(dos)["siea-origen"] if f.serie.startswith("origen.papa") and f.fecha >= HOY - 2 * DIA]
    with pytest.raises(FuenteCambio, match="no trae papa en lo que entra a Lima en los últimos 3 días"):
        _revisa(_semanas(abasto=_sin_papa(HOY - 3 * DIA)))


def test_los_precios_de_la_papa_con_otro_nombre_tambien_detienen():
    assert _revisa(_semanas(lima=_sin_papa(HOY - 4 * DIA)))[1] == []
    with pytest.raises(FuenteCambio, match="no trae precios de papa en Lima en los últimos 5 días"):
        _revisa(_semanas(lima=_sin_papa(HOY - 5 * DIA)))


def test_lo_que_no_entra_a_diario_puede_faltar():
    """La lenteja entra un día sí y dos no: que falte una semana es lo suyo, y es un cero."""
    sin = _semanas(abasto=lambda c: [] if c.grupo.startswith("Lenteja") and c.dia >= HOY - 7 * DIA else [c])
    assert _revisa(sin)[1] == [] and _ingreso(sin, HOY - DIA, "lenteja") == [0.0]
    assert _revisa(_semanas(lima=lambda p: [] if p.grupo.startswith("Lenteja") and p.dia >= HOY - 7 * DIA else [p]))[1] == []


# --- La fuente falla ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cual,que", [("abasto", "lo que entra a Lima"), ("lima", "los precios de Lima"), ("ciudades", "los precios de las ciudades")])
def test_un_cuadro_callado_mas_de_una_semana_detiene(cual, que):
    with pytest.raises(FuenteCaida, match=f"no trae {que} entre el 2027-01-0"):
        _revisa(_semanas(**{cual: lambda x: [] if x.dia > HOY - 12 * DIA else [x]}))
    assert _revisa(_semanas(**{cual: lambda x: [] if x.dia > HOY - 6 * DIA else [x]}))[1] == [], "después de un feriado largo, es atraso"


def test_lo_de_manana_no_entra_y_se_avisa():
    manana = _semanas(lima=lambda p: [p, p._replace(dia=HOY + DIA)] if p.dia == HOY else [p])
    assert _revisa(manana)[1] == ["trajo filas del 2027-01-21, que todavía no llega: no entran"]
    assert max(f.fecha for f in _series(manana)["siea-precio-lima"]) < HOY


def _cliente(modelo=t.MODELO, datos=None, estado=200):
    def responde(pedido):
        if pedido.url.path.endswith("modelsAndExploration"):
            return httpx.Response(200, json={"models": [{"id": modelo, "LastRefreshTime": "2026-12-31T14:33:36.917"}]})
        return httpx.Response(estado, json=datos)
    return httpx.Client(transport=httpx.MockTransport(responde))


#: Lo que respondió el tablero el 1 de enero de 2027 al pedirle un campo que no existe.
SIN_CAMPO = {"results": [{"result": {"data": {"dsr": {"DataShapes": [{"odata.error": {
    "code": "CouldNotResolveSemanticQueryDefinition", "message": {"lang": "en-US", "value": "Could not resolve QueryDefinition"},
    "azure:values": [{"timestamp": "2027-01-01T05:04:21Z"}, {"additionalMessages": [
        {"Code": "CouldNotResolveModelReferencesInSemanticQuery", "AffectedItems": ["PRECIOS[TXT_GENERO_NUEVO]"]}]}]}}]}}}}]}


@pytest.mark.parametrize("cliente,falla,que", [
    (_cliente(modelo=9), FuenteCambio, "era el 2229477 y ahora es el 9"), (_cliente(modelo=None), FuenteCaida, "ya no está o cambió de dirección"),
    (_cliente(datos=SIN_CAMPO), FuenteCambio, r"ya no tiene PRECIOS\[TXT_GENERO_NUEVO\]"), (_cliente(datos={}, estado=500), FuenteCaida, "no dio «ABASTECIMIENTO» desde el 2026-12-11"),
    (_cliente(datos={"results": []}), FuenteCaida, "cambió de forma")], ids=["modelo", "sin modelo", "campo", "caído", "forma"])
def test_cada_falla_de_la_fuente_se_detiene_y_dice_que_fue(cliente, falla, que, monkeypatch):
    monkeypatch.setattr(t.time, "sleep", lambda _: None)
    with pytest.raises(falla, match=que):
        t.lee_siea(cliente, DESDE, HOY)


def test_la_lectura_pide_solo_esas_semanas_o_los_ocho_anios(monkeypatch, tmp_path):
    """Las dos dan lo mismo en las filas que comparten. Lo fijo sale de una corrida completa."""
    fijo, pedidos, avisos = tmp_path / "fijo.json.gz", [], []
    fijo.write_bytes(gzip.compress(_completa()[0].encode()))
    monkeypatch.setattr(t, "FIJO", fijo)
    campos = {t.INGRESO_LIMA: "abasto", t.PRECIOS_LIMA: "lima", t.CIUDADES: "ciudades"}

    def pide(_, tabla, desde, hasta):
        pedidos.append((desde, hasta))
        filas = [x for x in getattr(_historia(), campos[tabla]) if desde <= x.dia < hasta]
        return [list(x) if tabla == t.INGRESO_LIMA else [x.dia, *x.mercado.split("/"), x.grupo, x.variedad, "S", x.precio] for x in filas]
    monkeypatch.setattr(t, "pide", pide)
    corta = {n: sorted(f) for n, f in t.lee_siea(_cliente(), DESDE, HOY, avisos.append).items()}
    assert (min(pedidos)[0], max(pedidos)[1]) == (DESDE - d.MARGEN, HOY + 2 * DIA) and avisos == [], "hasta mañana, por si la fuente se adelanta"
    larga = {n: sorted(x for x in f if x.fecha >= DESDE) for n, f in t.lee_siea(_cliente(), date(2018, 12, 31), HOY).items()}
    assert min(pedidos)[0] == s.DESDE and corta == larga and all(corta.values())
