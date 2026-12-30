"""Boletín de eventos de El Niño: una hoja con lo que viene, dónde y cuándo, y lo que cambió.

Arma ``data/boletin.json`` en cada publicación, con lo que el observatorio ya tiene:

- El estado del ENFEN (comunicado oficial), su perspectiva y, si el informe técnico vigente las trae, sus
  probabilidades para el verano; el estado de la NOAA.
- Los avisos oficiales vigentes y próximos relacionados con El Niño (lluvias, huaicos, inundaciones, oleaje, calor,
  ríos), del grupo «alertas» de ``feed.json``, con **el nivel que dio cada institución** (nunca uno propio). Un mismo
  aviso del SENAMHI que también difunde el INDECI cuenta una vez («Información duplicada»).
- El escenario de riesgo por lluvias del CENEPRED (distritos en riesgo muy alto y alto, por departamento).
- Los reportes de daños del INDECI: se cuentan los de hechos ocurridos en las últimas 72 horas (``_report``).

Los «segmentos» son los 25 departamentos. Su orden de criticidad no es un puntaje inventado: es un orden
lexicográfico, explicado en el boletín y en docs/boletin.md: (1) el nivel más alto de un aviso oficial vigente o
próximo, (2) si ese nivel rige ya o solo se espera, (3) cuántos avisos tienen ese nivel, (4) cuántos distritos el
CENEPRED pone en riesgo muy alto, (5) cuántas emergencias ocurrieron en 72 h.

Colores: rojo, naranja y amarillo son los niveles de las instituciones (SENAMHI nivel 4, 3 y 2, o su color); gris,
avisos sin nivel en su fuente; verde, ninguna institución tiene un aviso vigente o próximo relacionado con El Niño
en el departamento (como el nivel 1 verde del SENAMHI: no quiere decir que no haya peligro).

Cada boletín tiene un número de edición. Sube solo si algo cambió respecto del boletín anterior (la publicación
anterior): un aviso nuevo o que sube de nivel, un departamento que cambia de color, otro estado del ENFEN, un
comunicado o un escenario nuevo, un aviso cancelado. Cada cambio trae su regla («inmediata» o «resumen»): el flujo
de n8n (``n8n/nodes/boletin.js``) manda el correo con eso. ``recent`` guarda los cambios de las últimas ediciones,
para que n8n no pierda ninguno aunque se publiquen dos seguidas entre dos revisiones.
"""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import re
import urllib.parse
from collections import Counter
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from itertools import filterfalse
from typing import Any, Callable, Iterable, Optional

from .enlaces import INSTITUTION, is_data, of_item, own_page_first
from .hazardparse import DHN_NORMAL
from .plazos import days_over, drawn_rank, end_moment, level_run, level_span, moment as _dt, transitions, windows, zone_days
from .pronosticos import DAILY, Step, just_ended, missing, series, step, today, waited
from .severity import STATUS, WITHOUT_LEVEL
from .sourcefeed import DIRECT, REPORT_HOURS
from .zonas import active_levels, by_unit, later_starts, split_levels

SCHEMA = "enso-boletin/1"
SITE = "https://enso-peru.pages.dev/"
LIMA = timezone(timedelta(hours=-5))
DEP_NAMES = {
    "01": "Amazonas", "02": "Áncash", "03": "Apurímac", "04": "Arequipa", "05": "Ayacucho", "06": "Cajamarca",
    "07": "Callao", "08": "Cusco", "09": "Huancavelica", "10": "Huánuco", "11": "Ica", "12": "Junín",
    "13": "La Libertad", "14": "Lambayeque", "15": "Lima", "16": "Loreto", "17": "Madre de Dios", "18": "Moquegua",
    "19": "Pasco", "20": "Piura", "21": "Puno", "22": "San Martín", "23": "Tacna", "24": "Tumbes", "25": "Ucayali",
}
# Peligros que El Niño trae o agrava en el Perú (los del grupo «alertas» de feed.json). Sismos, volcanes, incendios
# heladas y el calor de la selva y la sierra no entran: se cuentan aparte («otros avisos») y se ven en el mapa de alertas.
FEN_HAZARDS = {
    "lluvias": "lluvias intensas", "huaico": "huaicos y activación de quebradas", "inundacion": "inundaciones",
    "oleaje": "oleaje anómalo", "sequia": "caudal de ríos", "emergencia": "lluvias en curso",
}
FEN_TITLE_RE = re.compile(r"precipitaci|lluvi|quebrad|huai?co|inunda|desborde|oleaje|caudal|\br[íi]o\b|crecida|hidrol[óo]gic", re.I)
LEVELS = {3: ("rojo", "Rojo", "#c8261b"), 2: ("naranja", "Naranja", "#ef8a2b"), 1: ("amarillo", "Amarillo", "#f5d046"),
          0: ("sin-nivel", "Sin nivel", "#8fa0b4"), -1: ("verde", "Sin avisos", "#1f7a4c")}
TOP = 10
ORDER = ["el nivel más alto de un aviso oficial vigente o próximo", "si ese nivel rige ya o solo se espera",
         "cuántos avisos tienen ese nivel", "cuántos avisos relacionados con El Niño tiene en total",
         "cuántas emergencias que reportó el INDECI ocurrieron en las 72 horas anteriores",
         "qué parte de sus distritos el CENEPRED pone en riesgo muy alto"]
#: Las reglas de aviso, en el orden de la propuesta: qué situación, qué regla del código y qué se hace.
RULES = [
    {"rule": "aviso-nuevo", "when": "Un aviso oficial nuevo, rojo o naranja", "tier": "inmediata"},
    {"rule": "departamento-sube", "when": "Un departamento sube a naranja o a rojo", "tier": "inmediata"},
    {"rule": "aviso-sube", "when": "Un aviso sube a naranja o a rojo", "tier": "inmediata"},
    {"rule": "aviso-empieza", "when": "Un aviso naranja o rojo que se esperaba empieza a regir", "tier": "inmediata"},
    {"rule": "enfen-estado", "when": "El ENFEN cambia de estado (por ejemplo, de Vigilancia a Alerta)", "tier": "inmediata"},
    {"rule": "aviso-cancelado", "when": "Se cancela un aviso naranja o rojo que ya se había comunicado", "tier": "inmediata"},
    {"rule": "aviso-reemplazado", "when": "El SENAMHI reemplaza por otro un aviso que ya se había comunicado", "tier": "resumen"},
    {"rule": "correccion", "when": "Un aviso que ya mandamos estaba mal por un error nuestro: a quienes lo recibieron, a "
                                   "cualquier hora", "tier": "correccion"},
    {"rule": "pronostico-termina", "when": "Termina un pronóstico de 24 horas del SENAMHI y falta el siguiente", "tier": "resumen"},
    {"rule": "pronostico-falta", "when": "Mientras falta, otro aviso cambia un departamento (si lo sube a naranja o rojo, al momento)", "tier": "resumen"},
    {"rule": "resumen", "when": "Avisos amarillos o sin nivel, departamentos que bajan, un comunicado del ENFEN sin cambio "
                                "de estado, un escenario nuevo del CENEPRED, otro estado de la NOAA", "tier": "resumen"},
    {"rule": "duplicado", "when": "El mismo aviso difundido por dos instituciones, o una publicación sin cambios",
     "tier": "ninguna"},
]
KEEP_RECENT = 14
#: Dónde publica el SENAMHI sus avisos (``read_in``). En su lista y en sus mapas es lo de siempre, y no se dice.
SENAMHI_LIST, SENAMHI_MAPS, SENAMHI_TELEGRAM = "la lista del SENAMHI", "los mapas del SENAMHI", "el Telegram del SENAMHI"
USUAL = {SENAMHI_LIST, SENAMHI_MAPS}
CHANNELS = {"senamhi-telegram": SENAMHI_TELEGRAM, "senamhi-avisos": SENAMHI_LIST,
            **dict.fromkeys(("senamhi-hidrologicos", "senamhi-incendios", "senamhi-lluvias", "senamhi-quebradas"), SENAMHI_MAPS)}
#: Lo que escribe ``severity.basis`` cuando el nivel no lo dice la entrada.
LEVEL_BASIS = (("en la tabla de avisos del SENAMHI", SENAMHI_LIST), ("en el GeoServer del SENAMHI", SENAMHI_MAPS),
               ("en la capa del SENAMHI", SENAMHI_MAPS))
ACTIVE = ("vigente", "en-curso", "proxima")
#: Un aviso que el SENAMHI cerró antes de su fin (``aviso`` de la entrada) → cómo se llama aquí. Uno reemplazado no está
#: cancelado: el peligro sigue, en otro aviso.
CLOSED = {"replaced": "reemplazado", "cancelled": "cancelado"}
#: Los cambios que lo cuentan.
ENDS = ("aviso-reemplazado", "aviso-cancelado")
MAG_ES = {"debil": "débil", "moderada": "moderada", "fuerte": "fuerte", "muy_fuerte": "muy fuerte",
          "extraordinaria": "extraordinaria"}
CAT_ES = {"fria_fuerte": "La Niña fuerte", "fria_moderada": "La Niña moderada", "fria_debil": "La Niña débil",
          "neutro": "neutro", "calida_debil": "El Niño débil", "calida_moderada": "El Niño moderado",
          "calida_fuerte": "El Niño fuerte", "calida_muy_fuerte": "El Niño muy fuerte",
          "calida_extraordinaria": "El Niño extraordinario"}
REGION_ES = {"nino12": "la costa del Perú (Niño 1+2)", "nino34": "el Pacífico central (Niño 3.4)"}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


# ---------------------------------------------------------------------------------------------------------------
# Fechas
# ---------------------------------------------------------------------------------------------------------------
def when(iso: Optional[str]) -> str:
    """«mar 11 nov, 23:59» en hora de Lima."""
    d = _dt(iso)
    if not d:
        return ""
    d = d.astimezone(LIMA)
    return f"{DIAS[d.weekday()]} {d.day} {MESES[d.month - 1][:3]}, {d:%H:%M}"


def day(iso: Optional[str]) -> str:
    """«30 de octubre de 2026». Vacío si la fecha no se entiende (nunca una excepción: un comunicado con la fecha mal
    escrita no puede dejar el sitio sin boletín)."""
    if not iso:
        return ""
    s = str(iso)
    d = _dt(s) if len(s) > 10 else None
    if d is None:
        try:
            d = datetime.strptime(s[:10], "%Y-%m-%d")
        except ValueError:
            return ""
    elif len(s) > 10:
        d = d.astimezone(LIMA)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def iso(v: Any) -> Optional[str]:
    """Una fecha en ISO 8601 con zona (la que entienden Safari y Firefox), o None si no se entiende."""
    d = _dt(v) if v else None
    return d.isoformat(timespec="seconds") if d else None


def safe_url(u: Any) -> Optional[str]:
    """Solo enlaces http(s): un «javascript:» o «data:» de una fuente no llega al sitio, al correo ni al CSV."""
    s = str(u or "").strip()
    return s if re.match(r"^https?://[^\s<>\"']+$", s, re.I) else None


def event_links(it: dict) -> dict:
    """Las direcciones de un aviso (``enlaces``): su documento o su página, y la respuesta de datos si no tiene una propia."""
    doc = safe_url(it.get("document"))
    if doc:
        return {"url": doc}
    got = of_item(it)
    page, data = safe_url(got.get("url")), safe_url(got.get("dataUrl"))
    return {"url": page, "urlOf": INSTITUTION, "dataUrl": data} if data else {"url": page}


def month(ym: Optional[str]) -> str:
    try:
        y, m = str(ym).split("-")[:2]
        return f"{MESES[int(m) - 1]} de {y}"
    except (ValueError, IndexError):
        return ""


# ---------------------------------------------------------------------------------------------------------------
# Avisos
# ---------------------------------------------------------------------------------------------------------------
def _closed(aviso: dict) -> Optional[str]:
    return next((name for mark, name in CLOSED.items() if aviso.get(mark)), None)


def _phase_of_forecast(it: dict, now: datetime, lasts: timedelta) -> str:
    if closed := _closed(it.get("aviso") or {}):
        return closed
    v = it.get("valid") or {}
    a, b = _dt(v.get("from")), end_moment(v.get("until"))
    if a and b:
        return "proxima" if now < a else "vigente" if now <= b else "vencida"
    t = _dt(it.get("date"))
    return "vigente" if t and now - t <= lasts else "vencida"


def phase(it: dict, now: datetime) -> str:
    """La misma regla que ``phaseOf`` del mapa de alertas (alertmap.js) y ``severity.phase``."""
    if it.get("ended"):
        return "terminado"
    t = _dt(it.get("date"))
    kind, lasts = it.get("kind"), timedelta(hours=it.get("currentHours") or 24)
    if kind == "pronostico":
        return _phase_of_forecast(it, now, lasts)
    if kind in ("en-curso", "deteccion"):
        return "en-curso" if t and now - t <= lasts else "reciente"
    if kind == "reporte":
        return "ocurrido"
    return "en-curso" if t and now - t <= timedelta(hours=24) else "reciente"


def hazards_of(it: dict) -> list[str]:
    """Los peligros de un aviso y, si es de la lista del SENAMHI, los de El Niño que nombran los mensajes que lo repiten
    (``copies``): el título «Vigésimo friaje en la selva» no dice las lluvias que sí dice su mensaje, y sin ellas el aviso
    rojo salía del boletín. «emergencia» no cuenta: es lo que se lee de «Aviso meteorológico N° 535 del SENAMHI», a secas,
    y el 535 es de calor."""
    own = list(it.get("hazards") or [])
    said = [h for c in it.get("copies") or [] for h in c.get("hazards") or [] if h in FEN_HAZARDS and h != "emergencia"]
    return list(dict.fromkeys(own + said))


def is_fen(it: dict) -> bool:
    hz = set(hazards_of(it))
    if hz & set(FEN_HAZARDS):
        return True
    return not hz and bool(FEN_TITLE_RE.search(it.get("title") or ""))


def _closes_swell(it: dict) -> bool:
    """El aviso con que la DHN cierra un oleaje. Contaba como uno más: «Nuevo aviso de la DHN: oleaje anómalo.»"""
    return it.get("source") == "news-dhn-avisos" and DHN_NORMAL in (it.get("title") or "")


def precedence(it: dict) -> int:
    """De quién son los datos de un aviso que llega por varias vías: de la lista del SENAMHI, si está; si no, de un mensaje
    del SENAMHI, y después de quien lo difunda. La misma regla que ``mergeCopies`` (public/assets/js/lib/avisos.js)."""
    return 2 if it.get("source") == DIRECT else int(it.get("institution") == "SENAMHI")


def also_by(it: dict) -> list[str]:
    """Las otras instituciones que repitieron un aviso de la lista del SENAMHI (``sourcefeed.fold_copies``)."""
    return sorted({c.get("institution") for c in it.get("copies") or []} - {None, it.get("institution")})


def level_label(it: dict) -> Optional[str]:
    """La etiqueta del nivel de la institución o, sin nivel, la de por qué no lo tiene («Varios niveles»…)."""
    return (it.get("severity") or {}).get("label") or (it.get("levelStatus") or {}).get("label") or None


def rank_of(it: dict) -> int:
    r = (it.get("severity") or {}).get("rank")
    return r if isinstance(r, int) and r > 0 else 0


def _top_rank(it: dict, dep_ranks: dict[str, int], now: datetime) -> int:
    """El nivel del aviso: el de la institución, o el más alto de las zonas que le quedan si ya bajó (un aviso rojo solo
    el primer día es naranja desde el segundo). Si ninguno de sus mapas, de ningún día, dio nunca ese nivel, no bajó:
    queda lo que dice la institución. Con todos sus días de mapa terminados, ninguno."""
    if days_over(it, now):
        return 0
    said = rank_of(it)
    return min(said, max(dep_ranks.values())) if dep_ranks and drawn_rank(it) >= said else said


def rank_in(ev: dict, dep: str) -> int:
    """El nivel de un aviso en un departamento: el de sus zonas allí si es por zonas, si no el del aviso."""
    ranks = ev.get("depRanks") or {}
    return ranks.get(dep, 0) if ranks else ev["rank"]


def rank_now_in(ev: dict, dep: str) -> int:
    """El nivel de hoy de un aviso en un departamento: el de sus zonas de los días ya empezados, o el del aviso si ya
    está vigente (uno próximo no tiene nivel hoy)."""
    if ev.get("depRanks"):
        return (ev.get("depRanksNow") or {}).get(dep, 0)
    return 0 if ev["phase"] == "proxima" else ev["rank"]


def rank_later_in(ev: dict, dep: str) -> int:
    """El nivel más alto que viene: el de sus zonas de los días que aún no empiezan, o el de un aviso próximo."""
    if ev.get("depRanks"):
        return (ev.get("depRanksLater") or {}).get(dep, 0)
    return ev["rank"] if ev["phase"] == "proxima" else 0


def _reach(ev: dict) -> int:
    """El nivel más alto de un aviso en algún lugar: el suyo o el de sus zonas. Un boletín del COEN con «Varios niveles»
    no trae uno propio, y con zonas en rojo quedaba detrás de un amarillo."""
    return max(ev["rank"], *(ev.get("depRanks") or {}).values(), 0)


def zone_fields(it: dict, now) -> dict:
    """Los campos de zonas de un aviso para el boletín: nivel por departamento y provincia (todos sus días que no
    terminaron, y solo hoy), el que viene por departamento y cuándo empieza en cada uno. ``_levels``: los distritos."""
    zl = active_levels(it, now)
    today, later = split_levels(it, now)
    return {"_levels": zl, "depRanks": by_unit(zl, 2), "zoneProvinces": zone_provinces(zl),
            "depRanksNow": by_unit(today, 2), "depRanksLater": by_unit(later, 2), "zoneProvincesNow": zone_provinces(today),
            "zoneStarts": {d: iso(t) for d, t in later_starts(it, now).items()}, "zoneDays": zone_days(it, now)}


def _zone_deps(levels: dict[str, int], deps: list[str]) -> list[str]:
    """Los departamentos de un aviso: los de sus zonas si es por zonas (docs/niveles-de-aviso.md: cada uno con el nivel
    más alto de sus distritos), si no los de su texto."""
    return sorted(by_unit(levels, 2)) if levels else deps


def _where(ev: dict, dep: str, rank: int, key: str = "zoneProvinces") -> list[str]:
    """Los lugares del aviso en ese departamento. Con los de todos, la fila de Tumbes decía provincias de Piura."""
    return top_provinces(ev, dep, rank, key) or ev["_placesIn"].get(dep, [])


def zone_provinces(levels: dict[str, int]) -> dict[str, int]:
    """{provincia: nivel más alto} de las zonas de un aviso (``zonas.by_unit`` con 4 dígitos)."""
    return by_unit(levels, 4)


def _merge(a: Optional[dict], b: Optional[dict], pick) -> dict:
    """Une dos dicts por clave: ``pick`` (max o min) de los valores que haya."""
    a, b = a or {}, b or {}
    return {c: pick(x for x in (a.get(c), b.get(c)) if x is not None) for c in {*a, *b}}


def _merge_level(main: dict, other: dict) -> None:
    """El nivel del mismo aviso por dos fuentes: el de la que trae los mapas, que dicen dónde y qué día; si las dos o
    ninguna, el más alto. Con el más alto siempre, la copia del INDECI sin mapas devolvía el rojo de ayer a todos los
    lugares que nombra."""
    if main["zoned"] != other["zoned"]:
        src = main if main["zoned"] or 0 < main["rank"] == other["rank"] else other
        main.update({k: src[k] for k in ("rank", "level", "scale", "levelIn")}, zoned=True)
        return
    if other["rank"] > main["rank"]:
        main.update({k: other[k] for k in ("rank", "level", "scale", "levelIn")})
    elif not main["level"] and other["level"]:
        main["level"], main["scale"] = other["level"], other["scale"]


def _merge_places(main: dict, other: dict) -> None:
    """Los lugares que nombra cada copia del mismo aviso, juntos y por departamento."""
    main["places"] = _once(main["places"], other["places"])
    a, b = main["_placesIn"], other["_placesIn"]
    main["_placesIn"] = {d: _once(a.get(d, []), b.get(d, [])) for d in {**a, **b}}


def merge_zone_ranks(main: dict, other: dict) -> None:
    """El mismo aviso por dos fuentes (el SENAMHI y el COEN): las zonas de la que las tenga, el más alto por unidad."""
    for k in ("depRanks", "zoneProvinces", "depRanksNow", "depRanksLater", "zoneProvincesNow"):
        main[k] = _merge(main.get(k), other.get(k), max)
    main["zoneStarts"] = _merge(main.get("zoneStarts"), other.get("zoneStarts"), min)
    main["zoneDays"] = (main.get("zoneDays") or []) + (other.get("zoneDays") or [])
    if main["depRanks"]:
        main["deps"] = sorted(main["depRanks"])


def top_provinces(ev: dict, dep: str, rank: int, key: str = "zoneProvinces") -> list[str]:
    """Las provincias de un departamento donde el aviso alcanza su nivel más alto allí (para «dónde» del boletín);
    ``key`` ``zoneProvincesNow``: solo las zonas de hoy."""
    names = province_names()
    return [names.get(p, p) for p, r in sorted((ev.get(key) or {}).items())
            if p.startswith(dep) and r == rank]


@lru_cache(maxsize=1)
def province_names() -> dict[str, str]:
    from pathlib import Path

    ub = json.loads((Path(__file__).resolve().parent / "data" / "ubigeo.json").read_text(encoding="utf-8"))
    return {p["ubigeo"]: p["name"] for p in ub.get("provinces") or []}


def _places(it: dict) -> tuple[list[str], dict[str, list[str]], bool]:
    """Departamentos, nombres más finos (provincia o distrito) de cada uno y si todos los lugares son aproximados."""
    deps, approx = [], True
    fine: dict[str, list[str]] = {}
    for p in (it.get("geo") or {}).get("places") or []:
        code = str(p.get("code") or "")
        if code[:2] not in DEP_NAMES:
            continue
        if code[:2] not in deps:
            deps.append(code[:2])
        if p.get("level") in ("provincia", "distrito") and p.get("name") and p["name"] not in fine.setdefault(code[:2], []):
            fine[code[:2]].append(p["name"])
        c = p.get("confidence")
        if c is None or c >= 0.8 or p.get("method") == "correccion" or (it.get("geo") or {}).get("reviewed"):
            approx = False
    return deps, fine, approx and bool(deps)


def _once(*lists: list[str]) -> list[str]:
    """Una lista de varias, en su orden y sin repetir."""
    return list(dict.fromkeys(x for xs in lists for x in xs))


def hazard_text(hz: list[str], title: str = "") -> str:
    return join_es(hazard_words(hz, title))


def hazard_words(hz: list[str], title: str = "") -> list[str]:
    words = [FEN_HAZARDS[h] for h in hz if h in FEN_HAZARDS]
    if "lluvias en curso" in words and "lluvias intensas" in words:
        words.remove("lluvias en curso")
    if not words:
        t = title.lower()
        words = ["lluvias intensas" if re.search(r"precipitaci|lluvi", t) else
                 "huaicos y activación de quebradas" if re.search(r"quebrad|huai?co", t) else
                 "oleaje anómalo" if "oleaje" in t else "caudal de ríos" if re.search(r"\br[íi]o\b|caudal|crecida|hidrol[óo]gic", t)
                 else "inundaciones"]
    return list(dict.fromkeys(words))


#: Quién emitió el aviso según su título, cuando lo difunde otra institución («Aviso hidrológico N° 1758 del SENAMHI»
#: en el feed del INDECI). El COEN no está: su boletín es del INDECI.
ISSUER_RE = re.compile(r"\b(?:del|de la) (SENAMHI|DHN|IGP|ENFEN|ANA)\b")
#: Siglas que se nombran en femenino («de la DHN»).
FEMININE = frozenset({"DHN", "ANA"})
#: Niveles que son un color de la escala: van como adjetivo («aviso rojo»), no entre paréntesis.
COLORS = frozenset({"rojo", "naranja", "amarillo", "verde"})


_MAP_AVISO_RE = re.compile(r"\baviso N° (\d+)-(\d{4})\b")


def _event_key(it: dict) -> str:
    """La clave de un aviso: su año y número, de la tabla del SENAMHI o, si no los trae, del mapa del que salió su nivel
    (la regla de ``avisoKey``, public/assets/js/lib/avisos.js). Así su copia de Telegram y la del COEN son una."""
    av = it.get("aviso") or {}
    if av.get("num") and it.get("kind") == "pronostico":  # «en este momento…» cita un aviso y no lo es
        return f"senamhi-aviso-{av.get('year')}-{av['num']}"
    m = _MAP_AVISO_RE.search(str((it.get("severity") or {}).get("basis") or ""))
    return f"senamhi-aviso-{m[2]}-{m[1]}" if m else str(it.get("id"))


def issuer_of(it: dict) -> Optional[str]:
    """La institución que emitió el aviso: la que lo publica, o la que nombra su título si lo difunde otra."""
    m = ISSUER_RE.search(it.get("title") or "")
    return m.group(1) if m else it.get("institution")


def issuer(e: dict) -> Optional[str]:
    """Quién emitió el aviso de un evento (``issuer``; sin él, quien lo publicó)."""
    return e.get("issuer") or e.get("institution")


def lower_first(label: Optional[str]) -> str:
    """«Rojo» → «rojo», «Nivel 4» → «nivel 4»: una etiqueta dentro de una frase; las siglas quedan («PAGER»)."""
    return (label or "")[:1].lower() + (label or "")[1:]


def de(inst: Optional[str]) -> str:
    """«del SENAMHI», «de la DHN»; sin institución, «»."""
    if not inst:
        return ""
    return f"de la {inst}" if inst in FEMININE else f"del {inst}"


def el(inst: Optional[str]) -> str:
    return f"{'la' if inst in FEMININE else 'el'} {inst}"


def read_in(it: dict) -> str:
    """Dónde se leyó una entrada, según el feed que la trajo y nunca según un enlace que ella trae. Un feed del SENAMHI que
    no está en ``CHANNELS`` sale con su nombre: callarlo sería decir que el aviso está en su lista o en sus mapas."""
    feed, inst = str(it.get("source") or "").removeprefix("news-"), it.get("institution")
    return CHANNELS.get(feed, f"«{feed}»") if feed and inst == "SENAMHI" else el(inst)


def level_in(it: dict, lowered: bool = False) -> str:
    """De dónde salió el nivel de una entrada: su ``basis`` lo dice cuando no es el suyo. Si hoy es menor que el que ella dice
    (``lowered``), lo bajaron los mapas (``_top_rank``)."""
    basis = str((it.get("severity") or {}).get("basis") or "")
    return SENAMHI_MAPS if lowered else next((who for words, who in LEVEL_BASIS if words in basis), None) or read_in(it)


def _through(e: dict) -> str:
    """Por dónde se supo de un aviso, junto a quién lo emite: «, difundido por el INDECI», « en Telegram». El correo sale al
    momento con lo que diga un solo canal, y quien lo recibe tiene que saber cuál fue. La lista y los mapas del SENAMHI, que son
    lo de siempre, no se nombran."""
    via, at = e.get("institution"), e.get("readIn") or ""
    relayed = f", difundido por {el(via)}" if via and via != issuer(e) else ""
    if at == SENAMHI_TELEGRAM:
        return f"{relayed} en Telegram"
    return relayed + (f", en {at}" if at.startswith("«") else "")


def _level_from(e: dict) -> str:
    """« (nivel según el INDECI)», al final de la frase, si el nivel de un aviso salió de otro lado que el aviso. Va al final porque
    el asunto del correo se corta a los 90 caracteres, y el peligro y el lugar importan más."""
    origin, at = e.get("levelIn"), e.get("readIn")
    if not e["rank"] or not origin or origin == at or {origin, at} <= USUAL:
        return ""
    return f" (nivel según {origin})"


def issued_by(e: dict) -> str:
    """Quién emitió el aviso y por dónde se supo: «del SENAMHI, difundido por el INDECI», «del SENAMHI en Telegram»."""
    return de(issuer(e)) + _through(e)


def level_words(label: Optional[str]) -> tuple[str, str]:
    """El nivel dentro de una frase, como (adjetivo, aclaración): un color va tras «aviso» y en minúscula («aviso
    rojo»); un nivel numerado o un umbral, entre paréntesis («(nivel 4)»); un aviso con zonas de varios niveles lo
    dice así, y uno sin nivel no dice nada (la etiqueta del mapa, «Sin escala de niveles», no es un nivel)."""
    if not label:
        return "", ""
    low = lower_first(label)
    if low in COLORS:
        return f" {low}", ""
    if label == "Varios niveles":
        return "", " (con zonas de distintos niveles)"
    if re.match(r"(nivel|umbral|alerta) ", low):
        return "", f" ({low})"
    return "", ""


def aviso_line(e: dict, opening: str, cutoff: Optional[datetime]) -> str:
    """«Nuevo aviso rojo del SENAMHI, difundido por el INDECI: lluvias intensas en Tumbes, hasta mié 11 nov, 23:59.»
    ``opening``: «Nuevo aviso», «Empieza el aviso»."""
    adj, note = level_words(e.get("level"))
    name = " ".join(filter(None, [f"{opening}{adj}", issued_by(e)])) + note
    return f"{name}: {e['what']}{where_when(e, cutoff)}{_level_from(e)}."


def _peak(ev: dict, now: datetime) -> tuple[int, dict[tuple, list[str]]]:
    """El nivel más alto que un aviso da a algún departamento y los departamentos que lo tienen, juntos los de iguales
    fechas: {(desde, hasta): [nombres]}, primero los que ya lo tienen y terminan antes."""
    top = max(rank_in(ev, d) for d in ev["deps"])
    by: dict[tuple, list[str]] = {}
    for d in ev["deps"]:
        if rank_in(ev, d) == top:
            by.setdefault(level_span(ev, d, top, now), []).append(DEP_NAMES[d])
    far = datetime.max.replace(tzinfo=timezone.utc)
    return top, dict(sorted(by.items(), key=lambda kv: (kv[0][0] is not None, kv[0][0] or far, kv[0][1] or far)))


def _starting_line(e: dict, cutoff: Optional[datetime]) -> str:
    """La línea de un aviso que empieza. Si su nivel más alto llega después, primero va el de ese día: «Empieza el aviso del
    SENAMHI: lluvias intensas, el mar 10 nov naranja en Tumbes; rojo en Piura, desde mié 11 nov, 00:00.» El de cada día lo dan los
    mapas. Va la fecha y no «hoy», porque el correo puede salir otro día. Si el aviso dice más que todos sus mapas, no se le pone a un lugar
    un nivel que ningún mapa le da."""
    today = {d: rank_now_in(e, d) for d in e["deps"]}
    top, peak = max(today.values(), default=0), max((rank_later_in(e, d) for d in e["deps"]), default=0)
    if not 0 < top < peak == _reach(e):
        return aviso_line(e, "Empieza el aviso", cutoff)
    here = join_es([DEP_NAMES[d] for d, r in today.items() if r == top], 3)
    then = e["level"] if e["rank"] == peak else LEVELS[peak][1]  # un boletín con «Varios niveles» no trae uno propio
    ahead, day = {**e, "rank": peak, "levelIn": SENAMHI_MAPS}, when(cutoff.isoformat()).split(",")[0]
    return (f"Empieza el aviso {issued_by(e)}: {e['what']}, el {day} {LEVELS[top][1].lower()} en {here}; "
            f"{lower_first(then)}{where_when(ahead, cutoff)}{_level_from(ahead)}.")


def where_when(ev: dict, now: datetime) -> str:
    """« en Cajamarca y La Libertad, hasta jue 24 dic, 23:59; en Lambayeque, hasta vie 25 dic, 23:59»: dónde y hasta
    cuándo tiene un aviso el nivel con que se lo nombra. Con todos sus departamentos y la fecha del aviso entero, el
    texto decía «(nivel 4): lluvias en Amazonas, Áncash y Apurímac», que estaban en amarillo y naranja."""
    if not ev["deps"]:
        why = " (los mapas no dicen dónde ni con qué nivel)" if ev["zoned"] else " en departamentos que no se pudieron leer"
        return f"{why}{_dates(*_span(ev, now))}"
    top, groups = _peak(ev, now)
    parts = [f" en {join_es(names, 3)}{_dates(*span)}" for span, names in groups.items()]
    more = f"; y en otros {n}" if (n := sum(len(v) for v in list(groups.values())[3:])) else ""
    # La institución dice un nivel y ninguno de sus mapas lo da: no se escribe un lugar con un nivel que no tiene.
    maps = "sus mapas" if issuer(ev) == "SENAMHI" else SENAMHI_MAPS  # un boletín del COEN se pinta con los del SENAMHI
    note = f" (en {maps}, {LEVELS[top][1].lower()})" if top not in (0, ev["rank"]) else ""
    return ";".join(parts[:3]) + more + note


def _span(ev: dict, now: datetime) -> tuple[Optional[datetime], Optional[datetime]]:
    """Desde cuándo rige un aviso, si todavía no empieza, y hasta cuándo."""
    start = _dt(ev["from"])
    return (start if start and start > now else None), _dt(ev["until"])


def unplaced(evs: list[dict]) -> list[dict]:
    """Los avisos vigentes o próximos sin un departamento, del nivel más alto al más bajo: no se pudo leer cuál, o los días de sus
    mapas ya terminaron. No están en ninguna fila ni en el mapa: si nadie los nombra, el boletín dice que no hay avisos."""
    return [e for e in evs if e["phase"] in ACTIVE and not e["deps"]]


def unplaced_text(evs: list[dict], now: datetime) -> str:
    """«Hay un aviso rojo del SENAMHI: lluvias intensas en departamentos que no se pudieron leer, hasta mié 11 nov, 23:59.
    Puede ser en el suyo: lea «Lluvia intensa en la sierra».»; "" si todos tienen lugar."""
    lost = unplaced(evs)
    if not lost:
        return ""
    adj, note = level_words(lost[0]["level"])
    rest = {1: "", 2: " Hay otro en el mismo caso."}.get(len(lost), f" Hay {len(lost) - 1} más en el mismo caso.")
    return (f"Hay un aviso{adj} {issued_by(lost[0])}{note}: {lost[0]['what']}{where_when(lost[0], now)}. "
            f"Puede ser en el suyo: lea «{lost[0]['title']}».{rest}")


def _dates(start: Optional[datetime], end: Optional[datetime]) -> str:
    if start:
        return f", desde {when(start.isoformat())}"
    return f", hasta {when(end.isoformat())}" if end else ""


def join_es(xs: list[str], limit: int = 0) -> str:
    """«A, B y C»; con ``limit``, «A, B, C y 5 más»: una lista cortada sin decirlo se lee como completa. Si sobra uno solo se
    nombra, que ocupa lo mismo. «e» ante el sonido i. Igual que ``joinEs`` (public/assets/js/lib/lista.js): las dos pasan
    ``python/tests/fixtures/listas.json``."""
    xs = [x for x in xs if x]
    if limit and len(xs) > limit + 1:
        return f"{', '.join(xs[:limit])} y {len(xs) - limit} más"
    if len(xs) < 2:
        return "".join(xs)
    return f"{', '.join(xs[:-1])} {'e' if re.match(r'i|í|hi(?!e)', xs[-1], re.I) else 'y'} {xs[-1]}"


def short(t: str, n: int = 140) -> str:
    t = re.sub(r"^Aviso del SENAMHI: ", "SENAMHI: ", t or "").strip()
    letters = re.sub(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ]", "", t)
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.7:
        t = t.lower().capitalize()
        t = re.sub(r"\b(indeci|coen|senamhi|igp|dhn)\b", lambda m: m.group(0).upper(), t)
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def alerts_group(feed: Optional[dict]) -> dict:
    """El grupo «alertas» de ``feed.json`` ({} si no está)."""
    return next((g for g in (feed or {}).get("groups") or [] if isinstance(g, dict) and g.get("id") == "alertas"), {}) or {}


def unconfirmed(feed: Optional[dict]) -> list[dict]:
    """Los avisos que dejaron de contarse porque nadie pudo leer su fuente (``unread``, ``rios``), no porque terminaran. ``readAt``: cuándo se
    leyeron por última vez."""
    return [{"key": _event_key(it), "rank": rank_of(it), "deps": _places(it)[0], "readAt": it.get("readAt")}
            for it in alerts_group(feed).get("items") or [] if it.get("unread") and is_fen(it)]


def unconfirmed_deps(avisos: list[dict]) -> dict[str, int]:
    """Por departamento, el nivel más alto de los de ``unconfirmed``."""
    out: dict[str, int] = {}
    for a in avisos:
        for d in a["deps"]:
            out[d] = max(out.get(d, 0), a["rank"])
    return out


def untold(avisos: list[dict], dep: str, before: int, known) -> int:
    """El nivel más alto que nadie pudo volver a leer en un departamento que estaba en ``before``, si falta decirlo; si no, -1. Se dice
    cuando el departamento baja de ese nivel: ese día, o después si otro aviso (``known``: los de la edición anterior) lo tenía igual o más
    alto. Uno más alto que ``before`` se dejó de leer antes y ya se dijo."""
    return max((a["rank"] for a in avisos if dep in a["deps"] and (a["key"] in known or a["rank"] <= before)), default=-1)


def forecasts(feed: Optional[dict], now: datetime) -> tuple[dict[str, dict], list[dict]]:
    """Los pronósticos de 24 horas (``pronosticos``): (capa → el que rige o, si no se tiene el siguiente, el que terminó; los que
    terminaron sin que el feed traiga los niveles del siguiente). En ese rato el nivel de la página baja sin que nadie haya dicho que
    el peligro bajó. ``ranks``: el nivel que da en cada departamento."""
    rows, daily, lapsed = _fen_rows(feed), {}, []
    for layer in DAILY:
        live, old = _layer_forecasts(rows, layer, now)
        if last := live or old:
            daily[layer] = {"until": _ended(last), "ranks": _ranks(last)}
        if ranks := _still_missing(_ranks(old), live, _unread_deps(rows, layer, now) - _repeated(live, layer)):
            lapsed.append({"layer": layer, "ended": _ended(old), "ranks": ranks})
    return daily, lapsed


def _layer_forecasts(rows: list[dict], layer: str, now: datetime) -> tuple[list[dict], list[dict]]:
    """(los avisos del pronóstico que rige, los del último que terminó), de los que se leyó el nivel. Si de la capa no rige ninguno, los
    del boletín del COEN que la repite; pero si queda el que terminó, solo cuentan los del día siguiente (``_next_day``)."""
    read = [it for it in rows if _rated(it)]
    live, old = _last_forecasts([it for it in read if it.get("source") == layer], now)
    if live:
        return live, old
    repeated = _last_forecasts([it for it in read if series(it.get("source"), it.get("title")) == layer], now)
    return (_next_day(repeated[0], old), old) if old else repeated


def _next_day(live: list[dict], old: list[dict]) -> list[dict]:
    """Los del COEN que dicen qué sigue a ``old``: empiezan cuando ya terminó y nombran departamentos. El del mismo día rige una hora
    más que la capa, y uno sin lugares solo avisa que hay otro."""
    end = _ends(old[0])
    return [it for it in live if (start := _dt((it.get("valid") or {}).get("from"))) and start >= end and _places(it)[0]]


def _fen_rows(feed: Optional[dict]) -> list[dict]:
    return [it for it in alerts_group(feed).get("items") or [] if is_fen(it) and _ends(it)]


def _past(feed: Optional[dict], now: datetime) -> dict[str, dict]:
    """Capa → el último pronóstico que terminó, haya llegado o no el siguiente."""
    olds = {layer: _layer_forecasts(_fen_rows(feed), layer, now)[1] for layer in DAILY}
    return {layer: {"until": _ended(old), "ranks": _ranks(old), "keys": _row_keys(old)} for layer, old in olds.items() if old}


def _daily_keys(feed: Optional[dict], now: datetime) -> dict[str, dict[str, str]]:
    """Capa → la clave de la fila que da el nivel en cada departamento, del pronóstico de ``forecasts``: el SENAMHI publica una por nivel."""
    lasts = {layer: next(filter(None, _layer_forecasts(_fen_rows(feed), layer, now)), None) for layer in DAILY}
    return {layer: _row_keys(its) for layer, its in lasts.items() if its}


def _row_keys(its: list[dict]) -> dict[str, str]:
    return {d: key for _, d, key in sorted((r, d, _event_key(it)) for it in its for d, r in _dep_ranks(it).items())}


def _clean_keys(layers: Any) -> dict[str, dict[str, str]]:
    if not isinstance(layers, dict):
        return {}
    return {k: {str(d): key for d, key in v.items() if isinstance(key, str)} for k, v in layers.items() if k in DAILY and isinstance(v, dict)}


def _half_read(feed: Optional[dict], now: datetime, prev: Optional[dict], daily: dict[str, dict]) -> dict[str, dict]:
    """Capa → el último nivel que se leyó en cada departamento que su pronóstico más nuevo nombra sin nivel. Aunque ese pronóstico
    termine, nadie dijo que allí bajó: al día siguiente, a las 12:00, salía «Cusco baja de rojo a sin avisos»."""
    rows, out = _fen_rows(feed), {}
    for layer in DAILY:
        until, deps = _blind(rows, layer, now)
        known = {}
        for f in (_layer(daily, layer), _layer((prev or {}).get("daily"), layer), _layer((prev or {}).get("blind"), layer)):
            known.update(f)
        if ranks := {d: known[d] for d in sorted(deps) if d in known}:
            out[layer] = {"until": iso(until.isoformat()), "ranks": ranks}
    return out


def _layer(layers: Optional[dict], layer: str) -> dict[str, int]:
    return ((layers or {}).get(layer) or {}).get("ranks") or {}


def _blind(rows: list[dict], layer: str, now: datetime) -> tuple[Optional[datetime], set[str]]:
    """(hasta cuándo rige, los departamentos que nombra sin nivel) del pronóstico más nuevo de una capa, si alguno quedó sin leer."""
    mine = [it for it in rows if it.get("source") == layer and (phase(it, now) == "vigente" or just_ended(layer, None, it["valid"], now))]
    last = max(map(_ends, mine), default=None)
    live, _ = _layer_forecasts(rows, layer, now)
    deps = {d for it in mine if _ends(it) == last and not _rated(it) for d in _places(it)[0]}
    return last, deps - _repeated(live, layer)


def _still_missing(old: dict[str, int], live: list[dict], blind: set[str]) -> dict[str, int]:
    """Donde no se sabe qué sigue al pronóstico que terminó: en todos o, si ya llegó el siguiente (``live``), en los de ``blind``."""
    return {d: r for d, r in old.items() if not live or d in blind}


def _unread_deps(rows: list[dict], layer: str, now: datetime) -> set[str]:
    """Los departamentos que el pronóstico que rige nombra sin un nivel que se pueda leer: ahí no se sabe si el anterior bajó."""
    blind = [it for it in rows if it.get("source") == layer and not _rated(it) and phase(it, now) == "vigente"]
    return {d for it in blind for d in _places(it)[0]}


def _repeated(live: list[dict], layer: str) -> set[str]:
    """Los departamentos a los que el boletín del COEN les da el nivel que en la capa no se pudo leer."""
    return {d for it in live if it.get("source") != layer for d in _places(it)[0]}


def _rated(it: dict) -> bool:
    """Si se le leyó un nivel, aunque sea el 1 (verde), o trae los de sus zonas («Varios niveles»)."""
    return bool(it.get("severity") or (it.get("detail") or {}).get("zones"))


def _last_forecasts(its: list[dict], now: datetime) -> tuple[list[dict], list[dict]]:
    """(el que rige, el último que terminó). A las 12:00 en punto rigen dos: el que termina primero."""
    live = [it for it in its if phase(it, now) == "vigente"]
    old = [it for it in its if just_ended(it.get("source"), it.get("title"), it["valid"], now)]
    first, last = min(map(_ends, live), default=None), max(map(_ends, old), default=None)
    return [it for it in live if _ends(it) == first], [it for it in old if _ends(it) == last]


def _ends(it: dict) -> Optional[datetime]:
    return _dt((it.get("valid") or {}).get("until"))


def _ended(its: list[dict]) -> str:
    return iso(_ends(its[0]).isoformat())


def _ranks(its: list[dict]) -> dict[str, int]:
    return _top_by_dep(list(map(_dep_ranks, its)))


def _dep_ranks(it: dict) -> dict[str, int]:
    """El nivel que da un pronóstico en cada departamento, del amarillo para arriba: el de sus zonas, que pintan también los que su
    texto no nombra."""
    drawn = active_levels(it, _ends(it))
    ranks = by_unit(drawn, 2) or dict.fromkeys(_places(it)[0], rank_of(it))
    return {d: r for d, r in ranks.items() if r > 0}


def _top_by_dep(ranks: list[dict[str, int]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in ranks:
        out = _merge(out, r, max)
    return out


def _lapsed_counts(ended: list[dict], segs: list[dict]) -> dict:
    """``sinPronostico``: en cuántos departamentos daba más nivel que los avisos que quedan hoy; ``pronosticoQueFalta``: cuál es."""
    above = _waits(ended, segs)
    return {"sinPronostico": len({d for w in above.values() for d in w["deps"]}), "pronosticoQueFalta": _which(above) or None}


def _waits(ended: list[dict], segs: list[dict], prev: Optional[dict] = None) -> dict[str, dict]:
    """Capa → los departamentos a los que el pronóstico que terminó les daba más nivel que los avisos que quedan hoy. ``prev``: el estado
    anterior; los que ya esperaban ese mismo siguen, aunque otro aviso los tape por un rato: su fin ya se dijo."""
    here = {s["code"]: today(s) for s in segs}
    above = {a["layer"]: {"until": a["ended"], "deps": sorted(d for d, r in a["ranks"].items()
             if r > here.get(d, 3) or waited(prev or {}, a["layer"], a["ended"], d))} for a in ended}
    return {layer: w for layer, w in above.items() if w["deps"]}


def _which(layers) -> str:
    """«lluvia y quebradas»: los pronósticos de esas capas."""
    layers = set(layers)
    return join_es([name for layer, name in DAILY.items() if layer in layers])


def _unconfirmed_count(avisos: list[dict], segs: list[dict]) -> int:
    """En cuántos departamentos el aviso que no se pudo confirmar era más alto que lo que sí se leyó y rige hoy."""
    lost = unconfirmed_deps(avisos)
    return sum(1 for s in segs if lost.get(s["code"], -1) > rank_today(s))


def rank_today(s: dict) -> int:
    """El nivel que rige hoy en un departamento, o -1. ``rank`` es el de lo próximo si hoy no hay nada, y el que tuvo si ya venció
    (``ended``, en los momentos de después del corte)."""
    return s["rank"] if s["now"] and not s.get("ended") else -1


def unread_text(failed: list[str]) -> list[str]:
    """Un departamento sin avisos con una fuente que falta no está en calma: el correo y el mensaje para compartir no lo decían.
    La lista pudo responder y llegar vacía, incompleta o repetida (``rios.sin_leer``)."""
    return [f"No hay una lectura completa y al día de {join_es(failed, 3)}: puede faltar algún aviso."] if failed else []


def copied_text(copies: Optional[list[str]]) -> list[str]:
    """Lo que no llegó del SENAMHI sino de la copia que tiene otra institución (``respaldos``), con el día de su aviso."""
    return [f"El servidor del SENAMHI no respondió y esto se leyó de una copia: {join_es(copies)}."] if copies else []


def _happened(it: dict) -> Optional[datetime]:
    """Cuándo ocurrió el hecho de un reporte, o nada si la fecha no puede ser: es posterior al reporte, o con un año más caería en el
    mes anterior a él. En enero se escribe el año que pasó, y una emergencia de hoy saldría como de hace doce meses."""
    at, published = _dt(it.get("occurred")), _dt(it.get("date"))
    if not at or not published or at > published:
        return None
    return None if timedelta(days=365) <= published - at <= timedelta(days=396) else at


def _fact(it: dict, now: datetime) -> str:
    """De qué es un reporte: «reciente» (ocurrió en las últimas ``REPORT_HOURS`` horas), «anterior», «inminente» (todavía no ocurre) o
    «sin-fecha» (no se leyó cuándo: puede ser de hoy, y no se dice que no)."""
    if (it.get("title") or "").lower().startswith("peligro inminente"):
        return "inminente"
    at = _happened(it)
    if not at:
        return "sin-fecha"
    return "reciente" if now - at <= timedelta(hours=REPORT_HOURS) else "anterior"


def _report(it: dict, deps: list[str], now: datetime) -> dict:
    """Un reporte del INDECI publicado en las últimas ``REPORT_HOURS`` horas. El COEN publica también reportes de hechos de semanas
    atrás y de peligros que todavía no ocurren: el 28-12-2026, 17 de los 43 que el Boletín contaba como «emergencias en las últimas
    72 horas»."""
    at = _happened(it)
    return {"id": it.get("id"), "title": short(it.get("title") or "", 110), "date": iso(it.get("date")),
            "occurred": iso(at.isoformat()) if at else None, "fact": _fact(it, now),
            "institution": it.get("institution"), "deps": deps, "url": safe_url(of_item(it).get("url"))}


def damage_count(seg: dict) -> str:
    """La celda «Daños 72 h». Un reporte sin fecha legible puede ser de hoy: un 0 solo se leería como calma. Igual que ``damageCount``."""
    return f"{seg['reports']}{f' + {n} sin fecha' if (n := seg['reportsUndated']) else ''}"


def _recent(reports: list[dict]) -> list[dict]:
    return [r for r in reports if r["fact"] == "reciente"]


def events(feed: Optional[dict], now: datetime) -> tuple[list[dict], list[dict], int]:
    """(avisos activos relacionados con El Niño, reportes de daños publicados en las últimas 72 h, otros avisos activos)."""
    group = alerts_group(feed)
    merged: dict[str, dict] = {}
    owner: dict[str, int] = {}
    reports, others = [], 0
    for it in filterfalse(_closes_swell, group.get("items") or []):
        ph = phase(it, now)
        deps, fine, approx = _places(it)
        if it.get("kind") == "reporte":
            t = _dt(it.get("date"))
            if is_fen(it) and t and now - t <= timedelta(hours=REPORT_HOURS) and deps:
                reports.append(_report(it, deps, now))
            continue
        if ph not in (*ACTIVE, *CLOSED.values()):
            continue
        if not is_fen(it):
            others += ph in ACTIVE
            continue
        key = _event_key(it)
        zf = zone_fields(it, now)
        deps = _zone_deps(zf.pop("_levels"), deps)
        rank = _top_rank(it, zf["depRanks"], now)
        sev, hz, title = it.get("severity") or {}, hazards_of(it), it.get("title") or ""
        ev = {
            "key": key, "id": it.get("id"), "institution": it.get("institution"), "issuer": issuer_of(it),
            "alsoBy": also_by(it), "readIn": read_in(it), "levelIn": level_in(it, rank < rank_of(it)),
            "title": short(title), "hazards": [h for h in hz if h in FEN_HAZARDS],
            "what": hazard_text(hz, title), "whatList": hazard_words(hz, title),
            "rank": rank, "level": level_label(it) if rank == rank_of(it) else LEVELS[rank][1], "scale": sev.get("scaleLabel") or None,
            "kind": it.get("kind"), "phase": ph, "from": iso((it.get("valid") or {}).get("from")),
            "until": iso((it.get("valid") or {}).get("until")), "date": iso(it.get("date")), "deps": deps,
            "places": _once(*fine.values()), "_placesIn": fine, "approx": approx, **event_links(it),
            **zf, "zoned": drawn_rank(it) > 0,
        }
        old = merged.get(key)
        if old is None:
            merged[key], owner[key] = ev, precedence(it)
            continue
        # El mismo aviso por otra vía: uno solo, con los datos de su fuente de origen (``precedence``).
        main, other = (ev, old) if precedence(it) > owner[key] else (old, ev)
        owner[key] = max(owner[key], precedence(it))
        main["alsoBy"] = sorted({*main["alsoBy"], *other["alsoBy"], other["institution"]} - {main["institution"]})
        _merge_level(main, other)
        main["deps"] = list(dict.fromkeys(main["deps"] + other["deps"]))
        merge_zone_ranks(main, other)
        _merge_places(main, other)
        main["phase"] = next((p for p in CLOSED.values() if p in (main["phase"], other["phase"])), main["phase"])
        merged[key] = main
    evs = sorted(merged.values(), key=lambda e: (e["phase"] in CLOSED.values(), -_reach(e), e["phase"] == "proxima",
                                                 -(_dt(e["date"]) or now).timestamp()))
    reports.sort(key=lambda r: r["date"] or "", reverse=True)
    return evs, reports, others


# ---------------------------------------------------------------------------------------------------------------
# Segmentos (departamentos)
# ---------------------------------------------------------------------------------------------------------------
def scenario_by_dep(esc: Optional[dict]) -> dict[str, dict]:
    out = {d: {"districts": 0, "muyAlto": 0, "alto": 0} for d in DEP_NAMES}
    for code, row in ((esc or {}).get("districts") or {}).items():
        dep = str(code)[:2]
        if dep not in out:
            continue
        lv = [r[0] for r in row or [] if isinstance(r, list) and r and isinstance(r[0], int)]
        if not lv:
            continue
        out[dep]["districts"] += 1
        worst = min(lv)
        if worst == 0:
            out[dep]["muyAlto"] += 1
        elif worst == 1:
            out[dep]["alto"] += 1
    return out


def _dep_level(mine: list[dict], code: str) -> tuple[int, list[dict], bool, int]:
    """(nivel, avisos de ese nivel, si es de hoy, nivel más alto que viene si es mayor) de un departamento. El color es
    el de hoy; sin nivel hoy, el de lo próximo («Desde …»), como el mapa de alertas (docs/niveles-de-aviso.md)."""
    if not mine:
        return -1, [], False, 0
    today, up = _ranks_here(mine, code)
    if today > 0:
        return today, [e for e in mine if rank_now_in(e, code) == today], True, up
    unrated_now = [e for e in mine if _unrated_now(e)]
    if unrated_now:
        return 0, unrated_now, True, up
    return _coming(mine, code)


def _ranks_here(mine: list[dict], code: str) -> tuple[int, int]:
    """(nivel de hoy, nivel más alto que viene si es mayor que el de hoy, o 0) de los avisos de un departamento."""
    today = max(rank_now_in(e, code) for e in mine)
    up = max(rank_later_in(e, code) for e in mine)
    return today, up if up > today else 0


def _unrated_now(e: dict) -> bool:
    """Un aviso vigente sin nivel ni zonas (verde, sin escala, pendiente): pinta «sin nivel» hoy."""
    return e["phase"] != "proxima" and not e["rank"] and not e.get("depRanks")


def _coming(mine: list[dict], code: str) -> tuple[int, list[dict], bool, int]:
    """Nada hoy: lo que viene, rayado sobre el fondo. Un aviso por zonas ya vigente que llega aquí mañana es próximo
    aquí aunque esté vigente en otra parte."""
    top = max(rank_in(e, code) for e in mine)
    at_top = [e for e in mine if rank_in(e, code) == top]
    return top, at_top, any(e["phase"] != "proxima" and not e.get("depRanks") for e in at_top), 0


def _starts(evs: list[dict], code: str, rank: int, now: datetime) -> Optional[datetime]:
    """Desde cuándo tendrá el departamento un nivel que todavía no empieza."""
    return min(filter(None, (level_span(e, code, rank, now)[0] for e in evs)), default=None)


def _iso(t: Optional[datetime]) -> Optional[str]:
    return iso(t.isoformat()) if t else None


def _level_end(mine: list[dict], code: str, rank: int, now: datetime, running: bool) -> dict:
    """``until``: hasta cuándo sigue el departamento en su nivel; si uno de los avisos que se lo dan no dice cuándo termina,
    no hay fecha que dar (None), aunque otro sí la diga. ``rankThen``: el nivel más alto que le queda después, si no es
    mayor que el de hoy (ese es ``rankLater``); si es el mismo, es «otra vez»."""
    known, end, then = level_run(mine, code, rank, now, running)
    return {"until": _iso(end) if known else None, "rankThen": then, "labelThen": LEVELS[then][1] if then else None}


def _spell(mine: list[dict], code: str, top: tuple[int, list[dict], bool, int], now: datetime) -> dict:
    """Los plazos de un departamento. ``since``: desde cuándo rige su nivel, si aún no. ``laterSince``: desde cuándo tendrá el más
    alto que viene; ahí termina el de hoy, aunque el aviso que lo da siga («amarillo hasta el lunes 23:59» con el naranja de otro
    aviso desde el lunes 00:00). ``coming``: lo que viene, dicho con su fecha."""
    rank, at_top, running, later = top
    since = _starts(at_top, code, rank, now)
    out = {"since": _iso(since), "laterSince": None, **_level_end(mine, code, rank, now, running), "coming": None}
    if not later:
        return {**out, "coming": None if running or rank < 0 else _arrives(rank, since)}
    start = _starts(mine, code, later, now)
    # El de hoy termina donde empieza cualquiera más alto: con naranja el viernes y rojo el sábado, el amarillo dura hasta el viernes.
    higher = [_iso(_starts(mine, code, r, now)) for r in range(rank + 1, later + 1)]
    until = min(filter(None, (out["until"], *higher)), default=None)
    return {**out, "laterSince": _iso(start), "until": until, "rankThen": 0, "labelThen": None, "coming": _arrives(later, start)}


def _arrives(rank: int, start: Optional[datetime]) -> str:
    """«llega a rojo desde mié 11 nov, 00:00»."""
    return f"llega a {LEVELS[rank][1].lower()} {_from_when(_iso(start))}"


def _from_when(start: Optional[str]) -> str:
    return f"desde {when(start)}" if start else "en los próximos días"


def _rank_shown(ev: dict, code: str) -> int:
    """El nivel con que se lista un aviso en un departamento: el de hoy o, si aún no empieza allí, el que viene."""
    return rank_now_in(ev, code) or rank_in(ev, code)


def _damage_fields(rep: list[dict]) -> dict:
    """Los reportes de un departamento: los de hechos de estas horas, los demás y, de esos, los que no tienen fecha legible."""
    recent = _recent(rep)
    return {"reports": len(recent), "reportsOther": len(rep) - len(recent), "reportsUndated": sum(r["fact"] == "sin-fecha" for r in rep),
            "reportTitles": [r["title"] for r in recent[:3]]}


def segments(evs: list[dict], reports: list[dict], esc: Optional[dict], now: datetime) -> list[dict]:
    sc = scenario_by_dep(esc)
    rows = []
    for code, name in DEP_NAMES.items():
        mine = [e for e in evs if code in e["deps"] and e["phase"] in ACTIVE]
        top, at_top, now_, later = _dep_level(mine, code)
        hz = []
        for e in mine:
            for w in e["whatList"]:
                if w and w not in hz:
                    hz.append(w)
        places = []
        for e in at_top:
            for p in _where(e, code, top, "zoneProvincesNow" if now_ else "zoneProvinces"):
                if p not in places:
                    places.append(p)
        cls, label, _ = LEVELS[top]
        listed = sorted(mine, key=lambda e: (-_rank_shown(e, code), e["phase"] == "proxima"))
        rows.append({
            "code": code, "name": name, "rank": top, "color": cls, "label": label, "now": now_,
            # El nivel más alto de los próximos días si es mayor que el de hoy (0 si no): el mapa lo raya encima.
            "rankLater": later, "labelLater": LEVELS[later][1] if later else None,
            **_spell(mine, code, (top, at_top, now_, later), now),
            # Cada aviso con el nivel que tiene aquí, no el más alto que tiene en otra parte.
            "events": [e["key"] for e in listed], "eventRanks": [_rank_shown(e, code) for e in listed],
            "eventsActive": len(mine),
            "eventsAtTop": len(at_top), "hazards": hz, "places": places,
            "institutions": sorted({e["institution"] for e in at_top}),
            # Todas las instituciones con avisos aquí: la columna «Fuente» del sitio y del correo (antes el correo
            # mostraba solo las del nivel más alto y el sitio todas, y no coincidían).
            "institutionsAll": sorted({i for e in mine for i in [e["institution"], *e["alsoBy"]] if i}),
            "scenario": sc[code], **_damage_fields([r for r in reports if code in r["deps"]]),
        })
    return in_order(rows)


def in_order(rows: list[dict]) -> list[dict]:
    """Los departamentos en el orden de criticidad (``ORDER``), con su puesto."""
    share = lambda r: r["scenario"]["muyAlto"] / r["scenario"]["districts"] if r["scenario"]["districts"] else 0  # noqa: E731
    rows = sorted(rows, key=lambda r: (_last(r), -r["rank"], not r["now"], -r["eventsAtTop"], -r["eventsActive"],
                                       -r["reports"], -share(r), r["name"]))
    for i, r in enumerate(rows, 1):
        r["position"] = i
    return rows


def _last(r: dict) -> int:
    """Primero los que tienen avisos, después los que los tenían y ya vencieron (``moments``), y al final el resto."""
    return 2 if r["rank"] < 0 else 1 if r.get("ended") else 0


def level_counts(segs: list[dict]) -> dict[str, int]:
    """Cuántos departamentos hay en cada nivel; los que solo tienen avisos ya vencidos se cuentan aparte."""
    live = [s["rank"] for s in segs if not s.get("ended")]
    out = {k: live.count(r) for k, r in (("rojo", 3), ("naranja", 2), ("amarillo", 1), ("sinNivel", 0), ("verde", -1))}
    return {**out, "vencidos": len(segs) - len(live)}


# ---------------------------------------------------------------------------------------------------------------
# El Niño: ENFEN, NOAA y escenario
# ---------------------------------------------------------------------------------------------------------------
def enso_block(official: Optional[dict], freshness: Optional[dict]) -> dict:
    off = official or {}
    e, n = off.get("enfen") or {}, off.get("noaa") or {}
    items = (freshness or {}).get("items") or {}
    out: dict[str, Any] = {"enfen": None, "noaa": None, "outlook": [], "probabilities": []}
    if e.get("status"):
        code = e.get("statusCode")
        out["enfen"] = {"status": e["status"], "code": code, "number": e.get("number"),
                        "issued": e.get("issued"), "next": e.get("nextIssue"), "stale": bool(e.get("stale")),
                        "url": safe_url(e.get("documentUrl")) or safe_url(e.get("url")),
                        # Escalón del sistema de alerta del ENFEN (No activo → Vigilancia → Alerta), para la escala
                        # de la versión C. Sale del código de estado que ya lee el pipeline, no de un cálculo propio.
                        "step": 2 if str(code or "").startswith("alerta") else 1 if str(code or "").startswith("vigilancia")
                        else 0 if code == "no_activo" else None,
                        "phase": "nina" if str(code or "").endswith("_nina") else "nino" if code and code != "no_activo" else None,
                        "summary": re.split(r"(?<=\.)\s", e.get("summary") or "")[0] or None}
        if not e.get("stale"):
            out["outlook"] = [{"region": o.get("region"), "phase": o.get("phase"), "magnitude": o.get("magnitude"),
                               "until": o.get("until"), "quote": o.get("quote")} for o in e.get("outlook") or []]
    inf = e.get("informe") or {}
    if (inf.get("probabilities") and not e.get("stale")
            and (items.get("enfen-probabilities") or {}).get("state") != "vencido"):
        for t in inf["probabilities"]:
            s = t.get("summer") or {}
            ok = {k: v for k, v in s.items() if k in CAT_ES and isinstance(v, (int, float)) and not isinstance(v, bool)
                  and 0 < v <= 100}
            top = sorted(((v, k) for k, v in ok.items()), reverse=True)[:2]
            if top:
                out["probabilities"].append({
                    "region": t.get("region"), "summer": [{"category": k, "label": CAT_ES.get(k, k), "pct": v}
                                                          for v, k in top],
                    # La distribución completa, de frío a cálido (el orden de CAT_ES), y lo que no entra en las dos
                    # primeras: sin esto, «65 % y 30 %» se leía como si el resto fuera imposible.
                    "all": [{"category": k, "label": CAT_ES[k], "pct": ok[k]} for k in CAT_ES if k in ok],
                    "other": max(0, round(sum(ok.values()) - sum(v for v, _ in top), 1)),
                    "informe": inf.get("number"), "page": (t.get("evidence") or {}).get("page"),
                    "url": safe_url(inf.get("url"))})
    if n.get("status"):
        out["noaa"] = {"status": n.get("statusEs") or n["status"], "issued": n.get("issued"),
                       "next": n.get("nextIssue"), "stale": bool(n.get("stale")), "url": safe_url(n.get("url"))}
    return out


def scenario_block(esc: Optional[dict], segs: list[dict]) -> Optional[dict]:
    if not esc or not esc.get("districts"):
        return None
    sc = esc.get("scenario") or {}
    tops = sorted((s for s in segs if s["scenario"]["muyAlto"]), key=lambda s: -s["scenario"]["muyAlto"])[:5]
    return {"id": sc.get("id"), "from": sc.get("from"), "until": sc.get("until"), "prepared": sc.get("prepared"),
            "muyAlto": sum(s["scenario"]["muyAlto"] for s in segs), "alto": sum(s["scenario"]["alto"] for s in segs),
            "districts": sum(s["scenario"]["districts"] for s in segs),
            "top": [{"code": s["code"], "name": s["name"], "muyAlto": s["scenario"]["muyAlto"]} for s in tops],
            "url": esc.get("url"), "carried": bool(esc.get("carried"))}


# ---------------------------------------------------------------------------------------------------------------
# Resumen: qué se viene, en cuatro líneas
# ---------------------------------------------------------------------------------------------------------------
def _unread_line(failed: list[str]) -> list[dict]:
    return [{"id": "sin-leer", "title": "Fuentes que faltan", "text": t} for t in unread_text(failed)]


def _copied_line(copies: Optional[list[str]]) -> list[dict]:
    return [{"id": "copia", "title": "Leído de una copia", "text": t} for t in copied_text(copies)]


def _without_departments(lost: str) -> str:
    return lost or ("Ninguna institución tiene hoy un aviso vigente o próximo relacionado con El Niño. "
                    "Eso no quiere decir que no haya peligro: siga al SENAMHI y al INDECI.")


#: Los reportes que no son de una emergencia de estas horas: cómo se dicen uno y varios.
OTHER_FACTS = {"anterior": ("1 reporte de un hecho anterior", "{} reportes de hechos anteriores"),
               "inminente": ("1 de peligro inminente", "{} de peligro inminente"),
               "sin-fecha": ("1 sin fecha legible del hecho", "{} sin fecha legible del hecho")}


def _others_text(reports: list[dict]) -> str:
    """«15 reportes de hechos anteriores y 2 de peligro inminente»; vacío si no hay ninguno."""
    n = {k: sum(r["fact"] == k for r in reports) for k in OTHER_FACTS}
    said = [one if n[k] == 1 else many.format(n[k]) for k, (one, many) in OTHER_FACTS.items() if n[k]]
    if said and "reporte" not in said[0]:
        said[0] = said[0].replace(" ", " reporte " if said[0].startswith("1 ") else " reportes ", 1)
    return join_es(said)


def _damage_text(reports: list[dict]) -> str:
    """Cuántas emergencias ocurrieron en estas horas y, aparte, de qué son los demás reportes nuevos. Va en una sola oración: «El boletín
    en 30 segundos» muestra solo la primera. Las horas son las de antes del corte: la edición puede leerse días después."""
    recent, others = _recent(reports), _others_text(reports)
    n, hours = len(recent), f"en las {REPORT_HOURS} horas anteriores al corte"
    if not n:
        return f"El INDECI publicó {others} {hours}."
    deps = list(dict.fromkeys(DEP_NAMES[d] for r in recent for d in r["deps"]))
    what = "1 emergencia por lluvias, huaicos u oleaje ocurrida" if n == 1 else f"{n} emergencias por lluvias, huaicos u oleaje ocurridas"
    return f"El INDECI reportó {what} {hours} ({join_es(deps, 4)}){f'; también publicó {others}' if others else ''}."


def headline(enso: dict, segs: list[dict], evs: list[dict], reports: list[dict], scen: Optional[dict],
             now: datetime, failed: list[str] = (), copies: Optional[list[str]] = None) -> list[dict]:
    lines = []
    e = enso.get("enfen")
    if e:
        ref = join_es([f"comunicado oficial N° {e['number']}" if e.get("number") else "comunicado oficial",
                       day(e.get("issued"))]).replace(" y ", ", ", 1)
        txt = f"El ENFEN mantiene «{e['status']}» ({ref})."
        # «brief»: lo que no dicen ya el recuadro del ENFEN, sus barras de probabilidad y los contadores (la página y
        # el correo los muestran al lado; repetirlos alarga sin informar).
        brief = ""
        if e["stale"]:
            txt = brief = (f"El último comunicado del ENFEN leído es «{e['status']}»"
                           f"{' (N° ' + str(e['number']) + ')' if e.get('number') else ''}; ya debió salir uno más reciente.")
        ol = next((o for o in enso["outlook"] if o["region"] == "nino12"), None)
        if ol and ol.get("magnitude"):
            mag = (f"En la costa norte, El Niño tendría magnitud {MAG_ES.get(ol['magnitude'], ol['magnitude'])}"
                   f"{' hasta ' + month(ol['until']) if ol.get('until') else ''}.")
            txt += " " + mag
            brief = f"{brief} {mag}".strip()
        pr = next((p for p in enso["probabilities"] if p["region"] == "nino12"), None)
        if pr:
            txt += (" Para el verano, el ENFEN estima " + join_es([f"{x['pct']} % de {x['label']}" for x in pr["summer"]])
                    + f" en {REGION_ES['nino12']} (informe técnico N° {pr['informe']}).")
        lines.append({"id": "enso", "title": "El Niño", "text": txt, "brief": brief})
    by = {r: [s for s in segs if s["rank"] == r] for r in (3, 2, 1, 0)}
    if any(by[r] for r in (3, 2, 1, 0)):
        parts = []
        for r, word in ((3, "rojo"), (2, "naranja"), (1, "amarillo")):
            if by[r]:
                names = [s["name"] for s in by[r]]
                parts.append(f"{len(names)} en {word} ({join_es(names, 4)})")
        if by[0]:
            parts.append(f"{len(by[0])} con avisos sin nivel")
        top = next((x for x in evs if x["phase"] in ACTIVE), None)
        txt = f"Departamentos con avisos oficiales: {join_es(parts)}."
        brief = ""
        if top:
            adj, note = level_words(top["level"])
            running = "" if top["from"] and top["phase"] == "proxima" or top["until"] else ", en curso"
            brief = f"El aviso más alto es el{adj} {issued_by(top)}{note}: {top['what']}{where_when(top, now)}{running}{_level_from(top)}."
            txt += " " + brief
        lines.append({"id": "avisos", "title": "Qué se viene", "text": txt, "brief": brief})
    else:
        lines.append({"id": "avisos", "title": "Qué se viene", "text": _without_departments(unplaced_text(evs, now))})
    lines += _unread_line(failed) + _copied_line(copies)
    if scen:
        lines.append({"id": "riesgo", "title": "Riesgo esperado",
                      "text": f"El escenario del CENEPRED para {month(scen['from'])} a {month(scen['until'])} pone "
                              f"{scen['muyAlto']} distritos en riesgo muy alto y {scen['alto']} en alto por lluvias"
                              f"{', sobre todo en ' + join_es([t['name'] for t in scen['top'][:3]]) if scen['top'] else ''}."})
    if reports:
        lines.append({"id": "danos", "title": "Daños recientes", "text": _damage_text(reports)})
    return lines


# ---------------------------------------------------------------------------------------------------------------
# Cambios y ediciones
# ---------------------------------------------------------------------------------------------------------------
def _facts(e: dict) -> dict:
    return {k: e[k] for k in ("rank", "phase", "title", "from", "until")}


def state(doc: dict) -> dict:
    e = (doc.get("enso") or {}).get("enfen") or {}
    return {
        "enfen": {"status": e.get("status"), "number": e.get("number")},
        "noaa": ((doc.get("enso") or {}).get("noaa") or {}).get("status"),
        "escenario": (doc.get("scenario") or {}).get("id"),
        "deps": {s["code"]: s["rank"] for s in doc.get("segments") or []},
        "events": {e["key"]: _facts(e) for e in doc.get("events") or []},
    }


def strings(v: Any) -> list[str]:
    """Los textos de una lista; lo demás se deja fuera."""
    return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []


def _clean_layers(layers: Any, key: str, clean) -> dict[str, dict]:
    """``daily`` o ``waits`` del estado anterior; vacío si es de antes de que existieran o no se entiende."""
    if not isinstance(layers, dict):
        return {}
    return {k: {"until": iso(v["until"]), key: clean(v.get(key))}
            for k, v in layers.items() if k in DAILY and isinstance(v, dict) and iso(v.get("until"))}


def _known_deps(deps: Any) -> list[str]:
    return [d for d in deps if isinstance(d, str) and d in DEP_NAMES] if isinstance(deps, list) else []


def _clean_ranks(ranks: Any, rk) -> dict[str, int]:
    return {str(k): v for k, v in ranks.items() if rk(v) is not None} if isinstance(ranks, dict) else {}


def clean_state(st: Any) -> Optional[dict]:
    """El estado del boletín anterior, tal como se publicó, con los tipos que espera ``diff``. Un archivo anterior roto
    (a mano, a medio escribir o de un esquema viejo) no puede tumbar la edición de hoy: lo que no se entiende se
    descarta y, si no queda nada usable, se toma como si no hubiera anterior (incidencia ``boletin-sin-anterior``)."""
    if not isinstance(st, dict):
        return None
    rk = lambda v: v if isinstance(v, int) and not isinstance(v, bool) and -1 <= v <= 3 else None  # noqa: E731
    evs = {}
    for k, v in (st.get("events") or {}).items() if isinstance(st.get("events"), dict) else []:
        if isinstance(v, dict):
            evs[str(k)] = {"rank": rk(v.get("rank")) or 0, "phase": str(v.get("phase") or ""),
                           "title": str(v.get("title") or ""), "from": iso(v.get("from")), "until": iso(v.get("until"))}
    en = st.get("enfen") if isinstance(st.get("enfen"), dict) else {}
    out = {"enfen": {"status": en.get("status") if isinstance(en.get("status"), str) else None,
                     "number": en.get("number")},
           "noaa": st.get("noaa") if isinstance(st.get("noaa"), str) else None,
           "escenario": st.get("escenario"), "deps": _clean_ranks(st.get("deps"), rk), "events": evs,
           "told": _clean_ranks(st.get("told"), rk),
           "daily": _clean_layers(st.get("daily"), "ranks", lambda v: _clean_ranks(v, rk)),
           "dailyKeys": _clean_keys(st.get("dailyKeys")),
           "blind": _clean_layers(st.get("blind"), "ranks", lambda v: _clean_ranks(v, rk)),
           "waits": _clean_layers(st.get("waits"), "deps", _known_deps),
           "corrections": strings(st.get("corrections"))}
    return out if out["deps"] or out["events"] or out["enfen"]["status"] else None


def drop_text(code: str, before: int, now: int) -> str:
    return f"{DEP_NAMES[code]} baja de {LEVELS[before][1].lower()} a {LEVELS[now][1].lower()}."


def _unread_change(name: str, before: int, left: str, unread: int, later: Optional[int]) -> str:
    """Un departamento con menos nivel que antes y con un aviso más alto que nadie pudo volver a leer (``unconfirmed``): decir
    «baja» sería decir que terminó. Va en su propia línea, no dentro de la de un aviso cancelado. ``left``: el nivel que le queda."""
    was, lost = LEVELS[before][1].lower(), LEVELS[unread][1].lower()
    text = [f"{name}: estaba en {was} y no se pudo confirmar si el aviso sigue." if unread >= before else
            f"{name} estaba en {was}, y no se pudo confirmar si sigue su aviso {lost}."]
    if left:
        text.append(f"Con lo que sí se leyó, {left}.")
    if later:
        text.append(f"En los próximos días, {LEVELS[later][1].lower()}.")
    return " ".join(text)


def unread_in(c: dict) -> int:
    """El nivel que nadie pudo volver a leer, en el cambio de un departamento; -1 si no hay. Las ediciones de antes del 28 de diciembre
    de 2026 guardaban ``True``: el nivel era el que se dijo ahí."""
    level = c.get("unread", -1)
    return c["from"] if level is True else level


def drop_from(c: dict, level: int) -> dict:
    """Una baja que partió de otro nivel (``level``), porque el que se dijo fue un error."""
    if "unread" in c:
        unread, left = unread_in(c), c.get("left") or (LEVELS[c["rank"]][1].lower() if c["rank"] >= 0 else "")
        return {**c, "from": level, "unread": unread, "text": _unread_change(DEP_NAMES[c["dep"]], level, left, unread, (c.get("later") or {}).get("rank"))}
    return with_why({**c, "from": level, "text": _back_later(c) if c.get("ahead") else drop_text(c["dep"], level, c["rank"])}, c)


def without_why(c: dict) -> dict:
    """El cambio sin la explicación, que resultó falsa."""
    why = c.get("why")
    return {**{k: v for k, v in c.items() if k != "why"}, "text": c["text"].replace(f" {why}", "")} if why else c


def with_why(c: dict, was: dict) -> dict:
    """La frase nueva de un cambio con la explicación (``why``) que ya tenía al final, si no la trae."""
    why = was.get("why")
    return {**c, "why": why, "text": f"{c['text'].removesuffix(why).rstrip()} {why}"} if why else c


def _back_later(c: dict) -> str:
    """«Piura: amarillo; llega a rojo desde…», de una baja que después vuelve a subir. No dice de qué nivel bajó. ``unsure``: el
    nivel de un aviso que nadie pudo volver a leer; con uno así, «sin avisos hoy» no se sabe."""
    if "later" in c:
        return f"{DEP_NAMES[c['dep']]}: {LEVELS[c['rank']][1].lower()}; {c['later']['text']}."
    if "unsure" in c and "left" in c:
        return f"{DEP_NAMES[c['dep']]}: no se pudo confirmar si sigue su aviso {LEVELS[c['unsure']][1].lower()}; llega a {c['left']}."
    return f"{DEP_NAMES[c['dep']]}: sin avisos hoy y {c['left']}." if "left" in c else c["text"]


def _left(s: dict) -> str:
    """El nivel que le queda a un departamento: «naranja» o, si aún no empieza, «naranja desde mar 29 dic, 00:00»."""
    return LEVELS[s["rank"]][1].lower() + ("" if s.get("now", True) or s["rank"] < 0 else f" {_from_when(s.get('since'))}")


#: Cierto aunque el SENAMHI ya lo haya publicado y no se haya podido leer, o si solo llegó el boletín del COEN, que no trae niveles.
NO_NEXT = "Falta en esta edición el nuevo pronóstico de 24 horas del SENAMHI"


def _ended_changes(steps: dict[str, Step], over: dict[str, dict]) -> list[dict]:
    """Terminó un pronóstico de 24 horas y falta el siguiente: una línea para todos los departamentos. El 28 de diciembre de 2026 el
    Boletín decía «Madre de Dios baja de rojo a sin avisos» a la 1:20 de la tarde, cuando nadie sabía qué diría el nuevo. No nombra
    niveles ni dice que falta: el correo junta ediciones y la copia horas después; eso lo dice el resumen. Lo importante va en los
    primeros 90 caracteres, que son los que caben en el asunto. ``steps``: los departamentos que no tienen su propia línea."""
    out, said = [], set()
    for until in sorted({over[layer]["until"] for x in steps.values() for layer in x.fresh}, reverse=True):
        layers = {layer for x in steps.values() for layer in x.fresh if over[layer]["until"] == until}
        deps = {d for d, x in steps.items() if layers & x.fresh.keys()}
        if deps - said:
            out.append({"rule": "pronostico-termina", "tier": "resumen", "deps": sorted(deps - said),
                        "text": "Terminó el pronóstico de 24 horas del SENAMHI. No quiere decir que el peligro bajó. "
                                f"Era el de {_which(layers)}, que regía hasta {when(until)}."})
        said |= deps
    return out


def _aside_changes(moved: list[tuple[dict, Step]], avisos: list[dict], at: str) -> list[dict]:
    """Los departamentos que la página movió sin pasar de lo último que se dijo (``Step.moved``). Sin ``dep``: no cambia lo
    último que se dijo de ellos, y n8n la copia tal cual. Lleva la hora de su edición, porque el correo que junta varias no las pone en
    orden. No repite lo que ya dice la línea de un aviso."""
    rows: dict[tuple, list[str]] = {}
    for s, x in moved:
        if not any(_explains(a, s["code"], x.was, x.now) for a in avisos):
            rows.setdefault((*_aside_why(x), x.now, f"de {LEVELS[x.was][1].lower()} a {_left(s)}"), []).append(s["code"])
    return [{"rule": "pronostico-falta", "deps": deps, "rank": rank, "tier": tier,
             "text": f"{join_es([DEP_NAMES[d] for d in deps], 6)} {'pasó' if len(deps) == 1 else 'pasaron'} {how} {why} (edición de {when(at)})."}
            for (tier, why, rank, how), deps in rows.items()]


def _aside_why(x: Step) -> tuple[str, str]:
    """(si se avisa al momento, por qué se movió). El nivel que ya se había dicho y vuelve con el pronóstico nuevo no es una alarma."""
    tier = "inmediata" if x.now >= 2 else "resumen"  # si bajó, es a menos: esperaba uno que daba más que el naranja o el amarillo de antes
    if x.held:
        return tier, f"mientras faltaba el nuevo pronóstico de {_which(x.held)}"
    return (tier, "por otro aviso") if x.live < x.now else ("resumen", "con el nuevo pronóstico de 24 horas")


def _explains(a: dict, code: str, was: int, now: int) -> bool:
    """Si la línea de un aviso ya cuenta ese cambio: uno nuevo o que sube a ese nivel, o uno cancelado que daba al menos el de antes."""
    if code not in (a.get("deps") or []):
        return False
    ranks = a.get("_ranks") or {}
    if a["rule"] in ("aviso-cancelado", "aviso-reemplazado"):
        return now < was <= ranks.get(code, a.get("oldRank", 3))
    return a["rule"] in ("aviso-nuevo", "aviso-sube") and was < now == a.get("rank") == ranks.get(code, now)


def _with_ranks(avisos: list[dict], doc: dict) -> list[dict]:
    """Cada cambio de un aviso con el nivel que da en cada departamento (``_ranks``, que no se publica), el de hoy si la página dice
    el de hoy. Un aviso rojo en Piura y amarillo en Cusco no explica que Cusco llegue a rojo."""
    evs, now = {e["key"]: e for e in doc.get("events") or []}, {s["code"]: s.get("now", True) for s in doc.get("segments") or []}
    return [{**c, "_ranks": _gives(evs[c["key"]], now)} for c in avisos]


def _without_ranks(changes: list[dict]) -> list[dict]:
    return [{k: v for k, v in c.items() if k != "_ranks"} for c in changes]


def _gives(e: dict, now: dict[str, bool]) -> dict[str, int]:
    if e["phase"] in CLOSED.values():
        return dict(e.get("depRanks") or {}) and {d: rank_in(e, d) for d in e["deps"]}
    return {d: (-1 if (r := _rank_today(e, d)) is None else r) if now.get(d, True) else rank_in(e, d) for d in e["deps"]}


def _announced(s: dict) -> bool:
    """Si el nivel de un departamento es de un aviso que aún no empieza: hoy no rige ninguno."""
    return s["rank"] >= 0 and not s.get("now", True)


def _dep_change(s: dict, a: int, b: int) -> str:
    """«Lima sube de amarillo a rojo: lluvias.» Si baja hoy y en los próximos días vuelve a subir, no se dice «baja»: un
    rojo anunciado para pasado mañana salía como «baja de rojo a amarillo» la víspera. Ni «hoy»: la edición de las 23:37 sale en
    el resumen de las 07:00, cuando el nivel ya puede ser el siguiente."""
    if b < a and _announced(s):
        return f"{s['name']}: sin avisos hoy y {_left(s)}."
    if b < a and s.get("rankLater"):
        return f"{s['name']}: {LEVELS[b][1].lower()}; {s['coming']}."
    why = f": {join_es(s['hazards'], 3)}" if b > a and s["hazards"] else ""
    if b > a and not s.get("now", True):
        # Aún no rige: «sube a rojo» se leía como que ya está en rojo.
        return f"{s['name']} {s['coming']}{why}."
    return f"{s['name']} {'sube' if b > a else 'baja'} de {LEVELS[a][1].lower()} a {LEVELS[b][1].lower()}{why}."


def _ahead(s: dict, up: bool, mine: list[dict]) -> dict:
    """``ahead``: la frase no dice desde qué nivel, porque lo que cuenta aún no empieza o vuelve a subir. ``later``: a qué nivel vuelve a
    subir, y por qué avisos."""
    if up:
        return {} if s.get("now", True) else {"ahead": True}
    later = s.get("rankLater")
    if not later:
        return {"ahead": True} if _announced(s) else {}
    return {"ahead": True, "later": {"rank": later, "text": s["coming"], "events": [e["key"] for e in mine if rank_later_in(e, s["code"]) == later]}}


def _said(s: dict, before: int, unread: int) -> dict:
    """La frase del cambio. ``unread``: el nivel de allí que nadie pudo volver a leer; si es más alto que el de ahora, el cambio lo guarda y
    no dice «baja». ``left``: el nivel que le queda, si aún no empieza."""
    later = {"left": _left(s)} if _announced(s) else {}
    if unread > s["rank"] <= before:
        left = _left(s) if s["rank"] >= 0 else ""
        return {"text": _unread_change(s["name"], before, left, unread, s.get("rankLater")), "unread": unread, **later}
    return {"text": _dep_change(s, before, s["rank"]), **(later if s["rank"] < before else {})}


def dep_change(s: dict, before: int, evs: list[dict], unread: int = -1) -> dict:
    """El cambio de nivel de un departamento. ``events``: los avisos que le dan el nivel con que se pinta. ``unread``: ver ``_said``."""
    now, up = s["rank"], s["rank"] > before
    mine = [e for e in evs if s["code"] in e["deps"] and e["phase"] in ACTIVE]
    return {"rule": "departamento-sube" if up else "departamento-baja", "dep": s["code"], "deps": [s["code"]], "from": before,
            "tier": "inmediata" if up and now >= 2 else "resumen", "rank": now, "hazards": s["hazards"],
            "events": [e["key"] for e in _dep_level(mine, s["code"])[1]], **_ahead(s, up, mine), **_said(s, before, unread)}


def _zoned(e: dict) -> dict:
    """El nivel en cada departamento, en el cambio: si hay que corregirlo, se sabe qué se dijo de cada lugar. También el de un aviso sin
    mapa, que da el mismo en todos: si después se lee el mapa, el de hoy ya no es el que se dijo."""
    return {"depRanks": e.get("depRanks") or {d: e["rank"] for d in e["deps"]}}


def _lost(prev: dict, doc: dict) -> dict[str, int]:
    """Los niveles que nadie pudo volver a leer y que falta decir (``untold``), por departamento."""
    was, known = prev.get("deps") or {}, prev.get("events") or {}
    return {s["code"]: untold(doc.get("unconfirmed", []), s["code"], was.get(s["code"], -1), known) for s in doc.get("segments") or []}


def _steps(prev: dict, cur: dict, doc: dict) -> tuple[list[tuple[dict, Step]], dict[str, dict]]:
    """(cada departamento con lo que cambió en él, los pronósticos que faltan)."""
    over = missing(prev, cur, doc.get("lapsed") or [], _dt(doc["cutoff"]))
    return [(s, step(prev, cur, s, over)) for s in doc.get("segments") or []], over


def _ended_forecasts(prev: dict, cur: dict) -> list[dict]:
    """Los últimos pronósticos que se conocen: los que guardó la edición anterior y los terminados que trae el feed. ``keys``: la clave
    de la fila que daba el nivel en cada departamento; la que se guardó primero, porque una fila mal leída puede salir del feed al corregirla."""
    past, saved = cur.get("past") or {}, prev.get("dailyKeys") or {}
    kept = [{**f, "keys": {**past.get(layer, {}).get("keys", {}), **saved.get(layer, {})}} for layer, f in (prev.get("daily") or {}).items()]
    return [*kept, *past.values()]


def _gave(code: str, told: int, old: list[dict], now: datetime) -> dict:
    """``gave``: {clave: nivel} que daban ahí los pronósticos que ya terminaron, para una baja: no están entre los avisos de la edición anterior, y si
    se corrige otro aviso hay que saber desde qué nivel bajó. Uno más alto que lo último que se dijo no cuenta: esa baja ya se dijo."""
    out: dict[str, int] = {}
    for f in old:
        rank = f["ranks"].get(code, -1)
        if _dt(f["until"]) <= now and 0 < rank <= told:
            key = f["keys"].get(code, "")
            out[key] = max(rank, out.get(key, -1))
    return {"gave": out} if out else {}


def _dep_changes(prev: dict, cur: dict, doc: dict, avisos: list[dict]) -> list[dict]:
    """Los departamentos que cambiaron de nivel, y las líneas del pronóstico que terminó sin que llegara el siguiente."""
    steps, over = _steps(prev, cur, doc)
    lost, old = _lost(prev, doc), _ended_forecasts(prev, cur)
    said = {s["code"]: c for s, x in steps if (c := _dep_line(s, x, lost[s["code"]], over, old, doc))}
    aside = [(s, x) for s, x in steps if x.moved and s["code"] not in said]
    quiet = {s["code"]: x for s, x in steps if not (x.due and said.get(s["code"], {}).get("why"))}
    return [*said.values(), *_aside_changes(aside, avisos, doc["cutoff"]), *_ended_changes(quiet, over)]


def _dep_line(s: dict, x: Step, unread: int, over: dict[str, dict], old: list[dict], doc: dict) -> Optional[dict]:
    """El cambio de nivel de un departamento desde lo último que se dijo, si lo hay. ``why`` va también aparte: el correo que junta varias
    ediciones escribe la frase de nuevo, y la pone al final."""
    now = _dt(doc["cutoff"])
    if x.now < min(x.was, unread):
        return {**dep_change(s, x.told, doc["events"], unread), **_gave(s["code"], x.told, old, now)}
    if not x.change:
        return None
    c = dep_change(s, x.told, doc["events"])
    if unread >= 0 and "left" in c:
        c = drop_from({**c, "unsure": unread}, x.told)
    c = with_why(c, {"why": _by_forecast(s["code"], x, over, old, now)})
    return {**c, **_gave(s["code"], x.told, old, now)} if x.now < x.told else c


def _by_forecast(code: str, x: Step, over: dict[str, dict], old: list[dict], now: datetime) -> str:
    """Qué daba el pronóstico de 24 horas que terminó, si un departamento baja: el que falta o, si ya llegó el siguiente, el que daba
    el nivel que se había dicho. Con su fecha y en pasado, sigue siendo cierto en un correo que lo copia días después."""
    if x.now > x.told:
        return ""
    if x.due:
        rank, until, layers = _highest({layer: (r, over[layer]["until"]) for layer, r in x.due.items()})
        return f"Hasta {when(until)}, el pronóstico de {_which(layers)} le daba {LEVELS[rank][1].lower()}, y el siguiente aún no había llegado."
    rank, until = max(((f["ranks"].get(code, -1), f["until"]) for f in old if _dt(f["until"]) <= now), default=(-1, ""))
    return f"Hasta {when(until)}, el pronóstico de 24 horas del SENAMHI le daba {LEVELS[rank][1].lower()}." if rank >= x.told else ""


def _highest(gave: dict[str, tuple[int, str]]) -> tuple[int, str, list[str]]:
    """(el nivel, hasta cuándo, las capas) del pronóstico que daba más; si hay dos, del que terminó más tarde."""
    top = max(gave.values(), default=(-1, ""))
    return *top, [layer for layer, g in gave.items() if g == top]


def told(prev: Optional[dict], cur: dict, doc: dict) -> dict[str, int]:
    """El último nivel que dijo el Boletín, contando esta edición, donde es más que el de la página: donde bajó y el feed todavía trae
    el pronóstico que lo daba, sin el siguiente. Queda también en la fila del departamento: el correo que junta varias ediciones parte
    de ahí (n8n/lib/boletin.js)."""
    prev, out = prev or {}, {}
    lost = _lost(prev, doc)
    waiting = _top_by_dep([f["ranks"] for f in [*(doc.get("lapsed") or []), *(cur.get("blind") or {}).values()]])
    for s, x in _steps(prev, cur, doc)[0]:
        # Si se dejó de esperar el pronóstico que lo daba, queda dicho lo que daba el otro que todavía falta.
        keep = min(x.told, waiting.get(s["code"], -1))
        if keep > x.now and not x.change and not x.now < min(x.was, lost.get(s["code"], -1)):
            out[s["code"]] = s["told"] = keep
    return out


def _closed_change(e: dict, old: Optional[dict]) -> list[dict]:
    """El SENAMHI canceló un aviso ya comunicado (se dice al momento si era naranja o rojo) o lo reemplazó por otro, que
    tiene su propia línea."""
    if not old or old.get("phase") in CLOSED.values():
        return []
    replaced = e["phase"] == "reemplazado"
    return [{"rule": "aviso-reemplazado" if replaced else "aviso-cancelado", "deps": e["deps"], "key": e["key"],
             "oldRank": old.get("rank", 0), "tier": "inmediata" if old.get("rank", 0) >= 2 and not replaced else "resumen",
             "text": f"{'Reemplazado por otro aviso' if replaced else 'Cancelado'}: {e['title']} ({issuer(e)})."}]


def new_change(e: dict, now: Optional[datetime], again: bool = False) -> dict:
    """Un aviso que no se había comunicado, o que se dio por cancelado o reemplazado y vuelve a regir (``again``). Este va al
    resumen: puede ser que una corrida no leyera los mapas. Si sube un departamento, esa línea ya va al momento."""
    return {"rule": "aviso-nuevo", "tier": "inmediata" if _reach(e) >= 2 and not again else "resumen", "rank": _reach(e),
            "deps": e["deps"], "key": e["key"], **_zoned(e), **({"again": True} if again else {}),
            "text": aviso_line(e, "Vuelve a regir el aviso" if again else "Nuevo aviso", now)}


def _renumbered(pev: dict[str, dict], cev: dict[str, dict]) -> dict[str, dict]:
    """Los avisos de la edición anterior, con el número que tienen ahora. El 28 de diciembre de 2026 el SENAMHI publicó el 543 (rojo,
    desde el 30) y el 544 (naranja, desde el 29), y minutos después les cambió el número entre ellos: el Boletín decía «Sube a rojo:
    Aviso N° 544», y nada había subido. Solo cuenta si los dos estaban y siguen, y cada uno trae justo las fechas, distintas, y el nivel que tenía el otro; uno sin fechas (un río) no
    se compara, porque dos que cambian de nivel a la vez parecerían uno solo."""
    was, now = ({k: ((e.get("from"), e.get("until")), e["rank"]) for k, e in evs.items()}
                for evs in (pev, cev))
    both = was.keys() & now.keys()
    moved = {k: old for k in both for old in both if was[old] == now[k] and was[k] == now[old] and was[k][0] != now[k][0]}
    return {**pev, **{k: pev[old] for k, old in moved.items()}}


def diff(prev: Optional[dict], cur: dict, doc: dict) -> list[dict]:
    """Lo que cambió entre dos estados, cada cambio con su regla: «inmediata» (se avisa al momento) o «resumen»
    (va en el resumen diario). Sin estado anterior: un solo cambio «inicial»."""
    if not prev:
        return [{"rule": "inicial", "tier": "inmediata", "text": "Primer boletín: estado actual completo."}]
    out = []
    pe, ce = prev.get("enfen") or {}, cur["enfen"]
    if ce.get("status") and pe.get("status") and ce["status"] != pe["status"]:
        out.append({"rule": "enfen-estado", "tier": "inmediata", "deps": [], "from": pe["status"], "to": ce["status"],
                    "text": f"El ENFEN cambió su estado: de «{pe['status']}» a «{ce['status']}»"
                            + (f" (comunicado N° {ce['number']})." if ce.get("number") else ".")})
    elif ce.get("number") and ce.get("number") != pe.get("number"):
        out.append({"rule": "enfen-comunicado", "tier": "resumen", "deps": [],
                    "text": f"Nuevo comunicado oficial del ENFEN N° {ce['number']}: mantiene «{ce['status']}»."})
    if cur.get("noaa") and prev.get("noaa") and cur["noaa"] != prev["noaa"]:
        out.append({"rule": "noaa-estado", "tier": "resumen", "deps": [], "from": prev["noaa"], "to": cur["noaa"], "text": f"La NOAA pasó de «{prev['noaa']}» a «{cur['noaa']}»."})
    if cur.get("escenario") and prev.get("escenario") and cur["escenario"] != prev["escenario"]:
        sc = doc.get("scenario") or {}
        out.append({"rule": "escenario-nuevo", "tier": "resumen", "deps": [],
                    "text": f"Nuevo escenario de riesgo del CENEPRED (N° {cur['escenario']}, {month(sc.get('from'))} a {month(sc.get('until'))})."})
    avisos = _with_ranks(_event_changes(_renumbered(prev.get("events") or {}, cur.get("events") or {}), doc), doc)
    out = _linked(_without_ranks(fold_departments(out + _dep_changes(prev, cur, doc, avisos) + avisos)), doc)
    order = {"inmediata": 0, "resumen": 1}
    out.sort(key=lambda c: (order.get(c["tier"], 2), -c.get("rank", 0)))
    return out


def _event_changes(pev: dict[str, dict], doc: dict) -> list[dict]:
    """Los avisos nuevos, los que suben, los que empiezan a regir y los que se cancelaron. ``pev``: los de la edición anterior."""
    out = []
    for e in doc.get("events") or []:
        old = pev.get(e["key"])
        if e["phase"] in CLOSED.values():
            out += _closed_change(e, old)
        elif old is None or old.get("phase") in CLOSED.values():
            out.append(new_change(e, _dt(doc["cutoff"]), bool(old)))
        else:
            out += _known_change(e, old, _dt(doc["cutoff"]))
    return out


def _known_change(e: dict, old: dict, now: Optional[datetime]) -> list[dict]:
    """Un aviso que ya se había comunicado, si subió de nivel o empezó a regir."""
    row = {"tier": "inmediata" if e["rank"] >= 2 else "resumen", "rank": e["rank"], "deps": e["deps"], "key": e["key"], **_zoned(e)}
    who = f"{e['title']} ({issuer(e)}{_through(e)})"
    if e["rank"] > old.get("rank", 0):
        return [{"rule": "aviso-sube", **row, "text": f"Sube a {lower_first(e['level'])}: {who}{_level_from(e)}."}]
    if old.get("phase") == "proxima" and e["phase"] in ("vigente", "en-curso"):
        # El aviso esperado ya rige: cambia el «cuándo» del departamento aunque el nivel sea el mismo.
        return [{"rule": "aviso-empieza", **row, "text": _starting_line(e, now)}]
    return []
def _page(e: dict) -> Optional[str]:
    """La página de un aviso, si es para leer. Los de ríos, quebradas y lluvias de 24 horas salen del GeoServer del SENAMHI, y
    su dirección abre un JSON, a veces vacío. La portada de la institución (``enlaces``) tampoco: no es la fuente del aviso."""
    url = e.get("url") or ""
    return None if e.get("urlOf") == INSTITUTION or is_data(url) else url or None


def _behind(c: dict, evs: list[dict]) -> list[dict]:
    """Los avisos detrás de un cambio. Un departamento sube por los del nivel que la línea dice, y no por los más bajos ni por uno
    que empieza mañana; si baja, por ninguno: el aviso ya no está."""
    keys = c.get("events", []) if c["rule"] == "departamento-sube" else [c.get("key")]
    return [e for e in evs if e["key"] in keys]


def event_link(c: dict, evs: Iterable[dict]) -> dict:
    """``{"url": …}`` del primer aviso detrás de un cambio que tiene una página, o nada."""
    url = next(filter(None, map(_page, _behind(c, list(evs)))), None)
    return {"url": url} if url else {}


def _official_link(c: dict, doc: dict) -> dict:
    """Lo que publicó la institución y explica un cambio: el aviso, el comunicado, el escenario."""
    block = {**(doc.get("enso") or {}), "escenario": doc.get("scenario")}.get(c["rule"].split("-")[0])
    if block:
        return {"url": url} if (url := safe_url(block.get("url"))) else {}
    return event_link(c, doc["events"])


def _linked(changes: list[dict], doc: dict) -> list[dict]:
    """Los cambios con su enlace, los que tienen uno."""
    return [{**c, **_official_link(c, doc)} for c in changes]


def _falls(d: dict) -> str:
    """Un «departamento baja» dentro de la línea del aviso que terminó y, si en los próximos días vuelve a subir, a qué nivel y desde cuándo. Si lo
    que queda aún no empieza, la frase entera: «Cusco: sin avisos hoy y naranja desde…»."""
    if d.get("ahead") and not d.get("later"):
        return d["text"].removesuffix(d.get("doubt", "")).rstrip(".")
    return f"{DEP_NAMES[d['dep']]} baja a {LEVELS[d['rank']][1].lower()}" + (f" y {d['later']['text']}" if d.get("later") else "")


def with_falls(c: dict, falls: list[dict]) -> dict:
    """La línea de un aviso que terminó, con los departamentos que bajaron por eso (``falls``, los cambios enteros: si uno decía un nivel
    equivocado, se corrige). ``base``: la línea sin ellos; si el correo sale tarde, n8n la completa con los niveles de ahora."""
    told = [d for d in falls if d["tier"] != "correccion"]
    base, tail = c.get("base") or c["text"], "; ".join(map(_falls, told))
    doubts = "".join(d.get("doubt", "") for d in told)
    return {**c, "text": (f"{base.rstrip('.')} ({tail})." if told else base) + doubts, "base": base, "falls": falls, **_moved(told)}


def _moved(got: list[dict]) -> dict:
    return {"folded": [d["dep"] for d in got], "moves": {d["dep"]: [d["from"], d["rank"]] for d in got}}


def _foldable(c: dict) -> bool:
    """``why``: bajó por un pronóstico que terminó, no por el aviso cancelado en cuya línea se diría."""
    return c["rule"] in ("departamento-sube", "departamento-baja") and "unread" not in c and not c.get("why")


def fold_departments(changes: list[dict]) -> list[dict]:
    """Un aviso nuevo del SENAMHI para quince departamentos subía a esos quince a naranja: eran dieciséis líneas para
    una noticia. Cada «departamento sube» que explica un aviso nuevo o que sube (mismo departamento, y ese nivel allí) se
    dice dentro de esa línea; lo mismo con «departamento baja» y el aviso cancelado. Las demás quedan como estaban. ``moves``: de qué
    nivel a cuál fue cada uno ({departamento: [antes, ahora]}); n8n lo necesita para el cambio neto entre dos correos."""
    deps = [c for c in changes if _foldable(c)]
    if not deps:
        return changes
    used: set[int] = set()
    out = []
    avisos = sorted((c for c in changes if c["rule"] in ("aviso-nuevo", "aviso-sube", *ENDS)),
                    key=lambda c: -c.get("rank", 0))
    extra: dict[int, list[dict]] = {}
    for a in avisos:
        for i, d in enumerate(deps):
            if i not in used and _explains(a, d["dep"], d["from"], d["rank"]):
                used.add(i)
                extra.setdefault(id(a), []).append(d)
    for c in changes:
        if c in deps and deps.index(c) in used:
            continue
        got = extra.get(id(c))
        if got and c["rule"] in ENDS:
            c = with_falls(c, got)
        elif got:
            tail = f"{'sube' if len(got) == 1 else 'suben'} a {LEVELS[c['rank']][1].lower()}: {join_es([DEP_NAMES[d['dep']] for d in got], 6)}"
            c = {**c, "text": c["text"].rstrip(".") + f" ({tail}).",
                 "tier": "inmediata" if any(d["tier"] == "inmediata" for d in got) else c["tier"], **_moved(got)}
        out.append(c)
    return out


# ---------------------------------------------------------------------------------------------------------------
# Lectura rápida: una frase, qué hacer según el color y cuándo
# ---------------------------------------------------------------------------------------------------------------
#: Qué esperar y qué hacer con cada color, como piden las guías de avisos basados en impactos (OMM, 2021; la matriz de
#: avisos de la Met Office; los niveles de Meteoalarm): el color solo no le dice a nadie qué hacer. Son pautas generales
#: tomadas de las recomendaciones del INDECI ante lluvias intensas y de la escala de colores de los avisos del SENAMHI;
#: no son una alerta propia ni reemplazan lo que diga la autoridad local.
GUIDANCE = [
    {"rank": 3, "label": "Rojo", "expect": "Peligro alto: lluvias, huaicos, inundaciones u oleaje con daños probables a "
                                           "viviendas, vías y servicios.",
     "do": "Siga las indicaciones de su municipalidad y del INDECI. Aléjese de quebradas, cauces y riberas, y tenga a "
           "mano su mochila de emergencia y su ruta de evacuación."},
    {"rank": 2, "label": "Naranja", "expect": "Peligro: eventos que pueden causar daños y cortar vías o servicios.",
     "do": "Prepárese: limpie techos y desagües, ubique las zonas seguras de su barrio y revise los avisos del SENAMHI "
           "y del INDECI."},
    {"rank": 1, "label": "Amarillo", "expect": "Eventos posibles, con daños localizados.",
     "do": "Esté atento a los avisos y a si suben de nivel."},
    {"rank": -1, "label": "Sin avisos", "expect": "Ninguna institución tiene un aviso de El Niño vigente o próximo.",
     "do": "No quiere decir que no haya riesgo: siga los comunicados del ENFEN y del SENAMHI."},
]
GUIDANCE_SOURCE = ("Pautas generales basadas en las recomendaciones del INDECI ante lluvias intensas y en la escala de "
                   "colores de los avisos del SENAMHI. Manda siempre lo que diga la autoridad local.")


def _rank_today(e: dict, dep: str) -> Optional[int]:
    """El nivel de hoy de un aviso en un departamento, o None si hoy no rige allí."""
    if e.get("depRanks"):
        return rank_now_in(e, dep) or None
    return None if e["phase"] == "proxima" else e["rank"]


def timeline(evs: list[dict], now: datetime) -> list[dict]:
    """El nivel más alto de cada departamento ahora, en las próximas 24 h, de 24 a 72 h y después, según el inicio y el
    fin de cada nivel de cada aviso allí (``plazos.windows``). Solo ordena lo que dicen los avisos: no pronostica."""
    out = []
    for wid, label, best in windows([e for e in evs if e["phase"] in ACTIVE], now, _rank_today):
        deps = sorted(best.items(), key=lambda kv: (-kv[1], DEP_NAMES[kv[0]]))
        out.append({"id": wid, "label": label,
                    "deps": [{"code": d, "name": DEP_NAMES[d], "rank": r, "color": LEVELS[r][0]} for d, r in deps]})
    return out


def _departments(n: int) -> str:
    return f"{n} {'departamento' if n == 1 else 'departamentos'}"


def expired_text(counts: dict) -> str:
    """«En 4 departamentos más los avisos de esta edición ya vencieron…»: lo que se dice de los que tenían avisos, ya
    vencieron todos y no hay una edición nueva (``moments``). No es «sin avisos»: nadie volvió a mirar las fuentes."""
    n = counts.get("vencidos")
    if not n:
        return ""
    more = " más" if any(counts[k] for k in ("rojo", "naranja", "amarillo", "sinNivel")) else ""
    return (f"En {_departments(n)}{more} los avisos de esta edición ya vencieron: "
            "falta la próxima actualización para saber si hay otros.")


def _levels_text(segs: list[dict], counts: dict) -> str:
    """«5 departamentos en rojo y 3 en naranja con avisos oficiales por lluvias intensas.»; "" si no hay ninguno."""
    present = [k for k in ("rojo", "naranja", "amarillo") if counts[k]]
    if not present:
        return f"{_only_unrated(counts)}{_rising(segs)}".strip()
    parts = [f"{counts[k]} en {k}" for k in present]
    parts[0] = f"{_departments(counts[present[0]])} en {present[0]}"
    hz = Counter(h for s in segs if s["rank"] >= 1 for h in s["hazards"])
    why = join_es([h for h, _ in hz.most_common()], 3)
    return f"{join_es(parts)} con avisos oficiales{' por ' + why if why else ''}{_not_yet(segs)}.{_rising(segs)}"


def _only_unrated(counts: dict) -> str:
    return f"En {_departments(counts['sinNivel'])} hay avisos oficiales sin nivel para hoy." if counts["sinNivel"] else ""


def _rising(segs: list[dict]) -> str:
    """« Llegan a rojo en los próximos días: Lima y Tacna.»: con solo el nivel de hoy, un amarillo que mañana es rojo se
    leía como si fuera a quedar en amarillo. Los rojos van todos por su nombre; de los naranjas, los cinco primeros."""
    out = ""
    for rank, limit in ((3, 0), (2, 5)):
        names = [s["name"] for s in segs if s.get("rankLater") == rank]
        if names:
            out += f" {'Llega' if len(names) == 1 else 'Llegan'} a {LEVELS[rank][1].lower()} en los próximos días: {join_es(names, limit)}."
    return out


def _not_yet(segs: list[dict]) -> str:
    """« (3 todavía no empiezan)»: los contadores suman los departamentos con un aviso próximo, y sin decirlo
    se leían como si ya estuvieran en ese nivel («Cuándo · Ahora» no los trae)."""
    n = sum(1 for s in segs if s["rank"] >= 1 and not s.get("now", True))
    return f" ({n} todavía {'no empieza' if n == 1 else 'no empiezan'})" if n else ""


def _unconfirmed_text(counts: dict) -> str:
    n = counts.get("sinConfirmar") or 0
    return f" En {_departments(n)} había un aviso que no se pudo confirmar, porque falta la lectura de una fuente." if n else ""


def _lapsed_text(counts: dict) -> str:
    n = counts.get("sinPronostico") or 0
    return f" {NO_NEXT} ({counts['pronosticoQueFalta']}): el anterior daba más nivel en {_departments(n)}." if n else ""


def summary_line(enso: dict, segs: list[dict], counts: dict, lost: str = "") -> str:
    """El boletín en una frase: cuántos departamentos en cada color, por qué y en qué estado está el ENFEN.
    ``lost``: los avisos sin un departamento legible (``unplaced_text``)."""
    txt = " ".join(filter(None, (_levels_text(segs, counts), lost, expired_text(counts))))
    if not txt:
        txt = "Ningún departamento tiene avisos oficiales de lluvias, huaicos, inundaciones u oleaje."
    txt += _unconfirmed_text(counts) + _lapsed_text(counts)
    e = enso.get("enfen")
    if e:
        txt += f" El ENFEN {'mantenía' if e['stale'] else 'mantiene'} el estado «{e['status']}»."
    return txt[0].upper() + txt[1:]


# ---------------------------------------------------------------------------------------------------------------
# Textos para compartir: correo (HTML con estilos en línea y un mapa de mosaicos), WhatsApp y Atom
# ---------------------------------------------------------------------------------------------------------------
# Mapa de mosaicos: una celda por departamento, en una posición que respeta la geografía (norte arriba, costa a la
# izquierda). Funciona en cualquier cliente de correo, sin imágenes ni SVG.
TILES = {
    "24": (0, 0), "01": (0, 2), "16": (0, 3),
    "20": (1, 0), "06": (1, 1), "22": (1, 2),
    "14": (2, 0), "13": (2, 1), "10": (2, 2), "25": (2, 3),
    "02": (3, 1), "19": (3, 2), "12": (3, 3),
    "07": (4, 0), "15": (4, 1), "09": (4, 2), "05": (4, 3), "08": (4, 4), "17": (4, 5),
    "11": (5, 1), "03": (5, 3), "21": (5, 4),
    "04": (6, 2), "18": (6, 3),
    "23": (7, 3),
}
ABBR = {"01": "AMA", "02": "ANC", "03": "APU", "04": "ARE", "05": "AYA", "06": "CAJ", "07": "CAL", "08": "CUS",
        "09": "HVC", "10": "HUC", "11": "ICA", "12": "JUN", "13": "LAL", "14": "LAM", "15": "LIM", "16": "LOR",
        "17": "MDD", "18": "MOQ", "19": "PAS", "20": "PIU", "21": "PUN", "22": "SAM", "23": "TAC", "24": "TUM",
        "25": "UCA"}
INK = {3: "#ffffff", 2: "#1f1f1f", 1: "#1f1f1f", 0: "#1f1f1f", -1: "#ffffff"}
#: Pila de letras del correo: las del sistema primero (se leen mejor en el teléfono) y Arial para Outlook.
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
BRAND = "#0b4f71"
MUTED = "#4a5560"  # 7,4:1 sobre blanco


def _e(s: Any) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def tile_map(segs: list[dict]) -> str:
    """Mosaico fluido: una tabla de 6 columnas al 100 % de un ancho máximo de 300 px, así cabe en una pantalla de
    320 px sin desbordar. «Solo se espera» va con una marca de texto (·), no con un degradado: Gmail y Outlook
    quitan ``background-image`` con degradados y el rayado desaparecía."""
    by = {s["code"]: s for s in segs}
    rows = []
    for r in range(8):
        cells = []
        for c in range(6):
            code = next((k for k, v in TILES.items() if v == (r, c)), None)
            if not code or code not in by:
                cells.append('<td width="16%" style="width:16.66%;height:30px;padding:0;font-size:0;line-height:0">&nbsp;</td>')
                continue
            s = by[code]
            bg, ink = LEVELS[s["rank"]][2], INK[s["rank"]]
            soon = s["rank"] >= 0 and not s["now"]
            border = f"2px dashed {ink}" if soon else "2px solid #ffffff"
            cells.append(f'<td width="16%" bgcolor="{bg}" title="{_e(s["name"])}: {_e(s["label"])}{_e(later_text(s))}{" (se espera)" if soon else ""}" '
                         f'style="width:16.66%;height:30px;padding:0;background-color:{bg};color:{ink};'
                         f'font:700 11px/30px {FONT};text-align:center;border:{border}">'
                         f'{ABBR[code]}{"&middot;" if soon else ""}{_up_mark(s)}</td>')
        rows.append(f"<tr>{''.join(cells)}</tr>")
    return ('<table role="img" aria-label="Mapa de cuadros de los departamentos del Perú, norte arriba y costa a la '
            'izquierda, cada uno con el color del nivel más alto de sus avisos" width="100%" cellspacing="0" '
            f'cellpadding="0" style="border-collapse:collapse;max-width:300px;margin:0 auto">{"".join(rows)}</table>')


LEGEND = [
    (3, "Rojo: aviso de nivel más alto (SENAMHI nivel 4 o rojo) hoy, o próximo si hoy no hay ninguno."),
    (2, "Naranja: aviso de nivel 3 o naranja."),
    (1, "Amarillo: aviso de nivel 2 o amarillo."),
    (0, "Gris: avisos cuya institución no les da nivel."),
    (-1, "Verde: sin avisos oficiales vigentes ni próximos sobre lluvias, huaicos, inundaciones u oleaje. "
         "No quiere decir que no haya peligro."),
]


def _when_seg(s: dict) -> str:
    if s["rank"] < 0:
        return "—"
    if not s["now"] and s.get("since"):
        return f"Desde {when(s['since'])}"
    return f"Ahora{', hasta ' + when(s['until']) + _then(s) if s.get('until') else ''}"


def _then(s: dict) -> str:
    """«; después, naranja» o «; después, otra vez rojo»: lo que sigue cuando termina el nivel de hoy."""
    then = s.get("rankThen")
    return f"; después, {'otra vez ' if then == s['rank'] else ''}{LEVELS[then][1].lower()}" if then else ""


def _chip(r: int) -> str:
    return (f'<span style="display:inline-block;padding:1px 8px;border-radius:9px;background-color:{LEVELS[r][2]};'
            f'color:{INK[r]};font:700 12px/18px {FONT};white-space:nowrap">{LEVELS[r][1]}</span>')


def later_text(s: dict) -> str:
    """«, luego Rojo» si en los próximos días el departamento sube de nivel; si no, nada."""
    return f", luego {s['labelLater']}" if s.get("rankLater") else ""


def _up_mark(s: dict) -> str:
    return "&uarr;" if s.get("rankLater") else ""


def _later_chip(s: dict) -> str:
    """« luego Rojo», si en los próximos días el departamento sube de nivel (la flecha ↑ del mosaico)."""
    r = s.get("rankLater") or 0
    if not r:
        return ""
    return (f' <span style="display:inline-block;padding:1px 8px;border-radius:9px;border:1px dashed {INK[r]};'
            f'background-color:{LEVELS[r][2]};color:{INK[r]};font:700 12px/18px {FONT};white-space:nowrap">'
            f'luego {LEVELS[r][1]}</span>')


def _p(text: str, size: int = 15, color: str = "#1f1f1f", margin: str = "0 0 10px", weight: int = 400) -> str:
    return f'<p style="margin:{margin};font:{weight} {size}px/1.5 {FONT};color:{color}">{text}</p>'


def unsubscribe_footer(site: str) -> str:
    """Pie de la baja, el que ve quien abre «Ver como correo» en el sitio. n8n lo reemplaza, para cada persona, por su
    enlace de baja y de preferencias (``n8n/lib/boletin.js``)."""
    return _p(f'¿Recibió este correo de otra persona? <a href="{_e(site)}#/boletin?suscribir" style="color:{BRAND}">'
              f'Suscríbase al boletín</a>. Cada correo trae su enlace para darse de baja o elegir departamentos.',
              12, MUTED, "8px 0 0")


def _shown_level_events(seg: dict, events: dict) -> list[dict]:
    """Los avisos del nivel que muestra la fila: el nombre de las instituciones no debe llevar a uno menor solo porque tiene
    página propia."""
    ranks = seg.get("eventRanks") or []
    top = max(ranks, default=None)
    return [events[k] for k, r in zip(seg["events"], ranks) if r == top and k in events]


def _source_link(seg: dict, events: dict) -> str:
    """Las instituciones de la fila del correo, enlazadas a un aviso del nivel que muestra."""
    src = ", ".join(seg.get("institutionsAll") or seg["institutions"]) or "—"
    first = own_page_first(_shown_level_events(seg, events) or [events[k] for k in seg["events"] if k in events])
    return f'<a href="{_e(first["url"])}" style="color:{BRAND}">{_e(src)}</a>' if first else _e(src)


def _change_html(c: dict) -> str:
    return _e(c["text"]) + _source_html(c)


def _change_text(c: dict) -> str:
    return c["text"] + _source_text(c)


def _source_html(c: dict, style: str = f' style="color:{BRAND}"') -> str:
    """El enlace de un cambio a lo que publicó la institución. Uno de una edición anterior sale del archivo publicado, y se
    vuelve a mirar."""
    url = safe_url(c.get("url"))
    return f' <a href="{_e(url)}"{style}>Fuente oficial</a>' if url else ""


def _calm_names(doc: dict) -> str:
    """El renglón del correo con los departamentos sin avisos. Con un aviso sin lugar no va: puede ser en uno de ellos."""
    green = [s["name"] for s in doc["segments"] if s["rank"] < 0]
    if not green or doc.get("unplaced"):
        return ""
    return _p("Sin avisos relacionados con El Niño: " + _e(join_es(green)) + ".", 13, MUTED, "6px 0 0")


def _no_cards(lost: Optional[str]) -> str:
    """La tabla del correo sin ningún departamento: un aviso sin un departamento legible se nombra aquí."""
    text = lost or "Ningún departamento tiene avisos vigentes o próximos relacionados con El Niño."
    return f'<tr><td class="tx" style="padding:8px 0;font:14px {FONT}">{_e(text)}</td></tr>'


def _source_text(c: dict) -> str:
    url = safe_url(c.get("url"))
    return f" Fuente oficial: {url}" if url else ""


def email_html(doc: dict, site: str) -> str:
    """Correo del boletín: una columna fluida de 600 px como máximo (se lee igual en 320 px que en una pantalla
    grande sin media queries, que Gmail quita en cuentas que no son de Google), tablas para la estructura (Outlook
    para Windows usa el motor de Word), colores con ``bgcolor`` además de CSS, contraste AA y modo oscuro declarado.
    Los bloques ``<!--cambios-->`` y ``<!--baja-->`` los reemplaza n8n para cada envío. En un correo de cambios (no el
    primero) n8n quita ``<!--detalle-->`` (mapa, qué se viene, qué hacer, los más críticos: está en el sitio, a un
    botón) y ``<!--enfen-->`` si el ENFEN no cambió, para no repetir en cada aviso lo que la persona ya recibió."""
    segs, c = doc["segments"], doc["counts"]
    top = [s for s in segs if s["rank"] >= 0][:TOP]
    site = site.rstrip("/") + "/"
    link = f"{site}#/boletin"
    counters = "".join(
        f'<td width="20%" align="center" bgcolor="{LEVELS[r][2]}" style="width:20%;padding:6px 2px;background-color:'
        f'{LEVELS[r][2]};color:{INK[r]};border:3px solid #ffffff;border-radius:8px">'
        f'<div style="font:700 22px/1.1 {FONT};color:{INK[r]}">{c[k]}</div>'
        f'<div style="font:600 12px/1.2 {FONT};color:{INK[r]}">{_e(lbl)}</div></td>'
        for r, k, lbl in ((3, "rojo", "en rojo"), (2, "naranja", "en naranja"), (1, "amarillo", "en amarillo"),
                          (0, "sinNivel", "sin nivel"), (-1, "verde", "sin avisos")))
    # Sin lo que ya dicen la frase de arriba, los contadores y el recuadro del ENFEN.
    lines = "".join(_p(f'<strong>{_e(x["title"])}.</strong> {_e(x.get("brief", x["text"]))}', 15)
                    for x in doc["headline"] if x.get("brief", x["text"]))
    legend = "".join(f'<div class="tx" style="font:12px/1.45 {FONT};color:#333333;margin:0 0 3px"><span style="display:inline-block;'
                     f'width:10px;height:10px;background-color:{LEVELS[r][2]};margin-right:6px"></span>{_e(t)}</div>'
                     for r, t in LEGEND) + (f'<div class="tx" style="font:12px/1.45 {FONT};color:#333333">Con «&middot;» y borde '
                                            f'punteado: ese nivel solo se espera (aviso próximo). Con «&uarr;» y «luego …»: el color es el de hoy y '
                                            f'en los próximos días sube a ese nivel.</div>')
    events = {e["key"]: e for e in doc.get("events") or []}

    def card(s: dict) -> str:
        sc = s["scenario"]
        evs = [events[k] for k in s["events"] if k in events]
        risk = (f'{sc["muyAlto"]} muy alto · {sc["alto"]} alto de {sc["districts"]} distritos' if sc["districts"]
                else "sin escenario")
        src_html = _source_link(s, events)
        return (f'<tr><td style="padding:10px 0;border-top:1px solid #e3e7eb">'
                f'<div class="tx" style="font:700 15px/1.4 {FONT};color:#1f1f1f">{s["position"]}. {_e(s["name"])} &nbsp;{_chip(s["rank"])}{_later_chip(s)}</div>'
                f'<div class="tx" style="font:14px/1.45 {FONT};color:#1f1f1f">{_e(join_es(s["hazards"], 3) or "—")}'
                f'{" · " + _e(join_es(s["places"], 4)) if s["places"] else ""}</div>'
                f'<div class="tx" style="font:13px/1.45 {FONT};color:{MUTED}"><strong>Cuándo:</strong> {_e(_when_seg(s))} · '
                f'<strong>Fuente:</strong> {src_html} ({len(evs)} {"aviso" if len(evs) == 1 else "avisos"})<br>'
                f'<strong>Riesgo CENEPRED:</strong> {_e(risk)} · <strong>Daños 72 h:</strong> {damage_count(s)}</div></td></tr>')

    cards = "".join(card(s) for s in top) or _no_cards(doc.get("unplaced"))
    more = len([s for s in segs if s["rank"] >= 0]) - len(top)
    wa = "https://wa.me/?text=" + urllib.parse.quote(doc["whatsapp"])
    changes = doc.get("changes") or []
    ch = "".join(f'<li style="margin:0 0 4px">{x}</li>' for x in _mail_changes(changes, _change_html))
    ch_block = (f'<div class="warn" style="background-color:#fff4e0;border-left:4px solid #b85c00;padding:10px 12px;margin:0 0 14px">'
                f'<div class="tx" style="font:700 14px {FONT};color:#1f1f1f;margin:0 0 4px">Qué cambió en esta edición</div>'
                f'<ul style="margin:0;padding-left:18px;font:14px/1.45 {FONT};color:#1f1f1f">{ch}</ul></div>'
                if ch and changes[0]["rule"] != "inicial" else "")
    e = (doc.get("enso") or {}).get("enfen")
    pr = next((p for p in (doc.get("enso") or {}).get("probabilities") or [] if p["region"] == "nino12"), None)
    bars = ""
    if pr:
        bars = "".join(
            f'<tr><td class="tx" style="font:13px/1.3 {FONT};color:#1f1f1f;padding:2px 8px 2px 0;white-space:nowrap">{_e(x["label"])}</td>'
            f'<td width="100%" style="padding:2px 0"><table role="presentation" width="100%" cellspacing="0" cellpadding="0">'
            f'<tr><td width="{max(1, int(x["pct"]))}%" bgcolor="#c8261b" style="height:10px;background-color:#c8261b;'
            f'font-size:0;line-height:0">&nbsp;</td><td bgcolor="#e3e7eb" style="background-color:#e3e7eb;font-size:0;'
            f'line-height:0">&nbsp;</td></tr></table></td><td style="font:700 13px {FONT};padding-left:8px;'
            f'white-space:nowrap" class="tx">{x["pct"]} %</td></tr>' for x in pr["summer"])
        bars = (f'<div class="tx" style="font:600 13px/1.4 {FONT};color:#1f1f1f;margin:4px 0 4px">Probabilidad para el verano según '
                f'el ENFEN (costa del Perú, informe técnico N° {_e(pr["informe"])})</div>'
                f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0">{bars}</table>'
                + (_p(f'Otras categorías: {pr["other"]:g} %.', 12, MUTED, "2px 0 0") if pr.get("other") else ""))
    enfen = (f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:0 0 14px">'
             f'<tr><td class="soft" bgcolor="#eef3f6" style="background-color:#eef3f6;padding:10px 12px;border-radius:6px">'
             f'<div class="tx" style="font:600 12px {FONT};color:{MUTED};letter-spacing:.04em">ESTADO OFICIAL DEL ENFEN</div>'
             f'<div class="tx" style="font:700 17px/1.35 {FONT};color:#1f1f1f">{_e(e["status"])}</div>'
             f'<div class="tx" style="font:13px/1.4 {FONT};color:{MUTED}">'
             + (f'<a href="{_e(e["url"])}" style="color:{BRAND}">Comunicado oficial N° {_e(e["number"])}</a>' if e.get("url") and e.get("number")
                else f'Comunicado oficial N° {_e(e["number"])}' if e.get("number") else "Comunicado oficial")
             + (f', {_e(day(e["issued"]))}' if e.get("issued") else "")
             + (f' · próximo: {_e(day(e["next"]))}' if e.get("next") else "")
             + f'</div>{bars}</td></tr></table>') if e else ""
    present = {s["rank"] for s in segs}
    guide = "".join(
        f'<tr><td valign="top" style="padding:4px 8px 4px 0;white-space:nowrap">{_chip(g["rank"])}</td>'
        f'<td class="tx" style="padding:4px 0;font:13px/1.45 {FONT};color:#1f1f1f"><strong>{_e(g["do"])}</strong> {_e(g["expect"])}</td></tr>'
        for g in GUIDANCE if g["rank"] in present and g["rank"] >= 1)
    guide_block = (f'<h2 style="font:700 16px/1.3 {FONT};color:#1f1f1f;margin:18px 0 6px">Qué hacer según el color</h2>'
                   f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0">{guide}</table>'
                   + _p(_e(GUIDANCE_SOURCE), 12, MUTED, "4px 0 0")) if guide else ""
    pre = _e(doc.get("summary") or (doc["headline"][1]["text"] if len(doc["headline"]) > 1 else ""))
    button = (f'<table role="presentation" cellspacing="0" cellpadding="0" style="margin:16px 0 0"><tr>'
              f'<td bgcolor="{BRAND}" style="border-radius:6px;background-color:{BRAND}">'
              f'<a href="{_e(link)}" style="display:inline-block;padding:12px 18px;font:700 15px {FONT};color:#ffffff;'
              f'text-decoration:none;border-radius:6px">Ver el boletín completo</a></td></tr></table>')
    return f"""<!doctype html>
<html lang="es" xmlns="http://www.w3.org/1999/xhtml" xmlns:o="urn:schemas-microsoft-com:office:office">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="X-UA-Compatible" content="IE=edge"><meta name="x-apple-disable-message-reformatting">
<meta name="format-detection" content="telephone=no,address=no,email=no,date=no">
<meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark">
<title>{_e(doc["email"]["subject"])}</title>
<!--[if mso]><noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript><![endif]-->
<style>
:root{{color-scheme:light dark;supported-color-schemes:light dark}}
body{{margin:0!important;padding:0!important;width:100%!important;-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%}}
table{{border-collapse:collapse;mso-table-lspace:0;mso-table-rspace:0}}
a{{color:{BRAND}}}
@media (max-width:480px){{.pad{{padding-left:14px!important;padding-right:14px!important}}.h1{{font-size:19px!important}}}}
@media (prefers-color-scheme:dark){{.bg{{background-color:#10161b!important}}.card{{background-color:#1a2229!important}}
.card p,.card li,.card h2,.card .tx{{color:#e8edf1!important}}.card a{{color:#8cc8ea!important}}
.soft{{background-color:#24303a!important}}.warn{{background-color:#3a2a10!important}}}}
[data-ogsc] .card p,[data-ogsc] .card li,[data-ogsc] .card h2,[data-ogsc] .card .tx{{color:#e8edf1!important}}
[data-ogsc] .soft{{background-color:#24303a!important}}[data-ogsc] .warn{{background-color:#3a2a10!important}}
</style></head>
<body class="bg" style="margin:0;padding:0;background-color:#f2f4f6">
<div style="display:none;max-height:0;max-width:0;overflow:hidden;opacity:0;mso-hide:all;font-size:1px;line-height:1px;color:#f2f4f6">{pre}{"&#847;&zwnj;&nbsp;" * 60}</div>
<div role="article" aria-roledescription="email" aria-label="{_e(doc["email"]["subject"])}" lang="es">
<table role="presentation" class="bg" width="100%" cellspacing="0" cellpadding="0" bgcolor="#f2f4f6" style="background-color:#f2f4f6"><tr><td align="center" style="padding:12px 8px">
<!--[if mso]><table role="presentation" width="600" cellspacing="0" cellpadding="0"><tr><td><![endif]-->
<table role="presentation" class="card" width="100%" cellspacing="0" cellpadding="0" bgcolor="#ffffff" style="max-width:600px;width:100%;background-color:#ffffff;border-radius:8px">
<tr><td class="pad" bgcolor="{BRAND}" style="background-color:{BRAND};padding:16px 20px;border-radius:8px 8px 0 0">
<div class="h1" style="font:700 21px/1.3 {FONT};color:#ffffff">Boletín de eventos El Niño · Perú</div>
<div style="font:14px/1.4 {FONT};color:#ffffff">Edición N° {doc["edition"]} · corte {_e(when(doc["cutoff"]))} (hora de Lima)</div></td></tr>
<tr><td class="pad" style="padding:16px 20px">
<!--cambios-->{ch_block}<!--/cambios-->
{_p("<strong>En una frase:</strong> " + _e(doc.get("summary") or ""), 16, "#1f1f1f", "0 0 14px") if doc.get("summary") else ""}
<table role="presentation" class="lv" width="100%" cellspacing="0" cellpadding="0" style="margin:0 0 6px;table-layout:fixed"><tr>{counters}</tr></table>
{_p("Departamentos según el nivel más alto de sus avisos oficiales vigentes o próximos (de 25).", 12, MUTED, "0 0 14px")}
<!--enfen-->{enfen}<!--/enfen-->
<!--detalle--><h2 style="font:700 16px/1.3 {FONT};color:#1f1f1f;margin:4px 0 8px">Mapa del Perú por departamento</h2>
{tile_map(segs)}
<div style="margin:10px 0 14px">{legend}</div>
<h2 style="font:700 16px/1.3 {FONT};color:#1f1f1f;margin:14px 0 8px">Qué se viene</h2>
{lines}
{guide_block}
<h2 style="font:700 16px/1.3 {FONT};color:#1f1f1f;margin:18px 0 4px">Los {len(top) or ""} departamentos más críticos</h2>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0">{cards}</table>
{_p(f"Y {more} departamentos más con avisos: véalos todos en el sitio.", 13, MUTED, "6px 0 0") if more > 0 else ""}
{_calm_names(doc)}<!--/detalle-->
{button}
{_p(f'<a href="{_e(wa)}" style="color:{BRAND}">Compartir el resumen por WhatsApp</a>', 14, "#1f1f1f", "12px 0 0")}
<p style="margin:18px 0 0;font:12px/1.5 {FONT};color:{MUTED}"><strong>Este boletín no es una alerta oficial.</strong> Los niveles son los de cada institución (SENAMHI, INDECI, DHN, IGP, ANA); las probabilidades, las del ENFEN. Ante una emergencia, siga al INDECI, al SENAMHI y a su municipalidad.<!--detalle--> Orden de la lista: {_e("; ".join(ORDER))}.<!--/detalle--></p>
<p style="margin:8px 0 0;font:12px/1.5 {FONT};color:{MUTED}">Observatorio ENSO Perú · <a href="{_e(site)}" style="color:{BRAND}">{_e(site)}</a> · datos abiertos: <a href="{_e(site)}data/boletin.json" style="color:{BRAND}">boletin.json</a></p>
<!--baja-->{unsubscribe_footer(site)}<!--/baja-->
</td></tr></table>
<!--[if mso]></td></tr></table><![endif]-->
</td></tr></table></div></body></html>
"""


def share_url(doc: dict, site: str) -> str:
    return f"{site.rstrip('/')}/data/boletin-compartir.html?n={doc['edition']}"


def _unrated(c: dict) -> str:
    """«, 2 con avisos sin nivel»: sin esto, «0 en rojo, 0 en naranja, 0 en amarillo» se leía como que no hay avisos."""
    return f", {c['sinNivel']} con avisos sin nivel" if c.get("sinNivel") else ""


def _shared_changes(doc: dict) -> list[str]:
    """Lo nuevo primero: quien ya recibió el anterior lee solo esto. Pasada la hora en que cambia un nivel (``moments``) no
    va: «Cajamarca sube a rojo» era cierto en el corte y ya no, justo encima de «Ahora»."""
    ch = [x for x in doc.get("changes") or [] if x.get("rule") != "inicial"]
    if not ch or doc.get("momentAt"):
        return []
    more = [f"• y {len(ch) - 3} {'cambio' if len(ch) == 4 else 'cambios'} más en el boletín."] if len(ch) > 3 else []
    return ["*Qué cambió:*", *(f"• {x['text']}" for x in ch[:3]), *more, "*Ahora:*"]


def whatsapp_text(doc: dict, site: str) -> str:
    c = doc["counts"]
    rated = [s for s in doc["segments"] if s["rank"] >= 1]
    emo = {3: "🔴", 2: "🟠", 1: "🟡"}
    lines = [f"*Boletín El Niño · Perú* (N° {doc['edition']}, {when(doc['cutoff'])}, hora de Lima)"]
    lines += _shared_changes(doc)
    e = (doc["enso"] or {}).get("enfen")
    if e:
        lines.append(f"ENFEN: {e['status']}" + (f" (comunicado N° {e['number']})." if e.get("number") else "."))
    if doc.get("momentAt"):
        lines.append(f"*Niveles desde el {when(doc['momentAt'])}:*")
    lines.append(f"Departamentos: {c['rojo']} en rojo, {c['naranja']} en naranja, {c['amarillo']} en amarillo"
                 f"{_unrated(c)}{_not_yet(rated)}.{_rising(doc['segments'])}{_unconfirmed_text(c)}{_lapsed_text(c)} {expired_text(c)}".strip())
    if doc.get("unplaced"):
        lines.append(doc["unplaced"])
    for s in rated[:5]:
        lines.append(f"{emo[s['rank']]} {s['name']}: {join_es(s['hazards'], 2)} · {_when_seg(s).lower()}{later_text(s).lower()}")
    if len(rated) > 5:
        lines.append(f"… y {len(rated) - 5} departamentos más con avisos.")
    lines += unread_text(doc["sources"]["failed"]) + copied_text(doc["sources"].get("copies"))
    lines.append("No es una alerta oficial: siga al SENAMHI, al INDECI y a su municipalidad.")
    # El enlace a la página para compartir: WhatsApp muestra el mapa como vista previa (Open Graph); el número de
    # edición evita que muestre la imagen de una edición vieja, que WhatsApp guarda por dirección.
    lines.append(f"Mapa y detalle: {share_url(doc, site)}")
    return "\n".join(lines)


CALM = "sin avisos rojos ni naranjas"
#: Las etiquetas de un nivel que puede ser rojo y no se sabe: la de un aviso cuyos mapas ya terminaron y todas las razones de
#: ``severity.STATUS`` que no descartan un nivel. Una razón nueva entra sola.
UNKNOWN = frozenset({LEVELS[0][1], *(x[0] for code, x in STATUS.items() if code not in WITHOUT_LEVEL)})


def _not_started(evs: list[dict]) -> str:
    """«, que todavía no empieza», si ninguno empezó."""
    if any(e["phase"] != "proxima" for e in evs):
        return ""
    return f", que todavía no {'empieza' if len(evs) == 1 else 'empiezan'}"


def _unknown_in(e: dict, red: set[str]) -> list[str]:
    """Los departamentos donde un aviso que rige puede ser rojo y no se sabe. No cuenta el que trae en sus mapas el nivel de cada
    uno, ni un departamento que ya está en rojo."""
    if e["phase"] not in ACTIVE or e["level"] not in UNKNOWN or _reach(e):
        return []
    return [d for d in e["deps"] if d not in red]


def _level_unknown(segs: list[dict], evs: list[dict]) -> str:
    """«un aviso de nivel desconocido en Piura»: sin él, «0 en rojo» o «sin avisos rojos ni naranjas» afirma lo que nadie sabe. El
    que no tiene departamentos lo dice ``_unplaced_words``."""
    red = {s["code"] for s in segs if s["rank"] == 3}
    where = [_unknown_in(e, red) for e in evs]
    lost = [e for e, deps in zip(evs, where) if deps]
    if not lost:
        return ""
    names = dict.fromkeys(DEP_NAMES[d] for deps in where for d in deps)
    return f"{'un aviso' if len(lost) == 1 else 'avisos'} de nivel desconocido en {join_es(list(names), 3)}{_not_started(lost)}"


def _calm_head(segs: list[dict]) -> str:
    """El asunto sin rojos ni naranjas hoy: si alguno llega en los próximos días, eso es lo que hay que decir."""
    top = max((s.get("rankLater") or 0 for s in segs), default=0)
    if top < 2:
        return CALM
    n = sum(1 for s in segs if s.get("rankLater") == top)
    return f"{n} {'llega' if n == 1 else 'llegan'} a {LEVELS[top][1].lower()} en los próximos días"


def _with_unread(head: str, segs: list[dict], evs: list[dict]) -> str:
    """El asunto con el aviso de nivel desconocido y con el naranja o rojo que no está en ningún departamento."""
    said = [x for x in (_level_unknown(segs, evs), _unplaced_words(unplaced(evs))) if x]
    # «…, que todavía no empieza, y un aviso rojo…»: la coma cierra la frase del primero.
    return re.sub(r"(empiezan?) y ", r"\1, y ", join_es(said if said and head == CALM else [head, *said]))


def _unplaced_words(lost: list[dict]) -> str:
    top = next((e for e in lost if e["rank"] >= 2), None)
    if top:
        return f"un aviso {LEVELS[top['rank']][1].lower()} sin departamento legible{_not_started([top])}"
    return "un aviso sin nivel ni lugar conocidos" if any(e["level"] in UNKNOWN for e in lost) else ""


def _red_coming(segs: list[dict]) -> str:
    n = sum(1 for s in segs if s.get("rankLater") == 3)
    return f"; {n} {'llega' if n == 1 else 'llegan'} a rojo en los próximos días" if n else ""


def _unconfirmed_tail(counts: dict) -> str:
    out = f"; {counts['sinConfirmar']} sin confirmar" if counts.get("sinConfirmar") else ""
    return out + (f"; sin el nuevo pronóstico de 24 horas en {counts['sinPronostico']}" if counts.get("sinPronostico") else "")


def _worst(segs: list[dict]) -> str:
    """« · Piura rojo desde mié 11 nov, 00:00»: el primero de la lista, si está en naranja o rojo."""
    s = segs[0] if segs else {"rank": -1}
    if s["rank"] < 2:
        return ""
    return f" · {s['name']} {s['label'].lower()}" + ("" if s.get("now", True) else f" {_from_when(s.get('since'))}")


def subject(doc: dict) -> str:
    c, segs = doc["counts"], doc["segments"]
    head = f"{c['rojo']} en rojo, {c['naranja']} en naranja{_not_yet([s for s in segs if s['rank'] >= 2])}{_red_coming(segs)}" if (c["rojo"] or c["naranja"]) else _calm_head(segs)
    head = _with_unread(head, segs, doc["events"])
    return re.sub(r"[\r\n]+", " ", f"Boletín El Niño N° {doc['edition']}: {head}{_unconfirmed_tail(doc['counts'])}{_worst(segs)}")  # una cabecera nunca lleva saltos de línea


def more_changes(n: int) -> str:
    return f"Y {n} {'cambio' if n == 1 else 'cambios'} más en el boletín"


def _mail_changes(changes: list[dict], line: Callable[[dict], str], limit: int = 8) -> list[str]:
    left = len(changes) - limit
    if left < 2:  # nombrar el último ocupa lo mismo que decir que falta uno
        return [line(x) for x in changes]
    return [line(x) for x in changes[:limit]] + [f"{more_changes(left)}."]


def _critical_text(doc: dict) -> list[str]:
    """Los primeros departamentos con aviso, uno por línea, y cuántos más tienen."""
    rated = [s for s in doc["segments"] if s["rank"] >= 0]
    out = [f"{s['position']}. {s['name']} — {s['label']}{later_text(s)} — {join_es(s['hazards'], 3)} — {_when_seg(s)}"
           for s in rated[:TOP]]
    return out + ([f"Y {_departments(len(rated) - TOP)} más con avisos."] if len(rated) > TOP else [])


def email_text(doc: dict, site: str) -> str:
    out = [f"Boletín de eventos El Niño · Perú — Edición N° {doc['edition']}, corte {when(doc['cutoff'])} (hora de Lima)", ""]
    if doc.get("summary"):
        out += [f"En una frase: {doc['summary']}", ""]
    ch = [x for x in doc.get("changes") or [] if x["rule"] != "inicial"]
    if ch:
        out += ["Qué cambió:"] + [f"- {x}" for x in _mail_changes(ch, _change_text)] + [""]
    out += [f"{x['title']}: {x.get('brief', x['text']) if x['id'] == 'avisos' else x['text']}" for x in doc["headline"]
            if x["id"] != "avisos" or x.get("brief", x["text"])] + ["", "Los más críticos:"]
    out += [*_critical_text(doc), "", f"Detalle: {site.rstrip('/')}/#/boletin",
            "Este boletín no es una alerta oficial: los niveles son los de cada institución."]
    return "\n".join(out)


def atom_feed(doc: dict, site: str) -> str:
    """Las últimas ediciones como canal Atom (RFC 4287), para lectores de noticias, Slack, Teams o IFTTT: la vía de
    suscripción que no pide ningún dato personal."""
    site = site.rstrip("/") + "/"
    link = f"{site}#/boletin"
    x = lambda v: html.escape(str(v or ""), quote=False)  # noqa: E731
    entries = []
    for r in doc.get("recent") or []:
        ch = [c for c in r.get("changes") or [] if isinstance(c, dict) and c.get("text")]
        title = (doc["email"]["subject"] if r["edition"] == doc["edition"] else
                 f"Boletín El Niño N° {r['edition']}: {ch[0]['text'] if ch else 'sin cambios'}")
        body = "".join(f"<li>{x(c['text'])}{_source_html(c, '')}</li>" for c in ch) or "<li>Sin cambios.</li>"
        img = f"{site}data/boletin.png?n={r['edition']}"
        cur = r["edition"] == doc["edition"]
        # La edición actual lleva el mapa: Slack, Teams y los lectores lo muestran junto a los cambios.
        pic = (f'<p><img src="{x(img)}" alt="Mapa del Perú por nivel de aviso, contadores y estado del ENFEN" width="600"></p>'
               if cur else "")
        entries.append(
            f"<entry><id>{x(site)}boletin/{r['edition']}</id><title>{x(title)}</title><updated>{x(iso(r.get('at')) or doc['cutoff'])}</updated>"
            f'<link rel="alternate" type="text/html" href="{x(link)}"/>'
            + (f'<link rel="enclosure" type="image/png" href="{x(img)}"/>' if cur else "")
            + f'<content type="html">{x(pic + "<ul>" + body + "</ul>")}</content></entry>')
    return ('<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="es">'
            f"<id>{x(site)}boletin</id><title>Boletín de eventos El Niño · Perú</title>"
            f'<subtitle>Una edición nueva cada vez que cambia algo en los avisos oficiales, el ENFEN o el CENEPRED.</subtitle>'
            f"<updated>{x(iso(doc.get('editionAt')) or doc['cutoff'])}</updated>"
            f'<link rel="alternate" type="text/html" href="{x(link)}"/><link rel="self" href="{x(site)}data/boletin.xml"/>'
            f"<author><name>Observatorio ENSO Perú</name></author>{''.join(entries)}</feed>\n")


# ---------------------------------------------------------------------------------------------------------------
# Armado
# ---------------------------------------------------------------------------------------------------------------
def event_counts(evs: list[dict]) -> dict[str, int]:
    """Cuántos avisos rigen ahora y cuántos se esperan."""
    phases = [e["phase"] for e in evs if e["phase"] in ACTIVE]
    soon = phases.count("proxima")
    return {"avisos": len(phases), "avisosAhora": len(phases) - soon, "avisosProximos": soon}


#: Horas siguientes al corte que el boletín deja hechas: la actualización corre dos veces al día, y con tres días
#: alcanza aunque falle alguna. Más allá se avisa que la edición es vieja.
MOMENT_HOURS = 72
#: Lo que se guarda de cada departamento en un momento, si es distinto del corte.
_SEG_KEYS = ("rank", "color", "label", "now", "rankLater", "labelLater", "rankThen", "labelThen", "since", "laterSince", "until", "coming", "events",
             "eventRanks", "eventsActive", "eventsAtTop", "hazards", "places", "institutions", "institutionsAll", "position", "ended")


def _keep_ended(rows: list[dict], before: dict[str, dict], t: datetime) -> list[dict]:
    """Un departamento cuyo último aviso venció sin que haya una edición nueva no pasa a verde: nadie sabe todavía si
    salió otro. Se queda con lo último que tuvo, marcado como vencido (``ended``)."""
    out = []
    for r in rows:
        old = before[r["code"]]
        out.append({**old, "now": True, "ended": old.get("ended") or iso(t.isoformat())}
                   if r["rank"] < 0 <= old["rank"] else r)
    return in_order(out)


def moments(feed: Optional[dict], esc: Optional[dict], reports: list[dict], now: datetime, doc: dict,
            site: str) -> list[dict]:
    """El boletín en cada instante de los próximos días en que cambia un nivel: [{at, segments, counts, timeline,
    summary, headline, whatsapp}], solo con los departamentos que cambian respecto del corte. El sitio usa el último
    que ya pasó (``alMomento`` de boletin.js): los niveles del SENAMHI cambian a las 00:00 y la edición de la noche se
    arma a las 23:37, así que sin esto el boletín mostraba hasta el mediodía los colores de ayer. Los reportes de
    daños y los avisos son los del corte: aquí no se agrega nada que las fuentes no hayan dicho ya."""
    base = {s["code"]: s for s in doc["segments"]}
    before, out = base, []
    for t in transitions(alerts_group(feed).get("items") or [], now, MOMENT_HOURS):
        evs = events(feed, t)[0]
        rows = _keep_ended([dict(r) for r in segments(evs, reports, esc, t)], before, t)
        before = {r["code"]: r for r in rows}
        out.append({"at": iso(t.isoformat()), "segments": list(filter(None, (_changed(r, base[r["code"]]) for r in rows))),
                    **_texts({**doc, "lapsed": forecasts(feed, t)[1]}, rows, evs, reports, t, site)})
    return _distinct(out, doc)


def _texts(doc: dict, rows: list[dict], evs: list[dict], reports: list[dict], t: datetime, site: str) -> dict:
    """Los contadores, los plazos y las frases de un momento. En las frases no entran los departamentos cuyos avisos ya
    vencieron: lo que se dice en presente es lo que sigue."""
    live = [r for r in rows if not r.get("ended")]
    counts = {**doc["counts"], **level_counts(rows), **event_counts(evs), **_lapsed_counts(doc["lapsed"], live),
              "sinConfirmar": _unconfirmed_count(doc["unconfirmed"], rows)}
    lost = unplaced_text(evs, t)
    summary, lines = summary_line(doc["enso"], live, counts, lost), headline(doc["enso"], live, evs, reports, doc["scenario"], t,
                                                                             doc["sources"]["failed"], doc["sources"].get("copies"))
    if not any(r["rank"] >= 0 for r in live) and counts["vencidos"]:
        # «Ninguna institución tiene hoy un aviso» sería falso: nadie lo ha mirado desde el corte.
        lines = [{**x, "text": f"{lost} {expired_text(counts)}".strip(), "brief": ""} if x["id"] == "avisos" else x for x in lines]
    out = {"counts": counts, "timeline": timeline(evs, t), "summary": summary, "headline": lines, "unplaced": lost}
    return {**out, "whatsapp": whatsapp_text({**doc, **out, "segments": live, "momentAt": iso(t.isoformat())}, site)}


def _changed(row: dict, base: dict) -> dict:
    """Los campos de un departamento que no son los del corte, con su código; {} si no cambió nada."""
    diff_ = {k: row.get(k) for k in _SEG_KEYS if row.get(k) != base.get(k)}
    return {"code": row["code"], **diff_} if diff_ else {}


def _distinct(rows: list[dict], doc: dict) -> list[dict]:
    """Sin los momentos en que no cambió nada de lo que se ve."""
    same = lambda a, b: all(a[k] == b[k] for k in ("segments", "counts", "timeline", "headline"))  # noqa: E731
    out: list[dict] = []
    last = {"segments": [], **{k: doc[k] for k in ("counts", "timeline", "headline")}}
    for r in rows:
        if not same(r, last):
            out.append(r)
            last = r
    return out


def _published(evs: list[dict]) -> list[dict]:
    """Los avisos sin los campos de trabajo: ``_placesIn`` solo hacía falta para la fila de cada departamento."""
    return [{k: v for k, v in e.items() if not k.startswith("_")} for e in evs]


def _sources(group: dict) -> dict:
    """Cuántas fuentes de avisos respondieron y el nombre de todas las que no."""
    src = [x for x in group.get("sources") or [] if isinstance(x, dict)]
    down = {str(s.get("name") or s.get("id") or "") for s in src if not s.get("ok")}
    return {"ok": sum(1 for s in src if s.get("ok")), "total": len(src), "failed": sorted(down - {""})} | _copies(src)


def _copies(src: list[dict]) -> dict:
    """``copies``: lo que se leyó de la copia de otra institución (``copied_text``); nada si todo llegó de su fuente."""
    copies = [_copied(s) for s in src if s.get("ok") and s.get("copyFrom")]
    return {"copies": copies} if copies else {}


def _copied(s: dict) -> str:
    """«avisos de activación de quebradas (copia del INDECI con el aviso del 25 de diciembre)»."""
    what = re.sub(r"\s*\(.*$", "", str(s.get("name") or s.get("id") or "").removeprefix("SENAMHI · "))
    on = f" con el aviso del {day(s['noticeDay'])}" if s.get("noticeDay") else ""
    return f"{what} (copia del {s['copyFrom']}{on})"


def build(feed: Optional[dict], official: Optional[dict], escenario: Optional[dict], now: datetime,
          previous: Optional[dict] = None, freshness: Optional[dict] = None,
          site: str = SITE, corrections: Iterable[dict] = ()) -> dict:
    """``corrections``: las de ``correcciones.load``, para los avisos que una edición anterior mandó mal."""
    from .correcciones import Fixes

    evs, reports, others = events(feed, now)
    segs = segments(evs, reports, escenario, now)
    evs = _published(evs)
    lost = unconfirmed(feed)
    fixes = Fixes(corrections, evs, segs, now, previous, lost)
    lost = fixes.lost
    enso = enso_block(official, freshness)
    scen = scenario_block(escenario, segs)
    daily, ended = forecasts(feed, now)
    counts = {**level_counts(segs), **event_counts(evs), "reportes72h": len(_recent(reports)), "reportesOtros": len(reports) - len(_recent(reports)), "otrosAvisos": others,
              "sinConfirmar": _unconfirmed_count(lost, segs), **_lapsed_counts(ended, segs)}
    doc: dict[str, Any] = {
        "schema": SCHEMA, "cutoff": now.isoformat(timespec="seconds"), "feedAt": (feed or {}).get("generatedAt"),
        "sources": _sources(alerts_group(feed)),
        "enso": enso, "scenario": scen, "counts": counts, "segments": segs, "events": evs, "reports": reports,
        "top": TOP, "legend": [{"rank": r, "color": LEVELS[r][0], "label": LEVELS[r][1], "text": t} for r, t in LEGEND],
        "order": ORDER, "rules": RULES, "guidance": GUIDANCE, "guidanceSource": GUIDANCE_SOURCE,
        "timeline": timeline(evs, now), "unplaced": unplaced_text(evs, now), "unconfirmed": lost, "lapsed": ended, **fixes.doc(),
    }
    doc["summary"] = summary_line(enso, segs, counts, doc["unplaced"]) + fixes.caveat()
    doc["headline"] = headline(enso, segs, evs, reports, scen, now, doc["sources"]["failed"], doc["sources"].get("copies"))
    st = {**state(doc), "daily": daily, "dailyKeys": _daily_keys(feed, now)}
    prev_state = (clean_state(previous.get("state")) if isinstance(previous, dict) and previous.get("schema") == SCHEMA
                  else None)
    try:
        prev_ed = int((previous or {}).get("edition") or 0) if prev_state else 0
    except (TypeError, ValueError):
        prev_state, prev_ed = None, 0
    st["corrections"] = fixes.ids()
    st["waits"], st["blind"] = _waits(ended, segs, prev_state), _half_read(feed, now, prev_state, daily)
    changes = fixes.fold(diff(prev_state, {**st, "past": _past(feed, now)}, doc), prev_state)
    st["told"] = told(prev_state, st, doc)
    if prev_state and not changes:
        # Nada cambió: la misma edición, con su fecha y sus cambios.
        doc["edition"] = prev_ed
        doc["editionAt"] = iso(previous.get("editionAt")) or iso(previous.get("cutoff")) or doc["cutoff"]
        doc["changes"] = [c for c in previous.get("changes") or [] if isinstance(c, dict) and c.get("text")]
    else:
        doc["edition"] = prev_ed + 1
        doc["editionAt"] = doc["cutoff"]
        doc["changes"] = changes
    recent = ([r for r in ((previous or {}).get("recent") or []) if isinstance(r, dict) and isinstance(r.get("edition"), int)
               and r["edition"] < doc["edition"]] if prev_state else [])
    recent.insert(0, {"edition": doc["edition"], "at": doc["editionAt"], "changes": doc["changes"]})
    doc["recent"] = fixes.mark(recent[:KEEP_RECENT])
    doc["changes"] = doc["recent"][0]["changes"]
    doc["alert"] = any(c.get("tier") == "inmediata" for c in doc["changes"])
    doc["state"] = st
    doc["stateHash"] = hashlib.sha256(json.dumps(st, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    doc["whatsapp"] = whatsapp_text(doc, site)
    doc["moments"] = fixes.moments(moments(feed, escenario, reports, now, doc, site))
    doc["email"] = {"subject": subject(doc), "text": email_text(doc, site)}
    doc["email"]["html"] = email_html(doc, site)
    return doc


def _cell(v: Any) -> str:
    """Texto de una celda sin fórmulas al abrir en Excel, LibreOffice o Power BI (inyección CSV, OWASP): un valor que
    empieza con =, +, -, @, tabulador o retorno de carro va precedido de un apóstrofo."""
    s = str(v if v is not None else "")
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def csv_segments(doc: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["edicion", "corte", "posicion", "ubigeo", "departamento", "nivel", "rige_ahora", "desde", "hasta",
                "peligros", "lugares", "instituciones", "avisos_en_ese_nivel", "distritos_riesgo_muy_alto",
                "distritos_riesgo_alto", "reportes_danos_72h", "reportes_sin_fecha"])
    for s in doc["segments"]:
        w.writerow([doc["edition"], doc["cutoff"], s["position"], s["code"], s["name"], s["label"], int(s["now"]),
                    s.get("since") or "", s.get("until") or "", _cell("; ".join(s["hazards"])),
                    _cell("; ".join(s["places"])), _cell("; ".join(s["institutions"])), s["eventsAtTop"],
                    s["scenario"]["muyAlto"], s["scenario"]["alto"], s["reports"], s["reportsUndated"]])
    return buf.getvalue()


def csv_events(doc: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["edicion", "clave", "institucion", "tambien_difunde", "nivel", "rango", "momento", "desde", "hasta",
                "peligros", "departamentos", "lugares", "titulo", "enlace", "datos"])
    for e in doc["events"]:
        w.writerow([doc["edition"], _cell(e["key"]), _cell(e["institution"]), _cell("; ".join(e["alsoBy"])),
                    _cell(e["level"] or "Sin nivel"), e["rank"], e["phase"], e["from"] or "", e["until"] or "",
                    _cell(e["what"]), "; ".join(DEP_NAMES[d] for d in e["deps"]), _cell("; ".join(e["places"])),
                    _cell(e["title"]), e["url"] or "", e.get("dataUrl") or ""])
    return buf.getvalue()
