"""La historia corta de un indicador, dentro del documento: con qué se dice si crece y cuánto suma desde noviembre.

No pide nada: toma lo que los lectores ya dejaron en la memoria de la corrida. Se guarda aparte, por semana o por día, porque las
salas del CDC solo muestran el año en curso y en enero perderían diciembre::

    "serie": {"desde": "2026-10-11", "dias": 7, "valores": [5120, …], "incompletos": 1, "haceUnAno": [310, …]}

* ``dias`` es lo que dura cada valor: 7 (la semana epidemiológica, desde su domingo) o 1. ``null`` es «no se sabe», nunca cero.
* ``incompletos``: cuántos valores del final todavía pueden subir. En dengue y leptospirosis, las semanas cerradas hace menos de 14
  días; en diarreas y respiratorias, la última.
  Una semana que ya no se pudo volver a leer va como ``null`` a los 28 días: en enero la sala diaria deja de mostrar diciembre y sus últimas
  lecturas son de semanas a medio completar. Los casos de dengue se completan con la sala semanal, que sí trae el año anterior.
* ``haceUnAno``: la semana o el día de 364 días antes, que cae en el mismo día de la semana. No la del mismo número: 2025 tuvo 53 semanas, y
  la 49 de un año y la del otro quedan a 371 días. En diciembre eso compara una semana con otra más lejos de las fiestas.
* ``totales``: en las camas libres, cuántas camas había cada día, para promediar qué parte estaba ocupada.
* ``previos``: en la fila del país y en las de Lima, hasta 26 semanas de antes de ``desde``, seguidas. Solo sirven para elegir y probar el
  pronóstico de la semana próxima: ninguna cuenta de la temporada las suma.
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
from typing import Iterable, Iterator, NamedTuple, Optional

from . import ext_diaria, ext_fin_de_anio, ext_ocultos, ext_salas, ext_salud
from .ext_base import LIMA, codigo_dep, departamentos, desde_iso
from .ext_salud import fechas_se

REFERENCIA = Path(__file__).resolve().parents[3] / "data" / "tablero" / "series-referencia.json"
#: La semana 41 de 2026: tres semanas antes de noviembre, para que la primera de noviembre ya tenga con qué compararse.
DESDE = date(2026, 10, 11)
#: Los días de una serie diaria: dos meses, para comparar cuatro semanas con las cuatro de antes, o desde el 1 de noviembre si ya pasó más.
DIAS, UN_ANIO, TEMPORADA = 56, timedelta(days=364), date(2026, 11, 1)
#: Cuántas semanas de antes de ``desde`` van para el pronóstico: medio año. Con 9 semanas cerradas ningún método se podía probar.
PREVIAS = 26
#: Desde cuándo se guardan las semanas: también las de un año antes, que las salas de diarreas y respiratorias sí traen.
GUARDA = DESDE - UN_ANIO - timedelta(weeks=1)
#: Días desde que cierra una semana de dengue o leptospirosis hasta que sus casos dejan de subir.
MADURA = 14
#: Hasta qué edad se espera otra lectura de una semana que quedó a medias. Pasada, no se sabe cuántos fueron.
ESPERA = 28
#: Dónde deja ``tools.lepto_cierre`` las semanas del año anterior.
OBSERVATORIO = "lepto-observatorio"
#: Cuánto pueden diferir dos salas del CDC en las semanas que las dos dan por completas. El 30-12-2026 fue 0,3 % entre la SE 39 y la 46.
DIFIERE = 0.1
MEDIODIA = 12
DIARIOS = ("agua-cortes:PE", "agua-imprevistos:PE", "camas-disponibles:PE", "camas-uci-disponibles:PE", "camas-uviclin-libres:PE")
#: Fotos nacionales comparables de una ocupación y de tramos interrumpidos, no casos nuevos.
#: Se guardan para pronosticar el promedio diario de la semana futura. No cambia el corte de sus KPI.
FOTOS_PRONOSTICO = ("camas-dengue-uci:PE", "vias:PE")
#: Los que son parte de un total que también cambia de un día a otro: las camas libres y todas las camas.
CON_TOTAL = tuple(id_ for id_ in DIARIOS if id_.startswith("camas-"))
#: Los diarios que se dan por semana, con el promedio de sus días, y cuántos días hacen falta para darlo. De precios basta uno: el
#: boletín no sale los feriados, y del año pasado se guardó uno por semana.
PROMEDIOS = {"camas-dengue-ocupadas:PE": 5, "mercado-total:15": 2,
             **{f"precio-{p}:15": 1 for p in ("papa", "cebolla", "limon", "tomate", "zanahoria", "pollo")}}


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

class _Leida(NamedTuple):
    """Las semanas de una familia, como estaban el día de su corte."""
    corte: str
    familia: str
    #: (id, domingo → valor), del país y de los departamentos.
    lugares: list[tuple[str, dict[str, float]]]

    def semanas(self) -> set[str]:
        """Las que trae de todos los lugares: con uno menos no se sabría cuál ocultar."""
        return set.intersection(*(set(valores) for _, valores in self.lugares))


def _de_diarias(estado: dict) -> Iterator[_Leida]:
    for enfermedad in ext_diaria.ENFERMEDADES:
        if guardada := estado.get(f"cdc-diaria-{enfermedad}"):
            no_se_sabe = guardada.get("no_se_sabe") or {}  # sus ceros no se anotan
            yield from (_de_tabla(guardada, que, f"{enfermedad}{familia}") for que, familia in ext_fin_de_anio.FAMILIAS.items() if que not in no_se_sabe)


def _de_tabla(guardada: dict, que: str, familia: str) -> _Leida:
    anio, tabla = ext_diaria.anio_de(guardada), guardada["tablas"][que]
    lugares = {"PE": [sum(c) for c in zip(*tabla.values())], **(tabla if que != "muertes" else {})}
    return _Leida(guardada["corte"], familia, [
        (f"{familia}:{codigo}", {_domingo(anio, s).isoformat(): n for s, n in enumerate(valores, 1) if s <= _cuantas(anio)})
        for codigo, valores in lugares.items()])


def _cuantas(anio: int) -> int:
    """Las semanas de ese año. Un caso con la fecha mal escrita puede traer una más."""
    return ext_salud.previa(anio + 1, 1)[1]


def _de_la_semanal(estado: dict) -> Iterator[_Leida]:
    """Los casos de dengue de la temporada en la sala semanal, que también trae los años anteriores. Solo si llegaron todos los
    departamentos, y para completar la historia de la diaria: sin ella no empieza una."""
    guardada = estado.get("dengue") if "cdc-diaria-dengue" in estado else None
    if not guardada or ext_salud._faltan(guardada["sala"]):
        return
    series = ext_salud._series(guardada["sala"]["series"])
    if set(series) != {"PE", *departamentos()}:
        return
    corte = date.fromisoformat(guardada["corte"])
    yield _Leida(guardada["corte"], "dengue-se", [(f"dengue-se:{c}", _por_semana(anios, corte)) for c, anios in series.items()])


def _por_semana(anios: dict, corte: date) -> dict[str, float]:
    """Domingo → casos, de la serie acumulada. Sin las semanas que faltan o que una corrección dejó en negativo."""
    casos = {_domingo(anio, s): ext_salud.casos_semana(anios, anio, s)
             for anio in range(DESDE.year, ext_salud.se_de(corte)[0] + 1) for s in range(1, _cuantas(anio) + 1)}
    return {d.isoformat(): n for d, n in casos.items() if d >= DESDE and n is not None and n >= 0}


def _del_observatorio(estado: dict) -> Optional[_Leida]:
    """Las semanas de leptospirosis del año anterior, que la sala diaria deja de mostrar en enero."""
    guardada = estado.get(OBSERVATORIO) if "cdc-diaria-leptospirosis" in estado else None
    if not guardada:
        return None
    anio, casos = guardada["anio"], guardada["casos"]
    lugares = {"PE": [sum(c) for c in zip(*casos.values())], **casos}
    return _Leida(guardada["corte"], "leptospirosis-se", [
        (f"leptospirosis-se:{c}", {_domingo(anio, s).isoformat(): n for s, n in enumerate(valores, 1)}) for c, valores in lugares.items()])


def rechazos(estado: dict) -> list[str]:
    """Lo guardado que no se usó en la historia, para decirlo. Uno que sí se usó cuadra consigo mismo."""
    leida = _del_observatorio(estado)
    if leida is None or _cuadra(leida, estado["series"]):
        return []
    return [f"el Observatorio del {leida.corte} no cuadra con la sala diaria de leptospirosis: no se usa, y pueden faltar semanas del año anterior"]


def _cuadra(leida: _Leida, memoria: dict) -> bool:
    """Suma lo mismo que lo que ya se sabía del país, en las semanas que se leyeron completas."""
    id_, nuevas = leida.lugares[0]
    antes, cortes = memoria["semanas"].get(id_, {}), memoria.get("cortes", {})
    comunes = [d for d in nuevas if antes.get(d) and not _a_medias(id_, date.fromisoformat(d), date.max, cortes)]
    sabido = sum(antes[d] for d in comunes)
    return bool(comunes) and abs(sum(nuevas[d] for d in comunes) - sabido) <= DIFIERE * sabido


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
    return (i["id"] in DIARIOS + FOTOS_PRONOSTICO or i["id"] in PROMEDIOS) and i["estado"] == "vigente" and i["valor"] is not None


def _poda(dias: dict[str, dict], ahora: datetime) -> dict[str, dict]:
    corta = (ahora.astimezone(LIMA).date() - 2 * UN_ANIO).isoformat()
    return {id_: {d: v for d, v in suyos.items() if d >= corta} for id_, suyos in dias.items()}


def _anota_leidas(memoria: dict, leidas: Iterable[_Leida]) -> None:
    """De cada semana vale la lectura de corte más nuevo. Se recuerda cuál fue: una más vieja no la reemplaza."""
    for leida in leidas:
        cortes = memoria.setdefault("cortes", {}).setdefault(leida.familia, {})
        suyas = {d for d in leida.semanas() if d >= GUARDA.isoformat() and leida.corte >= cortes.get(d, "")}
        cortes.update(dict.fromkeys(suyas, leida.corte))
        _anota_semanas(memoria, [(id_, {d: n for d, n in valores.items() if d in suyas}) for id_, valores in leida.lugares])


def _anota_semanas(memoria: dict, lecturas: Iterable[tuple[str, dict]]) -> None:
    for id_, nuevas in _tapadas(lecturas).items():
        memoria["semanas"].setdefault(id_, {}).update(nuevas)


def anota(estado: dict, indicadores: list[dict], ahora: datetime) -> dict[str, dict]:
    """Suma a la memoria lo leído en esta corrida. Una semana corregida reemplaza a la de antes."""
    memoria = estado.setdefault("series", {"semanas": {}, "dias": {}})
    for enfermedad in ext_diaria.ENFERMEDADES:
        if guardada := estado.get(f"cdc-diaria-{enfermedad}"):
            ext_fin_de_anio.siembra(memoria, enfermedad, ext_diaria.anio_de(guardada))
    _anota_leidas(memoria, [*_de_diarias(estado), *_de_la_semanal(estado)])
    otra = _del_observatorio(estado)
    _anota_leidas(memoria, [otra] if otra and _cuadra(otra, memoria) else [])
    _anota_semanas(memoria, _de_salas(estado))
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


def _a_medias(id_: str, domingo: date, hasta: date, cortes: dict[str, dict[str, str]]) -> bool:
    """Si a esa semana todavía le faltaban casos por llegar la última vez que se leyó."""
    corte = cortes.get(id_.partition(":")[0], {}).get(domingo.isoformat())
    leida = min(hasta, date.fromisoformat(corte)) if corte else hasta
    return _edad(domingo, leida) < MADURA


def _edad(domingo: date, dia: date) -> int:
    """Días desde que cerró."""
    return (dia - domingo).days - 6


def _perdidas(id_: str, semanas: list[date], hasta: date, cortes: dict[str, dict[str, str]]) -> set[date]:
    """Las que quedaron a medias y ya nadie va a completar."""
    if not id_.startswith(ext_diaria.ENFERMEDADES):
        return set()
    return {s for s in semanas if _edad(s, hasta) >= ESPERA and _a_medias(id_, s, hasta, cortes)}


def _incompletas(id_: str, semanas: list[date], hasta: date, cortes: dict[str, dict[str, str]]) -> int:
    """Cuántas del final, desde la primera a la que le faltan casos. Esa puede no ser de las más nuevas: en enero, las de diciembre."""
    if not id_.startswith(ext_diaria.ENFERMEDADES):
        return min(1, len(semanas))
    esperan = [n for n, s in enumerate(semanas) if _edad(s, hasta) < ESPERA and _a_medias(id_, s, hasta, cortes)]
    return len(semanas) - esperan[0] if esperan else 0


def _desde(ultima: date) -> list[date]:
    return [DESDE + timedelta(weeks=n) for n in range((ultima - DESDE).days // 7 + 1)]


def _con_previos(serie: Optional[dict], de) -> Optional[dict]:
    """Con lo de antes de ``desde``: ``de(domingo)`` da el valor de esa semana. Solo las seguidas
    hasta ``desde``: el pronóstico no cruza un hueco, y lo de antes de uno pesaría sin que nadie lo lea."""
    if not serie:
        return serie
    antes = [de(date.fromisoformat(serie["desde"]) - timedelta(weeks=n)) for n in range(PREVIAS, 0, -1)]
    if None in antes:
        antes = antes[len(antes) - antes[::-1].index(None):]
    return {**serie, "previos": antes} if antes else serie


def _con_perdidas(serie: Optional[dict], perdidas: set[date]) -> Optional[dict]:
    """Con el nombre de las que nadie va a completar: la pantalla suma las demás y dice cuáles faltan."""
    return {**serie, "perdidas": sorted(s.isoformat() for s in perdidas)} if serie and perdidas else serie


def semanal(id_: str, vistas: dict, hasta: date, cortes: Optional[dict[str, dict[str, str]]] = None) -> Optional[dict]:
    """De ``DESDE`` a la última semana leída que ya cerró: la que está en curso no se compara con ninguna. Una semana que falta en medio
    va como ``null``."""
    antes = referencia().get(id_, {})
    cerradas = [d for d in map(date.fromisoformat, vistas) if d + timedelta(days=6) < hasta]
    if not cerradas or max(cerradas) < DESDE:
        return None
    semanas, cortes = _desde(max(cerradas)), cortes or {}
    todas, perdidas = {**antes, **vistas}, _perdidas(id_, semanas, hasta, cortes)
    valores = [None if s in perdidas else todas.get(s.isoformat()) for s in semanas]
    serie = _serie(DESDE, 7, valores, _incompletas(id_, semanas, hasta, cortes), [todas.get((s - UN_ANIO).isoformat()) for s in semanas])
    if id_.endswith(":PE"):  # por departamento no se pronostica, y serían 25 veces más números
        serie = _con_previos(serie, lambda s: todas.get(s.isoformat()))
    return _con_perdidas(serie, perdidas)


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
    serie = _serie(desde, 7, [_promedio(id_, dias, s) for s in semanas], 0, [_promedio(id_, dias, s - UN_ANIO) for s in semanas])
    return _con_previos(serie, lambda s: _promedio(id_, dias, s))


def _fechas(indicadores: list[dict]) -> dict[str, Optional[str]]:
    """Familia → hasta cuándo llega su dato del país. Un departamento con 1 a 4 personas no da su número y viene sin fecha, pero sus
    semanas anteriores sí se conocen: son las de la misma sala."""
    return {i["id"].partition(":")[0]: i["datosHasta"] for i in indicadores if i["id"].endswith(":PE")}


def _de(i: dict, memoria: dict, ahora: datetime, fechas: dict[str, Optional[str]]) -> Optional[dict]:
    id_, hoy = i["id"], ahora.astimezone(LIMA).date()
    if id_ in PROMEDIOS:
        return promedios(id_, memoria["dias"].get(id_, {}), hoy)
    if id_ in DIARIOS + FOTOS_PRONOSTICO:
        return _con_totales(id_, diaria(id_, memoria["dias"].get(id_, {}), hoy), memoria["dias"].get(_total(id_), {}))
    datos_hasta = i["datosHasta"] or fechas.get(id_.partition(":")[0])
    if id_ not in memoria["semanas"] or not datos_hasta:
        return None
    return semanal(id_, memoria["semanas"][id_], desde_iso(datos_hasta).astimezone(LIMA).date(), memoria.get("cortes"))


def agrega(estado: dict, indicadores: list[dict], ahora: datetime) -> None:
    memoria = anota(estado, indicadores, ahora)
    fechas = _fechas(indicadores)
    for i, serie in [(i, _de(i, memoria, ahora, fechas)) for i in indicadores]:  # todas o ninguna
        if serie:
            i["serie"] = serie
