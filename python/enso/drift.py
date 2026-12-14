"""Guardia de regresión: compara lo que se acaba de leer de una fuente con lo publicado la vez anterior.

Los lectores (``enso.feeds``) validan la forma de cada respuesta (cabeceras, rangos físicos, meses ordenados), pero una
respuesta puede tener la forma correcta y aun así ser peor que la de ayer sin que nada falle:

* **Historia recortada** (``series-shrunk``): la fuente sirve un archivo truncado o el lector deja de leer un bloque y
  la serie pierde puntos. ``check_series`` solo exige 12.
* **Último periodo hacia atrás** (``series-regressed``): un espejo, una caché o una copia vieja de un recolector trae
  un archivo anterior. El dato saldría marcado con su edad real, pero el sitio «retrocedería» sin explicación.
* **Historia reescrita** (``history-rewritten``): una columna corrida o una base climática nueva cambia valores de
  hace años. Las fuentes revisan los últimos meses (ONI, ERSST, GODAS), no la historia antigua.
* **Serie que desaparece** (``series-missing``): una región o bloque que ayer estaba y hoy no.

Todas son advertencias: se publican en el registro de la corrida y abren un issue (``tools.sync_issues``). La
función es pura (datos → incidencias), sin red, y la prueban ``tests/test_drift.py`` y las copias reales de
``tests/fixtures/sources/history``.
"""

from __future__ import annotations

from typing import Any, Iterator, Optional

#: Puntos que una serie puede perder sin aviso (la fuente reacomoda el final: meses provisionales que se quitan).
SHRINK_TOLERANCE = 2
#: Los últimos meses se revisan con normalidad (ONI y RONI 2–3 estaciones, ERSST unos meses, GODAS hasta un año).
RECENT_POINTS = 24
#: Cambio que cuenta como reescritura en un punto antiguo, en las unidades de la serie, y fracción de puntos
#: antiguos que tienen que cambiar para avisar (un valor corregido suelto no es un cambio de formato).
REWRITE_DELTA = 0.25
REWRITE_FRACTION = 0.02
REWRITE_MIN_POINTS = 3
#: Un valor ya publicado que vuelve con el signo cambiado y la misma magnitud (|nuevo + anterior| ≤ 10 % de
#: |anterior|) no es una revisión: es un signo perdido o agregado (un «−» que se come una conversión, una columna de
#: «diferencia» leída al revés). Vale también para los meses recientes, que sí se revisan, y solo desde |0,5|: cerca
#: de cero, una revisión real puede cruzar el cero.
MIRROR_MIN = 0.5
MIRROR_TOLERANCE = 0.10


def _key(p: dict) -> Optional[str]:
    k = p.get("period") or p.get("date")
    return k if isinstance(k, str) else None


def _value(p: dict) -> Optional[float]:
    for name in ("value", "anom"):
        v = p.get(name)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(v)
    return None


def series(data: Any, path: str = "") -> Iterator[tuple[str, list[dict]]]:
    """Las series de una fuente: cada lista de puntos con ``period`` o ``date`` (y ``value`` o ``anom``), con su ruta
    dentro de ``data`` (``anom.nino12``, ``original``…). Lo demás (textos, listados de documentos) se ignora."""
    if isinstance(data, list):
        # Un punto suelto sin periodo (un lector con un error) no convierte la serie en «desaparecida»: basta con
        # que la mayoría tenga periodo; los que no lo tienen no se comparan.
        keyed = [p for p in data if isinstance(p, dict) and _key(p)]
        if data and len(keyed) * 2 > len(data) and any(_value(p) is not None for p in keyed):
            yield path or "$", keyed
        return
    if isinstance(data, dict):
        for k, v in data.items():
            yield from series(v, f"{path}.{k}" if path else str(k))


def compare(previous: Any, current: Any, source: str = "") -> list[tuple[str, str]]:
    """(código, mensaje) por cada regresión de ``current`` frente a ``previous`` (los ``data`` de las dos lecturas)."""
    old = dict(series(previous))
    new = dict(series(current))
    out: list[tuple[str, str]] = []
    label = f"{source}: " if source else ""
    for name, before in old.items():
        after = new.get(name)
        if after is None:
            out.append(("series-missing", f"{label}la serie «{name}» ({len(before)} puntos) ya no aparece en la respuesta."))
            continue
        if len(after) < len(before) - SHRINK_TOLERANCE:
            out.append(("series-shrunk", f"{label}la serie «{name}» pasó de {len(before)} a {len(after)} puntos: la "
                                         "respuesta viene recortada o el lector dejó de leer una parte."))
        last_before = max((_key(p) for p in before if _value(p) is not None), default=None)
        last_after = max((_key(p) for p in after if _value(p) is not None), default=None)
        if last_before and last_after and last_after < last_before:
            out.append(("series-regressed", f"{label}el último dato de «{name}» retrocedió de {last_before} a "
                                            f"{last_after}: la respuesta es más vieja que la publicada (espejo, caché "
                                            "o copia atrasada)."))
        prev_vals = {_key(p): _value(p) for p in before}
        keys = sorted(k for k in prev_vals if k)
        cutoff = keys[-RECENT_POINTS] if len(keys) > RECENT_POINTS else None
        out += _mirrored(prev_vals, after, label, name)
        out += _holes(before, after, label, name)
        out += _point_changes(prev_vals, after, keys, label, name)
        if cutoff is None:
            continue
        old_pts = changed = 0
        worst = None
        for p in after:
            k, v = _key(p), _value(p)
            if k is None or k >= cutoff or k not in prev_vals:
                continue
            pv = prev_vals[k]
            if pv is None or v is None:
                continue
            old_pts += 1
            d = round(abs(v - pv), 6)  # 0,25 exacto no cuenta (sin el redondeo, 2,61−2,36 da 0,2500000001)
            if d > REWRITE_DELTA:
                changed += 1
                if worst is None or d > worst[2]:
                    worst = (k, pv, d, v)
        if old_pts and changed >= REWRITE_MIN_POINTS and changed / old_pts > REWRITE_FRACTION:
            k, pv, _, v = worst
            out.append(("history-rewritten", f"{label}{changed} de {old_pts} valores antiguos de «{name}» cambiaron más "
                                             f"de {REWRITE_DELTA} (el mayor: {k}, {pv:+.2f} → {v:+.2f}): columna corrida, "
                                             "otra base climática u otra variable. Revisar antes de confiar en la serie."))
    return out


#: Un solo valor antiguo que cambia más que esto (en las unidades de la serie: °C, m/s, hPa o desviaciones estándar)
#: no es una revisión: en el archivo de 2026 de las fuentes, las revisiones de meses antiguos no pasaron de 0,6. La
#: regla de ``history-rewritten`` pide varios puntos (una columna corrida); esta ve una edición suelta (prueba de
#: estrés del 14 dic 2026: un ICEN antiguo (noviembre de 1972, +1,94) subido entre 1,2 y 3 °C pasaba sin aviso).
POINT_DELTA = 1.0
#: Los últimos periodos sí pueden moverse más (un mes preliminar: CPC corrigió el viento de setiembre de 2026 en el
#: Pacífico occidental de −2,1 a −1,0 m/s al publicar octubre).
POINT_RECENT = 3


def _point_changes(prev_vals: dict, after: list[dict], keys: list[str], label: str,
                   name: str) -> list[tuple[str, str]]:
    """``history-point-changed``: valores (salvo los ``POINT_RECENT`` últimos) que cambiaron más de ``POINT_DELTA``."""
    if len(keys) <= POINT_RECENT:
        return []
    cutoff = keys[-POINT_RECENT]
    big = [(k, prev_vals[k], v) for p in after if (k := _key(p)) and k < cutoff and (v := _value(p)) is not None
           and prev_vals.get(k) is not None and round(abs(v - prev_vals[k]), 6) > POINT_DELTA]
    if not big:
        return []
    k, pv, v = max(big, key=lambda b: abs(b[2] - b[1]))
    out: list[tuple[str, str]] = []
    out.append(("history-point-changed", f"{label}{len(big)} valor(es) antiguo(s) de «{name}» cambiaron más de "
                                      f"{POINT_DELTA} (el mayor: {k}, {pv:+.2f} → {v:+.2f}). Una revisión no mueve "
                                      "tanto un mes viejo: revisar el archivo de la fuente."))
    return out


def _holes(before: list[dict], after: list[dict], label: str, name: str) -> list[tuple[str, str]]:
    """``series-hole``: periodos que ayer estaban y hoy faltan en medio de la serie (no en las puntas, que la fuente
    reacomoda). Un renglón que el lector ya no entiende (un «−» tipográfico, un número cortado) se saltaba en
    silencio y la serie perdía ese mes sin que ``series-shrunk`` (tolerancia de 2) lo viera."""
    now = {k for p in after if (k := _key(p))}
    if not now:
        return []
    lo, hi = min(now), max(now)
    gone = sorted(k for p in before if (k := _key(p)) and lo < k < hi and k not in now)
    if not gone:
        return []
    out: list[tuple[str, str]] = []
    out.append(("series-hole", f"{label}faltan {len(gone)} periodo(s) en medio de «{name}» que la publicación anterior "
                            f"tenía (p. ej. {gone[0]}): un renglón que no se leyó o que la fuente quitó."))
    return out


def _mirrored(prev_vals: dict, after: list[dict], label: str, name: str) -> list[tuple[str, str]]:
    """``recent-sign-flip``: valores ya publicados que vuelven como su espejo (mismo tamaño, otro signo)."""
    flips = []
    for p in after:
        k, v = _key(p), _value(p)
        pv = prev_vals.get(k)
        if v is None or pv is None or abs(pv) < MIRROR_MIN:
            continue
        if round(abs(v + pv), 6) <= MIRROR_TOLERANCE * abs(pv):
            flips.append((k, pv, v))
    if not flips:
        return []
    k, pv, v = flips[-1]
    out: list[tuple[str, str]] = []
    out.append(("recent-sign-flip", f"{label}{len(flips)} valores ya publicados de «{name}» volvieron con el signo cambiado "
                                 f"(el último: {k}, {pv:+.2f} → {v:+.2f}). Una revisión no da el valor espejo: revisar "
                                 "la fuente (signo perdido o agregado) antes de confiar en la serie."))
    return out


#: Dos cálculos del mismo producto con otra climatología (Niño 3.4 ERSSTv6 de PSL llevado a 1991–2020 y el de CPC con
#: la base del ONI) difieren en una constante por mes del calendario: en 2015–2026, ±0,01 °C. Un mes reciente que se
#: aparta de esa constante más de ``OFFSET_TOLERANCE`` es una caja de longitudes corrida, un mes no revisado en uno de
#: los dos o un error de una fuente (PSL corrigió su caja de Niño 3.4 en noviembre de 2026 sin avisar).
OFFSET_TOLERANCE = 0.10
OFFSET_YEARS = 10
OFFSET_RECENT = 24


def offset_breaks(a: list[dict], b: list[dict]) -> list[tuple[str, float, float]]:
    """(periodo, diferencia, diferencia habitual) de los últimos ``OFFSET_RECENT`` meses en que ``a − b`` se aparta
    más de ``OFFSET_TOLERANCE`` de su mediana para ese mes del calendario en los ``OFFSET_YEARS`` años anteriores."""
    diff = _differences(a, b)
    out = []
    for k in sorted(diff)[-OFFSET_RECENT:]:
        y, m = int(k[:4]), k[5:7]
        ref = sorted(diff[p] for j in range(1, OFFSET_YEARS + 1) if (p := f"{y - j:04d}-{m}") in diff)
        if len(ref) < 5:
            continue
        usual = ref[len(ref) // 2]
        if round(abs(diff[k] - usual), 6) > OFFSET_TOLERANCE:
            out.append((k, diff[k], usual))
    return out


#: Media mensual máxima admitida de una anomalía en su propio periodo base. Una anomalía bien rotulada promedia
#: cero en su base (redondeo y años faltantes dan centésimas); los alisios de CPC, rotulados 1991–2020 cuando su base
#: es 1981–2010, promediaban hasta 1,11 m/s.
BASE_TOLERANCE = 0.15
BASE_COVERAGE = 0.8


def base_offsets(points: list[dict], base: tuple[int, int]) -> list[tuple[int, float]]:
    """(mes, media) de los meses del calendario cuya anomalía media en ``base`` se aparta de cero más de
    ``BASE_TOLERANCE``: la serie no está en la base que dice. Un mes con menos del ``BASE_COVERAGE`` de los años de
    la base no se juzga."""
    by_m: dict[int, list[float]] = {}
    for p in points:
        k, v = _key(p), _value(p)
        if k and v is not None and base[0] <= int(k[:4]) <= base[1]:
            by_m.setdefault(int(k[5:7]), []).append(v)
    need = BASE_COVERAGE * (base[1] - base[0] + 1)
    means = {m: sum(v) / len(v) for m, v in sorted(by_m.items()) if len(v) >= need}
    return [(m, round(mu, 2)) for m, mu in means.items() if round(abs(mu), 6) > BASE_TOLERANCE]


def _differences(a: list[dict], b: list[dict]) -> dict[str, float]:
    """``b − a`` en los periodos que las dos series tienen con valor."""
    va = {_key(p): _value(p) for p in a}
    out = {}
    for p in b:
        k, v = _key(p), _value(p)
        if va.get(k) is not None and v is not None:
            out[k] = round(v - va[k], 6)
    return out


def drop_future(data: Any, limit: str) -> list[str]:
    """Quita de cada serie los puntos con periodo o fecha posterior a ``limit`` («AAAA-MM-DD»; un periodo «AAAA-MM»
    cuenta por su mes) y devuelve los quitados. Un renglón con el año mal escrito (2032 por 2026) se volvía el «último
    dato» de la serie y el sitio lo publicaba como actual."""
    dropped: list[str] = []
    for _, pts in series(data):
        late = [p for p in pts if (k := _key(p)) and k[:len(limit)] > limit[:len(k)]]
        if late:
            dropped += [_key(p) for p in late]
            _remove(data, late)
    return dropped


def _remove(data: Any, late: list[dict]) -> None:
    ids = {id(p) for p in late}
    if isinstance(data, list):
        data[:] = [p for p in data if id(p) not in ids]
        for p in data:
            _remove(p, late)
    elif isinstance(data, dict):
        for v in data.values():
            _remove(v, late)

