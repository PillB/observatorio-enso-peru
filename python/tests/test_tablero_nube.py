"""Las lecturas de cada 15 minutos en Google Cloud (``tools/tablero_nube.py``), con las fuentes, el depósito y el Tablero simulados.

Los lectores son de mentira y dejan los mismos archivos que los de verdad; que las órdenes que reciben son las que ellos entienden se comprueba con
sus propios ``argparse``. El contenedor entero, con las fuentes de verdad, corre en ``tablero-nube.yml``."""

from __future__ import annotations

import base64
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from enso.tablero import externo
from tools import tablero_nube as nube, tormentas_nube

RAIZ = Path(__file__).resolve().parents[2]
CLAVE = "0123456789abcdef" * 4


class Deposito:
    """Cloud Storage con una sola cosa guardada."""

    def __init__(self):
        self.guardado: dict[str, tuple[int, bytes]] = {}
        self.caido = False

    def __call__(self, p: httpx.Request) -> httpx.Response:
        if "computeMetadata" in p.url.path:
            return httpx.Response(200, json={"access_token": "pase"})
        if self.caido:
            return httpx.Response(403)
        if p.url.path.startswith("/upload/"):
            return self._recibe(p.url.params["name"], p.content)
        if p.url.path.endswith("/o"):
            return httpx.Response(200, json={})
        nombre, _, copia = p.url.path.split("/o/", 1)[1].partition("/copyTo/b/memoria/o/")
        if nombre not in self.guardado:
            return httpx.Response(404)
        g, cuerpo = self.guardado[nombre]
        return self._recibe(copia, cuerpo) if copia else httpx.Response(200, content=cuerpo, headers={"x-goog-generation": f"{g}", "x-goog-hash": f"md5={_md5(cuerpo)}"})

    def _recibe(self, nombre: str, cuerpo: bytes) -> httpx.Response:
        g = self.guardado.get(nombre, (0, b""))[0] + 1
        self.guardado[nombre] = (g, cuerpo)
        return httpx.Response(200, json={"name": nombre, "generation": f"{g}", "md5Hash": _md5(cuerpo)})


def _md5(cuerpo: bytes) -> str:
    return base64.b64encode(hashlib.md5(cuerpo).digest()).decode()


class Mundo:
    """Lo que la vuelta ve: internet por ``cliente`` y los lectores por ``corre``. Cada prueba cambia una sola cosa."""

    def __init__(self):
        self.deposito, self.recibidos, self.ordenes, self.vio = Deposito(), {}, [], []
        self.caidas, self.total, self.causa = 1, 46, None
        self.pasos: dict[str, nube.Paso] = {}
        self.lento: httpx.Response | Exception = httpx.Response(200, json={"boletin": 1})
        self.tablero = lambda doc: httpx.Response(201, json={"ok": True, "generadoEn": doc["generadoEn"]})
        self.cliente = httpx.Client(transport=httpx.MockTransport(self._contesta))

    def _contesta(self, p: httpx.Request) -> httpx.Response:
        if p.url.host == "raw.githubusercontent.com":
            if isinstance(self.lento, Exception):
                raise self.lento
            return self.lento
        if p.url.host != "enso-peru.pages.dev":
            return self.deposito(p)
        assert p.headers["Authorization"] == f"Bearer {CLAVE}" and p.headers["X-Tablero-Sha256"] == hashlib.sha256(p.content).hexdigest()
        tipo = p.url.path.removeprefix("/api/tablero/ingesta/")
        r = self.tablero(json.loads(p.content))
        if r.status_code == 201:
            self.recibidos[tipo] = json.loads(p.content)
        return r

    def corre(self, orden: list[str], segundos: int) -> nube.Paso:
        self.ordenes.append((orden, segundos))
        quien = next(x for x in ("alimentos", "externo.schema", "validar", "externo") if x in " ".join(orden[:2]))
        if quien in self.pasos:
            return self.pasos[quien]
        {"alimentos": self._alimentos, "externo": self._externo, "validar": lambda _o: None}[quien](orden)
        return nube.Paso(0, "")

    def _alimentos(self, orden: list[str]) -> None:
        carpeta = Path(orden[orden.index("--carpeta") + 1])
        self.vio.append((carpeta / "estado.json").exists())
        carpeta.mkdir(exist_ok=True)
        falla = self.causa and {"causa": self.causa, "que": "no contestó", "detalle": "HTTP 403", "quien": "x"}
        fuentes = [{"nombre": "SIEA", "falla": falla}, {"nombre": "INEI", "falla": None}]
        (carpeta / "estado.json").write_text(json.dumps({"revisado": "2026-12-31T21:00:00Z", "fuentes": fuentes}))
        for n in ("periodos.json", "generales.json"):
            (carpeta / n).write_text(json.dumps({"soy": n}))

    def _externo(self, orden: list[str]) -> None:
        def de(cual):
            return Path(orden[orden.index(cual) + 1])
        self.vio.append(json.loads(de("--lento").read_text()) if de("--lento").exists() else None)
        fuentes = [{"institucion": "X", "producto": f"{i}", "estado": "error" if i < self.caidas else "ok", "detalle": "no respondió"} for i in range(self.total)]
        de("--out").write_text(json.dumps({"schema": "tablero-externo/2", "generadoEn": "2026-12-31T21:03:00Z", "demo": False, "fuentes": fuentes}))
        de("--estado").write_text("{}")

    def vuelta(self, tmp_path: Path, clave=CLAVE) -> dict:
        sale = tmp_path / "sale"
        sale.mkdir(exist_ok=True)
        raiz = tmp_path / "raiz"
        raiz.mkdir(exist_ok=True)
        return nube.Vuelta(raiz, sale, self.cliente, self.corre, clave).hace()


@pytest.fixture
def mundo(monkeypatch) -> Mundo:
    monkeypatch.setattr(nube.ext_envio, "envios", lambda cuerpo: {"externo": cuerpo, "publico": cuerpo})
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    monkeypatch.delenv("ENSO_SITIO", raising=False)
    return Mundo()


# --- Lo que envía y lo que no -------------------------------------------------------------------------------------------------

def test_una_vuelta_buena_envia_las_tres_cosas(mundo, tmp_path):
    dice = mundo.vuelta(tmp_path)
    assert dice["fallas"] == [] and set(mundo.recibidos) == {"alimentos", "externo", "publico"}
    assert mundo.recibidos["alimentos"] == {
        "schema": "tablero-alimentos-nube/1", "demo": False, "generadoEn": "2026-12-31T21:00:00Z",
        "archivos": {"periodos.json": {"soy": "periodos.json"}, "generales.json": {"soy": "generales.json"},
                     "estado.json": json.loads((tmp_path / "raiz/alimentos/estado.json").read_text())}}
    assert (dice["fuentes"], dice["faltan"]) == (46, ["X, 0: no respondió"])


def test_los_archivos_de_alimentos_son_los_que_el_sitio_espera():
    js = (RAIZ / "functions/_lib/alimentos-archivos.js").read_text(encoding="utf-8")
    assert set(re.findall(r"'([\w-]+\.json)'", js)) == set(nube.ALIMENTOS)


@pytest.mark.parametrize("caidas, envia", [(0, True), (11, True), (12, False), (46, False)])
def test_con_mas_de_un_cuarto_de_las_fuentes_calladas_no_tapa_lo_que_lee_github(mundo, tmp_path, caidas, envia):
    mundo.caidas = caidas
    fallas = mundo.vuelta(tmp_path)["fallas"]
    assert ("externo" in mundo.recibidos, "publico" in mundo.recibidos, "alimentos" in mundo.recibidos) == (envia, envia, True)
    assert fallas == ([] if envia else [f"el Tablero: no respondieron {caidas} de 46 fuentes. No se envía: lo lee GitHub"])


@pytest.mark.parametrize("causa, envia", [("rechaza", False), ("comprobacion", False), ("caida", True), ("direccion", True)])
def test_si_una_fuente_de_alimentos_rechaza_a_google_lo_lee_github(mundo, tmp_path, causa, envia):
    """Una que se cayó, se cayó para los dos: se envía con lo último bueno y dicho. Una que rechaza a esta máquina puede atender a la otra."""
    mundo.causa = causa
    dice = mundo.vuelta(tmp_path)
    assert ("alimentos" in mundo.recibidos) is envia and "externo" in mundo.recibidos
    assert dice["alimentos"] == ["SIEA: no contestó (HTTP 403)"] and any("lo lee GitHub" in f and "SIEA" in f for f in dice["fallas"]) is not envia


def test_las_causas_que_la_detienen_existen_en_el_lector():
    from enso.tablero import alimentos_refresco
    assert set(nube.RECHAZOS) < set(alimentos_refresco.CAUSAS)


@pytest.mark.parametrize("quien, dijo, llegan", [
    ("alimentos", "no terminó en 90 segundos", {"externo", "publico"}), ("externo", "faltó memoria", {"alimentos"}), ("validar", "falta «corte»", {"alimentos"})])
def test_que_se_caiga_una_parte_no_detiene_a_la_otra_y_se_dice_por_que(mundo, tmp_path, quien, dijo, llegan):
    mundo.pasos[quien] = nube.Paso(1, dijo)
    (falla,) = mundo.vuelta(tmp_path)["fallas"]
    assert dijo in falla and set(mundo.recibidos) == llegan


def test_un_lector_que_dice_que_termino_bien_y_no_dejo_nada_es_una_falla(mundo, tmp_path):
    mundo.pasos["alimentos"] = nube.Paso(0, "")
    (falla,) = mundo.vuelta(tmp_path)["fallas"]
    assert falla.startswith("alimentos: FileNotFoundError") and set(mundo.recibidos) == {"externo", "publico"}


@pytest.mark.parametrize("codigo, dicho, es_falla", [
    (409, {"error": "Ya hay uno.", "generadoEn": "2026-12-31T21:09:00Z"}, False), (401, {"error": "No autorizado."}, True), (503, {"error": "La base no responde."}, True)])
def test_que_github_haya_enviado_antes_uno_mas_nuevo_no_es_una_falla(mundo, tmp_path, codigo, dicho, es_falla):
    mundo.tablero = lambda _doc: httpx.Response(codigo, json=dicho)
    fallas = mundo.vuelta(tmp_path)["fallas"]
    assert len(fallas) == (3 if es_falla else 0) and all(dicho["error"] in f for f in fallas) and CLAVE not in str(fallas)


@pytest.mark.parametrize("llega", [httpx.Response(404), httpx.Response(200, text="<html>"), httpx.Response(200, json=[]), httpx.ConnectError("sin red")])
def test_si_no_llegan_los_boletines_lentos_sirven_los_de_antes(mundo, tmp_path, llega):
    mundo.vuelta(tmp_path)
    mundo.lento = llega
    assert mundo.vuelta(tmp_path)["fallas"] == [] and [x for x in mundo.vio if isinstance(x, dict)] == [{"boletin": 1}] * 2


def test_el_ensayo_no_envia_nada(mundo, tmp_path):
    assert mundo.vuelta(tmp_path, clave=None)["fallas"] == [] and mundo.recibidos == {}


# --- Los lectores de verdad ---------------------------------------------------------------------------------------------------

def test_las_ordenes_son_las_que_entienden_los_lectores(mundo, tmp_path, monkeypatch):
    from tools import alimentos_refresca
    mundo.vuelta(tmp_path)
    (alimentos, _), (afuera, _), (contrato, _) = mundo.ordenes
    assert alimentos[:2] == ["-m", "tools.alimentos_refresca"] and afuera[:2] == ["-m", "enso.tablero.externo"]
    a = externo._opciones(afuera[2:])
    assert a.modo == "real" and a.estado.parent == a.lento.parent == tmp_path / "raiz" and a.out.parent == tmp_path / "sale", "la memoria en una y lo que sale en otra"
    monkeypatch.setattr(sys, "argv", ["x", *alimentos[2:], "--no-existe"])
    with pytest.raises(SystemExit):
        alimentos_refresca.main()
    r = subprocess.run([sys.executable, *contrato[:2], str(RAIZ / "docs/tablero/contrato/ejemplos/externo.json")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


def test_los_pasos_caben_en_la_vuelta_y_la_vuelta_en_lo_que_espera_google():
    assert nube.ALIMENTOS_S + nube.EXTERNO_S + nube.CONTRATO_S < tormentas_nube.BASTA_S < nube.TOPE_S < 600


def test_un_lector_no_recibe_la_clave_y_se_corta_si_no_termina(monkeypatch, capsys):
    monkeypatch.setenv(nube.SECRETO, CLAVE)
    assert nube.corre(["-c", "import os; print(sorted(os.environ))"], 30) .codigo == 0 and nube.SECRETO not in capsys.readouterr().out
    assert nube.corre(["-c", "print('uno'); print('se cayó'); raise SystemExit(3)"], 30) == nube.Paso(3, "se cayó")
    assert nube.corre(["-c", "import os; os.kill(os.getpid(), 9)"], 30) == nube.Paso(-9, "faltó memoria")
    assert nube.corre(["-c", "while True: pass"], 1) == nube.Paso(-1, "no terminó en 1 segundos")


# --- Lo que recuerda ----------------------------------------------------------------------------------------------------------

@pytest.fixture
def en_google(mundo, monkeypatch):
    """La vuelta entera, con el depósito: ``Vuelta`` usa los lectores de mentira."""
    monkeypatch.setenv(nube.SECRETO, CLAVE + "\n")
    monkeypatch.setenv("ENSO_CUBETA", "memoria")
    de_verdad = nube.Vuelta
    monkeypatch.setattr(nube, "Vuelta", lambda *a, **k: de_verdad(*a, corre=mundo.corre, **k))
    return mundo


def test_la_segunda_vuelta_encuentra_lo_de_la_primera(en_google):
    assert [nube.vuelta(en_google.cliente)["fallas"] for _ in range(2)] == [[], []]
    assert [x for x in en_google.vio if isinstance(x, bool)] == [False, True]
    assert nube.MEMORIA in en_google.deposito.guardado and tormentas_nube.MEMORIA not in en_google.deposito.guardado


def test_sin_deposito_lee_y_envia_igual_y_lo_dice(en_google):
    en_google.deposito.caido = True
    dice = nube.vuelta(en_google.cliente)
    assert any("no recuerda las anteriores" in f for f in dice["fallas"]) and set(en_google.recibidos) == {"alimentos", "externo", "publico"}


def test_una_vuelta_que_no_envia_igual_guarda_lo_que_leyo(en_google):
    """Así una primera vuelta lenta, que no alcanza a leer todo, deja menos para la siguiente."""
    en_google.caidas = 40
    assert nube.vuelta(en_google.cliente)["fallas"] and nube.MEMORIA in en_google.deposito.guardado


def test_sin_clave_no_lee_nada(en_google, monkeypatch):
    monkeypatch.setenv(nube.SECRETO, " ")
    assert nube.vuelta(en_google.cliente) == {"fallas": [f"falta {nube.SECRETO}"]} and en_google.ordenes == []


@pytest.mark.parametrize("caidas, causa, sirve", [(0, None, True), (46, None, True), (0, "rechaza", True), (46, "rechaza", False)])
def test_el_ensayo_dice_si_vale_la_pena_encenderlo(en_google, caidas, causa, sirve):
    en_google.caidas, en_google.causa = caidas, causa
    assert nube.ensayo(en_google.cliente)["sirve"] is sirve and en_google.recibidos == {} and en_google.deposito.guardado == {}


# --- Lo que Google llama ------------------------------------------------------------------------------------------------------

@pytest.fixture
def servidor(monkeypatch):
    """Sin salir a GitHub: lo que corre es lo de la instalación, salvo que la prueba ponga un repositorio."""
    monkeypatch.setattr(nube, "REPO", "file:///no-existe")
    with ThreadingHTTPServer(("127.0.0.1", 0), nube.Contesta) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        with httpx.Client(base_url=f"http://127.0.0.1:{s.server_port}", trust_env=False, timeout=30) as cliente:
            yield cliente
        s.shutdown()


def _hijo(tmp_path: Path, monkeypatch, cuerpo: str) -> None:
    """Otro programa en lugar de la vuelta: ``aparte`` lo corre como a ella."""
    (tmp_path / "hijo.py").write_text(cuerpo)
    monkeypatch.setattr(nube, "__file__", str(tmp_path / "hijo.py"))


@pytest.mark.parametrize("cuerpo, codigo, dice", [
    ("import json, sys; print('x'); print(json.dumps({'fallas': [], 'que': sys.argv[1]}))", 200, None),
    ("import json; print(json.dumps({'fallas': ['no llegó']}))", 500, "no llegó"),
    ("import os; os.kill(os.getpid(), 9)", 500, "la vuelta se cortó: faltó memoria"),
    ("raise SystemExit(4)", 500, "la vuelta terminó con 4 sin decir cómo le fue"),
    ("print('hola')", 500, "la vuelta terminó con 0 sin decir cómo le fue"),
    ("while True: pass", 500, "la vuelta no terminó en 2 segundos")])
def test_siempre_contesta_y_dice_por_que(servidor, tmp_path, monkeypatch, cuerpo, codigo, dice):
    _hijo(tmp_path, monkeypatch, cuerpo)
    monkeypatch.setattr(nube, "TOPE_S", 2)
    r = servidor.post("/vuelta")
    assert r.status_code == codigo and r.json()["fallas"] == ([dice] if dice else [])


def test_cada_direccion_hace_lo_suyo_y_nunca_hay_dos_a_la_vez(servidor, tmp_path, monkeypatch):
    _hijo(tmp_path, monkeypatch, f"""
import json, pathlib, sys, time
pathlib.Path({str(tmp_path / 'empezo')!r}).touch()
while not pathlib.Path({str(tmp_path / 'sigue')!r}).exists(): time.sleep(.02)
print(json.dumps({{'fallas': [], 'que': sys.argv[1]}}))""")
    assert servidor.post("/otra").status_code == 404 and servidor.get("/vuelta").status_code == 501
    vino = []
    hilo = threading.Thread(target=lambda: vino.append(servidor.post("/ensayo").json()["que"]))
    hilo.start()
    while not (tmp_path / "empezo").exists():
        time.sleep(0.02)
    segundo = servidor.post("/vuelta")
    (tmp_path / "sigue").touch()
    hilo.join(20)
    assert segundo.status_code == 409 and vino == ["--ensayo"] and servidor.post("/vuelta").json()["que"] == "--vuelta"


def test_cuando_contesta_ya_dejo_el_turno(servidor, monkeypatch):
    """Si contesta antes de soltarlo, la vuelta que se pide enseguida recibe «ya hay una vuelta en marcha»."""
    ocupado, dice = [], nube.Contesta._dice
    monkeypatch.setattr(nube, "aparte", lambda _que: (200, {"fallas": []}))
    monkeypatch.setattr(nube.Contesta, "_dice", lambda yo, *x: (ocupado.append(yo.turno.locked()), dice(yo, *x)))
    assert servidor.post("/vuelta").status_code == 200 and ocupado == [False]


@pytest.mark.parametrize("fallas, gravedad, sale", [([], "INFO", 0), (["alimentos: x", "el Tablero: y"], "ERROR", 1)])
def test_el_registro_es_una_linea_con_su_gravedad(monkeypatch, capsys, fallas, gravedad, sale):
    monkeypatch.setattr(nube, "ensayo", lambda _c: {"fallas": fallas, "fuentes": 46, "faltan": ["a\nb"], "alimentos": []})
    assert nube.main(["--ensayo"]) == sale
    (linea,) = capsys.readouterr().out.splitlines()
    dice = json.loads(linea)
    assert dice["severity"] == gravedad and dice["message"] == ("; ".join(fallas) or "bien: faltan 1 de 46 fuentes del Tablero y 0 de Alimentos")


# --- Con qué código -----------------------------------------------------------------------------------------------------------

DICE = "import json, os; print(json.dumps({'fallas': [], 'message': 'bien', 'quien': %r, 'programa': os.environ['ENSO_PROGRAMA'], 'clave': os.environ.get('TABLERO_NUBE_TOKEN')}))"


def _git(donde: Path, *orden: str) -> str:
    quien = ("-c", "user.name=x", "-c", "user.email=x@x", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null")
    return subprocess.run(["git", "-C", str(donde), *quien, *orden], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repositorio(servidor, tmp_path, monkeypatch):
    """Un repositorio de verdad en el disco, con otro programa en ``main``, que ``pone`` aprueba si no se le dice que no; el de la instalación dice «viejo»."""
    repo = tmp_path / "repo"
    (repo / "python/tools").mkdir(parents=True)
    (repo / "public").mkdir()
    (repo / "public/pesado.bin").write_bytes(b"x" * 1000)
    for n in nube.BIBLIOTECAS:
        shutil.copy(RAIZ / "python" / n, repo / "python")
    _git(tmp_path, "init", "-q", "-b", "main", str(repo))
    _git(repo, "config", "uploadpack.allowFilter", "true")
    _git(repo, "config", "uploadpack.allowAnySHA1InWant", "true")  # como GitHub

    def pone(cuerpo: str, aprueba: bool = True, **otros: str) -> str:
        (repo / "python/tools/tablero_nube.py").write_text(cuerpo)
        for n, x in otros.items():
            (repo / "python" / f"{n}.txt").write_text(x)
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "x")
        commit = _git(repo, "rev-parse", "HEAD")
        if aprueba:
            monkeypatch.setenv(nube.APROBADO, commit)
        return commit
    _hijo(tmp_path, monkeypatch, DICE % "viejo")
    monkeypatch.setattr(nube, "REPO", f"file://{repo}")
    monkeypatch.setenv(nube.SECRETO, CLAVE)
    monkeypatch.setenv(nube.INSTALADO, "0" * 40)
    return pone


def test_lo_que_entra_a_main_no_corre_hasta_que_se_aprueba(repositorio, servidor, monkeypatch):
    """Quien cambia ``main`` no cambia lo que corre en Google, ni recibe la clave."""
    repositorio(DICE % "malo", aprueba=False)
    for aprobado in (None, "", "0" * 40):
        if aprobado is not None:
            monkeypatch.setenv(nube.APROBADO, aprobado)
        dice = servidor.post("/vuelta").json()
        assert (dice["quien"], dice["programa"]) == ("viejo", "programa 000000000, el de la instalación"), aprobado
    bueno = repositorio(DICE % "bueno")
    repositorio(DICE % "malo", aprueba=False)
    dice = servidor.post("/vuelta").json()
    assert (dice["quien"], dice["programa"]) == ("bueno", f"programa {bueno[:9]}, aprobado")


@pytest.mark.parametrize("raro", [lambda c: "main", lambda c: "HEAD", lambda c: c[:12], lambda c: c.upper(), lambda c: f"{c}0", lambda c: "--upload-pack=touch x", lambda c: f"{c}\nmain"])
def test_solo_vale_un_commit_entero(repositorio, servidor, monkeypatch, raro):
    """Una rama o un número cortado pueden pasar a ser otro código después de aprobarlos."""
    commit = repositorio(DICE % "nuevo")
    monkeypatch.setenv(nube.APROBADO, raro(commit))
    dice = servidor.post("/vuelta").json()
    assert dice["quien"] == "viejo" and dice["programa"] == f"{nube.VIEJO}: ENSO_APROBADO no es un commit entero, de 40 letras y números"


def test_un_commit_que_no_existe_no_corre_otro_en_su_lugar(repositorio, servidor, monkeypatch):
    repositorio(DICE % "nuevo")
    monkeypatch.setenv(nube.APROBADO, "a" * 40)
    dice = servidor.post("/vuelta").json()
    assert dice["quien"] == "viejo" and dice["programa"].startswith(f"{nube.VIEJO}: ")


def test_al_aprobar_otro_la_vuelta_siguiente_lo_corre_y_dice_cual(repositorio, servidor):
    uno = repositorio(DICE % "uno")
    assert {k: v for k, v in servidor.post("/vuelta").json().items() if k in ("quien", "programa", "clave")} == {"quien": "uno", "programa": f"programa {uno[:9]}, aprobado", "clave": CLAVE}
    dos = repositorio(DICE % "dos")
    assert servidor.post("/vuelta").json()["programa"] == f"programa {dos[:9]}, aprobado" and uno != dos


@pytest.mark.parametrize("cuerpo, otros, por", [
    ("import no_existe", {}, "no arranca"),
    (DICE % "nuevo", {"requirements": "otra==1\n"}, "pide otras bibliotecas: hay que correr instala.sh")])
def test_si_el_codigo_aprobado_no_sirve_corre_el_de_la_instalacion_y_dice_por_que(repositorio, servidor, cuerpo, otros, por):
    repositorio(cuerpo, **otros)
    dice = servidor.post("/vuelta")
    assert dice.status_code == 200 and dice.json()["quien"] == "viejo" and dice.json()["programa"].startswith(f"{nube.VIEJO}: ") and por in dice.json()["programa"]


def test_si_github_no_contesta_o_tarda_corre_el_de_la_instalacion(repositorio, servidor, monkeypatch, tmp_path):
    repositorio(DICE % "nuevo")
    monkeypatch.setattr(nube, "REPO", "file:///no-existe")
    assert servidor.post("/vuelta").json()["quien"] == "viejo"
    lento = tmp_path / "bin/git"
    lento.parent.mkdir()
    lento.write_text("#!/bin/sh\nexec sleep 30\n")
    lento.chmod(0o755)
    monkeypatch.setenv("PATH", f"{lento.parent}:{os.environ['PATH']}")
    monkeypatch.setattr(nube, "CODIGO_S", 1)
    empezo = time.monotonic()
    assert "GitHub no lo dio en 1 segundos" in servidor.post("/vuelta").json()["programa"]
    assert time.monotonic() - empezo < 6, "no se espera más de lo que se dice"


def test_una_vuelta_que_falla_con_el_codigo_aprobado_no_se_repite_con_el_otro(repositorio, servidor):
    """Que una fuente falle no es culpa del código: repetir serían dos lecturas a las mismas instituciones."""
    repositorio("import json; print(json.dumps({'fallas': ['no llegó'], 'message': 'no llegó', 'quien': 'nuevo'}))")
    dice = servidor.post("/vuelta")
    assert dice.status_code == 500 and dice.json()["quien"] == "nuevo"


def test_git_no_recibe_la_clave_y_se_presenta_con_el_nombre_de_siempre(monkeypatch, tmp_path):
    espia = tmp_path / "git"
    espia.write_text('#!/bin/sh\necho "$TABLERO_NUBE_TOKEN|$*"\n')
    espia.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    monkeypatch.setenv(nube.SECRETO, CLAVE)
    assert nube._git("x", hasta=time.monotonic() + 5) == f"|-c http.userAgent={nube.UA} x"


def test_bajar_el_codigo_y_la_vuelta_caben_en_lo_que_espera_google():
    assert nube.CODIGO_S + nube.ARRANCA_S + nube.TOPE_S < 600


def test_se_baja_todo_lo_que_copia_el_contenedor():
    """Una carpeta nueva en el Dockerfile que aquí falte no llegaría a la vuelta."""
    for de, _ in _copias():
        assert any(fnmatch.fnmatch(f"/{de}", f"{c}*" if c.endswith("/") else c) or f"/{de}/" == c for c in nube.CARPETAS), de


@pytest.mark.parametrize("programa, gravedad", [("programa abc1234", "INFO"), (f"{nube.VIEJO}: GitHub no contestó", "WARNING")])
def test_el_registro_avisa_si_los_lectores_son_los_de_la_instalacion(monkeypatch, programa, gravedad):
    monkeypatch.setenv(nube.PROGRAMA, programa)
    dice = nube._linea({"fuentes": 46, "faltan": [], "alimentos": []}, 3)
    assert dice["severity"] == gravedad and dice["message"].endswith(f"; {programa}")


def _copias() -> list[tuple[str, str]]:
    """Cada (de dónde, a dónde) de las líneas COPY."""
    lineas = re.findall(r"^COPY (.+)$", (RAIZ / "nube/tablero/Dockerfile").read_text(), re.M)
    return [(de, x.split()[-1]) for x in lineas for de in x.split()[:-1]]


def _copia(ruta: Path, a: Path) -> None:
    if ruta.is_dir():
        shutil.copytree(ruta, a, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    else:
        a.mkdir(parents=True, exist_ok=True)
        shutil.copy(ruta, a)


def test_lo_que_se_copia_viaja():
    """``.dockerignore`` deja pasar solo lo que nombra: con uno menos, el contenedor no se arma."""
    pasa = (RAIZ / "nube/tablero/Dockerfile.dockerignore").read_text().splitlines()
    assert {f"!{de}" for de, _ in _copias() if "requirements" not in de} <= set(pasa) and "!python/requirements*.txt" in pasa


def test_el_contenedor_lleva_todo_lo_que_el_programa_importa(tmp_path):
    """Se copia lo que dice el Dockerfile a una carpeta vacía y se importa desde ahí."""
    for de, a in _copias():
        for ruta in RAIZ.glob(de):
            _copia(ruta, tmp_path / a)
    limpio = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    r = subprocess.run([sys.executable, "-c", "import enso.tablero.externo, tools.alimentos_refresca, tools.tablero_nube as n; print(n.RAIZ)"],
                       cwd=tmp_path / "python", capture_output=True, text=True, timeout=60, env=limpio)
    assert r.stdout.strip() == str(tmp_path), r.stderr
    leidos = subprocess.run([sys.executable, str(tmp_path / "docs/tablero/contrato/validar.py"), "externo", str(tmp_path / "docs/tablero/contrato/ejemplos/externo.json")],
                            capture_output=True, text=True, timeout=60, env=limpio)
    assert leidos.returncode == 0, leidos.stdout
