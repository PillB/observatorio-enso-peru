"""La memoria de la lista de dengue: la rama ``data-dengue``.

* ``casos/AAAA.json``: la última lectura de cada año, con las casillas de 1 a 4 casos tapadas. La sala del CDC solo muestra el
  año en curso, así que en enero las semanas de diciembre salen de aquí. ``cierra`` completa el año que terminó.
* ``cortes.json``: el total del país por semana en cada corte, y los avisos que nacieron al compararlo con el anterior. Duran siete
  días: la corrida siguiente ya compara con el corte cambiado y no los volvería a dar.
* ``pendiente.json``: una lectura que cambió demasiado y espera a que otros dos cortes la repitan.
"""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple, Optional

from ..geo import gazetteer
from .den_lista import DIAS_MINIMOS, TAPADO, Anio, completa, dias, lugar, tapa
from .den_modelo import SEMANAS
from .den_sala import Lectura, aviso
from .ext_base import FuenteCaida
from .ext_salud import _domingo_1, fechas_se

#: Una lectura cuyas semanas cerradas pasan de lo que explica el atraso, o bajan más de un quinto, no se cree a la primera.
SUBE_DEMAS, BAJA_DEMAS, MARGEN = 1.3, 0.8, 100
#: Un distrito cuyas semanas ya leídas se duplican, o quedan en la mitad, de un corte al siguiente: una carga de casos de semanas
#: atrás, un borrado o un error. Se miran las doce juntas, las cuatro últimas y las dos últimas, que son las que más pesan en el modelo.
VECES, TRAMOS = 2, (2, 4, SEMANAS)
#: Y con cuántos casos de diferencia: (si pierde, si gana). En pocas semanas los casos que llegan tarde mueven cientos, casi siempre
#: hacia arriba. Entre las dos lecturas del CDC de diciembre de 2026, a ocho días, así no avisa ninguno; con 100 y 100, seis.
POCAS, DESDE_POCAS, DESDE = 4, (200, 500), (100, 100)
#: Cuántos distritos se nombran, los que más casos ganaron o perdieron; de los demás se dice cuántos son.
NOMBRA = 10
#: Cuántos días se repite un aviso que nació al comparar dos cortes.
DURA_DIAS = 7
#: Con cuántos cortes distintos que digan lo mismo se acepta. Un error de carga dura menos; una corrección de verdad se queda.
REPITEN, IGUAL = 3, 0.05
#: Días después de su última semana en que un año ya casi no cambia.
CIERRE_DIAS = 14
#: Qué parte de los casos puede cambiar de distrito o de semana entre dos lecturas de las mismas semanas. Entre la sala y el Observatorio
#: del CDC cambia entre el 10 y el 21 %; con los nombres corridos un lugar, el 131 %. Y qué parte conserva al menos un departamento: el
#: que más se aparta entre las dos trae el 40 %.
MUEVE, FALTA = 0.5, 0.25


class Rechazada(FuenteCaida):
    """La lectura llegó entera, pero no es creíble frente a la anterior."""


def lee(ruta: Path, vacio):
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else vacio


def escribe(ruta: Path, doc) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    os.replace(temporal, ruta)


# --- Comparar con el corte anterior ---------------------------------------------------------------------------------------

def cerradas(m: Lectura) -> list[int]:
    """Los casos del país en las semanas que ya terminaron. La que corre no se guarda: con tan pocos distritos, el total del
    país descubriría las casillas tapadas."""
    return [n for s, n in enumerate(m.pais, 1) if fechas_se(m.anio, s)[1] < m.corte]


def _resumida(m: Lectura) -> dict:
    pais = cerradas(m)
    n = len(pais)
    return {"anio": m.anio, "total": sum(pais), "semanas": {str(s): pais[s - 1] for s in range(max(1, n - SEMANAS + 1), n + 1)}}


def _techo(casos: int, semana: tuple[int, int], corte: date) -> float:
    """Hasta cuánto puede crecer una semana ya cerrada por los casos que faltaba notificar."""
    parte = completa(max(dias(semana, corte), DIAS_MINIMOS))
    return SUBE_DEMAS * casos / parte + MARGEN


def cambio(m: Lectura, corte: str, d: dict) -> tuple[Optional[str], float]:
    """(qué cambió más de lo creíble, razón entre los totales) en las semanas que el corte anterior ya tenía cerradas."""
    semanas = {int(s): n for s, n in d["semanas"].items()}
    ahora, dia = m.pais[:max(semanas, default=0)], date.fromisoformat(corte)
    saltan = [s for s, n in semanas.items() if ahora[s - 1] > _techo(n, (m.anio, s), dia)]
    viejas, viejas_ahora = d["total"] - sum(semanas.values()), sum(ahora[:min(semanas, default=1) - 1])
    razon = sum(ahora) / d["total"] if d["total"] else 1.0
    if saltan:
        s = saltan[-1]
        return f"la semana {s} pasó de {semanas[s]} a {ahora[s - 1]} casos", razon
    if viejas_ahora > SUBE_DEMAS * viejas + MARGEN:
        return f"las semanas más viejas pasaron de {viejas} a {viejas_ahora} casos", razon
    if razon < BAJA_DEMAS and d["total"] - sum(ahora) > MARGEN:
        return f"las semanas cerradas el {corte} bajaron de {d['total']} a {sum(ahora)} casos", razon
    return None, razon


def _tramo(casos: dict, semanas: range, corridas: int = 0) -> dict[str, list[float]]:
    """Esas semanas de cada distrito (o las que están ``corridas`` lugares más allá), con 2 por cada casilla tapada."""
    return {c: [TAPADO if (n := tapa(v[s - 1 + corridas])) is None else n for s in semanas] for c, v in casos.items()}


def _aparta(antes: dict[str, list[float]], ahora: dict[str, list[float]]) -> float:
    """Los casos que no coinciden, distrito por distrito y semana por semana, como parte de los de antes."""
    nada = [0.0] * max(map(len, [*antes.values(), *ahora.values()]), default=0)
    dif = sum(abs(p - q) for c in {*antes, *ahora} for p, q in zip(antes.get(c, nada), ahora.get(c, nada)))
    return dif / sum(map(sum, antes.values()))


def desencaja(antes: dict, ahora: dict, comunes: int) -> Optional[str]:
    """Si los casos están en otra semana o en otro distrito que en la lectura anterior: el total del país cambia poco y las sumas cuadran.
    Se comparan hasta doce semanas, sin la primera ni la última común, que se necesitan para probar un lugar más allá o más acá. Vienen
    corridas si así la diferencia baja a menos de la mitad: con solo crecer ya se parecerían algo más a la de al lado."""
    semanas = range(max(2, comunes - SEMANAS), comunes)
    a = _tramo(antes, semanas)
    if len(semanas) < POCAS or sum(map(sum, a.values())) < MARGEN:
        return None
    aparta = _aparta(a, _tramo(ahora, semanas))
    if min(_aparta(a, _tramo(ahora, semanas, k)) for k in (-1, 1)) < aparta / 2:
        return "las semanas vienen corridas: cada una trae los casos que antes tenía la de al lado"
    return f"los casos por distrito y semana cambiaron en un {round(100 * aparta)} %" if aparta > MUEVE else None


def faltan(antes: dict, ahora: dict, comunes: int) -> list[str]:
    """Los departamentos que en las doce últimas semanas comunes tenían 100 casos o más y ya no traen ni la cuarta parte. En la sala lo
    avisan ``por_distrito`` y ``den_lista.silencios``; en el Observatorio nadie más lo vería."""
    semanas = range(max(1, comunes - SEMANAS + 1), comunes + 1)
    a, b = ({d: sum(sum(v) for c, v in _tramo(x, semanas).items() if c[:2] == d) for d in {c[:2] for c in antes}} for x in (antes, ahora))
    return [gazetteer().deps[d]["name"] for d in sorted(a) if a[d] >= MARGEN and b[d] < FALTA * a[d]]


def _parecidas(a: dict, b: dict) -> bool:
    """Las dos dicen lo mismo en las semanas viejas de ambas: 5 % de diferencia o menos en cada una."""
    comunes = sorted(set(a) & set(b), key=int)[:-2] or sorted(set(a) & set(b))
    return bool(comunes) and all(abs(a[s] - b[s]) <= IGUAL * max(a[s], b[s]) + MARGEN / 10 for s in comunes)


def _espera(carpeta: Path, m: Lectura, que: str) -> list[dict]:
    """Anota la lectura dudosa. Si ya son tres cortes que la repiten, se acepta y se dice; si no, se rechaza."""
    ruta, mia, corte = carpeta / "pendiente.json", _resumida(m), m.corte.isoformat()
    antes = lee(ruta, None)
    cortes = antes["cortes"] if antes and antes["anio"] == m.anio and _parecidas(antes["semanas"], mia["semanas"]) else []
    cortes = sorted({*cortes, corte})
    if len(cortes) >= REPITEN:
        return [aviso("den-cambio-grande", f"El CDC cambió mucho sus cifras: {que}. Tres cortes seguidos lo repiten y se usa.")]
    escribe(ruta, {**mia, "cortes": cortes})
    raise Rechazada(f"{que}. Se acepta si {REPITEN} cortes distintos lo repiten; van {len(cortes)}")


def _conocidos(casos: dict, codigo: str, semanas: list[tuple[int, int]], corte: date) -> float:
    """Los casos de un distrito en esas semanas, con lo que faltaba por llegar en ese corte y 2 por cada casilla tapada."""
    v = casos.get(codigo)
    return sum((TAPADO if (n := tapa(v[s[1] - 1])) is None else n) / completa(dias(s, corte)) for s in semanas) if v else 0.0


def _diferencia(antes: float, ahora: float, semanas: int) -> float:
    """Los casos que ganó (o perdió, en negativo) en ese tramo, si cambió demasiado; 0 si no."""
    pierde, gana = DESDE_POCAS if semanas < POCAS else DESDE
    d = ahora - antes
    return d if (d >= gana or -d >= pierde) and max(antes, ahora) >= VECES * min(antes, ahora) else 0.0


def por_distrito(m: Lectura, antes: dict) -> list[dict]:
    """Los distritos que cambiaron demasiado en las semanas que el corte anterior ya tenía, en cualquiera de los ``TRAMOS``.
    ``den_lista.saltos`` solo mira las semanas de una misma lectura: una carga repartida en varias, o un distrito borrado, se ve
    comparando los dos cortes. En enero, los tramos tienen las semanas que haya del año."""
    viejo = date.fromisoformat(antes["corte"])
    hasta = usables(m.anio, antes["semanas"], viejo)
    semanas = [(m.anio, s) for s in range(max(1, antes["semanas"] - SEMANAS + 1), hasta + 1)]
    distritos, tramos = sorted({*antes["casos"], *m.casos}), [semanas[-n:] for n in TRAMOS]
    todos = {c: max((_diferencia(_conocidos(antes["casos"], c, x, viejo), _conocidos(m.casos, c, x, m.corte), len(x)) for x in tramos), key=abs)
             for c in distritos}
    cambian = sorted((c for c in distritos if todos[c]), key=lambda c: -abs(todos[c]))
    return [_cambio_de_distrito(lugar(c), todos[c] > 0, viejo, m.corte) for c in cambian[:NOMBRA]] + _y_mas(len(cambian) - NOMBRA, viejo, m.corte)


def _y_mas(n: int, viejo: date, corte: date) -> list[dict]:
    """Si el CDC rehace todas sus cifras pueden ser más de cien distritos: con uno por uno, el aviso no cabría en la incidencia."""
    return [aviso("den-salto", f"Distritos que también cambiaron al doble o a la mitad entre el corte del {viejo:%d/%m/%Y} y el del {corte:%d/%m/%Y}: "
                  f"{n} más.")] if n > 0 else []


def _cambio_de_distrito(donde: dict, sube: bool, viejo: date, corte: date) -> dict:
    que, dice, puede = (("den-salto", "el doble o más", "una carga de casos atrasados") if sube else
                        ("den-borrado", "la mitad o menos", "una corrección, y no quiere decir que el brote terminó,"))
    return aviso(que, f"{donde['nombre']}, {donde['departamento']}: en las mismas semanas, el corte del {corte:%d/%m/%Y} trajo {dice} de los casos que "
                 f"tenía el del {viejo:%d/%m/%Y}. Puede ser {puede} o un error: compruébelo antes de usarlo.")


def _no_retrocede(m: Lectura, corte: str, semanas: int) -> None:
    """Ni más vieja ni con menos semanas que ese corte. En enero la sala puede seguir en diciembre con el año ya completo."""
    if m.corte.isoformat() < corte:
        raise Rechazada(f"trae el corte del {m.corte} y de {m.anio} ya hay uno más nuevo, del {corte}")
    if (trae := len(cerradas(m))) < semanas:
        raise Rechazada(f"trae {trae} semanas terminadas de {m.anio} y el corte del {corte} ya tenía {semanas}")


def _sin_ceros(quien: str, anio: int, pais: list[int]) -> None:
    """Desde 2018, la semana con menos casos en el país tuvo 21: un cero es una semana que la fuente no llenó."""
    if 0 in pais:
        raise Rechazada(f"{quien} trae cero casos en el país en la semana {pais.index(0) + 1} de {anio}")


def compara(m: Lectura, cortes: dict, carpeta: Path) -> list[dict]:
    """La lectura contra el corte anterior del mismo año. Los descartes bajan un poco los totales y los casos atrasados los
    suben; más que eso es una falla de la fuente, o una carga que hay que mirar."""
    _sin_ceros("la sala", m.anio, m.pais[:usables(m.anio, len(m.pais), m.corte)])
    guardado = lee(carpeta / "casos" / f"{m.anio}.json", None)
    if guardado:  # el Observatorio también lo completa, y entonces va por delante de los cortes de la sala
        _no_retrocede(m, guardado["corte"], guardado["semanas"])
    antes = {c: d for c, d in cortes.items() if d["anio"] == m.anio}
    if not antes:
        return []
    corte, d = max(antes.items())
    _no_retrocede(m, corte, max(map(int, d["semanas"]), default=0))
    distritos = por_distrito(m, guardado) if guardado else []
    que, razon = cambio(m, corte, d)
    que = que or (desencaja(guardado["casos"], m.casos, usables(m.anio, guardado["semanas"], date.fromisoformat(corte))) if guardado else None)
    if que:
        return _espera(carpeta, m, que) + distritos
    if razon < 0.97:
        return [aviso("den-total-baja", f"Las semanas ya cerradas el {corte} bajaron {round(100 * (1 - razon))} % en esta lectura."), *distritos]
    return distritos


def recuerda(cortes: dict, corte: date, nuevos: list[dict]) -> list[dict]:
    """Los avisos de comparación de los últimos siete días y los de ahora."""
    desde = (corte - timedelta(days=DURA_DIAS)).isoformat()
    return [a for c, d in sorted(cortes.items()) if c > desde for a in d.get("avisos", [])] + nuevos


# --- Guardar y leer ---------------------------------------------------------------------------------------------------------

def _anio_tapado(corte: date, n: int, casos: dict[str, list[int]]) -> dict:
    return {"corte": corte.isoformat(), "semanas": n, "casos": {c: [tapa(x) for x in v[:n]] for c, v in sorted(casos.items()) if sum(v[:n])}}


def archiva(carpeta: Path, m: Lectura, cortes: dict, nuevos: list[dict]) -> None:
    """La lectura con sus casillas de 1 a 4 tapadas, y las doce últimas semanas del país, las que mira el modelo: con ellas se mide el
    atraso y se compara la lectura siguiente. ``nuevos``: los avisos de ``compara``, que se suman a los que ese corte ya tenía."""
    pais = cerradas(m)
    escribe(carpeta / "casos" / f"{m.anio}.json", {**_anio_tapado(m.corte, len(pais), m.casos), "pais": pais})
    propios = cortes.get(m.corte.isoformat(), {}).get("avisos", []) + nuevos
    cortes[m.corte.isoformat()] = {**_resumida(m), **({"avisos": propios} if propios else {})}
    escribe(carpeta / "cortes.json", dict(sorted(cortes.items())))
    (carpeta / "pendiente.json").unlink(missing_ok=True)


def _anio(doc: dict) -> Anio:
    return Anio(date.fromisoformat(doc["corte"]), doc["semanas"], doc["casos"], doc["pais"])


def lecturas(carpeta: Path, m: Lectura) -> dict[int, Anio]:
    """El año en curso y todos los anteriores como quedaron en el archivo: una lista comprobada hace dos años se vuelve a contar
    cada día, y sin su año saldría como perdida."""
    antes = {int(r.stem): _anio(lee(r, None)) for r in sorted((carpeta / "casos").glob("[0-9]*.json"))}
    return {**{a: d for a, d in antes.items() if a < m.anio}, m.anio: Anio(m.corte, len(m.pais), m.casos, m.pais)}


# --- Cerrar el año que terminó ----------------------------------------------------------------------------------------------

def semanas_del(anio: int) -> int:
    return (_domingo_1(anio + 1) - _domingo_1(anio)).days // 7


def usables(anio: int, semanas: int, corte: date) -> int:
    """Cuántas de las primeras ``semanas`` de ese año entran al modelo: las que habían terminado cuatro días antes del corte."""
    return sum(dias((anio, s), corte) >= DIAS_MINIMOS for s in range(1, semanas + 1))


def sin_cerrar(carpeta: Path, anio: int) -> bool:
    """Si a ese año le faltan semanas o se leyó por última vez antes de que terminaran de llegar sus casos."""
    d, n = lee(carpeta / "casos" / f"{anio}.json", None), semanas_del(anio)
    return d is None or d["semanas"] < n or dias((anio, n), date.fromisoformat(d["corte"])) < CIERRE_DIAS


def _cuadra(antes: dict, anio: int, pais: list[int], casos: dict[str, list[int]]) -> None:
    """El Observatorio dice lo mismo que se tenía, salvo en las tres últimas semanas: a esas les faltaba casi todo."""
    comunes = min(len(pais), antes["semanas"], semanas_del(anio) - 3)
    a, b = sum(antes["pais"][:comunes]), sum(pais[:comunes])
    if abs(a - b) > (1 - BAJA_DEMAS) * max(a, b) + MARGEN:
        raise Rechazada(f"el Observatorio trae {b} casos en las primeras {comunes} semanas de {anio} y el archivo tenía {a}")
    if que := desencaja(antes["casos"], casos, comunes):
        raise Rechazada(f"en el Observatorio, {que}")
    if deps := faltan(antes["casos"], casos, comunes):
        raise Rechazada(f"al Observatorio le faltan casi todos los casos de {', '.join(deps)}")


def cierra(carpeta: Path, anio: int, corte: date, casos: dict[str, list[int]]) -> bool:
    """Guarda el año leído del Observatorio del CDC, si es más nuevo que lo archivado. Devuelve si lo guardó.

    ``casos``: todas las semanas del año. El Observatorio rellena con ceros las que aún no tiene: se toman las que habían
    terminado cuatro días antes de su propia fecha."""
    n = usables(anio, semanas_del(anio), corte)
    antes = lee(carpeta / "casos" / f"{anio}.json", None)
    if n == 0 or (antes and antes["corte"] >= corte.isoformat()):
        return False
    pais = [sum(v[s] for v in casos.values()) for s in range(n)]
    _sin_ceros("el Observatorio", anio, pais)
    if antes:
        _cuadra(antes, anio, pais, casos)
    escribe(carpeta / "casos" / f"{anio}.json", {**_anio_tapado(corte, n, casos), "pais": pais})
    return True
