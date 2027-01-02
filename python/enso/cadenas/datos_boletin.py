"""El reporte diario del Gran Mercado Mayorista de Lima (MIDAGRI, un PDF por día hábil): los precios y las toneladas del SIEA, para cuando el SIEA no responde.

Trae 72 variedades con lo de hoy y lo de la víspera, así que el del lunes cuenta también el domingo. No dice de dónde vino cada carga ni qué pasó en los otros
mercados: de aquí no sale ``siea-origen``, ni el arroz, ni las frutas que entran por otro mercado. En 86 días de 2023 a 2026 dio 6 181 de 6 184 precios iguales.

* **El sábado no lo dice nadie.** Las toneladas de ese día faltan. Y del domingo solo valen las toneladas: sin el sábado no se sabe si sus precios son una copia.
* **Las cuentas son las del SIEA** (``datos_siea.series``), con lo que ya se sabe de la historia (``siea-fijo.json.gz``): aquí solo cambia de dónde vienen las filas.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Iterator, Mapping, NamedTuple

from ..tablero import ext_midagri
from . import datos_siea as siea
from .datos_base import Fila, ficha
from .refresco import FuenteCambio

PRECIO = "siea-precio-lima"
ARCHIVOS = ("siea-ingreso", "siea-ingreso-variedad", PRECIO)
#: Cómo llama el SIEA a este mercado en las toneladas y en los precios.
MERCADO, CODIGO = "Gran Mercado Mayorista De Lima", "2"
#: Siempre trajo 72 variedades. Con menos de estas, el cuadro es otro o llegó cortado.
MINIMO = 60
#: Alimentos con alguna variedad fuera del cuadro que sí pesa en el SIEA: olluco redondo (28 % de lo suyo en 2026), manzanilla y hierba luisa (27 %), y maíces secos.
A_MEDIAS = {"olluco", "hierbas", "maiz-seco"}
UN_DIA = timedelta(days=1)
_T, _P = r"(:|\d+)", r"(:|\d+\.\d\d)"
#: variedad, nota al pie, toneladas (víspera, hoy, 7 días, 4 semanas), unidad, cuántos kilos, precio (víspera, hoy, 7 días). «:» es sin dato.
#: Los nombres van con mayúscula: una vez el PDF pegó al primero la última letra del título («miércole / sAcelga»).
_RENGLON = re.compile(rf"^\s*[a-z]?([A-ZÁÉÍÓÚÑ].*?)(?:\s+\d/)?\s+{_T} {_T} {_T} {_T} \D+? (\d+\.\d\d) {_P} {_P} {_P}", re.M)


class Renglon(NamedTuple):
    """Una variedad. En las toneladas «:» es que no entró (el SIEA tampoco trae la fila); en el precio, que no se tomó. Soles por kilo."""
    variedad: str
    toneladas: dict[date, float]
    precio: dict[date, float]


def _renglon(m: re.Match, dia: date) -> Renglon:
    dias, kilos = (dia - UN_DIA, dia), float(m[6])
    return Renglon(m[1], {d: float(t) for d, t in zip(dias, m.group(2, 3)) if t != ":"}, {d: round(float(p) / kilos, 2) for d, p in zip(dias, m.group(7, 8)) if p != ":"})


def renglones(texto: str, dia: date) -> list[Renglon]:
    if not re.search(rf"\b0?{dia.day} de {ext_midagri.mes(dia)} del? {dia.year}", texto, re.I):
        raise FuenteCambio(f"el reporte del Gran Mercado no lleva la fecha de su nombre ({dia})")
    salen = [_renglon(m, dia) for m in _RENGLON.finditer(texto)]
    if len({r.variedad for r in salen}) < MINIMO:
        raise FuenteCambio(f"el reporte del Gran Mercado del {dia} trae {len(salen)} variedades y siempre trajo 72: su cuadro cambió")
    return salen


# --- Qué se sabe de cada día -------------------------------------------------------------------------------------------------

Boletines = Mapping[date, list[Renglon]]


def _alimentos(fijo: siea.Fijo) -> dict[str, str]:
    """El reporte no dice el grupo: se sabe por la variedad."""
    return {v: que for que, h in fijo.habitos.items() for v in h.variedades}


def _enteros(renglones: list[Renglon], fijo: siea.Fijo) -> set[str]:
    """Los alimentos de los que están todas las variedades que pesan en su precio. Si a uno le falta un renglón, ese día no se sabe cuánto entró: no es un cero."""
    estan = {r.variedad for r in renglones}
    pesan = {que: set(c.tramos[siea.ESCALA].pesos) for que, c in fijo.lima.items() if siea.ESCALA in c.tramos}
    return {que for que, suyas in pesan.items() if suyas <= estan and que not in A_MEDIAS}


def _se_sabe(boletines: Boletines, fijo: siea.Fijo) -> dict[date, set[str]]:
    """Día → alimentos. De un día hablan dos reportes, el suyo y el que sigue: basta con que uno esté entero."""
    salen: dict[date, set[str]] = {}
    for dia, suyos in boletines.items():
        for d in (dia - UN_DIA, dia):
            salen[d] = salen.get(d, set()) | _enteros(suyos, fijo)
    return salen


def desconocidas(boletines: Boletines, fijo: siea.Fijo) -> list[str]:
    """Las variedades que la historia no conoce: no entran, y hay que mirarlas."""
    de = _alimentos(fijo)
    return sorted({r.variedad for suyos in boletines.values() for r in suyos if ficha(r.variedad) not in de})


# --- Las series --------------------------------------------------------------------------------------------------------------

def _juntos(boletines: Boletines, que: str) -> dict[tuple[date, str], float]:
    """(día, variedad) → cifra. Si dos reportes hablan de un día, vale el más nuevo."""
    return {(d, r.variedad): x for dia in sorted(boletines) for r in boletines[dia] for d, x in getattr(r, que).items()}


def leido(boletines: Boletines, fijo: siea.Fijo) -> siea.Leido:
    de = _alimentos(fijo)
    cargas = [siea.Carga(d, MERCADO, de[ficha(v)], v, "", "", t) for (d, v), t in _juntos(boletines, "toneladas").items() if ficha(v) in de]
    precios = [siea.Precio(d, CODIGO, de[ficha(v)], v, p) for (d, v), p in _juntos(boletines, "precio").items() if ficha(v) in de]
    return siea.Leido(cargas, precios, [])


def series(boletines: Boletines, fijo: siea.Fijo, hasta: date) -> dict[str, Iterator[Fila]]:
    """Las filas de ``ARCHIVOS`` como las da ``datos_siea.series``, solo de lo que el reporte dice entero. ``hasta`` es el primer día que no entra."""
    todas, sabe = siea.series(leido(boletines, fijo), hasta, fijo)[1], _se_sabe(boletines, fijo)
    con_vispera = {d: suyos for d, suyos in sabe.items() if d - UN_DIA in sabe}

    def solo(filas: Iterator[Fila], dias: dict[date, set[str]]) -> Iterator[Fila]:
        return (f for f in filas if f.serie.split(".")[1] in dias.get(f.fecha, ()))
    return {a: solo(todas[a], con_vispera if a == PRECIO else sabe) for a in ARCHIVOS}
