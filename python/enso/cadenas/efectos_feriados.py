"""E11: cuánto menos llega a Lima la semana de un feriado. La pregunta y sus reglas son de Métodos: ``docs/tablero/cadenas/efectos-feriados.md``.

Cada feriado se compara con las semanas **libres** más cercanas, antes y después: sin feriado, y sin feriado en las de al lado. Lo que la gente adelanta o repone no entra en la vara,
y la emergencia, el crecimiento y la temporada, que cambian despacio, se descuentan solos.

Manda el sorteo: feriados falsos puestos en semanas libres. Remuestrear los casos da un rango angosto, porque varios feriados comparten vara.

Uso, desde ``python/``: ``python -m enso.cadenas.efectos_feriados DATOS SALIDA.json``. Deja el vínculo y lo que trae una Navidad. La pregunta se mide hasta 2025: 2026 lo abre
quien valida. Navidad se lee hasta la última que ya terminó.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Mapping, NamedTuple, Optional, Sequence

import numpy as np

from . import crecimiento, origenes
from .efectos import Hallazgo, Prueba, Rango
from .efectos_enlaces import muestra, ultima_semana
from .efectos_lluvia import toneladas
from .efectos_lp import episodios
from .efectos_panel import Calendario, calendario, normal, porcentaje
from .pronostico_panel import lunes_de, semana_de

#: (mes, día) → (clase, desde qué año es feriado en todo el país). Los de siempre llevan 0; los otros, el año de su ley: 31381, 31530, 31822 y 31788.
FIJOS = {(1, 1): ("fin de año", 0), (5, 1): ("1 de mayo", 0), (6, 29): ("29 de junio", 0), (7, 28): ("Fiestas Patrias", 0), (7, 29): ("Fiestas Patrias", 0),
         (8, 30): ("30 de agosto", 0), (10, 8): ("8 de octubre", 0), (11, 1): ("1 de noviembre", 0), (12, 8): ("8 de diciembre", 0), (12, 25): ("fin de año", 0),
         (12, 9): ("9 de diciembre", 2022), (8, 6): ("6 de agosto", 2022), (7, 23): ("23 de julio", 2023), (6, 7): ("7 de junio", 2024)}
SANTA = "Semana Santa"
DOMINGO = 6
CUARENTENA = date(2020, 3, 16), date(2020, 6, 30)
#: La vara: cuántas semanas libres de cada lado, y a cuántas de distancia como mucho.
POR_LADO, LEJOS = 2, 6
#: Cuántos feriados falsos se ponen: los que de verdad quedan separados. Cerca de la mitad se queda sin vara, y por eso el rango del sorteo sale más ancho de lo justo.
FALSOS = 32


# --- Las fechas ------------------------------------------------------------------------------------------------------------

def pascua(anio: int) -> date:
    """El domingo de Pascua (Meeus, Jones y Butcher)."""
    a, (b, c) = anio % 19, divmod(anio, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    x = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * x) // 451
    mes, dia = divmod(h + x - 7 * m + 114, 31)
    return date(anio, mes, dia + 1)


def feriados(anio: int) -> dict[date, str]:
    """Fecha → clase. Sin los «días no laborables», que obligan solo al Estado."""
    santo = pascua(anio)
    return {**{santo - timedelta(days=n): SANTA for n in (3, 2)}, **{date(anio, *d): clase for d, (clase, desde) in FIJOS.items() if anio >= desde}}


def todavia_no(anio: int) -> dict[date, str]:
    """Las fechas que después serían feriado: ese año fueron un día cualquiera."""
    return {date(anio, *d): clase for d, (clase, desde) in FIJOS.items() if anio < desde}


class Semanas(NamedTuple):
    """Una posición por semana de la muestra."""

    #: La clase de su primer feriado de lunes a sábado, o vacío.
    clase: list[str]
    dias: np.ndarray
    #: Con un feriado en domingo y ninguno más. No entra en ningún lado: el domingo también es día de mercado, y pudo llegar menos.
    domingo: np.ndarray
    #: Sin feriado ningún día, y sin feriado de lunes a sábado en la de antes ni en la de después. Fuera de la cuarentena.
    libre: np.ndarray
    cuarentena: np.ndarray
    #: La misma época sin feriado: «antes» de su ley, o «otra Semana Santa», la fecha en que cayó otro año. Solo semanas libres.
    control: list[str]


def _otra_semana_santa(anio: int, anios: Sequence[int]) -> list[date]:
    """Los viernes de este año que corresponden al Viernes Santo de los otros. El suyo también sale, y su semana no es libre."""
    return [date(anio, p.month, p.day) - timedelta(days=2) for p in map(pascua, anios)]


def _controles(primera: int, libre: np.ndarray) -> list[str]:
    anios, sale = range(lunes_de(primera).year, lunes_de(primera + len(libre) - 1).year + 1), [""] * len(libre)
    fechas = [*((d, "antes") for a in anios for d in todavia_no(a) if d.weekday() != DOMINGO), *((d, "otra Semana Santa") for a in anios for d in _otra_semana_santa(a, anios))]
    for s, que in ((semana_de(d) - primera, que) for d, que in fechas):
        if s in range(len(libre)) and libre[s]:
            sale[s] = que
    return sale


def semanas(primera: int, cuantas: int) -> Semanas:
    """Mira también la semana de antes y la de después de la muestra: si traen feriado, la del borde no es libre."""
    anios, largo = range(lunes_de(primera - 1).year, lunes_de(primera + cuantas + 1).year + 1), cuantas + 2
    clase, dias, domingo = [""] * largo, np.zeros(largo), np.zeros(largo, bool)
    for s, es_domingo, c in ((semana_de(d) - primera + 1, d.weekday() == DOMINGO, c) for a in anios for d, c in sorted(feriados(a).items())):
        if s in range(largo):
            domingo[s] |= es_domingo
            dias[s] += not es_domingo
            clase[s] = clase[s] or c * (not es_domingo)
    hay, cuarentena = dias > 0, np.array([CUARENTENA[0] <= lunes_de(primera + s) + timedelta(days=3) <= CUARENTENA[1] for s in range(cuantas)])
    libre = ~(hay[:-2] | hay[1:-1] | hay[2:] | domingo[1:-1] | cuarentena)
    return Semanas(clase[1:-1], dias[1:-1], domingo[1:-1] & ~hay[1:-1], libre, cuarentena, _controles(primera, libre))


# --- La cuenta -------------------------------------------------------------------------------------------------------------

Vara = tuple[list[int], list[int]]


def vara(s: int, libre: np.ndarray) -> Optional[Vara]:
    """Las semanas libres más cercanas de cada lado. Si falta un lado, no hay con qué comparar."""
    antes = [v for v in range(s - 1, max(s - LEJOS, 0) - 1, -1) if libre[v]][:POR_LADO]
    despues = [v for v in range(s + 1, min(s + LEJOS, len(libre) - 1) + 1) if libre[v]][:POR_LADO]
    return (antes, despues) if antes and despues else None


def con_vara(cuales: Sequence[int], libre: np.ndarray) -> dict[int, Vara]:
    return {s: v for s in cuales if (v := vara(s, libre)) is not None}


def cambios(llega: np.ndarray, varas: Mapping[int, Vara], corre: int = 0) -> np.ndarray:
    """(caso, alimento): en % de su vara. ``corre``: la semana de antes (−1) o la de después (1), contra la misma vara."""
    return np.array([100 * llega[s + corre] / ((llega[a].mean(0) + llega[b].mean(0)) / 2) - 100 if 0 <= s + corre < len(llega) else np.full(llega.shape[1], np.nan)
                     for s, (a, b) in varas.items()])


def cifra(de_cada: np.ndarray) -> float:
    """Cada alimento pesa lo mismo, y después cada feriado."""
    return float(np.nanmean(de_cada.mean(1)))


def antes_contra_despues(llega: np.ndarray, varas: Mapping[int, Vara]) -> float:
    """Cuánto más traen las libres de antes que las de después. Si no es casi cero, la vara está torcida."""
    return cifra(np.array([100 * llega[a].mean(0) / llega[b].mean(0) - 100 for a, b in varas.values()]))


def contra_el_mes(llega: np.ndarray, x: Semanas, c: Calendario, cuales: Sequence[int]) -> float:
    """El otro camino: contra lo normal de ese mes en los otros años, sacado de semanas sin feriado ni cuarentena."""
    fuera = (x.dias > 0) | x.cuarentena
    return float(np.nanmean(porcentaje(llega, normal(np.where(fuera[:, None], np.nan, llega), c))[list(cuales)]) - 100)


# --- El sorteo -------------------------------------------------------------------------------------------------------------

def calendario_falso(libre: np.ndarray, rng: np.random.Generator, cuantos: int = FALSOS) -> dict[int, Vara]:
    """Feriados falsos en semanas libres, a 3 semanas o más uno de otro. Ellos y sus vecinas dejan de ser libres, como pasa con los verdaderos."""
    puede, quedan, puestos = libre.copy(), libre.copy(), []
    for s in rng.permutation(np.flatnonzero(libre)):
        if puede[s] and len(puestos) < cuantos:
            puestos.append(int(s))
            puede[max(s - 2, 0):s + 3] = False
            quedan[max(s - 1, 0):s + 2] = False
    return con_vara(puestos, quedan)


def sorteo(llega: np.ndarray, libre: np.ndarray, semilla: int, veces: int, cuantos: int = FALSOS) -> np.ndarray:
    """La cifra con cada calendario falso: lo que sale cuando no hay nada."""
    rng = np.random.default_rng(semilla)
    return np.array([cifra(cambios(llega, calendario_falso(libre, rng, cuantos))) for _ in range(veces)])


def remuestreo(de_cada: np.ndarray, semilla: int, veces: int = 2000) -> np.ndarray:
    casos = de_cada.mean(1)
    return np.random.default_rng(semilla).choice(casos, (veces, len(casos))).mean(1)


def rango(valor: float, falsos: np.ndarray, otra_vez: np.ndarray) -> Rango:
    """El más ancho de los dos, a cada nivel."""
    def lado(nivel: float) -> float:
        bajo, alto = np.quantile(otra_vez, [(1 - nivel) / 2, (1 + nivel) / 2])
        return float(max(np.quantile(np.abs(falsos - falsos.mean()), nivel), valor - bajo, alto - valor))
    return Rango(valor, valor - lado(0.80), valor + lado(0.80), valor - lado(0.95), valor + lado(0.95))


def p_valor(valor: float, falsos: np.ndarray) -> float:
    centro = falsos.mean()
    return float((1 + (np.abs(falsos - centro) >= abs(valor - centro)).sum()) / (1 + len(falsos)))


# --- Las pruebas -----------------------------------------------------------------------------------------------------------

SORTEOS, SORTEOS_CONTROL = 9999, 1999
#: Lo que no debe moverse tiene que quedar en menos de esta parte del efecto.
TERCIO = 1 / 3
PARO = date(2022, 11, 28), date(2023, 2, 28)


class Medido(NamedTuple):
    """``hallazgo``, con la misma forma que los demás, y lo que se publica al lado sin llamarlo probado."""

    hallazgo: Hallazgo
    #: «semana de antes», «semana de después», «las tres juntas», «un día», «dos días», cada clase, cada alimento → %.
    al_lado: dict[str, float]


def _sin_cada_uno(de_cada: np.ndarray, clases: Sequence[str], anios: np.ndarray, alimentos: Sequence[str]) -> dict[str, float]:
    clase = np.array(clases)
    return {**{f"sin {c}": cifra(de_cada[clase != c]) for c in sorted(set(clases))}, **{f"sin {a}": cifra(de_cada[anios != a]) for a in np.unique(anios)},
            **{f"sin {a}": cifra(np.delete(de_cada, j, 1)) for j, a in enumerate(alimentos)}}


def _al_lado(llega: np.ndarray, varas: Mapping[int, Vara], x: Semanas, alimentos: Sequence[str]) -> dict[str, float]:
    de_cada, dias, clase = cambios(llega, varas), x.dias[[*varas]], np.array([x.clase[s] for s in varas])
    antes, despues = (cifra(cambios(llega, varas, k)) for k in (-1, 1))
    return {"semana de antes": antes, "semana de después": despues, "las tres juntas": antes + cifra(de_cada) + despues, "un día": cifra(de_cada[dias == 1]), "dos días": cifra(de_cada[dias > 1]),
            **{c: cifra(de_cada[clase == c]) for c in sorted(set(clase.tolist()))}, **{a: float(de_cada[:, j].mean()) for j, a in enumerate(alimentos)}}


def _varas(x: Semanas) -> tuple[dict[int, Vara], dict[int, Vara]]:
    """Las de los feriados, sin la cuarentena, y las de las semanas de control."""
    de_feriado, de_control = np.flatnonzero((x.dias > 0) & ~x.cuarentena), np.flatnonzero(np.array(x.control) != "")
    return con_vara(de_feriado.tolist(), x.libre), con_vara(de_control.tolist(), x.libre)


def _sin_el_paro(de_cada: np.ndarray, lunes: Sequence[date]) -> float:
    return cifra(de_cada[[not PARO[0] <= d <= PARO[1] for d in lunes]])


def _dentro(valor: float, r: Rango) -> bool:
    return r.li95 <= valor <= r.ls95


def mide(llega: np.ndarray, primera: int, alimentos: Sequence[str], veces: int = SORTEOS) -> Medido:
    """``llega``: (semana, alimento), en toneladas, desde la semana ``primera``."""
    x, c = semanas(primera, len(llega)), calendario(primera, len(llega))
    varas, de_control_ = _varas(x)
    de_cada, falsos, de_control = cambios(llega, varas), sorteo(llega, x.libre, 1, veces), cambios(llega, de_control_)
    valor = cifra(de_cada)
    sale, control = rango(valor, falsos, remuestreo(de_cada, 1)), cifra(de_control)
    r_control = rango(control, sorteo(llega, x.libre, 2, min(veces, SORTEOS_CONTROL), len(de_control)), remuestreo(de_control, 2))
    torcida, mes = antes_contra_despues(llega, varas), contra_el_mes(llega, x, c, [*varas])
    sin = _sin_cada_uno(de_cada, [x.clase[s] for s in varas], c.anio[[*varas]], alimentos)
    sin_paro = _sin_el_paro(de_cada, [lunes_de(primera + s) for s in varas])
    casos, p = len(episodios(np.isin(np.arange(len(llega)), [*varas]))), p_valor(valor, falsos)
    hechas = (
        Prueba("E1", f"{casos} feriados separados por 4 semanas o más", casos >= 8),
        Prueba("E2", f"las semanas libres de antes contra las de después: {torcida:.1f} %", abs(torcida) < TERCIO * abs(valor)),
        Prueba("E3", f"la misma época sin feriado, {len(de_control)} semanas: {control:.1f} % ({r_control.li95:.1f} a {r_control.ls95:.1f})", abs(control) < TERCIO * abs(valor) and not _dentro(valor, r_control)),
        Prueba("E4", f"{len(falsos)} calendarios falsos dan algo así {100 * p:.2f} de cada 100 veces", 2 * p < 0.05),
        Prueba("E5", f"sin cada clase de feriado, cada año y cada alimento queda entre {min(sin.values()):.1f} y {max(sin.values()):.1f}", all(v * valor > 0 for v in sin.values())),
        Prueba("E6", f"contra lo normal del mes: {mes:.1f} %", _dentro(mes, sale)),
        Prueba("E7", f"sin el paro de noviembre de 2022 a febrero de 2023: {sin_paro:.1f} %", _dentro(sin_paro, sale)))
    punto = {k: Rango(*[cifra(cambios(llega, varas, k))] * 5) for k in (-1, 1)}
    return Medido(Hallazgo(sale, {**punto, 0: sale}, Rango(*[torcida] * 5), float("nan"), p, hechas, casos, sin, {"contra lo normal del mes": Rango(*[mes] * 5)}, {"misma época sin feriado": r_control}),
                  _al_lado(llega, varas, x, alimentos))


# --- Navidad ---------------------------------------------------------------------------------------------------------------

def navidades(llega: np.ndarray, primera: int, anios: Sequence[int]) -> dict[int, np.ndarray]:
    """Año → % de las dos semanas libres **de antes**: las de después de 2026 ya tienen la emergencia. Por alimento y, al final, los cinco juntos en toneladas.
    Solo las que caen de lunes a sábado. Describe una semana; no dice por qué."""
    x, junto, sale = semanas(primera, len(llega)), np.column_stack([llega, llega.sum(1)]), {}
    for a in anios:
        s, antes = semana_de(date(a, 12, 25)) - primera, []
        if date(a, 12, 25).weekday() != DOMINGO:
            antes = [v for v in range(s - 1, max(s - LEJOS, 0) - 1, -1) if x.libre[v]][:POR_LADO]
        if len(antes) == POR_LADO:
            sale[a] = 100 * junto[s] / junto[antes].mean(0) - 100
    return sale


NOMBRES = {"papa": "papa", "cebolla": "cebolla", "limon": "limón", "tomate": "tomate", "zanahoria": "zanahoria"}
CINCO = "los cinco"
DOCUMENTO = "docs/tablero/cadenas/efectos-feriados.md"
#: Cuánto corrige la fuente unas toneladas hasta cuatro semanas después (Validación). Con menos margen que esto no se dice que una Navidad fue la menor.
CORRIGE = 0.03


class EnNavidad(NamedTuple):
    """De un alimento: lo que llegó esta Navidad, lo usual en Navidad como lo calcula la pantalla, y lo que menos llegó en las anteriores."""

    llego: float
    usual: float
    menor: float

    def menos(self) -> int:
        return round(100 - 100 * self.llego / self.usual)


def en_navidad(llega: np.ndarray, primera: int, anios: Sequence[int], crece: Mapping[date, float]) -> dict[str, EnNavidad]:
    """``anios``: las Navidades terminadas. Aquí entran todas, también la que cayó domingo: lo usual de la pantalla las junta."""
    de = [lunes_de(semana_de(date(a, 12, 25))) for a in anios]
    semanas_ = {lunes_de(primera + s) for s in range(len(llega))}
    return {nombre: EnNavidad(hay[de[-1]], usual, min(hay[d] for d in de[:-1])) for j, nombre in enumerate(NOMBRES.values())
            if (hay := {lunes_de(primera + s): float(v) for s, v in enumerate(llega[:, j])}) and (usual := origenes.usual(hay, de[-1], semanas_, crece[de[-1]]))}


def frase_de_navidad(de: Mapping[str, EnNavidad], desde: int, anio: int) -> str:
    """La que firmó Validación, con las cifras del día. Dice el año: se lee también en enero. Un alimento se nombra si en ninguna Navidad llegó claramente menos: el 25 % de la cebolla salía de un solo año.
    Sin ninguno que sea el menor con margen, no hay frase firmada y sale vacía."""
    faltan = sorted((x for x in de.items() if x[1].llego < x[1].menor * (1 + CORRIGE) and x[1].menos() > 0), key=lambda x: -x[1].menos())
    menores = [x for x in faltan if x[1].llego < x[1].menor * (1 - CORRIGE)]
    if not menores:
        return ""
    primero, cuanto = menores[0]
    return " ".join([f"En Navidad siempre llega menos. En la de {anio} faltó además {primero}: {cuanto.menos()} % menos que en otras Navidades, y la menor cantidad desde {desde}.",
                     *(f"De {n} llegó {x.menos()} % menos." for n, x in faltan if n != primero)])


def se_ve_hasta(anio: int) -> date:
    """El último domingo en que la semana de Navidad sigue entre las cuatro que junta la pantalla (``origenes.VENTANAS``). Después la frase sobra."""
    return lunes_de(semana_de(date(anio, 12, 25))) + timedelta(days=7 * origenes.VENTANAS[0] - 1)


# --- Lo que se entrega -----------------------------------------------------------------------------------------------------


def _rango(r: Rango) -> dict:
    return {k: round(v, 1) + 0.0 for k, v in r._asdict().items()}


def _frase(m: Medido, peor: int) -> str:
    """El promedio junta dos cosas distintas, y dicho solo se leería «los feriados no bajan nada»: fin de año va siempre al lado."""
    fin, demas = (f"{round(v) + 0:+d} %".replace("-", "−").replace("+0", "0") for v in (m.al_lado["fin de año"], m.hallazgo.sin_uno["sin fin de año"]))
    return (f"En promedio no se ve que un feriado cambie lo que llega a Lima en la semana: si hay una caída, lo más probable es que sea de menos de {peor} %. "
            f"Ese promedio junta fin de año ({fin}) y todos los demás ({demas})")


def vinculo(m: Medido) -> dict:
    """Con la misma forma que los de ``efectos.json``. Si algún día se viera, su frase la escribe quien lo revise."""
    h, no_se_ve = m.hallazgo, not m.hallazgo.cifra.sin_cero()
    peor = math.ceil(round(abs(h.cifra.li95), 1))
    return {"id": "feriado>abasto-cinco", "de": "feriado", "a": "abasto-cinco", "signo": -1, "evidencia": "no-se-ve" if no_se_ve else "asociacion",
            "frase": _frase(m, peor) if no_se_ve else "",
            "efecto": {**_rango(h.cifra), "por": "una semana con feriado de lunes a sábado", "unidad": "% de las semanas libres de alrededor"}, "episodios": h.episodios, "rezago": {"dias": 0},
            "curva": [{"semana": s, **_rango(r)} for s, r in sorted(h.curva.items()) if s >= 0], "pruebas": [x._asdict() for x in h.pruebas], "comoMucho": peor, "juntos": list(NOMBRES),
            "alLado": {k: round(v, 1) + 0.0 for k, v in m.al_lado.items()}, "documento": DOCUMENTO}


def navidad(por_anio: Mapping[int, np.ndarray]) -> dict:
    """La última Navidad contra todas las anteriores que se pueden comparar: cuánto menos llegó que en las dos semanas libres de antes."""
    ultima, antes = max(por_anio), np.array([v for a, v in sorted(por_anio.items()) if a != max(por_anio)])
    return {"anio": ultima, "anteriores": sorted(set(por_anio) - {ultima}), "contra": "las dos semanas sin feriado más cercanas de antes, en % de sus toneladas",
            "de": {nombre: {"ahora": round(float(por_anio[ultima][j]), 1), "medio": round(float(np.median(antes[:, j])), 1), "menor": round(float(antes[:, j].min()), 1),
                            "mayor": round(float(antes[:, j].max()), 1), "menosQueTodas": bool(por_anio[ultima][j] < antes[:, j].min())} for j, nombre in enumerate([*NOMBRES.values(), CINCO])}}


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    datos, salida = (Path(x) for x in argv)
    m, hoy = muestra(), muestra(hasta=ultima_semana(datos))
    anios = range(lunes_de(hoy.primera).year, lunes_de(hoy.primera + hoy.semanas - 1).year + 1)
    terminadas = [a for a in anios if semana_de(date(a, 12, 25)) < hoy.primera + hoy.semanas]
    llega = toneladas(datos, list(NOMBRES), hoy)
    de = en_navidad(llega, hoy.primera, terminadas, crecimiento.carga(datos))
    doc = {"enlace": vinculo(mide(toneladas(datos, list(NOMBRES), m), m.primera, list(NOMBRES))), "navidad": navidad(navidades(llega, hoy.primera, terminadas)),
           "frase": frase_de_navidad(de, terminadas[0], terminadas[-1]), "hasta": se_ve_hasta(terminadas[-1]).isoformat(), "contraNavidades": {n: {**{k: round(v) for k, v in x._asdict().items()}, "menos": x.menos()} for n, x in de.items()}}
    salida.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(doc["frase"], doc["enlace"]["frase"], doc["enlace"]["efecto"], *doc["navidad"]["de"].items(), sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
