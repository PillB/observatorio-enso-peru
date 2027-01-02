"""Leer los indicadores cifrados sin el sitio. Los valores y las llaves son inventados."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from test_geo_console import _need_node

from tools import tablero_descifra as t

ROOT = Path(__file__).resolve().parents[2]
A = "tablero1_AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8"  # los bytes 0 a 31
TABLA = "CREATE TABLE registros (n INTEGER PRIMARY KEY, demo INTEGER, tipo TEXT, id TEXT, rev INTEGER, corte TEXT, autor TEXT, cuerpo TEXT);"


def _sql(*cuerpos: str) -> str:
    filas = [f"INSERT INTO registros VALUES ({i}, 0, 'indicador', 'indicador:x', {i}, '2026-12-31T00:00:00Z', 'admin', '{c}');" for i, c in enumerate(cuerpos, 1)]
    return TABLA + "".join(filas)


def test_lee_lo_que_cifra_el_sitio():
    """El sitio cifra con WebCrypto y esto lee con ``cryptography``: ninguno de los dos se comprueba a sí mismo."""
    r = subprocess.run([_need_node(), "--test", "--test-name-pattern=lector de respaldos", str(ROOT / "python/tests/js/tablero_cifrado.test.mjs")], cwd=ROOT / "python",
                       env={**os.environ, "PYTHON_TABLERO": sys.executable}, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:]
    assert "skipped 0" in r.stdout and "pass 1" in r.stdout, r.stdout[-1500:]


def test_si_la_llave_aparece_tambien_lee_lo_apartado():
    sql = _sql('{"nombre":"Zonas","valor":3}') + TABLA.replace("registros", "indicadores_apartados") + _sql('{"nombre":"Antes","valor":7}').replace(TABLA, "").replace("registros", "indicadores_apartados")
    assert [r["nombre"] for r in t.descifra(sql, A)[0]] == ["Zonas", "Antes"]


def test_lo_que_no_abre_se_nombra_y_lo_demas_se_escribe(tmp_path, monkeypatch, capsys):
    sql, csv = tmp_path / "r.sql", tmp_path / "s.csv"
    sql.write_text(_sql('{"nombre":"Zonas","valor":3}', '{"cif":1,"k":"ffffffffffff","n":"AAAA","c":"AAAA"}', '{"cif":1,"k":"4384db0c4667","n":"AAAAAAAAAAAAAAAA","c":"AAAAAAAAAAAAAAAAAAAAAAAA"}'), "utf-8")
    monkeypatch.setenv("TABLERO_CIFRADO", A)
    assert t.main([str(sql), "--salida", str(csv)]) == 1
    assert "Zonas,3" in csv.read_text("utf-8-sig")
    dijo = capsys.readouterr()
    assert "revisión 2: falta la llave ffffffffffff" in dijo.err
    assert "revisión 3: está dañada o alguien la cambió" in dijo.err
    assert "1 valores" in dijo.out


@pytest.mark.parametrize("mala", ["", A[:-1], f"{A} algo", A.replace("tablero1_", "")])
def test_con_una_llave_cortada_no_escribe_nada(tmp_path, mala):
    sql = tmp_path / "r.sql"
    sql.write_text(_sql("{}"), "utf-8")
    with pytest.raises(ValueError, match="no está entera"):
        t.descifra(sql.read_text("utf-8"), mala)
