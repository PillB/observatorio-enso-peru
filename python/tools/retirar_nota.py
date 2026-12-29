"""Retirar del sitio una nota de prensa a pedido de la persona que nombra (docs/operaciones.md, «Retirar una nota»).

Busca la nota por su enlace o su titular en el histórico, muestra todas las copias (la misma nota llega por el medio y por
Google Noticias, con otro enlace) y, con ``--escribir``, agrega sus claves a ``config/noticias-retiradas.json``. Lo que
muestra es para quien atiende el pedido: no lo copie en un commit, un PR ni un issue, que son públicos.

    python -m tools.retirar_nota --clave-nueva                          # una sola vez: crea la clave de la lista
    python -m tools.retirar_nota --buscar --historico items.jsonl.gz    # si la persona no dio el enlace: pregunta el nombre
    nota=$(cat)                                                         # pegue el enlace o el titular, Intro y Ctrl+D: dentro de
    python -m tools.retirar_nota "$nota" --historico items.jsonl.gz [--solo-enlace] [--escribir]    # la orden, la terminal lo ejecuta
    python -m tools.retirar_nota --revisar ../public/data               # ¿queda alguna retirada en lo publicado?

La clave se lee de la variable ``RETIRADAS_CLAVE`` y el nombre se pregunta: un argumento quedaría en el historial de la
consola."""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import secrets
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

from enso import retiradas as R
from enso.news import FEED_BY_ID, read_jsonl

#: Un titular que llevan notas de más días que esto es una plantilla («Clima en Ayacucho: …»): retirarlo se llevaría
#: notas que no tienen que ver.
TEMPLATE_DAYS = 7


def read_history(path: Path) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return read_jsonl(fh.read())


def _index(items: list[dict], keys: list) -> dict[str, list[int]]:
    """Por cada enlace o titular (``keys``), las entradas que lo llevan."""
    out = defaultdict(list)
    for text, n in ((k(i), n) for n, i in enumerate(items) for k in keys):
        if text:
            out[text].append(n)
    return out


def _days(items: list[dict], found: list[int]) -> int:
    return len({(items[n].get("published") or items[n].get("first_seen") or "")[:10] for n in found})


def _story(items: list[dict], found: list[int]) -> list[int]:
    """Las que comparten un enlace o un titular, si señala una sola nota; ninguna si es una portada, un mapa o una
    plantilla."""
    one = _days(items, found) <= TEMPLATE_DAYS and all(
        (FEED_BY_ID.get(items[n].get("feed")) or FEED_BY_ID["gnews-peru"]).link_is_id for n in found)
    return found if one else []


def copies(items: list[dict], wanted: str, only_link: bool = False) -> tuple[list[dict], list[str]]:
    """Las copias de la nota y los textos que las señalan. Sigue los enlaces y titulares que comparten: cuando salgan del
    histórico, una corrida posterior ya no podrá saber que otra copia es la misma nota."""
    items = [i for i in items if not R.official(i.get("feed"))]
    keys = [_link] if only_link else [_link, _title]
    where = _index(items, keys)
    todo = [R.link_text(wanted), R.title_text(wanted)]
    texts, found = set(), set()
    while todo:
        t = todo.pop()
        hits = [] if t in texts else _story(items, where.get(t, []))
        if hits:
            texts.add(t)
            found |= set(hits)
            todo += [k(items[n]) for n in hits for k in keys]
    return [items[n] for n in sorted(found)], sorted(texts)


def _link(item: dict) -> str:
    return R.link_text(item.get("link"))


def _title(item: dict) -> str:
    return R.title_text(item.get("title"))


def write(texts: list[str], secret: str, path: Path = R.PATH) -> int:
    doc = json.loads(path.read_text(encoding="utf-8"))
    check = R.digest(secret, R.CHECK_TEXT)
    if doc["claves"] and doc["comprobacion"] != check:
        raise SystemExit(f"{R.SECRET_ENV} no es la clave de esta lista: las notas ya retiradas volverían.")
    keys = sorted(set(doc["claves"]) | {R.digest(secret, t) for t in texts})
    added = len(keys) - len(doc["claves"])
    path.write_text(json.dumps({"schema": R.SCHEMA, "comprobacion": check, "claves": keys}, indent=1) + "\n", encoding="utf-8")
    return added


def leftovers(folder: Path, gone: R.Withdrawn) -> dict[str, int]:
    """Cuántas notas retiradas quedan en los archivos de noticias publicados; nunca dice cuáles."""
    out = {}
    for p in sorted([*folder.glob("news/partes/*"), *folder.glob("news/items.*")]):
        text = p.read_text(encoding="utf-8")
        n = text.count("\n") - gone.published(p.name, text).count("\n")
        out[p.relative_to(folder).as_posix()] = n
    for name in ("news/clusters.json", "geo/items.json"):
        if (folder / name).exists():
            doc = json.loads((folder / name).read_text(encoding="utf-8"))
            out[name] = int(gone.carried(name, doc) != doc)
    return out


def _secret() -> str:
    secret = os.environ.get(R.SECRET_ENV, "").strip()
    if len(secret) < R.MIN_SECRET:
        raise SystemExit(f"Ponga la clave en la variable {R.SECRET_ENV} (créela una vez con --clave-nueva).")
    return secret


def missing(folder: Path) -> list[str]:
    """Los archivos de noticias que faltan en una publicación bajada: sin ellos, «0 reapariciones» no diría nada."""
    whole = [] if any(folder.glob("news/partes/items-*")) else ["news/items.jsonl", "news/items.csv"]
    return [name for name in (*whole, "news/clusters.json", "geo/items.json") if not (folder / name).exists()]


def _check(folder: Path) -> int:
    gone = R.load(secret=_secret())
    if gone.blind:
        raise SystemExit(f"{R.SECRET_ENV} no es la clave de esta lista.")
    if not gone.keys:
        raise SystemExit(f"{R.PATH.name} no tiene claves en esta copia: no se revisó nada. Si ya se retiró alguna nota, ponga su copia al día "
                         "(git switch main && git pull).")
    absent = missing(folder)
    if absent:
        raise SystemExit(f"No se revisó nada: en {folder} falta {', '.join(absent)}. Bájelos en una carpeta nueva.")
    left = leftovers(folder, gone)
    bad = {k: n for k, n in left.items() if n}
    print(f"{len(left)} archivos revisados. " + (f"Quedan notas retiradas en: {bad}" if bad else "0 reapariciones."))
    return 1 if bad else 0


def _words(text: str) -> set[str]:
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return set(re.findall(r"\w+", plain.casefold()))


def mentions(items: list[dict], name: str) -> list[dict]:
    """Las notas de prensa que dicen todas las palabras de ``name`` en el titular o el resumen, sin mirar tildes."""
    wanted = _words(name)
    return [i for i in items if wanted and not R.official(i.get("feed"))
            and wanted <= _words(f"{i.get('title') or ''} {i.get('summary') or ''}")]


def _show(found: list[dict]) -> None:
    for i in found:
        print(f"- {(i.get('published') or '')[:10]} · {i.get('outlet')} · {i.get('title')}\n  {i.get('link')}")


def _search(args) -> int:
    found = mentions(read_history(args.historico), input("Nombre a buscar: "))
    _show(found)
    print(f"{len(found)} notas de prensa. Para cada una que se deba retirar: nota=$(cat), pegue su enlace, Intro y Ctrl+D, y repita la orden con \"$nota\".")
    return 0 if found else 1


def _find(args) -> int:
    found, texts = copies(read_history(args.historico), args.nota, args.solo_enlace)
    if not found:
        print("No se encontró en las notas de prensa del histórico. Si es un aviso oficial, esta lista no lo retira.")
        return 1
    _show(found)
    print(f"{len(found)} copias, {len(texts)} claves.")
    if not args.escribir:
        print("Revise que todas sean la misma nota. Para retirarlas, repita con --escribir.")
        return 0
    print(f"{write(texts, _secret())} claves nuevas en {R.PATH.name}. En el commit escriba solo «retirar una nota».")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("nota", nargs="?", help="enlace o titular exacto de la nota")
    ap.add_argument("--historico", type=Path, help="items.jsonl o items.jsonl.gz completo")
    ap.add_argument("--buscar", action="store_true", help="preguntar un nombre y mostrar las notas que lo dicen")
    ap.add_argument("--solo-enlace", action="store_true", help="no seguir ni guardar titulares")
    ap.add_argument("--escribir", action="store_true", help="agregar las claves a la lista")
    ap.add_argument("--clave-nueva", action="store_true", help="mostrar una clave nueva y salir")
    ap.add_argument("--revisar", type=Path, metavar="CARPETA", help="buscar retiradas en una publicación")
    args = ap.parse_args(argv)
    if args.clave_nueva:
        print(secrets.token_hex(32))
        return 0
    if args.revisar:
        return _check(args.revisar)
    if not args.historico or not (args.nota or args.buscar):
        ap.error("falta la nota (o --buscar) o --historico")
    return _search(args) if args.buscar else _find(args)


if __name__ == "__main__":
    sys.exit(main())
