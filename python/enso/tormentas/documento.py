"""Arma ``tablero-tormentas/1``: lo que llueve ahora, las tormentas y la probabilidad por ventana (docs/tormentas.md).

El documento lleva dos mallas comprimidas (lluvia de ahora y probabilidad), no polígonos ya cortados: el mapa y la
consulta de un lugar guardado leen el mismo número, y el lugar se consulta en el navegador, sin mandarlo a ninguna parte.
"""

from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Optional

import numpy as np

from . import malla
from .celulas import Tormenta
from .rasgos import CON_TIEMPO, DATOS, FUERTE, RADIO_KM, VENTANAS, maximo_cerca

ESQUEMA = "tablero-tormentas/1"
NOTA = ("Proyección experimental del Observatorio ENSO Perú, con datos de la NOAA y del ECMWF (CC BY 4.0) modificados. "
        "No es un aviso oficial: los emite el SENAMHI.")
#: Recuadro del documento (filas y columnas de la malla): el Perú con unos 100 km de margen.
FILAS, COLUMNAS = slice(25, 525), slice(50, 430)
#: La probabilidad cambia suave (mira 10 km a la redonda): se da cada dos celdas. La lluvia, celda por celda.
SALTO = 2
#: Los peldaños de la probabilidad, en %. Más finos dirían una precisión que el ajuste no tiene.
PELDANOS = np.array([0, 1, 2, 3, 5, 7, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95])
#: Clases de lluvia en mm/h: 0 es «menos de 1»; 255 es sin dato, que no es lo mismo que seco.
CLASES = (1.0, 2.5, 5.0, 10.0, 20.0, 40.0)
SIN_DATO = 255
#: Fuera del Perú no se ajustó ni se comprobó nada: ahí no se da ninguna probabilidad.
FUERA = 254
#: Un distrito entra a la lista desde esta probabilidad, en %. Con menos no hay nada que decidir.
MINIMA_DISTRITO = 10
#: El porcentaje con que abre la página, y con el que se compara el examen con la validación.
MARCA = 20
#: El documento deja de valer cuando termina su primera hora: desde ahí nada de lo que llama «próxima hora» lo es.
VENCE = timedelta(minutes=VENTANAS[1][1])
MAXIMO_TORMENTAS = 80


def en_documento(a: np.ndarray) -> np.ndarray:
    """La muestra de celdas que lleva el documento: una de cada ``SALTO`` en cada dirección."""
    return a[FILAS, COLUMNAS][::SALTO, ::SALTO]


@lru_cache(maxsize=1)
def area() -> np.ndarray:
    """Las celdas en que se da una probabilidad: el Perú y lo que queda a menos de ``RADIO_KM`` de su borde."""
    return en_documento(maximo_cerca(malla.peru(), RADIO_KM)) > 0


def codifica(p: np.ndarray, se_sabe: np.ndarray) -> np.ndarray:
    """La probabilidad (0 a 1) como número de peldaño, con ``SIN_DATO`` y ``FUERA`` en su lugar."""
    peldano = np.searchsorted(PELDANOS, en_peldanos(p)).astype(np.uint8)
    return np.where(area(), np.where(se_sabe, peldano, SIN_DATO), FUERA).astype(np.uint8)


def donde_coinciden(una: np.ndarray, otra: np.ndarray) -> np.ndarray:
    """La primera, con ``SIN_DATO`` donde las dos se apartan más de un peldaño: ahí el número depende de lo que no se vio."""
    lejos = (np.minimum(una, otra) < FUERA) & (np.abs(una.astype(np.int16) - otra) > 1)
    return np.where(lejos, SIN_DATO, una).astype(np.uint8)


def en_porcentaje(peldano: np.ndarray, publicada: np.ndarray) -> np.ndarray:
    """Lo que se publica: el peldaño del modelo pasado por la corrección del momento y dicho en %."""
    tabla = np.arange(256, dtype=np.uint8)
    tabla[:len(PELDANOS)] = PELDANOS[publicada]
    return tabla[peldano]


def iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def comprime(a: np.ndarray) -> str:
    """Pares (valor, repeticiones de 1 a 255) por filas, en base64. Lo deshace ``descomprime`` en tormentas/malla.js."""
    plano = np.asarray(a, np.uint8).ravel()
    cortes = np.flatnonzero(np.diff(plano)) + 1
    inicios, fines = np.r_[0, cortes], np.r_[cortes, plano.size]
    pares = bytearray()
    for i, f in zip(inicios.tolist(), fines.tolist()):
        largo, valor = f - i, int(plano[i])
        pares += bytes((valor, 255)) * (largo // 255)
        if largo % 255:
            pares += bytes((valor, largo % 255))
    return base64.b64encode(bytes(pares)).decode("ascii")


def descomprime(texto: str, filas: int, columnas: int) -> np.ndarray:
    pares = np.frombuffer(base64.b64decode(texto, validate=True), np.uint8).reshape(-1, 2)
    plano = np.repeat(pares[:, 0], pares[:, 1])
    if plano.size != filas * columnas:
        raise ValueError(f"la malla trae {plano.size} celdas y se esperaban {filas * columnas}")
    return plano.reshape(filas, columnas)


def clases_de_lluvia(lluvia: np.ndarray) -> np.ndarray:
    corte = lluvia[FILAS, COLUMNAS]
    return np.where(np.isfinite(corte), np.digitize(np.nan_to_num(corte), CLASES), SIN_DATO).astype(np.uint8)


def en_peldanos(p: np.ndarray) -> np.ndarray:
    """La probabilidad (0 a 1) llevada al peldaño más cercano, en %."""
    medios = (PELDANOS[1:] + PELDANOS[:-1]) / 2
    return PELDANOS[np.digitize(p * 100, medios)].astype(np.uint8)


def _caja(salto: int) -> dict:
    paso = malla.PASO * salto
    return {"norte": round(malla.NORTE - malla.PASO * FILAS.start, 2), "oeste": round(malla.OESTE + malla.PASO * COLUMNAS.start, 2),
            "paso": round(paso, 2), "filas": (FILAS.stop - FILAS.start) // salto, "columnas": (COLUMNAS.stop - COLUMNAS.start) // salto}


def malla_de_lluvia(lluvia: np.ndarray) -> dict:
    return {**_caja(1), "clases": list(CLASES), "datos": comprime(clases_de_lluvia(lluvia))}


def malla_de_probabilidad(p: np.ndarray) -> dict:
    """``p`` viene en % (o ``SIN_DATO`` o ``FUERA``) y en la muestra del documento."""
    return {**_caja(SALTO), "datos": comprime(p)}


def celda_de_probabilidad(lat: float, lon: float) -> tuple[int, int] | None:
    """La celda de esa muestra que contiene un punto. Es, paso por paso, la cuenta de ``valorEn`` (tormentas/malla.js): en el
    borde entre dos celdas, otra cuenta igual de correcta elegiría la vecina y la lista no diría lo mismo que el mapa."""
    c = _caja(SALTO)
    f, k = int(np.floor((c["norte"] - lat) / c["paso"])), int(np.floor((lon - c["oeste"]) / c["paso"]))
    return (f, k) if 0 <= f < c["filas"] and 0 <= k < c["columnas"] else None


def _punto(centro: tuple[float, float]) -> list[float]:
    """Latitud y longitud (centésimas) de una posición en celdas."""
    return [round(malla.NORTE - malla.PASO * (centro[0] + 0.5), 2), round(malla.OESTE + malla.PASO * (centro[1] + 0.5), 2)]


def _en_caja(t: Tormenta) -> bool:
    return FILAS.start <= t.centro[0] < FILAS.stop and COLUMNAS.start <= t.centro[1] < COLUMNAS.stop


def _tormenta(t: Tormenta, numero: int, imagen: datetime, error_km: dict[str, list[float]]) -> dict:
    futuro = [{"hora": iso(imagen + timedelta(minutes=int(m))), "centro": _punto(t.dentro_de(int(m))), "radioKm": radios}
              for m, radios in error_km.items()]
    return {"id": numero, "centro": _punto(t.centro), "areaKm2": int(round(t.area_km2, -1)), "maximoMmH": round(t.maximo),
            "velocidadKmH": round(t.rapidez), "rumbo": t.rumbo, "tendencia": t.tendencia(imagen),
            "pasado": [{"hora": iso(h), "centro": _punto(c)} for h, c, _ in t.pasado], "futuro": futuro}


@lru_cache(maxsize=1)
def capitales() -> list[tuple[str, str, float, float]]:
    """Ubigeo, nombre, latitud y longitud de la capital de cada distrito."""
    doc = json.loads((DATOS.parents[1] / "data" / "ubigeo.json").read_text(encoding="utf-8"))
    return [(d["ubigeo"], d["name"], round(d["lat"], 3), round(d["lon"], 3)) for d in doc["districts"]]


def _se_lee(valor: int) -> Optional[int]:
    return valor if valor < FUERA else None


def _anota(cuentas: dict, departamento: str, p: list[Optional[int]]) -> None:
    """Suma una capital a su departamento y, si le falta dato, en qué ventanas."""
    cuenta = cuentas.setdefault(departamento, {"total": 0, "sinDato": {}})
    cuenta["total"] += 1
    faltan = "".join(str(numero) for numero, x in zip(VENTANAS, p) if x is None)
    if faltan:
        cuenta["sinDato"][faltan] = cuenta["sinDato"].get(faltan, 0) + 1


def _mayor(p: list[Optional[int]]) -> int:
    return max((x for x in p if x is not None), default=0)


def distritos(probabilidades: list[np.ndarray]) -> tuple[list[dict], dict]:
    """Los distritos cuya capital tiene, en alguna hora, la probabilidad mínima (primero el más probable y el más próximo), y, por
    departamento, cuántas capitales se miran y a cuántas les falta dato, según en qué ventanas («34»: en la tercera y la cuarta).
    Sin esa cuenta, una lista vacía se leería como «no hay peligro», y un departamento que el satélite no vio, igual que uno
    tranquilo. Con las ventanas juntas se leería al revés: uno al que solo le falta la última parecería no haberse visto nunca."""
    salen, cuentas = [], {}
    for ubigeo, nombre, lat, lon in capitales():
        donde = celda_de_probabilidad(lat, lon)
        p = [_se_lee(int(x[donde])) for x in probabilidades]
        _anota(cuentas, ubigeo[:2], p)
        if _mayor(p) >= MINIMA_DISTRITO:
            salen.append({"ubigeo": ubigeo, "nombre": nombre, "punto": [lat, lon], "p": p})
    salen.sort(key=lambda d: (-_mayor(d["p"]), d["p"].index(_mayor(d["p"])), d["ubigeo"]))
    return salen, dict(sorted(cuentas.items()))


def _aciertos(ficha: dict) -> dict:
    """Los aciertos que se publican de cada zona. Regla escrita antes del examen: si lo que anunció en los días del examen queda
    por debajo del intervalo de la validación, se publica el examen, que es el peor, y no el que conviene."""
    salen = {}
    for zona in ("peru", "costa"):
        validacion, examen = ficha["conTiempo"][zona], ficha["examen"]["conTiempo"][zona]
        v, e = (next(x for x in filas if x["desdePct"] == MARCA) for filas in (validacion, examen))
        salen[zona] = examen if e["vistasPct"] < v["vistasRango"][0] else validacion
    return salen


def _modelo(ficha: dict) -> dict:
    """Lo que la página dice del modelo. La ficha entera está en ``datos/modelo.json``."""
    def sin_sueltas(tablas: dict) -> dict:
        return {g: [{k: v for k, v in x.items() if k != "falsasSueltasPct"} for x in tablas[g]] for g in ("peru", "costa")}
    return {"version": ficha["version"], "dias": ficha["dias"], "diasExamen": ficha["examen"]["dias"],
            "conTiempo": sin_sueltas(_aciertos(ficha)), "validacion": sin_sueltas(ficha["conTiempo"]),
            "siguenPct": ficha["pistas"]["60"]["siguenPct"], "fiabilidad": ficha["fiabilidad"][str(CON_TIEMPO)]}


def documento(*, imagen: datetime, lluvia: np.ndarray, ventanas: list[tuple[datetime, datetime]],
              probabilidades: list[np.ndarray], tormentas: list[Tormenta], ficha: dict, comprobacion: Optional[dict],
              ambiente: dict[str, Optional[datetime]], ahora: datetime, demo: bool) -> dict:
    dentro = [t for t in tormentas if _en_caja(t)]
    lista, cuentas = distritos(probabilidades)
    return {
        "schema": ESQUEMA, "nota": NOTA, "demo": demo, "generadoEn": iso(ahora), "venceEn": iso(imagen + VENCE),
        "imagen": {"hora": iso(imagen), "fuente": "NOAA, GOES-19, Enterprise Rain Rate"},
        "ambiente": [{"fuente": fuente, "corrida": corrida and iso(corrida)} for fuente, corrida in ambiente.items()],
        "evento": {"mmH": FUERTE, "radioKm": RADIO_KM},
        "lluvia": malla_de_lluvia(lluvia),
        "ventanas": [{"ventana": i + 1, "desde": iso(d), "hasta": iso(h), "malla": malla_de_probabilidad(p)}
                     for i, ((d, h), p) in enumerate(zip(ventanas, probabilidades))],
        "tormentas": [_tormenta(t, i + 1, imagen, ficha["error_km"]) for i, t in enumerate(dentro[:MAXIMO_TORMENTAS])],
        "tormentasVistas": len(dentro),
        "distritos": lista,
        "capitales": cuentas,
        "modelo": _modelo(ficha),
        "comprobacion": comprobacion,
    }


def escribe(doc: dict) -> bytes:
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
