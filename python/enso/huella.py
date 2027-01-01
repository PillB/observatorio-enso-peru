"""Huellas de lo que dice un archivo, para cuando lo que importa es el contenido y no sus bytes.

Un SHA-256 del archivo prueba que nadie lo tocó: es lo que hace falta para una descarga, una copia o el kit del recolector. Para
saber si *cambió algo que importa* da falsas alarmas: un comentario corregido cambia el programa, y un ZIP vuelto a armar con la
fecha de hoy cambia aunque traiga los mismos datos. Cuál usar: AGENT.md, sección 3.
"""

from __future__ import annotations

import ast
import hashlib
import zipfile
from pathlib import Path
from typing import Any

_CON_DOCSTRING = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def _forma(x: Any) -> str:
    """El árbol del programa como texto, sin líneas ni columnas. Lo vacío se omite: así da lo mismo en Python 3.11 a 3.13, que
    agregan campos vacíos nuevos (``ast.dump`` no)."""
    if isinstance(x, ast.AST):
        campos = [(n, v) for n, v in ast.iter_fields(x) if v is not None and v != [] and n != "kind"]
        return f"{type(x).__name__}({','.join(f'{n}={_forma(v)}' for n, v in campos)})"
    return f"[{','.join(map(_forma, x))}]" if isinstance(x, list) else repr(x)


def _sin_docstrings(arbol: ast.AST) -> ast.AST:
    for n in ast.walk(arbol):
        if isinstance(n, _CON_DOCSTRING) and ast.get_docstring(n, clean=False) is not None:
            n.body = n.body[1:]
    return arbol


def de_programas(*rutas: str | Path) -> str:
    """Huella de lo que hacen unos programas: cambia con cualquier instrucción, número o texto que usen, y no con sus comentarios,
    docstrings ni espacios. Si un docstring se usa al correr (``__doc__``), ese programa no puede usar esta huella."""
    h = hashlib.sha256()
    for ruta in rutas:
        h.update(_forma(_sin_docstrings(ast.parse(Path(ruta).read_bytes()))).encode("utf-8"))
    return h.hexdigest()


def de_zip(ruta: str | Path) -> str:
    """Huella de los archivos que trae un ZIP: su nombre y su contenido, sin las fechas, el orden ni la compresión."""
    with zipfile.ZipFile(ruta) as z:
        dentro = sorted((i.filename, hashlib.sha256(z.read(i)).hexdigest()) for i in z.infolist() if not i.is_dir())
    return hashlib.sha256(repr(dentro).encode("utf-8")).hexdigest()
