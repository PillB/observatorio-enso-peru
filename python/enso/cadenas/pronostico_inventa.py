"""Alimentos inventados para que una red propia aprenda antes de ver uno de verdad.

Historia real hay una sola y corta; inventada, la que se quiera. Cada alimento saca sus propios números de rangos anchos puestos a criterio y **no ajustados a
nuestros datos**: así ningún precio de 2022 o 2023 entra por aquí. Cada panel es un mercado: sus alimentos comparten una ola.

Un alimento suma, en logaritmo: un nivel que camina, y cuya inquietud cambia con el tiempo; lo que lo devuelve a lo de siempre; una estación; saltos que se van
apagando; y el ruido de cada día. A las toneladas se les agrega el calendario, con un efecto distinto en cada alimento.
"""

from __future__ import annotations

import copy
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from functools import lru_cache
from multiprocessing import get_context
from pathlib import Path

import numpy as np

from . import pronostico_red as chica
from .pronostico_bases import Pregunta
from .pronostico_panel import SEMANA, Vista, lunes_de, semana_de
from .pronostico_rasgos import feriados_de, filas

ALIMENTOS, SEMANAS, PANELES = 80, 420, 10
SEMILLAS, VUELTAS, LOTE = 3, 8, 512
#: Solo pone las fechas del calendario: las series no son de ningún año.
HASTA = date(2022, 1, 3)
LUGAR = "lima-mayor"


def _persigue(azar: np.random.Generator, golpes: np.ndarray, queda: np.ndarray) -> np.ndarray:
    """De golpes semanales a una serie que guarda la parte ``queda`` de lo anterior."""
    sale = np.zeros_like(golpes)
    for n in range(golpes.shape[1]):
        sale[:, n] = golpes[:, n] + (queda * sale[:, n - 1] if n else 0)
    return sale


def _vida(azar: np.random.Generator, corta: float, larga: float, n: int) -> np.ndarray:
    """Qué parte queda cada semana si en tantas semanas se va la mitad."""
    return 0.5 ** (1 / np.exp(azar.uniform(np.log(corta), np.log(larga), n)))


def _estacion(azar: np.random.Generator, n: int, semanas: int) -> np.ndarray:
    t = 2 * np.pi * np.arange(semanas) / 52.18
    ondas = [azar.exponential(0.10 / k, (n, 1)) * np.sin(k * t + azar.uniform(0, 2 * np.pi, (n, 1))) for k in (1, 2)]
    return sum(ondas)


def semanal(azar: np.random.Generator, n: int = ALIMENTOS, semanas: int = SEMANAS, camina: float = 1.0) -> np.ndarray:
    """(alimento, semana), en logaritmo. ``camina`` baja lo que el nivel se aleja para siempre: las toneladas vuelven a su nivel más que los precios."""
    tipico = np.exp(azar.uniform(np.log(0.01), np.log(0.12), (n, 1)))
    inquietud = np.exp(_persigue(azar, azar.normal(0, 0.18, (n, semanas)), _vida(azar, 4, 40, n)))
    golpes = azar.standard_t(4, (n, semanas)) / np.sqrt(2) * tipico * inquietud
    ola = azar.normal(0, 1, semanas) * azar.uniform(0, 0.6, (n, 1)) * tipico
    camino = camina * azar.uniform(0, 1, (n, 1)) * np.cumsum(golpes + ola, 1)
    vuelve = _persigue(azar, azar.normal(0, 1, (n, semanas)) * tipico * inquietud, _vida(azar, 2, 30, n))
    saltan = azar.random((n, semanas)) < azar.uniform(0, 3, (n, 1)) / 52
    saltos = _persigue(azar, saltan * azar.normal(0.05, 0.25, (n, semanas)), _vida(azar, 1, 10, n))
    return camino + vuelve + saltos + _estacion(azar, n, semanas)


def _dias(azar: np.random.Generator, y: np.ndarray, grupo: str) -> np.ndarray:
    """(alimento, semana, día). Un precio pasa de una semana a la otra sin escalones; una tonelada se reparte entre los días."""
    n, semanas = y.shape
    ruido = azar.normal(0, 1, (n, semanas, SEMANA)) * azar.uniform(0.002, 0.03, (n, 1, 1))
    if grupo == "ingreso":
        reparto = azar.dirichlet(np.full(SEMANA, 6.0), n)[:, None]
        return np.exp(y)[..., None] * reparto * np.exp(5 * ruido)
    sigue = np.concatenate([y[:, 1:], y[:, -1:]], 1)
    paso = (np.arange(SEMANA) - 2.5) / SEMANA
    antes = np.concatenate([y[:, :1], y[:, :-1]], 1)
    entre = np.where(paso < 0, y[..., None] + (y - antes)[..., None] * paso, y[..., None] + (sigue - y)[..., None] * paso)
    cubo = np.exp(entre + ruido)
    cubo[azar.random(cubo.shape) < 0.04] = np.nan
    cubo[..., -1] = np.nan
    return cubo


def panel(grupo: str, semilla: int, semanas: int = SEMANAS) -> Vista:
    """Un mercado inventado, visto un lunes: de la última semana se conoce hasta el jueves."""
    azar = np.random.default_rng([semilla, *grupo.encode()])
    primera = semana_de(HASTA) - semanas
    y = semanal(azar, semanas=semanas, camina=0.3 if grupo == "ingreso" else 1.0)
    if grupo == "ingreso":
        dias = feriados_de(lunes_de(primera), semanas)
        y = y + azar.normal(-0.02, 0.04, (len(y), 1)) * dias[:, 0] + azar.normal(-0.10, 0.12, (len(y), 1)) * dias[:, 1]
    cubo = _dias(azar, y, grupo)
    cubo[:, -1, 4:] = np.nan
    return Vista(HASTA, primera, {(f"{grupo}.inventado-{k:02d}", LUGAR): c for k, c in enumerate(cubo)})


def lote(grupo: str, p: Pregunta, paneles: range) -> chica._Lote:
    """Las filas con respuesta de esos mercados, con los mismos rasgos que los de verdad."""
    salen = []
    for k in paneles:
        vista = panel(grupo, k)
        todo = chica._todo(filas(vista, p._replace(objetivos=tuple(vista.claves[:len(p.objetivos)])), "P"))
        salen.append(chica._filas_de(todo, np.isfinite(todo.z).any(-1) & (todo.semana >= 52)))
    return chica._Lote(*(np.concatenate(v) for v in zip(*salen)))


def _una(grupo: str, p: Pregunta, semilla: int) -> tuple[tuple, dict]:
    import torch

    from . import pronostico_gan as grandes

    torch.set_num_threads(1)
    ajusta, prueba = (chica._tensores(lote(grupo, p, r)) for r in (range(1, PANELES), range(1)))
    red = chica._entrena(ajusta, prueba, p.niveles, semilla, grandes.grande, vueltas=VUELTAS, lote=LOTE)
    return (ajusta[0].shape[1], ajusta[1].shape[1], ajusta[2].shape[1], len(p.niveles)), {n: v.numpy() for n, v in red.state_dict().items()}


def aprende(grupo: str, p: Pregunta, ruta: Path) -> None:
    """Las redes que aprenden solo de lo inventado, en un archivo. No dependen de la fecha: no vieron ninguna."""
    import torch

    with ProcessPoolExecutor(SEMILLAS, mp_context=get_context("spawn")) as varios:
        formas, pesos = zip(*varios.map(_una, *zip(*((grupo, p, s) for s in range(SEMILLAS)))))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"forma": formas[0], "pesos": [{n: torch.tensor(v) for n, v in x.items()} for x in pesos]}, ruta)


@lru_cache(maxsize=None)
def carga(ruta: Path) -> tuple:
    import torch

    from . import pronostico_gan as grandes

    hecho, salen = torch.load(ruta, weights_only=True), []
    for pesos in hecho["pesos"]:
        red = grandes.grande(*hecho["forma"])
        red.load_state_dict(pesos)
        salen.append(red.eval())
    return tuple(salen)


def afina(ruta: Path, ajusta: list, prueba: list, niveles, semilla: int):
    """La que ya aprendió de lo inventado, ajustada a lo de verdad con pasos diez veces más cortos."""
    return chica._entrena(ajusta, prueba, niveles, semilla, lambda *_: copy.deepcopy(carga(ruta)[semilla]), paso_de=1e-4)
