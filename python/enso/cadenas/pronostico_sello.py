"""El pronóstico de cada lunes, sellado antes de que existan los precios de esa semana. Es la única prueba a ciegas: la demás historia ya la vio alguien.

Hace el pronóstico de la pantalla y guarda aparte, en un archivo que nunca se vuelve a escribir, lo que respondió cada regla en cada alimento: también la que no
se publicó, porque de ahí salen los casos que le faltan. Con eso van la hora, el commit y la huella de los datos. Corre solo, sin preguntar nada. No sella si:

* en Lima todavía no es ese lunes, o ya pasó el martes: los precios del lunes ya se conocen aunque el archivo no los traiga;
* los datos ya traen un día de esa semana;
* falta un archivo o una biblioteca, o un archivo está roto: se intenta otra vez en la ronda que sigue, hasta las seis de la tarde del lunes;
* el código tiene cambios sin guardar.

Si una pregunta, un alimento o una regla no puede responder con los datos que hay, sella lo demás sin esperar y dice en ``calla`` por qué falta: un precio que llegue
durante el lunes ya no cuenta para ese lunes. Pasó en enero de 2023, 2025 y 2026: hasta la tercera semana casi no hubo precios de los puestos. En la pantalla sigue una semana más lo que se
dijo de ella el lunes anterior, si su firma es la misma.

La hora la escribe esta máquina y no prueba nada: lo que la prueba es subir el archivo ese mismo día a GitHub, que guarda cuándo llegó.

El índice de precios se vuelve a empalmar cada año y cambia de nivel. Por eso el sello dice de qué día y de qué precio parte: al poner la nota, los dos se
toman de una misma edición y se compara cuánto cambió.

Uso, desde ``python/``, con los archivos del SIEA recién leídos::

    python -m enso.cadenas.pronostico_sello CARPETA CARPETA_DE_SELLOS salida.json 2027-01-04 [firma.json]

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
from typing import Callable, Iterable, NamedTuple, Optional, TypeVar

import numpy as np

from . import pronostico_alza as alza
from .pronostico_banco import Corrida
from .pronostico_consumo import CONSUMO
from .pronostico_cuestiones import CUESTIONES, corridas, faltan, tabla
from .pronostico_notas import CON_NOTA
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista, lunes_de
from .pronostico_publica import NODO, arma, examenes, firmas_de, la_corre_la_ronda, partida, prueba_de, reglas_de

#: Las reglas que se sellan, se publiquen o no. En cada pregunta va la que repite lo último: sin ella no se sabría si las otras ganan algo.
REGLAS = {"precio-mayor": ("ultimo-dia+corrige", "reciente+corrige", "ultimo-dia+salto"), "ingreso": ("ultimo", "arima"),
          "precio-consumidor": ("ultimo-dia+corrige", "reciente+corrige", "junta+corrige", "junta-sin-mayorista+corrige", "brecha+corrige",
                                "brecha-sin-mayorista+corrige")}
#: Por qué una pregunta puede no responder. Leer un archivo roto o que falta, y lo que falta instalar, se arreglan en unas horas. Lo demás, con los mismos datos, no.
DE_AQUI = (ImportError, OSError)
NO_PUDO = (DatosNoSirven, *DE_AQUI)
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


#: Por pregunta, la firma de la validación. ``None``: las primeras, que vienen con el código.
Firmas = Optional[dict[str, dict]]


class Semana(NamedTuple):
    """Lo que un lunes responde cada regla de una pregunta, y lo que va a la pantalla."""

    respuestas: list[dict]
    pantalla: list[dict]
    #: Lo que hoy no responde, con su motivo: un alimento (``precio-mayor.limon``) o una regla que no va a la pantalla (``precio-mayor:reciente+corrige``).
    calla: dict[str, str]


def _las_de_la_pantalla(grupo: str, lunes: date, firmas: Firmas) -> list[str]:
    """Ninguna, si la que va a la pantalla dice lo suyo en el sello de los aspirantes."""
    prueba = prueba_de(grupo, lunes, firmas)
    return reglas_de(prueba) if la_corre_la_ronda(grupo, prueba["modelo"]) else []


def nombres_de(grupo: str, lunes: date, firmas: Firmas = None) -> list[str]:
    return [*dict.fromkeys([*REGLAS[grupo], *_las_de_la_pantalla(grupo, lunes, firmas)])]


def _corridas(t: Tabla, grupo: str, lunes: date, firmas: Firmas) -> Corrida:
    return corridas(t, grupo, lunes, nombres_de(grupo, lunes, firmas), procesos=4, piden=_las_de_la_pantalla(grupo, lunes, firmas))


def _con_alza(t: Tabla, grupo: str, c: Corrida, pantalla: list[dict]) -> tuple[list[dict], dict[str, str]]:
    """Solo el puesto dice cuántas de cada 100 veces va a costar más."""
    pantalla, motivo = alza.agrega(t, c, pantalla, alza.firma_de(alza.FIRMA)) if grupo == CONSUMO else (pantalla, "")
    return pantalla, {"alza": motivo} if motivo else {}


def _mueve(p: dict) -> dict:
    """Cuánto se mueve ese alimento y cuánto saltó, como en la pantalla: por encima del freno o del salto nadie vio ese pronóstico."""
    return {k: p[k] for k in ("movido", "salto") if k in p}


def responde(t: Tabla, grupo: str, c: Corrida, firmas: Firmas = None) -> Semana:
    """El último lunes de la corrida."""
    lunes = c.origenes[-1]
    vista, motivos = t.vista(lunes), {f.modelo: f.motivo for f in c.fallas if f.origen == lunes}
    pantalla = arma(t, grupo, c, prueba_de(grupo, lunes, firmas)) if _las_de_la_pantalla(grupo, lunes, firmas) else []
    mueve = [*map(_mueve, pantalla)] or [{}] * len(c.pregunta.objetivos)
    respuestas = [{"grupo": grupo, **r, **m} for regla in REGLAS[grupo] if regla in c.modelos for r, m in zip(_de_una_regla(c, vista, regla), mueve)]
    pantalla, sin_alza = _con_alza(t, grupo, c, pantalla)
    return Semana(respuestas, pantalla, {**faltan(vista, grupo), **{f"{grupo}:{r}": motivos[r] for r in REGLAS[grupo] if r not in c.modelos}, **sin_alza})


def por_grupo(grupos: Iterable[str], hace: Callable[[str], T], calla: dict[str, str], detienen: tuple[type[Exception], ...]) -> dict[str, T]:
    """El motivo de la que no puede responder queda en ``calla``. Las fallas de ``detienen`` paran a todas: son las que se pueden arreglar en unas horas."""
    salen = {}
    for grupo in grupos:
        try:
            salen[grupo] = hace(grupo)
        except NO_PUDO as exc:
            if isinstance(exc, detienen):
                raise DatosNoSirven(f"{grupo} no puede responder. {type(exc).__name__}: {exc}") from exc
            calla[grupo] = f"{type(exc).__name__}: {exc}"
    return salen


def _huellas(carpeta: Path, grupos: Iterable[str]) -> dict[str, str]:
    return {a: _de_datos(carpeta / a) for a in sorted({a for g in grupos for a in CUESTIONES[g].archivos})}


def _firmas(ruta: Optional[Path], lunes: date, calla: dict[str, str], todos: bool) -> Firmas:
    """Si el archivo está roto se espera, como a una fuente atrasada. Cuando ya no se puede esperar se sella sin firma: los sellos cuentan y nada se publica."""
    try:
        return firmas_de(ruta, lunes)
    except DatosNoSirven as exc:
        if todos:
            raise
        calla["firma"] = str(exc)
        return dict.fromkeys(NODO)


def _sigue(p: dict, prueba: dict) -> bool:
    return bool(prueba["firma"]) and p["modelo"] in reglas_de(prueba) and p["nodo"].split("-")[1] not in prueba["sinFirma"]


def _nodos(faltan: Iterable[str]) -> set[str]:
    """De ``precio-mayor`` o ``precio-mayor.limon`` a ``precio`` o ``precio-limon``. Lo que no es una pregunta ni un alimento no está en la pantalla."""
    return {"-".join([NODO[g][0], *alimento]) for g, *alimento in (f.split(".") for f in faltan) if g in NODO}


def los_de_antes(anterior: Optional[dict], faltan: Iterable[str], lunes: date, firmas: Firmas) -> list[dict]:
    """Lo que se dijo el lunes pasado de las preguntas y los alimentos que hoy callan: son cuatro semanas, y no hay un precio nuevo que lo cambie. Solo el lunes
    siguiente, y solo si hoy vale la misma firma con el mismo examen. Sin su ``alza``, que hablaba de la semana que ya terminó."""
    dijo, examen, callan = (anterior or {}).get("pantalla", {"pronosticos": [], "examen": {}}), examenes(lunes, firmas), _nodos(faltan)
    pruebas = {nodo: prueba_de(g, lunes, firmas) for g, (nodo, _) in NODO.items() if examen[nodo] == dijo["examen"].get(nodo)}
    corte = (lunes - timedelta(days=8)).isoformat()

    def queda(p: dict) -> bool:
        pregunta = p["nodo"].split("-")[0]
        return p["corte"] == corte and pregunta in pruebas and not callan.isdisjoint((pregunta, p["nodo"])) and _sigue(p, pruebas[pregunta])

    return [{k: v for k, v in p.items() if k != "alza"} for p in dijo["pronosticos"] if queda(p)]


def _semanas(carpeta: Path, lunes: date, firmas: Firmas, calla: dict[str, str], todos: bool) -> tuple[list[str], list[Semana]]:
    """De qué preguntas se leyeron los datos, y lo que respondió cada una que puede."""
    tablas = por_grupo(REGLAS, lambda g: tabla(carpeta, g, Uso.PUBLICAR), calla, NO_PUDO if todos else ())
    for t in tablas.values():
        sin_empezar(lunes, t)
    salen = por_grupo(tablas, lambda g: responde(tablas[g], g, _corridas(tablas[g], g, lunes, firmas), firmas), calla,
                      DE_AQUI if todos else ())
    if not salen:
        raise DatosNoSirven(f"ninguna pregunta puede responder: {calla}")
    calla.update({que: motivo for s in salen.values() for que, motivo in s.calla.items()})
    return [*tablas], [*salen.values()]


def sella(carpeta: Path, lunes: date, ahora: datetime, commit: str, firma: Optional[Path] = None, anterior: Optional[dict] = None) -> dict:
    tarde, todos, calla = a_tiempo(lunes, ahora), espera(lunes, ahora), {}
    firmas = _firmas(firma, lunes, calla, todos)
    leidas, semanas = _semanas(carpeta, lunes, firmas, calla, todos)
    pantalla = [p for s in semanas for p in s.pantalla]
    sello = {"lunes": lunes.isoformat(), "hecho": ahora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "tarde": tarde, "commit": commit,
             "datos": _huellas(carpeta, leidas), "respuestas": [r for s in semanas for r in s.respuestas],
             "calla": calla, "publicados": {p["nodo"]: p["modelo"] if p["publicable"] else None for p in pantalla},
             "pantalla": {"pronosticos": [*pantalla, *los_de_antes(anterior, calla, lunes, firmas)], "examen": examenes(lunes, firmas)}}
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


def _el_anterior(ruta: Path) -> Optional[dict]:
    """El sello del lunes pasado. Si falta o está roto, el de hoy sale igual: solo sirve para lo que sigue en la pantalla."""
    try:
        return el_que_esta(ruta)
    except (DatosNoSirven, OSError):
        return None


def deja(carpeta: Path, ruta: Path, salida: Path, lunes: date, firma: Optional[Path] = None, ahora: Optional[datetime] = None) -> tuple[dict, bool]:
    """El sello, y si ya estaba. Correrlo dos veces no cambia nada: la segunda vuelve a escribir la pantalla con lo que dice el sello. ``ahora`` es solo para ensayar otra fecha."""
    estaba = ruta.exists()
    anterior = _el_anterior(ruta.with_name(f"{lunes - timedelta(weeks=1)}.json"))
    sello = el_que_esta(ruta) if estaba else sella(carpeta, lunes, ahora or datetime.now(timezone.utc), codigo(), firma, anterior)
    if not estaba:
        _guarda(ruta, sello)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(sello["pantalla"], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for grupo, motivo in sello["calla"].items():
        print(f"::warning::falta {grupo}, y el sello lo dice. {motivo}")
    print(f"{ruta.name} {'ya estaba sellado' if estaba else 'sellado'}, con {len(sello['respuestas'])} respuestas. Huella {sello['huella']}")
    return sello, estaba


def en_la_rama(datos: Path, rama: Path, lunes: date, ahora: Optional[datetime] = None) -> None:
    """Lo que llama la ronda (``ronda.py``), después de renovar ``firma.json``. Si no se puede, ``DatosNoSirven`` con el motivo: el pronóstico anterior sigue valiendo."""
    deja(datos, rama / "sellos" / f"{lunes}.json", rama / "partes" / "pronosticos.json", lunes, rama / "firma.json", ahora)


def main(argv: list[str]) -> int:
    if len(argv) not in (4, 5):
        print(__doc__)
        return 2
    lunes, firma = date.fromisoformat(argv[3]), Path(argv[4]) if argv[4:] else None
    try:
        _, estaba = deja(Path(argv[0]), Path(argv[1]) / f"{lunes}.json", Path(argv[2]), lunes, firma)
        return YA_SELLADO if estaba else SELLADO
    except (DatosNoSirven, OSError) as exc:
        print(f"::error::No se selló el pronóstico. {exc}")
        return SE_NIEGA


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
