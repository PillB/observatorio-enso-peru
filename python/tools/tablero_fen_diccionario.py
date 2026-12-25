"""Diccionario de los datos sobre El Niño del 24 de diciembre de 2026: comprueba que describe las tablas y arma sus cuadros.

Lee ``data/tablero/fen-2026-12-24/diccionario/``: ``fuentes.csv`` (quién publica, cada cuánto y qué tablas salen de ahí) y
``columnas.csv`` (qué significa cada columna). Lo que ya dice ``tablas.json`` de cada tabla no se repite. Los cuadros por
entidad y por frecuencia de ``docs/tablero/diccionario-fen-2026-12.md`` salen de ``fuentes.csv``. No consulta ninguna fuente.

Uso:
    python -m tools.tablero_fen_diccionario            # escribe los cuadros del documento
    python -m tools.tablero_fen_diccionario --check    # no escribe; 0 todo coincide · 1 hay diferencias
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from itertools import islice
from pathlib import Path
from typing import Iterable, Optional

from .tablero_fen import BASE

RAIZ = BASE.parents[2]
DOC = RAIZ / "docs" / "tablero" / "diccionario-fen-2026-12.md"
FRECUENCIAS = ("continua", "cada hora", "varias al día", "diaria", "cada 5 días", "semanal", "quincenal", "mensual",
               "trimestral", "semestral", "anual", "por evento", "sin fecha fija", "única", "sin confirmar")
ACCESOS = ("directo", "navegador en el Perú", "por prensa", "sin probar", "sin permiso", "sin acceso")
_DIA = r"\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])"
_HORA = r"([01]\d|2[0-3]):[0-5]\d"
TIPOS = {
    "texto": r".*\S.*", "código": r"\S+", "categoría": r".*\S.*", "enlace": r"https?://\S+( \| https?://\S+)*",
    "entero": r"-?\d+", "decimal": r"-?\d+(\.\d+)?", "sí/no": r"sí|si|no", "mes": r"\d{4}-(0[1-9]|1[0-2])", "fecha": _DIA,
    "fecha o mes": rf"\d{{4}}-(0[1-9]|1[0-2])|{_DIA}", "fecha y hora": f"{_DIA} {_HORA}", "hora": _HORA,
}
Filas = list[dict[str, str]]


def lee(ruta: Path) -> tuple[list[str], Filas]:
    """Cabecera y filas. Una fila con más o menos celdas que la cabecera es un archivo roto, no un vacío."""
    with ruta.open(encoding="utf-8", newline="") as f:
        cabecera, *cuerpo = csv.reader(f)
    for n, fila in enumerate(cuerpo, 1):
        if len(fila) != len(cabecera):
            raise ValueError(f"{ruta.name}, fila {n}: {len(fila)} celdas y la cabecera tiene {len(cabecera)}")
    return cabecera, [dict(zip(cabecera, fila)) for fila in cuerpo]


def lista(celda: str) -> list[str]:
    return [x for x in celda.split(";") if x]


def _problemas_fuente(f: dict[str, str], tablas: set[str]) -> list[str]:
    out = [f"{f['id']}: {campo} «{f[campo]}» no está en la lista"
           for campo, valores in (("frecuencia", FRECUENCIAS), ("acceso_24dic", ACCESOS)) if f[campo] not in valores]
    return out + [f"{f['id']}: nombra la tabla «{t}», que no existe" for t in lista(f["tablas"]) if t not in tablas]


def problemas_fuentes(fuentes: Filas, ids: Iterable[str]) -> list[str]:
    tablas = set(ids)
    out = [f"fuente repetida: {k}" for k, n in Counter(f["id"] for f in fuentes).items() if n > 1]
    for f in fuentes:
        out += _problemas_fuente(f, tablas)
    con_fuente = {t for f in fuentes for t in lista(f["tablas"])}
    # ``fuentes`` es la lista de fuentes evaluadas: no sale de ninguna.
    return out + [f"{t}: ninguna fuente dice que sale de ella" for t in sorted(tablas - con_fuente - {"fuentes"})]


def _fuera_de_tipo(col: dict[str, str], llenos: list[str]) -> list[str]:
    malos = (v for v in llenos if not re.fullmatch(TIPOS[col["tipo"]], v, re.S))
    return [f"{col['columna']}: «{v}» no es {col['tipo']}" for v in islice(malos, 1)]


def _sin_describir(col: dict[str, str], llenos: list[str]) -> list[str]:
    nuevos = sorted(set(llenos) - set(lista(col["valores"]))) if col["tipo"] == "categoría" else []
    return [f"{col['columna']}: valor sin describir «{v}»" for v in nuevos]


def problemas_columna(col: dict[str, str], valores: list[str]) -> list[str]:
    if col["tipo"] not in TIPOS or col["admite_vacio"] not in ("sí", "no") or not col["descripcion"]:
        return [f"{col['columna']}: falta el tipo, si admite vacío o la descripción"]
    llenos = [v for v in valores if v]
    vacias = col["admite_vacio"] == "no" and len(llenos) < len(valores)
    return (_fuera_de_tipo(col, llenos) + _sin_describir(col, llenos)
            + ([f"{col['columna']}: tiene celdas vacías"] if vacias else []))


def problemas_tabla(nombre: str, columnas: Filas, cabecera: list[str], filas: Filas) -> list[str]:
    suyas = [c for c in columnas if c["tabla"] == nombre]
    dichas = [c["columna"] for c in suyas]
    if dichas != cabecera:
        return [f"{nombre}: la tabla trae {', '.join(cabecera)}; el diccionario dice {', '.join(dichas) or 'nada'}"]
    return [f"{nombre}: {p}" for c in suyas for p in problemas_columna(c, [f[c["columna"]] for f in filas])]


def problemas() -> list[str]:
    tablas = [t["id"] for t in json.loads((BASE / "tablas.json").read_text(encoding="utf-8"))["tablas"]]
    _, fuentes = lee(BASE / "diccionario" / "fuentes.csv")
    _, columnas = lee(BASE / "diccionario" / "columnas.csv")
    sueltas = sorted({c["tabla"] for c in columnas} - set(tablas))
    out = problemas_fuentes(fuentes, tablas) + [f"{t}: tiene columnas descritas y no existe" for t in sueltas]
    for t in tablas:
        out += problemas_tabla(t, columnas, *lee(BASE / "tablas" / f"{t}.csv"))
    return out


def _cuadro(cabecera: list[str], filas: Iterable[Iterable[object]]) -> str:
    return "\n".join("| " + " | ".join(str(x).replace("|", "\\|") for x in f) + " |"
                     for f in [cabecera, ["---"] * len(cabecera), *filas])


def _producto(f: dict[str, str]) -> str:
    return f"[{f['producto']}]({f['url']})" if f["url"] else f["producto"]


def _codigos(celda: str) -> str:
    return ", ".join(f"`{x}`" for x in lista(celda)) or "—"


def _fila_entidad(f: dict[str, str]) -> list[str]:
    return [f["entidad"], _producto(f), f["frecuencia"], f["acceso_24dic"], _codigos(f["tablas"]), _codigos(f["lector"])]


def _fila_frecuencia(frecuencia: str, fuentes: Filas) -> list[object]:
    return [frecuencia, len(fuentes), sum(bool(f["tablas"]) for f in fuentes),
            "; ".join(f"{f['entidad']}: {f['producto']}" for f in fuentes)]


def cuadros(fuentes: Filas) -> dict[str, str]:
    por_entidad = sorted(fuentes, key=lambda f: (f["entidad"].casefold(), FRECUENCIAS.index(f["frecuencia"])))
    grupos = {fr: [f for f in fuentes if f["frecuencia"] == fr] for fr in FRECUENCIAS}
    return {
        "entidad": _cuadro(["Entidad", "Fuente", "Frecuencia", "Acceso el 24 dic", "Tablas", "Lector"],
                           map(_fila_entidad, por_entidad)),
        "frecuencia": _cuadro(["Frecuencia", "Fuentes", "Con tablas", "Cuáles"],
                              (_fila_frecuencia(fr, fs) for fr, fs in grupos.items() if fs)),
    }


def con_cuadros(texto: str, fuentes: Filas) -> str:
    for nombre, contenido in cuadros(fuentes).items():
        abre, cierra = f"<!-- generado: {nombre} -->", f"<!-- fin: {nombre} -->"
        antes, _, resto = texto.partition(abre)
        _, marca, despues = resto.partition(cierra)
        if not marca:
            raise ValueError(f"{DOC.name}: falta el bloque «{nombre}»")
        texto = f"{antes}{abre}\n{contenido}\n{cierra}{despues}"
    return texto


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="no escribe: comprueba el diccionario y sus cuadros")
    args = ap.parse_args(argv)
    out = problemas()
    if not out:
        actual = DOC.read_text(encoding="utf-8")
        nuevo = con_cuadros(actual, lee(BASE / "diccionario" / "fuentes.csv")[1])
        if not args.check:
            DOC.write_text(nuevo, encoding="utf-8")
        elif nuevo != actual:
            out = [f"{DOC.name}: cuadros viejos. Corra «python -m tools.tablero_fen_diccionario» y suba el cambio."]
    for p in out:
        print(p, file=sys.stderr)
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
