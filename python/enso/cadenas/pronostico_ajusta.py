"""Chronos-2-Synth, que llega entrenado solo con series inventadas, ajustado a las toneladas de todos los alimentos desde 2012.

El ajuste es LoRA: se agregan unas pocas matrices y lo que traía no se toca. Cada 26 semanas se parte otra vez del original, con las semanas terminadas antes de esa fecha.
"""

from __future__ import annotations

import tempfile
from functools import partial
from typing import Callable

import numpy as np

from . import pronostico_previos as previos
from .pronostico_bases import Modelo, Pregunta
from .pronostico_panel import Vista, lunes_de
from .pronostico_rasgos import _alimentos, feriados_de
from .pronostico_var import series

CUAL, CADA, PASOS, LOTE, CONTEXTO = "chronos-2-synth", 26, 200, 16, 512
_hechos: dict[int, object] = {}


def tareas(vista: Vista, p: Pregunta, corte: int) -> list[dict]:
    """Una por alimento, con los feriados al lado, hasta la semana ``corte``, que ya había terminado entera."""
    (lugar,) = {o[1] for o in p.objetivos}
    historias = _alimentos(vista, "ingreso", lugar, [o[0].split(".")[1] for o in p.objetivos])
    largo = corte + 1
    dias = feriados_de(lunes_de(vista.primera), largo).T
    return [{"target": h.y[:largo].astype(np.float32), "past_covariates": dict(zip(("feriados", "fiestas"), dias)),
             "future_covariates": {"feriados": None, "fiestas": None}} for h in historias.values()]


def _ajustado(vista: Vista, p: Pregunta):
    """El de la última fecha de ajuste. La semana que acaba de terminar todavía viene a medias: se llega hasta la anterior."""
    import torch

    ultima = len(vista.semanas) - 1
    corte = ultima - (vista.primera + ultima) % CADA - 1
    clave = vista.primera + corte
    if clave not in _hechos:
        torch.manual_seed(0)
        with tempfile.TemporaryDirectory() as carpeta:
            _hechos[clave] = previos._chronos(CUAL).fit(tareas(vista, p, corte), prediction_length=max(p.horizontes), finetune_mode="lora", learning_rate=1e-5,
                                                        num_steps=PASOS, batch_size=LOTE, context_length=CONTEXTO, output_dir=carpeta, remove_printer_callback=True)
    return _hechos[clave]


def _pronostica(con: Callable, vista: Vista, p: Pregunta) -> np.ndarray:
    pasos = max(p.horizontes)
    y, calendario = series(vista, p, "P", (), sigue=True), previos._calendario(vista, p, pasos)
    entra = {"target": y.T, "past_covariates": {n: v[:len(y)] for n, v in calendario.items()}, "future_covariates": {n: v[len(y):] for n, v in calendario.items()}}
    (q,), _ = con(vista, p).predict_quantiles([entra], prediction_length=pasos, quantile_levels=list(p.niveles))
    return np.exp(np.sort(q.numpy(), axis=-1)[:, [h - 1 for h in p.horizontes]].astype(float))


def _como_viene(vista: Vista, p: Pregunta):
    return previos._chronos(CUAL)


MODELOS: dict[str, Modelo] = {"chronos-largo": partial(_pronostica, _como_viene), "chronos-ajustado": partial(_pronostica, _ajustado)}


def juntos(vista: Vista, p: Pregunta) -> np.ndarray:
    """El mismo, sin ajustar, pronosticando a la vez los precios y las toneladas de los mismos alimentos. Se devuelve solo lo que se preguntó."""
    pasos, cuantos = max(p.horizontes), len(p.objetivos)
    y = series(vista, p, "PI", (), sigue=True)
    q = previos._de_chronos(CUAL, y, y.shape[1], previos._calendario(vista, p, pasos), pasos, p.niveles)
    return np.exp(q[:cuantos][:, [h - 1 for h in p.horizontes]].astype(float))
