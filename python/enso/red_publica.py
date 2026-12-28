"""El recolector corre en la red de alguien: solo pide a direcciones de internet.

Las URL salen de listas (el registro) y de páginas ajenas (enlaces, redirecciones). Un nombre puede apuntar a un equipo de
la red local, y uno que hoy apunta afuera puede cambiar entre una consulta y la siguiente. Por eso el nombre se consulta una
sola vez, se miran sus direcciones y la conexión se abre con una de las que se miraron. A las de la red local no se les abre
ni la conexión, y el error que se publica es el mismo que el de un nombre que no existe: cuál fue queda en el registro local.

Lo que no puede reconocer (T108): la dirección de internet del router de la casa, que el equipo no conoce; en una red con
IPv4 de internet, los equipos vecinos; y, con un proxy, a dónde lleva un nombre, porque lo resuelve el proxy y aquí solo se ve
lo que dice la URL (``_check_name``). Los pedidos a la API de GitHub y los de ``git`` no pasan por aquí: van siempre al mismo
servidor, por HTTPS.
"""

from __future__ import annotations

import ipaddress
import socket
import sys

import httpcore
import httpx

#: IPv6 de una red que traduce a IPv4 (NAT64): lo que importa es la IPv4 que lleva dentro.
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
#: Todas las direcciones IPv6 de internet que se reparten.
_IPV6 = ipaddress.ip_network("2000::/3")
#: Lo más que RIPE-690 recomienda dar a una casa (de un /56 a un /48): cada red de adentro es un /64 de ese bloque.
_HOME_PREFIX = 48
#: ``reach.classify`` lo cuenta como «dns».
_NO_ADDRESS = "el nombre no tiene una dirección de internet (getaddrinfo)"
#: Lo que se publica de una redirección que no se cuenta (``public_hop``).
HIDDEN = "redirige a un servidor que no tiene una dirección de internet, y no se pide"
_LOCAL_NAMES = (".localhost", ".local", ".localdomain", ".internal", ".lan", ".home", ".home.arpa")


def _reached(address: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    """A dónde lleva una dirección: de una IPv6 que lleva una IPv4 dentro, la IPv4."""
    ip = ipaddress.ip_address(str(address).split("%", 1)[0])
    if ip.version == 4:
        return ip
    return ip.ipv4_mapped or ip.sixtofour or (ipaddress.ip_address(int(ip) & 0xFFFFFFFF) if ip in _NAT64 else ip)


def is_public(address: str) -> bool:
    """¿Es una dirección de internet? Lo que no se entiende, no."""
    try:
        ip = _reached(address)
    except ValueError:
        return False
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
    """Una dirección de internet que es de este equipo o, en IPv6, de su misma casa."""
    ip = _reached(address)
    own = _own_address(str(ip)).split("%", 1)[0]
    if not own or ":" not in own:
        return own == str(ip)
    return ip in ipaddress.ip_network(f"{own}/{_HOME_PREFIX}", strict=False)


def _refuse(where: str) -> str:
    return f"{where} es de una red local: no se pide"


def _no_address(host: str, why: object) -> httpcore.ConnectError:
    """El mismo error para un nombre que no existe y para uno de la red local: distinguirlos diría, por ejemplo, de qué marca es
    el router. La causa se escribe solo en el registro del equipo."""
    print(f"{host}: {why}", file=sys.stderr)
    return httpcore.ConnectError(_NO_ADDRESS)


def _addresses(host: str, port: int) -> list[str]:
    """Las direcciones de internet de un nombre, en el orden en que las da el sistema."""
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as exc:
        raise _no_address(host, exc) from None
    every = dict.fromkeys(str(f[4][0]) for f in found)
    outside = [a for a in every if is_public(a) and not _is_near(a)]
    if not outside:
        raise _no_address(host, _refuse(host))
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


def names_local(host: str) -> bool:
    """¿Se ve ya en la URL que es de la red local? Un «%» que no es de una IPv6 esconde lo que otro programa sí leería."""
    host = host.lower().rstrip(".")
    address = _written_address(host)
    if address:
        return not is_public(address)
    return "." not in host or "%" in host or host.endswith(_LOCAL_NAMES)


def public_hop(url: str, hop: str, cls: str) -> str | None:
    """De una redirección sin seguir, la dirección que se puede publicar. Sin lo que va tras el «?», donde el portal de una red
    pone el equipo que pidió. Ninguna si lleva a la red local o si su nombre no dio una dirección (clase «dns»), que puede ser
    lo mismo: quien contestó pudo ser el router, y queda solo en el registro del equipo."""
    to = httpx.URL(hop)
    if cls == "dns" or names_local(to.host):
        print(f"{url}: redirige a {hop}", file=sys.stderr)
        return None
    return str(to.copy_with(userinfo=b"", query=None, fragment=None))


def _check_name(request: httpx.Request) -> None:
    """Lo que ya se ve en la URL, también cuando sale por un proxy (que es quien resuelve el nombre)."""
    host = request.url.host
    if names_local(host):
        raise httpx.ConnectError(_refuse(host), request=request)
    address = _written_address(host)
    if address and _is_near(address):
        raise httpx.ConnectError(str(_no_address(host, _refuse(host))), request=request)


def only_public(client: httpx.Client) -> httpx.Client:
    """El mismo cliente, que ya no llega a la red local. Un proxy configurado en el equipo se sigue usando."""
    client.event_hooks["request"].append(_check_name)
    transport = client._transport
    if isinstance(transport, httpx.MockTransport):  # el de una prueba, que no abre conexiones
        return client
    pool = getattr(transport, "_pool", None)
    if not isinstance(getattr(pool, "_network_backend", None), httpcore.NetworkBackend):
        raise RuntimeError("no se puede comprobar a qué red se conecta este cliente (¿httpx cambió por dentro?)")
    pool._network_backend = _PublicOnly(pool._network_backend)
    return client
