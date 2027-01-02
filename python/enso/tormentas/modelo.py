"""La probabilidad de lluvia fuerte a menos de 10 km de cada celda, en cada ventana: árboles sumados, unos por ventana.

Qué se comparó antes de elegirlos (con error por grupos de días; las cuentas están en docs/tormentas.md): que la
lluvia se quede donde está, que se mueva sin cambiar, una regresión logística y estos árboles. Los árboles llevan el
sentido de cada rasgo impuesto: más lluvia cerca nunca baja la probabilidad y más distancia nunca la sube. Así un
capricho de los datos de ajuste no se convierte en un pronóstico absurdo.

Se publica lo que dicen los árboles, sin pasarlo por una curva que lo acerque a lo ocurrido: con hojas grandes ya coincide, y en
noviembre y diciembre de 2026 la curva sacada de los meses anteriores no mejoró nada. Si con el uso dejan de coincidir, lo corrige
``recalibra.py`` con lo que de verdad pasó.

Con los dos modelos del tiempo, a los árboles se les promedia una red neuronal que mira la forma de la lluvia (``red.py``): gana en días que
ninguno vio. La red no lleva el sentido impuesto; que el promedio no se vuelva absurdo se mide en ``test_tormentas_red.py``.

Hay un juego de árboles por cada combinación de modelos del tiempo que haya llegado (los dos, uno o ninguno): no se rellena
un campo ausente. El ajuste está en ``tools/tormentas_ajuste.py``; lo que sale, en ``datos/modelo.npz``, y su ficha (qué
días, qué acierto), en ``datos/modelo.json``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Mapping, Optional, Sequence

import numpy as np

from . import red
from .arboles import Bosque
from .rasgos import DATOS, VENTANAS, VECINDADES

ESQUEMA = "tormentas-modelo/1"
#: Rasgo de la lluvia y en qué sentido puede mover la probabilidad (1 solo sube, -1 solo baja, 0 libre).
LLUVIA = {**{f"fuerte_{km}": 1 for km in VECINDADES}, "lluvia_50": 1, "lluvia_100": 1, "media_100": 1, "maximo": 1,
          "a_fuerte": -1, "a_lluvia": -1, "cambio": 0}
SENTIDO = {**LLUVIA, **{f"aqui_{k}": s for k, s in LLUVIA.items()}, "hora_local": 0, "region": 0, "altura": 0}
AMBIENTE = {
    "gfs": {"gfs_cape": 1, "gfs_agua": 1, "gfs_humedad": 1, "gfs_lluvia": 1},
    "ec": {"ec_lluvia": 1, "ec_lluvia_50": 1, "ec_lluvia_200": 1, "ec_cape": 1, "ec_agua": 1},
}
Juego = tuple[str, ...]
JUEGOS: tuple[Juego, ...] = (("gfs", "ec"), ("gfs",), ("ec",), ())
COMPLETO = JUEGOS[0]
#: Ninguna probabilidad se publica fuera de esto: no hubo tantos casos como para afirmar «nunca» o «siempre».
MINIMA, MAXIMA = 0.001, 0.97


def sentidos(juego: Juego) -> dict[str, int]:
    return SENTIDO | {k: s for fuente in juego for k, s in AMBIENTE[fuente].items()}


def matriz(campos: Mapping[str, np.ndarray], juego: Juego) -> np.ndarray:
    """Una fila por celda y una columna por rasgo, en el orden de ``sentidos``."""
    return np.stack([np.asarray(campos[k], np.float32).ravel() for k in sentidos(juego)], axis=1)


@dataclass(frozen=True)
class Modelo:
    bosques: dict[tuple[Juego, int], Bosque]
    ficha: dict
    redes: tuple[red.Red, ...] = ()

    def de_matriz(self, x: np.ndarray, juego: Juego, numero: int) -> np.ndarray:
        """La probabilidad de cada fila de ``matriz(campos, juego)``."""
        return np.clip(1 / (1 + np.exp(-self.bosques[juego, numero].logito(x))), MINIMA, MAXIMA)

    def probabilidad(self, campos: Mapping[str, np.ndarray], numero: int) -> np.ndarray:
        """Con los árboles de los modelos del tiempo que vienen en ``campos``."""
        juego = tuple(f for f in COMPLETO if set(AMBIENTE[f]) <= set(campos))
        return self.de_matriz(matriz(campos, juego), juego, numero).reshape(np.shape(campos["region"]))

    def dice(self, ventanas: Sequence[Mapping[str, np.ndarray]], imagen: datetime) -> Optional[np.ndarray]:
        """Los logitos de las redes en cada ventana, en las celdas del documento. ``None`` si falta un modelo del tiempo: no se ajustaron así. También
        si a uno le falta una sola celda: la red mira el mapa entero y ese hueco dejaría a todo el Perú en el porcentaje más alto."""
        if not self.redes or not set(red.CAMBIAN) <= set(ventanas[0]):
            return None
        logitos = red.del_documento(self.redes, ventanas, imagen)
        return logitos if np.isfinite(logitos).all() else None


def mezcla(p: np.ndarray, logito: np.ndarray) -> np.ndarray:
    """El promedio de los árboles y las redes, en logitos."""
    q = np.clip(p, 1e-4, 1 - 1e-4)
    return np.clip(1 / (1 + np.exp(-(np.log(q / (1 - q)) + logito) / 2)), MINIMA, MAXIMA)


def clave(juego: Juego, numero: int) -> str:
    return f"{'_'.join(juego) or 'solo'}_{numero}"


def guardar(modelo: Modelo, carpeta: Path) -> None:
    partes = {}
    for (juego, numero), b in modelo.bosques.items():
        k = clave(juego, numero)
        partes |= {f"{k}_base": b.base, f"{k}_raices": b.raices, f"{k}_nodos": b.nodos}
    np.savez_compressed(carpeta / "modelo.npz", **partes)
    red.guardar(modelo.redes, carpeta)
    guardar_ficha({"schema": ESQUEMA, "rasgos": sentidos(COMPLETO), **modelo.ficha}, carpeta)


def guardar_ficha(ficha: dict, carpeta: Path) -> None:
    (carpeta / "modelo.json").write_text(json.dumps(ficha, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


@lru_cache(maxsize=1)
def cargar(carpeta: Path = DATOS) -> Modelo:
    """Lee el modelo y comprueba que sea de este código: mismos rasgos en el mismo orden, y árboles bien formados."""
    ficha = json.loads((carpeta / "modelo.json").read_text(encoding="utf-8"))
    if ficha.get("schema") != ESQUEMA or list(ficha["rasgos"].items()) != list(sentidos(COMPLETO).items()):
        raise ValueError(f"modelo: la ficha dice {ficha.get('schema')} con rasgos {ficha.get('rasgos')}, y el código usa "
                         f"{ESQUEMA} con {sentidos(COMPLETO)}. Hay que volver a ajustar (tools/tormentas_ajuste.py).")
    bosques = {}
    with np.load(carpeta / "modelo.npz", allow_pickle=False) as z:
        for juego in JUEGOS:
            for numero in VENTANAS:
                k = clave(juego, numero)
                bosques[juego, numero] = Bosque(float(z[f"{k}_base"]), z[f"{k}_raices"], z[f"{k}_nodos"])
                bosques[juego, numero].comprobar(len(sentidos(juego)))
    return Modelo(bosques, ficha, red.cargar(carpeta, ficha.get("redes", 0)))
