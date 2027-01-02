"""Se cierra la vía: ¿cuánta comida deja de llegar a Lima en los días siguientes, y cuánta llega después? Por día y por provincia que la manda.

La pregunta, la regla y lo que salió: ``docs/tablero/cadenas/efectos-cierre-por-dia.md``. El juicio lo da ``juzga``, que se escribió antes de mirar ningún cierre verdadero.

Uso, desde ``python/``::

    python -m enso.cadenas.efectos_por_dia DATOS                                   # qué se vería, solo con cierres de otras campañas
    python -m enso.cadenas.efectos_por_dia DATOS 2019-03-18 2023-12-31 SALIDA.json  # la de verdad: gasta la pregunta en esas fechas, así que antes la acepta quien valida
"""

from __future__ import annotations

import csv
import gzip
import json
import sys
from datetime import date, timedelta
from itertools import permutations
from pathlib import Path
from typing import Iterator, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .efectos_azar import donantes, reparto
from .efectos_cortes import HASTA as ULTIMO_CIERRE, pasos
from .efectos_panel import calendario
from .efectos_ruta import LIMA
from .pronostico_panel import DatosNoSirven, lunes_de, semana_de

#: Las verduras, raíces y frutas frescas del Gran Mercado Mayorista, con el nombre que llevan en ``siea-origen``.
ALIMENTOS = frozenset("""acelga aji-fresco ajo albahaca alcachofa apio arveja-verde berenjena beterraga caigua camote cebolla choclo col coliflor culantro esparrago espinaca fresa granadilla
    haba-grano-verde huacatay lechuga limon mandarina mango manzana maracuya melon nabo naranja olluco palta papa papaya pepinillo pepino perejil pimiento-fresco pina platano poro rabanito
    sandia tomate vainita yuca zanahoria zapallo""".split())
CAUSAS = ("protesta", "naturaleza")
#: La historia de cierres que se reparte entre campañas. Empieza un lunes.
PRIMER_CIERRE = date(2018, 1, 1)
#: Lo usual: el mismo día de la semana, de dos a nueve semanas antes.
CERCA, LEJOS = 2, 9
#: Un caso empieza solo si en los 14 días de antes no hubo otro cierre en esa ruta. De una semana antes a 13 días después, ese origen no sirve para saber cómo les fue a los demás.
LIMPIO = 14
#: Días alrededor del cierre que se miran, y los tramos de la regla. El día 0 no entra: los camiones de esa madrugada ya habían pasado.
ANTES, DESPUES = 7, 13
TRAMOS = {"dias1a3": (1, 3), "antes": (-7, -1), "dias4a13": (4, 13), "los14": (0, 13)}
AREQUIPA = "0401"
SOLO = "sinLosDemas"
#: Dos preguntas, protesta y naturaleza: 97,5 de cada 100 en vez de 95.
PIDE, PIDE_DESPUES, VECES, SEMILLA = 0.975, 0.95, 1000, 20270102
#: Las fechas que se abren aquí, y las que guarda Validación para repetirlo una vez.
ENSAYO, EXAMEN = (date(2019, 3, 18), date(2023, 12, 31)), (date(2024, 1, 1), date(2026, 8, 2))
#: Más de cuatro semanas entre una fecha y la siguiente: otro episodio.
OTRO_EPISODIO = 28


class Envios(NamedTuple):
    """Toneladas de cada día y de cada provincia. La fila 0 es el lunes de la semana ``primera``."""

    primera: int
    origenes: tuple[str, ...]
    toneladas: np.ndarray


class Casos(NamedTuple):
    """Un renglón por caso y una columna por día, de ``-ANTES`` a ``DESPUES``."""

    falta: np.ndarray
    usual: np.ndarray
    dia: np.ndarray
    origen: np.ndarray


# --- Los datos -------------------------------------------------------------------------------------------------------------

def _dia(fecha: str, desde: date) -> int:
    return (date.fromisoformat(fecha) - desde).days


def _cargas(datos: Path) -> Iterator[tuple[str, str, str, float]]:
    """(alimento, provincia, fecha, toneladas). Solo provincias con ruta: los departamentos las repiten, y la comida que sale de Lima no pasa por ningún cierre."""
    salen = pasos(datos).keys() - {LIMA}
    with gzip.open(datos / "siea-origen.csv.gz", "rt", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            alimento = x["serie"].removeprefix("origen.")
            if x["lugar"] in salen and alimento in ALIMENTOS and x["valor"]:
                yield alimento, x["lugar"], x["fecha"], float(x["valor"])


def envios(datos: Path, primera: int, ultima: int) -> Envios:
    """De la semana ``primera`` a la ``ultima``, enteras, sumando los alimentos."""
    lunes, dias, suma, vistos = lunes_de(primera), (ultima - primera + 1) * 7, {}, set()
    for alimento, lugar, fecha, toneladas in _cargas(datos):
        vistos.add(alimento)
        d = _dia(fecha, lunes)
        if 0 <= d < dias:
            suma[lugar, d] = suma.get((lugar, d), 0.0) + toneladas
    if ALIMENTOS - vistos:
        raise DatosNoSirven(f"siea-origen.csv.gz no trae estos alimentos por provincia: {sorted(ALIMENTOS - vistos)}. Revise si cambiaron de nombre")
    quienes = tuple(sorted({o for o, _ in suma}))
    t = np.zeros((dias, len(quienes)))
    for (o, d), v in suma.items():
        t[d, quienes.index(o)] = v
    return Envios(primera, quienes, t)


def historia(datos: Path, origenes: Sequence[str], causa: str, concesion: str = "no", en_otra: bool = False) -> np.ndarray:
    """(día desde ``PRIMER_CIERRE``, origen): ese día empezó un cierre total en su ruta usual, fuera de la provincia de Lima.

    Las vías en concesión van aparte (``concesion="si"``): Provías solo las trae desde febrero de 2023, y juntas harían de dos clases de cierre una sola.
    ``en_otra``: solo los que no fueron en la misma provincia que manda la comida."""
    suyos = [frozenset(q for q in pasos(datos)[o] if q[0] != LIMA and not (en_otra and q[0] == o)) for o in origenes]
    sale = np.zeros(((semana_de(ULTIMO_CIERRE) - semana_de(PRIMER_CIERRE) + 1) * 7, len(suyos)), bool)
    with gzip.open(datos / "provias-emergencias.csv.gz", "rt", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            d = _dia(x["inicio"], PRIMER_CIERRE)
            if (x["causa"], x["concesionada"], x["transito_al_empezar"]) == (causa, concesion, "interrumpido") and 0 <= d < len(sale):
                sale[d] |= [(x["lugar"], x["via"]) in s for s in suyos]
    return sale


# --- La cuenta -------------------------------------------------------------------------------------------------------------

def usual(toneladas: np.ndarray) -> np.ndarray:
    sale = np.full(toneladas.shape, np.nan)
    for d in range(LEJOS * 7, len(toneladas)):
        sale[d] = toneladas[d - LEJOS * 7:d - CERCA * 7 + 1:7].mean(axis=0)
    return sale


def _en_los_dias(cierre: np.ndarray, desde: int, hasta: int) -> np.ndarray:
    """¿Empezó un cierre entre ``desde`` y ``hasta`` días antes, los dos incluidos? Un número negativo son días después."""
    suma = np.cumsum(np.vstack([np.zeros((1, cierre.shape[1]), int), cierre]), axis=0)
    d = np.arange(len(cierre))
    return suma[np.clip(d - hasta + 1, 0, len(cierre))] - suma[np.maximum(d - desde, 0)] > 0


def empiezan(cierre: np.ndarray) -> np.ndarray:
    return cierre & ~_en_los_dias(cierre, LIMPIO, 1)


def mira(toneladas: np.ndarray, cierre: np.ndarray, menos: Optional[np.ndarray] = None, solo: bool = False) -> Casos:
    """Lo que falta frente a lo usual, por cómo les fue ese día a los orígenes con la vía abierta. ``menos``: casos que no se cuentan.

    ``solo``: sin mirar a los demás. Si falta lo de una vía, Lima compra más de las otras, y dividir por ellas haría ver la falta más grande de lo que es."""
    x = usual(toneladas)
    vale = np.isfinite(x) & (x > 0)
    x = np.where(vale, x, 0.0)
    abiertos = vale & ~_en_los_dias(cierre, LIMPIO - 1, -ANTES)
    ese_dia = (toneladas * abiertos).sum(axis=1) / np.maximum((x * abiertos).sum(axis=1), 1e-9)
    lo_suyo = x if solo else x * ese_dia[:, None]
    falta = np.where(vale, toneladas - lo_suyo, 0.0)
    cuales = empiezan(cierre) & vale
    if menos is not None:
        cuales &= ~menos
    d, o = np.nonzero(cuales)
    entra = (d >= LEJOS * 7 + ANTES) & (d < len(toneladas) - DESPUES)
    d, o = d[entra], o[entra]
    dias = d[:, None] + np.arange(-ANTES, DESPUES + 1)
    return Casos(falta[dias, o[:, None]], lo_suyo[dias, o[:, None]], d, o)


def cifras(c: Casos, cuales: Optional[np.ndarray] = None) -> dict[str, float]:
    """Por tramo, qué parte de lo usual falta (negativo) o sobra. ``los14`` va en días de lo que suele mandar."""
    q = np.ones(len(c.dia), bool) if cuales is None else cuales
    sale = {}
    for nombre, (i, j) in TRAMOS.items():
        t = slice(ANTES + i, ANTES + j + 1)
        suele = c.usual[q, t].sum()
        sale[nombre] = float(c.falta[q, t].sum() / suele) if suele > 0 else float("nan")
    sale["los14"] *= TRAMOS["los14"][1] + 1
    return sale


def episodios(c: Casos) -> np.ndarray:
    """A qué episodio pertenece cada caso."""
    fechas = np.unique(c.dia)
    numero = np.concatenate([[0], np.cumsum(np.diff(fechas) > OTRO_EPISODIO)])
    return numero[np.searchsorted(fechas, c.dia)]


# --- El azar ---------------------------------------------------------------------------------------------------------------

def en_dias(semanas: np.ndarray) -> np.ndarray:
    """De filas de semanas a filas de días: el lunes cae en lunes."""
    return (np.asarray(semanas)[:, None] * 7 + np.arange(7)).ravel()


def verdaderas(e: Envios) -> np.ndarray:
    desde = e.primera - semana_de(PRIMER_CIERRE)
    return np.arange(desde, desde + len(e.toneladas) // 7)


def azar(e: Envios, cierres: np.ndarray, veces: int = VECES, semilla: int = SEMILLA) -> dict[str, np.ndarray]:
    """Las mismas cifras con los cierres de otras campañas enteras, con su mapa y su día de la semana."""
    rng, v = np.random.default_rng(semilla), verdaderas(e)
    campania = calendario(semana_de(PRIMER_CIERRE), len(cierres) // 7).campania
    filas = []
    for _ in range(veces):
        m = cierres[en_dias(reparto(campania, v[0], v[-1] + 1, rng))]
        filas.append({**cifras(mira(e.toneladas, m)), SOLO: cifras(mira(e.toneladas, m, solo=True))["dias1a3"]})
    return {n: np.array([f[n] for f in filas if np.isfinite(f[n])]) for n in filas[0]}


def mapas(e: Envios) -> tuple[int, int]:
    """Cuántos repartos distintos hay, y con cuántas campañas se hacen: ninguna en su propio lugar."""
    campania, v = calendario(semana_de(PRIMER_CIERRE), semana_de(ULTIMO_CIERRE) - semana_de(PRIMER_CIERRE) + 1).campania, verdaderas(e)
    lugares, pone = np.unique(campania[v[0]:v[-1] + 1]), donantes(campania)
    return sum(all(a != b for a, b in zip(lugares, q)) for q in permutations(pone, len(lugares))), len(pone)


def supera(valor: float, sorteos: np.ndarray) -> float:
    """A qué parte de las fechas falsas supera, las dos contadas desde la media del azar."""
    return float((np.abs(sorteos - sorteos.mean()) < abs(valor - sorteos.mean())).mean())


def se_veria(sorteos: np.ndarray, pide: float = PIDE) -> float:
    """Desde qué tamaño se vería 8 de cada 10 veces."""
    s = np.abs(sorteos - sorteos.mean())
    return float(np.quantile(s, pide) + 0.84 * sorteos.std())


# --- El juicio -------------------------------------------------------------------------------------------------------------

def _mas_de_la_mitad(parte: float, todo: float) -> bool:
    return parte * todo > 0 and abs(parte) > abs(todo) / 2


def condiciones(valor: Mapping[str, float], sin_episodio: Sequence[float], sin_arequipa: float, sin_otros_cierres: float, sin_los_demas: float) -> dict[str, bool]:
    """Las cinco de la regla, sobre los días 1 a 3, ya sin la media del azar."""
    v = valor["dias1a3"]
    return {"antes menos de la mitad": abs(valor["antes"]) < abs(v) / 2, "sin un episodio, más de la mitad": all(_mas_de_la_mitad(x, v) for x in sin_episodio),
            "sin Arequipa, más de la mitad": _mas_de_la_mitad(sin_arequipa, v), "sin otros cierres cerca, el mismo signo": sin_otros_cierres * v > 0,
            "sin dividir por los demás, más de la mitad": _mas_de_la_mitad(sin_los_demas, v)}


def como_termina(valor: Mapping[str, float], supera_a: Mapping[str, float]) -> str:
    if valor["dias4a13"] > 0 and supera_a["dias4a13"] >= PIDE_DESPUES:
        return "llega tarde"
    if valor["los14"] < 0 and supera_a["los14"] >= PIDE_DESPUES:
        return "no llega"
    return "no se sabe"


def juzga(valor: Mapping[str, float], supera_a: Mapping[str, float], cumple: Mapping[str, bool]) -> dict[str, object]:
    """``pasa`` pide las dos cosas y que falte comida, no que sobre. El final solo se dice si pasa."""
    pasa = valor["dias1a3"] < 0 and supera_a["dias1a3"] >= PIDE and all(cumple.values())
    return {"pasa": pasa, "termina": como_termina(valor, supera_a) if pasa else None}


def rango(valor: float, sorteos: np.ndarray) -> list[float]:
    """95 de cada 100: la cifra menos lo que se mueve el azar."""
    a, b = np.quantile(sorteos - sorteos.mean(), [0.975, 0.025])
    return [valor - float(a), valor - float(b)]


def _otros_cierres(datos: Path, origenes: Sequence[str], causa: str) -> np.ndarray:
    """Los de la otra causa y los de una vía en concesión."""
    return np.any([historia(datos, origenes, c, v) for c in CAUSAS for v in ("no", "si") if (c, v) != (causa, "no")], axis=0)


def _en_otra_provincia(datos: Path, e: Envios, causa: str, media: float) -> dict[str, float]:
    """Se escribe y no decide. Si el cierre es en la provincia que manda la comida, quien protesta puede ser quien la siembra, y la misma lluvia no deja cosechar."""
    filas = en_dias(verdaderas(e))
    c = mira(e.toneladas, historia(datos, e.origenes, causa)[filas], ~historia(datos, e.origenes, causa, en_otra=True)[filas])
    return {"casos": len(c.dia), "dias1a3": cifras(c)["dias1a3"] - media}


def _pruebas(e: Envios, suya: np.ndarray, otros: np.ndarray, c: Casos, media: Mapping[str, float]) -> dict[str, float]:
    """Los días 1 a 3, medidos de otras tres maneras y sin la media de su azar."""
    de_otro = np.array([e.origenes[o] != AREQUIPA for o in c.origen])
    sale = {"sinArequipa": cifras(c, de_otro), "sinOtrosCierres": cifras(mira(e.toneladas, suya, _en_los_dias(otros, LIMPIO, -DESPUES))), SOLO: cifras(mira(e.toneladas, suya, solo=True))}
    return {n: x["dias1a3"] - media[SOLO if n == SOLO else "dias1a3"] for n, x in sale.items()}


def _sin_cada_episodio(c: Casos, media: float) -> list[float]:
    numero = episodios(c)
    return [cifras(c, numero != n)["dias1a3"] - media for n in np.unique(numero)]


def mide(datos: Path, desde: date, hasta: date, causa: str) -> dict[str, object]:
    e = envios(datos, semana_de(desde) - LEJOS - 1, semana_de(hasta))
    todos, filas = historia(datos, e.origenes, causa), en_dias(verdaderas(e))
    c, z = mira(e.toneladas, todos[filas]), azar(e, todos)
    media, cruda = {n: float(s.mean()) for n, s in z.items()}, cifras(c)
    valor, supera_a = {n: cruda[n] - media[n] for n in TRAMOS}, {n: supera(cruda[n], z[n]) for n in TRAMOS}
    sin_episodio, pruebas = _sin_cada_episodio(c, media["dias1a3"]), _pruebas(e, todos[filas], _otros_cierres(datos, e.origenes, causa)[filas], c, media)
    cumple = condiciones(valor, sin_episodio, *pruebas.values())
    return {"causa": causa, "casos": len(c.dia), "fechas": len(np.unique(c.dia)), "episodios": len(sin_episodio), "valor": valor, "supera": supera_a,
            "rango": {n: rango(valor[n], z[n]) for n in TRAMOS}, "seVeria": {n: se_veria(z[n]) for n in TRAMOS}, "sinUnEpisodio": [min(sin_episodio), max(sin_episodio)],
            **pruebas, "enOtraProvincia": _en_otra_provincia(datos, e, causa, media["dias1a3"]), "cumple": cumple, **juzga(valor, supera_a, cumple), "porDia": [float(x) for x in c.falta.sum(axis=0) / c.usual.sum(axis=0)]}


def cuenta(datos: Path, origenes: Sequence[str], desde: date, hasta: date) -> dict[str, dict[str, int]]:
    """Cuántos cierres hay entre dos fechas, por causa y por clase de vía. Solo fechas y rutas: ninguna tonelada."""
    a, b = (desde - PRIMER_CIERRE).days, (hasta - PRIMER_CIERRE).days + 1
    sale = {}
    for causa in CAUSAS:
        for clase, concesion in (("", "no"), (", en concesión", "si")):
            d, _ = np.nonzero(empiezan(historia(datos, origenes, causa, concesion))[a:b])
            sale[causa + clase] = {"casos": len(d), "fechas": len(np.unique(d))}
    return sale


def que_se_veria(datos: Path) -> dict[str, object]:
    """Solo con cierres de otras campañas: no mira ninguno verdadero."""
    e = envios(datos, semana_de(ENSAYO[0]) - LEJOS - 1, semana_de(ENSAYO[1]))
    return {"repartos distintos, y campañas": mapas(e), "cierres": {f"{a} a {b}": cuenta(datos, e.origenes, a, b) for a, b in (ENSAYO, EXAMEN)},
            "se vería desde": {c: {n: round(se_veria(s), 3) for n, s in azar(e, historia(datos, e.origenes, c)).items()} for c in CAUSAS}}


def main(argv: list[str]) -> int:
    if len(argv) not in (1, 4):
        print(__doc__, file=sys.stderr)
        return 2
    datos = Path(argv[0])
    if len(argv) == 1:
        print(json.dumps(que_se_veria(datos), ensure_ascii=False, indent=1))
        return 0
    desde, hasta = (date.fromisoformat(x) for x in argv[1:3])
    sale = {"desde": str(desde), "hasta": str(hasta), "vinculos": [mide(datos, desde, hasta, c) for c in CAUSAS]}
    Path(argv[3]).write_text(json.dumps(sale, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
