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
from typing import Callable, Iterable, NamedTuple, Optional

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
#: del CDC, con diez días de diferencia, cambió entre el 0,2 y el 14 % en 44 tramos de 2026; con los nombres corridos un lugar, el 131 %.
MUEVE = 0.3
#: Un departamento con 40 casos o más en el tramo que queda en menos de la cuarta parte, o con 10 en el año que se queda sin ninguno.
FALTA_DESDE, FALTA, VACIO_DESDE = 40, 0.25, 10
#: Y cuánto pueden diferir por distrito dos cortes que dicen lo mismo. Con todo corrido una semana, lo menos que cambió desde 2018 fue 24 %.
IGUAL_DISTRITO = 0.1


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


def _contado(n: Optional[int]) -> float:
    return TAPADO if tapa(n) is None else float(n)


def _tramo(casos: dict, semanas: Iterable[int], parte: Callable[[int], float] = lambda s: 1.0) -> dict[str, list[float]]:
    """Esas semanas de cada distrito, con 2 por cada casilla tapada; ``parte``: cuánto de cada una se había notificado."""
    partes = [(s, parte(s)) for s in semanas]
    return {c: [_contado(v[s - 1]) / p for s, p in partes] for c, v in casos.items()}


def _suma(tramo: dict[str, list[float]]) -> float:
    return sum(map(sum, tramo.values()))


def _aparta(antes: dict[str, list[float]], ahora: dict[str, list[float]]) -> float:
    """Los casos que no coinciden, distrito por distrito y semana por semana, como parte de los de antes."""
    nada = [0.0] * max(map(len, [*antes.values(), *ahora.values()]), default=0)
    return sum(abs(p - q) for c in {*antes, *ahora} for p, q in zip(antes.get(c, nada), ahora.get(c, nada))) / max(_suma(antes), 1.0)


def _por_semana(antes: dict[str, list[float]], ahora: dict[str, list[float]]) -> list[float]:
    cuantas = len(next(iter(antes.values()), []))
    return [_aparta(*({c: [v[i]] for c, v in x.items()} for x in (antes, ahora))) for i in range(cuantas)]


class _Par(NamedTuple):
    """Dos lecturas del mismo año y las semanas, hasta doce, que ya estaban cerradas en las dos."""
    anio: int
    antes: Anio
    ahora: Anio
    semanas: Iterable[int]

    def tramos(self) -> tuple[dict[str, list[float]], dict[str, list[float]]]:
        """Las dos con lo que a cada una le faltaba por llegar."""
        return tuple(_tramo(x.casos, self.semanas, lambda s: completa(dias((self.anio, s), x.corte))) for x in (self.antes, self.ahora))

    def corridas(self, k: int) -> bool:
        """Si lo de ahora es lo de antes ``k`` lugares más allá: en más de la mitad de las semanas la diferencia baja así a menos de la mitad. Con
        solo crecer ya se parecería algo más a la de al lado, y una sola semana mal cargada no las corre todas. Corridas se comparan como
        llegaron, porque son la misma semana con otro número; derechas, de las dos formas: a una recién cerrada le pueden haber llegado muchos."""
        otras = [s for s in self.semanas if 1 <= s + k <= usables(self.anio, self.ahora.semanas, self.ahora.corte)]
        antes = _tramo(self.antes.casos, otras)
        al_lado = _por_semana(antes, _tramo(self.ahora.casos, [s + k for s in otras]))
        derechas = map(min, _por_semana(antes, _tramo(self.ahora.casos, otras)), _por_semana(*self._replace(semanas=otras).tramos()))
        return _suma(antes) >= MARGEN and 2 * sum(2 * x < y for x, y in zip(al_lado, derechas)) > len(otras)


def _par(anio: int, antes: Anio, ahora: Anio) -> _Par:
    n = min(usables(anio, x.semanas, x.corte) for x in (antes, ahora))
    return _Par(anio, antes, ahora, range(max(1, n - SEMANAS + 1), n + 1))


def desencaja(par: _Par) -> Optional[str]:
    """Si los casos están en otra semana o en otro distrito que en la lectura anterior: el total del país cambia poco y las sumas cuadran.
    Con menos de cuatro semanas en común solo se mira si vienen corridas: a las últimas les siguen llegando casos."""
    if any(par.corridas(k) for k in (-1, 1)):
        return "las semanas vienen corridas: cada una trae los casos que antes tenía la de al lado"
    antes, ahora = par.tramos()
    if len(par.semanas) < POCAS or _suma(antes) < MARGEN or (aparta := _aparta(antes, ahora)) <= MUEVE:
        return None
    return f"los casos por distrito y semana cambiaron en un {round(100 * aparta)} %"


def _por_departamento(par: _Par) -> dict[str, tuple[float, float]]:
    """Los casos de cada departamento en esas semanas, antes y ahora."""
    antes, ahora = par.tramos()
    return {d: tuple(_suma({c: v for c, v in x.items() if c[:2] == d}) for x in (antes, ahora)) for d in sorted({c[:2] for c in antes})}


def faltan(par: _Par) -> list[str]:
    """Los códigos de los departamentos que en esas semanas tenían casos y ya no traen ni la cuarta parte, o que perdieron todos los del año."""
    casi = {d for d, (a, b) in _por_departamento(par).items() if a >= FALTA_DESDE and b < FALTA * a}
    del_anio = _por_departamento(par._replace(semanas=range(1, par.semanas.stop)))
    return sorted(casi | {d for d, (a, b) in del_anio.items() if a >= VACIO_DESDE and not b})


def _departamento(d: str) -> str:
    return gazetteer().deps[d]["name"]


def _se_repite(p: dict, mia: dict) -> bool:
    """Las dos dudosas dicen lo mismo en sus semanas viejas: 5 % de diferencia o menos en el total de cada una, y los mismos distritos. Los
    totales solos no bastan: tres tablas con los distritos cambiados de tres formas distintas suman igual."""
    a, b = p["semanas"], mia["semanas"]
    comunes = sorted(set(a) & set(b), key=int)[:-2] or sorted(set(a) & set(b))
    por_distrito = [{c: [_contado(v[list(x["semanas"]).index(s)]) for s in comunes] for c, v in x["casos"].items()} for x in (p, mia)]
    return bool(comunes) and all(abs(a[s] - b[s]) <= IGUAL * max(a[s], b[s]) + MARGEN / 10 for s in comunes) and _aparta(*por_distrito) <= IGUAL_DISTRITO


def _espera(carpeta: Path, m: Lectura, que: str) -> list[dict]:
    """Anota la lectura dudosa. Si ya son tres cortes que la repiten, se acepta y se dice; si no, se rechaza."""
    ruta, mia, corte = carpeta / "pendiente.json", _resumida(m), m.corte.isoformat()
    ultimas = slice(len(cerradas(m)) - len(mia["semanas"]), len(cerradas(m)))
    mia = {**mia, "casos": {c: [tapa(n) for n in v[ultimas]] for c, v in sorted(m.casos.items()) if any(v[ultimas])}}
    antes = lee(ruta, None)
    cortes = antes["cortes"] if antes and antes["anio"] == m.anio and "casos" in antes and _se_repite(antes, mia) else []
    cortes = sorted({*cortes, corte})
    if len(cortes) >= REPITEN:
        return [aviso("den-cambio-grande", f"El CDC cambió mucho sus cifras: {que}. Tres cortes seguidos lo repiten y se usa.")]
    escribe(ruta, {**mia, "cortes": cortes})
    raise Rechazada(f"{que}. Se acepta si {REPITEN} cortes distintos lo repiten; van {len(cortes)}")


def _conocidos(casos: dict, codigo: str, semanas: list[tuple[int, int]], corte: date) -> float:
    """Los casos de un distrito en esas semanas, con lo que faltaba por llegar en ese corte y 2 por cada casilla tapada."""
    v = casos.get(codigo)
    return sum(_contado(v[s[1] - 1]) / completa(dias(s, corte)) for s in semanas) if v else 0.0


def _diferencia(antes: float, ahora: float, semanas: int) -> float:
    """Los casos que ganó (o perdió, en negativo) en ese tramo, si cambió demasiado; 0 si no."""
    pierde, gana = DESDE_POCAS if semanas < POCAS else DESDE
    d = ahora - antes
    return d if (d >= gana or -d >= pierde) and max(antes, ahora) >= VECES * min(antes, ahora) else 0.0


def por_lugar(m: Lectura, antes: dict) -> list[dict]:
    """Los departamentos que ya casi no traen casos y, de los demás, los distritos que cambiaron demasiado."""
    deps, viejo = faltan(_par(m.anio, _anio(antes), _leida(m))), date.fromisoformat(antes["corte"])
    otros = {**antes, "casos": {c: v for c, v in antes["casos"].items() if c[:2] not in deps}}
    return [aviso("den-borrado", f"{_departamento(d)}: en las mismas semanas, el corte del {m.corte:%d/%m/%Y} trajo menos de la cuarta parte de los casos "
                  f"de todo el departamento que tenía el del {viejo:%d/%m/%Y}. Puede faltar en la fuente: compruébelo, no lo tome como una mejora.")
            for d in deps] + por_distrito(m._replace(casos={c: v for c, v in m.casos.items() if c[:2] not in deps}), otros)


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


def _sin_ceros(quien: str, anio: int, pais: list[int], ultimas: int = 53) -> None:
    """Desde 2018, la semana con menos casos en el país tuvo 21: un cero es una semana que la fuente no llenó."""
    vacias = [s for s, n in enumerate(pais, 1) if not n and s > len(pais) - ultimas]
    if vacias:
        raise Rechazada(f"{quien} trae cero casos en el país en la semana {vacias[0]} de {anio}")


def sin_novedad(m: Lectura, carpeta: Path) -> tuple[Lectura, list[dict]]:
    """Otra fecha sobre la misma tabla: vale la fecha anterior. Con la nueva, el modelo daría por llegados unos casos que siguen faltando, y la
    lista bajaría sin que nada haya cambiado."""
    g = lee(carpeta / "casos" / f"{m.anio}.json", None)
    if not g or not g["semanas"] or m.corte.isoformat() <= g["corte"]:
        return m, []
    n = g["semanas"]
    if (m.pais[:n], _anio_tapado(m.corte, n, m.casos)["casos"]) != (g["pais"], g["casos"]):
        return m, []
    viejo = date.fromisoformat(g["corte"])
    return m._replace(corte=viejo), [aviso("den-corte-repetido", f"La sala dice que su corte es del {m.corte:%d/%m/%Y}, pero trae los mismos casos que el del "
                                           f"{viejo:%d/%m/%Y}, distrito por distrito: esta lista usa la fecha de antes.")]


def compara(m: Lectura, cortes: dict, carpeta: Path) -> list[dict]:
    """La lectura contra el corte anterior del mismo año. Los descartes bajan un poco los totales y los casos atrasados los
    suben; más que eso es una falla de la fuente, o una carga que hay que mirar."""
    _sin_ceros("la sala", m.anio, m.pais[:usables(m.anio, len(m.pais), m.corte)], SEMANAS)
    guardado = lee(carpeta / "casos" / f"{m.anio}.json", None)
    if guardado:  # el Observatorio también lo completa, y entonces va por delante de los cortes de la sala
        _no_retrocede(m, guardado["corte"], guardado["semanas"])
    antes = {c: d for c, d in cortes.items() if d["anio"] == m.anio}
    if not antes:
        return []
    corte, d = max(antes.items())
    _no_retrocede(m, corte, max(map(int, d["semanas"]), default=0))
    distritos = por_lugar(m, guardado) if guardado else []
    que, razon = cambio(m, corte, d)
    que = que or (desencaja(_par(m.anio, _anio(guardado), _leida(m))) if guardado else None)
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


def _leida(m: Lectura) -> Anio:
    return Anio(m.corte, len(m.pais), m.casos, m.pais)


def lecturas(carpeta: Path, m: Lectura) -> dict[int, Anio]:
    """El año en curso y todos los anteriores como quedaron en el archivo: una lista comprobada hace dos años se vuelve a contar
    cada día, y sin su año saldría como perdida."""
    antes = {int(r.stem): _anio(lee(r, None)) for r in sorted((carpeta / "casos").glob("[0-9]*.json"))}
    return {**{a: d for a, d in antes.items() if a < m.anio}, m.anio: _leida(m)}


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


def _cuadra(anio: int, antes: Anio, ahora: Anio) -> None:
    """El Observatorio dice lo mismo que se tenía, salvo en las tres últimas semanas: a esas les faltaba casi todo."""
    comunes = min(ahora.semanas, antes.semanas, semanas_del(anio) - 3)
    a, b = sum(antes.pais[:comunes]), sum(ahora.pais[:comunes])
    if abs(a - b) > (1 - BAJA_DEMAS) * max(a, b) + MARGEN:
        raise Rechazada(f"el Observatorio trae {b} casos en las primeras {comunes} semanas de {anio} y el archivo tenía {a}")
    par = _par(anio, antes._replace(semanas=comunes), ahora)
    if que := desencaja(par):
        raise Rechazada(f"en el Observatorio, {que}")
    if deps := faltan(par):
        raise Rechazada(f"al Observatorio le faltan casi todos los casos de {', '.join(map(_departamento, deps))}")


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
        _cuadra(anio, _anio(antes), Anio(corte, n, casos, pais))
    escribe(carpeta / "casos" / f"{anio}.json", {**_anio_tapado(corte, n, casos), "pais": pais})
    return True
