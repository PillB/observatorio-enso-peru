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
MIN_POR_CAPA = 5         # aparatos con lluvia: con menos no se juzga una capa suelta
ARCHIVO_VIEJO = 10       # días: con el último día guardado más atrás, decide el satélite
CONCUERDA = 0.8          # el corrimiento correcto dio 1,00 y los demás 0,02 (24-12-2026)
MIN_SATELITE = 8         # días con satélite para confirmar la fecha con él
VENTAJA = 0.08           # la fecha correcta dio 0,56 y la siguiente 0,37
TODAS = set(range(1, DIAS - VENTANA + 2))     # las semanas que se pueden comprobar con los 15 días
Leido = dict[tuple[int, str], float]        # (capa, aparato): mm
Guardado = dict[tuple[date, str], float]    # (día, aparato): mm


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


def _en_tabla(series: list[Serie]) -> Leido:
    return {(c, s.clave): mm for s in series for c, mm in s.mm.items() if mm is not None}


def _compara(leido: Leido, ultimo: date, guardado: Guardado) -> tuple[set[int], set[int]]:
    """Qué capas traen lo mismo que lo guardado si la 1 es `ultimo`, y cuáles otra cosa. La que casi no tiene lluvia no está.

    Se miran los aparatos con lluvia en la capa **o** en lo guardado. Si se pide en los dos, un día seco leído con la lluvia del
    de al lado no tiene con qué contradecirse, y borraba un día ya guardado.
    """
    cuentas: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for (capa, clave), mm in leido.items():
        antes = guardado.get((ultimo - timedelta(days=capa - 1), clave))
        if antes is not None and (mm or antes):
            cuentas[capa][0] += mm == antes
            cuentas[capa][1] += 1
    juzgadas = {c for c, (_, n) in cuentas.items() if n >= MIN_POR_CAPA}
    coinciden = {c for c in juzgadas if cuentas[c][0] >= CONCUERDA * cuentas[c][1]}
    return coinciden, juzgadas - coinciden


def _semana(i: int) -> set[int]:
    return set(range(i, i + VENTANA))


def _tramos(semanas: Collection[int], malas: Collection[int] = ()) -> list[set[int]]:
    """Las capas que se leyeron juntas: si la suma de una semana cuadra, sus siete días son de la misma lectura.

    Dos semanas que comparten un día son un solo tramo, salvo que en medio haya una que no cuadra: ahí se detuvo el cambio.
    """
    tramos: list[set[int]] = []
    for i in sorted(semanas):
        dias = _semana(i)
        if tramos and tramos[-1] & dias and not any(_semana(m) <= tramos[-1] | dias for m in malas):
            tramos[-1] |= dias
        else:
            tramos.append(dias)
    return tramos


def _atadas(tramos: list[set[int]], coinciden: set[int], mal: set[int]) -> set[int]:
    """Las capas que se leyeron junto a otras cuya fecha se sabe. Si el archivo no juzga ninguna, la fecha la puso el satélite con
    todas, y es la del tramo que tiene más de la mitad."""
    sin_archivo = not coinciden | mal
    return {c for t in tramos if len(t & coinciden) > len(t & mal) or sin_archivo and len(t) > DIAS // 2 for c in t}


def _ya_corrida(c: int, leido: Leido, detras_es_suya: bool, ultimo: date, guardado: Guardado) -> bool:
    """¿Se ve que la capa `c` no sigue siendo la de ayer? Entonces traería el día de detrás: el de la capa siguiente, o si esa no
    llegó, el del archivo. Si en los dos días casi no llovió, o el de detrás no se conoce, no se ve."""
    dia = ultimo - timedelta(days=c)
    detras = {(dia, k): mm for (i, k), mm in leido.items() if i == c + 1}
    if detras and not detras_es_suya:
        return False
    esta = {(c + 1, k): mm for (i, k), mm in leido.items() if i == c}
    return bool(_compara(esta, ultimo, detras or guardado)[1])


def _casi_secas(leido: Leido) -> set[int]:
    """Las capas con lluvia en tan pocos aparatos que se parecen a cualquier día seco."""
    mojados = Counter(c for (c, _), mm in leido.items() if mm > 0)
    return {c for c, _ in leido if mojados[c] < MIN_POR_CAPA}


def _puede_ser_vieja(leido: Leido, ultimo: date, guardado: Guardado) -> set[int]:
    """Las capas que traen lo mismo que un día más viejo que el suyo, guardado o de esta lectura: el SENAMHI se detuvo unos días y no
    las ha corrido. También las que casi no traen lluvia: se parecen a cualquier día seco, o a uno que subió en cero."""
    esta_noche = {(ultimo - timedelta(days=i - 1), k): mm for (i, k), mm in leido.items()}

    def es_vieja(c: int) -> bool:
        capa = {(1, k): mm for (i, k), mm in leido.items() if i == c}
        return any(
            _compara(capa, ultimo - timedelta(days=c - 1 + atras), dias)[0] for atras in range(1, DIAS) for dias in (guardado, esta_noche))
    return _casi_secas(leido) | {c for c in {i for i, _ in leido} if es_vieja(c)}


def _las_ya_corridas(leido: Leido, suyas: set[int], fuera: set[int], ultimo: date, guardado: Guardado) -> set[int]:
    """Las `suyas` y las que se ve que ya no son las de ayer, de la más vieja a la más nueva: cada una se compara con la de detrás.

    Sin ninguna suya, el archivo no juzga ninguna, no hay sumas y la fecha la puso el satélite: la más vieja que llegó es la primera.
    """
    presentes = {c for c, _ in leido}
    vistas = set(suyas) or {max(presentes, default=0)} - fuera
    for c in sorted(presentes - vistas - fuera, reverse=True):
        if _ya_corrida(c, leido, c + 1 in vistas, ultimo, guardado):
            vistas.add(c)
    return vistas


def capas_corridas(series: list[Serie], carpeta: Path, ultimo: date, *, firmes: Collection[int] = (), malas: Collection[int] = (),
                   es_ayer: bool = True) -> list[int]:
    """Capas que no se guardan esta noche, porque pueden traer el día de al lado.

    Pasa si se lee mientras el SENAMHI las corre. `revisa.lee_quietas` lo evita leyendo dos veces; esto es para el cambio que
    se queda a medio camino más tiempo del que hay entre las dos lecturas: cada capa trae su día o todavía el de detrás.

    Una capa entra solo si algo dice cuál es su día:

    - trae lo mismo que el archivo;
    - las sumas de la semana la atan a otras que en su mayoría traen lo mismo que el archivo;
    - la más nueva es la de ayer, se ve que esta ya no es la de ayer ni la de un día más viejo, y ninguna suma dice otra cosa.

    Por las dos últimas entra también la que el SENAMHI corrigió, o la que una noche mala dejó mal guardada. Pero una casi seca no
    corrige a un día con lluvia si alguna semana no cuadra: el cambio quedó a medias, y tan pocos aparatos no descuadran la suya.

    Si cuadran las sumas de todas las semanas, se leyeron juntas y entran todas. Si el archivo contradice a más de las que confirma,
    la fecha `ultimo` no es de fiar y no entra ninguna; con un empate, solo si cuadran todas. Las que no entran siguen en línea mañana.
    """
    guardado = lluvia(carpeta, ultimo - timedelta(days=2 * DIAS), ultimo)
    leido = _en_tabla(series)
    coinciden, mal = _compara(leido, ultimo, guardado)
    cuadran_todas = TODAS <= set(firmes)
    if mal and len(mal) >= len(coinciden) + cuadran_todas:
        return sorted({c for c, _ in leido})
    if cuadran_todas:
        return []
    suyas = coinciden | _atadas(_tramos(firmes, malas), coinciden, mal) - (mal & _casi_secas(leido) if malas else set())
    if es_ayer:
        fuera = _puede_ser_vieja(leido, ultimo, guardado).union(*map(_semana, malas))
        suyas = _las_ya_corridas(leido, suyas, fuera, ultimo, guardado)
    return sorted({c for c, _ in leido} - suyas)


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
