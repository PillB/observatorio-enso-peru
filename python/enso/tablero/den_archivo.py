"""La memoria de la lista de dengue: la rama ``data-dengue``.

* ``casos/AAAA.json``: la última lectura de cada año, con las casillas de 1 a 4 casos tapadas. La sala del CDC solo muestra el
  año en curso, así que en enero las semanas de diciembre salen de aquí. ``cierra`` completa el año que terminó.
* ``cortes.json``: el total del país por semana en cada corte. Con él se compara cada lectura con la anterior.
* ``pendiente.json``: una lectura que cambió demasiado y espera a que otros dos cortes la repitan.
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import NamedTuple, Optional

from .den_lista import DIAS_MINIMOS, Anio, completa, dias, tapa
from .den_modelo import SEMANAS
from .den_sala import Lectura, aviso
from .ext_base import FuenteCaida
from .ext_salud import _domingo_1, fechas_se

#: Una lectura cuyas semanas cerradas pasan de lo que explica el atraso, o bajan más de un quinto, no se cree a la primera.
SUBE_DEMAS, BAJA_DEMAS, MARGEN = 1.3, 0.8, 100
#: Con cuántos cortes distintos que digan lo mismo se acepta. Un error de carga dura menos; una corrección de verdad se queda.
REPITEN, IGUAL = 3, 0.05
#: Días después de su última semana en que un año ya casi no cambia.
CIERRE_DIAS = 14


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


def compara(m: Lectura, cortes: dict, carpeta: Path) -> list[dict]:
    """La lectura contra el corte anterior del mismo año. Los descartes bajan un poco los totales y los casos atrasados los
    suben; más que eso es una falla de la fuente, o una carga que hay que mirar."""
    antes = {c: d for c, d in cortes.items() if d["anio"] == m.anio}
    if not antes:
        return []
    corte, d = max(antes.items())
    if m.corte.isoformat() < corte:
        raise Rechazada(f"trae el corte del {m.corte}, más viejo que el del {corte} ya leído")
    que, razon = cambio(m, corte, d)
    if que:
        return _espera(carpeta, m, que)
    if razon < 0.97:
        return [aviso("den-total-baja", f"Las semanas ya cerradas el {corte} bajaron {round(100 * (1 - razon))} % en esta lectura.")]
    return []


# --- Guardar y leer ---------------------------------------------------------------------------------------------------------

def _anio_tapado(corte: date, n: int, casos: dict[str, list[int]]) -> dict:
    return {"corte": corte.isoformat(), "semanas": n, "casos": {c: [tapa(x) for x in v[:n]] for c, v in sorted(casos.items()) if sum(v[:n])}}


def archiva(carpeta: Path, m: Lectura, cortes: dict) -> None:
    """La lectura con sus casillas de 1 a 4 tapadas, y las doce últimas semanas del país, las que mira el modelo: con ellas se mide el
    atraso y se compara la lectura siguiente."""
    pais = cerradas(m)
    escribe(carpeta / "casos" / f"{m.anio}.json", {**_anio_tapado(m.corte, len(pais), m.casos), "pais": pais})
    cortes[m.corte.isoformat()] = _resumida(m)
    escribe(carpeta / "cortes.json", dict(sorted(cortes.items())))
    (carpeta / "pendiente.json").unlink(missing_ok=True)


def _anio(doc: dict) -> Anio:
    return Anio(date.fromisoformat(doc["corte"]), doc["semanas"], doc["casos"], doc["pais"])


def lecturas(carpeta: Path, m: Lectura) -> dict[int, Anio]:
    """El año en curso y el anterior como quedó en el archivo."""
    out = {m.anio: Anio(m.corte, len(m.pais), m.casos, m.pais)}
    antes = lee(carpeta / "casos" / f"{m.anio - 1}.json", None)
    return {**out, m.anio - 1: _anio(antes)} if antes else out


# --- Cerrar el año que terminó ----------------------------------------------------------------------------------------------

def semanas_del(anio: int) -> int:
    return (_domingo_1(anio + 1) - _domingo_1(anio)).days // 7


def sin_cerrar(carpeta: Path, anio: int) -> bool:
    """Si a ese año le faltan semanas o se leyó por última vez antes de que terminaran de llegar sus casos."""
    d, n = lee(carpeta / "casos" / f"{anio}.json", None), semanas_del(anio)
    return d is None or d["semanas"] < n or dias((anio, n), date.fromisoformat(d["corte"])) < CIERRE_DIAS


def cierra(carpeta: Path, anio: int, corte: date, casos: dict[str, list[int]]) -> bool:
    """Guarda el año leído del Observatorio del CDC, si es más nuevo que lo archivado. Devuelve si lo guardó.

    ``casos``: todas las semanas del año. El Observatorio rellena con ceros las que aún no tiene: se toman las que habían
    terminado cuatro días antes de su propia fecha."""
    n = sum(dias((anio, s), corte) >= DIAS_MINIMOS for s in range(1, semanas_del(anio) + 1))
    antes = lee(carpeta / "casos" / f"{anio}.json", None)
    if n == 0 or (antes and antes["corte"] >= corte.isoformat()):
        return False
    pais = [sum(v[s] for v in casos.values()) for s in range(n)]
    if 0 in pais:
        raise Rechazada(f"el Observatorio trae cero casos en el país en la semana {pais.index(0) + 1} de {anio}")
    if antes:
        comunes = min(n, antes["semanas"], semanas_del(anio) - 3)
        a, b = sum(antes["pais"][:comunes]), sum(pais[:comunes])
        if abs(a - b) > (1 - BAJA_DEMAS) * max(a, b) + MARGEN:
            raise Rechazada(f"el Observatorio trae {b} casos en las primeras {comunes} semanas de {anio} y el archivo tenía {a}")
    escribe(carpeta / "casos" / f"{anio}.json", {**_anio_tapado(corte, n, casos), "pais": pais})
    return True
