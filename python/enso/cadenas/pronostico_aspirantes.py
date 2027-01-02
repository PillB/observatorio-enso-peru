"""El sello de cada lunes de los modelos que aprobaron o compiten y todavía no salen en la pantalla.

Va aparte de los otros sellos (``pronostico_sello.py``) a propósito: pide una biblioteca grande y 476 MB de pesos, y si algo de eso falla lo que sí se publica no se entera.
Deja ``RAMA/sellos-aspirantes/<lunes>.json``, que no se vuelve a escribir, con lo que dijo cada aspirante y, al lado, la regla simple a la que tiene que ganarle, con los
mismos datos y a la misma hora. Dice también con qué pesos y qué bibliotecas se hizo, cuánto tardó y cuánta memoria usó. No escribe nada para la pantalla.

* **Toneladas:** ``chronos-2-synth-P+propio``, que pasó el examen el 2 de enero de 2027. Sale cuando la validación firme su archivo.
* **Precio mayorista:** ``chronos-2-synth-PIC+corrige`` no lo pasó por dos centésimas. Solo puede entrar por aquí. Mira también toneladas, lluvia, cierres de vías y diésel; si falta
  uno de esos archivos calla él solo. Al lado va el mismo modelo sin ellos, ``-P``, que no pide más que el precio.

El ancho de cada rango aprende desde el mismo lunes que en el examen, para que lo sellado sea lo que se examinó. Se niega como los otros sellos: otro día que no sea ese lunes o
el martes, datos que ya traen esa semana, pesos con otra huella o código con cambios sin guardar. Uso, desde ``python/``, con ``requirements-aspirantes.txt`` instalado::

    python -m enso.cadenas.pronostico_aspirantes CARPETA RAMA 2027-01-04

Termina con 0 si selló, 3 si ya estaba y 4 si se negó, con el motivo.
"""

from __future__ import annotations

import hashlib
import resource
import sys
import time
from datetime import date, datetime, timezone
from importlib.metadata import version
from pathlib import Path
from typing import NamedTuple, Optional

from . import pronostico_banco as banco
from . import pronostico_rivales as rivales
from .pronostico_cuestiones import ARCHIVOS, pregunta, tabla
from .pronostico_finalistas import ANCHO, DEL_EXAMEN
from .pronostico_panel import DatosNoSirven, Tabla, Uso
from .pronostico_previos import PESOS
from .pronostico_rango import que_corrige, que_corrige_lo_propio
from .pronostico_sello import SE_NIEGA, SELLADO, YA_SELLADO, _de_datos, _de_una_regla, _firme, _guarda, a_tiempo, codigo, el_que_esta, sin_empezar

SELLOS = "sellos-aspirantes"
#: De cada pregunta, quién compite. Contra quién lo dice ``banco.RIVAL``; con qué ancho, ``ANCHO``.
ASPIRANTES = {"ingreso": ("chronos-2-synth-P",), "precio-mayor": ("chronos-2-synth-PIC", "chronos-2-synth-P")}
#: El único que mira más que su propia serie, y los archivos que pide.
CON_CAUSAS = "chronos-2-synth-PIC"
DE_CAUSAS = ("siea-ingreso.csv.gz", "siea-origen.csv.gz", "clima-lluvia-imerg.csv.gz", "clima-lluvia-pisco.csv.gz", "via-provias.csv.gz", "combustible-diesel.csv.gz", "rutas-a-lima.csv")
FAMILIA, ARCHIVO = "chronos-2-synth", "model.safetensors"
#: Del archivo de pesos que usó la validación en el examen.
HUELLA = "920a3344726a8026c9335d38ae1a2bfa9b7d659c1b8fe0b0af8d5f775863422e"
#: Cada uno carga los pesos: cerca de 1 GB.
PROCESOS = 4
BIBLIOTECAS = ("chronos-forecasting", "torch", "transformers", "numpy")


# --- Con qué se hace -------------------------------------------------------------------------------------------------------

def _baja_pesos() -> Path:
    from huggingface_hub import hf_hub_download

    repo, revision = PESOS[FAMILIA]
    return Path(hf_hub_download(repo, ARCHIVO, revision=revision))


def con_que() -> dict:
    """Los pesos y las bibliotecas. Con otra huella se niega: no sería el modelo que se examinó."""
    with open(_baja_pesos(), "rb") as f:
        huella = hashlib.file_digest(f, "sha256").hexdigest()
    if huella != HUELLA:
        raise DatosNoSirven(f"los pesos de {FAMILIA} tienen la huella {huella[:12]}… y se examinó con {HUELLA[:12]}…")
    repo, revision = PESOS[FAMILIA]
    return {"pesos": repo, "revision": revision, "huella": huella, "bibliotecas": {b: version(b) for b in BIBLIOTECAS}}


class Datos(NamedTuple):
    tabla: Tabla
    archivos: tuple[str, ...]
    #: Modelo → por qué no puede.
    calla: dict[str, str]


def lee(carpeta: Path, grupo: str) -> Datos:
    """Lo que piden los aspirantes de esa pregunta. Si faltan las causas, el que las mira calla y los demás leen solo lo suyo."""
    if CON_CAUSAS not in ASPIRANTES[grupo]:
        return Datos(tabla(carpeta, grupo, Uso.PUBLICAR), (ARCHIVOS[grupo],), {})
    if faltan := [a for a in DE_CAUSAS if not (carpeta / a).exists()]:
        return Datos(tabla(carpeta, grupo, Uso.PUBLICAR), (ARCHIVOS[grupo],), {CON_CAUSAS: f"no hay {', '.join(faltan)}"})
    return Datos(Tabla(rivales.filas(carpeta), Uso.PUBLICAR), (ARCHIVOS[grupo], *DE_CAUSAS), {})


# --- Lo que responden ------------------------------------------------------------------------------------------------------

def _corre(d: Datos, grupo: str, lunes: date) -> tuple[banco.Corrida, dict[str, str]]:
    """Todos los lunes desde los del examen: los de antes dan su ancho al rango. (La corrida, quién calla hoy.)"""
    todos, rival = rivales.modelos(grupo), banco.RIVAL[grupo]
    corren = {m: todos[m] for m in (rival, *ASPIRANTES[grupo]) if m not in d.calla}
    c = banco.repite(d.tabla, corren, banco.origenes(DEL_EXAMEN.previo, lunes), pregunta(grupo), PROCESOS)
    mudos = {f.modelo: f.motivo for f in c.fallas if f.origen == lunes}
    if rival in mudos:
        raise DatosNoSirven(f"{grupo}: {rival} no responde, y sin la regla simple no hay con quién comparar. {mudos[rival]}")
    corrige = que_corrige if ANCHO[grupo] == banco.CORRIGE else que_corrige_lo_propio
    return corrige(banco.suple(c, rival), d.tabla), {**d.calla, **mudos}


def responde(carpeta: Path, grupo: str, lunes: date) -> tuple[list[dict], dict[str, str], tuple[str, ...]]:
    """(Lo que dijo cada uno, quién calla y por qué, qué archivos se leyeron.) Si callan todos los aspirantes, no hay nada que sellar de esa pregunta."""
    d = lee(carpeta, grupo)
    sin_empezar(lunes, d.tabla.solo_de(pregunta(grupo).objetivos))  # las causas llevan la fecha de la semana en que sirven, y no la del día en que pasó
    c, mudos = _corre(d, grupo, lunes)
    vista, hablan = d.tabla.vista(lunes), [m for m in (banco.RIVAL[grupo], *ASPIRANTES[grupo]) if m not in mudos]
    dicen = [{"grupo": grupo, **r} for m in hablan for r in _de_una_regla(c, vista, m + ANCHO[grupo])]
    return dicen, {f"{grupo}:{m}{ANCHO[grupo]}": motivo for m, motivo in mudos.items()}, d.archivos


def todas(carpeta: Path, lunes: date) -> tuple[list[dict], dict[str, str], dict[str, str]]:
    """Las dos preguntas juntas: (lo que se dijo, quién calla, la huella de cada archivo que se leyó)."""
    respuestas, calla, leidos = [], {}, set()
    for grupo in ASPIRANTES:
        dicen, callan, archivos = responde(carpeta, grupo, lunes)
        respuestas += dicen
        calla |= callan
        leidos |= {a for a in archivos if a.endswith(".gz")}
    if len(calla) == sum(map(len, ASPIRANTES.values())):
        raise DatosNoSirven(f"no responde ningún aspirante: {calla}")
    return respuestas, calla, {a: _de_datos(carpeta / a) for a in sorted(leidos)}


def sella(carpeta: Path, lunes: date, ahora: datetime, commit: str) -> dict:
    tarde, hecho_con, empezo = a_tiempo(lunes, ahora), con_que(), time.monotonic()
    respuestas, calla, datos = todas(carpeta, lunes)
    sello = {"lunes": lunes.isoformat(), "hecho": ahora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "tarde": tarde, "commit": commit, "con": hecho_con,
             "datos": datos, "respuestas": respuestas, "calla": calla, **_costo(time.monotonic() - empezo)}
    return {**sello, "huella": _firme(sello)}


def _costo(segundos: float) -> dict:
    """La memoria es la del proceso que más usó."""
    return {"segundos": round(segundos), "memoriaMB": max(resource.getrusage(de).ru_maxrss for de in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)) // 1024}


def deja(carpeta: Path, rama: Path, lunes: date, ahora: Optional[datetime] = None) -> bool:
    """Si ya estaba. Correrlo dos veces no cambia nada. ``ahora`` es solo para ensayar otra fecha."""
    ruta = rama / SELLOS / f"{lunes}.json"
    estaba = ruta.exists()
    sello = el_que_esta(ruta) if estaba else sella(carpeta, lunes, ahora or datetime.now(timezone.utc), codigo())
    if not estaba:
        _guarda(ruta, sello)
    for quien, motivo in sello["calla"].items():
        print(f"::warning::{quien} no se sella. {motivo}")
    print(f"{ruta.name} {'ya estaba sellado' if estaba else 'sellado'}, con {len(sello['respuestas'])} respuestas en {sello['segundos']} s y {sello['memoriaMB']} MB. Huella {sello['huella']}")
    return estaba


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    try:
        return YA_SELLADO if deja(Path(argv[0]), Path(argv[1]), date.fromisoformat(argv[2])) else SELLADO
    except (DatosNoSirven, ImportError, OSError) as exc:
        print(f"::error::No se sellaron los aspirantes. {type(exc).__name__}: {exc}")
        return SE_NIEGA


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
