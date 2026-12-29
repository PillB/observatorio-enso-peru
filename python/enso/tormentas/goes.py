"""Intensidad de lluvia que la NOAA estima con el GOES-19 cada 10 minutos (Enterprise Rain Rate, ``RRQPEF``).

Fuente abierta: ``s3://noaa-enterprise-rainrate-pds``, sin cuenta. Desde el 2 de noviembre de 2026 reemplaza al producto
``ABI-L2-RRQPEF`` del balde ``noaa-goes19``, que se quedó sin datos. Cada archivo cubre el disco entero, pesa unos 2 MB y
aparece unos 95 segundos después de terminar el barrido, es decir unos 11 minutos después de su hora de inicio.

Es una estimación a partir de la temperatura de las nubes, ajustada con microondas: puede no ver la lluvia de nubes bajas
y cálidas. El 24 de diciembre de 2026, frente a 3 horas del radar de la UDEP, dio el mismo promedio (0,97 y 0,94 mm/h),
pero marcó solo la mitad de los lugares donde el radar veía 10 mm/h o más: ver docs/tormentas.md.

Lo que se comprueba antes de usar un archivo está en ``leer``; cada falla dice qué se esperaba y qué llegó.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from .. import disco
from ..tablero.pro_red import FuenteError
from . import malla
from .intentos import Basta

BASE = "https://noaa-enterprise-rainrate-pds.s3.amazonaws.com/"
CARPETA = "G19/ABI-L2-FLDK-RRQPE-AWIPS"
CADA = timedelta(minutes=10)
#: Con menos que esto de la malla con dato bueno, la imagen no sirve para decir «no llueve». Lo normal es 0,97 a 1,00.
MINIMO_VALIDO = 0.85
#: La marca de calidad (``DQF``) es un campo de bits. Del 6, el documento de la NOAA (ATBD, versión 3, tabla 6) dice solo «no
#: retrieval coefficients»: a la caja de 15° le faltan coeficientes para ese tipo de nube. Que se usaron los de las cajas
#: vecinas lo deducimos nosotros, de la sección 5.4 y de que la celda trae una lluvia y no un vacío. Cae justo en los núcleos
#: de las tormentas grandes: descartarla convertía lo más fuerte en «sin dato» (docs/tormentas.md, D3). Los demás bits sí la
#: invalidan.
VECINOS, MARCA_VECINOS = 1 << 6, b"Bit 6 : Retrieval coefficients missing"
#: El archivo declara 0 a 100 mm/h; más es otra unidad u otra escala.
MAXIMO = 100.0

Trae = Callable[[str], bytes]


@dataclass(frozen=True)
class Imagen:
    """Lluvia en mm/h en la malla (NaN sin dato). ``hora`` es el inicio del barrido, redondeado a los 10 minutos."""

    hora: datetime
    lluvia: np.ndarray

    @property
    def valida(self) -> float:
        return float(np.isfinite(self.lluvia).mean())


def direccion_de_lista(hora: datetime) -> str:
    return f"{BASE}?list-type=2&prefix={CARPETA}/{hora:%Y/%m/%d/%H}/"


def leer_lista(xml: str, creadas_hasta: Optional[datetime] = None) -> dict[datetime, str]:
    """Hora de cada archivo (a la decena de minutos) y su clave. Si hay dos de la misma hora, vale el último creado, o el último creado
    ``creadas_hasta`` un momento: es lo que habría visto quien mirara entonces. Un nombre raro entre otros buenos se salta."""
    if "<ListBucketResult" not in xml:
        raise FuenteError(f"{BASE}: se esperaba la lista del balde y llegó «{xml[:80]}»")
    buenas = sorted((creada, hora, k) for k in _claves(xml) for hora, creada in _horas_de(k))
    return {hora: k for creada, hora, k in buenas if creadas_hasta is None or creada <= creadas_hasta}


def _claves(xml: str) -> list[str]:
    claves = re.findall(r"<Key>([^<]+/RRQPEF_[^<]+\.nc)</Key>", xml)
    if not claves and "<Key>" in xml:
        raise FuenteError(f"{BASE}: los archivos ya no se llaman RRQPEF_*.nc: {re.findall(r'<Key>([^<]+)', xml)[:2]}")
    if claves and not any(_horas_de(k) for k in claves):
        raise FuenteError(f"{claves[0]}: no se reconoce la hora en el nombre")
    return claves


def _hora_de(clave: str) -> datetime:
    for hora, _ in _horas_de(clave):
        return hora
    raise FuenteError(f"{clave}: no se reconoce la hora en el nombre")


def _horas_de(clave: str) -> list[tuple[datetime, datetime]]:
    """El inicio del barrido, a la decena de minutos, y cuándo creó la NOAA el archivo. Vacía si el nombre no los dice."""
    m = re.search(r"_g19_s(\d{11})\d+_e\d+_c(\d{12})\d*\.nc$", clave)
    with contextlib.suppress(ValueError):
        return [tuple(datetime.strptime(x, "%Y%m%d%H%M").replace(tzinfo=timezone.utc) for x in (m[1] + "0", m[2]))] if m else []
    return []


def _atributo(h, donde: str, nombre: str) -> float:
    return float(np.ravel(h[donde].attrs[nombre])[0])


def _comprobar_forma(h, clave: str) -> None:
    """La unidad, la escala y la proyección: si cambian, los números siguen pareciendo lluvia, pero en otro lugar o tamaño."""
    dicho = {
        "forma": h["RRQPE"].shape, "unidad": np.ravel(h["RRQPE"].attrs["units"])[0],
        "escala": round(_atributo(h, "RRQPE", "scale_factor"), 6), "suma": _atributo(h, "RRQPE", "add_offset"),
        "longitud": _atributo(h, "goes_imager_projection", "longitude_of_projection_origin"),
        "altura": round(_atributo(h, "goes_imager_projection", "perspective_point_height"), -3),
        "bit 6 de la marca": MARCA_VECINOS in bytes(np.ravel(h["DQF"].attrs["long_name"])[0]),
        "borde x": round(_atributo(h, "x", "add_offset"), 6), "borde y": round(_atributo(h, "y", "add_offset"), 6),
    }
    pedido = {"forma": (malla.LADO_DISCO, malla.LADO_DISCO), "unidad": b"mm h-1", "escala": 0.1, "suma": 0.0,
              "longitud": malla.LON_SATELITE, "altura": 35786000.0, "bit 6 de la marca": True,
              "borde x": -0.151844, "borde y": 0.151844}
    distinto = {k: (dicho[k], v) for k, v in pedido.items() if dicho[k] != v}
    if distinto:
        raise FuenteError(f"{clave}: cambió el formato (llegó, se esperaba): {distinto}")


def _comprobar_hora(h, clave: str, hora: datetime) -> None:
    dicha = bytes(np.ravel(h.attrs["time_coverage_start"])[0]).decode()
    inicio = datetime.strptime(dicha[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)  # otros productos traen décimas
    if not timedelta(0) <= inicio - hora < CADA:
        raise FuenteError(f"{clave}: el nombre dice {hora:%d/%m %H:%M} UTC y el contenido {dicha}")


def leer(contenido: bytes, clave: str) -> Imagen:
    """Una imagen en la malla. Falla si cambió el formato o la hora, si hay valores imposibles o si faltan muchos datos. Siempre es un
    ``FuenteError``: un archivo dañado falla de muchas maneras (h5py, zlib, una fecha imposible), y ninguna puede detener a las demás."""
    try:
        return _leer(contenido, clave)
    except (FuenteError, Basta):
        raise
    except Exception as e:  # noqa: BLE001
        raise FuenteError(f"{clave}: no se pudo leer ({len(contenido)} bytes): {type(e).__name__}: {e}") from e


def _leer(contenido: bytes, clave: str) -> Imagen:
    import h5py

    hora = _hora_de(clave)
    with h5py.File(io.BytesIO(contenido), "r") as h:
        _comprobar_forma(h, clave)
        _comprobar_hora(h, clave, hora)
        crudo, calidad = h["RRQPE"][malla.RECORTE], h["DQF"][malla.RECORTE]
    lluvia = malla.a_malla(crudo.astype(np.float32) / 10, (crudo >= 0) & (calidad.astype(np.uint8) & ~np.uint8(VECINOS) == 0))
    imagen = Imagen(hora, lluvia)
    if imagen.valida < MINIMO_VALIDO:
        raise FuenteError(f"{clave}: solo {imagen.valida:.0%} de la malla tiene dato bueno (mínimo {MINIMO_VALIDO:.0%})")
    if np.nanmax(lluvia) > MAXIMO:
        raise FuenteError(f"{clave}: {np.nanmax(lluvia):.0f} mm/h pasa del máximo del producto ({MAXIMO:.0f})")
    return imagen


def disponibles(trae: Trae, desde: datetime, hasta: datetime, creadas_hasta: Optional[datetime] = None) -> dict[datetime, str]:
    """Los archivos de las imágenes entre dos horas."""
    hora, todas = desde.replace(minute=0, second=0, microsecond=0), {}
    while hora <= hasta:
        todas.update(leer_lista(trae(direccion_de_lista(hora)).decode("utf-8", "replace"), creadas_hasta))
        hora += timedelta(hours=1)
    return {t: k for t, k in sorted(todas.items()) if desde <= t <= hasta}


#: Cambia con este archivo: si el programa aprende a leer un formato nuevo, lo que no se podía leer se baja otra vez.
_LECTOR = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]
#: Las veces que se baja una imagen que no se puede leer. La primera pudo ser la conexión.
VECES = 2


@dataclass(frozen=True)
class Memoria:
    """Las imágenes ya leídas, en una carpeta: el cálculo mira siete y seis ya las vio la vez anterior, y al día siguiente hacen
    falta todas para comprobar. Se guarda solo la malla, unos 40 KB en vez de 2 MB. El nombre del archivo trae cuándo lo creó la
    NOAA: si lo rehace, es otro. De las que no se pudieron leer queda el motivo (``.mala``): sin eso, un día de imágenes malas se bajaría
    entero cada vez que se intenta contar, y no quedaría cupo para los demás."""

    carpeta: Path

    def _ruta(self, clave: str) -> Path:
        return self.carpeta / f"{clave.rsplit('/', 1)[-1]}.npz"

    def abre(self, clave: str) -> Optional[Imagen]:
        try:
            with np.load(self._ruta(clave), allow_pickle=False) as z:
                lluvia = z["lluvia"]
        except Exception:  # noqa: BLE001 — no está, o quedó dañada: se baja otra vez
            return None
        return Imagen(_hora_de(clave), lluvia) if lluvia.shape == (malla.FILAS, malla.COLUMNAS) else None

    def guarda(self, clave: str, imagen: Imagen) -> None:
        buf = io.BytesIO()
        np.savez_compressed(buf, lluvia=imagen.lluvia)
        disco.escribe(self._ruta(clave), buf.getvalue())

    def _ruta_mala(self, clave: str) -> Path:
        return self._ruta(clave).with_suffix(".mala")

    def _motivos(self, clave: str) -> list[str]:
        try:
            lector, *motivos = self._ruta_mala(clave).read_text(encoding="utf-8", errors="replace").splitlines()
        except (OSError, ValueError):
            return []
        return motivos if lector == _LECTOR else []

    def mala(self, clave: str) -> Optional[str]:
        """Por qué no se puede leer, si ya se bajó ``VECES`` veces."""
        motivos = self._motivos(clave)
        return motivos[-1] if len(motivos) >= VECES else None

    def anota_mala(self, clave: str, motivo: str) -> None:
        lineas = [_LECTOR, *self._motivos(clave), " ".join(motivo.split())]
        disco.escribe(self._ruta_mala(clave), "\n".join(lineas).encode())

    def olvida(self, antes_de: datetime) -> None:
        for ruta in (*self.carpeta.glob("*.nc.npz"), *self.carpeta.glob("*.nc.mala")):
            for hora, _ in _horas_de(ruta.stem):
                if hora < antes_de:
                    ruta.unlink()


def _baja(trae: Trae, clave: str, memoria: Optional[Memoria]) -> Imagen:
    if memoria is None:
        return leer(trae(BASE + clave), clave)
    mala = memoria.mala(clave)
    if mala:
        raise FuenteError(f"{mala} (ya se bajó {VECES} veces)")
    contenido = trae(BASE + clave)  # si falla la red no es culpa de la imagen
    try:
        imagen = leer(contenido, clave)
    except FuenteError as e:
        memoria.anota_mala(clave, str(e))
        raise
    memoria.guarda(clave, imagen)
    return imagen


def bajar(trae: Trae, claves: list[str], avisa: Callable[[str], None], hilos: int = 4, memoria: Optional[Memoria] = None,
          toleradas: Optional[int] = None) -> list[Imagen]:
    """Las imágenes que se pudieron leer, en orden. Una mala no impide usar las demás, pero se avisa cuál fue y por qué. Si fallan más de las
    ``toleradas``, las otras ya no alcanzarían: no se piden, y salen solo las leídas hasta ahí."""
    fallaron: list[str] = []

    def una(clave: str) -> Optional[Imagen]:
        if toleradas is not None and len(fallaron) > toleradas:
            return None
        try:
            return (memoria.abre(clave) if memoria else None) or _baja(trae, clave, memoria)
        except FuenteError as e:
            fallaron.append(clave)
            avisa(f"imagen descartada: {e}")
            return None

    with ThreadPoolExecutor(hilos) as grupo:
        return [i for i in grupo.map(una, claves) if i is not None]
