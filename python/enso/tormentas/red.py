"""La red neuronal que se promedia con los árboles: mira la forma de la lluvia alrededor, y no solo cuánta hay cerca de cada celda.

Es una U-Net de tres pisos, chica (medio millón de pesos). Recibe los mismos campos que los árboles, en una celda de cada dos, y da las cuatro
ventanas juntas. Sola no bastó: en la costa salía algo peor. Promediada con los árboles gana en las cuatro ventanas (docs/tormentas.md, «Lo que salió»).

Se ajusta con torch (``tools/tormentas_red.py``) y se calcula aquí con numpy: la máquina de cada 15 minutos no necesita otra biblioteca. Son varias
redes, cada una ajustada sin un tercio de los días, y se promedian: así cada día de prueba tiene una red que no lo vio, y lo que se usa es la
suma de todas. Solo se usa cuando llegaron los dos modelos del tiempo, que es como se ajustó. Si falta uno, quedan los árboles solos.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Mapping, Optional, Sequence

import cv2
import numpy as np

from . import documento, malla, rasgos

#: Los pisos de la red parten la malla por cuatro: se le da lo que se divide exacto. Lo que sobra al borde queda fuera del Perú.
ALTO, ANCHO = 272, 224
GRUPOS = 8  # de GroupNorm
#: Los campos que cambian con la ventana, en el orden en que se ajustó, y los que no.
DE_LLUVIA = (*(f"fuerte_{km}" for km in rasgos.VECINDADES), "lluvia_50", "lluvia_100", "media_100", "maximo", "a_fuerte", "a_lluvia", "cambio")
CAMBIAN = (*DE_LLUVIA, "gfs_cape", "gfs_agua", "gfs_humedad", "gfs_lluvia", "ec_lluvia", "ec_lluvia_50", "ec_lluvia_200", "ec_cape", "ec_agua")
QUIETOS = tuple(f"aqui_{k}" for k in DE_LLUVIA)
FIJOS = 10
CANALES = len(CAMBIAN) * len(rasgos.VENTANAS) + len(QUIETOS)
Celdas = tuple[slice, slice]
#: Una de cada dos, desde la primera: con estas se ajusta.
PARES: Celdas = (slice(0, None, 2), slice(0, None, 2))


def comprime(nombre: str, x: np.ndarray) -> np.ndarray:
    """Cada campo a una escala parecida, sin mirar ningún dato: logaritmo con signo, y las distancias entre 0 y 1."""
    if nombre.removeprefix("aqui_").startswith("a_"):
        return x / rasgos.LEJOS
    escala = 0.01 if "fuerte_" in nombre or "lluvia_50" in nombre or "lluvia_100" in nombre else 1.0
    return np.sign(x) * np.log1p(np.abs(x) / escala) / 5


def canales(ventanas: Sequence[Mapping[str, np.ndarray]], celdas: Celdas = PARES) -> np.ndarray:
    """Lo que cambia con el tiempo que hace: los campos de cada ventana y, una vez, los de la celda misma."""
    van = [comprime(n, w[n][celdas]) for w in ventanas for n in CAMBIAN] + [comprime(n, ventanas[0][n][celdas]) for n in QUIETOS]
    return np.stack(van).astype(np.float16)


def fijos(imagen: datetime, celdas: Celdas = PARES) -> np.ndarray:
    """Los canales que no dependen del tiempo que hace: región, altura, latitud, hora entera (UTC) y época del año."""
    r, alto = rasgos.region()[celdas], rasgos.altura()[celdas] / 4000
    lat = np.repeat(malla.latitudes()[celdas[0], None] / 18, r.shape[1], 1)
    hora, epoca = 2 * np.pi * (imagen.hour + imagen.minute / 60) / 24, 2 * np.pi * imagen.timetuple().tm_yday / 365
    return np.stack([r == 0, r == 1, r == 2, r == 3, alto, lat,
                     *(np.full(r.shape, g(v)) for v in (hora, epoca) for g in (np.sin, np.cos))]).astype(np.float32)


def entrada(ventanas: Sequence[Mapping[str, np.ndarray]], imagen: datetime, celdas: Celdas = PARES) -> np.ndarray:
    return np.concatenate([canales(ventanas, celdas).astype(np.float32), fijos(imagen, celdas)])[:, :ALTO, :ANCHO]


# --- Los pasos de la red, iguales a los de torch --------------------------------------------------------------------

def _convolucion(x: np.ndarray, pesos: np.ndarray, sesgo: np.ndarray) -> np.ndarray:
    """``x[canal, fila, columna]`` con un núcleo de 1 × 1 o 3 × 3 y ceros en el borde."""
    lado, (_, filas, columnas) = pesos.shape[-1], x.shape
    margen = lado // 2
    con = np.pad(x, ((0, 0), (margen, margen), (margen, margen)))
    sale = np.repeat(sesgo[:, None], filas * columnas, 1)
    for f in range(lado):
        for c in range(lado):
            sale += pesos[:, :, f, c] @ con[:, f:f + filas, c:c + columnas].reshape(len(x), -1)
    return sale.reshape(-1, filas, columnas)


def _norma(x: np.ndarray, pesos: np.ndarray, sesgo: np.ndarray) -> np.ndarray:
    por_grupo = x.reshape(GRUPOS, -1)
    parejo = (por_grupo - por_grupo.mean(1, keepdims=True)) / np.sqrt(por_grupo.var(1, keepdims=True) + 1e-5)
    return parejo.reshape(x.shape) * pesos[:, None, None] + sesgo[:, None, None]


def _silu(x: np.ndarray) -> np.ndarray:
    return x / (1 + np.exp(-x))


def _a_la_mitad(x: np.ndarray) -> np.ndarray:
    c, f, k = x.shape
    return x.reshape(c, f // 2, 2, k // 2, 2).mean((2, 4))


def _al_doble(x: np.ndarray) -> np.ndarray:
    return cv2.resize(x.transpose(1, 2, 0), None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR).transpose(2, 0, 1)


@dataclass(frozen=True)
class Red:
    """Los pesos de una red, con los nombres que les pone ``tools/tormentas_red.py``."""

    pesos: Mapping[str, np.ndarray]

    def _usa(self, paso, x: np.ndarray, nombre: str) -> np.ndarray:
        return paso(x, self.pesos[f"{nombre}.weight"], self.pesos[f"{nombre}.bias"])

    def _bloque(self, x: np.ndarray, nombre: str) -> np.ndarray:
        for conv, norma in ((0, 1), (3, 4)):
            x = _silu(self._usa(_norma, self._usa(_convolucion, x, f"{nombre}.{conv}"), f"{nombre}.{norma}"))
        return x

    def logitos(self, x: np.ndarray) -> np.ndarray:
        """``[ventana, fila, columna]``."""
        x, guardados = self._usa(_convolucion, x, "entra"), []
        for piso in range(3):
            x = self._bloque(x if piso == 0 else _a_la_mitad(x), f"bajan.{piso}")
            guardados.append(x)
        for piso in range(2):
            x = self._bloque(np.concatenate([_al_doble(x), guardados[1 - piso]]), f"suben.{piso}")
        return self._usa(_convolucion, x, "sale")


# --- Las que se usan ------------------------------------------------------------------------------------------------

def _celdas_del_documento() -> tuple[Celdas, Celdas]:
    """Las que se le dan a la red, desde la primera fila y columna que coinciden con las del documento, y cuáles de esas son las del documento."""
    lados = (documento.FILAS, documento.COLUMNAS)
    entran = tuple(slice(x.start % documento.SALTO, None, documento.SALTO) for x in lados)
    salen = tuple(slice(x.start // documento.SALTO, x.start // documento.SALTO + (x.stop - x.start) // documento.SALTO) for x in lados)
    return entran, salen


def del_documento(redes: Sequence[Red], ventanas: Sequence[Mapping[str, np.ndarray]], imagen: datetime) -> np.ndarray:
    """El promedio de los logitos de las redes, ``[ventana, fila, columna]``, en las celdas del documento."""
    entran, (filas, columnas) = _celdas_del_documento()
    x = entrada(ventanas, imagen, entran)
    return np.mean([r.logitos(x) for r in redes], 0)[:, filas, columnas]


def guardar(redes: Sequence[Red], carpeta: Path) -> None:
    """Con la mitad de los decimales: la probabilidad cambia menos de una milésima."""
    np.savez_compressed(carpeta / "redes.npz", **{f"{i}/{k}": v.astype(np.float16) for i, r in enumerate(redes) for k, v in r.pesos.items()})


def _formas(entran: int = CANALES + FIJOS, base: int = 32) -> dict[str, tuple[int, ...]]:
    """Cómo es cada pieza de la red: así un archivo de otra versión no se carga."""
    formas = {"entra": (base, entran, 1, 1), "sale": (len(rasgos.VENTANAS), base, 1, 1)}
    for nombre, a, b in (("bajan.0", base, base), ("bajan.1", base, 2 * base), ("bajan.2", 2 * base, 4 * base),
                         ("suben.0", 6 * base, 2 * base), ("suben.1", 3 * base, base)):
        formas |= {f"{nombre}.0": (b, a, 3, 3), f"{nombre}.1": (b,), f"{nombre}.3": (b, b, 3, 3), f"{nombre}.4": (b,)}
    return {f"{n}.{parte}": f if parte == "weight" else f[:1] for n, f in formas.items() for parte in ("weight", "bias")}


def _la_que_no_es(piezas: Mapping[str, np.ndarray], cuantas: int) -> Optional[str]:
    """La primera pieza que falta, sobra, tiene otra forma o trae algo que no es un número."""
    esperan = {f"{i}/{k}": f for i in range(cuantas) for k, f in _formas().items()}
    vacia = np.zeros(0)
    return next((k for k in sorted(esperan.keys() | piezas.keys())
                 if piezas.get(k, vacia).shape != esperan.get(k) or not np.isfinite(piezas[k]).all()), None)


def cargar(carpeta: Path, cuantas: int) -> tuple[Red, ...]:
    """Las que dice la ficha. Si el archivo no trae esas, o alguna no es como se espera, se detiene: calcular sin ellas daría otros números
    con la misma ficha de aciertos."""
    if not cuantas:
        return ()
    with np.load(carpeta / "redes.npz", allow_pickle=False) as z:
        piezas = {k: z[k].astype(np.float32) for k in z.files}
    mal = _la_que_no_es(piezas, cuantas)
    if mal:
        raise ValueError(f"redes.npz: «{mal}» no es la pieza que espera el código para {cuantas} redes. Hay que volver a ajustar (tools/tormentas_red.py).")
    return tuple(Red({k: piezas[f"{i}/{k}"] for k in _formas()}) for i in range(cuantas))
