"""Un mensaje de error que llega con HTTP 200.

Los servidores de mapas (ArcGIS y los del estándar OGC, como GeoServer) y varias API responden «200» y ponen el error en el cuerpo:
``{"error": {"code": 400, "message": "Unable to complete operation."}}`` o un XML ``ServiceExceptionReport``. Sin leerlo parece un dato. El
29 de diciembre de 2026 las cinco capas del GEOSINPAD respondieron así, y el recolector del Perú las guardó encima de la copia buena de la
noche anterior. Una capa vacía no es un error: puede no haber ningún aviso.

``enso.reach.judge`` lo aplica a todo lo que se guarda desde el Perú y a lo que mide la sonda; su gemelo en n8n es ``errorConOk``
(n8n/lib/classify.js)."""

from __future__ import annotations

import html
import json
import re

#: Donde se busca el primer elemento de un XML, y hasta dónde el texto de su error.
_INICIO, _TEXTO = 8192, 120
_RAIZ = re.compile(rb"\A(?:\xef\xbb\xbf)?\s*(?:(?:<\?(?:(?!\?>).)*\?>|<!--(?:(?!-->).)*-->|<!DOCTYPE[^>]*>)\s*)*<((?:[\w.-]+:)?([\w.-]+))", re.S)
_ERRORES_OGC = {b"ServiceExceptionReport", b"ServiceException", b"ExceptionReport"}
_MOTIVO_OGC = re.compile(rb"<(?:[\w.-]+:)?(?:ServiceException|ExceptionText)\b[^>]*>(.*?)</", re.S)


def _frase(*partes: object) -> str:
    """El texto del servidor, en una línea corta y sin etiquetas."""
    texto = ": ".join(str(p) for p in partes if isinstance(p, (str, int, float)) and p != "")
    texto = re.sub(r"<!\[CDATA\[|\]\]>|<[^>]*>", " ", html.unescape(texto))
    return " ".join(texto.split())[:_TEXTO].strip() or "sin explicar cuál"


def _texto(valor: object) -> object:
    """El motivo dentro de lo que cada servidor pone: un texto, un objeto con su mensaje o una lista de ellos."""
    for _ in range(3):  # lista → objeto → lista: no baja más, así un cuerpo con miles de niveles no agota la pila
        if isinstance(valor, list):
            valor = valor[0] if valor else ""
        elif isinstance(valor, dict):
            valor = valor.get("message") or valor.get("text") or valor.get("details") or ""
    return valor


def _dice_algo(error: object) -> bool:
    """Un texto, una lista o un objeto con contenido: ni nulo, ni falso, ni vacío."""
    return isinstance(error, (str, list, dict)) and bool(error.strip() if isinstance(error, str) else error)


def _en_json(datos: object) -> str:
    """El error de ArcGIS y CKAN (``error``), el de OGC en JSON (``exceptions``) o el de un sobre que dice que no resultó."""
    if not isinstance(datos, dict):
        return ""
    error = next(filter(_dice_algo, (datos.get("error"), datos.get("exceptions"))), None)
    if error:
        return _frase(error.get("code") if isinstance(error, dict) else None, _texto(error))
    if datos.get("status") == "error" or datos.get("status") is False or datos.get("success") is False:
        return _frase(datos.get("code"), _texto(datos.get("message") or datos.get("messages")))
    return ""


def lee_json(cuerpo: bytes) -> object:
    """El JSON de una respuesta. Lanza solo ``ValueError``: uno con miles de niveles agota la pila (``RecursionError``), y una sola fuente
    detendría la corrida de todas."""
    try:
        return json.loads(cuerpo.decode("utf-8-sig"))
    except RecursionError:
        raise ValueError("JSON con demasiados niveles") from None


def _json(cuerpo: bytes) -> tuple[str, str]:
    try:
        datos = lee_json(cuerpo)
    except ValueError:
        return "", "JSON inválido"
    return _en_json(datos), ""


def _xml(cuerpo: bytes) -> tuple[str, str]:
    raiz = _RAIZ.match(cuerpo[:_INICIO])
    if not raiz:
        return "", ""
    if raiz[2] in _ERRORES_OGC:
        motivo = _MOTIVO_OGC.search(cuerpo[:_INICIO])
        return _frase(motivo[1].decode("utf-8", "replace") if motivo else ""), ""
    cierra = re.search(rb"</" + re.escape(raiz[1]) + rb"\s*>", cuerpo[-1000:])
    solo_uno = re.match(rb"[^<>]*/>\s*\Z", cuerpo[raiz.end():])  # <capa/>: un elemento vacío, entero
    return "", "" if cierra or solo_uno else "XML cortado: falta el final"


def lee(cuerpo: bytes, formato: str) -> tuple[str, str]:
    """(error que dice el servidor, por qué el cuerpo no está entero) de una respuesta 200; vacíos si sirve. ``formato``: el de
    ``enso.reach.detect``. Los feeds, las páginas y los PDF no se leen aquí."""
    lector = {"json": _json, "jsonfeed": _json, "xml": _xml}.get(formato)
    error, roto = lector(cuerpo) if lector else ("", "")
    return f"el servidor respondió un error con HTTP 200: {error}" if error else "", roto
