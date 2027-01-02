"""Ajusta la red que se promedia con los árboles (``enso/tormentas/red.py``) y mide la mezcla en días que no vio.

    python -m tools.tormentas_red ajustar --cache CARPETA --tercio 0   # y 1 y 2: una red sin ese tercio de los días; 15 minutos cada una
    python -m tools.tormentas_red dichos  --cache CARPETA              # lo que dice de cada día la red que no lo vio, hora por hora
    python -m tools.tormentas_red anotar  --cache CARPETA              # escribe datos/redes.npz y los aciertos de la mezcla en datos/modelo.json
    python -m tools.tormentas_red senamhi --cache CARPETA --estaciones E  # la mezcla contra los pluviómetros del Perú, para la página
    python -m tools.tormentas_red huecos  --cache CARPETA              # borra un pedazo de la imagen sobre la mayor tormenta de cada día de examen

``CARPETA`` es la de ``tools/tormentas_rivales.py``: ``ajuste/``, ``examen/`` y ``nuevo/``, con ``campos/`` ya hechos. Pide lo mismo que
``requirements-tormentas-rivales.txt``. Los árboles no se vuelven a ajustar: son los publicados, y para medir se deja fuera cada bloque de días.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional, Sequence

import numpy as np

from enso.tormentas import ambiente, ciclo, documento, goes, malla, modelo, rasgos, red
from enso.tormentas.rasgos import VENTANAS
from tools import tormentas_ajuste as ajuste, tormentas_rivales as rivales

TERCIOS, PASOS = 3, 1500
#: Las mismas partes de las celdas con que se calificaron los árboles solos: si no, la diferencia sería también de celdas.
PARTE, PARTE_EXAMEN = 0.2, 0.3
HORAS = ajuste.EMISIONES + ajuste.DE_MAS


def tercios(dias: list[date]) -> dict[date, int]:
    """A qué red no se le muestra cada día. Los días a dos o menos de distancia van juntos: nunca un día aquí y su vecino allá. Los bloques se
    reparten del más largo al más corto, cada uno al tercio que lleva menos días."""
    salto = np.cumsum([0] + [int((b - a).days > 2) for a, b in zip(dias, dias[1:])])
    largo, lleva, tercio = np.bincount(salto), [0] * TERCIOS, {}
    for bloque in np.argsort(-largo, kind="stable").tolist():
        tercio[bloque] = lleva.index(min(lleva))
        lleva[tercio[bloque]] += int(largo[bloque])
    return {d: tercio[b] for d, b in zip(dias, salto.tolist())}


def _pesos(cache: Path, tercio: int) -> Path:
    return cache / f"red-{tercio}.npz"


def _guarda_pesos(ruta: Path, estado: dict) -> None:
    np.savez(ruta, **{k: v.numpy().astype(np.float16) for k, v in estado.items()})


def _lee(ruta: Path) -> red.Red:
    with np.load(ruta, allow_pickle=False) as z:
        return red.Red({k: z[k].astype(np.float32) for k in z.files})


def _orden_ajustar(a: argparse.Namespace) -> int:
    fuera = tercios(ajuste._dias("ajuste"))
    ve = [a.cache / "ajuste" / "campos" / f"{d}.npy" for d, t in fuera.items() if t != a.tercio]
    print(f"red {a.tercio}: {len(ve)} días de {len(fuera)}", flush=True)
    _guarda_pesos(_pesos(a.cache, a.tercio), rivales.entrena(ve, [], a.pasos, a.tercio).state_dict())
    return 0


def que_redes(dia: date, fuera: dict[date, int]) -> tuple[int, ...]:
    """Con un día de ajuste, la que no lo vio. Con los que siguen al corte, la primera: las otras vieron a sus vecinos. Con los demás, todas,
    que es como se usa."""
    if dia in fuera:
        return (fuera[dia],)
    return (0,) if dia >= ajuste.CORTE else tuple(range(TERCIOS))


def logitos_del_dia(ruta: Path, redes: Sequence[red.Red]) -> np.ndarray:
    """Los logitos de cada hora, en las celdas de ``red.PARES``: ``[hora, ventana, fila, columna]``."""
    dia, (lluvia, ambientes) = date.fromisoformat(ruta.stem), ajuste.abrir_dia(ruta)
    horas = ajuste.horas_del_dia(dia)
    sale = np.full((HORAS, len(VENTANAS), malla.FILAS // 2, malla.COLUMNAS // 2), np.nan, np.float16)
    for h in range(HORAS):
        k = ajuste.PRIMERA + 6 * h
        ws = [w.campos for w, _, _ in ajuste._ventanas_de(k, horas, lluvia, ambientes)]
        if len(ws) == len(VENTANAS):
            x = red.entrada(ws, horas[k])
            sale[h, :, :red.ALTO, :red.ANCHO] = np.mean([r.logitos(x) for r in redes], 0)
    return sale


def _dichos_del_dia(orden: tuple[Path, list[Path]]) -> str:
    ruta, cuales = orden
    destino = ruta.parent / "dicho" / f"{ruta.stem}.npy"
    if destino.exists():
        return f"{ruta.stem}: ya estaba"
    sale = logitos_del_dia(ruta, [_lee(r) for r in cuales])
    rivales._guarda(destino, sale)
    return f"{ruta.stem}: {int(np.isfinite(sale[:, 0, 0, 0]).sum())} horas"


def _orden_dichos(a: argparse.Namespace) -> int:
    fuera = tercios(ajuste._dias("ajuste"))
    van = [(r, [_pesos(a.cache, t) for t in que_redes(date.fromisoformat(r.stem), fuera)]) for r in rivales._rutas_de(a.cache)]
    return rivales._en_paralelo(_dichos_del_dia, van, a.procesos)


# --- Lo que acierta la mezcla ---------------------------------------------------------------------------------------

def en_los_casos(c: ajuste.Casos, cache: Path, nombre: str) -> np.ndarray:
    return por_caso(c, rivales.del_disco(cache, nombre))


def por_caso(c: ajuste.Casos, trae: Callable[[date], Optional[np.ndarray]]) -> np.ndarray:
    """El logito de la red en cada caso de la tabla; NaN donde no lo dio."""
    sale, f, k = np.full(c.y.size, np.nan), c.celda // malla.COLUMNAS // 2, c.celda % malla.COLUMNAS // 2
    for i, dia in enumerate(c.dias):
        campo, estos = trae(dia), np.flatnonzero(c.dia == i)
        if campo is not None:
            sale[estos] = campo[c.emision[estos], c.ventana[estos] - 1, f[estos], k[estos]]
    return sale


def _adelante(c: ajuste.Casos, antes: dict, dicho: np.ndarray) -> dict:
    """La mezcla entre las rutas de «Hacia adelante». El primer tercio es justo la temporada que sigue al corte: su red solo vio lo de antes."""
    fuera = tercios(ajuste._dias("ajuste"))
    if not all((fuera[d] == 0) == (d >= ajuste.CORTE) for d in fuera):
        raise SystemExit(f"el primer tercio ya no es lo que sigue al {ajuste.CORTE}: su red vio días posteriores y no sirve para «Hacia adelante»")
    todas = ajuste.rutas(c)
    salen = {n: ajuste.hacia_adelante(c, todas[n]) for n in antes["rutas"] if n in todas}
    salen[ajuste.ELEGIDA] = modelo.mezcla(salen["árboles"], dicho)
    # Todas en los mismos casos: donde la red no dijo nada, tampoco cuentan las demás.
    return antes | {"rutas": {n: ajuste._resumen(c, np.where(np.isfinite(dicho), p, np.nan), salen["lo habitual"]) for n, p in salen.items()}}


def _anunciadas(carpeta: Path, m: modelo.Modelo, cache: Path, zona: str) -> list[dict]:
    c = ajuste.Casos(1.0, carpeta)
    p = modelo.mezcla(ajuste.predice_modelo(c, m, np.ones(c.y.size, bool)), en_los_casos(c, cache, "dicho"))
    return [ajuste.con_tiempo(c, p, ajuste.GRUPOS[zona][0], u) for u in ajuste.UMBRALES]


def _costa_entera(ruta: Path) -> str:
    """La tabla de un día con todas las celdas de la costa que se publican, y no con 12 de cada 100 como la del ajuste."""
    destino = ruta.parent / "costa" / f"{ruta.stem}.tabla.npy"
    if not destino.exists():
        rivales._guarda(destino, ajuste.tabla(ruta, 1.0, malla.peru() & np.isin(rasgos.region(), ajuste.GRUPOS["costa"][0])))
    return f"{ruta.stem}: costa entera"


def _examen(cache: Path, m: modelo.Modelo, procesos: int) -> dict:
    """La mejora sale de una parte de las celdas, junto con los días de ajuste, que son su vara. Las lluvias anunciadas, de todas las de la tabla, y en
    la costa de todas las que se publican: son tan pocas que en una muestra unas centésimas en una sola tormenta cambiaban el resultado de 3 de 8 a
    ninguna (docs/tormentas.md, T1460)."""
    rivales._en_paralelo(_costa_entera, sorted((cache / "examen").glob("20*-??.npz")), procesos)
    c = ajuste.Casos(PARTE_EXAMEN, cache / "ajuste", cache / "examen")
    dicho = en_los_casos(c, cache, "dicho")
    sale = ajuste.examen(c, m, ajuste._dias("examen"), lambda p: modelo.mezcla(p, dicho))
    del c, dicho  # las dos tablas juntas no caben en 16 GB
    donde = {"peru": cache / "examen", "costa": cache / "examen" / "costa"}
    return sale | {"conTiempo": {z: _anunciadas(carpeta, m, cache, z) for z, carpeta in donde.items()}}


def _por_bloques(c: ajuste.Casos, dicho: np.ndarray) -> dict:
    arboles, vara = (ajuste.dejar_fuera(c, ajuste.rutas(c)[n]) for n in ("árboles", "lo habitual"))
    p = modelo.mezcla(arboles, dicho)
    print("por bloques, árboles:", ajuste.habilidad(c, arboles, vara)["peru"], "mezcla:", ajuste.habilidad(c, p, vara)["peru"], flush=True)
    return ajuste.aciertos(c, p, vara)


def _orden_anotar(a: argparse.Namespace) -> int:
    m = modelo.cargar()
    if m.ficha["version"] == a.version:
        raise SystemExit(f"la versión {a.version} ya dio su examen: repetirlo hasta que salga bien lo volvería otro ajuste")
    c = ajuste.Casos(a.parte, a.cache / "ajuste")
    dicho = en_los_casos(c, a.cache, "dicho")
    ficha = {**m.ficha, "version": a.version, "redes": TERCIOS, "casos": int(np.isfinite(dicho).sum()), **_por_bloques(c, dicho), "adelante": _adelante(c, m.ficha["adelante"], dicho)}
    del c, dicho
    ficha["examen"] = _examen(a.cache, m, a.procesos)
    red.guardar([_lee(_pesos(a.cache, t)) for t in range(TERCIOS)], rasgos.DATOS)
    modelo.guardar_ficha(ficha, rasgos.DATOS)
    return 0


def _orden_senamhi(a: argparse.Namespace) -> int:
    """La mezcla contra los pluviómetros del SENAMHI, con árboles y red que solo vieron lo anterior a noviembre. Es lo que dice la página."""
    c, s = ajuste.Casos(a.parte, a.cache / "ajuste"), rivales.abre_senamhi(a.estaciones)
    trae = rivales.del_disco(a.cache, "dicho")

    def despues(p: np.ndarray, dia: date) -> np.ndarray:
        logitos = trae(dia)[:ajuste.EMISIONES, rasgos.CON_TIEMPO - 1]
        return modelo.mezcla(p, logitos[:, s.fila // 2, s.columna // 2])
    doc = json.loads(rivales.SALIDA.read_text(encoding="utf-8"))
    doc["senamhiMezcla"] = rivales.senamhi(a.cache, s, rivales.arboles_de_antes(c, rivales.antes_del_corte(c)), despues)
    rivales.SALIDA.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({u: x["peru"] for u, x in doc["senamhiMezcla"]["anunciado"].items()})
    return 0


# --- Con un hueco en la imagen --------------------------------------------------------------------------------------

#: Lo que se borra sobre la mayor tormenta, en celdas: un cuadro de 330 km, uno de 160 y una franja de 18 km que cruza la malla.
HUECOS = {"330 km": (75, 75), "160 km": (36, 36), "franja de 18 km": (4, malla.COLUMNAS)}


def con_hueco(lluvia: np.ndarray, centro: tuple[int, int], lados: tuple[int, int]) -> np.ndarray:
    sale = lluvia.copy()
    f, c = (slice(max(x - n // 2, 0), max(x - n // 2, 0) + n) for x, n in zip(centro, lados))
    sale[..., f, c] = np.nan
    return sale


def cuenta_huecos(entero: np.ndarray, tapado: np.ndarray) -> np.ndarray:
    """De las celdas que marcaban 20 % o más: cuántas son, cuántas siguen con un número a la mitad o menos, que es lo peligroso, y cuántas se callan."""
    vale = np.append(documento.PELDANOS, np.full(256 - len(documento.PELDANOS), -1))
    a, b = vale[entero], vale[tapado]
    marca = a >= documento.MARCA
    return np.array([marca.sum(), (marca & (b >= 0) & (b <= a / 2)).sum(), (marca & (tapado == documento.SIN_DATO)).sum()])


def _huecos_del_dia(orden: tuple[Path, dict[str, modelo.Modelo]]) -> dict[tuple[str, str], np.ndarray]:
    """La emisión con más lluvia fuerte del día en el Perú, con cada hueco encima de su mayor tormenta."""
    ruta, modelos = orden
    lluvia, ambientes = ajuste.abrir_dia(ruta)
    horas = ajuste.horas_del_dia(date.fromisoformat(ruta.stem))
    ks = [ajuste.PRIMERA + 6 * h for h in range(ajuste.EMISIONES)]
    fuerte = [rasgos.promedio((np.nan_to_num(lluvia[k]) >= rasgos.FUERTE) & malla.peru(), 100) if np.isfinite(lluvia[k - 3:k + 1]).all() else np.zeros(1) for k in ks]
    k, mapa = max(zip(ks, fuerte), key=lambda x: x[1].max())
    centro = np.unravel_index(mapa.argmax(), malla.peru().shape)
    usa = {n: ambientes[n, f.corrida_para(horas[k] + timedelta(minutes=rasgos.DEMORA_MIN))] for n, f in ambiente.FUENTES.items()}

    def cruda(x: np.ndarray, m: modelo.Modelo) -> np.ndarray:
        return ciclo.calcular([goes.Imagen(h, y) for h, y in zip(horas[k - 3:k + 1], x)], usa, m).cruda
    sale, dentro = {}, documento.en_documento(malla.peru())
    for n, m in modelos.items():
        entero = cruda(lluvia[k - 3:k + 1], m)[:, dentro]
        for hueco, lados in HUECOS.items():
            sale[n, hueco] = cuenta_huecos(entero, cruda(con_hueco(lluvia[k - 3:k + 1], centro, lados), m)[:, dentro])
    return sale


def _orden_huecos(a: argparse.Namespace) -> int:
    m = modelo.cargar()
    modelos = {"árboles": modelo.Modelo(m.bosques, m.ficha), "mezcla": modelo.Modelo(m.bosques, m.ficha, m.redes or (_lee(a.cache / "red-prueba.npz"),))}
    dias = [r for r in rivales._rutas_de(a.cache) if r.parent.name == "examen"]
    with ProcessPoolExecutor(a.procesos) as grupo:
        partes = []
        for r, x in zip(dias, grupo.map(_huecos_del_dia, [(r, modelos) for r in dias])):
            partes.append(x)
            print(r.stem, {" con ".join(k): v.tolist() for k, v in x.items()}, flush=True)
    for cual in partes[0]:
        marcan, bajos, callan = sum(p[cual] for p in partes)
        print(f"{cual[0]}, {cual[1]}, {len(dias)} días: de {marcan} celdas con {documento.MARCA} % o más, {bajos} quedan en la mitad o menos y {callan} se callan")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("orden", choices=("ajustar", "dichos", "anotar", "senamhi", "huecos"))
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--estaciones", type=Path, help="copia de la rama data-estaciones, para «senamhi»")
    ap.add_argument("--tercio", type=int, choices=range(TERCIOS), default=0)
    ap.add_argument("--pasos", type=int, default=PASOS)
    ap.add_argument("--procesos", type=int, default=4)
    ap.add_argument("--parte", type=float, default=PARTE, help="parte de los casos que se usa")
    ap.add_argument("--version", default=f"{datetime.now(timezone.utc):%Y-%m-%d}")
    a = ap.parse_args(argv)
    return {"ajustar": _orden_ajustar, "dichos": _orden_dichos, "anotar": _orden_anotar, "senamhi": _orden_senamhi, "huecos": _orden_huecos}[a.orden](a)


if __name__ == "__main__":
    raise SystemExit(main())
