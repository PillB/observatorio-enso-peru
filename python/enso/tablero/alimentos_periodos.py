"""«Alimentos» en cuatro periodos: desde noviembre, cuatro semanas, una semana y hoy. Sale del SIEA (``alimentos_siea``) y no toca lo mensual.

La página trae un solo corte, diciembre frente a noviembre. Aquí se arma lo demás con los mismos datos diarios. Cálculo puro: quien baja y
escribe es ``tools/alimentos_periodos.py``. Reglas y alternativas: ``docs/tablero/alimentos-periodos.md``.

* **El día de referencia no es hoy**, sino el último con precio en la mitad de las ciudades que siguen reportando. En la lectura del
  30 de diciembre de 2026 era el 28; en la del 31, el 30, porque esa mitad ya había reportado el miércoles. Lima al por mayor llega
  casi a diario y lleva su propio día.
* **Se comparan las mismas variedades.** Si una deja de reportarse, el promedio se movería sin que cambie ningún precio.
* **En Lima al por mayor cada variedad pesa por lo que llega de ella** (``data/tablero/alimentos-pesos-lima.json``). Con todas iguales, la papa blanca, que
  es ocho de cada diez toneladas, contaba lo mismo que la huamantanga, y el alza de la papa salía 50 % en vez de 77 %.
* **Una ciudad sin precio en uno de los dos tramos no entra**, y su último día queda anotado.
* **Un precio imposible se salta y se cuenta:** uno solo, de hace un año, no puede dejar sin página a los otros 25 alimentos.
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean, median
from typing import Iterable, NamedTuple, Optional

from .alimentos_diario import CREIBLE, MAYORISTA, MINORISTA
from .alimentos_siea import ALIMENTOS, NIVEL, Pide

LIMA_MAYOR = "lima"
ESQUEMA = "tablero-alimentos-periodos/1"
NOVIEMBRE = date(2026, 11, 1)
SEMANA, UN_ANO = timedelta(days=7), timedelta(days=364)
#: Las ciudades que no son la de su departamento: su código termina distinto.
CIUDADES = {"030000": "Abancay", "030201": "Andahuaylas", "060000": "Cajamarca", "060401": "Chota", "060801": "Jaén", "210000": "Puno", "211101": "Juliaca"}
#: El pescado, con el nombre que lleva en la página. Lo demás se llama igual.
EN_LA_PAGINA = {"Bonito": "Pescado bonito", "Jurel": "Pescado jurel"}
CARNES = ("Pollo", "Carne de res", "Carne de cerdo", "Carne de oveja")
#: Desde cuánto sube un alimento para ser variación crítica, en %, y desde cuánto una carne. En el mes son 30 y 20 (alimentos.md). Con menos días
#: el precio alcanza a moverse menos: con 30, en una semana no saldría ninguna. Criterio del equipo.
ALZA = {"temporada": (30, 20), "semanas4": (30, 20), "semana": (10, 10), "hoy": (10, 10)}
#: Lo que baja el ingreso a Lima frente al año pasado para ser crítico, y cuántas toneladas al día mueve un alimento que cuenta.
CAE_LIMA, TONELADAS_AL_DIA = -15, 350


#: variedad → toneladas que entraron a Lima en el último año completo antes de la emergencia. Fijo: con los pesos de cada semana, el promedio se movería
#: porque llega otra mezcla, sin que cambie ningún precio. Lo escribe ``tools/alimentos_periodos.py --pesos``.
PESOS_DE = NOVIEMBRE.year - 1
PESOS: dict[str, float] = json.loads((Path(__file__).resolve().parents[3] / "data/tablero/alimentos-pesos-lima.json").read_text(encoding="utf-8"))["toneladas"]
#: Otro producto aunque esté en el grupo: un kilo seco sale de varios frescos.
FUERA_EN_LIMA = {"Papa Seca"}
#: Cambia cuando cambia la cuenta: así el lector rehace lo guardado aunque la fuente no haya traído nada nuevo.
CUENTA = 2


class Tramo(NamedTuple):
    desde: date
    hasta: date

    def antes(self, cuanto: timedelta) -> "Tramo":
        return Tramo(self.desde - cuanto, self.hasta - cuanto)

    def tiene(self, dia: date) -> bool:
        return self.desde <= dia <= self.hasta


#: (alimento, nivel, ciudad) → variedad → día → S/
Precios = dict[tuple[str, str, str], dict[str, dict[date, float]]]


def nombre(alimento: str) -> str:
    return EN_LA_PAGINA.get(alimento, alimento)


def _alimento(grupo: str, variedad: str, p: Pide) -> bool:
    return grupo == p.grupo and str(variedad).startswith(p.variedad)


def precios(filas: Iterable[list]) -> tuple[Precios, list[str]]:
    """Las filas de ``alimentos_siea`` por alimento, nivel, ciudad y variedad, y las que traían un precio imposible."""
    salen: Precios = defaultdict(lambda: defaultdict(dict))
    imposibles = []
    for dia, lugar, tipo, grupo, variedad, precio in filas:
        for alimento, p in ALIMENTOS.items():
            if precio is None or not _alimento(grupo, variedad, p):
                continue
            if CREIBLE[0] < float(precio) < CREIBLE[1]:
                salen[nombre(alimento), NIVEL[int(tipo)], lugar][variedad][dia] = float(precio)
            else:
                imposibles.append(f"{variedad} en {lugar}, {dia}: S/ {precio}")
    return salen, imposibles


def en_lima(filas: Iterable[list]) -> Precios:
    """Los precios al por mayor de Lima, por mercado y variedad. El limón se triplicó aquí el 30 de diciembre, dos días antes de verse en las ciudades."""
    salen: Precios = defaultdict(lambda: defaultdict(dict))
    for dia, mercado, grupo, variedad, precio in filas:
        for alimento, p in ALIMENTOS.items():
            if precio is not None and variedad not in FUERA_EN_LIMA and _alimento(grupo, variedad, p) and CREIBLE[0] < float(precio) < CREIBLE[1]:
                salen[nombre(alimento), LIMA_MAYOR, "150000"][f"{variedad} ({mercado})"][dia] = float(precio)
    return salen


#: Una ciudad que lleva más de esto sin ningún precio dejó de reportar: no cuenta para saber si llegó la mitad.
ACTIVA = timedelta(days=14)


def dia_de_referencia(p: Precios) -> date:
    """El último día en que al menos la mitad de las ciudades que siguen reportando dio algún precio al consumidor."""
    lugares: dict[date, set[str]] = defaultdict(set)
    for (_, nivel, lugar), variedades in p.items():
        if nivel == MINORISTA:
            for dias in variedades.values():
                for dia in dias:
                    lugares[dia].add(lugar)
    ultimo = max(lugares)
    todas = set().union(*(van for dia, van in lugares.items() if dia > ultimo - ACTIVA))
    return max(dia for dia, van in lugares.items() if len(van) >= len(todas) / 2)


def tramos(dia: date) -> dict[str, tuple[Tramo, Tramo]]:
    """periodo → (ahora, antes). «Hoy» no está: es el último precio de cada ciudad frente al que dio antes."""
    ahora = Tramo(dia - SEMANA + timedelta(days=1), dia)
    return {"temporada": (ahora, Tramo(NOVIEMBRE, NOVIEMBRE + timedelta(days=6))), "semanas4": (ahora, ahora.antes(4 * SEMANA)), "semana": (ahora, ahora.antes(SEMANA))}


# --- Un alimento en una ciudad ----------------------------------------------------------------------------------------------

class Cambio(NamedTuple):
    ahora: float
    antes: float
    dias: tuple[int, int]
    pesado: bool = False

    @property
    def pct(self) -> float:
        return 100 * (self.ahora / self.antes - 1)


def _en(dias: dict[date, float], t: Tramo) -> list[float]:
    return [v for dia, v in dias.items() if t.tiene(dia)]


def pesos_de(variedades: Iterable[str]) -> Optional[list[float]]:
    """Las toneladas de cada «variedad (mercado)», repartidas por igual si se vende en varios mercados; ``None`` si no se sabe de ninguna. Una sin
    toneladas junto a otras que sí tienen pesa cero."""
    suyas = [v.rsplit(" (", 1)[0] for v in variedades]
    pesan = [PESOS.get(v, 0) / suyas.count(v) for v in suyas]
    return pesan if any(pesan) else None


def compara(variedades: dict[str, dict[date, float]], ahora: Tramo, antes: Tramo, por_toneladas: bool = False) -> Optional[Cambio]:
    """El promedio de las variedades que tienen precio en los dos tramos; ``None`` si ninguna."""
    pares = {v: (a, b) for v, dias in variedades.items() if (a := _en(dias, ahora)) and (b := _en(dias, antes))}
    if not pares:
        return None
    pesan, (van, venian) = pesos_de(pares) if por_toneladas else None, zip(*pares.values())
    return Cambio(fmean(map(fmean, van), pesan), fmean(map(fmean, venian), pesan), (max(map(len, van)), max(map(len, venian))), pesan is not None)


#: Un precio de hace más de esto no es «hoy», aunque sea el último que dio esa ciudad.
FRESCO = timedelta(days=3)


def _ultimos(variedades: dict[str, dict[date, float]], dia: date) -> Optional[tuple[Tramo, Tramo]]:
    dias = sorted({d for x in variedades.values() for d in x})
    return (Tramo(dias[-1], dias[-1]), Tramo(dias[-2], dias[-2])) if len(dias) > 1 and dias[-1] >= dia - FRESCO else None


def _tramos_de(periodo: str, variedades: dict, dia: date) -> Optional[tuple[Tramo, Tramo]]:
    return _ultimos(variedades, dia) if periodo == "hoy" else tramos(dia)[periodo]


def cambios(p: Precios, periodo: str, nivel: str, dia: date) -> dict[tuple[str, str], tuple[Cambio, Optional[Cambio]]]:
    """(alimento, ciudad) → su cambio en el periodo y el de un año, que compara los mismos días de la semana."""
    salen = {}
    for (alimento, suyo, lugar), variedades in p.items():
        if suyo == nivel and (t := _tramos_de(periodo, variedades, dia)) and (c := compara(variedades, *t, por_toneladas=nivel == LIMA_MAYOR)):
            un_ano = t[0].antes(UN_ANO)
            # 364 días es el mismo día de la semana. Promediar los tres de al lado mezcla un domingo con un martes
            # (el 30-12-2026, la papa de Puno salía 56 % y no 65 %). Si ese día no está, no hay cifra: no se inventa.
            salen[alimento, lugar] = c, compara(variedades, t[0], un_ano, por_toneladas=nivel == LIMA_MAYOR)
    return salen


# --- Los cuadros de la página -----------------------------------------------------------------------------------------------

def _r(v: Optional[float]) -> Optional[float]:
    return None if v is None else round(v, 2)


def por_departamento(c: dict) -> dict[str, dict[str, list]]:
    """departamento → alimento → [precio, cambio, en un año, de]. Con varias ciudades, la que queda en la mitad."""
    juntas: dict[tuple[str, str], list] = defaultdict(list)
    for (alimento, lugar), suyo in c.items():
        juntas[lugar[:2], alimento].append(suyo)
    salen: dict[str, dict[str, list]] = defaultdict(dict)
    for (depto, alimento), l in sorted(juntas.items()):
        anual = [a.pct for _, a in l if a]
        salen[depto][alimento] = [_r(median(x.ahora for x, _ in l)), _r(median(x.pct for x, _ in l)), _r(median(anual)) if anual else None]
    return dict(salen)


def por_ciudad(c: dict) -> dict[str, dict[str, list]]:
    """Solo los departamentos con más de una ciudad: [[ciudad, cambio], …], de mayor a menor."""
    salen: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for (alimento, lugar), (x, _) in c.items():
        if lugar in CIUDADES:
            salen[lugar[:2]][alimento].append([CIUDADES[lugar], _r(x.pct)])
    return {d: {a: sorted(l, key=lambda y: -y[1]) for a, l in sorted(x.items()) if len(l) > 1} for d, x in sorted(salen.items())}


#: En pocos días casi ningún precio se mueve y la ciudad del medio daría 0: ahí se promedia, como la columna «Semana» de la página.
PROMEDIA = ("semana", "hoy")


def del_pais(c: dict, periodo: str) -> dict[str, dict]:
    """alimento → precio de la ciudad del medio, cambio, en un año y en cuántas ciudades sube y baja."""
    juntas: dict[str, list] = defaultdict(list)
    for (alimento, _), suyo in c.items():
        juntas[alimento].append(suyo)
    return {alimento: _resumen(l, fmean if periodo in PROMEDIA else median) for alimento, l in sorted(juntas.items())}


def _resumen(l: list[tuple[Cambio, Optional[Cambio]]], resume) -> dict:
    pct, anual = [x.pct for x, _ in l], [a.pct for _, a in l if a]
    return {"precio": _r(median(x.ahora for x, _ in l)), "cambio": _r(resume(pct)), "anual": _r(median(anual)) if anual else None,
            "suben": sum(v >= 0.5 for v in pct), "bajan": sum(v <= -0.5 for v in pct), "de": len(l)}


# --- Lo que entra a Lima -----------------------------------------------------------------------------------------------------

GRUPOS = {p.grupo: nombre(a) for a, p in ALIMENTOS.items() if a not in (*CARNES, "Bonito", "Jurel")}


def toneladas(filas: Iterable[list]) -> dict[str, dict[date, float]]:
    """alimento → día → toneladas que entraron a los mercados mayoristas de Lima."""
    salen: dict[str, dict[date, float]] = defaultdict(lambda: defaultdict(float))
    for dia, _, grupo, t in filas:
        if t is not None and grupo in GRUPOS:
            salen[GRUPOS[grupo]][dia] += float(t)
    return salen


#: Con menos de esta parte de lo que entra de un alimento, el atraso de un mercado no cambia la cuenta.
PESA = 0.1


def ultimo_reporte(filas: Iterable[list], hasta: date) -> dict[str, date]:
    """alimento → el último día en que ya habían reportado todos los mercados por donde entra, sin contar los de menos de ``PESA`` ni los que dejaron de
    reportar. Cada mercado se atrasa por su cuenta: el 30 de diciembre de 2026 el de
    productores todavía no había mandado nada, y el arroz, el aceite y los huevos salían con 0 toneladas y −100 %. Que un mercado no reporte no es
    que no haya entrado nada."""
    dia_de: dict[str, date] = {}
    entra: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for dia, mercado, grupo, t in filas:
        if t is None:
            continue
        dia_de[mercado] = max(dia_de.get(mercado, date.min), dia)
        if grupo in GRUPOS and dia > hasta - 4 * SEMANA:
            entra[GRUPOS[grupo]][mercado] += float(t)
    return {a: _todos_reportaron(m, dia_de) for a, m in entra.items()}


def _todos_reportaron(entra: dict[str, float], dia_de: dict[str, date]) -> date:
    """El día del mercado más atrasado. Uno que lleva una semana menos que el principal dejó de reportar, y no detiene a los otros."""
    principal, todo = dia_de[max(entra, key=lambda x: (entra[x], x))], sum(entra.values())
    return min([principal, *(dia_de[m] for m, t in entra.items() if t >= PESA * todo and principal - dia_de[m] < SEMANA)])


def _tramos_lima(periodo: str, dia: date) -> tuple[Tramo, Tramo]:
    """Lo de un día se compara con el mismo día de la semana anterior: los domingos entra menos que los martes."""
    if periodo == "hoy":
        return Tramo(dia, dia), Tramo(dia - SEMANA, dia - SEMANA)
    return tramos(dia)[periodo]


def _suma(dias: dict[date, float], t: Tramo) -> float:
    return sum(_en(dias, t))


def _contra(ahora: float, antes: float) -> Optional[float]:
    return _r(100 * (ahora / antes - 1)) if antes else None


def a_lima(t: dict[str, dict[date, float]], periodo: str, dia: date, reporta: dict[str, date]) -> dict[str, dict]:
    """Cada alimento, hasta el último día en que reportó su mercado; si es anterior a ``dia``, lo dice. Con una semana de atraso no entra."""
    salen = {}
    for alimento, dias in sorted(t.items()):
        suyo = min(dia, reporta.get(alimento, date.min))
        if dia - suyo < SEMANA:
            salen[alimento] = {**_entra(dias, *_tramos_lima(periodo, suyo)), **({"hasta": suyo.isoformat()} if suyo < dia else {})}
    return salen


def _entra(dias: dict[date, float], ahora: Tramo, antes: Tramo) -> dict:
    va, venia = _suma(dias, ahora), _suma(dias, antes)
    return {"toneladas": round(va), "antes": round(venia), "cambio": _contra(va, venia), "anual": _contra(va, _suma(dias, ahora.antes(UN_ANO)))}


# --- Las variaciones críticas ------------------------------------------------------------------------------------------------

def _dias_minimos(periodo: str) -> int:
    return 1 if periodo == "hoy" else 2


def _alza(clave: tuple[str, str], c: Cambio, tipo: str, n: int) -> dict:
    alimento, lugar = clave
    return {"id": f"alza-{n}" if tipo == "precio" else "carne", "tipo": tipo, "alimento": alimento, "departamento": lugar[:2], "ciudad": CIUDADES.get(lugar, ""),
            "cambio": _r(c.pct), "de": _r(c.antes), "a": _r(c.ahora), "registros": [c.dias[1], c.dias[0]]}


def _de_campo(alimento: str) -> bool:
    return alimento not in CARNES and not alimento.startswith("Pescado")


def _confirmadas(orden: list[tuple], mayorista: dict, corte: float) -> Iterable[tuple]:
    """Las alzas que pasan el corte y que al por mayor, en esa misma ciudad, suben al menos dos tercios de ese corte."""
    for clave, c in orden:
        por_mayor = mayorista.get(clave)
        if _de_campo(clave[0]) and c.pct >= corte and por_mayor and por_mayor[0].pct >= corte * 2 / 3:
            yield clave, c, por_mayor[0].pct


def _distintas(son: Iterable[tuple], cuantas: int) -> list[dict]:
    """Las primeras, sin repetir alimento ni departamento."""
    van: list[dict] = []
    for clave, c, por_mayor in son:
        if len(van) < cuantas and not any(x["alimento"] == clave[0] or x["departamento"] == clave[1][:2] for x in van):
            van.append({**_alza(clave, c, "precio", len(van) + 1), "mayorista": _r(por_mayor)})
    return van


def alzas(consumidor: dict, mayorista: dict, periodo: str) -> list[dict]:
    """Las dos mayores, de ciudades y alimentos distintos, que también suben al por mayor en esa ciudad; y la mayor de una carne."""
    corte, corte_carne = ALZA[periodo]
    orden = sorted(((k, c) for k, (c, _) in consumidor.items() if min(c.dias) >= _dias_minimos(periodo)), key=lambda x: (-x[1].pct, x[0]))
    carnes = [_alza(k, c, "carne", 0) for k, c in orden if k[0] in CARNES and c.pct >= corte_carne]
    return [*_distintas(_confirmadas(orden, mayorista, corte), 2), *carnes[:1]]


def cae_lima(lima: dict[str, dict], dias: int) -> Optional[dict]:
    """El alimento de más peso que más cayó frente al año pasado."""
    son = [(x["anual"], a) for a, x in lima.items() if x["anual"] is not None and x["anual"] <= CAE_LIMA and x["toneladas"] >= TONELADAS_AL_DIA * dias]
    if not son:
        return None
    anual, alimento = min(son)
    return {"id": "lima", "tipo": "envio", "alimento": alimento, "cambio": anual, "toneladas": lima[alimento]["toneladas"], "mes": lima[alimento]["cambio"]}


# --- El documento -------------------------------------------------------------------------------------------------------------

def _escrito(t: tuple[Tramo, Tramo]) -> dict:
    return {que: [x.desde.isoformat(), x.hasta.isoformat()] for que, x in zip(("ahora", "antes"), t)}


def semanas(p: Precios, dia: date) -> dict[str, list]:
    """alimento → S/ de la ciudad del medio en cada semana desde noviembre, para ver su camino; ``None`` si no hubo precio."""
    n = ((dia - NOVIEMBRE).days + 1) // 7
    van = [Tramo(dia - SEMANA * (k + 1) + timedelta(days=1), dia - SEMANA * k) for k in reversed(range(n))]
    ciudades: dict[str, list] = defaultdict(list)
    for (alimento, nivel, _), variedades in p.items():
        if nivel == MINORISTA:
            ciudades[alimento].append(variedades)
    return {a: [_del_medio(l, t) for t in van] for a, l in sorted(ciudades.items())}


def _del_medio(ciudades: list[dict], t: Tramo) -> Optional[float]:
    suyos = [[fmean(x) for dias in variedades.values() if (x := _en(dias, t))] for variedades in ciudades]
    con = [fmean(x) for x in suyos if x]
    return _r(median(con)) if con else None


def _de_lima(c: dict) -> dict[str, dict]:
    """El precio al por mayor en Lima, que llega casi a diario. ``pesos`` es el año de las toneladas; sin él, todas sus variedades cuentan igual."""
    return {alimento: {"precio": _r(x.ahora), "cambio": _r(x.pct), "antes": _r(x.antes), "anual": _r(a.pct) if a else None, **({"pesos": PESOS_DE} if x.pesado else {})} for (alimento, _), (x, a) in sorted(c.items())}


def salta_en_lima(mayor: dict[str, dict], periodo: str) -> list[dict]:
    """La mayor alza al por mayor en Lima: avisa antes que las ciudades, que reportan tres veces por semana."""
    alimento, x = max(mayor.items(), key=lambda y: (y[1]["cambio"], y[0]), default=("", {"cambio": 0}))
    return [{"id": "mayor", "tipo": "mayor", "alimento": alimento, "departamento": "15", "cambio": x["cambio"], "de": x["antes"], "a": x["precio"]}] if x["cambio"] >= ALZA[periodo][0] else []


def ultimo_dia(p: Precios) -> date:
    return max(dia for variedades in p.values() for dias in variedades.values() for dia in dias)


class Dias(NamedTuple):
    """Hasta qué día llega cada cosa: las ciudades, Lima al por mayor y lo que entra a Lima, en general y por alimento."""

    ciudades: date
    mayor: date
    lima: date
    reporta: dict[str, date]


def periodo(p: Precios, t: dict, cual: str, son: Dias) -> dict:
    dia, _, dia_lima, reporta = son
    consumidor, mayorista, lima = cambios(p, cual, MINORISTA, dia), cambios(p, cual, MAYORISTA, dia), a_lima(t, cual, dia_lima, reporta)
    mayor, tl = _de_lima(cambios(p, cual, LIMA_MAYOR, son.mayor)), _tramos_lima(cual, dia_lima)
    cae = None if cual == "hoy" else cae_lima(lima, SEMANA.days)  # un solo día engaña: el limón pasó de 1190 t a 170 en dos días
    dias = {} if cual == "hoy" else _escrito(tramos(dia)[cual])
    return {**dias, "lima": _escrito(tl), "alimentos": del_pais(consumidor, cual), "mayorista": mayor, "ingreso": lima,
            "departamentos": por_departamento(consumidor), "ciudades": por_ciudad(consumidor), "criticas": [*alzas(consumidor, mayorista, cual), *salta_en_lima(mayor, cual), *([cae] if cae else [])]}


def ultimos_dias(p: Precios) -> dict[str, str]:
    """Hasta qué día llega cada departamento: el de su ciudad más al día."""
    salen: dict[str, date] = {}
    for (_, nivel, lugar), variedades in p.items():
        if nivel == MINORISTA:
            salen[lugar[:2]] = max([salen.get(lugar[:2], date.min), *(max(x) for x in variedades.values())])
    return {d: x.isoformat() for d, x in sorted(salen.items())}


def documento(filas_ciudades: Iterable[list], filas_mayor: Iterable[list], filas_lima: Iterable[list], extraido: date) -> dict:
    """El último día de Lima es el anterior al de la lectura: lo de hoy todavía llega a medias."""
    p, imposibles = precios(filas_ciudades)
    lima = en_lima(filas_mayor)
    cerradas = [x for x in filas_lima if x[0] < extraido]
    t = toneladas(cerradas)
    llega = max(d for dias in t.values() for d in dias)
    son = Dias(dia_de_referencia(p), ultimo_dia(lima), llega, ultimo_reporte(cerradas, llega))
    dia, juntos = son.ciudades, {**p, **lima}
    return {"schema": ESQUEMA, "extraido": extraido.isoformat(), "datosHasta": dia.isoformat(), "mayorHasta": son.mayor.isoformat(), "limaHasta": son.lima.isoformat(), "saltados": len(imposibles),
            "hasta": ultimos_dias(p), "semanas": semanas(p, dia), "periodos": {cual: periodo(juntos, t, cual, son) for cual in ("temporada", "semanas4", "semana", "hoy")}}
