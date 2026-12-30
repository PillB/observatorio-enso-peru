"""Lluvia de radar inventada: manchas redondas que se mueven derecho, para saber de antemano qué tiene que decir el pronóstico."""
from __future__ import annotations

import zlib
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

import numpy as np

from enso.radar import documento, pronostico as pr, rejilla as rj

HORA = datetime(2026, 12, 28, 20, 0, tzinfo=timezone.utc)


class Mancha(NamedTuple):
    """A cuántos km al este y al norte de la ciudad está a la hora de la imagen, a qué velocidad va, cuánto llueve en su centro, su ancho, y por
    cuánto se multiplica cada hora."""

    este: float
    norte: float
    al_este: float = 0
    al_norte: float = 0
    mm: float = 20
    km: float = 9
    crece: float = 1


def lluvia(clave: str, manchas: list[Mancha], minutos: float) -> np.ndarray:
    r = rj.REJILLAS[clave]
    f, c = r.celda(*r.ciudad[1:])
    y, x = np.mgrid[0:r.filas, 0:r.columnas]
    h, g = minutos / 60, np.zeros((r.filas, r.columnas))
    for m in manchas:
        fila, columna = f - (m.norte + m.al_norte * h) / r.km, c + (m.este + m.al_este * h) / r.km
        g += m.mm * m.crece**h * np.exp(-((y - fila) ** 2 + (x - columna) ** 2) / (2 * (m.km / r.km) ** 2))
    km = rj.lejania(clave)
    return np.where((km >= rj.SITIOS[clave].km[0]) & (km <= rj.SITIOS[clave].km[1]), g, np.nan).astype(np.float32)


def cuadros(clave: str, manchas: list[Mancha], minutos=(-40, -30, -20, -10, 0), hora: datetime = HORA) -> list[pr.Cuadro]:
    return [pr.Cuadro(hora + timedelta(minutes=m), lluvia(clave, manchas, m)) for m in minutos]


def png(clave: str, campo: np.ndarray, cerros: tuple = ()) -> bytes:
    """La imagen que publicaría el SENAMHI: del tamaño verdadero, con su barra y cada punto del color de su casilla. ``cerros``: tramos de filas y
    columnas del mapa que marcan siempre lo mismo."""
    import cv2

    from tools import radar_dibujo as dibujo, radar_malla as rm, radar_plan as plan

    radar = plan.RADARES[clave]
    ancho, alto = radar.medidas
    colores = [c or f"{i:02x}5599" for i, c in enumerate(radar.escala.colores)]
    rgb = np.full((alto, ancho, 3), 204, np.uint8)
    paleta = np.array([[204] * 3, *([int(c[i:i + 2], 16) for i in (0, 2, 4)] for c in colores)], np.uint8)
    rgb[dibujo.BARRA] = paleta[1 + np.arange(ancho) * len(colores) // ancho]
    mm = rm.DE_DBZ if clave == "LIM" else rm.MM_H
    casillas = np.abs(np.nan_to_num(np.repeat(np.repeat(campo, rj.LADO, 0), rj.LADO, 1))[..., None] - mm).argmin(-1)
    for filas, columnas in cerros:
        casillas[filas, columnas] = len(colores) - 2
    rgb[dibujo.PANEL[0]:dibujo.PANEL[0] + casillas.shape[0], :casillas.shape[1]] = paleta[casillas]
    return cv2.imencode(".png", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))[1].tobytes()


def dibujos(mojadas: range, horas: range, desde: datetime = HORA) -> dict[datetime, bytes]:
    """Las casillas de Piura ya leídas, una imagen por hora. En las mojadas llueve siempre en el mismo sitio."""
    from tools import radar_dibujo as dibujo, radar_plan as plan

    radar, alto = plan.RADARES["PIU"], dibujo.PANEL[1] - dibujo.PANEL[0]
    seca = np.zeros((alto, radar.ancho_mapa), np.uint8)
    mojada = seca.copy()
    mojada[400:460, 500:560] = radar.escala.desde + 2
    return {desde + timedelta(hours=h): zlib.compress((mojada if h in mojadas else seca).tobytes(), 1) for h in horas}


def ejemplo() -> dict:
    """El de ``docs/tablero/contrato/ejemplos/radar.json``. Se rehace con ``python -m tests.radar_de_mentira`` desde ``python/``."""
    piura = cuadros("PIU", [Mancha(48, 8, -32, -4, 25, 9), Mancha(-40, 60, -10, 20, 8, 12), Mancha(110, -40, -20, 10, 40, 7, 1.4)])
    lima = cuadros("LIM", [Mancha(24, 5, -14, -2, 6, 4)], hora=HORA - timedelta(minutes=12))
    return documento.documento([documento.de_un_radar("PIU", piura), documento.de_un_radar("LIM", lima)], HORA + timedelta(minutes=9), demo=True)


if __name__ == "__main__":
    from pathlib import Path

    (Path(__file__).resolve().parents[2] / "docs" / "tablero" / "contrato" / "ejemplos" / "radar.json").write_bytes(documento.escribe(ejemplo()))
