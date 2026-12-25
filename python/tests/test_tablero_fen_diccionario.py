"""El diccionario de los datos del 24-12-2026 tiene que describir las tablas reales. Los casos de falla son sintéticos."""

from __future__ import annotations

import pytest
from tools import tablero_fen_diccionario as D

FUENTES = [{"id": "f", "frecuencia": "diaria", "acceso_24dic": "directo", "tablas": "t"}]
COLUMNAS = [
    {"tabla": "t", "columna": "lugar", "tipo": "texto", "descripcion": "d", "admite_vacio": "no", "valores": ""},
    {"tabla": "t", "columna": "casos", "tipo": "entero", "descripcion": "d", "admite_vacio": "sí", "valores": ""},
    {"tabla": "t", "columna": "nivel", "tipo": "categoría", "descripcion": "d", "admite_vacio": "no", "valores": "alto;bajo"},
]


def _tabla(*filas: tuple[str, str, str], cabecera=("lugar", "casos", "nivel")) -> str:
    return "\n".join(D.problemas_tabla("t", COLUMNAS, list(cabecera), [dict(zip(cabecera, f)) for f in filas]))


def test_el_diccionario_describe_las_tablas_y_sus_cuadros_estan_al_dia(capsys):
    assert D.main(["--check"]) == 0, capsys.readouterr().err


def test_un_cuadro_editado_a_mano_se_nota_y_se_rehace(tmp_path, monkeypatch, capsys):
    bueno = D.DOC.read_text(encoding="utf-8")
    monkeypatch.setattr(D, "DOC", tmp_path / "doc.md")
    D.DOC.write_text(bueno.replace("| cada hora | 1 | 1 |", "| cada hora | 7 | 1 |"), encoding="utf-8")
    assert D.main(["--check"]) == 1 and "cuadros viejos" in capsys.readouterr().err
    assert D.main([]) == 0 and D.DOC.read_text(encoding="utf-8") == bueno


def test_sintetico_una_tabla_que_cambio_se_nota():
    assert _tabla(("A", "1", "alto"), ("B", "", "bajo")) == ""
    assert "la tabla trae lugar, total, nivel" in _tabla(("A", "1", "alto"), cabecera=("lugar", "total", "nivel"))
    assert "casos: «mil» no es entero" in _tabla(("A", "mil", "alto"))
    assert "lugar: tiene celdas vacías" in _tabla(("", "1", "alto"))
    assert "nivel: valor sin describir «medio»" in _tabla(("A", "1", "medio"))


@pytest.mark.parametrize(("cambio", "aviso"), [
    ({}, ""),
    ({"frecuencia": "a veces"}, "f: frecuencia «a veces»"),
    ({"acceso_24dic": ""}, "f: acceso_24dic «»"),
    ({"tablas": "t;x"}, "f: nombra la tabla «x»"),
    ({"tablas": ""}, "t: ninguna fuente dice que sale de ella"),
])
def test_sintetico_una_fuente_mal_descrita_se_nota(cambio, aviso):
    out = "\n".join(D.problemas_fuentes([{**FUENTES[0], **cambio}], ["t", "fuentes"]))
    assert aviso in out and bool(aviso) == bool(out)


@pytest.mark.parametrize(("tipo", "bien", "mal"), [
    ("fecha", "2026-12-24", "2026-13-24"), ("fecha", "2026-12-24", "2026-12"), ("fecha o mes", "1975-02", "1975"),
    ("fecha y hora", "2026-12-24 07:00", "2026-12-24 25:00"), ("decimal", "-53.1", "-53,1"), ("sí/no", "si", "tal vez"),
    ("enlace", "https://a.pe/x | https://b.pe", "www.a.pe"),
])
def test_sintetico_cada_tipo_acepta_y_rechaza(tipo, bien, mal):
    col = {**COLUMNAS[0], "tipo": tipo}
    assert D.problemas_columna(col, [bien]) == []
    assert D.problemas_columna(col, [mal]) != []


@pytest.mark.parametrize("fila", ["A,1", "A,1,alto,9"])
def test_sintetico_una_fila_con_celdas_de_mas_o_de_menos_no_pasa(tmp_path, fila):
    (tmp_path / "t.csv").write_text(f"lugar,casos,nivel\n{fila}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="fila 1"):
        D.lee(tmp_path / "t.csv")


def test_cada_lector_nombrado_existe():
    _, fuentes = D.lee(D.BASE / "diccionario" / "fuentes.csv")
    modulos = {p.stem for p in (D.RAIZ / "python" / "enso").rglob("*.py")}
    lectores = {x for f in fuentes for x in D.lista(f["lector"])}
    assert lectores and lectores <= modulos


def test_los_datos_de_dos_entidades_conocidas():
    _, fuentes = D.lee(D.BASE / "diccionario" / "fuentes.csv")
    # Comprobado a mano en el código: el informe del ENFEN lo leen dos módulos distintos.
    assert [f["lector"] for f in fuentes if f["id"] == "enfen-informe"] == ["reports;gobpe_enfen"]
    # Escrito a mano desde tablas.json: las tres tablas de la ANA salen de tres reportes del SNIRH.
    assert {(f["frecuencia"], f["tablas"]) for f in fuentes if f["entidad"] == "ANA"} == {
        ("cada hora", "rios"), ("diaria", "embalses"), ("continua", "emergencias_ana")}
