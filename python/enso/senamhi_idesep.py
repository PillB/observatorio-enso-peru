"""Nivel y zonas de cada aviso meteorológico del SENAMHI, leídos de su GeoServer (IDESEP).

Hasta noviembre de 2026 el nivel de los avisos meteorológicos que llegan por Telegram y por el COEN salía de la tabla de
``?p=aviso-meteorologico`` (``senamhi_avisos``), que solo responde desde el Perú. El 17 de diciembre de 2026 esa página
pasó a ser la aplicación ``observatorio.senamhi.gob.pe`` (Angular, sin filas en el HTML: los avisos llegan de
``servicios.senamhi.gob.pe/api/risks/weather-warnings``, que tampoco responde fuera del Perú) y todos los avisos quedaron
«Nivel pendiente»: el mapa, gris (incidencia #193).

El mismo aviso está, por día, en la capa ``g_aviso:view_aviso`` del GeoServer del SENAMHI, que sí responde desde fuera
del Perú y es lo que la propia página del aviso ofrece para descargar («GeoJSON»): un polígono por nivel (``Nivel 1``
a ``Nivel 4``) para cada mapa (un mapa por día), con su inicio y su fin. De ahí salen:

* el nivel del aviso: el más alto de sus mapas, en la escala del SENAMHI (``severity.SCALES["senamhi-niveles"]``; el
  nivel 2 es amarillo, el 4 rojo, el 1 no es aviso), el mismo que la página del aviso muestra («Extrema» = nivel 4);
* las zonas de cada día: qué distritos cubre cada nivel (``zonas.district_levels``), para pintar cada departamento con
  el nivel más alto que el aviso le da y desglosarlo por provincia y distrito.

Antes de usar los mapas se comprueba que son del aviso citado: el inicio del primer mapa debe caer en el primer día de
la vigencia que dice el aviso (``valid``), porque el número vuelve a 1 cada año y un número mal leído daría el nivel
de otro aviso. Si no coincide, el aviso queda como estaba y se anota por qué.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Optional
from urllib.parse import quote

from .senamhi_avisos import coen_number, whole_valid
from .textnorm import fold, level_number

WFS = ("https://idesep.senamhi.gob.pe/geoserver/g_aviso/ows?service=WFS&version=1.0.0&request=GetFeature"
       "&typeName=g_aviso:view_aviso&outputFormat=application/json")
#: Filtro que usa la propia página del aviso para su descarga (``cod_even`` 13 no es parte del aviso publicado).
BASE_FILTER = "cod_even<>13"
#: Página pública de los avisos (la de cada aviso no tiene una dirección fija fuera de la aplicación).
PAGE = "https://observatorio.senamhi.gob.pe/gestion-riesgo-desastres/avisos-meteorologicos"
#: Un aviso meteorológico del SENAMHI dura hasta 7 días (un mapa por día).
MAX_MAPS = 7
NO_MAPS = "no tiene mapas en el GeoServer del SENAMHI"
_META = "nro_aviso,nro_mapa,nivel,fecha_emi,fech_ini,fech_fin,cod_fen,pub"
#: Estado de cada mapa (``pub``): 1 y 3, publicado; 4, cancelado; 5, reemplazado por el de otro aviso. Es de cada día: el
#: SENAMHI reemplazó el 540 de 2026 por el 541 desde su segundo día, y el primero siguió publicado. Uno que no se conoce
#: cuenta como publicado: un aviso no se quita por un código nuevo.
CLOSED = {"4": "cancelled", "5": "replaced"}
LIMA = timezone(timedelta(hours=-5))

#: El cuerpo de la respuesta; ``None`` si el servidor no respondió. Si respondió algo que no sirve (un 404, un error en
#: XML), el cuerpo o ``b""``: ese mapa no se lee, pero el servidor sigue en pie y los demás avisos se piden.
Get = Callable[[str], Optional[bytes]]


def map_url(num: int, year: int, k: int, *, geometry: bool) -> str:
    cql = BASE_FILTER + (" AND nivel<>'Nivel 1'" if geometry else "")
    props = f"{_META},geom" if geometry else _META
    return f"{WFS}&viewparams=qry:{num}_{k}_{year}&propertyName={props}&cql_filter={quote(cql)}"


def _features(body: Optional[bytes]) -> Optional[list]:
    """La lista de elementos de la respuesta, o ``None`` si no es un GeoJSON de GeoServer (error, otra página)."""
    if not body:
        return None
    try:
        data = json.loads(body.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        return None
    feats = data.get("features") if isinstance(data, dict) else None
    if not isinstance(feats, list):
        return None
    return feats if all(_has_properties(row) for row in feats) else None


def _has_properties(row) -> bool:
    return isinstance(row, dict) and isinstance(row.get("properties"), dict)


def _when(s) -> Optional[datetime]:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _rank(nivel) -> Optional[int]:
    """«Nivel 4» → 3 (rojo), «Nivel 2» → 1 (amarillo), «Nivel 1» → 0 (no es aviso); otra cosa → ``None``."""
    n = level_number(str(nivel or ""))
    return n - 1 if n in (1, 2, 3, 4) else None


def _props(f) -> dict:
    return (f or {}).get("properties") or {}


def _date(s) -> Optional[date]:
    """El día de «2026-12-16Z», o ``None``."""
    try:
        return date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def _times(props: list[dict], key: str) -> list[datetime]:
    return [d for d in (_when(p.get(key)) for p in props) if d]


def _closed(f) -> Optional[str]:
    return CLOSED.get(str(_props(f).get("pub")))


def _standing(feats: list) -> list:
    """Lo que sigue publicado de un mapa o, si el SENAMHI lo cerró entero, todo."""
    return [f for f in feats if not _closed(f)] or feats


def _all_closed(feats: list) -> Optional[str]:
    """Cómo cerró el SENAMHI el mapa, o ``None`` si algo de lo que trae sigue publicado."""
    how = [_closed(f) for f in feats]
    return max(how) if how and all(how) else None


def _map_meta(k: int, feats: list) -> dict:
    """Un mapa del aviso: su número, inicio y fin, los niveles que trae, los que no se pudieron leer y si el SENAMHI lo cerró
    (``closed``: canceló o reemplazó todo lo que trae)."""
    props = [_props(f) for f in _standing(feats)]
    ranks = [_rank(p.get("nivel")) for p in props]
    first = props[0] if props else {}
    return {"k": k, "fen": str(first.get("cod_fen") or ""), "issued": _date(first.get("fecha_emi")),
            "from": min(_times(props, "fech_ini"), default=None),
            "until": max(_times(props, "fech_fin"), default=None),
            "ranks": sorted({r for r in ranks if r is not None}),
            "closed": _all_closed(feats),
            "unread": sorted({str(p.get("nivel")) for p, r in zip(props, ranks) if r is None})}


def read_maps(get: Get, num: int, year: int) -> tuple[list[dict], str]:
    """Los mapas del aviso (``k``, ``from``, ``until``, ``ranks``, ``unread``) y, si no se pudo leer, por qué."""
    maps = []
    for k in range(1, MAX_MAPS + 1):
        body = get(map_url(num, year, k, geometry=False))
        feats = _features(body)
        if feats is None:
            # Un mapa que no se leyó no es el fin del aviso: con los días leídos hasta ahí se perdería un nivel más
            # alto de los días siguientes sin aviso. Se descarta todo y se dice por qué (``idesep-unread``).
            which = f"el mapa {k} del aviso {num}-{year}"
            return [], (f"el GeoServer del SENAMHI no respondió al pedirle {which}" if body is None else
                        f"el GeoServer del SENAMHI respondió {which} con datos que no se pueden leer")
        if not feats:
            break
        maps.append(_map_meta(k, feats))
    return maps, ("" if maps else f"el aviso {num}-{year} {NO_MAPS}")


def zones_of(get: Get, num: int, year: int, k: int) -> Optional[dict[str, int]]:
    """Distrito → nivel (1 a 3) del mapa ``k`` del aviso, o ``None`` si no se pudo leer."""
    from .zonas import district_levels

    feats = _features(get(map_url(num, year, k, geometry=True)))
    if feats is None:
        return None
    polys = [(r, (f or {}).get("geometry") or {}) for f in _standing(feats) if (r := _rank(_props(f).get("nivel"))) and r > 0]
    return district_levels(polys)


def _same_day(a: Optional[datetime], b: Optional[datetime]) -> bool:
    """El mismo día en Lima."""
    return bool(a and b) and a.astimezone(LIMA).date() == b.astimezone(LIMA).date()


def matches(maps: list[dict], valid: Optional[dict]) -> bool:
    """Los mapas son del aviso citado: el primero empieza el día (en Lima) en que empieza su vigencia. Sin vigencia
    que comparar no se acepta: el número solo no basta (vuelve a 1 cada año)."""
    a = _when((valid or {}).get("from"))
    first = maps[0]["from"] if maps else None
    return bool(a and first) and a.astimezone(LIMA).date() == first.astimezone(LIMA).date()


def aviso_number(alert: dict) -> Optional[int]:
    """El número del aviso que cita una entrada del COEN («Aviso meteorológico N° 522 del SENAMHI: …») o el de la tabla
    (``aviso.num``)."""
    if (alert.get("aviso") or {}).get("num"):
        return int(alert["aviso"]["num"])
    if alert.get("otherAviso"):
        return None
    if alert.get("source") in ("news-indeci-coen", "news-indeci-coen-boletines"):
        return coen_number(alert.get("title") or "")
    # Los mensajes de Telegram enlazan el aviso por su identificador en el sitio del SENAMHI («…aviso-meteorologico
    # 29471»), que no es su número (29471 es el aviso 528 de 2026, 29465 el 522: no hay una diferencia fija): su número
    # se toma del boletín del COEN del mismo aviso (``borrow_numbers``).
    return None


def _subject(title: str) -> str:
    """«Aviso meteorológico N° 522 del SENAMHI: precipitaciones en la costa… (vigencia: …)» → el tema."""
    t = re.sub(r"^Aviso meteorol[óo]gico N° \d+ del SENAMHI:\s*", "", title, flags=re.I)
    return re.sub(r"\s*\(vigencia:.*$", "", t, flags=re.I)


def _as_aviso(a: dict):
    """Un aviso del COEN que cita su número, como fila de ``senamhi_avisos.Table`` (o ``None``)."""
    from .senamhi_avisos import Aviso

    num = aviso_number(a)
    v = whole_valid(a) or {}
    a0, a1 = _when(v.get("from")), _when(v.get("until"))
    if num is None or a.get("source") == "news-senamhi-telegram" or not (a0 and a1):
        return None
    d0, d1 = a0.astimezone(LIMA).date(), a1.astimezone(LIMA).date()
    return Aviso(id=num, year=d0.year, num=num, title=_subject(a.get("title") or ""), issued=d0, start=d0, end=d1,
                 level="")


def _wants_number(a: dict) -> bool:
    """Un mensaje de Telegram «Aviso del SENAMHI: …» con vigencia y sin número."""
    return (a.get("source") == "news-senamhi-telegram" and aviso_number(a) is None and bool(a.get("valid"))
            and (a.get("title") or "").startswith("Aviso del SENAMHI"))


def borrow_numbers(alerts: list[dict]) -> dict[str, int]:
    """Número de aviso para los mensajes de Telegram que no lo citan («Aviso del SENAMHI: del 18 al 20 de diciembre, se
    esperan precipitaciones en la costa norte…»): el del boletín del COEN del mismo aviso, con las mismas fechas y las
    palabras de su tema (la regla de ``senamhi_avisos.Table._by_dates_and_words``). Si hay más de uno, ninguno."""
    from .senamhi_avisos import Table

    avisos = [x for x in map(_as_aviso, alerts) if x]
    table = Table(list({(x.num, x.start): x for x in avisos}.values()))
    out = {}
    for a in alerts:
        if not _wants_number(a):
            continue
        hit = table._by_dates_and_words(a["title"], a["valid"])
        if hit is not None:
            out[a["id"]] = hit.num
    return out


#: Código del fenómeno de los mapas (``cod_fen``) → la raíz con que el titular lo nombra. Medido en los avisos 518 a 528
#: de 2026 frente a los títulos que publica el SENAMHI: precipitaciones (519, 520, 522), lluvia (528), llovizna (523),
#: temperatura (521, 525-527), viento (518, 524). Solo descarta candidatos: un código que no está aquí no descarta nada.
FEN_WORDS = {"1": "precipitacion", "2": "lluvia", "3": "llovizna", "5": "temperatura", "10": "viento"}
#: Números que se prueban alrededor de cada uno de los que citan los boletines del COEN de la corrida.
SCAN_BACK, SCAN_AHEAD = 15, 5


def same_days(maps: list[dict], valid: dict) -> bool:
    """El primer mapa empieza el primer día de la vigencia y el último termina el último día (en Lima)."""
    end = _when((valid or {}).get("until"))
    last = maps[-1]["until"] if maps else None
    return matches(maps, valid) and bool(end and last) and end.astimezone(LIMA).date() == last.astimezone(LIMA).date()


def _fen_fits(maps: list[dict], title: str) -> bool:
    word = FEN_WORDS.get(maps[0].get("fen") or "") if maps else None
    return word is None or word in fold(title)


def _around(known: list[int]) -> list[int]:
    """Los números que se prueban: los cercanos a cada uno. Con todos los que hay entre el menor y el mayor, uno mal escrito
    («5377» por «537») pedía miles de mapas y dejaba a los demás sin tiempo."""
    return sorted({n for k in known for n in range(max(1, k - SCAN_BACK), k + SCAN_AHEAD + 1)})


def find_number(reader: "Reader", alert: dict, known: list[int]) -> Optional[int]:
    """Número de un aviso de Telegram que ningún boletín del COEN cita («Aviso del SENAMHI: del 18 al 20 de diciembre, se
    prevén lloviznas en la costa sur»): el único aviso del GeoServer, entre los números cercanos a los del COEN, con su
    mismo primer y último día y un fenómeno que el titular nombra. Si hay dos o ninguno, ninguno."""
    start = _when((alert.get("valid") or {}).get("from"))
    if not known or start is None:
        return None
    year = start.astimezone(LIMA).year
    title = alert.get("title") or ""
    hits = []
    for n in _around(known):
        if reader.down:
            return None
        maps = reader.maps_for(n, year)[0]
        if same_days(maps, alert["valid"]) and _fen_fits(maps, title):
            hits.append(n)
    return hits[0] if len(hits) == 1 else None


def scan_numbers(alerts: list[dict], reader: "Reader", borrowed: dict[str, int]) -> None:
    """Completa ``borrowed`` con ``find_number`` para los mensajes de Telegram sin número ni boletín del COEN."""
    known = sorted({n for a in alerts if (n := aviso_number(a))})
    for a in alerts:
        if _wants_number(a) and a["id"] not in borrowed and (n := find_number(reader, a, known)):
            borrowed[a["id"]] = n


# ---------------------------------------------------------------------------
# Aplicar a los avisos de feed.json
# ---------------------------------------------------------------------------
ACTIVE = ("vigente", "proxima")


def _level(rank: int, num: int, year: int, n_maps: int) -> dict:
    from .severity import _level as level

    basis = (f"nivel más alto de los {n_maps} mapas del aviso N° {num}-{year} en el GeoServer del SENAMHI (IDESEP)"
             if n_maps > 1 else f"nivel del mapa del aviso N° {num}-{year} en el GeoServer del SENAMHI (IDESEP)")
    return {**level("senamhi-niveles", str(rank + 1), basis), "basisUrl": PAGE}


def _day(m: dict, levels: dict[str, int]) -> dict:
    from .zonas import pack

    return {"from": _iso(m["from"]) if m["from"] else None, "until": _iso(m["until"]) if m["until"] else None,
            "map": m["k"], "levels": pack(levels)}


class Reader:
    """Lee cada aviso una sola vez por corrida (el COEN y Telegram citan el mismo) y guarda qué falló."""

    def __init__(self, get: Get):
        self.get = get
        self.maps: dict[tuple[int, int], tuple[list[dict], str]] = {}
        self.zones: dict[tuple[int, int, int], Optional[dict[str, int]]] = {}
        self.problems: list[str] = []
        #: Las entradas cuyos mapas se leyeron, con su número, su año y sus mapas (``avisos_cerrados.close_days``).
        self.read: list[tuple[dict, int, int, list[dict]]] = []
        #: El GeoServer ya no respondió en esta corrida: no se le pide más (cada pedido esperaría su tiempo límite).
        self.down = False

    def maps_for(self, num: int, year: int) -> tuple[list[dict], str]:
        if (num, year) not in self.maps:
            if self.down:
                return [], "omitido: el GeoServer del SENAMHI no respondió antes en esta corrida"
            self.maps[(num, year)] = read_maps(self._ask, num, year)
        return self.maps[(num, year)]

    def failed(self, num: int, year: int) -> bool:
        """Sus mapas no se pudieron leer: no es lo mismo que no tenerlos."""
        maps, why = self.maps_for(num, year)
        return not maps and not why.endswith(NO_MAPS)

    def unread(self) -> list[str]:
        """Los niveles de los mapas que no están en la escala."""
        return sorted({u for maps, _ in self.maps.values() for m in maps for u in m["unread"]})

    def _ask(self, url: str) -> Optional[bytes]:
        """``get``, y anota si el servidor dejó de responder. Una respuesta ilegible no cuenta: es de ese mapa."""
        body = self.get(url)
        self.down = body is None
        return body

    def zones_for(self, num: int, year: int, k: int) -> Optional[dict[str, int]]:
        if (num, year, k) not in self.zones:
            self.zones[(num, year, k)] = zones_of(self.get, num, year, k)
        return self.zones[(num, year, k)]

    def locate(self, num: int, alert: dict) -> Optional[tuple[int, list[dict]]]:
        """El año y los mapas del aviso: el del año de su vigencia o, en enero, el del año anterior."""
        valid = whole_valid(alert)
        start = _when((valid or {}).get("from"))
        if start is None:
            return None
        years = [start.astimezone(LIMA).year] + ([start.astimezone(LIMA).year - 1] if start.month == 1 else [])
        for y in years:
            maps, why = self.maps_for(num, y)
            if maps and matches(maps, valid):
                return y, maps
            if why and why not in self.problems:
                self.problems.append(why)
        return None


def _set_level(alert: dict, sev: dict) -> None:
    """El nivel de los mapas, si el aviso no tenía otro; si la tabla del SENAMHI le dio otro, se anota (``≠``)."""
    own = alert.get("severity")
    if own is None:
        alert["severity"] = sev
        alert.pop("levelStatus", None)
    elif own.get("rank") != sev.get("rank") and not alert.get("levelConflict"):
        alert["levelConflict"] = {"label": sev["label"], "basis": sev["basis"]}


def _set_zones(alert: dict, reader: Reader, num: int, year: int, maps: list[dict]) -> None:
    days = []
    for m in maps:
        if not any(r > 0 for r in m["ranks"]):
            continue  # un día solo con nivel 1: sin zonas de aviso
        levels = reader.zones_for(num, year, m["k"])
        if levels is None:
            reader.problems.append(f"no se pudo leer la geometría del mapa {m['k']} del aviso {num}-{year}")
            return
        days.append(_day(m, levels))
    if days:
        alert.setdefault("detail", {})["zones"] = days


def _numbers(alerts: list[dict], borrowed: dict[str, int]) -> list[Optional[int]]:
    """El número del aviso meteorológico que es cada entrada, o ``None``. Si un número ya tiene la entrada del SENAMHI, otra
    que no cabe en ella (``sourcefeed.fits``) no es ese aviso y no toma su nivel."""
    from .sourcefeed import DIRECT, fits

    listed = {aviso_number(a): a for a in alerts if a.get("source") == DIRECT and not a.get("fromMaps")}

    def number_of(a: dict) -> Optional[int]:
        num = aviso_number(a) or borrowed.get(a.get("id"))
        own = listed.get(num, a)
        return num if a.get("kind") == "pronostico" and (a.get("source") == DIRECT or own is a or fits(own, a)) else None

    return [number_of(a) for a in alerts]


def _apply_one(a: dict, reader: Reader, num: Optional[int], now: datetime) -> Optional[bool]:
    """``None``: no es un aviso meteorológico con número; ``False``: sus mapas no se leyeron; ``True``: leído."""
    from .avisos_cerrados import reopen

    if num is None:
        return None
    hit = reader.locate(num, a)
    if hit is None:
        return False
    year, maps = hit
    reopen(a, now)
    ranks = [r for m in maps for r in m["ranks"]]
    if ranks:
        _set_level(a, _level(max(ranks), num, year, len(maps)))
    if a.get("phaseAtPublication") in ACTIVE:
        _set_zones(a, reader, num, year, maps)
    reader.read.append((a, num, year, maps))
    return True


def _apply_all(alerts: list[dict], reader: Reader, borrowed: dict[str, int], from_maps: bool, now: datetime) -> list[Optional[bool]]:
    return [_apply_one(a, reader, n, now) for a, n in zip(alerts, _numbers(alerts, borrowed)) if bool(a.get("fromMaps")) is from_maps]


def apply(alerts: list[dict], get: Get, find_new: Optional[Callable] = None, now: Optional[datetime] = None) -> dict:
    """Da nivel y zonas a los avisos meteorológicos del SENAMHI (del COEN y de Telegram). Las zonas solo a los vigentes
    y próximos (los demás no se pintan). Devuelve un resumen: cuántos se leyeron, cuántos no y por qué, y qué días reemplazados
    quedaron (``avisos_cerrados``). ``find_new``: agrega a ``alerts`` los avisos que solo están en los mapas
    (``avisos_mapas``), con el mismo lector."""
    from .avisos_cerrados import close_days

    reader, now = Reader(get), now or datetime.now(timezone.utc)
    borrowed = borrow_numbers(alerts)
    scan_numbers(alerts, reader, borrowed)
    # Primero los avisos que ya están: si el servidor falla al buscar los nuevos, los de la lista ya tienen sus zonas.
    results = _apply_all(alerts, reader, borrowed, False, now)
    if find_new is not None:
        find_new(alerts, reader, borrowed)
    results += _apply_all(alerts, reader, borrowed, True, now)
    kept = close_days(alerts, reader.read, now)  # al final: ya se sabe qué avisos se ven
    return {"read": results.count(True), "skipped": results.count(False), "problems": reader.problems[:6],
            "unread": reader.unread(), **({"kept": kept} if kept else {})}


# ---------------------------------------------------------------------------
# Boletines de corto plazo del COEN («Varios niveles»): las zonas de la capa del SENAMHI del mismo día
# ---------------------------------------------------------------------------
#: Tipo de boletín de corto plazo del COEN → feed de la capa del SENAMHI con el mismo aviso.
SHORT_TERM = (("ante posible activación de quebradas", "news-senamhi-quebradas"),
              ("ante lluvias intensas", "news-senamhi-lluvias"))


def _layer_day(a: dict) -> Optional[str]:
    d = _when(a.get("date"))
    return d.astimezone(LIMA).date().isoformat() if d else None


def _rank_of(a: dict) -> int:
    return (a.get("severity") or {}).get("rank") or 0


def _ranked_details(layer: list[dict]) -> list[tuple[int, dict]]:
    return [(r, a.get("detail") or {}) for a in layer if (r := _rank_of(a)) > 0]


def _raise(out: dict[str, int], code: str, rank: int) -> None:
    if len(code) == 6 and out.get(code, 0) < rank:
        out[code] = rank


def _layer_levels(layer: list[dict]) -> dict[str, int]:
    """Distrito → nivel de los avisos de una capa de un día: los distritos con quebradas (``areas``) o las zonas
    dibujadas (``shapes``), cada aviso con su nivel (uno por nivel en la capa)."""
    from .zonas import covered, district_levels

    out: dict[str, int] = {}
    polys = []
    for rank, d in _ranked_details(layer):
        for ar in d.get("areas") or []:
            _raise(out, str(ar.get("code") or ""), rank)
        polys += [(rank, sh.get("rings") or []) for sh in d.get("shapes") or []]
    for code, rank in district_levels(polys, cover=covered).items():
        _raise(out, code, rank)
    return out


def _bulletin_day(a: dict) -> Optional[str]:
    """El día (en Lima) en que empieza la vigencia del boletín: el de la capa del SENAMHI del mismo aviso. La capa del
    día siguiente es el aviso siguiente (el boletín que lo difunde es otro), aunque la vigencia de este llegue a ese día."""
    d = _when((a.get("valid") or {}).get("from"))
    return d.astimezone(LIMA).date().isoformat() if d else None


def fill_bulletin_dates(alerts: list[dict]) -> int:
    """Un boletín del COEN publicado dos veces («…-n252-16-12-2026-2/», con otro PDF adjunto) toma la vigencia de la otra
    publicación con el mismo título. Devuelve cuántos la tomaron."""
    by_title = {a.get("title"): a["valid"] for a in alerts
                if a.get("source") == "news-indeci-coen-boletines" and (a.get("valid") or {}).get("from")}
    done = 0
    for a in alerts:
        v = by_title.get(a.get("title")) if a.get("source") == "news-indeci-coen-boletines" else None
        if v and not a.get("valid"):
            a["valid"] = {**v, "basis": "vigencia de la otra publicación del mismo boletín del COEN"}
            done += 1
    return done


def _layers_by_day(alerts: list[dict], feed: str) -> dict[str, list[dict]]:
    by_day: dict[str, list[dict]] = {}
    for a in alerts:
        day = _layer_day(a) if a.get("source") == feed else None
        if day:
            by_day.setdefault(day, []).append(a)
    return by_day


def _wants_zones(a: dict, words: str) -> bool:
    """Un boletín de corto plazo del COEN de ese tipo, vigente o próximo, con «Varios niveles»."""
    return ((a.get("levelStatus") or {}).get("code") == "multinivel" and words in (a.get("title") or "").lower()
            and a.get("phaseAtPublication") in ACTIVE)


def _give_zones(a: dict, by_day: dict[str, list[dict]]) -> bool:
    from .zonas import pack, top_rank

    day = _bulletin_day(a)
    levels = _layer_levels(by_day[day]) if day in by_day else {}
    if not levels:
        return False
    st, v = a.get("levelStatus") or {}, a.get("valid") or {}
    a.setdefault("detail", {})["zones"] = [{"from": v.get("from"), "until": v.get("until"), "levels": pack(levels),
                                           "layerDay": day}]
    top = ("amarillo", "naranja", "rojo")[top_rank(levels) - 1]
    a["levelStatus"] = {**st, "label": f"Varios niveles, hasta {top}",
                        "why": f"{st.get('why', '')}; las zonas son las de la capa del SENAMHI del {day}"}
    return True


def drawn_zones(alerts: list[dict], now: Optional[datetime] = None) -> int:
    """Da a cada aviso de una capa del SENAMHI que trae su dibujo (precipitaciones para 24 horas, peligro de incendios)
    los distritos que ese dibujo cubre, con su nivel. Sin esto el aviso valía en todo el departamento que su título
    nombra: una franja de nivel 4 en el norte de Lambayeque ponía «Nivel 4» en todos sus distritos. Ningún departamento
    que el aviso nombra se queda sin distritos (``_keep_named``). También a un pronóstico de 24 horas recién terminado: el
    Boletín dice en qué departamentos falta el siguiente (``boletin.lapsed``). Devuelve cuántos avisos recibieron zonas."""
    from .pronosticos import just_ended
    from .zonas import pack

    done = 0
    for a in alerts:
        d, v = a.get("detail") or {}, a.get("valid") or {}
        counts = a.get("phaseAtPublication") in ACTIVE or (now and just_ended(a.get("source"), a.get("title"), v, now))
        if not d.get("shapes") or d.get("zones") or not counts:
            continue
        levels = _layer_levels([a])
        if levels:
            _keep_named(a, levels)
            d["zones"] = [{"from": v.get("from"), "until": v.get("until"), "levels": pack(levels)}]
            done += 1
    return done


def _keep_named(a: dict, levels: dict[str, int]) -> None:
    """Un departamento que el aviso nombra y cuyo dibujo no cubre el 5 % de ningún distrito, o cuyos trozos quitó el tope
    de anillos (``geopoly.cap_rings``), desaparecía del mapa y del Boletín: queda con los distritos que el dibujo toca o,
    si no toca ninguno, entero, como antes de tener zonas."""
    from .zonas import districts_under

    named = {str(p.get("code") or "")[:2] for p in (a.get("geo") or {}).get("places") or []}
    shapes = [sh.get("rings") or [] for sh in a["detail"]["shapes"]]
    for dep in sorted(named - {c[:2] for c in levels} - {""}):
        levels.update({c: _rank_of(a) for c in districts_under(shapes, dep)})


def short_term(alerts: list[dict]) -> int:
    """Da a cada boletín de corto plazo del COEN vigente o próximo («Varios niveles») las zonas por nivel de la capa
    del SENAMHI del mismo día: su mapa por zonas es una imagen en el PDF, y la capa es el mismo aviso. El boletín no
    toma un nivel único (pintaría de rojo lo que está en amarillo): toma ``zones`` y el mapa pinta cada departamento
    con el más alto de sus distritos. Devuelve cuántos boletines recibieron zonas."""
    fill_bulletin_dates(alerts)
    done = 0
    for words, feed in SHORT_TERM:
        by_day = _layers_by_day(alerts, feed)
        done += sum(1 for a in alerts if _wants_zones(a, words) and _give_zones(a, by_day))
    return done
