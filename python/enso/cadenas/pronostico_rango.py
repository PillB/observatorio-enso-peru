"""El ancho de los rangos, corregido con los errores que el mismo modelo ya mostró.

Las reglas simples prometen 80 % y en 2022 y 2023 cumplieron 71 a 77 %. La corrección es siempre la misma y suave, y no se prende solo cuando el rango se ve
mal: con 26 errores, un rango perfecto se ve mal casi la mitad de las veces.

* Se mira cuánto habría que estirar el rango, contado desde la mediana y en logaritmo, para que el de 50, el de 80 y el de 90 % hubieran contenido eso. Va la
  media de los tres, con todos los alimentos juntos y cada horizonte por su lado (Angelopoulos y Bates, 2021, «conformal»).
* Pesa ``n / (n + 26)``, con ``n`` lunes ya resueltos: sin errores que mirar no corrige nada.
* Un error cuenta cuando la semana que se quiso acertar ya se conocía entera. El de cuatro semanas llega cuatro semanas después.
"""

from __future__ import annotations

from datetime import date
from typing import Sequence

import numpy as np

from .pronostico_banco import Corrida, lo_que_paso
from .pronostico_bases import Pregunta
from .pronostico_panel import Tabla, semana_de

PARTES = (0.5, 0.8, 0.9)
FRENO = 26


def _faltaba(q: np.ndarray, y: np.ndarray, p: Pregunta) -> np.ndarray:
    """(parte, …): lo que se apartó lo que pasó, entre lo que el rango de esa parte dejaba de ese lado. Más de 1 es quedar fuera."""
    niveles = list(p.niveles)
    q, y = np.log(q), np.log(y)
    medio = q[..., niveles.index(0.5)]
    salen = []
    for parte in PARTES:
        bajo, alto = (q[..., niveles.index(round(t, 2))] for t in ((1 - parte) / 2, (1 + parte) / 2))
        lado = np.where(y > medio, alto - medio, medio - bajo)
        salen.append(np.abs(y - medio) / np.maximum(lado, 1e-9))
    return np.stack(salen)


def _factor(falta: np.ndarray) -> float:
    """De (parte, lunes, objetivo) a cuánto estirar."""
    cuantos = int(np.isfinite(falta[0]).any(-1).sum())
    if not cuantos:
        return 1.0
    justo = [np.nanquantile(falta[k], parte) for k, parte in enumerate(PARTES)]
    return float(np.exp(np.mean(np.log(np.maximum(justo, 1e-3))) * cuantos / (cuantos + FRENO)))


def _conocido(tabla: Tabla, origen: date, fechas: Sequence[date], p: Pregunta) -> np.ndarray:
    """(lunes, objetivo, horizonte): lo que pasó, si ese ``origen`` ya se sabía entero. La semana que acaba de terminar todavía viene a medias."""
    y = lo_que_paso(tabla.vista(origen), fechas, p)
    termina = np.array([semana_de(f) for f in fechas])[:, None, None] + np.array(p.horizontes) - 1
    return np.where(termina <= semana_de(origen) - 2, y, np.nan)


def con_ancho(c: Corrida, tabla: Tabla, marca: str = "+ancho") -> Corrida:
    """La misma corrida, con los rangos de cada modelo estirados o encogidos por sus errores de antes de cada lunes. La mediana no cambia."""
    medio, sale = list(c.pregunta.niveles).index(0.5), c.cuantiles.copy()
    for o, origen in enumerate(c.origenes):
        y = _conocido(tabla, origen, c.origenes[:o], c.pregunta) if o else np.empty((0, *c.cuantiles.shape[2:4]))
        falta = _faltaba(c.cuantiles[:, :o], np.broadcast_to(y, (len(c.modelos), *y.shape)), c.pregunta)
        for m, h in np.ndindex(len(c.modelos), len(c.pregunta.horizontes)):
            q = c.cuantiles[m, o, :, h]
            centro = q[:, medio:medio + 1]
            sale[m, o, :, h] = centro * (q / centro) ** _factor(falta[:, m, :, :, h])
    return c._replace(modelos=[m + marca for m in c.modelos], cuantiles=sale, fallas=[f._replace(modelo=f.modelo + marca) for f in c.fallas])
