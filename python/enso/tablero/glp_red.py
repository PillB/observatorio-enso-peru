"""Pide a OSINERGMIN la lista de precios de GLP, una vez al día y sin insistir.

La lista de un año pesa 1,2 GB. El primer pedido es de 64 KB y ya dice casi todo: si no cambió (304), si se puede pedir solo el
final (206) o si el servidor manda el archivo entero (200): en ese caso se sigue leyendo esa misma respuesta y no se pide otra.
Con el final alcanza, porque la regla mira 28 días atrás. Una negativa (401, 403, 429) se respeta: no se prueba con otro nombre,
otra dirección ni una copia.
"""

from __future__ import annotations

import re
import time
from contextlib import contextmanager
from typing import Callable, Iterator, NamedTuple
from urllib.parse import urljoin, urlsplit

import httpx

from ..fetch import ssl_context
from ..nombre import UA
from ..reach import PUBLIC_PERU_GAP_S
from ..red_publica import only_public
from .glp_cuenta import ArchivoVacio, Lector, lee

CARPETA = "https://www.osinergmin.gob.pe/seccion/centro_documental/hidrocarburos/SCOP/SCOP-DOCS/Reporte-Diario/"
ARCHIVO = CARPETA + "GLP-Registro-precios-PIC-PE-V.csv"
#: La página donde OSINERGMIN enlaza la lista. Solo se abre si la dirección de siempre ya no existe.
PAGINA = "https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop"
PRIMERO = 1 << 16
#: Unos 58 días de 3,4 MB. Hacen falta 43: los 28 de atrás, los 14 que se muestran y uno más, porque el primero llega a medias.
FINAL, DIAS_FINAL = 200_000_000, 43
VECES = 2  # una lista que no pesa el doble de su final se pide entera
#: Quien recuerda los días de antes (``glp_equipo``) pide menos días. En diciembre de 2026 cada uno pesaba entre 3 y 5 MB.
POR_DIA, DE_MAS = 6_000_000, 2
PLAZO = 25 * 60.0  # segundos para todo el archivo
#: Entre un pedido y otro. Es la pausa más larga que este proyecto le respeta a una entidad pública del Perú, así que vale
#: pida lo que pida su ``Crawl-delay``, también para quien no lo lee (la corrida de GitHub).
PAUSA = PUBLIC_PERU_GAP_S[1]
NEGATIVAS = (401, 403, 429)


class NoLlego(RuntimeError):
    """No se pudo leer. ``motivo``: «negado», «mudado» o «red», los del contrato."""

    def __init__(self, motivo: str, dice: str):
        super().__init__(dice)
        self.motivo = motivo


class SinTiempo(NoLlego):
    """La lista estaba llegando y se acabó el plazo de quien la pidió. ``tope``: o los bytes que podía bajar."""

    def __init__(self, dice: str, tope: bool = False):
        super().__init__("red", dice)
        self.tope = tope


class MuyPesada(NoLlego):
    """El servidor dijo cuánto iba a mandar y es más de lo que puede bajar quien la pidió: se cortó antes de recibirla."""

    def __init__(self, dice: str):
        super().__init__("red", dice)


class Medida(NamedTuple):
    """Cuánto pide quien lee: segundos, bytes en toda la noche y días que necesita del final."""

    plazo: float = PLAZO
    tope: float = float("inf")
    dias: int = DIAS_FINAL

    def finales(self) -> list[tuple[int, int]]:
        """(bytes, días que deben traer), del más corto al de siempre."""
        corto = (self.dias + DE_MAS) * POR_DIA
        return [(corto, self.dias)] * (self.dias < DIAS_FINAL and corto < FINAL) + [(FINAL, DIAS_FINAL)]


class Lectura(NamedTuple):
    lector: Lector | None  # None: no cambió desde la última vez
    como: str  # «igual», «entero» o «final»
    marca: dict  # {archivo, etag, modificado}
    bytes: int


def _que_contesto(r: httpx.Response) -> str:
    """Lo que sirve para saber qué pasó, sin copiar la página: puede traer la dirección de quien pidió."""
    c = r.headers
    return f"HTTP {r.status_code}, servidor {c.get('server', 's/d')}, tipo {c.get('content-type', 's/d')}, largo {c.get('content-length', 's/d')}"


class _Pedidor:
    def __init__(self, cliente: httpx.Client, espera: Callable[[float], None], reloj: Callable[[], float], medida: Medida,
                 turno: Callable[[str], object]):
        self.cliente, self.espera, self.reloj, self.medida, self.turno = cliente, espera, reloj, medida, turno
        self.hasta, self.bytes, self.bajados, self.pedidos, self.contesto = reloj() + medida.plazo, 0, 0, 0, ""

    @contextmanager
    def pide(self, direccion: str, **cabeceras: str) -> Iterator[httpx.Response]:
        if self.pedidos:
            self.espera(PAUSA)
        self.turno(direccion)
        self.pedidos += 1
        try:
            with self.cliente.stream("GET", direccion, headers={k.replace("_", "-"): v for k, v in cabeceras.items()}) as r:
                self.contesto = _que_contesto(r)
                if r.status_code in NEGATIVAS:
                    raise NoLlego("negado", self.contesto)
                yield r
        except httpx.HTTPError as e:  # también si cerró antes de mandar todo: lo leído se tira y vale lo de ayer, con su fecha
            raise NoLlego("red", f"{type(e).__name__} a los {self.bytes} bytes") from None

    def trozos(self, r: httpx.Response) -> Iterator[bytes]:
        """``bajados`` cuenta lo que pasa por la conexión; ``bytes``, lo mismo ya descomprimido."""
        antes, largo = self.bajados, r.headers.get("content-length", "")
        if largo.isdecimal() and antes + int(largo) > self.medida.tope:
            raise MuyPesada(f"iba a mandar {int(largo)} bytes")
        for trozo in r.iter_bytes(1 << 20):
            self.bytes += len(trozo)
            self.bajados = antes + r.num_bytes_downloaded
            if self.reloj() > self.hasta or self.bajados > self.medida.tope:
                raise SinTiempo(f"pasó el plazo a los {self.bytes} bytes", self.bajados > self.medida.tope)
            yield trozo


def _bien(r: httpx.Response, *estados: int) -> None:
    if r.status_code == 404 or r.is_redirect:
        raise NoLlego("mudado", _que_contesto(r))
    if r.status_code not in estados:
        raise NoLlego("red", _que_contesto(r))


def _total(r: httpx.Response) -> int | None:
    m = re.fullmatch(r"bytes \d+-\d+/(\d+)", r.headers.get("content-range", ""))
    return int(m[1]) if m and "content-encoding" not in r.headers else None


def _sirve_el_final(lector: Lector, primer_dia: int, hacen_falta: int) -> bool:
    """Solo si las filas van por día y alcanzan los días: si no, lo reciente podría estar en otra parte del archivo."""
    dias = lector.por_dia
    return bool(dias) and not lector.desorden and primer_dia <= min(dias) and max(dias) - min(dias) >= hacen_falta


def _final(p: _Pedidor, direccion: str, cabeza: bytes, total: int) -> Lector | None:
    """El final más corto que alcance. Si ninguno sirve o no vale la pena partir la lista, None."""
    for pesa, hacen_falta in p.medida.finales():
        lector = _un_final(p, direccion, cabeza, total, pesa, hacen_falta) if total > VECES * pesa else None
        if lector:
            return lector
    return None


def _un_final(p: _Pedidor, direccion: str, cabeza: bytes, total: int, pesa: int, hacen_falta: int) -> Lector | None:
    encabezado, *resto = cabeza.split(b"\n")
    principio = lee([encabezado + b"\n" + b"\n".join(resto[:-1])])
    with p.pide(direccion, Range=f"bytes={total - pesa}-{total - 1}", Accept_Encoding="identity") as r:
        _bien(r, 200, 206)
        if r.status_code == 200:  # esta vez mandó todo: se lee todo
            return lee(p.trozos(r))
        if _total(r) != total:  # cambió entre un pedido y el otro
            return None
        lector = lee(p.trozos(r), encabezado)
    return lector if _sirve_el_final(lector, min(principio.por_dia, default=0), hacen_falta) else None


def _archivo(p: _Pedidor, direccion: str, marca: dict) -> Lectura:
    """Un 200 sin nada adentro es una lectura que no llegó, no una lista sin grifos: pasó el 1 de enero de 2027."""
    try:
        return _pide_la_lista(p, direccion, marca)
    except ArchivoVacio:
        raise NoLlego("red", f"contestó sin contenido: {p.contesto}") from None


def _pide_la_lista(p: _Pedidor, direccion: str, marca: dict) -> Lectura:
    antes = {k: v for k, v in (("If_None_Match", marca.get("etag")), ("If_Modified_Since", marca.get("modificado"))) if v}
    with p.pide(direccion, Range=f"bytes=0-{PRIMERO - 1}", Accept_Encoding="gzip", **antes) as r:
        es = {"archivo": direccion, "etag": r.headers.get("etag"), "modificado": r.headers.get("last-modified")}
        if r.status_code == 304:
            return Lectura(None, "igual", marca, p.bytes)
        _bien(r, 200, 206)
        if r.status_code == 200:
            return Lectura(lee(p.trozos(r)), "entero", es, p.bytes)
        total, cabeza = _total(r), b"".join(p.trozos(r))
    lector = _final(p, direccion, cabeza, total) if total else None
    if lector:
        return Lectura(lector, "final", es, p.bytes)
    with p.pide(direccion, Accept_Encoding="gzip") as r:
        _bien(r, 200)
        return Lectura(lee(p.trozos(r)), "entero", es, p.bytes)


def _enlace(p: _Pedidor, pagina: str, menos: str) -> str | None:
    """La única otra lista de GLP que enlaza la página, si está en el mismo servidor."""
    with p.pide(pagina) as r:
        _bien(r, 200)
        texto = b"".join(p.trozos(r)).decode("utf-8", "replace")
    hay = {urljoin(pagina, h) for h in re.findall(r'href="([^"]*GLP[^"/]*Registro-precios[^"/]*\.csv)"', texto, re.I)}
    suyos = {h for h in hay if urlsplit(h)[:2] == urlsplit(pagina)[:2]} - {menos}
    return suyos.pop() if len(suyos) == 1 else None


def cliente() -> httpx.Client:
    return only_public(httpx.Client(headers={"User-Agent": UA}, timeout=httpx.Timeout(60, connect=30), verify=ssl_context(),
                                    follow_redirects=False))


def descarga(marca: dict | None = None, quieta: bool = False, *, con: httpx.Client | None = None, archivo: str = ARCHIVO,
             pagina: str = PAGINA, espera: Callable[[float], None] = time.sleep, reloj: Callable[[], float] = time.monotonic,
             medida: Medida = Medida(), turno: Callable[[str], object] = lambda direccion: None) -> Lectura:
    """Lee la lista. ``marca``: la de la última lectura, para no bajar otra vez lo mismo. ``quieta``: hace días que no trae nada nuevo; se
    mira antes en la página si la de este año tiene otro nombre. ``turno``: se llama antes de cada pedido; quien pide otras cosas al mismo
    servidor pasa ``Robots.pace``, para que la pausa cuente también desde aquellas."""
    marca = marca or {}
    direccion = marca.get("archivo") or archivo
    if urlsplit(direccion)[:2] != urlsplit(archivo)[:2]:
        raise NoLlego("mudado", "la dirección guardada no es del servidor de siempre")
    with con or cliente() as c:
        p = _Pedidor(c, espera, reloj, medida, turno)
        otra = _enlace(p, pagina, direccion) if quieta else None
        return _archivo(p, otra, {}) if otra else _o_la_mudada(p, direccion, marca, None if quieta else pagina)


def _o_la_mudada(p: _Pedidor, direccion: str, marca: dict, pagina: str | None) -> Lectura:
    """La lista de siempre; si ya no está ahí, la que enlaza la página, que se mira una sola vez."""
    try:
        return _archivo(p, direccion, marca)
    except NoLlego as e:
        otra = _enlace(p, pagina, direccion) if e.motivo == "mudado" and pagina else None
        if not otra:
            raise
    return _archivo(p, otra, {})
