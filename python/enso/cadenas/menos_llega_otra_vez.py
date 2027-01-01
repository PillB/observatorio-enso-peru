"""«Si llega menos, a la semana siguiente el precio está más arriba», otra vez, en años que nadie había mirado: 2013, 2014, 2017 y 2018.

La frase de la pantalla salió de 2019 a 2025 (``menos_llega_semana.py``). Aquí se repite la misma cuenta, sin cambiarle nada, con los precios y las toneladas que publicó el propio
mercado antes de que existiera el SIEA. Las reglas se escribieron antes de juntar una tonelada con un precio de esos años (``docs/tablero/cadenas/metodos.md``, sección 7).

**Dos preguntas.** ``las verduras``: las que también están ahí, ¿dicen lo mismo? Si lo desmienten, la frase sale de la pantalla. ``los cinco``: papa, cebolla, limón, tomate y
zanahoria. De ellos salió la idea, con los años de después; estos años no la dieron y sí pueden probarla.

De 2015 y 2016 no hay precios, y la cuenta necesita trece semanas de precio antes de cada caso: esos huecos se cierran, para que sortear semanas no sortee vacíos.

Uso, desde ``python/``: ``python -m enso.cadenas.menos_llega_otra_vez CARPETA antes`` dice qué se alcanzaría a ver, con los precios corridos; sin ``antes``, abre.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .escasez import ALIMENTOS
from .menos_llega import DIAS, LIMA, PISO, Alimento, Calendario, Cifra, Limpio, _centro, _plano, _recorta, calendario, causa, corridos, por10, por_semana_comun
from .menos_llega_semana import VERDURAS, ancha, antes, fuerza, simple, temprano
from .pronostico_panel import Tabla, Uso, lunes_entre, solo

ARCHIVO = "emmsa.csv.gz"
#: Desde que hay precios en el mercado nuevo. Lo de 2012 solo sirve para saber cómo venía el precio.
DESDE, HASTA = date(2012, 11, 12), date(2018, 12, 24)
#: La variedad que más toneladas trajo de cada una: esta fuente no da un precio de todas juntas.
VARIEDAD = {"aji-fresco": "escabeche", "ajo": "criollo", "apio": "apio", "arveja-verde": "americana", "beterraga": "criolla", "camote": "amarillo", "choclo": "serrano", "culantro": "criollo",
            "espinaca": "criolla", "haba-grano-verde": "serrana", "lechuga": "americana", "maracuya": "costa", "olluco": "largo", "pepinillo": "pepinillo", "pimiento-fresco": "morron",
            "vainita": "americana", "yuca": "amarilla", "zapallo": "macre",
            "papa": "blanca", "cebolla": "roja", "limon": "bolsa", "tomate": "katia", "zanahoria": "criolla"}
#: De las 25, las que esta fuente trae y llegan nueve de cada diez días o más, que es la regla de siempre. Coliflor llega 89 de cada 100.
OTRA_VEZ = tuple(a for a in VERDURAS if a in VARIEDAD)
#: Lo que salió de 2019 a 2025, con su rango, y lo que dice la frase.
SALIO, DICE = Cifra(4.6, (3.2, 6.0)), 3.0
#: Lunes de las semanas en que algo de afuera paró los camiones y pudo subir el precio a la vez. Carretera Central: cafetaleros (agraria.pe, 21 de agosto de 2013) y paperos (El Comercio,
#: 9 de enero y 30 de enero al 2 de febrero de 2018; la semana siguiente seguían cortes). Y el final de las lluvias de El Niño costero, hasta el 30 de abril de 2017.
PARADAS = (date(2013, 8, 19), date(2017, 4, 10), date(2017, 4, 17), date(2017, 4, 24), date(2018, 1, 8), date(2018, 1, 29), date(2018, 2, 5))
#: Dos preguntas nuevas.
PREGUNTAS = 2


class Cuenta(NamedTuple):
    """Cada alimento ya limpio por los tres caminos, y el calendario sin las semanas vacías."""

    simples: list[Limpio]
    lunes: list[Limpio]
    previas: list[Limpio]
    cal: Calendario
    paradas: np.ndarray


# --- Leer ------------------------------------------------------------------------------------------------------------------

def _como_siea(fila: tuple) -> tuple:
    """``emmsa-ingreso.papa`` → ``ingreso.papa``; ``emmsa-precio.papa.blanca`` → ``precio-mayor.papa``. Con su nombre de siempre, las semanas se juntan con la regla de siempre."""
    que, clave, *_ = fila[0].split(".")
    return {"emmsa-ingreso": "ingreso", "emmsa-precio": "precio-mayor"}[que] + f".{clave}", *fila[1:]


def lee(carpeta: Path, cuales: Sequence[str]) -> dict[str, Alimento]:
    series = {s for a in cuales for s in (f"emmsa-ingreso.{a}", f"emmsa-precio.{a}.{VARIEDAD[a]}")}
    filas = [_como_siea(f) for f in solo(carpeta / ARCHIVO, series, LIMA) if DESDE <= f[2] <= HASTA + timedelta(days=DIAS - 1)]
    vista, semanas = Tabla(filas, Uso.PUBLICAR).verdad(), len(lunes_entre(DESDE, HASTA))
    def de(serie: str) -> tuple[np.ndarray, np.ndarray]:
        return tuple(_recorta(v, vista, DESDE, semanas) for v in (vista.de(serie, LIMA), vista.dias(serie, LIMA)))
    salen = {}
    for a in cuales:
        (toneladas, por_dia), (vale, cada_dia) = de(f"ingreso.{a}"), de(f"precio-mayor.{a}")
        salen[a] = Alimento(toneladas, vale, vale, np.zeros(0), por_dia, cada_dia)
    return salen


def con_los_que_hay(alimentos: Sequence[Alimento], cal: Calendario) -> list[Alimento]:
    """Lo que llegó de los demás, en promedio de los que ya estaban: el tomate no entraba a este mercado antes de julio de 2014."""
    xs = np.array([causa(a.llega, cal.sirve) for a in alimentos])
    def media(v: np.ndarray) -> np.ndarray:
        hay = np.isfinite(v)
        return np.divide(np.where(hay, v, 0).sum(0), hay.sum(0), out=np.full(v.shape[1], np.nan), where=hay.any(0))
    return [a._replace(otros=media(np.delete(xs, n, 0))) for n, a in enumerate(alimentos)]


# --- La cuenta -------------------------------------------------------------------------------------------------------------

def semanas_paradas(desde: date = DESDE, hasta: date = HASTA) -> np.ndarray:
    """La semana de la parada, la de antes, que mira el precio de esa, y la de después, cuando llega lo que se quedó."""
    return np.array([any(abs((s - p).days) <= DIAS for p in PARADAS) for s in lunes_entre(desde, hasta)])


def _sin_huecos(grupos: Sequence[list[Limpio]], cal: Calendario, paradas: np.ndarray) -> Cuenta:
    """Solo las semanas de las que salió algún caso, una detrás de otra."""
    quedan = np.unique(np.concatenate([l.semana for l in grupos[0]]))
    def corre(l: Limpio) -> Limpio:
        van = np.isin(l.semana, quedan)
        return Limpio(np.searchsorted(quedan, l.semana[van]), l.y[van], l.x[van], None if l.z is None else l.z[van])
    return Cuenta(*([corre(l) for l in grupo] for grupo in grupos), Calendario(cal.mes[quedan], cal.campania[quedan], cal.sirve[quedan]), paradas[quedan])


def cuenta(alimentos: Sequence[Alimento], cal: Calendario, paradas: np.ndarray) -> Cuenta:
    varios = con_los_que_hay(alimentos, cal)
    return _sin_huecos([[camino(a, cal) for a in varios] for camino in (simple, temprano, antes)], cal, paradas)


def _solo_en(c: Cuenta, semanas: np.ndarray) -> float:
    """Las semanas de antes se siguen comparando con todas: solo se deja de contar el caso."""
    return _centro([Limpio(l.semana[q], l.y[q], l.x[q]) for l in c.simples if (q := semanas[l.semana]).any()])


def _sin_cada(c: Cuenta, nombres: Sequence[str]) -> dict[str, float]:
    """Sin cada alimento y sin cada campaña."""
    return {**{f"sin {n}": _centro([l for k, l in enumerate(c.simples) if k != j]) for j, n in enumerate(nombres)},
            **{f"sin {a - 1}-{a}": _solo_en(c, c.cal.campania != a) for a in np.unique(c.cal.campania).tolist()}}


def _todos_a_la_vez(c: Cuenta) -> Cifra:
    """Sin lo que esa semana les pasó a todos. Pide semanas en que estén todos."""
    return ancha(por_semana_comun(c.simples, len(c.cal.mes)), c.cal)


def resume(alimentos: dict[str, Alimento], cal: Calendario, paradas: np.ndarray) -> dict:
    c = cuenta(list(alimentos.values()), cal, paradas)
    return {"cifra": ancha(c.simples, c.cal)._replace(p=corridos(c.simples, c.cal)), "lunes y martes": ancha(c.lunes, c.cal), "sin lo de todos": _todos_a_la_vez(c), "las dos semanas de antes": ancha(c.previas, c.cal),
            "sin paradas": _solo_en(c, ~c.paradas), "sin cada": _sin_cada(c, [*alimentos]), "por alimento": {n: _centro([l]) for n, l in zip(alimentos, c.simples)}, "casos": {n: len(l.y) for n, l in zip(alimentos, c.simples)}, "semanas": len(c.cal.mes)}


# --- Lo que se decide, escrito antes ---------------------------------------------------------------------------------------

def _lado(c: Cifra) -> float:
    return (c.rango[1] - c.rango[0]) / 2


def caben(c: Cifra) -> bool:
    """Si las dos cifras pueden ser la misma: se apartan menos que lo que se mueven las dos."""
    return abs(c.sube - SALIO.sube) <= float(np.hypot(_lado(c), _lado(SALIO)))


def _quieto(r: dict) -> bool:
    """En las dos semanas de antes el precio no se había movido: menos de un tercio de la cifra, o un rango que incluye el cero."""
    previo = r["las dos semanas de antes"]
    return abs(previo.sube) < r["cifra"].sube / 3 or previo.rango[0] <= 0 <= previo.rango[1]


def _no_es_la_parada(r: dict) -> bool:
    """Sin esas semanas quedan dos tercios de la cifra, como se pidió la primera vez."""
    return r["sin paradas"] >= 2 * r["cifra"].sube / 3


def las_verduras(r: dict) -> str:
    """``se repite``, ``la desmiente`` (todo su rango queda debajo de lo que dice la frase) o ``no alcanza``."""
    c = r["cifra"]
    if c.rango[1] < DICE:
        return "la desmiente"
    return "se repite" if c.rango[0] > 0 and c.p < 0.05 / PREGUNTAS and caben(c) and _quieto(r) and _no_es_la_parada(r) else "no alcanza"


def los_cinco(r: dict) -> list[str]:
    """Lo que no pasó. Con una basta para no decir nada de ellos. Se pide lo mismo que a las 25, salvo en lunes y martes: con cinco alimentos ese rango mide 14 puntos de punta a
    punta y no puede decidir, así que ahí se mira la cifra, que no baje de la mitad."""
    c = r["cifra"]
    piso = min(r[k].rango[0] for k in ("cifra", "sin lo de todos"))
    pide = {"piso": piso >= PISO, "azar": c.p < 0.05 / PREGUNTAS, "antes": _quieto(r), "paradas": _no_es_la_parada(r), "lunes y martes": r["lunes y martes"].sube >= c.sube / 2, "sin cada uno": min(r["sin cada"].values()) >= c.sube / 2}
    return [n for n, pasa in pide.items() if not pasa]


# --- Antes de abrir --------------------------------------------------------------------------------------------------------

def _corrido(a: Alimento, semanas: int) -> Alimento:
    """El precio corrido dentro de las semanas que tienen precio: los huecos se quedan en su sitio."""
    hay = np.flatnonzero(np.isfinite(a.precio))
    precio, dias = a.precio.copy(), a.dias_precio.copy()
    precio[hay], dias[hay] = np.roll(a.precio[hay], semanas), np.roll(a.dias_precio[hay], semanas, 0)
    return a._replace(precio=precio, dias_precio=dias)


def _medio(cifras: Sequence[Cifra]) -> float:
    return round(float(np.median([_lado(c) for c in cifras])), 2)


def _casos(salen: Sequence[Cuenta], nombres: Sequence[str]) -> dict[str, int]:
    return {n: int(np.median([len(c.simples[k].y) for c in salen])) for k, n in enumerate(nombres)}


def lo_que_se_veria(alimentos: dict[str, Alimento], cal: Calendario, corre: Sequence[int] = range(26, 180, 11)) -> dict:
    """Con los precios corridos medio año o más no hay nada que encontrar: lo que sale es el ruido. Da anchos, casos y nunca una cifra de verdad."""
    salen = [cuenta([_corrido(a, k) for a in alimentos.values()], cal, np.zeros(len(cal.mes), bool)) for k in corre]
    cifras, varios = [ancha(c.simples, c.cal) for c in salen], con_los_que_hay(list(alimentos.values()), cal)
    return {"fuerza de lunes y martes": {n: round(fuerza(a, cal)) for n, a in zip(alimentos, varios)}, "semanas": int(np.median([len(c.cal.mes) for c in salen])), "casos": _casos(salen, [*alimentos]),
            "medio rango": _medio(cifras), "lo que se aparta de cero": round(float(np.std([c.sube for c in cifras])), 2), "medio rango, lunes y martes": _medio([ancha(c.lunes, c.cal) for c in salen]),
            "medio rango, sin lo de todos": _medio([_todos_a_la_vez(c) for c in salen]), "medio rango, antes": _medio([ancha(c.previas, c.cal) for c in salen])}


def main(argv: list[str]) -> int:
    if len(argv) not in (1, 2):
        print(__doc__)
        return 2
    carpeta, cal = Path(argv[0]), calendario(DESDE, HASTA)
    grupos = {"las verduras": lee(carpeta, OTRA_VEZ), "los cinco": lee(carpeta, ALIMENTOS)}
    if argv[1:] == ["antes"]:
        print(json.dumps({n: lo_que_se_veria(g, cal) for n, g in grupos.items()}, ensure_ascii=False, indent=1))
        return 0
    salen = {n: resume(g, cal, semanas_paradas()) for n, g in grupos.items()}
    print(json.dumps(_plano({"las verduras": las_verduras(salen["las verduras"]), "los cinco, lo que no pasa": los_cinco(salen["los cinco"]), **{f"{n}, todo": r for n, r in salen.items()}}), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
