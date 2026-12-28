"""Señal operativa del equipo GRD y categorías científicas.

La señal GRD se calcula SOLO aquí (Python) a partir de la política
transcrita en ``config/threshold-policies/expert-grd-image-v1.yaml``. El
navegador la consume ya calculada; nunca la recalcula.

Los huecos entre intervalos de la política quedan «Sin clasificación en la
política experta» y nunca se pintan como normales. Un dato vencido o
faltante tampoco produce color, ni una regla que la política pide no
automatizar (hoy, la de vientos): se muestra el dato y por qué no hay color.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml

POLICY_PATH = Path(__file__).resolve().parents[2] / "config" / "threshold-policies" / "expert-grd-image-v1.yaml"

LEVEL = {"green": "ok", "yellow": "watch", "red": "alert"}
LABEL = {
    "ok": "Condición dentro del rango operativo normal",
    "watch": "Señal operativa amarilla",
    "alert": "Señal operativa roja",
    "unclassified": "Sin clasificación en la política experta",
    "na": "Dato actual no disponible",
}
LABEL_UNCONFIRMED = "Sin color: regla por confirmar"


def load_policy(path: Path = POLICY_PATH) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _in(rule: dict, v: float) -> bool:
    lo, hi = rule.get("min"), rule.get("max")
    if lo is not None and not (v >= lo if rule.get("min_inclusive") else v > lo):
        return False
    if hi is not None and not (v <= hi if rule.get("max_inclusive") else v < hi):
        return False
    return True


def classify(rules: list[dict], v: Optional[float]) -> tuple[str, str]:
    if v is None:
        return "na", LABEL["na"]
    for r in rules:
        if "direction" in r:
            continue
        if _in(r, v):
            lvl = LEVEL[r["color"]]
            return lvl, LABEL[lvl]
    return "unclassified", LABEL["unclassified"]


def _signal(key: str, name: str, region: str, metric: str, value, units: str, period: str,
            source: str, level: str, label: str, basis: str, stale: bool, reason: str = "") -> dict:
    if stale and level not in ("na",):
        level, label = "na", LABEL["na"]
        reason = "El último dato supera su vigencia; no se usa para la señal actual."
    return {
        "reason": reason, "id": key, "name": name, "region": region, "metric": metric, "value": value,
        "units": units, "period": period, "source": source, "level": level, "label": label,
        "basis": basis, "stale": stale,
    }


NO_D20 = "No se pudo calcular el D20 de NOAA GODAS en esta corrida y no hay un dato anterior vigente."
D20_NOTE = ("La tabla GRD no indica el producto: el observatorio usa la anomalía mensual de D20 de NOAA GODAS "
            "(promedio de la región, base 1991–2020), pendiente de confirmación del equipo GRD.")
COASTAL_NOTE = ("La tabla no dice si usar el dato semanal, el mensual o el ICEN: el observatorio usa el mensual, pendiente de "
                "confirmación del equipo GRD.")
SOI_NOTE = ("La tabla no dice qué SOI usar: el observatorio usa el mensual en escala Troup, pendiente de confirmación del "
            "equipo GRD.")


#: Dónde mide cada índice del CPC. La tabla GRD dice «Niño Costero y Global»; el dato más cercano a la costa que publica
#: el CPC termina en 120°O, a más de 4000 km del Perú, y la fila lo dice.
WIND_REGIONS = (("wind_coastal", "Niño Costero: Pacífico oriental abierto (135°O–120°O), no la costa"),
                ("wind_global", "Niño Global: Pacífico central (175°O–140°O)"))


#: La regla de vientos que sabe aplicar ``_wind_level``: el signo del valor de un mes. Si el equipo GRD confirma otra cosa en
#: la política (``winds.confirmed``), la fila sigue sin color hasta que cambie el código: pintar con otra regla sería peor.
WIND_APPLIED = {
    "región exacta": "135°O–120°O (oriental) y 175°O–140°O (central), 5°N–5°S",
    "nivel de presión": "850 hPa",
    "valor observado o anomalía": "valor observado",
    "duración": "un mes",
    "cobertura": "promedio de la región",
    "magnitud mínima": "ninguna",
    "convención de signo": "positivo = del este",
}
WIND_COLOURS = "este a oeste, normal; oeste a este, rojo"


def _wind_block(rule: dict) -> str:
    """Por qué la regla de vientos no puede pintar todavía, o ``""`` si puede."""
    confirmed = rule.get("confirmed") or {}
    missing = [k for k in WIND_APPLIED if not confirmed.get(k)]
    other = {k: str(v) for k, v in confirmed.items() if k not in missing and v != WIND_APPLIED.get(k)}
    if other:
        said = "; ".join(map(": ".join, other.items()))
        return f"El equipo GRD confirmó algo que el observatorio aún no sabe aplicar ({said})"
    if rule.get("automated") is True and not missing:
        return ""
    return ": ".join(filter(None, ["La política pide no aplicar esta regla de forma automática hasta que el equipo GRD "
                                   "confirme lo que falta", ", ".join(missing)]))


def _wind_level(v: float, rule: dict) -> tuple[str, str, str]:
    """``(nivel, etiqueta, motivo)`` de un viento."""
    block = _wind_block(rule)
    if block:
        return "unclassified", LABEL_UNCONFIRMED, f"{block}. Sin color no quiere decir normal."
    level = "alert" if v < 0 else "ok"
    return level, LABEL[level], ""


def _wind_signal(key: str, region: str, x: dict, rule: dict) -> dict:
    v = x.get("value")
    if v is None:
        level, label, reason, direction = "na", LABEL["na"], "", None
    else:
        level, label, reason = _wind_level(v, rule)
        direction = "Oeste a este" if v < 0 else "Este a oeste"
    sig = _signal(key, "Vientos alisios", region, "Índice de viento alisio a 850 hPa (CPC; positivo = del este)",
                  v, "m/s", x.get("period"), x.get("source"), level, label,
                  f"{'Regla sin aplicar' if _wind_block(rule) else 'Regla'}: {WIND_COLOURS}", bool(x.get("stale")), reason)
    sig["direction"] = direction
    return sig


def grd_signals(inputs: dict, policy: Optional[dict] = None) -> dict:
    """Calcula la señal GRD por indicador.

    ``inputs`` trae, para cada clave, ``{value, period, source, stale}``:
      coastal_sst, basin_sst, wind_coastal, wind_global, d20_coastal,
      d20_global, soi_troup.
    """
    p = policy or load_policy()
    draft = ", que sigue en borrador y con puntos por confirmar" if p.get("approval_status") == "DRAFT" else ""
    out = []

    def add(key, name, region, metric, units, rules, basis, missing="", note=""):
        x = inputs.get(key) or {}
        lvl, lab = classify(rules, x.get("value"))
        reason = missing if x.get("value") is None else note
        if lvl == "unclassified":
            reason = " ".join(filter(None, ["El valor cae en un intervalo que la tabla del equipo GRD no define; "
                                            "no se asume normalidad.", note]))
        out.append(_signal(key, name, region, metric, x.get("value"), units, x.get("period"),
                           x.get("source"), lvl, lab, basis, bool(x.get("stale")), reason))

    add("coastal_sst", "Anomalía de TSM", "Niño Costero 1+2", "Anomalía mensual de TSM Niño 1+2", "degC",
        p["coastal_sst"]["rules"], "Normal −0,7 a +0,5 °C; amarillo +1,3 a +2,0 °C; rojo > +2,1 °C", note=COASTAL_NOTE)
    add("basin_sst", "Anomalía de TSM", "Niño Global 3.4", "Anomalía mensual de TSM Niño 3.4", "degC",
        p["basin_sst"]["rules"], "Normal −0,5 a +0,5 °C; amarillo > +1,0 a +1,5 °C; rojo > +1,5 °C")

    out += [_wind_signal(key, region, inputs.get(key) or {}, p["winds"]) for key, region in WIND_REGIONS]

    add("d20_coastal", "Profundidad de la termoclina (20 °C)", "Niño Costero 1+2", "Anomalía mensual de D20 en Niño 1+2 (GODAS)",
        "m", p["thermocline"]["rules"], "Normal −20 a +20 m; amarillo 30 a 50 m; rojo > 50 m", missing=NO_D20, note=D20_NOTE)
    add("d20_global", "Profundidad de la termoclina (20 °C)", "Niño Global 3.4", "Anomalía mensual de D20 en Niño 3.4 (GODAS)",
        "m", p["thermocline"]["rules"], "Normal −20 a +20 m; amarillo 30 a 50 m; rojo > 50 m", missing=NO_D20, note=D20_NOTE)
    add("soi_troup", "Índice de Oscilación del Sur", "Pacífico tropical (Tahití − Darwin)", "SOI escala Troup (×10)", "dimensionless",
        p["soi"]["rules"], "Normal −7 a +7; rojo < −7", note=SOI_NOTE)

    return {
        "policy_id": p.get("policy_id"), "policy_name": "Señal operativa del equipo GRD",
        "approval_status": p.get("approval_status"), "version": p.get("version"),
        "disclaimer": ("Interpretación operativa del observatorio según la tabla del equipo GRD" + draft + ". No equivale al sistema oficial de alertas del ENFEN ni al de NOAA."),
        "signals": out,
    }


# ---------------------------------------------------------------------------
# Categorías científicas publicadas por las instituciones
# ---------------------------------------------------------------------------
# ICEN — magnitudes según la Nota Técnica ENFEN 01-2024 (vigente desde
# diciembre de 2024). Ver docs/metodologia.md para la fuente y la regla de
# persistencia (tres meses consecutivos).
# Intervalos en °C: lado frío cerrado por abajo, lado cálido cerrado por
# arriba, Neutra cerrada en ambos extremos [−0,7; +0,5].
ICEN_CATEGORIES = [
    (lambda v: v < -1.3, "Fría fuerte", "cool"),
    (lambda v: -1.3 <= v < -1.1, "Fría moderada", "cool"),
    (lambda v: -1.1 <= v < -0.7, "Fría débil", "cool"),
    (lambda v: -0.7 <= v <= 0.5, "Neutra", "neutral"),
    (lambda v: 0.5 < v <= 1.3, "Cálida débil", "warm"),
    (lambda v: 1.3 < v <= 2.1, "Cálida moderada", "warm"),
    (lambda v: 2.1 < v <= 3.5, "Cálida fuerte", "warm"),
    (lambda v: v > 3.5, "Cálida extraordinaria", "warm"),
]
ICEN_TABLE = [
    ("Fría fuerte", "< −1,3"), ("Fría moderada", "−1,3 a < −1,1"), ("Fría débil", "−1,1 a < −0,7"),
    ("Neutra", "−0,7 a +0,5"), ("Cálida débil", "> +0,5 a +1,3"), ("Cálida moderada", "> +1,3 a +2,1"),
    ("Cálida fuerte", "> +2,1 a +3,5"), ("Cálida extraordinaria", "> +3,5"),
]


def icen_category(v: Optional[float]) -> Optional[dict]:
    if v is None:
        return None
    for test, label, tone in ICEN_CATEGORIES:
        if test(round(v, 2)):
            return {"label": f"Condición {label.lower()}", "short": label, "tone": tone}
    return None


def oni_category(v: Optional[float]) -> Optional[dict]:
    """Umbral ±0,5 °C de NOAA/CPC y sus intensidades, cada 0,5 °C (``enso/roni/strengths`` del CPC)."""
    if v is None:
        return None
    a = abs(v)
    if a < 0.5:
        return {"label": "Neutral", "tone": "neutral"}
    phase = "El Niño" if v > 0 else "La Niña"
    strength = "débil" if a < 1.0 else "moderado" if a < 1.5 else "fuerte" if a < 2.0 else "muy fuerte"
    if phase == "La Niña":
        strength = {"débil": "débil", "moderado": "moderada", "fuerte": "fuerte", "muy fuerte": "muy fuerte"}[strength]
    return {"label": f"Umbral de {phase} {strength}", "tone": "warm" if v > 0 else "cool"}


def anomaly_tone(v: Optional[float], neutral: float = 0.5) -> str:
    """Tono de una anomalía de cuenca (Niño 3.4, 3, 4, contenido de calor): umbral simétrico ±0,5 °C de NOAA/CPC
    (El Niño ≥ +0,5; La Niña ≤ −0,5)."""
    if v is None:
        return "na"
    return "warm" if v >= neutral else "cool" if v <= -neutral else "neutral"


#: Rango neutro de la costa norte (Niño 1+2): el del ICEN en la Nota Técnica ENFEN 01-2024 y el «normal» de la tabla
#: GRD, [−0,7; +0,5] °C. No es simétrico: el umbral simétrico ±0,5 de la cuenca pintaba de frío una anomalía de
#: −0,6 °C que el ENFEN y el equipo GRD llaman neutra/normal.
COASTAL_NEUTRAL = (-0.7, 0.5)


def coastal_tone(v: Optional[float]) -> str:
    """Tono de una anomalía mensual de Niño 1+2 con el rango neutro del ENFEN: cálido > +0,5, frío < −0,7 (ambos
    extremos son neutros, como en ``ICEN_CATEGORIES``). Es solo el color de la tarjeta: una anomalía mensual no es el
    ICEN (media de 3 meses) y no da categoría."""
    if v is None:
        return "na"
    r = round(v, 2)
    lo, hi = COASTAL_NEUTRAL
    return "warm" if r > hi else "cool" if r < lo else "neutral"


def icen_events(points: list[dict], min_months: int = 3) -> list[dict]:
    """Eventos El Niño Costero / La Niña Costera según la definición operacional.

    Nota Técnica ENFEN 01-2024: un evento ocurre cuando el ICEN permanece en
    condición cálida (> +0,5 °C) o fría (< −0,7 °C) al menos tres meses
    consecutivos; su magnitud es la máxima categoría alcanzada. Un evento
    que sigue abierto en el último dato se marca ``ongoing``.
    """
    events: list[dict] = []
    run: list[dict] = []
    phase = None

    def close(ongoing: bool) -> None:
        if phase and len(run) >= min_months:
            vals = [p["value"] for p in run]
            peak = max(vals) if phase == "warm" else min(vals)
            cat = icen_category(peak)
            events.append({
                "phase": phase, "name": "El Niño Costero" if phase == "warm" else "La Niña Costera",
                "start": run[0]["period"], "end": run[-1]["period"], "months": len(run),
                "peak": peak, "peakPeriod": run[vals.index(peak)]["period"],
                "magnitude": cat["short"].split()[-1] if cat else "", "ongoing": ongoing,
            })

    prev_idx = None
    for p in points:
        v = p.get("value")
        idx = int(p["period"][:4]) * 12 + int(p["period"][5:7])
        ph = None if v is None else "warm" if round(v, 2) > 0.5 else "cool" if round(v, 2) < -0.7 else None
        gap = prev_idx is not None and idx - prev_idx != 1
        if ph != phase or gap:
            close(False)
            run, phase = [], ph
        if ph:
            run.append(p)
        prev_idx = idx
    close(True)
    return events
