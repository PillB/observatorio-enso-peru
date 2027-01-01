"""Modelos que llegan ya entrenados. Aquí no aprenden nada de estos datos antes de pronosticar: miran la historia de ese lunes y contestan.

Solo pueden elegirse los que no pudieron haber visto estos precios: ``tabpfn`` y ``chronos-2-synth``, entrenados con datos inventados, y ``toto-2``, con medidas internas
de computadoras. ``chronos-2`` se entrenó con series públicas de esos años: su nota va con la palabra «contaminado» y no decide nada.

* ``toto-2`` y los Chronos reciben lo mismo que el ``var``: un punto por semana, los cinco alimentos juntos. Lo demás (la otra mitad, las causas) va al lado. Los feriados de
  las semanas que vienen los acepta Chronos; Toto 2, no.
* ``tabpfn`` recibe los mismos rasgos que los árboles, pero aprende solo de los cinco y de sus últimas ``SEMANAS`` semanas: sin tarjeta gráfica no admite muchas más filas.

Los pesos no van en el repositorio: se bajan de su página, en la versión exacta de ``PESOS``, con lo que trae ``requirements-cadenas-rivales.txt``.
"""

from __future__ import annotations

from functools import lru_cache, partial
from typing import Callable, Sequence

import numpy as np

from .pronostico_bases import Modelo, Pregunta
from .pronostico_panel import DatosNoSirven, Vista, lunes_de
from .pronostico_rasgos import TOPE, Causa, desde_z, feriados_de, filas
from .pronostico_var import series

#: modelo → de dónde salen sus pesos y qué versión. Los de ``tabpfn`` los elige su biblioteca: ``tabpfn-v2-regressor.ckpt``.
PESOS = {"toto-2": ("Datadog/Toto-2.0-313m", "a7bab288f5e95f8606f8306f86659357e1c001ef"),
         "chronos-2-synth": ("autogluon/chronos-2-synth", "3607918a9fd027d5c465d8213e46b98e2c041cea"),
         "chronos-2": ("amazon/chronos-2", "915ec4364a8c2ad819c5cbfaf17fb092943969b0")}
SEMANAS, VOTOS = 200, 4
#: Toto 2 lee la historia en trozos de 32 semanas, y contesta de 10 a 90 %.
TROZO = 32
DE_TOTO = tuple(round(0.1 * k, 1) for k in range(1, 10))
#: En una normal, cuánto más lejos del medio está el 5 % que el 10 %.
COLA = 1.645 / 1.282


def con_colas(q: np.ndarray, niveles: Sequence[float]) -> np.ndarray:
    """(..., 9) de 10 a 90 % a los ``niveles``, en línea recta. El 5 y el 95, que Toto no da, como en una normal que pasa por el 10 y el 90."""
    q = np.sort(q, axis=-1)
    medio = q[..., 4:5]
    todos = np.concatenate([medio + COLA * (q[..., :1] - medio), q, medio + COLA * (q[..., -1:] - medio)], -1)
    return np.apply_along_axis(lambda v: np.interp(niveles, (0.05, *DE_TOTO, 0.95), v), -1, todos)


def _un_hilo() -> None:
    import torch

    torch.set_num_threads(1)


# --- Los que miran series --------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _toto():
    from toto2 import Toto2Model

    _un_hilo()
    repo, version = PESOS["toto-2"]
    return Toto2Model.from_pretrained(repo, revision=version).eval()


def _de_toto(y: np.ndarray, cuantos: int, calendario: dict, pasos: int, niveles: Sequence[float]) -> np.ndarray:
    import torch

    falta = -len(y) % TROZO  # se completa por el lado viejo, marcado como vacío
    mira = torch.tensor(np.pad(y, ((falta, 0), (0, 0))).T[None], dtype=torch.float32)
    hay = torch.ones_like(mira, dtype=torch.bool)
    hay[..., :falta] = False
    with torch.no_grad():
        q = _toto().forecast({"target": mira, "target_mask": hay, "series_ids": torch.zeros(mira.shape[:2], dtype=torch.long)}, horizon=pasos, decode_block_size=None).numpy()
    return con_colas(np.moveaxis(q[:, 0, :cuantos], 0, -1), niveles)


@lru_cache(maxsize=2)
def _chronos(cual: str):
    from chronos import Chronos2Pipeline

    _un_hilo()
    repo, version = PESOS[cual]
    return Chronos2Pipeline.from_pretrained(repo, revision=version, device_map="cpu")


def _de_chronos(cual: str, y: np.ndarray, cuantos: int, calendario: dict, pasos: int, niveles: Sequence[float]) -> np.ndarray:
    largo, al_lado = len(y), {f"otra-{k}": y[:, k] for k in range(cuantos, y.shape[1])}
    entra = {"target": y[:, :cuantos].T, "past_covariates": {**al_lado, **{n: v[:largo] for n, v in calendario.items()}},
             "future_covariates": {n: v[largo:] for n, v in calendario.items()}}
    (q,), _ = _chronos(cual).predict_quantiles([entra], prediction_length=pasos, quantile_levels=list(niveles))
    return np.sort(q.numpy(), axis=-1)


def _calendario(vista: Vista, p: Pregunta, pasos: int) -> dict[str, np.ndarray]:
    """Los feriados de toda la historia y de las semanas que se pronostican. Solo en las toneladas, como en los demás modelos."""
    if not p.objetivos[0][0].startswith("ingreso"):
        return {}
    return dict(zip(("feriados", "fiestas"), feriados_de(lunes_de(vista.primera), len(vista.semanas) + pasos).T))


#: De la historia (semana, serie), cuántas son objetivo, el calendario, cuántas semanas y qué cuantiles, a (objetivo, semana, cuantil).
Mira = Callable[[np.ndarray, int, dict, int, Sequence[float]], np.ndarray]


def _de_series(mira: Mira, juego: str, causas: Sequence[Causa], vista: Vista, p: Pregunta) -> np.ndarray:
    pasos = max(p.horizontes)
    q = mira(series(vista, p, juego, causas, sigue=True), len(p.objetivos), _calendario(vista, p, pasos), pasos, p.niveles)
    return np.exp(q[:, [h - 1 for h in p.horizontes]].astype(float))


# --- El que mira una tabla -------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _tabpfn():
    from tabpfn import TabPFNRegressor
    from tabpfn.constants import ModelVersion

    _un_hilo()
    return TabPFNRegressor.create_default_for_version(ModelVersion.V2, device="cpu", random_state=7, n_estimators=VOTOS)


def _de_tabla(juego: str, causas: Sequence[Causa], vista: Vista, p: Pregunta) -> np.ndarray:
    f, cuantos = filas(vista, p, juego, causas), len(p.objetivos)
    x, z = f.x[:cuantos, -SEMANAS:], np.clip(f.z[:cuantos, -SEMANAS:], -TOPE, TOPE)
    salen = np.empty((cuantos, len(p.horizontes), len(p.niveles)))
    for h in range(len(p.horizontes)):
        sirve = np.isfinite(z[..., h])
        if not sirve.any():
            raise DatosNoSirven("no hay ninguna semana con respuesta para aprender")
        modelo = _tabpfn().fit(x[:, :, h][sirve], z[..., h][sirve])
        salen[:, h] = np.sort(np.array(modelo.predict(f.x[:cuantos, -1, h], output_type="quantiles", quantiles=list(p.niveles))).T, axis=-1)
    return desde_z(f, salen, cuantos)


def _uno(mira: Mira, juego: str = "P", causas: Sequence[Causa] = ()) -> Modelo:
    return partial(_de_series, mira, juego, tuple(causas))


def tabpfn(juego: str = "P", causas: Sequence[Causa] = ()) -> Modelo:
    return partial(_de_tabla, juego, tuple(causas))


#: Nombre → de un juego y sus causas, el modelo.
PREVIOS: dict[str, Callable[..., Modelo]] = {"tabpfn": tabpfn, "toto-2": partial(_uno, _de_toto), "chronos-2-synth": partial(_uno, partial(_de_chronos, "chronos-2-synth")),
                                            "chronos-2": partial(_uno, partial(_de_chronos, "chronos-2"))}
CONTAMINADOS = ("chronos-2",)
