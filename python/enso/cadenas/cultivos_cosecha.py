"""La papa que se cosechó cada mes en Lima, Ica y Arequipa, del boletín mensual del MIDAGRI «El Agro en Cifras».

Sale unos dos meses después y da lo acumulado del año: un mes es lo de su edición menos lo de la anterior. Cada edición trae además lo de un año antes, ya corregido: esa es la
cifra de cierre. La diferencia puede ser enorme (diciembre de 2024 en Lima pasó de 18 a 54 t por hectárea), y por eso se guardan las dos.

La historia hasta octubre de 2026 viene con el código. La ronda mira si hay una edición nueva y baja esa y la anterior: nada más.
"""

from __future__ import annotations

import io
import re
import tempfile
import zipfile
from datetime import date
from pathlib import Path
from typing import Callable, Iterator, Mapping

from . import cultivos_boletin as midagri
from . import cultivos_siembras as siembras
from .refresco import Clave, Dato, Filas, FuenteCambio

ARCHIVO = "midagri-papa"
ALIMENTO, LUGARES = "papa", ("15", "11", "04")
PORTAL = "https://www.gob.pe"
COLECCION = f"{PORTAL}/institucion/midagri/colecciones/388-boletin-estadistico-mensual-el-agro-en-cifras"
_ANIO = re.compile(r'href="(/institucion/midagri/informes-publicaciones/\d+-[^"]*el-agro-en-cifras-(\d{4}))"')
_CUADROS = re.compile(r'href="(https://cdn\.www\.gob\.pe/[^"]*/\d+-cuadros-en-excel[^"/]*-([a-z]+)-(\d{4})[^"/]*\.zip)[^"]*"')
MESES = dict(zip("enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split(), range(1, 13))) | {"septiembre": 9}
#: El libro de cultivos, entre los seis del zip. El nombre a veces llega con la Í rota.
_AGRICOLA = re.compile(r"agr\S{1,3}cola.*\.xlsx?$", re.I)
#: Toneladas por hectárea. Fuera de aquí es otra unidad u otra columna: lo más que trajo el ministerio fue 54, y lo menos, 15.
POSIBLE = (4.0, 90.0)
Trae = Callable[[str], bytes]


def ediciones(trae: Trae) -> dict[str, str]:
    """``AAAA-MM`` → dirección de sus cuadros, de los dos últimos años: en enero todavía se publican los del año que pasó."""
    paginas = {anio: PORTAL + ruta for ruta, anio in _ANIO.findall(trae(COLECCION).decode("utf-8"))}
    salen = {f"{a}-{MESES[mes]:02}": url for anio in sorted(paginas)[-2:] for url, mes, a in _CUADROS.findall(trae(paginas[anio]).decode("utf-8")) if mes in MESES}
    if not salen:
        raise FuenteCambio("la página del boletín «El Agro en Cifras» ya no lista los cuadros en Excel")
    return salen


def marca(trae: Trae) -> str:
    """La última edición. La dirección cambia si la vuelven a subir."""
    hay = ediciones(trae)
    return f"{max(hay)} {hay[max(hay)].rsplit('/file/', 1)[-1]}"


def _libro(crudo: bytes) -> list[tuple[str, midagri.Filas]]:
    with zipfile.ZipFile(io.BytesIO(crudo)) as z, tempfile.TemporaryDirectory() as tmp:
        cual = next((n for n in z.namelist() if _AGRICOLA.search(n)), None)
        if cual is None:
            raise FuenteCambio(f"el boletín no trae el libro de cultivos: {', '.join(z.namelist())[:200]}")
        ruta = Path(tmp) / f"libro{Path(cual).suffix.lower()}"
        ruta.write_bytes(z.read(cual))
        return midagri.hojas(ruta)


def _meses(acumulados: list[midagri.Acumulado]) -> Iterator[tuple[int, Clave, float]]:
    """(0 la primera cifra y 1 la de un año después, clave, valor)."""
    suyos = [a for a in acumulados if a.alimento == ALIMENTO and a.variable != "siembra"]
    for vuelta, cifras in siembras.por_mes(suyos).items():
        for (variable, _, lugar, mes), c in siembras.departamento(cifras).items():
            if lugar in LUGARES:
                yield vuelta, Clave(f"{variable}{'-cierre' * vuelta}.{ALIMENTO}", lugar, f"{mes}-01"), c.valor


def rinde(filas: Mapping[Clave, Dato], k: Clave) -> float | None:
    """Toneladas por hectárea del lugar, el mes y la vuelta de esa clave de ``cosecha``."""
    toneladas = filas.get(k._replace(serie=k.serie.replace("cosecha", "produccion")))
    return toneladas.valor / filas[k].valor if toneladas and filas[k].valor else None


def _posible(nuevas: Filas) -> None:
    raros = [(k, r) for k in nuevas if k.serie.startswith("cosecha") and (r := rinde(nuevas, k)) is not None and not POSIBLE[0] <= r <= POSIBLE[1]]
    if raros:
        raise FuenteCambio(f"la papa de {raros[0][0].lugar} sale a {raros[0][1]:.1f} t por hectárea en {raros[0][0].fecha[:7]}: el boletín cambió de unidad o de columna")


def _baja(trae: Trae, hay: Mapping[str, str], faltan: list[str]) -> Filas:
    """Los meses de ``faltan``. Se baja también la edición de antes de la primera: sin ella no hay a qué restarle."""
    bajan = [e for e in (siembras.siguiente(faltan[0], -1), *faltan) if e in hay]
    acumulados = [a for e in bajan for a in midagri.boletin(e, _libro(trae(hay[e])))]
    return {k: v for vuelta, k, v in _meses(acumulados) if siembras.siguiente(k.fecha[:7], 12 * vuelta) in faltan}


def lee(trae: Trae, antes: Filas, hoy: date) -> Filas:
    """``antes``: lo ya guardado. Cada mes nuevo entra con el día en que se leyó como ``publicado``."""
    hay, ultima = ediciones(trae), max(k.fecha[:7] for k in antes if k.serie == f"cosecha.{ALIMENTO}")
    faltan = [e for e in sorted(hay) if e > ultima]
    if not faltan:
        return antes
    nuevas = {k: Dato(v, hoy.isoformat()) for k, v in _baja(trae, hay, faltan).items()}
    if not any(k.fecha[:7] == faltan[-1] for k in nuevas):
        raise FuenteCambio(f"el boletín de {faltan[-1]} no trae la papa de Lima, Ica ni Arequipa")
    _posible(nuevas)
    return antes | nuevas
