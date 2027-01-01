"""Camas de los hospitales de EsSalud: cuántas tuvo en promedio el último mes publicado y cuántas estuvieron ocupadas.

EsSalud sube cada mes a gob.pe el libro «EsSalud en Cifras», con una hoja por variable y una fila por hospital. Se leen tres: camas
hospitalarias, días cama disponible y pacientes día. Las camas ocupadas en promedio son los pacientes día entre los días del mes.

* **Es la capacidad de un mes, no lo que hay libre hoy.** No se suma con las camas del MINSA (``ext_camas``), que son de esta mañana.
* **Las columnas se buscan por su mes, no por su lugar.** En el libro de noviembre de 2026 la hoja de días cama trae mayo antes que
  abril y diciembre antes que noviembre: leída por posición, noviembre salía con cero.
* **Una red no es un departamento.** La de Lambayeque atiende también en Cajamarca y La Libertad, y las tres de Lima, en el Callao. En esas
  se mira cada hospital; uno que no está en la lista cuenta para el país, no para un departamento, y se avisa.
"""

from __future__ import annotations

import hashlib
import re
from calendar import monthrange
from collections import Counter
from datetime import date, datetime, time
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterator, Optional

from .. import cenepred_escenario
from ..cenepred_escenario import sheets
from ..feeds import FormatChanged
from ..textnorm import fold
from .ext_base import LIMA, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, horas, indicador, iso, numero, reciente

PAGINA = "https://www.gob.pe/institucion/essalud/colecciones/50032-estadistica-institucional"
#: El de noviembre de 2026 salió el 11 de diciembre. Vence si pasan dos meses sin otro.
ESSALUD = Fuente("essalud-camas", "EsSalud", "EsSalud en Cifras: camas de hospital de cada mes", PAGINA, "Información pública (Ley N° 27806)",
                 "reporte", 62 * 24, "salud")
#: Cada cuánto se miran sus páginas: el robot corre cada 15 minutos y el libro sale una vez al mes.
CADA_HORAS = 12
NOMBRE = "Camas de hospital de EsSalud ocupadas, promedio de"
_ANIO = re.compile(r"/institucion/essalud/informes-publicaciones/\d+-essalud-en-cifras-informativo-mensual-(\d{4})(?=[\"?])")
_LIBRO = re.compile(r"https://cdn\.www\.gob\.pe/uploads/document/file/(\d+)/\d+-essalud-en-cifras-informativo-mensual-[a-z0-9-]+\.xlsx(?:\?v=\d+)?")
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre", "diciembre")
_MES = re.compile(rf"datos (preliminar|definitiv)[a-z]* al mes de ({'|'.join(_MESES)}|septiembre) (\d{{4}})")
CAMAS, DIAS, PACIENTES = "camas hospitalarias", "dias cama disponible", "pacientes dias"
#: Entre las camas y los días cama que publica: con un mes corrido de columna se apartan más.
TOLERA = 0.02

#: Red → departamento, si todos sus hospitales están en uno solo.
REDES = {
    "amazonas": "01", "ancash": "02", "huaraz": "02", "apurimac": "03", "arequipa": "04", "ayacucho": "05", "cajamarca": "06", "jaen": "06",
    "cusco": "08", "huancavelica": "09", "huanuco": "10", "ica": "11", "junin": "12", "la libertad": "13", "incor": "15", "loreto": "16",
    "madre de dios": "17", "moquegua": "18", "pasco": "19", "piura": "20", "puno": "21", "juliaca": "21", "moyobamba": "22", "tarapoto": "22",
    "tacna": "23", "tumbes": "24", "ucayali": "25"}
#: Red con hospitales en varios → cómo empieza el nombre de cada uno → departamento, según su dirección en el RENIPRESS del 31 de diciembre de 2026.
MIXTAS = {
    "lambayeque": {"agustin arbulu": "14", "almanzor aguinaga": "14", "luis enrique heysen": "14", "naylamp": "14", "hospital clinico tuman": "14",
                   "chepen": "13", "chota": "06", "cutervo": "06"},
    "red prestacional rebagliati": {"canete": "15", "carlos alcantara": "15", "edgardo rebagliati": "15", "guillermo kaelin": "15", "suarez": "15",
                                    "uldarico rocca": "15", "hosp.esp.q.sanjuan": "15"},
    "red prestacional almenara": {"aurelio diaz": "15", "guillermo almenara": "15", "hospital de emergencias": "15", "jorge voto": "15",
                                  "ramon castilla": "15", "san isidro": "15", "vitarte": "15"},
    "red prestacional sabogal": {"alberto leopoldo barton": "07", "alberto sabogal": "07", "lima norte-callao": "07", "gustavo lanatta": "15",
                                 "marino molina": "15", "octavio mongrut": "15", "hospital especialidades quirurgicas canta callao": "15"}}


# --- El libro ------------------------------------------------------------------------------------------------------------

def _mes_de(filas: list[list]) -> tuple[date, bool]:
    """(primer día del mes, si es preliminar), del título de la hoja."""
    m = next((m for f in filas[:12] if f and (m := _MES.search(fold(str(f[0] or ""))))), None)
    if not m:
        raise FuenteCaida("el libro ya no dice hasta qué mes llega")
    return date(int(m[3]), _MESES.index(m[2].replace("septiembre", "setiembre")) + 1, 1), m[1] == "preliminar"


def _columna(filas: list[list], mes: date) -> tuple[int, int]:
    """(fila del encabezado, columna de ese mes)."""
    titulo = f"suma de {mes:%Y%m}"
    for n, f in enumerate(filas):
        if [fold(str(x or "")) for x in f[:2]] == ["red", "centro"]:
            suyas = [k for k, x in enumerate(f) if fold(str(x or "")) == titulo]
            if len(suyas) != 1:
                break
            return n, suyas[0]
    raise FuenteCaida(f"el libro ya no trae la columna de {_MESES[mes.month - 1]}")


def _valores(filas: list[list], mes: date) -> Iterator[tuple[str, str, int]]:
    """(red, hospital, cantidad) de cada fila con nombre. En las de una red y en la del total, el hospital va vacío."""
    cabeza, k = _columna(filas, mes)
    red = ""
    for f in filas[cabeza + 1:]:
        nombres = [fold(str(x or "")) for x in [*f, None, None][:2]]
        if any(nombres):
            red = nombres[0] or red
            n = numero((f[k] if k < len(f) else None) or 0, "camas de EsSalud")
            if n < 0 or n != int(n):
                raise FuenteCaida("una cantidad de camas no es válida")
            yield red, nombres[1], int(n)


def _hoja(filas: list[list], mes: date) -> dict[tuple[str, str], int]:
    """(red, hospital) → cantidad. Sus sumas tienen que dar las de cada red y la del país."""
    salen, redes, suma = {}, {}, Counter()
    for red, centro, n in _valores(filas, mes):
        donde, clave = (salen, (red, centro)) if centro else (redes, red)
        if clave in donde:
            raise FuenteCaida("el libro repite una red o un hospital")
        donde[clave] = n
        suma[red] += n if centro else 0
    total = redes.pop("total general", None)
    if not total or total != sum(salen.values()) or any(suma[r] != n for r, n in redes.items()):
        raise FuenteCaida("los hospitales del libro no suman su total")
    return salen


def departamento(red: str, centro: str) -> Optional[str]:
    """El departamento de un hospital, o ``None`` si es nuevo en una red que atiende en varios."""
    if red in REDES:
        return REDES[red]
    if red not in MIXTAS:
        raise FuenteCaida("el libro trae una red que no conocemos", repr(red[:40]))
    return next((dep for empieza, dep in MIXTAS[red].items() if centro.startswith(empieza)), None)


def _por_lugar(camas: dict, pacientes: dict) -> tuple[dict[str, list[int]], list[str]]:
    """(lugar → [camas, pacientes día], hospitales sin departamento)."""
    lugares, sueltos = {"PE": [sum(camas.values()), sum(pacientes.values())]}, []
    for (red, centro), n in camas.items():
        dep = departamento(red, centro)
        if dep is None:
            sueltos.append(centro)
            continue
        suyo = lugares.setdefault(dep, [0, 0])
        suyo[0] += n
        suyo[1] += pacientes[red, centro]
    return lugares, sorted(sueltos)


def _hojas(cuerpo: bytes) -> dict[str, list[list]]:
    try:
        todas = {fold(nombre): filas for nombre, filas in sheets(cuerpo).items()}
    except FormatChanged as exc:
        raise FuenteCaida("su libro de Excel no se pudo leer", str(exc)) from exc
    if falta := [h for h in (CAMAS, DIAS, PACIENTES) if h not in todas]:
        raise FuenteCaida(f"el libro ya no trae la hoja «{falta[0]}»")
    return {h: todas[h] for h in (CAMAS, DIAS, PACIENTES)}


def lee_libro(cuerpo: bytes) -> dict:
    hojas = _hojas(cuerpo)
    meses = {_mes_de(f) for f in hojas.values()}
    if len(meses) != 1:
        raise FuenteCaida("las hojas del libro no llegan al mismo mes")
    mes, preliminar = meses.pop()
    camas, dias, pacientes = (_hoja(hojas[h], mes) for h in (CAMAS, DIAS, PACIENTES))
    if not camas.keys() == dias.keys() == pacientes.keys():
        raise FuenteCaida("las hojas del libro no traen los mismos hospitales")
    del_mes = monthrange(mes.year, mes.month)[1]
    if abs(sum(dias.values()) / del_mes / sum(camas.values()) - 1) > TOLERA:
        raise FuenteCaida("las camas del libro no cuadran con sus días cama")
    lugares, sueltos = _por_lugar(camas, pacientes)
    if any(p > c * del_mes for c, p in lugares.values()):
        raise FuenteCaida("el libro trae más pacientes que camas")
    return {"mes": mes.isoformat(), "preliminar": preliminar, "hospitales": len(camas), "sueltos": sueltos,
            "lugares": {k: [c, round(p / del_mes)] for k, (c, p) in sorted(lugares.items())}}


# --- De la página al indicador -------------------------------------------------------------------------------------------

def _enlace(ctx: Contexto) -> str:
    """El libro del año más nuevo que ya tenga uno: en enero la página del año nuevo puede estar vacía."""
    lista = ctx.pedir("essalud-lista.html", PAGINA).decode("utf-8", errors="replace")
    anios = sorted({(int(m[1]), m[0]) for m in _ANIO.finditer(lista)}, reverse=True)
    if not anios:
        raise FuenteCaida("su página ya no enlaza «EsSalud en Cifras»")
    for anio, ruta in anios[:2]:
        pagina = ctx.pedir(f"essalud-{anio}.html", f"https://www.gob.pe{ruta}").decode("utf-8", errors="replace")
        if libros := [(int(m[1]), m[0]) for m in _LIBRO.finditer(pagina)]:
            return max(libros)[1]
    raise FuenteCaida("«EsSalud en Cifras» ya no enlaza su libro")


@lru_cache(maxsize=1)
def lector() -> str:
    """Huella del código que lee el libro. Si cambia, el libro guardado se vuelve a leer: una corrección tiene que llegar también al mes ya publicado."""
    return hashlib.sha256(b"".join(Path(m).read_bytes() for m in (__file__, cenepred_escenario.__file__))).hexdigest()[:12]


def _guardado(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """(lo leído, avisos). El libro pesa 5 MB y cambia una vez al mes: se baja solo si cambió su dirección o quien lo lee. Si el nuevo no llega o no se entiende,
    sigue el anterior con su fecha, y la falla se repite en cada corrida hasta que se vuelva a mirar."""
    g = ctx.estado.get("essalud")
    if not (reciente(g, "mirado", ctx.ahora, CADA_HORAS) and g["miro"] == lector()):
        falla = None
        try:
            url = _enlace(ctx)
            if not g or (g["url"], g["lector"]) != (url, lector()):
                g = ctx.estado["essalud"] = {"url": url, "lector": lector(), **lee_libro(ctx.pedir("essalud-camas.xlsx", url))}
        except FuenteCaida as exc:
            if not g:
                raise
            falla = f"se sigue con el libro anterior: {exc}"
        g |= {"mirado": iso(ctx.ahora), "miro": lector(), "falla": falla}
    return g, [("tablero-fuente-caida", g["falla"])] if g["falla"] else []


def camas(ctx: Contexto) -> Lectura:
    g, avisos = _guardado(ctx)
    mes = date.fromisoformat(g["mes"])
    fin = mes.replace(day=monthrange(mes.year, mes.month)[1])
    hasta = datetime.combine(fin, time(23, 59, 59), LIMA).astimezone(UTC)
    cual = f"{_MESES[mes.month - 1]} de {mes.year}"
    tarde = f"El último libro leído es el de {cual}" if horas(ctx.ahora, hasta) > ESSALUD.max_horas else None
    if g["sueltos"]:
        avisos = [*avisos, ("tablero-fila-ilegible", f"hospitales de EsSalud sin departamento, cuentan solo para el país: {', '.join(g['sueltos'])}")]
    filas = [indicador(f"essalud-camas-ocupadas:{k}", "salud", f"{NOMBRE} {cual}", "camas", ESSALUD, ambito(k), ocupadas, hasta, denominador=todas,
                       atrasado=tarde) for k, (todas, ocupadas) in g["lugares"].items()]
    que = f"{g['hospitales']} establecimientos, promedio de {cual}{' (preliminar)' if g['preliminar'] else ''}"
    return Lectura(filas, hasta, None, tarde or que, avisos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(ESSALUD, camas)]
