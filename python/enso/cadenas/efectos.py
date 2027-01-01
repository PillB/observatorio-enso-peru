"""De un panel a lo que se puede decir de un vínculo: la cifra con sus rangos, sus pruebas y la palabra, que la pone el programa y no quien lo corre.

Las pruebas y sus cortes son los de ``docs/tablero/cadenas/efectos.md``, sección 5, escritos antes de estimar. Aquí no se firma nada: E8 (2026) la corre quien
valida, y hasta entonces lo más que sale es ``asociacion``, con ``candidato`` en verdadero si todo lo demás pasó.
"""

from __future__ import annotations

import math
from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .efectos_azar import Azar, p_valor, vara
from .efectos_lp import HORIZONTES, PREVIAS, Medida, Panel, de_una_vez, junta, por_semana, respuesta, tramos

EPISODIOS_EFECTO, EPISODIOS_ASOCIACION = 8, 4
#: Semanas después de un episodio que salen con él.
COLA = 4


class Rango(NamedTuple):
    valor: float
    li80: float
    ls80: float
    li95: float
    ls95: float

    def sin_cero(self) -> bool:
        return self.li95 > 0 or self.ls95 < 0


class Episodio(NamedTuple):
    """De qué semana a qué semana del panel, y a qué unidades tocó."""

    desde: int
    hasta: int
    unidades: tuple[int, ...]


class Prueba(NamedTuple):
    id: str
    que: str
    pasa: Optional[bool]


class Encargo(NamedTuple):
    """Todo lo que hace falta para juzgar un vínculo."""

    panel: Panel
    #: La cifra principal: qué distancias suma y con qué peso. Se fija antes de estimar.
    medida: Mapping[int, float]
    signo: int
    azar: Azar
    episodios: Sequence[Episodio]
    #: El mismo panel con un resultado que no debe moverse.
    placebos: Mapping[str, Panel]
    #: La misma pregunta con otra fuente o con otro corte.
    otros: Mapping[str, Panel]
    #: Semanas del panel de cada año, para quitarlos de a uno.
    anio: np.ndarray
    nombres: Sequence[str]


class Hallazgo(NamedTuple):
    cifra: Rango
    curva: dict[int, Rango]
    previas: Rango
    p_error: float
    p_azar: float
    pruebas: tuple[Prueba, ...]
    episodios: int
    sin_uno: dict[str, float]
    otros: dict[str, Rango]
    placebos: dict[str, Rango]


# --- Rangos ----------------------------------------------------------------------------------------------------------------

def _angulo(libres: int) -> tuple[np.ndarray, np.ndarray]:
    """La distribución t con x = √g · tan(ángulo): su densidad es cos^(g−1), y así no tiene cola que cortar."""
    a = np.linspace(0, math.pi / 2, 20001)
    d = np.cos(a) ** (libres - 1)
    suma = np.concatenate([[0], np.cumsum((d[1:] + d[:-1]) / 2)])
    return a, suma / suma[-1]


def cuantil_t(nivel: float, libres: int) -> float:
    """Cuántos errores a cada lado contienen ``nivel`` de la distribución t."""
    a, dentro = _angulo(libres)
    return math.sqrt(libres) * math.tan(float(np.interp(nivel, dentro, a)))


def p_t(t: float, libres: int) -> float:
    a, dentro = _angulo(libres)
    return float(1 - np.interp(math.atan(abs(t) / math.sqrt(libres)), a, dentro))


def libres_de(p: Panel) -> int:
    """Grupos que aportan, menos uno."""
    return len(np.unique(p.grupo[(p.peso > 0).any(0)])) - 1


def rango(m: Medida, libres: int, varas: Optional[Mapping[float, float]] = None) -> Rango:
    """El más ancho de los dos: el de los errores por grupo y el del azar (``varas``: cuántos errores mide a 80 y a 95 %)."""
    a80, a95 = (max(cuantil_t(n, libres), (varas or {}).get(n, 0.0)) * m.error for n in (0.80, 0.95))
    return Rango(m.valor, m.valor - a80, m.valor + a80, m.valor - a95, m.valor + a95)


# --- Quitar y volver a contar ----------------------------------------------------------------------------------------------

def mide(p: Panel, medida: Mapping[int, float]) -> Medida:
    return junta(respuesta(p, tramos(p, sorted(medida))), medida)


def sin_semanas(p: Panel, fuera: np.ndarray) -> Panel:
    return p._replace(resultado=np.where(fuera[:, None], np.nan, p.resultado))


def sin_unidad(p: Panel, u: int) -> Panel:
    peso = p.peso.copy()
    peso[:, u] = 0
    return p._replace(peso=peso)


def sin_uno(e: Encargo) -> dict[str, float]:
    """La cifra al quitar cada episodio, cada año y cada unidad."""
    s = np.arange(len(e.panel.resultado))
    sale = {f"episodio {n + 1}": sin_semanas(e.panel, (s >= x.desde) & (s <= x.hasta + COLA)) for n, x in enumerate(e.episodios)}
    sale |= {f"año {a}": sin_semanas(e.panel, e.anio == a) for a in np.unique(e.anio) if (e.anio == a).sum() > COLA}
    sale |= {nombre: sin_unidad(e.panel, u) for u, nombre in enumerate(e.nombres)}
    return {k: mide(p, e.medida).valor for k, p in sale.items()}


def se_apoya_en_uno(completo: float, sin_cada_uno: Mapping[str, float]) -> list[str]:
    """Aquello sin lo cual el efecto cambia de signo o pierde o gana más de la mitad."""
    return [k for k, v in sin_cada_uno.items() if v * completo <= 0 or abs(completo - v) > abs(completo) / 2]


# --- Las pruebas -----------------------------------------------------------------------------------------------------------

def _sobresalen(partes, z: Azar, desde: Optional[int]) -> list[int]:
    """Semanas previas fuera de una banda que las contiene a todas a la vez 95 de cada 100 veces."""
    previas = [h for h in PREVIAS if h != desde]
    banda = np.quantile(np.max([np.abs(z.t(str(h))) for h in previas], axis=0), 0.95, method="higher")
    return [h for h in previas if abs(junta(partes, {h: 1.0}).t) > banda]


def _quieto(r: Rango, efecto: float) -> bool:
    """Chico (menos de un tercio del efecto) y preciso (su rango deja fuera el efecto entero). «No es significativo» no basta."""
    return abs(r.valor) < abs(efecto) / 3 and not r.li95 <= efecto <= r.ls95


def _dice(r: Rango) -> str:
    return f"{r.valor:.2f} ({r.li95:.2f} a {r.ls95:.2f})"


def _cruzan(a: Rango, b: Rango) -> bool:
    return a.li95 <= b.ls95 and b.li95 <= a.ls95


def confusor(m: Medida, episodios: int) -> float:
    """Qué parte de lo que queda sin explicar, en la causa y en el resultado, tendría que explicar algo escondido para borrar el efecto
    (Cinelli y Hazlett). Cuenta episodios y no filas: con filas saldría casi imposible de borrar."""
    f = abs(m.t) / math.sqrt(max(episodios - 1, 1))
    return 0.5 * (math.sqrt(f ** 4 + 4 * f ** 2) - f ** 2)


def examina(e: Encargo, medida: str) -> Hallazgo:
    """``medida``: con qué nombre sale la cifra principal en los sorteos."""
    p, libres = e.panel, libres_de(e.panel)
    partes = respuesta(p)
    principal = junta(partes, e.medida)
    varas = lambda nombre: {n: vara(e.azar, nombre, 1 - n) for n in (0.80, 0.95)}  # noqa: E731
    cifra = rango(principal, libres, varas(medida))
    previas_h = [h for h in PREVIAS if h != p.desde]
    previas = rango(junta(partes, {h: 1 / len(previas_h) for h in previas_h}), libres, varas("previas"))
    curva = {h: Rango(0.0, 0.0, 0.0, 0.0, 0.0) if h == p.desde else rango(m, libres, varas(str(h))) for h, m in por_semana(partes).items() if h in HORIZONTES}
    placebos = {k: rango(mide(q, e.medida), libres_de(q)) for k, q in e.placebos.items()}
    otros = {"una sola regresión": rango(de_una_vez(p, e.medida), libres)} | {k: rango(mide(q, e.medida), libres_de(q)) for k, q in e.otros.items()}
    quitados = sin_uno(e)
    fuera = _sobresalen(partes, e.azar, p.desde)
    carga = se_apoya_en_uno(cifra.valor, quitados)
    p_error, p_azar = p_t(principal.t, libres), p_valor(e.azar, medida, principal.t)
    extremos = sorted(quitados.values())
    pruebas = (
        Prueba("E1", f"{len(e.episodios)} episodios separados por 4 semanas o más", len(e.episodios) >= EPISODIOS_EFECTO),
        Prueba("E2", f"antes de la causa: {_dice(previas)} en promedio; {len(fuera)} semanas sobresalen", _quieto(previas, cifra.valor) and not fuera),
        Prueba("E3", "lo que no debe moverse: " + "; ".join(f"{k} {_dice(r)}" for k, r in placebos.items()),
               all(_quieto(r, cifra.valor) for r in placebos.values()) if placebos else None),
        Prueba("E4", f"con la causa de otras campañas sale algo así {100 * p_azar:.1f} de cada 100 veces", p_azar < 0.05),
        Prueba("E5", f"al quitar cada episodio, año y lugar queda entre {extremos[0]:.2f} y {extremos[-1]:.2f}", not carga),
        Prueba("E6", "; ".join(f"{k}: {_dice(r)}" for k, r in otros.items()), all(_cruzan(cifra, r) for r in otros.values())),
        Prueba("E7", f"una causa escondida tendría que explicar {100 * confusor(principal, len(e.episodios)):.0f} % de lo que queda sin explicar en las dos", None),
    )
    return Hallazgo(cifra, curva, previas, p_error, p_azar, pruebas, len(e.episodios), quitados, otros, placebos)


# --- La palabra ------------------------------------------------------------------------------------------------------------

def holm(p: Mapping[str, float], cuantas: int, nivel: float = 0.05) -> dict[str, bool]:
    """Entre ``cuantas`` hipótesis principales. Las que todavía no se estiman cuentan como más grandes que estas: es lo que más exige."""
    orden, sigue, pasan = sorted(p, key=p.__getitem__), True, {}
    for i, k in enumerate(orden):
        sigue = sigue and p[k] * (cuantas - i) <= nivel
        pasan[k] = sigue
    return pasan


def palabra(h: Hallazgo, signo: int, corregido: bool) -> tuple[str, bool]:
    """(evidencia, candidato). ``efecto`` no sale de aquí: le falta E8 y la firma de quien valida."""
    if h.episodios < EPISODIOS_ASOCIACION:
        return "sin-dato", False
    todo = corregido and h.cifra.sin_cero() and h.cifra.valor * signo > 0 and all(x.pasa for x in h.pruebas if x.id != "E7")
    return "asociacion", todo
