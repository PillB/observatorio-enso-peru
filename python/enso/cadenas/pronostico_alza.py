"""Qué alimentos van a costar 5 % más en el puesto esta semana: cuántas de cada 100 veces, al lado de cuántas suele pasar.

No es un modelo nuevo. La probabilidad sale de los cuantiles que ya se sellan y se publican para el puesto (``junta+corrige``, ``pronostico_publica.pasa``); aquí se
mide si sirve, se escoge cuáles vale la pena nombrar y se agrega a lo que se sella cada lunes (``agrega``). Qué contaba como pasar quedó escrito antes del examen, en ``docs/tablero/cadenas/pronostico-alza.md``.

Uso, desde ``python/``. Sin ``examen``, con los lunes de 2022 y 2023; con ``examen``, los de 2024 a 2026, que corre una sola vez quien valida::

    python -m enso.cadenas.pronostico_alza CARPETA [examen]
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple, Optional, Sequence

import numpy as np

from . import pronostico_banco as banco
from .pronostico_consumo import CONSUMO
from .pronostico_cuestiones import corrida, tabla
from .pronostico_notas import BLOQUE, VECES, Ventaja, _bloques, ventaja
from .pronostico_panel import DatosNoSirven, Tabla, Uso
from .pronostico_publica import partida, pasa
from .pronostico_rango import CAMBIOS

REGLA, ULTIMO = f"junta{banco.CORRIGE}", "ultimo-dia"
#: Cuánto más, en %, y por cuántos puntos tiene que pasar de lo usual para que se nombre.
CORTE, MAS = 5, 0.10
#: El freno de la firma: un alimento que se movió más de estas veces la mitad de su rango no lleva pronóstico, y tampoco esto.
FRENO = 1.6
#: La última semana que terminó todavía viene a medias: hasta la de antes se sabe si subió.
SABIDO = 2
EXAMEN, ESTE_ANIO = (date(2024, 1, 22), date(2026, 11, 30)), date(2026, 1, 1)
#: Lo que se pidió antes del examen.
PIDE_BRIER, PIDE_VECES, PIDE_CASOS, PIDE_PUNTOS, TRAMOS = 5, 1.5, 40, 10, (0.0, 0.1, 0.2, 0.3, 0.4, 1.01)


#: Se apaga sola: lo que se le pide en los últimos lunes que ya se saben. Uno que no ve nada lo cumple 15 de cada 100 veces; este, como le fue en 2022 y 2023, 99.
SIGUE, SIGUE_BRIER, SIGUE_VECES = 104, 3, 1.25
#: Lo que respondió quien valida: ``firma`` y ``acierto``, lo que pasó en su examen. Mientras no exista, la lista no sale.
FIRMA = Path(__file__).with_name("pronostico_alza_firma.json")
#: Hasta el martes de la semana que sigue, como lo básico: a más tardar ese día hay otra.
VALE = timedelta(days=8)


class Alzas(NamedTuple):
    """(lunes, alimento). ``subio``: 1 si esa semana costó ``CORTE`` % o más que el último precio conocido, 0 si no, ``nan`` si no se sabe."""

    lunes: list[date]
    alimentos: list[str]
    dice: np.ndarray
    usual: np.ndarray
    subio: np.ndarray
    movido: np.ndarray

    @property
    def nombra(self) -> np.ndarray:
        return (self.dice >= self.usual + MAS - 1e-9) & ~(self.movido > FRENO)

    def solo(self, cuales: np.ndarray) -> Alzas:
        return Alzas([o for o, va in zip(self.lunes, cuales) if va], self.alimentos, *(x[cuales] for x in self[2:]))


def _usual(subio: np.ndarray) -> np.ndarray:
    """De cada lunes, qué parte de los anteriores ya resueltos subió ese alimento. Con ninguno, nada."""
    hay, sube = np.isfinite(subio).cumsum(0), np.nan_to_num(subio).cumsum(0)
    sale = np.full(subio.shape, np.nan)
    hasta = slice(0, max(len(subio) - SABIDO, 0))
    sale[SABIDO:] = np.divide(sube[hasta], hay[hasta], out=np.full(sube[hasta].shape, np.nan), where=hay[hasta] > 0)
    return sale


def _movido(precio: np.ndarray, medio_rango: np.ndarray) -> np.ndarray:
    """Cuántas veces la mitad del rango de una semana cambió el precio, en promedio, en las cuatro últimas (``pronostico_rango.lo_que_se_mueve``, en todos los lunes)."""
    cambio = np.abs(np.diff(np.log(precio), axis=0))
    sale = np.full(precio.shape, np.nan)
    for n in range(CAMBIOS, len(precio)):
        sale[n] = cambio[n - CAMBIOS:n].mean(0) / medio_rango[n]
    return sale


def _precio(t: Tabla, c: banco.Corrida) -> np.ndarray:
    """El último conocido cada lunes. Tiene que ser el de la tabla de donde salieron los pronósticos: con dos versiones de los datos, uno sabría una visita que el otro no, y
    parecería acierto. Lo dice la regla que repite el último precio, que corre con todas."""
    precio = np.array([[partida(t.vista(o), *x)[1] for x in c.pregunta.objetivos] for o in c.origenes])
    repite = c.cuantiles[c.modelos.index(ULTIMO), :, :, 0, list(c.pregunta.niveles).index(0.5)]
    if not np.allclose(precio, repite, rtol=1e-6):
        raise DatosNoSirven("los pronósticos salen de otra versión de los datos que el precio de partida: corra los dos con la misma carpeta")
    return precio


def mira(t: Tabla, c: banco.Corrida, regla: str = REGLA) -> Alzas:
    k, niveles, objetivos, precio = c.modelos.index(regla), list(c.pregunta.niveles), c.pregunta.objetivos, _precio(t, c)
    q = c.cuantiles[k, :, :, 0]
    dice = np.array([[pasa(q[o, a], precio[o, a])[str(CORTE)] for a in range(len(objetivos))] for o in range(len(c.origenes))])
    viene = banco.lo_que_paso(t.verdad(), c.origenes, c.pregunta)[:, :, 0]
    subio = np.where(np.isfinite(viene), viene >= precio * (1 + CORTE / 100), np.nan)
    medio_rango = np.log(q[..., niveles.index(0.9)] / q[..., niveles.index(0.1)]) / 2
    return Alzas(list(c.origenes), [s.split(".")[1] for s, _ in objetivos], dice, _usual(subio), subio, _movido(precio, medio_rango))


# --- Cuánto sirve ----------------------------------------------------------------------------------------------------------

def brier(a: Alzas) -> Ventaja:
    """Cuánto menos falla que decir siempre lo usual."""
    return ventaja(*(np.nanmean((a.subio - x) ** 2, axis=1) for x in (a.dice, a.usual)))


def calibra(a: Alzas) -> list[dict]:
    """Por tramo de lo que dijo: cuántos casos, cuánto dijo y cuánto pasó, de cada 100."""
    hay, salen = np.isfinite(a.subio), []
    for bajo, alto in zip(TRAMOS, TRAMOS[1:]):
        van = hay & (a.dice >= bajo - 1e-9) & (a.dice < alto - 1e-9)
        if van.any():
            salen.append({"desde": round(100 * bajo), "casos": int(van.sum()), "dijo": round(100 * float(a.dice[van].mean()), 1), "paso": round(100 * float(a.subio[van].mean()), 1)})
    return salen


class Lista(NamedTuple):
    """De los que se nombran: cuántos fueron, en cuántos lunes, y de cada 100, cuánto se dijo, cuánto pasó y cuánto suele pasar. ``veces``: cuánto pasó entre lo usual, con su 95 %."""

    casos: int
    lunes: int
    dijo: float
    paso: float
    usual: float
    veces: tuple[float, float, float]


def lista(a: Alzas, semilla: int = 7) -> Optional[Lista]:
    """Nada si no se nombró a nadie, o si los nombrados nunca habían subido: no hay con qué comparar."""
    van = a.nombra & np.isfinite(a.subio)
    suma = np.array([np.where(van, x, 0.0).sum(1) for x in (a.subio, a.usual)])
    if not suma[1].any():
        return None
    sortea = _bloques(len(a.lunes), VECES, BLOQUE, semilla)
    paso, usual = (x[sortea].sum(1) for x in suma)
    veces = np.divide(paso, usual, out=np.full(len(paso), np.nan), where=usual > 0)
    return Lista(int(van.sum()), int(van.any(1).sum()), *(round(100 * float(x[van].mean()), 1) for x in (a.dice, a.subio, a.usual)),
                 (float(suma[0].sum() / suma[1].sum()), *(float(x) for x in np.nanquantile(veces, [0.025, 0.975]))))


def _corto(tramo: dict) -> bool:
    return tramo["casos"] >= PIDE_CASOS and abs(tramo["dijo"] - tramo["paso"]) > PIDE_PUNTOS


def le_falta(a: Alzas) -> list[str]:
    """Qué no cumplió de lo que se pidió antes del examen. Vacía, pasó."""
    b, l, de_ahora = brier(a), lista(a), a.solo(np.array([o >= ESTE_ANIO for o in a.lunes]))
    pide = {f"fallar {PIDE_BRIER} % menos que lo usual, sin el cero": 100 * b.valor >= PIDE_BRIER and b.li95 > 0,
            f"que los nombrados suban {PIDE_VECES} veces lo usual o más, y el intervalo más de una": bool(l) and l.veces[0] >= PIDE_VECES and l.veces[1] > 1,
            f"que en ningún tramo de {PIDE_CASOS} casos o más lo dicho y lo que pasó se aparten más de {PIDE_PUNTOS} puntos": not any(map(_corto, calibra(a))),
            "no fallar más que lo usual en 2026": not de_ahora.lunes or brier(de_ahora).valor >= 0}
    return [que for que, cumple in pide.items() if not cumple]


# --- Cada lunes ------------------------------------------------------------------------------------------------------------

def ya_no_sirve(a: Alzas) -> str:
    """Por qué se apaga hoy, o vacío: con los últimos ``SIGUE`` lunes que ya se saben, como se los habría visto cada lunes."""
    sabidos = a.solo(np.isfinite(a.subio).any(1) & np.isfinite(a.usual).any(1))
    de_ahora = sabidos.solo(np.arange(len(sabidos.lunes)) >= len(sabidos.lunes) - SIGUE)
    if len(de_ahora.lunes) < SIGUE:
        return f"solo hay {len(de_ahora.lunes)} lunes con que ver si todavía sirve"
    gana, l = 100 * brier(de_ahora).valor, lista(de_ahora)
    if gana >= SIGUE_BRIER and l and l.veces[0] >= SIGUE_VECES:
        return ""
    return f"en los últimos {SIGUE} lunes falló {gana:.0f} % menos que lo usual, y los nombrados subieron {l.veces[0] if l else 0:.1f} veces lo usual: ya no alcanza"


def firma_de(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def _mira_hoy(t: Tabla, c: banco.Corrida) -> tuple[str, Optional[Alzas]]:
    """Si no se puede, lo dice y los pronósticos salen igual."""
    if callan := [r for r in (REGLA, ULTIMO) if r not in c.modelos]:
        return f"{callan[0]} no respondió", None
    try:
        a = mira(t, c)
    except DatosNoSirven as exc:
        return str(exc), None
    return ya_no_sirve(a), a


def _su_alza(a: Alzas, alimento: str, firma: dict) -> dict:
    k, lunes = a.alimentos.index(alimento), a.lunes[-1]
    return {"corte": CORTE, "usual": float(f"{a.usual[-1, k]:.6g}"), "destaca": bool(a.nombra[-1, k]), "vale": (lunes + VALE).isoformat(), "acierto": firma["acierto"], "firma": firma["firma"]}


def _la_lleva(p: dict) -> bool:
    """La probabilidad se examinó con esa regla y con su rango de siempre: con otra, o con el ancho de las semanas agitadas, no es la misma cifra."""
    return p["publicable"] and p["modelo"] == REGLA and not p.get("rangoAncho")


def agrega(t: Tabla, c: banco.Corrida, pantalla: list[dict], firma: dict) -> tuple[list[dict], str]:
    """Los pronósticos del puesto con su ``alza`` (``contrato.md``, K23), y por qué hoy no la llevan. Sin firma no la llevan y no hay nada que avisar: todavía no existe.
    La probabilidad es la de ``semanas[0].pasa``."""
    if not firma:
        return pantalla, ""
    motivo, a = _mira_hoy(t, c)
    if motivo:
        return pantalla, motivo
    return [{**p, "alza": _su_alza(a, p["nodo"].split("-", 1)[1], firma)} if _la_lleva(p) else p for p in pantalla], ""


def _dice(nombre: str, a: Alzas) -> None:
    b, l = brier(a), lista(a)
    print(f"{nombre}: {len(a.lunes)} lunes, subió {100 * np.nanmean(a.subio):.0f} de cada 100. Falla {100 * b.valor:+.1f} % menos que lo usual [{100 * b.li95:+.1f}, {100 * b.ls95:+.1f}]")
    if l:
        print(f"  nombrados: {l.casos} en {l.lunes} lunes; dijo {l.dijo}, pasó {l.paso}, lo usual {l.usual}: {l.veces[0]:.1f} veces [{l.veces[1]:.1f}, {l.veces[2]:.1f}]")


def examina(t: Tabla, desde: date, hasta: date, procesos: int = 4) -> Alzas:
    """Corre desde julio de 2021, que da el ancho del rango y lo usual, y deja los lunes que llevan nota."""
    a = mira(t, corrida(t, CONSUMO, desde, hasta, [REGLA], procesos))
    return a.solo(np.array([o >= desde for o in a.lunes]))


def main(argv: Sequence[str]) -> int:
    if len(argv) not in (1, 2) or argv[1:] not in ([], ["examen"]):
        print(__doc__)
        return 2
    desde, hasta = EXAMEN if argv[1:] else (banco.DESDE, banco.ULTIMO_LIBRE)
    a = examina(tabla(Path(argv[0]), CONSUMO, Uso.EXAMEN if argv[1:] else Uso.ELEGIR), desde, hasta)
    _dice("Todos", a)
    for anio in range(desde.year, hasta.year + 1):
        _dice(f"  {anio}", a.solo(np.array([o.year == anio for o in a.lunes])))
    for tramo in calibra(a):
        print(f"  dijo {tramo['desde']} o más: {tramo['casos']} casos, en promedio {tramo['dijo']}, y pasó {tramo['paso']}")
    print("PASA" if not (falta := le_falta(a)) else "NO PASA. Le falta " + "; ".join(falta))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
