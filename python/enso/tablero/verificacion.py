"""¿Acertó el pronóstico de lluvia? Compara lo que dijo cada corrida guardada con lo que midió cada pluviómetro.

La probabilidad del ECMWF es la de una celda de unos 28 km y un pluviómetro mide un punto: una tormenta puede mojar la celda
y no la estación. Por eso el puntaje mide a la vez el error del modelo y esa diferencia de tamaño, y se dice junto a él.

El puntaje de Brier es el promedio de (probabilidad − lo que pasó)²: 0 es perfecto. Solo dice algo comparado con el de
la climatología, que aquí es haber dicho siempre la frecuencia con que ocurrió en esos mismos casos. Esa referencia conoce
el resultado, así que es más difícil de ganar que una climatología de años anteriores: no favorece al modelo.

La lluvia medida sale de la rama ``data-estaciones``, que guarda la de cada pluviómetro del SENAMHI con su fecha comprobada (el
SENAMHI la borra a los 15 días y sus capas no traen fecha). Aquí solo se lee: ``medidas``.

Se comprueba el número que se publica. El de 20 mm lleva una corrección (``pro_correccion``) y solo cuentan los días que ella no vio:
con los de su ajuste saldría mejor de lo que es.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, NamedTuple, Optional

from . import pro_archivo, pro_correccion
from .pro_correccion import Curva
from .pro_ecmwf import LIMA, Corrida
from .pro_lluvia import BANDAS, MOSTRADOS, celda, probabilidad, tramo
from .pro_red import FuenteError

#: Con menos casos, una frecuencia observada no distingue un 20 % de un 40 % (error típico de 9 puntos con 30).
MINIMO = 30
TRAMOS = ("1-3", "4-7", "8-14")
MAXIMO = 14
#: Días hacia atrás que se comparan. Con más, el puntaje mezcla la temporada seca con la de lluvias.
VENTANA = 30
#: Las estaciones de una misma tormenta no son casos independientes: con menos días distintos no se dice cada cuánto acertó.
MINIMO_DIAS = 5
#: Desde aquí la pantalla dice «Probable»: es el número alto que alguien usaría para decidir.
ALTA = BANDAS[0][0]
#: El corregido no pasa de 50 %: ahí lo alto es «Tan probable como no». Con 60 % nunca habría un caso que contar.
ALTA_CORREGIDA = BANDAS[1][0]
COLUMNAS = {"aparatos.csv": {"clave", "codigo", "nombre", "lat", "lon"}, "lluvia": {"dia", "clave", "mm"}}
#: Pluviómetros que marcan cero aunque a su lado llovió: contarían como un pronóstico errado.
DUDOSOS = {"cero_dudoso", "en_observacion"}


class Medida(NamedTuple):
    estacion: str
    lat: float
    lon: float
    dia: date
    mm: Optional[float]


class Caso(NamedTuple):
    evento: str
    tramo: str
    dia: date
    p: float  # lo que se publica
    paso: bool
    modelo: float  # lo que dio el modelo, sin corregir


# --- La lluvia medida ---------------------------------------------------------------------------------------------

def _tabla(ruta: Path, columnas: set[str]) -> list[dict[str, str]]:
    with ruta.open(newline="", encoding="utf-8") as f:
        lector = csv.DictReader(f)
        if not columnas <= set(lector.fieldnames or ()):
            raise FuenteError(f"{ruta.name}: columnas {lector.fieldnames}, se esperaban {sorted(columnas)}")
        return list(lector)


def _dudosos(carpeta: Path) -> set[tuple]:
    """Los aparatos en duda hoy, por su código o, si no traen, por su nombre y su sitio."""
    ruta = carpeta / "pluviometros.json"
    if not ruta.exists():
        return set()
    filas = json.loads(ruta.read_text(encoding="utf-8"))["estaciones"]
    return {_quien(e) for e in filas if e["estado"] in DUDOSOS}


def _quien(e: dict) -> tuple:
    return (e["codigo"],) if e["codigo"] else (e["nombre"], float(e["lat"]), float(e["lon"]))


def _meses(desde: date, hasta: date) -> list[str]:
    return sorted({f"{desde + timedelta(days=k):%Y-%m}" for k in range((hasta - desde).days + 1)})


def medidas(carpeta: Path, hoy: date) -> list[Medida]:
    """La lluvia de los últimos 30 días del archivo de estaciones. Una fila que falta es un hueco, no un cero."""
    dudosos, desde = _dudosos(carpeta), hoy - timedelta(days=VENTANA)
    donde = {a["clave"]: (float(a["lat"]), float(a["lon"])) for a in _tabla(carpeta / "aparatos.csv", COLUMNAS["aparatos.csv"])
             if _quien(a) not in dudosos}
    rutas = [r for m in _meses(desde, hoy) if (r := carpeta / "lluvia" / f"{m}.csv").exists()]
    filas = [f for r in rutas for f in _tabla(r, COLUMNAS["lluvia"]) if f["clave"] in donde]
    return [Medida(f["clave"], *donde[f["clave"]], d, float(f["mm"])) for f in filas if desde <= (d := date.fromisoformat(f["dia"])) < hoy]


class Comprobado(NamedTuple):
    filas: list[dict]  # la sección ``verificacion``
    curva: Optional[Curva]  # con cuál se publica: ninguna si la prueba la frenó
    prueba: pro_correccion.Prueba


def comprueba(corridas: Path, estaciones: Path, hoy: date, curva: Optional[Curva] = None) -> Comprobado:
    """Lo guardado contra lo medido: las corridas que pronosticaron alguno de los últimos 30 días.

    Si la curva ya no gana, las filas se rehacen con el número del modelo, que es el que se va a publicar."""
    desde = hoy - timedelta(days=VENTANA + MAXIMO)
    utiles = (pro_archivo.abrir(corridas, c) for c in pro_archivo.corridas(corridas) if c.astimezone(LIMA).date() >= desde)
    todas, midio = list(utiles), medidas(estaciones, hoy)
    suyos = casos(todas, midio, curva)
    prueba = pro_correccion.prueba((c.dia, c.p, c.modelo, c.paso) for c in suyos if curva and c.evento == CORREGIDO)
    if prueba.frena:
        return Comprobado(resumen(casos(todas, midio)), None, prueba)
    return Comprobado(resumen(suyos, curva), curva, prueba)


# --- Los casos y sus puntajes -------------------------------------------------------------------------------------

CORREGIDO = f"lluvia24h>{pro_correccion.UMBRAL}mm"


def _cuenta(umbral: int, dia: date, curva: Optional[Curva]) -> bool:
    """El día en que se ajustó la curva no prueba nada de ella."""
    return curva is None or umbral != pro_correccion.UMBRAL or dia > curva.hasta


def casos(corridas: Iterable[Corrida], medidas: Iterable[Medida], curva: Optional[Curva] = None) -> list[Caso]:
    """Un caso por corrida, umbral, estación y día. Sin medición no hay caso: un hueco no quiere decir que no llovió."""
    por_dia = defaultdict(list)
    for m in medidas:
        if m.mm is not None:
            por_dia[m.dia].append((*celda(m.lat, m.lon), m.mm))
    return [Caso(f"lluvia24h>{u}mm", tramo(h), dia, probabilidad(c, dia, u, (f, k), curva), mm > u, c.valor(dia, u, f, k))
            for c in corridas for dia, h in _dias(c) for f, k, mm in por_dia.get(dia, ()) for u in MOSTRADOS if _cuenta(u, dia, curva)]


def _dias(c: Corrida) -> list[tuple[date, int]]:
    """Los días que la corrida pronosticó y a cuántos días estaban: el de la propia corrida ya había empezado."""
    salida = c.corrida.astimezone(LIMA).date()
    return [(d, (d - salida).days) for d in c.dias if 1 <= (d - salida).days <= MAXIMO]


def brier(pares: list[tuple[float, bool]]) -> Optional[float]:
    return sum((p - o) ** 2 for p, o in pares) / len(pares) if pares else None


def climatologia(pares: list[tuple[float, bool]]) -> Optional[float]:
    """El puntaje de decir siempre la frecuencia con que ocurrió."""
    if not pares:
        return None
    frecuencia = sum(o for _, o in pares) / len(pares)
    return frecuencia * (1 - frecuencia)


def resumen(todos: list[Caso], curva: Optional[Curva] = None) -> list[dict]:
    """La sección ``verificacion`` del contrato: una fila por evento y tramo. Con menos de 30 casos no da puntaje."""
    grupos = defaultdict(list)
    for c in todos:
        grupos[c.evento, c.tramo].append(c)
    return [_fila(evento, t, grupos[evento, t], ALTA_CORREGIDA if curva and evento == CORREGIDO else ALTA) for evento, t in sorted(grupos, key=lambda x: (x[0], TRAMOS.index(x[1])))]


def _fila(evento: str, t: str, suyos: list[Caso], alta: float) -> dict:
    pares, dias = [(c.p, c.paso) for c in suyos], [c.dia for c in suyos]
    alcanza = len(pares) >= MINIMO
    return {"evento": evento, "tramo": t, "casos": len(pares), "brier": round(brier(pares), 4) if alcanza else None,
            "brierClimatologia": round(climatologia(pares), 4) if alcanza else None,
            "desde": min(dias).isoformat(), "hasta": max(dias).isoformat(), "dias": len(set(dias)), "altas": _altas(suyos, alta)}


def _altas(suyos: list[Caso], alta: float) -> Optional[dict]:
    """De las veces que dijo un número alto, en cuántas pasó. Es lo que se puede decir en una frase; el puntaje de Brier, no."""
    altas = [c for c in suyos if c.p >= alta]
    dias = len({c.dia for c in altas})
    if len(altas) < MINIMO or dias < MINIMO_DIAS:
        return None
    return {"desde": alta, "casos": len(altas), "dias": dias, "dicho": round(sum(c.p for c in altas) / len(altas), 2),
            "ocurrio": round(sum(c.paso for c in altas) / len(altas), 2)}


def confiabilidad(pares: list[tuple[float, bool]], ancho: float = 0.1) -> list[dict]:
    """Por cada banda de probabilidad: qué se dijo en promedio y cuántas veces pasó. Una banda con menos de 30 casos
    no dice su frecuencia: queda en ``None``, sin comprobar."""
    bandas = defaultdict(list)
    ultima = round(1 / ancho) - 1
    for p, o in pares:
        bandas[min(int(p / ancho + 1e-9), ultima)].append((p, o))
    return [{"desde": round(b * ancho, 2), "casos": len(l), "dicho": sum(p for p, _ in l) / len(l),
             "ocurrio": sum(o for _, o in l) / len(l) if len(l) >= MINIMO else None} for b, l in sorted(bandas.items())]
