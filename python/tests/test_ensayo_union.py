"""``tools.ensayo_union`` contra repositorios de verdad, armados aquí con git: qué choca, qué número se repite y qué queda intacto."""
from __future__ import annotations

import subprocess

import pytest

from tools import ensayo_union as e

pytestmark = pytest.mark.proceso

LISTA = [f"línea {n}" for n in range(9)]


class Repo:
    """Un repositorio con ``main`` y las ramas que se le pidan. ``rama(nombre, {archivo: texto})`` sale de ``desde``."""

    def __init__(self, raiz):
        self.raiz = raiz
        self.git("init", "-q", "-b", "main")
        self.guarda({"lista.txt": "\n".join(LISTA) + "\n", "docs/TRADEOFFS.md": "| T1 | vieja |\n"})

    def git(self, *orden):
        return subprocess.run(["git", "-C", str(self.raiz), "-c", "user.name=x", "-c", "user.email=x@localhost", *orden],
                              check=True, capture_output=True, text=True, encoding="utf-8").stdout

    def guarda(self, archivos):
        for nombre, texto in archivos.items():
            p = self.raiz / nombre
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(texto, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def rama(self, nombre, archivos, desde="main"):
        self.git("checkout", "-q", "-b", nombre, desde)
        self.guarda(archivos)
        self.git("checkout", "-q", "main")


def con(linea, texto):
    return "\n".join(texto if n == linea else x for n, x in enumerate(LISTA)) + "\n"


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)


def test_dos_ramas_que_se_unen_solas_con_main_chocan_entre_si(repo):
    """Es el caso que ninguna prueba ve: cada una pasa sola. La tercera toca lo mismo que la que chocó, y no se la culpa por ella."""
    repo.rama("a", {"lista.txt": con(1, "de a")})
    repo.rama("b", {"lista.txt": con(1, "de b"), "ñandú.txt": "b\n"})
    repo.rama("c", {"ñandú.txt": "c\n"})
    repo.rama("d", {"lista.txt": con(7, "de d")})
    assert [e.ensaya(repo.raiz, "main", [r]) for r in "abcd"] == [{"a": []}, {"b": []}, {"c": []}, {"d": []}]
    assert e.ensaya(repo.raiz, "main", ["a", "b", "c", "d"]) == {"a": [], "b": ["lista.txt"], "c": [], "d": []}
    assert e.ensaya(repo.raiz, "main", ["b", "c"]) == {"b": [], "c": ["ñandú.txt"]}, "el nombre con tilde llega entero"


def test_ensayar_no_mueve_ninguna_rama_ni_toca_los_archivos(repo):
    repo.rama("a", {"lista.txt": con(1, "de a")})
    repo.rama("b", {"lista.txt": con(1, "de b")})
    antes = repo.git("for-each-ref"), repo.git("rev-parse", "HEAD")
    e.ensaya(repo.raiz, "main", ["a", "b"])
    assert (repo.git("for-each-ref"), repo.git("rev-parse", "HEAD")) == antes
    assert repo.git("status", "--porcelain") == ""


def test_un_numero_repetido_se_dice_y_uno_que_ya_estaba_en_main_no(repo):
    repo.rama("a", {"docs/rondas/a.md": "| T9 | de a |\n| T20 | de a |\n"})
    repo.rama("b", {"docs/rondas/b.md": "| T9 | de b |\n| T21 | de b |\n", "docs/TRADEOFFS.md": "| T1 | vieja |\n| T22 | b |\n"})
    repo.rama("c", {"docs/rondas/c.md": "Cita T9 y T20 sin decidirlas.\n", "otro.md": "| T20 | fuera del libro |\n"})
    assert e.repetidos(repo.raiz, "main", ["a", "b", "c"]) == {"T9": ["a", "b"]}
    repo.guarda({"docs/TRADEOFFS.md": "| T1 | corregida en main después de que salieron |\n"})
    assert e.repetidos(repo.raiz, "main", ["a", "b", "c"]) == {"T9": ["a", "b"]}, "la fila que main corrigió no es de ellas"


def test_una_rama_montada_sobre_otra_no_repite_sus_numeros(repo):
    """La PR 524 salió de la 508 y trae sus filas. Una tercera que sí repite el número se compara con la dueña, y no con la montada."""
    repo.rama("base", {"docs/rondas/base.md": "| T9 | de base |\n"})
    repo.rama("encima", {"docs/rondas/encima.md": "| T10 | de encima |\n"}, desde="base")
    repo.rama("otra", {"docs/rondas/otra.md": "| T9 | de otra |\n"})
    assert e.repetidos(repo.raiz, "main", ["base", "encima"]) == {}
    assert e.repetidos(repo.raiz, "main", ["encima", "base", "otra"]) == {"T9": ["base", "otra"]}
    assert e.repetidos(repo.raiz, "main", ["encima", "otra"]) == {"T9": ["encima", "otra"]}, "sin la dueña en la lista, la montada responde"
    repo.rama("cuarta", {"docs/rondas/cuarta.md": "| T10 | de la cuarta |\n"})
    assert e.repetidos(repo.raiz, "main", ["base", "encima", "cuarta"]) == {"T10": ["encima", "cuarta"]}, "la montada responde por los suyos"


@pytest.mark.parametrize("ramas, sale, dice", [
    (["a"], 0, "une    a"),
    (["a", "b"], 1, "CHOCA  b: lista.txt"),
    (["a", "c"], 1, "REPITE T9: a, c"),
])
def test_la_orden_sale_con_lo_que_hallo(repo, capsys, ramas, sale, dice):
    repo.rama("a", {"lista.txt": con(1, "de a"), "docs/rondas/a.md": "| T9 | de a |\n"})
    repo.rama("b", {"lista.txt": con(1, "de b")})
    repo.rama("c", {"docs/rondas/c.md": "| T9 | de c |\n"})
    assert e.main(["main", *ramas], raiz=repo.raiz) == sale
    assert dice in capsys.readouterr().out


def test_una_rama_que_no_existe_no_pasa_por_una_que_se_une(repo, capsys):
    """Sin bajar antes las PR, «pr/9» no está. Decir «no choca» sería lo peor que podría hacer."""
    assert e.main(["main", "pr/9"], raiz=repo.raiz) == 2
    salida = capsys.readouterr()
    assert salida.out == "" and "No se pudo medir" in salida.err and "pr/9" in salida.err


def test_un_git_que_no_sabe_ensayar_se_dice(repo, monkeypatch, capsys):
    """``merge-tree --write-tree`` llegó en git 2.38. Uno anterior sale con 129, y eso no es ni «une» ni «choca»."""
    repo.rama("a", {"lista.txt": con(1, "de a")})
    de_verdad = subprocess.run

    def viejo(orden, **k):
        return subprocess.CompletedProcess(orden, 129, "", "usage: git merge-tree <base> <uno> <otro>") if "merge-tree" in orden else de_verdad(orden, **k)

    monkeypatch.setattr(e.subprocess, "run", viejo)
    assert e.main(["main", "a"], raiz=repo.raiz) == 2
    assert "usage: git merge-tree" in capsys.readouterr().err
