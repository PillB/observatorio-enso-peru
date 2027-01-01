"""La copia de lo que el robot recuerda y ninguna fuente vuelve a publicar.

La memoria entre corridas (``--estado``) vive en la caché de GitHub Actions, que se borra a los 7 días sin uso o cuando el repositorio pasa de su
espacio (docs.github.com, «Dependency caching reference»). Casi todo se vuelve a leer. Esto no: qué ríos, quebradas y lagunas estuvieron altos cada
día, los reportes del COEN que ya salieron de su carpeta (sin ellos bajan los fallecidos), las notas y las normas del MINEM que ya salieron de las búsquedas, la última
lectura de una laguna que calló, lo que valió cada día una cifra que solo se publica al momento y las semanas de cada enfermedad: las salas del CDC
solo muestran el año en curso, y desde enero ya no dan noviembre ni diciembre (``ext_serie``).

* ``guarda`` escribe esas partes en ``memoria.json``, que ``tablero.yml`` sube a la rama ``data-tablero`` cada seis horas.
* ``repone`` corre dentro del robot. Una memoria sana lleva la marca ``respaldo``. Si no está, la memoria se perdió: se pide la copia y se junta con
  lo leído desde entonces, antes de leer ninguna fuente. Así la primera corrida ya sale con las cifras completas.
* Si la copia no llega, no hay marca: se vuelve a intentar en cada corrida, se avisa, y ``guarda`` se niega a pisar la copia buena.

    python -m enso.tablero.ext_respaldo --estado ESTADO.json --carpeta RAMA
"""

from __future__ import annotations

import argparse
import copy as copias
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

from . import ext_alimentos, ext_altos, ext_coen, ext_contraloria, ext_lagunas, ext_minem, ext_mtc_notas
from .ext_base import UTC, Contexto, FuenteCaida, desde_iso, iso
from .ext_ritmo import NUESTRO

URL = "https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-tablero/memoria.json"
ARCHIVO, CLAVE, MARCA, ESQUEMA = "memoria.json", "memoria-copia", "respaldo", "tablero-memoria/1"
#: Cada cuánto se guarda: es lo más que se puede perder.
CADA_HORAS = 6
NO_HAY, PERDIDA = "HTTP 404", "tablero-memoria-perdida"


# --- Juntar la copia con lo leído después ----------------------------------------------------------------------------------

def _entradas(copia: dict, nueva: dict) -> dict:
    """Clave → dato: lo leído después reemplaza a lo de la copia."""
    return {**copia, **nueva}


def _dias(copia: dict, nueva: dict) -> dict:
    """Fila → día → valor."""
    return {k: {**copia.get(k, {}), **nueva.get(k, {})} for k in {**copia, **nueva}}


def _series(copia: dict, nueva: dict) -> dict:
    """Las semanas, los días y el corte de que salió cada semana. Lo que se volvió a leer es más nuevo que la copia."""
    return {k: _dias(copia.get(k, {}), nueva.get(k, {})) for k in {**copia, **nueva}}


def _notas(copia: dict, nueva: dict) -> dict:
    """Las notas de ``ext_dias.recuerda``. Si entre la copia y lo de ahora quedó un hueco, vale solo lo de ahora, que dice desde cuándo sabe."""
    suyas, leida, desde = {**copia["notas"]}, copia["leido"], copia["desde"]  # una copia dañada se nota aquí, aunque no haya con qué juntarla
    if not nueva or nueva["desde"] > leida:
        return nueva or copia
    return {"leido": max(leida, nueva["leido"]), "desde": min(desde, nueva["desde"]), "notas": {**suyas, **nueva["notas"]}}


def _mayor(a: str, b: str) -> str:
    """Dos listas de una cifra por día, con la mayor de cada día."""
    largo = max(len(a), len(b))
    return "".join(map(max, a.ljust(largo, "0"), b.ljust(largo, "0")))


def _corrido(m: dict, desde: date) -> tuple[str, dict[str, str]]:
    ceros = "0" * (date.fromisoformat(m["desde"]) - desde).days
    return ceros + m.get("leidos", ""), {k: ceros + v for k, v in m.get("son", {}).items()}


def _alto(copia: dict, nueva: dict) -> dict:
    """Los días de ``ext_altos``. Los que nadie leyó quedan sin leer: la cuenta de su periodo dice que es un mínimo."""
    if not (copia.get("desde") and nueva.get("desde")):
        return nueva if nueva.get("desde") else copia
    desde = min(date.fromisoformat(m["desde"]) for m in (copia, nueva))
    (leidos_a, a), (leidos_b, b) = _corrido(copia, desde), _corrido(nueva, desde)
    return {"desde": desde.isoformat(), "leidos": _mayor(leidos_a, leidos_b), "son": {k: _mayor(a.get(k, ""), b.get(k, "")) for k in {**a, **b}}}


def _altos(copia: dict, nueva: dict) -> dict:
    return {k: _alto(copia.get(k, {}), nueva.get(k, {})) for k in {**copia, **nueva}}


def _normas(copia: dict, nueva: dict) -> dict:
    """Las normas de ``ext_minem``: la hora y la comprobación son las de la última lectura."""
    return {**copia, **nueva, "normas": {**copia["normas"], **nueva.get("normas", {})}}


#: Cada parte de la memoria que se copia, y cómo se junta con lo leído después.
#: ``confirmados`` tampoco vuelve en enero, y no se copia: la rama es pública y esos números no se publican semana por semana (``ext_a_hoy``).
PARTES: dict[str, Callable[[dict, dict], dict]] = {
    ext_altos.MEMORIA: _altos, ext_coen.COEN.id: _entradas, ext_contraloria.CGR.id: _notas, ext_alimentos.AYUDA.id: _notas,
    ext_lagunas.ALTAS: _entradas, ext_minem.MEMORIA: _normas, ext_mtc_notas.NOTAS.id: _entradas, "series": _series}


def junta(estado: dict, partes: dict) -> dict[str, str]:
    """Pone en la memoria lo que trae la copia. Devuelve las partes que no se entendieron, con su error: una rota no quita las demás."""
    malas = {}
    for clave, une in PARTES.items():
        try:
            if suya := partes.get(clave):
                estado[clave] = une(suya, estado.get(clave) or {})
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            malas[clave] = type(exc).__name__
    return malas


# --- Reponer ---------------------------------------------------------------------------------------------------------------

def _lee(cuerpo: bytes) -> dict:
    try:
        copia = json.loads(cuerpo)
        desde_iso(copia["guardada"])
        if copia["esquema"] != ESQUEMA or not isinstance(copia["partes"], dict):
            raise ValueError(copia["esquema"])
    except (KeyError, TypeError, ValueError) as exc:
        raise FuenteCaida("la copia de la memoria está dañada", f"{type(exc).__name__}: {exc}"[:160]) from exc
    return copia


def _marcada(estado: dict) -> dict:
    """``desde``: está completa desde entonces. ``sin_copia``: nadie sabe si la hubo, porque GitHub respondió que no existe. ``falla``: se perdió, y la copia no llega."""
    return estado.get(MARCA) or {}


def _pide(ctx: Contexto) -> Optional[dict]:
    """La copia, o ``None`` si la rama todavía no existe."""
    try:
        return _lee(ctx.pedir(CLAVE, URL))
    except FuenteCaida as exc:
        if NO_HAY in f"{exc} {exc.tecnico}":
            return None
        raise


def _repuesta(ctx: Contexto, copia: dict, antes: dict) -> list[tuple[str, str]]:
    malas = junta(ctx.estado, copia["partes"])
    ctx.estado[MARCA] = {"desde": antes.get("desde") or iso(ctx.ahora)}
    if antes.get("sin_copia") and not malas:  # la primera copia es de esta misma memoria: no se había perdido nada
        return []
    return [("tablero-memoria-repuesta", f"se había perdido la memoria del robot: se repuso con la copia del {copia['guardada']}"
             + (f", menos lo que no se entendió: {', '.join(f'{k} ({v})' for k, v in malas.items())}" if malas else ""))]


def repone(ctx: Contexto) -> list[tuple[str, str]]:
    """Va antes que cualquier lector. Con la memoria sana no pide nada. Devuelve los avisos: (código, qué pasó)."""
    antes = _marcada(ctx.estado)
    if antes.get("desde") and not antes.get("sin_copia"):
        return []
    try:
        copia = _pide(ctx)
    except FuenteCaida as exc:
        if antes.get("sin_copia"):
            return []
        ctx.estado[MARCA] = {"falla": antes.get("falla") or iso(ctx.ahora)}
        return [(PERDIDA, f"se perdió la memoria del robot y su copia no llegó ({exc}{f' [{exc.tecnico}]' if exc.tecnico else ''}): los fallecidos, "
                 "los ríos y las quebradas de días anteriores pueden salir de menos. Se vuelve a intentar en la próxima corrida")]
    if copia:
        return _repuesta(ctx, copia, antes)
    ctx.estado[MARCA] = {"desde": antes.get("desde") or iso(ctx.ahora), "sin_copia": True}
    return [] if antes.get("sin_copia") else [("tablero-memoria-sin-copia", "no hay una copia de la memoria en data-tablero: la primera se guarda después de esta corrida")]


def atraso(estado: dict, avisos: list[tuple[str, str]]) -> list[dict]:
    """La memoria perdida, para la incidencia de las fuentes: es un paso nuestro."""
    return [{"fuente": "memoria", "institucion": "Robot del Tablero", "producto": "Su memoria entre corridas", "url": URL, "causa": NUESTRO, "dice": dice,
             "desde": estado[MARCA]["falla"], "ultimo": None} for codigo, dice in avisos if codigo == PERDIDA]


# --- Guardar ---------------------------------------------------------------------------------------------------------------

def _cuantas(partes: dict) -> dict[str, int]:
    """Cuántos datos sueltos trae cada parte."""
    def hojas(v) -> int:
        return sum(map(hojas, v.values())) if isinstance(v, dict) else 1
    return {k: hojas(v) for k, v in partes.items()}


def _avisa_si_mengua(antes: Optional[dict], partes: dict) -> None:
    b = _cuantas(partes)
    menos = [f"{k}: de {n} a {b.get(k, 0)}" for k, n in _cuantas(antes["partes"] if antes else {}).items() if n >= 10 and b.get(k, 0) < n / 2]
    if menos:
        print(f"::warning::La copia nueva trae menos de la mitad que la anterior ({'; '.join(menos)}). La anterior queda en la historia de data-tablero.")


def _danadas(antes: Optional[dict], estado: dict) -> dict:
    """Lo que la copia anterior trae y no se entiende. Se sigue guardando aparte, para arreglarlo a mano: la lectura nueva ocupa su lugar."""
    if not antes:
        return {}
    malas = junta(copias.deepcopy(estado), antes["partes"])
    if malas:
        print(f"::warning::La copia anterior trae partes que no se entienden: {', '.join(f'{k} ({v})' for k, v in malas.items())}. Quedan en «danadas» de {ARCHIVO}.")
    return {**antes.get("danadas", {}), **{k: antes["partes"][k] for k in malas}}


def _anterior(ruta: Path) -> Optional[dict]:
    if not ruta.exists():
        return None
    try:
        return _lee(ruta.read_bytes())
    except FuenteCaida as exc:
        print(f"::warning::{exc} [{exc.tecnico}]: se reemplaza; la de antes queda en la historia de la rama")
        return None


def guarda(estado: dict, ruta: Path, ahora: datetime) -> int:
    """0 si escribió la copia o no le tocaba; 1 si la memoria no está completa y no se debe guardar."""
    if not _marcada(estado).get("desde"):
        print("::error::La memoria del robot no lleva su marca: se perdió y no se pudo reponer. No se pisa la copia de data-tablero.")
        return 1
    antes = _anterior(ruta)
    if antes and ahora - desde_iso(antes["guardada"]) < timedelta(hours=CADA_HORAS):
        print(f"La copia es del {antes['guardada']}: todavía no toca.")
        return 0
    if antes and _marcada(estado).get("sin_copia"):  # el robot creyó que no había copia, y sí había: se junta con ella, no se pisa
        junta(estado, antes["partes"])
    danadas = _danadas(antes, estado)
    partes = {k: estado[k] for k in PARTES if estado.get(k)}
    _avisa_si_mengua(antes, partes)
    ruta.write_text(json.dumps({"esquema": ESQUEMA, "guardada": iso(ahora), "partes": partes, **({"danadas": danadas} if danadas else {})}, ensure_ascii=False, sort_keys=True, indent=0) + "\n", encoding="utf-8")
    print(f"Copia guardada: {', '.join(f'{k} {n}' for k, n in _cuantas(partes).items())}; {ruta.stat().st_size / 1000:.0f} kB.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--estado", type=Path, required=True)
    ap.add_argument("--carpeta", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        estado = json.loads(a.estado.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"::error::No se pudo leer la memoria que dejó la corrida: {type(exc).__name__}. No se guarda la copia.")
        return 1
    return guarda(estado, a.carpeta / ARCHIVO, datetime.now(UTC).replace(microsecond=0))


if __name__ == "__main__":
    sys.exit(main())
