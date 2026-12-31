"""Rehace ``docs/tablero/contrato/ejemplos/tormentas.json``: un día inventado, con cuatro tormentas dibujadas con una fórmula.

    python -m tools.tormentas_ejemplo

Lo inventado es la lluvia; la cuenta es la del motor de verdad, así que el ejemplo muestra lo que el sistema diría. Lleva
``demo: true`` y ninguna hora ni lugar corresponde a algo que haya pasado.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from enso import disco
from enso.tormentas import ambiente, ciclo, comprueba, documento, goes, malla, modelo

DESTINO = Path(__file__).resolve().parents[2] / "docs/tablero/contrato/ejemplos/tormentas.json"
SIN_CORREGIR = np.arange(len(documento.PELDANOS))
IMAGEN = datetime(2027, 1, 4, 11, 50, tzinfo=timezone.utc)
#: Latitud, longitud, radio en celdas, mm/h, y cuántas celdas avanza en 10 minutos (hacia el sur y hacia el este).
TORMENTAS = ((-5.0, -80.1, 7, 45, 0.1, -1.3), (-3.6, -81.6, 5, 25, -0.2, -0.9), (-8.6, -74.6, 9, 38, 0.3, -0.7), (-12.4, -70.4, 6, 18, 0.0, 0.8))


def lluvia(minutos_antes: int) -> np.ndarray:
    filas, columnas = np.mgrid[0:malla.FILAS, 0:malla.COLUMNAS]
    suma = np.zeros(filas.shape)
    for lat, lon, radio, maximo, sur, este in TORMENTAS:
        f, c = malla.celda(lat, lon)
        pasos = minutos_antes / 10
        suma += maximo * np.exp(-((filas - f + sur * pasos) ** 2 + ((columnas - c + este * pasos) / 1.4) ** 2) / (2 * radio**2))
    return np.where(suma < 0.3, 0, suma).astype(np.float32)


def ejemplo() -> dict:
    imagenes = [goes.Imagen(IMAGEN - timedelta(minutes=m), lluvia(m)) for m in range(60, -1, -10)]
    m = modelo.cargar()
    c = ciclo.calcular(imagenes, {}, m)
    return documento.documento(
        imagen=IMAGEN, lluvia=imagenes[-1].lluvia, ventanas=c.ventanas, probabilidades=[documento.en_porcentaje(x, SIN_CORREGIR) for x in c.cruda],
        tormentas=c.tormentas, ficha=m.ficha, comprobacion=ciclo.resumen(comprobados(), IMAGEN),
        ambiente=[{"fuente": f.texto, "corrida": None} for f in ambiente.FUENTES.values()], ahora=IMAGEN + timedelta(minutes=16), demo=True)


def comprobados(dias: int = 12) -> list[dict]:
    """Doce días de cuentas inventadas, para que la parte «en vivo» de la página tenga qué mostrar."""
    lineas = []
    for d in range(dias):
        x = comprueba.Cuenta()
        for k, (seco, llovio) in enumerate(((60000, 90), (900, 60), (300, 60), (90, 50), (40, 40))):
            peldano = (1, 6, 8, 12, 15)[k]
            veces = 1 + d % 3
            x.celdas[:, 1:, 0, peldano] += np.array([seco, llovio * veces])
            x.franjas[:, 1:, 0, d % 8] += np.array([seco, llovio * veces])
            x.crudas[:, 1:, peldano] += np.array([seco, llovio * veces])
        lineas.append({"v": comprueba.VERSION, "dia": f"{IMAGEN - timedelta(days=dias - d):%Y-%m-%d}", "emitidos": 70, "recibidos": 70, "esperados": comprueba.ESPERADAS, "sinSaber": 0,
                       "versiones": ["demo"], "celdas": x.celdas.tolist(), "franjas": x.franjas.tolist(), "crudas": x.crudas.tolist()})
    return lineas


if __name__ == "__main__":
    disco.escribe(DESTINO, documento.escribe(ejemplo()))
    print(DESTINO, DESTINO.stat().st_size)
