"""Qué pasó de verdad con cada pronóstico: se cuenta un día entero cuando ya terminó y se agrega una línea por día.

Cada línea de ``comprobacion.jsonl`` lleva cuentas, no puntajes: cuántas celdas tuvieron cada probabilidad y en cuántas
llovió fuerte, por ventana y región. Con eso se calcula después cualquier puntaje de cualquier conjunto de días, sin volver a
leer nada, y también la corrección de la probabilidad (``recalibra.py``).

Tres cuidados, que son los que más se olvidan: se cuenta lo publicado, no lo recalculado; se compara siempre con dos
pronósticos ingenuos (lo habitual a esa hora en esa región y «sigue donde está»); y los días sin pronóstico quedan
anotados, porque un servicio que se calla cuando llueve también falla.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable, Optional

import numpy as np

from ..tablero.pro_red import FuenteError
from . import archivo, documento, malla
from .documento import en_documento
from .goes import CADA, Imagen
from .rasgos import FALTA_MAXIMA, FUERTE, REGIONES, VENTANAS, falta, limites, maximo_cerca, region

NOMBRE = "comprobacion.jsonl"
#: La forma de cada línea. Las de otra versión se conservan en el archivo y no se suman: sus tablas no son comparables.
VERSION = 1
#: Un día se cierra cuando ya pasó la última ventana de su último pronóstico y llegaron sus imágenes.
CIERRE = timedelta(hours=7)
#: Se intenta contar un día durante una semana. Pasada la espera se cuenta con las imágenes que la NOAA haya publicado, si se
#: pueden bajar; el último día del plazo, con las que se bajen. Lo contado no se cambia: una falla de un rato no puede fijarlo.
PLAZO, ESPERA = 7, 5
#: Puede faltar una de cada tantas imágenes de una ventana: con más huecos no se sabe si llovió.
UNA_DE = 6
ESPERADAS = 96  # una emisión cada 15 minutos, con la computadora encendida todo el día


def ocurrio(imagenes: Iterable[Imagen], desde: datetime, hasta: datetime) -> Optional[tuple[np.ndarray, np.ndarray]]:
    """Dónde hubo lluvia fuerte a menos de 10 km en la ventana y dónde se sabe si la hubo; ``None`` si faltan imágenes.

    Se sabe donde casi todas las imágenes tenían dato, llueva o no. Contar además las celdas a medio ver en que sí se vio
    llover parece gratis y no lo es: de esas celdas solo entrarían las de lluvia, y el modelo parecería quedarse corto."""
    dentro, todas = [i.lluvia for i in imagenes if desde < i.hora <= hasta], (hasta - desde) // CADA
    pueden_faltar = todas // UNA_DE - (todas - len(dentro))
    if pueden_faltar < 0:
        return None
    si = en_documento(maximo_cerca(np.max(np.nan_to_num(np.stack(dentro)), 0) >= FUERTE)) > 0
    huecos = [en_documento(falta(x)) > FALTA_MAXIMA for x in dentro if not np.isfinite(x).all()]
    a_ciegas = np.sum(huecos, axis=0) if huecos else np.zeros(si.shape)
    return si, a_ciegas <= pueden_faltar


def _ceros(*forma: int) -> np.ndarray:
    return field(default_factory=lambda: np.zeros((len(VENTANAS), *forma, 2), np.int64))


@dataclass
class Cuenta:
    """Celdas contadas; el último índice de cada tabla es si llovió fuerte.

    ``celdas[ventana, región, ya llovía, peldaño publicado]``, ``franjas[ventana, región, ya llovía, tramo de 3 horas]`` y
    ``crudas[ventana, región, peldaño antes de corregir]``. «Ya llovía» va aparte porque acertar que sigue lloviendo es lo fácil: lo
    que da tiempo de actuar es acertar dónde *empieza*.
    """

    celdas: np.ndarray = _ceros(len(REGIONES), 2, len(documento.PELDANOS))
    franjas: np.ndarray = _ceros(len(REGIONES), 2, 8)
    crudas: np.ndarray = _ceros(len(REGIONES), len(documento.PELDANOS))

    def suma(self, k: int, x: archivo.Pronostico, franja: int, si: np.ndarray, se_sabe: np.ndarray) -> None:
        """Solo las celdas en que se dio una probabilidad y se sabe qué pasó."""
        donde = en_documento(malla.peru()) & se_sabe & (x.cruda[k] < len(documento.PELDANOS))
        r, ya, llovio = en_documento(region()).astype(np.int64)[donde], x.ya[donde].astype(np.int64), si[donde].astype(np.int64)
        cruda = x.cruda[k][donde].astype(np.int64)
        np.add.at(self.celdas[k], (r, ya, x.publicada[k][cruda], llovio), 1)
        np.add.at(self.franjas[k], (r, ya, franja, llovio), 1)
        np.add.at(self.crudas[k], (r, cruda, llovio), 1)


def franja_local(momento: datetime) -> int:
    """En qué tramo de 3 horas de Lima cae (0 es de 00 a 03)."""
    return ((momento - timedelta(hours=5)).hour) // 3


def cuenta_dia(pronosticos: list[archivo.Pronostico], imagenes: list[Imagen]) -> tuple[Cuenta, int]:
    """Las cuentas del día y cuántas ventanas no se pudieron comprobar."""
    cuenta, sin_saber = Cuenta(), 0
    for x in pronosticos:
        for k, numero in enumerate(VENTANAS):
            desde, hasta = limites(x.imagen, numero)
            visto = ocurrio(imagenes, desde, hasta)
            if visto is None:
                sin_saber += 1
                continue
            cuenta.suma(k, x, franja_local(desde + (hasta - desde) / 2), *visto)
    return cuenta, sin_saber


def linea(dia: date, pronosticos: list[archivo.Pronostico], imagenes: list[Imagen]) -> dict:
    cuenta, sin_saber = cuenta_dia(pronosticos, imagenes)
    return {"v": VERSION, "dia": dia.isoformat(), "emitidos": len(pronosticos), "esperados": ESPERADAS, "sinSaber": sin_saber,
            "versiones": sorted({x.version for x in pronosticos}), "celdas": cuenta.celdas.tolist(),
            "franjas": cuenta.franjas.tolist(), "crudas": cuenta.crudas.tolist()}


def _lineas(carpeta: Path) -> list[str]:
    ruta = carpeta / NOMBRE
    return [x for x in ruta.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()] if ruta.exists() else []


def _dia(texto: str) -> Optional[dict]:
    """Una línea dañada no detiene el pronóstico ni la cuenta: vale como un día sin contar, y si es de esta semana se cuenta otra vez."""
    try:
        x = json.loads(texto)
        return x if isinstance(x, dict) else None
    except ValueError:
        return None


def leer(carpeta: Path, avisa: Callable[[str], None] = print) -> list[dict]:
    """Los días ya contados, solo los de esta ``VERSION``, en orden: uno que esperó sus imágenes se anotó después que otros."""
    dias = [_dia(x) for x in _lineas(carpeta)]
    if None in dias:
        avisa(f"{NOMBRE}: {dias.count(None)} líneas dañadas de {len(dias)}, no se usan")
    return sorted((x for x in dias if x and x.get("v") == VERSION), key=lambda x: x["dia"])


def pendientes(carpeta: Path, ahora: datetime, atras: int = PLAZO) -> list[date]:
    """Los días cerrados de la última semana que aún no se contaron, desde el primero con pronósticos. Uno sin ninguno también:
    un servicio callado todo el día es una falla, no un día que no existió."""
    guardados = archivo.dias(carpeta)
    if not guardados:
        return []
    hechos = {x["dia"] for x in leer(carpeta, lambda _: None)}  # el cálculo ya lo avisó
    dias = [(ahora - timedelta(days=n)).date() for n in range(atras, 0, -1)]
    cerrado = [d for d in dias if ahora >= datetime.combine(d, time(), timezone.utc) + timedelta(days=1) + CIERRE]
    return [d for d in cerrado if d >= guardados[0] and d.isoformat() not in hechos]


#: Las imágenes entre dos horas. Falla sin bajar nada si se publicaron menos que las pedidas, y también si de las publicadas
#: no se pudo leer esa parte.
TraeImagenes = Callable[[datetime, datetime, int, float], list[Imagen]]


def _imagenes_del_dia(dia: date, trae: TraeImagenes, van: int) -> list[Imagen]:
    """Las de las 31 horas que hacen falta. Con pocas falla y el día queda pendiente: puede que la NOAA publique las demás.
    ``van``: cuántos días pasaron desde ese día."""
    inicio = datetime.combine(dia, time(), timezone.utc)
    fin = inicio + timedelta(days=1) + CIERRE
    todas = (fin - inicio) // CADA
    minimo = 0 if van > ESPERA else todas - todas // UNA_DE
    imagenes = trae(inicio, fin, minimo, 0 if van >= PLAZO else 1 - 1 / UNA_DE)
    if len(imagenes) < minimo:
        raise FuenteError(f"del {dia} se pudieron leer {len(imagenes)} imágenes de {todas}")
    return imagenes


def comprobar_dia(carpeta: Path, dia: date, trae: TraeImagenes, ahora: datetime, avisa: Callable[[str], None] = print) -> dict:
    """Cuenta un día y agrega su línea al archivo. Pasada la ``ESPERA`` se cuenta aunque falten imágenes, y lo que no se pudo
    comprobar queda dicho en ``sinSaber``: un día sin satélite que no se anota es un día malo que desaparece de los aciertos."""
    pronosticos = archivo.abrir_dia(carpeta, dia, avisa)
    nueva = linea(dia, pronosticos, _imagenes_del_dia(dia, trae, (ahora.date() - dia).days) if pronosticos else [])
    texto = "\n".join([*_lineas(carpeta), json.dumps(nueva, separators=(",", ":"))]) + "\n"
    archivo.escribe(carpeta / NOMBRE, texto.encode("utf-8"))
    return nueva
