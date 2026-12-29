"""La historia corta de un indicador, dentro del documento: con qué se dice si crece y cuánto suma desde noviembre.

No pide nada: toma lo que los lectores ya dejaron en la memoria de la corrida. Se guarda aparte, por semana o por día, porque las
salas del CDC solo muestran el año en curso y en enero perderían diciembre::

    "serie": {"desde": "2026-10-11", "dias": 7, "valores": [5120, …], "incompletos": 1, "haceUnAno": [310, …]}

* ``dias`` es lo que dura cada valor: 7 (la semana epidemiológica, desde su domingo) o 1. ``null`` es «no se sabe», nunca cero.
* ``incompletos``: cuántos valores del final todavía pueden subir. En dengue y leptospirosis, las semanas cerradas hace menos de 14
  días; en diarreas y respiratorias, la última.
* ``haceUnAno``: la misma semana epidemiológica del año anterior, o el día de hace 364 días, que cae en el mismo día de la semana.
* ``totales``: en las camas libres, cuántas camas había cada día, para promediar qué parte estaba ocupada.
* En una fila de muertes, los valores son las muertes de cada semana, aunque la fila dé el acumulado del año.
* Por departamento, de 1 a 4 personas va como ``null``, igual que en su fila, y también el que dejaría saberlo restando (``ext_ocultos``).
* Los días guardan la lectura más cercana al mediodía y llegan hasta ayer: de noche casi no hay cortes de agua en curso.

``data/tablero/series-referencia.json`` trae lo anterior a este código, de las mismas fuentes: el año pasado y las primeras semanas.
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Iterator, Optional

from . import ext_diaria, ext_ocultos, ext_salas
from .ext_base import LIMA, codigo_dep, desde_iso
from .ext_salud import fechas_se

REFERENCIA = Path(__file__).resolve().parents[3] / "data" / "tablero" / "series-referencia.json"
#: La semana 41 de 2026: tres semanas antes de noviembre, para que la primera de noviembre ya tenga con qué compararse.
DESDE = date(2026, 10, 11)
#: Los días de una serie diaria: dos meses, para comparar cuatro semanas con las cuatro de antes, o desde el 1 de noviembre si ya pasó más.
DIAS, UN_ANIO, TEMPORADA = 56, timedelta(days=364), date(2026, 11, 1)
#: Desde cuándo se guardan las semanas: también las de un año antes, que las salas de diarreas y respiratorias sí traen.
GUARDA = DESDE - UN_ANIO - timedelta(weeks=1)
#: Días desde que cierra una semana de dengue o leptospirosis hasta que sus casos dejan de subir.
MADURA = 14
MEDIODIA = 12
DIARIOS = ("agua-cortes:PE", "agua-imprevistos:PE", "camas-disponibles:PE", "camas-uci-disponibles:PE", "camas-uviclin-libres:PE")
#: Los que son parte de un total que también cambia de un día a otro: las camas libres y todas las camas.
CON_TOTAL = tuple(id_ for id_ in DIARIOS if id_.startswith("camas-"))
#: Los diarios que se dan por semana, con el promedio de sus días, y cuántos días hacen falta para darlo. De precios basta uno: el
#: boletín no sale los feriados, y del año pasado se guardó uno por semana.
PROMEDIOS = {"camas-dengue-ocupadas:PE": 5, "mercado-total:15": 2,
             **{f"precio-{p}:15": 1 for p in ("papa", "cebolla", "limon", "tomate", "zanahoria", "pollo")}}
#: Qué cuenta la sala diaria → la fila que lo lleva. Las muertes, solo en el país.
_FAMILIAS = {"casos": "-se", "hospital": "-hospital-se", "muertes": "-muertes"}


@lru_cache(maxsize=1)
def referencia() -> dict[str, dict[str, Optional[float]]]:
    return json.loads(REFERENCIA.read_text(encoding="utf-8"))


def _domingo(anio: int, semana: int) -> date:
    return fechas_se(anio, semana)[0]


def _tapadas(lecturas: Iterable[tuple[str, dict[str, float]]]) -> dict[str, dict[str, Optional[float]]]:
    """Cada semana, sin los departamentos con 1 a 4 personas ni los que dejarían saberlos (``ext_ocultos``)."""
    semanas: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    for id_, valores in lecturas:
        familia, _, codigo = id_.partition(":")
        for d, n in valores.items():
            if d >= GUARDA.isoformat():
                semanas[familia, d][codigo] = n
    out: dict[str, dict[str, Optional[float]]] = defaultdict(dict)
    for (familia, d), valores in semanas.items():
        for codigo, n in ext_ocultos.tapa(valores).items():
            out[f"{familia}:{codigo}"][d] = n
    return out


# --- Lo que hay en la memoria --------------------------------------------------------------------------------------------

def _de_diarias(estado: dict) -> Iterator[tuple[str, dict[str, int]]]:
    for enfermedad in ext_diaria.ENFERMEDADES:
        guardada = estado.get(f"cdc-diaria-{enfermedad}")
        if not guardada:
            continue
        anio = int(guardada["corte"][:4])
        for que, familia in _FAMILIAS.items():
            tabla = guardada["tablas"][que]
            lugares = {"PE": [sum(c) for c in zip(*tabla.values())], **(tabla if que != "muertes" else {})}
            for codigo, valores in lugares.items():
                yield f"{enfermedad}{familia}:{codigo}", {_domingo(anio, s).isoformat(): n for s, n in enumerate(valores, 1)}


def _por_domingo(serie: dict[str, int]) -> dict[str, int]:
    return {_domingo(*map(int, semana.split("-"))).isoformat(): n for semana, n in serie.items()}


def _de_eda(d: dict) -> Iterator[tuple[str, dict[str, int]]]:
    for lugar, serie in d["series"].items():
        yield f"diarreas-se:{'PE' if lugar == ext_salas.PAIS else codigo_dep(lugar)}", _por_domingo(serie)


def _de_ira(d: dict) -> Iterator[tuple[str, dict[str, int]]]:
    yield "respiratorias-se:PE", _por_domingo(d["series"][ext_salas.PAIS])
    if set(d["otros"]) == set(ext_salas.IRA.otros):  # sin un grupo de edad, la suma contaría de menos
        grupos = [o["serie"] for o in d["otros"].values()]
        yield "neumonias-se:PE", _por_domingo({s: sum(g[s] for g in grupos) for s in set.intersection(*map(set, grupos))})


def _de_salas(estado: dict) -> Iterator[tuple[str, dict[str, int]]]:
    for sala, lee in ((ext_salas.EDA, _de_eda), (ext_salas.IRA, _de_ira)):
        if guardada := estado.get(sala.clave):
            yield from lee(guardada["datos"])


def _del_dia(i: dict) -> bool:
    return (i["id"] in DIARIOS or i["id"] in PROMEDIOS) and i["estado"] == "vigente" and i["valor"] is not None


def _poda(dias: dict[str, dict], ahora: datetime) -> dict[str, dict]:
    corta = (ahora.astimezone(LIMA).date() - 2 * UN_ANIO).isoformat()
    return {id_: {d: v for d, v in suyos.items() if d >= corta} for id_, suyos in dias.items()}


def anota(estado: dict, indicadores: list[dict], ahora: datetime) -> dict[str, dict]:
    """Suma a la memoria lo leído en esta corrida. Una semana corregida reemplaza a la de antes."""
    memoria = estado.setdefault("series", {"semanas": {}, "dias": {}})
    for id_, nuevas in _tapadas([*_de_diarias(estado), *_de_salas(estado)]).items():
        memoria["semanas"].setdefault(id_, {}).update(nuevas)
    for i in filter(_del_dia, indicadores):
        hora = desde_iso(i["datosHasta"]).astimezone(LIMA)
        _anota_dia(memoria["dias"].setdefault(i["id"], {}), i["valor"], hora)
        if i["id"] in CON_TOTAL and i.get("denominador"):
            _anota_dia(memoria["dias"].setdefault(_total(i["id"]), {}), i["denominador"], hora)
    memoria["dias"] = _poda(memoria["dias"], ahora)
    return memoria


def _total(id_: str) -> str:
    return id_.replace(":", "-total:")


def _anota_dia(dias: dict[str, list], valor: float, hora: datetime) -> None:
    dia, lejos = hora.date().isoformat(), abs(hora.hour + hora.minute / 60 - MEDIODIA)
    if dia not in dias or lejos <= dias[dia][1]:
        dias[dia] = [valor, round(lejos, 2)]


# --- La serie de una fila ------------------------------------------------------------------------------------------------

def _serie(desde: date, dias: int, valores: list, incompletos: int, hace: list) -> Optional[dict]:
    if all(v is None for v in valores):
        return None
    out = {"desde": desde.isoformat(), "dias": dias, "valores": valores, "incompletos": incompletos}
    return {**out, "haceUnAno": hace} if any(v is not None for v in hace) else out


def _hace_un_anio(domingo: date) -> str:
    """El domingo de la misma semana epidemiológica del año anterior. La 53, si ese año no la tuvo, no tiene con qué compararse."""
    anio = next(a for a in (domingo.year + 1, domingo.year, domingo.year - 1) if _domingo(a, 1) <= domingo)
    antes = _domingo(anio - 1, 1) + (domingo - _domingo(anio, 1))
    return antes.isoformat() if antes < _domingo(anio, 1) else ""


def _incompletas(id_: str, ultima: date, hasta: date) -> int:
    if not id_.startswith(ext_diaria.ENFERMEDADES):
        return 1
    n = 0
    while (hasta - (ultima - timedelta(weeks=n) + timedelta(days=6))).days < MADURA:
        n += 1
    return n


def semanal(id_: str, vistas: dict, hasta: date) -> Optional[dict]:
    """De ``DESDE`` a la última semana leída que ya cerró: la que está en curso no se compara con ninguna. Una semana que falta en medio
    va como ``null``."""
    antes = referencia().get(id_, {})
    cerradas = [d for d in map(date.fromisoformat, vistas) if d + timedelta(days=6) < hasta]
    if not cerradas or max(cerradas) < DESDE:
        return None
    ultima = max(cerradas)
    semanas = [DESDE + timedelta(weeks=n) for n in range((ultima - DESDE).days // 7 + 1)]
    todas = {**antes, **vistas}
    return _serie(DESDE, 7, [todas.get(s.isoformat()) for s in semanas], min(_incompletas(id_, ultima, hasta), len(semanas)),
                  [todas.get(_hace_un_anio(s)) for s in semanas])


def _dia(id_: str, dias: dict, dia: date) -> Optional[float]:
    clave = dia.isoformat()
    return dias[clave][0] if clave in dias else referencia().get(id_, {}).get(clave)


def diaria(id_: str, dias: dict, hoy: date) -> Optional[dict]:
    """Desde el 1 de noviembre, hasta ayer; nunca menos de 56 días ni más de un año."""
    cuantos = min(max(DIAS, (hoy - TEMPORADA).days), UN_ANIO.days)
    ultimos = [hoy - timedelta(days=n) for n in range(cuantos, 0, -1)]
    return _serie(ultimos[0], 1, [_dia(id_, dias, d) for d in ultimos], 0, [_dia(id_, dias, d - UN_ANIO) for d in ultimos])


def _con_totales(id_: str, serie: Optional[dict], dias: dict) -> Optional[dict]:
    if not serie or id_ not in CON_TOTAL:
        return serie
    desde = date.fromisoformat(serie["desde"])
    return {**serie, "totales": [_dia(_total(id_), dias, desde + timedelta(n)) for n in range(len(serie["valores"]))]}


def _promedio(id_: str, dias: dict, domingo: date) -> Optional[float]:
    valores = [v for n in range(7) if (v := _dia(id_, dias, domingo + timedelta(n))) is not None]
    return round(sum(valores) / len(valores), 2 if PROMEDIOS[id_] == 1 else 1) if len(valores) >= PROMEDIOS[id_] else None


def promedios(id_: str, dias: dict, hoy: date) -> Optional[dict]:
    """El promedio de cada semana terminada desde noviembre."""
    desde = DESDE + timedelta(weeks=3)
    semanas = [desde + timedelta(weeks=n) for n in range((hoy - desde).days // 7)]
    return _serie(desde, 7, [_promedio(id_, dias, s) for s in semanas], 0, [_promedio(id_, dias, s - UN_ANIO) for s in semanas])


def _fechas(indicadores: list[dict]) -> dict[str, Optional[str]]:
    """Familia → hasta cuándo llega su dato del país. Un departamento con 1 a 4 personas no da su número y viene sin fecha, pero sus
    semanas anteriores sí se conocen: son las de la misma sala."""
    return {i["id"].partition(":")[0]: i["datosHasta"] for i in indicadores if i["id"].endswith(":PE")}


def _de(i: dict, memoria: dict, ahora: datetime, fechas: dict[str, Optional[str]]) -> Optional[dict]:
    id_, hoy = i["id"], ahora.astimezone(LIMA).date()
    if id_ in PROMEDIOS:
        return promedios(id_, memoria["dias"].get(id_, {}), hoy)
    if id_ in DIARIOS:
        return _con_totales(id_, diaria(id_, memoria["dias"].get(id_, {}), hoy), memoria["dias"].get(_total(id_), {}))
    datos_hasta = i["datosHasta"] or fechas.get(id_.partition(":")[0])
    if id_ not in memoria["semanas"] or not datos_hasta:
        return None
    return semanal(id_, memoria["semanas"][id_], desde_iso(datos_hasta).astimezone(LIMA).date())


def agrega(estado: dict, indicadores: list[dict], ahora: datetime) -> None:
    memoria = anota(estado, indicadores, ahora)
    fechas = _fechas(indicadores)
    for i, serie in [(i, _de(i, memoria, ahora, fechas)) for i in indicadores]:  # todas o ninguna
        if serie:
            i["serie"] = serie
