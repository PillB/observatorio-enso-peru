"""Las reglas para aceptar un pronóstico o un efecto de «Interrelación», escritas antes de ver ningún resultado.

Quien valida no hace los modelos: trata de tumbarlos. Aquí está cada regla como una función, sin saber nada de cómo se hizo lo que
juzga. Qué pide cada una y por qué: ``docs/tablero/cadenas/validacion.md``.

* **Pronósticos:** ``mira_adelante`` cambia el futuro y pide el mismo número; ``ventaja`` dice si le gana a la vara contando cuántos se
  probaron; ``cobertura`` y ``juzga_banda`` miran si la banda contiene lo que dice.
* **Efectos:** ``baraja`` mueve historias enteras, nunca semanas sueltas; ``episodios`` cuenta casos separados y no semanas;
  ``placebo_pasa`` pide que lo que no debe moverse sea chico y preciso; ``recupera`` prueba el método con datos de respuesta conocida.
* **Fuentes rotas y años extremos:** ``aguanta`` y ``fuera_de_lo_visto``.

La tabla es un diccionario de columnas (``serie, lugar, fecha, valor, publicado``), con las fechas como ``datetime64[D]``. Un pronóstico es
``{(serie, lugar, semanas): (los siete cuantiles)}``.
"""

from __future__ import annotations

import math
from collections import Counter
from datetime import date, timedelta
from typing import Callable, Iterable, NamedTuple, Optional, Sequence

import numpy as np

CUANTILES = (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)
#: Se elige con los orígenes de 2022 y 2023. El examen empieza cuatro semanas después del último: aquel ya se calificó con las tres primeras de enero.
ELECCION, EXAMEN, EMERGENCIA = (date(2022, 1, 3), date(2023, 12, 25)), date(2024, 1, 22), date(2026, 7, 1)
#: Parte de las fechas en que un modelo puede callar y llevar el pronóstico de la vara.
CALLA = 0.05
#: Lo mínimo que tiene que mejorar (parte de la pérdida de la vara) y lo que puede empeorar en la emergencia antes de frenarlo.
MEJORA, FRENO = 0.05, 1.25
#: Largo del bloque de semanas que se remuestrea, cuántas veces y cuántos finalistas entran al examen.
BLOQUE, VECES, FINALISTAS = 8, 999, 3
#: Con menos fechas no se aprueba a nadie: con 26, una mejora verdadera se ve 8 de cada 100 veces; con 104, la mitad.
FECHAS = 104
#: nivel → (desde, hasta) que puede cubrir en todas las fechas juntas.
BANDAS = {0.50: (0.43, 0.57), 0.80: (0.75, 0.85), 0.90: (0.85, 0.95)}
UN_ALIMENTO, CRISIS = (0.70, 0.90), 0.65
#: Episodios separados que piden «efecto» y «asociación»; semanas sin la causa que cierran un episodio.
EFECTO, ASOCIACION, HUECO = 8, 4, 4
VENTANAS = (1, 4, 8, 12)
Tabla = dict
Pronostico = dict


class NoSePuedeJuzgar(ValueError):
    """Lo que se entregó no permite una respuesta: ni aprobado ni reprobado."""


# --- Pérdida y ventaja -----------------------------------------------------------------------------------------------------

def perdida(real: float, cuantiles: Sequence[float]) -> float:
    """Promedio de la pérdida de cada cuantil, por dos: con un solo cuantil al 50 % es el error absoluto."""
    q, p = np.asarray(cuantiles, float), np.asarray(CUANTILES)
    if q.shape != p.shape or not np.isfinite(q).all():
        raise NoSePuedeJuzgar(f"se esperaban {len(p)} cuantiles y llegó {cuantiles}")
    if (np.diff(q) < 0).any():
        raise NoSePuedeJuzgar(f"los cuantiles se cruzan: {cuantiles}")
    return float(2 * np.mean(np.where(real >= q, p * (real - q), (1 - p) * (q - real))))


def por_fecha(pronosticos: dict[date, Pronostico], reales: dict[tuple, float]) -> dict[date, float]:
    """Una cifra por fecha: el promedio de todos los alimentos, lugares y semanas de esa fecha. Fallan juntos y no son pruebas separadas."""
    return {origen: float(np.mean([perdida(reales[(origen, *k)], q) for k, q in p.items()])) for origen, p in sorted(pronosticos.items())}


def mismos_casos(modelos: dict[str, dict[date, Pronostico]]) -> None:
    """Un modelo no puede saltarse las semanas difíciles: todos responden exactamente lo mismo."""
    casos = {n: {(o, *k) for o, p in m.items() for k in p} for n, m in modelos.items()}
    todos = set().union(*casos.values())
    faltan = {n: len(todos - c) for n, c in casos.items() if todos - c}
    if faltan:
        raise NoSePuedeJuzgar(f"no todos respondieron los {len(todos)} casos; faltan por modelo: {faltan}")


def completa(modelo: dict[date, Pronostico], vara: dict[date, Pronostico]) -> tuple[dict[date, Pronostico], list[date]]:
    """Donde el modelo no respondió va el pronóstico de la vara, como pasaría en la vida real, y se cuenta. Quitar la fecha la quitaría para todos, y las difíciles primero."""
    callo = [d for d, p in vara.items() if set(p) - set(modelo.get(d, {}))]
    if len(callo) > CALLA * len(vara):
        raise NoSePuedeJuzgar(f"no respondió todo en {len(callo)} de {len(vara)} fechas: es más de {CALLA:.0%}")
    return {d: {**p, **modelo.get(d, {})} for d, p in vara.items()}, callo


def largo_de_bloque(fechas: int) -> int:
    return max(BLOQUE, round(1.5 * fechas ** (1 / 3)))


class Ventaja(NamedTuple):
    modelo: str
    mejora: float       # parte de la pérdida de la vara
    li95: float
    ls95: float
    aprueba: bool
    motivo: str


def _motivo(mejora: float, li: float, gana_a_todos: bool) -> str:
    razones = [t for falla, t in ((li <= 0, "el intervalo de 95 % incluye que no mejore"), (mejora < MEJORA, f"mejora menos de {MEJORA:.0%}"),
                                  (not gana_a_todos, "otro pronóstico simple falla menos")) if falla]
    return "; ".join(razones) or "le gana a la vara y a los demás simples"


def _error(x: np.ndarray) -> np.ndarray:
    return np.maximum(x.std(-2), 1e-9) / math.sqrt(x.shape[-2])


def _margen(d: np.ndarray, semilla: int) -> np.ndarray:
    """Cuánto hay que sumar y restar a cada promedio para un intervalo de 95 % que valga para todas las columnas a la vez.

    Se remuestrean bloques de semanas, porque las seguidas se parecen, y se vuelve a medir la variación en cada muestra: con pocas fechas la
    tabla normal aprueba de más. Medir además la variación de largo plazo en cada muestra se probó y se dejó: hallaba menos mejoras
    verdaderas (66 de cada 100 en vez de 79) sin que hiciera falta para cumplir el 5 %."""
    fechas, L = len(d), largo_de_bloque(len(d))
    inicio = np.random.default_rng(semilla).integers(0, fechas, (VECES, math.ceil(fechas / L), 1))
    muestra = (d - d.mean(0))[((inicio + np.arange(L)) % fechas).reshape(VECES, -1)[:, :fechas]]
    return np.quantile(np.abs(muestra.mean(1) / _error(muestra)).max(1), 0.95) * _error(d)


def frena(modelo: Sequence[float], vara: Sequence[float], semilla: int = 1) -> bool:
    """En la emergencia de ahora hay pocas semanas para aprobar, pero alcanzan para frenar: falla 25 % más que la vara, o seguro que falla más."""
    d = (np.asarray(vara, float) - np.asarray(modelo, float))[:, None]
    peor = round(float(np.mean(modelo)) / float(np.mean(vara)), 6)
    return peor > FRENO or bool(d.mean() + _margen(d, semilla)[0] < 0)


def ventaja(perdidas: dict[str, Sequence[float]], vara: str, simples: Iterable[str] = (), semilla: int = 1) -> list[Ventaja]:
    """¿Quién le gana a la vara? ``perdidas`` trae una lista por modelo, con las mismas fechas y en orden.

    El intervalo es simultáneo: cuenta cuántos modelos se compararon."""
    simples = {vara, *simples}
    nombres = [n for n in perdidas if n not in simples]
    base = np.asarray(perdidas[vara], float)
    if len(base) < FECHAS:
        raise NoSePuedeJuzgar(f"{len(base)} fechas no alcanzan para aprobar a nadie: hacen falta {FECHAS}")
    d = np.stack([base - np.asarray(perdidas[n], float) for n in nombres], 1)
    media, ancho = d.mean(0), _margen(d, semilla)
    mejor_simple = min(float(np.mean(perdidas[s])) for s in simples)
    salen = []
    for i, n in enumerate(nombres):
        m, li, ls = (float(v / base.mean()) for v in (media[i], media[i] - ancho[i], media[i] + ancho[i]))
        porque = _motivo(round(m, 6), li, float(np.mean(perdidas[n])) < mejor_simple)
        salen.append(Ventaja(n, m, li, ls, porque.startswith("le gana"), porque))
    return salen


# --- Bandas ----------------------------------------------------------------------------------------------------------------

class Cobertura(NamedTuple):
    dentro: float
    por_encima: float
    por_debajo: float
    casos: int


def cobertura(pares: Iterable[tuple[float, Sequence[float]]], nivel: float = 0.80) -> Cobertura:
    """Qué parte de lo que pasó cayó en la banda, y por qué lado se salió."""
    pares = list(pares)
    if not pares:
        raise NoSePuedeJuzgar("no hay ningún caso para medir la banda")
    abajo, arriba = (CUANTILES.index(round(v, 2)) for v in ((1 - nivel) / 2, (1 + nivel) / 2))
    n, alto = len(pares), sum(r > q[arriba] for r, q in pares)
    bajo = sum(r < q[abajo] for r, q in pares)
    return Cobertura(1 - (alto + bajo) / n, alto / n, bajo / n, n)


def juzga_banda(dentro: float, nivel: float = 0.80, donde: str = "todo") -> str:
    """``pasa``, ``falla`` o, en crisis, ``sin demostrar``: con 24 semanas, una banda perfecta sale de «75 a 85 %» 4 de cada 10 veces."""
    dentro = round(dentro, 6)
    if donde == "crisis":
        return "falla" if dentro < CRISIS else "sin demostrar"
    desde, hasta = UN_ALIMENTO if donde == "alimento" else BANDAS[nivel]
    return "pasa" if desde <= dentro <= hasta else "falla"


# --- Nadie ve el futuro ----------------------------------------------------------------------------------------------------

def _elige(tabla: Tabla, cuales: np.ndarray) -> Tabla:
    return {k: np.asarray(v)[cuales] for k, v in tabla.items()}


def futuro_revuelto(tabla: Tabla, origen: date, semilla: int = 1) -> Tabla:
    """Lo publicado el día del pronóstico o después pasa a ser ruido, y una parte desaparece: ni el número de filas dice nada."""
    rng = np.random.default_rng(semilla)
    futuro = np.asarray(tabla["publicado"]) >= np.datetime64(origen)
    valor = np.asarray(tabla["valor"], float).copy()
    escala = np.nanstd(valor) or 1.0
    valor[futuro] = valor[futuro] * np.exp(rng.normal(0, 1, futuro.sum())) + rng.normal(0, escala, futuro.sum())
    return _elige({**tabla, "valor": valor}, ~futuro | (rng.random(len(valor)) < 0.7))


class Mirada(NamedTuple):
    origen: date
    caso: tuple
    antes: Optional[tuple]
    despues: Optional[tuple]


def _distintos(origen: date, a: Pronostico, b: Pronostico) -> list[Mirada]:
    """Dígito por dígito: un cambio en el último decimal también viene del futuro."""
    return [Mirada(origen, k, a.get(k), b.get(k)) for k in sorted(a.keys() | b.keys(), key=str) if tuple(a.get(k, ())) != tuple(b.get(k, ()))]


def mira_adelante(corre: Callable[[Tabla, date], Pronostico], tabla: Tabla, origenes: Iterable[date]) -> list[Mirada]:
    """Los pronósticos que cambian cuando solo cambia el futuro. ``corre`` recibe la tabla entera y hace su propio corte."""
    halladas = []
    for n, origen in enumerate(origenes):
        base = corre(tabla, origen)
        if not base:
            raise NoSePuedeJuzgar(f"el {origen} no devolvió ningún pronóstico")
        if _distintos(origen, base, corre(tabla, origen)):
            raise NoSePuedeJuzgar(f"con los mismos datos del {origen} da números distintos: hay que fijar la semilla")
        halladas += _distintos(origen, base, corre(futuro_revuelto(tabla, origen, n + 1), origen))
    return halladas


def paseo(tabla: Tabla, semilla: int = 1) -> Tabla:
    """Las mismas fechas y huecos, con series que nadie puede pronosticar. Quien le gane ahí a «el último valor» ve el futuro."""
    rng, valor = np.random.default_rng(semilla), np.asarray(tabla["valor"], float).copy()
    serie, lugar, fecha = (np.asarray(tabla[c]) for c in ("serie", "lugar", "fecha"))
    for s, donde in sorted(set(zip(serie.tolist(), lugar.tolist()))):
        filas = np.flatnonzero((serie == s) & (lugar == donde))
        filas = filas[np.argsort(fecha[filas], kind="stable")]
        valor[filas] = 100 * np.exp(np.cumsum(rng.normal(0, 0.05, len(filas))))
    return {**tabla, "valor": valor}


# --- Efectos ---------------------------------------------------------------------------------------------------------------

class Estimado(NamedTuple):
    valor: float
    li95: float
    ls95: float


def repartos(causa: np.ndarray) -> int:
    """De cuántas formas distintas se pueden cambiar de lugar las historias. Con un solo lugar cerrado entre diez, son diez."""
    iguales = Counter(c.tobytes() for c in np.asarray(causa, float).T)
    return math.factorial(sum(iguales.values())) // math.prod(math.factorial(n) for n in iguales.values())


def _otras(causa: np.ndarray, rng: np.random.Generator, tiempo: bool, campanias: Optional[np.ndarray]) -> Callable[[], np.ndarray]:
    """La causa, repartida de otra forma. Siempre historias enteras."""
    semanas, lugares = causa.shape
    if campanias is not None:
        faltan = math.ceil(semanas / campanias.shape[1])
        if len(campanias) < 2 * faltan:
            raise NoSePuedeJuzgar(f"{len(campanias)} campañas de otros años no alcanzan para reemplazar {faltan}")
        return lambda: campanias[rng.permutation(len(campanias))[:faltan]].reshape(-1, lugares)[:semanas]
    if tiempo:
        if semanas < 4 * BLOQUE:
            raise NoSePuedeJuzgar(f"{semanas} semanas no alcanzan para correr la causa en el tiempo")
        return lambda: np.roll(causa, rng.integers(BLOQUE, semanas - BLOQUE + 1), 0)
    if repartos(causa) < 20:
        raise NoSePuedeJuzgar(f"solo hay {repartos(causa)} repartos distintos de la causa: nunca bajaría de 5 %")
    return lambda: causa[:, rng.permutation(lugares)]


def baraja(causa: np.ndarray, resultado: np.ndarray, estima: Callable[[np.ndarray, np.ndarray], float], *, tiempo: bool = False,
           campanias: Optional[np.ndarray] = None, veces: int = VECES, semilla: int = 1) -> float:
    """Qué tan raro es el efecto si la causa se repartiera al azar (semanas en filas, lugares en columnas).

    * Un cierre: se cambia la historia entera de un origen por la de otro.
    * La lluvia: ``campanias`` (campañas × semanas × lugares) trae la de otros años, de julio a junio y con su mapa. La de la costa no
      se cambia por la de la sierra.
    * Una causa sola para todo el país: se corre en el tiempo (``tiempo``).

    Barajar semanas sueltas rompe su parecido de una semana a otra y encuentra efectos donde no hay."""
    causa = np.asarray(causa, float)
    otra = _otras(causa, np.random.default_rng(semilla), tiempo, campanias)
    real = abs(estima(causa, resultado))
    return (1 + sum(abs(estima(otra(), resultado)) >= real - 1e-12 for _ in range(veces))) / (veces + 1)


def episodios(cierres: Iterable[tuple[date, date, str]]) -> int:
    """Casos separados: mismo motivo y a cuatro semanas o menos del anterior es el mismo, aunque sea en otro lugar."""
    fin: dict[str, date] = {}
    n = 0
    for desde, hasta, motivo in sorted(cierres):
        if motivo not in fin or desde - fin[motivo] > timedelta(weeks=HUECO):
            n += 1
        fin[motivo] = max(hasta, fin.get(motivo, hasta))
    return n


def alcanza(n_episodios: int) -> str:
    """Lo más que se puede decir con esos episodios."""
    return "efecto" if n_episodios >= EFECTO else "asociacion" if n_episodios >= ASOCIACION else "sin-dato"


def placebo_pasa(promedio: Estimado, efecto: Estimado, sobresalen: int, cada_uno: Sequence[Estimado]) -> bool:
    """Las semanas de antes, o los alimentos que no deben reaccionar: su promedio es chico (menos de un tercio) y preciso (su rango deja
    fuera el efecto), y ninguno sobresale de una banda simultánea de 95 %. «No es significativo» no basta: con un margen enorme nada lo es.

    Pedir un tercio a cada una de las seis semanas rechazaba 64 % de los efectos verdaderos de cuatro veces su error. ``cada_uno`` se pide
    porque, si la cuenta lleva los rezagos del resultado de esas mismas semanas, salen en cero exacto: la prueba no puede fallar."""
    fijos = [e for e in cada_uno if e.ls95 - e.li95 <= 1e-6 * abs(efecto.valor)]
    if fijos or not cada_uno:
        raise NoSePuedeJuzgar(f"{len(fijos)} de {len(cada_uno)} salen sin margen de error: la cuenta los fija en cero y no prueban nada")
    fuera = not promedio.li95 <= efecto.valor <= promedio.ls95
    return sobresalen == 0 and fuera and round(abs(promedio.valor) - abs(efecto.valor) / 3, 12) < 0


def replica(rango: Estimado, paso: float) -> str:
    """El efecto calculado sin 2026 contra lo que pasó en 2026. «falla» le quita el nombre de efecto; «no dice nada» lo deja y se cuenta en la
    pantalla: un rango enorme siempre contiene lo que pasó, y ahí «no hay efecto» erraba menos."""
    if not rango.li95 <= paso <= rango.ls95:
        return "falla"
    return "pasa" if abs(paso - rango.valor) < abs(paso) else "no dice nada"


def uno_fuera(completo: float, sin_cada_uno: dict[str, float]) -> list[str]:
    """Los episodios, lugares o años sin los cuales el efecto cambia de signo o pierde más de la mitad."""
    return [k for k, v in sin_cada_uno.items() if v * completo <= 0 or abs(completo - v) > abs(completo) / 2]


def holm(p: dict[str, float], nivel: float = 0.05) -> dict[str, bool]:
    """Con muchos enlaces probados alguno sale por azar. Entran todos, también los que se dejaron de lado."""
    orden, sigue, pasan = sorted(p, key=p.get), True, {}
    for i, k in enumerate(orden):
        sigue = sigue and round(p[k] * (len(orden) - i), 12) <= nivel
        pasan[k] = sigue
    return pasan


class Recuperado(NamedTuple):
    contiene: float         # parte de las veces que el intervalo de 95 % contiene la verdad
    sesgo: float
    veces: int
    aprueba: bool


def recupera(estima: Callable[[object], Estimado], inventa: Callable[[int], object], verdad: float, veces: int = 200) -> Recuperado:
    """El método, con datos inventados cuyo efecto se conoce. Con ``verdad=0``, lo que no contiene es la tasa de falsos efectos."""
    e = [estima(inventa(s)) for s in range(veces)]
    contiene = float(np.mean([x.li95 <= verdad <= x.ls95 for x in e]))
    error = np.std([x.valor for x in e], ddof=1) / math.sqrt(veces)
    sesgo = float(np.mean([x.valor for x in e]) - verdad)
    justo = 0.95 - 2.33 * math.sqrt(0.95 * 0.05 / veces)
    return Recuperado(contiene, sesgo, veces, contiene >= justo and abs(sesgo) <= max(3 * error, abs(verdad) / 10))


# --- Fuentes rotas y años extremos -----------------------------------------------------------------------------------------

def _reciente(t: Tabla, serie: str, origen: date, semanas: int) -> np.ndarray:
    pub = np.asarray(t["publicado"])
    return (np.asarray(t["serie"]) == serie) & (pub < np.datetime64(origen)) & (pub >= np.datetime64(origen - timedelta(weeks=semanas)))


def _para(t: Tabla, r: Callable[[int], np.ndarray], semanas: int) -> Tabla:
    return _elige(t, ~r(semanas))


def _por(t: Tabla, cuales: np.ndarray, factor) -> Tabla:
    return {**t, "valor": np.where(cuales, np.asarray(t["valor"], float) * factor, np.asarray(t["valor"], float))}


def _repite(t: Tabla, r: Callable[[int], np.ndarray]) -> Tabla:
    """Cada lugar repite, las últimas cuatro semanas, el valor con que empezaron."""
    valor, lugar, fecha = np.asarray(t["valor"], float).copy(), np.asarray(t["lugar"]), np.asarray(t["fecha"])
    for donde in set(lugar[r(4)].tolist()):
        filas = np.flatnonzero(r(4) & (lugar == donde))
        valor[filas] = valor[filas[np.argmin(fecha[filas])]]
    return {**t, "valor": valor}


def _tarde(t: Tabla, r: Callable[[int], np.ndarray]) -> Tabla:
    return {**t, "publicado": np.where(r(4), np.asarray(t["publicado"]) + np.timedelta64(7, "D"), np.asarray(t["publicado"]))}


def _en_mitad(t: Tabla, r: Callable[[int], np.ndarray]) -> np.ndarray:
    lugares = sorted(set(np.asarray(t["lugar"])[r(4)].tolist()))
    return r(4) & np.isin(np.asarray(t["lugar"]), lugares[: math.ceil(len(lugares) / 2)])


def _mitad(t: Tabla, r: Callable[[int], np.ndarray]) -> Tabla:
    return _elige(t, ~_en_mitad(t, r))


def _otro_nombre(t: Tabla, r: Callable[[int], np.ndarray]) -> Tabla:
    """Los mismos datos con otro nombre. Pasó de verdad: el SIEA cambió «Tomate Marzano» por «Tomate» y pareció que 27 ciudades se callaban."""
    lugar = np.asarray(t["lugar"]).astype(str)
    return {**t, "lugar": np.where(_en_mitad(t, r), np.char.add(lugar, "-nuevo"), lugar)}


def _revisada(t: Tabla, r: Callable[[int], np.ndarray]) -> Tabla:
    return _por(t, r(8), np.where(np.arange(len(t["valor"])) % 2, 1.05, 0.95))


ROTURAS: dict[str, Callable] = {
    "se detiene una semana": lambda t, r: _para(t, r, 1), "se detiene cuatro semanas": lambda t, r: _para(t, r, 4),
    "repite el último valor": _repite, "llega una semana tarde": _tarde, "cambia de unidad, por mil": lambda t, r: _por(t, r(2), 1000.0),
    "cambia de unidad, entre diez": lambda t, r: _por(t, r(2), 0.1), "pierde la mitad de los lugares": _mitad, "cambia de nombre": _otro_nombre,
    "vuelve revisada en 5 %": _revisada}


class Rotura(NamedTuple):
    serie: str
    como: str
    final: str          # "avisa", "no cambia" o "CAMBIA CALLADO"
    corrido: float      # cuánto se movió el centro, en anchos de su banda


def _corrido(a: Pronostico, b: Pronostico) -> float:
    if a.keys() != b.keys():
        return math.inf
    return max((max(abs(y - x) for x, y in zip(a[k], b[k])) / max(a[k][-1] - a[k][0], 1e-12) for k in a), default=math.inf)


def aguanta(corre: Callable[[Tabla, date], tuple[Pronostico, Sequence[str]]], tabla: Tabla, origen: date, series: Iterable[str]) -> list[Rotura]:
    """Rompe cada fuente de nueve formas. Tiene que avisar o casi no cambiar (menos de un décimo de la banda). Aquí ``corre`` devuelve
    también sus avisos; los que ya daba con los datos sanos no cuentan."""
    base, de_antes = corre(tabla, origen)
    salen = []
    for serie in series:
        def r(semanas: int, s=serie) -> np.ndarray:
            return _reciente(tabla, s, origen, semanas)
        if not r(4).any():
            raise NoSePuedeJuzgar(f"{serie} no tiene datos de las cuatro semanas anteriores al {origen}: no hay qué romper")
        for como, rompe in ROTURAS.items():
            nuevo, avisos = corre(rompe(tabla, r), origen)
            d = _corrido(base, nuevo)
            final = "avisa" if set(avisos) - set(de_antes) else "no cambia" if d < 0.1 else "CAMBIA CALLADO"
            salen.append(Rotura(serie, como, final, d))
    return salen


def fuera_de_lo_visto(historia: Sequence[float], hoy: Sequence[float]) -> list[int]:
    """En qué ventanas (1, 4, 8 y 12 semanas) lo acumulado hasta hoy sale de lo que el ajuste vio. ``hoy`` son las últimas semanas."""
    h, x = np.asarray(historia, float), np.asarray(hoy, float)
    fuera = []
    for v in (v for v in VENTANAS if v <= min(len(h), len(x))):
        sumas = np.convolve(h, np.ones(v), "valid")
        if not round(sumas.min(), 6) <= round(x[-v:].sum(), 6) <= round(sumas.max(), 6):
            fuera.append(v)
    return fuera


def visto_junto(a: Sequence[float], b: Sequence[float], hoy: tuple[float, float]) -> int:
    """Cuántas semanas del pasado tuvieron las dos causas a la vez tan altas como hoy. Cero: el cálculo de «juntas» no llega hasta aquí."""
    return int(((np.asarray(a, float) >= hoy[0]) & (np.asarray(b, float) >= hoy[1])).sum())
