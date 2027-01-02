"""La lluvia o un derrumbe corta la vía en otro departamento: ¿sube más la comida fresca en la ciudad que queda detrás? Lo pidió Métodos.

La misma cuenta de ``efectos_ciudad``, que es la de las protestas, con una diferencia: **la cifra se saca contra las seis ciudades con la vía abierta más cercanas**, y no contra todo el país. La
misma lluvia daña el campo de toda la región, y eso encarece también a las vecinas. La regla y lo que salió: ``docs/tablero/cadenas/efectos-corte-por-lluvia-y-ciudad.md``.

Uso, desde ``python/``::

    python -m enso.cadenas.efectos_ciudad_lluvia DATOS             # qué subida se vería, solo con cortes de otras campañas
    python -m enso.cadenas.efectos_ciudad_lluvia DATOS SALIDA.json # la de verdad: gasta la pregunta
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Mapping, Optional, Sequence

import numpy as np

from . import efectos_ciudad as ciudad
from .efectos_azar import reparto
from .efectos_feriados import p_valor, rango
from .efectos_panel import calendario

CERCA: dict[str, dict] = {"cercanas": ciudad.CERCANAS}
#: La cifra que decide, lo de antes medido igual, y las dos comparaciones que la acompañan.
MANERAS: dict[str, dict] = {"cifra": CERCA, **{k: {**CERCA, **ciudad.MANERAS[k]} for k in ciudad.PREVIAS}, "vecinas": {"vecinas": True}, "todo el país": {}}
CONTROL = "camino de otra"
#: Una sola pregunta: 95 de cada 100 fechas falsas.
PIDE, VECES, SEMILLA = 0.05, 999, 20270102


def medidas(x: ciudad.Ciudades, v: ciudad.Vias, ajena: Sequence[Optional[int]]) -> dict[str, float]:
    casos = ciudad.comienzos(v.corte, v.en_otro)
    return {k: ciudad._de(x, v.corte, casos, **como) for k, como in MANERAS.items()} | {CONTROL: ciudad._de(x, v.corte, ciudad.prestados(v, ajena), **CERCA)}


def azar(t: ciudad.Todo, veces: int = VECES, semilla: int = SEMILLA) -> dict[str, np.ndarray]:
    """Las mismas medidas con los cortes de otras campañas enteras, con su mapa."""
    rng, campania = np.random.default_rng(semilla), calendario(t.primera - t.desde, len(t.historia.corte)).campania
    cada = [medidas(t.ciudades, t.historia.filas(reparto(campania, t.desde, t.desde + len(t.ciudades.precio), rng)), t.ajena) for _ in range(veces)]
    return {k: np.array([c[k] for c in cada if np.isfinite(c[k])]) for k in cada[0]}


def condiciones(m: Mapping[str, float], sin_episodio: Sequence[float]) -> dict[str, bool]:
    """Las cinco de la regla, con cada medida ya sin la media de su azar."""
    v = m["cifra"]
    return {"2 % o más": v >= ciudad.PISO, "antes, menos de la mitad": all(abs(m[k]) < abs(v) / 2 for k in ciudad.PREVIAS), "sin un episodio, el mismo signo": all(s * v > 0 for s in sin_episodio),
            "contra las vecinas, el mismo signo": m["vecinas"] * v > 0, "en el camino de otra, menos de la mitad": abs(m[CONTROL]) < abs(v) / 2}


def mide(t: ciudad.Todo, falsos: Mapping[str, np.ndarray]) -> dict[str, object]:
    x, v = t.ciudades, t.suyas()[0]
    hay = {q: d for q in ciudad.comienzos(v.corte, v.en_otro) if np.isfinite(d := ciudad.cambio(x, v.corte, q, **CERCA))}
    de_cada, grupo, centro = np.array([*hay.values()]), np.array(ciudad.episodios_de([*hay])), float(falsos["cifra"].mean())
    cruda = medidas(x, v, t.ajena)
    m = {k: cruda[k] - float(falsos[k].mean()) for k in cruda}
    sin_episodio = [ciudad.por_ciento(de_cada[grupo != g]) - centro for g in np.unique(grupo)]
    r, p, cumple = rango(m["cifra"], falsos["cifra"] - centro, ciudad._otra_vez(de_cada, grupo) - centro), p_valor(cruda["cifra"], falsos["cifra"]), condiciones(m, sin_episodio)
    return {"casos": len(hay), "episodios": len(sin_episodio), "valor": r.valor, "rango95": [r.li95, r.ls95], "azar": p, "medidas": m, "sinUnEpisodio": [min(sin_episodio), max(sin_episodio)],
            "cumple": cumple, "pasa": p < PIDE and all(cumple.values())}


def main(argv: Sequence[str]) -> int:
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    todas = ciudad.junta(Path(argv[0]), "naturaleza")
    t = todas._replace(ciudades=ciudad.sin_quietas(todas.ciudades))
    falsos = azar(t)
    for k, z in falsos.items():
        print(f"{k}: al azar {z.mean():+.1f} %, entre {np.quantile(z, 0.025):+.1f} y {np.quantile(z, 0.975):+.1f}; se vería desde {2.8 * z.std():.1f} %")
    if len(argv) == 2:
        Path(argv[1]).write_text(json.dumps(mide(t, falsos), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
