"""Qué filas traía el tablero en la lectura anterior y ya no trae, y qué cuentas dejaron de cuadrar.

``ext_base.fila_a_fila`` avisa de una fila que llegó y no se pudo leer. De la que dejó de llegar no avisaba nadie: el 29 de diciembre de
2026 dos estaciones de río salieron de la capa del SENAMHI y del tablero sin una línea. En las 41 lecturas del 29 y el 30 de diciembre
(``tests/fixtures/tablero/censo/repaso.json``) fueron las únicas filas fijas que se perdieron, junto con las camas de dos departamentos.

* **Una fila fija** (una estación, un departamento, un hospital de referencia) que falta en una lectura que sí respondió queda «s/d» con
  su motivo, y se avisa si sigue faltando a las ``AVISA_HORAS``. A los ``OLVIDA_DIAS`` se da por retirada.
* **Una fila eventual** (``EVENTUALES``) existe mientras dura el hecho: un distrito con aviso, un corte abierto. Que salga es lo normal y no
  se avisa. Tampoco se frena una baja grande: del 21 de octubre al 28 de diciembre la capa de quebradas bajó hasta 86 % de un día a otro
  porque terminó el aviso, y un tope de porcentaje habría dejado encendidos avisos que ya no regían.
* **Una familia entera** que desaparece con un cambio de código es un indicador que quitamos nosotros: se anota y no se avisa.
* **Una fecha que retrocede** es una copia vieja: se avisa, porque el valor también es el de antes.
* **El país y sus departamentos** (``SUMAN``): si los departamentos suman más que el país, o suman menos y no falta ninguno, no cuadra.

Una familia nueva se vigila sin anotarla en ningún lado. Si es eventual y nadie lo dijo, el aviso falso lo hace notar; al revés, una
fila perdida pasaría callada.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Iterable, Optional

from .ext_base import LIMA, Contexto, Fuente, departamentos, desde_iso, horas, hueco, iso

#: Dónde lo guarda en la memoria del robot.
CLAVE = "censo"
#: Dos lecturas y algo más: una capa a medio cargar vuelve en la siguiente.
AVISA_HORAS = 3
#: Después de esto se entiende que la fuente la retiró.
OLVIDA_DIAS = 7
#: Las familias cuyas filas existen solo mientras dura algo, y qué.
EVENTUALES = {
    "aviso-lluvia": "el distrito con aviso", "aviso-quebradas": "el distrito con aviso", "aviso-quebradas-origen": "el distrito con aviso",
    "umbral-estacion": "la estación sobre su umbral", "expuestos-salud": "el departamento con aviso", "expuestos-vias": "el departamento con aviso",
    "agua-imprevistos": "el corte en curso", "luz-cortes": "el corte en curso", "titulares-transporte": "la nota de estos días",
    "camas-dengue-hospital": "el hospital con cinco pacientes o más", "inundado-ha": "el distrito con agua en la última pasada",
    "mercado-total-cambio": "que haya con qué comparar", "mercado-papa-cambio": "que haya con qué comparar",
}
#: Lo que se cuenta en un solo departamento. No están los ríos (el Callao cuenta los del Rímac, que son de Lima) ni la luz (un corte
#: puede tocar dos).
SUMAN = ("agua-cortes", "agua-imprevistos", "camas-dengue-ocupadas", "camas-disponibles", "camas-uci-disponibles", "camas-uviclin",
         "camas-uviclin-libres", "dengue-casos", "dengue-se", "dengue-hospital-se", "dengue-muertes", "diarreas-casos", "diarreas-se",
         "leptospirosis-casos", "leptospirosis-se", "leptospirosis-muertes", "quebradas-distritos", "umbral-lluvia", "vias", "vias-crecida",
         "expuestos-salud", "expuestos-vias", "conflictos", "conflictos-activos")
#: El país puede tener más que la suma: un conflicto de varias regiones no es de ninguna.
CON_NACIONALES = ("conflictos", "conflictos-activos")
#: Lo que suma el redondeo de los kilómetros de 25 departamentos, a un decimal.
REDONDEO = 1.3
PERDIDA, RETROCEDE, NO_SUMA = "ya no viene", "volvió a una fecha anterior", "no suma"
NOMBRA = 8


def familia(id_: str) -> str:
    return id_.partition(":")[0]


def sin_cifras(nombre: str) -> str:
    """El nombre sin lo que va desde un paréntesis con números: un hueco no repite las cifras de la lectura que ya no vale."""
    return re.split(r" \([^)]*\d", nombre, maxsplit=1)[0]


def _fijas(catalogo: dict) -> dict[str, tuple[str, list]]:
    """id → (fuente, su fila del catálogo) de lo que debía volver a venir."""
    return {fila[0]: (fuente, fila) for fuente, filas in catalogo.items() for fila in filas if familia(fila[0]) not in EVENTUALES}


def _retiradas(faltan: dict[str, tuple[str, list]], vienen: set[str], otro_codigo: bool) -> set[str]:
    """Las familias que ya no traen ni una fila, si además cambió el código: las quitamos nosotros."""
    return {familia(i) for i in faltan} - {familia(i) for i in vienen} if otro_codigo else set()


def _olvida(perdidas: dict, vienen: set[str], ctx: Contexto) -> dict:
    limite = ctx.ahora - timedelta(days=OLVIDA_DIAS)
    return {i: p for i, p in perdidas.items() if i not in vienen and desde_iso(p["desde"]) > limite}


def faltantes(ctx: Contexto, antes: dict, filas: list[dict], version: str = "") -> tuple[dict, set[str]]:
    """(las filas fijas que faltan: id → desde cuándo, fuente y fila; las familias que quitó un cambio de código). ``antes`` es el catálogo
    con que empezó la corrida. Una fuente caída ya dejó sus huecos en ``filas``: no le falta nada aquí."""
    memoria = ctx.estado.setdefault(CLAVE, {})
    vienen = {i["id"] for i in filas}
    faltan = {i: v for i, v in _fijas(antes).items() if i not in vienen}
    retiradas = _retiradas(faltan, vienen, bool(version) and memoria.get("version", version) != version)
    perdidas = _olvida(memoria.get("perdidas", {}), vienen, ctx)
    for i, (fuente, fila) in faltan.items():
        if familia(i) not in retiradas:
            perdidas.setdefault(i, {"desde": iso(ctx.ahora), "fuente": fuente, "fila": fila})
    memoria.update(perdidas=perdidas, version=version or memoria.get("version", ""))
    return perdidas, retiradas


def _hueco(perdida: dict, fuente: Fuente) -> dict:
    id_, dimension, nombre, unidad, donde, *_ = perdida["fila"]
    desde = f"{desde_iso(perdida['desde']).astimezone(LIMA):%d/%m a las %H:%M}"
    return hueco(id_, dimension, sin_cifras(nombre), unidad, fuente, donde, f"{fuente.institucion} dejó de darla: no viene desde la lectura del {desde}")


def huecos(ctx: Contexto, antes: dict, filas: list[dict], fuentes: dict[str, Fuente], version: str = "") -> tuple[list[dict], set[str]]:
    """(una fila «s/d», con su motivo, por cada una que dejó de venir de ``fuentes``; las familias que quitó un cambio de código)."""
    perdidas, retiradas = faltantes(ctx, {f: antes[f] for f in antes if f in fuentes}, filas, version)
    return [_hueco(p, fuentes[p["fuente"]]) for p in perdidas.values() if p["fuente"] in fuentes], retiradas


def _retroceden(memoria: dict, filas: list[dict]) -> list[dict]:
    """Las filas fijas con una fecha anterior a la que ya se había visto. La fecha más nueva se recuerda, no la última."""
    vistas, out = memoria.setdefault("hasta", {}), []
    for i in filas:
        if not i["datosHasta"] or familia(i["id"]) in EVENTUALES:
            continue
        if i["datosHasta"] < vistas.get(i["id"], ""):
            out.append(i)
        else:
            vistas[i["id"]] = i["datosHasta"]
    vivas = {i["id"] for i in filas}
    memoria["hasta"] = {k: v for k, v in vistas.items() if k in vivas}
    return out


def _descuadre(nombre: str, pais: float, deps: dict[str, float]) -> Optional[str]:
    suma = sum(deps.values())
    holgura = 0 if all(float(v).is_integer() for v in (pais, *deps.values())) else REDONDEO
    completos = len(deps) == len(departamentos()) and nombre not in CON_NACIONALES
    if suma > pais + holgura or (completos and suma < pais - holgura):
        return f"{nombre}: el país dice {pais:g} y {len(deps)} departamentos suman {suma:g}"
    return None


def no_suman(filas: list[dict]) -> list[tuple[str, str]]:
    """(fuente, lo que no cuadra) de cada familia de ``SUMAN``."""
    por: dict[str, dict[str, dict]] = defaultdict(dict)
    for i in filas:
        nombre, _, codigo = i["id"].partition(":")
        if nombre in SUMAN and len(codigo) == 2 and i["valor"] is not None:
            por[nombre][codigo] = i
    out = []
    for nombre, suyas in por.items():
        pais = suyas.pop("PE", None)
        dicho = _descuadre(nombre, pais["valor"], {c: i["valor"] for c, i in suyas.items()}) if pais and suyas else None
        if dicho:
            out.append((pais["fuente"], dicho))
    return out


# --- Lo que se avisa -----------------------------------------------------------------------------------------------------

def _dice(nombre: str, donde: dict) -> str:
    """«Umbral del río en la estación, Tocache (San Martín)»."""
    return f"{sin_cifras(nombre)}, {donde['nombre']}"


def _las_perdidas(perdidas: Iterable[dict], ahora: datetime) -> dict[tuple[str, str], tuple[list[str], str]]:
    """Las que faltan hace ``AVISA_HORAS``: (fuente, qué pasa) → (cuáles, desde cuándo la primera)."""
    out: dict[tuple[str, str], tuple[list[str], str]] = {}
    for p in sorted(perdidas, key=lambda p: p["desde"]):
        if horas(ahora, desde_iso(p["desde"])) >= AVISA_HORAS:
            out.setdefault((p["fuente"], PERDIDA), ([], p["desde"]))[0].append(_dice(p["fila"][2], p["fila"][4]))
    return out


def _las_otras(memoria: dict, filas: list[dict], ahora: datetime) -> dict[tuple[str, str], tuple[list[str], str]]:
    """Lo mismo, de las fechas que retroceden y las cuentas que no suman. Su hora se recuerda en ``fallas`` mientras sigan."""
    antes, out = memoria.get("fallas", {}), {}
    viejas = [(i["fuente"], _dice(i["nombre"], i["ambito"])) for i in _retroceden(memoria, filas)]
    for que, pares in ((RETROCEDE, viejas), (NO_SUMA, no_suman(filas))):
        for fuente, cual in pares:
            out.setdefault((fuente, que), ([], antes.get(f"{fuente}|{que}", iso(ahora))))[0].append(cual)
    memoria["fallas"] = {"|".join(clave): desde for clave, (_, desde) in out.items()}
    return out


def por_avisar(ctx: Contexto, fichas: list[dict], filas: list[dict]) -> list[dict]:
    """Lo que falta o no cuadra desde hace ``AVISA_HORAS``, junto por fuente, para la incidencia de las fuentes."""
    de = {f["id"]: {k: f[k] for k in ("institucion", "producto", "url")} for f in fichas}
    memoria = ctx.estado.setdefault(CLAVE, {})
    hallado = {**_las_perdidas(memoria.get("perdidas", {}).values(), ctx.ahora), **_las_otras(memoria, filas, ctx.ahora)}
    return [{**de[fuente], "fuente": fuente, "que": que, "desde": desde, "cuantas": len(cuales), "cuales": sorted(cuales)[:NOMBRA]}
            for (fuente, que), (cuales, desde) in hallado.items() if fuente in de and horas(ctx.ahora, desde_iso(desde)) >= AVISA_HORAS]
