"""La prueba de los pronósticos con datos reales: corre los modelos en los lunes de 2022 y 2023, les pone nota y guarda cuánto acertó el elegido.

Cada nota va a ``intentos.csv`` por el solo hecho de verla. El examen final no se corre desde aquí: lo corre la validación.

Uso, desde ``python/``: las reglas simples, con sus rangos crudos y corregidos::

    python -m enso.cadenas.pronostico_prueba CARPETA intentos.csv
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Sequence

import numpy as np

from . import pronostico_banco as banco
from .documento import ALIMENTOS
from .pronostico_bases import BASES, Modelo
from .pronostico_clasicos import CLASICOS
from .pronostico_panel import Tabla, Uso
from .pronostico_publica import ACIERTO, ARCHIVOS, pregunta, tabla
from .pronostico_rango import con_ancho

SIMPLES: dict[str, Modelo] = {**BASES, **CLASICOS}
CUATRO = ("ultimo", "estacional", "ets", "arima")


def corre(t: Tabla, grupo: str, modelos: dict[str, Modelo], procesos: int = 4) -> banco.Corrida:
    return banco.repite(t, modelos, banco.origenes(), pregunta(grupo), procesos)


def prepara(c: banco.Corrida, t: Tabla, grupo: str) -> banco.Corrida:
    """Suple a los que callaron, suma los rangos corregidos y deja los lunes con nota."""
    c = banco.suple(c, banco.RIVAL[grupo])
    return banco.desde(banco.une(c, con_ancho(c, t)))


def acierto(c: banco.Corrida, t: Tabla, modelo: str) -> dict[str, dict]:
    """Por alimento, cuántas veces de cada cien lo que pasó cayó en el rango de 80 %. Un simple no promete mejora: va en cero."""
    dentro = banco.pon_notas(c, t).en80[c.modelos.index(modelo)]
    return {a: {"origenes": len(c.origenes), "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": round(100 * float(np.nanmean(dentro[:, k])), 1)}
            for k, a in enumerate(ALIMENTOS)}


def muestra(filas: Sequence[banco.Fila]) -> str:
    """Una línea por modelo, del mejor al peor."""
    def ventaja(f: banco.Fila) -> str:
        return "el rival" if f.ventaja is None else f"{100 * f.ventaja.valor:+.1f} % [{100 * f.ventaja.li95:+.1f}, {100 * f.ventaja.ls95:+.1f}]"

    return "\n".join(f"{f.modelo:22s} {f.perdida:.5f}  {ventaja(f):26s} en 50/80/90: {f.en50:.3f} {f.en80:.3f} {f.en90:.3f}  fallas {f.fallas}" for f in filas)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    sale = {}
    for grupo in ARCHIVOS:
        t = tabla(Path(argv[0]), grupo, Uso.ELEGIR)
        c = prepara(banco.promedia(corre(t, grupo, SIMPLES), "promedio-4", CUATRO), t, grupo)
        registro = banco.Registro(Path(argv[1]), "Modelos", f"{grupo} de 5 alimentos, 1 a 4 semanas", "reglas simples, rango crudo y corregido")
        filas = banco.resultados(c, t, banco.RIVAL[grupo], registro)
        elegido = next(f.modelo for f in filas if f.modelo.endswith("+ancho") and f.modelo.removesuffix("+ancho") in SIMPLES)
        sale[grupo] = {"modelo": elegido, "clase": "simple", "firma": None, "desde": c.origenes[0].isoformat(), "hasta": c.origenes[-1].isoformat(), "acierto": acierto(c, t, elegido)}
        print(f"{grupo}\n{muestra(filas)}\n")
    ACIERTO.write_text(json.dumps(sale, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
