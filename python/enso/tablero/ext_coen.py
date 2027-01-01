"""Fallecidos, desaparecidos y viviendas destruidas por las lluvias, de los reportes de emergencia del COEN (INDECI).

El INDECI no publica una tabla nacional. Sí publica un reporte en PDF por emergencia, y otro cada vez que cambia. Su portal no
responde fuera del Perú: el recolector los baja allá y los deja en la rama ``data-peru``, de donde se leen aquí.

* **Es un mínimo.** Cuenta las emergencias cuyo reporte se leyó, no todas: el recolector trae los de las últimas 36 horas.
  El nombre dice «al menos» y desde qué día y, si falta leer alguno, cuántos: sin eso, 64 fallecidos por 90 parecería que hubo menos.
  El acumulado nacional sigue anotándose a mano (``ext_manual``).
* **Una emergencia, una vez.** El huaico de San Gabán tuvo 18 reportes. Dos son del mismo hecho si comparten el código SINPAD o, si a
  uno le falta, el mismo título con pocos días de diferencia. Vale el último que se entiende.
* **Lo que no se entiende no se suma.** El cuadro lo lee ``historico.coen_cuadro``, que rechaza lo dudoso.
* **Cada periodo del Tablero.** ``periodos`` cuenta las emergencias por el día en que ocurrieron, y no por el de su reporte: desde noviembre, en 28 días y en 7,
  hasta el día del último reporte. Lo que un reporte nuevo corrige va al día de su emergencia.
* **Los reportes traen nombres y edades de las víctimas.** De cada uno se guardan solo cifras, lugar, fecha y código.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import unquote

from ..geo import key
from ..historico import coen_cuadro, cosecha
from ..historico.cosecha import coen_pdf
from ..textnorm import fold
from . import ext_coen_noviembre as noviembre
from .ext_base import (LIMA, Contexto, Fuente, FuenteCaida, Lectura, _gaz, _json, ambito, campo, codigo_dep, codigo_distrito,
                       desde_iso, indicador, iso, no_futura)
from .ext_corte import A_MEDIAS
from .ext_dias import inicios
from .ext_defunciones import RAMA

COEN = Fuente("coen-reportes", "INDECI, COEN", "Reportes de emergencia", "https://portal.indeci.gob.pe/emergencias/",
              "Información pública (Ley N° 27806)", "reporte", 48, "impacto")
#: Se cuenta toda la temporada: desde aquí, y no solo lo de los últimos días. Pasados ``DIAS``, de cada emergencia se guarda solo el
#: reporte que vale.
TEMPORADA, DIAS = "2026-11-01T05:00:00Z", 30
#: Reportes que se bajan por corrida (de 0,3 a 3 MB): los demás, en la siguiente, y mientras tanto se dice.
POR_CORRIDA = 40
#: Días pidiendo un reporte que no llega. Después se da por perdido: si no, un solo PDF roto quitaría la comparación con ayer 30 días.
INSISTE_DIAS = 2
NO_LLEGAN = "coen-no-llegan"
DESDE = "coen-desde"
#: Días que pueden separar las fechas de dos reportes del mismo hecho cuando a uno le falta su código.
MISMO_HECHO = 3
CIFRAS = {"Fallecidos": "fallecidos", "Desaparecidos": "desaparecidos", "Heridos": "heridos", "Damnificados": "damnificados", "Afectados": "afectados",
          "ViviendasDestruidas": "viviendas-destruidas"}
#: Las que se dan también por distrito; las demás, por departamento.
POR_DISTRITO = {"fallecidos", "desaparecidos", "viviendas-destruidas"}
#: La que no cuenta personas. En cada lugar dice de qué día es su reporte: casi todas son de un solo hecho, y puede tener varios días.
VIVIENDAS = "viviendas-destruidas"
#: Grupo → (cómo se dice, qué peligros del título entran). Un incendio o un viento fuerte no entra en ninguno.
GRUPOS = {"huaicos": ("huaicos y deslizamientos", re.compile(r"huaico|desli[sz]amiento|derrumbe|alud|aluvion|flujo de detritos")),
          "lluvias": ("lluvias e inundaciones", re.compile(r"lluvias|inundacion|tormenta(?!s? electrica)"))}
#: Un rayo no es una lluvia mientras los expertos no digan otra cosa: se lee y se dice aparte, y no entra en ningún total.
ELECTRICAS = "electricas"
_PELIGROS = {**{g: peligro for g, (_, peligro) in GRUPOS.items()}, ELECTRICAS: re.compile(r"tormentas? electrica")}
_EMERGENCIA = re.compile(r"/(?:reporte-comple|reporte-preliminar|informe-de-emergencia)")
#: Fecha, institución y hora, en ese orden. Lo que las separa lo escribe una persona: el 17955 vino sin una de las barras y no se contaba.
_SEPARA = r"[\s/–—-]*"
_CABEZA = re.compile(rf"(\d{{1,2}})\s*/\s*(\d{{1,2}})\s*/\s*(20\d\d){_SEPARA}COEN{_SEPARA}INDECI{_SEPARA}(\d{{1,2}}):(\d{{2}})", re.I)
#: El título entero, aunque ocupe tres renglones: el peligro suele ir en el primero, y el lugar en el segundo.
_TITULO = re.compile(r"\n((?:(?![^\n]*(?:COEN|\(Reporte))[^\n]*\S[^\n]*\n){0,3}[^\n]*\bEN\s+(?:EL|LOS|LA)\s+(?:DISTRITOS?|PROVINCIAS?|DEPARTAMENTOS?)\b.*?)\n\s*\d\s*\.", re.S)
#: El título por su sitio, entre la cabecera y la primera sección, cuando no dice «EN EL DISTRITO DE»: al 17977 le faltaba el «EN».
_TITULO_POR_SITIO = re.compile(r"INDECI[^\n]*\n(?:[^\n]*\(Reporte[^\n]*\n)?((?:\s*\n)*(?:[^\n]*\S[^\n]*\n){1,5}?)\s*\d\s*\.\s*HECHOS", re.I)
#: Dónde termina el cuadro y empieza la lista de víctimas o el resto del reporte. Leerla rompía el cuadro, y no hace falta.
_FIN = re.compile(r"\n[^\n]*(?:Personas? (?:Fallecida|Lesionada|Herida|Desaparecida|Damnificada)s?[ \t]*$|Detalle de|Apellidos|\s[34]\.\s*2|"
                  r"Informaci[oó]n contextual|ACCIONES)", re.I | re.M)
#: El código, solo en el cuadro de ubicación: el resto del texto puede nombrar el de otra emergencia.
_CODIGO = re.compile(r"\n\s*2\. UBICACI.*?SINPAD.*?(?<!\d)(\d{5,7})(?!\d).*?\n\s*3\. EVALUACI", re.S)
_SECCIONES = (("1", "HECHOS"), ("2", r"UBICACI[OÓ]N"), ("3", r"EVALUACI[OÓ]N DE DA[NÑ]OS"))


# --- Un reporte ----------------------------------------------------------------------------------------------------------

def texto(cuerpo: bytes) -> str:
    """El texto con las columnas en su sitio. Lo que no es un PDF ya es ese texto: así se archivan los de las pruebas."""
    if not cuerpo.startswith(b"%PDF"):
        return cuerpo.decode("utf-8")
    try:
        r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"], input=cuerpo, capture_output=True, timeout=30, check=True)
    except FileNotFoundError as exc:
        raise FuenteCaida("faltó el programa que lee sus reportes", "no está instalado pdftotext (poppler-utils)") from exc
    except subprocess.SubprocessError as exc:  # no se guarda: se vuelve a leer en la corrida siguiente
        raise FuenteCaida("un reporte no se pudo leer", f"pdftotext: {type(exc).__name__}") from exc
    return r.stdout.decode("utf-8", errors="replace")


def _numera(t: str) -> str:
    """Las secciones con su número de siempre: un reporte con antecedentes las corre en uno, y no se hallarían."""
    for n, nombre in _SECCIONES:
        t = re.sub(rf"\n(\s*)\d\s*\.\s*(?={nombre})", rf"\n\g<1>{n}. ", t, count=1)
    return t


def _recorta(t: str) -> str:
    """Hasta el final del cuadro de daños."""
    cuadro = re.search(r"\n\s*3\. EVALUACI", t)
    fin = _FIN.search(t, cuadro.end()) if cuadro else None
    return t[:fin.start()] + "\n" if fin else t


def _codigo(t: str) -> Optional[str]:
    m = _CODIGO.search(t)
    return m[1] if m and "Distribuci" not in t[m.start():m.start(1)] else None


def _grupo(titulo: str) -> Optional[str]:
    return next((g for g, peligro in _PELIGROS.items() if peligro.search(titulo)), None)


def _de_la_direccion(url: str) -> str:
    """El título que el INDECI le puso al archivo: «lluvias intensas en el distrito de…»."""
    return fold(unquote(url.rpartition("/")[2])).replace("-", " ")


def _departamento(ubicacion: list, titulo: str) -> Optional[str]:
    """El de su cuadro de ubicación o, si no se pudo leer, el que cierra el título: «… DE ASCENSIÓN - HUANCAVELICA»."""
    nombre = ubicacion[0][0] if ubicacion else re.split(r"-|departamento de ", titulo)[-1]
    try:
        return codigo_dep(nombre.strip())
    except FuenteCaida:
        return None


def _distrito(nombre: str, dep: str, ubicacion: list) -> Optional[str]:
    """El UBIGEO por sus tres nombres o, sin la provincia, si en el departamento hay uno solo con ese nombre."""
    for _, provincia, distrito in ubicacion:
        if key(distrito) == key(nombre):
            return codigo_distrito(dep, provincia, distrito)
    iguales = [c for c, d in _gaz().dists.items() if c[:2] == dep and key(d["name"]) == key(nombre)]
    return iguales[0] if len(iguales) == 1 else None


def _cifras(danos: dict) -> dict[str, int]:
    return {k: int(danos[c]) for c, k in CIFRAS.items() if danos.get(c)}


def _lugares(danos: dict, dep: Optional[str], ubicacion: list) -> dict[str, dict]:
    """UBIGEO → cifras. Con «» va el distrito que no se pudo ubicar: cuenta en su departamento."""
    con_cifras = {n: _cifras(c) for n, c in danos.items() if n != "total" and _cifras(c)}
    return {(_distrito(n, dep, ubicacion) if dep else None) or "": c for n, c in con_cifras.items()}


def _hechos(t: str, titulo: str) -> dict:
    r = coen_pdf(t)
    dep, danos = _departamento(r["ubicacion"], titulo), r.get("danos")
    return {"ocurrio": r.get("fecha"), "sinpad": _codigo(t), "nombra": r.get("sinpad"), "dep": dep,
            "total": None if danos is None else _cifras(danos.get("total", {})), "lugares": _lugares(danos or {}, dep, r["ubicacion"])}


def lee_reporte(t: str, url: str = "") -> Optional[dict]:
    """Lo que se guarda de un reporte, o nada si no es de estos peligros. ``total`` es ``None`` si el cuadro no se entiende. Si el título no
    dice el peligro («erosión en…», «lluvas intensas en…»), vale el de su dirección."""
    cabeza, titulo = _CABEZA.search(t), _TITULO.search(t) or _TITULO_POR_SITIO.search(t)
    if not cabeza or not titulo:
        return {"grupo": None, "ilegible": True}
    titulo = fold(re.sub(r"\s+", " ", titulo[1]).strip())
    grupo = _grupo(titulo) or _grupo(_de_la_direccion(url))
    if grupo is None:
        return None
    d, m, a, h, mi = map(int, cabeza.groups())
    return {"grupo": grupo, "titulo": titulo, "hora": iso(datetime(a, m, d, h, mi, tzinfo=LIMA)), **_hechos(_recorta(_numera(t)), titulo)}


# --- Varios reportes -----------------------------------------------------------------------------------------------------

def _cerca(a: Optional[str], b: Optional[str]) -> bool:
    return not (a and b) or abs(date.fromisoformat(a) - date.fromisoformat(b)) <= timedelta(days=MISMO_HECHO)


def _mismo(a: dict, b: dict) -> bool:
    """Un código que solo se nombra en el texto sirve para juntar, no para separar: puede ser el de otra emergencia."""
    if a["sinpad"] and b["sinpad"]:
        return a["sinpad"] == b["sinpad"]
    if a["nombra"] and a["nombra"] == b["nombra"]:
        return True
    return a["titulo"] == b["titulo"] and _cerca(a["ocurrio"], b["ocurrio"])


def emergencias(reportes: list[dict]) -> list[list[dict]]:
    """Los reportes juntados por emergencia, del último al primero."""
    out: list[list[dict]] = []
    for r in sorted(reportes, key=lambda r: r["hora"], reverse=True):
        suya = next((e for e in out if any(_mismo(r, otro) for otro in e)), None)
        if suya is None:
            out.append([r])
        else:
            suya.append(r)
    return out


def _vale(emergencia: list[dict]) -> Optional[dict]:
    return next((r for r in emergencia if r["total"] is not None), None)


# --- La fuente -----------------------------------------------------------------------------------------------------------

def _publicados(indice: dict) -> dict[str, str]:
    """Dirección del PDF → archivo en la rama, del más nuevo al más viejo. Los avisos y boletines no traen daños."""
    suyos = [e for e in campo(indice, "entries") if e.get("coen_page") and e.get("file") and _EMERGENCIA.search(e["coen_page"])]
    peligrosos = [e for e in suyos if _grupo(_de_la_direccion(e["url"]))]
    return {e["url"]: e["file"] for e in sorted(peligrosos, key=lambda e: e.get("fetched_at", ""), reverse=True)}


@lru_cache(maxsize=1)
def lector() -> str:
    """Huella del código que lee un reporte. Si cambia, los que siguen en la rama se vuelven a leer: una corrección del lector tiene que
    llegar a las cifras que ya se muestran."""
    h = hashlib.sha256()
    for ruta in (__file__, cosecha.__file__, coen_cuadro.__file__):
        h.update(Path(ruta).read_bytes())
    return h.hexdigest()[:12]


def _anota_intento(ctx: Contexto, url: str, llego: bool) -> None:
    """Desde cuándo se pide un reporte que no llega."""
    fallan = ctx.estado.setdefault(NO_LLEGAN, {})
    if llego:
        fallan.pop(url, None)
    else:
        fallan.setdefault(url, iso(ctx.ahora))


def _baja(ctx: Contexto, memoria: dict, publicados: dict[str, str]) -> list[tuple[str, str]]:
    """Lee los que faltan y los que leyó otra versión del lector. Uno que no llega se vuelve a pedir en la corrida siguiente."""
    faltan = [(u, f) for u, f in publicados.items() if (memoria.get(u) or {}).get("lector") != lector()]
    fallas = []
    for url, archivo in faltan[:POR_CORRIDA]:
        try:
            leido = lee_reporte(texto(ctx.pedir(f"coen/{archivo.rpartition('/')[2]}", RAMA + archivo)), url)
            memoria[url] = {**(leido or {"grupo": None}), "lector": lector()}
            _anota_intento(ctx, url, True)
        except FuenteCaida as exc:
            _anota_intento(ctx, url, False)
            fallas.append(exc.tecnico or str(exc))
    pendientes = len(faltan) - POR_CORRIDA
    return [*([("tablero-fuente-caida", f"{len(fallas)} reportes del COEN no llegaron: {fallas[-1]}")] if fallas else []),
            *([("tablero-edicion-pendiente", f"quedan {pendientes} reportes del COEN para la corrida siguiente")] if pendientes > 0 else [])]


def _poda(memoria: dict, publicados: dict[str, str], ahora: datetime) -> dict:
    """De lo viejo queda el reporte que vale de cada emergencia. Lo que no sirvió se olvida cuando sale de la rama. Lo que sigue en la
    rama no se vuelve a bajar."""
    desde = iso(ahora - timedelta(days=DIAS))
    valen = {id(_vale(e)) for e in emergencias(_de_la_temporada(memoria))}
    return {u: r for u, r in memoria.items() if u in publicados or (r and r.get("hora", "") >= desde) or id(r) in valen - {id(None)}}


def _sumas(vigentes: list[dict]) -> dict[tuple[str, str, str], int]:
    """(cifra, grupo, código) → personas: el país, cada departamento y cada distrito con alguna."""
    out: dict = defaultdict(int)
    for g in GRUPOS:
        for k in CIFRAS.values():
            out[(k, g, "PE")] = 0
    for r in vigentes:
        for k, n in r["total"].items():
            for codigo in filter(None, ("PE", r["dep"])):
                out[(k, r["grupo"], codigo)] += n
        for codigo, cifras in r["lugares"].items():
            for k, n in cifras.items():
                if codigo and k in POR_DISTRITO:
                    out[(k, r["grupo"], codigo)] += n
    return dict(out)


def _dias_viviendas(vigentes: list[dict]) -> dict[tuple[str, str, str], str]:
    """De qué días son los reportes que cuentan las viviendas destruidas de cada departamento y distrito."""
    horas: dict = defaultdict(set)
    for r in vigentes:
        con_viviendas = [codigo for codigo, cifras in r["lugares"].items() if codigo and cifras.get(VIVIENDAS)]
        for codigo in filter(None, (r["dep"] if r["total"].get(VIVIENDAS) else None, *con_viviendas)):
            horas[(VIVIENDAS, r["grupo"], codigo)].add(desde_iso(r["hora"]).astimezone(LIMA).date())
    return {k: f"en reportes del COEN del {', '.join(f'{d:%d/%m}' for d in sorted(v))}" for k, v in horas.items()}


def _sin_leer(ctx: Contexto, memoria: dict, publicados: dict[str, str]) -> tuple[int, int]:
    """(los que faltan, los que llevan ``INSISTE_DIAS`` sin llegar). Uno que leyó otra versión del lector ya cuenta, y no falta."""
    faltan, tope = [u for u in publicados if u not in memoria], iso(ctx.ahora - timedelta(days=INSISTE_DIAS))
    fallan = ctx.estado[NO_LLEGAN] = {u: d for u, d in ctx.estado.get(NO_LLEGAN, {}).items() if u in faltan}
    perdidos = sum(1 for d in fallan.values() if d <= tope)
    return len(faltan) - perdidos, perdidos


def _raro(r: Optional[dict]) -> Optional[str]:
    """Qué tiene de raro lo guardado de un reporte: no se le halló el título, o su título no dice un peligro conocido."""
    if not r or r["grupo"]:
        return None
    return "ilegible" if r.get("ilegible") else "ajeno"


def _avisos(todas: list[list[dict]], memoria: dict) -> list[tuple[str, str]]:
    sin_leer = [e[0]["titulo"] for e in todas if _vale(e) is None]
    raros = Counter(map(_raro, memoria.values()))
    dichos = ((len(sin_leer), f"no se entendió el cuadro de {len(sin_leer)} emergencias: {'; '.join(sin_leer[:3])}"),
              (raros["ilegible"], f"{raros['ilegible']} reportes del COEN llegaron con otra forma"),
              (raros["ajeno"], f"en {raros['ajeno']} reportes del COEN no se reconoció el peligro, y no se cuentan"))
    return [("tablero-fuente-caida", dice) for cuantos, dice in dichos if cuantos]


def _al_menos(faltan: int, perdidos: int) -> str:
    """Mientras quede alguno por leer la cuenta es a medias. Uno perdido falta hoy y faltaba ayer: se dice, y se vuelve a comparar."""
    n = faltan + perdidos
    if not n:
        return "Al menos"
    cuantos, perdido = ("falta 1 reporte", "que no llegó)") if n == 1 else (f"faltan {n} reportes", "que no llegaron)")
    return f"Al menos ({cuantos} {A_MEDIAS if faltan else perdido}"


def _dia_de(r: dict) -> str:
    """El día en que ocurrió o, si el reporte no lo dice, el del reporte."""
    return r["ocurrio"] or desde_iso(r["hora"]).astimezone(LIMA).date().isoformat()


def _por_periodo(vigentes: list[dict], desde: datetime, hasta: datetime) -> list[tuple[str, dict, dict]]:
    """(periodo, sus fechas, sus sumas). El total desde noviembre es el de la fila: una emergencia de octubre con un reporte de noviembre también cuenta en él."""
    primero, ultimo = (t.astimezone(LIMA).date() for t in (desde, hasta))
    van = []
    for p, inicio in inicios(ultimo).items():
        suyas = vigentes if p == "temporada" else [r for r in vigentes if _dia_de(r) >= inicio.isoformat()]
        van.append((p, {"desde": max(inicio, primero).isoformat(), "hasta": ultimo.isoformat(), "minimo": True}, _sumas(suyas)))
    return van


def _filas(vigentes: list[dict], desde: datetime, hasta: datetime, minimo: str) -> list[dict]:
    todos = f"en reportes del COEN desde el {desde.astimezone(LIMA):%d/%m}"
    dias, periodos = _dias_viviendas(vigentes), _por_periodo(vigentes, desde, hasta)
    return [{**indicador(f"{k}-{g}:{c}", COEN.dimension, f"{minimo}: {k.replace('-', ' ')} por {GRUPOS[g][0]}, {dias.get((k, g, c), todos)}",
                         "viviendas" if k == VIVIENDAS else "personas", COEN, ambito(c), n, hasta),
             "periodos": {p: {"valor": suma.get((k, g, c), 0), **fechas} for p, fechas, suma in periodos}} for (k, g, c), n in sorted(_sumas(vigentes).items())]


def _cuantas(vigentes: list[dict], desde: datetime, hasta: datetime, minimo: str) -> list[dict]:
    """Cuántas emergencias hubo de cada grupo y en qué días ocurrieron, solo del país. Una de octubre con un reporte de noviembre no cuenta."""
    primero, ultimo = date.fromisoformat(TEMPORADA[:10]), hasta.astimezone(LIMA).date()
    dias = [(primero + timedelta(days=k)).isoformat() for k in range((ultimo - primero).days + 1)]
    van = {g: Counter(_dia_de(r) for r in vigentes if r["grupo"] == g) for g in GRUPOS}
    return [{**indicador(f"emergencias-{g}:PE", COEN.dimension, f"{minimo}: emergencias por {GRUPOS[g][0]}, en reportes del COEN desde el {desde.astimezone(LIMA):%d/%m}",
                         "emergencias", COEN, ambito("PE"), sum(van[g][d] for d in dias), hasta),
             "acumula": {"nuevos": {"desde": dias[0], "dias": 1, "valores": [van[g][d] for d in dias]}}} for g in GRUPOS]


def _de_la_temporada(memoria: dict) -> list[dict]:
    return [r for r in memoria.values() if r and r["grupo"] and r["hora"] >= TEMPORADA]


def _con_noviembre(todas: list[list[dict]], vigentes: list[dict]) -> tuple[list[dict], list[dict]]:
    """(lo que se suma, con lo de antes del primer reporte guardado; las tormentas eléctricas, que se dicen aparte)."""
    van = vigentes + noviembre.faltan([e for e in todas if _vale(e)], _distrito, _cerca)
    return [v for v in van if v["grupo"] in GRUPOS], [v for v in van if v["grupo"] == ELECTRICAS]


def _olvida_ayer(ctx: Contexto) -> None:
    """La primera vez que se suma lo de noviembre, lo de ayer era otra cuenta: sin esto, dos fallecidos de principios de diciembre saldrían
    como muertos «desde ayer»."""
    if noviembre.desde() and ctx.estado.get(DESDE) != noviembre.desde():
        suyas = tuple(f"{k}-{g}:" for k in CIFRAS.values() for g in GRUPOS)
        for corte in ctx.estado.get("cortes", {}).values():
            for i in [i for i in corte if i.startswith(suyas)]:
                del corte[i]
        ctx.estado[DESDE] = noviembre.desde()


def _perdidos(publicados: dict[str, str], memoria: dict, primero: str) -> Optional[str]:
    """Los días de la temporada sin ningún reporte. Mientras quede alguno por leer no se sabe: se leen del más nuevo al más viejo."""
    if publicados.keys() - memoria.keys():
        return None
    return noviembre.sin_reportes(desde_iso(primero).astimezone(LIMA).date().isoformat())


def lee(ctx: Contexto) -> Lectura:
    publicados = _publicados(_json(ctx.pedir("coen-indice", f"{RAMA}index.json"), "el índice del equipo en el Perú"))
    memoria = ctx.estado.setdefault(COEN.id, {})
    dichos = _baja(ctx, memoria, publicados)
    ctx.estado[COEN.id] = memoria = _poda(memoria, publicados, ctx.ahora)
    reportes = _de_la_temporada(memoria)
    if not reportes:
        raise FuenteCaida("no llegó ningún reporte de emergencia", dichos[0][1] if dichos else "")
    todas = emergencias(reportes)
    vigentes = [v for v in map(_vale, todas) if v]
    if not vigentes:  # sin ningún cuadro leído, cero fallecidos sería falso
        raise FuenteCaida("no se entendió el cuadro de daños de ningún reporte", _avisos(todas, memoria)[0][1])
    horas = [r["hora"] for r in reportes]
    desde, hasta = desde_iso(min([*horas, noviembre.desde() or horas[0]])), desde_iso(max(horas))
    censo = (len(todas), len(vigentes))
    vigentes, rayos = _con_noviembre(todas, vigentes)
    _olvida_ayer(ctx)
    hueco = _perdidos(publicados, memoria, min(horas))
    de_que = (vigentes, desde, no_futura(hasta, ctx.ahora), _al_menos(*_sin_leer(ctx, memoria, publicados)))
    return Lectura([*_filas(*de_que), *_cuantas(*de_que)], hasta, censo, ". ".join(filter(None, (hueco, noviembre.aclara(rayos)))) or None,
                   [*dichos, *_avisos(todas, memoria), *([("tablero-coen-incompleto", hueco)] if hueco else [])])


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(COEN, lee)]
