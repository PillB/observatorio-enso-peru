"""Une las fuentes que cuentan el mismo evento y mide qué se sabía antes de cada uno.

**Corroboración** (``link``). Un reporte del COEN o una nota de prensa casi siempre cuentan una emergencia que el
SINPAD o DesInventar ya registran. Para no contarla dos veces, cada candidato (``cosecha``) busca una fila del
mismo lugar, del mismo grupo de peligro (o lluvias con lo que las lluvias causan) y de fechas compatibles:

* COEN con código SINPAD: la emergencia del SINPAD con ese código, si es del mismo lugar y del mismo peligro o de los
  mismos días (``_same_emergency``).
* COEN con fecha de ocurrencia (del PDF): ±3 días; con la fecha del primer reporte: del evento hasta 10 días
  antes. Si no hay, una emergencia del SINPAD del mismo distrito y grupo hasta 30 días alrededor.
* Prensa con fecha de publicación: un evento de hasta 10 días antes (o del día siguiente); si la nota cita la fecha
  del evento, de 3 días antes de esa fecha hasta el día siguiente a la publicación; con solo el mes, del mismo mes
  o del anterior. Una nota de provincia corrobora cualquier distrito de esa provincia.
* Periódicos antiguos (hemeroteca): un evento de hasta 45 días antes de la publicación (un cable o la carta de un
  cónsul tardaban semanas y los semanarios los reproducían después), o una fila de ese mes o ese año que solo
  tiene el mes o el año (archivos curados). Una página de departamento corrobora cualquier lugar del departamento.
* Otras fuentes con fecha propia (desbordes de lagunas glaciares): ±3 días con el día; el mismo mes con solo el
  mes; con solo el año no se unen.

Si encuentra la fila, le suma su enlace (``FuentesAdicionales``), su origen (``OrigenesCorroboran``) y uno a
``Corroboracion``; las cifras de daños del COEN pasan a la fila solo si la fila no trae ninguna de otra fuente
(``_coen_damages``). Si no, el
candidato queda como fila propia (un evento que la otra fuente no registró: el COEN marca algunos como «no
registrada en el SINPAD»), y las notas siguientes del mismo evento se suman a él.

**Prevención** (``prevention``). Para cada distrito: las declaratorias de emergencia por peligro inminente
(prevención) y por impacto (respuesta), las evaluaciones técnicas del peligro (INGEMMET, IGP), los puntos del
inventario de peligros del INGEMMET con su fecha, y los eventos oficiales que ocurrieron *después* de que el
peligro del mismo grupo estaba inventariado, evaluado o declarado inminente. Una declaratoria de toda una
provincia o un departamento cuenta para cada uno de sus distritos. Por país, los llamamientos de la Cruz Roja
(IFRC). Es la evidencia para la pregunta del experto: si el Perú supo del peligro y aun así el daño se repitió.

Esa parte sola no dice mucho si casi todos los distritos ya tienen algún peligro documentado, así que se compara con
lo esperable al azar (Bar-Hillel, 1980): las mismas emergencias, con su fecha y su peligro, en un distrito elegido al
azar (``eventosConAvisoAzar``) o con probabilidad proporcional a su población (``eventosConAvisoAzarPob``).
"""

from __future__ import annotations

import bisect
from collections import Counter, defaultdict
from datetime import date
from typing import Iterable, Optional

from . import esquema as E

#: Cuántos enlaces adicionales se guardan por fila (el conteo, ``Corroboracion``, los cuenta todos).
MAX_LINKS = 10
#: Grupos de peligro que las lluvias causan (una nota de «lluvias» corrobora un huaico y al revés).
RAIN_GROUPS = {"hidrometeorologico", "geologico-hidro"}
#: Hasta cuántos días antes de su publicación puede haber ocurrido lo que cuenta una página de periódico antiguo.
ARCHIVE_DAYS = 45
#: Cómo se unió un reporte del COEN que trae el código de la fila (en ``enlace`` de fuentes.json).
OWN_CODE = "código SINPAD"


def _ord(day: str) -> int:
    return date.fromisoformat(day[:10]).toordinal()


def related(a: str, b: str) -> bool:
    """Si dos DangerType son del mismo grupo de peligro, o de las lluvias y lo que causan. Es la regla de la prevención: una
    declaratoria por sequía cuenta para un incendio forestal."""
    ga, gb = E.danger_group(a), E.danger_group(b)
    return ga == gb or (("Lluvias intensas" in (a, b)) and ga in RAIN_GROUPS and gb in RAIN_GROUPS)


def compatible(a: str, b: str) -> bool:
    """Si dos DangerType pueden ser el mismo evento. Un incendio forestal solo lo es de otro: el frío y la sequía son de su
    mismo grupo, pero sus daños no son los del fuego."""
    return a == b or (related(a, b) and "Incendio forestal" not in (a, b))


class _Index:
    """Filas por lugar (distrito, provincia y departamento), ordenadas por fecha."""

    def __init__(self, rows: list[dict]):
        self.rows = rows
        self.by: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.sinpad: dict[str, int] = {}
        for i, r in enumerate(rows):
            self.add(i, r, sort=False)
        for v in self.by.values():
            v.sort()

    def add(self, i: int, r: dict, sort: bool = True) -> None:
        code, d = r["Ubigeo"], _ord(r["Date"])
        keys = [code] + ([code[:4]] if len(code) == 6 else []) + ([code[:2]] if len(code) > 2 else [])
        for k in keys:
            if sort:
                bisect.insort(self.by[k], (d, i))
            else:
                self.by[k].append((d, i))
        if r["Origen"] == "sinpad" and r.get("IdFuente"):
            self.sinpad.setdefault(str(r["IdFuente"]), i)

    def find(self, code: str, lo: int, hi: int, danger: str, center: int,
             origins: Optional[set] = None, precisions: Optional[set] = None, whole: bool = False) -> Optional[int]:
        """La fila de ``code`` (distrito, o cualquier distrito si ``code`` es una provincia, o con ``whole`` cualquier
        lugar si es un departamento) con fecha en [lo, hi] y peligro compatible más cercana a ``center`` (y del mismo
        DangerType si hay empate)."""
        best = None
        rows = self.by.get(code, [])
        for d, i in rows[bisect.bisect_left(rows, (lo, -1)):bisect.bisect_right(rows, (hi, len(self.rows)))]:
            r = self.rows[i]
            if origins is not None and r["Origen"] not in origins:
                continue
            if precisions is not None and r["PrecisionFecha"] not in precisions:
                continue
            if (len(code) == 2 and not whole) or not compatible(r["DangerType"], danger):
                continue
            if len(code) == 6 and r["Ubigeo"] != code:
                continue
            score = (abs(d - center), r["DangerType"] != danger, i)
            if best is None or score < best[0]:
                best = (score, i)
        return best[1] if best else None


def attach(target: dict, cand: dict) -> None:
    """Suma ``cand`` como corroboración de ``target`` (enlace, origen y conteo; del COEN, también sus cifras de daños)."""
    target["Corroboracion"] = int(target.get("Corroboracion") or 0) + 1
    links = [u for u in (target.get("FuentesAdicionales") or "").split(" | ") if u]
    if cand["Fuente"] not in links and len(links) < MAX_LINKS and cand["Fuente"] != target["Fuente"]:
        links.append(cand["Fuente"])
    target["FuentesAdicionales"] = " | ".join(links)
    origins = set(filter(None, (target.get("OrigenesCorroboran") or "").split(",")))
    origins.add(cand["Origen"])
    target["OrigenesCorroboran"] = ",".join(sorted(origins))
    if cand.get("_decretos"):
        target.setdefault("_decretos", [])
        target["_decretos"] += [d for d in cand["_decretos"] if d not in target["_decretos"]]
    if cand["Origen"] == "coen":
        _coen_damages(target, cand)
        if target["Origen"] == "sinpad" and "Según el COEN" not in target["Descripción"] and cand.get("_relato"):
            story = cand["Descripción"].removesuffix(cand.get("_nota") or "").strip()  # la nota es del lector, no del COEN
            target["Descripción"] = f"{target['Descripción']} Según el COEN: «{story[:300]}»".strip()


def _same_things(target: dict, cand: dict) -> list[tuple]:
    """Las columnas que pueden contar lo mismo en dos reportes; si uno habla de enfermos, también los heridos y los afectados."""
    ill = any(E.ILLNESS_NOTE in (told or "") for told in (cand.get("_nota"), target.get("Descripción")))
    return E.SAME_THING + [E.SAME_SICK] * ill


def _new_figures(target: dict, cand: dict) -> dict:
    """Las cifras de un reporte que la fila no trae, ni cuentan de otra manera lo que ya trae (``esquema.SAME_THING``)."""
    groups = _same_things(target, cand)
    taken = {k for same in groups if any(target.get(x) for x in same) for k in same}
    return {k: cand[k] for k in E.IMPACT_COLUMNS if k not in taken and cand.get(k) and not target.get(k)}


def _told(again: bool, new: dict, other: dict, foreign: str) -> list[str]:
    """Lo que dice la fila de las cifras de un reporte: las que tomó, y las que ese reporte cuenta de otra manera. No dice
    cuáles están en la fila: la EDAN puede reemplazarlas después (``fuentes.sinpad_edan``)."""
    who = "Otro reporte del COEN" + (f", con el código SINPAD {foreign}," if foreign else "")
    return [f"{lead}: {', '.join(f'{E.IMPACT_LABELS.get(k, k)} {_fmt(v)}' for k, v in figures.items())}."
            for lead, figures in ((f"{who} cuenta además" if again else "Daños según el COEN", new),
                                  (f"{'También' if new else who} da otras cifras", other)) if figures]


def _foreign_code(target: dict, cand: dict) -> str:
    """El código del SINPAD de un segundo reporte, si no es el de la fila ni el del reporte que ya le dio sus cifras: se une
    por lugar y fecha, pero lo que cuenta de más puede ser de otra emergencia."""
    code = str(cand.get("_sinpad") or "")
    known = {str(x) for x in (target["IdFuente"] if target["Origen"] == "sinpad" else target.get("_sinpad"),
                              target.get("_coen")) if x}
    return code if known and code not in known else ""


def _take(target: dict, cand: dict) -> dict:
    """Pasa a la fila las cifras del reporte que le faltan, con su cita, y las devuelve."""
    if cand.get("Fallecidos") and not target.get("Fallecidos"):
        target["Desaparecidos"] = None  # a quien un reporte daba por desaparecido, el otro lo da por fallecido
    new = _new_figures(target, cand)
    if new:
        target.update(new, ImpactoReportado="si", _coen=cand.get("_sinpad") or target.get("_coen"))
        target["FuenteCita"] = f"{target['FuenteCita']}; cifras de daños: {cand['FuenteCita']}"
    return new


def _figures_from(target: dict, cand: dict) -> list[str]:
    """Pasa a la fila las cifras de un reporte del COEN que le faltan, y devuelve lo que la fila dice de ellas. De un segundo
    reporte pasa solo lo que el primero no trae: un fallecido que cuenta el segundo no se pierde (Tambo, octubre de 2026), y
    nadie se cuenta dos veces porque un reporte lo dé como damnificado y el otro como afectado. Lo que cuenta distinto, o con
    el código de otra emergencia, se dice y no cambia la fila."""
    again = "_coen" in target or target["Origen"] == "coen"
    if target.get("ImpactoReportado") == "si" and not again:
        return []
    foreign = _foreign_code(target, cand) if again else ""
    new = {} if foreign else _take(target, cand)
    return _told(again, new, {k: cand[k] for k in E.IMPACT_COLUMNS if cand.get(k) and cand[k] != target.get(k)}, foreign)


def _coen_damages(target: dict, cand: dict) -> None:
    """Las cifras de un reporte del COEN pasan a la fila si no trae ninguna de otra fuente; y la fila dice si el cuadro no se
    entendió, si marca daños sin cantidades o si habla de personas enfermas."""
    told = _figures_from(target, cand) if cand.get("ImpactoReportado") == "si" else []
    if cand.get("ImpactoReportado") == E.UNREAD and target.get("ImpactoReportado") != "si":
        target["ImpactoReportado"] = E.UNREAD
    note = cand.get("_nota") or ""
    if note not in target["Descripción"]:
        told.append(note)
    target["Descripción"] = " ".join(filter(None, [target["Descripción"], *told]))


def settle_unread(records: list[dict]) -> None:
    """Con todas las fuentes ya unidas: la fila cuyo cuadro no se leyó lo dice al comienzo, porque la tabla del sitio corta la
    descripción; si otra fuente u otro reporte dio cifras, lo dice al final y de otra manera. Idempotente."""
    for r in records:
        if E.UNREAD_NOTE in (r.get("Descripción") or ""):
            told = " ".join(r["Descripción"].replace(E.UNREAD_NOTE, " ").split())
            r["Descripción"] = (f"{E.UNREAD_NOTE} {told}" if r["ImpactoReportado"] == E.UNREAD else
                                f"{told} {E.UNREAD_TOO}").strip()


def _fmt(v) -> str:
    v = float(v)
    return f"{v:,.0f}".replace(",", " ") if v == int(v) else f"{v:,.2f}".replace(",", " ")


def _same_emergency(row: dict, cand: dict) -> bool:
    """Si un reporte del COEN con el código SINPAD de una fila es de esa emergencia: del mismo lugar (el del título o el del
    cuadro de ubicación, que también traen erratas; o la provincia que lo contiene; o un distrito con ese nombre en el
    departamento) y del mismo peligro o de los mismos días. Hay reportes con el código de otra emergencia, casi siempre por
    una cifra cambiada: 245717 por 245417."""
    code = row["Ubigeo"]
    here = any(code.startswith(p) or p.startswith(code) for p in cand.get("_lugares") or [cand["Ubigeo"]]) or (
        bool(row["Distrito"]) and (row["Departamento"], row["Distrito"]) == (cand["Departamento"], cand["Distrito"]))
    return here and (compatible(row["DangerType"], cand["DangerType"]) or abs(_ord(row["Date"]) - _ord(cand["Date"])) <= 3)


def _earlier_fire(row: dict, cand: dict) -> bool:
    """Si la fila del código es de un incendio que ya había terminado: un incendio forestal no dura semanas. El reporte tiene
    que dar bien su fecha (``_fecha_firme``); casi un año de diferencia es una errata del año, no otro incendio."""
    return cand["DangerType"] == "Incendio forestal" and bool(cand.get("_fecha_firme")) and \
        10 < abs(_ord(cand["Date"]) - _ord(row["Date"])) < 300


def _by_place(idx: _Index, c: dict, d: int, monthly: bool) -> tuple[Optional[int], str]:
    """La fila del lugar y la fecha de un reporte del COEN; con ``monthly``, si no hay, la del SINPAD más cercana a 30 días."""
    if c.get("_sin_distrito"):  # nombra un distrito que el nomenclátor no tiene: el de otra fila de su provincia no es el suyo
        return None, ""
    lo, hi = (3, 3) if c.get("FechaTipo") == "evento" else (10, 1)
    hit, how = idx.find(c["Ubigeo"], d - lo, d + hi, c["DangerType"], d), "lugar y fecha"
    if hit is None and monthly:
        hit, how = idx.find(c["Ubigeo"], d - 30, d + 30, c["DangerType"], d, origins={"sinpad"}), "lugar y mes"
    return hit, how


def _coen_row(idx: _Index, c: dict, d: int) -> tuple[Optional[int], str]:
    """La fila de la emergencia de un reporte del COEN, y cómo se encontró. Si el código es de otra emergencia, se busca por
    lugar y fecha, como en un reporte sin código. También si es de un incendio anterior y hay otro en la fecha del reporte."""
    coded = idx.sinpad.get(str(c.get("_sinpad") or ""))
    hit, how = _by_place(idx, c, d, monthly=coded is None and c.get("_sinpad") is not None)
    if coded is None:
        return hit, how
    if _same_emergency(idx.rows[coded], c) and (hit is None or not _earlier_fire(idx.rows[coded], c)):
        return coded, OWN_CODE
    return hit, f"{how} (su código SINPAD es de otra emergencia)"


def _without_code(idx: _Index, c: dict, d: int, coded: int) -> str:
    """Un reporte con el código de su fila, ¿llegaría a ella si no lo trajera, por su lugar y su fecha? Mide cuánto acierta esa
    regla, que es la de los reportes sin código (``enlace`` de fuentes.json)."""
    hit, _ = _by_place(idx, c, d, monthly=False)
    return f"coen: sin su código llegaría a {'ninguna fila' if hit is None else 'su fila' if hit == coded else 'otra fila'}"


def _turn(idx: _Index, c: dict) -> int:
    """En qué orden se une un candidato: primero los reportes del COEN con el código de su fila, porque valen las cifras del
    primero (Chumpi, octubre de 2026: 200 hectáreas en el reporte con el código y 4 en uno anterior, sin código); después los
    demás del COEN, y al final el resto. El que trae el código de un incendio anterior espera al segundo turno: el suyo puede
    ser uno que solo contó otro reporte."""
    if c["Origen"] != "coen":
        return 2
    hit, how = _coen_row(idx, c, _ord(c["Date"]))
    return int(how != OWN_CODE or _earlier_fire(idx.rows[hit], c))


def link(records: list[dict], candidates: Iterable[dict], stats: Optional[Counter] = None) -> list[dict]:
    """Une los candidatos a las filas (``records`` se modifica) y devuelve los que quedan como filas propias. Primero va el
    COEN (``_turn``) y después los demás en el orden dado, para que una nota de prensa pueda corroborar una emergencia que
    solo el COEN registró."""
    stats = stats if stats is not None else Counter()
    for r in records:
        r.setdefault("Corroboracion", 0)
        r.setdefault("FuentesAdicionales", "")
        r.setdefault("OrigenesCorroboran", "")
        r.setdefault("FechaTipo", "evento")
    pool = list(records)
    idx = _Index(pool)
    added: list[dict] = []
    for c in sorted(candidates, key=lambda c: _turn(idx, c)):
        d = _ord(c["Date"])
        hit = None
        if c["Origen"] == "coen":
            hit, how = _coen_row(idx, c, d)
            stats.update([_without_code(idx, c, d, hit)] * (how == OWN_CODE))
        elif c["Origen"] == "hemeroteca":
            whole = len(c["Ubigeo"]) == 2
            hit, how = idx.find(c["Ubigeo"], d - ARCHIVE_DAYS, d + 1, c["DangerType"], d, whole=whole), "lugar y fecha"
            if hit is None:
                month = date.fromisoformat(c["Date"][:8] + "01").toordinal()
                hit, how = idx.find(c["Ubigeo"], month, month, c["DangerType"], d, precisions={"mes"}, whole=whole), \
                    "lugar y mes"
            if hit is None:
                year = date(int(c["Date"][:4]), 1, 1).toordinal()
                hit, how = idx.find(c["Ubigeo"], year, year, c["DangerType"], d, precisions={"anio"}, whole=whole), \
                    "lugar y año"
        elif c["Origen"] != "prensa":  # otra fuente de eventos con fecha propia (GLOF)
            if c["PrecisionFecha"] == "dia":
                hit, how = idx.find(c["Ubigeo"], d - 3, d + 3, c["DangerType"], d), "lugar y fecha"
            elif c["PrecisionFecha"] == "mes":
                first = date.fromisoformat(c["Date"][:8] + "01")
                nxt = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
                hit, how = idx.find(c["Ubigeo"], first.toordinal(), nxt.toordinal() - 1, c["DangerType"], d), "lugar y mes"
        else:
            if c["PrecisionFecha"] == "mes":
                first = date.fromisoformat(c["Date"][:8] + "01")
                prev = date(first.year - (first.month == 1), (first.month - 2) % 12 + 1, 1)
                nxt = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
                hit, how = idx.find(c["Ubigeo"], prev.toordinal(), nxt.toordinal() - 1, c["DangerType"], d), "lugar y mes"
            elif c.get("FechaTipo") == "texto":
                pub = _ord(c.get("_publicado") or c["Date"])
                hit, how = idx.find(c["Ubigeo"], d - 3, pub + 1, c["DangerType"], d), "lugar y fecha del texto"
            else:
                hit, how = idx.find(c["Ubigeo"], d - 10, d + 1, c["DangerType"], d), "lugar y fecha"
        if hit is not None:
            attach(pool[hit], c)
            stats[f"{c['Origen']}: corrobora ({how})"] += 1
            continue
        stats[f"{c['Origen']}: fila propia"] += 1
        c.setdefault("Corroboracion", 0)
        c.setdefault("FuentesAdicionales", "")
        c.setdefault("OrigenesCorroboran", "")
        pool.append(c)
        idx.add(len(pool) - 1, c)
        added.append(c)
    return added


# ---------------------------------------------------------------------------
# Prevención
# ---------------------------------------------------------------------------
#: Una declaratoria por peligro inminente cubre los eventos de los 12 meses siguientes (las declaratorias duran
#: 60 días y se prorrogan; la temporada de lluvias dura de diciembre a abril).
IMMINENT_DAYS = 365


def prevention(records: list[dict], decrees: list[dict], evaluations: list[dict], appeals: Optional[list[dict]] = None,
               since: int = 2003, origins: Optional[set] = None, districts: Optional[dict[str, float]] = None) -> dict:
    """Indicadores de prevención por distrito y por año.

    * ``distritos``: {ubigeo: [decretosInminente, decretosImpacto, prorrogas, evaluaciones, primeraEvaluacion,
      puntosInventario, inventarioDesde, eventos, eventosTrasEvaluacion, eventosTrasInventario, eventosTrasInminente,
      eventosConAviso, aniosConEvento]}.
    * ``anual``: por año, decretos por peligro inminente, por impacto y prórrogas; evaluaciones técnicas; puntos
      inventariados; llamamientos internacionales por desastres climáticos (IFRC); eventos (de ``origins``, por
      defecto las fuentes oficiales con fecha de evento) y cuántos ocurrieron cuando el peligro del distrito ya
      estaba evaluado, inventariado o declarado inminente. Con ``districts`` (todos los distritos y su población),
      también cuántos se esperarían si cada evento hubiera caído en un distrito al azar, uniforme o según la
      población (la marca de peligro inminente que trae el COEN en la propia ficha no entra a esa cuenta).

    Las declaratorias de una provincia o un departamento entero cuentan para cada uno de sus distritos.

    Un evento cuenta «tras evaluación» si su distrito tenía un informe técnico (INGEMMET, IGP) de un año anterior
    del mismo grupo de peligro (o de cualquiera si el informe no lo dice; un informe de huaicos vale para
    «lluvias intensas»), «tras inventario» si INGEMMET ya había inventariado ahí un peligro de ese grupo en un año
    anterior, y «tras inminente» si hubo una declaratoria por peligro inminente que cubría su distrito y un peligro
    compatible (``compatible``: una declaratoria por lluvias cubre los huaicos) en los 365 días previos, o si el COEN dice que el distrito estaba declarado en emergencia por
    peligro inminente cuando ocurrió. ``eventosConAviso``: cualquiera de los tres."""
    origins = origins or {"desinventar", "sinpad", "coen"}
    reports: dict[str, list[tuple[int, str]]] = defaultdict(list)
    inventory: dict[str, list[tuple[int, str]]] = defaultdict(list)
    dist = defaultdict(lambda: Counter())
    yearly = defaultdict(Counter)
    for e in evaluations:
        inv = e.get("tipo") == "inventario"
        for code in e["ubigeos"]:
            if len(code) == 6:
                (inventory if inv else reports)[code].append((e["anio"], e.get("grupo", "")))
                if inv:
                    dist[code]["puntosInventario"] += e.get("puntos", 1)
        yearly[e["anio"]]["puntosInventario" if inv else "evaluaciones"] += e.get("puntos", 1) if inv else 1
    imminent: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for d in decrees:
        y = int(d["fecha"][:4])
        key = {"inminente": "decretosInminente", "impacto": "decretosImpacto"}.get(d["tipo"], "prorrogas")
        yearly[y][key] += 1
        for code in d["ubigeos"]:
            dist[code][key] += 1
            if d["tipo"] in ("inminente", "prorroga"):
                imminent[code].append((_ord(d["fecha"]), d["peligro"]))
    for a in appeals or []:
        if a.get("clima"):
            yearly[int(a["fecha"][:4])]["llamamientosClima"] += 1
    for code, lst in reports.items():
        dist[code]["evaluaciones"] = len(lst)
        dist[code]["primeraEvaluacion"] = min(y for y, _ in lst)
    for code, lst in inventory.items():
        dist[code]["inventarioDesde"] = min(y for y, _ in lst)

    def covers(eg: str, g: str, danger: str) -> bool:
        return not eg or eg == g or (danger == "Lluvias intensas" and eg in RAIN_GROUPS)

    # Base al azar: qué distritos tenían el peligro documentado para cada (año, grupo, tipo) y cuáles una declaratoria
    # inminente compatible vigente en cada (fecha, tipo).
    weights = districts or {}
    total_w = sum(weights.values()) or 1.0
    known: dict[tuple, tuple[set, float]] = {}
    windows: dict[tuple, set] = {}
    timeline = sorted((dd, dp, area) for area, lst in imminent.items() for dd, dp in lst)
    stamps = [t[0] for t in timeline]

    def documented(y: int, g: str, dt: str) -> tuple[set, float]:
        if (y, g, dt) not in known:
            got = {c for src in (reports, inventory) for c, lst in src.items()
                   if c in weights and any(ey < y and covers(eg, g, dt) for ey, eg in lst)}
            known[(y, g, dt)] = (got, sum(weights[c] for c in got))
        return known[(y, g, dt)]

    def declared(d: int, dt: str) -> set:
        if (d, dt) not in windows:
            lo, hi = bisect.bisect_left(stamps, d - IMMINENT_DAYS), bisect.bisect_right(stamps, d)
            areas = {a for _, dp, a in timeline[lo:hi] if not dp or related(dp, dt)}
            windows[(d, dt)] = {c for c in weights if c in areas or c[:4] in areas or c[:2] in areas} if areas else set()
        return windows[(d, dt)]

    years_with = defaultdict(set)
    for r in records:
        if r["Origen"] not in origins or r.get("FechaTipo", "evento") != "evento" or len(r["Ubigeo"]) != 6:
            continue
        y = int(r["Anio"])
        if y < since:
            continue
        code, g, d, dt = r["Ubigeo"], r["GrupoPeligro"], _ord(r["Date"]), r["DangerType"]
        dist[code]["eventos"] += 1
        years_with[code].add(r["AnioHidrologico"] or str(y))
        yearly[y]["eventos"] += 1
        flags = {
            "eventosTrasEvaluacion": any(ey < y and covers(eg, g, dt) for ey, eg in reports.get(code, [])),
            "eventosTrasInventario": any(ey < y and covers(eg, g, dt) for ey, eg in inventory.get(code, [])),
            "eventosTrasInminente": any(0 <= d - dd <= IMMINENT_DAYS and (not dp or related(dp, dt))
                                        for area in (code, code[:4], code[:2]) for dd, dp in imminent.get(area, []))
            or any(x.get("inminente") for x in r.get("_decretos") or []),
        }
        flags["eventosConAviso"] = any(flags.values())
        for k, v in flags.items():
            if v:
                dist[code][k] += 1
                yearly[y][k] += 1
        if weights:
            doc, doc_w = documented(y, g, dt)
            extra = declared(d, dt) - doc
            yearly[y]["eventosConAvisoAzar"] += (len(doc) + len(extra)) / len(weights)
            yearly[y]["eventosConAvisoAzarPob"] += (doc_w + sum(weights[c] for c in extra)) / total_w
    for code, ys in years_with.items():
        dist[code]["aniosConEvento"] = len(ys)
    # Una declaratoria de toda una provincia o un departamento cubre a cada uno de sus distritos, también a los que no
    # tuvieron nada más (con ``districts``, todos los distritos tienen su fila).
    for code in weights:
        dist[code]
    areas = {c: dist.pop(c) for c in [c for c in dist if len(c) < 6]}
    for code, v in dist.items():
        for area in (code[:4], code[:2]):
            for k in ("decretosInminente", "decretosImpacto", "prorrogas"):
                v[k] += areas.get(area, {}).get(k, 0)
    cols = ["decretosInminente", "decretosImpacto", "prorrogas", "evaluaciones", "primeraEvaluacion", "puntosInventario",
            "inventarioDesde", "eventos", "eventosTrasEvaluacion", "eventosTrasInventario", "eventosTrasInminente",
            "eventosConAviso", "aniosConEvento"]
    acols = ["decretosInminente", "decretosImpacto", "prorrogas", "evaluaciones", "puntosInventario", "llamamientosClima",
             "eventos", "eventosTrasEvaluacion", "eventosTrasInventario", "eventosTrasInminente", "eventosConAviso"]
    if weights:
        acols += ["eventosConAvisoAzar", "eventosConAvisoAzarPob"]
    return {
        "columnas": cols,
        "distritos": {c: [v.get(k, 0) or 0 for k in cols] for c, v in sorted(dist.items())},
        "columnasAnual": ["anio"] + acols,
        "anual": [[y] + [round(yearly[y].get(k, 0), 1) for k in acols] for y in sorted(yearly)],
    }
