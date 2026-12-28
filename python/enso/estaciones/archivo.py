"""Archivo de lluvia medida: el SENAMHI solo deja en línea 15 días, y sin memoria no se puede juzgar una racha larga.

Dentro de la carpeta (la rama `data-estaciones`):

- `aparatos.csv`: clave, código, nombre, lugar y coordenadas de cada aparato visto alguna vez.
- `lluvia/AAAA-MM.csv`: día, clave y milímetros. Lo que no reportó no tiene fila: un hueco no es un cero.
- `satelite/AAAA-MM-DD.npz`: la lluvia diaria del satélite recortada al Perú (`satelite.py`).
- `bitacora/AAAA-MM.csv`: lo que se señaló cada día, tal como se dijo entonces. No se reescribe (`seguimiento`).
- `noches.csv`: los avisos de cada corrida. Con ella se nota una falla pequeña que se repite (`se_repiten`).
- `espera.csv`: los aparatos que nadie conoce todavía, las noches en que se vieron y el último día que ya estaba guardado en su
  lugar: de ahí para atrás sus valores pueden ser los mismos con otro código (`registro.py`).

El SENAMHI completa y corrige días ya publicados, así que cada corrida vuelve a leer los 15 y se queda con lo último.
"""

from __future__ import annotations

import csv
import os
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from .lluvia import DIAS, VENTANA, Serie

CAMPOS_APARATO = ("clave", "codigo", "nombre", "departamento", "provincia", "distrito", "lat", "lon")
CAMPOS_LLUVIA = ("dia", "clave", "mm")
CAMPOS_BITACORA = ("hasta", "clave", "estado", "s")
CAMPOS_NOCHE = ("noche", "avisos")
CAMPOS_ESPERA = ("clave", "desde", "noches")
NOCHES, SE_REPITE = 5, 3  # un aviso en tres de las últimas cinco noches ya no es pasajero
MIN_COMUNES = 100        # valores con lluvia que deben coincidir para fiarse del archivo
MIN_POR_CAPA = 5         # aparatos con lluvia: con menos no se juzga una capa suelta. Con 15, un mes seco de 40 quedaba con 7 valores mal
ARCHIVO_VIEJO = 10       # días: con el último día guardado más atrás, decide el satélite
CONCUERDA = 0.8          # el corrimiento correcto dio 1,00 y los demás 0,02 (24-12-2026)
MIN_SATELITE = 8         # días con satélite para confirmar la fecha con él
VENTAJA = 0.08           # la fecha correcta dio 0,56 y la siguiente 0,37


class FechaDudosa(Exception):
    """No se puede confirmar a qué día corresponde cada capa: mejor no guardar que guardar corrido un día."""


@dataclass(frozen=True)
class Aparato:
    clave: str
    codigo: str
    nombre: str
    departamento: str
    provincia: str
    distrito: str
    lat: float
    lon: float


def escribe_tabla(p: Path, campos: tuple[str, ...], filas: Iterable[tuple]) -> None:
    """De una vez: archivo temporal y cambio de nombre."""
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_suffix(".tmp")
    with t.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(campos)
        w.writerows(filas)
    os.replace(t, p)


def lee_tabla(p: Path, campos: tuple[str, ...]) -> list[dict[str, str]]:
    if not p.exists():
        return []
    with p.open(newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if tuple(r.fieldnames or ()) != campos:
            raise ValueError(f"{p}: columnas {r.fieldnames}, se esperaba {campos}")
        return list(r)


def aparatos(carpeta: Path) -> dict[str, Aparato]:
    return {f["clave"]: Aparato(**{**f, "lat": float(f["lat"]), "lon": float(f["lon"])})  # type: ignore[arg-type]
            for f in lee_tabla(carpeta / "aparatos.csv", CAMPOS_APARATO)}


def ultimo_dato(carpeta: Path, hoy: date, dias: int = DIAS) -> dict[str, date]:
    """El último día con dato de cada aparato que tiene alguno en los últimos `dias`."""
    return {k: d for d, k in sorted(lluvia(carpeta, hoy - timedelta(days=dias), hoy))}


def lluvia(carpeta: Path, desde: date, hasta: date) -> dict[tuple[date, str], float]:
    """Todo lo medido entre dos días, inclusive."""
    salida: dict[tuple[date, str], float] = {}
    mes = desde.replace(day=1)
    while mes <= hasta:
        for f in lee_tabla(carpeta / "lluvia" / f"{mes:%Y-%m}.csv", CAMPOS_LLUVIA):
            d = date.fromisoformat(f["dia"])
            if desde <= d <= hasta:
                salida[d, f["clave"]] = float(f["mm"])
        mes = (mes + timedelta(days=32)).replace(day=1)
    return salida


def _concordancia(series: list[Serie], ultimo: date, guardado: dict[tuple[date, str], float]) -> dict[int, list[int]]:
    """Por capa, cuántos valores con lluvia son idénticos a los archivados, y cuántos comunes hay, si la 1 es `ultimo`."""
    salida: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for s in series:
        for capa, mm in s.mm.items():
            antes = guardado.get((ultimo - timedelta(days=capa - 1), s.clave))
            if mm and antes:
                salida[capa][0] += mm == antes
                salida[capa][1] += 1
    return salida


def _compara(series: list[Serie], ultimo: date, guardado: dict[tuple[date, str], float]) -> tuple[set[int], set[int]]:
    """Qué capas traen lo mismo que el archivo si la 1 es `ultimo`, y cuáles otra cosa. La que casi no tiene lluvia no está.

    Se miran los aparatos con lluvia en la capa **o** en el archivo. Si se pide en los dos, un día seco leído con la lluvia del
    de al lado no tiene con qué contradecirse, y borraba un día ya guardado. Se puede pedir eso porque el SENAMHI casi no
    corrige: del 24 al 28 de diciembre de 2026 no cambió ninguno de los 5.301 valores que seguían en línea.
    """
    cuentas: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for s in series:
        for capa, mm in s.mm.items():
            antes = guardado.get((ultimo - timedelta(days=capa - 1), s.clave))
            if None not in (mm, antes) and (mm or antes):
                cuentas[capa][0] += mm == antes
                cuentas[capa][1] += 1
    juzgadas = {c for c, (_, n) in cuentas.items() if n >= MIN_POR_CAPA}
    coinciden = {c for c in juzgadas if cuentas[c][0] >= CONCUERDA * cuentas[c][1]}
    return coinciden, juzgadas - coinciden


def _leidas_a_medias(series: list[Serie], ultimo: date, guardado: dict[tuple[date, str], float]) -> bool:
    """¿Alguna capa trae el día de al lado, según el archivo?

    Con el día anterior solo se compara la capa 1. Un día mal guardado se parece al de al lado todas las noches, y comparar las
    demás hacía rechazar cada vez más capas buenas hasta correr un día el archivo entero.
    """
    buenas, antes, despues = (_compara(series, ultimo + timedelta(days=k), guardado)[0] for k in (0, -1, 1))
    return bool(({1} & antes | despues) - buenas)


def _tramos(semanas: Collection[int]) -> list[set[int]]:
    """Las capas que se leyeron juntas: si la suma de una semana cuadra, sus siete días son de la misma lectura."""
    tramos: list[set[int]] = []
    for i in sorted(semanas):
        dias = set(range(i, i + VENTANA))
        if tramos and tramos[-1] & dias:
            tramos[-1] |= dias
        else:
            tramos.append(dias)
    return tramos


def _dudosas(mal: set[int], a_medias: bool) -> set[int]:
    """De qué capas se duda. De todas, si algo dice que se leyó a medias. Si no, desde la que contradice al archivo: se leyeron en
    orden, y las más nuevas son de la misma lectura que dio la fecha."""
    return set(range(1 if a_medias else min(mal, default=DIAS + 2) - 1, DIAS + 1))


def _seguras(tramos: list[set[int]], coinciden: set[int], mal: set[int]) -> set[int]:
    """Las capas que se leyeron junto a otras cuya fecha se sabe. Si el archivo no juzga ninguna, la fecha la puso el satélite con
    todas, y es la del tramo que tiene más de la mitad."""
    sin_archivo = not coinciden | mal
    return {c for t in tramos if len(t & coinciden) > len(t & mal) or sin_archivo and len(t) > DIAS // 2 for c in t}


def capas_corridas(series: list[Serie], carpeta: Path, ultimo: date, *, firmes: Collection[int] = (), malas: Collection[int] = (),
                   es_ayer: bool = True) -> list[int]:
    """Capas que no se guardan esta noche, porque pueden traer el día de al lado.

    Pasa si se lee mientras el SENAMHI las corre. `revisa.lee_quietas` lo evita leyendo dos veces; esto es para el cambio que
    se queda a medio camino más tiempo del que hay entre las dos lecturas.

    Las que contradicen al archivo, siempre. Las que el archivo no puede juzgar, como la del día nuevo, se guardan si las sumas
    dicen que se leyeron junto a otras que sí coinciden. Si no lo dicen, esperan cuando hay alguna señal de lectura a medias: una
    semana que no cuadra, una capa con el día de al lado, o que la más nueva no sea la de ayer. Mañana siguen en línea; si entrara
    una con la fecha de otra, la buena la contradiría desde entonces y no entraría nunca.
    """
    guardado = lluvia(carpeta, ultimo - timedelta(days=DIAS + 1), ultimo + timedelta(days=1))
    coinciden, mal = _compara(series, ultimo, guardado)
    presentes = {c for s in series for c, mm in s.mm.items() if mm is not None}
    dudosas = _dudosas(mal, bool(malas) or not es_ayer or _leidas_a_medias(series, ultimo, guardado))
    dudosas -= _seguras(_tramos(firmes), coinciden, mal)
    return sorted(mal | dudosas & presentes - coinciden)


def capas_repetidas(series: list[Serie], firmes: Collection[int] = ()) -> list[int]:
    """Capas que todavía son de ayer. Si el SENAMHI corre las capas después de leer la 3, la 4 trae el mismo día que la 3.

    Dos días distintos coinciden en el 2 % de los valores con lluvia. Se quitan antes de poner la fecha: con la mitad de las
    capas corridas, ninguna fecha coincide con el archivo y se perdería la noche. Si las sumas dicen que las dos se leyeron
    juntas, no son de ayer: el SENAMHI publicó dos días iguales, y quitarlas detenía el archivo dos semanas.
    """
    juntas = _tramos(firmes)

    def igual(i: int) -> bool:
        if any({i, i + 1} <= t for t in juntas):
            return False
        pares = [(s.mm.get(i), s.mm.get(i + 1)) for s in series]
        lluvias = [(a, b) for a, b in pares if a and b]
        return len(lluvias) >= MIN_POR_CAPA and sum(a == b for a, b in lluvias) >= CONCUERDA * len(lluvias)
    return list(range(1, 1 + max((i for i in range(1, DIAS) if igual(i)), default=0)))


def _utiles(series: list[Serie], guardado: dict[tuple[date, str], float], hoy: date) -> dict[date, float]:
    """Qué parte de lo comparable coincide con el archivo si la capa 1 fuera de cada uno de los últimos días. La de hoy no puede
    ser: el día pluviométrico cierra mañana a las 07:00."""
    utiles: dict[date, float] = {}
    for d in (hoy - timedelta(days=k) for k in range(1, DIAS + 1)):
        capas = _concordancia(series, d, guardado).values()
        comunes = sum(n for _, n in capas)
        if comunes >= MIN_COMUNES:
            utiles[d] = sum(i for i, _ in capas) / comunes
    return utiles


def fecha_por_archivo(series: list[Serie], carpeta: Path, hoy: date) -> date | None:
    """Día de la capa 1 según lo ya archivado. `None` si el archivo no alcanza; error si contradice."""
    guardado = lluvia(carpeta, hoy - timedelta(days=2 * DIAS), hoy)
    utiles = _utiles(series, guardado, hoy)
    if not utiles:
        return None
    mejor = max(utiles, key=lambda d: utiles[d])
    if utiles[mejor] >= CONCUERDA:
        return mejor
    if max(d for d, _ in guardado) < hoy - timedelta(days=ARCHIVO_VIEJO):
        return None                       # tras tantas noches sin corrida, la fecha buena casi no tiene con qué compararse
    raise FechaDudosa(f"ningún corrimiento coincide con el archivo: el mejor es {mejor} con {utiles[mejor]:.0%}")


def _rangos(x: np.ndarray) -> np.ndarray:
    """Rangos con empates promediados."""
    _, inverso, cuenta = np.unique(x, return_inverse=True, return_counts=True)
    fin = np.cumsum(cuenta)
    return (fin - (cuenta - 1) / 2)[inverso]


def _parecido(a: np.ndarray, b: np.ndarray) -> float:
    """Correlación de Spearman entre lo medido y lo que vio el satélite un día."""
    o = ~np.isnan(a) & ~np.isnan(b)
    if o.sum() < 30 or np.ptp(a[o]) == 0 or np.ptp(b[o]) == 0:
        return float("nan")
    return float(np.corrcoef(_rangos(a[o]), _rangos(b[o]))[0, 1])


def _parecidos(mm: np.ndarray, satelite: dict[date, np.ndarray], ultimo: date) -> list[float]:
    """Parecido de cada capa con el satélite si la capa 1 fuera del día `ultimo`. Sin los días que no se pueden comparar."""
    dias = {i: ultimo - timedelta(days=i) for i in range(mm.shape[1])}
    r = [_parecido(mm[:, i], satelite[d]) for i, d in dias.items() if d in satelite]
    return [x for x in r if x == x]


def fecha_por_satelite(mm: np.ndarray, satelite: dict[date, np.ndarray], hoy: date) -> tuple[date, dict[date, float]]:
    """Día de la capa 1 según el satélite. `mm` es (aparato, capa); `satelite[d]` es lo que vio en cada aparato.

    Prueba ayer y los cinco días anteriores: la fecha buena es la que más se parece, y con ventaja.
    """
    notas: dict[date, float] = {}
    for ultimo in (hoy - timedelta(days=k) for k in range(1, 7)):
        r = _parecidos(mm, satelite, ultimo)
        if len(r) >= MIN_SATELITE:
            notas[ultimo] = sum(r) / len(r)
    orden = sorted(notas, key=lambda d: -notas[d])
    if len(orden) < 2 or notas[orden[0]] - notas[orden[1]] < VENTAJA:
        raise FechaDudosa(f"el satélite no distingue la fecha: {[(str(d), round(v, 2)) for d, v in notas.items()]}")
    return orden[0], notas


def _por_mes(series: list[Serie], ultimo: date) -> dict[str, dict[tuple[str, str], str]]:
    """Los valores medidos, por mes, día y aparato. Un hueco no se escribe."""
    meses: dict[str, dict[tuple[str, str], str]] = defaultdict(dict)
    for s, capa, mm in ((s, capa, mm) for s in series for capa, mm in s.mm.items() if mm is not None):
        d = (ultimo - timedelta(days=capa - 1)).isoformat()
        meses[d[:7]][d, s.clave] = f"{mm:g}"
    return meses


def _guarda_mes(p: Path, valores: dict[tuple[str, str], str]) -> tuple[int, int]:
    antes = {(f["dia"], f["clave"]): f["mm"] for f in lee_tabla(p, CAMPOS_LLUVIA)}
    escribe_tabla(p, CAMPOS_LLUVIA, ((*k, v) for k, v in sorted({**antes, **valores}.items())))
    return sum(k not in antes for k in valores), sum(k in antes and antes[k] != v for k, v in valores.items())


def guarda(carpeta: Path, series: list[Serie], ultimo: date) -> tuple[int, int]:
    """Añade las 15 capas. Devuelve cuántos valores son nuevos y cuántos corrigen a uno ya guardado."""
    vistos = aparatos(carpeta)
    for s in series:
        p = s.punto
        vistos[s.clave] = Aparato(s.clave, s.codigo, p.nombre, p.departamento, p.provincia, p.distrito, *p.sitio)
    escribe_tabla(carpeta / "aparatos.csv", CAMPOS_APARATO,
             (tuple(getattr(vistos[k], c) for c in CAMPOS_APARATO) for k in sorted(vistos)))
    nuevos = corregidos = 0
    desde = {f["clave"]: f["desde"] for f in lee_tabla(carpeta / "espera.csv", CAMPOS_ESPERA)}
    for mes, todos in _por_mes(series, ultimo).items():
        n, c = _guarda_mes(carpeta / "lluvia" / f"{mes}.csv", {k: v for k, v in todos.items() if k[0] > desde.get(k[1], "")})
        nuevos, corregidos = nuevos + n, corregidos + c
    return nuevos, corregidos


def matriz(carpeta: Path, hasta: date, dias: int) -> tuple[list[Aparato], list[date], np.ndarray]:
    """Los últimos `dias` días como (aparato, día), con NaN en los huecos. Solo aparatos con algún dato."""
    fechas = [hasta - timedelta(days=dias - 1 - k) for k in range(dias)]
    datos = lluvia(carpeta, fechas[0], hasta)
    todos = aparatos(carpeta)
    faltan = {k for _, k in datos} - set(todos)
    if faltan:
        raise ValueError(f"hay lluvia de {len(faltan)} aparatos que no están en aparatos.csv: {sorted(faltan)[:3]}")
    claves = sorted({k for _, k in datos})
    fila, columna = {k: i for i, k in enumerate(claves)}, {d: j for j, d in enumerate(fechas)}
    mm = np.full((len(claves), dias), np.nan)
    for (d, k), v in datos.items():
        mm[fila[k], columna[d]] = v
    return [todos[k] for k in claves], fechas, mm


def anota(carpeta: Path, hasta: date, filas: list[tuple[str, str, float]]) -> None:
    """Escribe en la bitácora lo señalado hoy. Si el mismo día ya estaba anotado, no lo toca."""
    p = carpeta / "bitacora" / f"{hasta:%Y-%m}.csv"
    antes = lee_tabla(p, CAMPOS_BITACORA)
    if any(f["hasta"] == hasta.isoformat() for f in antes):
        return
    escribe_tabla(p, CAMPOS_BITACORA, [tuple(f[c] for c in CAMPOS_BITACORA) for f in antes]
             + [(hasta.isoformat(), k, e, f"{s:.1f}") for k, e, s in filas])


def se_repiten(carpeta: Path, hoy: date, codigos: set[str]) -> dict[str, int]:
    """Anota los avisos de esta noche y dice cuáles salieron en tres o más de las últimas cinco."""
    p = carpeta / "noches.csv"
    noches = {f["noche"]: f["avisos"] for f in lee_tabla(p, CAMPOS_NOCHE)} | {hoy.isoformat(): " ".join(sorted(codigos))}
    escribe_tabla(p, CAMPOS_NOCHE, sorted(noches.items()))
    desde = (hoy - timedelta(days=NOCHES - 1)).isoformat()
    cuenta = Counter(c for noche, avisos in noches.items() if noche >= desde for c in avisos.split())
    return {c: n for c, n in sorted(cuenta.items()) if n >= SE_REPITE}


def bitacora(carpeta: Path) -> list[dict[str, str]]:
    return [f for p in sorted((carpeta / "bitacora").glob("*.csv")) for f in lee_tabla(p, CAMPOS_BITACORA)]
