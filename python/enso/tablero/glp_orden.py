"""Quién lee cada noche la lista de GLP, en qué orden, y qué se hace si dos lecturas no dicen lo mismo (docs/tablero/glp-senal.md).

Primero la computadora del Perú, que lee y cuenta a las 21:00 (``glp_equipo``) y sube sus cuentas en la rama ``data-peru``. GitHub la lee
solo si esas cuentas no llegaron, para que la lista se baje a lo más una vez por día. El cambio no es callado: el documento dice quién
leyó, qué pasó con cada uno y, si al cambiar de lector el mismo día sale distinto, lo dice o esconde la señal.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

from . import glp_diario as diario
from . import glp_equipo as equipo
from . import glp_regla as regla
from .ext_base import desde_iso, iso
from .glp_cuenta import provincias

#: Una lectura del Perú vale para la corrida de esa noche; una de ayer, arrastrada en la copia, no es una lectura de hoy.
ESTA_NOCHE = timedelta(hours=12)
#: Dos lecturas de la misma lista cuentan los mismos grifos. Con más diferencia que esta una de las dos está mal, y no se sabe cuál.
TOLERA = .05
#: El equipo sí recibió la lista y no le creyó: GitHub bajaría lo mismo, y sería la segunda vez en el día.
LA_LISTA_ESTA_MAL = ("formato", "cortado", "atras")


def _iso(dia: int) -> str:
    return date.fromordinal(dia).isoformat()


class Peru(NamedTuple):
    """Lo que dejó esta noche el equipo del Perú. ``cuentas``: lo que contó, si leyó; ``motivo``: por qué no, si lo intentó."""

    cuentas: dict | None = None
    motivo: str | None = None
    en: str | None = None


# --- Lo que trae data-peru ---------------------------------------------------------------------------------------------

def _entrada(carpeta: Path) -> dict | None:
    try:
        entradas = json.loads((carpeta / "index.json").read_text(encoding="utf-8"))["entries"]
        return next((e for e in entradas if e.get("url") == equipo.RESUMEN), None)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _conteo(par: object, minimo: int) -> tuple[int, int]:
    u, s = par
    if type(u) is not int or type(s) is not int or not minimo <= u or not 0 <= s <= u:
        raise ValueError("cuentas que no cuadran")
    return u, s


def _dia(lugares: dict) -> regla.Dia:
    """El día como lo cuenta ``glp_regla``: lo que el total tiene de más es de las provincias que no van por su nombre."""
    *total, callados = lugares["PE"]
    todos, sin = _conteo(total, 0)
    suyos = {k: _conteo(v, regla.MINIMO) for k, v in lugares.items() if k != "PE"}
    resto = todos - sum(u for u, _ in suyos.values()), sin - sum(s for _, s in suyos.values())
    if set(suyos) - set(provincias().values()) or type(callados) is not int or not sin <= callados <= todos:
        raise ValueError("provincias o callados que no cuadran")
    return regla.Dia(suyos | {None: _conteo(resto, 0)}, callados)


def dias_de(cuentas: dict) -> dict[int, regla.Dia]:
    return {date.fromisoformat(d).toordinal(): _dia(lugares) for d, lugares in cuentas["dias"].items()}


def registraron(cuentas: dict) -> dict[int, dict]:
    """Lo que se anota para el año siguiente (``glp_diario``). Enero de 2027 no entra aunque venga: se juzga sin haberlo visto."""
    return {d: c for d, c in ((date.fromisoformat(x).toordinal(), c) for x, c in cuentas["registraron"].items()) if d >= diario.DESDE}


def _cuadran(registraron: object, hasta: str | None) -> bool:
    return diario.bien(registraron) and all(date.fromisoformat(d).isoformat() <= (hasta or "") and set(c) - {diario.TOTAL} <= set(provincias().values())
                                            and sum(c.values()) <= 2 * c[diario.TOTAL] for d, c in registraron.items())


def _leidas(carpeta: Path, e: dict) -> dict:
    if not re.fullmatch(r"files/[0-9a-f]{16}\.json", str(e.get("file"))):
        raise ValueError("sin archivo")
    cuerpo = (carpeta / e["file"]).read_bytes()
    if hashlib.sha256(cuerpo).hexdigest() != e.get("sha256"):
        raise ValueError("otra huella")
    return json.loads(cuerpo)


def _fechas_cuadran(dias: dict[int, regla.Dia], hasta: str | None, desde: str | None) -> bool:
    for dia in filter(None, (hasta, desde)):
        date.fromisoformat(dia)
    if dias:
        return _iso(max(dias)) <= (hasta or "")
    return bool(desde) or not hasta


def _comprueba(c: dict) -> dict:
    """Viene de otro equipo: el esquema, las fechas y cada cuenta tienen que cuadrar. Sin días juzgados dice desde cuándo habrá."""
    if c["schema"] != equipo.ESQUEMA or c["como"] not in ("igual", "entero", "final"):
        raise ValueError("otro esquema")
    if not _fechas_cuadran(dias_de(c), c["hasta"], c["desde"]) or not _cuadran(c["registraron"], c["hasta"]):
        raise ValueError("fechas o cuentas que no cuadran")
    return c


def _intento(e: dict) -> dict:
    """Lo que pasó esta noche: si la copia es de antes (``carried``), lo dice ``last_attempt``."""
    return (e.get("last_attempt") or {}) if e.get("carried") else e


def _peru(carpeta: Path, e: dict, en: str) -> Peru:
    if e.get("carried") or e.get("error"):
        return Peru(None, equipo.motivo_de(e), en)
    try:
        return Peru(_comprueba(_leidas(carpeta, e)), None, en)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return Peru(None, "ilegible", en)


def del_peru(carpeta: Path | None, ahora: datetime) -> Peru:
    """Lo de esta noche. Sin rama, con un kit anterior, con el equipo apagado o con una copia de ayer: nada, y lee GitHub."""
    e = _entrada(carpeta) if carpeta else None
    if e is None:
        return Peru()
    try:
        cuando = desde_iso(_intento(e).get("at") or _intento(e).get("fetched_at"))
    except RuntimeError:  # una hora que no se lee (``ext_base.FuenteCaida``)
        return Peru()
    return _peru(carpeta, e, iso(cuando)) if timedelta(minutes=-10) <= ahora - cuando < ESTA_NOCHE else Peru()


def le_toca_a_github(peru: Peru | None) -> bool:
    """Si OSINERGMIN se negó o mandó una lista mala esta noche, no se le pide otra vez desde otro lado."""
    return peru is None or peru.cuentas is None and peru.motivo not in ("negado", *LA_LISTA_ESTA_MAL)


# --- Dos lecturas de la misma lista ------------------------------------------------------------------------------------

def _resumen(dia: int, cuenta: regla.Dia) -> dict:
    return {"dia": _iso(dia), "habituales": cuenta.pais[0], "posibles": regla.posibles(regla.juzga(cuenta.lugares, cuenta.pais))}


def anota(lecturas: dict | None, lector: str, en: str, motivo: str | None, dias: dict[int, regla.Dia] | None = None) -> dict:
    """{lector: su último intento y lo último que contó}. Lo contado queda aunque después falle: con eso se compara al otro."""
    antes = {"peru": None, "github": None} | (lecturas or {})
    cuenta = _resumen(max(dias), dias[max(dias)]) if dias else (antes[lector] or {}).get("cuenta")
    return antes | {lector: {"en": en, "motivo": motivo, "cuenta": cuenta}}


def compara(lecturas: dict | None, lector: str, dias: dict[int, regla.Dia]) -> dict | None:
    """Con lo último que contó el otro lector, si es de un día que esta lectura también trae. ``None``: dicen lo mismo, o no hay con qué
    comparar. ``provincias`` vacía: ni siquiera contaron los mismos grifos."""
    suyo = ((lecturas or {}).get("github" if lector == "peru" else "peru") or {}).get("cuenta")
    dia = suyo and date.fromisoformat(suyo["dia"]).toordinal()
    if not dia or dia not in dias:
        return None
    mio = _resumen(dia, dias[dia])
    if abs(mio["habituales"] - suyo["habituales"]) > TOLERA * suyo["habituales"]:
        return {"dia": suyo["dia"], "provincias": []}
    distintas = sorted(set(mio["posibles"]) ^ set(suyo["posibles"]))
    return {"dia": suyo["dia"], "provincias": distintas} if distintas else None
