"""El pronóstico de cada lunes, sellado antes de que existan los precios de esa semana. Es la única prueba a ciegas: la demás historia ya la vio alguien.

Hace el pronóstico de la pantalla y guarda aparte, en un archivo que nunca se vuelve a escribir, lo que respondió cada regla en cada alimento: también la que no
se publicó, porque de ahí salen los casos que le faltan. Con eso van la hora, el commit y la huella de los datos. Corre solo, sin preguntar nada. No sella si:

* en Lima todavía no es ese lunes, o ya pasó el martes: los precios del lunes ya se conocen aunque el archivo no los traiga;
* los datos ya traen un día de esa semana;
* lo último que se sabe de un alimento es de antes de la semana que terminó: la fuente viene atrasada;
* el código tiene cambios sin guardar.

Si una pregunta no puede responder, se niega entero, para intentarlo otra vez con la fuente al día. Desde las seis de la tarde del lunes ya no espera: sella las
que sí pueden, y el sello dice en ``calla`` por qué falta la otra.

La hora la escribe esta máquina y no prueba nada: lo que la prueba es subir el archivo ese mismo día a GitHub, que guarda cuándo llegó.

El índice de precios se vuelve a empalmar cada año y cambia de nivel. Por eso el sello dice de qué día y de qué precio parte: al poner la nota, los dos se
toman de una misma edición y se compara cuánto cambió.

Uso, desde ``python/``, con los archivos del SIEA recién leídos::

    python -m enso.cadenas.pronostico_sello CARPETA CARPETA_DE_SELLOS salida.json 2027-01-04

Termina con 0 si selló, 3 si ese lunes ya tenía sello (la pantalla sale del que está) y 4 si se negó, con el motivo. Cualquier otro número es una falla.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable, NamedTuple, TypeVar

import numpy as np

from .pronostico_banco import Corrida
from .pronostico_cuestiones import CUESTIONES, corridas, tabla
from .pronostico_notas import CON_NOTA
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista, lunes_de
from .pronostico_publica import arma, examenes, partida, prueba_de, reglas_de

#: Las reglas que se sellan, se publiquen o no. En cada pregunta va la que repite lo último: sin ella no se sabría si las otras ganan algo.
REGLAS = {"precio-mayor": ("ultimo-dia+corrige", "reciente+corrige"), "ingreso": ("ultimo", "arima"),
          "precio-consumidor": ("ultimo-dia+corrige", "reciente+corrige", "junta+corrige", "brecha+corrige", "brecha-sin-mayorista+corrige")}
#: Cómo termina el programa. El 1 y el 2 quedan para una falla del código y para quien lo llamó mal.
SELLADO, YA_SELLADO, SE_NIEGA = 0, 3, 4
#: El SIEA publica el precio de un día al día siguiente, por la tarde: el martes es lo más tarde que todavía se puede no saber el del lunes.
TARDE = 1
#: La hora del lunes en Lima hasta la que se espera por todas.
ESPERA = 18
#: Cuántos días del precio de partida se guardan.
ULTIMOS = 10
T = TypeVar("T")
LIMA = timezone(timedelta(hours=-5))
AQUI = Path(__file__).parent


def huella(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


def _de_datos(ruta: Path) -> str:
    """De lo que dice el archivo y no del comprimido, que cambia cada vez que se escribe."""
    return huella(gzip.decompress(ruta.read_bytes()))


def _firme(sello: dict) -> str:
    return huella(json.dumps({k: v for k, v in sello.items() if k != "huella"}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())


def intacto(sello: dict) -> bool:
    return sello.get("huella") == _firme(sello)


def codigo() -> str:
    """El commit con que se hace. Con cambios sin guardar, nadie podría repetirlo."""
    def git(*orden: str) -> str:
        return subprocess.run(["git", *orden], cwd=AQUI, capture_output=True, text=True, check=True, timeout=30).stdout.strip()
    if cambios := git("status", "--porcelain", "--", "."):
        raise DatosNoSirven(f"hay cambios sin guardar en el código: {cambios.splitlines()[0].strip()}")
    return git("rev-parse", "HEAD")


def a_tiempo(lunes: date, ahora: datetime) -> int:
    """Cuántos días tarde va."""
    tarde = (ahora.astimezone(LIMA).date() - lunes).days
    if not 0 <= tarde <= TARDE:
        raise DatosNoSirven(f"en Lima es {lunes + timedelta(days=tarde)} y el {lunes} solo se sella ese lunes o el martes")
    return tarde


def espera(lunes: date, ahora: datetime) -> bool:
    en_lima = ahora.astimezone(LIMA)
    return en_lima.date() == lunes and en_lima.hour < ESPERA


def sin_empezar(lunes: date, t: Tabla) -> None:
    if (ultimo := date.fromordinal(int(t.dia.max()))) >= lunes:
        raise DatosNoSirven(f"los datos ya traen el {ultimo}: los precios de esa semana empezaron a existir")


def cifra(x: float) -> float:
    return float(f"{x:.6g}")


def _ultimos(vista: Vista, serie: str, lugar: str) -> list[list]:
    """Los últimos días conocidos: al poner la nota dicen si desde entonces el índice cambió de nivel."""
    dias = vista.dias(serie, lugar)
    return [[(lunes_de(vista.primera + int(n)) + timedelta(days=int(d))).isoformat(), cifra(dias[n, d])] for n, d in np.argwhere(np.isfinite(dias))[-ULTIMOS:]]


def _de_una_regla(c: Corrida, vista: Vista, regla: str) -> list[dict]:
    salen, q = [], c.cuantiles[c.modelos.index(regla), -1]
    cuales = [list(c.pregunta.niveles).index(n) for n in CON_NOTA]
    for k, objetivo in enumerate(c.pregunta.objetivos):
        dia, valor = partida(vista, *objetivo)
        salen.append({"regla": regla, "serie": objetivo[0], "lugar": objetivo[1], "parteDe": {"fecha": dia.isoformat(), "valor": cifra(valor), "ultimos": _ultimos(vista, *objetivo)},
                      "niveles": list(CON_NOTA), "semanas": [[cifra(x) for x in semana] for semana in q[k][:, cuales]]})
    return salen


class Semana(NamedTuple):
    """Lo que un lunes responde cada regla de una pregunta, y lo que va a la pantalla."""

    respuestas: list[dict]
    pantalla: list[dict]


def nombres_de(grupo: str, lunes: date) -> list[str]:
    return [*dict.fromkeys([*REGLAS[grupo], *reglas_de(prueba_de(grupo, lunes))])]


def responde(t: Tabla, grupo: str, c: Corrida) -> Semana:
    """El último lunes de la corrida."""
    lunes = c.origenes[-1]
    vista = t.vista(lunes)
    return Semana([{"grupo": grupo, **r} for regla in REGLAS[grupo] for r in _de_una_regla(c, vista, regla)],
                  arma(t, grupo, c, prueba_de(grupo, lunes)))


def por_grupo(grupos: Iterable[str], hace: Callable[[str], T], calla: dict[str, str], todos: bool) -> dict[str, T]:
    """Con ``todos``, la que no puede responder detiene a las demás. Si no, su motivo queda en ``calla``: también si falta su archivo o su biblioteca."""
    salen = {}
    for grupo in grupos:
        try:
            salen[grupo] = hace(grupo)
        except (DatosNoSirven, ImportError, OSError) as exc:
            if todos:
                raise DatosNoSirven(f"{grupo} no puede responder. {type(exc).__name__}: {exc}") from exc
            calla[grupo] = f"{type(exc).__name__}: {exc}"
    return salen


def _huellas(carpeta: Path, grupos: Iterable[str]) -> dict[str, str]:
    return {a: _de_datos(carpeta / a) for a in sorted({a for g in grupos for a in CUESTIONES[g].archivos})}


def sella(carpeta: Path, lunes: date, ahora: datetime, commit: str) -> dict:
    tarde, todos, calla = a_tiempo(lunes, ahora), espera(lunes, ahora), {}
    tablas = por_grupo(REGLAS, lambda g: tabla(carpeta, g, Uso.PUBLICAR), calla, todos)
    for t in tablas.values():
        sin_empezar(lunes, t)
    semanas = por_grupo(tablas, lambda g: responde(tablas[g], g, corridas(tablas[g], g, lunes, nombres_de(g, lunes), procesos=4)), calla, todos).values()
    if not semanas:
        raise DatosNoSirven(f"ninguna pregunta puede responder: {calla}")
    pantalla = [p for s in semanas for p in s.pantalla]
    sello = {"lunes": lunes.isoformat(), "hecho": ahora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "tarde": tarde, "commit": commit,
             "datos": _huellas(carpeta, tablas), "respuestas": [r for s in semanas for r in s.respuestas],
             "calla": calla, "publicados": {p["nodo"]: p["modelo"] if p["publicable"] else None for p in pantalla},
             "pantalla": {"pronosticos": pantalla, "examen": examenes(lunes)}}
    return {**sello, "huella": _firme(sello)}


def el_que_esta(ruta: Path) -> dict:
    try:
        sello = json.loads(ruta.read_text(encoding="utf-8"))
    except ValueError:
        sello = {}
    if not intacto(sello):
        raise DatosNoSirven(f"{ruta.name} ya está, y su huella no corresponde a lo que dice: alguien lo cambió o quedó a medias")
    return sello


def _guarda(ruta: Path, sello: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "x", encoding="utf-8") as f:
        f.write(json.dumps(sello, ensure_ascii=False, indent=1) + "\n")


def deja(carpeta: Path, ruta: Path, salida: Path, lunes: date) -> tuple[dict, bool]:
    """El sello, y si ya estaba. Correrlo dos veces no cambia nada: la segunda vuelve a escribir la pantalla con lo que dice el sello."""
    estaba = ruta.exists()
    sello = el_que_esta(ruta) if estaba else sella(carpeta, lunes, datetime.now(timezone.utc), codigo())
    if not estaba:
        _guarda(ruta, sello)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(sello["pantalla"], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for grupo, motivo in sello["calla"].items():
        print(f"::warning::{grupo} no respondió, y el sello lo dice. {motivo}")
    print(f"{ruta.name} {'ya estaba sellado' if estaba else 'sellado'}, con {len(sello['respuestas'])} respuestas. Huella {sello['huella']}")
    return sello, estaba


def en_la_rama(datos: Path, rama: Path, lunes: date) -> None:
    """Lo que llama la ronda (``ronda.py``). Si no se puede, ``DatosNoSirven`` con el motivo: el pronóstico anterior sigue valiendo."""
    deja(datos, rama / "sellos" / f"{lunes}.json", rama / "partes" / "pronosticos.json", lunes)


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__)
        return 2
    lunes = date.fromisoformat(argv[3])
    try:
        _, estaba = deja(Path(argv[0]), Path(argv[1]) / f"{lunes}.json", Path(argv[2]), lunes)
        return YA_SELLADO if estaba else SELLADO
    except (DatosNoSirven, OSError) as exc:
        print(f"::error::No se selló el pronóstico. {exc}")
        return SE_NIEGA


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
