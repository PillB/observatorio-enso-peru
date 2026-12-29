"""¿Las pruebas notarían que al Tablero se le cae una pieza? Se quita una a la vez en una copia y se corren sus pruebas: alguna tiene que fallar.

Una prueba que sigue pasando sin la pieza que dice cuidar no cuida nada. Cada pérdida de ``PERDIDAS`` es una que ya ocurrió o que pidió no
repetirse. Uso, desde ``python/``:  python -m tools.tablero_mutantes [--solo parte-del-nombre]
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
JS, CSS = "public/assets/js/tablero/", "public/assets/css/tablero.css"
#: Lo que las pruebas leen. Se enlaza, salvo ``public``, que se copia porque ahí se quita la pieza.
ENLAZA = ("docs", "data", "config", "n8n", "scripts", "pyproject.toml")


@dataclass(frozen=True)
class Perdida:
    nombre: str
    archivo: str
    antes: str
    despues: str
    #: Las que se miden con un navegador no se ven en el HTML.
    navegador: bool = False


PERDIDAS = (
    Perdida("el acumulado desde noviembre", JS + "temas-vista.js", "x.acumulado ?", "false ?"),
    Perdida("cuánto creció en dos semanas", JS + "temas-vista.js", "x.boletin && x.velocidad ?", "false ?"),
    Perdida("los fallecidos de cada enfermedad", JS + "temas-vista.js", "x.fallecidos && (x.hay || x.fallecidos.hora) ? fallecidos(x.fallecidos) : ''", "''"),
    Perdida("los que creció y los que suma, al revés", JS + "semaforo.js", "v < 0 ? 'bajó' : 'subió'", "v > 0 ? 'bajó' : 'subió'"),
    Perdida("la línea de alimentos", JS + "temas-vista.js", "t.numeros.filter((x) => x.linea).map((x) => enLinea(x, ahora))", "''"),
    Perdida("un rojo sin número grande", JS + "temas-vista.js", "${masDe(t)}", ""),
    Perdida("las zonas al lado del mapa", JS + "temas-vista.js", "${zonas(m.capa)}", ""),
    Perdida("el botón (i)", JS + "temas-vista.js", 'class="tb-i" data-lista="${x.id}"', 'class="tb-i"'),
    Perdida("«Proy.»", JS + "temas-vista.js", "x.hay && CERTEZA[x.certeza] ?", "false ?"),
    Perdida("la palabra del semáforo, para el lector de pantalla", JS + "piezas.js", '<span class="visually-hidden">${palabra}</span>', ""),
    Perdida("relleno y contorno del semáforo", JS + "piezas.js", "equipo ? ' tb-luz-equipo' : ''", "''"),
    Perdida("lo segundo de cada bloque interno", JS + "pantalla1.js", "${b.extra ? html`<span class=\"tb-linea tb-extra-ag\">${b.extra}</span>` : ''}", ""),
    Perdida("las enfermedades, de a dos por renglón", CSS, ".tb-nums-4 { row-gap: 0.35rem; }", ".tb-nums-4 { grid-template-columns: 1fr !important; }", navegador=True),
    Perdida("el acumulado, debajo de su cifra", CSS, "grid-column: 1 / 3; grid-row: 2; justify-self: end;", "", navegador=True),
    Perdida("las cifras, a plomo", CSS, "min-width: var(--tb-w);", "", navegador=True),
    Perdida("la «i», de 12 px a la vista y 24 para tocar", CSS, ".tb-i { flex: none; align-self: flex-start; width: 24px; height: 24px;", ".tb-i { flex: none; align-self: flex-start; width: 12px; height: 12px;", navegador=True),
)


#: Sin quitar nada las pruebas tienen que pasar: si ya fallaban en la copia, «se nota» no diría nada.
CONTROL = tuple(Perdida(f"control, {donde}", JS + "piezas.js", "", "", navegador) for donde, navegador in (("sin navegador", False), ("con navegador", True)))


def quita(perdida: Perdida, raiz: Path) -> None:
    archivo = raiz / perdida.archivo
    texto = archivo.read_text(encoding="utf-8")
    if perdida.antes not in texto:
        raise SystemExit(f"«{perdida.nombre}»: ya no está en {perdida.archivo} el texto {perdida.antes!r}. Si se movió, actualice PERDIDAS; si se quitó, dígalo en docs/tablero/pantallas.md.")
    archivo.write_text(texto.replace(perdida.antes, perdida.despues, 1), encoding="utf-8")


def copia(destino: Path) -> None:
    for nombre in ENLAZA:
        if (RAIZ / nombre).exists():
            (destino / nombre).symlink_to(RAIZ / nombre)
    for nombre in ("public", "python"):
        shutil.copytree(RAIZ / nombre, destino / nombre, ignore=shutil.ignore_patterns("__pycache__", "node_modules", ".pytest_cache"))


def pruebas(perdida: Perdida, raiz: Path) -> list[str]:
    if perdida.navegador:
        return [sys.executable, "-m", "pytest", "-q", "-x", "-m", "browser", "tests/test_tablero_maqueta.py", "-p", "no:cacheprovider"]
    return ["node", "--test", *map(str, sorted((raiz / "python/tests/js").glob("tablero*.test.mjs")))]


def nota(perdida: Perdida) -> bool:
    """Si alguna prueba falla sin esa pieza. Que las pruebas no lleguen a correr no cuenta como notarlo."""
    with tempfile.TemporaryDirectory(prefix="tablero-mutante-") as d:
        raiz = Path(d)
        copia(raiz)
        quita(perdida, raiz)
        r = subprocess.run(pruebas(perdida, raiz), cwd=raiz / "python", capture_output=True, text=True, timeout=600, check=False)
    salida = r.stdout + r.stderr
    if not any(corrio in salida for corrio in ("# tests", "passed", "failed")):
        raise SystemExit(f"«{perdida.nombre}»: las pruebas no corrieron.\n{salida[-1500:]}")
    return r.returncode != 0


def exige_control(van: list[Perdida]) -> None:
    for control in (c for c in CONTROL if any(x.navegador == c.navegador for x in van)):
        if nota(control):
            raise SystemExit(f"«{control.nombre}»: las pruebas ya fallan sin quitar nada. Corríjalas antes.")


def se_nota(perdida: Perdida) -> bool:
    visto = nota(perdida)
    print(f"{'se nota ' if visto else 'NADIE LO NOTA'}  {perdida.nombre}", flush=True)
    return visto


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--solo", default="", help="parte del nombre de una pérdida")
    solo = p.parse_args(argv).solo
    van = [x for x in PERDIDAS if solo in x.nombre]
    exige_control(van)
    calladas = [x.nombre for x in van if not se_nota(x)]
    if calladas:
        print(f"\n{len(calladas)} pérdida(s) que ninguna prueba notaría: {'; '.join(calladas)}. Falta una prueba para cada una.")
    return 1 if calladas else 0


if __name__ == "__main__":
    sys.exit(main())
