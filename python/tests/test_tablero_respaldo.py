"""La memoria del robot que se pierde y vuelve. Los reportes del COEN son los de verdad del 24 al 28 de diciembre de 2026; las lecturas de otros días se arman aquí."""

from __future__ import annotations

import ast
import copy
import json
import os
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path

import pytest
import yaml

from enso.tablero import ext_altos, ext_coen, ext_coen_noviembre, ext_contraloria, ext_minem, ext_respaldo, ext_serie, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso
from tests import test_tablero_externo_coen as coen

ROOT = Path(__file__).resolve().parents[2]
AHORA = desde_iso("2026-12-31T12:00:00Z")
SANA = {"respaldo": {"desde": "2026-12-30T12:00:00Z"}}


def copia_de(estado: dict, tmp_path: Path, ahora=AHORA) -> bytes:
    """Lo que el trabajo ``memoria`` deja en la rama."""
    ruta = tmp_path / "memoria.json"
    assert ext_respaldo.guarda({**SANA, **copy.deepcopy(estado)}, ruta, ahora) == 0
    return ruta.read_bytes()


def repone(estado: dict, respuesta, ahora=AHORA) -> tuple[list, int]:
    pedidos = []

    def pedir(clave, url):
        pedidos.append(url)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta
    return ext_respaldo.repone(Contexto(ahora, pedir, estado)), len(pedidos)


NO_HAY = FuenteCaida("su servidor respondió que no existe", "HTTP 404")
CAIDO = FuenteCaida("no respondió a tiempo", "ReadTimeout")


# --- Qué se pierde y qué vuelve --------------------------------------------------------------------------------------------

@pytest.fixture
def sin_noviembre(monkeypatch):
    monkeypatch.setattr(ext_coen_noviembre, "datos", lambda: {"hechos": [], "aparte": []})


def _sin_sandia(estado: dict) -> dict:
    """La carpeta del equipo, sin los reportes de Sandia."""
    fuera = {u for u, r in estado[ext_coen.COEN.id].items() if r and "210309" in r["lugares"]}
    quedan = [e for e in coen.INDICE["entries"] if e["url"] not in fuera]
    assert 0 < len(quedan) < len(coen.INDICE["entries"])
    return {"coen-indice": json.dumps({**coen.INDICE, "entries": quedan}).encode()}


def test_un_reporte_del_coen_que_ya_salio_de_su_carpeta_no_baja_los_fallecidos(sin_noviembre, tmp_path):
    """El 64 de Sandia (reporte 17871 y los que lo corrigen) sale de la carpeta del equipo, y además se borra la caché."""
    estado: dict = {}
    antes, _, _ = coen.lee(estado=estado)
    cambios, guardada = _sin_sandia(estado), copia_de(estado, tmp_path)

    perdida, _, _ = coen.lee(cambios, estado={})
    assert perdida["fallecidos-huaicos:PE"] == antes["fallecidos-huaicos:PE"] - 64, "sin la copia, faltan 64 personas"

    nuevo: dict = {}
    avisos, _ = repone(nuevo, guardada)
    vuelta, _, _ = coen.lee(cambios, estado=nuevo)
    assert vuelta["fallecidos-huaicos:PE"] == antes["fallecidos-huaicos:PE"] == 90
    assert [c for c, _ in avisos] == ["tablero-memoria-repuesta"] and "2026-12-31T12:00:00Z" in avisos[0][1]


def test_los_rios_altos_de_antes_y_de_despues_de_la_perdida_se_juntan_dia_por_dia():
    copia = {"rios": {"desde": "2026-12-30", "leidos": "11", "son": {"20:A": "32", "24:B": "02"}}}
    nueva = {"rios": {"desde": "2027-01-02", "leidos": "1", "son": {"20:A": "2", "08:C": "3"}}, "lagunas": {"desde": "2027-01-02", "leidos": "1", "son": {"02:L": "1"}}}
    estado = {"altos": nueva}
    assert not ext_respaldo.junta(estado, {"altos": copia})
    # 30 y 31 de diciembre, el 1 que nadie leyó y el 2 de enero
    assert estado["altos"]["rios"] == {"desde": "2026-12-30", "leidos": "1101", "son": {"20:A": "3202", "24:B": "02", "08:C": "0003"}}
    assert estado["altos"]["lagunas"] == nueva["lagunas"]
    semana = ext_altos._periodo(estado["altos"]["rios"], desde_iso("2026-12-27T05:00:00Z").date(), desde_iso("2027-01-02T12:00:00Z").date())
    assert (semana["valor"], semana["rojos"], semana["desde"], semana["minimo"]) == (3, 2, "2026-12-30", True)


def test_si_el_mismo_dia_esta_en_las_dos_queda_el_nivel_mas_alto():
    estado = {"altos": {"rios": {"desde": "2026-12-30", "leidos": "1", "son": {"20:A": "2"}}}}
    ext_respaldo.junta(estado, {"altos": {"rios": {"desde": "2026-12-30", "leidos": "1", "son": {"20:A": "3"}}}})
    assert estado["altos"]["rios"]["son"] == {"20:A": "3"}


@pytest.mark.parametrize("desde_nueva, notas, desde", [
    ("2026-12-28", {"a", "b"}, "2026-11-20"),  # la búsqueda de hoy alcanza a la última lectura de la copia
    ("2026-12-31", {"b"}, "2026-12-31")])      # quedó un hueco: sumar las dos escondería lo que nadie leyó
def test_las_notas_se_juntan_solo_si_no_queda_un_hueco(desde_nueva, notas, desde):
    copia = {"leido": "2026-12-30", "desde": "2026-11-20", "notas": {"a": {"dia": "2026-11-21", "lugares": ["20"]}}}
    nueva = {"leido": "2027-01-04", "desde": desde_nueva, "notas": {"b": {"dia": "2027-01-01", "lugares": ["15"]}}}
    clave = ext_contraloria.CGR.id
    estado = {clave: nueva}
    assert not ext_respaldo.junta(estado, {clave: copia})
    assert (set(estado[clave]["notas"]), estado[clave]["desde"], estado[clave]["leido"]) == (notas, desde, "2027-01-04")


CLAVE_CGR = ext_contraloria.CGR.id
NOTA = {"leido": "2026-12-30", "desde": "2026-11-20", "notas": {"a": {"dia": "2026-11-21", "lugares": ["20"]}}}


@pytest.mark.parametrize("clave, rota, sana", [
    ("minem-normas", {"leido": "2026-12-31T11:00:00Z", "confirmada": True}, {"leido": "2026-12-31T12:00:00Z", "confirmada": True, "normas": {}}),
    (CLAVE_CGR, {"leido": "2026-12-30", "notas": NOTA["notas"]}, NOTA)])
def test_una_parte_danada_se_dice_y_se_sigue_guardando_aparte(clave, rota, sana, tmp_path, capsys):
    """La memoria se repone sin esa parte. Al guardar otra vez, y después otra, la parte dañada sigue en la copia para arreglarla a mano."""
    lagunas = {"02:L": {"nivel": 2}}
    ruta = tmp_path / "memoria.json"
    cuerpo = json.loads(copia_de({"lagunas-altas": lagunas, clave: sana}, tmp_path))
    cuerpo["partes"][clave] = rota
    ruta.write_text(json.dumps(cuerpo))
    estado: dict = {}
    avisos, _ = repone(estado, ruta.read_bytes())
    assert clave in avisos[0][1] and clave not in estado and estado["lagunas-altas"] == lagunas
    for hora in ("2026-12-31T19:00:00Z", "2027-01-01T02:00:00Z"):
        assert ext_respaldo.guarda(estado, ruta, desde_iso(hora)) == 0
        copia = json.loads(ruta.read_text())
        assert copia["danadas"] == {clave: rota} and copia["partes"]["lagunas-altas"] == lagunas
        estado[clave] = sana  # la fuente respondió: la lectura nueva ocupa su lugar
    assert copia["partes"][clave] == sana and capsys.readouterr().out.count("no se entienden") == 1


def test_una_copia_sana_no_lleva_partes_danadas(tmp_path):
    copia_de({CLAVE_CGR: NOTA}, tmp_path)
    assert "danadas" not in json.loads(copia_de({CLAVE_CGR: NOTA}, tmp_path, desde_iso("2027-01-01T02:00:00Z")))


def test_una_norma_del_minem_que_ya_salio_de_la_busqueda_vuelve_con_la_copia(tmp_path):
    """La búsqueda trae las 25 últimas: la que abrió una emergencia sale de la lista y la emergencia sigue."""
    def norma(n, titulo):
        return {"titulo": titulo, "texto": "Declarar en emergencia", "enlace": f"https://www.gob.pe/{n}", "hora": "2026-12-20T17:00:00Z", "visto": "2026-12-30T17:00:00Z"}
    antes = {"leido": "2026-12-31T11:00:00Z", "confirmada": True, "normas": {"1": norma(1, "la que salió"), "2": norma(2, "sin corregir")}}
    ahora = {"leido": "2026-12-31T12:00:00Z", "confirmada": False, "normas": {"2": norma(2, "corregida")}}
    for estado, titulos, confirmada in (({}, ["la que salió", "sin corregir"], True), ({"minem-normas": ahora}, ["corregida", "la que salió"], False)):
        repone(estado, copia_de({"minem-normas": antes}, tmp_path))
        ctx = Contexto(AHORA, None, estado)
        assert sorted(n["titulo"] for n in ext_minem.recordadas(ctx)[1]) == titulos
        assert ext_minem.confirmada(ctx) is confirmada, "la comprobación es la de la última lectura"


def test_en_enero_la_sala_ya_no_da_diciembre_y_la_copia_lo_devuelve():
    """En 2027 la sala diaria empieza de cero. Sin la copia, «desde el 1 nov» perdería las semanas de 2026."""
    copia = {"semanas": {"leptospirosis-se:PE": {"2026-12-13": 1200, "2026-12-20": 900}}, "cortes": {"leptospirosis-se": {"2026-12-13": "2026-12-29", "2026-12-20": "2026-12-29"}}, "dias": {}}
    nueva = {"semanas": {"leptospirosis-se:PE": {"2026-12-20": 1100, "2027-01-03": 300}}, "cortes": {"leptospirosis-se": {"2026-12-20": "2027-01-12", "2027-01-03": "2027-01-12"}}, "dias": {}}
    estado = {"series": nueva}
    assert not ext_respaldo.junta(estado, {"series": copia})
    assert estado["series"]["semanas"]["leptospirosis-se:PE"] == {"2026-12-13": 1200, "2026-12-20": 1100, "2027-01-03": 300}
    assert estado["series"]["cortes"]["leptospirosis-se"] == {"2026-12-13": "2026-12-29", "2026-12-20": "2027-01-12", "2027-01-03": "2027-01-12"}


def test_la_copia_que_va_a_una_rama_publica_no_lleva_a_grupos_de_menos_de_cinco_personas():
    """Pasa por ``ext_serie``, que los tapa antes de anotarlos: aquí se comprueba con una lectura que los trae."""
    casos = {"PE": 512, **{c: 20 for c in ext_serie.departamentos()}, "24": 3, "17": 9}
    casos["PE"] = sum(v for k, v in casos.items() if k != "PE")
    memoria = {"semanas": {}, "dias": {}}
    ext_serie._anota_semanas(memoria, [(f"leptospirosis-se:{c}", {"2026-12-13": n}) for c, n in casos.items()])
    son = {k: v["2026-12-13"] for k, v in memoria["semanas"].items()}
    assert son["leptospirosis-se:24"] is None and sum(v is None for v in son.values()) >= 2, "con uno solo tapado, sale restando"
    assert 3 not in son.values()


# --- Cuándo se pide y qué se dice ------------------------------------------------------------------------------------------

def test_con_la_memoria_sana_no_se_pide_nada():
    estado = copy.deepcopy(SANA)
    assert repone(estado, CAIDO) == ([], 0) and estado == SANA


def test_si_la_copia_no_llega_se_dice_en_cada_corrida_desde_la_primera_y_no_se_guarda_nada(tmp_path, capsys):
    estado: dict = {}
    (codigo, dice), = repone(estado, CAIDO)[0]
    assert codigo == "tablero-memoria-perdida" and "ReadTimeout" in dice and "pueden salir de menos" in dice
    otra, _ = repone(estado, CAIDO, desde_iso("2026-12-31T13:00:00Z"))
    (falta,) = ext_respaldo.atraso(estado, otra)
    assert (falta["desde"], falta["causa"]) == ("2026-12-31T12:00:00Z", "nuestro")
    ruta = tmp_path / "memoria.json"
    ruta.write_text("la copia buena")
    assert ext_respaldo.guarda(estado, ruta, AHORA) == 1 and ruta.read_text() == "la copia buena"
    assert "::error::" in capsys.readouterr().out


def test_cuando_por_fin_llega_se_junta_con_lo_leido_en_esas_horas(tmp_path):
    guardada = copia_de({"mtc-notas": {}, "lagunas-altas": {"1": {"hora": "antes"}, "2": {"hora": "antes"}}}, tmp_path)
    estado = {"lagunas-altas": {"2": {"hora": "ahora"}}}
    repone(estado, CAIDO)
    avisos, _ = repone(estado, guardada)
    assert estado["lagunas-altas"] == {"1": {"hora": "antes"}, "2": {"hora": "ahora"}} and avisos[0][0] == "tablero-memoria-repuesta"
    assert repone(estado, guardada) == ([], 0)


def test_la_primera_vez_no_hay_copia_y_se_dice_una_sola_vez(tmp_path):
    estado = {"lagunas-altas": {"1": {"hora": "x"}}}
    assert [c for c, _ in repone(estado, NO_HAY)[0]] == ["tablero-memoria-sin-copia"]
    assert repone(estado, NO_HAY) == ([], 1), "se sigue preguntando, sin repetir el aviso"
    guardada = copia_de({k: v for k, v in estado.items() if k != "respaldo"}, tmp_path)
    assert repone(estado, guardada) == ([], 1) and repone(estado, guardada) == ([], 0)


def test_si_github_dijo_que_no_existia_y_si_existia_la_copia_se_junta_y_no_se_pisa(tmp_path):
    copia_de({"lagunas-altas": {"1": {"hora": "antes"}}}, tmp_path)
    estado = {"lagunas-altas": {"2": {"hora": "ahora"}}}
    repone(estado, NO_HAY)
    ruta = tmp_path / "memoria.json"
    assert ext_respaldo.guarda(estado, ruta, desde_iso("2026-12-31T20:00:00Z")) == 0
    assert set(json.loads(ruta.read_text())["partes"]["lagunas-altas"]) == {"1", "2"}


@pytest.mark.parametrize("cuerpo", [b"<html>Mantenimiento</html>", b"", b"[]", b"null", b'{"esquema": "tablero-memoria/2", "guardada": "2026-12-31T12:00:00Z", "partes": {}}',
                                    b'{"esquema": "tablero-memoria/1", "guardada": "ayer", "partes": {}}', b'{"esquema": "tablero-memoria/1", "guardada": "2026-12-31T12:00:00Z", "partes": []}'])
def test_una_copia_danada_es_una_memoria_perdida_y_no_una_vacia(cuerpo):
    estado: dict = {}
    assert [c for c, _ in repone(estado, cuerpo)[0]] == ["tablero-memoria-perdida"] and "desde" not in estado["respaldo"]


def test_una_parte_que_no_se_entiende_se_nombra_y_no_quita_las_demas(tmp_path):
    doc = json.loads(copia_de({"altos": {"rios": {"desde": "2026-12-30", "leidos": "1", "son": {}}}, "lagunas-altas": {"1": {"hora": "x"}}}, tmp_path))
    doc["partes"]["altos"]["rios"]["desde"] = "30/12/2026"
    estado = {"altos": {"rios": {"desde": "2026-12-31", "leidos": "1", "son": {}}}}
    (_, dice), = repone(estado, json.dumps(doc).encode())[0]
    assert "altos (ValueError)" in dice and estado["lagunas-altas"] and estado["altos"]["rios"]["desde"] == "2026-12-31"


# --- Guardar ---------------------------------------------------------------------------------------------------------------

def test_se_guarda_cada_seis_horas_y_solo_lo_que_no_se_vuelve_a_leer(tmp_path):
    ruta = tmp_path / "memoria.json"
    estado = {**SANA, "lagunas-altas": {"1": {"hora": "x"}}, "dengue": {"otra": "cosa"}, "series": {"dias": {"camas:PE": {"2026-12-30": [1, 0]}}}}
    ext_respaldo.guarda(estado, ruta, AHORA)
    assert json.loads(ruta.read_text())["partes"] == {"lagunas-altas": {"1": {"hora": "x"}}, "series": {"dias": {"camas:PE": {"2026-12-30": [1, 0]}}}}
    antes = ruta.read_text()
    ext_respaldo.guarda(estado, ruta, desde_iso("2026-12-31T17:59:00Z"))
    assert ruta.read_text() == antes
    ext_respaldo.guarda(estado, ruta, desde_iso("2026-12-31T18:00:00Z"))
    assert json.loads(ruta.read_text())["guardada"] == "2026-12-31T18:00:00Z"


def test_si_la_memoria_se_achica_de_golpe_se_avisa_que_y_cuanto(tmp_path, capsys):
    copia_de({"lagunas-altas": {str(n): {"hora": "x"} for n in range(30)}}, tmp_path)
    ext_respaldo.guarda({**SANA, "lagunas-altas": {"1": {"hora": "x"}}}, tmp_path / "memoria.json", desde_iso("2027-01-01T12:00:00Z"))
    assert "::warning::" in (dice := capsys.readouterr().out) and "lagunas-altas: de 30 a 1" in dice


def test_sin_la_memoria_de_la_corrida_el_trabajo_falla_y_dice_por_que(tmp_path, capsys):
    assert ext_respaldo.main(["--estado", str(tmp_path / "no-esta.json"), "--carpeta", str(tmp_path)]) == 1
    assert "::error::" in capsys.readouterr().out and not (tmp_path / "memoria.json").exists()


# --- Dentro del robot ------------------------------------------------------------------------------------------------------

def test_la_corrida_de_verdad_repone_antes_de_leer_y_abre_la_incidencia(tmp_path, monkeypatch):
    orden = []

    def pedir(clave, url):
        orden.append(clave)
        raise CAIDO
    monkeypatch.setattr(externo, "_pedidor", lambda _: pedir)
    monkeypatch.setattr(externo, "LECTORES", [(ext_coen.COEN, ext_coen.lee)])
    estado, reporte = tmp_path / "estado.json", tmp_path / "reporte.json"
    externo.main(["--out", str(tmp_path / "doc.json"), "--estado", str(estado), "--reporte", str(reporte)])
    assert orden[0] == ext_respaldo.CLAVE and len(orden) > 1
    r = json.loads(reporte.read_text())
    assert [e["severity"] for e in r["events"] if e["code"] == "tablero-memoria-perdida"] == ["error"]
    assert "memoria" in [a["fuente"] for a in r["atrasos"]] and "falla" in json.loads(estado.read_text())["respaldo"]


#: Lo que el robot recuerda y no se copia, con el porqué. Una clave nueva en la memoria tiene que ir aquí o en ``ext_respaldo.PARTES``: es la pregunta que
#: nadie se hizo con los reportes del COEN.
#: Una familia termina en «*». Las demás van enteras: con «minem» a secas se colaba «minem-normas», que sí hay que copiar.
NO_SE_COPIA = {
    "abasto": "la última lectura de sus notas, que caduca a los tres días",     "acumulado": "sale de las tablas enteras", "avisos": "el SENAMHI responde por número", "avisos-dias": "se piden otra vez los avisos de la temporada", "catalogo": "lo arma cada corrida",
    "cdc-diaria-*": "la sala vuelve a dar su último corte", "cdc-edas": "la sala trae el año", "cdc-iras": "la sala trae el año", "cdc-leptospirosis": "la baja tablero-lento", "coen-desde": "una marca",
    "coen-no-llegan": "cuántas veces falló cada reporte", "confirmados": "la rama es pública y esos números no se publican por semana", "cortes": "«desde ayer» vuelve al día siguiente",
    "defensoria": "el último reporte sigue en su página", "defunciones": "el archivo viene entero", "dengue": "la sala trae todos los años", "fallas": "vuelve a contar desde ahora", "inundado": "se vuelve a pedir la última pasada del satélite", "inei": "el último informe sigue en su página", "essalud": "el último libro sigue en su página", "clinicas": "el último archivo sigue en la rama del Perú",
    "lecturas": "el ritmo de cada estación sale de sus próximas lecturas", "midagri": "el último boletín sigue en su página", "midagri-mes*": "la lista de meses sigue en su página", "minem": "la lista de abiertas viene entera", "mtc": "el último reporte sigue en su página",
    "pechp-chira-piura": "los informes de la temporada siguen publicados", "precios-*": "el último boletín sigue en su página", "respaldo": "es la marca", "sunass": "la búsqueda trae los de 30 días",
}


def _sitios(n: ast.AST) -> list[ast.expr]:
    """Las claves que escribe una línea: ``estado[clave] = …`` o ``estado.setdefault(clave, …)``."""
    if isinstance(n, ast.Assign):
        return [s.slice for s in n.targets if isinstance(s, ast.Subscript) and ast.unparse(s.value) in ("estado", "ctx.estado")]
    if isinstance(n, ast.Call) and ast.unparse(n.func) in ("estado.setdefault", "ctx.estado.setdefault"):
        return n.args[:1]
    return []


def _valor(s: ast.expr, modulo) -> set[str]:
    try:
        return {eval(compile(ast.Expression(s), "clave", "eval"), dict(vars(modulo)))}  # noqa: S307 - una constante de este repositorio
    except NameError:  # la arma con lo que recibe: la ve la corrida de abajo
        return set()


def _claves_del_codigo() -> set[str]:
    """Las claves que algún lector escribe en la memoria, leídas del código: las respuestas archivadas no pasan por todos los lectores."""
    modulos = [m for k, m in sys.modules.items() if k.startswith("enso.tablero.ext_") and k != ext_respaldo.__name__]
    return {v for m in modulos for n in ast.walk(ast.parse(Path(m.__file__).read_text(encoding="utf-8"))) for s in _sitios(n) for v in _valor(s, m)}


def test_todo_lo_que_el_robot_recuerda_se_copia_o_se_sabe_por_que_no(tmp_path):
    estado = tmp_path / "estado.json"
    externo.main(["--out", str(tmp_path / "d.json"), "--estado", str(estado), "--fixtures", str(ROOT / "python/tests/fixtures/tablero/externo"), "--corte", "2026-12-24T17:00:00Z"])
    claves = set(json.loads(estado.read_text())) | _claves_del_codigo()
    assert set(ext_respaldo.PARTES) <= claves, "se copia algo que ya nadie escribe"
    sobran = {k for k in claves - set(ext_respaldo.PARTES) if not any(fnmatchcase(k, x) for x in NO_SE_COPIA)}
    assert not sobran, "¿se puede volver a leer? Si no, va en ext_respaldo.PARTES"


# --- El trabajo que la guarda ----------------------------------------------------------------------------------------------

def _trabajo() -> dict:
    return yaml.safe_load((ROOT / ".github/workflows/tablero.yml").read_text(encoding="utf-8"))["jobs"]


def _con_cache(trabajo: dict, accion: str) -> dict:
    return next(p for p in trabajo["steps"] if accion in p.get("uses", ""))["with"]


def test_solo_los_trabajos_que_guardan_en_una_rama_pueden_escribir_y_no_ven_el_token():
    trabajos = _trabajo()
    assert [k for k, t in trabajos.items() if t.get("permissions", {}).get("contents") == "write"] == ["memoria", "alimentos"]
    assert "secrets." not in json.dumps([trabajos["memoria"], trabajos["alimentos"]]) and "refs/heads/main" in trabajos["memoria"]["if"]
    guarda, trae = _con_cache(trabajos["externo"], "cache/save"), _con_cache(trabajos["memoria"], "cache/restore")
    assert (trae["key"], trae["path"], trae["fail-on-cache-miss"]) == (guarda["key"], guarda["path"], True), "copia la memoria de esta corrida, y no una vieja"


def test_alimentos_lee_en_cualquier_rama_y_guarda_solo_desde_main():
    con_llave = [p for p in _trabajo()["alimentos"]["steps"] if "github.token" in json.dumps(p)]
    assert len(con_llave) == 1 and "refs/heads/main" in con_llave[0]["if"] and "sube-rama.sh data-alimentos" in con_llave[0]["run"]


def _git(*args, cwd):
    return subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def _paso(nombre: str) -> str:
    return next(p["run"] for p in _trabajo()["memoria"]["steps"] if p.get("name") == nombre)


def _corre(orden: str, cwd: Path, temporal: Path) -> subprocess.CompletedProcess:
    entorno = {"PATH": os.environ["PATH"], "HOME": str(temporal), "RUNNER_TEMP": str(temporal), "CARPETA": str(temporal / "data-tablero"), "TRAE_RAMA_PAUSA": "0", "TRAE_RAMA_PLAZO": "20"}
    return subprocess.run(["bash", "-e", "-c", orden], cwd=cwd, env=entorno, capture_output=True, text=True)


def _repositorio(tmp_path: Path) -> tuple[Path, Path]:
    remoto, repo = tmp_path / "remoto.git", tmp_path / "repo"
    _git("init", "-q", "--bare", "-b", "main", str(remoto), cwd=tmp_path)
    _git("clone", "-q", str(remoto), str(repo), cwd=tmp_path)
    (repo / "scripts/ci").mkdir(parents=True)
    guion = repo / "scripts/ci/trae-rama.sh"
    guion.write_bytes((ROOT / "scripts/ci/trae-rama.sh").read_bytes())
    guion.chmod(0o755)
    for orden in (("add", "-A"), ("commit", "-qm", "codigo"), ("push", "-q", "origin", "HEAD:main")):
        _git(*orden, cwd=repo)
    return remoto, repo


def _una_corrida(repo: Path, temporal: Path, n: int) -> None:
    temporal.mkdir()
    abre = _corre(_paso("Open data-tablero"), repo, temporal)
    assert abre.returncode == 0, abre.stderr
    carpeta = temporal / "data-tablero"
    assert sorted(p.name for p in carpeta.iterdir()) == ([".git"] if n == 1 else [".git", "memoria.json"]), "la rama nueva no arrastra el código"
    (carpeta / "memoria.json").write_text(str(n))
    sube = _corre(_paso("Save the copy"), carpeta, temporal)
    assert sube.returncode == 0, sube.stderr
    _git("worktree", "remove", "--force", str(carpeta), cwd=repo)


def test_los_pasos_de_verdad_crean_la_rama_la_continuan_y_no_la_tocan_si_no_se_pudo_consultar(tmp_path):
    remoto, repo = _repositorio(tmp_path)
    for n in (1, 2):
        _una_corrida(repo, tmp_path / f"corrida{n}", n)
    assert (_git("show", "data-tablero:memoria.json", cwd=remoto), _git("rev-list", "--count", "data-tablero", cwd=remoto).strip()) == ("2", "2")
    _git("remote", "set-url", "origin", str(tmp_path / "no-responde"), cwd=repo)
    (tmp_path / "corrida3").mkdir()
    falla = _corre(_paso("Open data-tablero"), repo, tmp_path / "corrida3")
    assert falla.returncode == 1 and "::error::" in falla.stdout and not (tmp_path / "corrida3/data-tablero").exists()
