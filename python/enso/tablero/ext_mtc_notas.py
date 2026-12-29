"""Lo que el MTC dice en sus notas de un tramo cerrado: cuánto cree que durará el cierre y por dónde ir.

El reporte del centro de emergencias trae el kilómetro y la causa. El plazo y la ruta alterna salen en las notas de prensa del
ministerio: el 27 de diciembre de 2026 una decía «cerrada unos 15 días» y daba la ruta por Nazca, y el reporte de esa noche no.

Una nota sale con su título y su resumen, sin cambiarles nada, si nombra juntos los dos extremos de un tramo que el reporte sigue
dando por cerrado y no es de antes del cierre. El plazo y la ruta no se separan en campos: el resumen viene cortado y la ruta
entera está en la nota, que va enlazada.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Callable, Optional

from ..textnorm import fold
from .ext_base import (HORAS_HECHO, LIMA, PERU, Contexto, Fuente, FuenteCaida, Lectura, ambito, campo, de_esta_corrida, desde_iso, dia_lima, dicho_de, fila_a_fila,
                       indicador)
from .ext_defensoria import MESES
from .ext_mtc import CERRADA, MTC

#: Las nueve últimas notas, unos dos días. Es el formato que gob.pe ofrece de su propia lista, y su robots.txt lo permite.
LISTA = "https://www.gob.pe/institucion/mtc/noticias.json"
PAGINA = "https://www.gob.pe/institucion/mtc/noticias"
NOTAS = Fuente("mtc-notas", "MTC, notas de prensa", "Lo que el MTC dice de los tramos cerrados", PAGINA, MTC.licencia,
               "reporte", HORAS_HECHO, "transporte")
#: Una nota deja la lista en dos días y el cierre puede durar semanas: las que nombraron un tramo cerrado se guardan este tiempo.
DIAS_GUARDADA = 30
_URL = re.compile(re.escape(PAGINA) + r"/(\d+)-[\w-]+")
_FECHA = re.compile(r"(\d{1,2}) de ([a-z]+) de (\d{4})")
_MES = {**{m: n for n, m in enumerate(MESES, 1)}, "septiembre": 9}


def _dia(texto: str) -> str:
    hallado = _FECHA.fullmatch(fold(texto))
    if not hallado or hallado[2] not in _MES:
        raise FuenteCaida(f"una nota trae una fecha que no se lee: {texto[:40]!r}")
    try:
        return date(int(hallado[3]), _MES[hallado[2]], int(hallado[1])).isoformat()
    except ValueError as exc:
        raise FuenteCaida(f"una nota trae una fecha que no existe: {texto[:40]!r}") from exc


def _una_linea(texto: object, que: str) -> str:
    """Media letra (un «surrogate» suelto) no se puede escribir en UTF-8 y tumbaría el envío entero."""
    if not isinstance(texto, str) or re.search("[\ud800-\udfff]", texto):
        raise FuenteCaida(f"una nota trae {que} que no es texto")
    return " ".join(texto.split())


def _nota(cruda: dict) -> dict:
    titulo, url = _una_linea(campo(cruda, "title"), "un título"), _URL.fullmatch(str(campo(cruda, "url")))
    if not titulo or not url:
        raise FuenteCaida("una nota llegó sin título o con otro enlace")
    return {"id": url[1], "titulo": titulo, "resumen": _una_linea(campo(cruda, "description"), "un resumen"), "url": url[0],
            "dia": _dia(str(campo(cruda, "date")))}


def lee_lista(cuerpo: bytes) -> tuple[list[dict], list]:
    """(notas, las que no se pudieron leer). La lista nunca viene vacía: el ministerio publica varias al día."""
    try:
        crudas = json.loads(cuerpo)
    except ValueError as exc:
        raise FuenteCaida("la lista de notas no es JSON") from exc
    if not isinstance(crudas, list) or not crudas or not all(isinstance(x, dict) for x in crudas):
        raise FuenteCaida("la lista de notas llegó vacía o cambió de forma")
    return fila_a_fila(crudas, _nota, "las notas del MTC")


def _nombra(tramo: str) -> Optional[re.Pattern]:
    """«Atico - Ocoña», «Ático–Ocoña» y «entre Atico y Ocoña»: los dos extremos seguidos. Sueltos no bastan: «Olmos» y «Piura»
    salen juntos en notas de otra cosa."""
    extremos = [re.escape(p) for p in fold(tramo).split(" - ") if p.strip()]
    return re.compile(rf"\b{extremos[0]}(?: ?- ?| y | a | hasta ){extremos[-1]}\b") if len(extremos) > 1 else None


def _cerrados(hechos: list[dict]) -> dict[str, tuple[str, dict]]:
    """Tramo → (desde qué día hay un cierre en él, uno de sus hechos). Un cierre sin fecha no descarta ninguna nota."""
    out: dict[str, tuple[str, dict]] = {}
    for h in hechos:
        if h["familia"] == CERRADA and h["tramo"]:
            out[h["tramo"]] = min(out.get(h["tramo"], ("9999", h)), (h["dia"] or "", h), key=lambda x: x[0])
    return out


def _de_sus_tramos(notas: list[dict], cerrados: dict[str, tuple[str, dict]]) -> list[tuple[dict, dict]]:
    """[(nota, hecho del tramo que nombra)], la más nueva primero. Una nota de antes del cierre habla de otro."""
    out = [(n, h) for tramo, (desde, h) in cerrados.items() if (busca := _nombra(tramo))
           for n in notas if n["dia"] >= desde and busca.search(fold(f"{n['titulo']}. {n['resumen']}"))]
    return sorted(out, key=lambda x: (x[0]["dia"], int(x[0]["id"])), reverse=True)


def _fila(id_: str, nota: dict, hecho: dict, tarde: Optional[str]) -> dict:
    """``«título». resumen Tramo: A - B``, siempre igual: así lo lee ``notas-mtc.js``. Sin valor ni nivel: no suma en nada."""
    return indicador(id_, "transporte", f"«{nota['titulo']}». {nota['resumen']} Tramo: {hecho['tramo']}", "nota", NOTAS,
                     ambito(hecho["codigo"][:2]) if hecho["codigo"] else dict(PERU), None, dia_lima(nota["dia"]), enlace=nota["url"], atrasado=tarde)


def _junta(ctx: Contexto) -> tuple[list[dict], list, Optional[str]]:
    """(las notas de hoy y las guardadas, las que no se leyeron, por qué falta la lista de hoy)."""
    limite = (ctx.ahora - timedelta(days=DIAS_GUARDADA)).date().isoformat()
    guardadas = ctx.estado[NOTAS.id] = {k: n for k, n in ctx.estado.get(NOTAS.id, {}).items() if n["dia"] >= limite}
    try:
        nuevas, malas = lee_lista(ctx.pedir("mtc-notas.json", LISTA))
    except FuenteCaida as exc:
        if not guardadas:
            raise
        return list(guardadas.values()), [], f"No se pudo leer la lista de notas de hoy ({exc}): van las ya leídas"
    return list({**guardadas, **{n["id"]: n for n in nuevas}}.values()), malas, None


def notas(ctx: Contexto) -> Lectura:
    r, hasta = de_esta_corrida(ctx, "mtc", "el reporte de vías")
    todas, malas, falta = _junta(ctx)
    hoy = ctx.ahora.astimezone(LIMA).date().isoformat()  # con una fecha futura, un error del ministerio, la nota espera a ese día
    suyas = _de_sus_tramos([n for n in todas if n["dia"] <= hoy], _cerrados(r["hechos"]))
    ctx.estado[NOTAS.id].update((n["id"], n) for n, _ in suyas)
    veces: dict[str, int] = {}
    filas = []
    for nota, hecho in suyas:
        veces[nota["id"]] = n = veces.get(nota["id"], 0) + 1
        filas.append(_fila(f"via-nota:{nota['id']}" + (f"-{n}" if n > 1 else ""), nota, hecho, falta))
    return Lectura(filas, max((desde_iso(i["datosHasta"]) for i in filas), default=hasta), None,
                   falta or "Notas que nombran un tramo que el reporte sigue dando por cerrado, con su título y su resumen",
                   dicho_de(malas, "notas del MTC") + ([("tablero-fuente-caida", falta)] if falta else []))


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(NOTAS, notas)]
