"""Cortes de agua potable en curso, en todo el país: el registro de interrupciones de la SUNASS.

Cada empresa de agua anota ahí sus cortes, programados e imprevistos, con la hora en que prevé reponer el servicio. Un
corte cuenta como «en curso» entre su inicio y esa hora **prevista**: el registro no confirma que el agua haya vuelto.

La búsqueda es un formulario público, sin sesión ni verificación. El último mes pesa 12 MB y tarda 21 s, así que solo se
pide entero una vez al día; en las demás corridas se piden los tres últimos días (1 MB) y se conservan los cortes más
viejos que siguen abiertos.
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timedelta
from typing import Callable, Optional

from ..textnorm import fold
from .ext_base import (LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, codigo_dep, departamentos,
                       desde_iso, enviar, horas, hueco, indicador, iso)

BASE = "https://aplicaciones.sunass.gob.pe/Interrupciones"
PAGINA, BUSCAR = f"{BASE}/consultaInterrupcion.html", f"{BASE}/buscarInterrupcion.html"
#: La hora del dato es la del último corte anotado. En diciembre se anotan unos 45 al día: 24 horas sin ninguno es una falla.
SUNASS = Fuente("sunass-cortes", "SUNASS", "Registro de interrupciones del servicio", PAGINA,
                "Información pública (Ley N° 27806)", "reporte", 24, "agua")
DIAS_CORTOS, DIAS_LARGOS, TOPE_FILAS = 3, 31, 5000
#: Las columnas que se leen y su título, sin tildes. Si se mueven, la tabla entera deja de valer.
_COLUMNAS = {1: "codigo", 3: "region", 6: "estado", 7: "fecha/hora de registro preliminar", 9: "fecha/hora de inicio",
             10: "fecha/hora prevista de restablecimiento", 11: "fecha/hora prevista de reapertura",
             13: "servicio afectado"}
_ESTADOS = ("completo", "incompleto", "anulado")
#: La «región» es la oficina de la SUNASS: Áncash tiene dos.
_OFICINAS = {"HUARAZ": "02", "CHIMBOTE": "02"}
CALLAO = "07"


def _pregunta(desde: str, hasta: str) -> dict:
    """Los campos del formulario: solo agua potable, por fecha de inicio."""
    todos = {k: "-1" for k in ("odBusqueda", "epsBusqueda", "sedeBusqueda", "estadoBusqueda", "tipoInterrupcionBusqueda")}
    return {"pagina": "1", "limite": str(TOPE_FILAS), "txtFilter": "", **todos, "tipoServicioBusqueda": "1",
            "fechaRegistroDesde": "", "fechaRegistroHasta": "", "fechaInicioDesde": desde, "fechaInicioHasta": hasta}


def busca(dias: int) -> Callable:
    """El diálogo con el buscador: primero su página, con las reglas del observatorio (robots.txt, verificaciones)."""
    def dialogo(fetcher, _url: str) -> bytes:
        fetcher.get([PAGINA], archive=False)
        hoy = datetime.now(LIMA)
        r = enviar(fetcher, BUSCAR, data=_pregunta(f"{hoy - timedelta(days=dias):%d/%m/%Y}", f"{hoy:%d/%m/%Y}"))
        if r.status_code != 200:
            raise FuenteCaida(f"su buscador respondió HTTP {r.status_code}")
        return r.content
    return dialogo


DIALOGOS = {"sunass-cortos.html": busca(DIAS_CORTOS), "sunass-largos.html": busca(DIAS_LARGOS)}


# --- La tabla de resultados ----------------------------------------------------------------------------------------------

def _textos(fila: str, etiqueta: str) -> list[str]:
    celdas = re.findall(rf"<{etiqueta}\b[^>]*>(.*?)</{etiqueta}>", fila, re.S)
    return [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", c)).split()) for c in celdas]


def _hora(texto: str, formato: str = "%d/%m/%y %H:%M") -> datetime:
    try:
        return datetime.strptime(texto, formato).replace(tzinfo=LIMA).astimezone(UTC)
    except ValueError as exc:
        raise FuenteCaida(f"una hora del registro no se lee: {texto[:30]!r}") from exc


def _departamento(oficina: str) -> str:
    return _OFICINAS.get(oficina) or codigo_dep(oficina)


def _corte(celdas: list[str]) -> Optional[dict]:
    """Un corte, o ``None`` si está anulado."""
    if len(celdas) != 18:
        raise FuenteCaida(f"el registro trae una fila de {len(celdas)} columnas")
    if fold(celdas[6]) not in _ESTADOS or fold(celdas[13]) != "agua potable":
        raise FuenteCaida(f"un corte trae un estado o servicio desconocido: {celdas[6][:20]!r}, {celdas[13][:20]!r}")
    if fold(celdas[6]) == "anulado":
        return None
    # Las dos horas previstas no siempre coinciden: vale la más tardía.
    return {"dep": _departamento(celdas[3]), "inicio": iso(_hora(celdas[9])),
            "fin": iso(max(_hora(celdas[10]), _hora(celdas[11]))), "anotado": iso(_hora(celdas[7], "%d/%m/%y %H:%M:%S"))}


def _filas(pagina: str) -> list[list[str]]:
    """Las filas del registro. La página trae otras tablas (los adjuntos): una del registro lleva su código de seis cifras."""
    todas = (_textos(f, "td") for f in re.findall(r"<tr\b.*?</tr>", pagina, re.S))
    return [c for c in todas if len(c) > 1 and re.fullmatch(r"\d{6}", c[1])]


def _completa(pagina: str, filas: list) -> None:
    """Las columnas en su sitio y todas las filas que la página dice tener."""
    titulos = [fold(t) for t in _textos(pagina, "th")]
    if len(titulos) != 18 or any(titulos[i] != t for i, t in _COLUMNAS.items()):
        raise FuenteCaida("la tabla del registro cambió de columnas")
    total = re.search(r"Mostrando \d+ - \d+ de (\d+) registros", pagina)
    dice = int(total[1]) if total else None
    if not filas or dice != len(filas):
        raise FuenteCaida(f"el registro dice tener {'un total ilegible de' if dice is None else dice} cortes y llegaron {len(filas)}")


def tabla(cuerpo: bytes) -> dict[str, dict]:
    """Código → corte, sin los anulados."""
    pagina = cuerpo.decode("utf-8", errors="replace")
    filas = _filas(pagina)
    _completa(pagina, filas)
    leidos = {c[1]: _corte(c) for c in filas}
    return {k: c for k, c in leidos.items() if c}


# --- La memoria y el indicador -------------------------------------------------------------------------------------------

def _conocidos(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """La lista del último mes. Una vez al día se rehace: una empresa puede haber cambiado la hora de un corte viejo."""
    guardado = ctx.estado.get("sunass")
    if guardado and horas(ctx.ahora, desde_iso(guardado["completa"])) < 24:
        return guardado, []
    try:
        return {"completa": iso(ctx.ahora), "cortes": tabla(ctx.pedir("sunass-largos.html", BUSCAR))}, []
    except FuenteCaida as exc:
        if not guardado:  # sin memoria faltarían los cortes viejos que siguen abiertos
            raise
        return guardado, [("tablero-fuente-caida", f"no llegó el registro del último mes: {exc}")]


def _cortes(ctx: Contexto) -> tuple[dict[str, dict], list[tuple[str, str]]]:
    guardado, dichos = _conocidos(ctx)
    recientes = tabla(ctx.pedir("sunass-cortos.html", BUSCAR))
    desde = iso(ctx.ahora - timedelta(days=DIAS_CORTOS))
    # Uno reciente que ya no figura fue anulado; uno viejo se conserva hasta la hora en que prevé terminar.
    todos = {k: c for k, c in guardado["cortes"].items() if c["inicio"] < desde} | recientes
    abiertos = {k: c for k, c in todos.items() if c["fin"] > iso(ctx.ahora)}
    ctx.estado["sunass"] = {"completa": guardado["completa"], "cortes": abiertos}
    return todos, dichos


def _en_curso(corte: dict, ahora: datetime) -> bool:
    return desde_iso(corte["inicio"]) <= ahora < desde_iso(corte["fin"])


def cortes_de_agua(ctx: Contexto) -> Lectura:
    todos, dichos = _cortes(ctx)
    hasta = min(max(desde_iso(c["anotado"]) for c in todos.values()), ctx.ahora)
    tarde = "Nadie anota un corte desde hace más de un día: el registro puede estar detenido"
    tarde = tarde if horas(ctx.ahora, hasta) > SUNASS.max_horas else None
    abiertos = [c["dep"] for c in todos.values() if _en_curso(c, ctx.ahora)]
    out = [indicador("agua-cortes:PE", "agua", "Cortes de agua en curso", "cortes", SUNASS, dict(PERU), len(abiertos), hasta,
                     atrasado=tarde)]
    for d in departamentos():
        if d == CALLAO:
            out.append(hueco(f"agua-cortes:{d}", "agua", "Cortes de agua en curso", "cortes", SUNASS, ambito(d),
                             "El registro cuenta los cortes del Callao dentro de Lima"))
            continue
        out.append(indicador(f"agua-cortes:{d}", "agua", "Cortes de agua en curso", "cortes", SUNASS, ambito(d),
                             abiertos.count(d), hasta, atrasado=tarde))
    return Lectura(out, hasta, None, tarde or "Según la hora de reposición que prevé cada empresa, sin confirmar", dichos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(SUNASS, cortes_de_agua)]
