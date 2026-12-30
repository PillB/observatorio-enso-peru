"""Precio de seis alimentos al por mayor en Lima, día por día: papa, cebolla, limón, tomate, zanahoria y pollo.

El INEI da el alza de precios una vez al mes y de todo el consumo junto (``ext_inei``). El MIDAGRI sube cada día hábil dos PDF: el
del Gran Mercado Mayorista, con una fila por producto, y el de aves. Se lee el precio de hoy y se lleva a soles por kilo con la
equivalencia que da la misma fila: el limón va por bolsa de 45 kilos y el tomate por cajón de 27.

El cambio compara el promedio de los últimos 7 días con el de los mismos 7 días de cuatro semanas antes. Un día contra otro engaña: el 1 de
diciembre de 2026 el limón saltó de 1,06 a 1,39 en un día, y según cuál se tome sube 40 u 83 %. Lo de antes sale de la memoria de las corridas o de ``series-referencia.json``, leído de los mismos boletines desde diciembre de 2024. Son precios de Lima: no
dicen cuánto cuesta en una zona aislada.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from statistics import fmean
from typing import Callable, NamedTuple, Optional

from . import ext_midagri
from .ext_base import LIMA, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, horas, indicador
from .ext_coen import texto
from .ext_serie import referencia

PRECIOS = Fuente("midagri-precios", "MIDAGRI", "Precios diarios al por mayor en Lima, por producto",
                 "https://www.gob.pe/institucion/midagri/colecciones/335-reporte-de-ingreso-y-precios-en-el-gran-mercado-mayorista-de-lima",
                 "Información pública (Ley N° 27806)", "reporte", 6 * 24, "alimentos")
AVES = "https://www.gob.pe/institucion/midagri/colecciones/4-boletin-diario-de-comercializacion-y-precio-de-aves"
_CDN = r"https://cdn\.www\.gob\.pe/uploads/document/file/\d+/\d+-"
_FECHA = r"[a-z0-9-]*?-(\d\d)-(\d\d)-(\d{4})\.pdf"
GMML = ext_midagri.Edicion("gmml", PRECIOS.url,
                           re.compile(r"/institucion/midagri/informes-publicaciones/(\d+)-reporte-de-ingreso-y-precios-en-el-gran-mercado[a-z0-9-]*"),
                           re.compile(_CDN + "reporte-de-ingreso-y-precios-en-el-gran-mercado" + _FECHA))
POLLO = ext_midagri.Edicion("aves", AVES,
                            re.compile(r"/institucion/midagri/informes-publicaciones/(\d+)-boletin-de-comercializacion-y-precios-de-aves[a-z0-9-]*"),
                            re.compile(_CDN + "boletin-de-(?:abastecimiento|comercializacion)-y-precios-de-aves" + _FECHA))


class Producto(NamedTuple):
    dice: str
    fila: str


PRODUCTOS = {"papa": Producto("papa blanca", "Papa Blanca"), "cebolla": Producto("cebolla roja", "Cebolla Cabeza Roja"),
             "limon": Producto("limón", "Limon Sutil Bolsa"), "tomate": Producto("tomate", "Tomate"),
             "zanahoria": Producto("zanahoria", "Zanahoria")}
DICE = {**{k: p.dice for k, p in PRODUCTOS.items()}, "pollo": "pollo vivo"}
#: S/ por kilo. En dos años el más barato fue 0,48 (zanahoria) y el más caro 8,10 (pollo): fuera de aquí se leyó otra columna.
CREIBLE = (0.1, 60)
#: Qué se compara: los últimos 7 días con los de cuatro semanas antes. No hay boletín los fines de semana ni los feriados: bastan tres.
ANTES, VENTANA, BASTAN = 28, 7, 3
_POLLO = re.compile(r"S/\.?\s*(\d+\.\d+)[^\n]*\n(?:[^\n]*\n){0,2}?\s*Precio promedio")


# --- Un boletín ----------------------------------------------------------------------------------------------------------

def _fila(nombre: str) -> re.Pattern:
    """Equivalencia en kilos, ayer, hoy y promedio de siete días: las cuatro últimas columnas. «:» es sin dato."""
    n = r"(\d+\.\d\d|:)"
    return re.compile(rf"^\s*{nombre}(?: \d/)?\s{{2,}}.*?[A-Za-z]\s+(\d+\.\d\d)\s+{n}\s+{n}\s+{n}\s*$", re.M)


def _con_fecha(t: str, dia: date) -> str:
    if not re.search(rf"\b0?{dia.day} de {ext_midagri.mes(dia)} del? {dia.year}", t, re.I):
        raise FuenteCaida(f"el boletín no lleva la fecha de su nombre ({dia.isoformat()})")
    return t


def _creible(que: str, soles: float) -> float:
    if not CREIBLE[0] < soles < CREIBLE[1]:
        raise FuenteCaida("un precio salió fuera de lo posible", f"{que}: S/ {soles} por kilo")
    return round(soles, 2)


def lee_mercado(t: str, dia: date) -> dict[str, float]:
    """Producto → S/ por kilo de hoy. Uno sin precio hoy («:») no sale. Si falta una fila, el cuadro cambió y no se toma ninguna."""
    filas = {k: _fila(p.fila).search(_con_fecha(t, dia)) for k, p in PRODUCTOS.items()}
    if faltan := [k for k, m in filas.items() if not m]:
        raise FuenteCaida("el cuadro de precios del Gran Mercado Mayorista cambió de forma", f"sin fila: {', '.join(faltan)}")
    return {k: _creible(k, float(m[3]) / float(m[1])) for k, m in filas.items() if m[3] != ":"}


def lee_aves(t: str, dia: date) -> dict[str, float]:
    m = _POLLO.search(_con_fecha(t, dia))
    if not m:
        raise FuenteCaida("el boletín de aves ya no abre con el precio del pollo")
    return {"pollo": _creible("pollo", float(m[1]))}


# --- La fuente -----------------------------------------------------------------------------------------------------------

def _lee(ctx: Contexto, edicion: ext_midagri.Edicion, lector: Callable[[str, date], dict]) -> tuple[Optional[dict], Optional[str]]:
    """(lo último que se leyó, por qué no es lo más nuevo). Cada boletín se baja una vez."""
    guardado = ctx.estado.get(clave := f"precios-{edicion.clave}")
    try:
        dia, url = ext_midagri.ultimo(ctx, edicion)
        if not guardado or guardado["dia"] < dia.isoformat():
            precios = lector(texto(ctx.pedir(f"midagri-{edicion.clave}.pdf", url)), dia)
            guardado = ctx.estado[clave] = {"dia": dia.isoformat(), "url": url, "precios": precios}
    except FuenteCaida as exc:
        return guardado, exc.tecnico or str(exc)
    return guardado, None


def _ventana(dias: dict[str, float], hasta: date) -> list[float]:
    return [dias[d] for n in range(VENTANA) if (d := (hasta - timedelta(days=n)).isoformat()) in dias]


def _cambio(id_: str, vistos: dict, dia: date, soles: float) -> Optional[tuple[float, int, int]]:
    """(cuánto cambió en %, de cuántos boletines sale el promedio de ahora, y el de antes). ``soles`` es el precio de ``dia``, que todavía
    no está en la memoria."""
    conocidos = {**referencia().get(id_, {}), **{d: v[0] for d, v in vistos.items()}, dia.isoformat(): soles}
    ahora, antes = _ventana(conocidos, dia), _ventana(conocidos, dia - timedelta(days=ANTES))
    if min(len(ahora), len(antes)) < BASTAN:
        return None
    return round(100 * (fmean(ahora) / fmean(antes) - 1), 1), len(ahora), len(antes)


def _filas(ctx: Contexto, b: dict) -> list[dict]:
    dia, donde, out = date.fromisoformat(b["dia"]), ambito("15"), []
    hasta = datetime.combine(dia, time(6), LIMA).astimezone(UTC)
    tarde = f"El último boletín es el del {dia:%d/%m}" if horas(ctx.ahora, hasta) > PRECIOS.max_horas else None
    vistos = ctx.estado.get("series", {}).get("dias", {})
    for que, soles in b["precios"].items():
        id_ = f"precio-{que}:15"
        out.append(indicador(id_, "alimentos", f"Precio de {DICE[que]} al por mayor en Lima, por kilo, el {dia:%d/%m}", "S/", PRECIOS,
                             donde, soles, hasta, enlace=b["url"], atrasado=tarde))
        if (cambio := _cambio(id_, vistos.get(id_, {}), dia, soles)) is not None:
            out.append(indicador(f"precio-{que}-cambio:15", "alimentos", f"Precio de {DICE[que]} al por mayor en Lima: promedio de 7 días ({cambio[1]} boletines) frente al de cuatro semanas antes ({cambio[2]})",
                                 "%", PRECIOS, donde, cambio[0], hasta, enlace=b["url"], atrasado=tarde))
    return out


def precios(ctx: Contexto) -> Lectura:
    leidos = [_lee(ctx, GMML, lee_mercado), _lee(ctx, POLLO, lee_aves)]
    vivos, fallas = [b for b, _ in leidos if b], [f for _, f in leidos if f]
    if not vivos:
        raise FuenteCaida("no llegó ningún boletín de precios", fallas[0])
    filas = [i for b in vivos for i in _filas(ctx, b)]
    hasta = datetime.combine(date.fromisoformat(max(b["dia"] for b in vivos)), time(6), LIMA).astimezone(UTC)
    dichos = [("tablero-fuente-caida", f"precios de alimentos, se sigue con lo anterior: {f}") for f in fallas]
    return Lectura(filas, hasta, None, "Precios al por mayor en Lima, no en las zonas afectadas", dichos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(PRECIOS, precios)]
