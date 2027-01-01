"""Camas de las clínicas y los hospitales privados: cuántas informaron en el último mes que publicó SUSALUD.

Cada establecimiento del país informa sus recursos a SUSALUD una vez al mes, y SUSALUD los publica en un archivo por mes («Consulta A, recursos de
salud»), con una fila por establecimiento. Aquí se suman las camas de las filas del sector privado.

* **Son camas instaladas.** El archivo no dice cuántas están ocupadas ni cuántas libres. No se suman con las del MINSA ni con las de EsSalud.
* **Es un mínimo.** Una clínica que ese mes no informó no está. En noviembre de 2026 faltaban 67 de las 406 de categoría II-1 o más del registro.
* **Su portal solo responde en el Perú.** Lo baja cada noche el recolector de allá, por la regla del registro (``PAGINAS``, ``SIGUE``), y de su rama se lee.
* **Barton y Kaelin no cuentan.** SUSALUD los anota como privados, y sus camas ya están en el libro de EsSalud (``ext_essalud``).
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from calendar import monthrange
from datetime import date, datetime, time
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional

from .ext_base import LIMA, UTC, Contexto, Fuente, FuenteCaida, Lectura, _json, ambito, campo, codigo_dep, horas, indicador, iso, reciente
from .ext_defunciones import RAMA, _fallo

#: Una página por año. La de 2027 se agrega cuando exista: trae los meses de 2027, y el primero sale a fines de febrero.
PAGINAS = {2026: "http://datos.susalud.gob.pe/dataset/consulta-recursos-de-salud-2026"}
#: La página para las personas: el aviso de SUSALUD en gob.pe, que lleva a su portal de datos. El portal no tiene https, y el contrato del documento lo pide.
AVISO = "https://www.gob.pe/institucion/susalud/noticias/306179-susalud-pone-a-disposicion-plataforma-de-datos-abiertos"
#: Regla ``follow`` del registro: de la página, el archivo del mes mayor.
SIGUE = {"pattern": r"[^\"'\s<>]*/Consulta_A_Recursos_Salud_\d{4}_\d{1,2}\.csv", "max": 1, "order": "desc"}
#: El de noviembre de 2026 salió el 22 de diciembre, y el de setiembre tardó 28 días. Vence si pasan 75 sin otro.
CLINICAS = Fuente("clinicas-camas", "SUSALUD", "Recursos de salud de cada establecimiento: camas de los privados", AVISO,
                  "Información pública (Ley N° 27806)", "reporte", 75 * 24, "salud")
CADA_HORAS = 6
_ARCHIVO = re.compile(r"Consulta_A_Recursos_Salud_(\d{4})_(\d{1,2})\.csv$")
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre", "diciembre")
COLUMNAS = {"ANHO", "MES", "DEPARTAMENTO", "SECTOR", "CO_IPRESS", "CA_CAMAS"}
#: Código → hospital que EsSalud ya cuenta en su libro.
DE_ESSALUD = {"00018319": "Alberto Barton", "00018580": "Guillermo Kaelin"}
#: La clínica privada más grande tenía 186 camas. Una chica de Lima informó 220 601 durante ocho meses: más de esto no es una cantidad de camas.
TOPE = 300
#: El archivo de noviembre de 2026 trae 5 450 filas, 603 privadas. Con menos de estas llegó cortado.
MINIMO, MINIMO_PRIVADAS = 4000, 400


# --- El archivo ----------------------------------------------------------------------------------------------------------

def _filas(cuerpo: bytes) -> list[dict]:
    try:
        lector_csv = csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig"), newline=""), delimiter=";")
        filas = list(lector_csv)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise FuenteCaida("su archivo de camas no se pudo leer", str(exc)[:120]) from exc
    if falta := COLUMNAS - set(lector_csv.fieldnames or []):
        raise FuenteCaida(f"su archivo ya no trae la columna {min(falta)}")
    if any(None in f or None in f.values() for f in filas):
        raise FuenteCaida("su archivo trae una fila con columnas de más o de menos")
    return filas


def _completas(filas: list[dict]) -> list[dict]:
    """Las del sector privado, si el archivo llegó entero."""
    suyas = [f for f in filas if f["SECTOR"].strip() == "PRIVADO"]
    if len(filas) < MINIMO or len(suyas) < MINIMO_PRIVADAS:
        raise FuenteCaida(f"su archivo llegó incompleto: {len(filas)} filas, {len(suyas)} privadas")
    return suyas


def _privadas(filas: list[dict], mes: tuple[int, int]) -> list[dict]:
    if any((f["ANHO"], f["MES"].lstrip("0")) != (str(mes[0]), str(mes[1])) for f in filas):
        raise FuenteCaida("su archivo trae filas de otro mes")
    suyas = _completas(filas)
    if len({f["CO_IPRESS"] for f in suyas}) != len(suyas):
        raise FuenteCaida("su archivo repite un establecimiento privado")
    return [f for f in suyas if f["CO_IPRESS"] not in DE_ESSALUD]


def _camas(valor: str) -> Optional[int]:
    """Las camas de una fila; 0 si trae un código («NE_0001») en vez de un número, y ``None`` si no puede ser una cantidad de camas."""
    if valor.startswith("NE_"):
        return 0
    return int(valor) if re.fullmatch(r"\d{1,3}", valor) and int(valor) <= TOPE else None


def lee_archivo(cuerpo: bytes, mes: tuple[int, int]) -> dict:
    """Por lugar, [camas, establecimientos con camas]. ``raras``: los códigos de las filas que no se cuentan por su cantidad."""
    lugares, raras = {"PE": [0, 0]}, []
    for f in _privadas(_filas(cuerpo), mes):
        n = _camas(f["CA_CAMAS"].strip())
        if n is None:
            raras.append(f["CO_IPRESS"])
        elif n:
            for donde in ("PE", codigo_dep(f["DEPARTAMENTO"])):
                suyo = lugares.setdefault(donde, [0, 0])
                suyo[0] += n
                suyo[1] += 1
    if not lugares["PE"][0]:
        raise FuenteCaida("su archivo no trae ninguna cama en los privados")
    return {"mes": list(mes), "lugares": dict(sorted(lugares.items())), "raras": sorted(raras)}


# --- De la rama del Perú al indicador ------------------------------------------------------------------------------------

def _copia(ctx: Contexto) -> tuple[tuple[int, int], dict]:
    """(mes, entrada del índice del recolector) del archivo del mes más nuevo que llegó."""
    indice = _json(ctx.pedir("peru-indice", f"{RAMA}index.json"), "el índice del equipo en el Perú")
    suyas = [((int(m[1]), int(m[2])), e) for e in campo(indice, "entries") if (m := _ARCHIVO.search(e.get("url") or "")) and e.get("file")]
    if not suyas:
        raise FuenteCaida("no llegó la última edición", "el recolector del Perú todavía no trae el archivo de recursos de SUSALUD")
    return max(suyas, key=lambda x: x[0])


@lru_cache(maxsize=1)
def lector() -> str:
    """Huella del código que lee el archivo. Si cambia, se vuelve a leer: una corrección tiene que llegar también al mes ya publicado."""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]


def _lee(ctx: Contexto, g: Optional[dict]) -> dict:
    """Lo leído. ``falla``: por qué el archivo es una copia de otra noche, o ``None`` si el recolector lo bajó en la última."""
    mes, copia = _copia(ctx)
    vieja = _fallo(copia)
    falla = f"el equipo en el Perú no pudo bajar el archivo esta noche: {vieja}" if vieja else None
    if g and (g["sha256"], g["lector"]) == (copia["sha256"], lector()):
        return {**g, "falla": falla}
    if g and mes < tuple(g["mes"]):
        raise FuenteCaida("lo último que trajo el equipo en el Perú es de un mes anterior")
    cuerpo = ctx.pedir("clinicas-camas.csv", RAMA + copia["file"])
    if hashlib.sha256(cuerpo).hexdigest() != copia["sha256"]:  # GitHub guarda cada archivo unos minutos: puede ser el de antes
        raise FuenteCaida("el archivo y el índice del equipo en el Perú no son de la misma noche")
    return {"sha256": copia["sha256"], "lector": lector(), "falla": falla, **lee_archivo(cuerpo, mes)}


def _guardado(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """(lo leído, avisos). Si el archivo nuevo no llega o no se entiende, sigue el anterior con su mes, y la falla se repite hasta que se vuelva a mirar."""
    g = ctx.estado.get("clinicas")
    if not (reciente(g, "mirado", ctx.ahora, CADA_HORAS) and g["miro"] == lector()):
        try:
            g = _lee(ctx, g)
        except FuenteCaida as exc:
            if not g:
                raise
            g = {**g, "falla": f"se sigue con el mes anterior: {exc}"}
        g = ctx.estado["clinicas"] = {**g, "mirado": iso(ctx.ahora), "miro": lector()}
    return g, [("tablero-fuente-caida", g["falla"])] if g["falla"] else []


def _nombre(n: int, cual: str) -> str:
    return f"Camas en {n} {'establecimiento privado' if n == 1 else 'establecimientos privados'}, {cual}"


def camas(ctx: Contexto) -> Lectura:
    g, avisos = _guardado(ctx)
    anio, mes = g["mes"]
    hasta = datetime.combine(date(anio, mes, monthrange(anio, mes)[1]), time(23, 59, 59), LIMA).astimezone(UTC)
    cual = f"{_MESES[mes - 1]} de {anio}"
    tarde = f"El último archivo leído es el de {cual}" if horas(ctx.ahora, hasta) > CLINICAS.max_horas else None
    if g["raras"]:
        avisos = [*avisos, ("tablero-fila-ilegible", f"establecimientos privados con una cantidad de camas imposible, no se cuentan: {', '.join(g['raras'])}")]
    filas = [indicador(f"clinicas-camas:{k}", "salud", _nombre(n, cual), "camas", CLINICAS, ambito(k), todas, hasta, atrasado=tarde)
             for k, (todas, n) in g["lugares"].items()]
    return Lectura(filas, hasta, None, tarde or f"{g['lugares']['PE'][1]} establecimientos privados, {cual}", avisos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(CLINICAS, camas)]
