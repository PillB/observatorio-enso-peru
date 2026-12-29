"""Lo que se pronosticó, guardado antes de saber qué pasó, en la computadora que calcula. Solo se agrega.

    pronosticos/AAAA/MM/DD/HHMM.npz    uno por cálculo, con la hora de la imagen: la probabilidad publicada y si ya llovía fuerte cerca,
                                       que es el pronóstico ingenuo contra el que se compara
    pronosticos/AAAA/MM/DD/SHA256SUMS  la huella de cada uno, anotada al guardarlo: si después cambia, no se cuenta
    pronosticos/AAAA/MM/DD/ENVIADOS    cuáles recibió el tablero y cuándo: calcular no es haber avisado
    dias/AAAA-MM-DD.zip                a los 21 días queda uno por hora, con las huellas de todos. Pasa al disco externo si hay uno

Lo que ocurrió no se guarda: las imágenes de la NOAA quedan en su archivo público. A los 21 días los pronósticos ya están contados
en ``comprobacion.jsonl``: sobran para volver a contar si aparece un error.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import os
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Collection, Iterable, Optional

import numpy as np

from .. import disco
from . import documento, malla
from .intentos import Basta
from .rasgos import VENTANAS

VERSION = 1
DIAS = 21
ENVIADOS = "ENVIADOS"
HUELLAS = "SHA256SUMS"  # el formato de siempre: se puede revisar con «shasum -a 256 -c SHA256SUMS»
#: Lo que pueden ocupar los datos. Hoy son unos 40 MB, y un día guardado para siempre, 0,4 MB: es más de un año.
TOPE_BYTES = int(os.environ.get("ENSO_TOPE_MB", 500)) * 1_000_000


@dataclass(frozen=True)
class Pronostico:
    """``cruda[ventana, fila, columna]``: la probabilidad del modelo, como número de peldaño (``documento.codifica``).
    ``publicada[ventana, peldaño]``: a qué peldaño la llevó la corrección de ese momento; las dos juntas son lo publicado.
    ``ya``: si había lluvia fuerte a menos de 10 km al emitir. Se guarda la cruda porque de ella aprende ``recalibra.py``:
    si aprendiera de la ya corregida, corregiría dos veces."""

    imagen: datetime
    emitido: datetime
    version: str
    cruda: np.ndarray
    publicada: np.ndarray
    ya: np.ndarray


def ruta(carpeta: Path, imagen: datetime) -> Path:
    return carpeta / "pronosticos" / f"{imagen:%Y/%m/%d/%H%M}.npz"


def guardar(carpeta: Path, x: Pronostico) -> Path:
    """No reemplaza un pronóstico ya guardado: cambiarlo después de saber qué pasó sería hacer trampa."""
    destino = ruta(carpeta, x.imagen)
    if destino.exists():
        return destino
    buf = io.BytesIO()
    np.savez_compressed(buf, version=VERSION, emitido=x.emitido.isoformat(), modelo=x.version, cruda=x.cruda,
                        publicada=x.publicada, ya=np.packbits(x.ya, axis=1))
    disco.escribe(destino, buf.getvalue())
    anotadas = {**huellas(destino.parent), destino.name: hashlib.sha256(buf.getvalue()).hexdigest()}
    disco.escribe(destino.parent / HUELLAS, "".join(f"{suma}  {n}\n" for n, suma in sorted(anotadas.items())).encode())
    return destino


def _pares(lista: Path) -> list[list[str]]:
    """Vacía si no está. Si está y el disco no la entrega, falla: quien agrega una línea borraría las demás."""
    try:
        partes = [x.split() for x in lista.read_text(encoding="ascii", errors="replace").splitlines()]
    except FileNotFoundError:
        return []
    return [x for x in partes if len(x) == 2]


def huellas(del_dia_: Path) -> dict[str, str]:
    return {nombre: suma for suma, nombre in _pares(del_dia_ / HUELLAS)}


def _del_dia(carpeta: Path, dia: date) -> Path:
    return carpeta / "pronosticos" / f"{dia:%Y/%m/%d}"


def recibidos(carpeta: Path, dia: date) -> dict[str, str]:
    """La hora de la imagen de cada pronóstico que recibió el tablero, y cuándo lo recibió."""
    return dict(_pares(_del_dia(carpeta, dia) / ENVIADOS))


def anota_envio(carpeta: Path, imagen: datetime, ahora: datetime) -> None:
    van = {f"{imagen:%H%M}": f"{ahora:%Y-%m-%dT%H:%M:%SZ}", **recibidos(carpeta, imagen.date())}
    disco.escribe(_del_dia(carpeta, imagen.date()) / ENVIADOS, "".join(f"{h} {t}\n" for h, t in sorted(van.items())).encode())


def imagen_de(destino: Path) -> datetime:
    return datetime.strptime("".join(destino.with_suffix("").parts[-4:]), "%Y%m%d%H%M").replace(tzinfo=timezone.utc)


def _horas(rutas: Iterable[Path]) -> list[datetime]:
    """Las horas de esos archivos. Un nombre que no es una hora (las 24:30, un 30 de febrero) no detiene al servicio."""
    salen = []
    for r in rutas:
        with contextlib.suppress(ValueError):
            salen.append(imagen_de(r))
    return sorted(salen)


def _comprobar_huella(anotada: Optional[str], cuerpo: bytes) -> None:
    """Sin huella anotada (un corte entre los dos archivos, o la primera versión del programa) vale lo que diga el npz."""
    if anotada and hashlib.sha256(cuerpo).hexdigest() != anotada:
        raise ValueError("no es el que se guardó al calcular: su huella cambió")


def abrir(destino: Path) -> Pronostico:
    return _interpreta(destino, destino.read_bytes())


def _interpreta(destino: Path, cuerpo: bytes) -> Pronostico:
    imagen = imagen_de(destino)
    with np.load(io.BytesIO(cuerpo), allow_pickle=False) as z:
        if int(z["version"]) != VERSION:
            raise ValueError(f"{destino}: versión {int(z['version'])}, se esperaba {VERSION}")
        cruda, publicada = z["cruda"], z["publicada"]
        ya = np.unpackbits(z["ya"], axis=1, count=cruda.shape[2]).astype(bool)
        _comprobar_tablas(cruda, publicada, ya)
        return Pronostico(imagen, datetime.fromisoformat(str(z["emitido"])), str(z["modelo"]), cruda, publicada, ya)


def _comprobar_tablas(cruda: np.ndarray, publicada: np.ndarray, ya: np.ndarray) -> None:
    """Sin esto, una tabla de otra forma o un peldaño que no existe se nota recién al contar, y detiene la cuenta de todo el día."""
    peldanos = len(documento.PELDANOS)
    muestra = documento.en_documento(malla.peru()).shape
    pedido = ((len(VENTANAS), *muestra), (len(VENTANAS), peldanos), muestra)
    if (cruda.shape, publicada.shape, ya.shape) != pedido or cruda.dtype != np.uint8 or publicada.dtype != np.uint8:
        raise ValueError(f"tablas de {cruda.shape}, {publicada.shape} y {ya.shape}, se esperaba {pedido}")
    if publicada.max() >= peldanos:
        raise ValueError(f"peldaño {publicada.max()}, el último es {peldanos - 1}")


def del_dia(carpeta: Path, dia: date) -> list[Path]:
    return sorted(_del_dia(carpeta, dia).glob("[0-2][0-9][0-5][0-9].npz"))


def horas(carpeta: Path, dia: date) -> list[datetime]:
    """Las horas de las imágenes con que se calculó ese día."""
    return _horas(del_dia(carpeta, dia))


def abrir_dia(carpeta: Path, dia: date, avisa: Callable[[str], None], insiste: bool = False) -> list[Pronostico]:
    """Los pronósticos de un día que se pueden leer. Uno dañado o de otra versión se salta y se dice: no detiene a los demás. Con
    ``insiste``, si es el disco el que no lo entrega (``OSError``) falla el día entero: puede ser cosa de un rato, y contar es para siempre."""
    salen = []
    for r in del_dia(carpeta, dia):
        try:
            cuerpo, anotada = r.read_bytes(), huellas(r.parent).get(r.name)
        except OSError as e:
            if insiste:
                raise
            avisa(f"el disco no entregó un pronóstico guardado, no se cuenta: {r.name} del {dia}: {e}")
            continue
        try:
            _comprobar_huella(anotada, cuerpo)
            salen.append(_interpreta(r, cuerpo))
        except Basta:  # se acabó el tiempo: el archivo no tiene nada
            raise
        except Exception as e:  # noqa: BLE001 — un byte cambiado puede fallar de muchas maneras (zlib, zip, tokenize), y todas se dicen
            avisa(f"pronóstico guardado que no se pudo leer, no se cuenta: {r.name} del {dia}: {type(e).__name__}: {e}")
    return salen


def dias(carpeta: Path) -> list[date]:
    """Los días que tienen algún pronóstico guardado."""
    return sorted({h.date() for h in _horas((carpeta / "pronosticos").glob("*/*/*/[0-2][0-9][0-5][0-9].npz"))})


def ocupa(carpeta: Path) -> int:
    return sum(p.stat().st_size for p in carpeta.rglob("*") if p.is_file())


def borra_dia(carpeta: Path, dia: date) -> None:
    lugar = _del_dia(carpeta, dia)
    for r in (*del_dia(carpeta, dia), lugar / HUELLAS, lugar / ENVIADOS):
        r.unlink(missing_ok=True)
    with contextlib.suppress(OSError):  # algo que no puso este programa: la carpeta queda
        lugar.rmdir()


def _guarda_dia(carpeta: Path, dia: date) -> None:
    """El primero de cada hora, tal como está (ya viene comprimido: apretarlo más ahorra un cuarto). Si el archivo del día ya existe,
    un corte llegó antes de borrar los sueltos, que pueden no estar todos: vale el que está."""
    destino = carpeta / "dias" / f"{dia}.zip"
    if destino.exists():
        return
    por_hora: dict[str, Path] = {}
    for r in del_dia(carpeta, dia):
        por_hora.setdefault(r.name[:2], r)
    with disco.borrador(destino) as aparte:
        with aparte.open("wb") as f:
            with zipfile.ZipFile(f, "w", zipfile.ZIP_STORED) as z:
                for r in (*por_hora.values(), _del_dia(carpeta, dia) / HUELLAS, _del_dia(carpeta, dia) / ENVIADOS):
                    if r.exists():
                        z.write(r, r.name)
            disco.al_disco(f)
        with zipfile.ZipFile(aparte) as z:
            if z.testzip():
                raise OSError(f"el archivo del {dia} no quedó bien escrito: los pronósticos siguen sueltos")


def poda(carpeta: Path, ahora: datetime, contados: Collection[str]) -> None:
    """Lo de hace más de ``DIAS`` días, si ya se contó: queda uno por hora. Después de meses apagada no se borra nada sin contar."""
    for dia in dias(carpeta):
        if ahora.date() - dia > timedelta(days=DIAS) and dia.isoformat() in contados:
            _guarda_dia(carpeta, dia)
            borra_dia(carpeta, dia)


def guardados(carpeta: Path) -> list[Path]:
    """Los archivos de los días ya podados que siguen en esta computadora."""
    return sorted((carpeta / "dias").glob("[0-9]*.zip"))


def muda(carpeta: Path, externo: Path) -> int:
    """Pasa al disco externo los días guardados. Cada uno se borra de aquí recién cuando se leyó de allá, es igual y el disco sigue
    puesto: si lo sacan en medio, lo copiado puede haber quedado en una carpeta de esta computadora con el mismo nombre."""
    lista = guardados(carpeta)
    for z in lista:
        disco.copia(z, externo / z.name, disco.sha256(z))
        if not (externo / disco.MARCA).exists():
            raise OSError(f"se desconectó el disco externo: {z.name} sigue en esta computadora")
        z.unlink()
    return len(lista)


def hace_lugar(carpeta: Path, tope: int = TOPE_BYTES) -> tuple[int, int]:
    """Pasado el tope, borra de lo más viejo a lo más nuevo: primero imágenes del satélite, que se pueden bajar otra vez, y después días
    guardados. Devuelve cuántas y cuántos. La cuenta de los aciertos y lo que falta contar no se tocan. Si borrando todo eso no alcanza,
    lo que ocupa es otra cosa: no borra nada y falla."""
    sobra, imagenes, dias_ = ocupa(carpeta) - tope, sorted((carpeta / "imagenes").glob("*.npz")), guardados(carpeta)
    pesan = {p: p.stat().st_size for p in (*imagenes, *dias_)}
    if sobra > sum(pesan.values()):
        raise OSError(f"los datos pasan de {tope / 1e6:.0f} MB y no es por lo que guarda este programa: revisar qué hay en {carpeta}")
    borrados = []
    for p, pesa in pesan.items():
        if sobra <= 0:
            break
        p.unlink()
        borrados.append(p)
        sobra -= pesa
    return len(set(borrados) & set(imagenes)), len(set(borrados) & set(dias_))


def ultima_imagen(carpeta: Path, ahora: datetime) -> datetime | None:
    """La imagen del último pronóstico guardado, de ayer o de hoy. Sale del nombre: un archivo que no se puede abrir no impide
    calcular el siguiente."""
    for dia in (ahora.date(), ahora.date() - timedelta(days=1)):
        hay = horas(carpeta, dia)
        if hay:
            return hay[-1]
    return None
