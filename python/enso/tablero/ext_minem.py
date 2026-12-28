"""Emergencias de abastecimiento de combustibles y gas declaradas por el MINEM y todavía abiertas.

El MINEM declara en emergencia el suministro cuando los camiones cisterna no pueden llegar o los puertos cierran, y dicta
otra norma cuando termina. Aquí se emparejan las dos, y una ampliación mueve el plazo de la que amplía. Una declaratoria no dice que ya no haya gas: dice que el MINEM
reconoce que el suministro está en riesgo y autoriza a priorizar a los hogares.

No cubre la escasez de un grifo o de una ciudad sin declaratoria (Puerto Maldonado, 16-12-2026): eso solo lo cuentan la
prensa y las notas de OSINERGMIN, y se registra a mano.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Callable, Optional

from ..textnorm import fold
from .ext_base import (HORAS_HECHO, LIMA, PERU, Contexto, Fuente, Lectura, ambito, de_esta_corrida, departamentos,
                       indicador)
from .ext_gobpe import busqueda, entradas, identificador

URL = busqueda("normas", "minem", "emergencia suministro")
PAGINA = "https://www.gob.pe/institucion/minem/normas-legales"
MINEM = Fuente("minem-emergencias", "MINEM", "Emergencias de suministro de combustibles y gas", PAGINA,
               "Información pública (Ley N° 27806)", "reporte", 36, "transporte")
UNA = Fuente("minem-emergencia", MINEM.institucion, "Emergencias de suministro, una por una", PAGINA, MINEM.licencia, "reporte",
             HORAS_HECHO, "transporte")

_PRODUCTOS = (("gas natural", "gas natural"), ("glp", "GLP"), ("gas licuado", "GLP"), ("combustibles", "combustibles"))
_DECLARA = re.compile(r"^declarar en (?:situacion de )?emergencia\b")
_TERMINA = re.compile(r"^disponer la terminacion de la declaratoria de emergencia\b")
_AMPLIA = re.compile(r"^(?:ampliar|prorrogar|extender|disponer la (?:ampliacion|prorroga|extension))\b.*\bemergencia\b")
#: Una norma que parece cambiar una emergencia. Las que solo la citan (activar el racionamiento, calificar un hecho) no.
_CAMBIA = re.compile(r"^(?:declarar en|disponer|modificar|ampliar|prorrogar|extender|precisar|rectificar|suspender|levantar|dejar sin efecto)\b.*\bemergencia\b")
#: Durante cuántos días se avisa de una norma que no se entendió.
DIAS_AVISO = 7
#: Dónde rige una concesión que la norma nombra sin decir sus departamentos. Sur Oeste: D. S. N° 019-2023-EM.
_CONCESION = {"concesion sur oeste": ("04", "18", "23")}
_DIAS = re.compile(r"\((\d{1,3})\) dias")
_HASTA = re.compile(r"\b(?:al|hasta el) (\d{1,2}) de ([a-z]+) (?:de|del) (\d{4})")
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "se[pt]*iembre", "octubre", "noviembre",
          "diciembre")


def _producto(t: str) -> Optional[str]:
    """El primero que nombra la norma: las de gas natural hablan más adelante de otros combustibles."""
    hallados = [(t.find(clave), nombre) for clave, nombre in _PRODUCTOS if clave in t]
    return min(hallados)[1] if hallados else None


def _donde(t: str) -> tuple[str, ...]:
    for frase, codigos in _CONCESION.items():
        if frase in t:
            return codigos
    nombres = {c: fold(ambito(c)["nombre"]).lower() for c in departamentos()}
    return tuple(c for c, n in nombres.items() if re.search(rf"\b{n}\b", t))


def _termino(t: str, desde: datetime) -> Optional[datetime]:
    """Cuándo vence, si la propia norma lo dice. Si no, sigue abierta hasta que otra la termine."""
    if m := _DIAS.search(t):
        return desde + timedelta(days=int(m[1]))
    if m := _HASTA.search(t):
        mes = next((k for k, x in enumerate(_MESES, 1) if re.fullmatch(x, m[2])), None)
        if mes:
            return datetime.combine(date(int(m[3]), mes, int(m[1])), datetime.min.time(), LIMA) + timedelta(days=1)
    return None


def _ampliada(out: dict[tuple, dict], clave: tuple, t: str, hora: datetime) -> Optional[tuple]:
    """Mueve el plazo de la emergencia que amplía y devuelve su clave. Si la norma no dice el lugar, es la única abierta de ese
    producto; si hay varias o ninguna, no se adivina. Los días se suman al plazo anterior."""
    suyas = [clave] if clave in out else [k for k in out if k[0] == clave[0] and not clave[1]]
    if len(suyas) != 1:
        return None
    previa = out[suyas[0]]
    out[suyas[0]] = {**previa, "vence": _termino(t, max(hora, previa["vence"] or hora))}
    return suyas[0]


def _aplica(out: dict[tuple, dict], n: dict) -> bool:
    """Lo que la norma cambia en las emergencias abiertas. ``False`` si parece cambiar una y no se entendió cuál."""
    t = fold(n["texto"]).lower()
    clave = (_producto(t), _donde(t))
    if _TERMINA.search(t):
        out.pop(clave, None)
        return True
    if _AMPLIA.search(t) and _ampliada(out, clave, t, n["hora"]):
        return True
    if clave[0] and (_DECLARA.search(t) or _AMPLIA.search(t) and clave[1]):  # la que amplía puede ser más vieja que la búsqueda
        out[clave] = {**n, "producto": clave[0], "donde": clave[1], "vence": _termino(t, n["hora"])}
        return True
    return not _CAMBIA.search(t) or "electric" in t


def _recorre(normas: list[dict]) -> tuple[dict[tuple, dict], list[dict]]:
    """(las emergencias que quedan, las normas que no se entendieron), de la norma más vieja a la más nueva."""
    out: dict[tuple, dict] = {}
    # Del mismo día, la búsqueda da primero la más nueva.
    dudas = [n for n in sorted(reversed(normas), key=lambda n: n["hora"]) if not _aplica(out, n)]
    return out, dudas


def abiertas(normas: list[dict], ahora: datetime) -> list[dict]:
    """Las declaratorias sin una terminación posterior del mismo producto en el mismo lugar, ni plazo vencido."""
    return sorted((n for n in _recorre(normas)[0].values() if not n["vence"] or n["vence"] > ahora), key=lambda n: n["hora"], reverse=True)


def avisos(normas: list[dict], ahora: datetime) -> list[tuple[str, str]]:
    return [("tablero-fila-ilegible", f"una norma del MINEM sobre una emergencia no se entendió: {n['titulo']}")
            for n in _recorre(normas)[1] if ahora - n["hora"] <= timedelta(days=DIAS_AVISO)]


def emergencias(ctx: Contexto) -> Lectura:
    normas = entradas(ctx, "minem-emergencias.xml", URL, "minem")
    suyas = abiertas(normas, ctx.ahora)
    ctx.capas["minem"] = (suyas,)
    fila = indicador("combustible:PE", "transporte", "Emergencias abiertas de suministro de combustibles o gas", "declaratorias", MINEM,
                     dict(PERU), len(suyas), ctx.ahora)
    return Lectura([fila], ctx.ahora, None, "Cuenta declaratorias del MINEM sin terminar, no grifos sin producto", avisos(normas, ctx.ahora))


def _filas(n: dict, ahora: datetime) -> list[dict]:
    nombre = f"Suministro de {n['producto']} en emergencia, {n['titulo'].rstrip('.')}"
    lugares = [ambito(c) for c in n["donde"]] or [dict(PERU)]
    return [indicador(f"emergencia-suministro:{identificador(n['enlace'])}-{d['codigo']}", "transporte", nombre, "declaratoria", UNA, d, None,
                      min(n["hora"], ahora), enlace=n["enlace"]) for d in lugares]


def una_por_una(ctx: Contexto) -> Lectura:
    (suyas,) = de_esta_corrida(ctx, "minem", "las normas del MINEM")
    return Lectura([f for n in suyas for f in _filas(n, ctx.ahora)], ctx.ahora, detalle="La hora es la de la norma")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(MINEM, emergencias), (UNA, una_por_una)]
