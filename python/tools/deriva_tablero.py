"""Simulador de deriva de los lectores del tablero: ¿algún cambio de formato publica otro valor sin que nadie se entere?

``tools.drift_sim`` y ``tools.estres_lectura`` recorren ``observatory.SOURCES``; los lectores de ``enso.tablero`` no
pasan por ahí. Este simulador usa las mismas clases sobre las respuestas archivadas del tablero, cambio por cambio:
una clave renombrada en todas las filas (una corrida por clave), otra escala de niveles, coma decimal, horas sin zona,
la capa vacía con HTTP 200, el archivo cortado, una página web en lugar de datos y filas repetidas.

* **LOUD**: el indicador que cambió quedó ``sin_dato`` o ``atrasado``, o hubo un aviso para quien mantiene el robot.
* **BENIGN**: el documento quedó idéntico (la clave no se usa).
* **SILENT-WRONG**: un indicador vigente cambió de valor o de nivel, o desapareció, sin ningún aviso.

Uso (desde python/):
    python -m tools.deriva_tablero [--show] [--solo clave ...]

Sale con 1 si hay SILENT-WRONG fuera de ``ALLOWLIST``. La prueba ``tests/test_deriva_tablero.py`` corre lo mismo.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from enso.tablero import ext_agua_notas, ext_alimentos, ext_boletines, ext_camas, ext_coen, ext_contraloria, ext_inundado, ext_lagunas, ext_luz, ext_minem, ext_mtc, ext_mtc_notas, ext_precios, ext_protestas, ext_salud, ext_sitio, ext_sunass, externo  # noqa: E402
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso, pedir_de  # noqa: E402

FIXTURES = ROOT / "tests/fixtures/tablero/externo"
AHORA = desde_iso("2026-12-24T15:19:00Z")
#: Las salas del CDC y las camas se archivaron cuatro días después: sus lectores corren a esa hora.
SALAS, AHORA_SALAS = ROOT / "tests/fixtures/tablero/externo-salas", desde_iso("2026-12-28T23:40:00Z")
AHORA_AGUA = desde_iso("2026-12-30T04:03:00Z")
COEN = ROOT / "tests/fixtures/tablero/externo-coen"
LAGUNAS, AHORA_LAGUNAS = ROOT / "tests/fixtures/tablero/lagunas", desde_iso("2026-12-29T04:30:00Z")
AYUDA, INUNDADO, DEL_29 = ROOT / "tests/fixtures/tablero/ayuda", ROOT / "tests/fixtures/tablero/inundado", desde_iso("2026-12-29T15:03:00Z")
PRECIOS = ROOT / "tests/fixtures/tablero/externo-precios"
DE_SALAS = (ext_coen.lee, ext_boletines.diarreas, ext_boletines.respiratorias, ext_boletines.leptospirosis, ext_salud.dengue, ext_camas.lee, ext_precios.precios)
#: Lo que piden los dos boletines de precios; ``midagri-lista.html`` a secas es del de abastecimiento.
DE_PRECIOS = ("gmml", "aves", "lista-gmml", "lista-aves", "mes-gmml", "mes-aves")
LOUD, BENIGN, SILENT = "LOUD", "BENIGN", "SILENT-WRONG"
#: (respuesta, cambio) → por qué se acepta.
ALLOWLIST: dict[tuple[str, str], str] = {
    (f"laguna-{laguna}.json", cambio): "El texto pierde la distancia al umbral crítico; el color y el nivel no cambian. El arreglo es del lector (ext_lagunas)."
    for laguna in ("gangrajanca", "lazohuntay", "upiscocha") for cambio in ("renombra:umbral_crit", "vacia")}
_NIVEL = re.compile(r"^(Nivel )?([1-4])$")
_HORA = re.compile(r"^(\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d)?(?:\.\d+)?)(?:Z|[+-]\d\d:?\d\d)$")


@dataclass(frozen=True)
class Caso:
    clave: str
    cambio: str
    veredicto: str
    detalle: str


# --- Cambios -------------------------------------------------------------------------------------------------------------

def _recorre(v, hoja: Callable[[str, object], object], nombre: str = ""):
    """Una copia de ``v`` con ``hoja(clave, valor)`` en cada valor suelto."""
    if isinstance(v, dict):
        return {k: _recorre(x, hoja, k) for k, x in v.items()}
    if isinstance(v, list):
        return [_recorre(x, hoja, nombre) for x in v]
    return hoja(nombre, v)


def _renombra(v, clave: str):
    if isinstance(v, dict):
        return {(f"{k}_2" if k == clave else k): _renombra(x, clave) for k, x in v.items()}
    return [_renombra(x, clave) for x in v] if isinstance(v, list) else v


def _claves(v) -> set[str]:
    if isinstance(v, dict):
        return set(v).union(*map(_claves, v.values())) if v else set()
    return set().union(*map(_claves, v)) if isinstance(v, list) else set()


def _escala(nombre: str, v):
    """Los niveles 1 a 4 pasan a 10 a 40, como si la fuente cambiara de escala."""
    m = _NIVEL.match(str(v)) if nombre.startswith("nivel") else None
    if not m:
        return v
    return f"{m[1]}{int(m[2]) * 10}" if m[1] else type(v)(int(m[2]) * 10)


def _coma(_: str, v):
    return str(v).replace(".", ",") if isinstance(v, float) else v


def _sin_zona(_: str, v):
    m = _HORA.match(v) if isinstance(v, str) else None
    return m[1] if m else v


def _vacia(d):
    if isinstance(d, list):
        return []
    if isinstance(d, dict) and "features" in d:
        return {**d, "features": [], "totalFeatures": 0, "numberReturned": 0}
    return {k: type(v)() if isinstance(v, (list, dict)) else v for k, v in d.items()}


def _duplica(d):
    """Cada fila dos veces, con su mismo identificador."""
    if isinstance(d, list):
        return d * 2
    return {**d, "features": d["features"] * 2, "totalFeatures": 2 * len(d["features"])} if "features" in d else d


def _de_json(datos: dict | list) -> Iterator[tuple[str, Callable]]:
    yield from ((f"renombra:{c}", lambda d, c=c: _renombra(d, c)) for c in sorted(_claves(datos)))
    yield "escala", lambda d: _recorre(d, _escala)
    yield "coma", lambda d: _recorre(d, _coma)
    yield "sin-zona", lambda d: _recorre(d, _sin_zona)
    yield "vacia", _vacia
    yield "duplica", _duplica


def _en_bytes(cambia: Callable) -> Callable[[bytes], bytes]:
    return lambda cuerpo: json.dumps(cambia(json.loads(cuerpo)), ensure_ascii=False).encode()


def cambios(cuerpo: bytes) -> list[tuple[str, Callable[[bytes], bytes]]]:
    """Los cambios que se le pueden hacer a una respuesta: los de cualquier archivo y, si es JSON, los de sus datos."""
    todos = [("cortado", lambda b: b[:len(b) * 6 // 10]), ("pagina-web", lambda b: b"<html><title>Mantenimiento</title></html>"),
             ("nada", lambda b: b"")]
    if cuerpo[:1] in (b"{", b"["):
        todos += [(n, _en_bytes(f)) for n, f in _de_json(json.loads(cuerpo))]
    return todos


# --- Corrida y veredicto -------------------------------------------------------------------------------------------------

def _estado() -> dict:
    return json.loads((FIXTURES / "estado-inicial.json").read_text(encoding="utf-8"))


def _lepto_entera(ctx: Contexto):
    """El boletín de leptospirosis se baja en una corrida aparte (``ext_lento``): aquí, las dos seguidas y sin memoria."""
    ctx.estado.pop("cdc-leptospirosis", None)
    ext_boletines.baja_lepto(ctx)
    return ext_boletines.boletin_lepto(ctx)


def _notas_del_mtc(ctx: Contexto):
    """La lista archivada es del 28 de diciembre por la noche y el libro, del 24: va con el cierre que daba el reporte de esa noche."""
    hecho = {"familia": ext_mtc.CERRADA, "tramo": "Atico - Ocoña", "dia": "2026-12-25", "codigo": "040206"}
    ctx.capas["mtc"] = ({"hechos": [hecho]}, desde_iso("2026-12-28T17:00:00Z"))
    return ext_mtc_notas.notas(ctx)


def _notas_de_agua(ctx: Contexto):
    """Las notas solo se piden donde una empresa calla: aquí, la de Piura, como el 29 de diciembre."""
    ctx.capas.update({"sunass": ({}, AHORA_AGUA, {}), "sunass-calladas": {"20": ("EPS GRAU", desde_iso("2026-12-11T17:00:00Z"))}})
    return ext_agua_notas.notas_de_agua(ctx)


def _ayuda_por_lugar(ctx: Contexto):
    return _con_su_conteo(ext_alimentos.ayuda, ext_alimentos.lugar_por_lugar)(ctx)


def _con_su_conteo(cuenta: Callable, lista: Callable) -> Callable:
    """Los hechos sueltos salen de lo que acaba de leer el lector de su conteo, sin pedir nada: aquí, los dos seguidos."""
    def lee(ctx: Contexto):
        cuenta(ctx)
        return lista(ctx)
    return lee


_JUNTOS = {ext_boletines.LEPTO_PDF.id: _lepto_entera,
           **{lista[0].id: _con_su_conteo(cuenta[1], lista[1])
              for cuenta, lista in (m.LECTORES for m in (ext_mtc, ext_protestas, ext_sunass, ext_minem, ext_contraloria, ext_luz))},
           ext_mtc_notas.NOTAS.id: _notas_del_mtc,
           ext_agua_notas.NOTAS.id: _notas_de_agua,
           ext_alimentos.UNA.id: _ayuda_por_lugar,
           ext_sitio.DICHOS.id: _con_su_conteo(ext_sitio.titulares, ext_sitio.dicho_por_autoridades)}
#: Los boletines en PDF son el respaldo de dos salas: se prueban aparte, porque con la sala en pie nadie los pide.
RESPALDOS = [(ext_boletines.EDA, ext_boletines._pdf_diarreas), (ext_boletines.IRA, ext_boletines._pdf_respiratorias)]
LECTORES = [(f, _JUNTOS.get(f.id, lee)) for f, lee in externo.LECTORES] + RESPALDOS


def _archivada(clave: str, url: str) -> bytes:
    if carpeta := next((c for empieza, c in (("coen", COEN), ("laguna", LAGUNAS), ("alimentos-", AYUDA), ("inundado", INUNDADO), *((f"midagri-{q}", PRECIOS) for q in DE_PRECIOS)) if clave.startswith(empieza)), None):
        return pedir_de(carpeta)(clave, url)
    try:
        return pedir_de(SALAS)(clave, url)
    except FuenteCaida:
        return pedir_de(FIXTURES)(clave, url)


def _hora(lectores: list):
    """La hora en que se archivó lo que leen: con una anterior sus datos se rechazan como futuros y ningún cambio se prueba."""
    if any(lee is ext_lagunas.lagunas for _, lee in lectores):
        return AHORA_LAGUNAS
    if any(lee is _notas_de_agua for _, lee in lectores):
        return AHORA_AGUA
    if any(lee in (*DE_SALAS, _notas_del_mtc) for _, lee in lectores):
        return AHORA_SALAS
    return DEL_29 if any(lee in (_ayuda_por_lugar, ext_alimentos.ayuda, ext_inundado.inundado) for _, lee in lectores) else AHORA


def _corre(lectores: list, familia: str = "", cambia: Optional[Callable] = None) -> tuple[dict, list[dict], set[str]]:
    """(indicadores por id, eventos, respuestas pedidas) con un cambio aplicado a las respuestas de una familia."""
    pedidas, ahora = set(), _hora(lectores)

    def pedir(clave: str, url: str) -> bytes:
        cuerpo = _archivada(clave, url)
        pedidas.add(_familia(clave))
        return cambia(cuerpo) if cambia and _familia(clave) == familia else cuerpo
    doc, eventos = externo.documento(Contexto(ahora, pedir, _estado()), ahora, lectores)
    return {i["id"]: i for i in doc["indicadores"]}, eventos, pedidas


def _familia(clave: str) -> str:
    """Todos los mapas de avisos cambian juntos: son una sola capa. Los reportes del COEN, también."""
    return next((f for f in ("avisos", "coen") if clave.startswith(f"{f}/")), clave)


def _dice(i: dict) -> tuple:
    return i["valor"], i["denominador"], (i["nivel"] or {}).get("rango"), (i["nivel"] or {}).get("texto"), i["datosHasta"]


def _callado(i: dict, nuevo: Optional[dict]) -> bool:
    """Estaba vigente y ahora falta, o sigue «vigente» diciendo otra cosa."""
    return i["estado"] == "vigente" and (nuevo is None or (nuevo["estado"] == "vigente" and _dice(nuevo) != _dice(i)))


def _de_a(i: dict, nuevo: Optional[dict]) -> str:
    return f"{i.get('id')}: {_dice(i)} → {_dice(nuevo) if nuevo else 'desaparece'}"


def nuevos(eventos: list[dict], de_siempre: list[dict]) -> list[dict]:
    """Los avisos que trajo el cambio. Uno que ya salía con la respuesta sin tocar no avisa de nada: taparía el cambio callado."""
    dichos = {e["message"] for e in de_siempre}
    return [e for e in eventos if e["message"] not in dichos]


def veredicto(antes: dict, despues: dict, eventos: list[dict]) -> tuple[str, str]:
    mal = [_de_a(i, despues.get(k)) for k, i in antes.items() if _callado(i, despues.get(k))]
    if mal and not eventos:
        return SILENT, f"{len(mal)} indicadores; {mal[0]}"
    return (BENIGN, "") if antes == despues and not eventos else (LOUD, eventos[0]["message"] if eventos else "sin dato o atrasado")


def _por_familia() -> dict[str, list]:
    """Respuesta → los lectores que la piden: solo esos se vuelven a correr."""
    out: dict[str, list] = {}
    for par in LECTORES:
        for familia in _corre([par])[2]:
            out.setdefault(familia, []).append(par)
    return out


def _muestra(familia: str) -> bytes:
    if familia == "coen":
        return b""
    archivo = next((FIXTURES / "avisos").glob("*-1.json*")).name.split(".")[0] if familia == "avisos" else None
    return _archivada(f"avisos/{archivo}" if archivo else familia, "")


def simula(solo: Optional[set] = None) -> list[Caso]:
    casos = []
    for familia, lectores in sorted(_por_familia().items()):
        if solo and familia not in solo:
            continue
        antes, de_siempre, _ = _corre(lectores)
        for nombre, cambia in cambios(_muestra(familia)):
            despues, eventos, _ = _corre(lectores, familia, cambia)
            casos.append(Caso(familia, nombre, *veredicto(antes, despues, nuevos(eventos, de_siempre))))
    return casos


def malos(casos: list[Caso]) -> list[Caso]:
    return [c for c in casos if c.veredicto == SILENT and (c.clave, c.cambio) not in ALLOWLIST]


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--solo", nargs="*")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args(argv)
    casos = simula(set(a.solo or ()))
    for c in casos if a.show else malos(casos):
        print(f"{c.veredicto:13} {c.clave:22} {c.cambio:24} {c.detalle[:150]}")
    print(f"{len(casos)} cambios: {dict(Counter(c.veredicto for c in casos))}; {len(malos(casos))} por arreglar")
    return 1 if malos(casos) else 0


if __name__ == "__main__":
    sys.exit(main())
