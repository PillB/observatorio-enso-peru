"""La señal de GLP vehicular de la rama data-glp al sitio: los pasos de los dos flujos corren tal como están en el YAML, contra un
repositorio de prueba y con la lectura de mentira. Ninguna de estas pruebas le pide nada a OSINERGMIN."""
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest
import yaml

import glp_muestra as m
from enso.tablero import glp
from test_glp_senal import MARCA, _baja
from test_glp_via import _deja, _hasta

ROOT = Path(__file__).resolve().parents[2]
SUYOS = ("scripts/ci/trae-rama.sh", "docs/tablero/contrato/validar.py", "docs/tablero/contrato/glp-senal.schema.json", "config/senal-glp.json",
         "python/enso/data/ubigeo.json", "python/enso/tablero/datos/glp_semilla.csv")
FLUJO = yaml.safe_load((ROOT / ".github/workflows/glp-senal.yml").read_text(encoding="utf-8"))
LEER, GUARDAR, ABRIR = "Leer la lista y contar por provincia", "Guardar solo las cuentas", "Abrir la rama con la lectura anterior"
#: La orden de lectura no sale a la red: deja el documento de ``$HOY`` y termina como diga ``$SALE``. Lo demás es el python de siempre.
PYTHON = f"""#!/bin/bash
case "$*" in *"glp leer"*) echo "$*" >> "$PEDIDOS"; [ -z "$HOY" ] || cp "$HOY" "$5"; exit "${{SALE:-0}}";; esac
exec "{sys.executable}" "$@"
"""

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="los pasos se ejecutan con bash y timeout, como en Actions")


def _git(donde, *args) -> str:
    return subprocess.run(["git", "-c", "user.name=p", "-c", "user.email=p@example.org", *args], cwd=donde, check=True, capture_output=True, text=True).stdout


class Sitio:
    """Un origen con el código de ``main`` y, si se la pone, la rama data-glp."""

    def __init__(self, base: Path):
        self.base, self.origen, self.pedidos = base, base / "origen.git", base / "pedidos"
        fuente, bin_ = base / "fuente", base / "bin"
        codigo = [p.relative_to(ROOT).as_posix() for g in ("python/enso/*.py", "python/enso/tablero/*.py") for p in ROOT.glob(g)]
        for ruta in (*SUYOS, *codigo):
            (fuente / ruta).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / ruta, fuente / ruta)
        _git(fuente, "init", "-q", "-b", "main")
        _git(fuente, "add", "-A")
        _git(fuente, "commit", "-qm", "main")
        _git(base, "clone", "-q", "--bare", str(fuente), str(self.origen))
        bin_.mkdir()
        (bin_ / "python").write_text(PYTHON)
        (bin_ / "python").chmod(0o755)
        self.camino, self.n = f"{bin_}:{os.environ['PATH']}", 0

    def baja(self) -> Path:
        """Otra corrida: una copia recién bajada y una carpeta temporal vacía."""
        self.n += 1
        self.temp = self.base / f"temp{self.n}"
        self.temp.mkdir()
        repo = self.base / f"repo{self.n}"
        _git(self.base, "clone", "-q", "--depth=1", "--branch=main", f"file://{self.origen}", str(repo))
        return repo

    def corre(self, paso: dict, repo: Path, **mas) -> subprocess.CompletedProcess:
        entorno = {**os.environ, "PATH": self.camino, "RUNNER_TEMP": str(self.temp), "TRAE_RAMA_PAUSA": "0", "PEDIDOS": str(self.pedidos), "HOY": "", "FORZAR": "", **mas}
        entorno.pop("PYTHONPATH", None)
        if os.environ.get("PYTHONPATH"):
            entorno["PYTHONPATH"] = os.environ["PYTHONPATH"]
        return subprocess.run(["bash", "-e", "-c", paso["run"]], cwd=repo / paso.get("working-directory", "."), capture_output=True, text=True, timeout=90, env=entorno)

    def publica(self, prepara=lambda repo: None):
        """El paso de observatory.yml: (documento que llega al sitio o None, lo que dijo)."""
        repo = self.baja()
        prepara(repo)
        pasos = yaml.safe_load((ROOT / ".github/workflows/observatory.yml").read_text(encoding="utf-8"))["jobs"]["build"]["steps"]
        vias, senal = (self.corre(next(p for p in pasos if p.get("name") == n), repo) for n in ("Fetch the road reports for the gas signal", "Fetch the vehicle gas signal"))
        assert (vias.returncode, senal.returncode) == (0, 0), vias.stderr + senal.stderr
        llego = repo / "public/tablero/glp/senal.json"
        doc = json.loads(llego.read_text(encoding="utf-8")) if llego.exists() else None
        self.via, self.dicho_vias = (doc or {}).pop("via", None), vias.stdout  # la carretera va aparte: lo demás es lo de los grifos
        return doc, senal.stdout

    def pone(self, rama: str, llena) -> None:
        """Una rama de datos escrita por otro. ``llena(carpeta)`` deja sus archivos."""
        suelto = self.base / f"suelto-{rama}"
        _git(self.base, "clone", "-q", str(self.origen), str(suelto))
        _git(suelto, "checkout", "-q", "--orphan", rama)
        _git(suelto, "rm", "-rqf", ".")
        llena(suelto)
        _git(suelto, "add", "-A")
        _git(suelto, "commit", "-qm", "a mano")
        _git(suelto, "push", "-q", "origin", rama)

    def lee(self, doc=None, sale=0, **mas) -> dict[str, int]:
        """Los pasos con nombre de glp-senal.yml, uno tras otro, con sus condiciones: {paso: con qué terminó}."""
        repo, estado, dicho = self.baja(), {}, ""
        if doc is not None:
            (self.temp / "hoy.json").write_text(doc if isinstance(doc, str) else json.dumps(doc), encoding="utf-8")
        for paso in FLUJO["jobs"]["leer"]["steps"]:
            siempre = "!cancelled()" in str(paso.get("if", "")) and estado.get(ABRIR) == 0
            if "name" in paso and (siempre or not any(estado.values())):
                r = self.corre(paso, repo, HOY=str(self.temp / "hoy.json") if doc is not None else "", SALE=str(sale), **mas)
                estado[paso["name"]] = r.returncode
                dicho += r.stdout + r.stderr
        self.dicho = dicho
        return estado

    def rama(self) -> list[str]:
        """Los archivos de la rama data-glp, en cada una de sus versiones."""
        if not _git(self.origen, "branch", "--list", "data-glp"):
            return []
        return _git(self.origen, "log", "--format=", "--name-only", "data-glp").split()

    def guardado(self) -> dict:
        return json.loads(_git(self.origen, "show", "data-glp:senal.json"))


@pytest.fixture
def s(tmp_path):
    return Sitio(tmp_path)


def _hoy(**cambios) -> dict:
    """Lo que deja una lectura buena."""
    return glp.inicial() | {"origen": "osinergmin", "leidoEn": "2026-12-31T02:26:00Z", "marca": MARCA,
                            "intento": {"en": "2026-12-31T02:26:00Z", "como": "entero", "motivo": None}} | cambios


# --- Del archivo al sitio --------------------------------------------------------------------------------------------

def test_lo_que_guarda_el_robot_es_lo_que_se_publica(s):
    assert s.lee(_hoy()) == {ABRIR: 0, LEER: 0, GUARDAR: 0}
    llego, dicho = s.publica()
    assert llego == s.guardado() == _hoy() and [x for x in dicho.splitlines() if "::" in x] == ["::warning::GLP, carretera: sin datos (no_llego): no está vias_mtc.csv"]


def test_antes_de_la_primera_lectura_sale_la_semilla_con_su_fecha(s):
    llego, dicho = s.publica()
    assert llego == glp.inicial() and llego["datosHasta"] == "2026-12-29"
    assert "::notice::La rama data-glp no existe todavía" in dicho


def test_apagada_no_llega_ninguna_cuenta_aunque_la_rama_las_tenga(s):
    s.lee(_hoy())
    llego, _ = s.publica(lambda repo: (repo / "config/senal-glp.json").write_text('{"schema": "enso-senal-glp/1", "encendida": false}'))
    assert llego["estado"] == "apagado" and llego["provincias"] == llego["dias"] == [] and llego["pais"] is None


def test_lo_que_no_cumple_su_contrato_no_se_publica_y_queda_dicho(s):
    """El documento llega a la rama por otro lado: el robot no lo habría guardado."""
    fuera = _hoy()
    fuera["provincias"][0]["grifo"] = "campo de más"
    suelto = s.base / "suelto"
    _git(s.base, "clone", "-q", str(s.origen), str(suelto))
    _git(suelto, "checkout", "-q", "--orphan", "data-glp")
    _git(suelto, "rm", "-rqf", ".")
    (suelto / "senal.json").write_text(json.dumps(fuera))
    _git(suelto, "add", "-A")
    _git(suelto, "commit", "-qm", "a mano")
    _git(suelto, "push", "-q", "origin", "data-glp")
    llego, dicho = s.publica()
    assert llego is None and "::warning::El documento de data-glp no cumple su contrato" in dicho


def test_sin_poder_bajar_la_rama_no_sale_la_semilla_como_si_fuera_de_hoy(s):
    llego, dicho = s.publica(lambda repo: _git(repo, "remote", "set-url", "origin", str(s.base / "no-existe")))
    assert llego is None and "::warning::No se pudo bajar data-glp" in dicho


def test_los_reportes_del_mtc_llegan_a_la_pagina_desde_su_rama(s):
    s.lee(_hoy())
    s.pone("data-vias-mtc", lambda carpeta: _deja(carpeta, _hasta("2026-12-31 dia")))
    llego, dicho = s.publica()
    assert llego == _hoy() and "::" not in dicho + s.dicho_vias
    assert (s.via["estado"], s.via["desde"]["dia"], s.via["km"]) == ("cerrada", "2026-12-25", [709, 782])


def test_sin_la_rama_de_vias_la_cuenta_de_los_grifos_sale_igual(s):
    s.lee(_hoy())
    llego, _ = s.publica()
    assert llego == _hoy() and (s.via["estado"], s.via["motivo"]) == ("sin_datos", "no_llego")
    assert "::warning::No se pudo bajar data-vias-mtc" in s.dicho_vias


# --- El robot --------------------------------------------------------------------------------------------------------

def test_la_rama_nace_sin_el_codigo_y_solo_guarda_el_documento(s):
    s.lee(_hoy())
    s.lee(_hoy(leidoEn="2027-01-01T02:26:00Z"))
    s.lee(_hoy(leidoEn="2027-01-01T02:26:00Z"))  # sin novedades no hay otra versión
    assert s.rama() == ["senal.json", "senal.json"]


@pytest.mark.parametrize("doc", [_hoy(provincias=[{"ruc": "20100000001"}]), "{", _hoy(nota="")], ids=["campo de más", "cortado", "sin nota"])
def test_un_documento_que_no_cumple_no_reemplaza_al_de_ayer(s, doc):
    s.lee(_hoy())
    assert s.lee(doc)[GUARDAR] == 1
    assert "::error::El documento de hoy no cumple su contrato" in s.dicho
    assert s.guardado() == _hoy() and s.rama() == ["senal.json"]


def test_una_lectura_fallida_se_guarda_y_la_corrida_sale_en_rojo(s):
    """Si no se guardara, mañana se volvería a pedir como si OSINERGMIN no hubiera dicho que no; si no saliera en rojo, nadie lo vería."""
    fallo = _hoy(intento={"en": "2026-12-31T02:26:00Z", "como": "nada", "motivo": "negado"})
    assert s.lee(fallo, sale=1) == {ABRIR: 0, LEER: 1, GUARDAR: 0}
    assert s.guardado()["intento"]["motivo"] == "negado"


def test_si_el_programa_se_cae_antes_de_escribir_no_hay_rama_ni_otra_falla(s):
    assert s.lee(None, sale=1) == {ABRIR: 0, LEER: 1, GUARDAR: 0} and s.rama() == []


def test_sin_saber_cuando_se_pidio_la_ultima_vez_no_se_pide(s, monkeypatch):
    """La rama existe y no se puede bajar. Falla si eso se toma por «la primera vez» y se pide otra vez una lista ya pedida hoy."""
    s.lee(_hoy())
    s.pedidos.unlink()
    baja = s.baja
    monkeypatch.setattr(s, "baja", lambda: (r := baja(), _git(r, "remote", "set-url", "origin", str(s.base / "no-existe")))[0])
    assert s.lee(_hoy()) == {ABRIR: 1} and not s.pedidos.exists()
    assert "::error::No se pudo bajar la rama data-glp: hoy no se pide la lista." in s.dicho


@pytest.mark.parametrize("forzar", ["", "--forzar"])
def test_solo_se_fuerza_cuando_alguien_lo_pide(s, forzar):
    s.lee(_hoy(), FORZAR=forzar)
    assert s.pedidos.read_text().rstrip().endswith("--forzar" if forzar else "senal.json")


def test_se_lee_una_vez_al_dia_y_solo_en_main():
    disparos, cuando = FLUJO[True], FLUJO["jobs"]["leer"]["if"]  # yaml lee la clave «on» como True
    assert disparos["schedule"] == [{"cron": "25 2 * * *"}] and set(disparos) == {"schedule", "workflow_dispatch", "pull_request"}
    assert "github.ref == 'refs/heads/main'" in cuando and "github.event_name != 'pull_request'" in cuando


def test_nunca_hay_dos_lecturas_a_la_vez_y_ninguna_se_alarga():
    trabajo = FLUJO["jobs"]["leer"]
    assert trabajo["concurrency"] == {"group": "glp-senal", "cancel-in-progress": False}
    # De noche en Lima, y la publicación de las 23:37 la recoge: a las 21:25 más lo que puede tardar no la alcanza.
    assert 21 * 60 + 25 + trabajo["timeout-minutes"] < 23 * 60 + 37
    assert all("timeout-minutes" in p for p in trabajo["steps"] if "name" in p)


def test_la_lista_no_sale_de_la_corrida():
    """Ni artefactos, ni caché, ni una orden que guarde lo que llega: solo se agrega ``senal.json``."""
    texto = "\n".join(line for line in (ROOT / ".github/workflows/glp-senal.yml").read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("#"))
    assert not re.search(r"upload-artifact|actions/cache|\btee\b|curl|wget|\.csv|--archivo", texto)
    assert re.findall(r"git add (.+)", texto) == ["senal.json"]


def test_el_vigilante_la_conoce():
    dicho = subprocess.run(["node", "-e", "console.log(JSON.stringify(require('./.github/scripts/watchdog.cjs').SCHEDULED['glp-senal.yml']))"],
                           cwd=ROOT, capture_output=True, text=True, check=True).stdout
    assert json.loads(dicho)["days"] == 3 and (ROOT / json.loads(dicho)["doc"]).exists()


def test_la_muestra_sirve_para_un_dia_de_verdad():
    """La lectura de mentira de arriba tiene la forma de la que hace el programa: si cambia el documento, estas pruebas se enteran."""
    doc = glp.corre(None, m.ahora(m.HOY + timedelta(1)), [], _baja(m.lista(hasta=m.HOY + timedelta(1))))
    assert set(doc) == set(_hoy()) and set(doc["intento"]) == set(_hoy()["intento"])
