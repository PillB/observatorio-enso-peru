"""Lo que el observatorio ya lee y publica en su sitio: el estado del ENFEN y los titulares del último día.

No se vuelve a pedir a las fuentes: se usa la copia publicada, y su hora decide si sigue vigente.

Los titulares no llevan nivel: cuentan notas de prensa, no hechos comprobados, y un mismo hecho sale en varias. Una
dimensión se publica solo si su regla acierta en 85 de cada 100 titulares etiquetados a mano. Pasó ``transporte``;
``agua`` acertó 6 de 8 y ``social`` y ``alimentos`` casi no tienen titulares (``docs/tablero/externo.md``).
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from typing import Callable, Optional

from ..textnorm import fold
from .ext_base import (PERU, Contexto, Fuente, FuenteCaida, Lectura, ListaAtrasada, ambito, campo, de_esta_corrida, departamentos, desde_iso, dia_lima, dicho_de, fila_a_fila, horas, indicador)

SITIO = "https://enso-peru.pages.dev"
ENFEN = Fuente("enfen", "ENFEN", "Comunicado oficial, sistema de alerta", "https://enfen.imarpe.gob.pe/",
               "Información pública (Ley N° 27806)", "reporte", 20 * 24, "enfen")
#: El sitio se publica una vez al día; con 30 horas ya faltó una publicación (el mismo plazo que usa ``watchdog.yml``).
TITULARES = Fuente("titulares", "Prensa peruana", "Titulares agrupados por el observatorio", f"{SITIO}/",
                   "Solo titular y enlace; cada nota es de su medio", "reporte", 30, "transporte")
DICHOS = Fuente("declaraciones", "Prensa peruana", "Lo dicho por autoridades, según los titulares de tres días", f"{SITIO}/", TITULARES.licencia, "reporte",
                72, "impacto")
MAX_COPIA_H = 48
UN_DIA = timedelta(days=1)


def _publicado(ctx: Contexto, clave: str, ruta: str) -> dict:
    try:
        datos = json.loads(ctx.pedir(clave, f"{SITIO}/{ruta}"))
    except ValueError as exc:
        raise FuenteCaida(f"la copia del sitio ({ruta}) no es JSON") from exc
    if not isinstance(datos, dict):
        raise FuenteCaida(f"la copia del sitio ({ruta}) cambió de forma")
    return datos


# --- ENFEN ---------------------------------------------------------------------------------------------------------------

def _tarde(ctx: Contexto, leido: datetime, siguiente: Optional[str], emitido: datetime) -> Optional[str]:
    """Por qué el comunicado ya no se puede dar por vigente, o ``None``."""
    if horas(ctx.ahora, leido) > MAX_COPIA_H:
        return "El observatorio no lee al ENFEN desde hace más de dos días: puede haber un comunicado más nuevo"
    if siguiente and ctx.ahora >= dia_lima(siguiente) + 2 * UN_DIA:
        d = date.fromisoformat(siguiente)
        return f"El ENFEN anunció un comunicado para el {d.day:02d}/{d.month:02d} y todavía no se ha leído"
    return "El último comunicado leído tiene más de 20 días" if horas(ctx.ahora, emitido) > ENFEN.max_horas else None


def enfen(ctx: Contexto) -> Lectura:
    """El estado tal como lo nombra el ENFEN. No tiene colores: ``rango`` queda en ``null`` y no se le inventa uno."""
    copia = _publicado(ctx, "sitio-enfen", "data/sources/enfen-comunicados.json")
    ultimo = campo(campo(copia, "data") or {}, "latest") or {}
    estado, emitido = campo(ultimo, "status"), dia_lima(campo(ultimo, "issued"))
    if not estado:
        raise FuenteCaida("del último comunicado no se pudo leer el estado de alerta")
    tarde = _tarde(ctx, desde_iso(campo(copia, "retrievedAt")), ultimo.get("next_issue"), emitido)
    numero = f"comunicado N.° {campo(ultimo, 'number')}-{campo(ultimo, 'year')}"
    nivel = {"rango": None, "texto": estado, "escala": "ENFEN, sistema de alerta (sin colores)", "original": estado}
    fila = indicador("enfen-estado:PE", "enfen", f"{estado} ({numero})", "estado", ENFEN, dict(PERU), None, emitido,
                     nivel_=nivel, enlace=ultimo.get("source"), atrasado=tarde)
    return Lectura([fila], emitido, detalle=tarde)


# --- Titulares -----------------------------------------------------------------------------------------------------------

_VIA = r"(?:carreteras?|panamericana|interoceanica|vias?|puentes?|autopista|transito|pase vehicular|vuelos|aeropuerto|viajes)"
_VIA_MAS = _VIA[:-1] + r"|tramos?|trocha|badenes|baden|camino)"
_HECHO = (rf"\b{_VIA_MAS}\b.{{0,70}}\b(?:bloquead\w+|interrumpid\w+|restringid\w+|cerrad\w+|colaps\w+|destruid\w+|cortad\w+"
          r"|inhabilitad\w+|suspendid\w+|inundad\w+|bloqueo|cayo|cae|danad\w+)\b"
          r"|\b(?:bloque\w+|interrump\w+|interrupcion\w*|restring\w+|restriccion\w*|cierr\w+|cierre|colaps\w+|destruy\w+"
          rf"|corta|varad\w+|oblig\w+ a cerrar|suspend\w+|arras\w+|afecta\w*|dana\w*|incomunicad\w+)\b.{{0,50}}\b{_VIA}\b")
#: Lo que aún no pasa (condicional, riesgo, consejo), lo de otro país y lo que ya se arregló.
_NO = (r"\b(?:podria\w*|\w+rian?|posibles?|riesgos?|eventual|prevenir|anticipa\w*|simulacro|que hacer|como|puede\w*|preven\w+"
       r"|recomienda\w*|ecuador|chile|mexico|bolivia|colombia|argentina|paraguay|brasil|guayaquil|quito|sancion\w*"
       r"|rehabilita\w*|restablec\w*|habilit\w*|recupera\w*|inspecciona\w*|exhorta\w*|lista de|obras?|construccion"
       r"|metropolitano|via libre)\b|\?")
_ES, _NO_ES = re.compile(_HECHO), re.compile(_NO)


def de_transporte(titular: str) -> bool:
    """¿El titular cuenta un hecho ya ocurrido que afecta una vía o a quienes van por ella?"""
    t = fold(titular).lower()
    return bool(_ES.search(t)) and not _NO_ES.search(t)


def _del_dia(copia: dict, desde: datetime) -> dict[str, tuple[str, str, list]]:
    """Titular normalizado → (hora, enlace, departamentos), una vez cada uno aunque lo repitan varios medios."""
    out: dict[str, tuple[str, str, list]] = {}
    for grupo in campo(copia, "clusters"):
        if campo(grupo, "region") != "peru":
            continue
        for nota in campo(grupo, "links"):
            if desde_iso(campo(nota, "published")) > desde and de_transporte(campo(nota, "title")):
                hora, enlace, deps = out.get(clave := fold(nota["title"]).lower(), ("", "", []))
                nueva = max((hora, enlace), (nota["published"], campo(nota, "url")))
                out[clave] = (*nueva, sorted({*deps, *(campo(grupo, "departments") or [])}))
    return out


def _enlace(notas: list[tuple]) -> Optional[str]:
    url = max(notas)[1] if notas else ""
    return url if url.startswith("https://") else None


def titulares(ctx: Contexto) -> Lectura:
    copia = ctx.capas["titulares"] = _publicado(ctx, "sitio-titulares", "data/news/clusters.json")
    hasta = desde_iso(campo(copia, "generatedAt"))
    if not campo(copia, "clusters"):
        raise FuenteCaida("la copia del sitio no trae ninguna noticia en 14 días")
    if horas(hasta, ctx.ahora) > 1:
        raise FuenteCaida(f"la copia del sitio dice ser de una hora futura: {copia['generatedAt']}")
    tarde = "El sitio del observatorio no publica desde ayer" if horas(ctx.ahora, hasta) > TITULARES.max_horas else None
    notas = list(_del_dia(copia, hasta - UN_DIA).values())
    donde = {"PE": notas}
    for n in notas:
        for d in n[2]:
            donde.setdefault(d, []).append(n)
    out = [indicador(f"titulares-transporte:{c}", "transporte", "Notas de prensa de 24 horas sobre carreteras afectadas",
                     "notas", TITULARES, dict(PERU) if c == "PE" else ambito(c), len(suyas), hasta,
                     enlace=_enlace(suyas), atrasado=tarde) for c, suyas in sorted(donde.items(), reverse=True)]
    return Lectura(out, hasta, detalle=tarde or "Varias notas pueden contar el mismo hecho: no es un número de vías")


# --- Lo dicho por autoridades --------------------------------------------------------------------------------------------

_TEMA = {"vias": "transporte", "evacuacion": "transporte", "cifras": "impacto", "emergencia": "impacto"}


_TEXTOS = ("id", "quien", "titular", "medio", "tema", "hora", "url")


def _es_texto(v: object, vacio: bool) -> bool:
    """Media letra (un «surrogate» suelto) no se puede escribir en UTF-8 y tumbaría el envío entero."""
    return isinstance(v, str) and (vacio or bool(v.strip())) and not re.search("[\ud800-\udfff]", v)


def _revisa(d: dict) -> None:
    """Una fila mal formada haría rechazar el documento entero, con los datos de todas las fuentes."""
    mal = [k for k in _TEXTOS if not _es_texto(campo(d, k), vacio=k == "medio")]
    deps = campo(d, "departments")
    if mal or not isinstance(deps, list) or not (re.fullmatch(r"[A-Za-z0-9_.-]+", d["id"]) and d["tema"] in _TEMA and set(map(str, deps)) <= set(departamentos())):
        raise FuenteCaida(f"una declaración llegó mal formada: {', '.join(mal) or 'id, tema o departamento'}")


def _declaracion(d: dict, tarde: Optional[str]) -> dict:
    """``«titular» (medio). Autoridad: quién``. El texto es del medio: puesto como «quién: «…»» parecería una cita. Sin valor ni nivel:
    no se suma a ningún conteo."""
    _revisa(d)
    deps = d["departments"]
    return indicador(f"declaracion:{d['id']}", _TEMA[d["tema"]], f"«{d['titular']}» ({d['medio']}). Autoridad: {d['quien']}", d["tema"], DICHOS,
                     ambito(deps[0]) if len(deps) == 1 else dict(PERU), None, desde_iso(d["hora"]), enlace=d["url"] if d["url"].startswith("https://") else None, atrasado=tarde)


def dicho_por_autoridades(ctx: Contexto) -> Lectura:
    """Sale de la misma copia que los titulares. La hora es la de la nota, no la de la declaración."""
    copia = de_esta_corrida(ctx, "titulares", "los titulares")
    hasta = desde_iso(campo(copia, "generatedAt"))
    tarde = "El sitio del observatorio no publica desde ayer" if horas(ctx.ahora, hasta) > TITULARES.max_horas else None
    crudas = list({str(d.get("id")): d for d in campo(copia, "declaraciones")}.values())
    leidas, malas = fila_a_fila(crudas, lambda d: _declaracion(d, tarde), "lo dicho por autoridades")
    filas = [i for i in leidas if 0 <= horas(ctx.ahora, desde_iso(i["datosHasta"])) <= DICHOS.max_horas]
    if tarde and not filas:
        raise ListaAtrasada(hasta, tarde)
    return Lectura(filas, hasta, None, tarde or "Lo que dijo una autoridad, según el titular de un medio. No está comprobado ni se suma a los conteos",
                   dicho_de(malas, "lo dicho por autoridades"))


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(ENFEN, enfen), (TITULARES, titulares), (DICHOS, dicho_por_autoridades)]
