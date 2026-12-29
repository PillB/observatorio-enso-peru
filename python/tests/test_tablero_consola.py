"""Consola del tablero: la API (con ``node --test``) y la paridad del validador con el contrato.

El validador en JavaScript (``public/admin/tablero-campos.js``) decide qué entra; el contrato
(``docs/tablero/contrato``) dice qué debía entrar. La paridad los compara sobre registros dañados a partir del esquema,
no de la tabla de campos: si a la tabla le falta un campo o un límite, aquí se nota.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from test_geo_console import _need_node

from tools import geo_users, tablero_cuentas, tablero_distritos

ROOT = Path(__file__).resolve().parents[2]
JS = Path(__file__).parent / "js"
CONTRATO = ROOT / "docs" / "tablero" / "contrato"
ESQUEMA = json.loads((CONTRATO / "interno.schema.json").read_text(encoding="utf-8"))
EJEMPLO = json.loads((CONTRATO / "ejemplos" / "interno.json").read_text(encoding="utf-8"))


@pytest.mark.nucleo
@pytest.mark.parametrize("archivo", sorted(p.name for p in JS.glob("tablero_*.test.mjs")))
def test_api_con_node(archivo):
    r = subprocess.run([_need_node(), "--test", str(JS / archivo)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-6000:] + r.stderr[-2000:]
    assert re.search(r"# pass [1-9]", r.stdout) and re.search(r"# fail 0", r.stdout) and re.search(r"# skipped 0", r.stdout), r.stdout[-2000:]


def _veredictos(documentos=(), registros=()) -> dict:
    entrada = json.dumps({"documentos": list(documentos), "registros": list(registros)})
    r = subprocess.run([_need_node(), str(JS / "tablero_paridad.mjs")], input=entrada, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def _contrato():
    spec = importlib.util.spec_from_file_location("validar_contrato", CONTRATO / "validar.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _danados_del_contrato(contrato) -> list[tuple[str, dict]]:
    casos = []
    for tipo, danar, regla in contrato.DANOS:
        if tipo == "interno":
            doc = copy.deepcopy(EJEMPLO)
            danar(doc)
            casos.append((regla, doc))
    return casos


def _sin_i0(reglas: list[str]) -> list[str]:
    """I0 no está en el contrato: es una regla propia, más estricta (el id coincide con sus campos)."""
    return [r for r in reglas if r != "I0"]


def test_los_danos_del_contrato_dan_el_mismo_veredicto():
    contrato = _contrato()
    casos = _danados_del_contrato(contrato)
    assert [r for r, _ in casos] == ["I1", "I1", "I1", "I1", "I2", "I3", "I4", "I5", "I6", "ESQUEMA"]
    assert all(contrato.validar("interno", d) for _, d in casos) and not contrato.validar("interno", EJEMPLO)
    obtenido = _veredictos(documentos=[EJEMPLO, *(d for _, d in casos)])["documentos"]
    assert list(map(_sin_i0, obtenido)) == [[], *([r] for r, _ in casos)]


#: Valores que se prueban en cada campo: tipos equivocados, bordes de cada límite del esquema y formas casi correctas.
_COMUNES = [None, True, False, 0, 1, -1, 1.5, 4, "", " ", "x", "x" * 160, "x" * 161, "x" * 280, "x" * 281, "x" * 500, "x" * 501, "ñ😀" * 250,
            "ñ😀" * 251, [], ["agua"], ["agua", "agua"], ["DEMO-01"], ["demo"], [1], {}, {"a": 1}, "DEMO-01", "demo-01", "D", "D" * 16, "D" * 17,
            "15", "150101", "1501011", "2027-01-04", "2027-1-4", "2027-01-04T12:00:00Z", "2027-01-04T12:00Z", "2027-01-04T12:00:00.0Z",
            "https://a.pe", "http://a.pe", "xhttps://a.pe", -18.5, -18.51, 0.1, 0.11, -81.5, -81.51, -68.5, -68.49, 2, 3, 5]


def _hojas(valor, ruta=()):
    """Cada ruta dentro de un registro, también las de sus objetos."""
    if isinstance(valor, dict):
        for k, v in valor.items():
            yield (*ruta, k)
            yield from _hojas(v, (*ruta, k))


def _con(registro: dict, ruta: tuple, valor) -> dict:
    r = copy.deepcopy(registro)
    d = r
    for k in ruta[:-1]:
        d = d[k]
    d[ruta[-1]] = valor
    return r


def _sin(registro: dict, ruta: tuple) -> dict:
    r = copy.deepcopy(registro)
    d = r
    for k in ruta[:-1]:
        d = d[k]
    del d[ruta[-1]]
    return r


def _opciones(tipo: str) -> list:
    """Todas las opciones que nombra el esquema de un tipo: cada una se prueba en cada campo."""
    halladas: list = []

    def anda(n):
        if isinstance(n, dict):
            halladas.extend(n.get("enum", []))
            for v in n.values():
                anda(v)
        elif isinstance(n, list):
            for v in n:
                anda(v)
    anda(ESQUEMA["$defs"][tipo])
    return halladas


def _danados(r: dict):
    yield r
    valores = _COMUNES + _opciones(r["tipo"])
    valores += [[v] for v in _opciones(r["tipo"])]
    for ruta in list(_hojas(r)):
        yield _sin(r, ruta)
        yield from (_con(r, ruta, v) for v in valores)
        if isinstance(r.get(ruta[0]), dict):
            yield _con(r, (ruta[0], "dni"), "00000000")
    yield _con(r, ("dni",), "00000000")
    yield _con(r, ("constructor",), "x")


def _segun_el_esquema(r: dict, validadores: dict) -> bool:
    v = validadores.get(r["tipo"]) if isinstance(r.get("tipo"), str) else None
    return v is not None and v.is_valid(r)


def _distintos(registros: list[dict], esperado: list[bool], obtenido: list[bool]) -> list[tuple[str, bool]]:
    return [(json.dumps(r, ensure_ascii=False)[:300], e) for r, e, o in zip(registros, esperado, obtenido, strict=True) if e != o]


def _un_registro_por_tipo() -> dict[str, dict]:
    """La primera sede lleva umbral de río; las otras no, y dejarían ese campo sin probar."""
    tipos = {"sede": EJEMPLO["registros"][0], **{r["tipo"]: r for r in EJEMPLO["registros"][3:]}}
    assert len(tipos) == 9 and tipos["sede"]["umbralRio"]
    return tipos


def test_paridad_campo_por_campo_con_el_esquema():
    tipos = _un_registro_por_tipo()
    registros = [d for r in tipos.values() for d in _danados(r)]
    validadores = {t: Draft202012Validator({"$ref": f"#/$defs/{t}", "$defs": ESQUEMA["$defs"]}) for t in tipos}
    esperado = [_segun_el_esquema(r, validadores) for r in registros]
    # Miles de casos y de los dos veredictos: si no, la prueba no compara nada.
    assert sum(esperado) > 200 and esperado.count(False) > 5000
    obtenido = _veredictos(registros=registros)["registros"]
    distintos = _distintos(registros, esperado, obtenido)
    assert not distintos, f"{len(distintos)} veredictos distintos; los primeros (registro, esquema dice): {distintos[:5]}"


def test_las_cuentas_generadas_solo_llevan_hashes(tmp_path, capsys):
    assert tablero_cuentas.main(["--out", str(tmp_path), "--cuenta", "canales1=canales", "--cuenta", "jefatura=lectura,seguimiento"]) == 0
    texto = (tmp_path / "TABLERO_USERS.json").read_text(encoding="utf-8")
    secreto = json.loads(texto)
    assert {n: c["roles"] for n, c in secreto.items()} == {"canales1": ["canales"], "jefatura": ["lectura", "seguimiento"]}
    clave = (tmp_path / "contrasenas-tablero-PRIVADO.csv").read_text(encoding="utf-8").split()[1].split(",")[-1]
    assert geo_users.verify(clave, secreto["canales1"]["hash"])
    assert clave not in texto + capsys.readouterr().out
    assert {oct(p.stat().st_mode)[-3:] for p in tmp_path.iterdir()} == {"600"}


@pytest.mark.parametrize("cuenta", ["canales1=jefe", "canales1=", "canales1", "Ana Perez=canales"])
def test_una_cuenta_mal_pedida_no_escribe_nada(tmp_path, cuenta):
    assert tablero_cuentas.main(["--out", str(tmp_path / "x"), "--cuenta", cuenta]) == 2
    assert not (tmp_path / "x").exists()


@pytest.mark.nucleo
def test_las_contrasenas_no_se_escriben_en_el_repositorio():
    assert tablero_cuentas.main(["--out", str(ROOT / "claves"), "--cuenta", "canales1=canales"]) == 2
    assert not (ROOT / "claves").exists()


def test_las_cajas_de_los_distritos_son_las_que_saca_la_herramienta():
    """La consola avisa si una sede cae fuera de su distrito con un archivo generado: que no se quede viejo."""
    texto = (ROOT / "public" / "admin" / "tablero-distritos.json").read_text(encoding="utf-8")
    assert texto == tablero_distritos.texto(), "Ejecute: cd python && python -m tools.tablero_distritos"
    oeste, sur, este, norte = json.loads(texto)["150101"]
    assert oeste <= -77037 <= este and sur <= -12046 <= norte, "la Plaza de Armas de Lima debe caer en su distrito"
