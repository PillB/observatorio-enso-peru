"""Vigilancia de fuentes que podrían reemplazar o respaldar a las de hoy (docs/vigilancia-fuentes.md).

Durante dos semanas se pide una vez por hora cada fuente de ``data/vigilancia/fuentes.json`` y se anota si contestó, con
qué código, la fecha que traen sus datos, cuántas filas, cuánto pesa y en qué se aparta de la fuente que hoy usa el
sitio. Qué cuenta como «igual de buena» está escrito en ese archivo desde antes de empezar: ``resumen`` solo lo aplica.

Un «no autorizado», una verificación antirobots o un robots.txt que lo prohíbe fuera de los servidores del Estado peruano
terminan la vigilancia de esa fuente. Un 403 visto solo desde la nube no: queda «falta probar desde el Perú», y la termina si allá
también se rechaza el mismo nombre (AGENT.md, «When a source refuses us»). No se busca otra ruta ni se cambia de nombre.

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
from urllib.parse import urlsplit

from .nombre import UA
from .reach import header, judge
from .tablero.ext_base import LIMA, UTC, desde_iso, iso

#: Recuadro del Perú (latitud y longitud mínimas y máximas), con un margen de un décimo de grado.
CAJA_PERU = (-18.5, -81.5, 0.1, -68.5)
#: El recuadro y la magnitud de la consulta de sismos de hoy; el resumen semanal empieza en 4,5.
CAJA_SISMOS, MAGNITUD = (-20.0, -84.0, 1.0, -68.0), 4.5
#: Los dos catálogos se arman a horas distintas: se comparan los sismos de hace más de una hora y de menos de siete días.
SISMOS_DESDE, SISMOS_HASTA = timedelta(days=7) - timedelta(hours=1), timedelta(hours=1)
#: Cada cuántas horas se vuelve a pedir, desde el mismo lugar y con el mismo nombre, lo que falta probar desde el Perú.
OTRA_VEZ_H = 24
#: Cuánto puede ir por delante del reloj una fecha que todavía cuenta como vigente: los relojes no son iguales.
ADELANTO_H = 1
#: Los rayos del GOES-19 llegan en un archivo cada 20 segundos, unos 15 segundos después de cerrarlo. Se mira qué archivos hay de los
#: diez minutos que terminaron hace uno, para no contar como faltante el que todavía está en camino.
RAYOS_CADA_S, RAYOS_VENTANA, RAYOS_ESPERA = 20, timedelta(minutes=10), timedelta(minutes=1)
#: Cuándo empieza y cuándo termina lo que vio un archivo: año, día del año, hora, minuto, segundo y décima.
_ARCHIVO_RAYOS = re.compile(r"<Key>[^<]*/OR_GLM-L2-LCFA_G19_s(\d{13})\d_e(\d{13})\d_c\d{14}\.nc</Key>")
#: Un servidor que niega una capa con un texto, sea cual sea el código. Los otros dos también los escribe un servidor que se cayó
#: (un 502 que copia el «Forbidden» de otro, una base de datos con «Access denied»): en un 5xx no cuentan.
_NEGADO = re.compile(r"no autorizad|sin autorizaci|acceso denegado|not authorized|unauthorized", re.I)
_NEGADO_SIN_CAIDA = re.compile(r"access denied|forbidden", re.I)
#: Una hora escrita sin decir de qué zona es, y cuántas horas más vieja sería si fuera UTC y no de Lima.
_SIN_ZONA, HORAS_UTC = re.compile(r"\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?"), 5
#: Campos que pueden ser una fecha aunque vengan como número.
_CAMPO_FECHA = re.compile(r"fec|fch|date|hora|time", re.I)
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


def sin_zona(texto: str) -> bool:
    """Si es una hora que no dice su zona: leída como de Lima puede salir cinco horas más nueva de lo que es."""
    partes = re.split(r"[T ]", texto.strip(), maxsplit=1)
    return len(partes) == 2 and bool(_SIN_ZONA.fullmatch(partes[1].strip()))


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


def _fechas(propias: list[dict]) -> dict:
    """La más vieja y la más nueva de las fechas de cualquier campo, y si la más nueva es una hora que no dice su zona."""
    todas = ((fecha(v), sin_zona(v)) for p in propias for v in p.values() if isinstance(v, str))
    hay = sorted((d, z) for d, z in todas if d and d.year >= 2000)
    return {"desde": iso(hay[0][0]), "fecha": iso(hay[-1][0]), "sin_zona": hay[-1][1]} if hay else {"desde": None, "fecha": None}


def _por_campo(pares: list[tuple]) -> dict[str, list]:
    juntos: dict[str, set] = {}
    for campo, valor in pares:
        juntos.setdefault(campo, set()).add(valor)
    return {campo: sorted(valores) for campo, valores in juntos.items()}


def _dibuja(elemento: dict) -> str:
    return (elemento.get("geometry") or {}).get("type", "nada")


def muestra(cuerpo: bytes) -> dict:
    """Lo que se guarda en público de una capa cuyos campos no se conocían: sus nombres, de qué clase es cada uno, cómo escribe las
    fechas y qué dibuja. Los demás valores no, porque nadie los ha mirado y podrían ser datos de una persona."""
    _, filas = _elementos(cuerpo)
    pares = [(k, v) for f in filas for k, v in (f.get("properties") or {}).items()]
    fechas = _por_campo([(k, v) for k, v in pares if _es_fecha(k, v)])
    return {"campos": _por_campo([(k, type(v).__name__) for k, v in pares]),
            "fechas": {k: v[-5:] for k, v in fechas.items()}, "dibuja": sorted(set(map(_dibuja, filas)))}


def _es_fecha(campo: str, valor: object) -> bool:
    return bool(fecha(valor)) if isinstance(valor, str) else isinstance(valor, (int, float)) and bool(_CAMPO_FECHA.search(campo))


def _contenido(filas: list[dict]) -> str:
    """Una marca de lo que dicen y dibujan las filas, sin su orden ni lo que el GeoServer inventa en cada respuesta (el ``id`` de
    una vista y la hora en que contestó): con la ``huella`` de todo el cuerpo, una capa detenida parecería cambiar en cada ronda."""
    textos = sorted(json.dumps([f.get("properties"), f.get("geometry")], sort_keys=True) for f in filas)
    return hashlib.sha256("\n".join(textos).encode()).hexdigest()[:12]


def _al_dia(filas: list[dict]) -> dict[str, str]:
    """La fecha más nueva de cada lugar que trae una: en una misma capa puede haber filas de hoy y de hace dos años."""
    lugares: dict[str, str] = {}
    for f in filas:
        lugar, suya = _clave(f), _fechas([f.get("properties") or {}])["fecha"]
        if lugar and suya:
            lugares[lugar] = max(suya, lugares.get(lugar, ""))
    return lugares


def _clave(elemento: dict) -> str:
    p = _punto(elemento.get("geometry"))
    return f"{p[0]:.2f},{p[1]:.2f}" if p else ""


def leer_capa(cuerpo: bytes, ahora: datetime) -> dict:
    """Una capa del GeoServer. ``filas`` es el total que declara, aunque se pidan pocas. La fecha es la más nueva de cualquiera de
    sus campos: de varias capas no se conocía ni el nombre de los campos."""
    d, filas = _elementos(cuerpo)
    propias = [f.get("properties") or {} for f in filas]
    puntos = [_punto(f.get("geometry")) for f in filas]
    total = d.get("totalFeatures")
    return {"filas": total if isinstance(total, int) else len(filas), **_fechas(propias),
            "ubicadas": round(sum(_dentro(p, CAJA_PERU) for p in puntos) / len(puntos), 4) if puntos else None,
            "claves": sorted({_clave(f) for f in filas} - {""}), "lugares": _al_dia(filas), "contenido": _contenido(filas),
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


def leer_rayos(cuerpo: bytes, ahora: datetime) -> dict:
    """La lista de archivos de rayos del GOES-19 (NOAA). No se baja ninguno: la lista dice hasta qué segundo hay datos y cuántos
    archivos faltan. ``filas`` son los de la ventana; una lista vacía es que el satélite no mandó nada."""
    texto = cuerpo.decode("utf-8")
    if "<ListBucketResult" not in texto:
        raise ValueError("no es la lista de archivos de la NOAA")
    pares = [tuple(datetime.strptime(x, "%Y%j%H%M%S").replace(tzinfo=UTC) for x in m) for m in _ARCHIVO_RAYOS.findall(texto)]
    if "<Key>" in texto and not pares:
        raise ValueError("los archivos de rayos ya no se llaman como antes")
    hasta = ahora - RAYOS_ESPERA
    return {"filas": len({a for a, _ in pares if hasta - RAYOS_VENTANA <= a < hasta}), "fecha": iso(max(b for _, b in pares)) if pares else None}


def leer_pagina(cuerpo: bytes, ahora: datetime) -> dict:
    """Una página: no se sabe qué fecha ni cuántas filas tiene."""
    return {"filas": None, "fecha": None}


LECTORES: dict[str, tuple[Callable[[bytes, datetime], dict], str]] = {
    "capa": (leer_capa, "json"), "sismos": (leer_sismos, "json"), "focos": (leer_focos, "text"), "rayos": (leer_rayos, "any"),
    "pagina": (leer_pagina, "any")}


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


def _archivos(c: dict, b: Optional[dict]) -> Optional[float]:
    """Qué parte de los archivos que el satélite tenía que mandar en la ventana está."""
    return round(c["filas"] * RAYOS_CADA_S / RAYOS_VENTANA.total_seconds(), 4)


COBERTURAS = {"ubicadas": _ubicadas, "claves": _claves, "focos": _focos, "archivos": _archivos}


def vigentes(fuente: dict, lectura: dict, ahora: datetime) -> Optional[int]:
    """En cuántos lugares lo que dice la fuente tiene ``vigente_h`` horas o menos. Se cuenta con la hora de esta ronda."""
    if "vigente_h" not in fuente:
        return None
    return sum(-ADELANTO_H <= horas(iso(ahora), f) <= fuente["vigente_h"] for f in lectura["lugares"].values())


def compara(fuente: dict, lectura: dict, base: Optional[dict]) -> dict:
    """``atraso_base_h``: horas que la candidata va detrás de la de hoy (negativo, delante). ``duda_base_h``: cuántas más serían si
    las horas que no dicen su zona fueran UTC."""
    otra = base or {"filas": None, "fecha": None}
    duda = HORAS_UTC * (bool(lectura.get("sin_zona")) - bool(otra.get("sin_zona")))
    return {"atraso_base_h": horas(otra["fecha"], lectura["fecha"]) if otra["fecha"] and lectura["fecha"] else None,
            "duda_base_h": duda,
            "filas_mas_que_base": None if None in (otra["filas"], lectura["filas"]) else lectura["filas"] - otra["filas"],
            "cobertura": COBERTURAS[fuente["cobertura"]](lectura, base) if "cobertura" in fuente else None}


# --- Una ronda ------------------------------------------------------------------------------------------------------------

def negativa(r: Respuesta, clase: str) -> tuple[str, bool]:
    """Por qué una respuesta que no se pudo leer cuenta como un «no» de la fuente, o vacío, y si es definitivo. Un rechazo que no
    dice más puede ser por el lugar desde donde se pide: falta probar desde el Perú."""
    if r.negada:
        return r.negada, True
    if clase == "challenge":
        return "verificación antirobots", True
    texto = r.cuerpo[:4000].decode("utf-8", errors="replace")
    if r.estado in (401, 407) or _NEGADO.search(texto):
        return "contestó que no está autorizado", True
    if r.estado in (403, 451):
        return f"HTTP {r.estado}", False
    return ("contestó que no permite el acceso" if (r.estado or 0) < 500 and _NEGADO_SIN_CAIDA.search(texto) else ""), False


def _lee(fuente: dict, r: Respuesta, previo: dict, ahora: datetime) -> tuple[Optional[dict], str, str]:
    """(lectura, clase, motivo). Un 304 vale por la lectura anterior: la fuente contestó que nada cambió."""
    if r.estado == 304 and previo.get("lectura"):
        return previo["lectura"], "ok", "sin cambios"
    leer, espera = LECTORES[fuente["lector"]]
    try:
        clase, _, motivo = judge(r.estado, r.cuerpo, header(r.cabeceras, "content-type"), espera, r.error, r.cabeceras)
        return (leer(r.cuerpo, ahora), clase, "") if clase == "ok" else (None, clase, motivo or r.error[:160])
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError, csv.Error) as exc:  # cambió de formato: se anota y se sigue
        return None, "ilegible", f"{type(exc).__name__}: {exc}"[:160]


def _recuerda(fuente: dict, r: Respuesta, lectura: Optional[dict], estado: dict) -> Optional[dict]:
    """Guarda lo que hace falta en la ronda siguiente y devuelve la lectura con que se comparan las demás."""
    suyo = estado["fuentes"].setdefault(fuente["id"], {})
    if lectura is None:
        return None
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


def _anota(fuente: dict, r: Respuesta, leido: tuple, base: Optional[dict], ahora: datetime, lugar: str) -> dict:
    lectura, clase, motivo = leido
    fila = {"hora": iso(ahora), "id": fuente["id"], "lugar": lugar, "nombre": UA, "contesta": lectura is not None, "estado": r.estado, "clase": clase,
            "motivo": motivo, "ms": r.ms, "bytes": len(r.cuerpo),
            "huella": hashlib.sha256(r.cuerpo).hexdigest()[:12] if r.cuerpo else None}
    vacia = {"filas": None, "fecha": None, "desde": None, "contenido": None}
    datos = {k: (lectura or vacia).get(k) for k in vacia}
    dif = compara(fuente, lectura, base) if lectura else dict.fromkeys(("atraso_base_h", "duda_base_h", "filas_mas_que_base", "cobertura"))
    return {**fila, **datos, "sin_zona": bool((lectura or {}).get("sin_zona")), "edad_h": horas(iso(ahora), datos["fecha"]) if datos["fecha"] else None,
            "vigentes": vigentes(fuente, lectura, ahora) if lectura else None, **dif}


def _detiene(ids: list[str], motivo: str, estado: dict, ahora: datetime) -> None:
    """No se les vuelve a pedir."""
    for i in ids:
        estado["por_probar"].pop(i, None)
        estado["detenidas"].setdefault(i, {"hora": iso(ahora), "motivo": motivo})


def _espera_al_peru(ids: list[str], motivo: str, estado: dict, ahora: datetime, lugar: str) -> None:
    """Solo se sabe que rechaza a este lugar con este nombre. Se le vuelve a pedir una vez al día, no cada hora."""
    for i in (i for i in ids if i not in estado["detenidas"]):
        no = estado["por_probar"].setdefault(i, {"hora": iso(ahora), "motivo": motivo, "lugar": lugar, "nombre": UA})
        no["ultima"] = iso(ahora)


def _alcanza(fuente: dict, motivo: str, config: dict, estado: dict) -> list[str]:
    """A cuáles vale un «no». Una verificación antirobots es del servidor entero, y también el segundo «no» de un servidor que nunca
    ha dejado leer nada."""
    suyas = [f["id"] for f in config["fuentes"] if _servidor(f) == _servidor(fuente)]
    otro_no = any(i in estado["detenidas"] or i in estado["por_probar"] for i in suyas if i != fuente["id"])
    alguna_vez = any("lectura" in estado["fuentes"].get(i, {}) for i in suyas)
    return suyas if "antirobots" in motivo or (otro_no and not alguna_vez) else [fuente["id"]]


def _aparta(fuente: dict, motivo: str, definitivo: bool, config: dict, estado: dict, ahora: datetime, lugar: str) -> None:
    ids = _alcanza(fuente, motivo, config, estado)
    if definitivo:
        _detiene(ids, motivo, estado, ahora)
    else:
        _espera_al_peru(ids, motivo, estado, ahora, lugar)


def desde_el_peru(config: dict, estado: dict, ahora: datetime) -> None:
    """Aplica lo que alguien probó una vez desde el Perú y escribió en ``desde_peru``. Solo cuenta lo posterior al rechazo de la nube y
    con el mismo nombre: con otro, no se sabría si la causa es el lugar o el nombre."""
    for x in config["desde_peru"]:
        no = estado["por_probar"].get(x["id"])
        if not no or x["nombre"] != no["nombre"] or desde_iso(x["hora"]) < desde_iso(no["hora"]):
            continue
        if x["rechaza"]:
            _detiene([x["id"]], f"{no['motivo']} desde {no['lugar']} y {x['motivo']} desde el Perú", estado, ahora)
        else:
            no["contesta_en_peru"] = x["hora"]


def _servidor(fuente: dict) -> str:
    return urlsplit(fuente["url"]).hostname or ""


def nuevo_estado(config: dict, ahora: datetime) -> dict:
    return {"esquema": "vigilancia-estado/1", "inicio": iso(ahora), "fin": iso(ahora + timedelta(days=config["dias"])), "ronda": "",
            "fuentes": {}, "detenidas": {}, "por_probar": {}}


def le_toca(estado: dict, ahora: datetime) -> bool:
    """Una ronda por hora de reloj, hasta el último día: dos relojes la piden y el segundo no hace nada."""
    return iso(ahora)[:13] != estado["ronda"] and ahora < desde_iso(estado["fin"])


def _espera_su_dia(fuente: dict, estado: dict, ahora: datetime) -> bool:
    no = estado["por_probar"].get(fuente["id"])
    return bool(no) and horas(iso(ahora), no["ultima"]) < OTRA_VEZ_H


def direccion(fuente: dict, ahora: datetime) -> str:
    """La dirección que se pide. ``{desde}``, en la de los rayos, es el minuto en que empieza la ventana: carpeta y archivo."""
    return fuente["url"].replace("{desde}", f"{ahora.astimezone(UTC) - RAYOS_ESPERA - RAYOS_VENTANA:%Y/%j/%H/OR_GLM-L2-LCFA_G19_s%Y%j%H%M}")


def _que_pedir(fuente: dict, estado: dict, ahora: datetime, callados: set[str]) -> Optional[str]:
    if fuente["id"] in estado["detenidas"] or _servidor(fuente) in callados or _espera_su_dia(fuente, estado, ahora):
        return None
    return direccion(fuente, ahora)


def _campos_nuevos(lectura: Optional[dict], previo: dict) -> set[str]:
    return set((lectura or {}).get("campos", ())) - set(previo.get("campos", ()))


def _escucha(fuente: dict, r: Respuesta, leido: tuple, config: dict, estado: dict, ahora: datetime, lugar: str) -> bool:
    """Si ya no hay que pedirle nada a ese servidor en esta ronda: dijo que no, o que son muchos pedidos."""
    lectura, clase, _ = leido
    if lectura is not None:
        estado["por_probar"].pop(fuente["id"], None)
        return False
    motivo, definitivo = negativa(r, clase)
    if motivo:
        _aparta(fuente, motivo, definitivo, config, estado, ahora, lugar)
    return bool(motivo) or r.estado == 429


def ronda(config: dict, estado: dict, ahora: datetime, pedir: Callable[[str, dict], Respuesta],
          lugar: str = "la nube") -> tuple[list[dict], dict[str, dict]]:
    """Pide una vez cada fuente que sigue en pie, las de hoy primero. Cambia ``estado``. Devuelve las filas y la ``muestra`` de cada
    capa cuyos campos no se conocían, para revisarla a mano."""
    desde_el_peru(config, estado, ahora)
    filas, muestras, leidas, callados = [], {}, {}, set()
    for fuente in sorted(config["fuentes"], key=lambda f: f["rol"] != "base"):
        url = _que_pedir(fuente, estado, ahora, callados)
        if url is None:
            continue
        previo = dict(estado["fuentes"].get(fuente["id"], {}))
        r = pedir(url, condicional(previo))
        leido = _lee(fuente, r, previo, ahora)
        leidas[fuente["id"]] = lectura = _recuerda(fuente, r, leido[0], estado)
        filas.append(_anota(fuente, r, leido, leidas.get(fuente.get("base", "")), ahora, lugar))
        if _escucha(fuente, r, leido, config, estado, ahora, lugar):
            callados.add(_servidor(fuente))
        if _campos_nuevos(lectura, previo):
            muestras[fuente["id"]] = muestra(r.cuerpo)
    estado["ronda"] = iso(ahora)[:13]
    return filas, muestras


# --- El resultado -----------------------------------------------------------------------------------------------------------

def percentil(valores: list[float], p: float) -> Optional[float]:
    """El valor que no superan ``p`` de cada uno (rango más cercano)."""
    return sorted(valores)[max(0, math.ceil(p * len(valores)) - 1)] if valores else None


def medidas(filas: list[dict], utc: bool = False) -> dict:
    """Las cuentas de una fuente. ``utc``: con las horas que no dicen su zona leídas como UTC, y no como de Lima."""
    def con(k: str) -> list:
        return [f[k] for f in filas if f[k] is not None]
    coberturas = con("cobertura")
    edades = [f["edad_h"] + HORAS_UTC * (utc and f["sin_zona"]) for f in filas if f["edad_h"] is not None]
    atrasos = [f["atraso_base_h"] + (f["duda_base_h"] if utc else 0) for f in filas if f["atraso_base_h"] is not None]
    return {"pedidas": len(filas), "contesta": round(sum(con("contesta")) / len(filas), 4) if filas else None,
            "edad_p10": percentil(edades, 0.1), "edad_p90": percentil(edades, 0.9),
            "atraso_p10": percentil(atrasos, 0.1), "atraso_p90": percentil(atrasos, 0.9),
            "fechas": len(set(con("fecha"))), "contenidos": len(set(con("contenido"))), "vigentes_p10": percentil(con("vigentes"), 0.1),
            "cobertura": round(sum(coberturas) / len(coberturas), 4) if coberturas else None}


def _frente(a: Optional[float], b: Optional[float], junta: Callable[[float, float], float]) -> Optional[float]:
    return round(junta(a, b), 4) if a is not None and b else None


#: Cada criterio de ``fuentes.json``: cómo se mide con las cuentas de la candidata y las de la fuente de hoy. Los ``_min`` piden
#: esa cifra o más; los ``_max_h``, esas horas o menos. Los ``_piso_h`` cuidan a los ``_max_h``: una fecha más adelante que eso no es
#: una fuente al día, es una fecha mal leída o mal escrita, y con ella no se juzga.
CRITERIOS: dict[str, Callable[[dict, dict], Optional[float]]] = {
    "contesta_min": lambda c, b: c["contesta"],
    "contesta_frente_base_min": lambda c, b: _frente(c["contesta"], b["contesta"], lambda x, y: x - y),
    "edad_p90_max_h": lambda c, b: c["edad_p90"],
    "edad_p10_piso_h": lambda c, b: c["edad_p10"],
    "atraso_base_p90_max_h": lambda c, b: c["atraso_p90"],
    "atraso_base_p10_piso_h": lambda c, b: c["atraso_p10"],
    "fechas_min": lambda c, b: c["fechas"],
    "fechas_frente_base_min": lambda c, b: _frente(c["fechas"], b["fechas"], lambda x, y: x / y),
    "contenidos_min": lambda c, b: c["contenidos"],
    "vigentes_p10_min": lambda c, b: c["vigentes_p10"],
    "cobertura_min": lambda c, b: c["cobertura"],
}


def cumple(nombre: str, medido: Optional[float], umbral: float) -> Optional[bool]:
    """``None``: no se puede saber."""
    if medido is None:
        return None
    if nombre.endswith("_piso_h"):
        return medido >= umbral or None
    return medido >= umbral if nombre.endswith("_min") else medido <= umbral


def _criterio(nombre: str, umbral: float, fuente: dict, lima: tuple[dict, dict], utc: tuple[dict, dict]) -> dict:
    """Un criterio medido. Si la hora no dice su zona se juzga de las dos maneras, y solo vale lo que da igual en ambas, salvo que
    ``fuentes.json`` ya diga la zona (``zona``), averiguada a mano."""
    lecturas = {"Lima": [lima], "UTC": [utc]}.get(fuente.get("zona", ""), [lima, utc])
    medidos = [CRITERIOS[nombre](*x) for x in lecturas]
    dichos = {cumple(nombre, m, umbral) for m in medidos}
    if len(dichos) > 1:
        dicho, duda = None, "la hora no dice su zona"
    else:
        dicho = dichos.pop()
        duda = "" if dicho is not None else "sin medir" if medidos[0] is None else "fecha demasiado adelantada"
    return {"criterio": nombre, "umbral": umbral, "medido": medidos[0], "cumple": dicho, "duda": duda}


def _apartada(quien: Optional[str], estado: dict) -> str:
    """Por qué no se le está pidiendo cada hora, o vacío."""
    if no := estado["detenidas"].get(quien):
        return f"detenida: {no['motivo']}"
    if no := estado["por_probar"].get(quien):
        que = "contesta desde el Perú" if "contesta_en_peru" in no else "falta probar desde el Perú"
        return f"{que}: {no['motivo']} desde {no['lugar']}"
    return ""


def _veredicto(fuente: dict, estado: dict, pedidas: int, minimo: int, dichos: list[Optional[bool]]) -> str:
    if suya := _apartada(fuente["id"], estado):
        return suya
    if la_de_hoy := _apartada(fuente.get("base"), estado):
        return f"sin comparación: la de hoy, {la_de_hoy}"
    if pedidas < minimo:
        return "faltan datos"
    if False in dichos:
        return "no alcanza"
    if None in dichos:
        return "faltan datos"
    return fuente.get("si_cumple", "como la de hoy")


def resumen(config: dict, estado: dict, filas: list[dict]) -> list[dict]:
    """Cada candidata con sus cuentas, sus criterios y el veredicto."""
    suyas = {f["id"]: [x for x in filas if x["id"] == f["id"]] for f in config["fuentes"]}
    cuentas = {k: (medidas(v), medidas(v, utc=True)) for k, v in suyas.items()}
    ninguna = medidas([])
    out = []
    for f in (f for f in config["fuentes"] if f["rol"] == "candidata"):
        lima, utc = zip(cuentas[f["id"]], cuentas.get(f.get("base", ""), (ninguna, ninguna)))
        criterios = [_criterio(k, u, f, lima, utc) for k, u in f["criterio"].items()]
        out.append({"id": f["id"], "nombre": f["nombre"], "medidas": lima[0], "criterios": criterios,
                    "veredicto": _veredicto(f, estado, lima[0]["pedidas"], config["rondas_min"], [c["cumple"] for c in criterios])})
    return out


def por_avisar(config: dict, estado: dict, ahora: datetime) -> list[str]:
    """Lo que del último día espera a una persona: las que hay que probar desde el Perú y las de hoy que se detuvieron, con las
    candidatas que se quedan sin comparación."""
    def reciente(f: dict) -> bool:
        no = estado["por_probar"].get(f["id"]) or (estado["detenidas"].get(f["id"]) if f["rol"] == "base" else None)
        return bool(no) and horas(iso(ahora), no["hora"]) < 24

    def sin_comparar(f: dict) -> str:
        suyas = ", ".join(c["id"] for c in config["fuentes"] if c.get("base") == f["id"])
        return f". Se quedan sin comparación: {suyas}" if suyas else ""
    return [f"{f['id']}, {_apartada(f['id'], estado)}{sin_comparar(f)}" for f in config["fuentes"] if reciente(f)]


def en_tabla(estado: dict, fuentes: list[dict]) -> str:
    """El resumen para leer: una fila por candidata, con lo que no cumple y lo que no se pudo saber."""
    def falta(f: dict) -> str:
        malos = [f"`{c['criterio']}` {c['medido']} ({c['duda'] or 'se pide ' + str(c['umbral'])})" for c in f["criterios"] if not c["cumple"]]
        return "; ".join(malos) or "—"
    filas = [f"| {f['nombre']} | {f['medidas']['pedidas']} | {f['medidas']['contesta']} | {f['veredicto']} | {falta(f)} |" for f in fuentes]
    return "\n".join([f"# Vigilancia de fuentes, del {estado['inicio']} al {estado['fin']}", "", f"Última ronda: {estado['ronda']} UTC.", "",
                      "| Fuente | Pedidos | Contestó | Veredicto | Lo que no cumple o no se sabe |", "|---|---|---|---|---|", *filas, ""])
