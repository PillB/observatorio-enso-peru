"""Lo que decide si una edición se publica y lo que corre después (``observatory.yml`` y ``despues-de-publicar.yml``).

Entre el 20 y el 28-12-2026, diez de 91 corridas de ``main`` no publicaron, todas por una prueba y ninguna por los datos.
Seis fueron la misma prueba de un botón de la consola: 25 horas sin avisos nuevos.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
import yaml

from test_geo_console import JS, _need_node
from test_sync_issues import FakeGitHub
from tools import aviso_pruebas as A

ROOT = Path(__file__).resolve().parents[2]
CORRIDA, REVISION = "https://github.com/o/r/actions/runs/7", "https://github.com/o/r/actions/runs/8"


def _flujo(nombre: str) -> dict:
    return yaml.safe_load((ROOT / ".github" / "workflows" / f"{nombre}.yml").read_text(encoding="utf-8"))


def test_la_corrida_y_su_incidencia_con_node():
    r = subprocess.run([_need_node(), "--test", "--test-reporter=tap", str(JS / "corrida.test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and re.search(r"# fail 0", r.stdout), r.stdout[-4000:] + r.stderr[-2000:]


# --- Qué frena una publicación -------------------------------------------------------------------------------------------

def _del_nucleo() -> set[str]:
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--collect-only", "-m", "nucleo", "-p", "no:cacheprovider"],
                       cwd=ROOT / "python", capture_output=True, text=True, timeout=120)
    return {re.sub(r"\[.*", "", x) for x in re.findall(r"^tests/(\S+::\S+)", r.stdout, re.M)}


def test_cada_prueba_que_frena_una_publicacion_esta_explicada():
    """Una prueba más en el núcleo es un motivo más para que un aviso nuevo no salga: se agrega con su porqué, en la tabla de
    docs/operaciones.md, o no se agrega."""
    doc = (ROOT / "docs" / "operaciones.md").read_text(encoding="utf-8")
    tabla = doc.split("### Qué puede frenar una publicación", 1)[1].split("\n### ", 1)[0]
    assert set(re.findall(r"`(test_\w+\.py::test_\w+)`", tabla)) == _del_nucleo()


#: Quién entra, qué datos salen y qué código de otra parte corre. Quitar una de aquí es una decisión de seguridad: la revisa SEC.
DE_ACCESO = {
    "test_alert_map.py::test_ab_api_with_node", "test_archive.py::test_news_day_page_escapes_feed_text",
    "test_boletin.py::test_csv_cells_never_start_a_formula", "test_boletin.py::test_email_escapes_hostile_text",
    "test_boletin.py::test_links_from_sources_are_http_only_and_dates_are_iso", "test_boletin.py::test_subscription_api_with_node",
    "test_boletin.py::test_the_share_page_escapes_hostile_text", "test_browser.py::test_no_inline_scripts_and_strict_csp",
    "test_datos_internos.py::test_no_hay_datos_internos_en_los_archivos_que_sigue_git",
    "test_doc_uploads.py::test_documents_page_is_private_and_reuses_the_console_session", "test_doc_uploads.py::test_upload_api_with_node",
    "test_geo_console.py::test_api_with_node", "test_news.py::test_history_is_append_only_and_csv_is_safe",
    "test_prepare_site.py::test_private_pages_are_not_indexed_cached_or_framed",
    "test_reports.py::test_llm_error_never_publishes_the_secret_webhook_url", "test_tablero_consola.py::test_api_con_node",
    "test_tablero_consola.py::test_las_contrasenas_no_se_escriben_en_el_repositorio", "test_uso.py::test_usage_api_with_node"}


def test_las_pruebas_de_acceso_siguen_frenando_una_publicacion():
    """Quitarle la marca y su fila a la de la consola dejaba pasar todas las demás pruebas."""
    assert DE_ACCESO - _del_nucleo() == set()


def _pytest_de(flujo: dict, trabajo: str) -> list[str]:
    return [s["run"] for s in flujo["jobs"][trabajo]["steps"] if re.search(r"pytest|browser-checks\.sh", s.get("run", ""))]


def test_antes_de_publicar_solo_corre_el_nucleo_y_despues_todo():
    """La orden entera, a mano: un `-k` o un `--ignore` de más dejaría de mirar algo sin que nadie lo note."""
    pytest_, navegador = "python -m pytest -q -n auto --dist worksteal", "scripts/ci/browser-checks.sh"
    assert _pytest_de(_flujo("observatory"), "build") == [
        f'{pytest_} -m "nucleo and not browser"',
        f'{navegador} -m "nucleo and browser" --site-dir=../public']
    sitio = _flujo("pruebas-del-sitio")
    assert _flujo("despues-de-publicar")["jobs"]["pruebas"]["uses"] == "./.github/workflows/pruebas-del-sitio.yml"
    assert _pytest_de(sitio, "unitarias") == [f'{pytest_} -m "not browser and not proceso" --junitxml=test-results/unitarias.xml']
    assert _pytest_de(sitio, "navegador") == [
        f'{navegador} -m browser --site-dir=../public --parte=${{{{ matrix.parte }}}}/3 '
        '--junitxml=test-results/navegador-${{ matrix.parte }}.xml -k "not webkit and not firefox"']


def _con(trabajos: dict, accion: str, campo: str) -> list:
    """Lo que cada paso que usa esa acción pone en un campo."""
    return [s["with"].get(campo) for j in trabajos.values() for s in j.get("steps", []) if s.get("uses", "").startswith(accion)]


def test_corren_las_tres_partes_y_el_aviso_espera_el_informe_de_cada_una():
    """Una parte que nadie corre, o cuyo informe nadie espera, dejaría de mirar un tercio de las pantallas en silencio."""
    trabajos = _flujo("pruebas-del-sitio")["jobs"]
    partes = trabajos["navegador"]["strategy"]
    assert (partes["matrix"], partes["fail-fast"]) == ({"parte": list(range(1, A.PARTES + 1))}, False)
    assert set(A.INFORMES) == {"unitarias.xml"} | {f"navegador-{n}.xml" for n in partes["matrix"]["parte"]}
    assert _con(trabajos, "actions/upload-artifact@", "name") == ["pruebas-tras-publicar-unitarias", "pruebas-tras-publicar-navegador-${{ matrix.parte }}"]
    aviso = {"aviso": _flujo("despues-de-publicar")["jobs"]["aviso"]}
    assert [_con(aviso, "actions/download-artifact@", c) for c in ("pattern", "merge-multiple", "path")] == [["pruebas-tras-publicar-*"], [True], ["resultados"]]


def test_nada_mas_ocupa_el_grupo_de_publicacion():
    """El 25-12-2026, el trabajo de incidencias esperó una máquina de GitHub y la publicación siguiente, con él: en main la
    corrida lleva solo lo que publica y su archivo."""
    trabajos = _flujo("observatory")["jobs"]
    en_main = {n for n, j in trabajos.items() if "github.ref != 'refs/heads/main'" not in j.get("if", "")}
    assert en_main == {"build", "deploy", "archive", "keepalive"}
    grupos = {n: j.get("concurrency", {}).get("group") for n, j in _flujo("despues-de-publicar")["jobs"].items()}
    assert "enso-production-publication" not in str(grupos) and grupos["incidencias"] != grupos["pruebas"]


def test_las_pruebas_corren_sin_secretos_ni_permiso_de_escritura():
    """Instalan y corren código de terceros en un flujo que tiene los permisos de main."""
    trabajos = _flujo("despues-de-publicar")["jobs"]
    pruebas = trabajos["pruebas"]
    sitio = _flujo("pruebas-del-sitio")
    assert set(pruebas["permissions"].values()) == set(sitio["permissions"].values()) == {"read"}
    assert "secrets" not in yaml.safe_dump([pruebas, sitio]) and "permissions" not in yaml.safe_dump(sitio["jobs"])
    # Ningún trabajo deja su token en el disco mientras instala paquetes.
    copias = _con({**trabajos, **sitio["jobs"]}, "actions/checkout@", "persist-credentials")
    assert copias == [False] * (len(trabajos) - 1 + len(sitio["jobs"]))


def test_una_corrida_reemplazada_no_le_quita_el_turno_a_otra():
    trabajos = _flujo("despues-de-publicar")["jobs"]
    assert "concurrency" not in trabajos["corrida"]
    assert (trabajos["incidencias"]["needs"], trabajos["incidencias"]["if"]) == ("corrida", "needs.corrida.outputs.empezo == 'si'")
    assert (trabajos["pruebas"]["needs"], trabajos["pruebas"]["if"]) == ("corrida", "needs.corrida.outputs.deploy == 'success'")
    assert [trabajos[n]["concurrency"]["cancel-in-progress"] for n in ("incidencias", "pruebas")] == [False, False]


def test_una_suite_colgada_es_una_falla_de_su_paso():
    """Se avisa; la cancelación del trabajo, no."""
    for trabajo in _flujo("pruebas-del-sitio")["jobs"].values():
        limites = [s["timeout-minutes"] for s in trabajo["steps"] if "timeout-minutes" in s]
        assert len(limites) == 1 and sum(limites) + 10 <= trabajo["timeout-minutes"]


def _pasos(flujo: str, trabajo: str) -> dict[str, dict]:
    return {s.get("name") or s.get("with", {}).get("name"): s for s in _flujo(flujo)["jobs"][trabajo]["steps"]}


def test_una_corrida_que_llega_tarde_no_escribe_y_si_no_se_sabe_se_escribe():
    pasos = _pasos("despues-de-publicar", "incidencias")
    assert pasos["Check that no newer run has finished"]["id"] == "turno" and pasos["Check that no newer run has finished"]["continue-on-error"]
    # «!= 'no'»: con el paso caído, la salida está vacía y la falla se cuenta igual.
    assert [pasos[n]["if"] for n in ("Sync incidents with issues", "Open or close the run-failure issue")] == [
        "steps.turno.outputs.vale != 'no'", "always() && steps.turno.outputs.vale != 'no'"]


def test_en_github_pages_no_poder_guardar_la_copia_para_las_pruebas_no_frena_la_publicacion():
    """En Cloudflare esa copia es lo que se despliega: sin ella no hay publicación, y la corrida tiene que fallar."""
    assert _pasos("observatory", "build")["site"]["continue-on-error"] == "${{ env.DEPLOY_TARGET != 'cloudflare' }}"
    assert _pasos("observatory", "deploy")["site"]["if"] == "env.DEPLOY_TARGET == 'cloudflare'"


# --- El issue de las pruebas que fallan ------------------------------------------------------------------------------------

def _informe(carpeta: Path, nombre: str, casos: str) -> None:
    (carpeta / nombre).write_text(f'<testsuites><testsuite name="pytest">{casos}</testsuite></testsuites>', encoding="utf-8")


def _pasan(carpeta: Path, *partes: int) -> None:
    for n in partes:
        _informe(carpeta, f"navegador-{n}.xml", '<testcase classname="t" name="bien"/>')


def test_lee_las_pruebas_que_fallaron_de_los_informes(tmp_path):
    _pasan(tmp_path, 1, 3)
    _informe(tmp_path, "unitarias.xml", '<testcase classname="tests.test_a" name="test_bien"/><testcase classname="tests.test_a" name="test_salta"><skipped/></testcase>'
                                        '<testcase classname="tests.test_a" name="test_mal[x-1]"><failure message="m">t</failure></testcase>')
    _informe(tmp_path, "navegador-2.xml", '<testcase classname="tests.test_b" name="test_roto"><error message="m">t</error></testcase>')
    assert A.fallas(tmp_path, "failure") == ["test_a::test_mal[x-1]", "test_b::test_roto"]


def test_una_suite_cortada_no_se_calla_aunque_la_otra_diga_que_fallo(tmp_path):
    _pasan(tmp_path, 1, 2)
    _informe(tmp_path, "unitarias.xml", '<testcase classname="t" name="a"><failure message="m">t</failure></testcase>')
    una, cortada = A.fallas(tmp_path, "failure")
    assert una == "t::a" and "navegador, parte 3 de 3" in cortada and "unitarias" not in cortada and "parte 1" not in cortada
    (tmp_path / "navegador-3.xml").write_text("<testsuites><testsuite", encoding="utf-8")  # el disco se llenó a la mitad
    assert A.fallas(tmp_path, "failure") == [una, cortada]
    assert A.fallas(tmp_path, "success") == [una]


def test_el_nombre_de_una_prueba_no_escribe_en_el_issue(tmp_path):
    """El informe lo escribe un trabajo que corre código de terceros."""
    hostil = "x`&#10;@alguien [ver](https://ejemplo.pe)&#10;&lt;!-- enso-fp:run-failed --&gt;" + "y" * 500
    _informe(tmp_path, "unitarias.xml", f'<testcase classname="t" name="{hostil}"><failure message="m">t</failure></testcase>')
    malas = A.fallas(tmp_path, "failure")[:1]
    renglon = next(r for r in A.cuerpo(malas, CORRIDA, REVISION).splitlines() if "@alguien" in r)
    assert re.fullmatch(r"- `[^`]{1,200}`", renglon) and "<!-- enso-fp:run-failed" not in A.cuerpo(malas, CORRIDA, REVISION)


def _con_otro_issue():
    return FakeGitHub([{"number": 5, "title": "otro", "body": "x <!-- enso-fp:abc -->", "state": "open"}])


def test_el_issue_dice_que_prueba_falla_y_que_el_sitio_esta_al_dia():
    gh = _con_otro_issue()
    assert A.avisa(gh, ["test_b::uno"], CORRIDA, REVISION) == "abierto"
    cuerpo = gh.issues[6]["body"]
    assert gh.issues[6]["labels"] == ["incidente-datos"]
    assert [t for t in (CORRIDA, REVISION, "`test_b::uno`", "1 prueba falla ", "El sitio está al día") if t not in cuerpo] == []


def test_el_issue_se_abre_una_vez_se_comenta_si_cambia_y_se_cierra_solo():
    gh, pasos = _con_otro_issue(), []
    for malas in ([], ["test_b::uno"], ["test_b::uno"], ["test_b::uno", "test_c::dos"], [], []):
        gh.calls.clear()
        pasos.append((A.avisa(gh, malas, CORRIDA, REVISION), gh.writes(6)))
    # La misma lista que ayer no se comenta; la que cambia, sí. Al cerrarse, dice por qué.
    assert pasos == [("nada", []), ("abierto", []), ("actualizado", ["PATCH"]), ("actualizado", ["PATCH", "POST"]),
                     ("cerrado", ["POST", "PATCH"]), ("nada", [])]
    assert (gh.issues[6]["state"], gh.issues[5]["state"]) == ("closed", "open")


def test_una_lista_larga_se_corta_y_dice_cuantas_faltan():
    malas = [f"test_x::n{i:03d}" for i in range(A.MUESTRA + 3)]
    cuerpo = A.cuerpo(malas, CORRIDA, REVISION)
    assert cuerpo.count("- `test_x::") == A.MUESTRA and "- y 3 más" in cuerpo and f"{len(malas)} pruebas fallan" in cuerpo


@pytest.mark.parametrize("paso, informe, esperado", [
    ("success", '<testcase classname="t" name="a"/>', "nada"),
    ("failure", None, "abierto"),  # la máquina se cayó o la suite se cortó: sin lista, pero se dice
    ("failure", '<testcase classname="t" name="a"/>', "abierto"),  # las unitarias pasaron y las de navegador no arrancaron
], ids=["todo-bien", "sin-informes", "se-corto"])
def test_una_suite_que_no_termino_no_pasa_por_buena(tmp_path, monkeypatch, capsys, paso, informe, esperado):
    gh = FakeGitHub([])
    gh.ensure_label = lambda: None
    monkeypatch.setenv("GITHUB_TOKEN", "x")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setattr(A, "GitHub", lambda repo, token: gh)
    if informe:
        _informe(tmp_path, "unitarias.xml", informe)
    assert A.main(["--resultados", str(tmp_path), "--paso", paso, "--corrida", CORRIDA, "--revision", REVISION]) == 0
    assert capsys.readouterr().out.startswith(esperado)
    assert ("parte 3 de 3: su lista falta" in str(gh.issues)) == (paso == "failure")


class _ConCorridas(FakeGitHub):
    """Las corridas del flujo, por número, con cómo terminó su suite. GitHub no lista «aviso» hasta que la suite termina."""

    def __init__(self, corridas: dict[int, str | None], caida: bool = False):
        super().__init__([])
        self.corridas, self.caida = corridas, caida

    def ensure_label(self) -> None:
        pass

    def req(self, method, path, **kw):
        if not path.startswith("/actions/"):
            return super().req(method, path, **kw)
        if self.caida:
            raise httpx.ConnectError("sin red")
        if path.endswith("/runs"):
            return {"workflow_runs": [{"id": 900 + n, "run_number": n} for n in sorted(self.corridas, reverse=True)]}
        n = int(path.split("/")[3]) - 900
        suite = self.corridas[n]
        aviso = {None: [], "success": [None], "failure": ["success"]}.get(suite, ["skipped"])
        return {"jobs": [{"name": "corrida", "conclusion": "success"}, {"name": "pruebas / navegador (1)", "conclusion": suite},
                         *({"name": "aviso", "conclusion": a} for a in aviso)]}


@pytest.mark.parametrize("corridas, caida, abre", [
    ({41: "failure", 42: "failure"}, False, True),  # es la más nueva
    ({42: "failure", 43: "success"}, False, False),  # otra ya terminó bien: abriría una falla corregida
    ({42: "failure", 43: "failure"}, False, False),
    ({42: "failure", 43: None, 44: "cancelled", 45: "skipped"}, False, True),  # ninguna de las otras contó nada todavía
    ({42: "failure", 43: "success"}, True, True),  # no se pudo saber: se cuenta
], ids=["la-ultima", "otra-paso", "otra-fallo", "otras-sin-terminar", "sin-saber"])
def test_el_resultado_que_llega_despues_del_de_otra_publicacion_no_lo_pisa(tmp_path, monkeypatch, corridas, caida, abre):
    gh = _ConCorridas(corridas, caida)
    monkeypatch.setenv("GITHUB_TOKEN", "x")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setattr(A, "GitHub", lambda repo, token: gh)
    assert A.main(["--resultados", str(tmp_path), "--paso", "failure", "--corrida", CORRIDA, "--revision", REVISION, "--numero", "42"]) == 0
    assert bool(gh.issues) == abre


def test_el_aviso_puede_leer_las_corridas_y_dice_cual_es_la_suya():
    aviso = _flujo("despues-de-publicar")["jobs"]["aviso"]
    assert aviso["permissions"]["actions"] == "read"
    assert '--numero "$GITHUB_RUN_NUMBER"' in aviso["steps"][-1]["run"]


#: Una orden de un paso que sale a la red a buscar algo.
SALE_A_LA_RED = re.compile(r"\bgit\b[^\n]*\b(fetch|ls-remote|clone|pull)\b|\bgh api\b|\btrae-rama\.sh\b|\bcurl\b|\bwget\b")


def _puede_colgarse(paso: dict) -> bool:
    """Sin plazo de 5 minutos o menos, o sin que la publicación siga si no llega."""
    return not (paso.get("timeout-minutes") and paso["timeout-minutes"] <= 5 and paso.get("continue-on-error"))


def test_ningun_paso_que_baja_una_copia_puede_quedarse_con_la_publicacion():
    """El 28-12-2026, «Fetch the Peru relay copies» se quedó 29 minutos esperando a git, sin límite: la edición no salió hasta
    que alguien canceló la corrida. Cada paso que sale a la red por una copia tiene su plazo y la publicación sigue sin ella."""
    trabajo = _flujo("observatory")["jobs"]["build"]
    salen = {s.get("name"): s for s in trabajo["steps"] if SALE_A_LA_RED.search(s.get("run", ""))}
    assert {"Fetch the Peru relay copies", "Fetch the n8n relay copies", "Fetch the manually uploaded documents", "Fetch the dengue lists",
            "News history backup"} <= set(salen), sorted(salen)
    sin_plazo = [n for n, s in salen.items() if _puede_colgarse(s)]
    assert not sin_plazo, sin_plazo
    # Aun con todos colgados a la vez queda tiempo para armar y revisar la edición (lo que tarda de sobra: 20 minutos).
    assert sum(s["timeout-minutes"] for s in salen.values()) + 20 <= trabajo["timeout-minutes"]
