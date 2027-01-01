"""Por qué no nos responde una fuente, con una causa de una lista corta, y quién tiene que hacer algo.

El 30 de diciembre de 2026 se dio por cerrado a OSINERGMIN con un 403 pedido desde un solo lugar y con el nombre de fábrica de ``curl``.
Un rechazo dice poco por sí solo: hay que saber desde dónde se pidió y con qué nombre. Aquí una causa sale de comparar lo que respondió
fuera del Perú con lo que respondió en el Perú, las dos veces con nuestro nombre (``enso.nombre``). Con una sola de las dos mediciones, un
rechazo queda «sin diagnóstico» y se dice cuál falta: así no se cierra una fuente por media prueba.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
from typing import NamedTuple, Optional
from urllib.parse import urlsplit


class Causa(NamedTuple):
    dice: str   # lo que se lee en un aviso
    quien: str  # quién tiene que actuar
    hacer: str


FUERA, NOMBRE, PERMISO, ROBOTS = "fuera-del-peru", "nombre-del-programa", "pide-autorizacion", "comprobacion-de-robots"
FALLA, FORMATO, DIRECCION, SIN = "falla", "cambio-de-formato", "direccion-equivocada", "sin-diagnostico"

#: Las siete causas, y ``SIN``: todavía no se sabe. Las cuatro primeras son un «no» de la fuente; las otras, algo que se arregla o se espera.
CAUSAS = {
    FUERA: Causa("solo responde en el Perú", "el recolector del Perú", "leerla con el recolector del Perú, que la pide cada noche"),
    NOMBRE: Causa("no acepta nuestro programa", "una persona",
                  "no insistir ni cambiar de nombre: buscar otra fuente oficial con la misma medida o pedir acceso"),
    PERMISO: Causa("pide una autorización que no tenemos", "una persona", "pedir acceso a la institución; mientras tanto, usar otra fuente"),
    ROBOTS: Causa("pide comprobar que no somos un robot", "una persona",
                  "no pasar la comprobación: bajar el dato a mano o usar otra fuente oficial"),
    FALLA: Causa("su servidor falló o no terminó de responder", "nadie por ahora",
                 "esperar la siguiente corrida; si sigue así tres días, revisar la fuente"),
    FORMATO: Causa("respondió otra cosa en lugar del dato", "quien mantiene el lector", "abrir la fuente y ajustar el lector"),
    DIRECCION: Causa("su dirección cambió o ya no existe", "quien mantiene el registro",
                     "buscar la dirección nueva en la página de la institución"),
    SIN: Causa("no respondió bien y falta saber por qué", "la próxima medición", "volver a medirla desde los dos lugares antes de darla por perdida"),
}

#: Clase de una respuesta (``reach.classify``) → causa, cuando basta con una medición.
_DE_CLASE = {"challenge": ROBOTS, "empty": FORMATO, "dns": DIRECCION, "http-5xx": FALLA, "tls": FALLA, "timeout": FALLA, "connect": FALLA,
             "robots": NOMBRE}
#: Un 4xx se lee por su código. Los demás son un rechazo: datosabiertos.gob.pe responde 418 a los pedidos de fuera del Perú.
_DE_CODIGO = {401: PERMISO, 407: PERMISO, 404: DIRECCION, 410: DIRECCION, 408: FALLA, 429: FALLA}
#: Un servidor del Perú también calla ante quien no quiere atender: con una sola medición no se sabe si es una falla o un «no».
_CALLA = frozenset(["timeout", "connect", "tls", "dns"])
#: Un «no» a quien pide. Que falle, cambie de formato o no exista es otra cosa.
_NO = frozenset([PERMISO, ROBOTS, NOMBRE])
#: Con dos causas de la misma clase manda la que más dice.
_ORDEN = (PERMISO, ROBOTS, NOMBRE, DIRECCION, FORMATO, FALLA)


def _de_uno(medida: dict) -> str:
    clase = medida.get("class") or "connect"
    if clase == "empty" and medida.get("lleva_a"):  # una página que solo lleva a otra parte (``enso.mudanza``)
        return DIRECCION
    return _DE_CLASE.get(clase) or _DE_CODIGO.get(medida.get("http") or 0, NOMBRE)


def _calla(url: str, medida: dict) -> bool:
    """Un servidor del Perú que no contesta: puede ser una falla o que no atiende a ese lugar."""
    return medida.get("class") in _CALLA and (urlsplit(url).hostname or "").endswith(".pe")


def _firme(medida: dict) -> bool:
    """Un «no» que dice lo mismo en todas partes: el servicio pide autorización, o robots.txt no lo permite."""
    return medida.get("class") == "robots" or _de_uno(medida) == PERMISO


def _dudosa(url: str, medida: dict) -> bool:
    """Con otra medición la causa podría ser el lugar."""
    return _calla(url, medida) or (not _firme(medida) and _de_uno(medida) in _NO)


def _responde(medida: Optional[dict]) -> bool:
    return bool(medida) and medida.get("class") == "ok"


#: Días en que una respuesta buena desde el Perú pesa más que un rechazo de una noche.
_HACE_POCO = timedelta(days=7)


def _abrio_hace_poco(medida: dict) -> bool:
    """Falló, y había respondido desde ahí en los siete días anteriores (``ok_at``, que guarda ``tools.probe_sources``)."""
    try:
        return datetime.fromisoformat(medida["at"]) - datetime.fromisoformat(medida["ok_at"]) <= _HACE_POCO
    except (KeyError, TypeError, ValueError):
        return False


def _solo_en_el_peru(url: str, fuera: dict) -> str:
    """Responde en el Perú y fuera no. Es por el lugar si fuera la rechazan, o si es un servidor peruano que ahí no contesta. Un error de
    su servidor es una falla, y un 404 de algo que en el Perú sí abre no dice nada todavía."""
    if _calla(url, fuera) or _de_uno(fuera) in _NO:
        return FUERA
    return FALLA if _de_uno(fuera) == FALLA else SIN


def _en_ninguno(fuera: dict, peru: dict) -> str:
    """No respondió en ninguno. Cerrarla por su rechazo exige que la rechacen en los dos: si en el Perú solo falló esa noche, la causa es
    esa falla. Una comprobación de robots en el Perú basta, porque ahí es donde la leería el recolector."""
    todas = [_de_uno(fuera), _de_uno(peru)]
    firmes = [c for m, c in zip((fuera, peru), todas) if _firme(m)]
    if firmes:
        return firmes[0]
    if todas[1] not in _NO:
        return min((c for c in todas if c not in _NO), key=_ORDEN.index)
    if _abrio_hace_poco(peru):
        return SIN
    return min(todas, key=_ORDEN.index) if todas[0] in _NO else ROBOTS if todas[1] == ROBOTS else SIN


def diagnostica(url: str, fuera: Optional[dict], peru: Optional[dict]) -> str:
    """La causa, o "" si la fuente responde fuera del Perú. ``fuera`` y ``peru``: la medición de cada lugar, como las guarda
    ``registry/reachability.json`` (``class`` y ``http``), o ``None`` si no se pidió desde ahí."""
    if _responde(fuera):
        return ""
    if fuera and peru:
        return _solo_en_el_peru(url, fuera) if _responde(peru) else _en_ninguno(fuera, peru)
    una = fuera or peru
    return SIN if not una or _responde(una) or _dudosa(url, una) else _de_uno(una)


def falta(fuera: Optional[dict], peru: Optional[dict]) -> str:
    """Desde dónde hay que medirla para salir de ``SIN``."""
    return "otra vez desde los dos lugares" if fuera and peru else "desde el Perú" if fuera else "desde fuera del Perú" if peru else "desde los dos lugares"


# --- Un pedido de la corrida ------------------------------------------------------------------------------------------------

def de_intento(intento: dict) -> dict:
    """Un intento de ``enso.fetch.Fetcher`` como una medición (``class`` y ``http``)."""
    from .reach import classify

    error, estado = str(intento.get("error") or ""), intento.get("status")
    if intento.get("class"):
        clase = intento["class"]
    elif error.startswith("robots.txt no permite") or str(intento.get("note") or "").startswith("robots.txt no permite"):
        clase = "robots"
    elif estado == 200:
        clase = "empty"  # respondió, y el lector no lo aceptó
    else:
        clase = classify(estado, b"", error or "sin respuesta")
    return {"class": clase, "http": estado}


#: Lo que anota ``enso.fetch`` cuando no llegó a pedir: es nuestro tiempo, no la fuente.
_NO_SE_PIDIO = "omitido: se agotó el tiempo"


def _pedidos(intentos: list[dict]) -> list[dict]:
    """Los intentos propios que sí salieron: ni las copias de los recolectores ni lo que se dejó de pedir por tiempo."""
    return [a for a in intentos if a.get("url") and not a.get("channel") and not str(a.get("error") or "").startswith(_NO_SE_PIDIO)]


def de_corrida(intentos: list[dict], peru: Optional[dict] = None, antes: Optional[dict] = None) -> str:
    """La causa de un pedido que falló en la corrida, que sale de GitHub: el último intento propio. ``peru`` y ``antes``: la última
    medición de esa dirección desde el Perú y desde fuera. Si antes respondía fuera, callar hoy no es por el lugar: se cayó o cambió."""
    propios = _pedidos(intentos)
    if not propios:
        return SIN
    hoy = de_intento(propios[-1])
    if _responde(antes) and _de_uno(hoy) in (FALLA, FORMATO, DIRECCION):
        return _de_uno(hoy)
    return diagnostica(propios[-1]["url"], hoy, peru)


@lru_cache(maxsize=1)
def _medido() -> dict:
    from . import registry

    return registry.load_reachability()


def _antes(url: str) -> tuple[Optional[dict], Optional[dict]]:
    """La última medición de esa dirección desde el Perú y desde fuera (``registry/reachability.json``), si las hay."""
    from . import registry

    medida = registry.geoblock(url, _medido())
    return medida["peru"], medida["us"]


def en_la_corrida(intentos: list[dict]) -> str:
    """``explica`` de un pedido que falló en la corrida, con lo que esa misma dirección respondió en el Perú."""
    propios = _pedidos(intentos)
    if not propios:
        return "Causa: no se alcanzó a pedir en esta corrida; se pide en la siguiente."
    peru, fuera = _antes(propios[-1]["url"])
    return explica(de_corrida(intentos, peru, fuera), falta(de_intento(propios[-1]), peru))


def explica(causa: str, que_falta: str = "") -> str:
    """«Causa: … Le toca a …: …», para el final de un aviso."""
    c = CAUSAS[causa]
    hacer = f"medirla {que_falta} antes de darla por perdida" if causa == SIN and que_falta else c.hacer
    return f"Causa: {c.dice} [{causa}]. Le toca a {c.quien}: {hacer}."
