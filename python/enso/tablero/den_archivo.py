"""La memoria de la lista de dengue: la rama ``data-dengue``.

* ``casos/AAAA.json``: la última lectura de cada año, con las casillas de 1 a 4 casos tapadas. La sala del CDC solo muestra el
  año en curso, así que en enero las semanas de diciembre salen de aquí. ``cierra`` completa el año que terminó.
* ``cortes.json``: el total del país por semana en cada corte, y los avisos que nacieron al compararlo con el anterior. Duran siete
  días: la corrida siguiente ya compara con el corte cambiado y no los volvería a dar.
* ``pendiente.json``: una lectura que cambió demasiado y espera a que otros dos cortes la repitan.
* ``comprobados.json``: los lugares que faltan y que alguien ya comprobó. Es el único que se escribe a mano, y aquí solo se lee.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from typing import Callable, Collection, Iterable, NamedTuple, Optional

from .den_lista import DIAS_MINIMOS, TAPADO, Anio, completa, dias, lugar, rara, tapa
from .den_modelo import SEMANAS
from .den_sala import Lectura, aviso, nombra, por_lugar, sin_repetir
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
#: Qué parte de los casos puede cambiar de distrito o de semana entre dos lecturas de las mismas semanas. En la única pareja que hay, la sala y el
#: Observatorio del CDC con diez días de diferencia, cambió el 14 % en las doce últimas; con los nombres corridos un lugar, el 131 %.
MUEVE = 0.3
#: Un departamento o una provincia con 40 casos o más en el tramo que queda en menos de la cuarta parte, o un departamento con 10 en el año
#: que se queda sin ninguno. Se dice hasta que vuelva a traer la mitad, doce semanas a lo más: lo guardado ya tampoco los trae.
FALTA_DESDE, FALTA, VUELVE, VACIO_DESDE, FALTA_DIAS = 40, 0.25, 0.5, 10, 84
#: En enero la tabla empieza de cero: falta el que no trae ningún caso si, al paso de las cuatro últimas semanas del año anterior, tocaban 20 o
#: más. En los ocho cambios de año desde 2019 no le habría pasado a ningún departamento ni provincia. Al que trae algunos se le compara con los demás:
#: ``_traen_poco``.
FALTA_ENERO = 20
#: Con cuántos casos por semana cuenta un departamento para saber cuánto cambiaron los demás. Con menos, un cambio dice poco.
DEMAS_DESDE = 10
#: Dos cortes dudosos dicen lo mismo si comparten siete de cada diez de sus 50 distritos con más casos. Desde 2018, una tabla con los nombres
#: cambiados de dos formas comparte 67 de cada 100 o menos; la misma con 5 % más de casos, 75 o más.
PRIMEROS, MISMOS = 50, 0.7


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
    saltan = [s for s, n in semanas.items() if n and ahora[s - 1] > _techo(n, (m.anio, s), dia)]  # una en cero se aceptó sabiendo que faltaba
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


def _por_lugar(par: _Par, largo: int) -> dict[str, tuple[float, float]]:
    """Los casos de cada departamento o provincia en esas semanas, antes y ahora."""
    antes, ahora = (por_lugar(x, largo) for x in par.tramos())
    return {c: tuple(sum(map(sum, x.get(c, []))) for x in (antes, ahora)) for c in antes}


def faltan(par: _Par) -> dict[str, range]:
    """Los departamentos y provincias que en esas semanas tenían casos y ya no traen ni la cuarta parte, y los departamentos que perdieron todos
    los del año; cada uno, con las semanas en que se ve."""
    todas = range(1, par.semanas.stop)
    vacios = {d: todas for d, (a, b) in _por_lugar(par._replace(semanas=todas), 2).items() if a >= VACIO_DESDE and not b}
    return {**vacios, **{c: par.semanas for largo in (2, 4) for c, (a, b) in _por_lugar(par, largo).items() if a >= FALTA_DESDE and b < FALTA * a}}


def _huella(m: Lectura) -> str:
    """Un resumen de toda la tabla, para saber si otro corte trae la misma sin guardarla: ni las casillas de una lectura que se rechazó, ni las de
    la semana que corre. Sale de la tabla ya tapada."""
    return hashlib.sha256(json.dumps({c: [tapa(n) for n in v] for c, v in sorted(m.casos.items())}).encode()).hexdigest()[:16]


def _con_mas_casos(m: Lectura, semanas: Iterable[int]) -> list[str]:
    """Los distritos que más tienen en esas semanas, desde 10 casos. Solo cuáles son: sus casillas por semana, de una lectura equivocada, dejarían
    sacar por resta las que están tapadas en la buena."""
    suma = {c: sum(v) for c, v in _tramo(m.casos, semanas).items()}
    return sorted(sorted((c for c, n in suma.items() if n >= 10), key=lambda c: (-suma[c], c))[:PRIMEROS])


def _viejas(semanas: Iterable[str]) -> list[str]:
    """Todas menos las dos últimas, a las que les siguen llegando casos; en enero, con una o dos, la primera."""
    todas = sorted(semanas, key=int)
    return todas[:-2] or todas[:1]


def _dudosa(m: Lectura) -> dict:
    mia = _resumida(m)
    return {**mia, "primeros": _con_mas_casos(m, map(int, _viejas(mia["semanas"]))), "huella": _huella(m)}


def _se_repite(p: dict, mia: dict, corte: str) -> bool:
    """Las dos dudosas dicen lo mismo: en sus semanas viejas, 5 % de diferencia o menos en el total de cada una, con lo que faltaba por llegar en cada
    corte, y casi los mismos distritos con más casos. Los totales solos no bastan: tres tablas con los nombres cambiados de tres formas suman igual."""
    def totales(d: dict, cuando: str) -> dict[str, float]:
        return {s: n / completa(max(dias((d["anio"], int(s)), date.fromisoformat(cuando)), DIAS_MINIMOS)) for s, n in d["semanas"].items()}
    a, b, son, eran = totales(p, p["cortes"][-1]), totales(mia, corte), set(mia["primeros"]), set(p["primeros"])
    comunes = _viejas(set(a) & set(b))
    return (bool(comunes) and all(abs(a[s] - b[s]) <= IGUAL * max(a[s], b[s]) + MARGEN / 10 for s in comunes)
            and len(son & eran) >= MISMOS * max(len(son), len(eran)))


def _confirman(antes: Optional[dict], mia: dict, corte: str) -> list[str]:
    """Los cortes que ya dijeron lo mismo que este. La misma tabla con otra fecha no confirma nada: no se cuenta otra vez."""
    if not antes or antes["anio"] != mia["anio"] or "huella" not in antes or not _se_repite(antes, mia, corte):
        return [corte]
    return antes["cortes"] if antes["huella"] == mia["huella"] else sorted({*antes["cortes"], corte})


def _espera(carpeta: Path, m: Lectura, que: str) -> list[dict]:
    """Anota la lectura dudosa. Si ya son tres cortes que la repiten, se acepta y se dice; si no, se rechaza."""
    ruta, mia = carpeta / "pendiente.json", _dudosa(m)
    cortes = _confirman(lee(ruta, None), mia, m.corte.isoformat())
    if len(cortes) >= REPITEN:
        return [aviso("den-cambio-grande", f"El CDC cambió mucho sus cifras: {que}. Tres cortes seguidos lo repiten, y la lectura se acepta.")]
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


def _cuantos(casos: dict, semanas: Iterable[int], parte: Callable[[int], float] = lambda s: 1.0) -> dict[str, float]:
    """Los casos de cada departamento y de cada provincia en esas semanas, con 2 por cada casilla tapada."""
    tramo = _tramo(casos, semanas, parte)
    return {c: sum(map(sum, filas)) for largo in (2, 4) for c, filas in por_lugar(tramo, largo).items()}


def _traia(m: Lectura, c: str, bueno: Anio, anio: int, semanas: Iterable[int]) -> dict:
    """Desde qué corte falta un lugar, y lo que traía en cada semana el último que lo trajo: con eso se sabe si vuelve. Un promedio no sirve: con el
    brote creciendo, lo poco que queda le gana al del año, y cuando ya pasó no lo alcanza ni con todos sus casos."""
    suyos = [v for codigo, v in bueno.casos.items() if codigo.startswith(c)]
    return {"desde": m.corte.isoformat(), "antes": bueno.corte.isoformat(), "anio": anio,
            "semanas": {str(s): round(sum(_contado(v[s - 1]) for v in suyos)) for s in semanas}}


def _tocaban(m: Lectura, x: dict, demas: float = 1.0) -> tuple[list[int], float]:
    """En qué semanas se mira si volvió, y cuántos casos tocarían: en el mismo año, las mismas que traía; en el siguiente, las que haya, al paso de las
    cuatro últimas y con lo que cambiaron los ``demas``. Con lo que a cada una le faltaba por llegar."""
    bueno = date.fromisoformat(x["antes"])
    traia = {s: n / completa(dias((x["anio"], s), bueno)) for s, n in ((int(k), n) for k, n in x["semanas"].items())}
    hay = range(1, usables(m.anio, len(m.pais), m.corte) + 1)
    if x["anio"] == m.anio:  # si la sala retrocede a otro corte se rechaza después, y aquí no debe tropezar
        semanas = [s for s in traia if s in hay]
        return semanas, sum(traia[s] for s in semanas)
    ultimas = list(traia.values())[-4:]
    return list(hay), demas * len(hay) * sum(ultimas) / len(ultimas)


def _los_demas(m: Lectura, x: dict, anterior: Optional[dict], fuera: Iterable[str]) -> float:
    """Cuánto cambiaron por semana, de un año a otro, los demás departamentos: el del medio, la mediana. Si en enero, por los feriados, los casos de todos
    llegan tarde, no parece que ese lugar no volvió; y si el brote crece en todas partes, un quinto de lo de ahora no pasa por todo. Con la suma del país
    bastaría con que faltara, o volviera, uno grande."""
    if x["anio"] == m.anio or not anterior:
        return 1.0
    viejo = _anio(anterior)
    ultimas = [s for s in map(int, list(x["semanas"])[-4:]) if s <= usables(x["anio"], viejo.semanas, viejo.corte)]
    return _del_medio(_paso(viejo, x["anio"], ultimas), _paso(_leida(m), m.anio, range(1, usables(m.anio, len(m.pais), m.corte) + 1)), fuera)


def _del_medio(antes: dict[str, float], ahora: dict[str, float], fuera: Collection[str]) -> float:
    """Cuánto cambió el departamento del medio, sin contar los de ``fuera``; 1 si no hay con quién comparar."""
    cambio = [ahora.get(d, 0.0) / n for d, n in antes.items() if len(d) == 2 and d not in fuera and n >= DEMAS_DESDE]
    return (median(cambio) if cambio else 0.0) or 1.0


def _paso(a: Anio, anio: int, semanas: Collection[int]) -> dict[str, float]:
    """Los casos por semana de cada departamento y provincia, con los que faltaban por llegar."""
    cuantos = _cuantos(a.casos, semanas, lambda s: completa(dias((anio, s), a.corte)))
    return {c: n / max(1, len(semanas)) for c, n in cuantos.items()}


def _vale(m: Lectura, x: dict) -> bool:
    """Si todavía no pasan las doce semanas que se dice que un lugar falta."""
    return (m.corte - date.fromisoformat(x["desde"])).days < FALTA_DIAS


def _sigue(m: Lectura, c: str, x: dict, demas: float = 1.0) -> bool:
    """Si a un lugar que faltaba le falta todavía más de la mitad. Con el año recién empezado y ninguna semana cerrada no se sabe: sigue."""
    semanas, tocan = _tocaban(m, x, demas)
    trae = _cuantos(m.casos, semanas, lambda s: completa(dias((m.anio, s), m.corte))).get(c, 0.0)
    return (not semanas or trae < VUELVE * tocan) and _vale(m, x)


def _dejan(m: Lectura, guardado: Optional[dict]) -> dict[str, dict]:
    """Los que faltan frente al corte anterior del mismo año."""
    if not guardado:
        return {}
    par = _par(m.anio, _anio(guardado), _leida(m))
    return {c: _traia(m, c, par.antes, m.anio, semanas) for c, semanas in faltan(par).items()}


def _en_enero(casos: dict, n: int, tenia: dict[str, float]) -> set[str]:
    """Los que en las ``n`` primeras semanas no traen ningún caso y les tocaban muchos."""
    trae = _cuantos(casos, range(1, n + 1))
    return {c for c, promedio in tenia.items() if n * promedio >= FALTA_ENERO and not trae.get(c)}


def _traen_poco(antes: dict[str, float], ahora: dict[str, float], fuera: Collection[str]) -> set[str]:
    """Los que en la primera semana del año traen menos de la mitad de lo que tocaba, si tocaban 40 casos o más: lo de la última que se leyó del anterior,
    multiplicado por lo que cambió desde entonces el departamento del medio de los demás. Mirando solo a ese lugar, con el brote creciendo un tercio de
    sus casos pasa por todos."""
    tocan = {c: n * _del_medio(antes, ahora, {*fuera, c[:2]}) for c, n in antes.items()}
    return {c for c, toca in tocan.items() if toca >= FALTA_DESDE and ahora.get(c, 0.0) < VUELVE * toca}


def _no_empiezan(m: Lectura, viejo: Optional[dict], fuera: Collection[str] = ()) -> dict[str, dict]:
    """Los que en las tres primeras semanas del año no traen ningún caso, o en la primera, que es la más cercana a diciembre, traen muy pocos, y terminaron el
    anterior con muchos: no hay corte del mismo año con qué verlo. Una primera semana sin casos en todo el país no dice nada de un lugar. ``fuera`` son los que
    ya faltaban en diciembre, y no los que se dijeron en enero: al quitar a uno que trae poco sube el departamento del medio, y la misma lectura, otra vez,
    avisaría de otros."""
    n = usables(m.anio, len(m.pais), m.corte)
    if not viejo or not 0 < n < POCAS:
        return {}
    diciembre = _anio(viejo)
    ultima = usables(m.anio - 1, diciembre.semanas, diciembre.corte)
    cuatro = range(max(1, ultima - 3), ultima + 1)
    tenia = {c: x / len(cuatro) for c, x in _cuantos(diciembre.casos, cuatro).items()}
    faltan_ = _en_enero(m.casos, n, tenia)
    if not rara(_leida(m), 1):
        faltan_ |= _traen_poco(_paso(diciembre, m.anio - 1, [ultima]), _paso(_leida(m), m.anio, [1]), {*fuera, *(c[:2] for c in faltan_)})
    return {c: _traia(m, c, diciembre, m.anio - 1, cuatro) for c in faltan_}


def _de(cortes: dict, anio: int) -> dict[str, dict]:
    """Los cortes en que la sala mostraba ese año. Los días en que pasa de uno al otro puede dar las dos tablas con la misma fecha."""
    return {c: x for c, d in cortes.items() for x in (d, d.get("otro", {})) if x.get("anio") == anio}


def _ultimo(cortes: dict, anio: int) -> tuple[Optional[str], dict[str, dict]]:
    """El último corte de ese año, y los que faltaban en él."""
    corte, d = max(_de(cortes, anio).items(), default=(None, {}))
    return corte, d.get("faltan", {})


def _faltaban(m: Lectura, cortes: dict) -> dict[str, dict]:
    """Los que faltaban en el último corte de este año: un día en que la sala vuelva a mostrar el anterior no borra lo que se sabía de este. Mientras
    ese corte no tenga una semana que mirar, también valen los que faltaban al terminar el anterior."""
    (este, ya), (_, antes) = _ultimo(cortes, m.anio), _ultimo(cortes, m.anio - 1)
    return ya if este and usables(m.anio, semanas_del(m.anio), date.fromisoformat(este)) else {**antes, **ya}


def _no_vuelven(m: Lectura, dichos: dict[str, dict], anterior: Optional[dict], no_empiezan: Collection[str], fuera: Collection[str]) -> dict[str, dict]:
    """De los que ya se decían, los que siguen faltando. Al que vuelve ya se le puede comparar con los demás, y eso mueve al departamento del medio: se mira otra
    vez, hasta que no vuelva ninguno más. Si no, cambiaría en la segunda corrida, con la misma lectura."""
    sin = {*fuera, *(c[:2] for c in dichos)}
    siguen = {c: x for c, x in dichos.items() if c in no_empiezan and _vale(m, x) or _sigue(m, c, x, _los_demas(m, x, anterior, sin))}
    return siguen if len(siguen) == len(dichos) else _no_vuelven(m, siguen, anterior, no_empiezan, fuera)


def ausentes(m: Lectura, cortes: dict, carpeta: Path) -> dict[str, dict]:
    """Los departamentos y provincias que dejaron de traer casos, y lo que traían. El aviso sale mientras no vuelvan: si solo se comparara con lo
    guardado, en la segunda corrida ya nadie lo notaría. Un departamento al que le falta algo, ahora o al terminar el año, no sirve para comparar."""
    este, anterior = (lee(carpeta / "casos" / f"{a}.json", None) for a in (m.anio, m.anio - 1))
    dichos, dejan, en_diciembre = _faltaban(m, cortes), _dejan(m, este), _ultimo(cortes, m.anio - 1)[1]
    no_empiezan = _no_empiezan(m, anterior, {c[:2] for c in en_diciembre})
    ya = _no_vuelven(m, dichos, anterior, no_empiezan, {c[:2] for c in (*dejan, *en_diciembre, *no_empiezan)})
    return dict(sorted({**no_empiezan, **dejan, **ya}.items()))


def _anotado(codigo: str, dia: str, hoy: date) -> date:
    """La fecha de una marca. Tropieza si el lugar no existe, o si la fecha no lo es o no ha llegado."""
    nombra(codigo)
    if (d := date.fromisoformat(dia)) > hoy:
        raise ValueError(f"{dia} todavía no llega")
    return d


def comprobados(carpeta: Path, hoy: date, faltan_: dict[str, dict]) -> set[str]:
    """De los que faltan, los que alguien ya comprobó, como dice ``docs/operaciones.md``: ``{"20": "2027-01-14"}``. En la corrida queda qué hace cada marca:
    callar un aviso se tiene que ver en algún lado. Si el archivo está mal escrito, la lista sale igual, con el aviso puesto y el motivo en la corrida."""
    try:
        marcas = {c: _anotado(c, dia, hoy) for c, dia in lee(carpeta / "comprobados.json", {}).items()}
    except (ValueError, LookupError, TypeError, AttributeError, RecursionError) as exc:
        print(f"::warning::den-comprobados-ilegible: comprobados.json no se usa ({' '.join(f'{type(exc).__name__}: {exc}'.split())[:200]}). Se escribe así, con el "
              'código del departamento o de la provincia y la fecha del corte desde el que falta, la que da el aviso: {"20": "2027-01-14"}', file=sys.stderr)
        return set()
    for c, dia in marcas.items():
        que = ("no calla nada: ese lugar no falta" if c not in faltan_ else "no se avisa que falta" if _calla(c, faltan_, marcas) else
               f"no calla nada: falta desde otro corte, el del {date.fromisoformat(faltan_[c]['desde']):%d/%m/%Y}")
        print(f"::notice::den-comprobado: {nombra(c)}, anotado con el corte del {dia:%d/%m/%Y}: {que}")
    return {c for c in faltan_ if _calla(c, faltan_, marcas)}


def _calla(c: str, faltan_: dict[str, dict], marcas: dict[str, date]) -> bool:
    """Si la marca de ese lugar, o la de su departamento, lleva la fecha del corte desde el que falta. Si volvió y se perdió otra vez, es otra falta, con otra
    fecha, y se dice."""
    return any(k in marcas and date.fromisoformat(faltan_.get(k, faltan_[c])["desde"]) == marcas[k] for k in (c[:2], c))


def _que_trae(m: Lectura, x: dict) -> str:
    """Con qué se compara ese lugar. En el año siguiente lo que toca depende también de los demás: con los casos de diciembre, y el triple en todo el país, a ese
    lugar le faltan muchos, y no trae menos de la mitad de los que traía. Y puede ser por la primera semana, aunque con las otras ya pase de la mitad: el texto
    dice las dos cosas, y no cambia cada semana, porque la incidencia sumaría un comentario."""
    antes = f"{date.fromisoformat(x['antes']):%d/%m/%Y}"
    if x["anio"] == m.anio:
        return f"trae menos de la mitad de los casos que traía hasta el del {antes}."
    if not usables(m.anio, len(m.pais), m.corte):
        return f"no trae los casos que traía hasta el del {antes}, y todavía no hay una semana de {m.anio} con que saber si volvieron."
    return (f"trae menos de la mitad de los casos que se esperaban en la primera semana de {m.anio}, o en todas las que van. Lo esperado sale de los que traía "
            f"hasta el corte del {antes} y de cuánto subieron o bajaron desde entonces los casos en los demás departamentos.")


def sin_comprobar(faltan_: dict[str, dict], comprobados_: Collection[str]) -> dict[str, dict]:
    """Lo que traía cada lugar que falta y nadie comprobó, por su nombre. Si falta el departamento entero, sus provincias ya van en él."""
    return {nombra(c): faltan_[c] for c in sin_repetir(set(faltan_).difference(comprobados_))}


def avisa_ausentes(m: Lectura, faltan_: dict[str, dict], comprobados_: Iterable[str] = ()) -> list[dict]:
    """Si falta el departamento entero, sus provincias no se dicen, pero se guardan: puede volver sin una de ellas. Tampoco se dicen los comprobados."""
    return [aviso("den-borrado", f"{nombra(c)}: desde el corte del {date.fromisoformat(faltan_[c]['desde']):%d/%m/%Y} {_que_trae(m, faltan_[c])} "
                  "Puede faltar en la fuente: compruébelo, no lo tome como una mejora.")
            for c in sin_repetir(set(faltan_).difference(comprobados_))]


def _sin(casos: dict, lugares: Iterable[str]) -> dict:
    return {c: v for c, v in casos.items() if not c.startswith(tuple(lugares))}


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


def _ultima_rara(m: Lectura) -> None:
    """La última semana que se usa no se puede estimar con las de los lados, y es la que más pesa: sin ella, queda la lista anterior."""
    n = usables(m.anio, len(m.pais), m.corte)
    if n and (por := rara(_leida(m), n)):
        raise Rechazada(f"la semana {n} de {m.anio}, la última que se usa, {por}")


def _otra_rara(m: Lectura, guardado: dict) -> Optional[str]:
    """Una de las demás que no puede ser, y que el corte anterior sí traía bien. ``den_lista`` la estima; aquí se espera por si la corrigen."""
    n, viejo = usables(m.anio, len(m.pais), m.corte), _anio(guardado)
    nuevas = {s: por for s in range(max(1, n - SEMANAS + 1), min(n, viejo.semanas + 1)) if (por := rara(_leida(m), s)) and not rara(viejo, s)}
    return next((f"la semana {s} de {m.anio} {por}" for s, por in nuevas.items()), None)


def sin_novedad(m: Lectura, cortes: dict) -> tuple[Lectura, list[dict]]:
    """Otra fecha sobre la misma tabla: vale la fecha anterior. Con la nueva, el modelo daría por llegados unos casos que siguen faltando, y la
    lista bajaría sin que nada haya cambiado."""
    viejos = [(date.fromisoformat(c), d.get("huella")) for c, d in _de(cortes, m.anio).items()]
    viejo, huella = max(viejos, default=(m.corte, None))
    if viejo >= m.corte or _huella(m) != huella:
        return m, []
    return m._replace(corte=viejo), [aviso("den-corte-repetido", f"La sala dice que su corte es del {m.corte:%d/%m/%Y}, pero trae los mismos casos que el del "
                                           f"{viejo:%d/%m/%Y}, distrito por distrito: esta lista usa la fecha de antes.")]


def _que_cambio(m: Lectura, corte: str, d: dict, guardado: Optional[dict]) -> tuple[Optional[str], float]:
    """Lo que no es creíble frente al corte anterior, si hay algo, y la razón entre los totales."""
    que, razon = cambio(m, corte, d)
    if guardado:
        que = que or _otra_rara(m, guardado) or desencaja(_par(m.anio, _anio(guardado), _leida(m)))
    return que, razon


def compara(m: Lectura, cortes: dict, carpeta: Path, faltan_: Iterable[str] = ()) -> list[dict]:
    """La lectura contra el corte anterior del mismo año. Los descartes bajan un poco los totales y los casos atrasados los
    suben; más que eso es una falla de la fuente, o una carga que hay que mirar. ``faltan_``: los lugares de ``ausentes``, que ya tienen su aviso."""
    _ultima_rara(m)
    guardado = lee(carpeta / "casos" / f"{m.anio}.json", None)
    if guardado:  # el Observatorio también lo completa, y entonces va por delante de los cortes de la sala
        _no_retrocede(m, guardado["corte"], guardado["semanas"])
    antes = _de(cortes, m.anio)
    if not antes:
        return []
    corte, d = max(antes.items())
    _no_retrocede(m, corte, max(map(int, d["semanas"]), default=0))
    aparte = {*faltan_, *d.get("faltan", {})}  # el día en que un lugar vuelve, sus distritos no crecieron: es que faltaban
    distritos = por_distrito(m._replace(casos=_sin(m.casos, aparte)), {**guardado, "casos": _sin(guardado["casos"], aparte)}) if guardado else []
    que, razon = _que_cambio(m, corte, d, guardado)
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


def archiva(carpeta: Path, m: Lectura, cortes: dict, nuevos: list[dict], faltan_: Optional[dict] = None) -> None:
    """La lectura con sus casillas de 1 a 4 tapadas, y las doce últimas semanas del país, las que mira el modelo: con ellas se mide el
    atraso y se compara la lectura siguiente. ``nuevos``: los avisos de ``compara``, que se suman a los que ese corte ya tenía. ``faltan_``: lo de ``ausentes``.
    ``otro``: la tabla del otro año que la sala mostró con esa misma fecha."""
    pais = cerradas(m)
    escribe(carpeta / "casos" / f"{m.anio}.json", {**_anio_tapado(m.corte, len(pais), m.casos), "pais": pais})
    hubo = cortes.get(m.corte.isoformat(), {})
    otro = hubo if hubo.get("anio", m.anio) != m.anio else hubo.get("otro", {})
    suyo = {"avisos": hubo.get("avisos", []) + nuevos, "faltan": faltan_, "otro": {k: v for k, v in otro.items() if k != "otro"}}
    cortes[m.corte.isoformat()] = {**_resumida(m), "huella": _huella(m), **{k: v for k, v in suyo.items() if v}}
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
        raise Rechazada(f"al Observatorio le faltan casi todos los casos de {', '.join(map(nombra, sin_repetir(deps)))}")


def cierra(carpeta: Path, anio: int, corte: date, casos: dict[str, list[int]]) -> bool:
    """Guarda el año leído del Observatorio del CDC, si es más nuevo que lo archivado. Devuelve si lo guardó.

    ``casos``: todas las semanas del año. El Observatorio rellena con ceros las que aún no tiene: se toman las que habían
    terminado cuatro días antes de su propia fecha."""
    n = usables(anio, semanas_del(anio), corte)
    antes = lee(carpeta / "casos" / f"{anio}.json", None)
    if n == 0 or (antes and antes["corte"] >= corte.isoformat()):
        return False
    pais = [sum(v[s] for v in casos.values()) for s in range(n)]
    if 0 in pais:  # desde 2018, la semana con menos casos en el país tuvo 21: un cero es una que no se llenó
        raise Rechazada(f"el Observatorio trae cero casos en el país en la semana {pais.index(0) + 1} de {anio}")
    if antes:
        _cuadra(anio, _anio(antes), Anio(corte, n, casos, pais))
    escribe(carpeta / "casos" / f"{anio}.json", {**_anio_tapado(corte, n, casos), "pais": pais})
    return True
