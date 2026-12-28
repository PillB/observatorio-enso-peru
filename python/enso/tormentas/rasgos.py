"""Lo que se le dice al modelo sobre cada celda y cada hora por delante.

**La idea.** Dentro de un ambiente que lo permite, llueve fuerte donde llega lluvia que ya existe o donde nace cerca de
otra. Por eso casi todo se mide *en la vecindad de donde viene el aire*, no en la celda misma: a 10 km pesa lo que llega
en la primera hora; a 50 y 100 km, si es una noche activa, que es lo que más dice a las 3 y 4 horas. La hora del día y el
relieve dicen dónde suele nacer (ladera a media tarde, costa de noche, mar de madrugada).

**Las ventanas.** Cuatro seguidas, en minutos desde la hora de la imagen (``VENTANAS``). Los primeros 30 son lo que tardan el
barrido, la publicación, el cálculo y que alguien abra la página: lo ya ocurrido no se cuenta como acierto. Las tres
primeras duran una hora. La cuarta empieza 3 horas después de publicado el cálculo y dura tres: es la que da tiempo de
cerrar o evacuar. Con esa anticipación se puede saber si la noche viene mala, no a qué hora exacta; repartirla en horas
daría números bajos en cada una y escondería el riesgo.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Iterator, Mapping

import cv2
import numpy as np

from . import gfs, malla, movimiento

DEMORA_MIN = 30
VENTANAS = {1: (30, 90), 2: (90, 150), 3: (150, 210), 4: (210, 390)}
#: La ventana que avisa con 3 horas o más.
CON_TIEMPO = 4
#: «Lluvia fuerte» en la estimación del satélite. Es una definición de este observatorio, no una clase del SENAMHI. El
#: satélite no ve toda la lluvia fuerte que ve un radar (docs/tormentas.md, «Cómo se calcula»).
FUERTE = 5.0
#: Radio del evento: «lluvia fuerte a menos de 10 km». Más fino no se puede afirmar con una imagen de 4 km.
RADIO_KM = 10
VECINDADES = (10, 25, 50, 100)
LEJOS = 300.0
#: Si cerca de una celda, o de donde viene su aire, falta más de esta parte de la imagen, ahí no se sabe: {km: parte}. La
#: primera regla mira la última imagen, y con ella se ajusta y se cuenta. La segunda, todas las que se usaron: un hueco también
#: cambia el movimiento medido y si la lluvia crece. Más lejos lo decide ``ciclo.calcular``: hace la cuenta con el hueco seco y
#: con ``SI_LLOVIERA`` en él, y mira si cambia.
CERCA_KM, FALTA_MAXIMA = 25, 0.1
ALREDEDOR_KM, FALTA_EN_ALGUNA = 50, 0.05
SI_LLOVIERA = 10.0  # mm/h
DATOS = Path(__file__).resolve().parent / "datos"
REGIONES = ("mar", "costa", "sierra", "selva")


@lru_cache(maxsize=1)
def altura() -> np.ndarray:
    """Metros sobre el mar según el relieve del GFS (28 km): la ladera, no el cerro."""
    with np.load(DATOS / "relieve.npz", allow_pickle=False) as z:
        return gfs.a_malla(z["relieve"])


@lru_cache(maxsize=1)
def region() -> np.ndarray:
    """0 mar, 1 costa y ladera baja del oeste, 2 sierra (1000 m o más), 3 selva. Según el relieve del GFS (28 km).

    La máscara de tierra del GFS deja en el mar a ciudades de la orilla (Chiclayo, Tumbes): se ensancha una celda.
    """
    with np.load(DATOS / "relieve.npz", allow_pickle=False) as z:
        relieve, tierra = z["relieve"].astype(np.float32), cv2.dilate(z["tierra"].astype(np.uint8), np.ones((3, 3), np.uint8))
    cresta = cv2.GaussianBlur(relieve.argmax(1).astype(np.float32)[:, None], (1, 13), 2)[:, 0]
    lat_gfs = gfs.NORTE - gfs.GRILLA * np.arange(gfs.FILAS)
    cresta = np.interp(-malla.latitudes(), -lat_gfs, gfs.OESTE + gfs.GRILLA * cresta)
    al_oeste = malla.longitudes()[None, :] < cresta[:, None]
    return np.select([gfs.a_malla(tierra) < 0.5, altura() >= 1000, al_oeste], [0, 2, 1], 3).astype(np.int8)


def disco(km: float) -> np.ndarray:
    r = int(round(km / malla.KM))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def maximo_cerca(campo: np.ndarray, km: float = RADIO_KM) -> np.ndarray:
    return cv2.dilate(campo.astype(np.float32), disco(km))


def promedio(campo: np.ndarray, km: float) -> np.ndarray:
    lado = 2 * int(round(km / malla.KM)) + 1
    return cv2.blur(campo.astype(np.float32), (lado, lado), borderType=cv2.BORDER_REPLICATE)


def rellena(lluvia: np.ndarray, a_ciegas: float = 0.0) -> np.ndarray:
    """La lluvia sin huecos para poder calcular: cada celda sin dato toma el promedio de las que sí tienen a 10 km. Donde no
    hay ninguna se pone ``a_ciegas``, que es una suposición y no una medida (``ciclo.calcular`` hace la cuenta con dos)."""
    hay = np.isfinite(lluvia)
    if hay.all():
        return lluvia
    parte, suma = promedio(hay, RADIO_KM), promedio(np.nan_to_num(lluvia), RADIO_KM)
    return np.where(hay, lluvia, np.divide(suma, parte, out=np.full_like(suma, a_ciegas), where=parte > 1e-6))


def hay_ciego(lluvia: np.ndarray) -> bool:
    """Si hay un hueco que no se puede rellenar con lo de alrededor."""
    return bool((promedio(np.isfinite(lluvia), RADIO_KM) <= 1e-6).any())


def falta(lluvia: np.ndarray) -> np.ndarray:
    """Qué parte de los alrededores de cada celda no tiene dato."""
    return promedio(~np.isfinite(lluvia), CERCA_KM)


def de_mas(ahora: np.ndarray, usadas: Iterable[np.ndarray]) -> np.ndarray:
    """Cuántas veces lo permitido falta alrededor de cada celda, según la regla que salga peor. Más de 1: no se sabe."""
    parte = falta(ahora) / FALTA_MAXIMA
    for x in usadas:
        if not np.isfinite(x).all():
            parte = np.maximum(parte, promedio(~np.isfinite(x), ALREDEDOR_KM) / FALTA_EN_ALGUNA)
    return parte


def distancia(es: np.ndarray) -> np.ndarray:
    """Kilómetros a la celda más cercana donde se cumple; ``LEJOS`` si no hay ninguna a menos de eso."""
    if not es.any():
        return np.full(es.shape, LEJOS, np.float32)
    return np.minimum(cv2.distanceTransform((~es).astype(np.uint8), cv2.DIST_L2, 5) * malla.KM, LEJOS)


def campos_de_lluvia(ahora: np.ndarray, antes: np.ndarray) -> dict[str, np.ndarray]:
    """Los campos que después se mueven con la lluvia. ``antes`` es la imagen de media hora atrás."""
    fuerte, algo = ahora >= FUERTE, ahora >= 1
    campos = {f"fuerte_{km}": promedio(fuerte, km) for km in VECINDADES}
    campos |= {"lluvia_50": promedio(algo, 50), "lluvia_100": promedio(algo, 100), "media_100": promedio(ahora, 100)}
    campos |= {"maximo": np.minimum(maximo_cerca(ahora), 60), "a_fuerte": distancia(fuerte), "a_lluvia": distancia(algo)}
    campos["cambio"] = promedio(ahora, 50) - promedio(antes, 50)
    return campos


@dataclass(frozen=True)
class Ventana:
    """De qué hora a qué hora va, los rasgos de cada celda (en unidades físicas) y en cuáles alcanza el dato para opinar."""

    numero: int
    desde: datetime
    hasta: datetime
    campos: dict[str, np.ndarray]
    se_sabe: np.ndarray


def limites(imagen: datetime, numero: int) -> tuple[datetime, datetime]:
    desde, hasta = VENTANAS[numero]
    return imagen + timedelta(minutes=desde), imagen + timedelta(minutes=hasta)


def ventanas(ahora: np.ndarray, antes: np.ndarray, v: np.ndarray, imagen: datetime,
             ambientes: Mapping[str, object], a_ciegas: float = 0.0, usadas: Iterable[np.ndarray] = ()) -> Iterator[Ventana]:
    """Los rasgos de cada ventana: la vecindad de donde llega el aire a mitad de la ventana, la de la celda misma (``aqui_``,
    para la tormenta que crece sin moverse) y lo que cada modelo del tiempo da para esa hora (``ambiente.FUENTES``).
    ``usadas``: las imágenes con que se midió el movimiento, para no opinar donde a alguna le faltó un pedazo."""
    base, hueco = campos_de_lluvia(rellena(ahora, a_ciegas), rellena(antes, a_ciegas)), de_mas(ahora, usadas)
    origen = movimiento.origenes(v, max(hasta for _, hasta in VENTANAS.values()) // movimiento.PASO_MIN)
    for numero in VENTANAS:
        desde, hasta = limites(imagen, numero)
        medio = desde + (hasta - desde) / 2
        pasos = int((medio - imagen).total_seconds() // 60 // movimiento.PASO_MIN)
        campos = {k: movimiento.arrastra(c, origen[pasos - 1]) for k, c in base.items()}
        campos |= {f"aqui_{k}": c for k, c in base.items()}
        campos |= {"region": region().astype(np.float32), "altura": altura()}
        campos["hora_local"] = np.full(ahora.shape, (medio.hour + medio.minute / 60 - 5) % 24, np.float32)
        for nombre, a in ambientes.items():
            campos |= {f"{nombre}_{k}": c for k, c in a.en(desde, hasta).items()}
        if "ec" in ambientes:  # la lluvia de un modelo suele estar bien de cantidad y corrida de lugar
            campos |= {"ec_lluvia_50": maximo_cerca(campos["ec_lluvia"], 50), "ec_lluvia_200": promedio(campos["ec_lluvia"], 200)}
        lejos = movimiento.arrastra(hueco, origen[pasos - 1])
        yield Ventana(numero, desde, hasta, campos, np.maximum(hueco, lejos) <= 1)
