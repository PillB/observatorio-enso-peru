"""De quién es el atraso de una fuente: cada cuánto publica, cuándo debía salir lo siguiente y a quién hay que avisar.

«Atrasada» no dice qué hacer. Aquí se separa lo que la institución no ha publicado, lo que publicó y no pudimos leer, y lo que
espera un paso nuestro. Un plazo (``Fuente.max_horas``) dice hasta cuándo vale un dato; el ritmo dice cuándo debía llegar el
siguiente. Son dos cosas: ampliar un plazo para que una fuente parezca al día escondería el atraso.

Los ritmos se midieron con la fecha de subida de las ediciones anteriores (``docs/tablero/externo.md``, «Fuentes atrasadas»).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Callable, Optional

from .ext_base import LIMA, UTC, Contexto, Fuente, Lectura, desde_iso, horas, iso

UN_DIA = timedelta(days=1)
INSTITUCION, LECTURA, NUESTRO = "institucion", "lectura", "nuestro"
#: Los avisos de un lector que siguió con la edición anterior: no pudo leer la nueva, o la nueva espera otra corrida nuestra.
CAIDA, PENDIENTE = "tablero-fuente-caida", "tablero-edicion-pendiente"
#: El aviso de un lector que siguió con una copia o con lo último que leyó: el atraso no es de la institución, aunque la fuente no tenga un ritmo medido.
COPIAS = {"tablero-luz-por-copia", "tablero-lagunas-por-memoria"}
#: Una falla de una o dos corridas se arregla sola: se avisa desde las tres horas.
MARGEN_MINIMO = 3
#: Lo que espera otra corrida nuestra se baja una vez al día (``tablero-lento.yml``), y GitHub la atrasa varias horas.
MARGEN_PENDIENTE = 30


# --- Días hábiles --------------------------------------------------------------------------------------------------------

#: Feriados nacionales de fecha fija (mes, día). Los días no laborables que el Gobierno agrega cada año no están.
_FIJOS = ((1, 1), (5, 1), (6, 7), (6, 29), (7, 23), (7, 28), (7, 29), (8, 6), (8, 30), (10, 8), (11, 1), (12, 8), (12, 9), (12, 25))


def _pascua(anio: int) -> date:
    """El domingo de Pascua (algoritmo gregoriano anónimo)."""
    a, b, c = anio % 19, anio // 100, anio % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    m = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    n = h + m - 7 * ((a + 11 * h + 22 * m) // 451) + 114
    return date(anio, n // 31, n % 31 + 1)


def feriado(d: date) -> bool:
    return (d.month, d.day) in _FIJOS or d in (_pascua(d.year) - 3 * UN_DIA, _pascua(d.year) - 2 * UN_DIA)


def habil(d: date, n: int) -> date:
    """El ``n``-ésimo día hábil después de ``d``."""
    while n:
        d += UN_DIA
        n -= d.weekday() < 5 and not feriado(d)
    return d


# --- Ritmos --------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Ritmo:
    """``debe``: del último dato a la hora en que ya debía estar el siguiente. ``cada``: horas entre dos ediciones."""
    cada: float
    debe: Callable[[datetime], datetime]
    cuando: str


def _tras(n: float) -> Callable[[datetime], datetime]:
    return lambda hasta: hasta + timedelta(hours=n)


def _midagri(hasta: datetime) -> datetime:
    """El boletín del siguiente día hábil, dos días hábiles después."""
    dia = habil(habil(hasta.astimezone(LIMA).date(), 1), 2)
    return datetime.combine(dia, time(23, 59, 59), LIMA).astimezone(UTC)


def _mtc(hasta: datetime) -> datetime:
    """Después del reporte de la mañana (cuenta desde las 00:00) toca el de esa noche; después del de la noche (desde el
    mediodía), el de la mañana siguiente a las 8."""
    return hasta + timedelta(hours=20 if hasta.astimezone(LIMA).hour else 24)


def _habil_siguiente(hasta: datetime) -> datetime:
    """El corte del siguiente día hábil, hasta el final de ese día."""
    return datetime.combine(habil(hasta.astimezone(LIMA).date(), 1), time(23, 59, 59), LIMA).astimezone(UTC)


_QUEBRADAS = Ritmo(24, _tras(37), "Sale cada día hacia la 1 de la tarde")
_CDC = Ritmo(7 * 24, _tras(19 * 24), "Sale hasta 12 días después de cerrar cada semana")
_SALA = Ritmo(7 * 24, _tras(12 * 24), "Sale el miércoles o jueves después de cerrar cada semana")
RITMOS: dict[str, Ritmo] = {
    **dict.fromkeys(("senamhi-quebradas", "senamhi-expuestos-vias", "senamhi-expuestos-salud", "senamhi-expuestos-escuelas",
                     "senamhi-expuestos-ccpp"), _QUEBRADAS),
    "mtc-vias": Ritmo(12, _mtc, "Salen dos al día, antes de las 8 de la mañana y en la noche"),
    "inei-precios": Ritmo(30 * 24, _tras(35 * 24), "Sale el primer día de cada mes"),
    **dict.fromkeys(("midagri-mercado", "midagri-precios"), Ritmo(24, _midagri, "Sale de lunes a viernes, uno o dos días después")),
    "cdc-leptospirosis-boletin": _CDC,
    **dict.fromkeys(("cdc-diarreas", "cdc-respiratorias"), _SALA),
    **dict.fromkeys(("cdc-dengue", "cdc-leptospirosis"), Ritmo(24, _habil_siguiente, "Se actualiza de lunes a viernes")),
    "minsa-camas-dengue": Ritmo(24, _tras(30), "Los hospitales declaran sus camas cada mañana"),
    "essalud-camas": Ritmo(30 * 24, _tras(62 * 24), "Sale cada mes, durante el mes siguiente"),
    "clinicas-camas": Ritmo(30 * 24, _tras(75 * 24), "Sale cada mes, de dos a cuatro semanas después, y lo baja nuestro equipo en el Perú"),
    "pechp-chira-piura": Ritmo(24, _tras(30), "Sale un informe cada día, con los datos de las 07:00"),
    "coen-reportes": Ritmo(24, _tras(30), "Salen varios al día, y los baja nuestro equipo en el Perú"),
    "defunciones": Ritmo(24, _tras(47), "Lo cuenta cada noche nuestro equipo en el Perú"),
    "copernicus-inundado": Ritmo(6 * 24, _tras(7 * 24), "El satélite pasa por Piura cada 6 días"),
    "defensoria-conflictos": Ritmo(30 * 24, _tras(62 * 24), "Sale cada mes, durante el mes siguiente"),
}
#: Las que no llegan directo de la institución: si faltan, lo primero es revisar lo nuestro.
POR_NOSOTROS = {"defunciones": "nuestro equipo en el Perú", "titulares": "nuestro lector de noticias", "declaraciones": "nuestro lector de noticias"}


# --- De quién es el atraso -----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Atraso:
    """``desde``: cuándo debía estar lo siguiente; ``None`` si todavía no toca y ya sabemos que hay algo que no leímos."""
    causa: str
    dice: str
    desde: Optional[datetime]
    margen: float = MARGEN_MINIMO


def _dia(d: datetime, con_hora: bool = False) -> str:
    return f"{d.astimezone(LIMA):%d/%m a las %H:%M}" if con_hora else f"{d.astimezone(LIMA):%d/%m}"


def _dicho(lectura: Lectura) -> Optional[tuple[str, str]]:
    """Lo que el propio lector avisó: que siguió con la edición anterior, y por qué."""
    for codigo, dicho in lectura.avisos:
        if codigo == PENDIENTE:
            return NUESTRO, f"Falta un paso nuestro: {dicho}"
        if codigo == CAIDA:
            return LECTURA, f"No pudimos leer si hay algo más nuevo: {dicho.split(': ', 1)[-1]}"
    return None


def _de(fuente: Fuente, lectura: Lectura) -> tuple[str, str]:
    """(causa, la frase que la dice)."""
    dicho = _dicho(lectura)
    if dicho:
        return dicho
    if fuente.id in POR_NOSOTROS:
        return NUESTRO, f"Falta un paso nuestro: {POR_NOSOTROS[fuente.id]} no trajo una edición más nueva"
    return INSTITUCION, f"{fuente.institucion} no muestra nada más nuevo en la página que leemos"


def explica(fuente: Fuente, lectura: Lectura, ahora: datetime) -> Optional[Atraso]:
    """Por qué no hay un dato más nuevo, o ``None`` si todavía no toca o si la fuente no tiene un ritmo medido."""
    if any(codigo in COPIAS for codigo, _ in lectura.avisos):
        return Atraso(LECTURA, lectura.detalle, None)
    ritmo, hasta = RITMOS.get(fuente.id), lectura.datos_hasta
    if not ritmo or not hasta:
        return None
    debia, vence = ritmo.debe(hasta), hasta + timedelta(hours=fuente.max_horas)
    causa, frase = _de(fuente, lectura)
    if ahora <= min(debia, vence):
        margen = MARGEN_PENDIENTE if causa == NUESTRO else MARGEN_MINIMO
        return Atraso(causa, frase, None, margen) if _dicho(lectura) else None
    if ahora <= debia:
        return Atraso(causa, f"{frase}. {ritmo.cuando}; con los feriados, el siguiente se espera hasta el {_dia(debia)}", None)
    return Atraso(causa, f"{frase}. {ritmo.cuando}; el siguiente debía estar el {_dia(debia, ritmo.cada <= 24)}", debia,
                  max(MARGEN_MINIMO, ritmo.cada / 4))


def sin_el_siguiente(fuente: Fuente, lectura: Lectura, ahora: datetime) -> Optional[str]:
    """Las vías cambian de un turno a otro: si ya debía haber otro reporte, la fuente no está «Al día», aunque el suyo todavía valga. El
    28 de diciembre de 2026 a las 9 de la noche decía «Al día» sobre el del 27, sin los cierres nuevos."""
    if fuente.id not in ("mtc-vias", "mtc-tramos") or not lectura.datos_hasta:
        return None
    debia = _mtc(lectura.datos_hasta)
    return f"Ya debía haber otro reporte desde el {_dia(debia, con_hora=True)}" if horas(ahora, debia) >= MARGEN_MINIMO else None


# --- A quién se avisa ----------------------------------------------------------------------------------------------------

def _problema(ficha: dict, atraso: Optional[Atraso]) -> Optional[Atraso]:
    """Qué hay que avisar de una fuente, o ``None`` si está bien. Una que falló no dice desde cuándo: se anota aparte."""
    suyo = NUESTRO if ficha["id"] in POR_NOSOTROS else None
    if ficha["estado"] in ("error", "sin_dato"):
        return Atraso(suyo or LECTURA, ficha["detalle"] or "llegó sin ningún dato vigente", None)
    if atraso or ficha["estado"] == "ok":
        return atraso
    return Atraso(suyo or INSTITUCION, ficha["detalle"] or "su último dato ya venció", None)


def _desde(fallas: dict, id_: str, a: Atraso, ahora: datetime) -> datetime:
    """Desde cuándo falta. Lo que no tiene una hora de salida cuenta desde la primera corrida que lo vio."""
    if a.desde:
        fallas.pop(id_, None)
        return a.desde
    return desde_iso(fallas.setdefault(id_, iso(ahora)))


def por_avisar(ctx: Contexto, fichas: list[dict], atrasos: dict[str, Optional[Atraso]]) -> list[dict]:
    """Las fuentes que debían traer algo nuevo y no lo trajeron, para la incidencia. Las que se anotan a mano no cuentan.
    Deja en ``ctx.estado`` desde cuándo falla cada una: se llama antes de guardar la memoria."""
    out, fallas = [], ctx.estado.setdefault("fallas", {})
    for f in (x for x in fichas if x["clase"] != "manual"):
        a = _problema(f, atrasos.get(f["id"]))
        if not a:
            fallas.pop(f["id"], None)
            continue
        desde = _desde(fallas, f["id"], a, ctx.ahora)
        if horas(ctx.ahora, desde) >= a.margen:
            out.append({"fuente": f["id"], "institucion": f["institucion"], "producto": f["producto"], "url": f["url"],
                        "causa": a.causa, "dice": a.dice, "desde": iso(desde), "ultimo": f["datosHasta"]})
    return out
