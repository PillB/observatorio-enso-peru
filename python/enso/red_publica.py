"""El recolector corre en la red de alguien: solo pide a direcciones de internet.

Las URL salen de listas (el registro) y de páginas ajenas (enlaces, redirecciones). Un nombre puede apuntar a un equipo de
la red local, y uno que hoy apunta afuera puede cambiar entre una consulta y la siguiente. Por eso el nombre se consulta una
sola vez, se miran sus direcciones y la conexión se abre con una de las que se miraron. A las de la red local no se les abre
ni la conexión: el error que se publica no dice qué hay en ellas.

Con un proxy el nombre lo resuelve el proxy: ahí solo se puede mirar lo que dice la URL (``_check_name``).
"""

from __future__ import annotations

import ipaddress
import socket

import httpcore
import httpx

#: IPv6 de una red que traduce a IPv4 (NAT64): lo que importa es la IPv4 que lleva dentro.
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
#: Todas las direcciones IPv6 de internet que se reparten.
_IPV6 = ipaddress.ip_network("2000::/3")
_LOCAL_NAMES = (".localhost", ".local", ".localdomain", ".internal", ".lan", ".home.arpa")


def is_public(address: str) -> bool:
    """¿Es una dirección de internet? Lo que no se entiende, no."""
    try:
        ip = ipaddress.ip_address(str(address).split("%", 1)[0])
    except ValueError:
        return False
    if ip.version == 6:
        ip = ip.ipv4_mapped or ip.sixtofour or (ipaddress.ip_address(int(ip) & 0xFFFFFFFF) if ip in _NAT64 else ip)
    return ip.is_global and not ip.is_multicast and (ip.version == 4 or ip in _IPV6)


def _own_address(address: str) -> str:
    """Con qué dirección sale este equipo hacia ``address``. Un socket UDP lo sabe sin mandar nada."""
    try:
        with socket.socket(socket.AF_INET6 if ":" in address else socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((address, 9))
            return s.getsockname()[0]
    except OSError:
        return ""


def _is_near(address: str) -> bool:
    """Una dirección de internet que es de este equipo o, en IPv6, de su misma red (/64)."""
    own = _own_address(address).split("%", 1)[0]
    if not own or ":" not in own:
        return own == address
    return ipaddress.ip_address(address) in ipaddress.ip_network(f"{own}/64", strict=False)


def _refuse(where: str) -> str:
    return f"{where} es de una red local: no se pide"


def _addresses(host: str, port: int) -> list[str]:
    """Las direcciones de internet de un nombre, en el orden en que las da el sistema."""
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as exc:
        raise httpcore.ConnectError(str(exc)) from exc
    every = dict.fromkeys(str(f[4][0]) for f in found)
    outside = [a for a in every if is_public(a) and not _is_near(a)]
    if not outside:
        raise httpcore.ConnectError(_refuse(host))
    return outside


class _PublicOnly(httpcore.NetworkBackend):
    """Abre conexiones solo a las direcciones de internet de cada nombre."""

    def __init__(self, inner: httpcore.NetworkBackend):
        self._inner = inner

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        failed = None
        for address in _addresses(host, port):
            try:
                return self._inner.connect_tcp(address, port, timeout=timeout, local_address=local_address, socket_options=socket_options)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as exc:
                failed = exc
        raise failed

    def connect_unix_socket(self, path, timeout=None, socket_options=None):
        raise httpcore.ConnectError(_refuse(path))

    def sleep(self, seconds):
        self._inner.sleep(seconds)


def _written_address(host: str) -> str:
    """La dirección que dice una URL, también si está escrita de otra forma (``0xc0a80101``); vacío si es un nombre."""
    if ":" in host:
        return host
    try:
        return socket.inet_ntoa(socket.inet_aton(host))
    except (OSError, UnicodeError):
        return ""


def _check_name(request: httpx.Request) -> None:
    """Lo que ya se ve en la URL, también cuando sale por un proxy (que es quien resuelve el nombre)."""
    host = request.url.host.lower().rstrip(".")
    address = _written_address(host)
    local = not is_public(address) if address else "." not in host or host.endswith(_LOCAL_NAMES)
    if local:
        raise httpx.ConnectError(_refuse(host), request=request)


def only_public(client: httpx.Client) -> httpx.Client:
    """El mismo cliente, que ya no llega a la red local. Un proxy configurado en el equipo se sigue usando."""
    client.event_hooks["request"].append(_check_name)
    transport = client._transport
    if isinstance(transport, httpx.HTTPTransport):  # el de una prueba (MockTransport) no abre conexiones
        pool = transport._pool
        if not isinstance(pool._network_backend, httpcore.NetworkBackend):
            raise RuntimeError("httpx cambió por dentro: no se puede comprobar a qué red se conecta")
        pool._network_backend = _PublicOnly(pool._network_backend)
    return client
