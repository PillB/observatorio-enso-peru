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
# Las entradas anteriores se escribieron sin esta prueba, y varias PR abiertas traen otras. No se corre hacia adelante.
DESDE = "2026-12-30"
PASOS = {f"R{n}" for n in range(9)}
_VACIA = {"", "todo", "tbd", "n/a", "pendiente", "sin prueba", "no test"}  # sin mayúsculas ni signos
_CITA = re.compile(r"\btest_\w+|[\w-]+\.test\.mjs\b")


def filas(md: str) -> list[tuple[str, str]]:
    """(paso, prueba) de cada fila que empieza con R0 a R8. Sin su tercera casilla, la prueba está vacía."""
    out = []
    for linea in re.findall(r"^\|[ *]*(R[0-8]\b.*?)\|?[ \t]*$", md, re.M):
        celdas = [c.strip() for c in re.split(r"(?<!\\)\|", linea)]
        out.append((celdas[0].strip("* "), celdas[-1] if len(celdas) >= 3 else ""))
    return out


def pasos_de(rotulo: str) -> set[str]:
    """«R6 a R8» son tres pasos; «R7 y R8», dos; «R6, otra vez», uno."""
    rango = re.match(r"R([0-8])(?: a | to | ?[-–] ?)R([0-8])\b", rotulo)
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
            for r, prueba in tabla if prueba.casefold().strip(" *`.:-–—?…") in _VACIA]
    return out + sin_prueba_real(md, existentes)


def revisar(nombre: str, md: str, existentes: set[str]) -> list[str]:
    if nombre < DESDE:  # el nombre empieza con la fecha; uno sin fecha también se revisa
        return []
    return [f"docs/rondas/{nombre}: {x}" for x in problemas(md, existentes)]


def pruebas_del_repositorio() -> set[str]:
    archivos = [*(ROOT / "tests").rglob("test_*.py"), *(ROOT / "tests").rglob("*.test.mjs"),
                *(REPO / "n8n/test").glob("*.test.mjs")]
    funciones = {f for p in archivos if p.suffix == ".py"
                 for f in re.findall(r"^\s*(?:async )?def (test_\w+)", p.read_text(encoding="utf-8"), re.M)}
    return funciones | {p.name if p.suffix == ".mjs" else p.stem for p in archivos}


BUENA = "\n".join(["| Paso | Qué | Prueba |", "|---|---|---|", "| R0 | a \\| b | Sin prueba: nada parecido antes |",
                   *(f"| R{n} | x | Abajo |" for n in range(1, 5)), "| R5 | x | `test_uno` |", "| R6 a R8 | x | `test_uno` |"])


@pytest.mark.parametrize("rotulo", ["R6 a R8", "R6 to R8", "R6-R8", "R6 – R8", "**R6 a R8**"])
def test_una_ronda_completa_pasa(rotulo):
    assert problemas(BUENA.replace("R6 a R8", rotulo), {"test_uno"}) == []


def test_se_hallan_las_pruebas_de_cada_carpeta():
    """Mientras no haya entradas nuevas, nada más notaría que ``pruebas_del_repositorio`` dejó de hallarlas."""
    assert {"test_agent_md", "test_every_path_agent_md_cites_exists", "cortes-luz.test.mjs", "tablero-indicadores.test.mjs"} <= pruebas_del_repositorio()


def test_la_barra_final_es_opcional():
    assert problemas(re.sub(r" \|$", "", BUENA, flags=re.M), {"test_uno"}) == []


@pytest.mark.parametrize("marca", ["—", "?", "...", "TODO:", "tbd", "N/A", "pendiente", "**Sin prueba**", "Sin prueba.", "No test:"])
def test_una_marca_de_vacio_no_es_una_prueba(marca):
    hallado = problemas(BUENA.replace("| R2 | x | Abajo |", f"| R2 | x | {marca} |"), {"test_uno"})
    assert [x[:3] for x in hallado] == ["R2:"], hallado


@pytest.mark.parametrize("nombre, cuantos", [("2026-12-29-vieja.md", 0), ("2026-12-30-nueva.md", 1), ("2027-01-01-nueva.md", 1),
                                             ("sin-fecha.md", 1)])
def test_se_revisan_las_entradas_desde_el_30_de_diciembre(nombre, cuantos):
    assert len(revisar(nombre, BUENA.replace("| R3 | x | Abajo |\n", ""), {"test_uno"})) == cuantos


@pytest.mark.parametrize("viejo, nuevo, dice", [
    ("| R3 | x | Abajo |\n", "", "falta el paso R3"),
    ("| R6 a R8 |", "| R6 y R8 |", "falta el paso R7"),
    ("| R2 | x | Abajo |", "| R2 | x |  |", "R2: no dice con qué se probó"),
    ("| R2 | x | Abajo |", "| R2 | x |", "R2: no dice con qué se probó"),
    ("| R2 | x | Abajo |", "| R2 | a \\| b |", "R2: no dice con qué se probó"),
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
    malas = [x for p in RONDAS for x in revisar(p.name, p.read_text(encoding="utf-8"), existentes)]
    assert not malas, "AGENT.md, sección 2:\n" + "\n".join(malas)
