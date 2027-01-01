"""El cuadro del último mes de «Alimentos» (``precios.json``), con las mismas filas del SIEA que los otros periodos. Cálculo puro.

Compara el promedio del mes en curso con el del mes anterior completo, y con los mismos días de hace un año. Quien baja y guarda es
``tools/alimentos_refresca.py``. Reglas y alternativas: ``docs/tablero/alimentos-mes.md``.

* **Qué mes.** El nuevo entra cuando pasaron ``DIAS_CORRIDOS`` días y tres de cada cuatro ciudades tienen ``DIAS_MINIMOS`` días de precio. Antes
  se sigue con el mes cerrado: el promedio de dos días de enero no es enero.
* **Se comparan las mismas variedades**, como en ``alimentos_periodos``.
* **Lo que no sale del SIEA** (producción y consumo) viene de lo publicado, con su propia fecha.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import fmean, median
from typing import Iterable, NamedTuple, Optional

from ..boletin import DEP_NAMES
from . import alimentos_periodos as per
from .alimentos_diario import MAYORISTA, MINORISTA
from .alimentos_periodos import Cambio, Precios, Tramo

ESQUEMA = "tablero-alimentos/3"
#: Solo tienen precio en Lima y Callao, y la página lo dice al lado.
PESCADOS = {"Pescado bonito", "Pescado jurel"}
UN_DIA = timedelta(days=1)
DIAS_CORRIDOS, DIAS_MINIMOS, PARTE = 10, 3, 0.75
#: Un alza se nombra con al menos estos días de precio en cada mes.
DIAS_ALZA = 5
ALZA, ALZA_MAYOR, ALZA_CARNE = 30, 20, 20
#: Básico en riesgo: sube desde 10 % y llega a Lima 5 % menos o peor. Lima: el que más cae en un año, desde 15 % y 10 000 toneladas.
SUBE, LLEGA, CAE_LIMA, TONELADAS = 10, -5, -15, 10_000
#: El costo de lo básico se da con el precio de cuatro de cada cinco básicos.
ALCANZA = 0.8
#: Kilos de lo que se vende: la lata de 395 g y la botella de 900 ml. Los mismos de ``alimentos-costo.js``.
ENVASE = {"Leche": 0.395, "Aceite": 0.83}
#: Los departamentos del cuadro de ingreso a Lima, como los escribe el SIEA. Fuera quedan «AMERICA» y «PROCEDENCIA DESCONOCIDA».
DEL_SIEA = {n.upper().translate(str.maketrans("ÁÉÍÓÚ", "AEIOU")): c for c, n in DEP_NAMES.items()}
#: Parte de lo que llega a Lima, en %, desde la que se nombra un origen, y cuántos.
ORIGEN, ORIGENES = 5, 3


# --- Qué se compara -----------------------------------------------------------------------------------------------------------

def fin_de(mes: date) -> date:
    return (mes + timedelta(days=31)).replace(day=1) - UN_DIA


def antes_de(mes: date) -> date:
    return (mes - UN_DIA).replace(day=1)


def _hace_un_ano(dia: date) -> date:
    return dia.replace(year=dia.year - 1, day=min(dia.day, fin_de(date(dia.year - 1, dia.month, 1)).day))


class Meses(NamedTuple):
    """Los tres tramos. En los precios el mes anterior va completo; en lo que llega a Lima se cuentan los mismos días."""

    ahora: Tramo
    antes: Tramo
    ano: Tramo


def meses(mes: date, hasta: date, mismos_dias: bool = False) -> Meses:
    ayer = antes_de(mes)
    cierra = min(ayer + (hasta - mes), fin_de(ayer)) if mismos_dias else fin_de(ayer)
    return Meses(Tramo(mes, hasta), Tramo(ayer, cierra), Tramo(_hace_un_ano(mes), _hace_un_ano(hasta)))


def dias_por_ciudad(p: Precios) -> dict[str, set[date]]:
    """ciudad → los días en que dio algún precio al consumidor."""
    salen: dict[str, set[date]] = defaultdict(set)
    for (_, nivel, lugar), variedades in p.items():
        if nivel == MINORISTA:
            salen[lugar].update(*variedades.values())
    return salen


def _cuantas(dias: dict[str, set[date]], mes: date) -> int:
    cierra = fin_de(mes)
    return sum(sum(mes <= d <= cierra for d in suyos) >= DIAS_MINIMOS for suyos in dias.values())


def que_mes(p: Precios, hoy: date) -> date:
    """El primer día del mes que se compara."""
    mes, dias = hoy.replace(day=1), dias_por_ciudad(p)
    entra = (hoy - mes).days >= DIAS_CORRIDOS and _cuantas(dias, mes) >= PARTE * _cuantas(dias, antes_de(mes))
    return mes if entra else antes_de(mes)


# --- Hasta qué día llegó todo a Lima --------------------------------------------------------------------------------------------

Mercados = dict[date, dict[str, dict[str, float]]]  # día → mercado → grupo → toneladas
#: Habitual: lo que un mercado recibe 3 de cada 4 días. Está completo si falta uno de cada diez, y con la mitad de las toneladas de un día suyo.
HABITUAL, FALTAN, LA_MITAD = 0.75, 0.1, 0.5


def por_mercado(filas: Iterable[list], t: Tramo) -> Mercados:
    salen: Mercados = defaultdict(lambda: defaultdict(dict))
    for dia, mercado, grupo, toneladas in filas:
        if toneladas is not None and t.tiene(dia):
            salen[dia][mercado][grupo] = float(toneladas)
    return salen


def _exige(dias: Mercados, mercado: str) -> tuple[set[str], float]:
    suyos = [m[mercado] for m in dias.values() if mercado in m]
    veces = Counter(g for x in suyos for g in x)
    return {g for g, n in veces.items() if n >= HABITUAL * len(suyos)}, LA_MITAD * median(sum(x.values()) for x in suyos)


def _completo(trae: dict[str, float], habituales: set[str], minimo: float) -> bool:
    return len(habituales - set(trae)) <= FALTAN * len(habituales) and sum(trae.values()) >= minimo


def ultimo_completo(dias: Mercados) -> date:
    """El último día con cada mercado completo. El 30 de diciembre de 2026 Santa Anita mandó una parte: huevos, leche y fideos salían bajos."""
    pide = {k: _exige(dias, k) for k in set().union(*dias.values())}
    return max(dia for dia, m in dias.items() if all(_completo(m.get(k, {}), *x) for k, x in pide.items()))


# --- El corte -------------------------------------------------------------------------------------------------------------------

class Corte(NamedTuple):
    precios: Meses
    lima: Meses


def corte(p: Precios, filas_lima: list[list], hoy: date) -> Corte:
    mes = que_mes(p, hoy)
    hasta = min(per.dia_de_referencia(p), fin_de(mes))
    return Corte(meses(mes, hasta), meses(mes, ultimo_completo(por_mercado(filas_lima, Tramo(mes, min(fin_de(mes), hoy - UN_DIA)))), mismos_dias=True))


# --- Los precios ----------------------------------------------------------------------------------------------------------------

class DelMes(NamedTuple):
    """Un alimento en una ciudad. ``cambio`` y ``ano`` son ``None`` si faltan días."""

    precio: float
    cambio: Optional[Cambio]
    ano: Optional[Cambio]


def _con_dias(c: Optional[Cambio]) -> Optional[Cambio]:
    return c if c and min(c.dias) >= DIAS_MINIMOS else None


def del_mes(p: Precios, nivel: str, t: Meses) -> dict[tuple[str, str], DelMes]:
    salen = {}
    for (alimento, suyo, lugar), variedades in p.items():
        ahora = [fmean(x) for dias in variedades.values() if (x := per._en(dias, t.ahora))]
        if suyo == nivel and ahora:
            c = _con_dias(per.compara(variedades, t.ahora, t.antes))
            salen[alimento, lugar] = DelMes(c.ahora if c else fmean(ahora), c, _con_dias(per.compara(variedades, t.ahora, t.ano)))
    return salen


def _medio(l: Iterable[Optional[Cambio]]) -> Optional[float]:
    van = [x.pct for x in l if x]
    return round(median(van), 2) if van else None


def _junta(l: list[DelMes]) -> dict:
    con = [x for x in l if x.cambio] or l
    return {"precio": round(median(x.precio for x in con), 2), "mes": _medio(x.cambio for x in l), "anual": _medio(x.ano for x in l)}


def _de_mayor_a_menor(l: list[dict]) -> list[dict]:
    return sorted(l, key=lambda x: (x["mes"] is None, -(x["mes"] or 0), x["n"]))


def _agrupa(c: dict[tuple[str, str], DelMes], por) -> dict:
    salen: dict = defaultdict(list)
    for (alimento, lugar), x in sorted(c.items()):
        salen[por(alimento, lugar)].append(x)
    return salen


# --- El costo de lo básico --------------------------------------------------------------------------------------------------------

def _partidas(con: dict[str, dict], kilos: dict[str, float]) -> dict[str, tuple[float, float]]:
    """alimento → (soles al mes, soles de más que en el mes anterior), por persona."""
    hoy = {n: kilos[n] / 12 / ENVASE.get(n, 1) * x["precio"] for n, x in con.items()}
    return {n: (v, v - v / (1 + con[n]["mes"] / 100)) for n, v in hoy.items()}


def _que_empuja(partes: dict[str, tuple[float, float]]) -> list[str]:
    return sorted((n for n, (_, mas) in partes.items() if mas > 0), key=lambda n: -partes[n][1])[:3]


def conjunto(alimentos: list[dict], kilos: dict[str, float]) -> Optional[dict]:
    """Cuánto cuestan al mes los kilos de cada básico. La página rehace esta suma y no dibuja si no le sale igual."""
    con = {x["n"]: x for x in alimentos if x["n"] in kilos and x["mes"] is not None}
    if not kilos or len(con) < ALCANZA * len(kilos):
        return None
    partes = _partidas(con, kilos)
    costo, sube = (sum(x) for x in zip(*partes.values()))
    return {"cambio": round(100 * sube / (costo - sube), 2), "costo": round(costo, 2), "mas": round(sube, 2),
            "empuja": [[n, con[n]["mes"], round(partes[n][1], 2)] for n in _que_empuja(partes)], "kilos": {n: kilos[n] for n in kilos if n in con}}


def _falta(suyos: list[set[date]], t: Tramo, hay: int) -> dict:
    """Por qué no hay costo: cuántos días de precio tuvo su ciudad con más, el último, y si lo que falta es el precio de sus básicos."""
    todos = set().union(*suyos)
    return {"dias": max((sum(t.tiene(d) for d in x) for x in suyos), default=0), "ultimo": max(todos).isoformat() if todos else None, **({"basicos": True} if hay else {})}


def departamento(codigo: str, alimentos: list[dict], dias: dict[str, set[date]], t: Tramo, fijo: dict, kilos: dict) -> dict:
    suyos = [x for lugar, x in dias.items() if lugar[:2] == codigo]
    costo, ultimo = conjunto(alimentos, kilos), max((d for x in suyos for d in x if d <= t.hasta), default=None)
    return {"codigo": codigo, "conjunto": costo, "falta": None if costo else _falta(suyos, t, sum(x["mes"] is not None for x in alimentos)),
            **({"hasta": ultimo.isoformat()} if costo and ultimo < t.hasta else {}), "produccion": fijo.get("produccion"), "alimentos": alimentos}


# --- Lo que llega a Lima ----------------------------------------------------------------------------------------------------------

Origen = dict[str, dict[str, float]]  # alimento → departamento → toneladas


def origen(filas: Iterable[list]) -> Origen:
    salen: Origen = defaultdict(dict)
    for lugar, grupo, t in filas:
        if grupo in per.GRUPOS and lugar in DEL_SIEA and t is not None:
            salen[per.GRUPOS[grupo]][DEL_SIEA[lugar]] = float(t)
    return salen


def a_lima(t: dict[str, dict[date, float]], son: Meses, de: Origen) -> dict[str, dict]:
    """alimento → toneladas, cambio en el mes y en un año, y quiénes mandan 5 % o más."""
    salen = {}
    for alimento, dias in t.items():
        va, venia, hubo = (per._suma(dias, x) for x in son)
        if va and venia and hubo:
            parte = sorted(((c, round(100 * v / va, 1)) for c, v in de.get(alimento, {}).items()), key=lambda x: (-x[1], x[0]))
            salen[alimento] = {"toneladas": round(va), "mes": per._contra(va, venia), "anual": per._contra(va, hubo), "origen": [list(x) for x in parte if x[1] >= ORIGEN][:ORIGENES]}
    return salen


# --- Las variaciones críticas -------------------------------------------------------------------------------------------------------

def _firmes(c: dict[tuple[str, str], DelMes]) -> list[tuple]:
    """(clave, cambio) con días de sobra en los dos meses, de la mayor alza a la menor."""
    van = [(k, x.cambio) for k, x in c.items() if x.cambio and min(x.cambio.dias) >= DIAS_ALZA]
    return sorted(van, key=lambda x: (-x[1].pct, x[0]))


def alzas(consumidor: dict, mayorista: dict) -> list[dict]:
    def confirmadas():
        for clave, c in _firmes(consumidor):
            por_mayor = mayorista.get(clave)
            if per._de_campo(clave[0]) and c.pct >= ALZA and por_mayor and por_mayor.cambio and por_mayor.cambio.pct >= ALZA_MAYOR:
                yield clave, c, por_mayor.cambio.pct

    return per._distintas(confirmadas(), 2)


def carne(p: Precios, consumidor: dict, t: Tramo) -> list[dict]:
    van = [(k, c) for k, c in _firmes(consumidor) if k[0] in per.CARNES and c.pct >= ALZA_CARNE][:1]
    return [{**per._alza(k, c, "carne", 0), "hasta": _ultimo(p[k[0], MINORISTA, k[1]], t)} for k, c in van]


def _ultimo(variedades: dict[str, dict[date, float]], t: Tramo) -> list:
    """[día, S/] del último precio del mes."""
    dia = max(d for dias in variedades.values() for d in dias if t.tiene(d))
    return [dia.isoformat(), round(fmean(dias[dia] for dias in variedades.values() if dia in dias), 2)]


def _cae(x: dict) -> bool:
    return bool(x["lima"]) and x["lima"]["anual"] <= CAE_LIMA and x["anual"] is not None and _venia(x["lima"]) >= TONELADAS


def _envios(hoy: dict[str, float], antes: dict[str, float]) -> list[dict]:
    l = ({"departamento": c, "hoy": round(hoy.get(c, 0)), "antes": round(antes.get(c, 0))} for c in sorted({*hoy, *antes}))
    return [e for e in l if e["hoy"] or e["antes"]]


def cae_lima(alimentos: list[dict], hoy: Origen, hubo: Origen) -> list[dict]:
    """El de más peso que más cayó frente al año pasado, con lo que mandó cada departamento."""
    son = sorted((x for x in alimentos if _cae(x)), key=lambda x: (x["lima"]["anual"], x["n"]))[:1]
    return [{"id": "lima", "tipo": "envio", "alimento": x["n"], "cambio": x["lima"]["anual"], "toneladas": x["lima"]["toneladas"], "menos": round(_venia(x["lima"])) - x["lima"]["toneladas"],
             "mes": x["lima"]["mes"], "precio": x["anual"], "envios": _envios(hoy.get(x["n"], {}), hubo.get(x["n"], {}))} for x in son]


def _venia(l: dict) -> float:
    return l["toneladas"] / (1 + l["anual"] / 100)


def _movieron(hoy: dict[str, float], antes: dict[str, float]) -> list[list]:
    """[departamento, toneladas de más o de menos que en el mes anterior, %]: los dos que más restan y los dos que más suman."""
    l = sorted(([c, round(hoy.get(c, 0) - v), round(100 * (hoy.get(c, 0) / v - 1), 2)] for c, v in antes.items() if v), key=lambda x: (x[1], x[0]))
    return [x for x in l if x[1] < 0][:2] + [x for x in reversed(l) if x[1] > 0][:2]


def riesgo(alimentos: list[dict], hogares: dict[str, float], hoy: Origen, antes: Origen) -> list[dict]:
    son = [x for x in alimentos if x["n"] in hogares and x["lima"] and (x["mes"] or 0) >= SUBE and x["lima"]["mes"] <= LLEGA]
    return [{"alimento": x["n"], "mes": x["mes"], "ingreso": x["lima"]["mes"], "hogares": hogares[x["n"]], "origen": _movieron(hoy.get(x["n"], {}), antes.get(x["n"], {}))} for x in son]


def _callo(variedades: dict[str, dict[date, float]], t: Meses) -> bool:
    """Tuvo DIAS_ALZA días de precio o más el mes pasado, y ninguno en este."""
    suyos = set().union(*variedades.values())
    return sum(t.antes.tiene(d) for d in suyos) >= DIAS_ALZA and not any(t.ahora.tiene(d) for d in suyos)


def callan(p: Precios, dias: dict[str, set[date]], t: Meses, kilos: dict) -> list[dict]:
    """Básicos que una ciudad dejó de reportar mientras sí reporta otros. Se piden DIAS_ALZA días en cada lado: menos puede ser azar."""
    reportan = {lugar for lugar, l in dias.items() if sum(t.ahora.tiene(d) for d in l) >= DIAS_ALZA}
    salen: dict[str, list[str]] = defaultdict(list)
    for (alimento, nivel, lugar), variedades in sorted(p.items()):
        if nivel == MINORISTA and lugar in reportan and alimento in kilos.get(lugar[:2], {}) and _callo(variedades, t):
            salen[lugar].append(alimento)
    return [{"departamento": lugar[:2], "ciudad": per.CIUDADES.get(lugar, ""), "alimentos": l} for lugar, l in salen.items()]


# --- El documento -----------------------------------------------------------------------------------------------------------------

#: Un cuadro de un mes cerrado vale hasta que el siguiente junte sus días; en el mes en curso, los diez días de siempre.
VENCE, VENCE_CERRADO = 10, 25


def _fuentes(publicadas: list[dict], c: Corte, extraido: date) -> list[dict]:
    """Los precios, las carnes y el pescado salen del mismo tablero. Producción y consumo quedan con su fecha."""
    siea = next(x for x in publicadas if x["id"] == "precio")
    vence = VENCE if c.precios.ahora.desde == extraido.replace(day=1) else VENCE_CERRADO
    llega = {**dict.fromkeys(("precio", "carnes", "pescado"), c.precios.ahora.hasta), "lima": c.lima.ahora.hasta}
    del_siea = lambda x: {"url": siea["url"], "institucion": siea["institucion"] if x["id"] != "lima" else x["institucion"], "datosHasta": llega[x["id"]].isoformat(), "maxDias": vence}  # noqa: E731
    return [{**x, **del_siea(x)} if x["id"] in llega else x for x in publicadas]


def _ejemplo(consumidor: dict, alimentos: list[dict]) -> Optional[dict]:
    """El primer alimento con un número impar de ciudades: la que queda en la mitad es una de verdad y se puede nombrar."""
    for x in alimentos:
        l = sorted((round(y.precio, 2), _ciudad(lugar)) for (n, lugar), y in consumidor.items() if n == x["n"] and y.cambio)
        if len(l) % 2:
            return {"alimento": x["n"], "ciudades": len(l), "extremos": [[n, v] for v, n in (l[0], l[len(l) // 2], l[-1])]}
    return None


def _ciudad(lugar: str) -> str:
    return per.CIUDADES.get(lugar, DEP_NAMES[lugar[:2]])


def _por_ciudad(consumidor: dict) -> dict:
    return per.por_ciudad({k: (x.cambio, None) for k, x in consumidor.items() if x.cambio})


def _semana(p: Precios, dia: date) -> dict[str, dict]:
    van = per.del_pais(per.cambios(p, "semana", MINORISTA, dia), "semana")
    return {n: {**{k: x[k] for k in ("cambio", "suben", "bajan", "de")}, "donde": "ciudades"} for n, x in van.items()}


def _con_motivo(nuevas: list[dict], publicadas: list[dict], clave) -> list[dict]:
    """El motivo que alguien escribió, con su fuente, sigue con lo mismo que explicaba."""
    motivos = {clave(x): x["motivo"] for x in publicadas if x.get("motivo")}
    return [{**x, "motivo": motivos[clave(x)]} if clave(x) in motivos else x for x in nuevas]


def _del_pais(consumidor: dict, semana: dict, lima: dict, publicados: list[dict]) -> list[dict]:
    produce = {x["n"]: x.get("produccion") for x in publicados}
    return _de_mayor_a_menor([{"n": n, **_junta(l), "semana": semana.get(n), "lima": lima.get(n), "produccion": produce.get(n), **({"nota": "mercados"} if n in PESCADOS else {})}
                              for n, l in _agrupa(consumidor, lambda alimento, _: alimento).items()])


def _de_cada_uno(consumidor: dict) -> dict[str, list[dict]]:
    """departamento → sus alimentos. Con menos de tres días en uno de los dos meses va el precio, sin el cambio."""
    salen = defaultdict(list)
    for (codigo, n), l in _agrupa(consumidor, lambda alimento, lugar: (lugar[:2], alimento)).items():
        x = _junta(l)
        salen[codigo].append({"n": n, **x, **({"nota": "pocos"} if x["mes"] is None else {})})
    return salen


def documento(filas_ciudades: Iterable[list], filas_lima: list[list], origenes: tuple[list, list, list], c: Corte, publicado: dict, consumo: dict, extraido: date) -> dict:
    """``origenes``: lo que mandó cada departamento en los tres tramos de ``c.lima``. ``publicado``: de ahí salen producción, enlaces y motivos."""
    p, _ = per.precios(filas_ciudades)
    dias, kilos, t = dias_por_ciudad(p), consumo["kilos"], c.precios
    consumidor, mayorista = del_mes(p, MINORISTA, t), del_mes(p, MAYORISTA, t)
    hoy, antes, hubo = (origen(x) for x in origenes)
    alimentos = _del_pais(consumidor, _semana(p, per.dia_de_referencia(p)), a_lima(per.toneladas(filas_lima), c.lima, hoy), publicado["alimentos"])
    de_cada_uno, fijos = _de_cada_uno(consumidor), {x["codigo"]: x for x in publicado["departamentos"]}
    criticas = [*alzas(consumidor, mayorista), *carne(p, consumidor, t.ahora), *cae_lima(alimentos, hoy, hubo)]
    return {"schema": ESQUEMA, "extraido": extraido.isoformat(), "ciudades": len({lugar for (_, lugar), x in consumidor.items() if x.cambio}), "ejemplo": _ejemplo(consumidor, alimentos),
            "fuentes": _fuentes(publicado["fuentes"], c, extraido), "criticas": _con_motivo(criticas, publicado["criticas"], lambda x: (x["tipo"], x["alimento"], x.get("departamento"))),
            "riesgo": {"alimentos": riesgo(alimentos, consumo["hogares"], hoy, antes), "callan": callan(p, dias, t, kilos)},
            "alimentos": _con_motivo(alimentos, publicado["alimentos"], lambda x: x["n"]), "porCiudad": _por_ciudad(consumidor),
            "departamentos": [departamento(k, _de_mayor_a_menor(de_cada_uno[k]), dias, t.ahora, fijos[k], kilos.get(k, {})) for k in sorted(DEP_NAMES)]}
