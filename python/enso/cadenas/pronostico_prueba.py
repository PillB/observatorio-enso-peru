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
from . import pronostico_consumo as consumo
from .pronostico_bases import BASES, Modelo
from .pronostico_clasicos import CLASICOS
from .pronostico_cuestiones import ARCHIVOS, pregunta, tabla
from .pronostico_notas import media, ventaja
from .pronostico_panel import Tabla, Uso
from .pronostico_publica import ACIERTO
from .pronostico_rango import que_corrige

#: Los que pueden publicarse si ningún modelo gana, escritos antes de correrlos (docs/tablero/cadenas/pronostico.md, «Los rangos»).
CANDIDATOS = {"precio-mayor": ("reciente", f"ultimo-dia{banco.CORRIGE}", f"reciente{banco.CORRIGE}"), "ingreso": ("arima",)}
SIMPLES: dict[str, dict[str, Modelo]] = {"precio-mayor": {n: BASES[n] for n in ("ultimo-dia", "reciente")}, "ingreso": {"arima": CLASICOS["arima"]}}
#: Cuánto tiene que contener cada rango, en %: con todo junto, y el de 80 por alimento.
JUNTOS = {"en50": (43, 57), "en80": (75, 85), "en90": (85, 95)}
CADA_UNO = (70, 90)
#: Cuánta pérdida menos que el mejor simple pide un modelo.
MENOS = 0.05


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
    cada = {o[0].split(".")[1]: _cien(n.en80[k][:, i]) for i, o in enumerate(c.pregunta.objetivos)}
    dentro = [de <= v <= a for v, (de, a) in [*((juntos[r], JUNTOS[r]) for r in JUNTOS), *((v, CADA_UNO) for v in cada.values())]]
    return {"juntos": juntos, "cada": cada, "cumple": all(dentro)}


def elige(candidatos: Sequence[str], filas: Sequence[banco.Fila], medidos: dict[str, dict]) -> str:
    """El de menos pérdida entre los que cumplen. Si ninguno cumple, el de menos pérdida, que saldrá sin poder publicarse."""
    orden = [f.modelo for f in filas if f.modelo in candidatos]
    return next((m for m in orden if medidos[m]["cumple"]), orden[0])


def acierto(c: banco.Corrida, medido: dict) -> dict[str, dict]:
    """Por alimento, en la forma de la pantalla. Un simple no promete mejora: va en cero."""
    return {a: {"origenes": len(c.origenes), "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": v} for a, v in medido["cada"].items()}


def _de_un_grupo(carpeta: Path, intentos: Path, grupo: str) -> dict:
    t = tabla(carpeta, grupo, Uso.ELEGIR)
    c = prepara(corre(t, grupo, SIMPLES[grupo]), t, grupo)
    registro = banco.Registro(intentos, "Modelos", f"{grupo} de 5 alimentos, 1 a 4 semanas", "simples que podrían publicarse")
    filas, n = banco.resultados(c, t, banco.RIVAL[grupo], registro), banco.pon_notas(c, t)
    medidos = {m: rangos(c, n, m) for m in c.modelos}
    elegido = elige(CANDIDATOS[grupo], filas, medidos)
    print(f"{grupo}\n{banco.muestra(filas)}\nElegido: {elegido} {medidos[elegido]}\n")
    return {"modelo": elegido, "clase": "simple", "firma": None, "desde": c.origenes[0].isoformat(), "hasta": c.origenes[-1].isoformat(),
            "rangos": medidos[elegido], "acierto": acierto(c, medidos[elegido])}


def gana(f: banco.Fila, medido: dict) -> bool:
    """Lo escrito antes de la primera nota en ``pronostico-consumo.md``: 5 % menos pérdida que el mejor simple, sin el cero en el intervalo, y sus rangos cumplen."""
    return f.ventaja is not None and f.ventaja.valor >= MENOS and f.ventaja.li95 > 0 and medido["cumple"]


def _por_alimento(c: banco.Corrida, n: banco.Notas, modelo: str, rival: str) -> dict[str, dict]:
    """De cada alimento, cuánto le gana al rival, con su intervalo, y cuánto contuvo."""
    k, r, sale = c.modelos.index(modelo), c.modelos.index(rival), {}
    for i, (serie, _) in enumerate(c.pregunta.objetivos):
        v = ventaja(media(n.perdida[k][:, i], 1), media(n.perdida[r][:, i], 1))
        sale[serie.split(".")[1]] = {"origenes": len(c.origenes), **{d: round(100 * x, 1) for d, x in (("mejora", v.valor), ("li95", v.li95), ("ls95", v.ls95))},
                                     "cobertura80": _cien(n.en80[k][:, i])}
    return sale


def elige_en_el_puesto(t: Tabla, c: banco.Corrida, registro: banco.Registro) -> dict:
    """El modelo con menos pérdida entre los que ganan. Si ninguno gana, el mejor simple."""
    n = banco.pon_notas(c, t)
    simple = consumo.mejor_simple(c, n)
    filas, medidos = banco.resultados(c, t, simple, registro), {m: rangos(c, n, m) for m in c.modelos}
    elegido = next((f.modelo for f in filas if gana(f, medidos[f.modelo])), simple)
    print(f"{consumo.CONSUMO}\n{banco.muestra(filas)}\nElegido: {elegido} {medidos[elegido]}\n")
    suyo = acierto(c, medidos[elegido]) if elegido == simple else _por_alimento(c, n, elegido, simple)
    return {"modelo": elegido, "clase": "simple" if elegido == simple else "modelo", "firma": None, "desde": c.origenes[0].isoformat(),
            "hasta": c.origenes[-1].isoformat(), "rangos": medidos[elegido], "acierto": suyo}


def _del_puesto(carpeta: Path, intentos: Path) -> dict:
    t = consumo.tabla(carpeta, Uso.ELEGIR)
    return elige_en_el_puesto(t, consumo.corre(t, banco.origenes()), consumo.registro(intentos))


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    sale = {**{g: _de_un_grupo(Path(argv[0]), Path(argv[1]), g) for g in ARCHIVOS}, consumo.CONSUMO: _del_puesto(Path(argv[0]), Path(argv[1]))}
    ACIERTO.write_text(json.dumps(sale, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
