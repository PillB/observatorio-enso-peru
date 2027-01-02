"""A dónde se mudó una dirección que todavía contesta: a otro servidor, o con una página que solo lleva a otra parte.

En diciembre de 2026, cinco direcciones del registro (el portal anterior del INDECI, la BVPAD, dos de la Biblioteca Nacional y la de
Reconstrucción con Cambios) ya no tenían nombre en internet, y nadie sabía a dónde se fueron. Una institución suele dejar un tiempo la
dirección vieja llevando a la nueva antes de apagarla: anotarlo mientras contesta evita quedarse sin rastro. El SPIJ respondía con una
página de 172 bytes, que se leía como «HTML casi vacío» y no decía a dónde ir.

Aquí solo se lee lo que ya se bajó: no se pide la dirección nueva ni se cambia sola en el registro. Eso lo decide una persona.
"""

from __future__ import annotations

import re
from html import unescape
from typing import Optional
from urllib.parse import urljoin, urlsplit

#: Una página que solo redirige es corta. En una completa, un «location=» puede ser de un menú o de un botón.
CORTA = 2_000
_REFRESH = re.compile(r"""<meta\b[^>]{0,200}\brefresh\b[^>]{0,200}?\burl\s*=\s*['"]?([^'">\s]{1,500})""", re.I)
_SCRIPT = re.compile(r"""\blocation(?:\.href)?\s*(?:=|\.(?:replace|assign)\s*\()\s*(['"])([^'"\s]{1,500})\1""")
_COMENTARIO = re.compile(r"<!--(?!\[if).{0,2000}?-->", re.S)


def _servidor(url: str) -> str:
    return (urlsplit(url).hostname or "").removeprefix("www.")


def en_la_pagina(cuerpo: bytes) -> str:
    """El destino de una página corta que solo lleva a otra parte (``<meta http-equiv="refresh">`` o un ``location=``), o ""."""
    if len(cuerpo) > CORTA:
        return ""
    texto = _COMENTARIO.sub("", cuerpo.decode("utf-8", "replace"))
    meta, script = _REFRESH.search(texto), _SCRIPT.search(texto)
    return unescape(meta.group(1)) if meta else script.group(2) if script else ""


def _web(url: str) -> bool:
    return urlsplit(url).scheme in ("http", "https") and bool(_servidor(url))


def a_donde(pedida: str, final: str, cuerpo: bytes) -> Optional[str]:
    """La dirección a la que lleva ``pedida``: la que dice una página que solo redirige, o la final si es de otro servidor. ``None`` si
    respondió ella misma. Pasar de http a https, o poner y quitar el «www.», no es mudarse."""
    try:
        destino = en_la_pagina(cuerpo)
        nueva = urljoin(final, destino) if destino else final
        mudada = nueva != final if destino else _servidor(final) != _servidor(pedida)
        return nueva if mudada and _web(nueva) else None
    except ValueError:  # una dirección mal escrita en la página
        return None
