"""Mueve la lluvia que ve el radar y dice qué tan probable es que llegue a cada lugar, y cuándo (docs/tormentas.md, D11).

Tres pasos. *Movimiento:* flujo óptico entre las últimas imágenes, el mismo del satélite (``tormentas/movimiento.py``). *Arrastre:* la última imagen se
mueve por ese flujo hasta 2 horas (Germann y Zawadzki, 2002). *Probabilidad:* cuánta lluvia llega a los alrededores de
cada lugar y si viene creciendo se pasa a una probabilidad con una regresión ajustada con días ya vistos. Sin ese ajuste no se da
ningún porcentaje: se dice hacia dónde va la lluvia y nada más.

El arrastre no hace nacer tormentas ni las apaga. Por eso vale una o dos horas, y lo de 3 a 6 horas lo da el satélite con los modelos del tiempo."""
from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
from typing import NamedTuple, Optional

import cv2
import numpy as np

from ..tormentas import celulas, movimiento
from .rejilla import REJILLAS, Rejilla, alcanza, en_celdas

PASO = movimiento.PASO_MIN
#: Minutos entre la imagen y que alguien vea el pronóstico: lo que ya pasó no es un acierto. El SENAMHI tarda unos 7 en publicarla (en Lima, de 6 a 22), se
#: baja y se calcula cada 5, y la página la pide cada 5.
DEMORA_MIN = {"PIU": 20, "ICA": 20, "LIM": 30}
#: Minutos desde la imagen. Son «los próximos 30 minutos», «de 30 a 60», «de 60 a 90» y «de 90 a 120» de quien la mira.
VENTANAS = {1: (15, 45), 2: (45, 75), 3: (75, 105), 4: (105, 135)}
HASTA = VENTANAS[4][1]
UMBRALES = {"lluvia": 1.0, "fuerte": 5.0}  # mm/h
#: La más nueva y las de los 40 minutos anteriores, si las hay, una cada 10 minutos.
ATRAS = (40, 30, 20, 10)
SEGUIDAS = timedelta(minutes=45)
JUNTAS = timedelta(minutes=8)  # con menos entre dos imágenes, una celda de error ya parece viento
#: Celdas que se promedian para el movimiento de cerca y el de lejos: unos 50 y 150 km en Piura, 11 y 33 en Lima.
ANCHOS = (24, 72)
#: Celdas desde el borde del alcance en que el movimiento medido todavía no vale entero: media ventana del flujo óptico.
BORDE = 12
RASGOS = ("llega", "parte", "zona", "cambio")
#: Si de los alrededores de donde viene el aire falta más que esto, no se sabe.
FALTA = 0.5
ECO = 0.1  # mm/h: lo más débil que une un eco con el de al lado
#: Qué parte de los minutos que faltan se da de margen a cada lado. El seguimiento de tormentas del servicio de Estados Unidos se aparta en promedio 9 km a
#: los 30 minutos y 16 km a los 60 (Johnson y otros, 1998, y Cornell, 2012): a 40 km/h, 13 y 24 minutos. El examen dice cuántas llegaron en ese rato.
MARGEN = 0.4


class Cuadro(NamedTuple):
    hora: datetime
    lluvia: np.ndarray  # mm/h por celda, NaN donde no se sabe


def elige(cuadros: list[Cuadro]) -> list[Cuadro]:
    """De las que hay, la última y las más cercanas a 10, 20, 30 y 40 minutos antes. En orden, sin repetir."""
    ultima = cuadros[-1].hora
    antes = [c for c in cuadros if JUNTAS <= ultima - c.hora <= SEGUIDAS]
    tomadas = {min(range(len(antes)), key=lambda i: abs((ultima - antes[i].hora) - timedelta(minutes=m))) for m in ATRAS if antes}
    return [*(antes[i] for i in sorted(tomadas)), cuadros[-1]]


def sin_sueltos(lluvia: np.ndarray, celdas: int) -> np.ndarray:
    """Seco donde el eco tiene menos de tantas celdas seguidas. Un centro chico dentro de una lluvia débil y ancha se queda: lo que se mide es el eco entero."""
    _, numero, medidas, _ = cv2.connectedComponentsWithStats((np.nan_to_num(lluvia) >= ECO).astype(np.uint8), connectivity=8)
    chico = medidas[:, cv2.CC_STAT_AREA] < celdas
    chico[0] = False  # el fondo
    return np.where(chico[numero], 0, lluvia).astype(np.float32)


def de_la_imagen(clave: str, lluvia: np.ndarray, fijos: Optional[np.ndarray] = None) -> np.ndarray:
    """De mm/h por punto del mapa a mm/h por celda, sin cerros ni ecos sueltos: un avión, un barco o un cerro lejano marcan como una lluvia muy chica."""
    r = REJILLAS[clave]
    return sin_sueltos(en_celdas(clave, lluvia, fijos), r.celdas_de(r.minimo))


def rellena(lluvia: np.ndarray, km: float) -> np.ndarray:
    """Sin NaN: encima del radar y donde hay cerros, el promedio de lo que se ve a unos 10 km; fuera del alcance, seco."""
    hay = np.isfinite(lluvia)
    parte, suma = (movimiento.suaviza(x.astype(np.float32), 5 / km) for x in (hay, np.nan_to_num(lluvia)))
    return np.where(hay, lluvia, np.where(parte > 0.02, suma / np.maximum(parte, 1e-6), 0)).astype(np.float32)


def _disco(km: float, lado: float) -> np.ndarray:
    n = 2 * int(round(km / lado)) + 1
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))


def cerca(campo: np.ndarray, km: float, lado: float) -> np.ndarray:
    """El máximo a menos de ``km``."""
    return cv2.dilate(campo.astype(np.float32), _disco(km, lado))


def alrededor(campo: np.ndarray, km: float, lado: float) -> np.ndarray:
    n = 2 * int(round(km / lado)) + 1
    return cv2.blur(campo.astype(np.float32), (n, n), borderType=cv2.BORDER_CONSTANT)


class Arrastre(NamedTuple):
    """``pasos[k]``: la lluvia dentro de ``k`` veces 10 minutos. ``sabe[k]``: qué parte de los alrededores de cada celda viene de donde
    el radar ve. ``v``: el movimiento, en celdas cada 10 minutos."""

    rejilla: Rejilla
    hora: datetime
    v: np.ndarray
    pasos: list[np.ndarray]
    sabe: list[np.ndarray]
    cambio: list[np.ndarray]
    cuadros: list[Cuadro]


@lru_cache(maxsize=None)
def _fia(clave: str) -> np.ndarray:
    """Cuánto creerle al movimiento medido en cada celda. En el borde del alcance la lluvia se corta siempre en el mismo sitio y parece quieta, y
    el centro de Lima está ahí: cerca del borde manda lo medido más adentro."""
    adentro = cv2.distanceTransform(np.pad(alcanza(clave), 1).astype(np.uint8), cv2.DIST_L2, 5)[1:-1, 1:-1]
    return np.clip(adentro / BORDE, 0, 1).astype(np.float32) ** 2


def _cambio(r: Rejilla, usa: list[Cuadro], campos: list[np.ndarray]) -> np.ndarray:
    """Si la lluvia de alrededor creció o bajó, como logaritmo del cociente por media hora. 0 si hay una sola imagen."""
    minutos = (usa[-1].hora - usa[0].hora).total_seconds() / 60
    if minutos < PASO:
        return np.zeros_like(campos[-1])
    ahora, antes = (alrededor(x, r.zonas[1], r.km) + 0.05 for x in (campos[-1], campos[0]))
    return np.log(ahora / antes) * 30 / minutos


def arrastra(clave: str, cuadros: list[Cuadro], quieta: bool = False) -> Arrastre:
    """``quieta``: sin moverla, para comparar. Es la vara más simple: que siga lloviendo donde llueve."""
    r, usa = REJILLAS[clave], elige(cuadros)
    campos = [rellena(c.lluvia, r.km) for c in usa]
    llueve = len(usa) > 1 and max(float(c.max()) for c in campos) >= 0.1
    v = movimiento.flujo([c.hora for c in usa], campos, r.km, ANCHOS, _fia(clave)) if llueve and not quieta else np.zeros((r.filas, r.columnas, 2), np.float32)
    ve, cambio = alrededor(alcanza(clave), r.zonas[0], r.km) / np.maximum(alrededor(np.ones(v.shape[:2]), r.zonas[0], r.km), 1e-6), _cambio(r, usa, campos)
    origen = movimiento.origenes(v, HASTA // PASO) if v.any() else []

    def todos(campo: np.ndarray) -> list[np.ndarray]:
        return [campo, *(cv2.remap(campo, *o, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0) for o in origen)] or [campo]

    def largo(lista: list[np.ndarray]) -> list[np.ndarray]:
        return lista if len(lista) > 1 else lista * (HASTA // PASO + 1)
    sabe = largo(todos(ve))
    if len(usa) == 1 and not quieta:  # con una sola imagen no se ve hacia dónde va: después de ella no se sabe nada
        sabe = [ve, *[np.zeros_like(ve)] * (HASTA // PASO)]
    return Arrastre(r, usa[-1].hora, v, largo(todos(campos[-1])), sabe, largo(todos(cambio)), usa)


def en_ventana(numero: int) -> range:
    """Los pasos de 10 minutos que caen en esa ventana."""
    desde, hasta = VENTANAS[numero]
    return range(desde // PASO + 1, hasta // PASO + 1)


def rasgos(a: Arrastre, numero: int, umbral: float) -> np.ndarray:
    """``[fila, columna, rasgo]`` de una ventana: la más fuerte que llega cerca, qué parte de los alrededores pasa el umbral, cuánto llueve en la
    zona y si crece."""
    r, pasos = a.rejilla, en_ventana(numero)
    medio = pasos[len(pasos) // 2]
    llega = np.max([a.pasos[k] for k in pasos], 0)
    return np.stack([np.log(cerca(llega, r.cerca, r.km) + 0.1), np.log(alrededor(llega >= umbral, r.zonas[0], r.km) + 3e-3),
                     np.log(alrededor(a.pasos[medio], r.zonas[1], r.km) + 1e-2), a.cambio[medio]], -1)


def mezcla(movida: np.ndarray, quieta: np.ndarray) -> np.ndarray:
    """Los rasgos con la lluvia movida y con la lluvia donde está ahora. Entre los cerros se queda quieta y en la costa cruza: el ajuste decide cuánto pesa
    cada una."""
    return np.concatenate([movida, quieta[..., :3]], -1)


def se_sabe(a: Arrastre, numero: int) -> np.ndarray:
    return np.min([a.sabe[k] for k in en_ventana(numero)], 0) >= 1 - FALTA


def probabilidad(x: np.ndarray, pesos: list[float]) -> np.ndarray:
    """``pesos``: el fijo y uno por rasgo."""
    return 1 / (1 + np.exp(-np.clip(pesos[0] + x @ np.asarray(pesos[1:], np.float32), -30, 30)))


class Llegada(NamedTuple):
    """Minutos desde la imagen. 0: ya llueve."""

    minutos: int
    maximo: float

    @property
    def entre(self) -> tuple[float, float]:
        """La hora se dice como un rato: cuanto más lejos, más ancho (``MARGEN``)."""
        aparta = max(PASO, MARGEN * self.minutos)
        return self.minutos - aparta, self.minutos + aparta


def llegada(a: Arrastre, lugar: tuple[int, int], umbral: float) -> Optional[Llegada]:
    """El primer paso en que la lluvia movida pasa el umbral cerca de ese lugar; ``None`` si no pasa en 2 horas."""
    r = a.rejilla
    n = int(round(r.cerca / r.km))
    f, c = lugar
    disco, caja = _disco(r.cerca, r.km) > 0, (slice(max(f - n, 0), f + n + 1), slice(max(c - n, 0), c + n + 1))
    disco = disco[max(n - f, 0):, max(n - c, 0):][:a.pasos[0][caja].shape[0], :a.pasos[0][caja].shape[1]]
    maximos = [float(p[caja][disco].max()) for p in a.pasos]
    k = next((k for k, x in enumerate(maximos) if x >= umbral), None)
    return None if k is None else Llegada(k * PASO, max(maximos[k:k + 4]))


def manchas(a: Arrastre) -> list[celulas.Tormenta]:
    """Las manchas de la última imagen, de la más intensa a la menos, con su velocidad, su rumbo y si crecen: una chica y fuerte importa más que una
    ancha y débil, aunque junte menos agua. Con igual intensidad, la que más llueve."""
    r = a.rejilla
    desde, km2 = r.mancha
    salen = celulas.tormentas([c.hora for c in a.cuadros], [rellena(c.lluvia, r.km) for c in a.cuadros], a.v, r.km, desde, max(4, round(km2 / r.km**2)))
    return sorted(salen, key=lambda t: -t.maximo)
