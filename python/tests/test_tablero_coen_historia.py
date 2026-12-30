"""La lista de los reportes del COEN que hubo en ``data-peru``, sacada de las versiones de la rama. El repositorio de la prueba es de git
de verdad: lo que se comprueba es lo que git entrega."""

from __future__ import annotations

import json
import os
import subprocess

import pytest

from enso.tablero import ext_coen, ext_coen_historia as historia

UNO, DOS, TRES = (f"https://portal.indeci.gob.pe/REPORTE-COMPLEMENTARIO-N-{n}-HUAICO-EN-EL-DISTRITO-DE-X-PIURA.pdf" for n in (1, 2, 3))


def _entrada(url: str, archivo: str) -> dict:
    return {"url": url, "file": archivo, "coen_page": "https://portal.indeci.gob.pe/emergencias/reporte-complementario-x/", "fetched_at": "2026-12-28T00:00:00+00:00"}


@pytest.fixture
def rama(tmp_path, monkeypatch):
    """(dirección, guarda): ``guarda(dia, entradas)`` deja una versión más de la rama y devuelve su número."""
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")  # git no pide archivos sueltos a una carpeta si no se le dice
    carpeta = tmp_path / "origen"
    carpeta.mkdir()

    def git(*orden, dia="2026-12-28"):
        fecha = {"GIT_AUTHOR_DATE": f"{dia}T12:00:00Z", "GIT_COMMITTER_DATE": f"{dia}T12:00:00Z"}
        quien = {f"GIT_{q}_{k}": "prueba" for q in ("AUTHOR", "COMMITTER") for k in ("NAME", "EMAIL")}
        return subprocess.run(["git", "-C", str(carpeta), *orden], capture_output=True, check=True, env={**os.environ, **fecha, **quien}).stdout.decode().strip()

    def guarda(dia, indice):
        (carpeta / "index.json").write_text(indice if isinstance(indice, str) else json.dumps({"entries": [_entrada(*e) for e in indice]}))
        git("add", "-A")
        git("commit", "-q", "--allow-empty", "-m", dia, dia=dia)
        return git("rev-parse", "HEAD")
    git("init", "-q", "-b", historia.RAMA)
    for permiso in ("allowFilter", "allowAnySHA1InWant"):  # como GitHub: así se piden solo los índices, y no los PDF
        git("config", f"uploadpack.{permiso}", "true")
    return carpeta.as_uri(), guarda


def _corre(tmp_path, repo, antes: dict | None = None):
    ruta = tmp_path / "lento.json"
    if antes is not None:
        ruta.write_text(json.dumps(antes))
    salida = historia.main(["--memoria", str(ruta), "--repo", repo])
    return salida, json.loads(ruta.read_text()) if ruta.exists() else None


def test_junta_los_de_todas_las_versiones_y_de_cada_uno_la_mas_nueva(rama, tmp_path):
    repo, guarda = rama
    guarda("2026-12-20", [(TRES, "files/3.pdf")])  # antes del último reporte del Congreso: ya está contado
    a = guarda("2026-12-26", [(UNO, "files/1.pdf"), (DOS, "files/2.pdf")])
    b = guarda("2026-12-27", [(DOS, "files/2b.pdf")])
    guarda("2026-12-28", [])
    salida, memoria = _corre(tmp_path, repo, {"cdc-leptospirosis": {"semana": 50}})
    assert salida == 0 and memoria == {"cdc-leptospirosis": {"semana": 50}, ext_coen.HISTORIA: {UNO: f"{a}/files/1.pdf", DOS: f"{b}/files/2b.pdf"}}


@pytest.mark.parametrize("roto", ["<html>", "[]", "{}"])
def test_un_indice_que_no_se_entiende_no_se_lleva_a_los_demas_y_se_dice(rama, tmp_path, capsys, roto):
    repo, guarda = rama
    a = guarda("2026-12-26", [(UNO, "files/1.pdf")])
    malo = guarda("2026-12-27", roto)
    salida, memoria = _corre(tmp_path, repo)
    assert salida == 1 and memoria == {ext_coen.HISTORIA: {UNO: f"{a}/files/1.pdf"}}
    assert malo[:8] in capsys.readouterr().err


def test_no_pasa_por_lista_vacia_una_rama_cuyos_indices_ya_no_se_entienden(rama, tmp_path):
    repo, guarda = rama
    guarda("2026-12-26", "<html>")
    assert _corre(tmp_path, repo) == (1, None)


def test_sin_poder_leer_la_rama_queda_la_lista_de_ayer(tmp_path):
    antes = {ext_coen.HISTORIA: {UNO: "abc/files/1.pdf"}}
    assert _corre(tmp_path, (tmp_path / "no-existe").as_uri(), antes) == (1, antes)


def test_no_pasa_por_lista_vacia_una_rama_que_no_se_pudo_leer(tmp_path):
    """Una lista vacía diría que no falta nada, y el total quedaría corto sin aviso."""
    assert _corre(tmp_path, (tmp_path / "no-existe").as_uri()) == (1, None)
