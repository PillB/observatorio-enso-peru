"""El generador de la GAN sin crítico: aprende a que sus cuatro semanas inventadas se parezcan a las que ocurrieron, con la pérdida de energía.

Shen y Meinshausen (2023), «engression». Por cada fila inventa dos historias: cada una tiene que caer cerca de la verdadera, y entre sí tienen que separarse lo justo. En
promedio, esa cuenta es la más baja solo cuando se inventa con la distribución de verdad, así que no hace falta una segunda red que juzgue.
"""

from __future__ import annotations

import copy
from typing import Sequence

from .pronostico_gan import CON, MIRA, PACIENCIA, PASOS, RUIDO, _cuantiles, _tronco

PASO = 1e-3


def perdida(una, otra, de_verdad):
    """(fila, semana). La distancia a la verdad menos la mitad de la que hay entre las dos inventadas."""
    return ((una - de_verdad).norm(dim=-1) + (otra - de_verdad).norm(dim=-1) - (una - otra).norm(dim=-1)).mean() / 2


def entrena(ajusta: list, prueba: list, niveles: Sequence[float], semilla: int):
    import torch

    from . import pronostico_red as chica

    torch.manual_seed(semilla)
    azar, t = torch.Generator().manual_seed(semilla), torch.tensor(niveles, dtype=torch.float32)
    completas = torch.isfinite(ajusta[2]).all(-1)
    pasado, x, z = (v[completas] for v in ajusta)
    generador = _tronco(pasado.shape[1], x.shape[1] + RUIDO, z.shape[1])
    paso = torch.optim.AdamW(generador.parameters(), lr=PASO, weight_decay=1e-2)
    vistas = torch.randperm(len(prueba[0]), generator=azar)[:CON]
    mira = [v[vistas] for v in prueba]
    mejor, guardada, sin_mejorar = float("inf"), None, 0
    for vez in range(1, PASOS + 1):
        k = torch.randint(len(x), (chica.LOTE,), generator=azar)
        una, otra = (generador(pasado[k], torch.cat([x[k], torch.randn(len(k), RUIDO, generator=azar)], -1)) for _ in range(2))
        paso.zero_grad()
        perdida(una, otra, z[k]).backward()
        paso.step()
        if vez % MIRA:
            continue
        with torch.no_grad():
            nota = float(chica._perdida(_cuantiles(generador, niveles)(*mira[:2]), mira[2], t))
        sin_mejorar = 0 if nota < mejor else sin_mejorar + 1
        if nota < mejor:
            mejor, guardada = nota, copy.deepcopy(generador.state_dict())
        if sin_mejorar == PACIENCIA:
            break
    generador.load_state_dict(guardada)
    return _cuantiles(generador.eval(), niveles)
