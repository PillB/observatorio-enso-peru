"""El instalador de las lecturas del Tablero (``nube/tablero/instala.sh``) contra el Google de mentira de ``test_tormentas_instala_nube.py``.

Lo que comparte con el de las tormentas (``nube/comun.sh``: esperar a Google, el aviso, el tope, la memoria) se prueba allá. Aquí, lo suyo: la clave
que hace y muestra una vez, el ensayo que decide si se enciende el reloj, y que lo que pide quepa en lo gratis."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("fcntl")

from tests import test_tormentas_instala_nube as comun  # noqa: E402
from tests.test_tormentas_instala_nube import _corta, _en_segundos, _la, _que_hace  # noqa: E402
from tools import tablero_nube  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
GUION = RAIZ / "nube/tablero/instala.sh"
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="se corre en Cloud Shell, que es Linux")
DIRECCION = "https://tablero-abc-ue.a.run.app"
BIEN = {"severity": "INFO", "message": "bien: faltan 2 de 46", "segundos": 170, "faltan": ["MINEM, grifos: HTTP 403"], "alimentos": [], "sirve": True}
MAL = {**BIEN, "message": "no respondió nadie", "sirve": False}
#: El de las tormentas no tiene un servicio ni un ensayo: lo que falta, antes de lo que ya contesta.
SUYO = f'''
if orden.startswith("run services describe"): print("{DIRECCION}" if not os.environ.get("SIN_DIRECCION") else ""); sys.exit()
if orden == "auth print-identity-token": print("eyJ.pase"); sys.exit()
if Path(sys.argv[0]).name == "curl" and arg[-1].endswith("/ensayo"):
    assert Path(arg[arg.index("--config") + 1]).read_text() == 'header = "Authorization: Bearer eyJ.pase"\\n' and arg[-1] == "{DIRECCION}/ensayo"
    print(os.environ["ENSAYO"], end=""); sys.exit()
'''


@pytest.fixture
def nube(tmp_path, monkeypatch):
    marca = 'avisos = hechos.setdefault("avisos", {})\n'
    assert marca in comun.FALSO
    monkeypatch.setattr(comun, "FALSO", comun.FALSO.replace(marca, marca + SUYO))
    n = comun.Nube(tmp_path)
    corre = n.corre
    n.corre = lambda *a, **k: corre(*a, **{"guion": GUION, "clave": "", "ENSAYO": json.dumps(BIEN, ensure_ascii=False), **k})
    return n


def _mostrada(dijo: str) -> list[str]:
    return re.findall(r"\b[0-9a-f]{64}\b", dijo)


def test_la_primera_vez_hace_la_clave_y_la_muestra_una_sola_vez(nube):
    assert nube.instala().returncode == 0, nube.dijo
    clave = nube.hechos()["version"]
    assert _mostrada(nube.dijo) == [clave] and tablero_nube.SECRETO in nube.dijo and "Cloudflare" in nube.dijo
    ordenes = json.dumps(nube.ordenes())
    assert clave not in ordenes and "eyJ." not in nube.dijo + ordenes


def test_la_segunda_vez_actualiza_sin_hacer_otra_clave(nube):
    nube.instala()
    nube.ordenes()
    clave = nube.hechos()["version"]
    assert nube.corre().returncode == 0, nube.dijo
    assert _mostrada(nube.dijo) == [] and nube.hechos()["version"] == clave
    segunda = nube.ordenes()
    assert _que_hace(segunda, "create", "versions add") == [] and "gcloud scheduler jobs update http tablero" in map(_corta, segunda)


@pytest.mark.parametrize("opcion", [(), ("--clave",)])
def test_desde_otra_cuenta_de_google_no_crea_un_segundo_proyecto(nube, opcion):
    """Los dos enviarían con claves distintas, y cada uno gastaría lo suyo."""
    nube.instala()
    (nube.lugar / "hechos.json").write_text("{}")  # la otra cuenta no tiene nada
    nube.ordenes()
    assert nube.corre(*opcion).returncode == 1 and "no se creó nada" in nube.dijo and "--nuevo" in nube.dijo
    assert _que_hace(nube.ordenes(), "create", "versions add", "projects link", "services enable", "deploy") == [] and _mostrada(nube.dijo) == []


def test_la_guia_instala_un_commit_y_no_lo_ultimo():
    """El instalador corre con los permisos de quien lo pega: tiene que ser el que se revisó."""
    lineas = [x for x in (RAIZ / "docs/tablero/nube.md").read_text(encoding="utf-8").splitlines() if "git clone" in x]
    assert len(lineas) == 2 and all(x.startswith("c=COMMIT; ") and 'checkout -q "$c" && bash' in x for x in lineas)


def test_las_lineas_de_la_guia_no_borran_nada_y_una_sola_crea_el_proyecto(nube):
    guia = (RAIZ / "docs/tablero/nube.md").read_text(encoding="utf-8")
    primera, actualiza = [x for x in guia.splitlines() if "git clone" in x]
    assert "rm -rf" not in guia
    assert ["--nuevo" in x for x in (primera, actualiza)] == [True, False]
    assert _que_hace(comun._pega(nube, actualiza), "create") == [], nube.dijo
    assert len(_que_hace(comun._pega(nube, primera), "projects create")) == 1, nube.dijo
    assert _que_hace(comun._pega(nube, actualiza), "create") == [] and "Listo: lee cada 15 minutos" in nube.dijo, nube.dijo


def test_con_clave_hace_otra_y_la_muestra(nube):
    nube.instala()
    vieja = nube.hechos()["version"]
    assert nube.corre("--clave").returncode == 0
    assert _mostrada(nube.dijo) == [nube.hechos()["version"]] != [vieja]


@pytest.mark.parametrize("entorno, dice", [
    ({"ENSAYO": json.dumps(MAL, ensure_ascii=False)}, "no se pudo leer ni el Tablero ni Alimentos"), ({"ENSAYO": ""}, "el ensayo no contestó lo que se esperaba"),
    ({"ENSAYO": "<html>503</html>"}, "Contestó: <html>503</html>"), ({"FALLA": "print-identity-token"}, "no dio el pase"), ({"SIN_DIRECCION": "si"}, "en qué dirección")])
def test_si_el_ensayo_no_sirve_no_se_enciende_el_reloj_y_la_vez_siguiente_si_muestra_la_clave(nube, entorno, dice):
    assert nube.instala(**entorno).returncode == 1 and dice in nube.dijo and _mostrada(nube.dijo) == []
    assert _que_hace(nube.ordenes(), "jobs create", "jobs update") == []
    assert nube.corre().returncode == 0, nube.dijo
    assert _mostrada(nube.dijo) == [nube.hechos()["version"]], "si no, habría quedado una clave que nadie vio"


def test_dice_que_instituciones_no_atienden_a_google(nube):
    nube.instala()
    assert "no respondió: MINEM, grifos: HTTP 403" in nube.dijo and "bien: faltan 2 de 46" in nube.dijo


def test_la_lectura_y_el_reloj_se_piden_como_espera_el_programa(nube):
    nube.instala()
    ordenes, proyecto = nube.ordenes(), nube.hechos()["proyecto"]
    pide, reloj = _la(ordenes, "gcloud run deploy"), _la(ordenes, "gcloud scheduler jobs create")
    assert pide["--set-secrets"] == f"{tablero_nube.SECRETO}=clave-del-tablero:latest" and pide["--set-env-vars"].split(",")[0] == f"ENSO_CUBETA={proyecto}-memoria"
    assert reloj["--uri"] == f"{DIRECCION}/vuelta" and "/vuelta" in tablero_nube.Contesta.PEDIDOS and reloj["--oidc-token-audience"] == DIRECCION


def _commit() -> str:
    return subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


def test_corre_lo_que_se_instalo_y_dice_como_aprobar_otro(nube):
    nube.instala()
    suyas = dict(x.split("=") for x in _la(nube.ordenes(), "gcloud run deploy")["--set-env-vars"].split(","))
    assert suyas[tablero_nube.INSTALADO] == suyas[tablero_nube.APROBADO] == _commit() and tablero_nube.COMMIT.fullmatch(_commit())
    (linea,) = [x.strip() for x in nube.dijo.splitlines() if "services update" in x]
    guia = next(x for x in (RAIZ / "docs/tablero/nube.md").read_text(encoding="utf-8").splitlines() if x.startswith("gcloud run services update"))
    assert linea == guia.replace("PROYECTO", nube.hechos()["proyecto"], 1) and linea.endswith(f"{tablero_nube.APROBADO}=COMMIT")


def test_ninguna_cuenta_del_programa_puede_aprobar(nube):
    """Aprobar es cambiar el servicio. Las cuentas del programa solo leen la clave, usan el depósito y encienden la lectura."""
    nube.instala()
    roles = {x.removeprefix("--role=") for o in nube.ordenes() for x in o if x.startswith("--role=")}
    assert roles == {"roles/secretmanager.secretAccessor", "roles/storage.objectUser", "roles/run.invoker"}


def test_sin_saber_que_codigo_es_no_se_instala(nube):
    git = nube.lugar / "bin/git"
    git.write_text("#!/bin/sh\nexit 128\n")
    git.chmod(0o755)
    assert nube.instala().returncode == 1 and "no se sabe qué código es este" in nube.dijo and _que_hace(nube.ordenes(), "create", "deploy") == []


def test_nadie_mas_que_el_reloj_puede_encenderla(nube):
    nube.instala()
    ordenes, proyecto = nube.ordenes(), nube.hechos()["proyecto"]
    (la_orden,) = [o for o in ordenes if " ".join(o).startswith("gcloud run deploy")]
    assert "--no-allow-unauthenticated" in la_orden and "--cpu-throttling" in la_orden  # nadie más la enciende, y no se paga esperando
    (permiso,) = [o for o in ordenes if o[1:4] == ["run", "services", "add-iam-policy-binding"]]
    assert permiso[-2:] == [f"--member=serviceAccount:reloj-tablero@{proyecto}.iam.gserviceaccount.com", "--role=roles/run.invoker"]


@pytest.mark.parametrize("entorno", [{"FALLA": "budgets create"}, {"FALLA": "https://billingbudgets"}, {"MONEDA": "ARS"}])
def test_sin_aviso_o_sin_tope_no_se_enciende(nube, entorno):
    """El de las tormentas sigue sin ellos: lo que gasta es fijo. Aquí depende de cuánto tarden las fuentes."""
    assert nube.instala(**entorno).returncode == 1 and "sin ellos no se enciende" in nube.dijo
    ordenes = nube.ordenes()
    assert _que_hace(ordenes, "jobs create") == [] and not any(o[1:3] == ["run", "deploy"] for o in ordenes)


def test_el_tope_corta_cloud_run_y_no_solo_avisa(nube):
    nube.instala()
    tope = nube.hechos()["tope"]
    assert tope["spendCap"] == {"inputState": "CONFIGURED"} and tope["budgetFilter"]["services"] == ["services/152E-C115-5142"]
    assert tope["budgetFilter"]["projects"] == [f"projects/{nube.hechos()['proyecto']}"]


def test_no_se_mezcla_con_las_tormentas(nube):
    """Cada instalador busca su proyecto por la etiqueta: con la misma, uno desplegaría encima del otro."""
    nube.instala()
    (crea,) = [o for o in nube.ordenes() if o[1:3] == ["projects", "create"]]
    suya = next(x for x in crea if x.startswith("--labels=")).removeprefix("--labels=uso=")
    (otra,) = re.findall(r"^ETIQUETA=(\S+)", comun.GUION.read_text(), re.M)
    assert suya != otra and crea[3].startswith("enso-tablero-")
    minutos = [int(re.search(r"^CADA='(\d+)-59/15 ", g.read_text(), re.M)[1]) for g in (GUION, comun.GUION)]
    assert minutos[0] - minutos[1] == 10


#: Dólares por segundo de procesador y por GiB por segundo de un servicio que cobra por pedido, y lo gratis de cada mes: cloud.google.com/run/pricing,
#: diciembre de 2026.
CPU, GIB, GRATIS_CPU, GRATIS_GIB = 0.000024, 0.0000025, 180_000, 360_000


def test_lo_que_se_pide_cabe_en_lo_gratis_con_vueltas_de_hasta_cuatro_minutos(nube):
    """En GitHub la misma lectura tarda de 127 a 155 segundos."""
    nube.instala()
    ordenes = nube.ordenes()
    pide, reloj = _la(ordenes, "gcloud run deploy"), _la(ordenes, "gcloud scheduler jobs create")
    cpu, memoria = float(pide["--cpu"]), int(pide["--memory"].removesuffix("Mi")) / 1024
    vueltas = 31 * 24 * 4
    assert vueltas * 240 * cpu <= GRATIS_CPU and vueltas * 240 * memoria <= GRATIS_GIB
    assert (pide["--concurrency"], pide["--max-instances"], pide["--min-instances"], pide["--execution-environment"]) == ("1", "1", "0", "gen1")
    assert tablero_nube.TOPE_S < int(pide["--timeout"]) == _en_segundos(reloj["--attempt-deadline"]) < 900 and reloj["--max-retry-attempts"] == "0"
    # El tope, en dólares y a precio de lista: un mes normal no llega a la mitad, que es cuando Google escribe, y uno trabado se corta.
    def lista(segundos):
        return vueltas * segundos * (cpu * CPU + memoria * GIB)
    assert lista(155 + 30) < 5 and lista(tablero_nube.TOPE_S) > 10


@pytest.mark.parametrize("escribe, borra", [("BORRAR", True), ("si", False)])
def test_quitar_dice_que_se_pierde(nube, escribe, borra):
    nube.instala()
    nube.ordenes()
    assert nube.corre("--quitar", clave=escribe).returncode == (0 if borra else 1)
    assert bool(_que_hace(nube.ordenes(), "delete")) is borra


def test_estado_dice_lo_del_programa_y_lo_que_google_corto(nube):
    nube.instala()
    nube.ordenes()
    assert nube.corre("--estado").returncode == 0
    programa, google = [o for o in nube.ordenes() if o[1:3] == ["logging", "read"]]
    de_estas = "resource.type=cloud_run_revision AND resource.labels.service_name=tablero AND "
    assert programa[3] == de_estas + "(jsonPayload.message:*)" and google[3] == de_estas + "(severity>=WARNING AND NOT jsonPayload.message:*)"
