"""La lluvia nueva: cuántas de las que llegan a un lugar seco avisa mover lo que ve el radar, y cuántas el pronóstico por satélite que ya se publica.

    python -m tools.radar_nueva satelite --cache CARPETA --radar PIU --salida pronostico.npz    # con los días que bajó ``tormentas_ajuste``
    python -m tools.radar_nueva cuenta --archivo CARPETA --satelite pronostico.npz              # donde están las imágenes; solo imprime cuentas

Mover la lluvia no puede anunciar la que todavía no existe. El satélite ve crecer la nube antes de que llueva. Lo que pasó se cuenta con el radar, que es otro
instrumento: contado con el mismo satélite, el pronóstico tendría ventaja.

Los días tienen que ser posteriores al ajuste del modelo (``datos/modelo.json``): en los que ya vio acertaría de más, y no se cuentan."""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator, NamedTuple, Optional

import numpy as np

from enso.radar import pronostico as pr, rejilla as rj
from tools import radar_dia, radar_examen as ex

CADA = 3  # imágenes del satélite entre un pronóstico y otro: media hora
VENTANAS = (1, 2)  # las dos primeras del satélite, de 30 a 150 minutos después de su imagen: lo que alcanza a decir el radar
#: Lo que tarda el pronóstico por satélite de más, contra el del radar: con la imagen de las 15:00 de cada uno, el del radar sale a las 15:20 y el otro a las 15:30.
ATRASO = timedelta(minutes=10)
VIEJO = timedelta(minutes=60)  # con uno más viejo que esto no se compara
SIN_DATO = 255
#: El primero se eligió antes de contar contra el radar, con el satélite como verdad (docs/rondas/2026-12-30-radar-lluvia-nueva.md). Los demás, para ver cuánto depende de él.
AVISA = 30
PORCENTAJES = (AVISA, 10, 20, 40, 50)


class Satelite(NamedTuple):
    """``p[hora, lugar]``: el porcentaje más alto de las dos ventanas."""

    radar: str
    horas: list[datetime]
    lugares: list[str]
    p: np.ndarray


# --- El pronóstico por satélite, en los lugares del radar --------------------------------------------------------------------

def _celdas_del_satelite(clave: str) -> tuple[np.ndarray, np.ndarray]:
    from enso.tormentas import malla
    from enso.tormentas.documento import capitales

    celdas = {ubigeo: malla.celda(lat, lon) for ubigeo, _, lat, lon in capitales()}
    filas_, columnas = np.array([celdas[u] for u in ex.capitales_del_radar(clave)]).T
    return filas_, columnas


def _de_un_dia(cosas: tuple[Path, str]) -> list[tuple[datetime, np.ndarray]]:
    """Cada media hora de un día UTC, lo que habría dicho el modelo con lo que había a esa hora."""
    from enso.tormentas import modelo
    from tools import tormentas_ajuste as ta

    ruta, clave = cosas
    m, donde, sale = modelo.cargar(), _celdas_del_satelite(clave), []
    if ruta.stem <= m.ficha["hasta"]:
        raise SystemExit(f"{ruta.stem}: el modelo ya vio los días hasta el {m.ficha['hasta']}, y en esos acertaría de más")
    lluvia, ambientes = ta.abrir_dia(ruta)
    horas = ta.horas_del_dia(date.fromisoformat(ruta.stem))
    for k in range(ta.PRIMERA, ta.PRIMERA + 6 * ta.EMISIONES, CADA):
        p = [m.probabilidad({n: x[donde] for n, x in w.campos.items()}, w.numero) for w, _, _ in ta._ventanas_de(k, horas, lluvia, ambientes) if w.numero in VENTANAS]
        sale.append((horas[k], np.rint(100 * np.max(p, 0)).astype(np.uint8) if len(p) == len(VENTANAS) else np.full(donde[0].size, SIN_DATO, np.uint8)))
    return sale


def guarda(x: Satelite, salida: Path) -> None:
    np.savez_compressed(salida, radar=x.radar, horas=np.array([f"{h:%Y-%m-%dT%H:%M}" for h in x.horas]), lugares=np.array(x.lugares), p=x.p)


def abre(ruta: Path) -> Satelite:
    with np.load(ruta, allow_pickle=False) as z:
        x = Satelite(str(z["radar"]), [datetime.fromisoformat(str(h)).replace(tzinfo=timezone.utc) for h in z["horas"]], [str(u) for u in z["lugares"]], z["p"])
    if x.lugares != list(ex.capitales_del_radar(x.radar)):
        raise SystemExit(f"{ruta.name} es de otra lista de lugares: hay que hacerlo de nuevo con esta versión")
    return x


# --- La cuenta -------------------------------------------------------------------------------------------------------

def _el_que_habia(x: Satelite, hora: datetime) -> Optional[np.ndarray]:
    """El último pronóstico por satélite que ya había salido cuando salió el del radar de esa hora."""
    hay = [n for n, h in enumerate(x.horas) if hora - VIEJO <= h <= hora - ATRASO]
    return x.p[hay[-1]] if hay else None


class Filas(NamedTuple):
    """Un lugar seco en una emisión: el día, en cuántos minutos llegó la lluvia (−1: no llegó), si moverla la anunciaba, qué porcentaje daba el satélite, y lo
    que el radar ve alrededor (``pr.RASGOS``, el más alto de las cuatro ventanas)."""

    dia: np.ndarray
    llego: np.ndarray
    movida: np.ndarray
    satelite: np.ndarray
    radar: np.ndarray


def _de_una(s: ex.Serie, i: int, p: np.ndarray, umbral: float) -> Iterator[tuple]:
    a, celdas = pr.arrastra(s.clave, ex._cuadros(s, i)), list(ex.capitales_del_radar(s.clave).values())
    ve = np.max([pr.rasgos(a, n, umbral) for n in pr.VENTANAS], 0)
    for n, dijo, llego in ex.donde_no_llovia(s, i, a, umbral):
        yield ex._dia(s.horas[i]), llego, dijo > 0, p[n], *ve[celdas[n]]


def filas(s: ex.Serie, x: Satelite, umbral: float) -> Filas:
    """Una llegada tan pronto que ninguno de los dos la podía avisar no entra, y tampoco los lugares sin pronóstico por satélite."""
    hay = ((i, p) for i in ex.emisiones(s) if (p := _el_que_habia(x, s.horas[i])) is not None)
    t = np.array([f for i, p in hay for f in _de_una(s, i, p, umbral)], float).reshape(-1, 4 + len(pr.RASGOS))
    pronto = pr.DEMORA_MIN[s.clave] + ATRASO / ex.MINUTO
    t = t[(t[:, 3] != SIN_DATO) & ((t[:, 1] < 0) | (t[:, 1] >= pronto))]
    return Filas(*t[:, :4].astype(int).T, t[:, 4:].astype(np.float32))


def _avisos(f: Filas) -> Iterator[tuple[str, np.ndarray]]:
    movida = f.movida.astype(bool)
    yield "movida", movida
    for u in PORCENTAJES:
        yield f"satelite{u}", f.satelite >= u
    yield "cualquiera", movida | (f.satelite >= AVISA)


def cuenta(f: Filas) -> dict:
    """De cada forma de avisar: cuántas veces avisó, en cuántas llegó, y con cuántos minutos. ``porDia``: para saber cuánto cambia de un día a otro."""
    llego, dias = f.llego >= 0, np.unique(f.dia)

    def una(m: np.ndarray) -> dict:
        minutos = f.llego[m & llego]
        return {"dijo": int(m.sum()), "dijoYLlego": int(minutos.size), "minutosAntes": int(np.median(minutos)) if minutos.size else None,
                "porDia": [[int((m & (f.dia == d)).sum()), int((m & llego & (f.dia == d)).sum())] for d in dias]}
    decenas = np.minimum(f.satelite // 10, 9)
    return {"lugaresYHoras": int(llego.size), "llegaron": int(llego.sum()), "dias": [date.fromordinal(int(d)).isoformat() for d in dias],
            "llegaronPorDia": [int((llego & (f.dia == d)).sum()) for d in dias], "avisos": {n: una(m) for n, m in _avisos(f)},
            "cuandoDecia": {f"{10 * k}": [int((decenas == k).sum()), int((llego & (decenas == k)).sum())] for k in np.unique(decenas)}}


def _rasgos(f: Filas) -> dict[str, np.ndarray]:
    """Con qué se hace cada porcentaje. El del satélite va como razón de probabilidades: así un ajuste puede bajarlo o subirlo parejo."""
    p = np.clip(f.satelite, 1, 97) / 100
    satelite = np.log(p / (1 - p))[:, None].astype(np.float32)
    return {"juntos": np.hstack([f.radar, satelite]), "radar": f.radar, "satelite": satelite}


def porcentaje(f: Filas) -> dict:
    """Qué tan bueno sería decir «hay tanto por ciento de que llegue lluvia» mirando los dos, el radar solo o el satélite solo. Cada día se examina con pesos de
    los otros grupos de días. ``sobre…``: cuánto menos se equivoca mirando los dos, en %, y su intervalo del 90 %."""
    c = ex.Casos(f.dia, f.dia, f.radar, f.radar, f.llego >= 0)
    if not c.si.any() or np.unique(ex._grupos(c.dia)).size < 2:
        return {"falta": "dos grupos de días o más, con alguna llegada"}
    p = {k: ex.sin_verlo(c, x, None) for k, x in _rasgos(f).items()}
    varas = {"sobrePromedio": ex.frecuencia(c), "sobreRadar": p["radar"], "sobreSatelite": p["satelite"]}
    return {"diasConLlegadas": int(np.unique(c.dia[c.si]).size), **{k: ex._marcas(v, c.si) for k, v in p.items()},
            **{k: [*ex.re_._mejora(c.dia, c.si.astype(float), vara, p["juntos"])] for k, vara in varas.items()}}


def _orden_satelite(a: argparse.Namespace) -> int:
    rutas = sorted(a.cache.glob("20??-??-??.npz"))
    with ProcessPoolExecutor(a.procesos) as grupo:
        todos = [x for d in grupo.map(_de_un_dia, [(r, a.radar) for r in rutas]) for x in d]
    guarda(Satelite(a.radar, [h for h, _ in todos], list(ex.capitales_del_radar(a.radar)), np.stack([p for _, p in todos])), a.salida)
    print(f"{len(rutas)} días, {len(todos)} pronósticos, {a.salida.stat().st_size} bytes")
    return 0


def _de_un_umbral(f: Filas) -> dict:
    return cuenta(f) | {"porcentaje": porcentaje(f)}


def _orden_cuenta(a: argparse.Namespace) -> int:
    x = abre(a.satelite)
    desde, hasta = x.horas[0], x.horas[-1] + timedelta(minutes=pr.HASTA)
    dias = ex.dias_hasta(hasta.date(), (hasta - desde).days + radar_dia.PARA_LO_FIJO)
    serie, malas = ex.lee(a.archivo, x.radar, dias, a.procesos, ex.de_los_otros_dias)
    s = radar_dia.corta(ex.sin_sueltos(serie), desde, hasta + ex.SECO)
    print(json.dumps({"radar": x.radar, "ilegibles": malas, **{nombre: _de_un_umbral(filas(s, x, umbral)) for nombre, umbral in pr.UMBRALES.items()}}, ensure_ascii=False))
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ordenes = ap.add_subparsers(required=True)
    uno, dos = ordenes.add_parser("satelite"), ordenes.add_parser("cuenta")
    uno.add_argument("--cache", type=Path, required=True)
    uno.add_argument("--radar", choices=tuple(rj.REJILLAS), default="PIU")
    uno.add_argument("--salida", type=Path, required=True)
    dos.add_argument("--archivo", type=Path, required=True)
    dos.add_argument("--satelite", type=Path, required=True)
    for x, orden in ((uno, _orden_satelite), (dos, _orden_cuenta)):
        x.add_argument("--procesos", type=int, default=2)
        x.set_defaults(orden=orden)
    a = ap.parse_args(argv)
    return a.orden(a)


if __name__ == "__main__":
    sys.exit(main())
