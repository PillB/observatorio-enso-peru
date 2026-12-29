"""Qué pasó de verdad con cada pronóstico: se cuenta un día entero cuando ya terminó y se agrega una línea por día.

Cada línea de ``comprobacion.jsonl`` lleva cuentas, no puntajes: cuántas celdas tuvieron cada probabilidad y en cuántas
llovió fuerte, por ventana y región. Con eso se calcula después cualquier puntaje de cualquier conjunto de días, sin volver a
leer nada, y también la corrección de la probabilidad (``recalibra.py``).

Tres cuidados, que son los que más se olvidan: se cuenta lo publicado, no lo recalculado; se compara siempre con dos
pronósticos ingenuos (lo habitual a esa hora en esa región y «sigue donde está»); y los días sin pronóstico quedan
anotados, porque un servicio que se calla cuando llueve también falla.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterable, Optional

import numpy as np

from .. import disco
from ..tablero.pro_red import FuenteError
from . import archivo, documento, malla
from .documento import en_documento
from .goes import CADA, Imagen
from .intentos import Basta
from .rasgos import FALTA_MAXIMA, FUERTE, REGIONES, VENTANAS, falta, limites, maximo_cerca, region

NOMBRE = "comprobacion.jsonl"
#: Las líneas que no se entienden y todavía no se sabe de qué día eran.
DANADAS = "comprobacion.danadas"
#: La forma de cada línea. Las de otra versión se conservan en el archivo y no se suman: sus tablas no son comparables.
VERSION = 1
#: Un día se cierra cuando ya pasó la última ventana de su último pronóstico y llegaron sus imágenes.
CIERRE = timedelta(hours=7)
#: Cuántas veces se intenta contar un día, una cada tres horas (``vuelta.py``): cinco y siete días de computadora prendida. Pasada la
#: espera se cuenta con las imágenes que la NOAA haya publicado, si se pueden bajar; pasado el plazo, con las que se bajen. Se cuentan
#: intentos y no días desde entonces: lo contado no se cambia, y al volver de dos semanas apagada una falla de un rato no puede fijarlo.
ESPERA, PLAZO = 40, 56
#: Puede faltar una de cada tantas imágenes de una ventana: con más huecos no se sabe si llovió.
UNA_DE = 6
ESPERADAS = 96  # una emisión cada 15 minutos, con la computadora encendida todo el día


def ocurrio(imagenes: Iterable[Imagen], desde: datetime, hasta: datetime) -> Optional[tuple[np.ndarray, np.ndarray]]:
    """Dónde hubo lluvia fuerte a menos de 10 km en la ventana y dónde se sabe si la hubo; ``None`` si faltan imágenes.

    Se sabe donde casi todas las imágenes tenían dato, llueva o no. Contar además las celdas a medio ver en que sí se vio
    llover parece gratis y no lo es: de esas celdas solo entrarían las de lluvia, y el modelo parecería quedarse corto."""
    dentro, todas = [i.lluvia for i in imagenes if desde < i.hora <= hasta], (hasta - desde) // CADA
    pueden_faltar = todas // UNA_DE - (todas - len(dentro))
    if pueden_faltar < 0:
        return None
    si = en_documento(maximo_cerca(np.max(np.nan_to_num(np.stack(dentro)), 0) >= FUERTE)) > 0
    huecos = [en_documento(falta(x)) > FALTA_MAXIMA for x in dentro if not np.isfinite(x).all()]
    a_ciegas = np.sum(huecos, axis=0) if huecos else np.zeros(si.shape)
    return si, a_ciegas <= pueden_faltar


def _ceros(*forma: int) -> np.ndarray:
    return field(default_factory=lambda: np.zeros((len(VENTANAS), *forma, 2), np.int64))


@dataclass
class Cuenta:
    """Celdas contadas; el último índice de cada tabla es si llovió fuerte.

    ``celdas[ventana, región, ya llovía, peldaño publicado]``, ``franjas[ventana, región, ya llovía, tramo de 3 horas]`` y
    ``crudas[ventana, región, peldaño antes de corregir]``. «Ya llovía» va aparte porque acertar que sigue lloviendo es lo fácil: lo
    que da tiempo de actuar es acertar dónde *empieza*.
    """

    celdas: np.ndarray = _ceros(len(REGIONES), 2, len(documento.PELDANOS))
    franjas: np.ndarray = _ceros(len(REGIONES), 2, 8)
    crudas: np.ndarray = _ceros(len(REGIONES), len(documento.PELDANOS))

    def suma(self, k: int, x: archivo.Pronostico, franja: int, si: np.ndarray, se_sabe: np.ndarray) -> None:
        """Solo las celdas en que se dio una probabilidad y se sabe qué pasó."""
        donde = en_documento(malla.peru()) & se_sabe & (x.cruda[k] < len(documento.PELDANOS))
        r, ya, llovio = en_documento(region()).astype(np.int64)[donde], x.ya[donde].astype(np.int64), si[donde].astype(np.int64)
        cruda = x.cruda[k][donde].astype(np.int64)
        np.add.at(self.celdas[k], (r, ya, x.publicada[k][cruda], llovio), 1)
        np.add.at(self.franjas[k], (r, ya, franja, llovio), 1)
        np.add.at(self.crudas[k], (r, cruda, llovio), 1)


def franja_local(momento: datetime) -> int:
    """En qué tramo de 3 horas de Lima cae (0 es de 00 a 03)."""
    return ((momento - timedelta(hours=5)).hour) // 3


def cuenta_dia(pronosticos: list[archivo.Pronostico], imagenes: list[Imagen]) -> tuple[Cuenta, int]:
    """Las cuentas del día y cuántas ventanas no se pudieron comprobar."""
    cuenta, sin_saber = Cuenta(), 0
    for x in pronosticos:
        for k, numero in enumerate(VENTANAS):
            desde, hasta = limites(x.imagen, numero)
            visto = ocurrio(imagenes, desde, hasta)
            if visto is None:
                sin_saber += 1
                continue
            cuenta.suma(k, x, franja_local(desde + (hasta - desde) / 2), *visto)
    return cuenta, sin_saber


def linea(dia: date, pronosticos: list[archivo.Pronostico], imagenes: list[Imagen], esperados: int = ESPERADAS, recibidos: int = 0) -> dict:
    """``emitidos``: los que se calcularon a su hora, que son los que se cuentan. ``recibidos``: los que además llegaron al tablero."""
    cuenta, sin_saber = cuenta_dia(pronosticos, imagenes)
    return {"v": VERSION, "dia": dia.isoformat(), "emitidos": len(pronosticos), "recibidos": recibidos, "esperados": esperados, "sinSaber": sin_saber,
            "versiones": sorted({x.version for x in pronosticos}), "celdas": cuenta.celdas.tolist(),
            "franjas": cuenta.franjas.tolist(), "crudas": cuenta.crudas.tolist()}


def _lineas(carpeta: Path, nombre: str = NOMBRE) -> list[str]:
    ruta = carpeta / nombre
    return [x for x in ruta.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()] if ruta.exists() else []


def _huella(x: dict) -> str:
    return hashlib.sha256(json.dumps(x, separators=(",", ":")).encode()).hexdigest()[:16]


def sella(x: dict) -> str:
    """La línea con su huella: un solo bit cambiado puede dejar un número distinto y perfectamente legible."""
    return json.dumps({**x, "huella": _huella(x)}, separators=(",", ":"))


@lru_cache(maxsize=4000)
def _dia(texto: str) -> Optional[dict]:
    """Una línea dañada no detiene el pronóstico ni la cuenta: vale como un día sin contar, y si es de esta semana se cuenta otra vez.

    Cada vuelta lee la cuenta entera unas trece veces: se revisa cada línea una sola. Lo que devuelve es el mismo objeto para todos y nadie lo cambia."""
    try:
        x = json.loads(texto)
        huella = x.pop("huella", None)
        if huella is not None and huella != _huella(x):
            return None
        date.fromisoformat(x["dia"])
        return _revisa_forma({"recibidos": 0, **x}) if x.get("v") == VERSION else x
    except Basta:
        raise
    except Exception:  # noqa: BLE001 — no es JSON, no es un objeto, le falta algo: es lo mismo
        return None


#: ``recibidos`` y la huella no estaban en la primera versión del programa, que corrió cuando el tablero todavía no recibía a nadie.
_NUMEROS = ("emitidos", "recibidos", "esperados", "sinSaber")


def _revisa_forma(x: dict) -> dict:
    tablas = {f: getattr(Cuenta(), f).shape for f in ("celdas", "franjas", "crudas")}
    if x.keys() != {"v", "dia", "versiones", *_NUMEROS, *tablas}:
        raise ValueError("no tiene lo que tiene que tener")
    leidas = {f: np.array(x[f]) for f in tablas}
    numeros = np.concatenate([[x[k] for k in _NUMEROS], *(t.ravel() for t in leidas.values())])
    if {f: t.shape for f, t in leidas.items()} != tablas or numeros.dtype != np.int64 or numeros.min() < 0:
        raise ValueError("una tabla de otra forma, o con lo que no puede ser una cuenta")
    ",".join(x["versiones"])  # son textos
    return x


def leer(carpeta: Path, avisa: Callable[[str], None] = print) -> list[dict]:
    """Los días ya contados, solo los de esta ``VERSION``, en orden: uno que esperó sus imágenes se anotó después que otros."""
    dias = [_dia(x) for x in _lineas(carpeta)]
    if None in dias:
        avisa(f"{NOMBRE}: {dias.count(None)} líneas dañadas de {len(dias)}, no se usan")
    return sorted((x for x in dias if x and x.get("v") == VERSION), key=lambda x: x["dia"])


def _escribe_si_cambia(ruta: Path, lineas: Iterable[str]) -> None:
    texto = "".join(f"{t}\n" for t in lineas).encode()
    if texto != (ruta.read_bytes() if ruta.exists() else b""):
        disco.escribe(ruta, texto)


def sanea(carpeta: Path) -> int:
    """Aparta las líneas dañadas y les pone huella a las que no la traían. Devuelve cuántas apartó. Primero escribe las apartadas: un corte
    en medio las deja en los dos lados, y no en ninguno."""
    lineas = _lineas(carpeta)
    danadas = [t for t in lineas if not _dia(t)]
    if danadas:
        _escribe_si_cambia(carpeta / DANADAS, dict.fromkeys([*_lineas(carpeta, DANADAS), *danadas]))
    _escribe_si_cambia(carpeta / NOMBRE, map(_con_huella, (t for t in lineas if t not in danadas)))
    return len(danadas)


def _con_huella(texto: str) -> str:
    """Las de otra versión quedan como están."""
    x = _dia(texto)
    return texto if '"huella"' in texto or x.get("v") != VERSION else sella(x)


def respalda(aqui: Path, alla: Path) -> int:
    """Deja en las dos carpetas la misma cuenta, con los días que tenga cualquiera. Devuelve cuántos faltaban ``aqui``.

    Es lo único que no se puede volver a hacer. Copiar encima no alcanza: después de una instalación nueva o de una línea dañada, la copia buena
    es la otra. Si un día está en las dos y no es igual, vale el de ``alla``, que se guardó antes: lo contado no se cambia."""
    for c in (aqui, alla):
        sanea(c)
    de_aqui, de_alla = _por_dia(aqui), _por_dia(alla)
    juntos = {**de_aqui, **de_alla}
    for c, tenia in ((alla, de_alla), (aqui, de_aqui)):
        _escribe_si_cambia(c / NOMBRE, (juntos[k] for k in sorted(juntos)))
        _recuperadas(c, {dia for dia, _ in juntos.keys() - tenia.keys()})
    return len(juntos) - len(de_aqui)


def _por_dia(carpeta: Path) -> dict[tuple[str, str], str]:
    """Las líneas como están escritas, por día y versión."""
    return {(x["dia"], str(x.get("v"))): t for t in _lineas(carpeta) if (x := _dia(t))}


def _dia_escrito(danada: str) -> Optional[str]:
    """El día de una línea dañada, si esa parte se entiende."""
    m = re.search(r'"dia":"(\d{4}-\d\d-\d\d)"', danada)
    return m[1] if m else None


def _recuperadas(carpeta: Path, llegaron: set[str]) -> None:
    """Si del otro lado llegaron tantos días como líneas dañadas quedaban sin saber de cuándo eran, eran esos."""
    danadas = _lineas(carpeta, DANADAS)
    sin_dia = [t for t in danadas if _dia_escrito(t) is None]
    if danadas and len(llegaron - {_dia_escrito(t) for t in danadas}) >= len(sin_dia):
        _escribe_si_cambia(carpeta / DANADAS, (t for t in danadas if t not in sin_dia and _dia_escrito(t) not in llegaron))


def cierre(dia: date) -> datetime:
    return datetime.combine(dia, time(), timezone.utc) + timedelta(days=1) + CIERRE


def abierto(ahora: datetime) -> date:
    """El primer día que todavía no se cierra."""
    return (ahora - CIERRE).date()


def _callados(carpeta: Path, guardados: list[date], hasta: date) -> list[date]:
    """Los días sin ningún pronóstico ni anotación, desde que esto empezó. Uno que sí se contó y cuya línea se dañó no estuvo callado: si se
    sabe cuál es, no se anota; si no, se dejan sin anotar tantos como líneas así, los más viejos. Los de las últimas tres semanas no tienen esa duda:
    de ellos se guardan los pronósticos."""
    danadas = [_dia_escrito(t) for t in (*_lineas(carpeta, DANADAS), *_lineas(carpeta)) if not _dia(t)]
    dias = {dia for dia, _ in _por_dia(carpeta)} | {d.isoformat() for d in guardados}
    if not dias:
        return []
    faltan = [d for d in _desde(min(dias), hasta) if d.isoformat() not in dias.union(danadas)]
    dudosos = [d for d in faltan if hasta - d > timedelta(days=archivo.DIAS)]
    return faltan[min(len(dudosos), danadas.count(None)):]


def _desde(dia: str, hasta: date) -> list[date]:
    primero = date.fromisoformat(dia)
    return [primero + timedelta(days=n) for n in range((hasta - primero).days)]


def pendientes(carpeta: Path, ahora: datetime) -> list[date]:
    """Los días cerrados que aún no se contaron, del más viejo al más nuevo, por mucho que la computadora haya estado apagada. Uno
    sin ningún pronóstico también: un servicio callado todo el día es una falla, no un día que no existió."""
    guardados, hasta = archivo.dias(carpeta), abierto(ahora)
    contados = {x["dia"] for x in leer(carpeta, lambda _: None)}  # el cálculo ya avisó de las dañadas
    con_algo = {d for d in guardados if d < hasta and d.isoformat() not in contados}
    return sorted(con_algo.union(_callados(carpeta, guardados, hasta)))


#: Las imágenes entre dos horas. Falla sin bajar nada si se publicaron menos que las pedidas, y también si de las publicadas
#: no se pudo leer esa parte.
TraeImagenes = Callable[[datetime, datetime, int, float], list[Imagen]]


def _imagenes_del_dia(dia: date, trae: TraeImagenes, intentos: int) -> list[Imagen]:
    """Las de las 31 horas que hacen falta. Con pocas falla y el día queda pendiente: puede que la NOAA publique las demás."""
    inicio, fin = datetime.combine(dia, time(), timezone.utc), cierre(dia)
    todas = (fin - inicio) // CADA
    minimo = 0 if intentos >= ESPERA else todas - todas // UNA_DE
    imagenes = trae(inicio, fin, minimo, 0 if intentos >= PLAZO else 1 - 1 / UNA_DE)
    if len(imagenes) < minimo:
        raise FuenteError(f"del {dia} se pudieron leer {len(imagenes)} imágenes de {todas}")
    return imagenes


def comprobar_dia(carpeta: Path, dia: date, trae: TraeImagenes, intentos: int = 0, avisa: Callable[[str], None] = print,
                  esperados: int = ESPERADAS) -> dict:
    """Cuenta un día y agrega su línea al archivo. Pasada la ``ESPERA`` se cuenta aunque falten imágenes, y lo que no se pudo
    comprobar queda dicho en ``sinSaber``: un día sin satélite que no se anota es un día malo que desaparece de los aciertos."""
    pronosticos = archivo.abrir_dia(carpeta, dia, avisa, insiste=intentos < PLAZO)
    imagenes = _imagenes_del_dia(dia, trae, intentos) if pronosticos else []
    nueva = linea(dia, pronosticos, imagenes, esperados, len(archivo.recibidos(carpeta, dia)))
    texto = "\n".join([*_lineas(carpeta), sella(nueva)]) + "\n"
    disco.escribe(carpeta / NOMBRE, texto.encode("utf-8"))
    return nueva
