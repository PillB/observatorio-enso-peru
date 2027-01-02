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

from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
from itertools import takewhile
from statistics import fmean, median
from typing import Callable, Iterable, Iterator, NamedTuple

from ..tablero.alimentos_siea import ALIMENTOS, CIUDADES, INGRESO_LIMA, NIVEL, PRECIOS_LIMA
from ..tablero.alimentos_diario import CREIBLE, MINORISTA
from ..tablero.ext_ritmo import habil
from .datos_canasta import BASE, DESDE, ESCALA, Canasta, Dias, de_base, en_soles, encadenada, pesos_por_anio, saltos_de_relevo
from .datos_base import LIMA_MAYOR, PAIS, Fila, codigo, ficha

#: tabla → (campo de la fecha, los demás en orden, el número, cómo se resume: 0 suma, 1 promedia)
CAMPOS = {INGRESO_LIMA: ("Fecha", ("TXT_NOMBRE", "TXT_DSCGENERO", "TXT_DSCVARIEDAD", "DEPARTAMENTO", "DSC_UBIGEO"), "TONELADAS", 0),
          PRECIOS_LIMA: ("Fecha", ("COD_MERCADO_MAYO", "TXT_DSCGENERO", "TXT_DSCVARIEDAD", "COD_ENVASE"), "PRECIO_KG", 1),
          CIUDADES: ("FECHA", ("COD_REGION", "COD_TIPOMCDO", "TXT_DSCGENERO", "TXT_DSCVARIEDAD", "COD_ENVASE"), "PRECIO_KG", 1)}
#: Días hábiles hasta que se puede leer. El 31 de diciembre de 2026, a las 16:00, Santa Anita y Plátanos iban un día detrás de los otros tres.
ATRASO = 2
#: Un mercado es de los habituales de un alimento si ese año le entró por él esta parte o más.
HABITUAL = 0.05
#: Una provincia sale como origen si mandó esta parte o más de todo lo que entró de ese alimento.
PARTE = 0.005
#: Con esta parte de los precios de un mercado iguales a los de la víspera, y tres o más que comparar, ese día nadie los tomó.
COPIA, COMPARA = 0.95, 3
#: Un día de la semana no tiene mercado si entra menos de esta parte de lo usual. Ese día el precio sale solo si cambió: si repite el de la
#: víspera, nadie lo tomó. No se quita siempre, porque el miércoles 30 de diciembre de 2026 el limón pasó de 2,17 a 5,72 soles, y era cierto.
SIN_CARGA = 0.05
#: Un alimento entra a diario si vino en esta parte de los días del último año: los frescos, el arroz y el azúcar; no los fideos ni las menestras.
A_DIARIO = 0.95
#: Días que tarda cada ciudad en informar, medidos en dos lecturas, del 30 y del 31 de diciembre de 2026. Son un supuesto: la fuente no guarda versiones.
ATRASOS = {"010000": 10, "020000": 10, "030000": 10, "030201": 3, "040000": 3, "050000": 3, "060000": 8, "060401": 17, "060801": 3, "070000": 3, "080000": 10,
           "090000": 9, "100000": 13, "110000": 7, "120000": 7, "130000": 3, "140000": 3, "150000": 1, "160000": 7, "170000": 3, "180000": 8, "190000": 3,
           "200000": 8, "210000": 3, "211101": 10, "220000": 10, "230000": 3, "240000": 10, "250000": 8}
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

class Habito(NamedTuple):
    """Cómo suele llegar un alimento a Lima. Sale de toda la historia: con unas semanas no se ve."""
    mercados: dict[int, set[str]]  # año → por dónde suele entrar
    principal: dict[int, str]
    flojos: set[int]
    origenes: list[str]
    variedades: list[str]
    diario: bool  # si entró casi todos los días del último año


class Ingreso:
    """Las cargas ya sumadas. ``hasta`` es el día en que se bajó: ese día está a medio informar y no entra. Con ``habitos``, los de la historia, las cargas
    pueden ser solo las últimas semanas."""

    def __init__(self, cargas: Iterable[Carga], hasta: date, habitos: dict[str, Habito] | None = None):
        self.informaron: dict[date, set[str]] = defaultdict(set)
        self.total: dict[tuple[str, date], float] = defaultdict(float)
        self.de: dict[tuple[str, str, date], float] = defaultdict(float)
        self.variedad: dict[tuple[str, str], dict[date, float]] = defaultdict(lambda: defaultdict(float))
        self.por_mercado: dict[tuple[str, int], dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for c in cargas:
            if c.dia < hasta:
                self._suma(c)
        self.habitos = habitos or {}
        for que in [] if habitos else sorted({que for que, _ in self.total}):
            self.habitos[que] = self._habito(que)

    def _suma(self, c: Carga) -> None:
        que, donde = alimento(c.grupo, c.variedad), origen(c.departamento, c.provincia)
        if c.toneladas:  # un mercado que solo trae ceros no informó
            self.informaron[c.dia].add(c.mercado)
        self.total[que, c.dia] += c.toneladas
        self.variedad[que, ficha(c.variedad)][c.dia] += c.toneladas
        self.por_mercado[que, c.dia.year][c.mercado] += c.toneladas
        for lugar in (donde[:2], donde) if donde else ():
            self.de[que, lugar, c.dia] += c.toneladas

    def _habito(self, que: str) -> Habito:
        por_anio = {anio: sus for (alim, anio), sus in self.por_mercado.items() if alim == que}
        mercados = {anio: {m for m, t in sus.items() if t >= HABITUAL * sum(sus.values())} for anio, sus in por_anio.items()}
        principal = {anio: max(sorted(sus), key=sus.__getitem__) for anio, sus in por_anio.items()}
        return Habito(mercados, principal, self._flojos(que, mercados), self._origenes(que), [v for alim, v in self.variedad if alim == que],
                      self._a_diario(que, mercados))

    def _a_diario(self, que: str, mercados: dict[int, set[str]]) -> bool:
        ultimos = [self.total.get((que, d), 0.0) > 0 for d in self._dias(mercados)[-365:]]
        return bool(ultimos) and fmean(ultimos) >= A_DIARIO

    def _dias(self, mercados: dict[int, set[str]]) -> list[date]:
        return [d for d in sorted(self.informaron) if (suyos := mercados.get(min(d.year, ESCALA))) and suyos <= self.informaron[d]]

    def dias(self, que: str) -> list[date]:
        """Los días en que informaron todos los mercados habituales del alimento. En los demás no se sabe cuánto entró.

        Si de uno que entra a diario no vino nada en los últimos días, tampoco se sabe: pudo cambiar de nombre en la fuente. Es un cero cuando vuelve."""
        dias = self._dias(self.habitos[que].mercados)
        return dias[:len(dias) - self.callado(que)]

    def callado(self, que: str) -> int:
        """Cuántos días lleva sin venir un alimento que entra a diario, con todos sus mercados informando."""
        dias = self._dias(self.habitos[que].mercados) if self.habitos[que].diario else []
        return len(list(takewhile(lambda d: not self.total.get((que, d)), reversed(dias))))

    def _origenes(self, que: str) -> list[str]:
        """Las provincias y departamentos que pesan en ese alimento. Una provincia que pesa trae también a su departamento."""
        suma: dict[str, float] = defaultdict(float)
        for (alim, lugar, _), t in self.de.items():
            if alim == que:
                suma[lugar] += t
        todo = sum(t for (alim, _), t in self.total.items() if alim == que)
        return sorted(lugar for lugar, t in suma.items() if t >= PARTE * todo)

    def abrio_el_principal(self, que: str, dia: date) -> bool:
        """Si informó el mercado por el que más entra ese alimento. Sin él, el precio de ese día no tiene de dónde salir."""
        suyos = self.habitos[que].principal.get(min(dia.year, ESCALA)) if que in self.habitos else None
        return suyos is None or suyos in self.informaron[dia]

    def _flojos(self, que: str, mercados: dict[int, set[str]]) -> set[int]:
        """Los días de la semana en que casi no entra ese alimento (lunes es 0)."""
        base = {d: self.total.get((que, d), 0.0) for d in self._dias(mercados) if BASE[0] <= d <= BASE[1]}
        usual = median(base.values()) if base else 0.0
        return {w for w in range(7) if usual and median([t for d, t in base.items() if d.weekday() == w] or [usual]) < SIN_CARGA * usual}


def ingresos(suma: Ingreso) -> Iterator[Fila]:
    for que in suma.habitos:
        for d in suma.dias(que):
            yield Fila(f"ingreso.{que}", LIMA_MAYOR, d, suma.total.get((que, d), 0.0), _habil(d, ATRASO))


def ingresos_por_variedad(suma: Ingreso) -> Iterator[Fila]:
    """Solo de los alimentos de la página que juntan varias: con esto se pesa el precio de cada una."""
    de_la_pagina = {ficha(nombre) for nombre in ALIMENTOS}
    for que, habito in suma.habitos.items():
        for v in habito.variedades if que in de_la_pagina and len(habito.variedades) > 1 else ():
            sus = suma.variedad.get((que, v), {})
            yield from (Fila(f"ingreso.{que}.{v}", LIMA_MAYOR, d, sus.get(d, 0.0), _habil(d, ATRASO)) for d in suma.dias(que))


def origenes(suma: Ingreso) -> Iterator[Fila]:
    """Las toneladas por provincia y por departamento, y en ``.resto`` lo que falta para llegar al total: así las partes siempre lo suman."""
    for que, habito in suma.habitos.items():
        dias, lugares = suma.dias(que), habito.origenes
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
    flojos = suma.habitos[que].flojos if que in suma.habitos else set()
    salen = set()
    for d, hoy in dias.items():
        ayer = dias.get(d - timedelta(days=1), {}) if d.weekday() in flojos else {}
        if any(v in ayer for v in hoy) and all(ayer.get(v, p) == p for v, p in hoy.items()):
            salen.add(d)
    return salen


def un_mercado(precios: list[Precio]) -> dict[str, str]:
    """El mercado con más días de cada variedad: mezclar dos movería el precio sin que cambie en ninguno."""
    veces: dict[str, Counter] = defaultdict(Counter)
    for p in precios:
        veces[p.variedad][p.mercado] += 1
    return {v: max(sorted(c), key=c.__getitem__) for v, c in veces.items()}


def de_lima(crudos: Iterable[Precio], hasta: date) -> list[Precio]:
    return [p for p in crudos if DESDE <= p.dia < hasta and _limpio(p)]


def abiertos_de_lima(precios: list[Precio], suma: Ingreso, mercado: dict[str, str]) -> dict[str, Dias]:
    """Alimento → día → variedad → precio, de un solo mercado por variedad, sin los días copiados ni los días sin mercado."""
    copiados = dias_copiados(precios)
    juntos: dict[str, Dias] = defaultdict(lambda: defaultdict(dict))
    for p in precios:
        if p.mercado == mercado.get(p.variedad) and (p.mercado, p.dia) not in copiados:
            juntos[alimento(p.grupo, p.variedad)][p.dia][p.variedad] = p.precio
    salen = {}
    for que, dias in juntos.items():
        cerrados = dias_sin_mercado(que, dias, suma)
        salen[que] = {d: hoy for d, hoy in dias.items() if d not in cerrados and suma.abrio_el_principal(que, d)}
    return salen


def canastas_de_lima(abiertos: dict[str, Dias], cargas: Iterable[Carga]) -> dict[str, Canasta]:
    entro: dict[str, dict[int, dict[str, float]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    for c in cargas:
        entro[alimento(c.grupo, c.variedad)][c.dia.year][c.variedad] += c.toneladas
    return {que: encadenada(dias, pesos_por_anio(dias, entro[que])) for que, dias in abiertos.items()}


def con_varias(precios: dict) -> set:
    """Los que alguna vez tuvieron precio de más de una variedad: solo de esos sale también la de cada una."""
    return {clave for clave, dias in precios.items() if len({v for hoy in dias.values() for v in hoy}) > 1}


def precios_de_lima(abiertos: dict[str, Dias], canastas: dict[str, Canasta], varias: set[str]) -> Iterator[Fila]:
    for que, dias in abiertos.items():
        yield from _series(f"precio-mayor.{que}", LIMA_MAYOR, dias, en_soles(dias, canastas[que]), que in varias, lambda d: _habil(d, 1))


def _series(serie: str, lugar: str, dias: Dias, junta: dict[date, float], varias: bool, publicado: Callable[[date], date]) -> Iterator[Fila]:
    """La del alimento, que ya viene junta, y si tiene más de una variedad, la de cada una con el nombre con que la informó la fuente."""
    for d, p in junta.items():
        yield Fila(serie, lugar, d, p, publicado(d))
    for d, hoy in dias.items() if varias else ():
        for v, p in hoy.items():
            yield Fila(f"{serie}.{ficha(v)}", lugar, d, p, publicado(d))


def de_ciudades(crudos: Iterable[Precio], hasta: date) -> dict[tuple[str, str], Dias]:
    """(mercado, alimento) → día → variedad → precio. Solo los alimentos de la página."""
    juntos: dict[tuple[str, str], dict[date, dict[str, list[float]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    grupos = {p.grupo for p in ALIMENTOS.values()}
    for p in crudos:
        if p.grupo in grupos and DESDE <= p.dia < hasta and _limpio(p):
            juntos[p.mercado, alimento(p.grupo, p.variedad)][p.dia][p.variedad].append(p.precio)
    return {clave: {d: {v: fmean(x) for v, x in hoy.items()} for d, hoy in dias.items()} for clave, dias in juntos.items()}


def canastas_de_ciudades(medias: dict[tuple[str, str], Dias]) -> dict[tuple[str, str], Canasta]:
    """``mercado`` llega como «región/tipo». Cuánto cuesta de más una variedad que reemplazó a otra se mide entre ciudades, aparte en cada tipo."""
    por_tipo: dict[str, list[Dias]] = defaultdict(list)
    for (mercado, _), dias in medias.items():
        por_tipo[mercado.split("/")[1]].append(dias)
    saltos = {tipo: saltos_de_relevo(ciudades) for tipo, ciudades in por_tipo.items()}
    return {(mercado, que): de_base(dias, saltos[mercado.split("/")[1]]) for (mercado, que), dias in medias.items()}


def precios_de_ciudades(medias: dict[tuple[str, str], Dias], canastas: dict[tuple[str, str], Canasta], varias: set[tuple[str, str]]) -> Iterator[Fila]:
    for (mercado, que), dias in medias.items():
        region, tipo = mercado.split("/")
        serie = "precio-consumidor" if NIVEL[int(tipo)] == MINORISTA else "precio-mayor"
        atraso = ATRASOS.get(region, max(ATRASOS.values())) - 1
        yield from _series(f"{serie}.{que}", lugar_de_region(region), dias, en_soles(dias, canastas[mercado, que]), (mercado, que) in varias,
                           lambda d, a=atraso: _habil(d + timedelta(days=a), 1))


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


def sin_copias(cargas: Iterable[Carga]) -> list[Carga]:
    """Sin los días en que un mercado repitió, carga por carga, lo de la víspera: ese día no informó. En ocho años no pasó ninguna vez; si pasa, es la fuente."""
    por_dia: dict[tuple[str, date], list[Carga]] = defaultdict(list)
    for c in cargas:
        por_dia[c.mercado, c.dia].append(c)
    lo_de = {clave: {c[2:] for c in suyas} for clave, suyas in por_dia.items() if len(suyas) >= COMPARA}
    return [c for (mercado, d), suyas in por_dia.items() if (mercado, d) not in lo_de or lo_de[mercado, d] != lo_de.get((mercado, d - timedelta(days=1))) for c in suyas]


# --- Todo junto ------------------------------------------------------------------------------------------------------------

class Fijo(NamedTuple):
    """Lo que las cuentas necesitan de toda la historia. Con esto y las últimas semanas salen las mismas cifras que con los ocho años."""
    habitos: dict[str, Habito]
    mercado: dict[str, str]
    lima: dict[str, Canasta]
    varias_lima: set[str]
    ciudades: dict[tuple[str, str], Canasta]
    varias_ciudades: set[tuple[str, str]]


class Leido(NamedTuple):
    """Las filas de los tres cuadros, ya leídas."""
    abasto: Iterable[Carga]
    lima: Iterable[Precio]
    ciudades: Iterable[Precio]


def series(leido: Leido, hasta: date, fijo: Fijo | None = None) -> tuple[Fijo, dict[str, Iterator[Fila]]]:
    """Los cinco archivos. ``hasta``: el día de la última lectura, que está a medio informar y no entra. Sin ``fijo``, las filas tienen que ser toda la
    historia, y de ahí sale. Con ``fijo``, lo que la historia no conoce no entra en las cuentas: lo avisa ``datos_diario``."""
    cargas, precios = sin_copias(leido.abasto), de_lima(leido.lima, hasta)
    suma, medias = Ingreso(cargas, hasta, fijo.habitos if fijo else None), de_ciudades(leido.ciudades, hasta)
    mercado = fijo.mercado if fijo else un_mercado(precios)
    abiertos = abiertos_de_lima(precios, suma, mercado)
    fijo = fijo or Fijo(suma.habitos, mercado, canastas_de_lima(abiertos, cargas), con_varias(abiertos), canastas_de_ciudades(medias), con_varias(medias))
    return fijo, {
        "siea-ingreso": ingresos(suma), "siea-ingreso-variedad": ingresos_por_variedad(suma), "siea-origen": origenes(suma),
        "siea-precio-lima": precios_de_lima({que: d for que, d in abiertos.items() if que in fijo.lima}, fijo.lima, fijo.varias_lima),
        "siea-precio-ciudad": precios_de_ciudades({c: d for c, d in medias.items() if c in fijo.ciudades}, fijo.ciudades, fijo.varias_ciudades)}
