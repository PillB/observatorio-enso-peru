"""La prueba de los pronósticos con datos reales: corre los modelos en los lunes de 2022 y 2023, les pone nota y guarda cuánto acertó el elegido.

Cada nota queda en la carpeta de intentos por el solo hecho de verla. El examen final no se corre desde aquí: lo corre la validación.

Uso, desde ``python/``: los pronósticos simples que podrían publicarse::

    python -m enso.cadenas.pronostico_prueba CARPETA CARPETA_DE_INTENTOS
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
from .pronostico_rango import que_corrige

#: Los que pueden publicarse si ningún modelo gana, escritos antes de correrlos (docs/tablero/cadenas/pronostico.md, «Los rangos»).
CANDIDATOS = {"precio-mayor": ("reciente", f"ultimo-dia{banco.CORRIGE}", f"reciente{banco.CORRIGE}"), "ingreso": ("arima",)}
SIMPLES: dict[str, dict[str, Modelo]] = {"precio-mayor": {n: BASES[n] for n in ("ultimo-dia", "reciente")}, "ingreso": {"arima": CLASICOS["arima"]}}
#: Cuánto tiene que contener cada rango, en %: con todo junto, y el de 80 por alimento.
JUNTOS = {"en50": (43, 57), "en80": (75, 85), "en90": (85, 95)}
CADA_UNO = (70, 90)


def corre(t: Tabla, grupo: str, modelos: dict[str, Modelo], procesos: int = 4) -> banco.Corrida:
    return banco.repite(t, modelos, banco.origenes(), pregunta(grupo), procesos)


def prepara(c: banco.Corrida, t: Tabla, grupo: str) -> banco.Corrida:
    """Suple a los que callaron, suma los rangos que se corrigen solos y deja los lunes con nota."""
    c = banco.suple(c, banco.RIVAL[grupo])
    return banco.desde(banco.une(c, que_corrige(c, t)))


def _cien(x: np.ndarray) -> float:
    return round(100 * float(np.nanmean(x)), 1)


def rangos(c: banco.Corrida, n: banco.Notas, modelo: str) -> dict:
    """Cuánto de cada cien contuvo cada rango, y si cumple lo pedido."""
    k = c.modelos.index(modelo)
    juntos = {r: _cien(getattr(n, r)[k]) for r in JUNTOS}
    cada = {a: _cien(n.en80[k][:, i]) for i, a in enumerate(ALIMENTOS)}
    dentro = [de <= v <= a for v, (de, a) in [*((juntos[r], JUNTOS[r]) for r in JUNTOS), *((v, CADA_UNO) for v in cada.values())]]
    return {"juntos": juntos, "cada": cada, "cumple": all(dentro)}


def elige(candidatos: Sequence[str], filas: Sequence[banco.Fila], medidos: dict[str, dict]) -> str:
    """El de menos pérdida entre los que cumplen. Si ninguno cumple, el de menos pérdida, que saldrá sin poder publicarse."""
    orden = [f.modelo for f in filas if f.modelo in candidatos]
    return next((m for m in orden if medidos[m]["cumple"]), orden[0])


def acierto(c: banco.Corrida, medido: dict) -> dict[str, dict]:
    """Por alimento, en la forma de la pantalla. Un simple no promete mejora: va en cero."""
    return {a: {"origenes": len(c.origenes), "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": v} for a, v in medido["cada"].items()}


def muestra(filas: Sequence[banco.Fila]) -> str:
    """Una línea por modelo, del mejor al peor."""
    def ventaja(f: banco.Fila) -> str:
        return "el rival" if f.ventaja is None else f"{100 * f.ventaja.valor:+.1f} % [{100 * f.ventaja.li95:+.1f}, {100 * f.ventaja.ls95:+.1f}]"

    return "\n".join(f"{f.modelo:22s} {f.perdida:.5f}  {ventaja(f):26s} en 50/80/90: {f.en50:.3f} {f.en80:.3f} {f.en90:.3f}  fallas {f.fallas}" for f in filas)


def _de_un_grupo(carpeta: Path, intentos: Path, grupo: str) -> dict:
    t = tabla(carpeta, grupo, Uso.ELEGIR)
    c = prepara(corre(t, grupo, SIMPLES[grupo]), t, grupo)
    registro = banco.Registro(intentos, "Modelos", f"{grupo} de 5 alimentos, 1 a 4 semanas", "simples que podrían publicarse")
    filas, n = banco.resultados(c, t, banco.RIVAL[grupo], registro), banco.pon_notas(c, t)
    medidos = {m: rangos(c, n, m) for m in c.modelos}
    elegido = elige(CANDIDATOS[grupo], filas, medidos)
    print(f"{grupo}\n{muestra(filas)}\nElegido: {elegido} {medidos[elegido]}\n")
    return {"modelo": elegido, "clase": "simple", "firma": None, "desde": c.origenes[0].isoformat(), "hasta": c.origenes[-1].isoformat(),
            "rangos": medidos[elegido], "acierto": acierto(c, medidos[elegido])}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    sale = {g: _de_un_grupo(Path(argv[0]), Path(argv[1]), g) for g in ARCHIVOS}
    ACIERTO.write_text(json.dumps(sale, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
