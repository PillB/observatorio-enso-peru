"""El pronóstico de cada lunes, sellado antes de que existan los precios de esa semana. Es la única prueba a ciegas: la demás historia ya la vio alguien.

Hace el pronóstico de la pantalla y guarda aparte, en un archivo que nunca se vuelve a escribir, lo que respondió cada regla en cada alimento: también la que no
se publicó, porque de ahí salen los casos que le faltan. Con eso van la hora, el commit y la huella de los datos. No sella si:

* hoy no es ese lunes en Lima, o los datos ya traen un día de esa semana;
* lo último que se sabe de un alimento es de antes de la semana que terminó: la fuente viene atrasada;
* el código tiene cambios sin guardar, o ese lunes ya tiene sello.

La hora la escribe esta máquina y no prueba nada: lo que la prueba es subir el archivo ese mismo día a GitHub, que guarda cuándo llegó.

El índice de precios se vuelve a empalmar cada año y cambia de nivel. Por eso el sello dice de qué día y de qué precio parte: al poner la nota, los dos se
toman de una misma edición y se compara cuánto cambió.

Uso, desde ``python/``, con los archivos del SIEA recién leídos::

    python -m enso.cadenas.pronostico_sello CARPETA CARPETA_DE_SELLOS salida.json 2027-01-04
"""

from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .pronostico_banco import Corrida
from .pronostico_notas import CON_NOTA
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista
from .pronostico_publica import ARCHIVOS, arma, corridas, partida, prueba_de, reglas_de, tabla

#: Las reglas que se sellan, se publiquen o no.
REGLAS = {"precio-mayor": ("ultimo-dia+corrige", "reciente+corrige"), "ingreso": ("arima",)}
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


def a_tiempo(lunes: date, ahora: datetime, t: Tabla) -> None:
    hoy, ultimo = ahora.astimezone(LIMA).date(), date.fromordinal(int(t.dia.max()))
    if hoy != lunes:
        raise DatosNoSirven(f"en Lima es {hoy} y se pide sellar el {lunes}: solo se sella ese mismo lunes")
    if ultimo >= lunes:
        raise DatosNoSirven(f"los datos ya traen el {ultimo}: los precios de esa semana empezaron a existir")


def _respuestas(c: Corrida, vista: Vista, regla: str) -> list[dict]:
    salen, q = [], c.cuantiles[c.modelos.index(regla), -1]
    cuales = [list(c.pregunta.niveles).index(n) for n in CON_NOTA]
    for k, objetivo in enumerate(c.pregunta.objetivos):
        dia, valor = partida(vista, *objetivo)
        salen.append({"regla": regla, "serie": objetivo[0], "lugar": objetivo[1], "parteDe": {"fecha": dia.isoformat(), "valor": float(f"{valor:.6g}")},
                      "niveles": list(CON_NOTA), "semanas": [[float(f"{x:.6g}") for x in semana] for semana in q[k][:, cuales]]})
    return salen


def sella(carpeta: Path, lunes: date, ahora: datetime, commit: str) -> tuple[dict, list[dict]]:
    """El sello y los pronósticos de la pantalla, de una misma corrida."""
    respuestas, listos = [], []
    for grupo, reglas in REGLAS.items():
        t, prueba = tabla(carpeta, grupo, Uso.PUBLICAR), prueba_de(grupo, lunes)
        a_tiempo(lunes, ahora, t)
        vista, c = t.vista(lunes), corridas(t, grupo, lunes, [*dict.fromkeys([*reglas, *reglas_de(prueba)])], procesos=4)
        respuestas += [r for regla in reglas for r in _respuestas(c, vista, regla)]
        listos += arma(t, grupo, c, prueba)
    sello = {"lunes": lunes.isoformat(), "hecho": ahora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "commit": commit,
             "datos": {a: _de_datos(carpeta / a) for a in ARCHIVOS.values()}, "respuestas": respuestas,
             "publicados": {p["nodo"]: p["modelo"] if p["publicable"] else None for p in listos}}
    return {**sello, "huella": _firme(sello)}, listos


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__)
        return 2
    carpeta, sellos, salida, lunes = Path(argv[0]), Path(argv[1]), Path(argv[2]), date.fromisoformat(argv[3])
    ruta = sellos / f"{lunes}.json"
    try:
        if ruta.exists():
            raise DatosNoSirven(f"{ruta.name} ya está sellado, y un sello no se vuelve a escribir")
        sello, listos = sella(carpeta, lunes, datetime.now(timezone.utc), codigo())
    except DatosNoSirven as exc:
        print(f"::error::No se selló el pronóstico. {exc}")
        return 1
    sellos.mkdir(parents=True, exist_ok=True)
    with open(ruta, "x", encoding="utf-8") as f:
        f.write(json.dumps(sello, ensure_ascii=False, indent=1) + "\n")
    salida.write_text(json.dumps({"pronosticos": listos}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{ruta.name} sellado con {len(sello['respuestas'])} respuestas. Huella {sello['huella']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
