"""Lo que una autoridad dijo o decidió sobre un daño que ya ocurre, según los titulares de los últimos tres días.

Los reportes oficiales tardan o cuentan otra cosa: el 27 de diciembre de 2026 un ministro habló de 47 huaicos entre Atico y Ocoña y el
MTC, que cuenta tramos, no los sumaba en ninguna parte. Aquí no se cuenta ni se confirma nada: se lista quién lo dijo, el
titular, el medio, la hora en que salió la nota y su enlace. Quien lo muestre no puede sumarlo a un conteo oficial.

La regla se midió con titulares que no se usaron para escribirla (``docs/tablero/externo.md``).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Optional

from .textnorm import fold

DIAS, TOPE = 3, 12
#: Quién habla, como lo escribe el titular. Lo dicho «al Gobierno» es un pedido, no una declaración suya.
_QUIEN = re.compile(
    r"(?<!\bal )(?<!\bal poder )\b(?:(?:vice)?ministr[oa] (?:de (?:transportes y comunicaciones|\w+(?: y \w+)?)|\w+)|ministerio de \w+|premier(?: \w+)?|"
    r"president[ae] (?:de la republica|keiko fujimori|fujimori)|(?:keiko )?fujimori|gobierno regional|gobernador(?:a|es)?(?: regional)?|"
    r"alcalde(?:sa)?(?: de (?:(?:san|santa|santo|la|el|los|las|villa|nuev[oa]) )?\w+)?|comando fen|poder ejecutivo|ejecutivo|gobierno|mtc|pcm|mvcs|midagri|minem|mindef|provias|sutran|indeci|coer)\b")
#: De qué habla: el primero que calza da el tema.
_DANIO = r"(?:huaicos?|huaycos?|derrumbes?|deslizamientos?|muert[oa]s?|fallecid[oa]s?|desaparecid[oa]s?|damnificad[oa]s?|vias?|tramos?|viviendas)"
_TEMAS = (
    ("emergencia", re.compile(r"\b(?:declar\w+|decret\w+|oficializ\w+|ampli\w+|prorrog\w+)\b.{0,60}\bemergencia\b")),
    ("cifras", re.compile(rf"\b\d+ (?:personas )?{_DANIO}\b")),
    ("evacuacion", re.compile(r"\bevacu\w+ (?:a|de|por|aere\w+) |\bevacuad[oa]s\b|\bvarad[oa]s\b|\bpuente (?:aereo|maritimo)\b")),
    ("vias", re.compile(r"\b(?:cierre|cerrad[oa]s?|bloque\w+|interrumpid[oa]s?|restringid[oa]s?|no viajar|ruta alterna|puente modular|demorara\w*)\b")),
)
_DE_QUE = re.compile(r"\b(?:hua[iy]cos?|derrumbes?|deslizamientos?|desbordes?|inunda\w+|lluvias?|el nino|fen|panamericana|carreteras?|tramos?|vias?|puentes?"
                     r"|quebradas?|damnificad\w+|sistema electrico|emergencia electrica|agua potable)\b")
#: Lo que se teme o se aconseja, lo de otro país, lo que pide un tercero y la disputa sobre los hechos.
_NO = re.compile(r"\b(?:podria\w*|preven\w*|riesgos?|peligro|posibles?|eventual|consejos?|recomienda\w*|que hacer|bonos?|critic\w+|cuestiona\w*|exig\w+|reclama\w*"
                 r"|piden (?!no )|evalua\w*|solicita\w*|congreso|congresistas?|versiones|simulacro|exhort\w+|prepara\w*|culmin\w+|colombia|ecuador|bolivia|chile|argentina|brasil|mexico"
                 r"|venezuela|paraguay|reabre|restablec\w*|rehabilit\w*)\b|\?|\ben vivo\b")


def tema(titular: str) -> Optional[str]:
    """El tema de lo que dijo una autoridad, o ``None`` si el titular no cuenta eso."""
    t = fold(titular).lower()
    if not _QUIEN.search(t) or not _DE_QUE.search(t) or _NO.search(t):
        return None
    return next((nombre for nombre, regla in _TEMAS if regla.search(t)), None)


def quien(titular: str) -> str:
    """La autoridad, con las letras del titular; una persona o un ministerio antes que «Gobierno». Si quitar las tildes cambió el
    largo, sale sin ellas."""
    t = fold(titular).lower()
    halladas = sorted(_QUIEN.finditer(t), key=lambda m: m[0] in ("gobierno", "ejecutivo", "poder ejecutivo"))
    if not halladas:
        return ""
    dicho = (titular if len(t) == len(titular) else t)[halladas[0].start():halladas[0].end()]
    return dicho.capitalize() if dicho.isupper() and len(dicho) > len("MIDAGRI") else dicho[:1].upper() + dicho[1:]


def _donde(titular: str) -> list[str]:
    """Los departamentos que nombra el titular. No los del medio: uno de Huánuco cuenta lo que pasa en Arequipa."""
    from .geo import locate_item

    lugares = (locate_item({"title": titular}) or {}).get("places", [])
    return sorted({str(p["code"])[:2] for p in lugares if p.get("code")})


def _una(nota: dict, que: str) -> dict:
    return {"id": nota["id"], "quien": quien(nota["title"]), "tema": que, "titular": nota["title"], "medio": nota.get("outlet") or "",
            "hora": nota["published"], "url": nota["link"], "departments": _donde(nota["title"])}


def declaraciones(notas: list[dict], ahora: datetime) -> list[dict]:
    """Las más nuevas primero, una por tema y lugar: diez medios repiten el mismo anuncio."""
    desde, hasta = (ahora - timedelta(days=DIAS)).isoformat(), ahora.isoformat()
    recientes = [n for n in notas if n.get("region") == "peru" and desde <= (n.get("published") or "") <= hasta]
    out: dict[tuple, dict] = {}
    for nota in sorted(recientes, key=lambda n: n["published"], reverse=True):
        que = tema(nota["title"])
        if que:
            una = _una(nota, que)
            out.setdefault((que, tuple(una["departments"])), una)
    return list(out.values())[:TOPE]
