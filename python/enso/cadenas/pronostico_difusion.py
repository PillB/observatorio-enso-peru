"""Un modelo de difusión que aprende las filas de verdad e inventa otras tantas, para que la red chica aprenda de las dos.

Cada fila va entera: el pasado, los rasgos y las cuatro semanas que siguieron. Así lo que inventa es una historia con su final y no un final suelto. Ho y otros
(2020), con un tercio de sus pasos de ruido. Solo ve las filas del ajuste: nunca las semanas que deciden cuándo parar.
"""

from __future__ import annotations

from typing import Sequence

from . import pronostico_red as chica

RUIDOS, PASOS, LOTE, ANCHO = 100, 3000, 256, 256


def _calma(torch):
    """Cuánto queda de lo de verdad en cada nivel de ruido (coseno; Nichol y Dhariwal, 2021)."""
    t = torch.linspace(0, 1, RUIDOS + 1)
    queda = torch.cos((t + 0.008) / 1.008 * torch.pi / 2) ** 2
    golpes = (1 - queda[1:] / queda[:-1]).clamp(max=0.999)
    return golpes, torch.cumprod(1 - golpes, 0)


def aprende(filas, semilla: int):
    """(fila, número), cada columna ya en unidades de su desviación, a la red que adivina el ruido."""
    import torch
    from torch import nn

    torch.manual_seed(semilla)
    n = filas.shape[1]
    red = nn.Sequential(nn.Linear(n + 2, ANCHO), nn.SiLU(), nn.Linear(ANCHO, ANCHO), nn.SiLU(), nn.Linear(ANCHO, ANCHO), nn.SiLU(), nn.Linear(ANCHO, n))
    azar, paso = torch.Generator().manual_seed(semilla), torch.optim.Adam(red.parameters(), lr=1e-3)
    _, queda = _calma(torch)
    for _ in range(PASOS):
        x = filas[torch.randint(len(filas), (LOTE,), generator=azar)]
        t, ruido = torch.randint(RUIDOS, (LOTE,), generator=azar), torch.randn(x.shape, generator=azar)
        q = queda[t][:, None]
        paso.zero_grad()
        ((_adivina(red, q.sqrt() * x + (1 - q).sqrt() * ruido, t) - ruido) ** 2).mean().backward()
        paso.step()
    return red.eval()


def _adivina(red, x, t):
    import torch

    momento = t[:, None].float() / RUIDOS
    return red(torch.cat([x, torch.cos(torch.pi * momento), torch.sin(torch.pi * momento)], -1))


def inventa(red, cuantas: int, columnas: int, semilla: int):
    import torch

    azar = torch.Generator().manual_seed(semilla + 1000)
    golpes, queda = _calma(torch)
    x = torch.randn((cuantas, columnas), generator=azar)
    with torch.no_grad():
        for k in reversed(range(RUIDOS)):
            e = _adivina(red, x, torch.full((cuantas,), k))
            x = (x - golpes[k] / (1 - queda[k]).sqrt() * e) / (1 - golpes[k]).sqrt()
            if k:
                x = x + golpes[k].sqrt() * torch.randn(x.shape, generator=azar)
    return x


def multiplica(ajusta: list, semilla: int) -> list:
    """Las filas de verdad y, detrás, otras tantas inventadas. Aprende solo de las que ya tienen su respuesta entera."""
    import torch

    completas = torch.isfinite(ajusta[2]).all(-1)
    formas = [v.shape[1:] for v in ajusta]
    plano = torch.cat([v[completas].flatten(1) for v in ajusta], 1)
    centro, ancho = plano.mean(0), plano.std(0)
    ancho = torch.where(ancho > 1e-6, ancho, torch.ones_like(ancho))
    nuevas = inventa(aprende((plano - centro) / ancho, semilla), len(ajusta[0]), plano.shape[1], semilla) * ancho + centro
    # Una inventada no sale de lo que se vio en cada columna: fuera de ahí la red aprendería de un disparate.
    nuevas = torch.minimum(torch.maximum(nuevas, plano.min(0).values), plano.max(0).values)
    partes = nuevas.split([int(torch.tensor(f).prod()) for f in formas], 1)
    return [torch.cat([v, n.reshape(-1, *f)]) for v, n, f in zip(ajusta, partes, formas)]


def entrena(ajusta: list, prueba: list, niveles: Sequence[float], semilla: int):
    return chica._entrena(multiplica(ajusta, semilla), prueba, niveles, semilla)
