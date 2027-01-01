"""Si a Lima llega menos de un alimento, ¿cuánto sube su precio al por mayor, por lo menos?

La pregunta, las definiciones y lo que la haría caer se escribieron antes de juntar una tonelada con un precio (``docs/tablero/cadenas/metodos.md``, sección 6).

**Es un piso.** Comparar lo que llega con el precio mezcla dos direcciones. Si con el precio alto se manda más, si los que mandan ya sabían de la demanda o si la carga
está mal anotada, la cuenta simple se queda corta. Por eso dice «o más», y nunca «exactamente».

Dos cosas la exageran. **Quien guarda:** con el precio alto manda menos, porque espera que suba más. La mira ``menos_llega_corrige.py``, que corrige la respuesta de los
orígenes para los dos lados: el piso es la menor de las dos cifras; y ``guardar`` dice cuánto tendrían que guardar para que todo fuera eso. **Un anuncio** que sube el
precio y baja la carga, como un paro: ``por_semana_comun`` y ``susto``.

Uso, desde ``python/``: ``python -m enso.cadenas.menos_llega CARPETA``, con los archivos del SIEA. No lee 2026: ese año lo abre quien valida.
"""

from __future__ import annotations

import csv
import json
import sys
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .efectos_enlaces import PAREJAS
from .escasez import ALIMENTOS, campania, pascua
from .pronostico_panel import Tabla, Uso, Vista, lunes_entre, semana_de, solo

DESDE, HASTA = date(2019, 1, 7), date(2025, 12, 22)
#: La cuarentena de 2020. No hubo mercado como el de siempre.
CUARENTENA = (date(2020, 3, 9), date(2020, 7, 5))
#: Lo que sale de fábrica o se guarda meses: su precio no depende de lo que llegó esa semana.
DE_FABRICA = ("fideos", "azucar", "lenteja", "aceite", "arroz")
#: Navidad, Año Nuevo y Fiestas Patrias, y además el Viernes Santo: se compra de otra manera.
FIESTAS = ((12, 25), (1, 1), (7, 28))
LIMA, NO_SE_GUARDAN, SIN_CRISIS = "lima-mayor", "solo limón y tomate", "sin paros ni vías cortadas"
#: Contra cuántas semanas de antes se compara, cuántas de ellas tienen que valer, y de cuántas es el promedio del precio.
REZAGOS, MINIMO, LARGO = 4, 3, 26
#: Más de la mitad menos, o más del doble, cuenta como la mitad o el doble.
TOPE = float(np.log(2))
BLOQUES, VECES, LEJOS = (4, 8, 13), 2000, 26
#: La cifra de Student para 95 de cada 100 con pocas campañas: cuántas menos una → valor.
STUDENT = {4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306}
#: Una falta es la de la pregunta: 10 % menos. Y una semana es de falta general si les pasó a tres alimentos o más.
FALTA, GENERAL = float(np.log(0.9)), 3
#: Lo que se pide: cuántas faltas separadas, cuántas preguntas van ya, y el piso más bajo que se publica. Una noticia que hace esperar da de la nada entre 0,9 y 2,0.
CASOS, PREGUNTAS, PISO = 8, 11, 2.0
DIAS, HABILES, ATRAS = 7, 6, 7


class Alimento(NamedTuple):
    """Por semana: lo que llegó, su precio, el de una sola variedad y lo que mandó cada origen (origen, semana). Por día: (semana, día).
    ``otros``: cuánto llegó, en promedio, de los demás alimentos (``con_los_demas``)."""

    llega: np.ndarray
    precio: np.ndarray
    variedad: np.ndarray
    origenes: np.ndarray
    dias_llega: np.ndarray
    dias_precio: np.ndarray
    otros: np.ndarray = np.zeros(0)


class Calendario(NamedTuple):
    """``sirve``: las semanas que entran a la cuenta."""

    mes: np.ndarray
    campania: np.ndarray
    sirve: np.ndarray


class Limpio(NamedTuple):
    """Lo que queda de un alimento después de descontar lo escrito: una fila por caso. ``semana``: de qué semana es cada fila.
    ``z``: con qué se empuja la cuenta, si no es con ``x`` misma (variable instrumental)."""

    semana: np.ndarray
    y: np.ndarray
    x: np.ndarray
    z: np.ndarray | None = None

    @property
    def empuja(self) -> np.ndarray:
        return self.x if self.z is None else self.z


class Cifra(NamedTuple):
    """Cuánto sube el precio, en %, si llega 10 % menos; entre qué y qué (95 de cada 100), y cuántas veces de cada una saldría por azar."""

    sube: float
    rango: tuple[float, float]
    p: float | None = None


# --- El calendario y las semanas de antes ----------------------------------------------------------------------------------

def _es_fiesta(lunes: date) -> bool:
    dias = {lunes + timedelta(days=n) for n in range(DIAS)}
    return any(pascua(anio) - timedelta(days=2) in dias or any(date(anio, m, d) in dias for m, d in FIESTAS) for anio in {x.year for x in dias})


def calendario(desde: date = DESDE, hasta: date = HASTA) -> Calendario:
    semanas = lunes_entre(desde, hasta)
    fuera = [CUARENTENA[0] <= s <= CUARENTENA[1] or _es_fiesta(s) for s in semanas]
    return Calendario(np.array([(s + timedelta(days=3)).month for s in semanas]), np.array([campania(s) for s in semanas]), ~np.array(fuera))


def atras(v: np.ndarray, n: int) -> np.ndarray:
    """El valor de ``n`` semanas antes. Con ``n`` negativo, el de después."""
    sale = np.full(len(v), np.nan)
    if n >= 0:
        sale[n:] = v[:len(v) - n]
    else:
        sale[:n] = v[-n:]
    return sale


def _media(filas: np.ndarray, minimo: int) -> np.ndarray:
    hay = np.isfinite(filas).sum(0)
    return np.divide(np.nansum(filas, 0), hay, out=np.full(filas.shape[1], np.nan), where=hay >= minimo)


def de_antes(llega: np.ndarray, sirve: np.ndarray) -> np.ndarray:
    """El promedio de las cuatro semanas de antes, sin las de fiesta ni la cuarentena."""
    return _media(np.array([atras(np.where(sirve, llega, np.nan), n) for n in range(1, REZAGOS + 1)]), MINIMO)


def causa(llega: np.ndarray, sirve: np.ndarray) -> np.ndarray:
    """Cuánto llegó contra las cuatro semanas de antes, en logaritmo."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.clip(np.log(llega) - np.log(de_antes(llega, sirve)), -TOPE, TOPE)


def _cambio(precio: np.ndarray) -> np.ndarray:
    return np.log(precio) - atras(np.log(precio), 1)


def _descuenta(x: np.ndarray, a: Alimento, desde: int = 1) -> np.ndarray:
    """(semana, lo que se descuenta): las semanas de antes de las dos cosas, qué tan lejos estaba el precio de su promedio largo, y lo que llegó de los otros cuatro esa
    semana y la anterior. ``desde``: cuántas semanas antes empieza lo del precio."""
    log, cambio = np.log(a.precio), _cambio(a.precio)
    lejos = atras(log, desde) - _media(np.array([atras(log, n) for n in range(desde, desde + LARGO)]), LARGO // 2)
    return np.column_stack([*(np.nan_to_num(atras(x, n)) for n in range(1, REZAGOS + 1)), *(np.nan_to_num(atras(cambio, n)) for n in range(desde, desde + REZAGOS)), lejos,
                            a.otros, np.nan_to_num(atras(a.otros, 1))])


# --- La cuenta -------------------------------------------------------------------------------------------------------------

def _meses(mes: np.ndarray) -> np.ndarray:
    return (mes[:, None] == np.unique(mes)).astype(float)


def limpia(y: np.ndarray, x: np.ndarray, descuenta: np.ndarray, cal: Calendario, semana: np.ndarray | None = None) -> Limpio:
    """Quita de las dos cosas lo que se descuenta y el mes. ``x``: (caso, causas)."""
    de = np.arange(len(y)) if semana is None else semana
    entra = cal.sirve[de] & np.isfinite(y) & np.isfinite(x).all(1) & np.isfinite(descuenta).all(1)
    base, _ = np.linalg.qr(np.column_stack([descuenta, _meses(cal.mes[de])])[entra])
    y, x = y[entra], x[entra]
    return Limpio(de[entra], y - base @ (base.T @ y), x - base @ (base.T @ x))


def _sumas(l: Limpio, semanas: int) -> tuple[np.ndarray, np.ndarray]:
    """Por semana, lo que hace falta para la pendiente: así volver a sortear semanas es volver a sumar."""
    k = l.x.shape[1]
    xx, xy = np.zeros((semanas, k, k)), np.zeros((semanas, k))
    np.add.at(xx, l.semana, l.empuja[:, :, None] * l.x[:, None, :])
    np.add.at(xy, l.semana, l.empuja * l.y[:, None])
    return xx, xy


def _pendientes(xx: np.ndarray, xy: np.ndarray) -> np.ndarray:
    """Con el signo cambiado: cuánto sube el precio si llega menos."""
    return -np.linalg.solve(xx, xy[..., None])[..., 0]


def por10(b: float) -> float:
    """De la pendiente a cuánto sube el precio, en %, si llega 10 % menos."""
    return float(100 * (0.9 ** -b - 1))


def _sorteados(sumas: Sequence[tuple[np.ndarray, np.ndarray]], semanas: np.ndarray) -> np.ndarray:
    """(vez, alimento, causa). ``semanas``: (vez, semana), las mismas para todos los alimentos: una semana mala lo es para todos."""
    return np.stack([_pendientes(xx[semanas].sum(1), xy[semanas].sum(1)) for xx, xy in sumas], axis=1)


def _bloques(largo: int, semanas: int, veces: int, rng: np.random.Generator) -> np.ndarray:
    empieza = rng.integers(0, semanas, (veces, -(-semanas // largo)))
    return ((empieza[..., None] + np.arange(largo)) % semanas).reshape(veces, -1)[:, :semanas]


def _sin_campania(sumas: Sequence[tuple[np.ndarray, np.ndarray]], cal: Calendario, pesa: np.ndarray) -> float:
    """El error que sale de quitar una campaña cada vez, ya por la cifra de Student."""
    salen = []
    for c in np.unique(cal.campania):
        queda = cal.campania != c
        salen.append((np.array([_pendientes(xx[queda].sum(0), xy[queda].sum(0)) for xx, xy in sumas]) * pesa).sum())
    n = len(salen)
    return STUDENT[n - 1] * float(np.sqrt((n - 1) / n * ((np.array(salen) - np.mean(salen)) ** 2).sum()))


def _iguales(alimentos: int, causas: int, cual: int = 0) -> np.ndarray:
    """Todos los alimentos pesan lo mismo."""
    pesa = np.zeros((alimentos, causas))
    pesa[:, cual] = 1 / alimentos
    return pesa


def junta(limpios: Sequence[Limpio], cal: Calendario, pesa: np.ndarray | None = None, veces: int = VECES) -> Cifra:
    """La cifra y el rango más ancho de cuatro: bloques de 4, 8 y 13 semanas, y sin cada campaña. ``pesa``: (alimento, causa)."""
    pesa = _iguales(len(limpios), limpios[0].x.shape[1]) if pesa is None else pesa
    semanas, rng = len(cal.mes), np.random.default_rng(1)
    sumas = [_sumas(l, semanas) for l in limpios]
    b = float((np.array([_pendientes(xx.sum(0), xy.sum(0)) for xx, xy in sumas]) * pesa).sum())
    lado = _sin_campania(sumas, cal, pesa)
    bordes = [(b - lado, b + lado)]
    for largo in BLOQUES:
        salen = (_sorteados(sumas, _bloques(largo, semanas, veces, rng)) * pesa).sum((1, 2))
        bordes.append(tuple(np.quantile(salen, [0.025, 0.975])))
    return Cifra(por10(b), (por10(min(x for x, _ in bordes)), por10(max(x for _, x in bordes))))


def corridos(limpios: Sequence[Limpio], cal: Calendario, pesa: np.ndarray | None = None) -> float:
    """p: en cuántos de todos los corrimientos del precio, de 26 semanas en adelante e igual para los cinco, sale algo tan lejos de cero."""
    pesa = _iguales(len(limpios), limpios[0].x.shape[1]) if pesa is None else pesa
    semanas = len(cal.mes)
    enteros = []
    for l in limpios:
        y, x, z = np.zeros(semanas), np.zeros((semanas, l.x.shape[1])), np.zeros((semanas, l.x.shape[1]))
        y[l.semana], x[l.semana], z[l.semana] = l.y, l.x, l.empuja
        enteros.append((y, x, z))
    def sale(k: int) -> float:
        return float((np.array([_pendientes(z.T @ x, z.T @ np.roll(y, k)) for y, x, z in enteros]) * pesa).sum())
    azar = np.array([sale(k) for k in range(LEJOS, semanas - LEJOS)])
    return float((1 + (abs(azar) >= abs(sale(0))).sum()) / (1 + len(azar)))


# --- La pregunta principal y lo que no debe moverse ------------------------------------------------------------------------

def con_los_demas(alimentos: Sequence[Alimento], cal: Calendario) -> list[Alimento]:
    """A cada uno le pone lo que llegó, en promedio, de los otros. Cuando faltan todos a la vez, uno empuja el precio del otro, y sin descontarlo la cuenta se lo carga a él."""
    xs = np.array([causa(a.llega, cal.sirve) for a in alimentos])
    return [a._replace(otros=np.delete(xs, n, 0).mean(0)) for n, a in enumerate(alimentos)]


def simple(a: Alimento, cal: Calendario, despues: int = 0) -> Limpio:
    """La cuenta escrita. ``despues``: a cuántas semanas se mira el precio."""
    x = causa(a.llega, cal.sirve)
    y = atras(np.log(a.precio), -despues) - atras(np.log(a.precio), 1)
    return limpia(y, x[:, None], _descuenta(x, a), cal)


def antes(a: Alimento, cal: Calendario) -> Limpio:
    """E2: el cambio del precio en la semana **anterior** a la falta. Ese cambio no va entre lo que se descuenta: saldría cero por álgebra."""
    x = causa(a.llega, cal.sirve)
    return limpia(atras(_cambio(a.precio), 1), x[:, None], _descuenta(x, a, 2), cal)


def otros_frescos(varios: Sequence[Alimento], n: int, cal: Calendario) -> Limpio:
    """E3: lo que cambia, en promedio, el precio de los otros cuatro cuando falta este, descontando lo que llegó de ellos. Es justo lo que movería un susto."""
    x = causa(varios[n].llega, cal.sirve)
    cambio = np.mean([_cambio(a.precio) for k, a in enumerate(varios) if k != n], axis=0)
    return limpia(cambio, x[:, None], _descuenta(x, varios[n]), cal)


def de_fabrica(a: Alimento, otros: Sequence[np.ndarray], cal: Calendario) -> Limpio:
    """Aparte, sin que decida: cinco alimentos de fábrica o de afuera. Su precio casi no se mueve, así que no salir no dice mucho."""
    x = causa(a.llega, cal.sirve)
    return limpia(np.mean([_cambio(p) for p in otros], axis=0), x[:, None], _descuenta(x, a), cal)


def faltas(a: Alimento, cal: Calendario) -> int:
    """E1: semanas con 10 % menos o peor, separadas por cuatro o más."""
    cuenta, ultima = 0, -REZAGOS
    for s in np.flatnonzero(cal.sirve & (causa(a.llega, cal.sirve) <= FALTA)):
        if s - ultima >= REZAGOS:
            cuenta, ultima = cuenta + 1, int(s)
    return cuenta


def sin_el_mayor(a: Alimento, cal: Calendario) -> Limpio:
    """E5: cuánto pesa lo que falta de los demás orígenes, con lo del que más manda puesto aparte. Quitarlo sin más dejaría la falta mal medida, y saldría menos de la
    mitad aunque todo estuviera bien. Las dos en partes de lo que llega de todos."""
    usual, mayor = de_antes(a.llega, cal.sirve), a.origenes[np.nansum(a.origenes, 1).argmax()]
    aporte = np.array([(v - de_antes(v, cal.sirve)) / usual for v in (a.llega - mayor, mayor)]).T
    return limpia(_cambio(a.precio), aporte, _descuenta(causa(a.llega, cal.sirve), a), cal)


def generales(alimentos: Sequence[Alimento], cal: Calendario) -> np.ndarray:
    """Las semanas en que faltaron tres alimentos o más a la vez: ahí puede haber pasado otra cosa."""
    return np.sum([causa(a.llega, cal.sirve) <= FALTA for a in alimentos], axis=0) >= GENERAL


def _centro(limpios: Sequence[Limpio]) -> float:
    return por10(float(np.mean([_pendientes(l.x.T @ l.x, l.x.T @ l.y)[0] for l in limpios])))


def sin_cada(alimentos: dict[str, Alimento], cal: Calendario, crisis: np.ndarray) -> dict[str, float]:
    """E5: la cifra sin cada alimento, con los dos que no se guardan, sin cada campaña, sin las semanas de paro o de vía cortada, sin las de falta general y sin el origen
    mayor de cada uno."""
    ls = {n: simple(a, cal) for n, a in alimentos.items()}
    salen = {f"sin {n}": _centro([l for m, l in ls.items() if m != n]) for n in ls}
    salen[NO_SE_GUARDAN] = _centro([ls[n] for n in ("limon", "tomate")])
    varios = list(alimentos.values())
    def solo_en(semanas: np.ndarray) -> float:
        return _centro([simple(a, cal._replace(sirve=cal.sirve & semanas)) for a in varios])
    salen |= {f"sin {c - 1}-{c}": solo_en(cal.campania != c) for c in np.unique(cal.campania).tolist()}
    salen[SIN_CRISIS] = solo_en(~crisis)
    salen["sin las semanas en que faltaron tres o más"] = solo_en(~generales(varios, cal))
    return {**salen, "sin el origen mayor": _centro([sin_el_mayor(a, cal) for a in varios])}


# --- Los otros dos caminos y el susto --------------------------------------------------------------------------------------

def por_semana_comun(limpios: Sequence[Limpio], semanas: int) -> list[Limpio]:
    """E6: descontando lo que esa semana les pasó a los cinco a la vez. Solo semanas en que están todos."""
    en = [np.isin(np.arange(semanas), l.semana) for l in limpios]
    todos = np.flatnonzero(np.logical_and.reduce(en))
    donde = [np.searchsorted(l.semana, todos) for l in limpios]
    y, x = np.array([l.y[d] for l, d in zip(limpios, donde)]), np.array([l.x[d] for l, d in zip(limpios, donde)])
    return [Limpio(todos, yy, xx) for yy, xx in zip(y - y.mean(0), x - x.mean(0))]


def _desde_el_ultimo(v: np.ndarray, hay: np.ndarray, rezago: int) -> np.ndarray:
    """La suma de ``v`` de los días que van desde el anterior con precio hasta este, ``rezago`` días antes. ``nan`` si falta alguno."""
    def tramo(x: np.ndarray) -> np.ndarray:
        suma = np.concatenate([np.full(rezago, np.nan), np.cumsum(x)[:len(x) - rezago]])[hay]
        return suma - atras(suma, 1)
    return np.where(tramo(np.isnan(v).astype(float)) == 0, tramo(np.nan_to_num(v)), np.nan)


def reparto(a: Alimento, cal: Calendario) -> np.ndarray:
    """Qué parte de la semana llega cada día."""
    enteras = a.dias_llega[cal.sirve & np.isfinite(a.dias_llega).all(1)]
    return enteras.sum(0) / enteras.sum()


def _pesa_dias(parte: np.ndarray) -> np.ndarray:
    """Con 10 % menos cada día de la semana, cuánto pone cada rezago en el precio medio de lunes a sábado."""
    llego = np.array([[parte[j - k] if j >= k else 0.0 for j in range(HABILES)] for k in range(ATRAS)])
    return llego.cumsum(1).mean(1)


def por_dia(a: Alimento, cal: Calendario) -> Limpio:
    """E6: la carga de esta noche salió ayer o antes, así que no responde al precio de hoy. Sale con una sola causa: la suma de los días, con el peso que da la semana."""
    usual = np.array([de_antes(d, cal.sirve) for d in a.dias_llega.T]).T
    falta = ((a.dias_llega - usual) / usual.sum(1, keepdims=True)).ravel()
    precio = np.where(np.arange(DIAS) < HABILES, a.dias_precio, np.nan).ravel()
    hay = np.isfinite(precio)
    log = np.log(precio[hay])
    x = np.array([_desde_el_ultimo(falta, hay, k) for k in range(ATRAS)]).T
    cambio, dia = log - atras(log, 1), np.flatnonzero(hay)
    lejos = atras(log, 1) - _media(np.array([atras(log, n) for n in range(1, LARGO * HABILES + 1)]), LARGO)
    antes_ = [np.nan_to_num(atras(cambio, n)) for n in range(1, HABILES + 1)]
    return limpia(cambio, x, np.column_stack([*antes_, lejos, a.otros[dia // DIAS], *((dia % DIAS == d).astype(float) for d in range(1, HABILES))]), cal, dia // DIAS)


def junta_dias(alimentos: Sequence[Alimento], cal: Calendario) -> Cifra:
    pesa = np.array([_pesa_dias(reparto(a, cal)) for a in alimentos]) / len(alimentos)
    return junta([por_dia(a, cal) for a in alimentos], cal, pesa, VECES // 4)


def susto(limpios: Sequence[Limpio], semanas: int) -> float:
    """E7: cuánto tendría que subir el precio, en %, por el solo anuncio de algo que baja 10 % la carga de los cinco, para que la cifra entera fuera eso."""
    comun = [l.x[np.searchsorted(l.semana, s.semana), 0] - s.x[:, 0] for l, s in zip(limpios, por_semana_comun(limpios, semanas))]
    b = [float(_pendientes(l.x.T @ l.x, l.x.T @ l.y)[0] * (l.x[:, 0] @ l.x[:, 0]) / len(l.x) / (c @ c / len(c))) for l, c in zip(limpios, comun)]
    return por10(float(np.mean(b)))


def guardar(limpios: Sequence[Limpio]) -> float:
    """E7: cuánto menos tendrían que mandar, en %, esa misma semana, con un precio 10 % más alto, para que la cifra entera fuera eso."""
    return 10 * float(np.mean([-(l.x[:, 0] @ l.y) / (l.y @ l.y) for l in limpios]))


# --- Los dos aceleradores --------------------------------------------------------------------------------------------------

def ya_faltaba(a: Alimento, cal: Calendario) -> np.ndarray:
    """Si las cuatro semanas de antes ya traían 10 % menos que ese mes en los otros años, cada año llevado a su tamaño."""
    propio = _media(np.array([atras(np.where(cal.sirve, a.llega, np.nan), n) for n in range(-LARGO, LARGO + 1)]), LARGO)
    parte = a.llega / propio
    usual = np.array([np.nanmean(parte[cal.sirve & (cal.mes == m) & (cal.campania != c)]) for m, c in zip(cal.mes, cal.campania)])
    with np.errstate(invalid="ignore"):
        return de_antes(a.llega, cal.sirve) / propio / usual <= 0.9


def acelera(a: Alimento, cal: Calendario, cual: np.ndarray) -> Limpio:
    """Dos causas: lo que llegó, y lo mismo solo en las semanas de ``cual``. La segunda es cuánto más pesa en ellas."""
    x, d = causa(a.llega, cal.sirve), cual.astype(float)
    return limpia(_cambio(a.precio), np.column_stack([x, x * d]), np.column_stack([_descuenta(x, a), d]), cal)


def aceleradores(alimentos: Sequence[Alimento], cal: Calendario) -> dict[str, dict]:
    salen = {}
    for nombre, cual in (("yaFaltaba", [ya_faltaba(a, cal) for a in alimentos]), ("faltaContraSobra", [causa(a.llega, cal.sirve) < 0 for a in alimentos])):
        ls, n = [acelera(a, cal, c) for a, c in zip(alimentos, cual)], len(alimentos)
        mas = _iguales(n, 2, 1)
        salen[nombre] = {"semanas": [int((c & cal.sirve).sum()) for c in cual], "sin": junta(ls, cal), "con": junta(ls, cal, _iguales(n, 2) + mas),
                         "diferencia": junta(ls, cal, mas)._replace(p=corridos(ls, cal, mas))}
    return salen


# --- Los archivos ----------------------------------------------------------------------------------------------------------

def _recorta(v: np.ndarray, vista: Vista, desde: date, semanas: int) -> np.ndarray:
    """Desde el primer lunes y hasta el último. Un archivo que no llega hasta ahí no sirve."""
    empieza = semana_de(desde) - vista.primera
    if empieza < 0 or empieza + semanas > len(v):
        raise ValueError(f"los datos van de la semana {vista.primera} a la {vista.primera + len(v)}, y hacen falta {semanas} desde el {desde}")
    return v[empieza:empieza + semanas]


def _por_origen(carpeta: Path, nombre: str, desde: date, hasta: date) -> np.ndarray:
    """(origen, semana): los departamentos y lo que queda. Un origen sin fila esa semana no mandó nada."""
    entero, resto = f"origen.{nombre}", f"origen.{nombre}.resto"
    filas = [f for f in solo(carpeta / "siea-origen.csv.gz", {entero, resto}) if f[2] <= hasta + timedelta(days=6) and (f[0] == entero and len(f[1]) == 2 or (f[0], f[1]) == (resto, "PE"))]
    vista = Tabla(filas, Uso.PUBLICAR).verdad()
    return np.nan_to_num(np.array([_recorta(vista.de(*c), vista, desde, len(lunes_entre(desde, hasta))) for c in vista.claves]))


def lee(carpeta: Path, desde: date = DESDE, hasta: date = HASTA) -> tuple[dict[str, Alimento], list[np.ndarray]]:
    """Los cinco alimentos, y el precio por semana de los de fábrica. Lo de después de ``hasta`` no se lee."""
    nombres, semanas = (*ALIMENTOS, *DE_FABRICA), len(lunes_entre(desde, hasta))
    filas = [*solo(carpeta / "siea-ingreso.csv.gz", {f"ingreso.{a}" for a in ALIMENTOS}, LIMA), *solo(carpeta / "siea-precio-lima.csv.gz", {f"precio-mayor.{a}" for a in (*nombres, *(v for _, v in PAREJAS.values()))}, LIMA)]
    vista = Tabla([f for f in filas if f[2] <= hasta + timedelta(days=6)], Uso.PUBLICAR).verdad()
    def semana(serie: str) -> np.ndarray:
        return _recorta(vista.de(serie, LIMA), vista, desde, semanas)
    def dias(serie: str) -> np.ndarray:
        return _recorta(vista.dias(serie, LIMA), vista, desde, semanas)
    return ({a: Alimento(semana(f"ingreso.{a}"), semana(f"precio-mayor.{a}"), semana(f"precio-mayor.{PAREJAS[a][1]}"), _por_origen(carpeta, a, desde, hasta), dias(f"ingreso.{a}"), dias(f"precio-mayor.{a}"))
             for a in ALIMENTOS}, [semana(f"precio-mayor.{a}") for a in DE_FABRICA])


def semanas_de_crisis(carpeta: Path, desde: date = DESDE, hasta: date = HASTA) -> np.ndarray:
    """Las semanas con un bloqueo o una vía cortada en algún departamento. Una que no está puede ser una que nadie miró."""
    with open(carpeta / "semanas-crisis.csv", encoding="utf-8", newline="") as f:
        son = {date.fromisoformat(x["semana"]) for x in csv.DictReader(f) if x["causa"] in ("bloqueo", "via-cortada")}
    return np.array([s in son for s in lunes_entre(desde, hasta)])


def resume(alimentos: dict[str, Alimento], fabrica: Sequence[np.ndarray], cal: Calendario, crisis: np.ndarray) -> dict:
    """Todo lo que la pregunta escribió."""
    from .menos_llega_corrige import corregida
    varios, semanas = con_los_demas(list(alimentos.values()), cal), len(cal.mes)
    alimentos = dict(zip(alimentos, varios))
    ls = [simple(a, cal) for a in varios]
    return {"cifra": junta(ls, cal)._replace(p=corridos(ls, cal)), "porAlimento": {n: junta([l], cal)._replace(p=corridos([l], cal)) for n, l in zip(alimentos, ls)},
            "E1": {n: faltas(a, cal) for n, a in alimentos.items()}, "E2": junta([antes(a, cal) for a in varios], cal),
            "E3": junta([otros_frescos(varios, n, cal) for n in range(len(varios))], cal), "de fábrica": junta([de_fabrica(a, fabrica, cal) for a in varios], cal),
            "E5": sin_cada(alimentos, cal, crisis), "E7": {"susto": susto(ls, semanas), "guardar": guardar(ls)},
            "E6": {"por día": junta_dias(varios, cal), "sin lo de todos": junta(por_semana_comun(ls, semanas), cal)}, "corregida": corregida(varios, cal),
            "una variedad": junta([simple(a._replace(precio=a.variedad), cal) for a in varios], cal),
            "aceleradores": aceleradores(varios, cal), "despues": [junta([simple(a, cal, h) for a in varios], cal) for h in range(1, REZAGOS + 1)]}


# --- Lo que se decide, escrito antes ---------------------------------------------------------------------------------------

def piso(r: dict) -> float:
    """El más bajo de los bordes de abajo de los tres caminos; y si corregida por quien guarda sale todavía menos, esa."""
    return min(r["corregida"].sube, *(c.rango[0] for c in (r["cifra"], *r["E6"].values())))


def fallas(r: dict) -> list[str]:
    """Lo que no pasó. Con E2 o E3 la palabra baja a ``asociacion``; con cualquier otra no se publica."""
    sube, sin = r["cifra"].sube, r["E5"]
    pide = {"E1": min(r["E1"].values()) >= CASOS, "E2": abs(r["E2"].sube) < sube / 3, "E3": abs(r["E3"].sube) < sube / 3 and r["E3"].rango[1] < sube,
            "E4": r["cifra"].p < 0.05 / PREGUNTAS, "E5": min(sin.values()) >= sube / 2, "sin paros": sin[SIN_CRISIS] >= 2 * sube / 3, "piso": piso(r) >= PISO}
    return [nombre for nombre, pasa in pide.items() if not pasa]


def palabra(r: dict) -> str:
    mal = set(fallas(r))
    return "efecto" if not mal else "asociacion" if mal <= {"E2", "E3"} else "no-se-ve"


def _plano(x: object) -> object:
    """Con un decimal, para leerlo."""
    if isinstance(x, Cifra):
        return {"sube": round(x.sube, 1), "rango": [round(v, 1) for v in x.rango], **({"p": round(x.p, 4)} if x.p is not None else {})}
    if isinstance(x, dict):
        return {k: _plano(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plano(v) for v in x]
    return round(x, 1) if isinstance(x, float) else x


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    carpeta = Path(argv[0])
    r = resume(*lee(carpeta), calendario(), semanas_de_crisis(carpeta))
    print(json.dumps(_plano({"palabra": palabra(r), "piso": piso(r), "no pasan": fallas(r), **r}), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
