"""Fuentes que no están en el registro porque rechazan el pedido, y qué ruta se usa en su lugar (``registry/candidatas.json``).

Quedar «sin dato» no se decide con un solo rechazo. Una fuente entra aquí con lo que respondió fuera del Perú y en el Perú, o con una
causa que otra medición no cambia: pide autorización, muestra una comprobación de robots o el propietario decidió que la baje una persona.
Las que tienen ``sonda`` se vuelven a medir solas, cada semana desde GitHub y cada noche desde el Perú: si una abre, se ve.
"""

from __future__ import annotations

import json
from pathlib import Path

from .causas import CAUSAS

ARCHIVO = Path(__file__).resolve().parents[2] / "registry" / "candidatas.json"
ESQUEMA = "enso-candidatas/1"
_TEXTOS = ("id", "fuente", "medida", "ruta", "respaldo", "nota")


def carga(archivo: Path = ARCHIVO) -> list[dict]:
    return json.loads(archivo.read_text(encoding="utf-8"))["candidatas"] if archivo.exists() else []


_ARCHIVOS = (".xlsx", ".xls", ".csv", ".zip", ".pdf")
#: Las que se miden solas y las que no: qué está mal y cómo se dice.
_SI_SE_MIDE = (
    (lambda c: not str(c.get("url") or "").startswith("https://"), "se mide sola y no tiene una dirección https"),
    (lambda c: str(c.get("url") or "").lower().endswith(_ARCHIVOS), "se mide sola: tiene que ser una página, no un archivo que puede traer personas o locales"),
    (lambda c: c.get("causa"), "se mide sola: su causa sale de lo medido, no se escribe"))
_SI_NO_SE_MIDE = (
    (lambda c: c.get("causa") not in CAUSAS, "no se mide sola: tiene que decir una causa de enso.causas"),
    (lambda c: not c.get("prueba"), "dice una causa sin decir con qué prueba"))


def _faltas(c: dict) -> list[str]:
    """Lo que le falta a una candidata para que su estado se pueda creer."""
    return ([f"falta «{k}»" for k in _TEXTOS if not c.get(k)]
            + [dice for mal, dice in (_SI_SE_MIDE if c.get("sonda") else _SI_NO_SE_MIDE) if mal(c)])


def valida(candidatas: list[dict]) -> list[str]:
    ids = [c.get("id") for c in candidatas]
    return ([f"candidata {c.get('id')}: {f}" for c in candidatas for f in _faltas(c)]
            + [f"candidata {i}: repetida" for i in sorted({i for i in ids if ids.count(i) > 1})])


def por_medir(candidatas: list[dict]) -> dict[str, str]:
    """URL → lo que se espera de ella, de las que se miden solas. Son páginas: nunca un archivo con filas de personas o de locales."""
    return {c["url"]: c["expect"] for c in candidatas if c.get("sonda")}


def publicadas() -> list[dict]:
    """``por_medir`` como va en ``registry/sources.json``, que es lo que lee el recolector del Perú."""
    return [{"url": u, "expect": e} for u, e in por_medir(carga()).items()]
