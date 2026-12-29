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

DIAS, TOPE = 3, 15
_AUTORIDAD = (
    r"(?:(?:vice)?ministr[oa] (?:de (?:transportes y comunicaciones|\w+(?: y \w+)?)|\w+)|ministerio de \w+|premier(?: \w+)?|"
    r"president[ae] (?:de la republica|keiko fujimori|fujimori)|(?:keiko )?fujimori|gobierno regional|gobernador(?:a|es)?(?: regional)?|"
    r"alcalde(?:sa)?(?: de (?:(?:san|santa|santo|la|el|los|las|villa|nuev[oa]) )?\w+)?|comando fen|poder ejecutivo|ejecutivo|gobierno|mtc|pcm|mvcs|midagri|minem|mindef"
    r"|provias|sutran|indeci|coer(?: \w+)?|fiscalia|marina|ejercito|fuerzas armadas|ff ?aa|pnp|policia)")
_DICE = (r"(?:report|inform|confirm|alert|adviert|advirti|anunci|afirm|dijo|dice|senal|precis|asegur|elev|lament|estim|ratific|explic|pide)\w*")
_HACE = (r"(?!cerrad[oa]s?\b|restringid[oa]s?\b)(?:declar|decret|emit|oficializ|ampli|prorrog|incluy|dispon|dispus|activ|evacu|rescat|traslad|envi|despl|habilit|instal|cierra|cerr|coordin|lider|viaj|suspend|moviliz"
         r"|atiend|continu|avanz|inici|trabaj|realiz|restring)\w*")
#: Nombrar a una autoridad no es citarla: «56 fallecidos mientras MTC despliega rescate» no es una cifra del MTC. Tiene que ser quien
#: habla («Indeci reporta», «según el COER», «MTC: …»). Para lo que decide, no para una cifra, también vale lo que hace.
_HABLA = (
    re.compile(rf"(?<!\ba )(?<!\bal )(?<!\bcontra )(?<!\bcontra el )\b(?P<quien>{_AUTORIDAD}) {_DICE}\b"),
    re.compile(rf"(?:^|: )(?P<quien>{_AUTORIDAD}):"),
    re.compile(rf"\b(?:segun|{_DICE})(?: (?!(?:al?|contra|que|si|no|muerte|desaparicion)\b)[^\W\d]+)?? (?P<quien>{_AUTORIDAD})\b"))
_DECIDE = (*_HABLA, re.compile(rf"(?<!\ba )(?<!\bal )(?<!\bcontra )(?<!\bcontra el )\b(?P<quien>{_AUTORIDAD}) {_HACE}\b"))
_GENERICAS = ("gobierno", "ejecutivo", "poder ejecutivo")
#: De qué habla: el primero que calza, y en el que la autoridad habla o decide, da el tema.
_DANIO = r"(?:huaicos?|huaycos?|derrumbes?|deslizamientos?|muert[oa]s?|fallecid[oa]s?|cuerpos|desaparecid[oa]s?|damnificad[oa]s?|personas afectadas|vias?|tramos?|viviendas)"
_N = r"\b(?:\d[\d.,]*(?: mil)?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)"
_TEMAS = (
    ("emergencia", _DECIDE, re.compile(r"^(?!.*\b(?:pide|pedira|pidio|gestiona\w*|clama\w*|espera\w*)\b).*\b(?:declar\w+|declaratoria|decret\w+|oficializ\w+|ampli\w+|prorrog\w+)\b.{0,60}\bemergencia\b")),
    ("cifras", _HABLA, re.compile(rf"{_N} (?:la cifra de )?(?:personas )?{_DANIO}\b|\b{_DANIO} (?:\w+ ){{0,2}}?(?:suben?|suman|asciend\w+) (?:a )?\d")),
    ("evacuacion", _DECIDE, re.compile(r"\bevacu\w+ (?!(?:de |del |las? |el )*(?:aguas?|lluvias?|zonas)\b)(?:a|de|por|aere\w+) |\bevacuad[oa]s\b|\bvarad[oa]s\b|\bpuente (?:aereo|maritimo)\b")),
    ("vias", _DECIDE, re.compile(r"\b(?:cierre|cerrad[oa]s?|bloque\w+|interrumpid[oa]s?|restringid[oa]s?|restriccion|no viajar|ruta alterna|puente modular|demorara\w*)\b")),
)
#: Dos emergencias distintas no se tapan una a otra.
_CUAL = re.compile(r"\b(?:electric|sanitari|combustible|hidrocarburo|pesca|aeropuerto|hidric)")
_MISMO = re.compile(r"\b(?:coer|alcalde|gobernador|fujimori|gobierno regional)")
_MUERTOS = re.compile(r"\b(?:muert[oa]s?|fallecid[oa]s?)\b")
#: El titular tiene que nombrar la causa. Con «vías» o «tramos» bastaba, y salían los bloqueos de un paro, un sismo o una obra.
_DE_QUE = re.compile(r"\b(?:hua[iy]cos?|aludes?|derrumbes?|deslizamientos?|desbordes?|inunda\w+|lluvias?|(?:fenomeno )?el nino|fen|quebradas?|sistema electrico|emergencia electrica)\b")
#: Lo que se teme o se aconseja, lo de otro país, lo que pide un tercero y la disputa sobre los hechos.
_NO = re.compile(r"\b(?:podria\w*|preven\w*|riesgos?|peligro|posibles?|eventual|consejos?|recomienda\w*|paros?|huelgas?|manifesta\w+|protestas?|sismos?|terremoto|plantea\w*|no amerita|necesari[oa]s?|que hacer|bonos?|critic\w+|cuestiona\w*|exig\w+|reclama\w*"
                 r"|piden (?!no )|evalua\w*|solicita\w*|congreso|congresistas?|versiones|simulacro|exhort\w+|prepara\w*|culmin\w+|colombia|ecuador|bolivia|chile|argentina|brasil|mexico"
                 r"|venezuela|paraguay|reabre|restablec\w*|rehabilit\w*)\b|\?|\ben vivo\b")


def _lee(titular: str) -> Optional[tuple[str, tuple[int, int]]]:
    """(tema, dónde está la autoridad en el titular), o ``None`` si no cuenta lo que ella dijo o decidió."""
    t = fold(titular).lower()
    if not _DE_QUE.search(t) or _NO.search(t):
        return None
    for nombre, voces, regla in _TEMAS:
        halladas = [m for voz in voces for m in voz.finditer(t)] if regla.search(t) else []
        if halladas:  # una persona o un ministerio antes que «Gobierno»
            return nombre, min(halladas, key=lambda m: (m["quien"] in _GENERICAS, m.start("quien"))).span("quien")
    return None


def tema(titular: str) -> Optional[str]:
    """El tema de lo que dijo una autoridad, o ``None`` si el titular no cuenta eso."""
    leido = _lee(titular)
    return leido and leido[0]


def quien(titular: str) -> str:
    """La autoridad, con las letras del titular. Si quitar las tildes cambió el largo, sale sin ellas."""
    leido, t = _lee(titular), fold(titular).lower()
    if not leido:
        return ""
    dicho = (titular if len(t) == len(titular) else t)[slice(*leido[1])]
    return dicho.capitalize() if dicho.isupper() and len(dicho) > len("MIDAGRI") else dicho[:1].upper() + dicho[1:]


def _donde(titular: str) -> list[str]:
    """Los departamentos que nombra el titular. No los del medio: uno de Huánuco cuenta lo que pasa en Arequipa."""
    from .geo import locate_item

    lugares = (locate_item({"title": titular}) or {}).get("places", [])
    return sorted({str(p["code"])[:2] for p in lugares if p.get("code")})


def _una(nota: dict, que: str) -> dict:
    return {"id": nota["id"], "quien": quien(nota["title"]), "tema": que, "titular": nota["title"], "medio": nota.get("outlet") or "",
            "hora": nota["published"], "url": nota["link"], "departments": _donde(nota["title"])}


def _clave(una: dict) -> tuple:
    """Lo que no se repite: un tema en un lugar; en las cifras, además, de quién; en las emergencias, cuál."""
    cual = _CUAL.search(fold(una["titular"]).lower())
    aparte = {"cifras": _mismo(una["quien"]), "emergencia": cual[0] if cual else ""}
    return una["tema"], tuple(una["departments"]), aparte.get(una["tema"], "")


def _mismo(autoridad: str) -> str:
    """«COER» y «COER Puno», o «Alcalde» y «Alcalde de San Gabán», son la misma en un mismo lugar."""
    dicho = fold(autoridad).lower()
    cargo = _MISMO.search(dicho)
    return cargo[0] if cargo else dicho


def _superada(una: dict, nuevas: list[dict]) -> bool:
    """Un conteo de muertos de más de un día antes que otro del mismo lugar ya no se muestra: con los dos a la vista no se sabe cuál vale."""
    if una["tema"] != "cifras" or not _MUERTOS.search(fold(una["titular"]).lower()):
        return False
    limite = datetime.fromisoformat(una["hora"]) + timedelta(days=1)
    return any(n["tema"] == "cifras" and n["departments"] == una["departments"] and _MUERTOS.search(fold(n["titular"]).lower())
               and datetime.fromisoformat(n["hora"]) > limite for n in nuevas)


def declaraciones(notas: list[dict], ahora: datetime) -> list[dict]:
    """Las más nuevas primero, sin repetir: diez medios cuentan el mismo anuncio. ``notas``: una versión de cada una, la vigente."""
    desde, hasta = (ahora - timedelta(days=DIAS)).isoformat(), ahora.isoformat()
    recientes = [n for n in notas if n.get("region") == "peru" and desde <= (n.get("published") or "") <= hasta]
    out: dict[tuple, dict] = {}
    for nota in sorted(recientes, key=lambda n: n["published"], reverse=True):
        que = tema(nota["title"])
        if que:
            una = _una(nota, que)
            if not _superada(una, list(out.values())):
                out.setdefault(_clave(una), una)
    return list(out.values())[:TOPE]
