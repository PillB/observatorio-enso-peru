"""El modelo de dengue por distrito: cuántos casos se esperan en cuatro semanas y dónde puede empezar un brote.

No es un puntaje ni una caja negra. Suma dos partes, como los modelos endémico-epidémicos de vigilancia (Held y Paul):

* **Lo propio:** los casos que el distrito ya tiene (2, 4 y 12 semanas), corregidos por si suben o bajan, ahí y alrededor.
* **Lo que entra:** la tasa de los distritos a menos de 60 km, la de su provincia y un fondo si tuvo transmisión en cinco
  años; todo ello, según cuánto favorece al zancudo la temperatura habitual de esa época.

Con esa suma y su dispersión (binomial negativa) salen el número esperado y la probabilidad de llegar a 30 casos. Los 19
coeficientes están en ``datos/den_modelo.json``; se ajustan con ``tools.dengue_entrena``, que usa este mismo código para
calcular los rasgos: lo que se entrena es lo que corre. Qué se probó y qué se descartó: ``docs/tablero/dengue.md``.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple, Optional, Sequence

DATOS = Path(__file__).with_name("datos")
#: Semanas de casos que el modelo mira.
SEMANAS = 12
#: Un brote que empieza: de menos de 10 casos en cuatro semanas a 30 o más en las cuatro siguientes.
POCOS, BROTE = 10, 30
#: Vecinos: distritos a menos de 60 km, con peso exp(-distancia / 20 km).
RADIO_KM, ESCALA_KM = 60.0, 20.0
#: Desde la última semana cerrada hasta la mitad del periodo pronosticado.
SEMANAS_ADELANTE = 4
PROPIAS = ("ult2", "ult4", "ult12")
ENTRAN = ("vecinos", "provincia", "fondo")
MOD_PROPIO = ("ritmo", "ritmoVecinos", "ritmoDepartamento", "ritmoPais", "epoca", "nivel")
MOD_ENTRA = ("ritmoVecinos", "epoca", "poblacion", "calor", "distritosConCasos")


#: Distrito recién creado → el distrito del que salió, que es donde está su historia. La lista de la serie de casos no los trae.
#: Sangani salió de Perené (Ley 32729, julio de 2026); Santa Rosa de Loreto, de Yavarí (Ley 32403, julio de 2025).
RECIEN_CREADOS = {"120307": "120302", "160405": "160403"}


def al_codigo_de_la_serie(codigo: str) -> str:
    return RECIEN_CREADOS.get(codigo, codigo)


class Distrito(NamedTuple):
    codigo: str
    lat: float
    lon: float
    poblacion: float
    #: 0 si no tuvo casos en cinco años; 1 con 50 o más.
    fondo: float
    #: Media y dos armónicos anuales de la temperatura habitual, en °C.
    temperatura: tuple


class Rasgos(NamedTuple):
    ult2: float
    ult4: float
    ult12: float
    antes4: float
    fuentes: tuple  # en el orden de PROPIAS + ENTRAN
    propio: tuple   # en el orden de MOD_PROPIO
    entra: tuple    # en el orden de MOD_ENTRA


class Esperado(NamedTuple):
    casos: float
    dispersion: float
    #: Cuánto aporta cada fuente al total, en el orden de PROPIAS + ENTRAN.
    aportes: tuple
    p_brote: float


# --- Geografía -----------------------------------------------------------------------------------------------------------

def distancia_km(a: Distrito, b: Distrito) -> float:
    """Plana, con el grado de longitud a la latitud media: en 60 km el error es menor que el de usar un centro."""
    dy = (a.lat - b.lat) * 110.6
    dx = (a.lon - b.lon) * 111.3 * math.cos(math.radians((a.lat + b.lat) / 2))
    return math.hypot(dx, dy)


def vecinos(distritos: Sequence[Distrito]) -> list[list[tuple[int, float]]]:
    """Por cada distrito, los índices de los que están a menos de 60 km y su peso."""
    orden = sorted(range(len(distritos)), key=lambda i: distritos[i].lat)
    lado, out = RADIO_KM / 110.6, [[] for _ in distritos]
    for n, i in enumerate(orden):
        for j in orden[n + 1:]:
            if distritos[j].lat - distritos[i].lat >= lado:
                break
            km = distancia_km(distritos[i], distritos[j])
            if km < RADIO_KM:
                peso = math.exp(-km / ESCALA_KM)
                out[i].append((j, peso))
                out[j].append((i, peso))
    return out


# --- Clima habitual ------------------------------------------------------------------------------------------------------

def temperatura(d: Distrito, semana: int) -> float:
    """La habitual de esa semana del año. No la de hoy: la anomalía cambiaba de signo según el año de ajuste."""
    m, c1, s1, c2, s2 = d.temperatura
    x = 2 * math.pi * semana / 52
    return m + c1 * math.cos(x) + s1 * math.sin(x) + c2 * math.cos(2 * x) + s2 * math.sin(2 * x)


def aptitud(grados: float, minimo: float = 17.8, maximo: float = 34.6, optimo: float = 29.0) -> float:
    """Cuánto favorece esa temperatura la transmisión por *Aedes aegypti*: 0 fuera de 17,8 a 34,6 °C y 1 a 29 °C.

    Curva de Brière con los límites térmicos de Mordecai y otros (2017). Su máximo, 1,02, está cerca de 30 °C."""
    def curva(t: float) -> float:
        return t * (t - minimo) * math.sqrt(maximo - t)
    return curva(min(max(grados, minimo), maximo)) / curva(optimo)


# --- Rasgos --------------------------------------------------------------------------------------------------------------

def _corta(x: float, tope: float) -> float:
    return max(-tope, min(tope, x))


def _ritmo(ahora: float, antes: float, tope: float) -> float:
    return _corta(math.log((ahora + 1) / (antes + 1)), tope)


def _por_grupo(codigos: Sequence[str], largo: int, *columnas: Sequence[float]) -> list[dict[str, float]]:
    sumas = [dict() for _ in columnas]
    for i, codigo in enumerate(codigos):
        for suma, columna in zip(sumas, columnas):
            suma[codigo[:largo]] = suma.get(codigo[:largo], 0.0) + columna[i]
    return sumas


def _propios(ult2: float, ult4: float, poblacion: float) -> tuple[float, float]:
    """(ritmo, nivel). El ritmo pesa menos con pocos casos; el nivel frena donde ya hay muchos por habitante."""
    ritmo = _ritmo(2 * ult2, ult4, 1.0) * min(1.0, math.sqrt(ult4 / 20))
    return ritmo, -math.log1p(ult4 / poblacion * 1e5 / 200)


class _Pais(NamedTuple):
    """Lo de todos los distritos que se mira para uno: sus casos y su población, por posición y por provincia y departamento."""
    u4: list
    a4: list
    pob: list
    provincia: dict
    provincia_pob: dict
    departamento: dict
    departamento_antes: dict
    departamento_con_casos: dict
    ritmo: float

    @classmethod
    def de(cls, casos: Sequence[Sequence[float]], distritos: Sequence[Distrito]) -> "_Pais":
        codigos, pob = [d.codigo for d in distritos], [d.poblacion for d in distritos]
        u4, a4 = [sum(c[-4:]) for c in casos], [sum(c[-8:-4]) for c in casos]
        return cls(u4, a4, pob, *_por_grupo(codigos, 4, u4, pob), *_por_grupo(codigos, 2, u4, a4, [float(c >= 5) for c in u4]),
                   _ritmo(sum(u4), sum(a4), 1.0))

    def alrededor(self, cerca: Sequence[tuple[int, float]]) -> tuple[float, float, float]:
        """Casos de ahora, casos de antes y población de los vecinos, pesados por cercanía."""
        ahora, antes, pob = 0.0, 0.0, 0.0
        for j, p in cerca:
            ahora, antes, pob = ahora + p * self.u4[j], antes + p * self.a4[j], pob + p * self.pob[j]
        return ahora, antes, pob


def _de_uno(d: Distrito, i: int, c: Sequence[float], semana: int, pais: _Pais, cerca: Sequence[tuple[int, float]]) -> Rasgos:
    dep, prov, epoca = d.codigo[:2], d.codigo[:4], math.cos(2 * math.pi * semana / 52)
    u2, u4, u12 = sum(c[-2:]), pais.u4[i], sum(c[-SEMANAS:])
    v_ahora, v_antes, v_pob = pais.alrededor(cerca)
    ritmo_v = _ritmo(v_ahora, v_antes, 1.5)
    ritmo, nivel = _propios(u2, u4, d.poblacion)
    fuentes = (2 * u2, u4, u12 / 3, d.poblacion * v_ahora / max(v_pob, 1.0), d.poblacion * pais.provincia[prov] / pais.provincia_pob[prov],
               d.poblacion / 1e5 * (0.02 + d.fondo))
    return Rasgos(
        u2, u4, u12, pais.a4[i], fuentes,
        (ritmo, ritmo_v, _ritmo(pais.departamento[dep], pais.departamento_antes[dep], 1.5), pais.ritmo, epoca, nivel),
        (ritmo_v, epoca, max(math.log(d.poblacion), 8.0) - 10, aptitud(temperatura(d, semana + SEMANAS_ADELANTE)) - 0.6,
         math.log1p(pais.departamento_con_casos[dep]) - 1.5))


def rasgos(casos: Sequence[Sequence[float]], semana: int, distritos: Sequence[Distrito],
           cerca: Sequence[Sequence[tuple[int, float]]]) -> list[Rasgos]:
    """``casos``: por distrito, las 12 últimas semanas cerradas, de la más vieja a la más nueva. ``semana``: la última."""
    pais = _Pais.de(casos, distritos)
    return [_de_uno(d, i, casos[i], semana, pais, cerca[i]) for i, d in enumerate(distritos)]


# --- Pronóstico ----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Modelo:
    pesos: tuple        # exp() de cada uno multiplica su fuente, en el orden de PROPIAS + ENTRAN
    propio: tuple
    entra: tuple
    dispersion: tuple   # (constante, pendiente) del logaritmo de k contra el de lo esperado

    def espera(self, r: Rasgos) -> Esperado:
        n = len(PROPIAS)
        f1 = math.exp(_corta(sum(a * b for a, b in zip(self.propio, r.propio)), 3.0))
        f2 = math.exp(_corta(sum(a * b for a, b in zip(self.entra, r.entra)), 4.0))
        aportes = tuple(math.exp(p) * x * (f1 if i < n else f2) for i, (p, x) in enumerate(zip(self.pesos, r.fuentes)))
        mu = sum(aportes) + 1e-4
        k = math.exp(max(-5.0, min(6.0, self.dispersion[0] + self.dispersion[1] * math.log(mu + 0.1))))
        return Esperado(mu, k, aportes, llega_a(BROTE, mu, k))


def llega_a(n: int, mu: float, k: float) -> float:
    """Probabilidad de tener ``n`` casos o más con una binomial negativa de media ``mu`` y dispersión ``k``."""
    p = math.exp(k * math.log(k / (k + mu)))
    suma, q = 0.0, mu / (k + mu)
    for j in range(n):
        suma += p
        p *= (j + k) / (j + 1) * q
    return max(0.0, 1.0 - suma)


# --- Archivos ------------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def ficha() -> dict:
    """``den_modelo.json``: coeficientes, con qué se ajustaron y cuánto acertaron hacia atrás."""
    return json.loads((DATOS / "den_modelo.json").read_text(encoding="utf-8"))


def modelo(datos: Optional[dict] = None) -> Modelo:
    c = (datos or ficha())["coeficientes"]
    return Modelo(tuple(c["pesos"][n] for n in PROPIAS + ENTRAN), tuple(c["propio"][n] for n in MOD_PROPIO),
                  tuple(c["entra"][n] for n in MOD_ENTRA), (c["dispersion"]["constante"], c["dispersion"]["pendiente"]))


@lru_cache(maxsize=1)
def base() -> dict:
    """``den_base.json``: lo fijo de cada distrito, con su fuente."""
    return json.loads((DATOS / "den_base.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def distritos() -> tuple[Distrito, ...]:
    return tuple(Distrito(c, f["lat"], f["lon"], f["poblacion"], f["fondo"], tuple(f["temperatura"]))
                 for c, f in sorted(base()["distritos"].items()))


@lru_cache(maxsize=1)
def cercanos() -> list[list[tuple[int, float]]]:
    """Los vecinos de los distritos del modelo, que no cambian entre una lectura y otra."""
    return vecinos(distritos())
