"""El recolector corre en la red de alguien: solo pide a direcciones de internet.

Las URL salen de listas (el registro) y de páginas ajenas (enlaces, redirecciones). Un nombre puede apuntar a un equipo de
la red local, y uno que hoy apunta afuera puede cambiar entre una consulta y la siguiente. Por eso se mira la dirección con la
que la conexión quedó abierta, antes de mandar nada por ella.
"""

from __future__ import annotations

import ipaddress

import httpcore
import httpx

#: IPv6 de una red que traduce a IPv4 (NAT64): lo que importa es la IPv4 que lleva dentro.
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_LOCAL_NAMES = ("localhost", ".localhost", ".local", ".internal", ".lan", ".home.arpa")


def is_public(address: str) -> bool:
    """¿Es una dirección de internet? Lo que no se entiende, no."""
    try:
        ip = ipaddress.ip_address(str(address).split("%", 1)[0])
    except ValueError:
        return False
    if ip.version == 6:
        if ip.is_site_local:  # fec0::/10, la red local de antes: ``is_global`` la da por buena
            return False
        inner = ip.ipv4_mapped or ip.sixtofour or (ipaddress.ip_address(int(ip) & 0xFFFFFFFF) if ip in _NAT64 else None)
        ip = inner or ip
    return ip.is_global and not ip.is_multicast


def _refuse(where: str) -> str:
    return f"{where} es de una red local: no se pide"


class _PublicOnly(httpcore.NetworkBackend):
    """Abre la conexión y la cierra sin mandar nada si el otro extremo no es de internet."""

    def __init__(self, inner: httpcore.NetworkBackend):
        self._inner = inner

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        stream = self._inner.connect_tcp(host, port, timeout=timeout, local_address=local_address, socket_options=socket_options)
        peer = (stream.get_extra_info("server_addr") or ("",))[0]
        if not is_public(peer):
            stream.close()
            raise httpcore.ConnectError(_refuse(host))
        return stream

    def connect_unix_socket(self, path, timeout=None, socket_options=None):
        raise httpcore.ConnectError(_refuse(path))

    def sleep(self, seconds):
        self._inner.sleep(seconds)


def _check_name(request: httpx.Request) -> None:
    """Lo que ya se ve en la URL, también cuando sale por un proxy (que es quien resuelve el nombre)."""
    host = request.url.host.lower().rstrip(".")
    literal = host.replace(".", "").isdigit() or ":" in host
    if (literal and not is_public(host)) or host == "localhost" or host.endswith(_LOCAL_NAMES[1:]):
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
