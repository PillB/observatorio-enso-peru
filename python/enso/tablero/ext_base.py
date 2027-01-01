"""Piezas comunes de los indicadores externos del tablero: fuentes, indicadores, horas, escalas y lectura.

Un lector (``ext_senamhi``, ``ext_salud``…) recibe un ``Contexto`` y devuelve una ``Lectura``. Si la fuente no responde o
cambió, levanta ``FuenteCaida`` con el motivo: ``externo`` deja entonces sus indicadores en ``sin_dato``. Ningún lector
convierte un hueco en cero: un cero solo sale de una respuesta que se pudo leer y que dice cero.
"""

from __future__ import annotations

import gzip
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional

import httpx

from .. import causas
from ..severity import SCALES
from ..textnorm import level_number

UTC = timezone.utc
LIMA = timezone(timedelta(hours=-5))
#: Peso máximo de una respuesta: una capa que de pronto pesa más es otra cosa (con geometría, sin filtro).
MAX_BYTES = 40_000_000
#: Plazos de un POST: el del envío entero, si el cliente no trae uno, y el de cada espera sin que llegue nada.
ENVIO_S, ESPERA_LECTURA_S = 60, 30
#: Ninguna fuente cuenta algo así de grande. Un «no es menor» también deja fuera al infinito y a lo que no es un número.
TOPE_NUMERO = 1e15


class FuenteCaida(RuntimeError):
    """La fuente no respondió, respondió otra cosa o cambió de formato. El texto es el motivo que ve la persona;
    ``tecnico``, lo que solo le sirve a quien mantiene el robot. Lo que mandó la fuente va en ``tecnico``: escrito en el motivo,
    cualquiera que controle la fuente escribiría en la pantalla. Un carácter suelto que UTF-8 no puede escribir (``\\ud800`` es un
    texto JSON válido) detendría la corrida al guardar la memoria de todas las fuentes: queda como su código."""

    def __init__(self, motivo: str, tecnico: str = ""):
        super().__init__(motivo)
        self.tecnico = tecnico.encode("utf-8", "backslashreplace").decode()


class ListaAtrasada(Exception):
    """La fuente respondió, pero lo último que trae es viejo: sus hechos no se listan como de hoy, y no es una falla de lectura."""

    def __init__(self, hasta: datetime, motivo: str):
        super().__init__(motivo)
        self.hasta = hasta


class EscalaCambiada(FuenteCaida):
    """Un nivel que no está en su escala. No es una fila mala: la fuente cambió, y los demás niveles tampoco valen."""


# --- Horas ---------------------------------------------------------------------------------------------------------------

def iso(d: datetime) -> str:
    return d.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def desde_iso(s) -> datetime:
    """Una hora con zona. Sin zona no se adivina: 5 horas de diferencia cambian el día en Lima."""
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError as exc:
        raise FuenteCaida(f"hora ilegible: {str(s)[:40]!r}") from exc
    if d.tzinfo is None:
        raise FuenteCaida(f"hora sin zona: {str(s)[:40]!r}")
    return d.astimezone(UTC)


def dia_lima(s) -> datetime:
    """El comienzo (00:00 de Lima) de un día ``AAAA-MM-DD`` (el GeoServer le agrega una «Z» que no es una hora)."""
    try:
        d = datetime.strptime(str(s)[:10], "%Y-%m-%d")
    except ValueError as exc:
        raise FuenteCaida(f"fecha ilegible: {str(s)[:40]!r}") from exc
    return d.replace(tzinfo=LIMA).astimezone(UTC)


def horas(a: datetime, b: datetime) -> float:
    return (a - b).total_seconds() / 3600


def reciente(guardada: Optional[dict], cuando: str, ahora: datetime, tope_h: float) -> bool:
    """Si ``guardada[cuando]``, la hora en que se le preguntó a la fuente, tiene menos de ``tope_h`` horas. Entonces no se le
    vuelve a preguntar. Lo guardado sin esa hora, o con una que todavía no llega, se pregunta."""
    hora = (guardada or {}).get(cuando)
    return bool(hora) and 0 <= horas(ahora, desde_iso(hora)) < tope_h


#: Lo que el reloj de una estación puede ir adelantado al de la corrida, que se fija al empezar y dura unos minutos.
ADELANTO = timedelta(minutes=15)


def no_futura(hora: datetime, ahora: datetime) -> datetime:
    """La hora del dato, sin pasar de la de la corrida. Más de 15 minutos adelante no es un reloj: es una hora mal leída."""
    if hora - ahora > ADELANTO:
        raise FuenteCaida(f"trae una hora futura ({iso(hora)}); ¿cambió la zona horaria?")
    return min(hora, ahora)


def numero(v, que: str) -> float:
    """Un número JSON. Un texto («12,22»), un booleano o un hueco no se convierten: la fuente cambió. Un infinito tampoco: el
    documento dejaría de ser JSON y la ingesta lo rechazaría entero, con todas las demás fuentes."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not abs(v) < TOPE_NUMERO:
        raise FuenteCaida(f"{que}: se esperaba un número y llegó otra cosa", str(v)[:40])
    return v


def campo(p: dict, clave: str):
    if clave not in p:
        raise FuenteCaida(f"la capa ya no trae el campo «{clave}»", f"trae {[str(k)[:20] for k in sorted(p)[:8]]}")
    return p[clave]


# --- Escalas -------------------------------------------------------------------------------------------------------------

_COLOR = ("sin peligro", "amarillo", "naranja", "rojo")
_ESTACION = {-1: None, 0: 0, 1: 1, 2: 2, 3: 3}
#: Escala → (nombre, valor de la fuente → rango 0 a 3). La única tabla de traducción: el SENAMHI publica tres escalas
#: distintas con números parecidos (avisos 1 a 4 con 4 = rojo; SONICS 1 a 3 con 3 = rojo; estaciones −1 a 3).
RANGOS: dict[str, tuple[str, dict]] = {
    "aviso": (SCALES["senamhi-niveles"]["label"], {int(k): v[0] for k, v in SCALES["senamhi-niveles"]["levels"].items()}),
    "sonics": ("SENAMHI, SONICS (1 a 3), modelo", {1: 1, 2: 2, 3: 3}),
    "estacion": (SCALES["senamhi-umbral"]["label"], _ESTACION),
}


def _entero(original) -> Optional[int]:
    if isinstance(original, bool):
        return None
    if isinstance(original, int):
        return original
    return level_number(str(original)) if isinstance(original, str) else None


def nivel(escala: str, original) -> dict:
    """El ``nivel`` del contrato. Un valor fuera de la escala levanta ``FuenteCaida``: la escala cambió."""
    nombre, tabla = RANGOS[escala]
    n = _entero(original)
    if n not in tabla:
        raise EscalaCambiada(f"nivel fuera de la escala «{nombre}»: {str(original)[:40]!r}")
    rango = tabla[n]
    texto = "Estación inactiva" if rango is None else f"Nivel {n} ({_COLOR[rango]})"
    if escala == "estacion" and rango is not None:
        texto = "Bajo el umbral" if rango == 0 else f"Umbral {_COLOR[rango]}"
    return {"rango": rango, "texto": texto, "escala": nombre, "original": original}


# --- Lugares -------------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _gaz():
    from ..geo import gazetteer

    return gazetteer()


PERU = {"nivel": "nacional", "codigo": "PE", "nombre": "Perú"}


@lru_cache(maxsize=None)
def _lugar(codigo: str) -> tuple:
    g = _gaz()
    nivel_, tabla = {2: ("departamento", g.deps), 4: ("provincia", g.provs), 6: ("distrito", g.dists)}[len(codigo)]
    return nivel_, codigo, tabla[codigo]["name"]


def ambito(codigo: str) -> dict:
    return dict(PERU) if codigo == "PE" else dict(zip(("nivel", "codigo", "nombre"), _lugar(codigo)))


def departamentos() -> list[str]:
    return sorted(_gaz().deps)


def provincias() -> list[str]:
    return sorted(_gaz().provs)


def distritos() -> list[str]:
    return sorted(_gaz().dists)


@lru_cache(maxsize=None)
def codigo_dep(nombre: str) -> str:
    from ..geo import key

    code = _gaz().dep_by_key.get(key(nombre or ""))
    if code is None:
        raise FuenteCaida("trae un departamento desconocido", repr(str(nombre)[:40]))
    return code


@lru_cache(maxsize=1)
def _distritos_por_nombre() -> dict[tuple, str]:
    from ..geo import key

    g = _gaz()
    return {(c[:2], key(g.provs[c[:4]]["name"]), key(d["name"])): c for c, d in g.dists.items()}


@lru_cache(maxsize=None)
def codigo_distrito(dep: str, provincia: str, distrito: str) -> Optional[str]:
    """El UBIGEO de un distrito por sus tres nombres, o ``None``: con un nombre que no figura no se adivina el vecino."""
    from ..geo import key

    return _distritos_por_nombre().get((dep, key(provincia), key(distrito)))


def codigo_provincia(dep: str, provincia: str, distrito: str) -> str:
    """El código de una provincia por su nombre o, si está mal escrito, por el de su distrito cuando en el departamento hay uno
    solo que se llame así. Si ninguno de los dos alcanza, vacío: no se adivina."""
    from ..geo import key

    suyos = [(p, d, c[:4]) for (de, p, d), c in _distritos_por_nombre().items() if de == dep]
    halladas = {c for p, _, c in suyos if p == key(provincia)} or {c for _, d, c in suyos if d == key(distrito)}
    return halladas.pop() if len(halladas) == 1 else ""


# --- Fuentes, indicadores y lecturas -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Fuente:
    id: str
    institucion: str
    producto: str
    url: str
    licencia: str
    clase: str
    max_horas: float
    dimension: str


@dataclass
class Lectura:
    """Lo que un lector pudo leer. ``avisos``: (código, mensaje) para quien mantiene el robot. ``leida``: ``False`` si la
    fuente es de registro manual y no se le pidió nada."""
    indicadores: list[dict]
    datos_hasta: Optional[datetime]
    censo: Optional[tuple[int, int]] = None
    detalle: Optional[str] = None
    avisos: list[tuple[str, str]] = field(default_factory=list)
    leida: bool = True
    #: De dónde salió esta vez, si la fuente tiene dos páginas: la ficha enlaza esa.
    pagina: Optional[str] = None


def indicador(id_: str, dimension: str, nombre: str, unidad: str, fuente: Fuente, donde: dict, valor, hasta: datetime, *,
              denominador=None, nivel_: Optional[dict] = None, enlace: Optional[str] = None,
              atrasado: Optional[str] = None) -> dict:
    """Un indicador con dato. ``enlace`` solo si difiere de la página de la fuente (``fuentes[].url``): repetirla en cada
    uno sumaba 66 kB a cada documento."""
    return {"id": id_, "dimension": dimension, "nombre": nombre, "unidad": unidad, "fuente": fuente.id, "ambito": donde,
            "valor": valor, "denominador": denominador, "nivel": nivel_, "datosHasta": iso(hasta),
            "estado": "atrasado" if atrasado else "vigente", "motivo": atrasado, "anterior": None,
            "enlace": enlace}


def hueco(id_: str, dimension: str, nombre: str, unidad: str, fuente: Fuente, donde: dict, motivo: str,
          enlace: Optional[str] = None) -> dict:
    return {"id": id_, "dimension": dimension, "nombre": nombre, "unidad": unidad, "fuente": fuente.id, "ambito": donde,
            "valor": None, "denominador": None, "nivel": None, "datosHasta": None, "estado": "sin_dato", "motivo": motivo,
            "anterior": None, "enlace": enlace}


#: Un hecho suelto (un corte, un tramo cortado, una nota) lleva la hora en que empezó y puede seguir abierto semanas: su
#: fuente tiene este plazo. Si la lectura del día falla, no se lista ninguno.
HORAS_HECHO = 400 * 24
#: Un hecho más viejo que ``HORAS_HECHO`` haría rechazar el documento entero, con los avisos de todas las fuentes: queda en un año.
UN_ANIO = timedelta(days=365)


def de_esta_corrida(ctx: "Contexto", clave: str, que: str) -> tuple:
    """Lo que el lector de los conteos dejó hace un momento para el que lista los hechos uno por uno."""
    if clave not in ctx.capas:
        raise FuenteCaida(f"no se pudo leer {que} en esta corrida")
    if isinstance(ctx.capas[clave], ListaAtrasada):
        raise ctx.capas[clave]
    return ctx.capas[clave]


@dataclass
class Contexto:
    """Lo que un lector necesita: la hora, cómo pedir y lo que dejó la corrida anterior (``estado``)."""
    ahora: datetime
    pedir: Callable[[str, str], bytes]
    estado: dict

    capas: dict = field(default_factory=dict)
    #: Fuente → por qué no trajo algo más nuevo (``ext_ritmo.Atraso``), en esta corrida.
    atrasos: dict = field(default_factory=dict)

    def elementos(self, clave: str, url: str) -> list[dict]:
        """Las propiedades de cada elemento de una capa GeoJSON (con su ``_id``). Una capa se pide una vez por corrida."""
        if clave not in self.capas:
            self.capas[clave] = elementos(self.pedir(clave, url), clave)
        return self.capas[clave]


def _json(cuerpo: bytes, clave: str) -> dict:
    if b"<ServiceException" in cuerpo[:2000]:
        raise FuenteCaida("su servidor de mapas respondió un error interno en esta capa")
    try:
        datos = json.loads(cuerpo.decode("utf-8-sig"))
    except ValueError as exc:
        raise FuenteCaida(f"{clave}: respondió algo que no son datos: {cuerpo[:60]!r}") from exc
    return datos if isinstance(datos, dict) else {}


def _con_propiedades(fila) -> bool:
    return isinstance(fila, dict) and isinstance(fila.get("properties"), dict)


def elementos(cuerpo: bytes, clave: str) -> list[dict]:
    """Se rechaza la respuesta entera si no es una colección o si un elemento no se lee: con lo que queda se publicaría
    un nivel parcial. Una lista vacía bien formada es válida; decidir si eso es normal le toca al lector."""
    datos = _json(cuerpo, clave)
    filas, total = datos.get("features"), datos.get("totalFeatures")
    if not isinstance(filas, list) or not all(map(_con_propiedades, filas)):
        raise FuenteCaida(f"{clave}: respondió un JSON que no es la capa esperada")
    if isinstance(total, int) and total != len(filas):
        raise FuenteCaida(f"{clave}: la capa dice {total} elementos y llegaron {len(filas)}")
    return _sin_repetidas([{**f["properties"], "_id": str(f.get("id") or "")} for f in filas], clave)


def _sin_repetidas(filas: list[dict], clave: str) -> list[dict]:
    """Cada elemento una vez, por su identificador: repetido, contaría doble. Dos distintos con el mismo no se eligen."""
    vistos: dict[str, dict] = {}
    for n, p in enumerate(filas):
        if vistos.setdefault(p["_id"] or f"#{n}", p) != p:
            raise FuenteCaida(f"{clave}: dos elementos distintos con el identificador {p['_id']}")
    return list(vistos.values())


#: Hasta esta parte de las filas puede ser ilegible sin que la capa entera deje de valer.
PARTE_ILEGIBLE = 0.05


def fila_a_fila(crudas: list[dict], lee: Callable[[dict], dict], que: str) -> tuple[list[dict], list[tuple[dict, str]]]:
    """(filas leídas, [(cruda, motivo)] de las que no). Un sensor roto no apaga a los demás; si son muchas las que no se
    leen, o cambió la escala de niveles, lo que cambió es la capa."""
    leidas, malas = [], []
    for p in crudas:
        try:
            leidas.append(lee(p))
        except EscalaCambiada:
            if not _sin_nivel(p):
                raise
            malas.append((p, "llegó sin nivel"))
        except FuenteCaida as exc:
            malas.append((p, str(exc)))
    if len(malas) > max(1, len(crudas) * PARTE_ILEGIBLE):
        raise FuenteCaida(f"{que}: no se leen {len(malas)} de {len(crudas)} filas; la primera: {malas[0][1]}")
    return leidas, malas


def _sin_nivel(p: dict) -> bool:
    return p.get("nivel") in (None, "")


def dicho_de(malas: list[tuple[dict, str]], que: str) -> list[tuple[str, str]]:
    return [("tablero-fila-ilegible", f"{que}: {len(malas)} sin leer; la primera: {malas[0][1]}")] if malas else []


def _de_archivo(ruta: Path) -> Optional[bytes]:
    if ruta.exists():
        return ruta.read_bytes()
    comprimido = ruta.with_name(ruta.name + ".gz")
    return gzip.decompress(comprimido.read_bytes()) if comprimido.exists() else None


VACIA = b'{"type":"FeatureCollection","totalFeatures":0,"features":[]}'


def pedir_de(carpeta: Path) -> Callable[[str, str], bytes]:
    """Lee las respuestas archivadas: ``<clave>.json[.gz]`` (o el nombre de la clave si trae extensión). Un número de
    aviso que no está en ``avisos/`` responde vacío, como hace el GeoServer con los que aún no existen."""
    def pedir(clave: str, url: str) -> bytes:
        cuerpo = _de_archivo(carpeta / (clave if "." in clave.rsplit("/", 1)[-1] else f"{clave}.json"))
        if cuerpo is None and clave.startswith("avisos/") and (carpeta / "avisos").is_dir():
            return VACIA
        if cuerpo is None:
            raise FuenteCaida(f"sin respuesta archivada para {clave} (HTTP 404)")
        return cuerpo
    return pedir


def _tecnico(intentos: list[dict]) -> str:
    """El último intento, tal como lo anotó el cliente: «HTTP 403», «ReadTimeout: …», «página de verificación…»."""
    a = intentos[-1] if intentos else {}
    return str(a.get("error") or (f"HTTP {a['status']}" if a.get("status") else a.get("note")) or "sin respuesta")[:160]


#: Lo que el cliente anota en inglés → lo que se le dice a una persona. Lo demás ya está escrito en español.
_EN_CLARO = (("se agotó el tiempo", "no alcanzó el tiempo de nuestra lectura; se vuelve a intentar en la siguiente"),
             ("fallos seguidos", "su servidor falló varias veces seguidas"),
             ("Timeout", "no respondió a tiempo"), ("TooSlow", "su respuesta no terminó de llegar a tiempo"),
             ("ConnectError", "no se pudo conectar con su servidor"), ("Error:", "se cortó la conexión con su servidor"))
_CODIGO = re.compile(r"HTTP \d{3}")


def en_claro(tecnico: str) -> str:
    """Lo que lee una persona. El resto de lo técnico va solo en el registro del robot (``FuenteCaida.tecnico``)."""
    codigo = _CODIGO.match(tecnico)
    return next((claro for marca, claro in _EN_CLARO if marca in tecnico), f"no respondió ({codigo[0]})" if codigo else "no respondió")


def enviar(fetcher, url: str, *, segundos: Optional[float] = None, **pedido) -> httpx.Response:
    """Un POST con los plazos del cliente del observatorio, que solo los aplica a sus GET: el de cada pedido, el de la corrida
    y, si se da, ``segundos``. Sin esto, un servidor que manda un byte por segundo retiene la corrida hasta que CI la mata."""
    ahora = time.monotonic()
    plazos = [fetcher.deadline, *(ahora + s for s in (fetcher.max_seconds, segundos) if s is not None)]
    fin = min((p for p in plazos if p is not None), default=ahora + ENVIO_S)
    if fin <= ahora:
        raise FuenteCaida("se agotó el tiempo de la corrida antes de pedirle")
    trozos = []
    with fetcher.client.stream("POST", url, timeout=min(fin - ahora, ESPERA_LECTURA_S), **pedido) as r:
        for trozo in r.iter_bytes():
            trozos.append(trozo)
            if time.monotonic() > fin:
                raise httpx.ReadTimeout("la respuesta no terminó de llegar a tiempo", request=r.request)
        return httpx.Response(r.status_code, content=b"".join(trozos), request=r.request)


def pedir_en_vivo(fetcher, dialogos: Optional[dict] = None) -> Callable[[str, str], bytes]:
    """Pide a la fuente con el cliente del observatorio (robots.txt, reintentos, páginas de verificación). Un rechazo
    se dice con su causa (``enso.causas``), que nombra a quién le toca: aquí no se insiste ni se cambia de nombre. ``dialogos``: clave → función del cliente y
    la dirección, para lo que no es un solo pedido."""
    from ..fetch import FetchError

    def cuerpo(clave: str, url: str) -> bytes:
        propio = (dialogos or {}).get(clave)
        return propio(fetcher, url) if propio else fetcher.get([url], archive=False).body

    def pedir(clave: str, url: str) -> bytes:
        try:
            respuesta = cuerpo(clave, url)
        except FetchError as exc:
            raise FuenteCaida(en_claro(_tecnico(exc.attempts)), f"{_tecnico(exc.attempts)}. {causas.en_la_corrida(exc.attempts)}") from exc
        except httpx.HTTPError as exc:
            raise FuenteCaida(en_claro(f"{type(exc).__name__}: {exc}"), f"{type(exc).__name__}: {exc}"[:160]) from exc
        if len(respuesta) > MAX_BYTES:
            raise FuenteCaida(f"respondió {len(respuesta)} bytes, más de lo previsto")
        return respuesta
    return pedir
