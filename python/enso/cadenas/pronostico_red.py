"""Una red pequeña propia, una sola para todos los alimentos.

Escrita antes de la primera nota, para no probar diez y quedarse con la afortunada:

* **Entra**: las últimas 52 semanas de la serie (y de la otra mitad, en el juego PI) contadas desde su base y en veces lo normal, más los rasgos de siempre.
* **Forma**: dos convoluciones que solo miran atrás (32 canales), su media y su último punto, y una capa de 64. Sale la mediana y, sumando partes
  positivas, los demás cuantiles: no se pueden cruzar. Pronostica las cuatro semanas a la vez.
* **Aprende** con la misma pérdida con que se le pone nota, en las filas de todos los alimentos. Se detiene cuando las últimas 26 semanas conocidas dejan de
  mejorar en cinco vueltas; entre lo que ajusta y esas semanas queda un hueco de cuatro.
* **Diez semillas**, y la media de sus cuantiles: una sola red depende demasiado del azar.
* Se vuelve a entrenar cada 13 semanas, con lo anterior a esa fecha.
"""

from __future__ import annotations

import hashlib
from functools import partial
from typing import NamedTuple, Sequence

import numpy as np

from .pronostico_bases import ANIO, Modelo, Pregunta
from .pronostico_lineal import limpia
from .pronostico_panel import Vista
from .pronostico_rasgos import POR_HORIZONTE, TOPE, Causa, Filas, desde_z, filas

CADA, PRUEBA, SEMILLAS = 13, 26, 10
VUELTAS, PACIENCIA, LOTE = 40, 5, 256
_ya: dict[str, list] = {}


class _Lote(NamedTuple):
    pasado: np.ndarray  # (fila, canal, 52)
    rasgos: np.ndarray
    z: np.ndarray  # (fila, horizonte)
    semana: np.ndarray


def _ventanas(c: np.ndarray) -> np.ndarray:
    """(alimento, semana) → (alimento, semana, 52): las semanas anteriores y esta."""
    relleno = np.concatenate([np.full((len(c), ANIO - 1), np.nan), c], axis=1)
    return np.lib.stride_tricks.sliding_window_view(relleno, ANIO, axis=1)


def _todo(f: Filas) -> _Lote:
    """Los canales salen de los rasgos de cada semana, así la red ve lo mismo que los demás modelos y nada más."""
    canales = [f.x[:, :, 0, f.nombres.index(n)] for n in ("nivel-26", "cambio-1", "otra-26") if n in f.nombres]
    pasado = np.stack([_ventanas(limpia(c)) for c in canales], axis=2)
    comunes, suyos = ([k for k, n in enumerate(f.nombres) if (n in POR_HORIZONTE) == es] for es in (False, True))
    rasgos = np.concatenate([f.x[:, :, 0, comunes], *(f.x[:, :, :, k] for k in suyos)], -1)
    semana = np.broadcast_to(np.arange(f.z.shape[1]), f.z.shape[:2])
    return _Lote(pasado, limpia(rasgos), np.clip(f.z, -TOPE, TOPE), semana)


def _filas_de(t: _Lote, cuales: np.ndarray) -> _Lote:
    return _Lote(*(v[cuales] for v in t))


def _red(canales: int, rasgos: int, horizontes: int, niveles: int):
    import torch
    from torch import nn

    class Red(nn.Module):
        def __init__(self):
            super().__init__()
            self.a, self.b = nn.Conv1d(canales, 32, 5), nn.Conv1d(32, 32, 5, dilation=4)
            self.cuerpo = nn.Sequential(nn.Linear(64 + rasgos, 64), nn.GELU(), nn.Dropout(0.2), nn.Linear(64, horizontes * niveles))

        def forward(self, pasado, x):
            g = nn.functional.gelu
            c = g(self.b(g(self.a(pasado))))
            s = self.cuerpo(torch.cat([c.mean(-1), c[..., -1], x], -1)).view(-1, horizontes, niveles)
            medio = niveles // 2
            abajo, centro, arriba = s[..., :medio], s[..., medio:medio + 1], s[..., medio + 1:]
            paso = nn.functional.softplus
            return torch.cat([centro - paso(abajo).flip(-1).cumsum(-1).flip(-1), centro, centro + paso(arriba).cumsum(-1)], -1)

    return Red()


def _perdida(q, z, t):
    """La de cuantil, sin las semanas que todavía no se saben."""
    import torch

    hay = torch.isfinite(z)
    d = torch.nan_to_num(z)[..., None] - q
    return (torch.maximum(t * d, (t - 1) * d).mean(-1) * hay).sum() / hay.sum()


def _entrena(ajusta: list, prueba: list, niveles: Sequence[float], semilla: int, hace=None, paso_de: float = 1e-3, vueltas: int = VUELTAS, lote: int = LOTE):
    import copy

    import torch

    torch.manual_seed(semilla)
    azar, t = torch.Generator().manual_seed(semilla), torch.tensor(niveles, dtype=torch.float32)
    red = (hace or _red)(ajusta[0].shape[1], ajusta[1].shape[1], ajusta[2].shape[1], len(niveles))
    paso = torch.optim.AdamW(red.parameters(), lr=paso_de, weight_decay=1e-2)
    mejor, guardada, sin_mejorar = float("inf"), None, 0
    for _ in range(vueltas):
        red.train()
        for k in torch.randperm(len(ajusta[0]), generator=azar).split(lote):
            paso.zero_grad()
            _perdida(red(ajusta[0][k], ajusta[1][k]), ajusta[2][k], t).backward()
            paso.step()
        red.eval()
        with torch.no_grad():
            nota = float(_perdida(red(*prueba[:2]), prueba[2], t))
        sin_mejorar = 0 if nota < mejor else sin_mejorar + 1
        if nota < mejor:
            mejor, guardada = nota, copy.deepcopy(red.state_dict())
        if sin_mejorar == PACIENCIA:
            break
    red.load_state_dict(guardada)
    return red.eval()


def _tensores(t: _Lote) -> list:
    import torch

    return [torch.tensor(np.ascontiguousarray(v), dtype=torch.float32) for v in (t.pasado, t.rasgos, t.z)]


def _redes(t: _Lote, corte: int, p: Pregunta) -> list:
    """Las diez, entrenadas con lo que ya se sabía en la semana ``corte``. Se guardan por el contenido de sus datos: otros datos, otras redes."""
    saltos = np.array(p.horizontes)
    sabida = t.semana[..., None] + saltos <= corte
    conocidas = t._replace(z=np.where(sabida, t.z, np.nan))
    sirve = np.isfinite(conocidas.z).any(-1) & (t.semana >= ANIO)
    ajusta, prueba = (_filas_de(conocidas, sirve & c) for c in (t.semana <= corte - PRUEBA - 2 * saltos.max(), t.semana > corte - PRUEBA - saltos.max()))
    marca = hashlib.sha256(b"".join(np.ascontiguousarray(v).tobytes() for v in (*ajusta, *prueba)) + repr(p.niveles).encode()).hexdigest()
    if marca not in _ya:
        _ya[marca] = [_entrena(_tensores(ajusta), _tensores(prueba), p.niveles, s) for s in range(SEMILLAS)]
    return _ya[marca]


def _pronostica(juego: str, causas: Sequence[Causa], vista: Vista, p: Pregunta) -> np.ndarray:
    import torch

    torch.set_num_threads(1)
    f, cuantos = filas(vista, p, juego, causas), len(p.objetivos)
    t, ultima = _todo(f), f.z.shape[1] - 1
    redes = _redes(t, ultima - (vista.primera + ultima) % CADA, p)
    hoy = _tensores(_filas_de(t, (t.semana == ultima) & (np.arange(len(f.alimentos))[:, None] < cuantos)))
    with torch.no_grad():
        z = np.mean([r(*hoy[:2]).numpy() for r in redes], axis=0)
    return desde_z(f, z.astype(float), cuantos)


def red(juego: str = "P", causas: Sequence[Causa] = ()) -> Modelo:
    return partial(_pronostica, juego, tuple(causas))
