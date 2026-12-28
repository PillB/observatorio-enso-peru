"""Cada ronda anotada en ``docs/rondas/`` dice con qué se probó, y esa prueba existe.

AGENT.md (sección 2) pide una prueba por tarea y por ronda. El techo de complejidad lo vigila el job «lint»; que una
ronda nombrara su prueba no lo vigilaba nadie. Se comprueba la forma: los pasos R0 a R8 están, ninguno deja vacía la
columna de la prueba (vale «Sin prueba: motivo»), y el archivo nombra al menos una prueba que está en el repositorio.
Que esa prueba sea buena no lo puede decir esta: lo dicen la mutación de la sección 3 y quien revisa.
"""
from __future__ import annotations

import re

import pytest
from conftest import ROOT

# Documentos de trabajo: corren en cada PR (ci.yml) y no frenan la publicación (observatory.yml).
pytestmark = pytest.mark.proceso

REPO = ROOT.parent
RONDAS = sorted((REPO / "docs/rondas").glob("*.md"))
# Escritas antes de esta prueba, en main o en una PR abierta (338, 343 y 346): les falta un paso o el nombre de una prueba.
# La lista solo se achica: al completar una, borre su línea. Aun así, cada una nombra al menos una prueba que existe.
ANTERIORES = {
    "2026-12-28-electricidad.md",
    "2026-12-28-fuentes-atrasadas-del-tablero.md",
    "2026-12-28-indicadores.md",
    "2026-12-28-lo-que-viene-en-la-sala.md",
    "2026-12-28-pronostico-nuevo-publica.md",
    "2026-12-28-tablero-aviso-reemplazado.md",
}
PASOS = {f"R{n}" for n in range(9)}
_VACIA = {"", "-", "–", "—", "?", "TODO", "Pendiente", "Sin prueba", "Sin prueba:", "No test:"}
_CITA = re.compile(r"\btest_\w+|[\w-]+\.test\.mjs\b")


def filas(md: str) -> list[tuple[str, str]]:
    """(paso, última celda) de cada fila de una tabla cuyo primer casillero empieza con R0 a R8."""
    out = []
    for linea in re.findall(r"^\| *(R[0-8]\b.*)\|[ \t]*$", md, re.M):
        celdas = [c.strip() for c in linea.split("|")]  # solo se usan la primera y la última
        out.append((celdas[0], celdas[-1]))
    return out


def pasos_de(rotulo: str) -> set[str]:
    """«R6 a R8» son tres pasos; «R7 y R8», dos; «R6, otra vez», uno."""
    rango = re.match(r"R([0-8]) (?:a|to) R([0-8])\b", rotulo)
    if rango:
        return {f"R{n}" for n in range(int(rango[1]), int(rango[2]) + 1)}
    return set(re.findall(r"\bR[0-8]\b", rotulo))


def sin_prueba_real(md: str, existentes: set[str]) -> list[str]:
    citadas = set(_CITA.findall(md))
    if citadas & existentes:
        return []
    return [f"no nombra ninguna prueba que exista en el repositorio (nombra {sorted(citadas) or 'ninguna'})"]


def problemas(md: str, existentes: set[str]) -> list[str]:
    tabla = filas(md)
    anotados = set().union(*(pasos_de(r) for r, _ in tabla))
    out = [f"falta el paso {p}: agregue su fila, o diga en ella por qué no aplica" for p in sorted(PASOS - anotados)]
    out += [f"{r}: no dice con qué se probó; nombre la prueba o escriba «Sin prueba: motivo»"
            for r, prueba in tabla if prueba in _VACIA]
    return out + sin_prueba_real(md, existentes)


def pruebas_del_repositorio() -> set[str]:
    archivos = [*(ROOT / "tests").rglob("test_*.py"), *(ROOT / "tests").rglob("*.test.mjs"),
                *(REPO / "n8n/test").glob("*.test.mjs")]
    funciones = {f for p in archivos if p.suffix == ".py"
                 for f in re.findall(r"^\s*(?:async )?def (test_\w+)", p.read_text(encoding="utf-8"), re.M)}
    return funciones | {p.name if p.suffix == ".mjs" else p.stem for p in archivos}


BUENA = "\n".join(["| Paso | Qué | Prueba |", "|---|---|---|", "| R0 | a \\| b | Sin prueba: nada parecido antes |",
                   *(f"| R{n} | x | Abajo |" for n in range(1, 5)), "| R5 | x | `test_uno` |", "| R6 a R8 | x | `test_uno` |"])


def test_una_ronda_completa_pasa():
    assert problemas(BUENA, {"test_uno"}) == []


@pytest.mark.parametrize("viejo, nuevo, dice", [
    ("| R3 | x | Abajo |\n", "", "falta el paso R3"),
    ("| R6 a R8 |", "| R6 y R8 |", "falta el paso R7"),
    ("| R2 | x | Abajo |", "| R2 | x |  |", "R2: no dice con qué se probó"),
    ("| R2 | x | Abajo |", "| R2 | x | Sin prueba: |", "R2: no dice con qué se probó"),
    ("test_uno", "test_borrada", "no nombra ninguna prueba que exista en el repositorio (nombra ['test_borrada'])"),
    ("`test_uno`", "las pruebas", "no nombra ninguna prueba que exista en el repositorio (nombra ninguna)"),
])
def test_cada_falta_se_dice(viejo, nuevo, dice):
    assert viejo in BUENA
    hallado = problemas(BUENA.replace(viejo, nuevo), {"test_uno"})
    assert len(hallado) == 1 and hallado[0].startswith(dice), hallado


def test_cada_ronda_de_docs_rondas_dice_con_que_se_probo():
    assert RONDAS, "docs/rondas está vacía: ¿se movió la carpeta?"
    existentes = pruebas_del_repositorio()
    malas = [f"docs/rondas/{p.name}: {x}" for p in RONDAS
             for x in (sin_prueba_real if p.name in ANTERIORES else problemas)(p.read_text(encoding="utf-8"), existentes)]
    assert not malas, "AGENT.md, sección 2:\n" + "\n".join(malas)
