"""Cada cuánto y cómo se renueva «Alimentos»: una pregunta corta por fuente cada 15 minutos, y la lectura entera solo si trae algo nuevo.

Las fuentes publican una vez al día o al mes. Bajar 176 000 filas cada 15 minutos no traería nada más nuevo y cargaría a quien las publica.
Cada fuente da una **marca** barata (la hora en que se renovó, el mes que cubre): si es la de la última lectura, solo se anota que se revisó.

Lo que nunca pasa: que una falla borre lo último bueno, que una fecha retroceda, o que un error salga callado. ``estado.json`` lleva, por
fuente, cuándo se revisó, cuándo se leyó, y si falló, por qué y desde cuándo; la página lo muestra. Sin red aquí: los pedidos entran como
funciones (``tools/alimentos_refresca.py``). Guía: ``docs/tablero/alimentos-periodos.md``."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable, NamedTuple, Optional

import httpx

from .ext_base import FuenteCaida, desde_iso, iso

ESQUEMA = "tablero-alimentos-estado/1"
#: Aunque la marca no cambie, se vuelve a leer: una fuente puede corregir un dato sin mover su fecha.
RELEE = timedelta(hours=24)
#: Lo que se bajó entero y no sirvió no se vuelve a bajar cada 15 minutos si la fuente no cambió su marca.
INSISTE = timedelta(hours=2)
_NO_SIRVIO = ("forma", "retenida")
#: Una lectura con menos de esta parte de lo que había se retiene: es una descarga cortada o un cambio de forma, no una noticia.
MINIMO = 0.8


class Fuente(NamedTuple):
    id: str
    nombre: str
    publica: str  # cada cuánto, como se le dice a quien mira
    marca: Callable[[], str]
    lee: Callable[[], dict]
    hasta: Callable[[dict], str]  # hasta qué día o mes llega; se compara como texto, así que va del año al día
    cuantos: Callable[[dict], int]
    no_baja: Callable[[dict], dict] = lambda d: {}  # qué más no puede retroceder ni faltar: otras fechas, cuántos departamentos


class Falla(Exception):
    """Lo que no se pudo, con su causa: qué hacer depende de ella."""

    def __init__(self, causa: str, detalle: str):
        super().__init__(f"{causa}: {detalle}")
        self.causa, self.detalle = causa, detalle


# --- Por qué falló ------------------------------------------------------------------------------------------------------------

#: causa → (cómo se le dice a quien mira, quién actúa). El orden es el de docs/tablero/alimentos-periodos.md.
CAUSAS = {
    "caida": ("La fuente no responde", "Nadie: se vuelve a intentar en la próxima ronda"),
    "rechaza": ("La fuente rechaza el pedido", "El equipo: probar una vez desde el Perú con el mismo nombre; si también rechaza, parar"),
    "comprobacion": ("La fuente pide comprobar que no es un programa", "El equipo: no se rodea; pedir acceso u otra fuente oficial"),
    "direccion": ("La dirección de la fuente ya no existe", "El equipo: buscar la nueva en la página de la institución"),
    "forma": ("La fuente cambió la forma de sus datos", "El equipo: corregir el lector"),
    "edicion": ("Salió un documento más nuevo y falta copiar su cifra", "El equipo: leerlo y escribir la cifra en alimentos_generales.py"),
    "retenida": ("Lo que llegó no es creíble y se retuvo", "El equipo: mirar la fuente"),
}
_RECHAZOS, _NO_ESTA = (401, 403, 407, 418, 429, 451), (404, 410)
#: Páginas de comprobación que llegan con un 200, y por eso parecen datos.
_COMPROBACION = (b"_incapsula_resource", b"cf-challenge", b"just a moment", b"captcha", b"request unsuccessful")


def _por_codigo(codigo: int) -> str:
    return "rechaza" if codigo in _RECHAZOS else "direccion" if codigo in _NO_ESTA else "caida"


def revisa_respuesta(r: httpx.Response) -> httpx.Response:
    """La respuesta, o la falla con su causa. Una página de comprobación con un 200 no es un dato vacío."""
    if any(m in r.content[:4000].lower() for m in _COMPROBACION):
        raise Falla("comprobacion", f"{r.url.host}, HTTP {r.status_code}")
    if r.status_code != 200:
        raise Falla(_por_codigo(r.status_code), f"{r.url.host}, HTTP {r.status_code}")
    if not r.content.strip():
        raise Falla("caida", f"{r.url.host}: respuesta vacía")
    return r


def de_que(e: Exception) -> Falla:
    if isinstance(e, Falla):
        return e
    if isinstance(e, httpx.HTTPError):
        return Falla("caida", type(e).__name__)
    texto = f"{type(e).__name__}: {e} {getattr(e, 'tecnico', '')}".strip()
    return Falla("forma", texto[:300])


# --- Una fuente ---------------------------------------------------------------------------------------------------------------

def _toca(antes: Optional[dict], marca: str, hay: bool, ahora: datetime) -> bool:
    """¿Hay que leerla entera? Sí si es nueva, si cambió, si la última lectura es de hace un día o si lo guardado se perdió."""
    if not hay or not antes or not antes.get("leido") or antes.get("marca") != marca:
        return True
    return ahora - desde_iso(antes["leido"]) >= RELEE


def _ya_no_sirvio(antes: Optional[dict], marca: str, ahora: datetime) -> Optional[Falla]:
    """La misma falla de antes, si es de lo mismo y hace poco."""
    f = (antes or {}).get("falla") or {}
    if f.get("causa") not in _NO_SIRVIO or f.get("marca") != marca or ahora - desde_iso(f["intento"]) >= INSISTE:
        return None
    return Falla(f["causa"], f["detalle"])


def sin_fecha(doc: Optional[dict]) -> Optional[dict]:
    """El dato sin el día en que se bajó: releer lo mismo no es una novedad."""
    return None if doc is None else {k: v for k, v in doc.items() if k != "extraido"}


def _creible(f: Fuente, nuevo: dict, viejo: Optional[dict]) -> dict:
    if viejo is None:
        return nuevo
    if f.hasta(nuevo) < f.hasta(viejo):
        raise Falla("retenida", f"llega al {f.hasta(nuevo)} y ya se tenía hasta el {f.hasta(viejo)}")
    if f.cuantos(nuevo) < MINIMO * f.cuantos(viejo):
        raise Falla("retenida", f"trae {f.cuantos(nuevo)} datos y antes {f.cuantos(viejo)}")
    ahora = f.no_baja(nuevo)
    if menos := [f"{que}: {ahora[que]}, y ya se tenía {tenia}" for que, tenia in f.no_baja(viejo).items() if ahora[que] < tenia]:
        raise Falla("retenida", "; ".join(menos))
    return nuevo


def _renglon(f: Fuente, antes: dict, **mas) -> dict:
    de_antes = {k: antes.get(k) for k in ("revisado", "leido", "marca", "hasta")}
    return {"id": f.id, "nombre": f.nombre, "publica": f.publica, **de_antes, "falla": None, **mas}


def _con_falla(f: Fuente, antes: dict, falla: Falla, marca: Optional[str], ahora: datetime, repetida: bool) -> dict:
    previa, (que, quien) = antes.get("falla") or {}, CAUSAS[falla.causa]
    desde = previa["desde"] if previa.get("causa") == falla.causa else iso(ahora)
    intento = previa["intento"] if repetida else iso(ahora)
    return _renglon(f, antes, falla={"causa": falla.causa, "que": que, "quien": quien, "detalle": falla.detalle, "desde": desde, "intento": intento, "marca": marca})


#: Lo que un lector puede lanzar cuando la fuente falla o cambia. Un error de este programa (NameError, AttributeError) no está: detiene la corrida.
_DE_LA_FUENTE = (Falla, FuenteCaida, httpx.HTTPError, LookupError, ValueError, TypeError)


def una(f: Fuente, antes: Optional[dict], viejo: Optional[dict], ahora: datetime) -> tuple[dict, Optional[dict], bool]:
    """(su renglón del estado, el dato que vale, si es nuevo). ``revisado`` es la última vez que respondió bien, no la última vez que se intentó."""
    marca, previo = None, antes or {}
    try:
        marca = f.marca()
        if repetida := _ya_no_sirvio(antes, marca, ahora):
            return _con_falla(f, previo, repetida, marca, ahora, True), viejo, False
        if not _toca(antes, marca, viejo is not None, ahora):
            return _renglon(f, previo, revisado=iso(ahora)), viejo, False
        nuevo = _creible(f, f.lee(), viejo)
        renglon = _renglon(f, previo, revisado=iso(ahora), leido=iso(ahora), marca=marca, hasta=f.hasta(nuevo))
        return renglon, nuevo, sin_fecha(nuevo) != sin_fecha(viejo)
    except _DE_LA_FUENTE as e:
        return _con_falla(f, previo, de_que(e), marca, ahora, False), viejo, False


# --- Todas --------------------------------------------------------------------------------------------------------------------

class Ronda(NamedTuple):
    estado: dict
    datos: dict[str, dict]  # id de la fuente → lo último bueno
    nuevos: list[str]

    @property
    def fallas(self) -> list[dict]:
        return [x for x in self.estado["fuentes"] if x["falla"]]


def todas(fuentes: list[Fuente], estado: Optional[dict], datos: dict[str, dict], ahora: datetime) -> Ronda:
    """Una fuente que falla no frena a las otras."""
    antes = {x["id"]: x for x in (estado or {}).get("fuentes", [])}
    salen, quedan, nuevos = [], {}, []
    for f in fuentes:
        renglon, dato, es_nuevo = una(f, antes.get(f.id), datos.get(f.id), ahora)
        salen.append(renglon)
        if dato is not None:
            quedan[f.id] = dato
        nuevos += [f.id] if es_nuevo else []
    return Ronda({"schema": ESQUEMA, "revisado": iso(ahora), "cada": 15, "fuentes": salen}, quedan, nuevos)
