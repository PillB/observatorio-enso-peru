"""Cómo le fue al pronóstico de radar en un rato dado: lo que anunció para cada capital de distrito contra lo que el mismo radar vio después.

    python -m tools.radar_dia --archivo CARPETA --radar PIU --desde 2026-12-29T17:04 --hasta 2026-12-30T14:55     # horas UTC; solo imprime cuentas

Es la cuenta de ``radar_examen`` sin porcentajes ni ajuste: un día no alcanza para una nota. Al lado va siempre la vara más simple, dejar la lluvia donde
estaba, porque acertar no dice nada si quedarse quieto acierta igual. Los pronósticos se rehacen con las imágenes guardadas, uno por media hora."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator, NamedTuple, Optional

import numpy as np

from enso.radar import pronostico as pr, rejilla as rj
from tools import radar_examen as ex

#: Días de imágenes que se leen antes para saber qué ecos están siempre en el mismo sitio. No entran en la cuenta.
PARA_LO_FIJO = 7


class Rato(NamedTuple):
    """Los lugares de una emisión en una ventana: cuáles marcó la lluvia movida, cuáles la quieta, y dónde llovió."""

    movida: np.ndarray
    quieta: np.ndarray
    llovio: np.ndarray


def corta(s: ex.Serie, desde: datetime, hasta: datetime) -> ex.Serie:
    """Las imágenes de ese rato y las de los minutos anteriores con que se mide el movimiento."""
    toma = [k for k, h in enumerate(s.horas) if desde - pr.SEGUIDAS <= h <= hasta]
    return s._replace(horas=[s.horas[k] for k in toma], lluvia=[s.lluvia[k] for k in toma], seca=[s.seca[k] for k in toma])


def _marca(a: pr.Arrastre, numero: int, umbral: float) -> np.ndarray:
    r = a.rejilla
    return pr.cerca(np.max([a.pasos[k] for k in pr.en_ventana(numero)], 0), r.cerca, r.km) >= umbral


def _de_una(s: ex.Serie, i: int, lugares: tuple[np.ndarray, np.ndarray]) -> Iterator[tuple[tuple[str, int], Rato]]:
    r, cuadros = rj.REJILLAS[s.clave], ex._cuadros(s, i)
    movida, quieta = pr.arrastra(s.clave, cuadros), pr.arrastra(s.clave, cuadros, quieta=True)
    for n, (a, b) in pr.VENTANAS.items():
        vio = ex.paso(s, s.horas[i] + a * ex.MINUTO, s.horas[i] + b * ex.MINUTO)
        if vio is None:
            continue
        sabe = (pr.se_sabe(movida, n) & (pr.cerca(np.isnan(vio), r.cerca, r.km) == 0))[lugares]
        maximo = pr.cerca(np.nan_to_num(vio), r.cerca, r.km)[lugares][sabe]
        for nombre, umbral in pr.UMBRALES.items():
            yield (nombre, n), Rato(*(_marca(x, n, umbral)[lugares][sabe] for x in (movida, quieta)), maximo >= umbral)


def cuenta(r: Rato) -> dict:
    """``casos``: un lugar en una emisión. De cada forma de anunciar, cuántos marcó y en cuántos de esos llovió."""
    sale = {"casos": int(r.llovio.size), "llovio": int(r.llovio.sum())}
    return sale | {k: {"dijo": int(x.sum()), "dijoYLlovio": int((x & r.llovio).sum())} for k, x in (("movida", r.movida), ("quieta", r.quieta))}


def _ventanas(s: ex.Serie, tomadas: list[int]) -> dict:
    lugares = tuple(np.array(x, int) for x in zip(*ex._lugares(s)))
    juntos: dict[tuple[str, int], list[Rato]] = {}
    for i in tomadas:
        for clave, r in _de_una(s, i, lugares):
            juntos.setdefault(clave, []).append(r)
    cuentas = {clave: cuenta(Rato(*(np.concatenate(x) for x in zip(*ratos)))) for clave, ratos in juntos.items()}
    return {u: {n: c for (cual, n), c in cuentas.items() if cual == u} for u in pr.UMBRALES}


def del_rato(s: ex.Serie, desde: datetime, hasta: datetime) -> dict:
    s = corta(s, desde, hasta)
    tomadas = [i for i in ex.emisiones(s) if s.horas[i] >= desde] if s.horas else []
    return {"radar": s.clave, "imagenes": sum(h >= desde for h in s.horas), "pronosticos": len(tomadas), "conLluvia": sum(not s.seca[i] for i in tomadas),
            "ventanas": _ventanas(s, tomadas), "llegadas": {u: ex.llegadas(s, x, desde) for u, x in pr.UMBRALES.items() if tomadas}}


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
    serie, malas = ex.lee(a.archivo, a.radar, dias, a.procesos)
    print(json.dumps({"ilegibles": malas, **del_rato(ex.sin_sueltos(serie), a.desde, a.hasta)}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
