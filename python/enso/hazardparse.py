"""Lectores de las fuentes de peligros que no publican RSS: sismos, tsunamis, volcanes y avisos.

Cada lector convierte la respuesta de una institución al mismo formato que una
entrada de feed (título, enlace, fecha, resumen, categorías) para que pase por
el mismo proceso que las noticias: relevancia, ubicación, agrupación, archivo
y enlaces a la fuente en vivo y a la copia archivada. Se eligió, para cada
fuente, la vía más simple que trae el dato (``tools.scrape_ladder``):

* USGS: API FDSN en GeoJSON (``parse_geojson``, también lee GDACS).
* DHN: listados HTML de boletines de sismo y tsunami (``parse_dhn``) y de
  avisos especiales de oleaje y de viento (``parse_dhn_avisos``). Los PDF
  están tras una verificación antirobots y no se piden.
* PTWC: mensaje de texto WEPA40 (``parse_ptwc_text``); el Atom se lee como feed.
* IGP CENVUL: listados HTML de boletines y alertas (``parse_cenvul``).
* SENAMHI: su canal público de Telegram (``parse_telegram``), porque la web de
  avisos no responde desde fuera del Perú y su API está en una aplicación, y la
  copia de sus avisos que el INDECI publica en su servidor ArcGIS (GEOSINPAD,
  ``parse_arcgis``): activación de quebradas por lluvias y niveles de los ríos.
* INDECI: los reportes de emergencias del COEN (``parse_coen``, sobre su RSS),
  que también difunden los avisos meteorológicos e hidrológicos del SENAMHI.

Lo que es un simulacro no se publica como alerta.
"""

from __future__ import annotations

import html
import itertools
import json
import re
import unicodedata
from datetime import datetime, timezone
from typing import Iterator, NamedTuple, Optional, Sequence

from . import dhn_viento, tsunami
from .feedparse import LIMA, SUMMARY_FULL, SUMMARY_MAX, FeedError, Parsed, clean_summary, clean_text, _finish, text_of, truncated
from .textnorm import fit_text, fold, level_number, lookup

COMPASS = {"N": "N", "NNE": "NNE", "NE": "NE", "ENE": "ENE", "E": "E", "ESE": "ESE", "SE": "SE", "SSE": "SSE",
           "S": "S", "SSW": "SSO", "SW": "SO", "WSW": "OSO", "W": "O", "WNW": "ONO", "NW": "NO", "NNW": "NNO"}
_USGS_PLACE_RE = re.compile(r"^(\d+)\s*km\s+([NSEW]{1,3})\s+of\s+(.+)$")
SIMULACRO_RE = re.compile(r"\bsimulacros?\b|\bdrill\b|\bexercise\b", re.I)
#: «Monday, November 16, 2026» del CENVUL. Con tabla propia y no con ``strptime("%A, %B %d, %Y")``: los nombres de
#: ``%A`` y ``%B`` salen del ``LC_TIME`` del proceso, y en un recolector con el sistema en castellano (o si alguna
#: biblioteca llama a ``locale.setlocale``) la variante inglesa dejaba de leerse sin ningún error.
_EN_MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                          "september", "october", "november", "december"), 1)}
_EN_DATE_RE = re.compile(r"^(?:(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday),\s*)?"
                         r"([a-z]+)\s+(\d{1,2}),\s*(\d{4})$", re.I)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _place_es(place: str) -> str:
    """«71 km S of Camaná, Peru» → «a 71 km al S de Camaná, Perú»."""
    place = (place or "").replace(", Peru", ", Perú").replace("Peru-", "Perú-")
    m = _USGS_PLACE_RE.match(place)
    if m:
        return f"a {m.group(1)} km al {COMPASS.get(m.group(2), m.group(2))} de {m.group(3)}"
    place = re.sub(r"^near the coast of ", "frente a la costa de ", place, flags=re.I)
    place = re.sub(r"^off the coast of ", "frente a la costa de ", place, flags=re.I)
    return f"en {place}" if place else ""


def parse_geojson(data: dict, base_url: str = "") -> Parsed:
    """GeoJSON de sismos de USGS (FDSN o resúmenes) y de eventos de GDACS."""
    feats = data.get("features")
    if not isinstance(feats, list):
        raise FeedError("GeoJSON sin lista de elementos")
    items, skipped = [], 0
    for f in feats:
        p = (f or {}).get("properties") or {}
        coords = ((f or {}).get("geometry") or {}).get("coordinates") or []
        if "mag" in p and "place" in p:  # USGS
            if p.get("type") not in (None, "earthquake"):
                skipped += 1  # explosiones de canteras y otros eventos que no son sismos
                continue
            mag = p.get("mag")
            when = datetime.fromtimestamp(p["time"] / 1000, timezone.utc) if isinstance(p.get("time"), (int, float)) else None
            depth = coords[2] if len(coords) > 2 else None
            local = when.astimezone(LIMA).strftime("%d/%m/%Y %H:%M") if when else ""
            facts = [f"Magnitud {mag} ({p.get('magType') or 'M'})" if mag is not None else "",
                     f"profundidad {depth:.0f} km" if isinstance(depth, (int, float)) else "",
                     f"{local} (UTC−5)" if local else "",
                     "revisado por un sismólogo" if p.get("status") == "reviewed" else "cálculo automático preliminar",
                     "USGS indica posible tsunami: consulte a la DHN" if p.get("tsunami") else "",
                     f"alerta PAGER {p['alert']}" if p.get("alert") else ""]
            items.append({
                "title": clean_text(f"Sismo de magnitud {mag} {_place_es(p.get('place', ''))}", 300),
                "link": p.get("url") or "", "published": _iso(when) if when else None,
                "summary": clean_summary(". ".join(x for x in facts if x) + "."),
                "categories": ["sismo"] + (["tsunami"] if p.get("tsunami") else []),
                # [lat, lon, incertidumbre en km]: el epicentro preliminar puede moverse unos 10 km
                **({"coords": [[coords[1], coords[0], 5 if p.get("status") == "reviewed" else 10]],
                    "points": [{"name": "Epicentro", "lat": round(coords[1], 3), "lon": round(coords[0], 3), "kind": "epicentro",
                                "radiusKm": 5 if p.get("status") == "reviewed" else 10,
                                **({"mag": mag} if isinstance(mag, (int, float)) else {}),
                                **({"depthKm": round(depth)} if isinstance(depth, (int, float)) else {})}]}
                   if len(coords) >= 2 and all(isinstance(c, (int, float)) for c in coords[:2]) else {}),
            })
        elif "eventtype" in p:  # GDACS
            url = (p.get("url") or {}).get("report") if isinstance(p.get("url"), dict) else p.get("url")
            when = p.get("fromdate")
            items.append({
                "title": clean_text(f"GDACS · alerta {p.get('alertlevel', '')}: {p.get('name') or p.get('description', '')}", 300),
                "link": url or "", "published": (when + "Z") if when and len(when) == 19 else when,
                "summary": clean_summary(p.get("htmldescription") or ((p.get("severitydata") or {}).get("severitytext") or "")),
                "categories": [p.get("eventtype", "")],
            })
        else:
            skipped += 1
    out = _finish(Parsed("geojson", items))
    if skipped:
        out.repairs.append(f"{skipped} elementos sin el formato esperado")
    return out


# --- DHN: boletines de sismo y tsunami ----------------------------------------------

_DHN_BLOCK_RE = re.compile(
    r'class="accordion-title">\s*(?P<title>BOLET[ÍI]N[^<]*?N[°º]\s*(?P<num>[\w-]+))\s*</div>'
    r'(?P<body>.*?)(?=class="accordion-title"|</section>)', re.S | re.I)
#: Desde el enlace al PDF no es el texto del boletín: no entra en lo que se muestra. El nivel sí lo lee, porque una frase
#: agregada ahí saca al boletín del formulario y sin leerla se terminaba una alerta.
_DHN_TAIL_RE = re.compile(r'<[^<>]*class="(?:position-relative|accordion-title)', re.I)
_DHN_WHEN_RE = re.compile(r"El d[ií]a (\d{1,2}) (\w+) (\d{4}), a (\d{1,2}:\d{2}(?::\d{2})?) hora local", re.I)
_DHN_EVENT_RE = re.compile(r"localizado\s+(?P<where>.+?),\s*con una magnitud de\s*(?P<mag>\d+(?:[.,]\d+)?)\s*(?P<type>\w+)?"
                           r"(?:,\s*a una profundidad de\s*(?P<depth>\d+(?:[.,]\d+)?)\s*km)?", re.I | re.S)
#: Rótulo y fórmula con que empieza cada boletín, y lo que queda de ellos: completos, el resumen se acababa justo antes de «este
#: evento no genera tsunami». «Perú» se queda: sin esa palabra, el boletín de un sismo de otro país no sería del Perú.
_DHN_LEAD = r"\1La Marina de Guerra del Perú informa: "
_DHN_LEAD_RE = re.compile(r"(?:CARACTER[IÍ]STICAS DE EVENTO S[IÍ]SMICO (.{0,200}?))?La Direcci[oó]n de Hidrograf[ií]a y Navegaci[oó]n"
                          r"[^:]{0,160}informa a la poblaci[oó]n lo siguiente:\s*", re.I)
#: Cierre de casi todos los boletines. Se quita: como estado («se comunica que este evento se mantendrá en constante
#: vigilancia») dice que la DHN aún evalúa (``severity``), y como cierre taparía un estado escrito con palabras nuevas.
_DHN_CLOSE_RE = re.compile(r"(?<=\.)\s*Se mantendr[aá] en constante vigilancia dicho evento\.?", re.I)
# «…se comunica que este evento no genera tsunami en el litoral peruano.» y, cuando aún evalúa (el sismo de
# Panamá del 9 de octubre de 2026), «…se emite BOLETIN DE INFORMACIÓN - SE INTENSIFICA VIGILANCIA.»: sin esta
# segunda forma el boletín quedaba sin estado y el mapa decía «sin nivel» (docs/niveles-de-aviso.md).
# 2025 también escribió «…se comunica que se ha emitido el boletín de INFORMACIÓN y se intensificará la vigilancia».
_DHN_STATUS_RE = re.compile(r"(?:se comunica que(?:\s+este evento)?|se emite(?:\s+el)?)\s+(?P<status>.+?)(?:\.\s|\.$|$)",
                            re.I | re.S)
_ES_MONTHS = {m: i for i, m in enumerate(["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                          "septiembre", "octubre", "noviembre", "diciembre"], 1)} | {"setiembre": 9}


def _dhn_stretches(text: str) -> list[str]:
    named = tsunami.dhn_tramos(fold(text))
    return [t for t in DHN_LITORAL if not named or t in named]


def _dhn_alert_coast(text: str, says: str) -> list[str]:
    """Los departamentos de la costa que alcanza una alerta o alarma de tsunami: los de los tramos que nombra el boletín
    («litoral sur») o, si no nombra ninguno, todos: la DHN la da para «el litoral peruano» y manda evacuar a «la
    población costera». Sin esto la alerta de Kamchatka (julio de 2025) no tenía ningún lugar y no salía en «Mi zona» de ningún
    puerto. Un boletín que no se pudo leer y nombra una alerta puede ser para toda la costa."""
    stretches = {"alerta": _dhn_stretches, "alarma": _dhn_stretches, "no-leido": _dhn_any_stretch}.get(says, lambda _: [])
    return list(dict.fromkeys(d for t in stretches(text) for d in DHN_LITORAL[t]))


def _dhn_any_stretch(text: str) -> list[str]:
    return list(DHN_LITORAL) if tsunami.nombra_una_alerta(text) else []


def _dhn_alert_geo(text: str, says: str) -> dict:
    coast = _dhn_alert_coast(text, says)
    return {"geo": [", ".join(f"departamento de {d}" for d in coast)]} if coast else {}


def _cancels_another(items: list[dict]) -> None:
    """Una cancelación de la «alarma» cuando el boletín anterior de su sismo daba una «alerta» no se sabe qué termina: queda sin
    leer, y la alerta sigue (``tsunami.otra_cancelacion``)."""
    of = {(m[1], int(m[2])): i for i in items for m in [re.search(r"#(.+)-(\d+)$", i["link"])] if m}  # «N° 33», sin guion: no es de una serie
    for (quake, n), i in sorted(of.items(), key=lambda x: x[0]):  # del más viejo al más nuevo: lo que se marca en uno cuenta para el que sigue
        if tsunami.otra_cancelacion(i["title"], [of[k]["title"] for k in sorted(of, reverse=True) if k[0] == quake and k[1] < n]):
            i.update(_dhn_alert_geo(i["title"], "no-leido"), title=f"{i['title'].rpartition(': ')[0]}: {tsunami.DHN_LIBRE['no-leido']}")


def _date_by_its_quake(items: list[dict]) -> None:
    """La fecha de un boletín de la DHN es la de su sismo. Si en uno no se lee, vale la de otro del mismo sismo: con la hora
    en que se vio por primera vez, una alerta seguiría en curso cuando su cancelación ya salió de la lista."""
    quake = lambda i: i["link"].rsplit("#", 1)[1].rsplit("-", 1)[0]  # noqa: E731
    dates = {quake(i): i["published"] for i in items if i["published"]}
    for i in items:
        i["published"] = i["published"] or dates.get(quake(i))


def _dhn_texts(body: str) -> tuple[str, str]:
    """El boletín entero, para su nivel, y lo que se muestra de él, sin el enlace al PDF ni lo que sigue."""
    return clean_text(body, 3000), clean_text(_DHN_TAIL_RE.split(body, 1)[0], 3000)


def _with_status(title: str, status: str) -> str:
    """El titular con el estado de la alerta al final, si el boletín trae uno."""
    return f"{title}: {status[:1].upper()}{status[1:].lower()}" if status else title


def parse_dhn(body: bytes, base_url: str = "https://www.dhn.mil.pe/portal/boletin-sismo-tsunami") -> Parsed:
    text = text_of(body)
    if "boletin-sismo-tsunami" not in text and "BOLETÍN DE SISMO" not in text.upper():
        raise FeedError("no es el listado de boletines de la DHN")
    items, drills = [], 0
    for m in _DHN_BLOCK_RE.finditer(text):
        body_txt, shown = _dhn_texts(m.group("body"))
        if SIMULACRO_RE.search(body_txt):
            drills += 1
            continue
        ev, st, wh = _DHN_EVENT_RE.search(shown), _DHN_STATUS_RE.search(shown), _DHN_WHEN_RE.search(shown)
        published = None
        if wh and wh.group(2).lower() in _ES_MONTHS:
            hms = wh.group(4) if wh.group(4).count(":") == 2 else wh.group(4) + ":00"
            published = _iso(datetime.strptime(f"{wh.group(3)}-{_ES_MONTHS[wh.group(2).lower()]:02d}-{int(wh.group(1)):02d} {hms}",
                                               "%Y-%m-%d %H:%M:%S").replace(tzinfo=LIMA))
        says = tsunami.dhn_boletin(fold(body_txt))
        status = tsunami.dhn_titular(says, clean_text(st.group("status"), 160).rstrip(".") if st else "")
        if ev:
            where = re.sub(r"(\d)\s*Km\b", r"\1 km", ev.group("where").strip(), flags=re.I)
            title = f"Sismo de magnitud {ev.group('mag').replace(',', '.')} {ev.group('type') or ''}".strip() + f" a {clean_text(where, 120)}"
        else:
            title = clean_text(m.group("title"), 200)
        title = _with_status(title, status)
        said = _DHN_CLOSE_RE.sub("", _DHN_LEAD_RE.sub(_DHN_LEAD, shown, count=1))
        items.append({"title": clean_text(title, 300), "link": f"{base_url.split('#')[0]}#{m.group('num')}",
                      "published": published, "summary": clean_summary(said),
                      "categories": ["sismo", "tsunami", clean_text(m.group("title"), 80)],
                      **_dhn_alert_geo(body_txt, says)})
    if not items and not drills:
        raise FeedError("el listado de la DHN no tiene boletines con el formato esperado")
    _date_by_its_quake(items)
    _cancels_another(items)
    out = _finish(Parsed("dhn-html", items))
    if drills:
        out.repairs.append(f"{drills} boletines de simulacro omitidos")
    return out


# --- DHN: avisos especiales de oleaje y de viento ------------------------------------

#: Títulos de 2026 («AVISO ESPECIAL DE OLEAJE NRO. 42-26 (Válido del…) [Oleaje]») y anteriores («AVISO ESPECIAL Nº 118 [Oleaje]»):
#: el tipo va antes del número o entre corchetes. Dos de 2023 tienen erratas: «DE OLEAJENº 55» y «Nª 02».
_DHN_AV_TITLE_RE = re.compile(r"AVISO ESPECIAL(?: DE (?P<kind>[A-ZÁÉÍÓÚÑ ]+?))?\s*N(?:RO)?\s*[.:°ºª]*\s*(?P<num>\d+(?:\s*-\s*\d+)?)", re.I)
_DHN_AV_VALIDO_RE = re.compile(r"\((V[ÁA]LIDO[^)]*)\)", re.I)
_DHN_AV_TAG_RE = re.compile(r"\s*\[([^\]]+)\]\s*$")
_DHN_AV_ID_RE = re.compile(r"pdf-aviso-especial/(\d+)")
_DHN_AV_VALID_RE = re.compile(r"del (\d{1,2})(?: de (\w+))?(?: del? (\d{4}))? al (\d{1,2}) de (\w+)(?: del?)? (\d{4})", re.I)
_DHN_AV_ISSUED_RE = re.compile(r"Callao,?\s*(\d{1,2}) de (\w+)(?: del?)? (\d{4})", re.I)
#: El rótulo de uno o varios tramos: «b) Litoral Centro (Zona de Salaverry hasta San Juan de Marcona):», «Litoral Norte, Centro
#: y Sur:». Lo que sigue es de esos tramos hasta el próximo rótulo, en las líneas que ocupe: leído línea por línea, 105 de los
#: 431 avisos de oleaje guardados (33 de los 49 de 2026) callaban un tramo o le daban un nivel menor que la DHN.
_DHN_AV_LITORAL_RE = re.compile(r"\bLitoral\s+((?:Norte|Centro|Sur)\b(?:\s*(?:,|y)\s*(?:Litoral\s+)?(?:Norte|Centro|Sur)\b){0,2})[^:.;]{0,120}:", re.I)
#: Un tramo nombrado como rótulo lleva mayúscula (en una oración, la DHN escribe «el litoral sur»).
_DHN_AV_TRAMO_RE = re.compile(r"\b(?:Litoral|Zona)\s+(?:Norte|Centro|Sur)\b")
#: El aviso con que la DHN cierra un oleaje: «Actualmente se presenta condiciones normales en todo el litoral».
_DHN_AV_NORMAL_RE = re.compile(r"condiciones normales en todo el litoral|en todo el litoral se presentan? condiciones normales", re.I)
#: Lo que el título del sitio dice de ese aviso; ``boletin.events`` lo reconoce por aquí.
DHN_NORMAL = "condiciones normales en todo el litoral"
#: Lo que anuncia un oleaje aunque la misma frase diga «normal»: «persiste el oleaje anómalo, restableciéndose las condiciones
#: normales desde el jueves», «se presentan condiciones normales; sin embargo, se espera la ocurrencia de oleajes anómalos».
_DHN_AV_OLEAJE_RE = re.compile(r"\boleajes?\b(?!\s+normal)|\bsin embargo\b", re.I)
#: «Oleaje anómalo» sin su nivel al lado; «oleajes anómalos de ligera y moderada intensidad» (N° 02 de 2022) sí lo dice.
_DHN_AV_ANOMALO_RE = re.compile(r"\boleajes?\s+an[oó]malos?\b(?!\s+(?:de\s+)?(?:muy|fuerte|moderad|liger))", re.I)
#: Dónde termina el pronóstico, siempre al empezar una línea: el punto 2 (no una fecha partida, «hasta el sábado / 2. Luego…»; sí
#: tras un punto, «hasta el sábado. / 2. Estos…»), la leyenda, la nota o la firma.
_DHN_AV_FIN_RE = re.compile(r"\b(?!(?:lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo|d[ií]a|el|al|del|y)\b(?!\s*\.))\w+\W*(?=\n2\s?\.[\s-])"
                            r"|(?=\n(?:[a-d]\s?[).]\s*Oleaje|Oleaje Normal|Nota\b|Atentamente|Callao,?\s*\d))", re.I)
#: Fórmula con que empieza cada aviso; se quita para que el resumen vaya al grano.
_DHN_AV_LEAD_RE = re.compile(r"^La Marina de Guerra del Per[uú],? a trav[eé]s de la Direcci[oó]n de Hidrograf[ií]a y Navegaci[oó]n,?\s*"
                             r"(?:informa|pone en conocimiento|comunica)\s*(?:a la opini[oó]n p[uú]blica)?,?\s*(?:que,?\s*)?", re.I)
#: Lo que esa fórmula anuncia («la persistencia de oleajes anómalos.»), que ya dice el nivel de cada tramo.
_DHN_AV_ARRIBO_RE = re.compile(r"^(?:sobre\s+)?(?:el|la)?\s*(?:arribo|persistencia|ocurrencia) (?:de )?oleajes an[oó]malos\.?\s+", re.I)
#: Líneas que no dicen nada del aviso: la leyenda del final («a. Oleaje Ligero: …»), la firma y el rótulo de la lista de tramos.
_DHN_AV_SKIP_RE = re.compile(r"(?:[a-d]\s?[).]\s*Oleaje|Atentamente|DIRECCI|dihidronav|"
                             r"(?:\d\.\s*)?El estado del mar en nuestro litoral presentar[aá])", re.I)
_SWELL = ["ligero", "moderado", "fuerte", "muy fuerte"]
#: La DHN dice «oleaje moderado» y también «oleaje de moderada intensidad».
_SWELL_RE = re.compile(r"\b(muy\s+fuerte|fuerte|moderad[oa]|liger[oa])s?\b", re.I)
#: Departamentos de cada tramo del litoral en los avisos de la DHN.
DHN_LITORAL = dhn_viento.LITORAL


def _es_date(day: str, month: str, year: str) -> Optional[datetime]:
    """La fecha, o None si no existe: «31 de noviembre» (una errata) lanzaba ``ValueError`` y tumbaba el feed entero
    como «error inesperado» sin probar la vigencia del aviso."""
    mo = _ES_MONTHS.get((month or "").lower())
    try:
        return datetime(int(year), mo, int(day), 12, tzinfo=LIMA) if mo else None
    except ValueError:
        return None


def _dhn_aviso_when(im, vm) -> Optional[datetime]:
    """Fecha de un aviso especial: la de emisión («Callao, 2 de julio de 2026») o, si no, la de su vigencia."""
    when = _es_date(*im.groups()) if im else None
    if not when and vm:
        when = _es_date(vm.group(1), vm.group(2) or vm.group(5), vm.group(3) or vm.group(6))
    return when


def _dhn_tramos(text: str) -> list[tuple[str, str]]:
    """(tramos, lo que el aviso dice de ellos) de cada rótulo del pronóstico. Vacío si no se ve dónde termina, o si un tramo se
    nombra fuera de los rótulos: después del final, o en uno escrito de otra forma, cuyo nivel quedaría a nombre del anterior."""
    labels = list(_DHN_AV_LITORAL_RE.finditer(text))
    end = _DHN_AV_FIN_RE.search(text, labels[0].end()) if labels else None
    if not end:
        return []
    labels = [m for m in labels if m.end() <= end.end()]
    if not all(any(m.start() < t.end() <= m.end(1) for m in labels) for t in _DHN_AV_TRAMO_RE.finditer(text)):
        return []
    return [(m.group(1).lower(), text[m.end(): after]) for m, after in zip(labels, [m.start() for m in labels[1:]] + [end.end()])]


def _dhn_nivel(dice: str) -> Optional[int]:
    """El nivel más alto que se dice de un tramo (índice en ``_SWELL``) o -1 si solo se dice que está en condiciones normales. None
    si se anuncia un oleaje sin su nivel: «persiste el oleaje anómalo, disminuyendo a ligero» no es ligero."""
    if _DHN_AV_ANOMALO_RE.search(dice):
        return None
    found = [_SWELL.index(re.sub("a$", "o", " ".join(x.lower().split()))) for x in _SWELL_RE.findall(dice)]
    if found:
        return max(found)
    return -1 if re.search(r"\bnormal", dice, re.I) and not _DHN_AV_OLEAJE_RE.search(dice) else None


def _dhn_levels(lines: list[str]) -> Optional[dict[str, int]]:
    """El nivel más alto que un aviso de oleaje da a cada tramo del litoral (índice en ``_SWELL``), sin los que están en condiciones
    normales. None si no se leyó entero: un nivel que falta se lee como que ahí no pasa nada.

    Entero quiere decir que los tres tramos salen una vez cada uno, con un nivel o con condiciones normales y ningún oleaje. Así
    son los 410 avisos guardados que traen la lista de tramos."""
    text = "\n".join(lines)
    if _DHN_AV_NORMAL_RE.search(text) and _dhn_nivel(text.split("\nNota", 1)[0]) == -1:
        return {}
    level: dict[str, int] = {}
    seen: list[str] = []
    for tramos, dice in _dhn_tramos(text):
        nivel = _dhn_nivel(dice)
        if nivel is None:
            return None
        names = re.findall(r"norte|centro|sur", tramos)
        seen += names
        level.update({tramo: nivel for tramo in names if nivel >= 0})
    return level if sorted(seen) == ["centro", "norte", "sur"] else None


class _DhnDice(NamedTuple):
    what: str = ""             # lo que va en el título: lo más fuerte y dónde
    geo: Sequence[str] = ()    # los departamentos que toca
    lead: str = ""             # la primera frase del texto, con todos los lugares
    missing: str = ""          # lo que no se pudo leer


def _dhn_oleaje(level: Optional[dict[str, int]]) -> _DhnDice:
    """Qué dice un aviso de oleaje. Si no se leyó entero, ningún nivel y toda la costa: con los departamentos que nombra el texto
    cortado quedaban uno o dos, casi siempre Tumbes."""
    if level is None:
        return _DhnDice(geo=_litoral(DHN_LITORAL), missing="sin el nivel de cada tramo")
    parts = [f"{_SWELL[n]} en el litoral {_join([k for k in ('norte', 'centro', 'sur') if level.get(k) == n])}"
             for n in sorted(set(level.values()), reverse=True)]
    if not parts:
        return _DhnDice(DHN_NORMAL)
    return _DhnDice(f"oleaje {parts[0]}", _litoral(level), f"Nivel más alto del oleaje: {'; '.join(parts)}. ")


def _litoral(tramos) -> list[str]:
    return [f"departamento de {d}" for d in dict.fromkeys(x for k in tramos for x in DHN_LITORAL[k])]


def _dhn_summary(lines: list[str], lead: str = "") -> str:
    """El texto del aviso sin fórmulas. Uno de oleaje empieza por el nivel de cada tramo: es lo que el lector busca, y el
    41-26 se cortaba antes de decir que el sur llegaba a moderado."""
    text = _DHN_AV_LEAD_RE.sub("", " ".join(x for x in lines if not _DHN_AV_SKIP_RE.match(x)))
    if lead:
        text = _DHN_AV_ARRIBO_RE.sub("", text)
    return clean_summary(lead + re.sub(r"^\w(?![).])", lambda m: m.group().upper(), text))  # «a) Litoral Norte» queda igual


def _dhn_viento(body_txt: str) -> _DhnDice:
    says = dhn_viento.leer(body_txt)
    return _DhnDice(says.what, [f"departamento de {d}" for d in says.deps], says.lead, says.missing)


#: Avisos sin fecha que se toleran en el listado de la DHN. El listado completo (585 avisos desde 2015, leído el
#: 21-11-2026) trae 7 avisos de viento antiguos (2015–2023, N° 04, 05, 07, 11, 12, 19 y 63) que nunca dijeron «Callao, …»
#: ni su vigencia: con ``FeedError`` por cada uno, el feed entero caía (``hazard-feed-down`` a la corrida siguiente y
#: ``degraded-persistent`` a los dos días) y el sitio perdía los 578 avisos con fecha. Un cambio de formato o de idioma
#: llega primero a los avisos nuevos, que son los primeros del listado, o a todos: un aviso sin fecha entre los
#: ``DHN_UNDATED_RECENT`` primeros, o más de 1 de cada ``DHN_UNDATED_SHARE`` avisos sin fecha, sigue siendo un cambio de
#: formato (``tools/drift_sim.py``). Los antiguos sin fecha se omiten (no se pueden ordenar) y se anotan en ``repairs``.
DHN_UNDATED_RECENT = 10
DHN_UNDATED_SHARE = 20


def _dhn_title(chunk: str) -> str:
    tm = re.search(r'class="accordion-title">(.*?)</div>', chunk, re.S)
    return clean_text(tm.group(1), 300) if tm else ""


class _DhnAviso(NamedTuple):
    num: str      # «42-26»; «?» si el título no se reconoce
    kind: str     # oleaje, viento…
    valid: str    # «Válido del 19 al 21 de noviembre del 2026», o nada
    written: str  # el título tal como lo escribió la DHN, si no se reconoce
    lines: list[str]


def _dhn_kind(*where: str) -> str:
    """El tipo de un aviso cuyo título no se reconoce: lo primero que lo diga (la marca entre corchetes, el título o el texto)."""
    return next((m.group().lower() for m in (re.search(r"oleaje|viento", w, re.I) for w in where) if m), "")


def _dhn_heading(title: str) -> tuple[str, str]:
    """(número, tipo) del título de un aviso; vacíos si no se reconoce."""
    head, tag = _DHN_AV_TITLE_RE.search(title), _DHN_AV_TAG_RE.search(title)
    kind = re.sub(r"s$", "", (head and head.group("kind") or tag and tag.group(1) or "").strip().lower())  # «vientos»
    return (re.sub(r"\s+", "", head.group("num")), kind) if head and kind else ("", "")


def _dhn_is_aviso(title: str, chunk: str) -> bool:
    """Un bloque del listado que no es una nota de prensa ni otra cosa de la página. No basta el título: puede traer una errata."""
    looks = "AVISO ESPECIAL" in title.upper() or _DHN_AV_ID_RE.search(chunk) or _DHN_AV_TAG_RE.search(title)
    return bool(looks) and not title.upper().startswith("NOTA DE PRENSA")


def _dhn_aviso_parts(chunk: str) -> Optional[_DhnAviso]:
    """Un bloque del listado de la DHN. None si no es un aviso.

    Un título que no se reconoce (una errata, otra redacción) no lo deja fuera: sale como lo escribió la DHN, con la fecha y
    los niveles de su texto, y el estado del feed lo dice. La DHN no corrige sus erratas: las de 2023 siguen en la página."""
    title = _dhn_title(chunk)
    if not _dhn_is_aviso(title, chunk):
        return None
    content = chunk.split('class="accordion-content">', 1)[-1]
    lines = [x for x in (clean_text(y, 20_000) for y in re.split(r"(?i)<br\s*/?>|</(?:h\d|p|li|div|tr)>", content)) if x]
    valid = _DHN_AV_VALIDO_RE.search(title)
    valid = clean_text(valid.group(1), 120) if valid else ""
    num, kind = _dhn_heading(title)
    if num:
        return _DhnAviso(num, kind, valid, "", lines)
    return _DhnAviso("?", _dhn_kind(title, " ".join(lines)), valid, _DHN_AV_TAG_RE.sub("", title) or "aviso especial", lines)


def _dhn_dice(a: _DhnAviso) -> _DhnDice:
    if "oleaje" in a.kind:
        return _dhn_oleaje(_dhn_levels(a.lines))
    return _dhn_viento(" ".join(a.lines)) if "viento" in a.kind else _DhnDice()


def _dhn_aviso(chunk: str, base_url: str) -> Optional[tuple[Optional[dict], str, str]]:
    """(aviso, número, muestra) de un bloque del listado de la DHN. El aviso es None si no tiene una fecha legible (la muestra
    dice qué se leyó en su lugar); con aviso, la muestra dice qué no se pudo leer de él. None si el bloque no es un aviso."""
    a = _dhn_aviso_parts(chunk)
    if a is None:
        return None
    body_txt = " ".join(a.lines)
    im = _DHN_AV_ISSUED_RE.search(body_txt)
    when = _dhn_aviso_when(im, _DHN_AV_VALID_RE.search(a.valid))
    if when is None:
        return None, a.num, (im.group(0) if im else a.valid or body_txt[:60])[:80]
    says = _dhn_dice(a)
    item = _dhn_aviso_item(chunk, base_url, a, when, says)
    return item, a.num, f"{item['title'][:140]}{f' ({says.missing})' if says.missing else ''}" if a.written or says.missing else ""


def _dhn_aviso_item(chunk: str, base_url: str, a: _DhnAviso, when: datetime, says: _DhnDice) -> dict:
    """El aviso de la DHN ya fechado: título con lo que dice y su vigencia, resumen, enlace y departamentos."""
    period = f"válido {a.valid.split(' ', 1)[1]}" if a.valid.lower().startswith("válido ") else a.valid.lower()
    what = f": {says.what}" if says.what else ""
    title = f"DHN · {a.written}{what}" if a.written else f"DHN · aviso especial de {a.kind} N° {a.num}{what}" + (f" ({period})" if period else "")
    aid = _DHN_AV_ID_RE.search(chunk)
    # 290 letras tiene el más largo de los guardados: con 300, uno algo mayor perdía el final de sus fechas.
    item = {"title": clean_text(title, 500), "link": f"{base_url.split('#')[0]}#{aid.group(1) if aid else a.num}",
            "published": _iso(when), "summary": _dhn_summary(a.lines, says.lead),
            "categories": [a.kind, "aviso especial" if a.written else f"aviso especial {a.num}"]}
    if says.geo:
        item["geo"] = [", ".join(says.geo)]
    return item


def _dhn_undated(undated: list[tuple[int, str, str]], total: int) -> Optional[str]:
    """Nota de los avisos antiguos sin fecha que se omiten (None si no hay); ``FeedError`` si esos avisos
    dicen que la página cambió. ``undated``: (posición en el listado, número, lo que se leyó en su lugar).

    Los avisos se numeran «NN-AA» (42-26) desde mayo de 2025, con alguna excepción hasta noviembre de ese año, y todos dicen
    «Callao, 2 de julio de 2026» o su vigencia; los siete sin fecha son de antes y sin «-AA». Es un cambio de formato (otro
    idioma u otro formato de fecha: ``tools/drift_sim.py``, ``months-en``) si no tiene fecha un aviso «NN-AA», uno de los
    ``DHN_UNDATED_RECENT`` primeros del listado (va del más nuevo al más viejo) o más de 1 de cada ``DHN_UNDATED_SHARE``."""
    if not undated:
        return None
    current = [u for u in undated if "-" in u[1]]
    pos, num, sample = (current or undated)[0]
    if current or pos < DHN_UNDATED_RECENT or len(undated) * DHN_UNDATED_SHARE > total:
        raise FeedError(f"el aviso especial N° {num} (el {pos + 1}.° del listado) no tiene una fecha que se pueda leer "
                        f"(«{sample}»; {len(undated)} de {total} avisos sin fecha)")
    return f"{len(undated)} avisos especiales antiguos sin fecha legible omitidos (N° {', '.join(n for _, n, _ in undated[:8])})"


def parse_dhn_avisos(body: bytes, base_url: str = "https://www.dhn.mil.pe/portal/avisos-especiales") -> Parsed:
    """Avisos especiales de la DHN: oleaje anómalo y vientos en el litoral y el mar peruano."""
    text = text_of(body)
    if "avisos-especiales" not in text or "AVISO ESPECIAL" not in text.upper():
        raise FeedError("no es el listado de avisos especiales de la DHN")
    items, undated, unread, total = [], [], [], 0
    for chunk in re.split(r'<[^<>]*class="position-relative"', text)[1:]:
        got = _dhn_aviso(chunk, base_url)
        if got is None:
            continue
        item, num, sample = got
        if item is None:
            undated.append((total, num, sample))
        else:
            items.append(item)
            if sample and total < DHN_UNDATED_RECENT:  # de los antiguos, 21 no traen la lista de tramos
                unread.append(sample)
        total += 1
    note = _dhn_undated(undated, total)
    if not items:
        raise FeedError("el listado de la DHN no tiene avisos especiales con el formato esperado")
    out = _finish(Parsed("dhn-avisos-html", items, unread=unread))
    if note:
        out.repairs.append(note)
    return out


# --- PTWC: mensaje de texto (WEPA40) ------------------------------------------------

_PTWC_ISSUED_RE = re.compile(r"^[ \t]*(\d{4}) UTC \w{3} (\w{3}) (\d{1,2}) (\d{4})[ \t]*$", re.M)
_PTWC_PARAM_RE = re.compile(r"\*\s+(MAGNITUDE|ORIGIN TIME|COORDINATES|DEPTH|LOCATION)\s+(.+)")
_PTWC_SECTIONS = {k: re.compile(rf"^{k}\b[^\n]*\n-+\n(?P<txt>.*?)(?:\n[A-Z][A-Z .]+\n-+\n|\Z)", re.S | re.M)
                  for k in ("EVALUATION", "TSUNAMI THREAT FORECAST")}
#: El título de cada sección va sobre una línea de guiones.
_PTWC_HEAD_RE = re.compile(r"^(\S[^\n]*)\n-{5,}$", re.M)
_PTWC_HEADS = {"PRELIMINARY EARTHQUAKE PARAMETERS", "PRELIMINARY EARTHQUAKE PARAMETERS - FROM JMA", "PRELIMINARY VOLCANO PARAMETERS", "EVALUATION", "TSUNAMI THREAT FORECAST", "TSUNAMI THREAT FORECAST...UPDATED",
               "RECOMMENDED ACTIONS", "ESTIMATED TIMES OF ARRIVAL", "REVISED ESTIMATED TIMES OF ARRIVAL", "POTENTIAL IMPACTS", "TSUNAMI OBSERVATIONS",
               "NEXT UPDATE AND ADDITIONAL INFORMATION"}
#: Nota de un mensaje del PTWC que es un simulacro: sin entradas a propósito (``news._read_feed`` no lo da por vacío).
PTWC_EXERCISE = "el último mensaje del PTWC es un simulacro: no hay mensajes vigentes"
_MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


_PTWC_TEST_RE = re.compile(r"\bTHIS IS A TEST\b|FOR TEST PURPOSES ONLY|\bDUMMY MESSAGE\b|^\s*TEST\.\.\.", re.M)


def _ptwc_issued(text: str) -> Optional[str]:
    """Fecha y hora de emisión del mensaje del PTWC (línea «0712 UTC TUE NOV 17 2026»), en ISO; ``None`` si no está."""
    iss = _PTWC_ISSUED_RE.search(text)
    if not (iss and iss.group(2) in _MON):
        return None
    return _iso(datetime(int(iss.group(4)), _MON[iss.group(2)], int(iss.group(3)),
                         int(iss.group(1)[:2]), int(iss.group(1)[2:]), tzinfo=timezone.utc))


def _ptwc_head(text: str) -> str:
    """El titular del mensaje: «PTWC FINAL TSUNAMI THREAT MESSAGE»."""
    m = re.search(r"\.\.\.(PTWC [^.]+?)\.\.\.", text)
    return m[1] if m else ""


def _ptwc_section(text: str, name: str) -> str:
    m = _PTWC_SECTIONS[name].search(text)
    return m["txt"] if m else ""


def _ptwc_other_sections(text: str) -> str:
    """El mensaje sin su evaluación ni su pronóstico."""
    for section in [_ptwc_section(text, name) for name in _PTWC_SECTIONS]:
        text = text.replace(section, "\n") if section else text
    return text


def _ptwc_known_sections(text: str) -> bool:
    """Si trae la evaluación y el pronóstico, y ninguna sección que no sea de las que se conocen: 352 de los 356 mensajes reales."""
    return all(_ptwc_section(text, k).strip() for k in _PTWC_SECTIONS) and set(_PTWC_HEAD_RE.findall(text)) <= _PTWC_HEADS


def _ptwc_body(text: str, params: dict, head: str) -> str:
    """De qué sismo es el mensaje, si nombra al Perú y qué dice de la amenaza. Con la hora del sismo, el mensaje final
    termina los anteriores (``sourcefeed.end_replaced_bulletins``)."""
    forecast = _ptwc_section(text, "TSUNAMI THREAT FORECAST")
    cut = f" {tsunami.PTWC_CORTADO}" if truncated(text.encode(), "ptwc-text") else ""
    says = tsunami.ptwc_mensaje(head, _ptwc_section(text, "EVALUATION"), forecast, _ptwc_other_sections(text))
    if cut or not _ptwc_known_sections(text):  # lo que falta, o lo que no se mira, puede ser la amenaza para el Perú
        says = "threat" if says in ("threat", "low") else None
    origin = f" Sismo de las {params['ORIGIN TIME']}." if params.get("ORIGIN TIME") else ""
    peru = " Menciona al Perú." if re.search(r"\bPERU\b", text) else ""
    return f"{origin}{peru}{cut} {tsunami.PTWC_DICE[says]} " + re.sub(r"\s+", " ", forecast).strip(" *")


def parse_ptwc_text(body: bytes, base_url: str = "") -> Parsed:
    """Último mensaje del Centro de Alerta de Tsunamis del Pacífico (el filtro de relevancia
    deja solo los que nombran al Perú, como con su feed Atom)."""
    # Sin espacios al final de las líneas: «---- \n» cortaba la sección de la amenaza y el resumen la perdía.
    text = "\n".join(l.rstrip() for l in text_of(body).replace("\r", "").split("\n"))
    if "TSUNAMI" not in text or "PACIFIC TSUNAMI WARNING CENTER" not in text:
        raise FeedError("no es un mensaje del PTWC")
    if _PTWC_TEST_RE.search("\n".join(text.splitlines()[:15])):
        # Simulacro (PACWAVE26, noviembre de 2026: «TEST... DUMMY MESSAGE FOR PACWAVE26 EXERCISE... THIS IS A TEST»):
        # no es un aviso. Sin entradas, como una capa de avisos vacía: el último mensaje puede seguir siendo el del
        # simulacro semanas (no hay otro mensaje hasta el próximo sismo), y eso no es un feed vaciado.
        return Parsed("ptwc-text", [], [PTWC_EXERCISE])
    params = {k: v.strip() for k, v in _PTWC_PARAM_RE.findall(text)}
    num = re.search(r"TSUNAMI MESSAGE NUMBER\s+(\d+)", text)
    head = _ptwc_head(text)
    published = _ptwc_issued(text)
    title = (f"PTWC · sismo de magnitud {params.get('MAGNITUDE', '?')} en {params.get('LOCATION', '?').title()}: "
             f"{(head or 'mensaje de tsunami').lower()}")
    items = [{"title": clean_text(title, 300), "link": f"{base_url}#{(published or '')[:16]}-{num.group(1) if num else ''}",
              "published": published,
              "summary": clean_summary(f"Mensaje N° {num.group(1) if num else '?'} del PTWC, en inglés y dirigido a las "
                                       f"autoridades nacionales.{_ptwc_body(text, params, head)}"),
              "categories": ["tsunami"]}]
    return Parsed("ptwc-text", items)


# --- IGP CENVUL: boletines y alertas vulcanológicas --------------------------------

_CARD_FIELD_RE = re.compile(r'<span[^>]*>\s*(?P<k>[^<:]+?)\s*:\s*</span>\s*(?P<v>[^<]+)<', re.S)
_ALERT_COLOR_RE = re.compile(r'<span[^>]*>\s*Alerta\s*:\s*</span>.*?<span>\s*(Verde|Amarillo|Naranja|Rojo)\s*</span>', re.S)


def _cards(text: str) -> list[str]:
    """Las tarjetas de la vista de teléfono (la tabla de escritorio repite los mismos datos)."""
    start = text.find('class="block sm:hidden"')
    if start < 0:
        return []
    seg = text[start:text.find('class="hidden sm:block"', start) if 'class="hidden sm:block"' in text[start:] else None]
    return re.split(r"<!--\[--> # \d+<!--\]-->", seg)[1:]


#: El CENVUL (Nuxt) escribe las fechas con el idioma de la instancia que atiende la petición, no con el que se le pide
#: (``Accept-Language`` no cambia nada): la misma página llega, al azar, como «Monday, November 16, 2026 · 11:54:00 AM»
#: o como «lunes, 16 de noviembre de 2026 · 11:54:00 a. m.» (copias de data-archive del 21-10 al 21-11-2026, dos
#: variantes cada día). Hay que leer las dos: con solo la inglesa, la mitad de las lecturas salía sin fechas.
_ES_MONTHS = {m: i for i, m in enumerate(("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                          "septiembre", "octubre", "noviembre", "diciembre"), 1)} | {"setiembre": 9}
_ES_DATE_RE = re.compile(r"^(?:[a-záéíóúñ]+,\s*)?(\d{1,2})\s+de\s+([a-z]+)\s+(?:de|del)\s+(\d{4})$", re.I)
_HM_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(?:(a|p)\.?\s*m\.?)?$", re.I)


def _card_date(s: str, hm: str = "") -> Optional[str]:
    """Fecha (y hora) de una tarjeta del CENVUL, en inglés o en castellano; ``None`` si no se reconoce."""
    s = re.sub(r"\s+", " ", (s or "").replace("\u00a0", " ").replace("\u202f", " ")).strip()
    if not s:
        return None
    en = _EN_DATE_RE.match(s)
    es = None if en else _ES_DATE_RE.match(s)
    if en:
        month, day, year = _EN_MONTHS.get(en.group(1).lower()), en.group(2), en.group(3)
    elif es:
        month, day, year = _ES_MONTHS.get(es.group(2).lower()), es.group(1), es.group(3)
    else:
        return None
    if not month:
        return None
    try:
        d = datetime(int(year), month, int(day))
    except ValueError:
        return None
    hms = _card_time(hm)
    if hms:
        h, mi, sec = hms
        return _iso(d.replace(hour=h, minute=mi, second=sec, tzinfo=LIMA))
    return _iso(d.replace(hour=12, tzinfo=LIMA))  # sin hora: mediodía de Lima, para que la fecha no cambie al pasar a UTC


def _card_time(hm: str) -> Optional[tuple[int, int, int]]:
    """Hora (h, min, s) de una tarjeta del CENVUL, de 24 o de 12 horas; ``None`` si no hay o no es válida."""
    t = _HM_RE.match(re.sub(r"\s+", " ", (hm or "").replace("\u00a0", " ").replace("\u202f", " ")).strip())
    if not t:
        return None
    h, mi, sec = int(t.group(1)), int(t.group(2)), int(t.group(3) or 0)
    if t.group(4):  # 12 h: «AM»/«PM» o «a. m.»/«p. m.»
        h = h % 12 + (12 if t.group(4).lower() == "p" else 0)
    return (h, mi, sec) if h < 24 and mi < 60 and sec < 60 else None


#: Dónde está cada volcán que vigila el IGP, para ubicar sus boletines y alertas.
VOLCANOES = {
    "sabancaya": "la provincia de Caylloma (Arequipa)", "ampato": "la provincia de Caylloma (Arequipa)",
    "misti": "la provincia de Arequipa (Arequipa)", "chachani": "la provincia de Arequipa (Arequipa)",
    # El Coropuna y el Sara Sara están en el límite de dos provincias (IGP); el Auquihuato, en Paucar del Sara Sara.
    "coropuna": "las provincias de Castilla y Condesuyos (Arequipa)",
    "ubinas": "la provincia de General Sánchez Cerro (Moquegua)",
    "huaynaputina": "la provincia de General Sánchez Cerro (Moquegua)", "ticsani": "la provincia de Mariscal Nieto (Moquegua)",
    "tutupaca": "la provincia de Candarave (Tacna)", "yucamane": "la provincia de Candarave (Tacna)",
    "casiri": "el departamento de Tacna", "purupuruni": "el departamento de Tacna",
    "sara sara": "las provincias de Parinacochas y Paucar del Sara Sara (Ayacucho)",
    "auquihuato": "la provincia de Paucar del Sara Sara (Ayacucho)",
    "quimsachata": "la provincia de Canchis (Cusco)",
}


#: Cumbre de cada volcán (lat, lon) según el catálogo Volcanoes of the World del Smithsonian (GVP, 2026), con su
#: número; el Ampato no tiene entrada propia y comparte la del Sabancaya (su complejo, a unos 6 km).
VOLCANO_POINTS = {
    "sabancaya": (-15.787, -71.857, 354006), "ampato": (-15.787, -71.857, 354006),
    "misti": (-16.2991, -71.4056, 354010), "chachani": (-16.1792, -71.5292, 354007),
    "coropuna": (-15.52, -72.65, 354003), "ubinas": (-16.345, -70.8972, 354020),
    "huaynaputina": (-16.6144, -70.8542, 354030), "ticsani": (-16.7586, -70.5981, 354031),
    "tutupaca": (-17.026, -70.372, 354040), "yucamane": (-17.184, -70.196, 354050),
    "casiri": (-17.4852, -69.7886, 354060), "purupuruni": (-17.2587, -69.8216, 354804),
    "sara sara": (-15.3299, -73.4456, 354002), "auquihuato": (-15.0726, -73.1914, 354001),
    "quimsachata": (-14.131, -71.363, 354000),
}


def _volcano_key(name: str) -> str:
    key = re.sub(r"\s+", " ", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()).strip()
    return key.removeprefix("el ").removesuffix(" volcano")


def _volcano_place(name: str) -> str:
    where = VOLCANOES.get(_volcano_key(name))
    return f" El volcán {name} está en {where}." if where else ""


def _volcano_points(name: str) -> dict:
    pt = VOLCANO_POINTS.get(_volcano_key(name))
    if not pt:
        return {}
    return {"points": [{"name": f"Volcán {name}", "lat": pt[0], "lon": pt[1], "kind": "volcan",
                        "source": f"https://volcano.si.edu/volcano.cfm?vn={pt[2]}"}]}


def _slug(*parts: str) -> str:
    """Fragmento de enlace estable con las partes dadas: minúsculas, lo que no es letra o cifra ASCII → «-»."""
    return re.sub(r"[^a-z0-9]+", "-", " ".join(parts).lower()).strip("-")


def parse_cenvul(body: bytes, base_url: str) -> Parsed:
    text = text_of(body)
    if "CENVUL" not in text:
        raise FeedError("no es una página del CENVUL")
    alerts = "alertas-vulcanologicas" in base_url
    items, green, cards = [], 0, _cards(text)
    dated = undated = 0  # tarjetas con «Fecha de publicación», leída o no
    for card in cards:
        f = {k.strip().lower(): html.unescape(v).strip() for k, v in _CARD_FIELD_RE.findall(card)}
        volcano = f.get("volcán") or f.get("volcan")
        if not volcano:
            continue
        raw_date = f.get("fecha de publicación", "")
        when = _card_date(raw_date, f.get("hora de publicación", "") if alerts else "")
        if raw_date:
            dated, undated = dated + bool(when), undated + (not when)
        if alerts:
            kind = f.get("tipo de alerta", "")
            what = {"cenizas": "dispersión de cenizas", "lahares": "descenso de lahares"}.get(kind.lower(), kind.lower())
            items.append({"title": clean_text(f"Volcán {volcano}: alerta por {what} (IGP)", 300),
                          "link": f"{base_url}#{_slug(volcano, kind, when or '')}",
                          "published": when,
                          "summary": f"Alerta vulcanológica del CENVUL por {what} del volcán {volcano}." + _volcano_place(volcano),
                          "categories": ["volcan", kind], **_volcano_points(volcano)})
        else:
            code = f.get("código", "")
            color = _ALERT_COLOR_RE.search(card)
            level = color.group(1) if color else ""
            if level == "Verde":
                green += 1  # actividad normal: no es una alerta
                continue
            items.append({"title": clean_text(f"Volcán {volcano}: boletín {code}" + (f", alerta {level.lower()}" if level else ""), 300),
                          "link": f"{base_url}#{re.sub(r'[^A-Za-z0-9]+', '-', code).strip('-')}",
                          "published": when,
                          "summary": f"Boletín vulcanológico del CENVUL (IGP) sobre el volcán {volcano}"
                                     + (f". Nivel de alerta: {level.lower()}." if level else ".") + _volcano_place(volcano),
                          "categories": ["volcan", level], **_volcano_points(volcano)})
    if not cards:
        raise FeedError("la página del CENVUL no tiene tarjetas con el formato esperado")
    if undated and not dated:
        # Otra forma de escribir la fecha: sin fechas, las alertas se fundían en una por volcán y el feed parecía
        # «sin entradas con fecha» (un aviso informativo que nadie lee). Es un cambio de formato: se dice como tal.
        sample = next(iter(re.findall(r"Fecha de publicaci[oó]n\s*:\s*</span>\s*([^<]{1,60})", text)), "")
        raise FeedError(f"el CENVUL escribe las fechas de otra forma ({html.unescape(sample).strip()!r})")
    out = _finish(Parsed("cenvul-html", items))
    if undated:
        out.repairs.append(f"{undated} tarjetas con una fecha que no se pudo leer")
    if green:
        out.repairs.append(f"{green} boletines de volcanes en alerta verde omitidos")
    return out


# --- Telegram: vista pública de un canal (t.me/s/<canal>) -------------------------

_TG_MSG_RE = re.compile(r'data-post="(?P<post>[\w]+/\d+)"(?P<body>.*?)(?=data-post="|\Z)', re.S)
_TG_TEXT_RE = re.compile(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(?P<t>.*?)</div>', re.S)
_TG_TIME_RE = re.compile(r'<time datetime="([^"]+)"')
_TG_LINK_RE = re.compile(r'href="(https?://(?!t\.me/)[^"]+)"')
_HASHTAG_RE = re.compile(r"#[\wÁÉÍÓÚÑáéíóúñ]+")


#: Etiquetas con que el SENAMHI marca sus mensajes: avisos, lo que ocurre ahora y notas de prensa.
TG_KINDS = {"aviso": "Aviso del SENAMHI", "ahora": "SENAMHI, en este momento"}


def _tg_more(url: str) -> str:
    """El enlace del mensaje, dicho en palabras: una URL larga no cabe en la pantalla de un teléfono
    (el mensaje en Telegram, enlazado, la tiene)."""
    m = re.search(r"senamhi\.gob\.pe/.*?avisos-(meteorologicos|hidrologicos|incendios-forestales)/(\d+)", url)
    if m:
        return f"Detalle en el sitio del SENAMHI (aviso {m.group(1).replace('-', ' ').replace('logicos', 'lógico')} {m.group(2)})."
    host = re.sub(r"^www\.", "", re.sub(r"^https?://([^/]+).*$", r"\1", url))
    return f"Más información en {host}."


def parse_telegram(body: bytes, base_url: str = "") -> Parsed:
    """Vista pública del canal. Los avisos («#Aviso») y los reportes en curso («#Ahora») llevan
    un titular que los distingue (``TG_KINDS``); las notas de prensa, su propio titular."""
    text = text_of(body)
    if "tgme_widget_message" not in text:
        raise FeedError("no es la vista pública de un canal de Telegram")
    items = []
    for m in _TG_MSG_RE.finditer(text):
        tm = _TG_TEXT_RE.search(m.group("body"))
        if not tm:
            continue  # foto o video sin texto
        raw = re.sub(r"<i class=\"emoji\"[^>]*>.*?</i>", " ", tm.group("t"), flags=re.S)
        raw = re.sub(r"<br\s*/?>", "\n", raw)
        lines = [re.sub(r"https?://\S+", "", _HASHTAG_RE.sub(" ", clean_text(x, 2000))).strip(" |·-–—•\t")
                 for x in raw.split("\n")]
        lines = [x for x in lines if x]
        tags = [t[1:] for t in _HASHTAG_RE.findall(clean_text(raw, 4000))]
        if not lines:
            continue
        body_txt = re.sub(r"\s+", " ", " ".join(lines)).strip()
        first = re.split(r"(?<=[.!?])\s", lines[0], maxsplit=1)[0]
        kind = next((TG_KINDS[t.lower()] for t in tags if t.lower() in TG_KINDS), "")
        title = f"{kind}: {first[:1].lower() + first[1:]}" if kind else first
        links = [u for u in _TG_LINK_RE.findall(tm.group("t")) if "telegram.org" not in u]
        when = _TG_TIME_RE.search(m.group("body"))
        rest = body_txt[len(first):].strip() if body_txt.startswith(first) else body_txt
        rest = " ".join(dict.fromkeys(re.split(r"(?<=[.!?])\s+", rest)))  # el canal a veces repite el consejo
        if rest and not rest.endswith((".", "!", "?")):
            rest += "."
        items.append({"title": clean_text(title, 300), "link": f"https://t.me/{m.group('post')}",
                      "published": _iso(datetime.fromisoformat(when.group(1))) if when else None,
                      "summary": clean_summary(rest or body_txt, tail=_tg_more(links[0]) if links else ""),
                      "categories": tags[:12]})
    if not items:
        raise FeedError("el canal de Telegram no tiene mensajes con texto")
    p = _finish(Parsed("telegram-html", items))
    p.items.sort(key=lambda i: i["published"] or "", reverse=True)
    return p


# --- ArcGIS (GEOSINPAD del INDECI): copia de los avisos del SENAMHI -----------------
# Las capas guardan solo los avisos vigentes y se sobrescriben cada día. Cada aviso
# enlaza a la consulta en vivo de esa capa en formato HTML (legible en el navegador).

_ORA_MONTHS = {"ENE": 1, "JAN": 1, "FEB": 2, "MAR": 3, "ABR": 4, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AGO": 8,
               "AUG": 8, "SET": 9, "SEP": 9, "OCT": 10, "NOV": 11, "DIC": 12, "DEC": 12}


def _day_ms(ms) -> Optional[datetime]:
    """Las fechas de estas capas son días a las 00:00 UTC que representan el día local."""
    if not isinstance(ms, (int, float)):
        return None
    d = datetime.fromtimestamp(ms / 1000, timezone.utc)
    return datetime(d.year, d.month, d.day, 12, tzinfo=LIMA)  # mediodía: la fecha no cambia al pasar a UTC


def _ora_day(s) -> Optional[datetime]:
    """«16-OCT-26» (Oracle, con meses en castellano o en inglés)."""
    m = re.match(r"^\s*(\d{1,2})-([A-Za-z]{3})-(\d{2,4})", str(s or ""))
    if not m or m.group(2).upper() not in _ORA_MONTHS:
        return None
    y = int(m.group(3)) + (2000 if len(m.group(3)) == 2 else 0)
    try:
        return datetime(y, _ORA_MONTHS[m.group(2).upper()], int(m.group(1)), 12, tzinfo=LIMA)
    except ValueError:
        return None


def _dep_name(raw: str) -> str:
    from .geo import department_names

    fold = lambda x: unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower().strip()  # noqa: E731
    names = {fold(n): n for n in department_names().values()}
    raw = re.sub(r"^(?:DEPA|PROV|DIST)\.\s*", "", str(raw or "")).strip()
    return names.get(fold(raw), raw.title())


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " y " + names[-1]


def _river_title(t: str) -> str:
    """«SITUACIÓN ACTUAL DEL NIVEL DEL RÍO AMAZONAS - ESTACIÓN PUERTO ALEGRIA» →
    «situación actual del nivel del río Amazonas, estación Puerto Alegria»."""
    m = re.match(r"^(?P<a>.*?\bR[ÍI]OS?)\s+(?P<rio>.+?)\s*[-–]\s*ESTACI[ÓO]N\s+(?P<est>.+)$", re.sub(r"\s+", " ", t.strip()), re.I)
    if not m:
        return _cap(t).lower()
    return f"{m.group('a').lower()} {_proper(m.group('rio'))}, estación {_proper(m.group('est'))}"


def _server_name(base_url: str) -> str:
    """De qué servidor sale una capa de avisos del SENAMHI, para el resumen del aviso."""
    return "el GeoServer del SENAMHI (IDESEP)" if "/geoserver/" in base_url else "el servidor GEOSINPAD del INDECI"


def _layer_link(base_url: str, where: str) -> str:
    """El enlace del aviso a su capa, filtrada como en la consulta. En ArcGIS, la consulta en HTML; en un GeoServer, el
    mismo pedido WFS con el filtro CQL (los nombres de campo en minúsculas, como los publica el GeoServer)."""
    from urllib.parse import quote

    if "/geoserver/" in base_url:
        from urllib.parse import parse_qs, urlsplit

        q = parse_qs(urlsplit(base_url).query)
        layer = (q.get("typeName") or q.get("typename") or q.get("typeNames") or [""])[0]
        cql = re.sub(r"\b([A-Z_]{3,})\b(?=\s*(?:=|IN\b))", lambda m: m.group(1).lower(), where)
        cql = re.sub(r"DATE '(\d{4}-\d{2}-\d{2})'", r"'\1'", cql)
        root = base_url.split("?")[0]
        return (f"{root}?service=WFS&version=1.0.0&request=GetFeature&typeName={quote(layer)}"
                f"&outputFormat=application/json&cql_filter={quote(cql)}")
    layer = base_url.split("/query")[0].rstrip("/")
    return f"{layer}/query?where={quote(where)}&outFields=*&returnGeometry=false&f=html"


#: Recuadro del Perú (lat0, lon0, lat1, lon1) para descartar coordenadas vacías o fuera del país.
_PERU_BOX = (-18.6, -81.5, 0.2, -68.4)


def _in_peru_box(lat, lon) -> bool:
    return isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and \
        _PERU_BOX[0] <= lat <= _PERU_BOX[2] and _PERU_BOX[1] <= lon <= _PERU_BOX[3]


def _station_point(r: dict) -> Optional[dict]:
    """La estación hidrológica de una fila de la capa del SENAMHI: su punto, el río y la cuenca (la que trae la capa,
    que coincide con la unidad hidrográfica de la ANA en ese punto; ver ``tests/test_lugares.py``)."""
    try:
        lat, lon = float(r.get("LATITUD")), float(r.get("LONGITUD"))
    except (TypeError, ValueError):
        return None
    if not _in_peru_box(lat, lon) or not r.get("NOM_ESTACI"):
        return None
    p = {"name": f"Estación {_proper(str(r['NOM_ESTACI']))}", "lat": round(lat, 4), "lon": round(lon, 4), "kind": "estacion"}
    m = re.search(r"\bR[ÍI]O\s+(.+?)\s*[-–]\s*ESTACI", str(r.get("TITULO") or ""), re.I)
    if m:
        p["river"] = f"río {_proper(m.group(1))}"
    if r.get("COD_CUENCA"):
        p["basin"] = {"code": str(r["COD_CUENCA"]).strip(), "name": str(r.get("NOM_CUENCA") or "").strip()}
    return p


def _range_es(r: str) -> str:
    """«> 97» → «por encima de 97»; «38 - 97» → «entre 38 y 97»."""
    m = re.match(r"^\s*([<>]=?)\s*([\d.,]+)\s*$", r)
    if m:
        return f"{'por encima' if m.group(1).startswith('>') else 'por debajo'} de {m.group(2)}"
    m = re.match(r"^\s*([\d.,]+)\s*(?:-|–|a)\s*([\d.,]+)\s*$", r)
    return f"entre {m.group(1)} y {m.group(2)}" if m else f"en {r}"


#: Recuadro holgado del Perú (lat0, lon0, lat1, lon1) para la geometría de las capas: los polígonos de un aviso pueden
#: asomar al mar o a un país vecino, no estar en otro continente ni en metros.
_PERU_ENVELOPE = (-21.0, -84.0, 2.5, -66.0)


def _xy(c) -> Iterator[tuple[float, float]]:
    """Pares (x, y) de una geometría GeoJSON (``coordinates`` anidadas) o de Esri (``rings``, ``paths``, ``x``/``y``)."""
    if isinstance(c, dict):
        yield from _xy_dict(c)
    elif isinstance(c, list):
        yield from _xy_list(c)


def _xy_dict(c: dict) -> Iterator[tuple[float, float]]:
    """Pares (x, y) de un objeto de geometría: su punto Esri (``x``/``y``) y los de sus listas de coordenadas."""
    if isinstance(c.get("x"), (int, float)) and isinstance(c.get("y"), (int, float)):
        yield float(c["x"]), float(c["y"])
    for k in ("coordinates", "rings", "paths", "points"):
        if k in c:
            yield from _xy(c[k])


def _xy_list(c: list) -> Iterator[tuple[float, float]]:
    """Pares (x, y) de una lista: ella misma si empieza con dos números, si no los de cada elemento."""
    if len(c) >= 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in c[:2]):
        yield float(c[0]), float(c[1])
    else:
        for v in c:
            yield from _xy(v)


def _in_box(box: tuple[float, float, float, float], lat: float, lon: float) -> bool:
    """Si (lat, lon) cae dentro del recuadro ``box`` (lat0, lon0, lat1, lon1), bordes incluidos."""
    return box[0] <= lat <= box[2] and box[1] <= lon <= box[3]


def _geometry_points(feats: list) -> list[tuple[float, float]]:
    """Los puntos (lat, lon) de la geometría de cada elemento de la capa (hasta 200 por elemento)."""
    return [(lat, lon) for f in feats for lon, lat in itertools.islice(_xy((f or {}).get("geometry") or {}), 200)]


def _row_points(rows: list[dict]) -> list[tuple[float, float]]:
    """Los puntos (lat, lon) de las columnas LATITUD/LONGITUD de las filas que las traen numéricas."""
    pts = []
    for r in rows:
        try:
            pts.append((float(r["LATITUD"]), float(r["LONGITUD"])))
        except (KeyError, TypeError, ValueError):
            pass
    return pts


def _arcgis_off_peru(feats: list, rows: list[dict]) -> str:
    """Por qué la geometría de la capa no está en el Perú (otra proyección: la consulta pide ``outSR=4326`` y sin él
    ArcGIS responde en metros; latitud y longitud intercambiadas), o "". Mira la geometría y, en las estaciones, las
    columnas LATITUD/LONGITUD: si menos de la mitad de los puntos cae en el Perú, la capa no se lee (antes los avisos
    salían sin lugar ni polígono: ``tools/drift_sim.py``, mutaciones ``json-scale-x10`` y ``arcgis-web-mercator``)."""
    pts = _geometry_points(feats) + _row_points(rows)
    if not pts:
        return ""
    inside = sum(1 for lat, lon in pts if _in_box(_PERU_ENVELOPE, lat, lon))
    if inside * 2 >= len(pts):
        return ""
    lat, lon = next((p for p in pts if not _in_box(_PERU_ENVELOPE, p[0], p[1])))
    return (f"la geometría de la capa no está en el Perú ({len(pts) - inside} de {len(pts)} puntos fuera; p. ej. "
            f"lat {lat:g}, lon {lon:g}): ¿otra proyección (falta outSR=4326) o latitud y longitud intercambiadas?")


#: Campos de las capas de avisos del GeoServer del SENAMHI (IDESEP, WFS) con el nombre que tienen las mismas capas en
#: GEOSINPAD del INDECI (ArcGIS), que es lo que lee ``parse_arcgis``. Los dos servidores publican el mismo aviso del
#: SENAMHI: IDESEP es el del SENAMHI y responde desde fuera del Perú; GEOSINPAD es la copia del INDECI (sin respuesta
#: desde Actions ni n8n desde el 17-12-2026, incidencias #189 y #196–#199). Una capa que trae un campo con otro nombre
#: no se lee a medias: ``parse_arcgis`` no encuentra los campos de un aviso conocido y falla (``FeedError``).
_WFS_FIELDS = {
    "nivel": "NIVEL", "fecha": "FECHA", "nombdep": "NOMBDEP", "nombprov": "NOMBPROV", "nombdist": "NOMBDIST",
    "descripcion": "DESCRIPCIO", "descripcio": "DESCRIPCIO", "recomendacion": "RECOMENDAC", "recomendac": "RECOMENDAC",
    # Avisos hidrológicos (g_dbphisis:aviso_hidro_pub): una estación por fila.
    "num_aviso": "NUM_AVISO", "id_aviso": "ID_AVISO", "nom_estacion": "NOM_ESTACI", "latitud": "LATITUD",
    "longitud": "LONGITUD", "fecha_hora": "FECHA_HORA", "color_text": "COLOR_TEXT", "titulo": "TITULO",
    "peligro_nivel": "PELIGRO_NI", "recomendacion_nivel": "RECOMENDAC", "nom_departamento": "NOMBDEP",
    "nom_provincia": "NOMBPROV", "nom_distrito": "NOMBDIST", "cod_cuenca": "COD_CUENCA", "nom_cuenca": "NOM_CUENCA",
    # Índice FWI de incendios forestales (g_09_03:09_03_999_03_001_513_0000_00_00, «FWI actual»).
    "intensidad": "INTENSIDAD", "rango": "RANGO",
}
_WFS_DAY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:Z|[+-]\d{2}:?\d{2})?$")


def _wfs_day_ms(v) -> Optional[int]:
    """«2026-12-18Z» (un ``xsd:date`` de GeoServer) → el día a las 00:00 UTC en milisegundos, como las fechas de
    GEOSINPAD (``_day_ms`` las lee como el día local). «2026-12-18T11:00:00Z» (``xsd:dateTime``) → el día en Lima."""
    s = str(v or "").strip()
    m = _WFS_DAY_RE.match(s)
    try:
        if m:
            d = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=timezone.utc)
        else:
            t = datetime.fromisoformat(s.replace("Z", "+00:00"))
            loc = (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(LIMA)
            d = datetime(loc.year, loc.month, loc.day, tzinfo=timezone.utc)
    except ValueError:
        return None
    return int(d.timestamp() * 1000)


def _instant(v: str) -> Optional[datetime]:
    """La hora exacta de «2026-12-18T11:00:00Z» (``xsd:dateTime``); ``None`` si solo trae el día."""
    if "T" not in v:
        return None
    t = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _wfs_row(props: dict) -> dict:
    """Una fila de la capa WFS con los nombres y las fechas de GEOSINPAD; los campos que no tienen par quedan tal cual."""
    out = {}
    for k, v in props.items():
        name = _WFS_FIELDS.get(str(k).lower(), str(k))
        if name in ("FECHA", "FECHA_HORA") and isinstance(v, str):
            ms = _wfs_day_ms(v)
            if ms is None:
                out[name] = v  # ilegible: ``parse_arcgis`` lo trata como una fecha que falta
                continue
            if name == "FECHA_HORA":  # la hora de la medición decide qué aviso de una estación es el último (``rios``)
                out["MEDIDO"] = _instant(v)
            name, v = "FECHA", ms
        out[name] = v
    return out


def layer_days(body: bytes) -> tuple[set, int]:
    """(cuándo empieza el aviso de cada fila de una capa del SENAMHI, según el día que lleva, con ``None`` si no lo dice; cuántas filas
    trae). Mira todas, también las del nivel verde, que no son un aviso: una copia al día puede no traer ninguno."""
    rows = [f.get("attributes") or f.get("properties") or {} for f in _arcgis_features(body) if isinstance(f, dict)]
    return {_day_ms(r.get("FECHA")) for r in rows}, len(rows)


def is_wfs(data) -> bool:
    """Una respuesta GeoJSON de un GeoServer (WFS): trae ``totalFeatures`` o ``numberMatched``, que ArcGIS no da."""
    return isinstance(data, dict) and data.get("type") == "FeatureCollection" and \
        ("totalFeatures" in data or "numberMatched" in data)


def _json_body(body: bytes):
    """El JSON de la respuesta; ``FeedError`` si no lo es (con el mensaje del GeoServer si respondió su XML de error)."""
    try:
        return json.loads(body.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as exc:
        head = body[:300].decode("utf-8", "replace")
        if "ServiceException" in head:
            raise FeedError(f"el GeoServer respondió un error: {clean_text(head, 200)}") from exc
        raise FeedError(f"JSON inválido: {exc}") from exc


def _arcgis_features(body: bytes) -> list:
    """La lista ``features`` de una respuesta de ArcGIS o de un GeoServer (WFS en GeoJSON, con los campos traducidos a
    los de GEOSINPAD); ``FeedError`` si no es JSON, es un error o no la trae. Un GeoServer que no encuentra la capa
    responde un XML ``ServiceExceptionReport``: no es JSON y falla igual."""
    data = _json_body(body)
    if isinstance(data, dict) and data.get("error"):
        err = data["error"]
        raise FeedError(f"ArcGIS respondió con un error: {err.get('code', '')} {err.get('message', '')}".strip())
    feats = (data or {}).get("features") if isinstance(data, dict) else None
    if not isinstance(feats, list):
        raise FeedError("respuesta de ArcGIS sin lista de elementos")
    if is_wfs(data):
        feats = [{**f, "properties": _wfs_row((f or {}).get("properties") or {})} for f in feats]
    return feats


def _geometry(f) -> dict:
    return (f or {}).get("geometry") or {}


def _drawn_departments(by_dep: dict, geoms: list) -> list:
    """Los departamentos que alcanza un nivel de un aviso, de mayor a menor área: donde cubre algún distrito, con la regla que los pinta
    (``zonas.MIN_SHARE``), y los que tienen el 3 % de su área aunque sea en trozos sueltos (Ica, en un aviso de incendios). Solo con el
    3 %, el 30-12-2026 el texto del rojo no nombraba a La Libertad, y el mapa la pintaba de rojo."""
    from .zonas import district_levels

    total = sum(by_dep.values())
    reached = {code[:2] for code in district_levels((1, g) for g in geoms)} | {c for c, a in by_dep.items() if a / (total or 1) >= 0.03}
    return sorted(reached, key=lambda c: (-by_dep.get(c, 0.0), c))


#: Vocabularios de los campos de nivel de las capas del SENAMHI (las claves de ``severity.SCALES``).
_UMBRAL_WORDS = ("amarillo", "naranja", "rojo")
_FWI_WORDS = ("bajo", "moderado", "alto", "muy alto", "extremo")


def _canon_nivel(raw: str) -> str:
    """«Nivel IV», «NIVEL 4», «nivel: 4» → «Nivel 4»; un valor fuera de la escala, tal cual (``severity`` no lo lee y la
    publicación avisa). El enlace de la capa sigue usando el valor de la fuente: su filtro debe coincidir."""
    n = level_number(raw)
    return f"Nivel {n}" if n else raw


def _value_filter(field: str, raws) -> str:
    """El filtro de la capa con los valores tal como los escribe la fuente (dos grafías del mismo nivel: ``IN``)."""
    vals = sorted({str(v).replace("'", "''") for v in raws})
    return f"{field}='{vals[0]}'" if len(vals) == 1 else f"{field} IN ({', '.join(repr(v) for v in vals)})"


def _canon_word(raw: str, vocab: tuple) -> str:
    """«EXTREMA», «Muy Alta», «amarrillo» → la palabra de la escala; un valor desconocido, tal cual."""
    hit = lookup(raw, vocab, fuzzy=False)  # la errata se lee en ``severity``, que la marca; aquí no se corrige
    return hit.key if hit else raw


def _measured(row: dict):
    """Cuándo se midió el río: con la hora en la capa del SENAMHI; GEOSINPAD da solo el día."""
    return row.get("MEDIDO") or _ora_day(row.get("FECHA_HORA")) or _day_ms(row.get("FECHA"))


def parse_arcgis(body: bytes, base_url: str) -> Parsed:
    feats = _arcgis_features(body)
    rows = [(f or {}).get("attributes") or (f or {}).get("properties") or {} for f in feats]
    if not rows:
        return Parsed("arcgis-json", [], ["la capa no tiene avisos vigentes"])
    off = _arcgis_off_peru(feats, rows)
    if off:
        raise FeedError(off)
    keys = set().union(*rows)
    items: list[dict] = []
    if "NUM_AVISO" in keys:  # avisos hidrológicos: una estación por fila
        kind = "hidrologico"
        by_num: dict = {}
        for r in rows:
            by_num.setdefault(r.get("NUM_AVISO"), []).append(r)
        for num, rs in by_num.items():
            r0 = rs[0]
            when = _measured(r0)
            color = _canon_word(str(r0.get("COLOR_TEXT") or "").strip(), _UMBRAL_WORDS).lower()
            where = [f"distrito de {_proper(str(r.get('NOMBDIST') or ''))}, provincia de {_proper(str(r.get('NOMBPROV') or ''))}, "
                     f"departamento de {_dep_name(r.get('NOMBDEP'))}" for r in rs if r.get("NOMBDEP")]
            places = sorted({f"{_proper(str(r.get('NOM_ESTACI') or ''))} ({w})" for r, w in zip([r for r in rs if r.get("NOMBDEP")], where)})
            facts = [f"Estación {'; '.join(places)}." if places else "",
                     clean_summary(str(r0.get("PELIGRO_NI") or ""), 300), clean_summary(str(r0.get("RECOMENDAC") or ""), 300)]
            points = [p for p in (_station_point(r) for r in rs) if p]
            items.append({"title": clean_text(f"SENAMHI · aviso hidrológico N° {num}"
                                              + (f" (nivel {color})" if color else "")
                                              + f": {_river_title(str(r0.get('TITULO') or 'situación de los ríos'))}", 300),
                          "link": _layer_link(base_url, f"NUM_AVISO={int(num)}" if str(num).isdigit() else f"NUM_AVISO='{num}'"),
                          "published": _iso(when) if when else None,
                          "summary": clean_summary(" ".join(x for x in facts if x)),
                          "categories": [f"aviso hidrológico {num}"], "geo": list(dict.fromkeys(where)),
                          **({"points": points} if points else {})})
    elif "NIVEL" in keys and "NOMBDEP" in keys:  # activación de quebradas: cuántas por distrito (o por departamento)
        kind = "quebradas"
        # Cada polígono de la capa es una quebrada (unas decenas de hectáreas), no un distrito: la consulta las cuenta
        # por nivel, fecha y distrito. Una respuesta sin NOMBDIST (la consulta vieja) solo dice cuántas por departamento.
        from .geo import gazetteer

        gz = gazetteer()
        groups: dict = {}
        for r in rows:
            g = groups.setdefault((r.get("FECHA"), _canon_nivel(str(r.get("NIVEL")))), {"deps": {}, "dists": {}, "raw": set()})
            g["raw"].add(r.get("NIVEL"))
            dep = _dep_name(r.get("NOMBDEP"))
            n = int(r.get("N") or r.get("n") or 1)
            g["deps"][dep] = g["deps"].get(dep, 0) + n
            if r.get("NOMBDIST"):
                code = gz.from_admin(_proper(str(r.get("NOMBDIST") or "")), _proper(str(r.get("NOMBPROV") or "")), dep)
                if code and len(code) == 6:
                    g["dists"][code] = g["dists"].get(code, 0) + n
        for (fecha, nivel), g in sorted(groups.items(), key=lambda kv: (kv[0][0] or 0, str(kv[0][1])), reverse=True):
            when = _day_ms(fecha)
            per = sorted(g["deps"].items(), key=lambda x: (-x[1], x[0]))
            total = sum(n for _, n in per)
            deps = [d for d, _ in per]
            dists = sorted(g["dists"].items(), key=lambda x: (-x[1], x[0]))
            where = _value_filter("NIVEL", g["raw"]) + (f" AND FECHA=DATE '{when.date().isoformat()}'" if when else "")
            in_dists = f" en {len(dists)} distrito{'s' if len(dists) != 1 else ''}" if dists else ""
            top = ", ".join(f"{gz.label(c)['name']} ({gz.label(c[:2])['name']}) {n}" for c, n in dists[:8])
            shown = nivel
            items.append({"title": clean_text(f"SENAMHI · aviso de activación de quebradas por lluvias, {shown.lower()}: "
                                              f"{total} quebrada{'s' if total != 1 else ''}{in_dists} de {_join(deps[:6])}"
                                              + (f" y {len(deps) - 6} departamentos más" if len(deps) > 6 else ""), 300),
                          "link": _layer_link(base_url, where), "published": _iso(when) if when else None,
                          "summary": clean_summary("Quebradas con probable activación en las próximas 24 horas, según el SENAMHI, "
                                                   "por departamento: " + ", ".join(f"{d} ({n})" for d, n in per) + "."
                                                   + (f" Distritos con más quebradas: {top}." if top else "")),
                          "categories": ["huaico", shown], "geo": [", ".join(f"departamento de {d}" for d in deps)],
                          **({"areas": [{"code": c, "name": gz.label(c)["name"], "n": n} for c, n in dists]} if dists else {})})
    elif "INTENSIDAD" in keys and "RANGO" in keys:  # peligro de incendios forestales (FWI): polígonos sin lugares
        kind = "fwi"
        from .geo import department_names
        from .geopoly import cap_rings, polygon_departments, shape_rings

        names = department_names()
        groups, shapes, raws, geoms = {}, {}, {}, {}
        for f in feats:
            r = (f or {}).get("properties") or (f or {}).get("attributes") or {}
            raw = str(r.get("INTENSIDAD") or "").strip()
            k = (r.get("FECHA"), _canon_word(raw, _FWI_WORDS).upper(), str(r.get("RANGO") or "").strip())
            raws.setdefault(k, set()).add(raw)
            g = groups.setdefault(k, {})
            for code, area in polygon_departments(_geometry(f)).items():
                g[code] = g.get(code, 0.0) + area
            geoms.setdefault(k, []).append(_geometry(f))
            shapes.setdefault(k, []).extend(shape_rings(_geometry(f)))
        for (fecha, intensidad, rango), by_dep in sorted(groups.items(), key=lambda kv: (kv[0][0] or 0, kv[0][1]), reverse=True):
            rings = cap_rings(shapes.get((fecha, intensidad, rango)) or [])
            codes = _drawn_departments(by_dep, geoms[(fecha, intensidad, rango)])
            when = _day_ms(fecha)
            deps = [names.get(c, c) for c in codes]
            canon = intensidad
            level = canon.lower() or "sin nivel"
            items.append({"title": clean_text(f"SENAMHI · peligro {level} de incendios forestales (índice FWI {rango})"
                                              + (f": {_join(deps[:6])}" if deps else "")
                                              + (f" y {len(deps) - 6} departamentos más" if len(deps) > 6 else ""), 300),
                          "link": _layer_link(base_url, _value_filter("INTENSIDAD", raws[(fecha, intensidad, rango)])
                                              + (f" AND FECHA=DATE '{when.date().isoformat()}'" if when else "")),
                          "published": _iso(when) if when else None,
                          "summary": clean_summary(f"Zonas donde el índice meteorológico de peligro de incendios forestales (FWI) "
                                                   f"está {_range_es(rango)}, nivel {level}, según el aviso de 24 horas del SENAMHI. "
                                                   + (f"Departamentos, de mayor a menor área: {', '.join(deps)}. " if deps else "")
                                                   + "No es un incendio: son condiciones en que un fuego se inicia y propaga con facilidad."),
                          "categories": ["incendio", "FWI", canon],
                          "ubigeo": codes, "geo": [", ".join(f"departamento de {d}" for d in deps)] if deps else [],
                          **({"shapes": [{"rings": rings}]} if rings else {})})
    elif "NIVEL" in keys and "NOMBDEP" not in keys:  # avisos de precipitaciones de 24 horas: polígonos por nivel
        kind = "lluvias"
        from .geo import department_names
        from .geopoly import cap_rings, polygon_departments, shape_rings

        names = department_names()
        groups, shapes, raws, geoms = {}, {}, {}, {}
        for f in feats:
            r = (f or {}).get("properties") or (f or {}).get("attributes") or {}
            raw = str(r.get("NIVEL") or "").strip()
            nivel = _canon_nivel(raw)
            if level_number(raw) == 1:
                continue  # el nivel 1 (verde) no es un aviso («Nivel 1», «Nivel I», «NIVEL 1»)
            # «Nivel IV» o «NIVEL 4» se publican como «Nivel 4» (``_canon_nivel``). Un valor fuera de la escala
            # («Nivel 5») se publica tal cual: ``severity`` no lo lee y la publicación avisa (``alert-level-unread``).
            # Antes se descartaba como si fuera el nivel 1 y la capa entera desaparecía sin aviso.
            g = groups.setdefault((r.get("FECHA"), nivel), {})
            raws.setdefault((r.get("FECHA"), nivel), set()).add(raw)
            geoms.setdefault((r.get("FECHA"), nivel), []).append(_geometry(f))
            shapes.setdefault((r.get("FECHA"), nivel), []).extend(shape_rings(_geometry(f)))
            # Un polígono cubre a veces varios departamentos: su área se reparte con una grilla.
            for code, area in polygon_departments(_geometry(f), sample=True).items():
                g[code] = g.get(code, 0.0) + area
        for (fecha, nivel), by_dep in sorted(groups.items(), key=lambda kv: (kv[0][0] or 0, kv[0][1]), reverse=True):
            codes = _drawn_departments(by_dep, geoms[(fecha, nivel)])
            when = _day_ms(fecha)
            deps = [names.get(c, c) for c in codes]
            more = len(deps) - 6
            named = _join(deps) if more <= 0 else f"{', '.join(deps[:6])} y {more} departamento{'s' if more > 1 else ''} más"
            shown = nivel
            items.append({"title": clean_text(f"SENAMHI · aviso de precipitaciones para 24 horas, {shown.lower()}"
                                              + (f": {named}" if deps else ""), 300),
                          "link": _layer_link(base_url, _value_filter("NIVEL", raws[(fecha, nivel)])
                                              + (f" AND FECHA=DATE '{when.date().isoformat()}'" if when else "")),
                          "published": _iso(when) if when else None,
                          "summary": clean_summary(f"Zonas con aviso de precipitaciones de {shown.lower()} para las próximas "
                                                   f"24 horas, según la capa del SENAMHI en {_server_name(base_url)}. "
                                                   + (f"Departamentos, de mayor a menor área: {', '.join(deps)}." if deps else "")),
                          "categories": ["lluvias", shown], "ubigeo": codes,
                          "geo": [", ".join(f"departamento de {d}" for d in deps)] if deps else [],
                          **({"shapes": [{"rings": rings}]} if (rings := cap_rings(shapes.get((fecha, nivel)) or [])) else {})})
        if not items:
            return Parsed("arcgis-json", [], ["la capa no tiene avisos de nivel 2 o más"], kind)
    else:
        raise FeedError("capa de ArcGIS sin los campos de un aviso conocido")
    out = _finish(Parsed("arcgis-json", items))
    out.title = kind  # qué avisos trajo la capa: ``arcgis_kind_error`` lo compara con la capa que se pidió
    return out


#: Qué avisos trae cada capa del SENAMHI en GEOSINPAD (``news.Feed.layer`` → lo que ``parse_arcgis`` reconoce).
ARCGIS_KINDS = (("AvisoActQuebrada", "quebradas"), ("AvisoHidrologico", "hidrologico"), ("AvisoFWI", "fwi"),
                ("AvisoPP", "lluvias"))


def arcgis_kind_error(layer: str, kind: str) -> str:
    """Por qué la capa respondió otros avisos que los de ``layer`` (el URL apunta a otra capa: el servidor las
    renumeró), o "". Una capa de otros avisos con datos se leía como si fuera la pedida: los avisos de incendios
    salían como hidrológicos (``tools/drift_sim.py``, mutación ``arcgis-other-layer``)."""
    want = next((k for name, k in ARCGIS_KINDS if name in (layer or "")), "")
    if want and kind and kind != want:
        return f"la capa respondió avisos de «{kind}», no los de {layer} («{want}»): ¿el servidor renumeró las capas?"
    return ""


# --- NASA FIRMS: focos de calor (VIIRS, 24 horas) -----------------------------------
# Un CSV con todos los focos de Sudamérica de las últimas 24 horas, solo con
# coordenadas. Se ubican por departamento con los límites del INDECI y se publica
# un resumen por corrida: cuántos focos y dónde. Las detecciones de baja confianza
# no se cuentan.

FIRMS_MAP = "https://firms.modaps.eosdis.nasa.gov/map/#d:24hrs;@-75.0,-9.4,5.6z"
FIRMS_COLUMNS = ("latitude", "longitude", "acq_date", "acq_time")
#: El archivo es el de Sudamérica (``J1_VIIRS_C2_South_America_24h.csv``): un foco fuera de este recuadro (lat0, lon0,
#: lat1, lon1) es una columna corrida, no un incendio.
_FIRMS_BOX = (-60.0, -95.0, 15.0, -30.0)


def _days_es(a: datetime, b: datetime) -> str:
    """«19 y 20 de octubre», «20 de octubre», «31 de octubre y 1 de noviembre» (hora del Perú). El archivo
    «24h» de FIRMS junta las pasadas del satélite de unas 24 a 38 horas, así que se dicen los días."""
    months = {v: k for k, v in _ES_MONTHS.items() if k != "setiembre"}
    a, b = a.astimezone(LIMA), b.astimezone(LIMA)
    if a.date() == b.date():
        return f"{b.day} de {months[b.month]}"
    if a.month == b.month:
        return f"{a.day} y {b.day} de {months[b.month]}" if (b - a).days < 2 else f"del {a.day} al {b.day} de {months[b.month]}"
    return f"{a.day} de {months[a.month]} y {b.day} de {months[b.month]}"


def _firms_coords(r: dict) -> Optional[tuple[float, float]]:
    """(lat, lon) de una fila del CSV de FIRMS; ``None`` si no son números."""
    try:
        return float(r["latitude"]), float(r["longitude"])
    except (KeyError, TypeError, ValueError):
        return None


def _firms_time(r: dict) -> Optional[datetime]:
    """Hora UTC de la pasada del satélite de una fila del CSV de FIRMS (``acq_date`` y ``acq_time``); ``None`` si no se lee."""
    hhmm = str(r.get("acq_time") or "").strip().zfill(4)
    try:
        return datetime.strptime(f"{r['acq_date']} {hhmm}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)
    except (KeyError, ValueError):
        return None


def _firms_check_rows(rows: int, numeric: int, outside: int) -> None:
    """``FeedError`` si el CSV de FIRMS está vacío, sin coordenadas numéricas o con los focos fuera de Sudamérica."""
    if not rows:
        # El archivo es el de toda Sudamérica en 24 horas: VIIRS ve allí cientos de focos cada día (quemas agrícolas,
        # mecheros de gas, incendios en la Amazonía); un CSV sin ninguna fila es un archivo vacío, no un día sin
        # fuego, y se publicaba «sin focos de calor en el Perú» (``tools/drift_sim.py``, mutación ``csv-header-only``).
        raise FeedError("el CSV de focos de calor de Sudamérica de FIRMS no trae ninguna fila")
    if numeric < rows / 2:
        raise FeedError(f"solo {numeric} de {rows} filas del CSV de FIRMS tienen coordenadas numéricas: "
                        "¿coma decimal u otro separador?")
    if numeric and outside > numeric * 0.05:
        raise FeedError(f"{outside} de {numeric} focos del CSV de Sudamérica de FIRMS caen fuera de Sudamérica: "
                        "¿latitud y longitud intercambiadas?")


def _resto_es(n: int) -> list[str]:
    """Lo que no se nombra: «y 1 departamento más», no «1 departamentos»."""
    return [f"{n} departamento{'s' if n != 1 else ''} más"] if n > 0 else []


def _firms_text(per: list, names: dict, times: list, sat: str) -> tuple[str, str]:
    """Título y resumen del aviso de focos de calor: cuántos, en qué días, dónde y con qué satélite."""
    total = sum(n for _, n in per)
    top = [f"{names.get(c, c)} ({n})" for c, n in per[:3]]
    sat_name = {"N": "Suomi NPP", "1": "NOAA-20", "N20": "NOAA-20", "J1": "NOAA-20", "N21": "NOAA-21", "J2": "NOAA-21"}.get(sat, sat)
    span = (f"entre el {min(times).astimezone(LIMA):%d/%m %H:%M} y el {max(times).astimezone(LIMA):%d/%m %H:%M} (UTC−5)"
            if times else "en las últimas 24 horas")
    title = (f"NASA FIRMS · {total} foco{'s' if total != 1 else ''} de calor en el Perú"
             + (f" ({_days_es(min(times), max(times))})" if times else "") + ": "
             + _join(top + _resto_es(len(per) - 3)))
    summary = (f"Detecciones del satélite {sat_name or '?'} (VIIRS, 375 m) {span}: "
               + ", ".join(f"{names.get(c, c)} {n}" for c, n in per) + ". Un foco de calor es una temperatura alta "
               "detectada desde el espacio: puede ser un incendio forestal, una quema agrícola u otra fuente de calor.")
    return title, summary


def parse_firms(body: bytes, base_url: str = "") -> Parsed:
    import csv
    import io

    from .geo import department_names
    from .geopoly import department_at

    text = text_of(body)
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in FIRMS_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        # «latitude;longitude;…» (otro separador) pasaba el control de la cabecera y daba «sin focos» sin aviso.
        raise FeedError(f"no es un CSV de focos de calor de FIRMS: faltan las columnas {', '.join(missing)} "
                        f"(cabecera: «{text.split(chr(10), 1)[0][:120]}»)")
    names = department_names()
    by_dep: dict[str, int] = {}
    times, low, sat, spots = [], 0, "", []
    rows = numeric = outside = 0
    for r in reader:
        rows += 1
        xy = _firms_coords(r)
        if xy is None:
            continue
        lat, lon = xy
        numeric += 1
        if not _in_box(_FIRMS_BOX, lat, lon):
            outside += 1
            continue
        if not _in_box(_PERU_BOX, lat, lon):
            continue
        code = department_at(lat, lon)
        if not code:
            continue  # países vecinos dentro del recuadro
        if str(r.get("confidence") or "").strip().lower() in ("l", "low"):
            low += 1
            continue
        by_dep[code] = by_dep.get(code, 0) + 1
        spots.append((lat, lon))
        sat = sat or str(r.get("satellite") or "").strip()
        when = _firms_time(r)
        if when is not None:
            times.append(when)
    _firms_check_rows(rows, numeric, outside)
    repairs = [f"{low} detecciones de baja confianza no contadas"] if low else []
    if not by_dep:
        return Parsed("firms-csv", [], repairs + ["sin focos de calor en el Perú en las últimas 24 horas"])
    per = sorted(by_dep.items(), key=lambda x: (-x[1], names.get(x[0], x[0])))
    title, summary = _firms_text(per, names, times, sat)
    from .geopoly import grid_points

    # Dónde están los focos: celdas de 0,1° (~11 km) con cuántos caen en cada una (un foco es un píxel de 375 m).
    cells = [{**c, "kind": "focos"} for c in grid_points(spots)]
    item = {"title": clean_text(title, 300), "link": FIRMS_MAP, "published": _iso(max(times)) if times else None,
            "summary": clean_summary(summary), "categories": ["incendio", "focos de calor"],
            "ubigeo": [c for c, _ in per], "geo": [", ".join(f"departamento de {names.get(c, c)}" for c, _ in per)],
            "points": cells}
    return Parsed("firms-csv", [item], repairs)


# --- INDECI COEN: reportes de emergencias (RSS de WordPress) ------------------------
# El feed es válido, pero sus titulares son el rótulo administrativo completo
# («REPORTE COMPLEMENTARIO N.° 14630 – 20/10/2026 / COEN-INDECI / 21:00 HORAS
# (Reporte N.° 5) INCENDIO FORESTAL EN EL DISTRITO DE CURAHUASI – APURÍMAC»).
# Se reescriben como «Incendio forestal en el distrito de Curahuasi (Apurímac)» y el
# rótulo pasa al resumen. Las emergencias que no son peligros naturales (incendios
# urbanos, accidentes, derrames) no son del alcance del observatorio.

# Desde diciembre de 2026 el titular es el nombre del archivo que el COEN sube: «REPORTE COMPLEMENTARIO N.º 17665 –
# 20DIC2026 – GRANIZADA EN EL DISTRITO DE TUMAY HUARACA – APURÍMAC (2).pdf». La fecha va compacta (20DIC2026), sin
# «COEN-INDECI» ni la hora, y al final queda el contador de copias del gestor de archivos («(2)») con la extensión, o
# solo un punto («LIMA (1).»): no es el número de actualización del reporte. El rótulo se escribe a mano: «N.°», «N°.»,
# «N.º», «Nº» y también «EN EL DISTRITO JESÚS», sin el «DE» (23-12-2026). Sin leer esa forma, el titular salía tal
# cual y un incendio urbano (que no es un peligro natural) llegaba al mapa de alertas.
_COEN_TITLE_RE = re.compile(
    r"^(?P<tipo>REPORTE\s+(?:COMPLEMENTARIO|PRELIMINAR|DE\s+PELIGRO\s+INMINENTE)|INFORME\s+DE\s+EMERGENCIA)\s*N[\s.°º]*(?P<num>\d+)"
    r"(?:-\d{4}-INDECI/COEN)?\s*[–-]?\s*"
    r"(?:(?P<compacta>\d{1,2}[A-ZÁÉÍÓÚ]{3,4}\d{4})\s*[–-]\s*|"
    r"(?P<fecha>\d{1,2}/\d{1,2}/\d{4})?\s*/?\s*COEN\s*[–-]?\s*INDECI\s*/?\s*"
    r"(?:(?P<hora>\d{1,2}:\d{2})\s*HORAS)?\s*(?:\((?:Reporte|Informe)\s*N[\s.°º]*(?P<seq>\d+)\))?\s*)"
    r"(?P<evento>.+)$",
    re.I | re.S)
#: El contador de copias y la extensión del archivo al final del titular («… – APURÍMAC (2).pdf», «… – LIMA (1).»).
_COEN_FILE_TAIL_RE = re.compile(r"(?:\s*\(\d{1,2}\))?\s*(?:\.pdf|\.)\s*$|\s*\(\d{1,2}\)\s*$", re.I)
_COEN_COMPACT_RE = re.compile(r"^(?P<d>\d{1,2})(?P<m>[A-ZÁÉÍÓÚ]{3,4})(?P<y>\d{4})$", re.I)
#: Un titular que empieza así es un reporte de emergencia: si no se lee, se avisa (``Parsed.unread``).
_COEN_REPORT_START_RE = re.compile(r"^(?:REPORTE|INFORME\s+DE\s+EMERGENCIA)\b", re.I)
_COEN_WHERE_RE = re.compile(r"^(?P<que>.+?)\s+EN\s+(?P<donde>(?:EL|LOS)\s+DISTRITOS?\s+.+|LA\s+PROVINCIA\s+.+|"
                            r"LAS\s+PROVINCIAS\s+DE\s+.+|LA\s+REGI[ÓO]N\s+.+|EL\s+DEPARTAMENTO\s+DE\s+.+)$", re.I | re.S)
_COEN_BULLETIN_RE = re.compile(r"^BOLET[ÍI]N\s+INFORMATIVO\s+DE\s+AVISO\s+(?P<kind>METEOROL[ÓO]GICO|HIDROL[ÓO]GICO)\s*"
                               r"N[\s.°º]*(?P<num>\d+)", re.I)
#: Otros boletines del COEN: avisos de oleaje (de la DHN), avisos de corto plazo (del SENAMHI, para 24 horas) y
#: boletines que no son avisos (sismos, que llegan del IGP, USGS y la DHN; el resumen diario de peligros).
_COEN_OLEAJE_RE = re.compile(r"^BOLET[ÍI]N\s+INFORMATIVO\s+DE\s+OLEAJES?\s*N[\s.°º]*(?P<num>\d+)", re.I)
_COEN_CORTO_RE = re.compile(r"^BOLET[ÍI]N\s+INFORMATIVO\s+DE\s+AVISO\s+DE\s+CORTO\s+PLAZO\s+ANTE\s+(?P<what>.+?)\s*"
                            r"N[\s.°º]*(?P<num>\d+)", re.I)
_COEN_NOT_AVISO_RE = re.compile(r"^BOLET[ÍI]N\s+INFORMATIVO\s+(?:N[\s.°º]*\d+\s+)?(?:S[ÍI]SMICO|(?:DE\s+)?MONITOREO)", re.I)
_COEN_OLEAJE_TXT_RE = re.compile(r"AVISO\s+ESPECIAL\s+DE\s+OLEAJE\s*N[\s.°º]*(?P<num>\d+)\s*:\s*(?P<what>.+?)\s*"
                                 r"(?:VIGENCIA\s*:\s*(?P<when>.+?))?\s*$", re.I | re.S)
_COEN_AVISO_RE = re.compile(r"AVISO\s*N[\s.°º]*(?P<num>\d+)\s*:\s*(?P<what>.+?)\s*(?:VIGENCIA\s*:\s*(?P<when>.+?))?\s*$", re.I | re.S)
_COEN_FACTS_RE = re.compile(r"HECHOS:\s*Fecha y hora de la ocurrencia\s+Descripci[óo]n\s+(?P<d>\d{1,2}/\d{1,2}/\d{4})\s+"
                            r"(?P<h>\d{1,2}:\d{2})\s*horas\s*(?P<txt>.*)$", re.I | re.S)
#: Peligros inducidos por la acción humana, según la clasificación del INDECI («COLAPSO DE ESTRUCTURA POR AGENTE
#: CLIMÁTICO», por lluvias intensas, no lo es: 22-12-2026).
COEN_HUMAN_RE = re.compile(r"^(?:INCENDIO\s+(?:URBANO|INDUSTRIAL|VEHICULAR|EN\s+VIVIENDA)|ACCIDENTE|DERRAME|FUGA|EXPLOSI[ÓO]N|"
                           r"CONTAMINACI[ÓO]N|INTOXICACI[ÓO]N|COLAPSO\s+DE\s+(?:ESTRUCTURA|EDIFICACI[ÓO]N)(?!\s+POR\s+AGENTE\s+CLIM[ÁA]TICO)|"
                           r"MATERIALES\s+PELIGROSOS|CONFLICTO|INCENDIO\s+EN\s+(?:MERCADO|ESTABLECIMIENTO))", re.I)
_LOWER = {"de", "del", "la", "las", "los", "y", "e", "el", "en"}


def _coen_compact_date(s: str) -> Optional[str]:
    """«20DIC2026» → «20/12/2026» (meses en español, también «SET» y «SEPT»); None si el mes no es uno conocido: una
    fecha que no se entiende no se adivina."""
    from .feedparse import _ES_MONTHS, _MONTH_NUM

    m = _COEN_COMPACT_RE.match(s or "")
    month = m and _ES_MONTHS.get(unicodedata.normalize("NFC", m.group("m")).lower())
    if not month:
        return None
    return f"{int(m.group('d')):02d}/{_MONTH_NUM[month]:02d}/{m.group('y')}"


def _coen_human(title: str) -> bool:
    """Un titular de reporte (leído o no) que nombra un peligro inducido por la acción humana en alguno de sus tramos
    («… – INCENDIO URBANO EN EL DISTRITO DE VENTANILLA – LIMA»)."""
    return any(COEN_HUMAN_RE.match(part.strip()) for part in re.split(r"\s[–-]\s|/", title))


def _cap(s: str) -> str:
    """«INCENDIO FORESTAL» → «Incendio forestal»."""
    s = re.sub(r"\s+", " ", s).strip()
    return s[:1].upper() + s[1:].lower()


def _proper(s: str) -> str:
    """«RAMÓN CASTILLA» → «Ramón Castilla»; «MADRE DE DIOS» → «Madre de Dios»."""
    words = re.sub(r"\s+", " ", s).strip().lower().split(" ")
    return " ".join(w if (i and w in _LOWER) else w[:1].upper() + w[1:] for i, w in enumerate(words))


def _coen_place(donde: str) -> str:
    donde = re.sub(r"\s+", " ", donde).strip()
    m = re.match(r"^(?P<lvl>(?:EL|LOS) DISTRITOS?(?: DE)?|LA PROVINCIA(?: DE)?|LAS PROVINCIAS DE|LA REGI[ÓO]N|EL DEPARTAMENTO DE)\s+"
                 r"(?P<names>.+?)(?:\s*[–-]\s*(?P<dep>[^–-]+))?$", donde, re.I)
    if not m:
        return _proper(donde)
    lvl = m.group("lvl").lower().replace("region", "región")
    lvl += " de" if re.search(r"(?:distritos?|provincia)$", lvl) else ""
    names = _proper(m.group("names"))
    dep = _dep_name(m.group("dep")) if m.group("dep") else ""
    if lvl in ("la región", "el departamento de"):
        return f"{lvl} {_dep_name(m.group('names'))}"
    return f"{lvl} {names}" + (f" ({dep})" if dep else "")


def _coen_evento(m: re.Match) -> str:
    """Qué pasó, según el titular; vacío si es un peligro inducido por el hombre. «REPORTE DE PELIGRO INMINENTE … POR
    INUNDACIÓN …» se dice como peligro, no como algo que ya ocurrió."""
    evento = re.sub(r"^POR\s+", "", re.sub(r"\s+", " ", m.group("evento")).strip(), flags=re.I)
    if COEN_HUMAN_RE.match(evento):
        return ""
    return ("Peligro inminente por " if "INMINENTE" in m.group("tipo").upper() else "") + evento


def _coen_report(e: dict, m: re.Match, summary: str) -> Optional[dict]:
    """La entrada de un reporte de emergencia con su titular reescrito («Granizada en el distrito de Tumay Huaraca
    (Apurímac)») y el rótulo en el resumen; None si es un peligro inducido por el hombre (no es del alcance)."""
    evento = _coen_evento(m)
    if not evento:
        return None
    w = _COEN_WHERE_RE.match(evento)
    new = f"{_cap(w.group('que'))} en {_coen_place(w.group('donde'))}" if w else _cap(evento)
    fecha = m.group("fecha") or (_coen_compact_date(m.group("compacta")) if m.group("compacta") else None)
    label = f"{_cap(m.group('tipo'))} N° {m.group('num')} del COEN-INDECI"
    label += f", {fecha}" if fecha else ""
    label += f" {m.group('hora')} h" if m.group("hora") else ""
    label += f" (actualización N° {m.group('seq')})" if m.group("seq") else ""
    f = _COEN_FACTS_RE.match(re.sub(r"\s+", " ", summary))
    facts = f"Ocurrió el {f.group('d')} a las {f.group('h')}. {f.group('txt')}" if f else summary
    return dict(e, title=clean_text(new, 300), summary=clean_summary(f"{label}. {facts}"),
                categories=[_cap(w.group("que") if w else evento)])


def _dates(items: list[dict]) -> list[str]:
    return [e["published"] for e in items if e["published"]]


def _coen_notice_head(kind: str, num: str, explicit: bool) -> str:
    """El número del boletín COEN no identifica por sí solo el aviso hidrológico SENAMHI."""
    if kind == "hidrológico" and not explicit:
        return f"Aviso hidrológico difundido por el COEN (boletín N° {num})"
    return f"Aviso {kind} N° {num} del SENAMHI"


def _coen_spread(title: str) -> str:
    """Quién difunde el aviso, al final de su resumen (``documentos.apply`` lo busca ahí)."""
    return f"Difundido por el COEN del INDECI en su {title.split(' N')[0].lower()}."


def parse_coen(body: bytes, base_url: str) -> Parsed:
    from .feedparse import parse as parse_feed

    p = parse_feed(body, base_url=base_url, default_tz=LIMA, summary_max=SUMMARY_FULL)  # se recorta después de leerlo
    items, human, drills, other, unread = [], 0, 0, 0, []
    for e in p.items:
        title = re.sub(r"\s+", " ", e["title"]).strip()
        summary = e["summary"]
        if SIMULACRO_RE.search(title):
            drills += 1
            continue
        if _COEN_NOT_AVISO_RE.match(title):
            other += 1
            continue
        b = _COEN_BULLETIN_RE.match(title)
        ol, cp = _COEN_OLEAJE_RE.match(title), _COEN_CORTO_RE.match(title)
        if ol or cp:
            # El detalle (vigencia, provincias o tramos del litoral) está en el PDF: lo lee ``documentos``.
            flat = re.sub(r"\s+", " ", summary)
            if ol:
                a = _COEN_OLEAJE_TXT_RE.search(flat)
                what = _cap(a.group("what")).lower() if a else ""
                num = a.group("num") if a else ol.group("num")
                new = f"Aviso especial de oleaje N° {num}" + (f": {what}" if what else "")
                if a and a.group("when"):
                    new += f" (vigencia: {a.group('when').strip().lower()})"
                cats = ["aviso de oleaje", "oleaje"]
            else:
                new = f"Aviso de corto plazo ante {_cap(cp.group('what')).lower()} (boletín N° {cp.group('num')} del COEN)"
                cats = ["aviso de corto plazo"]
            e = dict(e, title=clean_text(new, 300),
                     summary=clean_summary(flat if not flat.upper().startswith('BOLET') else '', tail=_coen_spread(title)),
                     categories=cats)
            items.append(e)
            continue
        if _COEN_REPORT_START_RE.match(title):
            title = _COEN_FILE_TAIL_RE.sub("", title)
        m = _COEN_TITLE_RE.match(title)
        if b:  # avisos del SENAMHI que el COEN difunde
            kind = "meteorológico" if b.group("kind").upper().startswith("METEOROL") else "hidrológico"
            a = _COEN_AVISO_RE.search(re.sub(r"\s+", " ", summary))
            what = _cap(a.group("what")).lower() if a else ""
            when = f" (vigencia: {a.group('when').strip().lower()})" if a and a.group("when") else ""
            num = a.group("num") if a else b.group("num")
            e = dict(e, title=clean_text(_coen_notice_head(kind, num, bool(a)) + (f": {what}{when}" if what else ""), 300),
                     summary=clean_summary(f"Aviso {kind} N° {num}: {what}. "
                                           + (f"Vigencia: {a.group('when').strip().lower()}. " if a.group("when") else "")
                                           if what else summary, tail=_coen_spread(title)),
                     categories=["aviso " + kind])
        elif m and (m.group("compacta") is None or _coen_compact_date(m.group("compacta"))):
            e = _coen_report(e, m, summary)
            if e is None:
                human += 1
                continue
        elif _COEN_REPORT_START_RE.match(title):
            # Un reporte con un titular de otra forma: no se sabe qué peligro es ni dónde. Se publica con el titular
            # limpio (salvo que nombre un peligro inducido por el hombre) y se avisa (``feed-titles-unread``).
            if _coen_human(title):
                human += 1
                continue
            unread.append(title[:160])
            e = dict(e, title=clean_text(_cap(title), 300))
        items.append(dict(e, summary=fit_text(e["summary"], SUMMARY_MAX)))
    out = _finish(Parsed(p.format, items, list(p.repairs), unread=unread,
                         dates=_dates(p.items)))
    if human:
        out.repairs.append(f"{human} reportes de emergencias no naturales omitidos (incendios urbanos, accidentes…)")
    if drills:
        out.repairs.append(f"{drills} reportes de simulacro omitidos")
    if other:
        out.repairs.append(f"{other} boletines que no son avisos omitidos (sísmicos, monitoreo de peligros)")
    return out


ADAPTERS = {"dhn": parse_dhn, "dhn-avisos": parse_dhn_avisos, "ptwc-text": parse_ptwc_text, "cenvul": parse_cenvul, "telegram": parse_telegram,
            "arcgis": parse_arcgis, "indeci-coen": parse_coen, "firms": parse_firms}


#: Fechas anteriores a esto no son avisos vigentes ni recientes: son una fecha mal leída (segundos Unix leídos como
#: milisegundos dan enero de 1970). El mismo límite que ``feedparse._plausible``.
OLDEST = "1995-01-01"


def _query_box(base_url: str) -> Optional[tuple[float, float, float, float]]:
    """Recuadro (lat0, lon0, lat1, lon1) que pide el URL (``minlatitude``… de la consulta FDSN del USGS), o None."""
    from urllib.parse import parse_qs, urlsplit

    q = {k: v[0] for k, v in parse_qs(urlsplit(base_url).query).items()}
    try:
        return (float(q["minlatitude"]), float(q["minlongitude"]), float(q["maxlatitude"]), float(q["maxlongitude"]))
    except (KeyError, ValueError):
        return None


def _vet(p: Parsed, base_url: str, adapter: str) -> Parsed:
    """Lo que ningún lector de peligros debe publicar sin aviso: fechas imposibles y coordenadas fuera del mundo o del
    área pedida. Una entrada así es un cambio de formato de la fuente (otra unidad de tiempo, latitud y longitud
    intercambiadas, otra proyección): ``FeedError``, no una alerta en otro lugar u otro año (``tools/drift_sim.py``,
    mutaciones ``json-epoch-seconds``, ``json-coords-swap`` y ``json-scale-x10``)."""
    old = [i for i in p.items if i.get("published") and str(i["published"]) < OLDEST]
    if old:
        raise FeedError(f"{len(old)} de {len(p.items)} entradas con fecha anterior a {OLDEST[:4]} "
                        f"(p. ej. {old[0]['published']}): ¿la fecha viene en otra unidad o formato?")
    box = _query_box(base_url) if adapter == "geojson" else None
    for i in p.items:
        for pt in i.get("points") or []:
            _vet_point(pt.get("lat"), pt.get("lon"), box, i["title"][:80])
    return p


def _vet_point(lat, lon, box: Optional[tuple], title: str) -> None:
    """``FeedError`` si (lat, lon) es imposible o cae fuera del recuadro pedido (con medio grado de holgura)."""
    if not (isinstance(lat, (int, float)) and isinstance(lon, (int, float))):
        return
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise FeedError(f"coordenadas imposibles ({lat}, {lon}) en «{title}»: ¿otra unidad o proyección?")
    if box and not (box[0] - 0.5 <= lat <= box[2] + 0.5 and box[1] - 0.5 <= lon <= box[3] + 0.5):
        raise FeedError(f"«{title}» está en ({lat}, {lon}), fuera del área pedida {box}: "
                        "¿latitud y longitud intercambiadas?")


def parse(body: bytes, base_url: str, adapter: str) -> Parsed:
    if adapter == "geojson":
        try:
            data = json.loads(body.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise FeedError(f"JSON inválido: {exc}") from exc
        return _vet(parse_geojson(data, base_url), base_url, adapter)
    return _vet(ADAPTERS[adapter](body, base_url), base_url, adapter)
