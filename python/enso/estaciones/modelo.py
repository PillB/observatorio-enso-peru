"""¿Este pluviómetro marca cero cuando debería haber llovido?

La teoría, antes que el cálculo. La lluvia de un día en un punto se parece a la de sus vecinas, más cuanto más cerca, y a
la que ve el satélite. De ahí sale la probabilidad `p` de que ese día el pluviómetro midiera lluvia. Un día seco con `p`
alta sorprende. Uno solo no dice nada: en los Andes, un pluviómetro sano marca cero 1 de cada 5 días en que sus vecinas
tienen lluvia. Muchos seguidos ya no se explican por azar.

- `rasgos_vecinas`: fracción de vecinas con lluvia y cantidad, a escala regional (40 km) y cercana (8 km).
- `Logistica`: `p` con coeficientes fijos, escritos en `datos/modelo_lluvia.json`. Los ajusta `tools.ajusta_estaciones`.
- `sorpresas`: la evidencia acumulada desde la última lluvia que registró (prueba secuencial de Wald).

Se probaron y se dejaron una cadena de Markov oculta con efecto de sitio, árboles potenciados, dos pasadas y cuatro reglas
publicadas; las cifras están en `docs/estaciones-y-rios.md`. Un hueco no es un cero: no aporta evidencia.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

MOJADO_MM = 0.1          # la mínima cantidad que publica la red
RADIO_REGIONAL_KM = 150.0
ESCALA_REGIONAL_KM = 40.0
RADIO_CERCANO_KM = 30.0
ESCALA_CERCANA_KM = 8.0
PESO_PREVIO_REGIONAL = 0.3
PESO_PREVIO_CERCANO = 0.15
TOPE = 0.01              # una fracción de vecinas nunca se toma como certeza
NODOS = 9
RASGOS_VECINAS = ("ofr", "lr", "ofc", "lc")
RASGOS_SATELITE = ("s1", "s3")
TOPE_P = 0.95            # ningún día seco aporta más de 3,0: el modelo nunca está más seguro que eso
P_MINIMA = 0.5           # solo pesan los días en que lo más probable era que registrara lluvia


def distancias_km(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Distancia de círculo máximo entre todas las parejas, en km."""
    la, lo = np.radians(lat), np.radians(lon)
    h = (np.sin((la[:, None] - la) / 2) ** 2
         + np.cos(la[:, None]) * np.cos(la) * np.sin((lo[:, None] - lo) / 2) ** 2)
    return 2 * 6371.0 * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


def _logit(f: np.ndarray) -> np.ndarray:
    g = np.clip(f, TOPE, 1 - TOPE)
    return np.log(g / (1 - g))


def _promedio(pesos: np.ndarray, valor: np.ndarray, vale: np.ndarray, previo: np.ndarray, k: float) -> np.ndarray:
    """Media de las vecinas con dato, encogida hacia `previo` cuando hay pocas."""
    return (pesos @ (valor * vale) + k * previo) / (pesos @ vale + k)


def rasgos_vecinas(mm: np.ndarray, dist: np.ndarray, excluye_km: float | None = None) -> dict[str, np.ndarray]:
    """Rasgos de cada estación y día a partir de las OTRAS estaciones.

    `mm` es (estaciones, días) con NaN en los huecos. `excluye_km` quita a las vecinas más cercanas que esa distancia:
    solo sirve para validar con gemelas.
    """
    d = dist.copy()
    np.fill_diagonal(d, np.inf)
    if excluye_km is not None:
        d[d <= excluye_km] = np.inf
    regional = np.where(d < RADIO_REGIONAL_KM, np.exp(-d / ESCALA_REGIONAL_KM), 0.0)
    cercano = np.where(d < RADIO_CERCANO_KM, np.exp(-d / ESCALA_CERCANA_KM), 0.0)
    hay = ~np.isnan(mm)
    vale = hay.astype(float)
    lleno = np.where(hay, mm, 0.0)
    moja, cant = (lleno >= MOJADO_MM).astype(float), np.log1p(lleno)
    total = np.maximum(vale.sum(0, keepdims=True), 1e-9)
    base_m, base_c = (moja * vale).sum(0, keepdims=True) / total, (cant * vale).sum(0, keepdims=True) / total
    fr = _promedio(regional, moja, vale, base_m, PESO_PREVIO_REGIONAL)
    lr = _promedio(regional, cant, vale, base_c, PESO_PREVIO_REGIONAL)
    fc = _promedio(cercano, moja, vale, fr, PESO_PREVIO_CERCANO)
    lc = _promedio(cercano, cant, vale, lr, PESO_PREVIO_CERCANO)
    return {"ofr": _logit(fr), "lr": lr, "ofc": _logit(fc), "lc": lc}


@dataclass(frozen=True)
class Logistica:
    """Regresión logística con sus rasgos por nombre: el orden no puede cambiar en silencio."""

    rasgos: tuple[str, ...]
    media: np.ndarray
    escala: np.ndarray
    coef: np.ndarray
    corte: float

    def logit(self, r: dict[str, np.ndarray]) -> np.ndarray:
        z = np.stack([(r[n] - m) / e for n, m, e in zip(self.rasgos, self.media, self.escala)], -1)
        return z @ self.coef + self.corte

    def a_json(self) -> dict[str, Any]:
        return {"rasgos": list(self.rasgos), "media": self.media.round(6).tolist(),
                "escala": self.escala.round(6).tolist(), "coef": self.coef.round(6).tolist(),
                "corte": round(float(self.corte), 6)}

    @classmethod
    def de_json(cls, d: dict[str, Any]) -> Logistica:
        v = [np.asarray(d[k], float) for k in ("media", "escala", "coef")]
        if len({len(d["rasgos"]), *(len(x) for x in v)}) != 1:
            raise ValueError(f"modelo de lluvia mal escrito: {len(d['rasgos'])} rasgos y {[len(x) for x in v]} valores")
        return cls(tuple(d["rasgos"]), *v, float(d["corte"]))


def ajusta_logistica(rasgos: tuple[str, ...], r: dict[str, np.ndarray], y: np.ndarray, peso: np.ndarray,
                     ridge: float = 1.0, vueltas: int = 30) -> Logistica:
    """Máxima verosimilitud penalizada por Newton. `y` y cada rasgo son vectores sin huecos."""
    x = np.stack([r[n] for n in rasgos], -1)
    media, escala = x.mean(0), np.maximum(x.std(0), 1e-9)
    z = np.c_[(x - media) / escala, np.ones(len(x))]
    pen = np.r_[np.full(len(rasgos), ridge), 0.0]
    b = np.zeros(z.shape[1])
    for _ in range(vueltas):
        p = 1 / (1 + np.exp(-(z @ b)))
        g = z.T @ (peso * (y - p)) - pen * b
        paso = np.linalg.solve((z * (peso * p * (1 - p))[:, None]).T @ z + np.diag(pen), g)
        b = b + paso
        if np.abs(paso).max() < 1e-8:
            break
    return Logistica(tuple(rasgos), media, escala, b[:-1], float(b[-1]))


def sorpresas(p: np.ndarray, mm: np.ndarray) -> np.ndarray:
    """Suma de sorpresas de cada estación al cierre de cada día, solo con lo visto hasta ese día.

    Es la razón de verosimilitud entre «está trabado en cero» y «mide bien», en logaritmo natural: un día seco suma
    -ln(1 - p), un día con lluvia la vuelve a cero, un hueco la deja igual. Con S = 8, si los días fueran independientes,
    la racha tendría 3 posibilidades en 10.000 de salir por azar. No lo son: por eso los cortes de `veredicto` salen de
    pruebas con fallas inyectadas y no de esta fórmula.

    Un día en que la lluvia no era lo más probable no suma nada. Sin ese piso, la costa seca se llenaría de dudas: cien
    días con p = 0,1 suman 10, y ahí el modelo espera más lluvia de la que cae.
    """
    suma, salida = np.zeros(len(mm)), np.zeros(mm.shape)
    aporte = np.where(np.nan_to_num(p) >= P_MINIMA, -np.log(1 - np.clip(p, 0, TOPE_P)), 0.0)
    for d in range(mm.shape[1]):
        moja = np.nan_to_num(mm[:, d]) >= MOJADO_MM
        suma = np.where(moja, 0.0, np.where(np.isnan(mm[:, d]), suma, suma + aporte[:, d]))
        salida[:, d] = suma
    return salida
