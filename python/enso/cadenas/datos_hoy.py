"""Los nodos «vías» y «diésel» de la pantalla «Cómo se conecta», con lo último que el Tablero ya lee cada día.

* **Vías:** cuántos cortes totales hay en vías nacionales, según el último reporte del MTC (rama ``data-vias-mtc``). Son cortes y no vías: hoy la
  Panamericana Sur puede sumar once. El reporte guardado empieza el 20 de diciembre de 2026.
* **Diésel:** la mediana del país de lo que declaró cada grifo a OSINERGMIN, desde febrero de 2026 (``visor.json``, de la página de combustibles). El
  promedio semanal del MINEM llega más atrás, pero es otra cuenta: junto a esta parecería una bajada que nadie midió. Por eso no se dice qué es lo usual.

Cada uno sale como una parte del documento (``docs/tablero/cadenas/contrato.md``), para dejar en ``resultados/partes/``.
"""

from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict
from datetime import date
from statistics import median
from typing import Iterator

from .datos_base import PAIS, Fila, codigo, departamentos

MTC = {"institucion": "MTC, centro de emergencias, reporte diario de vías nacionales",
       "url": "https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos"}
OSINERGMIN = {"institucion": "OSINERGMIN, último precio que declaró cada grifo",
              "url": "https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop"}
#: A cada lado de la fecha de hoy, los días de otros años que cuentan como la misma época, y cuántos conteos hacen falta para decir qué es lo usual.
EPOCA, CONTEOS = 15, 10
#: Las columnas que se usan de ``vias_mtc_reportes.csv``.
DE_REPORTES = {"reporte", "interrumpidos", "restringidos"}


def reportes(csv_reportes: str) -> dict[date, int]:
    """Día → cortes totales del último reporte de ese día. El de la noche vale más que el de la mañana."""
    sale: dict[date, tuple[bool, int]] = {}
    for f in csv.DictReader(io.StringIO(csv_reportes)):
        dia, turno = f["reporte"].split(" ")
        cual = (turno == "noche", int(f["interrumpidos"]))
        previo = sale.get(date.fromisoformat(dia))
        if previo is None or cual[0] >= previo[0]:
            sale[date.fromisoformat(dia)] = cual
    return {d: n for d, (_, n) in sorted(sale.items())}


def por_departamento(csv_historico: str, csv_vias: str) -> Iterator[Fila]:
    """Cortes y restricciones de cada día en cada departamento, del último reporte del día. Los departamentos que el reporte no nombra van con 0."""
    de = {f["codigo"]: codigo(f["departamento"]) for f in csv.DictReader(io.StringIO(csv_vias))}
    dias: dict[date, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for f in csv.DictReader(io.StringIO(csv_historico)):
        dia, turno = f["reporte"].split(" ")
        dias[date.fromisoformat(dia)][turno].append(f)
    for dia, turnos in dias.items():
        filas = turnos.get("noche") or turnos["dia"]
        for serie, estado in (("via.interrumpidas.mtc", "interrumpido"), ("via.restringidas.mtc", "restringido")):
            cuenta = Counter(de[f["codigo"]] for f in filas if f["estado"] == estado)
            yield Fila(serie, PAIS, dia, sum(cuenta.values()), dia)
            yield from (Fila(serie, d, dia, cuenta[d], dia) for d in departamentos())


def misma_epoca(antes: dict[date, int], hoy: date) -> list[int]:
    """Los conteos de otros años a ``EPOCA`` días o menos de esta fecha, aunque se cruce el 31 de diciembre."""
    salen = []
    for dia, cuantas in antes.items():
        lejos = abs((dia - hoy).days) % 365.25
        if (hoy - dia).days > 2 * EPOCA and min(lejos, 365.25 - lejos) <= EPOCA:
            salen.append(cuantas)
    return salen


def conteos(csv_mimp: str) -> dict[date, int]:
    """``fecha,interrumpidas``: el cuadro del mismo centro del MTC que copió el MIMP, de enero de 2025 a abril de 2026. El boletín del COEN nombra solo algunas
    vías: no sirve para decir qué es lo usual."""
    return {date.fromisoformat(f["fecha"]): int(f["interrumpidas"]) for f in csv.DictReader(io.StringIO(csv_mimp))}


def vias(csv_reportes: str, historia: dict[date, int]) -> dict:
    dias = reportes(csv_reportes)
    hoy = max(dias)
    antes = misma_epoca(historia, hoy)
    usual = {"valor": median(antes), "como": f"mediana de {len(antes)} conteos del mismo centro en esta época de los años anteriores"} if antes else None
    return {"id": "vias", "nombre": "Cortes totales en vías nacionales", "grupo": "vias", "lugar": PAIS, "unidad": "cortes",
            "hoy": {"valor": dias[hoy], "fecha": hoy.isoformat()}, "normal": usual if len(antes) >= CONTEOS else None,
            "serie": [[d.isoformat(), n] for d, n in dias.items()], "fuente": MTC, "maxDias": 2}


def del_visor(visor: dict) -> list[list]:
    """La serie con que empezó: de febrero al 30 de diciembre de 2026."""
    return [[dia, v] for dia, v in zip(visor["fechas"], visor["serie"]["diesel"][PAIS])]


def diesel(antes: list[list], nuevo: dict[str, float] | None = None) -> dict:
    """``antes``: la serie hasta ayer. ``nuevo``: día → la mediana de los grifos que declararon en los 30 días anteriores."""
    serie = [[dia, v] for dia, v in sorted({**dict(antes), **(nuevo or {})}.items())]
    dia, valor = next(x for x in reversed(serie) if x[1] is not None)
    return {"id": "diesel", "nombre": "Diésel", "grupo": "combustible", "lugar": PAIS, "unidad": "soles por galón", "hoy": {"valor": valor, "fecha": dia},
            "normal": None, "serie": serie, "fuente": OSINERGMIN, "maxDias": 14}
