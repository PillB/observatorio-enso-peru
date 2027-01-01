"""Comprueba los enlaces de la página de umbrales de los expertos: que cada uno abra el reporte y que el reporte diga lo que la página dice que dice.

``tools.check_links`` dice si un enlace responde. Aquí eso no basta: un PDF reemplazado por otro con la misma dirección responde bien y deja a la
página citando una cifra que ya no está. Lee ``docs/tablero/auditoria/umbrales/fuentes.json`` (los enlaces) y ``que-dice.json`` (qué debe decir cada uno).

* ``ok``: abre, es del tipo que promete su dirección y dice lo que debe;
* ``cambio``: abre, pero ya no dice lo que la página afirma, o ya no se puede leer (se corrige ``que-dice.json`` o el enlace);
* ``otro-tipo``: la dirección termina en .pdf, .xlsx o .csv y llegó otra cosa (casi siempre una página de aviso con HTTP 200);
* ``roto`` y ``soft-404``: como en ``check_links``;
* ``bloqueo``, ``5xx``, ``sin-respuesta``: no se sabe. Los PDF del INDECI no abren desde fuera del Perú.

Uso::

    python -m tools.umbrales_enlaces [--only clave ...] [--json salida.json]

Sale con 0 si nada falla, 1 si algo está roto o cambió, 2 si no respondió ninguno.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from enso.fetch import UA, ssl_context  # noqa: E402
from tools.check_links import _TAG_RE, judge  # noqa: E402

DIR = Path(__file__).resolve().parents[2] / "docs" / "tablero" / "auditoria" / "umbrales"
MALOS = ("roto", "soft-404", "cambio", "otro-tipo")
#: Con esto alcanza para el reporte más grande (6 MB); el archivo del SINADEF pesa 576 MB y de él solo se mira que abra.
TOPE = 40_000_000
TOPE_CSV = 200_000
FIRMAS = {".pdf": b"%PDF", ".xlsx": b"PK\x03\x04"}


def _extension(url: str) -> str:
    m = re.search(r"\.(pdf|xlsx|csv)$", httpx.URL(url).path, re.I)
    return m.group(0).lower() if m else ""


_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _compartidos(z: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    return ["".join(t.text or "" for t in si.iter(f"{_NS}t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]


def _celda(c: ET.Element, comunes: list[str]) -> str:
    v = c.findtext(f"{_NS}v") or ""
    return comunes[int(v)] if v and c.get("t") == "s" else v


def _hojas(cuerpo: bytes) -> str:
    """El texto de un Excel, celda por celda, sin instalar nada: basta para buscar una cifra."""
    with zipfile.ZipFile(io.BytesIO(cuerpo)) as z:
        comunes, hojas = _compartidos(z), sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))
        celdas = [_celda(c, comunes) for n in hojas for c in ET.fromstring(z.read(n)).iter(f"{_NS}c")]
    return " ".join(c for c in celdas if c)


def _pdf(cuerpo: bytes) -> str:
    from pypdf import PdfReader

    return " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(cuerpo)).pages)


def texto(url: str, cuerpo: bytes) -> str:
    ext = _extension(url)
    crudo = _pdf(cuerpo) if ext == ".pdf" or cuerpo[:4] == b"%PDF" else _hojas(cuerpo) if ext == ".xlsx" else _TAG_RE.sub(" ", cuerpo.decode("utf-8", "replace"))
    return re.sub(r"\s+", " ", crudo)


def _abre(url: str, estado, cuerpo: bytes, error: str, cabeceras) -> tuple[str, str]:
    """Si responde y si llegó lo que promete la dirección."""
    ext = _extension(url)
    firma = FIRMAS.get(ext)
    if estado in (200, 206) and firma and cuerpo.startswith(firma):
        return "ok", f"HTTP {estado}"
    veredicto = judge(url, estado, cuerpo, error, cabeceras)
    es_pagina = ext == ".csv" and cuerpo.lstrip()[:1] == b"<"
    if veredicto[0] == "ok" and (firma or es_pagina):
        return "otro-tipo", f"se esperaba un {ext} y llegó: {cuerpo[:60]!r}"
    return veredicto


def _dice(url: str, cuerpo: bytes, busca: tuple[str, ...]) -> tuple[str, str]:
    try:
        dice = texto(url, cuerpo)
    except Exception as exc:  # noqa: BLE001  un PDF cortado falla de muchas formas; todas quieren decir que no se puede leer
        return "cambio", f"abre pero no se puede leer ({type(exc).__name__}: {str(exc)[:80]})"
    falta = [b for b in busca if not re.search(b, dice, re.I)]
    return ("cambio", f"ya no dice {' ni '.join(falta)}") if falta else ("ok", f"dice lo que debe ({len(busca)})")


def revisa(url: str, estado, cuerpo: bytes, error: str = "", cabeceras=None, busca: tuple[str, ...] = ()) -> tuple[str, str]:
    """(veredicto, detalle) de una respuesta. ``busca``: lo que el reporte debe decir."""
    veredicto = _abre(url, estado, cuerpo, error, cabeceras)
    return _dice(url, cuerpo, busca) if veredicto[0] == "ok" and busca else veredicto


def pide(cliente: httpx.Client, url: str, busca: tuple[str, ...] = ()) -> tuple[str, str]:
    tope = TOPE_CSV if _extension(url) == ".csv" else TOPE
    try:
        with cliente.stream("GET", url.split("#")[0]) as r:
            cuerpo = b""
            for parte in r.iter_bytes():
                cuerpo += parte
                if len(cuerpo) >= tope:
                    break
            return revisa(url, r.status_code, cuerpo, cabeceras=r.headers, busca=busca)
    except httpx.HTTPError as exc:
        return revisa(url, None, b"", f"{type(exc).__name__}: {exc}")


def lista(dir_: Path = DIR) -> dict[str, dict]:
    """Clave del enlace → {url, busca, fichas}. Una ficha de ``que-dice.json`` que no usa su enlace es un error nuestro."""
    f = json.loads((dir_ / "fuentes.json").read_text(encoding="utf-8"))
    d = json.loads((dir_ / "que-dice.json").read_text(encoding="utf-8"))["fichas"]
    out = {k: {"url": e["url"], "busca": [], "fichas": [i for i, ks in f["fichas"].items() if k in ks]} for k, e in f["enlaces"].items()}
    for ficha, x in d.items():
        if "enlace" in x:
            if ficha not in out[x["enlace"]]["fichas"]:
                raise ValueError(f"que-dice.json: «{ficha}» dice lo que trae «{x['enlace']}», pero esa ficha no lo enlaza")
            out[x["enlace"]]["busca"] += x["busca"]
    return out


def corre(enlaces: dict[str, dict], cliente: httpx.Client, hilos: int = 10) -> dict[str, dict]:
    with ThreadPoolExecutor(hilos) as pool:
        v = pool.map(lambda e: pide(cliente, e["url"], tuple(e["busca"])), enlaces.values())
        return {k: {**e, "veredicto": a, "detalle": b} for (k, e), (a, b) in zip(enlaces.items(), v)}


def informa(res: dict[str, dict]) -> int:
    """Escribe como ``check_links``: el paso de ``probe-sources.yml`` que cierra el issue lee «ROTO  dirección:» y «NO SE SABE  dirección:»."""
    malos = {k: r for k, r in res.items() if r["veredicto"] in MALOS}
    nose = {k: r for k, r in res.items() if r["veredicto"] not in (*MALOS, "ok")}
    for k, r in malos.items():
        print(f"ROTO  {r['url']}: {r['veredicto']}, {r['detalle']}. Es «{k}» en la página de umbrales; lo usan: {', '.join(r['fichas'][:6])}. "
              "Corregir fuentes.json o que-dice.json (docs/tablero/auditoria/umbrales/)")
    for r in nose.values():
        print(f"NO SE SABE  {r['url']}: {r['veredicto']}, {r['detalle']}")
    bien = len(res) - len(malos) - len(nose)
    print(f"{bien} enlaces de umbrales bien, {len(malos)} con falla, {len(nose)} sin comprobar.")
    if malos:
        return 1
    return 0 if bien else 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--only", nargs="*", help="solo estas claves de fuentes.json")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args(argv)
    enlaces = lista()
    if args.only:
        enlaces = {k: enlaces[k] for k in args.only}
    with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": UA}, verify=ssl_context()) as cliente:
        res = corre(enlaces, cliente)
    if args.json:
        args.json.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return informa(res)


if __name__ == "__main__":
    sys.exit(main())
