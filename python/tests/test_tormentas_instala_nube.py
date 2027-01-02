"""El instalador de Google Cloud (``nube/tormentas/instala.sh``) contra un ``gcloud`` de mentira que recuerda lo que se creó.

Lo que no se puede probar aquí es Google. Sí que cada orden se da una sola vez y en su lugar, que la clave no queda a la vista, y que con lo
que se pide no se pasa de lo gratis: esos límites son los de sus páginas (docs/tormentas.md, «En Google Cloud»)."""

from __future__ import annotations

import contextlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

fcntl = pytest.importorskip("fcntl")
import termios  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
GUION = RAIZ / "nube" / "tormentas" / "instala.sh"
CLAVE = "0123456789abcdef" * 4
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="se corre en Cloud Shell, que es Linux")

#: Contesta como ``gcloud``, ``docker`` y ``curl``: lo que no se creó no existe, y crear dos veces lo mismo falla. Los avisos de gasto son de la cuenta
#: que paga y no del proyecto: siguen ahí después de borrarlo. Los nombres cumplen las reglas de Google: sin eso pasó una cuenta de cinco letras.
FALSO = r'''#!/usr/bin/env python3
import json, os, re, sys
from pathlib import Path
lugar, arg = Path(os.environ["LUGAR"]), sys.argv[1:]
hechos = json.loads((lugar / "hechos.json").read_text()) if (lugar / "hechos.json").exists() else {}
entrada = sys.stdin.read() if "--data-file=-" in arg or "@-" in arg else ""
if any(os.environ.get(k) != "1" for k in ("CLOUDSDK_CORE_DISABLE_PROMPTS", "BUILDX_NO_DEFAULT_ATTESTATIONS")): sys.exit("falta lo que se exporta al empezar")
with (lugar / "ordenes.jsonl").open("a") as f:
    f.write(json.dumps([Path(sys.argv[0]).name, *arg]) + "\n")
orden = " ".join(re.sub("@.*", "", a) for a in arg if not a.startswith("-"))  # una cuenta se crea por su nombre y se busca por su correo
def falla(por): sys.exit(por)
def opcion(cual): return next((a.split("=", 1)[1] for a in arg if a.startswith(cual + "=")), "")
def crea(que):
    if que in hechos: falla(f"{que} ya existe")
    hechos[que] = entrada or 1
def esta(que): return que in hechos or falla(f"{que} no existe")
def lista(que): print(hechos.get(que, ""), end="")
regla = {"projects create": "[a-z][-a-z0-9]{4,28}[a-z0-9]", "iam service-accounts create": "[a-z][-a-z0-9]{4,28}[a-z0-9]", "secrets create": r"[-\w]{1,255}",
         "storage buckets create": "gs://[a-z0-9][-a-z0-9]{1,61}[a-z0-9]", "artifacts repositories create": "[a-z][-a-z0-9]{0,61}[a-z0-9]"}
que, _, nombre = orden.rpartition(" ")
if que in regla and not re.fullmatch(regla[que], nombre): falla(f"INVALID_ARGUMENT: el nombre {nombre} no vale")
tropieza = os.environ.get("TROPIEZA", "")
if tropieza and re.search(tropieza, orden) and not (lugar / "tropezo").exists():
    (lugar / "tropezo").write_text("")
    falla("todavía no existe")
if os.environ.get("FALLA") and re.search(os.environ["FALLA"], orden): falla("permiso denegado")
avisos = hechos.setdefault("avisos", {})
if orden == "billing accounts list": print(os.environ.get("CUENTAS", "0AAAAA-BBBBBB-CCCCCC"))
elif orden.startswith("billing accounts describe"): print(os.environ.get("MONEDA", "PEN"))
elif orden == "projects list": lista("proyecto" if not os.environ.get("LISTA_ATRASADA") else "")
elif orden.startswith("projects describe"): print("ACTIVE" if hechos.get("proyecto") == arg[2] else "DELETE_REQUESTED")
elif orden.startswith("projects create"): crea("proyecto"); hechos["proyecto"] = arg[2]
elif orden.startswith("projects delete"): hechos = {"avisos": avisos}
elif orden == "billing budgets list": print(avisos.get(opcion("--filter").removeprefix("displayName=").strip("'"), ""))
elif orden == "billing budgets create": avisos[opcion("--display-name")] = "aviso"
elif orden == "auth print-access-token": print("ya29.pase")
elif Path(sys.argv[0]).name == "curl":
    pedido = json.loads(entrada)
    avisos[pedido["displayName"]] = "tope"
    hechos["tope"] = {**pedido, "conPase": Path(arg[arg.index("--config") + 1]).read_text() == 'header = "Authorization: Bearer ya29.pase"\n'}
elif orden == "logging read" or orden.startswith("logging read"): print("28/12 10:18\tINFO\tenviada la imagen")
elif orden == f"secrets versions access latest": esta("version")
elif orden.startswith("secrets versions add"): hechos["version"] = entrada
elif orden.startswith("scheduler jobs update"): esta("reloj")
elif orden.startswith("scheduler jobs create"): crea("reloj")
elif orden.startswith("scheduler jobs describe"): esta("reloj")
elif " describe " in orden: esta(orden.replace(" describe ", " "))
elif " create " in orden: crea(orden.replace(" create ", " "))
(lugar / "hechos.json").write_text(json.dumps(hechos))
'''


class Nube:
    def __init__(self, lugar: Path):
        self.lugar = lugar
        (lugar / "bin").mkdir()
        for nombre in ("gcloud", "docker", "curl"):
            (lugar / "bin" / nombre).write_text(FALSO)
            (lugar / "bin" / nombre).chmod(0o755)

    def corre(self, *opciones: str, clave: str = CLAVE, guion: Path = GUION, **entorno: str) -> subprocess.CompletedProcess:
        antes = {k: v for k, v in os.environ.items() if not k.startswith(("CLOUDSDK_", "ENSO_"))}
        r = subprocess.run(["bash", str(guion), *opciones], input=clave + "\n", capture_output=True, text=True, timeout=120,
                           env={**antes, "PATH": f"{self.lugar / 'bin'}:{os.environ['PATH']}", "LUGAR": str(self.lugar), "HOME": str(self.lugar),
                                "ENSO_PAUSA": "0", **entorno})
        self.dijo = r.stdout + r.stderr
        return r

    def instala(self, **k) -> subprocess.CompletedProcess:
        """La primera vez, que es la única en que se crea el proyecto."""
        return self.corre("--nuevo", **k)

    def hechos(self) -> dict:
        return json.loads((self.lugar / "hechos.json").read_text())

    def ordenes(self) -> list[list[str]]:
        ruta = self.lugar / "ordenes.jsonl"
        hechas = [json.loads(x) for x in ruta.read_text().splitlines()] if ruta.exists() else []
        ruta.unlink(missing_ok=True)
        return hechas


@pytest.fixture
def nube(tmp_path) -> Nube:
    return Nube(tmp_path)


def _corta(orden: list[str]) -> str:
    return " ".join(x for x in orden if not x.startswith("-"))


def _que_hace(ordenes: list[list[str]], *verbos: str) -> list[str]:
    return [c for c in map(_corta, ordenes) if any(f" {v}" in c for v in verbos)]


def _la(ordenes: list[list[str]], empieza: str) -> dict[str, str]:
    """Las opciones de la única orden que empieza así."""
    (una,) = [o for o in ordenes if " ".join(o).startswith(empieza)]
    return dict(x.split("=", 1) for x in una if x.startswith("--") and "=" in x)


def _pedidos(ordenes: list[list[str]]) -> list[list[str]]:
    return [o for o in ordenes if o[0] == "curl"]


def test_la_segunda_vez_no_crea_nada_otra_vez(nube):
    assert nube.instala().returncode == 0, nube.dijo
    primera = nube.ordenes()
    assert len(_que_hace(primera, "create")) == 8  # proyecto, aviso de gasto, dos cuentas, memoria, clave, programa y reloj
    assert len(_pedidos(primera)) == 1  # el tope
    assert nube.corre(clave="").returncode == 0, nube.dijo  # y tampoco vuelve a pedir la clave
    segunda = nube.ordenes()
    assert _que_hace(segunda, "create", "versions add") == _pedidos(segunda) == []
    assert _que_hace(segunda, "jobs update http", "jobs deploy") == [
        "gcloud run jobs deploy tormentas", "gcloud scheduler jobs update http tormentas"]


def test_la_clave_no_se_ve_en_ninguna_orden_ni_en_la_pantalla(nube):
    assert nube.instala().returncode == 0, nube.dijo
    dadas = (nube.lugar / "ordenes.jsonl").read_text()
    assert CLAVE not in nube.dijo + dadas and "ya29." not in nube.dijo + dadas
    assert nube.hechos()["version"] == CLAVE  # sin el salto de línea del final


@pytest.mark.parametrize("mala", ["", "una clave", CLAVE[:-1], CLAVE + "0", "tormentas_equipo.py --clave"])
def test_lo_que_no_es_la_clave_no_se_guarda_y_se_dice(nube, mala):
    assert nube.instala(clave=mala).returncode == 1 and "eso no es la clave" in nube.dijo
    assert _que_hace(nube.ordenes(), "versions add", "deploy", "jobs create") == []


def test_con_clave_se_cambia_la_que_habia(nube):
    nube.instala()
    nube.ordenes()
    assert nube.corre("--clave", clave="f" * 64).returncode == 0
    assert nube.hechos()["version"] == "f" * 64


def _en_segundos(cuanto: str) -> int:
    return int(cuanto[:-1]) * {"m": 60, "s": 1}[cuanto[-1]]


def test_lo_que_se_pide_cabe_en_lo_gratis_y_nunca_hay_dos_vueltas_a_la_vez(nube):
    """Google cobra cada vuelta por un minuto como mínimo, y las de aquí tardan unos 10 segundos."""
    nube.instala()
    ordenes = nube.ordenes()
    calculo, reloj = _la(ordenes, "gcloud run jobs deploy"), _la(ordenes, "gcloud scheduler jobs create")
    minutos = re.fullmatch(r"(\d+)-59/(\d+) \* \* \* \*", reloj["--schedule"])
    cada_s = int(minutos[2]) * 60
    vueltas = 31 * 86_400 // cada_s
    cpu, memoria = float(calculo["--cpu"]), int(calculo["--memory"].removesuffix("Gi"))
    assert vueltas * 60 * cpu <= 0.8 * 240_000 and vueltas * 60 * memoria <= 0.8 * 450_000  # segundos de procesador y GiB por segundo
    assert vueltas + 31 <= 0.8 * 5_000  # escrituras: una por vuelta y una copia al día
    assert calculo["--max-retries"] == "0" and _en_segundos(calculo["--task-timeout"]) + 120 <= cada_s
    from tools import tormentas_nube
    assert tormentas_nube.TRABADA_S < _en_segundos(calculo["--task-timeout"])


def test_la_memoria_es_privada_y_no_deja_papelera(nube):
    nube.instala()
    (cubeta,) = [o for o in nube.ordenes() if _corta(o).startswith("gcloud storage buckets create")]
    assert {"--uniform-bucket-level-access", "--public-access-prevention", "--soft-delete-duration=0", "--location=us-east1"} <= set(cubeta)


def test_cada_permiso_es_sobre_una_sola_cosa_y_para_quien_lo_necesita(nube):
    nube.instala()
    ordenes = nube.ordenes()
    proyecto = nube.hechos()["proyecto"]
    dados = {_corta(o).removeprefix("gcloud "): o[-2:] for o in ordenes if any("add-iam-policy-binding" in x for x in o)}

    def de(quien, que):
        return [f"--member=serviceAccount:{quien}@{proyecto}.iam.gserviceaccount.com", f"--role=roles/{que}"]
    assert dados == {
        f"storage buckets add-iam-policy-binding gs://{proyecto}-memoria": de("calcula", "storage.objectUser"),
        "secrets add-iam-policy-binding clave-del-tablero": de("calcula", "secretmanager.secretAccessor"),
        "run jobs add-iam-policy-binding tormentas": de("reloj-tormentas", "run.invoker")}


def test_el_calculo_recibe_su_memoria_y_su_clave(nube):
    """Los nombres son los que lee ``tormentas_nube.py``: con uno distinto no guardaría o no enviaría nada."""
    from tools import tormentas_equipo
    nube.instala()
    ordenes = nube.ordenes()
    proyecto, calculo = nube.hechos()["proyecto"], _la(ordenes, "gcloud run jobs deploy")
    assert calculo["--set-env-vars"] == f"ENSO_CUBETA={proyecto}-memoria" and f"gcloud storage buckets create gs://{proyecto}-memoria" in map(_corta, ordenes)
    assert calculo["--set-secrets"] == f"{tormentas_equipo.SECRETO}=clave-del-tablero:latest" and calculo["--service-account"].startswith("calcula@")
    assert calculo["--image"] in [o[-1] for o in ordenes if o[:2] == ["docker", "push"]]


def test_el_reloj_enciende_ese_calculo_y_no_puede_nada_mas(nube):
    nube.instala()
    proyecto, reloj = nube.hechos()["proyecto"], _la(nube.ordenes(), "gcloud scheduler jobs create")
    assert reloj["--uri"] == f"https://run.googleapis.com/v2/projects/{proyecto}/locations/us-east1/jobs/tormentas:run"
    assert reloj["--oauth-service-account-email"].startswith("reloj-tormentas@") and reloj["--http-method"] == "POST"


def test_se_activa_cada_servicio_que_se_usa(nube):
    nube.instala()
    (activa,) = [o for o in nube.ordenes() if o[1:3] == ["services", "enable"]]
    assert {x.removesuffix(".googleapis.com") for x in activa[3:]} == {
        "run", "cloudscheduler", "secretmanager", "artifactregistry", "storage", "iam", "logging", "billingbudgets", "cloudbilling"}


def test_los_programas_viejos_se_borran_y_quedan_dos(nube):
    nube.instala()
    (limpia,) = [o for o in nube.ordenes() if "set-cleanup-policies" in o]
    assert "--no-dry-run" in limpia and "--dry-run" not in limpia
    reglas = {x["action"]["type"]: x for x in json.loads((RAIZ / "nube" / "tormentas" / "limpieza.json").read_text())}
    assert reglas["Keep"]["mostRecentVersions"] == {"keepCount": 2} and reglas["Delete"]["condition"]["olderThan"] == "1d"


def test_lo_guardado_y_su_paquete_caben_en_la_memoria_de_la_maquina(nube):
    """En Cloud Run lo que se escribe en el disco ocupa memoria: la carpeta, el paquete que se sube y el cálculo, que usa hasta 700 MB."""
    nube.instala()
    (tope,) = re.findall(r"ENSO_TOPE_MB=(\d+)", (RAIZ / "nube" / "tormentas" / "Dockerfile").read_text())
    assert 2 * int(tope) + 700 <= 0.7 * 1024 * int(_la(nube.ordenes(), "gcloud run jobs deploy")["--memory"].removesuffix("Gi"))


# --- El gasto -----------------------------------------------------------------------------------------------------------------

def test_el_aviso_es_desde_el_primer_centavo_de_este_proyecto_y_no_descuenta_el_credito_de_bienvenida(nube):
    nube.instala()
    ordenes = nube.ordenes()
    aviso = _la(ordenes, "gcloud billing budgets create")
    assert aviso["--budget-amount"] == "1" and aviso["--filter-projects"] == f"projects/{nube.hechos()['proyecto']}"
    assert aviso["--credit-types-treatment"] == "include-specified-credits" and aviso["--filter-credit-types"] == "FREE_TIER,DISCOUNT"
    assert [x for o in ordenes for x in o if x.startswith("--threshold-rule")] == ["--threshold-rule=percent=0.01", "--threshold-rule=percent=1.0"]


#: Dólares por segundo de procesador y por GiB por segundo, en cloud.google.com/run/pricing el 28 de diciembre de 2026.
PRECIO_CPU, PRECIO_GIB = 0.000018, 0.000002


@pytest.mark.parametrize("moneda, unidades, dolar", [("USD", "10", 1.0), ("PEN", "36", 3.6)])
def test_el_tope_deja_pasar_un_mes_normal_y_corta_a_uno_que_se_traba(nube, moneda, unidades, dolar):
    """El tope cuenta a precio de lista, sin lo gratis. A la mitad Google manda un correo: un mes normal no llega."""
    assert nube.instala(MONEDA=moneda).returncode == 0, nube.dijo
    assert nube.hechos()["tope"]["amount"] == {"specifiedAmount": {"units": unidades}}
    segundo = PRECIO_CPU + 2 * PRECIO_GIB
    assert 2976 * 60 * segundo < 0.5 * int(unidades) / dolar < int(unidades) / dolar < 0.5 * 2976 * 540 * segundo


def test_el_tope_se_pide_como_dice_la_guia_de_google(nube):
    """docs.cloud.google.com/billing/docs/how-to/budget-api-spend-cap, leída el 28 de diciembre de 2026: con otra cosa no lo acepta."""
    nube.instala()
    tope, proyecto = nube.hechos()["tope"], nube.hechos()["proyecto"]
    assert tope["spendCap"] == {"inputState": "CONFIGURED"} and tope["conPase"]
    assert [x["thresholdPercent"] for x in tope["thresholdRules"]] == [0.5, 0.8, 1.0] and tope["notificationsRule"] == {"enableProjectLevelRecipients": True}
    (pide,) = _pedidos(nube.ordenes())
    assert pide[-1] == "https://billingbudgets.googleapis.com/v1/billingAccounts/0AAAAA-BBBBBB-CCCCCC/budgets"
    assert "--fail-with-body" in pide and f"x-goog-user-project: {proyecto}" in pide  # sin lo primero, un «no» de Google pasaría por un sí
    assert tope["budgetFilter"] == {"projects": [f"projects/{proyecto}"], "services": ["services/152E-C115-5142"],
                                    "creditTypesTreatment": "EXCLUDE_ALL_CREDITS", "calendarPeriod": "MONTH"}


@pytest.mark.parametrize("entorno, falta", [
    ({"FALLA": "budgets create"}, "aviso"), ({"FALLA": "https://billingbudgets"}, "tope"), ({"MONEDA": "ARS"}, "tope"), ({"MONEDA": ""}, "tope")])
def test_sin_aviso_o_sin_tope_se_instala_igual_y_se_dice_al_final(nube, entorno, falta):
    r = nube.instala(**entorno)
    assert r.returncode == 0 and "gcloud scheduler jobs create http tormentas" in map(_corta, nube.ordenes())
    assert re.search(f"== Falta\n +El {falta} de gasto no quedó puesto[^\n]*\n$", r.stdout)


def test_despues_de_quitarlo_y_volver_a_instalar_hay_aviso_y_tope_del_proyecto_nuevo(nube):
    """Los del proyecto borrado siguen en la cuenta que paga, y no miran al nuevo."""
    nube.instala()
    viejo = nube.hechos()["proyecto"]
    assert nube.corre("--quitar", clave="BORRAR").returncode == 0 and nube.instala().returncode == 0, nube.dijo
    nuevo = nube.hechos()["proyecto"]
    assert nuevo != viejo and set(nube.hechos()["avisos"]) == {f"{x} {p}" for x in ("Aviso", "Tope") for p in (viejo, nuevo)}


# --- Cuando Google tropieza ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("orden", [
    "billing projects link", "services enable", "budgets create", "https://billingbudgets", "service-accounts create calcula", "service-accounts create reloj",
    "buckets create", "buckets add-iam", "secrets create", "versions add", "secrets add-iam", "repositories create", "set-cleanup", "push", "run jobs deploy",
    "run jobs add-iam", "scheduler jobs create"])
def test_en_una_cuenta_nueva_lo_recien_activado_se_espera(nube, orden):
    """Activar un servicio tarda hasta unos minutos en valer: cualquier orden puede fallar la primera vez."""
    assert nube.instala(TROPIEZA=orden).returncode == 0, nube.dijo
    assert (nube.lugar / "tropezo").exists() and "se prueba otra vez" in nube.dijo and "== Falta" not in nube.dijo
    assert nube.hechos()["version"] == CLAVE


def test_si_google_no_dice_que_proyectos_hay_no_se_crea_otro(nube):
    """Dos a la vez envían los dos, y juntos pasan de lo gratis."""
    nube.instala()
    nube.ordenes()
    for opcion in ((), ("--estado",), ("--quitar",)):
        assert nube.corre(*opcion, FALLA="projects list").returncode == 1 and "Google no contestó qué proyectos hay" in nube.dijo
    assert _que_hace(nube.ordenes(), "create", "delete") == []


@pytest.mark.parametrize("opcion, orden", [((), "billing accounts list"), ((), "projects list"), (("--estado",), "projects list"), (("--quitar",), "projects list")])
def test_con_otra_cuenta_o_sin_autorizar_se_dice_que_revisar_y_no_se_crea_nada(nube, opcion, orden):
    """Pasó el 28 de diciembre: la terminal se abrió con otra cuenta de Google, y salía solo «You do not currently have an active account»."""
    assert nube.corre(*opcion, FALLA=orden).returncode == 1
    assert nube.dijo.index("permiso denegado") < nube.dijo.index("No se pudo: ")  # lo que contestó Google también se ve
    assert "antes de «@cloudshell»" in nube.dijo and "gcloud auth login" in nube.dijo and "todavía no tiene la facturación" not in nube.dijo
    assert _que_hace(nube.ordenes(), "create", "delete") == []


@pytest.mark.parametrize("opcion", [(), ("--clave",)])
def test_actualizar_desde_otra_cuenta_de_google_no_crea_un_segundo_proyecto(nube, opcion):
    """La otra cuenta también puede tener la facturación: desde ahí el proyecto no se ve. Los dos enviarían, y juntos pasan de lo gratis."""
    nube.instala()
    (nube.lugar / "hechos.json").write_text("{}")  # la otra cuenta no tiene nada
    nube.ordenes()
    assert nube.corre(*opcion).returncode == 1
    assert _que_hace(nube.ordenes(), "create", "versions add", "projects link", "services enable", "deploy") == [] and nube.hechos() == {"avisos": {}}
    assert "no se creó nada" in nube.dijo and "antes de «@cloudshell»" in nube.dijo and "--nuevo" in nube.dijo


def test_pedir_uno_nuevo_donde_ya_hay_actualiza_ese(nube):
    nube.instala()
    proyecto = nube.hechos()["proyecto"]
    nube.ordenes()
    assert nube.instala(clave="").returncode == 0 and nube.hechos()["proyecto"] == proyecto, nube.dijo
    assert _que_hace(nube.ordenes(), "create", "versions add") == []


def _lineas_de_la_guia() -> list[str]:
    """Las órdenes de docs/tormentas.md que bajan el repositorio y corren el instalador."""
    guia = (RAIZ / "docs" / "tormentas.md").read_text(encoding="utf-8")
    return [x for x in guia.splitlines() if "git clone" in x and "nube/tormentas/instala.sh" in x]


def _pega(nube: Nube, linea: str) -> list[list[str]]:
    """Corre la línea como quien la pega en la terminal, y devuelve lo que se le pidió a Google. ``git`` no baja nada: enlaza este repositorio."""
    git, paso = nube.lugar / "bin" / "git", nube.lugar / "paso"
    git.write_text(f'#!/usr/bin/env bash\ncase "$1" in clone) ln -s "{RAIZ}"/* "${{@: -1}}"/ ;; -C) ;; rev-parse) printf "%040d" 7 ;; *) exit 1 ;; esac\n')
    git.chmod(0o755)
    paso.mkdir(exist_ok=True)
    guion = nube.lugar / "pegado.sh"
    guion.write_text(linea)
    nube.corre(guion=guion, TMPDIR=str(paso))
    return nube.ordenes()


def test_las_lineas_de_la_guia_no_borran_nada_y_una_sola_crea_el_proyecto(nube):
    """La de antes empezaba con ``rm -rf observatorio-enso-peru``: pegada por error en la Mac, se llevaba la copia de trabajo."""
    primera, actualiza = _lineas_de_la_guia()
    assert ["--nuevo" in x for x in (primera, actualiza)] == [True, False]
    mio = nube.lugar / "observatorio-enso-peru" / "cambios.txt"
    mio.parent.mkdir()
    mio.write_text("sin guardar")
    assert _que_hace(_pega(nube, actualiza), "create") == [], nube.dijo
    assert len(_que_hace(_pega(nube, primera), "projects create")) == 1, nube.dijo
    otra_vez = _pega(nube, actualiza)
    assert _que_hace(otra_vez, "create", "jobs deploy") == ["gcloud run jobs deploy tormentas"], nube.dijo
    assert mio.read_text() == "sin guardar"


@pytest.mark.parametrize("viejo, nuevo", [("reloj-$NOMBRE", "reloj"), ("enso-$NOMBRE-", "Enso_"), ("-memoria", "-MEMORIA")])
def test_el_google_de_mentira_no_acepta_un_nombre_que_el_de_verdad_rechaza(nube, tmp_path, viejo, nuevo):
    """La cuenta se llamaba «reloj»: cinco letras, y Google pide seis. Aquí pasaba, y se detuvo en la instalación de verdad."""
    guion = tmp_path / "copia" / "nube" / "tormentas" / "instala.sh"
    guion.parent.mkdir(parents=True)
    for suyo in (guion, guion.parents[1] / "comun.sh"):
        suyo.write_text((RAIZ / suyo.relative_to(tmp_path / "copia")).read_text().replace(viejo, nuevo))
    assert nube.instala(guion=guion).returncode != 0 and "INVALID_ARGUMENT: el nombre" in nube.dijo


def test_un_proyecto_recien_creado_que_la_lista_no_muestra_no_se_crea_otra_vez(nube):
    assert nube.instala(FALLA="services enable").returncode == 1
    nube.ordenes()
    assert nube.corre(LISTA_ATRASADA="si").returncode == 0, nube.dijo
    assert _que_hace(nube.ordenes(), "projects create") == []


def test_si_el_registro_no_contesta_el_reloj_queda_puesto(nube):
    assert nube.instala(FALLA="logging read").returncode == 0 and "El registro no contestó" in nube.dijo
    assert "gcloud scheduler jobs create http tormentas" in map(_corta, nube.ordenes())


def test_el_registro_dice_tambien_lo_que_google_corto(nube):
    nube.instala()
    nube.ordenes()
    assert nube.corre("--estado").returncode == 0
    programa, google = [o for o in nube.ordenes() if o[1:3] == ["logging", "read"]]
    de_estas = "resource.type=cloud_run_job AND resource.labels.job_name=tormentas AND "
    assert programa[3] == de_estas + "(jsonPayload.message:*)" and "--limit=8" in programa  # lo de Google no tapa por qué falló
    assert google[3] == de_estas + '(severity>=WARNING AND NOT jsonPayload.message:* OR textPayload:"Timeout (")'
    assert all(x in google[-1] for x in ("jsonPayload.message", "textPayload", "protoPayload.status.message"))


def test_si_no_hay_permiso_se_detiene_y_dice_en_que(nube):
    """Después de unos cuatro minutos, y con lo que contestó Google desde el primer intento."""
    assert nube.instala(FALLA="services enable").returncode == 1
    assert "No se pudo: gcloud services enable" in nube.dijo and _que_hace(nube.ordenes(), "deploy") == []
    esperas = [int(x) for x in re.findall(r"otra vez en (\d+) segundos \(\d\): permiso denegado", nube.dijo)]
    assert 200 <= sum(esperas) <= 300 and nube.dijo.rstrip().endswith("permiso denegado")


def _deja_de_repetir(terminal: int) -> bool:
    """bash escribe la pregunta y recién después apaga el eco: en una Mac lenta, lo escrito en ese instante sí se veía. Una persona tarda más."""
    hasta = time.monotonic() + 20
    while termios.tcgetattr(terminal)[3] & termios.ECHO and time.monotonic() < hasta:
        time.sleep(0.01)
    return not termios.tcgetattr(terminal)[3] & termios.ECHO


def test_la_clave_no_se_ve_mientras_se_pega(nube):
    """En una terminal de verdad, que repite lo que se escribe salvo que se le pida lo contrario."""
    import pty
    arriba, abajo = pty.openpty()
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("CLOUDSDK_", "ENSO_"))}
    p = subprocess.Popen(["bash", str(GUION), "--nuevo"], stdin=abajo, stdout=abajo, stderr=abajo, start_new_session=True, preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0),
                         env={**entorno, "PATH": f"{nube.lugar / 'bin'}:{os.environ['PATH']}", "LUGAR": str(nube.lugar), "HOME": str(nube.lugar), "ENSO_PAUSA": "0"})
    os.close(abajo)
    visto = b""
    while "no se va a ver".encode() not in visto:
        visto += os.read(arriba, 4096)
    assert _deja_de_repetir(arriba)
    os.write(arriba, CLAVE.encode() + b"\n")
    with contextlib.suppress(OSError):  # Linux avisa así que la terminal se cerró
        while parte := os.read(arriba, 4096):
            visto += parte
    assert p.wait(60) == 0 and CLAVE.encode() not in visto and nube.hechos()["version"] == CLAVE


@pytest.mark.parametrize("cuentas, dice", [("", "todavía no tiene la facturación activada"), ("0A\n0B", "hay varias cuentas de facturación")])
def test_sin_una_cuenta_de_facturacion_no_crea_nada(nube, cuentas, dice):
    assert nube.instala(CUENTAS=cuentas).returncode == 1 and dice in nube.dijo and _que_hace(nube.ordenes(), "create") == []


def test_si_la_primera_vuelta_falla_queda_andando_y_se_dice(nube):
    """El tablero puede no recibir todavía: es la clave que falta en Cloudflare, y no hay que instalar otra vez."""
    assert nube.instala(FALLA="jobs execute").returncode == 0 and "La primera vuelta no terminó bien" in nube.dijo
    assert "gcloud scheduler jobs create http tormentas" in map(_corta, nube.ordenes())


@pytest.mark.parametrize("opcion", ["--estado", "--quitar"])
def test_sin_nada_instalado_no_hay_que_mirar_ni_que_quitar(nube, opcion):
    assert nube.corre(opcion).returncode == 1 and "no hay nada instalado" in nube.dijo


@pytest.mark.parametrize("escribe, borra", [("BORRAR", True), ("si", False), ("", False)])
def test_quitar_pregunta_y_borra_solo_su_proyecto(nube, escribe, borra):
    nube.instala()
    proyecto = nube.hechos()["proyecto"]
    nube.ordenes()
    assert nube.corre("--quitar", clave=escribe).returncode == (0 if borra else 1)
    assert _que_hace(nube.ordenes(), "delete") == ([f"gcloud projects delete {proyecto}"] if borra else [])
