"""Diarreas (EDA), infecciones respiratorias (IRA) y leptospirosis: los boletines semanales en PDF del CDC Perú.

La página de vigilancia enlaza la última edición de cada sala (``…/sala/2026/SE48/edas.pdf``). De la de diarreas se lee la
tabla por departamento, que tiene que sumar el total que dice el texto; la de respiratorias solo trae el total del país.

* Son **episodios**, no personas: una persona puede tener varios en el año. Por eso no llevan la regla de 1 a 4; las
  muertes sí, y solo se dan las del país.
* Las respiratorias son solo de **menores de 5 años**, aunque el texto del total diga «en el país»: con su razón de 7494,53
  por 10 mil habitantes, 1 674 222 episodios salen de 2,2 millones de personas. Se comprueba en cada edición.
* El de leptospirosis pesa 5,4 MB y tardó 7 min 34 s (24 de diciembre de 2026): no cabe en la corrida de cada hora. Lo baja
  ``ext_lento`` una vez por edición y aquí se lee de la memoria. Son casos, dos de cada tres probables, no confirmados.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time
from typing import Callable, Optional

from ..documentos import pdf_text
from .ext_base import (LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, codigo_dep, departamentos, horas,
                       indicador)
from .ext_salud import fechas_se

PAGINA = "https://www.dge.gob.pe/portalnuevo/vigilancia-epidemiologica/"
#: La semana cierra el sábado y su boletín salió 10 a 12 días después (SE 44 a 48 de 2026): lo normal es ver hasta 19 días
#: de atraso. Con 21 ya faltó una edición.
MAX_HORAS = 21 * 24


def _fuente(id_: str, producto: str) -> Fuente:
    return Fuente(id_, "MINSA, CDC Perú", producto, PAGINA, "Información pública (Ley N° 27806)", "reporte", MAX_HORAS, "salud")


EDA = _fuente("cdc-diarreas", "Boletín semanal de enfermedades diarreicas agudas")
IRA = _fuente("cdc-respiratorias", "Boletín semanal de infecciones respiratorias en menores de 5 años")
LEPTO = _fuente("cdc-leptospirosis", "Boletín semanal de leptospirosis")

#: Marcas de agua que el PDF mezcla con el texto.
_MARCA = re.compile(r"(?<!\S)(?:MINSA(?:SA)?|\.*CDC)\.?(?!\S)")
_FILA = re.compile(r"(?P<dep>[A-ZÑÁÉÍÓÚ]+(?: [A-ZÑÁÉÍÓÚ]+)*|Perú) (?P<total>\d+) [\d,]+ (?P<tasa>\d+,\d) (?P<acuosa>\d+) [\d,]+ "
                   r"(?P<disenterica>\d+) [\d,]+ (?P<muertes>\d+)(?!\S)")


def _entero(t: str, patron: str, que: str) -> int:
    m = re.search(patron, t)
    if not m:
        raise FuenteCaida(f"el boletín ya no dice {que}")
    return int(m[1])


def texto(cuerpo: bytes) -> str:
    if not cuerpo.startswith(b"%PDF"):
        raise FuenteCaida("en lugar del boletín en PDF respondió otra cosa")
    return " ".join(_MARCA.sub(" ", pdf_text(cuerpo)).split())


def pais(t: str, anio: int, semana: int, mal: str) -> dict[str, int]:
    """Los episodios del año hasta esa semana y los del mismo periodo del año anterior."""
    casos = _entero(t, rf"Hasta la SE {semana} ?- ?{anio}, se han(?: notificado)? (\d+) episodios", f"el total hasta la SE {semana} de {anio}")
    antes = _entero(t, rf"En el {anio - 1}, en el mismo periodo, se notificó (\d+) episodios", f"el total del {anio - 1}")
    if not re.search(rf"episodios.{{0,80}}\b{antes} {casos}\b", t):
        raise FuenteCaida(f"los totales de {mal} del texto no son los de su tabla de años")
    return {"casos": casos, "antes": antes}


#: Niños menores de 5 años en el Perú, con margen: si la razón se calculó con otra población, el nombre del indicador miente.
_MENORES_DE_5 = (1_500_000, 3_500_000)


def lee_ira(t: str, anio: int, semana: int) -> dict:
    d = pais(t, anio, semana, "respiratorias")
    razon = re.search(r"la razón es de (\d+,\d+) (?:casos|episodios) por 10 mil", t)
    poblacion = d["casos"] / float(razon[1].replace(",", ".")) * 10_000 if razon else 0
    if not _MENORES_DE_5[0] < poblacion < _MENORES_DE_5[1]:
        raise FuenteCaida("la razón del boletín ya no es la de los menores de 5 años")
    return d


def _por_departamento(t: str) -> tuple[dict[str, int], dict[str, int]]:
    """(departamento → episodios, la fila del Perú)."""
    filas, total = {}, {}
    for m in _FILA.finditer(t):
        n = {k: int(m[k]) for k in ("total", "acuosa", "disenterica", "muertes")}
        if n["acuosa"] + n["disenterica"] != n["total"]:
            raise FuenteCaida(f"las formas clínicas de {m['dep']} no suman su total")
        if m["dep"] == "Perú":
            total = n
        else:
            filas[codigo_dep(m["dep"])] = n["total"]
    return filas, total


def lee_eda(t: str, anio: int, semana: int) -> dict:
    d = pais(t, anio, semana, "diarreas")
    muertes = _entero(t, r"Se han reportado (\d+) muertes por EDA", "las muertes")
    filas, total = _por_departamento(t)
    if len(filas) != len(departamentos()):
        raise FuenteCaida(f"la tabla por departamento trae {len(filas)} de {len(departamentos())}")
    if (sum(filas.values()), total.get("total"), total.get("muertes")) != (d["casos"], d["casos"], muertes):
        raise FuenteCaida("la tabla por departamento no suma el total que dice el texto")
    return {**d, "muertes": muertes, "departamentos": filas}


def lee_lepto(t: str, anio: int, semana: int) -> dict:
    """Los totales del país, cada uno comprobado con otra frase del boletín: los casos se dicen dos veces y las muertes
    llevan su detalle por departamento."""
    hasta = f"Hasta la SE {semana} - {anio},?"
    casos = _entero(t, rf"{hasta} se notificaron (\d+) casos de leptospirosis", f"los casos hasta la SE {semana} de {anio}")
    if casos != _entero(t, rf"{hasta} se han notificado (\d+) casos de leptospirosis", "los casos junto a su tasa"):
        raise FuenteCaida("el boletín da dos totales de casos distintos")
    muertes = _entero(t, r"Se notificaron (\d+) defunciones", "las muertes")
    detalle = re.search(r"defunciones, procedentes de los departamentos de ([^.]*)\.", t)
    if muertes != sum(int(n) for n in re.findall(r"\((\d+)\)", detalle[1] if detalle else "")):
        raise FuenteCaida("las muertes por departamento no suman el total que dice el texto")
    m = re.search(rf"{hasta} se observa una? (reducción|incremento|aumento) del (\d+(?:,\d+)?) ?% con respecto al mismo periodo", t)
    if not m:
        raise FuenteCaida("el boletín ya no compara con el año anterior")
    cambio = float(m[2].replace(",", "."))
    return {"casos": casos, "muertes": muertes, "cambio": -cambio if m[1] == "reducción" else cambio}


def _enlace(ctx: Contexto, sala: str) -> tuple[str, int, int]:
    """(dirección, año, semana) de la edición más nueva que enlaza la página. La página se pide una vez por corrida."""
    if "cdc-vigilancia" not in ctx.capas:
        ctx.capas["cdc-vigilancia"] = ctx.pedir("cdc-vigilancia.html", PAGINA).decode("utf-8", errors="replace")
    patron = rf"https?://www\.dge\.gob\.pe/portal/docs/vigilancia/sala/(\d{{4}})/SE(\d\d)/{sala}\.pdf"
    ediciones = [(int(m[1]), int(m[2]), m[0]) for m in re.finditer(patron, ctx.capas["cdc-vigilancia"])]
    if not ediciones:
        raise FuenteCaida("su página ya no enlaza el boletín")
    anio, semana, url = max(ediciones)
    return url, anio, semana


def _edicion(ctx: Contexto, sala: str, lee: Callable[[str, int, int], dict]) -> tuple[dict, list[tuple[str, str]]]:
    """(edición, avisos). El PDF se baja solo si hay uno nuevo; si no llega o no se entiende, sigue el anterior con su fecha."""
    guardada = ctx.estado.get(f"cdc-{sala}")
    try:
        url, anio, semana = _enlace(ctx, sala)
        if not guardada or guardada["url"] != url:
            datos = lee(texto(ctx.pedir(f"cdc-{sala}.pdf", url)), anio, semana)
            guardada = ctx.estado[f"cdc-{sala}"] = {"url": url, "anio": anio, "semana": semana, **datos}
    except FuenteCaida as exc:
        if not guardada:
            raise
        return guardada, [("tablero-fuente-caida", f"se sigue con la edición anterior: {exc}")]
    return guardada, []


class _Boletin:
    """Los indicadores de una edición: todos con su semana, su fecha de cierre y el enlace al PDF en el del país."""

    def __init__(self, ctx: Contexto, fuente: Fuente, edicion: dict):
        fin: date = fechas_se(edicion["anio"], edicion["semana"])[1]
        self.fuente, self.e = fuente, edicion
        self.hasta = datetime.combine(fin, time(23, 59, 59), LIMA).astimezone(UTC)
        self.periodo = f"{edicion['anio']}, hasta la SE {edicion['semana']}"
        tarde = horas(ctx.ahora, self.hasta) > fuente.max_horas
        self.atrasado: Optional[str] = f"El último boletín llega hasta el {fin.day:02d}/{fin.month:02d}" if tarde else None

    def dato(self, id_: str, nombre: str, unidad: str, valor, codigo: str = "PE") -> dict:
        nacional = codigo == "PE"
        return indicador(f"{id_}:{codigo}", "salud", nombre, unidad, self.fuente, dict(PERU) if nacional else ambito(codigo),
                         valor, self.hasta, enlace=self.e["url"] if nacional else None, atrasado=self.atrasado)

    def pais(self, prefijo: str, que: str) -> list[dict]:
        casos, antes = self.e["casos"], self.e["antes"]
        return [self.dato(f"{prefijo}-casos", f"Episodios de {que} de {self.periodo}", "episodios", casos),
                self.dato(f"{prefijo}-cambio", f"Episodios de {que} frente al mismo periodo de {self.e['anio'] - 1}", "%",
                          round((casos - antes) / antes * 100, 1))]


def _personas(dato: dict) -> dict:
    """Un total de 1 a 4 personas no se publica."""
    if 0 < dato["valor"] < 5:
        dato |= {"valor": None, "estado": "sin_dato", "datosHasta": None, "motivo": "Menos de 5 personas: no se da el número"}
    return dato


def diarreas(ctx: Contexto) -> Lectura:
    edicion, dichos = _edicion(ctx, "edas", lee_eda)
    b = _Boletin(ctx, EDA, edicion)
    muertes = _personas(b.dato("diarreas-muertes", f"Muertes por diarrea de {b.periodo}, con las que se investigan", "personas",
                               edicion["muertes"]))
    por_dep = [b.dato("diarreas-casos", f"Episodios de diarrea de {b.periodo}", "episodios", n, d)
               for d, n in sorted(edicion["departamentos"].items())]
    return Lectura([*b.pais("diarreas", "diarrea"), muertes, *por_dep], b.hasta, None, b.atrasado, dichos)


def respiratorias(ctx: Contexto) -> Lectura:
    edicion, dichos = _edicion(ctx, "iras", lee_ira)
    b = _Boletin(ctx, IRA, edicion)
    return Lectura(b.pais("respiratorias", "infección respiratoria en menores de 5 años"), b.hasta, None, b.atrasado, dichos)


def baja_lepto(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """La edición más nueva, bajada si hace falta. Solo para ``ext_lento``, que tiene tiempo."""
    return _edicion(ctx, "leptospirosis", lee_lepto)


def _otra_lepto(ctx: Contexto, edicion: dict) -> list[tuple[str, str]]:
    """Si la página ya enlaza una edición más nueva que la bajada: sin mirar, ese atraso nuestro parecería del CDC."""
    try:
        _, anio, semana = _enlace(ctx, "leptospirosis")
    except FuenteCaida as exc:
        return [("tablero-fuente-caida", f"se sigue con la edición anterior: {exc}")]
    if (anio, semana) <= (edicion["anio"], edicion["semana"]):
        return []
    return [("tablero-edicion-pendiente", f"la edición de la SE {semana} de {anio} ya salió y se baja una vez al día")]


def leptospirosis(ctx: Contexto) -> Lectura:
    edicion = ctx.estado.get("cdc-leptospirosis")
    if not edicion:
        raise FuenteCaida("su boletín se baja aparte, una vez al día, y todavía no llegó")
    b = _Boletin(ctx, LEPTO, edicion)
    filas = [_personas(b.dato("leptospirosis-casos", f"Casos de leptospirosis de {b.periodo}, con los probables", "personas", edicion["casos"])),
             _personas(b.dato("leptospirosis-muertes", f"Muertes por leptospirosis de {b.periodo}", "personas", edicion["muertes"])),
             b.dato("leptospirosis-cambio", f"Casos de leptospirosis frente al mismo periodo de {edicion['anio'] - 1}", "%", edicion["cambio"])]
    return Lectura(filas, b.hasta, None, b.atrasado, _otra_lepto(ctx, edicion))


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(EDA, diarreas), (IRA, respiratorias), (LEPTO, leptospirosis)]
