"""Vías cerradas por lluvias, según el boletín diario del COEN (INDECI, con datos del MTC). Un boletín en texto entra; salen los avisos de cada vía.

El boletín cambió de forma dos veces, y de alcance:

* **2020 y 2021**: «Departamento Junín, provincia Chanchamayo, … Tránsito interrumpido.»
* **2023 y 2024**: un título («Vías que se encuentran interrumpidas») y debajo cada vía, que ya no repite su estado.
* **Alcance**: «a nivel nacional» o un solo departamento («Situación de las carreteras en Piura»). De los departamentos que un boletín no miró no se
  sabe nada, así que ahí no se escribe un cero: ``miro`` lo dice.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Iterable, NamedTuple

from .datos_base import Fila, _lugares, codigo, ficha

INTERRUMPIDO, RESTRINGIDO, NORMAL = "interrumpido", "restringido", "normal"
MARCA = r"^[^\w\n(«\"]*"  # la viñeta, sea cual sea su dibujo
NOMBRE = r"[A-ZÁÉÍÓÚÑ][\wáéíóúñÁÉÍÓÚÑ.]*(?:\s+(?:(?:de|del|la|las|los|el|y)\s+)*[A-ZÁÉÍÓÚÑ][\wáéíóúñÁÉÍÓÚÑ.]*){0,4}"
TITULO = re.compile(MARCA + r"(?:Situaci[oó]n|Estado) de (?:las )?(?:v[ií]as|carreteras)([^\n]*)", re.M)
ESTADO = re.compile(MARCA + r"V[ií]as? [^\n]*?((?:interrump|restring)\w+)(?:\s+y\s+(restring)\w+)?([^\n]*)", re.M)
VIA = re.compile(MARCA + r"(?:Departamento(?:\s+de)?\s+(?P<dep>" + NOMBRE + r")\s*[,:.]?\s*)?(?:[Pp]rovincias?|PROVINCIA)\s+(?:y\s+distrito\s+)?(?:de\s+)?"
                 r"(?P<prov>" + NOMBRE + r")", re.M)
OTRO = re.compile(r"^[ \t]*[^\w\s(«\"-]+[ \t]+(?=\w)", re.M)
RUTA = re.compile(r"\bPE\s*-\s*(\d{1,2}(?:\s?[A-Z]{1,2})?)\b")
KM = re.compile(r"Km\.?\s*(\d{1,4})\s*\+\s*\d{1,3}", re.I)
TRANSITO = re.compile(r"tr[aá]nsito\s+(?:\w+\s+){0,3}(interrumpido|restringido|normal)", re.I)


class Aviso(NamedTuple):
    departamento: str
    provincia: str
    estado: str
    ruta: str
    km: int | None


def _estado(texto: str, titulo: str) -> str:
    """Lo que dice la propia vía; si no dice, lo del título. Un título que junta las dos cosas no alcanza: queda vacío."""
    dichos = [e.lower() for e in TRANSITO.findall(texto)]
    return dichos[-1] if dichos else titulo


def _del_titulo(m: re.Match) -> str:
    if m.group(2):
        return ""
    return INTERRUMPIDO if m.group(1).lower().startswith("interrump") else RESTRINGIDO


def _departamentos(texto: str) -> tuple[str, ...]:
    """Los departamentos que nombra un título: «en Amazonas y Junín» → ``("01", "12")``."""
    llano = f"-{ficha(texto)}-"
    return tuple(sorted(c for (dep, prov), c in _lugares().items() if not prov and f"-{dep}-" in llano))


def _corte(texto: str, desde: int, hasta: int) -> str:
    """El párrafo de una vía: termina en la viñeta siguiente, aunque esa viñeta ya no hable de vías."""
    otra = OTRO.search(texto, desde + 5, hasta)
    return texto[desde:otra.start() if otra else hasta]


def _aviso(m: re.Match, parrafo: str, del_titulo: tuple[str, ...], estado: str) -> Aviso | None:
    dep = codigo(m["dep"]) if m["dep"] else (del_titulo[0] if len(del_titulo) == 1 else _dueno(m["prov"], del_titulo))
    km, ruta = KM.search(parrafo), RUTA.search(parrafo)
    if not dep or not (km or ruta or re.search(r"\btramo\b|carretera", parrafo, re.I)):
        return None
    return Aviso(dep, _provincia(dep, m["prov"]), _estado(parrafo, estado), ruta.group(1).replace(" ", "") if ruta else "", int(km.group(1)) if km else None)


def _provincia(dep: str, nombre: str) -> str:
    return next((c for (_, prov), c in _lugares().items() if prov and c[:2] == dep and prov == ficha(nombre)), "")


def _dueno(provincia: str, entre: tuple[str, ...]) -> str:
    """El departamento de una provincia que el boletín nombró sola. Vacío si no se sabe."""
    hay = {c[:2] for (_, prov), c in _lugares().items() if prov and prov == ficha(provincia) and (not entre or c[:2] in entre)}
    return hay.pop() if len(hay) == 1 else ""


def _sucesos(texto: str) -> list[tuple[int, str, re.Match]]:
    hallados = [(m.start(), que, m) for que, patron in (("titulo", TITULO), ("estado", ESTADO), ("via", VIA)) for m in patron.finditer(texto)]
    return sorted(hallados, key=lambda s: s[0])


def avisos(texto: str) -> list[Aviso]:
    """Las vías que nombra un boletín, en su orden. Una que no se pudo ubicar en un departamento no entra."""
    sucesos, salen = _sucesos(texto), []
    del_titulo: tuple[str, ...] = ()
    estado = ""
    for i, (pos, que, m) in enumerate(sucesos):
        if que == "titulo":
            del_titulo, estado = _departamentos(m.group(1)), ""
        elif que == "estado":
            del_titulo, estado = _departamentos(m.group(3)) or del_titulo, _del_titulo(m)
        else:
            hasta = sucesos[i + 1][0] if i + 1 < len(sucesos) else len(texto)
            salen.append(_aviso(m, _corte(texto, pos, hasta), del_titulo, estado))
    return [a for a in salen if a]


def miro(texto: str) -> tuple[str, ...]:
    """Qué departamentos revisó el boletín: ``("PE",)`` si fue el país, los nombrados si fue por partes, vacío si no trae la sección."""
    titulos = [m.group(1) for m in TITULO.finditer(texto)]
    if any("nacional" in t.lower() or "horas" in t.lower() for t in titulos):
        return ("PE",)
    partes = sorted({d for t in titulos for d in _departamentos(t)})
    if partes:
        return tuple(partes)
    return ("PE",) if ESTADO.search(texto) else ()
