"""Protestas, bloqueos y disturbios nuevos, según las notas diarias de la Defensoría del Pueblo.

El reporte de conflictos (``ext_defensoria``) es mensual y sale tres semanas después: sirve de contexto, no dice qué se
activó hoy. La Defensoría publica además cada intervención el mismo día, con título, fecha y enlace, por la interfaz
pública de su sitio. Aquí se leen los títulos de los últimos siete días.

No es un censo: cuenta notas de la Defensoría sobre hechos ocurridos. Una protesta sin nota no figura, y un cero quiere
decir que no publicó ninguna, no que no las haya. Cómo se midió la regla, en ``docs/tablero/externo.md``.
"""

from __future__ import annotations

import html
import json
import re
from datetime import datetime, timedelta
from typing import Callable, Optional
from urllib.parse import urlencode

from ..textnorm import fold
from .ext_base import (HORAS_HECHO, LIMA, PERU, Contexto, Fuente, FuenteCaida, Lectura, ListaAtrasada, ambito, campo, de_esta_corrida, desde_iso,
                       horas, indicador)

BASE = "https://www.defensoria.gob.pe"
#: Publica unas cinco notas al día. Con cuatro días sin ninguna (un feriado largo) ya no se sabe si hay algo nuevo.
NOTAS = Fuente("defensoria-notas", "Defensoría del Pueblo", "Notas diarias de sus intervenciones", f"{BASE}/noticias/",
               "Información pública (Ley N° 27806)", "reporte", 96, "social")
UNA = Fuente("defensoria-protestas", NOTAS.institucion, "Notas sobre protestas, una por una", NOTAS.url, NOTAS.licencia, "reporte",
             HORAS_HECHO, "social")
DIAS, TOPE = 7, 100
_HECHO = re.compile(r"\b(?:protestas?|paro|paralizacion|huelga|bloqueos?|bloquean|disturbios?|enfrentamientos?|manifestantes"
                    r"|toma de (?:local|carretera|via|instalaciones)|saqueos?)\b")
#: Reuniones para prevenir, lo que ya terminó, el balance del mes («se registraron 192») y los casos de otros años. Una protesta
#: «registrada en Puno», los heridos de un enfrentamiento de hoy, la que pide restablecer un servicio y la que rechaza una prisión
#: preventiva sí cuentan.
_NO = re.compile(r"\b(?:(?<!prision )(?<!detencion )preven\w+|desbloqueo|"
                 r"restablec\w+ (?:del? |el |la )*(?:libre |normal )?(?:transito|transitabilidad|circulacion|pase|paso|vias?|carreteras?|orden|calma|normalidad|clases)|"
                 r"(?:levant|suspend|culmin|finaliz|conclu|depon)\w+ (?:el |la |los |las |su |sus )?(?:medidas? de )?(?:protestas?|paro|paralizacion|huelga|bloqueos?|toma)|"
                 r"(?:protestas?|paro|huelga|bloqueos?) (?:\w+ ){0,4}(?:culmino|finalizo|concluyo)|"
                 r"levantamiento|registr\w+ (?:mas de |cerca de )?\d+|victimas (?:en|de) (?:las )?protestas|a[nñ]os? 20\d\d|aniversario)\b")


#: Pedir que se abra una vía o que termine un paro dice que sigue: «exhorta a restablecer el tránsito», «pide el desbloqueo». «Pide diálogo tras
#: el desbloqueo», no.
_PIDE = re.compile(r"\b(?:pid\w+|exhort\w+|insta\w*|solicit\w+|exig\w+|invoc\w+|demand\w+|llam\w+|urg\w+|recomiend\w+) "
                   r"(?:(?!(?:tras|luego|despues|por|y|e|pero)\b)[^\s.;]+ ){0,6}(?:desbloque\w+|restablec\w+|(?:levant|suspend|culmin|finaliz|conclu|depon)\w+)\b")


def es_protesta(titulo: str) -> bool:
    """¿El título cuenta una protesta, un bloqueo o un disturbio ya ocurrido que no dice haber terminado?"""
    t = fold(titulo).lower()
    return bool(_HECHO.search(t)) and not _NO.search(_PIDE.sub("", t))


def _url(ahora: datetime) -> str:
    # El sitio compara con su propia hora, la de Lima.
    desde = (ahora - timedelta(days=DIAS)).astimezone(LIMA).strftime("%Y-%m-%dT%H:%M:%S")
    return f"{BASE}/wp-json/wp/v2/posts?" + urlencode({"per_page": TOPE, "after": desde, "_fields": "id,date_gmt,link,title"})


def _notas(ctx: Contexto) -> list[dict]:
    try:
        crudas = json.loads(ctx.pedir("defensoria-notas.json", _url(ctx.ahora)))
    except ValueError as exc:
        raise FuenteCaida("sus notas ya no llegan como datos") from exc
    if not isinstance(crudas, list) or not crudas:
        raise FuenteCaida(f"no devolvió ninguna nota de los últimos {DIAS} días")
    # Por identificador: una nota repetida en la respuesta es una sola.
    unicas = {campo(n, "id"): n for n in crudas}
    return [{"id": k, "hora": desde_iso(f"{campo(n, 'date_gmt')}Z"), "enlace": campo(n, "link"),
             "titulo": " ".join(html.unescape(campo(campo(n, "title"), "rendered")).split())} for k, n in unicas.items()]


def _donde(titulo: str) -> dict:
    """El departamento que nombra el título, directamente o por una de sus provincias. Si nombra varios o ninguno, el país."""
    from ..geo import locate_item

    lugares = (locate_item({"title": titulo}) or {}).get("places", [])
    deps = {str(p["code"])[:2] for p in lugares if p.get("code")}
    return ambito(deps.pop()) if len(deps) == 1 else dict(PERU)


def _limpio(titulo: str) -> str:
    return re.sub(r"^(?:la )?defensor[ií]a del pueblo:?\s+(?:interviene ante\s+)?", "", titulo, flags=re.I).strip()


def protestas(ctx: Contexto) -> Lectura:
    notas = _notas(ctx)
    ultima = min(max(n["hora"] for n in notas), ctx.ahora)
    tarde: Optional[str] = None
    if horas(ctx.ahora, ultima) > NOTAS.max_horas:
        tarde = "La Defensoría no publica notas desde hace más de cuatro días"
    suyas = sorted((n for n in notas if es_protesta(n["titulo"])), key=lambda n: n["hora"], reverse=True)
    out = [indicador("protestas:PE", "social", f"Notas de la Defensoría sobre protestas o bloqueos en {DIAS} días", "notas", NOTAS,
                     dict(PERU), len(suyas), ultima, atrasado=tarde)]
    ctx.capas["protestas"] = ListaAtrasada(ultima, tarde) if tarde else (suyas, ultima)
    return Lectura(out, ultima, None, tarde or "Cuenta notas publicadas, no todas las protestas del país")


def _una(n: dict, ahora: datetime) -> dict:
    titulo = _limpio(n["titulo"])
    return indicador(f"protesta:{n['id']}", "social", titulo[:1].upper() + titulo[1:], "nota", UNA, _donde(n["titulo"]), None,
                     min(n["hora"], ahora), enlace=n["enlace"])


def una_por_una(ctx: Contexto) -> Lectura:
    suyas, ultima = de_esta_corrida(ctx, "protestas", "las notas de la Defensoría")
    return Lectura([_una(n, ctx.ahora) for n in suyas], ultima, detalle="La hora es la de la nota, no la del hecho")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(NOTAS, protestas), (UNA, una_por_una)]
