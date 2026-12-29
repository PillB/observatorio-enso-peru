"""Abastecimiento de alimentos: cuántas toneladas entraron de madrugada al Gran Mercado Mayorista de Lima.

El MIDAGRI sube un PDF por día hábil a una página que cambia cada mes. Se lee una sola frase del boletín, la que da el
ingreso total y el de papa y los compara con el promedio de los cuatro últimos días iguales (lunes con lunes): los mercados
reciben mucho más unos días que otros y comparar con la víspera engañaría. «Similar al promedio» no trae porcentaje: el
indicador no lleva número y su nombre dice «similar». No es un dato que falte: el boletín lo dijo.

Mide Lima, no el país: un camino cortado en el norte puede notarse aquí tarde o nada.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time
from typing import Callable, NamedTuple, Optional

from ..documentos import pdf_text
from .ext_base import LIMA, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, horas, indicador

PAGINA = "https://www.gob.pe/institucion/midagri/informes-publicaciones"
#: Sale de lunes a viernes, uno o dos días después. El del viernes puede ser lo último hasta el martes o, con un feriado, el
#: miércoles.
MIDAGRI = Fuente("midagri-mercado", "MIDAGRI", "Boletín diario del Gran Mercado Mayorista de Lima", PAGINA,
                 "Información pública (Ley N° 27806)", "reporte", 6 * 24, "alimentos")


class Edicion(NamedTuple):
    """Una publicación diaria: su lista de páginas de cada mes, y en cada página un PDF por día con la fecha en el nombre."""

    clave: str
    lista: str
    mes: re.Pattern
    pdf: re.Pattern


BOLETIN = Edicion("", PAGINA, re.compile(r"/institucion/midagri/informes-publicaciones/(\d+)-boletin-de-abastecimiento-y-precios-mayoristas[a-z0-9-]*"),
                  re.compile(r"https://cdn\.www\.gob\.pe/uploads/document/file/\d+/\d+-boletin-de-abastecimiento-y-precios-mayoristas"
                             r"[a-z0-9-]*?-(\d\d)-(\d\d)-(\d{4})\.pdf"))
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre",
          "diciembre")
_COMPARA = r"cantidad (?:(mayor|menor) en (\d+) ?%|(similar)) (?:respecto )?al promedio de los últimos cuatro ([a-zé]+)"
_FRASE = re.compile(rf"ingreso de ([\d ]+?) ?toneladas de productos, {_COMPARA}\. "
                    rf"Asimismo, ingresaron ([\d ]+?) ?toneladas de papa, {_COMPARA}")


def _comparado(sentido: Optional[str], pct: Optional[str]) -> Optional[int]:
    return None if not sentido else int(pct or 0) * (1 if sentido == "mayor" else -1)


def mes(dia: date) -> str:
    """El mes como lo escriben sus boletines: unas veces «setiembre» y otras «septiembre»."""
    return _MESES[dia.month - 1].replace("setiembre", "se[pt]+iembre")


def lee_boletin(cuerpo: bytes, dia: date) -> dict:
    t = " ".join(pdf_text(cuerpo).split())
    if not re.search(rf"Lima, 0?{dia.day} de {mes(dia)} del? {dia.year}", t):
        raise FuenteCaida(f"el boletín no lleva la fecha de su nombre ({dia.isoformat()})")
    m = _FRASE.search(t)
    if not m:
        raise FuenteCaida("el boletín ya no dice el ingreso del día como antes")
    total, papa = (int(m[i].replace(" ", "")) for i in (1, 6))
    if not 0 < papa < total:
        raise FuenteCaida(f"el ingreso de papa ({papa} t) no cabe en el total ({total} t)")
    return {"dia": dia.isoformat(), "total": [total, _comparado(m[2], m[3])], "papa": [papa, _comparado(m[7], m[8])],
            "dias": m[5]}


def _pagina_del_mes(ctx: Contexto, e: Edicion = BOLETIN) -> str:
    """La página del mes más nuevo. Si la lista ya no la muestra, la última que se conoció."""
    raya = f"-{e.clave}" if e.clave else ""
    lista = ctx.pedir(f"midagri-lista{raya}.html", e.lista).decode("utf-8", errors="replace")
    meses = [(int(m[1]), f"https://www.gob.pe{m[0]}") for m in e.mes.finditer(lista)]
    if meses:
        ctx.estado[f"midagri-mes{raya}"] = max(meses)[1]
    if f"midagri-mes{raya}" not in ctx.estado:
        raise FuenteCaida("su lista de publicaciones ya no muestra el boletín del mes")
    return ctx.estado[f"midagri-mes{raya}"]


def ultimo(ctx: Contexto, e: Edicion = BOLETIN) -> tuple[date, str]:
    """(día, dirección) del boletín más nuevo."""
    raya = f"-{e.clave}" if e.clave else ""
    pagina = ctx.pedir(f"midagri-mes{raya}.html", _pagina_del_mes(ctx, e)).decode("utf-8", errors="replace")
    dias = [(date(int(m[3]), int(m[2]), int(m[1])), m[0]) for m in e.pdf.finditer(pagina)]
    if not dias:
        raise FuenteCaida("la página del mes todavía no tiene boletines")
    dia, url = max(dias)
    if dia > ctx.ahora.astimezone(LIMA).date():
        raise FuenteCaida(f"el último boletín tiene una fecha futura: {dia.isoformat()}")
    return dia, url


def _boletin(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """(boletín, avisos). Si el nuevo no llega o no se entiende, sigue el anterior con su fecha: vence solo."""
    guardado = ctx.estado.get("midagri")
    try:
        dia, url = ultimo(ctx)
        if not guardado or guardado["dia"] < dia.isoformat():
            guardado = ctx.estado["midagri"] = {"url": url, **lee_boletin(ctx.pedir("midagri-boletin.pdf", url), dia)}
    except FuenteCaida as exc:
        if not guardado:
            raise
        return guardado, [("tablero-fuente-caida", f"se sigue con el boletín anterior: {exc}")]
    return guardado, []


def mercado(ctx: Contexto) -> Lectura:
    b, dichos = _boletin(ctx)
    dia, donde, out = date.fromisoformat(b["dia"]), ambito("15"), []
    hasta = datetime.combine(dia, time(6), LIMA).astimezone(UTC)
    corto = f"{dia.day:02d}/{dia.month:02d}"
    tarde = f"El último boletín es el del {corto}" if horas(ctx.ahora, hasta) > MIDAGRI.max_horas else None
    for clave, que in (("total", "alimentos"), ("papa", "papa")):
        toneladas, pct = b[clave]
        nombre = f"Ingreso de {que} frente a los cuatro {b['dias']} anteriores"
        out.append(indicador(f"mercado-{clave}:15", "alimentos", f"Ingreso de {que} al Gran Mercado Mayorista de Lima el {corto}",
                             "toneladas", MIDAGRI, donde, toneladas, hasta, enlace=b["url"], atrasado=tarde))
        if pct is None:
            nombre = f"Ingreso de {que}: similar al promedio de los cuatro {b['dias']} anteriores (el boletín no da el porcentaje)"
        out.append(indicador(f"mercado-{clave}-cambio:15", "alimentos", nombre, "%", MIDAGRI, donde, pct, hasta, atrasado=tarde))
    return Lectura(out, hasta, None, tarde or "Mide lo que llega a Lima, no al país", dichos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(MIDAGRI, mercado)]
