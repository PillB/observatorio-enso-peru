"""Ajusta y compara el modelo de tormentas con días pasados. Todo sale de fuentes abiertas y se puede rehacer entero.

    pip install -r requirements-tormentas.txt -r requirements-tormentas-ajuste.txt
    python -m tools.tormentas_ajuste bajar    --cache CARPETA                    # unos 300 MB leídos y 15 s por día
    python -m tools.tormentas_ajuste bajar    --cache OTRA --lista examen        # los del examen, siempre en otra carpeta
    python -m tools.tormentas_ajuste tabla    --cache CARPETA                    # rasgos y lo ocurrido, 15 s por día (y con OTRA)
    python -m tools.tormentas_ajuste comparar --cache CARPETA                    # rutas alternativas, con error por días
    python -m tools.tormentas_pistas          --cache CARPETA                    # error de la posición futura
    python -m tools.tormentas_ajuste ajustar  --cache CARPETA                    # escribe enso/tormentas/datos/modelo.*
    python -m tools.tormentas_ajuste comparar --cache CARPETA --adelante --anota # la prueba hacia adelante, a la ficha
    python -m tools.tormentas_ajuste examen   --cache CARPETA --nuevos OTRA      # el modelo ya hecho, en días nunca vistos
    python -m tools.tormentas_ajuste informe                                     # las tablas de docs/tormentas.md

Los días están en ``tools/tormentas_dias.json``, con cómo se eligieron. Cuatro reglas para no engañarse:

* Los rasgos salen del mismo código que usa el cálculo en vivo (``enso.tormentas.rasgos``): lo que se prueba es lo que corre.
* Se deja fuera por bloques de días (días a dos o menos de distancia van juntos), nunca por celdas: dos celdas de la misma
  tormenta, o la misma tormenta una hora después, son casi el mismo dato.
* El error de cada comparación se mide sorteando grupos de días seguidos (``recalibra.bloques``). Además se ajusta con lo
  anterior a una fecha y se prueba con lo que vino después, que es como se usa de verdad.
* Con esos días también se eligieron los rasgos y el modelo. Por eso hay un ``examen`` aparte: días que nadie había bajado,
  calificados una sola vez, con el modelo terminado.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable, Iterator

import httpx
import numpy as np

from enso import disco
from enso.nombre import UA
from enso.tablero.pro_red import FuenteError, pide
from enso.tormentas import ambiente, arboles, comprueba, documento, ecmwf, gfs, goes, malla, modelo, movimiento, rasgos, recalibra
from enso.tormentas.rasgos import CON_TIEMPO, DEMORA_MIN, FUERTE, VENTANAS

UTC = timezone.utc
IMAGENES = 193  # de las 23:00 UTC del día anterior a las 07:00 del siguiente
PRIMERA = 6     # la imagen de las 00:00
EMISIONES = 24  # una por hora; las de la madrugada siguiente solo dicen cómo terminó la noche (``con_tiempo``)
DE_MAS = 5
#: De las celdas del Perú, se toma una de cada dos en cada dirección y de esas esta parte: las vecinas repiten el dato.
PARTE = 0.12
PLIEGUES = 6
CASOS_CURVA = 1000
#: Desde aquí, solo para probar hacia adelante: la temporada de El Niño, que el ajuste no ve en esa prueba.
CORTE = date(2026, 11, 1)
RESPIRO = timedelta(days=7)  # entre lo último que se ajusta y lo primero que se prueba
SORTEOS = 4000


# --- Bajar ----------------------------------------------------------------------------------------------------------

def horas_del_dia(dia: date) -> list[datetime]:
    inicio = datetime(dia.year, dia.month, dia.day, tzinfo=UTC) - timedelta(hours=1)
    return [inicio + timedelta(minutes=10 * k) for k in range(IMAGENES)]


def corridas_de(dia: date, fuente: str) -> list[datetime]:
    """Las corridas que habría usado alguna emisión del día."""
    horas = horas_del_dia(dia)
    return sorted({ambiente.FUENTES[fuente].corrida_para(horas[k] + timedelta(minutes=DEMORA_MIN)) for k in _emisiones()})


def _emisiones() -> range:
    return range(PRIMERA, PRIMERA + 6 * (EMISIONES + DE_MAS), 6)


def bajar_europeo(corrida: datetime, cache: Path, cliente: httpx.Client) -> str:
    destino = cache / "ec" / f"{corrida:%Y%m%d%H}.npz"
    if destino.exists():
        return "ya estaba"
    for serie in ("oper", "scda"):  # hasta 2025, las corridas de 06 y 18 UTC tenían otro nombre
        try:
            a = ecmwf.bajar(corrida, lambda u, r: pide(cliente, u, r), serie)
            break
        except FuenteError as e:
            if serie == "scda" or "HTTP 404" not in str(e):
                raise
    buf = io.BytesIO()
    np.savez_compressed(buf, **a.campos)
    disco.escribe(destino, buf.getvalue())
    return "bajada"


def bajar_dia(dia: date, cache: Path, cliente: httpx.Client) -> str:
    for corrida in corridas_de(dia, "ec"):
        bajar_europeo(corrida, cache, cliente)
    destino = cache / f"{dia}.npz"
    if destino.exists():
        return "ya estaba"
    horas, faltan = horas_del_dia(dia), []
    hay = goes.disponibles(lambda u: pide(cliente, u), horas[0], horas[-1])
    imagenes = goes.bajar(lambda u: pide(cliente, u), list(hay.values()), faltan.append)
    lluvia = np.full((IMAGENES, malla.FILAS, malla.COLUMNAS), -1, np.int16)
    for im in imagenes:
        lluvia[horas.index(im.hora)] = np.rint(np.nan_to_num(im.lluvia, nan=-0.1) * 10)
    corridas = corridas_de(dia, "gfs")
    ambientes = [gfs.bajar(c, lambda u, r: pide(cliente, u, r)) for c in corridas]
    campos = {k: np.stack([a.campos[k] for a in ambientes]) for k in ambientes[0].campos}
    aparte = cache / f"_{dia}.npz"  # hasta que esté completo, con otro nombre: un corte no deja un día a medias
    np.savez_compressed(aparte, imagenes=lluvia, corridas=np.array([c.isoformat() for c in corridas]), **campos)
    aparte.replace(destino)
    return f"{len(imagenes)} de {IMAGENES} imágenes; {len(faltan)} descartadas"


# --- Tabla de casos -------------------------------------------------------------------------------------------------

def abrir_dia(ruta: Path) -> tuple[np.ndarray, dict[tuple[str, datetime], object]]:
    """La lluvia del día y las corridas de los modelos del tiempo, por fuente y hora."""
    with np.load(ruta, allow_pickle=False) as z:
        lluvia = z["imagenes"].astype(np.float32) / 10
        ambientes = {("gfs", datetime.fromisoformat(str(c))): gfs.Ambiente(datetime.fromisoformat(str(c)), {k: z[k][i] for k in gfs.CAMPOS})
                     for i, c in enumerate(z["corridas"])}
    for corrida in corridas_de(date.fromisoformat(ruta.stem), "ec"):
        ambientes["ec", corrida] = ambiente.abrir(ruta.parent / "ec" / f"{corrida:%Y%m%d%H}.npz", "ec", corrida)
    lluvia[lluvia < 0] = np.nan
    return lluvia, ambientes


def se_sabe(dentro: np.ndarray) -> np.ndarray:
    """Dónde casi todas las imágenes de una ventana tenían dato, con la regla con que se cuenta en vivo (``comprueba.ocurrio``). Lo que
    el satélite no vio no es un lugar seco. En los días de este ajuste y de su examen no hubo ninguno dentro del Perú."""
    huecos = [rasgos.falta(x) > rasgos.FALTA_MAXIMA for x in dentro if not np.isfinite(x).all()]
    return np.sum(huecos, axis=0) <= len(dentro) // comprueba.UNA_DE if huecos else np.ones(dentro.shape[1:], bool)


def _ventanas_de(k: int, horas: list[datetime], lluvia: np.ndarray, ambientes: dict) -> Iterator[tuple[rasgos.Ventana, np.ndarray, np.ndarray]]:
    """Las ventanas que se habrían emitido con la imagen ``k``, la lluvia máxima que hubo en cada una y dónde se sabe."""
    hay = np.isfinite(lluvia).any((1, 2))
    if not hay[k - 3:k + 1].all():
        return
    emision = horas[k] + timedelta(minutes=DEMORA_MIN)
    usa = {n: ambientes[n, f.corrida_para(emision)] for n, f in ambiente.FUENTES.items()}
    v = movimiento.flujo(horas[k - 3:k + 1], [rasgos.rellena(x) for x in lluvia[k - 3:k + 1]])
    for w in rasgos.ventanas(lluvia[k], lluvia[k - 3], v, horas[k], usa):
        dentro = [i for i, h in enumerate(horas) if w.desde < h <= w.hasta]
        if len(dentro) == (w.hasta - w.desde) / goes.CADA and hay[dentro].all():
            yield w, np.nan_to_num(lluvia[dentro]).max(0), se_sabe(lluvia[dentro])


def tabla(ruta: Path, parte: float = PARTE, de: Optional[np.ndarray] = None) -> np.ndarray:
    """Una fila por celda, emisión y ventana en que se sabe qué pasó: ventana, imagen, fila, columna, si llovió fuerte y los rasgos.
    ``parte``: de las celdas que se publican, cuántas. ``de``: solo las de ese dibujo, en vez de todo el Perú."""
    dia = date.fromisoformat(ruta.stem)
    lluvia, ambientes = abrir_dia(ruta)
    horas, azar = horas_del_dia(dia), np.random.default_rng(dia.toordinal())
    filas, columnas = np.nonzero(malla.peru() if de is None else de)
    toma = (filas % 2 == 0) & (columnas % 2 == 0) & (azar.random(filas.size) < parte)  # las mismas todo el día
    f, c, partes = filas[toma], columnas[toma], []
    for k in _emisiones():
        for w, maxima, sabe in _ventanas_de(k, horas, lluvia, ambientes):
            si = rasgos.maximo_cerca(maxima >= FUERTE)[f, c]
            x = modelo.matriz({n: a[f, c] for n, a in w.campos.items()}, modelo.COMPLETO)
            filas_ = np.column_stack([np.full(f.size, w.numero), np.full(f.size, k), f, c, si, x]).astype(np.float32)
            partes.append(filas_[sabe[f, c]])
    return np.concatenate(partes) if partes else np.zeros((0, 5 + len(modelo.sentidos(modelo.COMPLETO))), np.float32)


def _tabla_a_disco(ruta: Path) -> str:
    destino, t0 = ruta.with_suffix(".tabla.npy"), time.monotonic()
    if not destino.exists():
        t = tabla(ruta)
        np.save(destino, t)
        return f"{ruta.stem}: {len(t)} casos, {t[:, 4].mean() if len(t) else 0:.3f} con lluvia fuerte, {time.monotonic() - t0:.0f} s"
    return f"{ruta.stem}: ya estaba"


# --- Casos y puntajes -----------------------------------------------------------------------------------------------

class Casos:
    """Todos los casos con su día. ``x`` va en el orden de ``modelo.sentidos(COMPLETO)``."""

    def __init__(self, parte: float, *carpetas: Path):
        archivos = sorted((r for c in carpetas for r in c.glob("*.tabla.npy")), key=lambda r: r.name)
        leidas = [(date.fromisoformat(r.name[:10]), self._algunas(np.load(r), parte)) for r in archivos]
        leidas = [(d, t) for d, t in leidas if len(t)]
        self.dias = [d for d, _ in leidas]
        todo = np.concatenate([t for _, t in leidas])
        self.dia = np.repeat(np.arange(len(leidas)), [len(t) for _, t in leidas])
        self.ventana, self.y, self.x = todo[:, 0].astype(int), todo[:, 4].astype(np.float64), todo[:, 5:]
        self.emision, self.celda = (todo[:, 1].astype(int) - PRIMERA) // 6, (todo[:, 2] * malla.COLUMNAS + todo[:, 3]).astype(int)
        self.cuenta = self.emision < EMISIONES
        self.nombres = list(modelo.sentidos(modelo.COMPLETO))
        self.region = self.columna("region").astype(int)

    @staticmethod
    def _algunas(t: np.ndarray, parte: float) -> np.ndarray:
        """Una parte de las celdas, cada una con todo su día: ``con_tiempo`` necesita la serie completa."""
        celda = t[:, 2] * malla.COLUMNAS + t[:, 3]
        hay = np.unique(celda)
        return t[np.isin(celda, np.random.default_rng(0).choice(hay, int(len(hay) * parte), replace=False))]

    def columna(self, nombre: str) -> np.ndarray:
        return self.x[:, self.nombres.index(nombre)]

    def pliegue(self) -> np.ndarray:
        """El bloque de cada caso: días a dos o menos de distancia quedan en el mismo pliegue."""
        salto = [0] + [int((b - a).days > 2) for a, b in zip(self.dias, self.dias[1:])]
        return (np.cumsum(salto) % PLIEGUES)[self.dia]


Predice = Callable[[np.ndarray, np.ndarray], np.ndarray]


def _frecuencia(grupo: np.ndarray, y: np.ndarray, freno: float) -> Predice:
    """La frecuencia de cada grupo en los casos de ajuste, con freno hacia la frecuencia general."""
    def f(ajusta: np.ndarray, prueba: np.ndarray) -> np.ndarray:
        n = np.bincount(grupo[ajusta], minlength=grupo.max() + 1)
        si = np.bincount(grupo[ajusta], weights=y[ajusta], minlength=grupo.max() + 1)
        return ((si + freno * y[ajusta].mean()) / (n + freno))[grupo[prueba]]
    return f


def _arboles(c: Casos, usa: list[str], con_sentido: bool = True):
    from sklearn.ensemble import HistGradientBoostingClassifier

    columnas = [c.nombres.index(n) for n in usa]
    sentido = [modelo.sentidos(modelo.COMPLETO)[n] if con_sentido else 0 for n in usa]

    def ajusta_uno(ajusta: np.ndarray):
        # Hojas de al menos el 0,5 % de los casos: con hojas de 300, desde 40 % decía 54 y ocurría 46 (ventana de 3 a 6 horas).
        m = HistGradientBoostingClassifier(max_iter=100, learning_rate=0.07, max_leaf_nodes=15, min_samples_leaf=max(1, ajusta.size // 200),
                                           l2_regularization=50, max_features=0.3, monotonic_cst=sentido, random_state=0)
        return m.fit(c.x[np.ix_(ajusta, columnas)], c.y[ajusta])

    return ajusta_uno, columnas


def _predice_arboles(c: Casos, usa: list[str], con_sentido: bool = True) -> Predice:
    ajusta_uno, columnas = _arboles(c, usa, con_sentido)
    return lambda ajusta, prueba: ajusta_uno(ajusta).predict_proba(c.x[np.ix_(prueba, columnas)])[:, 1]


def curva(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    """De lo que dijo un modelo en casos que no vio a lo que ocurrió, por peldaños y sin bajar nunca. Un peldaño con menos de
    ``CASOS_CURVA`` se junta con el de abajo: así lo más alto que se publica es lo más alto que se pudo comprobar."""
    from sklearn.isotonic import isotonic_regression

    peldano = np.digitize(p, (documento.PELDANOS[1:] + documento.PELDANOS[:-1]) / 200)
    n = np.bincount(peldano, minlength=len(documento.PELDANOS))
    for k in range(len(n) - 1, 0, -1):
        if 0 < n[k] < CASOS_CURVA:
            peldano[peldano == k] = k - 1
            n[k - 1], n[k] = n[k - 1] + n[k], 0
    hay = np.flatnonzero(n)
    dicho, hubo = (np.bincount(peldano, weights=w, minlength=len(n))[hay] / n[hay] for w in (p, y))
    return np.stack([dicho, isotonic_regression(hubo, sample_weight=n[hay])])


def con_curva(c: Casos, predice: Predice) -> Predice:
    """La misma ruta, con la curva sacada solo de los casos de ajuste: se predice cada bloque sin verlo y se mira qué ocurrió."""
    pliegue = c.pliegue()

    def f(ajusta: np.ndarray, prueba: np.ndarray) -> np.ndarray:
        p = np.full(len(ajusta), np.nan)
        for k in np.unique(pliegue[ajusta]):
            es = pliegue[ajusta] == k
            p[es] = predice(ajusta[~es], ajusta[es])
        return np.interp(predice(ajusta, prueba), *curva(p, c.y[ajusta]))
    return f


def mezcla(rutas_: list[Predice]) -> Predice:
    """El promedio de los logitos de varias rutas."""
    def f(ajusta: np.ndarray, prueba: np.ndarray) -> np.ndarray:
        p = [np.clip(r(ajusta, prueba), 1e-4, 1 - 1e-4) for r in rutas_]
        return 1 / (1 + np.exp(-np.mean([np.log(x / (1 - x)) for x in p], 0)))
    return f


def _logistica(c: Casos) -> Predice:
    """La ruta sencilla: los mismos rasgos en logaritmo, la hora en dos ondas y la región aparte."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    partes = []
    for i, n in enumerate(c.nombres):
        if n not in ("hora_local", "region"):
            partes.append(np.sign(c.x[:, i]) * np.log(np.abs(c.x[:, i]) + (3e-3 if "fuerte_" in n or "lluvia_" in n else 1)))
    angulo = 2 * np.pi * c.columna("hora_local") / 24
    for onda in (np.sin(angulo), np.cos(angulo), np.sin(2 * angulo), np.cos(2 * angulo)):
        partes += [onda, onda * (c.region == 2), onda * (c.region == 3)]
    a = np.column_stack([*partes, c.region == 2, c.region == 3])

    def f(ajusta: np.ndarray, prueba: np.ndarray) -> np.ndarray:
        e = StandardScaler().fit(a[ajusta])
        return LogisticRegression(alpha=5, max_iter=400).fit(e.transform(a[ajusta]), c.y[ajusta]).predict_proba(e.transform(a[prueba]))[:, 1]
    return f


def _tramo(c: Casos) -> np.ndarray:
    """El grupo de «lo habitual»: región, tramo de 3 horas y si es temporada de lluvias."""
    temporada = np.isin(np.array([d.month for d in c.dias])[c.dia], (12, 1, 2, 3, 4)).astype(int)
    return c.region * 8 + (c.columna("hora_local") // 3).astype(int) + 32 * temporada


#: Lo que se sabe sin mirar el satélite: qué agregan las imágenes a lo que ya dicen los modelos del tiempo.
SIN_SATELITE = ["hora_local", "region", "altura", *modelo.AMBIENTE["gfs"], *modelo.AMBIENTE["ec"]]


def rutas(c: Casos) -> dict[str, Predice]:
    logistica, completos = _logistica(c), _predice_arboles(c, c.nombres)
    return {
        "lo habitual": _frecuencia(_tramo(c), c.y, 200),
        "sigue donde está": _frecuencia((c.columna("aqui_maximo") >= FUERTE).astype(int), c.y, 1),
        "se mueve sin cambiar": _frecuencia((c.columna("maximo") >= FUERTE).astype(int), c.y, 1),
        "logística": logistica,
        "solo modelos del tiempo": _predice_arboles(c, SIN_SATELITE),
        "árboles sin movimiento": _predice_arboles(c, [n for n in c.nombres if n not in modelo.LLUVIA]),
        **{f"árboles, {' y '.join(j) or 'sin modelos del tiempo'}": _predice_arboles(c, list(modelo.sentidos(j))) for j in modelo.JUEGOS[1:]},
        "árboles sin sentido impuesto": _predice_arboles(c, c.nombres, con_sentido=False),
        "árboles": completos,
        "árboles con curva": con_curva(c, completos),
        "árboles y logística": mezcla([completos, logistica]),
        "árboles y logística con curva": con_curva(c, mezcla([completos, logistica])),
    }


def dejar_fuera(c: Casos, predice: Predice) -> np.ndarray:
    """La predicción de cada caso hecha sin ver su bloque de días."""
    p, pliegue = np.full(c.y.size, np.nan), c.pliegue()
    for numero in VENTANAS:
        for k in np.unique(pliegue):
            esta = c.ventana == numero
            ajusta, prueba = np.flatnonzero(esta & c.cuenta & (pliegue != k)), np.flatnonzero(esta & (pliegue == k))
            p[prueba] = predice(ajusta, prueba)
    return p


def hacia_adelante(c: Casos, predice: Predice, corte: date = CORTE) -> np.ndarray:
    """Ajusta con los días anteriores al corte y predice desde una semana después; NaN en los demás."""
    p, antes, despues = np.full(c.y.size, np.nan), *(np.array(x)[c.dia] for x in ([d < corte for d in c.dias], [d >= corte + RESPIRO for d in c.dias]))
    for numero in VENTANAS:
        prueba = np.flatnonzero((c.ventana == numero) & despues)
        p[prueba] = predice(np.flatnonzero((c.ventana == numero) & c.cuenta & antes), prueba)
    return p


def mejora(c: Casos, p: np.ndarray, vara: np.ndarray, donde: np.ndarray) -> tuple[float, float, float]:
    """Mejora del puntaje de Brier sobre la vara, en %, con su intervalo del 90 % sorteando grupos de días."""
    e, v = (np.bincount(c.dia[donde], weights=(q[donde] - c.y[donde]) ** 2, minlength=len(c.dias)) for q in (p, vara))
    sin, con = _sorteadas(e, v, c.dias)
    return tuple(round(100 * float(q), 1) for q in (1 - e.sum() / v.sum(), *np.quantile(1 - sin / con, (0.05, 0.95))))


def _sorteadas(parte: np.ndarray, total: np.ndarray, dias: list[date]) -> tuple[np.ndarray, np.ndarray]:
    """Las dos sumas en cada sorteo de grupos de días, contando solo los días que tienen algo que contar."""
    hay = np.flatnonzero(total)
    sorteo = recalibra.sorteo([dias[i] for i in hay], SORTEOS)
    return sorteo @ parte[hay], sorteo @ total[hay]


#: Regiones de cada grupo y si solo cuentan los casos donde no llovía al emitir («Empieza»): acertar que sigue es lo fácil.
GRUPOS = {"peru": ((0, 1, 2, 3), False), "costa": ((0, 1), False), "sierra": ((2,), False), "selva": ((3,), False),
          "peruEmpieza": ((0, 1, 2, 3), True), "costaEmpieza": ((0, 1), True)}


def del_grupo(c: Casos, grupo: str, numero: int) -> np.ndarray:
    regiones, empieza = GRUPOS[grupo]
    quiere = (c.ventana == numero) & c.cuenta & np.isin(c.region, regiones)
    return quiere & (c.columna("aqui_maximo") < FUERTE) if empieza else quiere


def habilidad(c: Casos, p: np.ndarray, vara: np.ndarray) -> dict[str, list[tuple[float, float, float]]]:
    sirve = np.isfinite(p) & np.isfinite(vara)
    return {g: [mejora(c, p, vara, sirve & del_grupo(c, g, h)) for h in VENTANAS] for g in GRUPOS}


def _series(c: Casos, valor: np.ndarray, numero: int, cuales: np.ndarray) -> np.ndarray:
    """``valor`` de una ventana como tabla ``[celda y día, emisión]``; NaN donde no hubo."""
    clave, indice = np.unique(c.dia.astype(np.int64) * malla.FILAS * malla.COLUMNAS + c.celda, return_inverse=True)
    tabla_ = np.full((clave.size, EMISIONES + DE_MAS), np.nan)
    usa = c.ventana == numero
    tabla_[indice[usa], c.emision[usa]] = valor[usa]
    return tabla_[np.bincount(indice, weights=cuales, minlength=clave.size) > 0]


def comienzos(c: Casos, p: np.ndarray, regiones: tuple[int, ...], umbral: float) -> tuple[np.ndarray, np.ndarray]:
    """Por día: las lluvias fuertes que empiezan y cuántas se anunciaron con tiempo (``con_tiempo`` dice cómo se cuentan)."""
    cuales = np.isin(c.region, regiones)
    llueve, avisa = _series(c, c.y, 1, cuales), _series(c, p, CON_TIEMPO, cuales)
    empieza, visto = np.zeros(len(c.dias)), np.zeros(len(c.dias))
    if not len(llueve):
        return empieza, visto
    dia = np.nanmax(_series(c, c.dia, 1, cuales), 1).astype(int)
    for s in range(5, llueve.shape[1]):
        nueva = (llueve[:, s] == 1) & (llueve[:, s - 3:s] == 0).all(1) & np.isfinite(avisa[:, s - 5:s - 2]).all(1)
        empieza += np.bincount(dia[nueva], minlength=len(c.dias))
        visto += np.bincount(dia[nueva], weights=(avisa[nueva, s - 5:s - 2] >= umbral).any(1), minlength=len(c.dias))
    return empieza, visto


def con_tiempo(c: Casos, p: np.ndarray, regiones: tuple[int, ...], umbral: float) -> dict:
    """De las lluvias fuertes que *empiezan* (3 horas secas antes), cuántas se habían anunciado con 3 horas o más.

    La ventana ``CON_TIEMPO`` de una emisión cubre la primera hora de las emisiones 3, 4 y 5 horas después. Por eso la
    lluvia que empieza en la emisión ``s`` se anunció a tiempo si alguna de ``s-3``, ``s-4`` o ``s-5`` pasó el umbral.

    Las falsas se cuentan igual, por episodio: las horas seguidas en que un lugar estuvo marcado son una sola marca, y es falsa si
    en ninguna de las ventanas que cubrió llovió fuerte ahí. ``falsasSueltasPct`` las cuenta hora por hora.
    """
    cuales = np.isin(c.region, regiones)
    avisa, paso = _series(c, p, CON_TIEMPO, cuales), _series(c, c.y, CON_TIEMPO, cuales)
    empieza, visto = comienzos(c, p, regiones, umbral)
    sirve = np.isfinite(avisa) & np.isfinite(paso)
    si = avisa[sirve] >= umbral
    return {"desdePct": round(100 * umbral), "empiezan": int(empieza.sum()), "diasConLluvia": int((empieza > 0).sum()),
            "vistasPct": round(100 * visto.sum() / max(empieza.sum(), 1), 1), "vistasRango": _por_dias(visto, empieza, c.dias),
            "falsasPct": _episodios_falsos(sirve & (np.nan_to_num(avisa, nan=-1) >= umbral), paso),
            "falsasSueltasPct": round(100 * float((paso[sirve][si] == 0).mean()), 1) if si.any() else None,
            "tiempoAvisadoPct": round(100 * float(si.mean()), 1)}


def _episodios_falsos(marcado: np.ndarray, paso: np.ndarray) -> float | None:
    """De los tramos de horas seguidas marcadas (``[lugar y día, emisión]``), en cuántos no llovió fuerte, en %."""
    if not marcado.any():
        return None
    numero = np.cumsum(marcado & ~np.pad(marcado, ((0, 0), (1, 0)))[:, :-1]).reshape(marcado.shape)
    llovio = np.bincount(numero[marcado], weights=paso[marcado])[1:] > 0
    return round(100 * float((~llovio).mean()), 1)


def _por_dias(parte: np.ndarray, total: np.ndarray, dias: list[date]) -> list[float]:
    """El intervalo del 90 % de una proporción, en %, sorteando grupos de días."""
    if not total.any():
        return [0, 100]
    vistas, todas = _sorteadas(parte, total, dias)
    return [round(100 * float(q)) for q in np.quantile(vistas / todas, (0.05, 0.95))]


#: Umbrales de aviso que se prueban. Quien decide elige según lo que le cuesta cada error.
UMBRALES = (0.1, 0.15, 0.2, 0.3, 0.4, 0.5)


def comparar(c: Casos, prueba: Callable[[Casos, Predice], np.ndarray], solo: list[str]) -> dict[str, np.ndarray]:
    todas = {n: f for n, f in rutas(c).items() if not solo or n in (*solo, "lo habitual")}
    salen = {}
    for nombre, predice in todas.items():
        t0 = time.monotonic()
        salen[nombre] = prueba(c, predice)
        filas = habilidad(c, salen[nombre], salen["lo habitual"])
        print(f"{nombre} ({time.monotonic() - t0:.0f} s)")
        for g, valores in filas.items():
            print(f"    {g:13s}" + "  ".join(f"{v:5.1f} [{a:5.1f},{b:5.1f}]" for v, a, b in valores), flush=True)
        for g in ("peru", "costa"):
            filas_ = [con_tiempo(c, salen[nombre], GRUPOS[g][0], u) for u in UMBRALES]
            print(f"    {g} con 3 h, {filas_[0]['empiezan']} comienzos en {filas_[0]['diasConLluvia']} días: " + "; ".join(f"{x['desdePct']} % ve {x['vistasPct']} {x['vistasRango']} falsas {x['falsasPct']} ({x['tiempoAvisadoPct']} % del tiempo)" for x in filas_), flush=True)
    return salen


# --- Ajuste final ---------------------------------------------------------------------------------------------------

def fiabilidad(c: Casos, p: np.ndarray, donde: np.ndarray) -> list[list[float]]:
    """Por tramo de probabilidad: la media pronosticada, la frecuencia ocurrida (en %) y los casos."""
    cortes = np.array([0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8])
    tramo = np.digitize(p[donde], cortes)
    return [[round(100 * p[donde][tramo == k].mean(), 1), round(100 * c.y[donde][tramo == k].mean(), 1), int((tramo == k).sum())]
            for k in range(len(cortes) + 1) if (tramo == k).any()]


def _bosques(c: Casos, juego: modelo.Juego) -> dict[tuple[modelo.Juego, int], arboles.Bosque]:
    """Los árboles que se publican para una combinación de modelos del tiempo: con todos los días."""
    ajusta_uno, _ = _arboles(c, list(modelo.sentidos(juego)))
    salen = {}
    for numero in VENTANAS:
        salen[juego, numero] = arboles.de_sklearn(ajusta_uno(np.flatnonzero((c.ventana == numero) & c.cuenta)))
        print(juego, numero, flush=True)
    return salen


def _filas(c: Casos, p: np.ndarray, vara: np.ndarray) -> dict[str, list[dict]]:
    return {g: [{"ventana": h, "mejoraPct": v[0], "rango": v[1:]} for h, v in zip(VENTANAS, x)] for g, x in habilidad(c, p, vara).items()}


def aciertos(c: Casos, p: np.ndarray, vara: np.ndarray) -> dict:
    """Lo que se dice de una predicción: mejora sobre lo habitual, anunciadas con tiempo por umbral y fiabilidad."""
    return {"habilidad": _filas(c, p, vara),
            "conTiempo": {g: [con_tiempo(c, p, GRUPOS[g][0], u) for u in UMBRALES] for g in ("peru", "costa")},
            "fiabilidad": {str(h): fiabilidad(c, p, (c.ventana == h) & c.cuenta & np.isfinite(p)) for h in VENTANAS}}


def ajustar(c: Casos, version: str, error_km: dict[str, list[float]]) -> modelo.Modelo:
    bosques = {}
    for juego in modelo.JUEGOS:
        bosques |= _bosques(c, juego)
    de_todo, vara, quieta = (dejar_fuera(c, rutas(c)[n]) for n in ("árboles", "lo habitual", "sigue donde está"))
    ficha = {"version": version, "dias": len(c.dias), "desde": str(c.dias[0]), "hasta": str(c.dias[-1]), "casos": int(c.y.size),
             "frecuenciaPct": round(100 * float(c.y.mean()), 2), "error_km": error_km, "diasDeAjuste": [str(d) for d in c.dias],
             "sobreQuieta": _filas(c, de_todo, quieta), **aciertos(c, de_todo, vara)}
    return modelo.Modelo(bosques, ficha)


# --- Examen ---------------------------------------------------------------------------------------------------------

def predice_modelo(c: Casos, m: modelo.Modelo, donde: np.ndarray) -> np.ndarray:
    """Lo que diría el modelo que se usa en esos casos; NaN en los demás."""
    p, columnas = np.full(c.y.size, np.nan), [c.nombres.index(n) for n in modelo.sentidos(modelo.COMPLETO)]
    for numero in VENTANAS:
        esta = np.flatnonzero(donde & (c.ventana == numero))
        p[esta] = m.de_matriz(c.x[np.ix_(esta, columnas)], modelo.COMPLETO, numero)
    return p


def examen(c: Casos, m: modelo.Modelo, nuevos: list[date], despues: Callable[[np.ndarray], np.ndarray] = lambda p: p) -> dict:
    """El modelo terminado, en días que no sirvieron ni para ajustarlo ni para elegirlo. Se corre una sola vez por versión.
    ``despues``: lo que se le hace a la probabilidad de los árboles antes de publicarla."""
    del_ajuste = [date.fromisoformat(x) for x in m.ficha["diasDeAjuste"]]  # lo que dice el modelo, no lo que hay en la carpeta
    cerca = [str(d) for d in nuevos if any(abs((d - x).days) < 3 for x in del_ajuste)]
    if cerca:
        raise ValueError(f"no son días nuevos, hay de ajuste a menos de 3 días: {cerca}")
    es, vara = np.isin(c.dia, [i for i, d in enumerate(c.dias) if d in nuevos]), np.full(c.y.size, np.nan)
    habitual = rutas(c)["lo habitual"]
    for numero in VENTANAS:
        prueba = np.flatnonzero(es & (c.ventana == numero))
        vara[prueba] = habitual(np.flatnonzero(~es & c.cuenta & (c.ventana == numero)), prueba)
    usados = sorted({c.dias[i] for i in np.unique(c.dia[es])})
    return {"dias": len(usados), "desde": str(usados[0]), "hasta": str(usados[-1]), **aciertos(c, despues(predice_modelo(c, m, es)), vara)}


DIAS = Path(__file__).with_name("tormentas_dias.json")


def _dias(cuales: str) -> list[date]:
    return [date.fromisoformat(x) for x in json.loads(DIAS.read_text(encoding="utf-8"))[cuales]]


def _orden_bajar(a: argparse.Namespace) -> int:
    a.cache.mkdir(parents=True, exist_ok=True)
    mal = 0
    with httpx.Client(timeout=60, headers={"User-Agent": UA}) as cliente:
        for dia in _dias(a.lista):
            try:
                print(f"{dia}: {bajar_dia(dia, a.cache, cliente)}", flush=True)
            except FuenteError as e:
                mal += 1
                print(f"{dia}: {e}", file=sys.stderr, flush=True)
    return int(mal > 0)


def _orden_tabla(a: argparse.Namespace) -> int:
    rutas_ = [r for r in sorted(a.cache.glob("20*.npz"))]
    with ProcessPoolExecutor(a.procesos) as grupo:
        for texto in grupo.map(_tabla_a_disco, rutas_):
            print(texto, flush=True)
    return 0


def _orden_comparar(a: argparse.Namespace) -> int:
    c = Casos(a.parte, a.cache)
    print(f"{len(c.dias)} días, {c.y.size} casos, {100 * c.y.mean():.2f} % con lluvia fuerte. Mejora en % sobre lo habitual [90 %], ventanas 1 a 4.")
    salen = comparar(c, hacia_adelante if a.adelante else dejar_fuera, a.solo)
    if a.anota:
        dias = [d for d in c.dias if d >= CORTE + RESPIRO]
        rutas_ = {n: _resumen(c, p, salen["lo habitual"]) for n, p in salen.items()}
        _anota("adelante", {"corte": str(CORTE), "dias": len(dias), "desde": str(dias[0]), "hasta": str(dias[-1]), "rutas": rutas_})
    return 0


def _resumen(c: Casos, p: np.ndarray, vara: np.ndarray) -> dict:
    """Una ruta en la ventana que avisa con tiempo: su mejora sobre lo habitual y lo que anuncia desde 20 %."""
    filas = _filas(c, p, vara)
    return {g: {**filas[g][CON_TIEMPO - 1], **con_tiempo(c, p, GRUPOS[g][0], 0.2)} for g in ("peru", "costa")}


def _anota(clave: str, valor: dict) -> None:
    """Agrega un resultado a la ficha del modelo, sin tocar el modelo."""
    modelo.guardar_ficha({**modelo.cargar().ficha, clave: valor}, rasgos.DATOS)


def _orden_examen(a: argparse.Namespace) -> int:
    nuevos, m = _dias("examen"), modelo.cargar()
    if "examen" in m.ficha:
        raise SystemExit("esta versión ya dio su examen: repetirlo hasta que salga bien lo volvería otro ajuste")
    _anota("examen", examen(Casos(a.parte, a.cache, a.nuevos), m, nuevos))
    return 0


def _orden_ajustar(a: argparse.Namespace) -> int:
    pistas = json.loads((a.cache / "pistas.json").read_text(encoding="utf-8"))["peru"]  # tools/tormentas_pistas.py
    c = Casos(a.parte, a.cache)
    if ajenos := sorted(set(c.dias) - set(_dias("ajuste"))):
        raise SystemExit(f"en {a.cache} hay días que no son de ajuste en {DIAS.name}: {', '.join(map(str, ajenos))}")
    m = ajustar(c, a.version, {m: pistas[m]["errorKm"] for m in ("30", "60")})
    m.ficha["pistas"] = pistas
    modelo.guardar(m, rasgos.DATOS)
    print({g: [x["mejoraPct"] for x in v] for g, v in m.ficha["habilidad"].items()})
    return 0


INFORME = Path(__file__).resolve().parents[2] / "docs" / "tormentas.md"
MARCAS = ("<!-- aciertos: lo escribe `python -m tools.tormentas_ajuste informe` -->\n", "<!-- /aciertos -->")


GRUPOS_EN_PALABRAS = {"peru": "Todo el Perú", "costa": "Costa", "sierra": "Sierra", "selva": "Selva",
                      "peruEmpieza": "Todo el Perú, solo donde no llovía", "costaEmpieza": "Costa, solo donde no llovía"}


def _pct(v: float | None) -> str:
    return "—" if v is None else f"{v:.0f} %"


def _con_rango(v: float, rango: list[float]) -> str:
    return f"{_pct(v)} [{rango[0]:.0f}, {rango[1]:.0f}]"


def _tabla(cabeza: list[str], filas: Iterable[list[str]]) -> list[str]:
    return ["| " + " | ".join(f) + " |" for f in (cabeza, ["---"] * len(cabeza), *filas)] + [""]


def _tabla_con_tiempo(x: dict) -> list[str]:
    def fila(costa: dict, peru: dict) -> list[str]:
        return [f"{costa['desdePct']} %", *(t for z in (costa, peru) for t in (_con_rango(z["vistasPct"], z["vistasRango"]), _pct(z["falsasPct"]))),
                _pct(peru["tiempoAvisadoPct"])]
    cabeza = ["Marcar desde", "Anunciadas, costa", "Marcas sin lluvia ahí, costa", "Anunciadas, todo el Perú", "Marcas sin lluvia ahí, todo el Perú",
              "Tiempo marcado, todo el Perú"]
    return _tabla(cabeza, map(fila, x["costa"], x["peru"]))


def _tabla_habilidad(x: dict) -> list[str]:
    return _tabla(["Zona", *(f"Ventana {n}" for n in VENTANAS)],
                  ([nombre, *(_con_rango(v["mejoraPct"], v["rango"]) for v in x[grupo])] for grupo, nombre in GRUPOS_EN_PALABRAS.items()))


#: La ruta que se publica, entre las de «Hacia adelante».
ELEGIDA = "árboles y red"


def _tabla_rutas(x: dict) -> list[str]:
    def fila(nombre: str, r: dict) -> list[str]:
        return [f"**{nombre} (la elegida)**" if nombre == ELEGIDA else nombre[0].upper() + nombre[1:],
                *(t for g in ("peru", "costa") for t in (_con_rango(r[g]["vistasPct"], r[g]["vistasRango"]), _pct(r[g]["falsasPct"]),
                                                          _con_rango(r[g]["mejoraPct"], r[g]["rango"])))]
    cabeza = ["Ruta", *(f"{que}, {donde}" for donde in ("todo el Perú", "costa") for que in ("Anunciadas", "Marcas sin lluvia ahí", "Mejora"))]
    return _tabla(cabeza, (fila(n, r) for n, r in x["rutas"].items()))


def _dias_de(x: dict) -> str:
    return f"{x['dias']} días entre el {x['desde']} y el {x['hasta']}"


def _lectura(ficha: dict) -> list[str]:
    """Lo que dicen las tablas, en palabras. Sale de los mismos números para que un ajuste nuevo no lo deje viejo."""
    def en(x: dict, zona: str, desde: int) -> dict:
        return next(f for f in x["conTiempo"][zona] if f["desdePct"] == desde)

    def las_tres(zona: str) -> str:
        return (f"{_pct(en(ficha, zona, 20)['vistasPct'])} por bloques, {_pct(todo[zona]['vistasPct'])} hacia adelante y "
                f"{_pct(en(ficha['examen'], zona, 20)['vistasPct'])} en el examen")
    todo, solo_modelos = (ficha["adelante"]["rutas"][n] for n in (ELEGIDA, "solo modelos del tiempo"))
    peor, diez, costa = en(ficha["examen"], "peru", 20), en(ficha["examen"], "peru", 10), en(ficha["examen"], "costa", 20)
    return [
        "### Cómo leerlo", "",
        f"- **En todo el Perú**, marcando desde 20 %, las lluvias fuertes anunciadas con 3 horas o más fueron {las_tres('peru')}. De las marcas del "
        f"examen, {_pct(peor['falsasPct'])} no vio lluvia fuerte en ese punto. Marcando desde 10 % se anuncian {_pct(diez['vistasPct'])}, con "
        f"{_pct(diez['falsasPct'])} de marcas sin lluvia.",
        f"- **En la costa no hay una cifra firme**: {las_tres('costa')}. El examen tuvo ahí {costa['empiezan']} lluvias que empezaron, en "
        f"{costa['diasConLluvia']} días: alcanza para desconfiar de la cifra alta y no para dar otra.",
        f"- **A 3 horas o más pesan sobre todo los modelos del tiempo.** Solos, hacia adelante, mejoran {_pct(solo_modelos['peru']['mejoraPct'])} sobre lo "
        f"habitual en todo el Perú y {_pct(solo_modelos['costa']['mejoraPct'])} en la costa; con el satélite, {_pct(todo['peru']['mejoraPct'])} y "
        f"{_pct(todo['costa']['mejoraPct'])}. En la primera hora manda el satélite.",
        "- **Lo que «ocurrió» también lo dijo el satélite.** Lo que miden los pluviómetros está en [Contra los rivales y contra pluviómetros](#contra-los-rivales-y-contra-pluviómetros-la-regla-antes-de-mirar).", ""]


def informe(ficha: dict) -> str:
    """Las tablas de acierto de ``docs/tormentas.md``, sacadas de la ficha del modelo que se usa."""
    adelante, examen_ = ficha["adelante"], ficha["examen"]
    return "\n".join([
        f"### Por bloques de días: {_dias_de(ficha)}, {ficha['casos']} casos", "",
        "De las lluvias fuertes que **empiezan**, las anunciadas con 3 horas o más. Entre corchetes, el intervalo del 90 % sorteando bloques de 5 días:", "",
        *_tabla_con_tiempo(ficha["conTiempo"]),
        "Cuánto mejora sobre decir «lo habitual a esa hora en esa región» (0 % es no saber más que eso; 100 %, no fallar nunca):", "",
        *_tabla_habilidad(ficha["habilidad"]),
        f"### Hacia adelante: ajuste con lo anterior al {adelante['corte']}, prueba en {_dias_de(adelante)}", "",
        "La ventana de 3 a 6 horas de cada ruta, marcando desde 20 %:", "",
        *_tabla_rutas(adelante),
        f"### El examen: {_dias_de(examen_)} que no sirvieron para ajustar", "",
        "Las anunciadas salen de toda la costa y, en todo el Perú, de una muestra de 12 de cada 100 lugares; la mejora, de 3 de cada 10 de esa muestra.", "",
        *_tabla_con_tiempo(examen_["conTiempo"]), *_tabla_habilidad(examen_["habilidad"]), *_lectura(ficha)])


def _orden_informe(_a: argparse.Namespace) -> int:
    falta = {"adelante": "comparar --adelante --anota", "examen": "examen"}
    ficha = modelo.cargar().ficha
    sin = [orden for clave, orden in falta.items() if clave not in ficha]
    if ELEGIDA not in ficha.get("adelante", {}).get("rutas", {}):
        sin.append("tormentas_red anotar, después de los otros dos")
    if sin:
        raise SystemExit(f"a la ficha del modelo le falta correr: {', '.join(sin)}")
    texto = INFORME.read_text(encoding="utf-8")
    antes, resto = texto.split(MARCAS[0])
    _, despues = resto.split(MARCAS[1])
    INFORME.write_text(antes + MARCAS[0] + informe(modelo.cargar().ficha) + MARCAS[1] + despues, encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("orden", choices=("bajar", "tabla", "comparar", "ajustar", "examen", "informe"))
    ap.add_argument("--cache", type=Path, default=Path("cache"))
    ap.add_argument("--lista", choices=("ajuste", "examen"), default="ajuste", help=f"qué días de {DIAS.name} se bajan")
    ap.add_argument("--nuevos", type=Path, help="la carpeta con los días de examen")
    ap.add_argument("--procesos", type=int, default=2)
    ap.add_argument("--parte", type=float, default=0.5, help="parte de los casos que se usa")
    ap.add_argument("--solo", nargs="*", default=[], help="nombres de rutas por comparar")
    ap.add_argument("--adelante", action="store_true", help=f"ajusta antes del {CORTE} y prueba después")
    ap.add_argument("--anota", action="store_true", help="guarda la comparación en la ficha del modelo")
    ap.add_argument("--version", default=f"{datetime.now(UTC):%Y-%m-%d}")
    a = ap.parse_args(argv)
    return {"bajar": _orden_bajar, "tabla": _orden_tabla, "comparar": _orden_comparar, "ajustar": _orden_ajustar,
            "examen": _orden_examen, "informe": _orden_informe}[a.orden](a)


if __name__ == "__main__":
    sys.exit(main())
