"""La guía para quien se suma (``docs/guia-equipos.md``) sigue diciendo lo que hace el código.

Repite nombres que viven en otros lados: si uno cambia y la guía no, alguien pone una clave donde nadie la lee. Los nombres se
comparan con los que leen las funciones y los flujos de GitHub, no con otra página.
"""
from __future__ import annotations

import re

import pytest
from conftest import ROOT

pytestmark = pytest.mark.proceso

REPO = ROOT.parent
GUIA = REPO / "docs/guia-equipos.md"
TEXTO = GUIA.read_text(encoding="utf-8")
SECCION = TEXTO.split("### Dónde va cada una")[1].split("\n## ")[0]
VINCULOS = {"ASSETS", "GEO_DB", "TABLERO_DB", "QA_DB", "RELOJ"}  # no son secretos: los pone Pages o van en «Bindings»


def _fila(rotulo: str) -> str:
    return next(x for x in SECCION.splitlines() if x.startswith(f"| {rotulo}"))


def _ancla(titulo: str) -> str:
    """Como las arma GitHub: minúsculas, sin signos, y un guion por cada espacio."""
    return re.sub(r"[^\w\- ]", "", titulo.strip().lower()).replace(" ", "-")


def _roto(destino: str) -> str | None:
    ruta, _, ancla = destino.partition("#")
    archivo = (GUIA.parent / ruta).resolve() if ruta else GUIA
    if not archivo.is_file():
        return f"{destino}: no existe {ruta}"
    titulos = {_ancla(t) for t in re.findall(r"^#+ (.+)$", archivo.read_text(encoding="utf-8"), re.M)} if ancla else set()
    return f"{destino}: no hay un título con esa ancla" if ancla and ancla not in titulos else None


def test_cada_enlace_de_la_guia_lleva_a_un_titulo_que_existe():
    destinos = re.findall(r"\]\((?!https?:)([^)]+)\)", TEXTO)
    assert len(destinos) > 15
    assert [x for x in map(_roto, destinos) if x] == []


def test_la_guia_dice_donde_va_cada_clave_que_leen_las_funciones():
    codigo = "\n".join(p.read_text(encoding="utf-8") for p in (REPO / "functions").rglob("*.js"))
    lee = set(re.findall(r"\benv\.([A-Z][A-Z0-9_]+)", codigo)) | set(re.findall(r"'(TABLERO_\w*TOKEN)'", codigo))
    assert {"GEO_USERS", "TABLERO_NUBE_TOKEN", "TABLERO_TORMENTAS_RESPALDO_TOKEN"} <= lee
    fila = _fila("**Cloudflare**, proyecto")
    assert sorted(n for n in lee - VINCULOS if f"`{n}`" not in fila) == []
    assert sorted(n for n in lee & VINCULOS - {"ASSETS"} if f"`{n}`" not in TEXTO) == []


def test_la_guia_dice_donde_va_cada_clave_que_usan_los_flujos_de_github():
    flujos = "\n".join(p.read_text(encoding="utf-8") for p in (REPO / ".github/workflows").glob("*.yml"))
    usan = set(re.findall(r"\b(?:secrets|vars)\.([A-Z][A-Z0-9_]+)", flujos)) - {"GITHUB_TOKEN"}
    assert {"CLOUDFLARE_API_TOKEN", "DEPLOY_TARGET", "CLAUDE_CODE_OAUTH_TOKEN"} <= usan
    assert sorted(n for n in usan if f"`{n}`" not in SECCION) == []


def test_la_guia_usa_la_misma_version_de_wrangler_que_publica_el_sitio():
    publica = re.search(r"wranglerVersion: '([\d.]+)'", (REPO / ".github/workflows/observatory.yml").read_text(encoding="utf-8"))[1]
    assert set(re.findall(r"\bwrangler@([\d.]+)", TEXTO)) == {publica}


def test_los_programas_y_pedidos_que_nombra_la_guia_existen():
    rutas = set(re.findall(r"`((?:nube|n8n|python|functions|cloudflare)/[\w./-]+)`", TEXTO))
    assert len(rutas) > 8
    assert sorted(r for r in rutas if not (REPO / r).exists()) == []
    for evento, flujo in re.findall(r"^\| `(enso-\w+)` \| `([\w-]+\.yml)`", TEXTO, re.M):
        assert re.search(rf"types: \[.*\b{evento}\b", (REPO / ".github/workflows" / flujo).read_text(encoding="utf-8")), evento


def test_la_guia_no_trae_claves_ni_correos():
    """El repositorio es público: aquí van nombres de claves, no valores."""
    assert re.findall(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", TEXTO) == []
    assert re.findall(r"\b(?:gh[opsu]_|github_pat_|sk-|AIza)\w+|\b[0-9a-f]{32,}\b", TEXTO) == []
