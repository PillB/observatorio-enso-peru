"""La historia del SIEA (MIDAGRI) desde 2019 para «cadenas»: qué entra a Lima, de qué provincia viene y a qué precio se vende.

Es el mismo tablero público de ``enso.tablero.alimentos_siea``, con tres campos más: el departamento y la provincia de cada carga, y el envase.
Aquí están las consultas y las cuentas; bajar y escribir es de ``tools.cadenas_datos``. Las trampas de la fuente: ``datos.md``.

* **Un mercado que no informó no es un cero.** El ingreso de un alimento sale solo si ese día informaron todos los mercados por los que
  suele entrar. Así, un cero quiere decir que informaron y no entró nada.
* **Los precios de un día sin mercado son copias.** Casi todos los domingos y feriados el tablero repite los del día anterior: no salen. Tampoco
  los miércoles del limón, que no tiene mercado ese día, ni los de un alimento cuyo mercado principal no informó.
* **Un precio que junta variedades cambia si cambia la mezcla.** Cada variedad va aparte, y la del alimento no salta cuando cambian: en
  Lima pesa cada una por lo que entró el año anterior, con los años empalmados; en las ciudades, todas igual.
* **En enero de 2024 el SIEA cambió nombres de variedades en las ciudades** («Tomate Marzano» pasó a «Tomate»). ``RELEVOS`` las une.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
from statistics import fmean, median
from typing import Callable, Iterable, Iterator, NamedTuple

from ..tablero.alimentos_siea import ALIMENTOS, CIUDADES, INGRESO_LIMA, NIVEL, PRECIOS_LIMA
from ..tablero.alimentos_diario import CREIBLE, MINORISTA
from ..tablero.ext_ritmo import habil
from .datos_base import LIMA_MAYOR, PAIS, Fila, codigo, ficha

#: tabla → (campo de la fecha, los demás en orden, el número, cómo se resume: 0 suma, 1 promedia)
CAMPOS = {INGRESO_LIMA: ("Fecha", ("TXT_NOMBRE", "TXT_DSCGENERO", "TXT_DSCVARIEDAD", "DEPARTAMENTO", "DSC_UBIGEO"), "TONELADAS", 0),
          PRECIOS_LIMA: ("Fecha", ("COD_MERCADO_MAYO", "TXT_DSCGENERO", "TXT_DSCVARIEDAD", "COD_ENVASE"), "PRECIO_KG", 1),
          CIUDADES: ("FECHA", ("COD_REGION", "COD_TIPOMCDO", "TXT_DSCGENERO", "TXT_DSCVARIEDAD", "COD_ENVASE"), "PRECIO_KG", 1)}
DESDE = date(2019, 1, 1)
#: Días hábiles hasta que se puede leer. El 31 de diciembre de 2026, a las 16:00, Santa Anita y Plátanos iban un día detrás de los otros tres.
ATRASO = 2
#: Un mercado es de los habituales de un alimento si ese año le entró por él esta parte o más.
HABITUAL = 0.05
#: Una provincia sale como origen si mandó esta parte o más de todo lo que entró de ese alimento.
PARTE = 0.005
#: Con esta parte de los precios de un mercado iguales a los de la víspera, y tres o más que comparar, ese día nadie los tomó.
COPIA, COMPARA = 0.95, 3
#: Los años con que se fijan las variedades de las ciudades. Son anteriores a las semanas con que se prueban los modelos.
BASE = (date(2019, 1, 1), date(2021, 12, 31))
#: Una variedad entra a la canasta fija si tuvo precio en esta parte de los días de la base; y un día vale si están las que pesan esta parte.
PRESENTE, PESO_MINIMO = 0.5, 0.5
#: Un día de la semana no tiene mercado si entra menos de esta parte de lo usual. Ese día el precio sale solo si cambió: si repite el de la
#: víspera, nadie lo tomó. No se quita siempre, porque el miércoles 30 de diciembre de 2026 el limón pasó de 2,17 a 5,72 soles, y era cierto.
SIN_CARGA = 0.05
#: Variedad nueva → la que dejó de informarse en esa misma ciudad. Se unen si entre una y otra pasan como mucho estos días; pueden convivir.
RELEVOS = {"Tomate": "Tomate Marzano", "Aceite Clásico Botella 900 Ml": "Aceite Clásico Botella X 1L", "Limon Sutil Bolsa": "Limon Sutil Cajon",
           "Fideos Spaghetti/Tallarin": "Fideos Nicolini Tallarin", "Arveja Verde Blanca Serrana": "Arveja Verde Americana",
           "Platano Seda Congo": "Platano Seda (Selva)"}
ENTRE_UNA_Y_OTRA, DE_CADA_LADO, COINCIDEN = 60, 4, 30
#: Días que tarda cada ciudad en informar, medidos en dos lecturas, del 30 y del 31 de diciembre de 2026. Son un supuesto: la fuente no guarda versiones.
ATRASOS = {"010000": 10, "020000": 10, "030000": 10, "030201": 3, "040000": 3, "050000": 3, "060000": 8, "060401": 17, "060801": 3, "070000": 3, "080000": 10,
           "090000": 9, "100000": 13, "110000": 7, "120000": 7, "130000": 3, "140000": 3, "150000": 1, "160000": 7, "170000": 3, "180000": 8, "190000": 3,
           "200000": 8, "210000": 3, "211101": 10, "220000": 10, "230000": 3, "240000": 10, "250000": 8}
#: Desde 2027 nada se vuelve a pesar: valen las toneladas de 2025, para que la emergencia de 2026 no entre en los pesos, y la escala de 2026. Así un
#: pronóstico de diciembre y su resultado de enero se comparan sin tocar nada. Los mercados habituales de un año nuevo son los de 2026: con dos días
#: de enero no se sabe cuáles son.
PESOS_HASTA, ESCALA = 2025, 2026
#: Con cuántos días con precio del final de un año se empalma el siguiente: cerca de un mes, para que un día raro no mueva toda la serie.
EMPALME = 25
#: Nombres del SIEA que no son los del INEI.
OTRO_NOMBRE = {"prov-const-del-calla": "callao", "carlos-f-fitzcarrald": "carlos-fermin-fitzcarrald", "paucar-del-sar-sara": "paucar-del-sara-sara",
               "huaycabamba": "huacaybamba"}

#: Son pocas fechas y muchas filas.
_habil = lru_cache(maxsize=None)(habil)


class Carga(NamedTuple):
    dia: date
    mercado: str
    grupo: str
    variedad: str
    departamento: str
    provincia: str
    toneladas: float


class Precio(NamedTuple):
    dia: date
    mercado: str
    grupo: str
    variedad: str
    precio: float


# --- Los nombres -----------------------------------------------------------------------------------------------------------

def alimento(grupo: str, variedad: str) -> str:
    """El nombre del alimento en las series. Si la página lo define por variedad (cebolla de cabeza, zapallo macre), vale esa definición."""
    de_la_pagina = [(nombre, p) for nombre, p in ALIMENTOS.items() if p.grupo == grupo]
    for nombre, p in de_la_pagina:
        if variedad.startswith(p.variedad):
            return ficha(nombre)
    return f"{ficha(grupo)}-otras" if de_la_pagina else ficha(grupo)


def origen(departamento: str, provincia: str) -> str | None:
    """El código de la provincia. ``None`` si la carga viene de otro país o no se sabe de dónde."""
    dep, prov = (OTRO_NOMBRE.get(ficha(x), x) for x in (departamento, provincia))
    return codigo(dep, prov)


# --- Lo que entra a Lima -------------------------------------------------------------------------------------------------

class Ingreso:
    """Las cargas ya sumadas. ``hasta`` es el día en que se bajó: ese día está a medio informar y no entra."""

    def __init__(self, cargas: Iterable[Carga], hasta: date):
        self.informaron: dict[date, set[str]] = defaultdict(set)
        self.total: dict[tuple[str, date], float] = defaultdict(float)
        self.de: dict[tuple[str, str, date], float] = defaultdict(float)
        self.variedad: dict[tuple[str, str], dict[date, float]] = defaultdict(lambda: defaultdict(float))
        self.por_mercado: dict[tuple[str, int], dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for c in cargas:
            if c.dia < hasta:
                self._suma(c)
        self._habituales = {clave: {m for m, t in sus.items() if t >= HABITUAL * sum(sus.values())} for clave, sus in self.por_mercado.items()}
        self._principal = {clave: max(sorted(sus), key=sus.__getitem__) for clave, sus in self.por_mercado.items()}
        self.alimentos = sorted({que for que, _ in self.total})

    def _suma(self, c: Carga) -> None:
        que, donde = alimento(c.grupo, c.variedad), origen(c.departamento, c.provincia)
        self.informaron[c.dia].add(c.mercado)
        self.total[que, c.dia] += c.toneladas
        self.variedad[que, ficha(c.variedad)][c.dia] += c.toneladas
        self.por_mercado[que, c.dia.year][c.mercado] += c.toneladas
        for lugar in (donde[:2], donde) if donde else ():
            self.de[que, lugar, c.dia] += c.toneladas

    def habituales(self, que: str, anio: int) -> set[str]:
        return self._habituales.get((que, min(anio, ESCALA)), set())

    def dias(self, que: str) -> list[date]:
        """Los días en que informaron todos los mercados habituales del alimento. En los demás no se sabe cuánto entró."""
        return [d for d in sorted(self.informaron) if (suyos := self.habituales(que, d.year)) and suyos <= self.informaron[d]]

    def origenes(self, que: str) -> list[str]:
        """Las provincias y departamentos que pesan en ese alimento. Una provincia que pesa trae también a su departamento."""
        suma: dict[str, float] = defaultdict(float)
        for (alim, lugar, _), t in self.de.items():
            if alim == que:
                suma[lugar] += t
        todo = sum(t for (alim, _), t in self.total.items() if alim == que)
        return sorted(lugar for lugar, t in suma.items() if t >= PARTE * todo)

    def abrio_el_principal(self, que: str, dia: date) -> bool:
        """Si informó el mercado por el que más entra ese alimento. Sin él, el precio de ese día no tiene de dónde salir."""
        suyos = self._principal.get((que, min(dia.year, ESCALA)))
        return suyos is None or suyos in self.informaron[dia]

    def flojos(self, que: str) -> set[int]:
        """Los días de la semana en que casi no entra ese alimento (lunes es 0)."""
        base = {d: self.total.get((que, d), 0.0) for d in self.dias(que) if BASE[0] <= d <= BASE[1]}
        usual = median(base.values()) if base else 0.0
        return {w for w in range(7) if usual and median([t for d, t in base.items() if d.weekday() == w] or [usual]) < SIN_CARGA * usual}


def ingresos(suma: Ingreso) -> Iterator[Fila]:
    for que in suma.alimentos:
        for d in suma.dias(que):
            yield Fila(f"ingreso.{que}", LIMA_MAYOR, d, suma.total.get((que, d), 0.0), _habil(d, ATRASO))


def ingresos_por_variedad(suma: Ingreso) -> Iterator[Fila]:
    """Solo de los alimentos de la página que juntan varias: con esto se pesa el precio de cada una."""
    de_la_pagina = {ficha(nombre) for nombre in ALIMENTOS}
    cuantas = Counter(que for que, _ in suma.variedad)
    for (que, v), sus in suma.variedad.items():
        for d in suma.dias(que) if que in de_la_pagina and cuantas[que] > 1 else ():
            yield Fila(f"ingreso.{que}.{v}", LIMA_MAYOR, d, sus.get(d, 0.0), _habil(d, ATRASO))


def origenes(suma: Ingreso) -> Iterator[Fila]:
    """Las toneladas por provincia y por departamento, y en ``.resto`` lo que falta para llegar al total: así las partes siempre lo suman."""
    for que in suma.alimentos:
        dias, lugares = suma.dias(que), suma.origenes(que)
        for d in dias:
            hoy = {lugar: suma.de.get((que, lugar, d), 0.0) for lugar in lugares}
            for lugar, t in hoy.items():
                yield Fila(f"origen.{que}", lugar, d, t, _habil(d, ATRASO))
            for lugar, t in _restos(hoy, suma.total.get((que, d), 0.0)):
                yield Fila(f"origen.{que}.resto", lugar, d, t, _habil(d, ATRASO))


def _restos(hoy: dict[str, float], total: float) -> Iterator[tuple[str, float]]:
    """De cada departamento, lo que mandaron sus provincias pequeñas; y en el país, los departamentos pequeños, otros países y lo de origen
    desconocido."""
    yield PAIS, _sin_polvo(total - sum(t for lugar, t in hoy.items() if len(lugar) == 2))
    for dep in (x for x in hoy if len(x) == 2):
        yield dep, _sin_polvo(hoy[dep] - sum(t for lugar, t in hoy.items() if len(lugar) == 4 and lugar[:2] == dep))


def _sin_polvo(t: float) -> float:
    """Una resta de decimales deja restos como 1e-13. Menos de un kilo es cero."""
    return t if t >= 0.001 else 0.0


# --- Los precios ---------------------------------------------------------------------------------------------------------

def _limpio(p: Precio) -> bool:
    return CREIBLE[0] < p.precio < CREIBLE[1]


def dias_copiados(precios: list[Precio]) -> set[tuple[str, date]]:
    """(mercado, día) en que casi todos los precios repiten los de la víspera."""
    por_dia: dict[tuple[str, date], dict[str, float]] = defaultdict(dict)
    for p in precios:
        por_dia[p.mercado, p.dia][p.variedad] = p.precio
    salen = set()
    for (mercado, d), hoy in por_dia.items():
        ayer = por_dia.get((mercado, date.fromordinal(d.toordinal() - 1)), {})
        juntos = [v for v in hoy if v in ayer]
        if len(juntos) >= COMPARA and sum(hoy[v] == ayer[v] for v in juntos) >= COPIA * len(juntos):
            salen.add((mercado, d))
    return salen


def dias_sin_mercado(que: str, dias: dict[date, dict[str, float]], suma: Ingreso) -> set[date]:
    """Los días en que casi no entra ese alimento y todos sus precios repiten los de la víspera."""
    flojos = suma.flojos(que)
    salen = set()
    for d, hoy in dias.items():
        ayer = dias.get(d - timedelta(days=1), {}) if d.weekday() in flojos else {}
        if any(v in ayer for v in hoy) and all(ayer.get(v, p) == p for v, p in hoy.items()):
            salen.add(d)
    return salen


def _relativo(hoy: dict[str, float], normal: dict[str, float], pesos: dict[str, float]) -> float | None:
    """Cuánto está hoy el alimento sobre lo normal de sus variedades, en logaritmo. ``None`` si las que hay pesan poco."""
    suyas = [v for v in hoy if v in normal and pesos.get(v)]
    peso = sum(pesos[v] for v in suyas)
    if not peso or peso < PESO_MINIMO * sum(pesos[v] for v in normal if pesos.get(v)):
        return None
    return sum(pesos[v] * (math.log(hoy[v]) - normal[v]) for v in suyas) / peso


def _normales(dias: Iterable[dict[str, float]]) -> dict[str, float]:
    """El logaritmo medio de cada variedad que tuvo precio en ``PRESENTE`` de los días o más."""
    dias, logs = list(dias), defaultdict(list)
    for hoy in dias:
        for v, p in hoy.items():
            logs[v].append(math.log(p))
    return {v: fmean(x) for v, x in logs.items() if len(x) >= PRESENTE * len(dias)}


def _nivel(normal: dict[str, float], pesos: dict[str, float]) -> float:
    return sum(pesos.get(v, 0.0) * n for v, n in normal.items()) / sum(pesos.get(v, 0.0) for v in normal)


def canasta(dias: dict[date, dict[str, float]]) -> dict[date, float]:
    """Un solo precio por día para un alimento en una ciudad, sin que lo mueva qué variedades se informaron.

    Cada variedad se compara con su propio promedio de la base (``BASE``), se promedian esos cambios, todos con el mismo peso, y se vuelve a
    soles. Es el índice de relativos de largo plazo del manual del IPC del FMI (cap. 8): una variedad que falta un día no mueve a las demás."""
    normal = _normales(hoy for d, hoy in dias.items() if BASE[0] <= d <= BASE[1])
    if not normal:
        return {}
    pesos = dict.fromkeys(normal, 1.0)
    nivel = _nivel(normal, pesos)
    return {d: math.exp(nivel + x) for d, hoy in dias.items() if (x := _relativo(hoy, normal, pesos)) is not None}


def _pesos(con_precio: set[str], entro: dict[str, float]) -> dict[str, float]:
    if sum(entro.get(v, 0.0) for v in con_precio) >= PESO_MINIMO * sum(entro.values()) > 0:
        return {v: entro[v] for v in con_precio if entro.get(v)}
    return dict.fromkeys(con_precio, 1.0)


def pesos_por_anio(dias: dict[date, dict[str, float]], cargas: Iterable[Carga]) -> dict[int, dict[str, float]]:
    """Las toneladas de cada variedad con precio ese año, por año. Si las variedades con precio no son ni la mitad de lo que entró, los nombres de los
    dos cuadros no se corresponden (el aceite entra como «Aceite Vegetal» y se cotiza por marca) y pesan todas igual."""
    con_precio: dict[int, set[str]] = defaultdict(set)
    for d, hoy in dias.items():
        con_precio[d.year].update(hoy)
    entro: dict[int, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for c in cargas:
        entro[c.dia.year][c.variedad] += c.toneladas
    return {anio: _pesos(suyas, dict(entro[anio])) for anio, suyas in con_precio.items()}


class Tramo(NamedTuple):
    """Un año de la serie encadenada: con qué se compara cada variedad y cuánto pesa."""
    normal: dict[str, float]
    pesos: dict[str, float]


def _al_empezar(anio: int, dias: dict[date, dict[str, float]]) -> set[str]:
    """Las variedades informadas en los primeros ``EMPALME`` días del año. Uno que recién empieza se completa con los últimos del anterior: si no, la
    variedad que falte el 2 de enero saldría de la canasta, y volvería a entrar el 3."""
    antes, hay = (sorted(d for d in dias if d.year == a) for a in (anio - 1, anio))
    return {v for d in (hay[:EMPALME] if len(hay) >= EMPALME else (antes + hay)[-EMPALME:]) for v in dias[d]}


def _tramo(anio: int, dias: dict[date, dict[str, float]], toneladas: dict[int, dict[str, float]]) -> Tramo | None:
    """El de un año usa lo que pasó el anterior, que ya se sabía, y nunca uno después de ``PESOS_HASTA``. El primero usa el suyo. Una variedad que ya no se
    informa al empezar el año no entra: su peso se reparte entre las que quedan."""
    de = min(max(anio - 1, DESDE.year), PESOS_HASTA)
    normal, pesos = _normales(hoy for d, hoy in dias.items() if d.year == de), toneladas.get(de, {})
    siguen = _al_empezar(anio, dias)
    normal = {v: n for v, n in normal.items() if pesos.get(v) and v in siguen}
    return Tramo(normal, {v: pesos[v] for v in normal}) if normal else None


def _empalme(viejo: Tramo, nuevo: Tramo, dias: dict[date, dict[str, float]], anio: int) -> float | None:
    """Lo que hay que sumarle al tramo nuevo para que siga donde quedó el viejo: la diferencia media en los últimos días del año anterior."""
    dobles = [(a, b) for d in sorted(dias) if d.year == anio - 1
              and (a := _relativo(dias[d], *viejo)) is not None and (b := _relativo(dias[d], *nuevo)) is not None][-EMPALME:]
    return fmean(a - b for a, b in dobles) if dobles else None


def _tramos(dias: dict[date, dict[str, float]], toneladas: dict[int, dict[str, float]]) -> tuple[dict[int, Tramo], dict[int, float]]:
    """Los años que se pueden empalmar hasta hoy, y cuánto hay que sumarle a cada uno. Un año sin con qué empalmar deja fuera lo de antes."""
    tramos, suma = {}, {}
    for anio in sorted({d.year for d in dias}):
        nuevo = _tramo(anio, dias, toneladas)
        if nuevo is None:
            continue
        salto = _empalme(tramos[anio - 1], nuevo, dias, anio) if anio - 1 in tramos else None
        if salto is None:
            tramos, suma = {}, {}
        tramos[anio], suma[anio] = nuevo, suma.get(anio - 1, 0.0) + (salto or 0.0)
    return tramos, suma


def encadenada(dias: dict[date, dict[str, float]], toneladas: dict[int, dict[str, float]]) -> dict[date, float]:
    """El precio de un alimento en Lima, con pesos que siguen lo que entra: cada año, las toneladas por variedad del año anterior, y desde 2027 las de
    ``PESOS_HASTA``.

    Los años se empalman por sus últimos días juntos, así el cambio de pesos no hace un salto, y todo queda en la escala de ``ESCALA`` o del último año
    si aún no llega: ese está en soles por kilo y los demás conservan sus cambios, no su nivel."""
    tramos, suma = _tramos(dias, toneladas)
    if not tramos:
        return {}
    ultimo = ESCALA if ESCALA in tramos else max(tramos)
    nivel = _nivel(*tramos[ultimo]) - suma[ultimo]
    return {d: math.exp(nivel + suma[d.year] + x) for d, hoy in dias.items() if d.year in tramos and (x := _relativo(hoy, *tramos[d.year])) is not None}


def _un_mercado(precios: list[Precio]) -> dict[str, str]:
    """El mercado con más días de cada variedad: mezclar dos movería el precio sin que cambie en ninguno."""
    veces: dict[str, Counter] = defaultdict(Counter)
    for p in precios:
        veces[p.variedad][p.mercado] += 1
    return {v: max(sorted(c), key=c.__getitem__) for v, c in veces.items()}


def _por_alimento(precios: list[Precio]) -> dict[str, dict[date, dict[str, float]]]:
    """Alimento → día → variedad → precio, de un solo mercado por variedad y sin los días copiados."""
    copiados, mercado = dias_copiados(precios), _un_mercado(precios)
    salen: dict[str, dict[date, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
    for p in precios:
        if p.mercado == mercado[p.variedad] and (p.mercado, p.dia) not in copiados:
            salen[alimento(p.grupo, p.variedad)][p.dia][p.variedad] = p.precio
    return salen


def precios_de_lima(crudos: Iterable[Precio], cargas: Iterable[Carga], hasta: date) -> Iterator[Fila]:
    precios, cargas = [p for p in crudos if DESDE <= p.dia < hasta and _limpio(p)], list(cargas)
    suma = Ingreso(cargas, hasta)
    cargas_de: dict[str, list[Carga]] = defaultdict(list)
    for c in cargas:
        cargas_de[alimento(c.grupo, c.variedad)].append(c)
    for que, dias in _por_alimento(precios).items():
        cerrados = dias_sin_mercado(que, dias, suma)
        abiertos = {d: hoy for d, hoy in dias.items() if d not in cerrados and suma.abrio_el_principal(que, d)}
        junta = encadenada(abiertos, pesos_por_anio(abiertos, cargas_de[que]))
        yield from _series(f"precio-mayor.{que}", LIMA_MAYOR, abiertos, junta, lambda d: _habil(d, 1))


def _series(serie: str, lugar: str, dias: dict, junta: dict[date, float], publicado: Callable[[date], date]) -> Iterator[Fila]:
    """La del alimento, que ya viene junta, y si tiene más de una variedad, la de cada una con el nombre con que la informó la fuente."""
    for d, p in junta.items():
        yield Fila(serie, lugar, d, p, publicado(d))
    variedades = {v for d in dias.values() for v in d}
    for d, hoy in dias.items() if len(variedades) > 1 else ():
        for v, p in hoy.items():
            yield Fila(f"{serie}.{ficha(v)}", lugar, d, p, publicado(d))


Dias = dict[date, dict[str, float]]


def _de_ciudades(crudos: Iterable[Precio], hasta: date) -> dict[tuple[str, str], Dias]:
    """(mercado, alimento) → día → variedad → precio. Solo los alimentos de la página."""
    juntos: dict[tuple[str, str], dict[date, dict[str, list[float]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    grupos = {p.grupo for p in ALIMENTOS.values()}
    for p in crudos:
        if p.grupo in grupos and DESDE <= p.dia < hasta and _limpio(p):
            juntos[p.mercado, alimento(p.grupo, p.variedad)][p.dia][p.variedad].append(p.precio)
    return {clave: {d: {v: fmean(x) for v, x in hoy.items()} for d, hoy in dias.items()} for clave, dias in juntos.items()}


def precios_de_ciudades(crudos: Iterable[Precio], hasta: date) -> Iterator[Fila]:
    """``mercado`` llega como «región/tipo»."""
    medias, por_tipo = _de_ciudades(crudos, hasta), defaultdict(list)
    for (mercado, _), dias in medias.items():
        por_tipo[mercado.split("/")[1]].append(dias)
    saltos = {tipo: saltos_de_relevo(ciudades) for tipo, ciudades in por_tipo.items()}
    for (mercado, que), dias in medias.items():
        region, tipo = mercado.split("/")
        serie = "precio-consumidor" if NIVEL[int(tipo)] == MINORISTA else "precio-mayor"
        atraso = timedelta(days=ATRASOS.get(region, max(ATRASOS.values())))
        yield from _series(f"{serie}.{que}", lugar_de_region(region), dias, canasta(releva(dias, saltos[tipo])), lambda d, a=atraso: d + a)


def _cambio(dias: dict[date, dict[str, float]], nueva: str) -> float | None:
    """Cuánto cambió el precio, en logaritmo, cuando ``nueva`` tomó el lugar de la anterior en una ciudad. ``None`` si ahí no hubo relevo:
    la nueva ya estaba en la base, y pesa por sí misma, o empezó mucho después de que la otra se dejó de informar."""
    antes, despues = (sorted((d, hoy[v]) for d, hoy in dias.items() if v in hoy) for v in (RELEVOS[nueva], nueva))
    if not antes or not despues or despues[0][0] <= BASE[1] or (despues[0][0] - antes[-1][0]).days > ENTRE_UNA_Y_OTRA:
        return None
    return fmean(math.log(p) for _, p in despues[:DE_CADA_LADO]) - fmean(math.log(p) for _, p in antes[-DE_CADA_LADO:])


def saltos_de_relevo(ciudades: Iterable[dict[date, dict[str, float]]]) -> dict[str, float]:
    """Cuánto más o menos cuesta cada variedad que la que reemplazó, en logaritmo. Esa diferencia se descuenta; lo demás sí es precio.

    Se mide donde las dos se informaron el mismo día. Si casi no coincidieron, vale el cambio típico al pasar de una a otra, entre ciudades."""
    juntas, cambios = defaultdict(list), defaultdict(list)
    for dias in ciudades:
        for nueva, vieja in RELEVOS.items():
            juntas[nueva] += [math.log(hoy[nueva] / hoy[vieja]) for hoy in dias.values() if nueva in hoy and vieja in hoy]
            if (cambio := _cambio(dias, nueva)) is not None:
                cambios[nueva].append(cambio)
    return {nueva: median(juntas[nueva] if len(juntas[nueva]) >= COINCIDEN else x) for nueva, x in cambios.items()}


def releva(dias: dict[date, dict[str, float]], saltos: dict[str, float]) -> dict[date, dict[str, float]]:
    """Los mismos precios con cada variedad nueva puesta en el lugar de la que reemplazó en esa ciudad, los días en que la anterior ya no está."""
    vale = {nueva: saltos[nueva] for nueva in saltos if _cambio(dias, nueva) is not None}
    salen = {}
    for d, hoy in dias.items():
        toman = {RELEVOS[n]: hoy[n] / math.exp(salto) for n, salto in vale.items() if n in hoy and RELEVOS[n] not in hoy}
        salen[d] = {**{v: p for v, p in hoy.items() if RELEVOS.get(v) not in toman}, **toman}
    return salen


def lugar_de_region(region: str) -> str:
    """«120000» es la ciudad principal de Junín (``12``); «030201», Andahuaylas (``0302``)."""
    return region[:2] if region.endswith("0000") else region[:4]


# --- Lo que se pide ------------------------------------------------------------------------------------------------------

def cargas(filas: Iterable[list]) -> Iterator[Carga]:
    """Las filas de ``INGRESO_LIMA`` con los campos de ``CAMPOS``."""
    for dia, mercado, grupo, variedad, dep, prov, t in filas:
        if t is not None and float(t) >= 0:
            yield Carga(dia, mercado, grupo, variedad, dep, prov, float(t))


def precios(filas: Iterable[list]) -> Iterator[Precio]:
    """Las de ``PRECIOS_LIMA`` y ``CIUDADES``, con los envases promediados. Una sin mercado no dice de dónde es el precio y no entra; un precio de 0 es
    un casillero vacío. Las de un mismo día tienen que venir juntas en la misma llamada."""
    envases: dict[tuple, list[float]] = defaultdict(list)
    for dia, *lugar, grupo, variedad, _, p in filas:
        if p and float(p) > 0 and None not in lugar:
            envases[dia, "/".join(str(x) for x in lugar), grupo, variedad].append(float(p))
    yield from (Precio(*de, fmean(p)) for de, p in envases.items())
