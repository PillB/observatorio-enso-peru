"""De un panel a lo que se puede decir de un vínculo: la cifra con sus rangos, sus pruebas y la palabra, que la pone el programa y no quien lo corre.

Las pruebas y sus cortes son los de ``docs/tablero/cadenas/efectos.md``, sección 5, escritos antes de estimar. Aquí no se firma nada: E8 (2026) la corre quien
valida, y hasta entonces lo más que sale es ``asociacion``, con ``candidato`` en verdadero si todo lo demás pasó.
"""

from __future__ import annotations

import math
from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

from .efectos_azar import Azar, p_valor, vara
from .efectos_lp import PREVIAS, Medida, Panel, de_una_vez, junta, por_semana, respuesta, tramos

EPISODIOS_EFECTO, EPISODIOS_ASOCIACION = 8, 4
#: Preguntas del proyecto cuyo resultado alguien ya abrió: entre todas se corrige. La cuenta la lleva Validación.
HIPOTESIS = 15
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
    grupos = p.grupo[(p.peso > 0).any(0)] if p.grupo.ndim == 1 else p.grupo[p.peso > 0]
    return len(np.unique(grupos)) - 1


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
    if len(e.nombres) > 1:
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


def quieto(r: Rango, efecto: float) -> Optional[bool]:
    """Lo que no debe moverse queda en menos de un tercio del efecto. ``None``, no dice nada: su rango es tan ancho que, moviéndose un tercio, tampoco se vería. Una prueba
    que no puede fallar no cuenta, y quedar quieto en ella no es pasar."""
    se_veria = (r.ls95 - r.li95) / 2 < abs(efecto) / 3
    return abs(r.valor) < abs(efecto) / 3 if se_veria or not r.li95 <= 0 <= r.ls95 else None


def todos(pasan: Sequence[Optional[bool]]) -> Optional[bool]:
    """Uno que falla hace fallar; si ninguno falla y alguno no dice nada, o no hay ninguno, no dice nada."""
    return False if False in pasan else None if None in pasan or not pasan else True


def _dice(r: Rango) -> str:
    return f"{r.valor:.2f} ({r.li95:.2f} a {r.ls95:.2f})"


def coincide(otra: Rango, efecto: float) -> Optional[bool]:
    """Medido de otra manera, también se ve y queda entre la mitad y el doble. Que los rangos se toquen no basta: así pasaba un cero.
    ``None``, no dice nada: incluye el cero, y es tan ancho que con la mitad del efecto también lo incluiría."""
    if otra.li95 <= 0 <= otra.ls95:
        return None if (otra.ls95 - otra.li95) / 2 >= abs(efecto) / 2 else False
    return 0.5 <= otra.valor / efecto <= 2


def confusor(m: Medida, episodios: int) -> float:
    """Qué parte de lo que queda sin explicar, en la causa y en el resultado, tendría que explicar algo escondido para borrar el efecto
    (Cinelli y Hazlett). Cuenta episodios y no filas: con filas saldría casi imposible de borrar."""
    f = abs(m.t) / math.sqrt(max(episodios - 1, 1))
    return 0.5 * (math.sqrt(f ** 4 + 4 * f ** 2) - f ** 2)


class _Cuenta(NamedTuple):
    """Lo que ya se calculó de un encargo, antes de ponerle sus pruebas."""

    principal: Medida
    cifra: Rango
    previas: Rango
    sobresalen: list[int]
    sin_uno: dict[str, float]
    otros: dict[str, Rango]
    placebos: dict[str, Rango]
    p_azar: float


def _pruebas(e: Encargo, c: _Cuenta) -> tuple[Prueba, ...]:
    n, extremos = len(e.episodios), sorted(c.sin_uno.values())
    placebos = "; ".join(f"{k} {_dice(r)}" for k, r in c.placebos.items()) or "no hay con qué probarlo"
    return (
        Prueba("E1", f"{n} episodios separados por 4 semanas o más", n >= EPISODIOS_EFECTO),
        Prueba("E2", f"antes de la causa: {_dice(c.previas)} en promedio; {len(c.sobresalen)} semanas sobresalen", False if c.sobresalen else quieto(c.previas, c.cifra.valor)),
        Prueba("E3", f"lo que no debe moverse: {placebos}", todos([quieto(r, c.cifra.valor) for r in c.placebos.values()])),
        Prueba("E4", f"con la causa de otras campañas sale algo así {100 * c.p_azar:.1f} de cada 100 veces", c.p_azar < 0.05),
        Prueba("E5", f"al quitar cada episodio, año y lugar queda entre {extremos[0]:.2f} y {extremos[-1]:.2f}", not se_apoya_en_uno(c.cifra.valor, c.sin_uno)),
        Prueba("E6", "; ".join(f"{k}: {_dice(r)}" for k, r in c.otros.items()), todos([coincide(r, c.cifra.valor) for r in c.otros.values()])),
        Prueba("E7", f"una causa escondida tendría que explicar {100 * confusor(c.principal, n):.0f} % de lo que queda sin explicar en las dos", None),
    )


def _otros(e: Encargo) -> dict[str, Rango]:
    una_vez = de_una_vez(e.panel, {"una sola regresión": e.medida})
    return {k: rango(m, libres_de(e.panel)) for k, m in una_vez.items()} | {k: rango(mide(q, e.medida), libres_de(q)) for k, q in e.otros.items()}


def examina(e: Encargo, medida: str) -> Hallazgo:
    """``medida``: con qué nombre sale la cifra principal en los sorteos."""
    p, libres = e.panel, libres_de(e.panel)
    partes = respuesta(p)
    principal = junta(partes, e.medida)
    previas = [h for h in PREVIAS if h != p.desde]

    def con_azar(m: Medida, nombre: str) -> Rango:
        return rango(m, libres, {n: vara(e.azar, nombre, 1 - n) for n in (0.80, 0.95)})

    c = _Cuenta(principal, con_azar(principal, medida), con_azar(junta(partes, {h: 1 / len(previas) for h in previas}), "previas"), _sobresalen(partes, e.azar, p.desde),
                sin_uno(e), _otros(e), {k: rango(mide(q, e.medida), libres_de(q)) for k, q in e.placebos.items()}, p_valor(e.azar, medida, principal.t))
    curva = {h: Rango(0.0, 0.0, 0.0, 0.0, 0.0) if h == p.desde else con_azar(m, str(h)) for h, m in por_semana(partes).items()}
    return Hallazgo(c.cifra, curva, c.previas, p_t(principal.t, libres), c.p_azar, _pruebas(e, c), len(e.episodios), c.sin_uno, c.otros, c.placebos)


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
    if not h.cifra.sin_cero():
        return "no-se-ve", False
    todo = corregido and h.cifra.valor * signo > 0 and all(x.pasa for x in h.pruebas if x.id != "E7")
    return "asociacion", todo
