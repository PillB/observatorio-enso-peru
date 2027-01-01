"""Todo pedido a una fuente lleva el nombre genérico del proyecto, y siempre el mismo.

El 30 de diciembre de 2026 OSINERGMIN pareció rechazar a los servidores en la nube: rechazaba a los programas que no decían
quiénes eran. Seis herramientas y ocho pasos de n8n pedían así, con el nombre de fábrica de su biblioteca. Los demás decían de
quién era el proyecto, con la dirección del repositorio.

Se lee el código y no solo un pedido de prueba: lo que se quiere impedir es el pedido que alguien agregue mañana.
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from functools import lru_cache

import httpx
import pytest
from conftest import ROOT
from enso import nombre
from enso.reach import Robots

REPO = ROOT.parent
#: Lo que delata a una persona, una cuenta o el proyecto, y lo que imita a un navegador.
DELATA = re.compile(r"https?:|www\.|@|github|pillb|observatorio|enso\b|mozilla|chrome|safari|curl|python|\d{7}", re.I)

# --- Programas en Python -------------------------------------------------------------------------------------------------

#: Archivos con pedidos que no van a una fuente, y a dónde van. Uno nuevo se agrega aquí con su motivo, o lleva el nombre.
NO_ES_FUENTE = {
    "python/enso/tablero/ext_envio.py": "nuestro servidor: entrega lo leído al Tablero",
    "python/tools/ab_report.py": "nuestro sitio publicado",
    "python/tools/alert_email.py": "la API de GitHub, sobre este repositorio",
    "python/tools/barrido.py": "nuestras páginas, servidas en la misma computadora",
    "python/tools/cloudflare_pages.py": "la cuenta del proyecto en Cloudflare",
    "python/tools/collector_service.py": "la API de GitHub, sobre este repositorio",
    "python/tools/corregir_aviso.py": "nuestro sitio publicado",
    "python/tools/screenshots.py": "nuestras páginas, servidas en la misma computadora",
    "python/tools/sync_issues.py": "la API de GitHub, sobre este repositorio",
    "python/tools/tablero_demo.py": "nuestro Tablero de demostración",
    "python/tools/tablero_mapa_capturas.py": "nuestras páginas, servidas en la misma computadora",
    "python/tools/verify_live.py": "nuestro sitio publicado",
}
#: Dentro de un archivo que sí pide a fuentes, la llamada que no va a una.
NO_ES_FUENTE_LLAMADA = {("python/tools/peru_collector.py", "https://api.github.com/repos/")}
_ABRE = re.compile(r"(httpx\.(Async)?Client|HTTPClient|httpx\.(get|post|put|head|request|stream)|requests\.\w+|(\w+\.)*(Request|urlopen|urlretrieve)"
                   r"|(\w+\.)*HTTPS?Connection|(\w+\.)+new_context)")


@lru_cache(maxsize=None)
def _programas() -> dict[str, ast.Module]:
    carpetas = ("python/enso", "python/tools", "scripts", "collector", "nube")
    return {str(p.relative_to(REPO)): ast.parse(p.read_text(encoding="utf-8")) for c in carpetas for p in sorted((REPO / c).rglob("*.py"))}


def _nombra(llamada: ast.AST) -> bool:
    """Si la llamada usa la constante: ``UA`` o ``modulo.UA``. Un ``urlopen(pedido)`` se juzga donde se arma el ``Request``."""
    if any(isinstance(n, ast.Name) and n.id == "UA" or isinstance(n, ast.Attribute) and n.attr == "UA" for n in ast.walk(llamada)):
        return True
    return ast.unparse(llamada.func).endswith("urlopen") and isinstance(llamada.args[0], ast.Name)


def _ajena(ruta: str, llamada: ast.Call) -> bool:
    return any(f == ruta and inicio in ast.unparse(llamada) for f, inicio in NO_ES_FUENTE_LLAMADA)


def _sin_nombre(ruta: str, arbol: ast.Module) -> list[str]:
    llamadas = [n for n in ast.walk(arbol) if isinstance(n, ast.Call) and _ABRE.fullmatch(ast.unparse(n.func))]
    return [f"{ruta}:{n.lineno}" for n in llamadas if not _nombra(n) and not _ajena(ruta, n)]


def test_ningun_programa_pide_a_una_fuente_sin_decir_su_nombre():
    faltan = {ruta: f for ruta, arbol in _programas().items() if (f := _sin_nombre(ruta, arbol))}
    assert set(faltan) >= set(NO_ES_FUENTE), "sobra en NO_ES_FUENTE: " + str(sorted(set(NO_ES_FUENTE) - set(faltan)))
    malos = sorted(x for ruta, f in faltan.items() if ruta not in NO_ES_FUENTE for x in f)
    assert not malos, f"piden sin nombre: {malos}. Use headers={{'User-Agent': UA}} con «from enso.nombre import UA»"


@pytest.mark.parametrize("codigo, falta", [
    ("httpx.get(url)", True), ("httpx.Client(timeout=60)", True), ("urllib.request.urlopen('https://a.pe')", True),
    ("browser.new_context(locale='es-PE')", True), ("httpx.get(url, headers={'User-Agent': 'otro'})", True),
    ("httpx.Client(headers={'User-Agent': UA})", False), ("urllib.request.urlopen(pedido)", False), ("cache.get(url)", False)])
def test_la_revision_reconoce_un_pedido_sin_nombre(codigo, falta):
    assert bool(_sin_nombre("nuevo.py", ast.parse(codigo))) is falta


def _de_la_constante(nodo: ast.Assign) -> list[ast.expr]:
    """El texto de ``UA = "…"``. Si ``UA`` se toma de otro lado (``UA = nombre.UA``) no hay nada escrito a mano."""
    es_ua = any(isinstance(t, ast.Name) and t.id == "UA" for t in nodo.targets)
    return [nodo.value] if es_ua and isinstance(nodo.value, (ast.Constant, ast.JoinedStr, ast.BinOp)) else []


def _de_la_cabecera(nodo: ast.Dict) -> list[ast.expr]:
    """El texto de ``{"User-Agent": "…"}``."""
    de_agente = [v for k, v in zip(nodo.keys, nodo.values) if isinstance(k, ast.Constant) and str(k.value).lower() == "user-agent"]
    return [v for v in de_agente if not isinstance(v, (ast.Name, ast.Attribute))]


def _escritos(ruta: str, arbol: ast.Module) -> dict[str, str]:
    """Los nombres escritos a mano en un programa: lugar → texto."""
    hallados = [v for n in ast.walk(arbol) if isinstance(n, ast.Assign) for v in _de_la_constante(n)]
    hallados += [v for n in ast.walk(arbol) if isinstance(n, ast.Dict) for v in _de_la_cabecera(n)]
    return {f"{ruta}:{v.lineno}": ast.unparse(v) for v in hallados}


def test_el_nombre_se_escribe_en_un_solo_lugar():
    """Si no, uno se corrige y los otros siguen con el de antes. ``descubrir_api.py`` se baja solo: ahí se compara."""
    dichos: dict[str, str] = {}
    for ruta, arbol in _programas().items():
        dichos.update({} if ruta in NO_ES_FUENTE else _escritos(ruta, arbol))
    suelto = [k for k in dichos if k.startswith("scripts/senamhi/descubrir_api.py")]
    assert [ast.literal_eval(dichos.pop(k)) for k in suelto] == [nombre.UA]
    assert [k.split(":")[0] for k in dichos] == ["python/enso/nombre.py"], dichos


def test_el_nombre_dice_que_es_y_no_de_quien():
    assert "automatico" in nombre.UA and nombre.UA.isascii() and nombre.UA.startswith(f"{nombre.AGENTE}/")
    assert not DELATA.search(nombre.UA)


# --- Lo que de verdad sale por la red --------------------------------------------------------------------------------------

def test_el_pipeline_sale_con_ese_nombre_aunque_haya_otro_en_el_ambiente():
    """Un recolector ya instalado trae la dirección del sitio en ENSO_CONTACT_URL: no llega a ninguna fuente."""
    lee = "from enso.fetch import Fetcher; print(Fetcher().client.headers['user-agent'])"
    r = subprocess.run([sys.executable, "-c", lee], cwd=ROOT, capture_output=True, text=True, check=True,
                       env={**os.environ, "ENSO_CONTACT_URL": "https://sitio.example/"})
    assert r.stdout.strip() == nombre.UA


@pytest.mark.parametrize("agente", nombre.AGENTES_ROBOTS)
def test_una_regla_de_robots_para_el_nombre_de_hoy_o_el_anterior_se_cumple(agente):
    texto = f"User-agent: *\nDisallow: /todos\n\nUser-agent: {agente}\nDisallow: /nosotros\nCrawl-delay: 7\n"
    robots = Robots(httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=texto))))
    assert robots.allowed("https://a.example/nosotros") is False
    assert robots.allowed("https://a.example/todos") is (agente == nombre.AGENTE)


@pytest.mark.parametrize("texto", [
    "User-agent: proyecto-datos-abiertos\nAllow: /publico/lista\nUser-agent: observatorio-enso-peru\nDisallow: /publico\n",
    "User-agent: proyecto-datos-abiertos\nDisallow: /publico\nUser-agent: observatorio-enso-peru\nAllow: /publico/lista\n",
    "User-agent: *\nDisallow: /publico\nUser-agent: observatorio-enso-peru\nAllow: /publico/lista\n",
])
def test_no_se_elude_el_rechazo_de_un_nombre_por_el_allow_del_otro(texto):
    robots = Robots(httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=texto))))
    assert robots.allowed("https://a.example/publico/lista") is False


def test_si_un_sitio_escribio_para_los_dos_nombres_se_cumplen_las_dos_reglas():
    nuevo, viejo = nombre.AGENTES_ROBOTS
    texto = f"User-agent: {nuevo}\nDisallow: /a\n\nUser-agent: {viejo}\nDisallow: /b\n"
    robots = Robots(httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=texto))))
    assert [robots.allowed(f"https://a.example/{x}") for x in "abc"] == [False, False, True]


# --- Flujos de n8n -----------------------------------------------------------------------------------------------------------

FLUJOS = sorted(p for p in (REPO / "n8n").rglob("enso-n8n-*.json") if "node_modules" not in p.parts and "fixtures" not in p.parts)
#: Pasos que no van a una fuente, y a dónde van. Los de GitHub se reconocen por su credencial.
NO_ES_FUENTE_PASO = {
    ("enso-n8n-boletin.json", "Leer suscripciones"): "nuestro sitio, con su secreto",
    ("enso-n8n-extractor.json", "Preguntar al modelo"): "el modelo de quien opera el n8n, con su credencial",
    ("enso-n8n-tormentas-respaldo.json", "Mirar el sitio"): "nuestro sitio",
    ("enso-n8n-tormentas-respaldo.json", "Calcular y enviar si hace falta"): "el programa de tormentas del proyecto",
}


def _cabecera(p: dict) -> str:
    return next((h["value"] for h in (p.get("headerParameters") or {}).get("parameters", []) if h["name"].lower() == "user-agent"), "")


def _nombre_del_paso(flujo: dict, p: dict) -> str:
    """El nombre con que sale el paso. Si lo toma de «Configuración», lo que ese nodo dice."""
    dicho = _cabecera(p)
    campo = re.fullmatch(r"=\{\{ \$\('Configuración'\)\.first\(\)\.json\.(\w+) \}\}", dicho)
    if not campo:
        return dicho
    pares = [a for n in flujo["nodes"] if n["name"] == "Configuración" for a in n["parameters"]["assignments"]["assignments"]]
    return next((a["value"] for a in pares if a["name"] == campo[1]), "")


def _pasos(tipo: str) -> list[tuple[str, dict, dict]]:
    return [(p.name, flujo, n) for p in FLUJOS for flujo in [json.loads(p.read_text(encoding="utf-8"))] for n in flujo["nodes"] if n["type"].endswith(tipo)]


def test_los_flujos_de_n8n_piden_con_el_mismo_nombre():
    pasos = [(f, n["name"], _nombre_del_paso(flujo, n["parameters"])) for f, flujo, n in _pasos(".httpRequest")
             if n["parameters"].get("nodeCredentialType") != "githubApi"]
    assert len(pasos) >= 16, pasos  # si deja de encontrarlos, no probaría nada
    otros = {(f, paso): dicho for f, paso, dicho in pasos if dicho != nombre.UA}
    assert set(otros) == set(NO_ES_FUENTE_PASO), otros


def test_el_codigo_de_los_flujos_que_pide_por_su_cuenta_dice_el_nombre():
    """``helpers.httpRequest`` no pasa por un nodo HTTP: lleva la cabecera en el código, tomada de «Configuración»."""
    nodos = [(f, flujo, n["name"], n["parameters"].get("jsCode", "")) for f, flujo, n in _pasos(".code")]
    piden = [(f, flujo, nodo, js) for f, flujo, nodo, js in nodos if "helpers.httpRequest(" in js]
    assert piden
    for f, flujo, nodo, js in piden:
        assert js.count("helpers.httpRequest(") == js.count("'User-Agent': cfg.agente"), (f, nodo)
        config = {"headerParameters": {"parameters": [{"name": "User-Agent", "value": "={{ $('Configuración').first().json.agente }}"}]}}
        assert _nombre_del_paso(flujo, config) == nombre.UA, (f, nodo)


def test_javascript_repite_el_nombre_de_python():
    modulo = (REPO / "n8n/nombre.mjs").read_text(encoding="utf-8")
    robots = (REPO / "n8n/lib/robots.js").read_text(encoding="utf-8")
    assert re.findall(r"export const NOMBRE = '([^']*)'", modulo) == [nombre.UA]
    lista = re.search(r"const ROBOTS_AGENTS = \[([^\]]*)\]", robots)
    assert tuple(re.findall(r"'([^']+)'", lista[1])) == nombre.AGENTES_ROBOTS
