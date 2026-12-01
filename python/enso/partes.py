"""Archivos del sitio que crecen cada día, publicados en partes de tamaño acotado.

Cloudflare Pages no sirve un archivo de más de 25 MiB (https://developers.cloudflare.com/pages/platform/limits/):
un despliegue con uno así falla entero y el sitio se queda con la publicación anterior. El histórico de noticias
(``news/items.jsonl``) crecía unos 0,5 MiB por día y el 30 de noviembre de 2026 pesaba 20,6 MiB; sus CSV
(``news/items.csv``, ``news/eventos-noticias.csv``) crecen a la mitad de ese ritmo.

Cada uno se publica como una lista de partes consecutivas (``news/partes/items-001.jsonl``, …) y un índice,
``news/partes.json``, con el tamaño, el número de líneas y el sha256 de cada parte. Es la forma de un registro
segmentado (Kafka, los archivos por periodo de GDELT o NOAA): una parte se cierra cuando la línea siguiente la
haría pasar de ``BUDGET``; la última es la única que crece. El corte es voraz sobre líneas en orden, así que en un
archivo de solo anexar las partes cerradas no cambian de una corrida a otra (mismo contenido, mismo sha256).

Un CSV repite su encabezado en cada parte: cada una se abre sola en una planilla.

Leer la publicación anterior (``observatory.PreviousPublication``) vuelve a unir las partes y comprueba cada una
con el índice; si falta una o no coincide, el archivo entero se da por no leído («unreachable»), nunca por un
histórico más corto. Sin índice (una publicación de antes de las partes) se lee el archivo entero de siempre.
"""

from __future__ import annotations

import csv
import hashlib
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

#: Índice de las partes, junto a los archivos que reemplaza.
INDEX = "news/partes.json"
SCHEMA = "enso-partes/1"
#: Tamaño máximo de una parte: 10 MiB deja 15 MiB de margen bajo el límite de 25 MiB aunque un día traiga diez
#: veces las notas de un día normal (un Niño costero), y a lo más unas pocas partes que bajar por corrida.
BUDGET = 10 * 2**20
#: El límite por archivo de Cloudflare Pages y el umbral desde el que se avisa de cualquier archivo publicado.
LIMIT = 25 * 2**20
WARN = 20 * 2**20
#: Los archivos que se publican en partes: nombre lógico → (prefijo de las partes, ¿tiene encabezado?).
SEGMENTED = {
    "news/items.jsonl": ("news/partes/items", False),
    "news/items.csv": ("news/partes/items", True),
    "news/eventos-noticias.csv": ("news/partes/eventos-noticias", True),
}


@dataclass(frozen=True)
class Part:
    path: str
    text: str

    def entry(self) -> dict:
        data = self.text.encode("utf-8")
        return {"path": self.path, "bytes": len(data), "lines": self.text.count("\n"),
                "sha256": hashlib.sha256(data).hexdigest()}


def split(name: str, text: str, budget: Optional[int] = None) -> list[Part]:
    """Las partes de ``text`` (el contenido de ``name``, uno de ``SEGMENTED``), cortadas entre líneas.

    Una línea más larga que ``budget`` va sola en su parte (no se corta una nota por la mitad)."""
    budget = budget or BUDGET
    prefix, header = SEGMENTED[name]
    ext = name.rsplit(".", 1)[1]
    lines = _records(text) if ext == "csv" else _lines(text)
    head = lines.pop(0) if header and lines else ""
    size_head = len(head.encode("utf-8"))
    chunks: list[list[str]] = [[]]
    size = size_head
    for line in lines:
        n = len(line.encode("utf-8"))
        if chunks[-1] and size + n > budget:
            chunks.append([])
            size = size_head
        chunks[-1].append(line)
        size += n
    return [Part(f"{prefix}-{i:03d}.{ext}", head + "".join(c)) for i, c in enumerate(chunks, 1)]


def _lines(text: str) -> list[str]:
    """Las líneas de un JSON Lines, cortadas solo en «\\n» (``str.splitlines`` corta también en U+2028, U+0085 y
    otros que ``json.dumps(ensure_ascii=False)`` deja sin escapar dentro de un título)."""
    out = [line + "\n" for line in text.split("\n")]
    out[-1] = out[-1][:-1]
    return [x for x in out if x]


def _records(text: str) -> list[str]:
    """Los registros de un CSV escrito con ``csv.writer(lineterminator="\\n")``, cada uno con su fin de línea: un
    campo entre comillas con un salto de línea adentro no se parte. Si el texto no vuelve a escribirse igual (otro
    dialecto), se rechaza: es mejor no publicar que publicar registros cortados."""
    rows = list(csv.reader(io.StringIO(text, newline="")))
    out = []
    for row in rows:
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerow(row)
        out.append(buf.getvalue())
    if "".join(out) != text:
        raise ValueError("el CSV no está en el dialecto de csv.writer(lineterminator='\\n'): no se divide")
    return out


def write(out: Path, contents: dict[str, str], extra: Optional[dict] = None) -> dict:
    """Escribe las partes de cada archivo de ``contents`` (nombre lógico → texto) bajo ``out`` y devuelve el índice
    (que el llamador escribe con su ``publicationId`` en ``INDEX``)."""
    files = {}
    for name, text in contents.items():
        parts = split(name, text)
        for p in parts:
            dest = out / p.path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(p.text, encoding="utf-8")
        files[name] = {"parts": [p.entry() for p in parts], "budget": BUDGET, "bytes": len(text.encode("utf-8"))}
    return {"partsSchema": SCHEMA, "files": files, **(extra or {})}


def join(index: dict, name: str, fetch: Callable[[str], Optional[bytes]]) -> tuple[Optional[str], str]:
    """El contenido de ``name`` reunido desde sus partes, y por qué no se pudo («» si se pudo).

    ``fetch(path)`` devuelve los bytes de una parte o ``None``. Cada parte se compara con el índice (tamaño y
    sha256): una parte servida por una caché vieja o cortada no se mezcla con las demás."""
    entry = (index.get("files") or {}).get(name)
    parts = entry.get("parts") if isinstance(entry, dict) else None
    if not isinstance(parts, list) or not parts:
        return None, f"el índice {INDEX} no lista {name}"
    _, header = SEGMENTED.get(name, ("", False))
    texts = []
    for i, p in enumerate(parts):
        text, why = _part(p, fetch(p.get("path", "")), header and i > 0)
        if text is None:
            return None, why
        texts.append(text)
    return "".join(texts), ""


def _part(p: dict, body: Optional[bytes], drop_header: bool) -> tuple[Optional[str], str]:
    """El texto de una parte si coincide con su entrada del índice (tamaño y sha256), sin el encabezado repetido."""
    if body is None:
        return None, f"no se pudo leer la parte {p.get('path')}"
    if len(body) != p.get("bytes") or hashlib.sha256(body).hexdigest() != p.get("sha256"):
        return None, (f"la parte {p.get('path')} no coincide con el índice ({len(body)} bytes, se esperaban "
                      f"{p.get('bytes')}): una caché vieja o un despliegue a medias")
    text = body.decode("utf-8")
    return (text.partition("\n")[2] if drop_header else text), ""


def oversized(root: Path, warn: int = WARN) -> list[tuple[str, int]]:
    """Los archivos bajo ``root`` de ``warn`` bytes o más (ruta relativa, tamaño), del más grande al más chico."""
    big = [(str(p.relative_to(root)), p.stat().st_size) for p in root.rglob("*") if p.is_file()]
    return sorted(((r, s) for r, s in big if s >= warn), key=lambda x: -x[1])


def main(argv: Optional[list] = None) -> int:
    """``python -m enso.partes <directorio data/> <nombre>``: escribe en la salida el archivo reunido (p. ej. de una
    publicación local, o de una copia del sitio). Sale con 1 si falta una parte o no coincide con el índice."""
    import json
    import sys

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or args[1] not in SEGMENTED:
        print(f"uso: python -m enso.partes <data/> <{'|'.join(SEGMENTED)}>", file=sys.stderr)
        return 2
    root = Path(args[0])
    index = json.loads((root / INDEX).read_text(encoding="utf-8"))
    text, why = join(index, args[1], lambda p: (root / p).read_bytes() if (root / p).is_file() else None)
    if text is None:
        print(why, file=sys.stderr)
        return 1
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
