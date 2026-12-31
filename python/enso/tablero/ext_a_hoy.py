"""Lo que suma cada enfermedad de la sala diaria desde el 1 de noviembre hasta su último corte, y cuántos de esos casos están confirmados.

La semana que se muestra para comparar es la última completa (``ext_salud.cerrada``), y va una semana atrás. Esto es lo otro que hace falta para
decidir: todo lo notificado hasta hoy, con las semanas que aún se completan y la que está en curso. Puede subir, y por eso no se compara con nada.

Sale de la memoria de la historia (``ext_serie``) y no de la sala: en enero la sala solo trae el año nuevo, y la cuenta tiene que seguir.
El CDC llama «probable» al caso que cumple la definición y todavía no tiene laboratorio: es el que mucha gente llama sospechoso.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from . import ext_diaria
from .ext_base import LIMA, Contexto, Fuente, desde_iso
from .ext_boletines import LEPTO
from .ext_salud import DENGUE, _dia, de_diaria
from .ext_serie import TEMPORADA, UN_ANIO, _cuantas, _domingo, _perdidas

FUENTES: dict[str, Fuente] = {"dengue": DENGUE, "leptospirosis": LEPTO}
#: El total del año de la sala diaria que se compara con el de su corte anterior.
DEL_ANIO = {"dengue-casos:PE": "dengue"}
#: Lo más que puede bajar un total del año de un corte al otro para que todavía se compare. Es un criterio, no una medida: no hay caídas guardadas.
CAIDA = 0.02
#: Las de leptospirosis son de 1 a 4 casi todas las semanas: con otro total más, restando se sabrían.
CON_MUERTES = ("dengue",)


def _domingos(hasta: date) -> list[str]:
    """Las semanas desde la del 1 de noviembre hasta la de ese día."""
    return [(TEMPORADA + timedelta(weeks=n)).isoformat() for n in range((hasta - TEMPORADA).days // 7 + 1)]


def _hasta(semanas: dict, corte: date) -> date:
    """El corte, o el sábado anterior si la semana en curso no se sabe: aún no tiene columna, o lleva de 1 a 4 personas y restando se sabría."""
    ultima = date.fromisoformat(_domingos(corte)[-1])
    n = semanas.get(ultima.isoformat())
    return ultima - timedelta(days=1) if n is None or 0 < n < 5 else corte


def _suma(semanas: dict, hasta: date) -> Optional[int]:
    """Si falta una semana no hay total: uno incompleto se leería como la cuenta entera."""
    valores = [semanas.get(d) for d in _domingos(hasta)]
    return None if not valores or None in valores else sum(valores)


def _confirmados(estado: dict, enfermedad: str, leida: ext_diaria.Diaria, casos: dict) -> dict[str, int]:
    """Los de cada semana, guardados aparte porque en enero la sala ya no da los de diciembre. Con los casos de esa semana en
    la misma lectura: si otra sala los corrigió después, no salen, porque faltarían confirmados. Semana por semana, solo los del dengue (``_historia``)."""
    memoria = estado.setdefault("confirmados", {}).setdefault(enfermedad, {})
    todos = _por_domingo(leida, leida.pais("casos"))
    memoria.update({d: [n, todos[d]] for d, n in _por_domingo(leida, leida.confirmados or []).items() if d >= TEMPORADA.isoformat()})
    return {d: n for d, (n, suyos) in memoria.items() if casos.get(d) == suyos}


def _se_da(firmes: Optional[int], casos: Optional[int]) -> bool:
    """Ni los confirmados ni los probables, que salen restando, pueden ser de 1 a 4 personas."""
    return None not in (firmes, casos) and firmes <= casos and not any(0 < n < 5 for n in (firmes, casos - firmes))


def _historia(filas: list[dict], enfermedad: str, firmes: dict[str, int]) -> None:
    """Los confirmados de cada semana, en las mismas semanas que los casos: así «último mes» y «última semana» también dicen cuántos lo son.
    Una semana sin los suyos, o de antes de noviembre, va vacía."""
    por_id = {f["id"]: f for f in filas}
    fila, serie = por_id.get(f"{enfermedad}-confirmados-se:PE"), por_id.get(f"{enfermedad}-se:PE", {}).get("serie")
    if not fila or not serie:
        return
    dias = [(date.fromisoformat(serie["desde"]) + timedelta(days=serie["dias"] * k)).isoformat() for k in range(len(serie["valores"]))]
    valores = [firmes.get(d) if _se_da(firmes.get(d), n) else None for d, n in zip(dias, serie["valores"])]
    if any(v is not None for v in valores):
        fila["serie"] = {"desde": serie["desde"], "dias": serie["dias"], "valores": valores, "incompletos": serie["incompletos"]}


def _por_domingo(leida: ext_diaria.Diaria, valores: list[int]) -> dict[str, int]:
    return {_domingo(leida.anio, s).isoformat(): n for s, n in enumerate(valores, 1) if s <= _cuantas(leida.anio)}


def _sin_perdidas(id_: str, semanas: dict, hasta: date, cortes: dict) -> dict:
    """Las que quedaron a medio leer y ya nadie completó no cuentan (``ext_serie``): el total saldría bajo."""
    perdidas = _perdidas(id_, [date.fromisoformat(d) for d in semanas], hasta, cortes)
    return {d: n for d, n in semanas.items() if date.fromisoformat(d) not in perdidas}


def _de(ctx: Contexto, enfermedad: str, series: dict, filas: list[dict]) -> list[dict]:
    guardada = ctx.estado.get(f"cdc-diaria-{enfermedad}")
    if not guardada:
        return []
    leida, id_, cortes = ext_diaria._de(guardada), f"{enfermedad}-se:PE", series.get("cortes", {})
    firmes = _confirmados(ctx.estado, enfermedad, leida, series["semanas"].get(id_, {}))
    if not TEMPORADA <= leida.corte < TEMPORADA + UN_ANIO:
        return []
    if enfermedad in CON_MUERTES:
        _historia(filas, enfermedad, firmes)
    semanas = _sin_perdidas(id_, series["semanas"].get(id_, {}), leida.corte, cortes)
    hasta = _hasta(semanas, leida.corte)
    b = de_diaria(ctx, FUENTES[enfermedad], enfermedad, leida)
    return _filas(b, hasta, _suma(semanas, hasta), _suma(firmes, hasta)) + (_muertes(b, series["semanas"].get(f"{enfermedad}-muertes:PE", {}), leida.corte) if enfermedad in CON_MUERTES else [])


def _muertes(b, semanas: dict, corte: date) -> list[dict]:
    """Las muertes desde el 1 de noviembre, con las de la semana en curso: su historia no la trae, y al lado de los casos hasta hoy
    faltarían las más nuevas."""
    hasta = _hasta(semanas, corte)
    total = _suma(semanas, hasta)
    return [] if total is None else [{**b.personas(f"{b.que}-a-hoy-muertes:PE", f"Muertes por {b.que} del {_dia(TEMPORADA)} al {_dia(hasta)}, con las que se investigan",
                                                   "PE", total), "enlace": ext_diaria.pagina(b.que)}]


def _filas(b, hasta: date, total: Optional[int], firmes: Optional[int]) -> list[dict]:
    if total is None:
        return []
    rango = f"del {_dia(TEMPORADA)} al {_dia(hasta)}"
    filas = [b.personas(f"{b.que}-a-hoy:PE", f"Casos de {b.que} {rango}, confirmados y probables: puede subir", "PE", total)]
    if firmes is not None and firmes <= total and not 0 < total - firmes < 5:  # restando se sabrían los probables
        filas.append(b.personas(f"{b.que}-a-hoy-confirmados:PE", f"Casos confirmados de {b.que} {rango}", "PE", firmes, denominador=total))
    return [{**f, "enlace": ext_diaria.pagina(b.que)} for f in filas]


def agrega(ctx: Contexto, filas: list[dict]) -> None:
    filas += [f for e in FUENTES for f in _de(ctx, e, ctx.estado["series"], filas) if not f["datosHasta"] or desde_iso(f["datosHasta"]) <= ctx.ahora]  # una hora futura frena todo el envío


def _cortes_previos(estado: dict, fila: dict) -> list[list]:
    """[valor, corte] de cada corte anterior que guardó una mañana (``ext_corte``), el más nuevo primero, uno por corte y solo de la misma sala.

    La sala se conoce por su hora: la diaria corta a las 08:00 y la semanal al terminar el sábado. No cuentan igual: de una a otra, el total
    cambia sin que nadie haya enfermado."""
    hoy, por_corte = fila["datosHasta"], {}
    for _, corte in sorted(estado.get("cortes", {}).items(), reverse=True):
        valor, hasta = corte.get(fila["id"]) or (None, None)
        if hasta and hasta < hoy and hasta[10:] == hoy[10:]:
            por_corte.setdefault(hasta, [valor, hasta])
    return [por_corte[h] for h in sorted(por_corte, reverse=True)]


def _otro_anio(ahora: int, antes: int, corte: str) -> bool:
    """En enero la sala vuelve a empezar: su total cae a menos de la mitad. En otro mes, esa caída es una tabla a medias."""
    return ahora < antes / 2 and corte[5:7] in ("01", "02")


def _cayo(ahora: list, antes: list) -> bool:
    """Un total del año no baja tanto de un corte al otro. Puede ser una corrección o una tabla a medio cargar, y la sala no dice cuál."""
    return ahora[0] < antes[0] * (1 - CAIDA) and not _otro_anio(ahora[0], antes[0], ahora[1])


def corte_anterior(estado: dict, filas: list[dict]) -> list[str]:
    """Agrega lo que decía el total del año en el corte anterior de la sala, para decir cuántos casos se notificaron entre los dos. Devuelve los avisos
    para quien mantiene el robot.

    ``anterior`` no sirve para esto: es lo que decía el Tablero ayer a las 07:00, que por la tarde va dos cortes atrás y un domingo es el mismo corte.

    Si el total cae más de ``CAIDA``, no hay aumento ese día ni el siguiente: la vuelta a lo normal se leería como un salto."""
    avisos = []
    for id_, enfermedad in DEL_ANIO.items():
        fila = next((f for f in filas if f["id"] == id_ and f["valor"] is not None and f["datosHasta"]), None)
        previos = _cortes_previos(estado, fila) if fila else []
        if previos:
            nuevas, dichos = _contra_el_anterior(fila, enfermedad, previos)
            filas += nuevas
            avisos += dichos
    return avisos


def _contra_el_anterior(fila: dict, enfermedad: str, previos: list[list]) -> tuple[list[dict], list[str]]:
    """La fila del corte anterior, si se puede comparar, y los avisos."""
    hoy, previo = [fila["valor"], fila["datosHasta"]], previos[0]
    if _cayo(hoy, previo):
        return [], [f"el total de {enfermedad} bajó de {previo[0]} a {hoy[0]} entre el corte del {previo[1][:10]} y el del {hoy[1][:10]}: ¿corrección o tabla a medias? No se dice cuánto aumentó"]
    if (previos[1:] and _cayo(previo, previos[1])) or not _se_compara(hoy, previo):
        return [], []
    dia = _dia(desde_iso(previo[1]).astimezone(LIMA).date())
    return [{**fila, "id": f"{enfermedad}-casos-antes:PE", "nombre": f"Casos de {enfermedad} en lo que va del año, en el corte anterior, del {dia}",
             "valor": previo[0], "datosHasta": previo[1], "anterior": None}], []


def _se_compara(ahora: list, antes: list) -> bool:
    """Con 1 a 4 personas de diferencia no se da, ni contra el total de otro año."""
    return not _otro_anio(ahora[0], antes[0], ahora[1]) and not 0 < abs(ahora[0] - antes[0]) < 5
