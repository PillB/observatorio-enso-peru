"""Parsers de productos de texto de NOAA/CPC y NOAA/PSL."""

from __future__ import annotations

import html as html_mod
import re
from datetime import date
from typing import Optional

from . import (
    COASTAL_SST_HARD, FLOAT, MON3, MONTHS_EN, FormatChanged, Parsed, check_series, fingerprint,
    norm_missing, period, trim_missing,
)

SEASON_CENTER = {
    "DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4, "AMJ": 5, "MJJ": 6,
    "JJA": 7, "JAS": 8, "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12,
}

SECTION_WORDS = ("ORIGINAL", "ANOMALY", "STANDARDIZED")


# ---------------------------------------------------------------------------
# Matrices año × 12 meses (soi, tahiti, darwin, wpac850, cpac850, epac850)
# ---------------------------------------------------------------------------
def parse_year_matrix(text: str, *, lo: float, hi: float, name: str) -> Parsed:
    """Parsea archivos CPC con una o varias secciones «AÑO + 12 valores».

    Devuelve ``data = {sección: [ {period, value} ]}``. Las secciones se
    identifican por las palabras ORIGINAL / ANOMALY / STANDARDIZED en las
    líneas de encabezado, de modo que el orden puede cambiar sin romper el
    parseo. Los valores concatenados («-3.3-999.9») se separan por regex.
    """
    sections: dict[str, list[dict]] = {}
    headers: list[str] = []
    current = None
    title_lines: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        upper = line.upper()
        words = [w for w in SECTION_WORDS if re.search(rf"\b{w}\b", upper)]
        if words and not re.match(r"^\d{4}", line):
            current = words[0].lower()
            # El mismo nombre puede repetirse (p. ej. dos tablas «ANOMALY»).
            base, k = current, 2
            while current in sections:
                current = f"{base}_{k}"
                k += 1
            sections[current] = []
            headers.append(current)
            continue
        m = re.match(r"^(\d{4})(.*)$", line)
        if not m:
            if not current:
                title_lines.append(line)
            continue
        if current is None:
            current = "data"
            sections[current] = []
            headers.append(current)
        year = int(m.group(1))
        vals = FLOAT.findall(m.group(2))
        if not 1 <= len(vals) <= 12:
            continue
        for i, v in enumerate(vals):
            sections[current].append({
                "period": period(year, i + 1),
                "value": norm_missing(float(v), -999.0),
            })
    if not sections:
        raise FormatChanged(f"{name}: no se encontraron filas AÑO + meses")
    warnings: list[str] = []
    out = {}
    for key, pts in sections.items():
        pts = trim_missing(pts)
        if not pts:
            continue
        warnings += check_series(pts, lo=lo, hi=hi, name=f"{name}/{key}")
        out[key] = pts
    fp = fingerprint(name, "|".join(headers), " ".join(title_lines[:2]))
    return Parsed(out, fp, warnings, {"sections": headers, "title": " ".join(title_lines[:2])})


# ---------------------------------------------------------------------------
# RONI / ONI (temporadas de 3 meses)
# ---------------------------------------------------------------------------
def parse_seasonal(text: str, *, name: str = "roni") -> Parsed:
    """Parsea RONI.ascii.txt u oni.ascii.txt.

    La columna de anomalía se localiza por el nombre «ANOM» en la cabecera
    (en ONI hay además una columna TOTAL). El periodo publicado es el mes
    central de la temporada (DJF → enero).
    """
    header = None
    pts: list[dict] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split()
        if parts[0].upper() in ("SEAS", "SEASON"):
            header = [p.upper() for p in parts]
            continue
        if parts[0].upper() not in SEASON_CENTER or len(parts) < 3:
            continue
        idx = header.index("ANOM") if header and "ANOM" in header else len(parts) - 1
        try:
            yr = int(parts[1])
            v = float(parts[idx])
        except (ValueError, IndexError):
            continue
        center = SEASON_CENTER[parts[0].upper()]
        y = yr
        # NDJ: el mes central (diciembre) pertenece al año indicado.
        pts.append({"period": period(y, center), "value": norm_missing(v, -99.0),
                    "season": parts[0].upper()})
    if header is None:
        raise FormatChanged(f"{name}: falta la cabecera SEAS/YR/ANOM")
    pts = trim_missing(pts)
    warnings = check_series(pts, lo=-4.5, hi=4.5, name=name)
    return Parsed(pts, fingerprint(name, " ".join(header)), warnings, {"header": header, **_unread_seasons(text, name)})


def _unread_seasons(text: str, name: str) -> dict:
    """``unread-row`` (en ``meta["events"]``) por los renglones con un trimestre desconocido."""
    unread = [l.strip() for l in text.splitlines() if _unknown_season(l.split())]
    if not unread:
        return {}
    events: list[tuple[str, str, str]] = []
    events.append(("parse", "unread-row", f"{name}: {len(unread)} renglón(es) con año y valor pero con un "
                                          f"trimestre desconocido («{unread[0][:40]}»): no se leyeron."))
    return {"events": events}


def _unknown_season(parts: list[str]) -> bool:
    """«SNO 2026 1.20»: tres letras, un año y un número, pero no un trimestre móvil conocido. Antes el renglón se
    saltaba en silencio y, si era el primero o el último, la serie perdía ese mes sin aviso (prueba de estrés del
    14 dic 2026)."""
    return (len(parts) >= 3 and len(parts[0]) == 3 and parts[0].isalpha() and parts[0].upper() not in SEASON_CENTER
            and parts[1].isdigit() and len(parts[1]) == 4)


# ---------------------------------------------------------------------------
# Niño 3.4 mensual de CPC con ERSSTv6 (detrend.nino34.ascii.txt, Rnino34.ascii.txt)
# ---------------------------------------------------------------------------
def parse_monthly_anom(text: str, *, name: str) -> Parsed:
    """Serie mensual «YR MON … ANOM» de CPC: ``detrend.nino34.ascii.txt`` (Niño 3.4 ERSSTv6 con la climatología
    del ONI, ``YR MON TOTAL ClimAdjust ANOM``) y ``Rnino34.ascii.txt`` (Niño 3.4 relativo, la serie mensual del RONI,
    ``YR MTH ANOM``). La columna se busca por el nombre «ANOM» en la cabecera, no por posición. Desde 2026 son los
    reemplazos de ``ersst5.nino.mth.91-20.ascii``, que CPC dejó de actualizar en junio y quitó de su índice."""
    cols, pts = None, []
    for raw in text.splitlines():
        parts = raw.split()
        if parts and parts[0].upper() in ("YR", "YEAR"):
            cols = [c.upper() for c in parts]
            continue
        if cols is None or len(parts) != len(cols) or not re.fullmatch(r"\d{4}", parts[0]):
            continue
        pts.append({"period": period(int(parts[0]), int(parts[1])),
                    "value": norm_missing(_num_or_fail(parts[cols.index("ANOM")], name), -99.0)})
    if not cols or "ANOM" not in cols:
        raise FormatChanged(f"{name}: falta la cabecera «YR MON … ANOM»")
    pts = trim_missing(pts)
    warnings = check_series(pts, lo=-4.5, hi=4.5, name=name)
    return Parsed(pts, fingerprint(name, " ".join(cols)), warnings, {"columns": cols})


def _num_or_fail(tok: str, name: str) -> float:
    try:
        return float(tok)
    except ValueError:
        raise FormatChanged(f"{name}: valor no numérico «{tok}» (¿coma decimal u otro centinela?)") from None


# ---------------------------------------------------------------------------
# Tablas mensuales de regiones Niño (ersst5.nino.mth.91-20.ascii, sstoi.indices)
# ---------------------------------------------------------------------------
REGION_ALIASES = {
    "NINO1+2": "nino12", "NINO12": "nino12", "NINO3": "nino3",
    "NINO4": "nino4", "NINO3.4": "nino34", "NINO34": "nino34",
}


def parse_nino_monthly(text: str, *, name: str) -> Parsed:
    """Tabla «YR MON NINO1+2 ANOM NINO3 ANOM ...».

    El orden de las columnas difiere entre productos (en sstoi y ERSST
    Niño 4 va antes que Niño 3.4), por eso se mapean por nombre: cada
    columna «ANOM» pertenece a la región inmediatamente anterior.
    """
    cols: Optional[list[str]] = None
    out: dict[str, list[dict]] = {}
    sst: dict[str, list[dict]] = {}
    for raw in text.splitlines():
        parts = raw.split()
        if not parts:
            continue
        if parts[0].upper() in ("YR", "YEAR"):
            cols = [p.upper() for p in parts]
            continue
        if cols is None or not re.fullmatch(r"\d{4}", parts[0]):
            continue
        _nino_row(parts, cols, name, out, sst)
    if not cols or "nino12" not in out or "nino34" not in out:
        raise FormatChanged(f"{name}: no se reconocen las columnas de regiones Niño")
    warnings = _trim_nino_series(out, sst, name)
    return Parsed({"anom": out, "sst": sst}, fingerprint(name, " ".join(cols)), warnings, {"columns": cols})


def _nino_row(parts: list[str], cols: list[str], name: str, out: dict[str, list[dict]],
              sst: dict[str, list[dict]]) -> None:
    """Añade a ``sst`` y ``out`` los valores de una fila «YR MON ...» (cada «ANOM» es de la región anterior)."""
    if len(parts) != len(cols):
        return
    y, mth = int(parts[0]), int(parts[1])
    region = None
    for c, v in zip(cols[2:], parts[2:]):
        try:
            val = norm_missing(float(v), -99.0)
        except ValueError:
            raise FormatChanged(f"{name}: valor no numérico «{v}» en la columna {c} de {y}-{mth:02d} "
                                "(¿coma decimal u otro centinela?)") from None
        if c in REGION_ALIASES:
            region = REGION_ALIASES[c]
            sst.setdefault(region, []).append({"period": period(y, mth), "value": val})
        elif c == "ANOM" and region:
            out.setdefault(region, []).append({"period": period(y, mth), "value": val})


def _trim_nino_series(out: dict[str, list[dict]], sst: dict[str, list[dict]], name: str) -> list[str]:
    """Recorta los faltantes de los extremos de cada serie y devuelve los avisos de las anomalías."""
    warnings: list[str] = []
    for k in list(out):
        out[k] = trim_missing(out[k])
        warnings += check_series(out[k], lo=-6.0, hi=7.0, name=f"{name}/{k}",
                                 hard=COASTAL_SST_HARD if k == "nino12" else None)
    for k in list(sst):
        sst[k] = trim_missing(sst[k])
    return warnings


# ---------------------------------------------------------------------------
# Semanal OISST (wksst9120.for)
# ---------------------------------------------------------------------------
WEEK_RE = re.compile(r"^\s*(\d{1,2})([A-Za-z]{3})(\d{4})\s+(.*)$")


def parse_weekly(text: str, *, name: str = "wksst") -> Parsed:
    """Índices semanales de TSM (semana centrada en miércoles).

    Devuelve por región una lista de {date, sst, anom}. La cabecera indica
    el orden de regiones; si falta, se asume el orden histórico
    Niño1+2, Niño3, Niño3.4, Niño4. La línea «Weekly SST data starts...»
    no se usa para nada estructural.
    """
    order = ["nino12", "nino3", "nino34", "nino4"]
    head = ""
    base = ""
    out: dict[str, list[dict]] = {r: [] for r in order}
    for raw in text.splitlines():
        u = raw.upper()
        if "NINO" in u and not WEEK_RE.match(raw):
            found = re.findall(r"NINO\s*(1\+2|3\.4|34|3|4)", u)
            if len(found) >= 4:
                order = [REGION_ALIASES["NINO" + f.replace(" ", "")] for f in found[:4]]
                head = " ".join(found)
                out = {r: [] for r in order}
            continue
        if "STARTS" in u:
            base = raw.strip()
            continue
        m = WEEK_RE.match(raw)
        if not m:
            continue
        d, mon, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        if mon not in MON3:
            continue
        vals = re.findall(r"-?\d+\.\d", m.group(4))
        if len(vals) < 8:
            continue
        iso = date(y, MON3[mon], d).isoformat()
        for i, region in enumerate(order):
            s, a = float(vals[2 * i]), float(vals[2 * i + 1])
            if s < -50 or a < -50:
                continue
            out[region].append({"date": iso, "sst": s, "anom": a})
    if not out.get("nino12") or not out.get("nino34"):
        raise FormatChanged(f"{name}: no se reconocen filas semanales")
    warnings = []
    for region, pts in out.items():
        dates = [p["date"] for p in pts]
        if dates != sorted(dates) or len(set(dates)) != len(dates):
            raise FormatChanged(f"{name}/{region}: fechas desordenadas o duplicadas")
        for p in pts:
            if not (-6 <= p["anom"] <= 8 and 10 <= p["sst"] <= 35):
                warnings.append(f"{name}/{region}: valor implausible {p}")
    return Parsed(out, fingerprint(name, head, "weekly"), warnings,
                  {"base": base, "regions": order, **_clim_breaks(out, name)})


#: La climatología semanal (TSM − anomalía) de una semana a la siguiente: en 1981–2026 nunca se movió más de 0,5 °C
#: (Niño 1+2, enero; 0,3 en las otras regiones), con los dos valores redondeados a 0,1. Más que esto es un renglón
#: editado: un punto decimal corrido en la anomalía (1.1 → 0.1) o una TSM cambiada sin su anomalía, que la guardia de
#: regresión (que compara la anomalía) no veía (prueba de estrés del 14 dic 2026).
WEEKLY_CLIM_STEP = 0.7


def _clim_breaks(out: dict[str, list[dict]], name: str) -> dict:
    """``weekly-clim-break`` (en ``meta["events"]``) por las semanas cuya climatología salta respecto de la anterior."""
    bad = [(r, b["date"], a["sst"] - a["anom"], b["sst"] - b["anom"]) for r, pts in out.items()
           for a, b in zip(pts, pts[1:])
           if (date.fromisoformat(b["date"]) - date.fromisoformat(a["date"])).days == 7
           and round(abs((b["sst"] - b["anom"]) - (a["sst"] - a["anom"])), 6) > WEEKLY_CLIM_STEP]
    if not bad:
        return {}
    r, d, ca, cb = bad[-1]
    events: list[tuple[str, str, str]] = []
    events.append(("validate", "weekly-clim-break", f"{name}: en {len(bad)} semana(s) la TSM y la anomalía no cuadran "
                                                    f"con la semana anterior (la última: {r} {d}, climatología "
                                                    f"{ca:.1f} → {cb:.1f} °C). Un renglón editado o un punto decimal "
                                                    "corrido: revisar el archivo de CPC."))
    return {"events": events}


# ---------------------------------------------------------------------------
# PSL «long» CSV
# ---------------------------------------------------------------------------
def parse_psl_csv(text: str, *, name: str) -> Parsed:
    pts = []
    header = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^(\d{4})-(\d{1,2})(?:-\d{1,2})?\s*,\s*(-?\d+(?:\.\d+)?)", line)
        if not m:
            if not pts and not header:
                header = line
            continue
        v = norm_missing(float(m.group(3)), -99.0)
        pts.append({"period": period(int(m.group(1)), int(m.group(2))), "value": v})
    pts = trim_missing(pts)
    warnings = check_series(pts, lo=-6.0, hi=7.0, name=name)
    return Parsed(pts, fingerprint(name, header.split("missing")[0].strip()), warnings, {"header": header})


def parse_psl_matrix(text: str, *, name: str) -> Parsed:
    """Formato «correlation» de PSL (``nina1.anom.data``): una línea con el
    primer y el último año, filas «año + 12 valores» (-99.99 = sin dato) y un
    pie con el producto y la base de la anomalía («Anomaly from 1981-2010»).
    """
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if not lines or not re.fullmatch(r"\d{4}\s+\d{4}", lines[0]):
        raise FormatChanged(f"{name}: falta la línea de años inicial")
    y0, y1 = (int(x) for x in lines[0].split())
    pts, footer = _psl_matrix_rows(lines[1:], name)
    meta = _psl_matrix_footer(footer, name)
    pts = trim_missing(pts)
    if not pts or pts[0]["period"][:4] != str(y0) or int(pts[-1]["period"][:4]) != y1:
        raise FormatChanged(f"{name}: los años de las filas no coinciden con la cabecera {y0}-{y1}")
    warnings = check_series(pts, lo=-6, hi=8, name=name, hard=COASTAL_SST_HARD if name.endswith("nino12") else None)
    return Parsed(pts, fingerprint(name, "psl-matrix", meta["product"]), warnings, meta)


def _psl_matrix_rows(lines: list[str], name: str) -> tuple[list[dict], list[str]]:
    """Puntos de las filas «año + 12 valores» y las demás líneas (el pie) de una matriz de PSL."""
    pts: list[dict] = []
    footer: list[str] = []
    for line in lines:
        parts = line.split()
        if re.fullmatch(r"\d{4}", parts[0]) and len(parts) == 13:
            y = int(parts[0])
            for m, v in enumerate(parts[1:], start=1):
                try:
                    pts.append({"period": period(y, m), "value": norm_missing(float(v), -99.0)})
                except ValueError:
                    raise FormatChanged(f"{name}: valor no numérico «{v}» en {y}-{m:02d} "
                                        "(¿coma decimal u otro centinela?)") from None
        else:
            footer.append(line)
    return pts, footer


def _psl_matrix_footer(footer: list[str], name: str) -> dict:
    """Producto y base de la anomalía que indica el pie de una matriz de PSL."""
    tail = " ".join(footer)
    base = re.search(r"Anomaly from (\d{4})\s*-\s*(\d{4})", tail, re.I)
    product = re.search(r"ERSST\s*V(\d+)", tail, re.I)
    if not base or not product:
        raise FormatChanged(f"{name}: el pie no indica el producto o la base de la anomalía")
    return {"product": f"ERSSTv{product.group(1)}", "base": (int(base.group(1)), int(base.group(2)))}


def rebase_anomalies(points: list[dict], base: tuple[int, int]) -> list[dict]:
    """Cambia la base de una anomalía mensual restando, para cada mes del
    año, su media en el nuevo periodo base (exacto para anomalías lineales)."""
    by_m: dict[int, list[float]] = {}
    for p in points:
        if p["value"] is not None and base[0] <= int(p["period"][:4]) <= base[1]:
            by_m.setdefault(int(p["period"][5:7]), []).append(p["value"])
    if len(by_m) < 12 or any(len(v) < (base[1] - base[0] + 1) for v in by_m.values()):
        raise FormatChanged(f"faltan datos para la base {base[0]}–{base[1]}")
    mu = {m: sum(v) / len(v) for m, v in by_m.items()}
    return [{"period": p["period"], "value": None if p["value"] is None else round(p["value"] - mu[int(p["period"][5:7])], 2)}
            for p in points]


# ---------------------------------------------------------------------------
# ENSO Diagnostic Discussion (HTML)
# ---------------------------------------------------------------------------
NOAA_STATUSES = [
    ("final el niño advisory", "Final El Niño Advisory", "final_nino"),
    ("final la niña advisory", "Final La Niña Advisory", "final_nina"),
    ("el niño advisory", "El Niño Advisory", "nino_advisory"),
    ("la niña advisory", "La Niña Advisory", "nina_advisory"),
    ("el niño watch", "El Niño Watch", "nino_watch"),
    ("la niña watch", "La Niña Watch", "nina_watch"),
    ("not active", "Not Active", "not_active"),
]

DATE_EN = re.compile(r"\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\b", re.I)
DATE_EN_US = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),?\s+(\d{4})\b", re.I)


def html_to_text(doc: str) -> str:
    doc = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", doc)
    doc = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h\d>|</li>", "\n", doc)
    doc = re.sub(r"<[^>]+>", " ", doc)
    doc = html_mod.unescape(doc).replace("\xa0", " ")
    doc = re.sub(r"[ \t]+", " ", doc)
    return re.sub(r"\n\s*\n+", "\n", doc).strip()


def _date_en(s: str) -> Optional[str]:
    m = DATE_EN.search(s)
    if m:
        return date(int(m.group(3)), MONTHS_EN[m.group(2).lower()], int(m.group(1))).isoformat()
    m = DATE_EN_US.search(s)
    if m:
        return date(int(m.group(3)), MONTHS_EN[m.group(1).lower()], int(m.group(2))).isoformat()
    return None


def parse_enso_discussion(doc: str) -> Parsed:
    """Extrae estado, fecha, sinopsis y próxima emisión del boletín mensual."""
    if "<html" in doc[:5000].lower() and "</html" not in doc[-20000:].lower():
        # Una copia cortada conserva el estado y pierde la sinopsis y la próxima emisión: se publicaba a medias sin
        # aviso (``tools/drift_sim.py``, mutación ``truncate``). Las nueve copias de 2016 a 2026 cierran.
        raise FormatChanged("ensodisc: la página no cierra (</html>): llegó cortada")
    text = re.sub(r"\s+", " ", html_to_text(doc))
    m = re.search(r"Alert System Status\s*:?\s*(.{3,120}?)\s*Synopsis", text, re.I)
    if not m:
        raise FormatChanged("ensodisc: no se encontró «ENSO Alert System Status»")
    raw_status = m.group(1).strip(" .;:")
    low = raw_status.lower().replace("nino", "niño").replace("nina", "niña")
    statuses = [(label, code) for key, label, code in NOAA_STATUSES if key in low]
    if not statuses:
        raise FormatChanged(f"ensodisc: estado no reconocido «{raw_status}»")
    labels, codes = _distinct_statuses(statuses)
    issued = _issued_date(text[: m.start()])
    synopsis, synopsis_warning = _synopsis_any(doc, text[m.end() - 9:])
    next_issue = _next_issue(text)
    values = _weekly_values(text)
    warnings = [] if issued else ["ensodisc: no se pudo leer la fecha de emisión"]
    warnings += [synopsis_warning] if synopsis_warning else []
    if not next_issue:
        # Todas las discusiones la anuncian; sin ella el calendario del sitio (``freshness``) espera la siguiente a ciegas.
        warnings.append("ensodisc: no se pudo leer la fecha de la próxima discusión («next ENSO Diagnostics Discussion "
                        "is scheduled for …»)")
    data = {
        "status": " / ".join(labels), "codes": codes, "raw_status": raw_status,
        "issued": issued, "synopsis": synopsis, "next_issue": next_issue,
        "weekly_values_in_text": values,
    }
    return Parsed(data, fingerprint("ensodisc", "Alert System Status", "Synopsis"), warnings)


def _distinct_statuses(statuses: list[tuple[str, str]]) -> tuple[list[str], list[str]]:
    """Etiquetas y códigos sin repetir ni los contenidos en otro («Advisory» dentro de «Final … Advisory»)."""
    # Puede haber dos estados simultáneos («Final La Niña Advisory / El Niño Watch»).
    seen, labels, codes = set(), [], []
    for label, code in statuses:
        if any(label in other and label != other for other, _ in statuses):
            continue
        if label not in seen:
            seen.add(label)
            labels.append(label)
            codes.append(code)
    return labels, codes


def _issued_date(head: str) -> Optional[str]:
    """Fecha de emisión: la de «issued by …» o, si no, la última del texto previo al estado."""
    im = re.search(r"issued by.{0,80}?(\d{1,2}\s+\w+\s+\d{4})", head, re.I)
    return _date_en(im.group(1)) if im else _date_en(head[-200:])


# ``<strong>`` en todas las copias (2016 a 2026); ``<b>`` es el mismo énfasis en otra etiqueta y CPC ya la usa en otras
# páginas: con solo ``<strong>``, ese cambio devolvía en silencio la sinopsis que sigue con el primer párrafo.
_SYNOPSIS_HTML_RE = re.compile(r"Synopsis\s*:\s*(?:</u>|</b>|</strong>)?(?:\s|&nbsp;|<[^>]*>)*?<(strong|b)\b[^>]*>(.*?)</\1\s*>",
                               re.I | re.S)
# Sin negrita, el párrafo que contiene «Synopsis:» es el límite (``</p>``, otro ``<p>`` o el fin de la celda).
_SYNOPSIS_PARA_RE = re.compile(r"Synopsis\s*:(.*?)(?:</p\s*>|<p\b|</td\s*>)", re.I | re.S)


def _synopsis_html(doc: str) -> str:
    """La sinopsis es el ``<strong>`` que sigue a «Synopsis:» en todas las discusiones (2016 a 2026). Leída del texto
    plano, sin ese límite, una sinopsis corta seguía con el primer párrafo de la discusión hasta «[Fig» y el sitio lo
    mostraba como «Síntesis de NOAA» (copias de 2022-06 y 2026-10)."""
    sm = _SYNOPSIS_HTML_RE.search(doc)
    return _synopsis("Synopsis: " + re.sub(r"\s+", " ", html_to_text(sm.group(2))).strip()) if sm else ""


def _synopsis_any(doc: str, text_tail: str) -> tuple[str, Optional[str]]:
    """Sinopsis y, si no vino en negrita, el aviso de que se leyó con un límite más débil (no se calla el cambio)."""
    found = _synopsis_html(doc)
    if found:
        return found, None
    pm = _SYNOPSIS_PARA_RE.search(doc)
    para = _synopsis("Synopsis: " + re.sub(r"\s+", " ", html_to_text(pm.group(1))).strip()) if pm else ""
    return (para or _synopsis(text_tail)), ("ensodisc: la sinopsis ya no viene en negrita (<strong>/<b>) tras "
                                            "«Synopsis:»; se leyó hasta el fin de su párrafo. Revise que el sitio no "
                                            "muestre parte de la discusión como «Síntesis de NOAA».")


def _synopsis(text: str) -> str:
    """Sinopsis del boletín (solo su primera oración si pasa de 400 caracteres)."""
    sm = re.search(r"Synopsis\s*:\s*(.+?)(?:\s{2,}|\[Fig|$)", text, re.I)
    synopsis = sm.group(1).strip() if sm else ""
    return re.split(r"(?<=[.!?])\s", synopsis, maxsplit=1)[0] if len(synopsis) > 400 else synopsis


def _next_issue(text: str) -> Optional[str]:
    """Fecha anunciada de la próxima discusión, o ``None``."""
    nm = re.search(r"next ENSO Diagnostics? Discussion is scheduled for\s+(.{6,40}?)\.", text, re.I)
    return _date_en(nm.group(1)) if nm else None


def _weekly_values(text: str) -> dict[str, float]:
    """Anomalías semanales por región citadas en el texto («+0.5°C in Niño-3.4»)."""
    values = {}
    for region, pat in (("nino34", r"([+-]?\d\.\d)\s*°?C?\s*in\s*Niño-?3\.4"),
                        ("nino3", r"([+-]?\d\.\d)\s*°?C?\s*in\s*Niño-?3(?!\.)"),
                        ("nino12", r"([+-]?\d\.\d)\s*°?C?\s*in\s*Niño-?1\+2"),
                        ("nino4", r"([+-]?\d\.\d)\s*°?C?\s*in\s*Niño-?4")):
        vm = re.search(pat, text, re.I)
        if vm:
            values[region] = float(vm.group(1))
    return values


def parse_heat_content(text: str) -> Parsed:
    """Índice de contenido de calor de los 300 m superiores (CPC/GODAS).

    Formato: «YR MON 130E-80W 160E-80W 180W-100W» con anomalías en °C
    (climatología 1981–2010). Las columnas se asignan por el encabezado.
    """
    lines = [l for l in text.splitlines() if l.strip()]
    head_i = next((i for i, l in enumerate(lines) if re.match(r"\s*YR\s+MON", l, re.I)), None)
    if head_i is None:
        raise FormatChanged("heat-content: no se encontró el encabezado «YR MON»")
    cols = lines[head_i].split()[2:]
    keys = {c: "heat_" + re.sub(r"[^0-9a-z]", "", c.lower()) for c in cols}
    out: dict[str, list] = {k: [] for k in keys.values()}
    for l in lines[head_i + 1:]:
        parts = l.split()
        if len(parts) < 2 + len(cols) or not parts[0].isdigit():
            continue
        y, m = int(parts[0]), int(parts[1])
        for c, v in zip(cols, parts[2:]):
            try:
                val = float(v)
            except ValueError:
                val = None
            out[keys[c]].append({"period": period(y, m), "value": None if val is not None and val <= -99 else val})
    warnings = []
    for k, pts in out.items():
        out[k] = trim_missing(pts)
        warnings += check_series(out[k], lo=-6, hi=6, name=k)
    if not any(out.values()):
        raise FormatChanged("heat-content: sin filas de datos")
    climo = re.search(r"(\d{4})-(\d{4})\s+Climatology", lines[0], re.I)
    return Parsed(out, fingerprint("heat-content", *cols), warnings,
                  {"climatology": f"{climo.group(1)}–{climo.group(2)}" if climo else ""})
