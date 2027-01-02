"""Compara el modelo de tormentas con lo mejor publicado que se puede correr aquí, y con pluviómetros.

    pip install -r requirements-tormentas-rivales.txt
    python -m tools.tormentas_ajuste  bajar   --cache C/ajuste ; … --cache C/examen --lista examen   # y ``tabla`` en las dos
    python -m tools.tormentas_rivales nuevos  --cache C      # los días posteriores a todo ajuste, en C/nuevo
    python -m tools.tormentas_rivales pluvios --cache C      # pluviómetros del IDEAM en el sur de Colombia, cada 10 minutos
    python -m tools.tormentas_rivales pysteps --cache C      # el conjunto STEPS, 4 emisiones por día
    python -m tools.tormentas_rivales campos  --cache C      # lo que ve la red, y los rasgos en cada pluviómetro
    python -m tools.tormentas_rivales red     --cache C      # ajusta la U-Net y predice
    python -m tools.tormentas_rivales senamhi --cache C --estaciones E  # rasgos en los pluviómetros del Perú; E: copia de la rama data-estaciones
    python -m tools.tormentas_rivales informe --cache C --estaciones E  # docs/tablero/prueba-tormentas.json

La regla con que se decide está en ``docs/tormentas.md`` y se escribió antes de correr nada. Tres cuidados:

* Todos se califican en las mismas celdas, horas y ventanas, contra la misma vara.
* Nada que se califica se vio al ajustar: los árboles y la red usan solo días anteriores a ``ajuste.CORTE``.
* El azar se mide por grupos de días (``recalibra.sorteo``), y la diferencia entre dos rutas, con el mismo sorteo para las dos.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterator, Optional
from urllib.parse import urlencode

import httpx
import numpy as np

from enso.nombre import UA
from enso.tablero.pro_red import pide
from enso.tormentas import malla, modelo, movimiento, rasgos, recalibra
from enso.tormentas.rasgos import CON_TIEMPO, FUERTE, VENTANAS
from tools import tormentas_ajuste as ajuste

SALIDA = Path(__file__).resolve().parents[2] / "docs" / "tablero" / "prueba-tormentas.json"
CARPETAS = ("ajuste", "examen", "nuevo")
#: Posteriores a todo ajuste. Los dos primeros son vecinos del último día que vio el modelo publicado: con él no se califican.
NUEVOS = tuple(date(2026, 12, d) for d in (24, 25, 26, 27))
#: La red mira una emisión de cada dos horas; STEPS, que tarda un minuto en cada una, de cada seis.
CADA_RED, CADA_STEPS = 2, 6
MIEMBROS, DE_A = 12, 3  # de a tres: los doce juntos piden 4 GB de memoria
SORTEOS = 4000
IDEAM = "https://www.datos.gov.co/resource/s54a-sgyg.json"
#: El IDEAM cambió de reloj sin decirlo. Hasta el 23 de julio de 2026 la hora de cada lectura es UTC; desde el 12 de agosto, la de Colombia. Entre
#: las dos fechas, lo de 19 días lleva la fecha del 24 de julio y no se puede usar (docs/tormentas.md, «Contra los rivales y contra pluviómetros»).
ULTIMO_UTC, PRIMERO_LOCAL = date(2026, 7, 23), date(2026, 8, 12)
#: Una estación que en total mide más de cinco veces lo de sus vecinas, o menos de la quinta parte, no se usa.
VECINAS, DISTINTA = 5, 5.0
TOPE = 50000
#: Fuerte en un pluviómetro: 5 mm o más en 60 minutos seguidos.
FUERTE_MM = 5.0
FALTAN_LECTURAS = 0.2


# --- pySTEPS --------------------------------------------------------------------------------------------------------

def probabilidad_de(miembros: np.ndarray) -> np.ndarray:
    """De ``[miembro, paso, fila, columna]`` en mm/h (un paso cada 10 minutos, el primero a los 10) a la probabilidad de cada
    ventana: en qué parte de los miembros llueve fuerte a menos de 10 km en algún momento de ella."""
    sale = []
    for desde, hasta in VENTANAS.values():
        maxima = miembros[:, desde // movimiento.PASO_MIN:hasta // movimiento.PASO_MIN].max(1)
        sale.append(np.mean([rasgos.maximo_cerca(m >= FUERTE) for m in maxima], 0))
    return np.stack(sale).astype(np.float32)


def steps(lluvia: np.ndarray, miembros: int = MIEMBROS, semilla: int = 0) -> np.ndarray:
    """El conjunto STEPS de pySTEPS con sus valores de fábrica, sobre las cuatro últimas imágenes."""
    from pysteps import motion, nowcasts
    from pysteps.utils import transformation

    minimo = 0.1  # mm/h; -10 dB
    if (lluvia[-1] >= minimo).mean() < 1e-3:
        return np.zeros((len(VENTANAS), malla.FILAS, malla.COLUMNAS), np.float32)
    db, _ = transformation.dB_transform(lluvia, threshold=minimo, zerovalue=-15.0)
    pasos, v = max(h for _, h in VENTANAS.values()) // movimiento.PASO_MIN, motion.get_method("LK")(db)

    def algunos(k: int) -> np.ndarray:
        salen = nowcasts.get_method("steps")(db[-3:], v, pasos, n_ens_members=DE_A, n_cascade_levels=6, precip_thr=-10.0,
                                             kmperpixel=malla.KM, timestep=movimiento.PASO_MIN, seed=1000 * semilla + k)
        return probabilidad_de(np.nan_to_num(transformation.dB_transform(salen, threshold=-10.0, inverse=True)[0]))
    return np.mean([algunos(k) for k in range(miembros // DE_A)], 0)


def _emisiones(cada: int) -> range:
    return range(0, ajuste.EMISIONES, cada)


def _steps_del_dia(ruta: Path) -> str:
    destino = ruta.parent / "steps" / f"{ruta.stem}.npy"
    if destino.exists():
        return f"{ruta.stem}: ya estaba"
    lluvia, _ = ajuste.abrir_dia(ruta)
    p = np.full((ajuste.EMISIONES, len(VENTANAS), malla.FILAS // 2, malla.COLUMNAS // 2), np.nan, np.float16)
    for e in _emisiones(CADA_STEPS):
        k = ajuste.PRIMERA + 6 * e
        if np.isfinite(lluvia[k - 3:k + 1]).any((1, 2)).all():
            p[e] = steps(np.stack([rasgos.rellena(x) for x in lluvia[k - 3:k + 1]]), semilla=e)[:, ::2, ::2]
    _guarda(destino, p)
    return f"{ruta.stem}: {int(np.isfinite(p[:, 0, 0, 0]).sum())} emisiones"


def _guarda(destino: Path, a: np.ndarray) -> None:
    destino.parent.mkdir(exist_ok=True)
    aparte = destino.with_name("_" + destino.name)
    np.save(aparte, a)
    aparte.replace(destino)


# --- Lo que ve la red, y los rasgos en cada pluviómetro -------------------------------------------------------------

#: Los rasgos que cambian con la ventana y los que no. La región y la hora van aparte, como máscaras y ondas.
CAMBIAN = [*modelo.LLUVIA, *modelo.AMBIENTE["gfs"], *modelo.AMBIENTE["ec"]]
QUIETOS = [f"aqui_{k}" for k in modelo.LLUVIA]
CANALES = len(CAMBIAN) * len(VENTANAS) + len(QUIETOS)


def comprime(nombre: str, x: np.ndarray) -> np.ndarray:
    """Cada campo a una escala parecida, sin mirar ningún dato: logaritmo con signo, y las distancias entre 0 y 1."""
    if nombre.removeprefix("aqui_").startswith("a_"):
        return x / rasgos.LEJOS
    escala = 0.01 if "fuerte_" in nombre or "lluvia_50" in nombre or "lluvia_100" in nombre else 1.0
    return np.sign(x) * np.log1p(np.abs(x) / escala) / 5


def _campos_del_dia(orden: tuple[Path, list[tuple[int, int]]]) -> str:
    ruta, sitios = orden
    destino = ruta.parent / "campos" / f"{ruta.stem}.npy"
    if destino.exists():
        return f"{ruta.stem}: ya estaba"
    lluvia, ambientes = ajuste.abrir_dia(ruta)
    horas = ajuste.horas_del_dia(date.fromisoformat(ruta.stem))
    lado = (malla.FILAS // 2, malla.COLUMNAS // 2)
    x = np.full((ajuste.EMISIONES // CADA_RED, CANALES, *lado), np.nan, np.float16)
    y = np.full((ajuste.EMISIONES // CADA_RED, len(VENTANAS), *lado), -1, np.int8)
    f, c = np.array(sitios, int).reshape(-1, 2).T
    puntos = np.full((ajuste.EMISIONES, len(VENTANAS), len(sitios), len(modelo.sentidos(modelo.COMPLETO))), np.nan, np.float32)
    for e in _emisiones(1):
        ws = list(ajuste._ventanas_de(ajuste.PRIMERA + 6 * e, horas, lluvia, ambientes))
        for w, _, _ in ws:
            puntos[e, w.numero - 1] = modelo.matriz({n: a[f, c] for n, a in w.campos.items()}, modelo.COMPLETO)
        if e % CADA_RED == 0 and len(ws) == len(VENTANAS):
            x[e // CADA_RED], y[e // CADA_RED] = _para_la_red(ws)
    _guarda(ruta.parent / "campos" / f"{ruta.stem}.puntos.npy", puntos)
    _guarda(ruta.parent / "campos" / f"{ruta.stem}.y.npy", y)
    _guarda(destino, x)
    return f"{ruta.stem}: {int((y[:, 0].max((1, 2)) >= 0).sum())} emisiones"


def _para_la_red(ws: list) -> tuple[np.ndarray, np.ndarray]:
    """Los canales de una emisión y lo que ocurrió; -1 fuera del Perú o donde no se sabe. Una celda de cada dos, las de ``ajuste.tabla``."""
    canales = [comprime(n, w.campos[n]) for w, _, _ in ws for n in CAMBIAN] + [comprime(n, ws[0][0].campos[n]) for n in QUIETOS]
    y = [np.where(malla.peru() & sabe, rasgos.maximo_cerca(maxima >= FUERTE), -1) for _, maxima, sabe in ws]
    return np.stack(canales)[:, ::2, ::2].astype(np.float16), np.stack(y)[:, ::2, ::2].astype(np.int8)


# --- La red ---------------------------------------------------------------------------------------------------------

def fijos(emision: int, dia: date) -> np.ndarray:
    """Los canales que no dependen del tiempo que hace: región, altura, latitud, hora y época del año."""
    forma = (malla.FILAS // 2, malla.COLUMNAS // 2)
    r, alto = rasgos.region()[::2, ::2], rasgos.altura()[::2, ::2] / 4000
    lat = np.repeat(malla.latitudes()[::2, None] / 18, forma[1], 1)
    hora, epoca = 2 * np.pi * emision / 24, 2 * np.pi * dia.timetuple().tm_yday / 365
    return np.stack([r == 0, r == 1, r == 2, r == 3, alto, lat,
                     *(np.full(forma, g(v)) for v in (hora, epoca) for g in (np.sin, np.cos))]).astype(np.float32)


FIJOS = 10


def u_net(entran: int, base: int = 32):
    """Una U-Net de tres pisos. El último paso da un logito por ventana."""
    import torch
    from torch import nn

    def bloque(a: int, b: int) -> nn.Sequential:
        return nn.Sequential(nn.Conv2d(a, b, 3, padding=1), nn.GroupNorm(8, b), nn.SiLU(), nn.Conv2d(b, b, 3, padding=1), nn.GroupNorm(8, b), nn.SiLU())

    class Red(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.entra, self.calla = nn.Conv2d(entran, base, 1), nn.Dropout2d(0.1)
            self.bajan = nn.ModuleList([bloque(base, base), bloque(base, 2 * base), bloque(2 * base, 4 * base)])
            self.suben = nn.ModuleList([bloque(6 * base, 2 * base), bloque(3 * base, base)])
            self.sale = nn.Conv2d(base, len(VENTANAS), 1)

        def forward(self, x):
            guardados, x = [], self.calla(self.entra(x))
            for i, b in enumerate(self.bajan):
                x = b(x if i == 0 else nn.functional.avg_pool2d(x, 2))
                guardados.append(x)
            for b, g in zip(self.suben, guardados[-2::-1]):
                arriba = nn.functional.interpolate(x, scale_factor=2, mode="bilinear", align_corners=False)
                x = b(torch.cat([arriba, g], 1))
            return self.sale(x)
    return Red()


#: Filas y columnas que ve la red: lo de la malla que se divide por cuatro. Lo que sobra al borde queda fuera del Perú.
ALTO, ANCHO, CORTE_RED = 272, 224, 128


def _lotes(dias: list[Path], azar: np.random.Generator, pasos: int, lote: int) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Recortes al azar de emisiones al azar de los días de ajuste."""
    xs, ys = [np.load(r, mmap_mode="r") for r in dias], [np.load(r.with_suffix(".y.npy")) for r in dias]
    hay = [(i, e) for i, y in enumerate(ys) for e in range(len(y)) if y[e].max() >= 0]
    for _ in range(pasos):
        x, y = [], []
        for i, e in (hay[j] for j in azar.integers(len(hay), size=lote)):
            f, c = azar.integers(ALTO - CORTE_RED + 1), azar.integers(ANCHO - CORTE_RED + 1)
            corte = np.s_[:, f:f + CORTE_RED, c:c + CORTE_RED]
            x.append(np.concatenate([xs[i][e][corte].astype(np.float32), fijos(e * CADA_RED, date.fromisoformat(dias[i].stem))[corte]]))
            y.append(ys[i][e][corte])
        yield np.stack(x), np.stack(y)


def _perdida(logitos, y):
    import torch

    sirve = y >= 0
    return torch.nn.functional.binary_cross_entropy_with_logits(logitos[sirve], y[sirve].float())


def _predice_red(red, ruta: Path) -> np.ndarray:
    """``[emisión, ventana, fila, columna]`` de un día; NaN en las emisiones sin dato."""
    import torch

    x, p = np.load(ruta, mmap_mode="r"), np.full((ajuste.EMISIONES, len(VENTANAS), malla.FILAS // 2, malla.COLUMNAS // 2), np.nan, np.float16)
    red.eval()
    with torch.no_grad():
        for e in range(len(x)):
            if np.isfinite(x[e, 0, 0, 0]):
                entra = np.concatenate([x[e].astype(np.float32), fijos(e * CADA_RED, date.fromisoformat(ruta.stem))])[None, :, :ALTO, :ANCHO]
                p[e * CADA_RED, :, :ALTO, :ANCHO] = torch.sigmoid(red(torch.from_numpy(entra)))[0].numpy()
    return p


def _brier_red(red, dias: list[Path]) -> float:
    """El puntaje de Brier medio de las cuatro ventanas en días apartados del ajuste."""
    suma = n = 0.0
    for r in dias:
        p, y = _predice_red(red, r)[::CADA_RED], np.load(r.with_suffix(".y.npy"))
        sirve = (y >= 0) & np.isfinite(p)
        suma, n = suma + float(((p[sirve].astype(np.float64) - y[sirve]) ** 2).sum()), n + int(sirve.sum())
    return suma / max(n, 1)


def entrena(dias: list[Path], vigila: list[Path], pasos: int, semilla: int, cada: int = 250):
    """La red que mejor puntaje dio en ``vigila``, que son días de antes del corte apartados del ajuste."""
    import copy

    import torch

    torch.manual_seed(semilla)
    red = u_net(CANALES + FIJOS)
    paso = torch.optim.AdamW(red.parameters(), lr=1e-3, weight_decay=1e-2)
    ritmo = torch.optim.lr_scheduler.OneCycleLR(paso, 2e-3, total_steps=pasos)
    mejor, guardada = np.inf, None
    for i, (x, y) in enumerate(_lotes(dias, np.random.default_rng(semilla), pasos, 8), 1):
        red.train()
        paso.zero_grad()
        _perdida(red(torch.from_numpy(x)), torch.from_numpy(y)).backward()
        torch.nn.utils.clip_grad_norm_(red.parameters(), 1.0)
        paso.step()
        ritmo.step()
        if i % cada == 0:
            nota = _brier_red(red, vigila)
            print(f"  semilla {semilla}, paso {i}: Brier {nota:.5f} en los días apartados", flush=True)
            if nota < mejor:
                mejor, guardada = nota, copy.deepcopy(red.state_dict())
    red.load_state_dict(guardada)
    return red


def aparta(dias: list[date], cada: int = 5) -> tuple[list[date], list[date]]:
    """Uno de cada ``cada`` bloques de días seguidos, para saber cuándo parar. Días a dos o menos de distancia van juntos."""
    salto = [0] + [int((b - a).days > 2) for a, b in zip(dias, dias[1:])]
    bloque = np.cumsum(salto) % cada
    return [d for d, b in zip(dias, bloque) if b], [d for d, b in zip(dias, bloque) if not b]


# --- Puntajes -------------------------------------------------------------------------------------------------------

def partes_del_brier(p: np.ndarray, y: np.ndarray) -> dict[str, float]:
    """La descomposición CORP: cuánto se equivoca al poner el número, cuánto distingue y cuánto había por saber. La curva
    isotónica conoce el resultado: ``incertidumbre - distingue`` es el mejor puntaje posible con esos números en ese orden."""
    from sklearn.isotonic import IsotonicRegression

    curva = IsotonicRegression(y_min=0, y_max=1).fit_transform(p, y)
    puntaje, corregido, sin_saber = ((q - y) @ (q - y) / len(y) for q in (p, curva, np.full(len(y), y.mean())))
    return {"brier": puntaje, "descalibra": puntaje - corregido, "distingue": sin_saber - corregido, "incertidumbre": sin_saber}


def _suma_por_dia(c: ajuste.Casos, p: np.ndarray, donde: np.ndarray) -> np.ndarray:
    return np.bincount(c.dia[donde], weights=(p[donde] - c.y[donde]) ** 2, minlength=len(c.dias))


def compara(c: ajuste.Casos, rival: np.ndarray, nuestro: np.ndarray, vara: np.ndarray, donde: np.ndarray) -> dict:
    """Mejora de cada uno sobre la vara y diferencia entre los dos, en puntos, con el mismo sorteo de grupos de días."""
    r, n, v = (_suma_por_dia(c, x, donde) for x in (rival, nuestro, vara))
    hay = np.flatnonzero(v)
    sorteo = recalibra.sorteo([c.dias[i] for i in hay], SORTEOS)
    r, n, v = r[hay], n[hay], v[hay]
    base, mejor_r, mejor_n = sorteo @ v, 1 - (sorteo @ r) / (sorteo @ v), 1 - (sorteo @ n) / (sorteo @ v)
    assert (base > 0).all()

    def con_rango(valor: float, sorteados: np.ndarray) -> list[float]:
        return [round(100 * float(x), 1) for x in (valor, *np.quantile(sorteados, (0.05, 0.95)))]
    a, b = 1 - r.sum() / v.sum(), 1 - n.sum() / v.sum()
    return {"casos": int(donde.sum()), "dias": int(hay.size), "rival": con_rango(a, mejor_r), "arboles": con_rango(b, mejor_n), "gana": con_rango(a - b, mejor_r - mejor_n)}


def se_adopta(peru: dict, costa: dict) -> bool:
    """La vara escrita en ``docs/tormentas.md`` antes de mirar: ``gana`` es [valor, desde, hasta] en puntos."""
    return peru["gana"][0] >= 2 and peru["gana"][1] > 0 and costa["gana"][0] >= -0.5


def en_los_casos(c: ajuste.Casos, trae: Callable[[date], Optional[np.ndarray]]) -> np.ndarray:
    """La probabilidad de un rival, guardada por día en una celda de cada dos, en cada caso; NaN donde no la dio."""
    p, f, k = np.full(c.y.size, np.nan), c.celda // malla.COLUMNAS // 2, c.celda % malla.COLUMNAS // 2
    for i, dia in enumerate(c.dias):
        campo, estos = trae(dia), np.flatnonzero((c.dia == i) & c.cuenta)
        if campo is not None:
            p[estos] = campo[c.emision[estos], c.ventana[estos] - 1, f[estos], k[estos]]
    return p


def del_disco(cache: Path, nombre: str) -> Callable[[date], Optional[np.ndarray]]:
    def trae(dia: date) -> Optional[np.ndarray]:
        for carpeta in CARPETAS:
            if (r := cache / carpeta / nombre / f"{dia}.npy").exists():
                return np.load(r).astype(np.float32)
        return None
    return trae


def ajusta_antes(c: ajuste.Casos, predice: ajuste.Predice, antes: np.ndarray) -> np.ndarray:
    """Ajusta con los días de ``antes`` y predice todos los demás."""
    p = np.full(c.y.size, np.nan)
    for numero in VENTANAS:
        prueba = np.flatnonzero((c.ventana == numero) & ~antes & c.cuenta)
        p[prueba] = predice(np.flatnonzero((c.ventana == numero) & c.cuenta & antes), prueba)
    return p


def periodos(c: ajuste.Casos) -> dict[str, np.ndarray]:
    examen = set(ajuste._dias("examen"))
    adelante = np.array([d >= ajuste.CORTE + ajuste.RESPIRO for d in c.dias])
    return {"adelante": adelante[c.dia], "examen": np.array([d in examen for d in c.dias])[c.dia]}


def antes_del_corte(c: ajuste.Casos) -> np.ndarray:
    """Los casos con que se ajusta en esta comparación. Los del examen son de antes del corte y no entran."""
    de_ajuste = set(ajuste._dias("ajuste"))
    return np.array([d in de_ajuste and d < ajuste.CORTE for d in c.dias])[c.dia]


def rivales(c: ajuste.Casos, cache: Path) -> dict:
    """Cada rival contra los árboles en los mismos casos, por periodo, zona y ventana."""
    antes, todas = antes_del_corte(c), ajuste.rutas(c)
    vara, arboles = (ajusta_antes(c, todas[n], antes) for n in ("lo habitual", "árboles"))
    red = en_los_casos(c, del_disco(cache, "red"))
    van = {"pySTEPS": en_los_casos(c, del_disco(cache, "steps")), "U-Net": red, "U-Net y árboles": _mezcla(red, arboles)}
    salen = {n: {q: _por_zona(c, p, arboles, vara, cuando) for q, cuando in periodos(c).items()} for n, p in van.items()}
    for x in salen.values():
        x["seAdopta"] = se_adopta(*(x["adelante"][z][str(CON_TIEMPO)] for z in ("peru", "costa")))
    return salen


def _mezcla(*ps: np.ndarray) -> np.ndarray:
    logitos = [np.log(q / (1 - q)) for q in (np.clip(p, 1e-4, 1 - 1e-4) for p in ps)]
    return 1 / (1 + np.exp(-np.mean(logitos, 0)))


def _por_zona(c: ajuste.Casos, p: np.ndarray, arboles: np.ndarray, vara: np.ndarray, cuando: np.ndarray) -> dict:
    sirve, salen = cuando & np.isfinite(p) & np.isfinite(arboles), {}
    for zona in ("peru", "costa"):
        salen[zona] = {}
        for numero in VENTANAS:
            donde = sirve & ajuste.del_grupo(c, zona, numero)
            fila = compara(c, p, arboles, vara, donde)
            partes, base = partes_del_brier(p[donde], c.y[donde]), ((vara[donde] - c.y[donde]) ** 2).mean()
            fila["rivalSiSeCorrigiera"] = round(100 * float(1 - (partes["incertidumbre"] - partes["distingue"]) / base), 1)
            salen[zona][str(numero)] = fila
    return salen


# --- Pluviómetros ---------------------------------------------------------------------------------------------------

def a_utc(sello: datetime) -> Optional[datetime]:
    """La hora UTC de una lectura del IDEAM, o ``None`` si no se puede saber."""
    if sello.date() <= ULTIMO_UTC:
        return sello
    return sello + timedelta(hours=5) if sello.date() >= PRIMERO_LOCAL else None


def bajar_pluvios(dia: date, cache: Path) -> str:
    """Las lecturas de un día UTC y las 8 horas que siguen: ``{estación: [lat, lon, {minuto: mm}]}``."""
    destino = cache / "pluvios" / f"{dia}.json"
    if destino.exists():
        return f"{dia}: ya estaba"
    desde = datetime(dia.year, dia.month, dia.day)
    donde = (f"fechaobservacion >= '{desde - timedelta(hours=5):%Y-%m-%dT%H:%M:%S}' and fechaobservacion <= '{desde + timedelta(hours=32):%Y-%m-%dT%H:%M:%S}' "
             f"and (fechaobservacion < '{ULTIMO_UTC + timedelta(days=1)}T00:00:00' or fechaobservacion >= '{PRIMERO_LOCAL}T00:00:00') and latitud < {malla.NORTE}")
    campos = "codigoestacion,latitud,longitud,fechaobservacion,valorobservado"
    with httpx.Client(timeout=90, headers={"User-Agent": UA}) as cliente:
        filas = json.loads(pide(cliente, IDEAM + "?" + urlencode({"$select": campos, "$where": donde, "$limit": TOPE})))
    if len(filas) == TOPE:
        raise ValueError(f"IDEAM, {dia}: llegaron {TOPE} lecturas, que es el tope: puede faltar algo")
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps(lee_pluvios(filas, desde)), encoding="utf-8")
    return f"{dia}: {len(filas)} lecturas"


def lee_pluvios(filas: list[dict], desde: datetime) -> dict:
    """Lo que midió cada estación en cada tramo de 10 minutos, con el minuto UTC en que termina. Hay estaciones que leen cada 2 minutos: se
    suma. Una lectura repetida cuenta una vez, y una negativa o de más de 60 mm no es lluvia."""
    unicas = {(f["codigoestacion"], f["fechaobservacion"]): f for f in filas}
    salen: dict = {}
    for (estacion, sello), f in sorted(unicas.items()):
        hora, mm, lat, lon = a_utc(datetime.fromisoformat(sello)), float(f["valorobservado"]), float(f["latitud"]), float(f["longitud"])
        if hora and 0 <= mm <= 60 and malla.celda(lat, lon):
            tramo = str(10 * int(np.ceil((hora - desde).total_seconds() / 600)))
            lecturas = salen.setdefault(estacion, [lat, lon, {}])[2]
            lecturas[tramo] = round(lecturas.get(tramo, 0) + mm, 3)
    return salen


def maxima_en_una_hora(lecturas: dict[str, float], desde: int, hasta: int) -> Optional[float]:
    """Lo más que cayó en 60 minutos seguidos dentro de ``(desde, hasta]`` (minutos); ``None`` si faltan más de 2 de cada 10 lecturas.
    Cada lectura es lo caído en los 10 minutos que terminan a esa hora."""
    serie = np.array([lecturas.get(str(m), np.nan) for m in range(desde + 10, hasta + 1, 10)])
    if np.isnan(serie).mean() > FALTAN_LECTURAS:
        return None
    return float(np.convolve(np.nan_to_num(serie), np.ones(6), "valid").max().round(6))


def _de_todos_los_dias(cache: Path) -> dict[str, tuple[float, float, float]]:
    """De cada estación, latitud, longitud y mm por tramo medido."""
    suma: dict = {}
    for r in sorted((cache / "pluvios").glob("*.json")):
        for k, (lat, lon, lecturas) in json.loads(r.read_text(encoding="utf-8")).items():
            _, _, mm, n = suma.get(k, (0, 0, 0.0, 0))
            suma[k] = (lat, lon, mm + sum(lecturas.values()), n + len(lecturas))
    return {k: (lat, lon, mm / max(n, 1)) for k, (lat, lon, mm, n) in sorted(suma.items())}


def fiables(estaciones: dict[str, tuple[float, float, float]]) -> list[str]:
    """Las que miden parecido a sus vecinas. Un pluviómetro tapado marca siempre cero, y uno descompuesto, veinte veces lo del de al lado. No
    se mira ni el satélite ni el pronóstico: con ellos se escogerían las estaciones que nos dan la razón."""
    nombres, x = list(estaciones), np.array(list(estaciones.values()))
    lejos = np.hypot(x[:, None, 0] - x[None, :, 0], x[:, None, 1] - x[None, :, 1])
    vecinas = np.median(x[np.argsort(lejos, 1)[:, 1:VECINAS + 1], 2], 1)
    sirve = (x[:, 2] > 0) & (x[:, 2] <= DISTINTA * vecinas) & (x[:, 2] >= vecinas / DISTINTA)
    return [n for n, si in zip(nombres, sirve) if si]


def sitios_de(cache: Path) -> list[tuple[str, float, float]]:
    """Las estaciones que sirven, siempre en el mismo orden."""
    todas = _de_todos_los_dias(cache)
    return [(k, *todas[k][:2]) for k in fiables(todas)]


def vio_el_satelite(lluvia: np.ndarray, celdas: list[tuple[int, int]]) -> np.ndarray:
    """``[emisión, ventana, sitio]``: si el satélite vio lluvia fuerte a menos de 10 km en la ventana. Es lo que diría un pronóstico perfecto."""
    f, c = np.array(celdas).T
    cerca = np.stack([rasgos.maximo_cerca(np.nan_to_num(x) >= FUERTE)[f, c] > 0 for x in lluvia])
    k = [ajuste.PRIMERA + 6 * e for e in range(ajuste.EMISIONES)]
    return np.stack([[cerca[i + desde // 10 + 1:i + hasta // 10 + 1].any(0) for desde, hasta in VENTANAS.values()] for i in k])


def casos_de_pluvio(cache: Path, dias: list[date]) -> np.ndarray:
    """Una fila por día, estación, emisión y ventana en que se sabe: día, estación, emisión, ventana, probabilidad publicada, mm y si
    el satélite vio lluvia fuerte."""
    sitios, m, filas = sitios_de(cache), modelo.cargar(), []
    for i, dia in enumerate(dias):
        puntos = next(r for c in CARPETAS if (r := cache / c / "campos" / f"{dia}.puntos.npy").exists())
        vio = vio_el_satelite(ajuste.abrir_dia(puntos.parents[1] / f"{dia}.npz")[0], [malla.celda(lat, lon) for _, lat, lon in sitios])
        x, lecturas = np.load(puntos), json.loads((cache / "pluvios" / f"{dia}.json").read_text(encoding="utf-8"))
        for v, (desde, hasta) in VENTANAS.items():
            p = m.de_matriz(x[:, v - 1].reshape(-1, x.shape[-1]), modelo.COMPLETO, v).reshape(x.shape[0], -1)
            for e, s in np.argwhere(np.isfinite(x[:, v - 1, :, 0])):
                mm = maxima_en_una_hora(lecturas.get(sitios[s][0], [0, 0, {}])[2], 60 * e + desde, 60 * e + hasta)
                if mm is not None:
                    filas.append((i, s, e, v, p[e, s], mm, vio[e, v - 1, s]))
    return np.array(filas)


TRAMOS = ((0, 0.05), (0.05, 0.1), (0.1, 0.2), (0.2, 0.3), (0.3, 1.01))


def _marcando(i: np.ndarray, marca: np.ndarray, si: np.ndarray, dias: list[date]) -> dict:
    """De lo fuerte en el pluviómetro, cuánto se marcó; de las marcas, en cuántas midió fuerte; y qué parte del tiempo se marca."""
    fuertes, vistas = (np.bincount(i[q], minlength=len(dias)).astype(float) for q in (si, si & marca))
    return {"vistasPct": round(100 * vistas.sum() / fuertes.sum()), "rango": ajuste._por_dias(vistas, fuertes, dias),
            "cumplePct": round(100 * float(si[marca].mean()), 1) if marca.any() else None, "tiempoPct": round(100 * float(marca.mean()), 1)}


def contra_pluvios(t: np.ndarray, dias: list[date]) -> dict:
    """Qué se dijo y qué midió el pluviómetro, por ventana: por tramo, de lo fuerte cuánto se marcó, y si ordena bien. ``satelite`` es
    lo mismo con lo que el satélite vio después: ningún pronóstico que se juzgue con él puede pasar de ahí."""
    from sklearn.metrics import roc_auc_score

    salen = {}
    for v in VENTANAS:
        de = t[t[:, 3] == v]
        i, p, si = de[:, 0].astype(int), de[:, 4], de[:, 5] >= FUERTE_MM
        tramos = [(p >= a) & (p < b) for a, b in TRAMOS]
        salen[str(v)] = {"casos": len(p), "fuertes": int(si.sum()), "diasConFuerte": int(np.unique(i[si]).size), "frecuenciaPct": round(100 * float(si.mean()), 2),
                         "ordena": round(float(roc_auc_score(si, p)), 3),
                         "tramos": [[round(100 * float(p[es].mean()), 1), round(100 * float(si[es].mean()), 1), int(es.sum())] for es in tramos if es.any()],
                         "marcando": {str(round(100 * u)): _marcando(i, p >= u, si, dias) for u in (0.1, 0.2, 0.3)}, "satelite": _marcando(i, de[:, 6] > 0, si, dias)}
    return salen


# --- Pluviómetros del Perú: un número por día -----------------------------------------------------------------------

FUERTE_DIA, SECO_DIA = 20.0, 1.0  # mm


def maxima_del_dia(cache: Path, dia: date) -> Optional[np.ndarray]:
    """Si el satélite vio lluvia fuerte a menos de 10 km en algún momento del día pluviométrico, de 07:00 a 07:00 de Lima (12 UTC)."""
    rutas = {r.stem: r for r in _rutas_de(cache)}
    hoy, manana = (rutas.get(str(d)) for d in (dia, dia + timedelta(days=1)))
    if not (hoy and manana):
        return None
    lluvia = np.concatenate([ajuste.abrir_dia(hoy)[0][ajuste.PRIMERA + 73:ajuste.PRIMERA + 145], ajuste.abrir_dia(manana)[0][ajuste.PRIMERA + 1:ajuste.PRIMERA + 73]])
    return rasgos.maximo_cerca(np.nan_to_num(lluvia).max(0) >= FUERTE) > 0


def contra_senamhi(mm: np.ndarray, vio: np.ndarray, region: np.ndarray, dias: list[date]) -> dict:
    """``[aparato, día]``. De los días con 20 mm o más, en cuántos se vio (o se anunció) lluvia fuerte cerca; en cuántos de los de menos de 1 mm;
    y de todo lo visto o anunciado, qué parte midió 20 mm o más."""
    j = np.broadcast_to(np.arange(len(dias)), mm.shape)
    salen = {}
    for nombre, cuales in (("peru", (0, 1, 2, 3)), ("costa", (0, 1)), ("sierra", (2,)), ("selva", (3,))):
        suyos = np.isfinite(mm) & np.isin(region, cuales)[:, None]
        fuerte, seco = suyos & (mm >= FUERTE_DIA), suyos & (mm < SECO_DIA)
        marcas = suyos & vio
        total, vistos = (np.bincount(j[q], minlength=len(dias)).astype(float) for q in (fuerte, fuerte & vio))
        salen[nombre] = {"fuertes": int(total.sum()), "diasConFuerte": int((total > 0).sum()), "vistasPct": round(100 * vistos.sum() / max(total.sum(), 1)),
                         "rango": ajuste._por_dias(vistos, total, dias), "secos": int(seco.sum()), "vioEnSecoPct": round(100 * float(vio[seco].mean())) if seco.any() else None,
                         "marcas": int(marcas.sum()), "cumplePct": round(100 * float((mm[marcas] >= FUERTE_DIA).mean())) if marcas.any() else None}
    return salen


@dataclass(frozen=True)
class Senamhi:
    """La lluvia de cada día en los pluviómetros que miden bien, y en qué celda cae cada uno."""

    dias: list[date]
    mm: np.ndarray
    fila: np.ndarray
    columna: np.ndarray

    @property
    def region(self) -> np.ndarray:
        return rasgos.region()[self.fila, self.columna]


def abre_senamhi(estaciones: Path) -> Senamhi:
    from enso.estaciones import archivo as pluviometros

    ficha = json.loads((estaciones / "pluviometros.json").read_text(encoding="utf-8"))
    aparatos, dias, mm = pluviometros.matriz(estaciones, date.fromisoformat(ficha["hasta"]), ficha["diasConSatelite"])
    sanos = {e["codigo"] for e in ficha["estaciones"] if e["estado"] == "mide_lluvia"}
    van = [i for i, a in enumerate(aparatos) if a.codigo in sanos and malla.celda(a.lat, a.lon)]
    f, c = np.array([malla.celda(aparatos[i].lat, aparatos[i].lon) for i in van]).T
    return Senamhi(dias, mm[van], f, c)


def _rasgos_en(orden: tuple[Path, np.ndarray, np.ndarray]) -> str:
    """Los rasgos de la ventana de 3 a 6 horas en cada pluviómetro del SENAMHI: ``[emisión, pluviómetro, rasgo]``."""
    ruta, f, c = orden
    lluvia, ambientes = ajuste.abrir_dia(ruta)
    horas, x = ajuste.horas_del_dia(date.fromisoformat(ruta.stem)), np.full((ajuste.EMISIONES, len(f), len(modelo.sentidos(modelo.COMPLETO))), np.nan, np.float32)
    for e in _emisiones(1):
        for w, _, _ in ajuste._ventanas_de(ajuste.PRIMERA + 6 * e, horas, lluvia, ambientes):
            if w.numero == CON_TIEMPO:
                x[e] = modelo.matriz({n: a[f, c] for n, a in w.campos.items()}, modelo.COMPLETO)
    _guarda(ruta.parent / "senamhi" / f"{ruta.stem}.npy", x)
    return f"{ruta.stem}: listo"


#: Las emisiones cuya ventana de 3 a 6 horas cae entera en el día de lluvia que empieza a las 12 UTC: de las 09 a las 23 y, del día siguiente, de las 00 a las 05.
HOY, MANANA = slice(9, 24), slice(0, 6)


def mayor_del_dia(hoy: np.ndarray, manana: np.ndarray) -> np.ndarray:
    """La probabilidad más alta que se dijo con tiempo para cada pluviómetro en su día de lluvia. ``[emisión, pluviómetro]``."""
    return np.nanmax(np.concatenate([hoy[HOY], manana[MANANA]]), 0)


def marcas_en_senamhi(cache: Path, s: Senamhi, predice: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
    """Lo más alto que dijo el modelo cada día en cada pluviómetro; NaN el día que falta."""
    def dice(dia: date) -> Optional[np.ndarray]:
        ruta = next((r for x in CARPETAS if (r := cache / x / "senamhi" / f"{dia}.npy").exists()), None)
        if ruta is None:
            return None
        x = np.load(ruta)
        p = predice(x.reshape(-1, x.shape[-1])).reshape(x.shape[:2])
        return np.where(np.isfinite(x[..., 0]), p, np.nan)
    salen = np.full(s.mm.shape, np.nan)
    for k, d in enumerate(s.dias):
        hoy, manana = dice(d), dice(d + timedelta(days=1))
        if hoy is not None and manana is not None:
            salen[:, k] = mayor_del_dia(hoy, manana)
    return salen


def senamhi(cache: Path, s: Senamhi, predice: Callable[[np.ndarray], np.ndarray]) -> dict:
    """Con los pluviómetros del Perú: qué vio el satélite y qué anunciaron con 3 horas los árboles que no conocían esos días."""
    maximas = [maxima_del_dia(cache, d) for d in s.dias]
    p = marcas_en_senamhi(cache, s, predice)
    ks = [k for k, m in enumerate(maximas) if m is not None and np.isfinite(p[:, k]).any()]
    dias, mm, p, vio = [s.dias[k] for k in ks], s.mm[:, ks], p[:, ks], np.stack([maximas[k][s.fila, s.columna] for k in ks], 1)
    return {"estaciones": len(mm), "desde": str(dias[0]), "hasta": str(dias[-1]), "dias": len(dias), "vioElSatelite": contra_senamhi(mm, vio, s.region, dias),
            "anunciado": {str(round(100 * u)): contra_senamhi(mm, p >= u, s.region, dias) for u in ajuste.UMBRALES}}


def arboles_de_antes(c: ajuste.Casos, antes: np.ndarray) -> Callable[[np.ndarray], np.ndarray]:
    """Los árboles de la ventana de 3 a 6 horas ajustados solo con los días de ``antes``."""
    ajusta_uno, _ = ajuste._arboles(c, c.nombres)
    m = ajusta_uno(np.flatnonzero((c.ventana == CON_TIEMPO) & c.cuenta & antes))
    return lambda x: m.predict_proba(x)[:, 1]


# --- Órdenes --------------------------------------------------------------------------------------------------------

def _rutas_de(cache: Path, desde: date = date.min) -> list[Path]:
    return [r for c in CARPETAS for r in sorted((cache / c).glob("20*-*-??.npz")) if date.fromisoformat(r.stem) >= desde]


def _de_prueba(cache: Path) -> list[Path]:
    """Los días que se califican: los del examen y los que siguen al corte."""
    return [r for r in _rutas_de(cache) if r.parent.name != "ajuste" or date.fromisoformat(r.stem) >= ajuste.CORTE + ajuste.RESPIRO]


def _en_paralelo(hace: Callable, cosas: list, procesos: int) -> int:
    with ProcessPoolExecutor(procesos) as grupo:
        for texto in grupo.map(hace, cosas):
            print(texto, flush=True)
    return 0


def _orden_nuevos(a: argparse.Namespace) -> int:
    (a.cache / "nuevo").mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, headers={"User-Agent": UA}) as cliente:
        for d in NUEVOS:
            print(d, ajuste.bajar_dia(d, a.cache / "nuevo", cliente), ajuste._tabla_a_disco(a.cache / "nuevo" / f"{d}.npz"), flush=True)
    return 0


def _dias_de_pluvio() -> list[date]:
    """Los que no vio el modelo publicado, a tres días o más de cualquiera de su ajuste, como pide ``ajuste.examen``."""
    vistos = ajuste._dias("ajuste")
    return [d for d in (*ajuste._dias("examen"), *NUEVOS) if min(abs((d - v).days) for v in vistos) >= 3]


def _orden_pluvios(a: argparse.Namespace) -> int:
    for d in _dias_de_pluvio():
        print(bajar_pluvios(d, a.cache), flush=True)
    return 0


def _orden_pysteps(a: argparse.Namespace) -> int:
    """En un orden al azar fijo, alternando los que siguen al corte y los del examen: si se corta antes, lo hecho no es de una sola época."""
    examen, azar = set(ajuste._dias("examen")), np.random.default_rng(0)
    grupos = [[r for r in _de_prueba(a.cache) if (date.fromisoformat(r.stem) in examen) is es] for es in (False, True)]
    van = [r for par in zip(*(azar.permutation(g).tolist() for g in grupos)) for r in par]
    return _en_paralelo(_steps_del_dia, van[:a.dias], a.procesos)


def _orden_campos(a: argparse.Namespace) -> int:
    sitios = [malla.celda(lat, lon) for _, lat, lon in sitios_de(a.cache)]
    return _en_paralelo(_campos_del_dia, [(r, sitios) for r in _rutas_de(a.cache)], a.procesos)


def _orden_senamhi(a: argparse.Namespace) -> int:
    s = abre_senamhi(a.estaciones)
    dias = {str(d) for d in s.dias} | {str(s.dias[-1] + timedelta(days=1))}
    return _en_paralelo(_rasgos_en, [(r, s.fila, s.columna) for r in _rutas_de(a.cache) if r.stem in dias], a.procesos)


def _orden_red(a: argparse.Namespace) -> int:
    dias = [date.fromisoformat(r.stem) for r in _rutas_de(a.cache) if r.parent.name == "ajuste" and date.fromisoformat(r.stem) < ajuste.CORTE]
    ve, vigila = ([a.cache / "ajuste" / "campos" / f"{d}.npy" for d in grupo] for grupo in aparta(sorted(dias)))
    print(f"{len(ve)} días de ajuste y {len(vigila)} apartados para saber cuándo parar", flush=True)
    redes = [entrena(ve, vigila, a.pasos, s) for s in range(a.semillas)]
    for r in _de_prueba(a.cache):
        campos = r.parent / "campos" / f"{r.stem}.npy"
        _guarda(r.parent / "red" / f"{r.stem}.npy", np.mean([_predice_red(red, campos) for red in redes], 0))
    return 0


def _orden_informe(a: argparse.Namespace) -> int:
    c, dias = ajuste.Casos(a.parte, *(a.cache / x for x in CARPETAS)), _dias_de_pluvio()
    t = casos_de_pluvio(a.cache, dias)
    doc = {"generadoEn": f"{datetime.now(timezone.utc):%Y-%m-%d}", "corte": str(ajuste.CORTE), "miembrosSteps": MIEMBROS,
           "rivales": rivales(c, a.cache), "pluviometros": {"estaciones": int(np.unique(t[:, 1]).size), "dias": len(dias), "ventanas": contra_pluvios(t, dias)},
           "senamhi": senamhi(a.cache, abre_senamhi(a.estaciones), arboles_de_antes(c, antes_del_corte(c)))}
    SALIDA.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(doc, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    ordenes = {"nuevos": _orden_nuevos, "pluvios": _orden_pluvios, "pysteps": _orden_pysteps, "campos": _orden_campos, "senamhi": _orden_senamhi, "red": _orden_red, "informe": _orden_informe}
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("orden", choices=ordenes)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--procesos", type=int, default=4)
    ap.add_argument("--parte", type=float, default=0.5, help="parte de los casos que se usa")
    ap.add_argument("--dias", type=int, default=28, help="cuántos días corre pySTEPS, la mitad del examen: tarda unos 6 minutos en cada uno")
    ap.add_argument("--estaciones", type=Path, help="una copia de la rama data-estaciones, para los pluviómetros del SENAMHI")
    ap.add_argument("--pasos", type=int, default=3000)
    ap.add_argument("--semillas", type=int, default=1)
    a = ap.parse_args(argv)
    return ordenes[a.orden](a)


if __name__ == "__main__":
    sys.exit(main())
