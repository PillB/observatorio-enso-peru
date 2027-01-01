"""El pronóstico que se habría hecho un lunes cualquiera, con solo lo que estaba publicado entonces y con los mismos pasos del que se sella.

Sirve para probar que lo que corre cada semana funciona en cualquier semana, no para saber si el método es bueno: las reglas de hoy se eligieron después de
muchos de esos lunes. Dos diferencias con lo que de verdad se habría visto:

* la fecha de publicación de lo anterior a 2027 es un atraso supuesto, y los valores son los de hoy, con las correcciones que hizo después la fuente;
* el índice de precios lleva el nivel de hoy. Cada pronóstico es un cambio desde su último precio, así que el nivel no lo mueve.

Uso, desde ``python/``, para un lunes o para todos los de un tramo::

    python -m enso.cadenas.pronostico_repite CARPETA CARPETA_DE_SALIDA 2025-01-06
    python -m enso.cadenas.pronostico_repite CARPETA CARPETA_DE_SALIDA 2025-01-06 2026-12-28

Deja un archivo por lunes, ``repite-AAAA-MM-DD.json``, con lo que respondió cada pregunta y, en ``calla``, por qué falta alguna. Un lunes en que se habría negado también
deja el suyo, con el motivo. Termina con 0 si en todos respondió alguna pregunta y 4 si alguno se habría negado. Lo que ese lunes seguía en la pantalla desde el
anterior no sale aquí.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Iterator

from .pronostico_banco import Corrida, lunes_entre
from .pronostico_cuestiones import corrida, responden, tabla
from .pronostico_panel import Tabla, Uso
from .pronostico_publica import examenes, prueba_de, reglas_de
from .pronostico_sello import DE_AQUI, REGLAS, SE_NIEGA, Semana, nombres_de, por_grupo, responde


def hasta(c: Corrida, lunes: date) -> Corrida:
    """La corrida como estaba ese lunes. Cada pronóstico y cada ancho salen solo de lo anterior, así que cortar una larga es lo mismo que correr una corta."""
    n = c.origenes.index(lunes) + 1
    return c._replace(origenes=c.origenes[:n], cuantiles=c.cuantiles[:, :n], referencia=c.referencia[:n], fallas=[f for f in c.fallas if f.origen <= lunes])


def _ese_lunes(t: Tabla, grupo: str, c: Corrida, lunes: date) -> Semana:
    return responde(t, grupo, responden(t, hasta(c, lunes), grupo, reglas_de(prueba_de(grupo, lunes))))


def _un_lunes(tablas: dict[str, Tabla], largas: dict[str, Corrida], lunes: date) -> dict:
    calla: dict[str, str] = {}
    semanas = por_grupo(largas, lambda g: _ese_lunes(tablas[g], g, largas[g], lunes), calla, DE_AQUI).values()
    calla.update({que: motivo for s in semanas for que, motivo in s.calla.items()})
    if not semanas:
        return {"lunes": lunes.isoformat(), "motivo": f"ninguna pregunta puede responder: {calla}"}
    return {"lunes": lunes.isoformat(), "calla": calla, "respuestas": [r for s in semanas for r in s.respuestas],
            "pantalla": {"pronosticos": [p for s in semanas for p in s.pantalla], "examen": examenes(lunes)}}


def _nombres(grupo: str, lunes: list[date]) -> list[str]:
    return [*dict.fromkeys(n for x in lunes for n in nombres_de(grupo, x))]


def repite(carpeta: Path, lunes: list[date], procesos: int = 4) -> Iterator[dict]:
    """Uno por lunes, en orden. Los modelos corren una sola vez para todos."""
    tablas = {g: tabla(carpeta, g, Uso.PUBLICAR) for g in REGLAS}
    largas = {g: corrida(t, g, lunes[0], lunes[-1], _nombres(g, lunes), procesos) for g, t in tablas.items()}
    yield from (_un_lunes(tablas, largas, x) for x in lunes)


def main(argv: list[str]) -> int:
    if len(argv) not in (3, 4):
        print(__doc__)
        return 2
    salida, niegan, lunes = Path(argv[1]), 0, lunes_entre(date.fromisoformat(argv[2]), date.fromisoformat(argv[-1]))
    if not lunes:
        print(f"::error::no hay ningún lunes del {argv[2]} al {argv[-1]}")
        return 2
    salida.mkdir(parents=True, exist_ok=True)
    for dice in repite(Path(argv[0]), lunes):
        (salida / f"repite-{dice['lunes']}.json").write_text(json.dumps(dice, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        niegan += "motivo" in dice
        for que, motivo in ({"todo": dice["motivo"]} if "motivo" in dice else dice["calla"]).items():
            print(f"{dice['lunes']}: se habría callado {que}. {motivo}")
    print(f"{len(lunes)} lunes repetidos; en {niegan} se habría negado")
    return SE_NIEGA if niegan else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
