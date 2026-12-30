"""Cómo le fue al pronóstico de radar en un rato dado: lo que anunció para cada capital de distrito contra lo que el mismo radar vio después.

    python -m tools.radar_dia --archivo CARPETA --radar PIU --desde 2026-12-29T17:04 --hasta 2026-12-30T14:55     # horas UTC; solo imprime cuentas

Es la cuenta de ``radar_examen`` sin porcentajes ni ajuste: un día no alcanza para una nota. Al lado va siempre la vara más simple, dejar la lluvia donde
estaba, porque acertar no dice nada si quedarse quieto acierta igual.

El programa que los envía no los guarda. Aquí se rehacen, cada uno solo con las imágenes que a esa hora ya habían llegado: las que se recuperan horas después
dicen qué pasó, pero nadie las tuvo para anunciarlo."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator, NamedTuple, Optional

import numpy as np

from enso.radar import pronostico as pr, rejilla as rj
from tools import radar_archivo, radar_examen as ex

#: Días de imágenes de antes con que se sabe qué ecos están siempre en el mismo sitio. No entran en la cuenta, y las del rato que se cuenta no deciden eso: una
#: lluvia que dura horas pasaría por cerro y desaparecería de lo anunciado y de lo que pasó.
PARA_LO_FIJO = 7
MISMA_RONDA = timedelta(minutes=3)  # las que llegan juntas salen en un solo pronóstico, el de la más nueva; entre una ronda y otra hay 5
HUECO = timedelta(minutes=30)  # sin un pronóstico nuevo por más que esto, se dice


class Salida(NamedTuple):
    """Un pronóstico que salió: con qué imagen, a qué hora llegó esa imagen, y las que había para medir el movimiento."""

    i: int
    llego: datetime
    cuadros: list[pr.Cuadro]


class Rato(NamedTuple):
    """Los lugares de una emisión en una ventana: cuáles marcó la lluvia movida, cuáles la quieta, y dónde llovió."""

    movida: np.ndarray
    quieta: np.ndarray
    llovio: np.ndarray


def _nuevas(bajada: dict[datetime, datetime], desde: datetime, hasta: datetime) -> list[tuple[datetime, datetime]]:
    """Cuándo llegó y de qué hora es cada imagen más nueva que todas las que ya habían llegado."""
    sale, ultima = [], datetime.min.replace(tzinfo=timezone.utc)
    for llego, hora in sorted((b, h) for h, b in bajada.items() if b <= hasta):
        if hora > ultima:
            ultima = hora
            sale.append((llego, hora))
    return [(llego, hora) for llego, hora in sale if llego >= desde]


def _a_tiempo(s: ex.Serie, bajada: dict[datetime, datetime], hora: datetime, llego: datetime) -> list[pr.Cuadro]:
    """Las imágenes para medir el movimiento de la de ``hora`` que ya estaban cuando esa llegó. De una sin hora de llegada no se sabe, y no entra."""
    return [pr.Cuadro(h, x) for h, x in zip(s.horas, s.lluvia) if h in bajada and hora - pr.SEGUIDAS <= h <= hora and bajada[h] <= llego]


def salidas(s: ex.Serie, bajada: dict[datetime, datetime], desde: datetime, hasta: datetime) -> list[Salida]:
    """Sale un pronóstico por ronda en que llega una imagen más nueva."""
    nuevas = _nuevas({h: bajada[h] for h in s.horas if h in bajada}, desde, hasta)
    siguiente = [*(llego for llego, _ in nuevas[1:]), datetime.max.replace(tzinfo=timezone.utc)]
    return [Salida(s.horas.index(hora), llego, _a_tiempo(s, bajada, hora, llego)) for (llego, hora), otra in zip(nuevas, siguiente) if otra - llego >= MISMA_RONDA]


def _marca(a: pr.Arrastre, numero: int, umbral: float) -> np.ndarray:
    r = a.rejilla
    return pr.cerca(np.max([a.pasos[k] for k in pr.en_ventana(numero)], 0), r.cerca, r.km) >= umbral


def _demora(s: ex.Serie, x: Salida) -> float:
    """Minutos desde la imagen hasta que alguien pudo verla anunciada: lo de antes no era un pronóstico."""
    return max((x.llego - s.horas[x.i]) / ex.MINUTO, pr.DEMORA_MIN[s.clave])


def _ratos(s: ex.Serie, x: Salida, movida: pr.Arrastre, lugares: tuple[np.ndarray, np.ndarray]) -> Iterator[tuple[tuple[str, int], Rato]]:
    r, demora, quieta = rj.REJILLAS[s.clave], _demora(s, x), pr.arrastra(s.clave, x.cuadros, quieta=True)
    for n, (a, b) in pr.VENTANAS.items():
        vio = ex.paso(s, s.horas[x.i] + a * ex.MINUTO, s.horas[x.i] + b * ex.MINUTO)
        if vio is None or demora > max(a, pr.DEMORA_MIN[s.clave]):
            continue
        sabe = (pr.se_sabe(movida, n) & (pr.cerca(np.isnan(vio), r.cerca, r.km) == 0))[lugares]
        maximo = pr.cerca(np.nan_to_num(vio), r.cerca, r.km)[lugares][sabe]
        for nombre, umbral in pr.UMBRALES.items():
            yield (nombre, n), Rato(*(_marca(y, n, umbral)[lugares][sabe] for y in (movida, quieta)), maximo >= umbral)


def _llegadas(s: ex.Serie, x: Salida, movida: pr.Arrastre) -> Iterator[tuple[str, np.ndarray]]:
    """Una que llegó antes de que se pudiera leer el anuncio no cuenta, ni a favor ni en contra."""
    for nombre, umbral in pr.UMBRALES.items():
        yield nombre, np.array([f for f in ex.anunciadas(s, x.i, movida, umbral) if f[2] < 0 or f[2] >= _demora(s, x)], int).reshape(-1, 3)


def cuenta(r: Rato) -> dict:
    """``casos``: un lugar en una emisión. De cada forma de anunciar, cuántos marcó y en cuántos de esos llovió."""
    sale = {"casos": int(r.llovio.size), "llovio": int(r.llovio.sum())}
    return sale | {k: {"dijo": int(x.sum()), "dijoYLlovio": int((x & r.llovio).sum())} for k, x in (("movida", r.movida), ("quieta", r.quieta))}


def _por_ventana(ratos: list[tuple[tuple[str, int], Rato]], umbral: str) -> dict[int, dict]:
    sale = {}
    for n in pr.VENTANAS:
        if suyos := [r for clave, r in ratos if clave == (umbral, n)]:
            sale[n] = cuenta(Rato(*(np.concatenate(x) for x in zip(*suyos))))
    return sale


def _cuentas(s: ex.Serie, salen: list[Salida]) -> dict:
    lugares, ratos, filas = tuple(np.array(x, int) for x in zip(*ex._lugares(s))), [], [(u, np.empty((0, 3), int)) for u in pr.UMBRALES]
    for x in salen:
        movida = pr.arrastra(s.clave, x.cuadros)
        ratos += _ratos(s, x, movida, lugares)
        filas += _llegadas(s, x, movida)
    llegadas = {u: ex.cuenta_llegadas(np.concatenate([f for cual, f in filas if cual == u]), pr.DEMORA_MIN[s.clave]) for u in pr.UMBRALES}
    return {"ventanas": {u: _por_ventana(ratos, u) for u in pr.UMBRALES}, "llegadas": llegadas}


def huecos(cuando: list[datetime]) -> list[list]:
    """Desde cuándo y cuántos minutos se pasó sin un pronóstico nuevo."""
    return [[f"{a:%Y-%m-%dT%H:%MZ}", round((b - a) / ex.MINUTO)] for a, b in zip(cuando, cuando[1:]) if b - a > HUECO]


def corta(s: ex.Serie, desde: datetime, hasta: datetime) -> ex.Serie:
    """Las de ese rato y las de antes, que hacen falta para el movimiento. Las de después no: lo anunciado para entonces todavía no se sabe."""
    toma = [k for k, h in enumerate(s.horas) if desde - ex.SECO <= h <= hasta]
    return s._replace(horas=[s.horas[k] for k in toma], lluvia=[s.lluvia[k] for k in toma], seca=[s.seca[k] for k in toma])


def _demoras(s: ex.Serie, salen: list[Salida]) -> Optional[list[int]]:
    """La de la mitad, la que solo una de cada cinco pasa, y la peor."""
    minutos = [(x.llego - s.horas[x.i]) / ex.MINUTO for x in salen]
    return [int(q) for q in np.quantile(minutos, (0.5, 0.8, 1))] if minutos else None


def del_rato(s: ex.Serie, bajada: dict[datetime, datetime], desde: datetime, hasta: datetime) -> dict:
    """``sinHoraDeLlegada``: imágenes de las que se sabe qué pasó y no si alguien las tuvo a tiempo. No sale ningún pronóstico de ellas."""
    s = corta(s, desde, hasta)
    salen = salidas(s, bajada, desde, hasta)
    return {"radar": s.clave, "sinHoraDeLlegada": sum(h not in bajada for h in s.horas), "pronosticos": len(salen),
            "conLluvia": sum(not s.seca[x.i] for x in salen), "minutosDeDemora": _demoras(s, salen), "huecos": huecos([desde, *(x.llego for x in salen), hasta]),
            **_cuentas(s, salen)}


def _utc(texto: str) -> datetime:
    return datetime.fromisoformat(texto).replace(tzinfo=timezone.utc)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--archivo", type=Path, required=True)
    ap.add_argument("--radar", choices=tuple(rj.REJILLAS), default="PIU")
    ap.add_argument("--desde", type=_utc, required=True)
    ap.add_argument("--hasta", type=_utc, required=True)
    ap.add_argument("--procesos", type=int, default=2)
    a = ap.parse_args(argv)
    dias = ex.dias_hasta(a.hasta.date(), (a.hasta.date() - (a.desde - timedelta(days=PARA_LO_FIJO)).date()).days)
    serie, malas = ex.lee(a.archivo, a.radar, dias, a.procesos, ex.de_antes(a.desde))
    archivo = radar_archivo.Archivo(a.archivo)
    try:
        bajada = archivo.bajadas(a.radar)
    finally:
        archivo.cierra()
    print(json.dumps({"ilegibles": malas, **del_rato(ex.sin_sueltos(serie), bajada, a.desde, a.hasta)}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
