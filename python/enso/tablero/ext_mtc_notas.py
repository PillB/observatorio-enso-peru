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
#: gob.pe corta los resúmenes a unas 150 letras. Uno mucho más largo es otro formato, y podría pasar del peso que acepta la ingesta.
MAX_TEXTO = 600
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
    if len(texto) > MAX_TEXTO:
        raise FuenteCaida(f"una nota trae {que} de {len(texto)} letras")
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
    """«Atico - Ocoña», «Ático–Ocoña» y «entre Atico y Ocoña». Los dos nombres sin guion ni «entre» no bastan: «puentes en Olmos y
    Piura» y «de Olmos a Piura» pueden hablar de las dos ciudades y no del tramo."""
    extremos = [re.escape(p) for p in fold(tramo).split(" - ") if p.strip()]
    return re.compile(rf"\b(?:{extremos[0]} ?- ?|entre {extremos[0]} y ){extremos[-1]}\b") if len(extremos) > 1 else None


def _cerrados(hechos: list[dict]) -> dict[str, tuple[str, dict]]:
    """Tramo → (desde qué día hay un cierre en él, uno de sus hechos). Un cierre sin fecha no descarta ninguna nota. El reporte escribe
    «San Gaban» y «San Gabán»: es el mismo tramo."""
    out: dict[str, tuple[str, dict]] = {}
    for h in hechos:
        if h["familia"] == CERRADA and h["tramo"]:
            clave = fold(h["tramo"])
            out[clave] = min(out.get(clave, ("9999", h)), (h["dia"] or "", h), key=lambda x: x[0])
    return out


def _de_sus_tramos(notas: list[dict], cerrados: dict[str, tuple[str, dict]]) -> list[tuple[dict, dict]]:
    """[(nota, hecho del tramo que nombra)], la más nueva primero. Una nota de antes del cierre habla de otro."""
    out = [(n, h) for tramo, (desde, h) in cerrados.items() if (busca := _nombra(tramo))
           for n in notas if n["dia"] >= desde and busca.search(fold(f"{n['titulo']}. {n['resumen']}"))]
    return sorted(out, key=lambda x: (x[0]["dia"], int(x[0]["id"])), reverse=True)


def _fila(id_: str, nota: dict, hecho: dict, tarde: Optional[str]) -> dict:
    """El título, el resumen y el tramo, cada uno en su línea: así los lee ``notas-mtc.js``. Sin valor ni nivel: no suma en nada."""
    return indicador(id_, "transporte", f"«{nota['titulo']}»\n{nota['resumen']}\nTramo: {hecho['tramo']}", "nota", NOTAS,
                     ambito(hecho["codigo"][:2]) if hecho["codigo"] else dict(PERU), None, dia_lima(nota["dia"]), enlace=nota["url"], atrasado=tarde)


def _junta(ctx: Contexto) -> tuple[list[dict], list, Optional[FuenteCaida]]:
    """(las notas de los últimos 30 días, de hoy y guardadas; las que no se leyeron; por qué falta la lista de hoy). Una nota corregida
    reemplaza a la guardada. Una con fecha de hace años, un error del ministerio, haría rechazar el documento entero."""
    limite = (ctx.ahora - timedelta(days=DIAS_GUARDADA)).astimezone(LIMA).date().isoformat()
    guardadas, nuevas, malas, falta = ctx.estado.get(NOTAS.id, {}), [], [], None
    try:
        nuevas, malas = lee_lista(ctx.pedir("mtc-notas.json", LISTA))
    except FuenteCaida as exc:
        falta = exc
    todas = {**guardadas, **{n["id"]: n for n in nuevas}}
    ctx.estado[NOTAS.id] = {k: todas[k] for k in guardadas if todas[k]["dia"] >= limite}
    return [n for n in todas.values() if n["dia"] >= limite], malas, falta


def _filas(suyas: list[tuple[dict, dict]], tarde: Optional[str]) -> list[dict]:
    """Una nota que nombra dos tramos sale en los dos: la segunda lleva «-2»."""
    veces: dict[str, int] = {}
    filas = []
    for nota, hecho in suyas:
        veces[nota["id"]] = n = veces.get(nota["id"], 0) + 1
        filas.append(_fila(f"via-nota:{nota['id']}" + (f"-{n}" if n > 1 else ""), nota, hecho, tarde))
    return filas


def notas(ctx: Contexto) -> Lectura:
    r, hasta = de_esta_corrida(ctx, "mtc", "el reporte de vías")
    todas, malas, falta = _junta(ctx)
    hoy = ctx.ahora.astimezone(LIMA).date().isoformat()  # con una fecha futura, un error del ministerio, la nota espera a ese día
    suyas = _de_sus_tramos([n for n in todas if n["dia"] <= hoy], _cerrados(r["hechos"]))
    if falta and not suyas:
        raise falta
    ctx.estado[NOTAS.id].update((n["id"], n) for n, _ in suyas)
    tarde = f"No se pudo leer la lista de notas de hoy ({falta}): van las ya leídas" if falta else None
    filas = _filas(suyas, tarde)
    return Lectura(filas, max((desde_iso(i["datosHasta"]) for i in filas), default=hasta), None,
                   tarde or "Notas que nombran un tramo que el reporte sigue dando por cerrado, con su título y su resumen",
                   dicho_de(malas, "notas del MTC") + ([("tablero-fuente-caida", tarde)] if tarde else []))


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(NOTAS, notas)]
