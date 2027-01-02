"""Dos redes para medir si con estos datos alcanza para algo más grande: una red unas veinte veces mayor y una GAN condicional.

Escritas antes de la primera nota. Miran lo mismo que la red chica (``pronostico_red.py``) y se detienen con la misma regla.

**La GAN** (Wasserstein con penalidad del gradiente; Gulrajani y otros, 2017, y Petzka y otros, 2018): un generador recibe el pasado y ruido, e inventa las cuatro semanas que siguen; un
crítico aprende a distinguir las inventadas de las que ocurrieron. De muchas inventadas salen los cuantiles. No se entrena con la pérdida que lleva nota: solo la
usa para quedarse con su mejor vuelta.
"""

from __future__ import annotations

import copy
from typing import Sequence

RUIDO, CRITICO, PENA, MUESTRAS = 8, 3, 10.0, 200
#: Se cuenta en pasos del generador y no en vueltas a los datos: con pocas filas, en cuarenta vueltas apenas se movería y perdería por eso y no por ser una GAN.
LENTO, RAPIDO = 2e-4, 1e-3
PASOS, MIRA, PACIENCIA, CON = 1000, 50, 6, 500


def grande(canales: int, rasgos: int, horizontes: int, niveles: int):
    """Cuatro convoluciones de 96 canales y dos capas de 192, con la misma salida que no se cruza."""
    from torch import nn

    from . import pronostico_red as chica

    red = chica._red(canales, rasgos, horizontes, niveles)
    red.a = nn.Sequential(nn.Conv1d(canales, 96, 3), nn.GELU(), nn.Conv1d(96, 96, 3, dilation=2), nn.GELU(), nn.Conv1d(96, 96, 3, dilation=4))
    red.b = nn.Conv1d(96, 96, 3, dilation=8)
    red.cuerpo = nn.Sequential(nn.Linear(192 + rasgos, 192), nn.GELU(), nn.Dropout(0.2), nn.Linear(192, 192), nn.GELU(), nn.Dropout(0.2), nn.Linear(192, horizontes * niveles))
    return red


def _tronco(canales: int, entran: int, salen: int):
    """Resume el pasado, le pega lo demás y da ``salen`` números."""
    import torch
    from torch import nn

    class Tronco(nn.Module):
        def __init__(self):
            super().__init__()
            self.a, self.b = nn.Conv1d(canales, 32, 5), nn.Conv1d(32, 32, 5, dilation=4)
            self.cuerpo = nn.Sequential(nn.Linear(64 + entran, 64), nn.GELU(), nn.Linear(64, 64), nn.GELU(), nn.Linear(64, salen))

        def resume(self, pasado):
            g = nn.functional.gelu
            c = g(self.b(g(self.a(pasado))))
            return torch.cat([c.mean(-1), c[..., -1]], -1)

        def forward(self, pasado, x):
            return self.cuerpo(torch.cat([self.resume(pasado), x], -1))

    return Tronco()


def _cuantiles(generador, niveles: Sequence[float]):
    """La GAN con la cara de las demás redes: recibe pasado y rasgos, devuelve cuantiles. Ruido fijo: el mismo lunes da siempre lo mismo."""
    import torch

    ruido = torch.randn(MUESTRAS, RUIDO, generator=torch.Generator().manual_seed(0))

    def responde(pasado, x):
        n = len(x)
        sabe = torch.cat([generador.resume(pasado), x], -1).repeat_interleave(MUESTRAS, 0)  # el pasado se resume una vez, no una por muestra
        inventadas = generador.cuerpo(torch.cat([sabe, ruido.repeat(n, 1)], -1)).view(n, MUESTRAS, -1)
        return torch.quantile(inventadas, torch.tensor(niveles, dtype=torch.float32), dim=1).permute(1, 2, 0)

    return responde


def _pena(critico, pasado, x, de_verdad, inventada, azar):
    """Cuánto pasa de 1 la pendiente del crítico entre una de verdad y una inventada. Solo si pasa (Petzka y otros, 2018): con la penalidad de siempre, que
    también castiga quedarse corto, al crítico le cuesta dar la vuelta y el generador se va a un lado y al otro sin llegar (``test_la_gan_aprende…``)."""
    import torch

    e = torch.rand(len(x), 1, generator=azar)
    medio = (e * de_verdad + (1 - e) * inventada).requires_grad_()
    g, = torch.autograd.grad(critico(pasado, torch.cat([x, medio], -1)).sum(), medio, create_graph=True)
    return PENA * (torch.relu(g.norm(dim=-1) - 1) ** 2).mean()


def entrena(ajusta: list, prueba: list, niveles: Sequence[float], semilla: int):
    import torch

    from . import pronostico_red as chica

    torch.manual_seed(semilla)
    azar, t = torch.Generator().manual_seed(semilla), torch.tensor(niveles, dtype=torch.float32)
    completas = torch.isfinite(ajusta[2]).all(-1)  # una historia a medias no se puede comparar con una inventada
    pasado, x, z = (v[completas] for v in ajusta)
    horizontes = z.shape[1]
    generador, critico = _tronco(pasado.shape[1], x.shape[1] + RUIDO, horizontes), _tronco(pasado.shape[1], x.shape[1] + horizontes, 1)
    pasos = [torch.optim.Adam(r.parameters(), lr=v, betas=(0.0, 0.9)) for r, v in ((generador, LENTO), (critico, RAPIDO))]
    vistas = torch.randperm(len(prueba[0]), generator=azar)[:CON]  # con qué filas decide su mejor momento
    mira = [v[vistas] for v in prueba]
    mejor, guardada, sin_mejorar = float("inf"), None, 0

    def tanda() -> tuple:
        k = torch.randint(len(x), (chica.LOTE,), generator=azar)
        return pasado[k], x[k], z[k], generador(pasado[k], torch.cat([x[k], torch.randn(len(k), RUIDO, generator=azar)], -1))

    def punto(pas, rasgos, y):
        return critico(pas, torch.cat([rasgos, y], -1)).mean()

    for vez in range(1, PASOS + 1):
        for _ in range(CRITICO):
            pas, rasgos, de_verdad, falsa = tanda()
            falsa = falsa.detach()
            pasos[1].zero_grad()
            (punto(pas, rasgos, falsa) - punto(pas, rasgos, de_verdad) + _pena(critico, pas, rasgos, de_verdad, falsa, azar)).backward()
            pasos[1].step()
        pas, rasgos, _, falsa = tanda()
        pasos[0].zero_grad()
        (-punto(pas, rasgos, falsa)).backward()
        pasos[0].step()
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
