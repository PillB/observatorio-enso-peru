"""Huellas del contenido: cambian con lo que importa y no con un comentario ni con la fecha de un ZIP (enso/huella.py).

Los programas de prueba son los de verdad. ``DE_DESINVENTAR`` son las fechas que traía el ZIP de DesInventar bajado el 31 de diciembre de
2026: se arma de nuevo con la fecha del día, y su SHA-256 ya no era el del manifiesto del 26 de octubre.
"""

from __future__ import annotations

import ast
import io
import re
import zipfile
from pathlib import Path

import pytest

from enso import feeds, huella, reports, sinadef, textnorm, zip_corrido
from enso.feeds import peru
from enso.historico import coen_cuadro, cosecha, desinventar
from enso.tablero import ext_coen
from tools import build_historico as B, peru_collector as pc

#: Los que leen con huella: (cómo se llama a la huella, los programas que cubre).
LECTORES = {
    "ENFEN": (reports.reader_version, (reports, peru, feeds, textnorm)),
    "COEN": (ext_coen.lector, (ext_coen, cosecha, coen_cuadro)),
    "SINADEF": (pc._contador, (sinadef, zip_corrido)),
}
CASOS = [(n, m) for n, (_, modulos) in LECTORES.items() for m in modulos]
DE_DESINVENTAR = (2026, 12, 31, 18, 22, 6)


@pytest.fixture(autouse=True)
def _sin_memoria():
    yield
    reports.reader_version.cache_clear()
    ext_coen.lector.cache_clear()


def _huella_con(monkeypatch, tmp_path, lector: str, modulo, cambia) -> tuple[str, str]:
    """La huella de hoy y la que da el mismo lector si el texto de ``modulo`` pasa por ``cambia``."""
    calcula = LECTORES[lector][0]
    limpia = getattr(calcula, "cache_clear", lambda: None)
    limpia()
    antes, texto = calcula(), Path(modulo.__file__).read_text(encoding="utf-8")
    otro = tmp_path / "otro.py"
    otro.write_text(cambia(texto), encoding="utf-8")
    assert otro.read_text(encoding="utf-8") != texto
    monkeypatch.setattr(modulo, "__file__", str(otro))
    limpia()
    return antes, calcula()


def _otro_numero(texto: str) -> str:
    """El mismo programa con un número más grande en una de sus instrucciones: el error que un arreglo corrige."""
    n = next(n for n in ast.walk(ast.parse(texto)) if isinstance(n, ast.Constant) and type(n.value) is int and n.value > 1)
    lineas = texto.encode("utf-8").split(b"\n")
    fila = lineas[n.lineno - 1]
    lineas[n.lineno - 1] = fila[:n.col_offset] + str(n.value + 1).encode() + fila[n.end_col_offset:]
    return b"\n".join(lineas).decode("utf-8")


@pytest.mark.parametrize("lector, modulo", CASOS, ids=lambda x: getattr(x, "__name__", x))
def test_una_correccion_de_cualquier_programa_del_lector_cambia_su_huella(monkeypatch, tmp_path, lector, modulo):
    """Para esto está la huella: con la misma, lo ya leído no se vuelve a leer y el arreglo no llega al sitio (comunicado N° 22-2026)."""
    antes, despues = _huella_con(monkeypatch, tmp_path, lector, modulo, _otro_numero)
    assert antes != despues


@pytest.mark.parametrize("lector, modulo", CASOS, ids=lambda x: getattr(x, "__name__", x))
def test_un_comentario_o_un_docstring_no_obliga_a_leer_todo_otra_vez(monkeypatch, tmp_path, lector, modulo):
    """En el SINADEF eso eran 690 MB por la conexión de una persona."""
    def comenta(texto: str) -> str:
        assert texto.startswith('"""')
        return '"""Otra explicación. ' + texto[3:].replace("\n\n\n", "\n\n\n# una nota\n\n", 1) + "\n# fin\n"
    antes, despues = _huella_con(monkeypatch, tmp_path, lector, modulo, comenta)
    assert antes == despues


BASE = 'import re\n\n\ndef f(x, tope=5):\n    """Qué hace."""\n    y = re.sub("a+", "b", x)\n    z = f"{y} de {tope}"\n    return z if len(y) >= tope else None\n'


def _de(tmp_path, texto: str) -> str:
    (tmp_path / "p.py").write_text(texto, encoding="utf-8")
    return huella.de_programas(tmp_path / "p.py")


@pytest.mark.parametrize("de, a", [
    (">=", ">"), ("tope=5", "tope=6"), ('"a+"', '"a*"'), (" de ", " / "), ("else None", "else 0"), ("else None", 'else "None"'),
    ("(x, tope=5)", "(x, *, tope=5)"), ("import re\n", "import regex as re\n"), ("def f(", "async def f("),
    ('    y = re.sub("a+", "b", x)\n', ""), ("return z if", "return y if")])
def test_cada_clase_de_cambio_en_el_programa_se_nota(tmp_path, de, a):
    assert BASE.count(de) >= 1 and _de(tmp_path, BASE) != _de(tmp_path, BASE.replace(de, a, 1))


@pytest.mark.parametrize("de, a", [
    ('    """Qué hace."""\n', ""), ("Qué hace", "Hace otra cosa"), ("import re\n", "# nota\nimport re  # de siempre\n"), ("(x, tope=5)", "(\n    x,\n    tope=5,\n)"),
    ('"a+"', "'a+'"), ("\n\n\n", "\n\n"), ("\n", "\r\n")])
def test_lo_que_no_cambia_lo_que_hace_no_se_nota(tmp_path, de, a):
    assert BASE.count(de) >= 1 and _de(tmp_path, BASE) == _de(tmp_path, BASE.replace(de, a))


def test_cambiar_una_instruccion_de_un_programa_a_otro_se_nota(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\ny = 2\n")
    (tmp_path / "b.py").write_text("z = 3\n")
    antes = huella.de_programas(tmp_path / "a.py", tmp_path / "b.py")
    (tmp_path / "a.py").write_text("x = 1\n")
    (tmp_path / "b.py").write_text("y = 2\nz = 3\n")
    assert huella.de_programas(tmp_path / "a.py", tmp_path / "b.py") != antes


def test_otra_version_de_python_no_cambia_la_huella():
    """Python 3.12 agregó ``type_params`` a cada función, vacío: con ``ast.dump``, actualizar Python sería un lector nuevo."""
    f = ast.parse("def f(): pass").body[0]
    f.un_campo_de_mas, f._fields = [], (*f._fields, "un_campo_de_mas")
    assert huella._forma(f) == "FunctionDef(name='f',args=arguments(),body=[Pass()])"


def test_ningun_programa_con_huella_usa_su_docstring_al_correr():
    """La huella no los mira: si uno decidiera algo con ``__doc__``, un cambio suyo no se notaría."""
    assert [m.__name__ for _, m in CASOS if re.search(r"__doc__|getdoc", Path(m.__file__).read_text(encoding="utf-8"))] == []


# ------------------------------------------------------------------------------------------------ ZIP vuelto a armar

FICHAS = {"DI_export_per.xml": b"<fichas>\n<TR><serial>1</serial></TR>\n</fichas>", "Distritos_region.dbf": b"\x03datos"}


def _zip(archivos: dict[str, bytes], fecha=(2026, 10, 26, 9, 0, 0), modo=zipfile.ZIP_DEFLATED) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nombre, datos in archivos.items():
            z.writestr(zipfile.ZipInfo(nombre, fecha), datos, modo)
    return buf.getvalue()


OTROS_DATOS = {
    "una ficha cambiada": {**FICHAS, "DI_export_per.xml": FICHAS["DI_export_per.xml"].replace(b"1", b"2")},
    "un archivo de menos": {"DI_export_per.xml": FICHAS["DI_export_per.xml"]},
    "un archivo de más": {**FICHAS, "otro.xml": b""},
    "otro nombre": {"DI_export_per.xml": FICHAS["DI_export_per.xml"], "Provincias_region.dbf": FICHAS["Distritos_region.dbf"]},
    "los contenidos cruzados": dict(zip(FICHAS, reversed(FICHAS.values()))),
}
MISMOS_DATOS = {
    "otra fecha": _zip(FICHAS, DE_DESINVENTAR), "otro orden": _zip(dict(reversed(FICHAS.items()))), "sin comprimir": _zip(FICHAS, modo=zipfile.ZIP_STORED)}


@pytest.fixture
def fuente(tmp_path):
    """Una fuente ya anotada en el manifiesto con el ZIP de octubre, y su archivo."""
    path, src = tmp_path / "DI_export_per.zip", {"id": "desinventar-per", "obtenido": "2026-10-26"}
    path.write_bytes(_zip(FICHAS))
    B.finish(src, path, accept_changes=False)
    return src, path


@pytest.mark.parametrize("cual", MISMOS_DATOS)
def test_un_zip_vuelto_a_armar_con_los_mismos_datos_no_detiene_la_construccion(fuente, cual):
    src, path = fuente
    antes = dict(src)
    path.write_bytes(MISMOS_DATOS[cual])
    B.finish(src, path, accept_changes=False)
    assert src["sha256"] == B.sha256(path) != antes["sha256"], "se anota el archivo que se usó"
    assert src["sha256_contenido"] == antes["sha256_contenido"]


@pytest.mark.parametrize("cual", OTROS_DATOS)
def test_un_zip_con_otros_datos_detiene_la_construccion_y_no_toca_el_manifiesto(fuente, cual):
    src, path = fuente
    antes = dict(src)
    path.write_bytes(_zip(OTROS_DATOS[cual]))
    with pytest.raises(SystemExit, match="la fuente cambió"):
        B.finish(src, path, accept_changes=False)
    assert src == antes
    B.finish(src, path, accept_changes=True)
    assert src["sha256"] == B.sha256(path) and src["sha256_contenido"] != antes["sha256_contenido"]


@pytest.mark.parametrize("de_mas", [{"a.xml": b"<fichas/>"}, {"a.XML": b"<fichas/>"}, None])
def test_un_zip_sin_un_unico_xml_no_se_lee(tmp_path, de_mas):
    """La huella no mira el orden: si el lector tomara el primero de dos XML, reordenarlos cambiaría los datos sin que se note."""
    path = tmp_path / "DI_export_per.zip"
    path.write_bytes(_zip({**FICHAS, **de_mas} if de_mas else {"Distritos_region.dbf": b"x"}))
    with pytest.raises(ValueError, match="un solo archivo XML"):
        desinventar.read_export(path)


@pytest.mark.parametrize("cual", MISMOS_DATOS)
def test_con_la_misma_huella_se_lee_lo_mismo(tmp_path, cual):
    path = tmp_path / "DI_export_per.zip"
    path.write_bytes(MISMOS_DATOS[cual])
    assert desinventar.read_export(path) == FICHAS["DI_export_per.xml"].decode()


def test_sin_la_huella_del_contenido_anterior_se_detiene(fuente):
    """Un manifiesto de antes solo trae el SHA-256 del archivo: no se sabe si los datos son los mismos, y se pregunta."""
    src, path = fuente
    del src["sha256_contenido"]
    path.write_bytes(MISMOS_DATOS["otra fecha"])
    with pytest.raises(SystemExit, match="aceptar-cambios"):
        B.finish(src, path, accept_changes=False)


def test_lo_que_no_es_un_zip_se_compara_byte_a_byte(tmp_path):
    path, src = tmp_path / "x.csv", {"id": "idmc-idu"}
    path.write_text("a,b\n1,2\n")
    B.finish(src, path, accept_changes=False)
    assert "sha256_contenido" not in src
    path.write_text("a,b\n1,3\n")
    with pytest.raises(SystemExit, match="la fuente cambió"):
        B.finish(src, path, accept_changes=False)
