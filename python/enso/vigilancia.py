"""Vigilancia de fuentes que podrían reemplazar o respaldar a las de hoy (docs/vigilancia-fuentes.md).

Durante dos semanas se pide una vez por hora cada fuente de ``data/vigilancia/fuentes.json`` y se anota si contestó, con
qué código, la fecha que traen sus datos, cuántas filas, cuánto pesa y en qué se aparta de la fuente que hoy usa el
sitio. Qué cuenta como «igual de buena» está escrito en ese archivo desde antes de empezar: ``resumen`` solo lo aplica.

Una negativa (403, «no autorizado», una verificación antirobots, un robots.txt que lo prohíbe fuera de los servidores
del Estado peruano) termina la vigilancia de esa fuente y queda anotada. No se busca otra ruta.

Aquí no se toca la red ni el disco: ``ronda`` recibe con qué pedir. Lo hace ``tools.vigila_fuentes``.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Callable, Optional
from urllib.parse import quote, urlsplit

from .reach import header, judge
from .senamhi_idesep import map_url
from .tablero.ext_base import LIMA, UTC, desde_iso, iso

#: Recuadro del Perú (latitud y longitud mínimas y máximas), con un margen de un décimo de grado.
CAJA_PERU = (-18.5, -81.5, 0.1, -68.5)
#: El recuadro y la magnitud de la consulta de sismos de hoy; el resumen semanal empieza en 4,5.
CAJA_SISMOS, MAGNITUD = (-20.0, -84.0, 1.0, -68.0), 4.5
#: Los dos catálogos se arman a horas distintas: se comparan los sismos de hace más de una hora y de menos de siete días.
SISMOS_DESDE, SISMOS_HASTA = timedelta(days=7) - timedelta(hours=1), timedelta(hours=1)
#: Un servidor que niega una capa con un código 200 y un texto.
_NEGADO = re.compile(r"no autorizad|sin autorizaci|acceso denegado|not authorized|unauthorized|access denied|forbidden", re.I)
_DIA = re.compile(r"(\d{4})-(\d{2})-(\d{2})Z?")
_DIA_LOCAL = re.compile(r"(\d{2})/(\d{2})/(\d{4})(?:\s+(\d{2}):(\d{2})(?::\d{2})?)?")


@dataclass
class Respuesta:
    """Lo que contestó una fuente. ``negada``: el motivo, si no se pidió porque su robots.txt lo prohíbe."""

    estado: Optional[int] = None
    cuerpo: bytes = b""
    cabeceras: dict = field(default_factory=dict)
    error: str = ""
    ms: int = 0
    negada: str = ""


def horas(a: str, b: str) -> float:
    """Horas de ``b`` a ``a``."""
    return round((desde_iso(a) - desde_iso(b)).total_seconds() / 3600, 2)


# --- Qué traen los datos ------------------------------------------------------------------------------------------------

def fecha(texto: str) -> Optional[datetime]:
    """La hora que dice un texto, o ``None``. Un día solo, aunque el GeoServer le ponga una «Z», es ese día en Lima. Una hora sin
    zona se toma como de Lima: son capas del Perú que nunca se han leído, y así queda dicho en la página."""
    texto = texto.strip()
    try:
        if m := _DIA.fullmatch(texto):
            return datetime(*map(int, m.groups()), tzinfo=LIMA)
        if m := _DIA_LOCAL.fullmatch(texto):
            dia, mes, anio, hh, mm = (int(x or 0) for x in m.groups())
            return datetime(anio, mes, dia, hh, mm, tzinfo=LIMA)
        d = datetime.fromisoformat(texto.replace("Z", "+00:00")) if _DIA.match(texto) else None
    except ValueError:
        return None
    return d.replace(tzinfo=LIMA) if d and d.tzinfo is None else d


def _punto(geometria: Optional[dict]) -> Optional[tuple[float, float]]:
    """(latitud, longitud) del primer vértice, o ``None`` si no trae lugar."""
    c = (geometria or {}).get("coordinates")
    while isinstance(c, list) and c and isinstance(c[0], list):
        c = c[0]
    return (float(c[1]), float(c[0])) if isinstance(c, list) and len(c) >= 2 else None


def _dentro(p: Optional[tuple[float, float]], caja: tuple) -> bool:
    return p is not None and caja[0] <= p[0] <= caja[2] and caja[1] <= p[1] <= caja[3]


def _elementos(cuerpo: bytes) -> tuple[dict, list[dict]]:
    d = json.loads(cuerpo.decode("utf-8-sig"))
    if not isinstance(d["features"], list):
        raise ValueError("«features» no es una lista")
    return d, d["features"]


def _fechas(propias: list[dict]) -> list[Optional[str]]:
    """La más vieja y la más nueva de las fechas de cualquier campo (``[None, None]`` si ninguno trae una)."""
    todas = (fecha(v) for p in propias for v in p.values() if isinstance(v, str))
    hay = sorted(d for d in todas if d and d.year >= 2000)
    return [iso(hay[0]), iso(hay[-1])] if hay else [None, None]


def leer_capa(cuerpo: bytes, ahora: datetime) -> dict:
    """Una capa del GeoServer. ``filas`` es el total que declara, aunque se pidan pocas. La fecha es la más nueva de cualquiera de
    sus campos: de varias capas no se conocía ni el nombre de los campos."""
    d, filas = _elementos(cuerpo)
    propias = [f.get("properties") or {} for f in filas]
    puntos = [_punto(f.get("geometry")) for f in filas]
    total = d.get("totalFeatures")
    desde, ultima = _fechas(propias)
    return {"filas": total if isinstance(total, int) else len(filas), "desde": desde, "fecha": ultima,
            "ubicadas": round(sum(_dentro(p, CAJA_PERU) for p in puntos) / len(puntos), 4) if puntos else None,
            "claves": sorted({f"{p[0]:.2f},{p[1]:.2f}" for p in puntos if p}),
            "campos": sorted(propias[0]) if propias else []}


def _comparable(f: dict, ahora: datetime) -> bool:
    p, cuando = f["properties"], ahora.timestamp() - f["properties"]["time"] / 1000
    return (_dentro(_punto(f["geometry"]), CAJA_SISMOS) and (p["mag"] or 0) >= MAGNITUD
            and SISMOS_HASTA.total_seconds() < cuando < SISMOS_DESDE.total_seconds())


def leer_sismos(cuerpo: bytes, ahora: datetime) -> dict:
    """Los sismos del recuadro. La fecha es la hora en que el USGS armó el archivo: un día sin sismos no es un archivo viejo."""
    d, filas = _elementos(cuerpo)
    armado = datetime.fromtimestamp(d["metadata"]["generated"] / 1000, UTC)
    return {"filas": sum(_dentro(_punto(f["geometry"]), CAJA_SISMOS) for f in filas), "fecha": iso(armado),
            "claves": sorted(f["id"] for f in filas if _comparable(f, ahora))}


def leer_focos(cuerpo: bytes, ahora: datetime) -> dict:
    """Los focos de calor que caen en el recuadro del Perú. La fecha es la de la pasada más nueva sobre Sudamérica."""
    filas = list(csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig", errors="replace"))))
    ultima = max(f"{f['acq_date']} {f['acq_time'].zfill(4)}" for f in filas)
    return {"filas": sum(_dentro((float(f["latitude"]), float(f["longitude"])), CAJA_PERU) for f in filas),
            "fecha": iso(datetime.strptime(ultima, "%Y-%m-%d %H%M").replace(tzinfo=UTC))}


def leer_pagina(cuerpo: bytes, ahora: datetime) -> dict:
    """Una página: no se sabe qué fecha ni cuántas filas tiene."""
    return {"filas": None, "fecha": None}


LECTORES: dict[str, tuple[Callable[[bytes, datetime], dict], str]] = {
    "capa": (leer_capa, "json"), "sismos": (leer_sismos, "json"), "focos": (leer_focos, "text"), "pagina": (leer_pagina, "any")}


# --- En qué se aparta de la de hoy ----------------------------------------------------------------------------------------

def _ubicadas(c: dict, b: Optional[dict]) -> Optional[float]:
    """Qué parte de la muestra cae en el Perú. Vacía cuando la de hoy trae un aviso, no cubre nada; vacías las dos, no se sabe."""
    return c["ubicadas"] if c["filas"] else 0.0 if b and b["filas"] else None


def _claves(c: dict, b: Optional[dict]) -> Optional[float]:
    """Qué parte de lo que trae la de hoy (sismos, estaciones) está también en la candidata."""
    suyas = set(b["claves"]) if b else set()
    return round(len(suyas & set(c["claves"])) / len(suyas), 4) if suyas else None


def _focos(c: dict, b: Optional[dict]) -> Optional[float]:
    return round(min(1.0, c["filas"] / b["filas"]), 4) if b and b["filas"] else None


def _aviso(c: dict, b: Optional[dict]) -> Optional[float]:
    return float(bool(c["filas"])) if b and b["filas"] else None


COBERTURAS = {"ubicadas": _ubicadas, "claves": _claves, "focos": _focos, "aviso": _aviso}


def compara(fuente: dict, lectura: dict, base: Optional[dict]) -> dict:
    """``atraso_base_h``: horas que la candidata va detrás de la de hoy (negativo, delante)."""
    otra = base or {"filas": None, "fecha": None}
    return {"atraso_base_h": horas(otra["fecha"], lectura["fecha"]) if otra["fecha"] and lectura["fecha"] else None,
            "filas_mas_que_base": None if None in (otra["filas"], lectura["filas"]) else lectura["filas"] - otra["filas"],
            "cobertura": COBERTURAS[fuente["cobertura"]](lectura, base) if "cobertura" in fuente else None}


# --- Una ronda ------------------------------------------------------------------------------------------------------------

def siguiente_aviso(estado: dict, ahora: datetime) -> list[int]:
    """El número por el que se pregunta en esta ronda: de uno a seis más que el último conocido, porque la numeración salta
    algunos. En enero vuelve a empezar."""
    numero, anio = estado["aviso"]
    este = ahora.astimezone(LIMA).year
    return [(numero if anio == este else 0) + 1 + ahora.hour % 6, este]


def direccion(fuente: dict, estado: dict, ahora: datetime) -> Optional[str]:
    """La dirección de esta ronda, o ``None`` si todavía no hay qué pedir (la versión 2 espera a conocer un aviso)."""
    if fuente.get("aviso") == "siguiente":
        numero, anio = siguiente_aviso(estado, ahora)
        return map_url(numero, anio, 1, geometry=False)
    url, previo = fuente["url"], estado["fuentes"].get(fuente["id"], {})
    if fuente.get("aviso") == "conocido":
        if not estado.get("aviso_visto"):
            return None
        url += "&viewparams=qry:{0}_1_{1}".format(*estado["aviso"])
    if fuente.get("sin_geometria") and (campos := [c for c in previo.get("campos", ()) if c.isidentifier()]):
        url += "&propertyName=" + quote(",".join(campos), safe=",")
    return url


def negativa(r: Respuesta, clase: str) -> str:
    """Por qué una respuesta que no se pudo leer cuenta como un «no» de la fuente, o vacío."""
    if r.negada:
        return r.negada
    if clase == "challenge":
        return "verificación antirobots"
    if r.estado in (401, 403, 407, 451):
        return f"HTTP {r.estado}"
    texto = r.cuerpo[:4000].decode("utf-8", errors="replace")
    return "contestó que no está autorizado" if _NEGADO.search(texto) else ""


def _lee(fuente: dict, r: Respuesta, previo: dict, ahora: datetime) -> tuple[Optional[dict], str, str]:
    """(lectura, clase, motivo). Un 304 vale por la lectura anterior: la fuente contestó que nada cambió."""
    if r.estado == 304 and previo.get("lectura"):
        return previo["lectura"], "ok", "sin cambios"
    leer, espera = LECTORES[fuente["lector"]]
    clase, _, motivo = judge(r.estado, r.cuerpo, header(r.cabeceras, "content-type"), espera, r.error, r.cabeceras)
    if clase != "ok":
        return None, clase, motivo or r.error[:160]
    try:
        return leer(r.cuerpo, ahora), clase, ""
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:  # cambió de formato: se anota y se sigue
        return None, "ilegible", f"{type(exc).__name__}: {exc}"[:160]


def _recuerda(fuente: dict, r: Respuesta, lectura: Optional[dict], estado: dict, ahora: datetime) -> Optional[dict]:
    """Guarda lo que hace falta en la ronda siguiente y devuelve la lectura con que se comparan las demás."""
    suyo = estado["fuentes"].setdefault(fuente["id"], {})
    if lectura is None:
        if r.estado and r.estado < 500:
            suyo.pop("campos", None)  # pedir campos que ya no existen falla siempre: se vuelven a aprender
        return None
    if fuente.get("aviso") == "siguiente":
        if not lectura["filas"]:
            return suyo.get("lectura")  # aún no hay aviso nuevo: rige el último conocido
        estado.update(aviso=siguiente_aviso(estado, ahora), aviso_visto=True)
    if r.estado != 304:
        suyo.update(etag=header(r.cabeceras, "etag"), modificado=header(r.cabeceras, "last-modified"))
    suyo["lectura"] = lectura
    if lectura.get("campos"):
        suyo["campos"] = lectura["campos"]
    return lectura


def condicional(previo: dict) -> dict:
    """Cabeceras para que un archivo que no cambió no viaje otra vez."""
    pares = (("If-None-Match", previo.get("etag")), ("If-Modified-Since", previo.get("modificado")))
    return {k: v for k, v in pares if v}


def _anota(fuente: dict, r: Respuesta, leido: tuple, base: Optional[dict], ahora: datetime) -> dict:
    lectura, clase, motivo = leido
    fila = {"hora": iso(ahora), "id": fuente["id"], "contesta": lectura is not None, "estado": r.estado, "clase": clase,
            "motivo": motivo, "ms": r.ms, "bytes": len(r.cuerpo),
            "huella": hashlib.sha256(r.cuerpo).hexdigest()[:12] if r.cuerpo else None}
    vacia = {"filas": None, "fecha": None, "desde": None}
    datos = {k: (lectura or vacia).get(k) for k in vacia}
    dif = compara(fuente, lectura, base) if lectura else dict.fromkeys(("atraso_base_h", "filas_mas_que_base", "cobertura"))
    return {**fila, **datos, "edad_h": horas(iso(ahora), datos["fecha"]) if datos["fecha"] else None, **dif}


def _detiene(fuente: dict, motivo: str, clase: str, config: dict, estado: dict, ahora: datetime) -> None:
    """La fuente dijo que no: no se le vuelve a pedir. Una verificación antirobots es del servidor entero."""
    servidor = _servidor(fuente)
    suyas = [f for f in config["fuentes"] if clase == "challenge" and _servidor(f) == servidor] or [fuente]
    for f in suyas:
        estado["detenidas"].setdefault(f["id"], {"hora": iso(ahora), "motivo": motivo})


def _servidor(fuente: dict) -> str:
    return urlsplit(fuente.get("url") or map_url(1, 2026, 1, geometry=False)).hostname or ""


def nuevo_estado(config: dict, ahora: datetime) -> dict:
    return {"esquema": "vigilancia-estado/1", "inicio": iso(ahora), "fin": iso(ahora + timedelta(days=config["dias"])), "ronda": "",
            "aviso": config["aviso_conocido"], "fuentes": {}, "detenidas": {}}


def le_toca(estado: dict, ahora: datetime) -> bool:
    """Una ronda por hora de reloj, hasta el último día: dos relojes la piden y el segundo no hace nada."""
    return iso(ahora)[:13] != estado["ronda"] and ahora < desde_iso(estado["fin"])


def _que_pedir(fuente: dict, estado: dict, ahora: datetime, callados: set[str]) -> Optional[str]:
    if fuente["id"] in estado["detenidas"] or _servidor(fuente) in callados:
        return None
    return direccion(fuente, estado, ahora)


def _campos_nuevos(lectura: Optional[dict], previo: dict) -> set[str]:
    return set((lectura or {}).get("campos", ())) - set(previo.get("campos", ()))


def ronda(config: dict, estado: dict, ahora: datetime, pedir: Callable[[str, dict], Respuesta]) -> tuple[list[dict], dict[str, bytes]]:
    """Pide una vez cada fuente que sigue en pie, las de hoy primero. Cambia ``estado``. Devuelve las filas y, de las capas cuyos
    campos no se conocían, la respuesta entera, para revisarlas a mano."""
    filas, muestras, leidas, callados = [], {}, {}, set()
    for fuente in sorted(config["fuentes"], key=lambda f: f["rol"] != "base"):
        url = _que_pedir(fuente, estado, ahora, callados)
        if url is None:
            continue
        previo = dict(estado["fuentes"].get(fuente["id"], {}))
        r = pedir(url, condicional(previo) if "aviso" not in fuente else {})
        leido = _lee(fuente, r, previo, ahora)
        leidas[fuente["id"]] = lectura = _recuerda(fuente, r, leido[0], estado, ahora)
        filas.append(_anota(fuente, r, leido, leidas.get(fuente.get("base", "")), ahora))
        motivo = negativa(r, leido[1]) if leido[0] is None else ""
        if motivo:
            _detiene(fuente, motivo, leido[1], config, estado, ahora)
        if motivo or r.estado == 429:
            callados.add(_servidor(fuente))  # dijo que no, o que son muchos pedidos: nada más de ese servidor en esta ronda
        if _campos_nuevos(lectura, previo):
            muestras[fuente["id"]] = r.cuerpo
    estado["ronda"] = iso(ahora)[:13]
    return filas, muestras


# --- El resultado -----------------------------------------------------------------------------------------------------------

def percentil(valores: list[float], p: float) -> Optional[float]:
    """El valor que no superan ``p`` de cada uno (rango más cercano)."""
    return sorted(valores)[max(0, math.ceil(p * len(valores)) - 1)] if valores else None


def medidas(filas: list[dict]) -> dict:
    def con(k: str) -> list:
        return [f[k] for f in filas if f[k] is not None]
    coberturas = con("cobertura")
    return {"pedidas": len(filas), "contesta": round(sum(con("contesta")) / len(filas), 4) if filas else None,
            "edad_p90": percentil(con("edad_h"), 0.9), "atraso_p90": percentil(con("atraso_base_h"), 0.9),
            "fechas": len(set(con("fecha"))), "cobertura": round(sum(coberturas) / len(coberturas), 4) if coberturas else None}


def _frente(a: Optional[float], b: Optional[float], junta: Callable[[float, float], float]) -> Optional[float]:
    return round(junta(a, b), 4) if a is not None and b else None


#: Cada criterio de ``fuentes.json``: cómo se mide con las cuentas de la candidata y las de la fuente de hoy. Los ``_min`` piden
#: esa cifra o más; los ``_max_h``, esas horas o menos.
CRITERIOS: dict[str, Callable[[dict, dict], Optional[float]]] = {
    "contesta_min": lambda c, b: c["contesta"],
    "contesta_frente_base_min": lambda c, b: _frente(c["contesta"], b["contesta"], lambda x, y: x - y),
    "edad_p90_max_h": lambda c, b: c["edad_p90"],
    "atraso_base_p90_max_h": lambda c, b: c["atraso_p90"],
    "fechas_min": lambda c, b: c["fechas"],
    "fechas_frente_base_min": lambda c, b: _frente(c["fechas"], b["fechas"], lambda x, y: x / y),
    "cobertura_min": lambda c, b: c["cobertura"],
}


def cumple(nombre: str, medido: Optional[float], umbral: float) -> Optional[bool]:
    if medido is None:
        return None
    return medido >= umbral if nombre.endswith("_min") else medido <= umbral


def _veredicto(fuente: dict, estado: dict, pedidas: int, minimo: int, dichos: list[Optional[bool]]) -> str:
    if fuente["id"] in estado["detenidas"]:
        return f"detenida: {estado['detenidas'][fuente['id']]['motivo']}"
    if pedidas < minimo:
        return "faltan datos"
    if False in dichos:
        return "no alcanza"
    if None in dichos:
        return "faltan datos"
    return "contesta; faltan sus datos" if fuente.get("solo_alcance") else "como la de hoy"


def resumen(config: dict, estado: dict, filas: list[dict]) -> list[dict]:
    """Cada candidata con sus cuentas, sus criterios y el veredicto."""
    cuentas = {f["id"]: medidas([x for x in filas if x["id"] == f["id"]]) for f in config["fuentes"]}
    out = []
    for f in (f for f in config["fuentes"] if f["rol"] == "candidata"):
        suyas, base = cuentas[f["id"]], cuentas.get(f.get("base", ""), medidas([]))
        criterios = [{"criterio": k, "umbral": u, "medido": (m := CRITERIOS[k](suyas, base)), "cumple": cumple(k, m, u)}
                     for k, u in f["criterio"].items()]
        out.append({"id": f["id"], "nombre": f["nombre"], "medidas": suyas, "criterios": criterios,
                    "veredicto": _veredicto(f, estado, suyas["pedidas"], config["rondas_min"], [c["cumple"] for c in criterios])})
    return out


def en_tabla(estado: dict, fuentes: list[dict]) -> str:
    """El resumen para leer: una fila por candidata, con lo que no cumple."""
    def falta(f: dict) -> str:
        malos = [f"`{c['criterio']}` {c['medido']} (se pide {c['umbral']})" for c in f["criterios"] if c["cumple"] is False]
        return "; ".join(malos) or "—"
    filas = [f"| {f['nombre']} | {f['medidas']['pedidas']} | {f['medidas']['contesta']} | {f['veredicto']} | {falta(f)} |" for f in fuentes]
    return "\n".join([f"# Vigilancia de fuentes, del {estado['inicio']} al {estado['fin']}", "", f"Última ronda: {estado['ronda']} UTC.", "",
                      "| Fuente | Pedidos | Contestó | Veredicto | Lo que no cumple |", "|---|---|---|---|---|", *filas, ""])
