"""El disparo de las 0:20 en el equipo del Perú: cuándo toca, qué se pide y qué queda. Nada sale a la red."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest
from noche_muestra import DIRECCION, GRIFO, RAZON, RUC, TOTAL, excel, filas

from enso.tablero import combustibles_noche as cuentas
from enso.tablero.combustibles_precios import LecturaCaida
from tools import collector_check as chk
from tools import collector_kit as kit
from tools import collector_noche as noche
from tools import collector_schedule as sched
from tools import collector_service as svc
from tools import combustibles_noche as herramienta
from tools import peru_collector as pc

LIMA, CLAVE = ZoneInfo("America/Lima"), "github_pat_inventada_0123456789"
ARCHIVO = "https://www.osinergmin.gob.pe/seccion/centro_documental/hidrocarburos/SCOP/SCOP-DOCS/2026/Ultimos-Precios-Registrados-EVPC.xlsx"
PAGINA = '<a href="/seccion/centro_documental/hidrocarburos/SCOP/SCOP-DOCS/2026/Ultimos-Precios-Registrados-EVPC.xlsx">EVPC</a>'
ENCENDIDA = {"activo": True, "equipo": True}
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="en Windows no hay disparo de las 0:20")


def lima(*cuando: int) -> datetime:
    return datetime(*cuando, tzinfo=LIMA)


def git(donde: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=donde, check=True, capture_output=True, text=True).stdout


class Red:
    """GitHub y OSINERGMIN inventados. ``pedidos``: lo que se le pidió a OSINERGMIN, en orden."""

    def __init__(self, remoto: Path, libro: bytes):
        self.remoto, self.pedidos, self.esperas, self.interruptor = remoto, [], [], lambda: ENCENDIDA
        self.sirve = {noche.PAGINA: {"status": 200, "body": PAGINA.encode()}, ARCHIVO: {"status": 200, "body": libro}}

    def baja(self, url: str, tope: int) -> dict:
        self.pedidos.append(url)
        r = self.sirve[url]
        if isinstance(r, BaseException):
            raise r
        return r

    def equipo(self) -> noche.Equipo:
        return noche.Equipo(lambda: self.interruptor(), self.baja, f"file://{self.remoto}", self.esperas.append)


@pytest.fixture
def casa(tmp_path, monkeypatch):
    for k in [k for k in os.environ if k.startswith(("ENSO_", "GIT_"))]:
        monkeypatch.delenv(k)
    monkeypatch.setenv("GITHUB_TOKEN", CLAVE)
    monkeypatch.setenv("ENSO_GLP_NOCHE", str(tmp_path / "espera"))
    (tmp_path / "casa").mkdir()
    return tmp_path / "casa"


@pytest.fixture
def red(tmp_path):
    """La rama, con lo que dejó el lector de precios. El Excel se cuenta con el reloj de verdad: por eso es de hace un rato, o de anoche si
    todavía no es mediodía, porque un registro de la mañana cuenta como posterior a la noche."""
    remoto = tmp_path / "remoto"
    git(tmp_path, "init", "-q", "--bare", str(remoto))
    semilla = tmp_path / "semilla"
    git(tmp_path, "init", "-q", "-b", "data-combustibles", str(semilla))
    (semilla / "precios.json").write_text("{}", encoding="utf-8")
    git(semilla, "add", ".")
    git(semilla, "-c", "user.name=p", "-c", "user.email=p@example.org", "commit", "-qm", "precios")
    git(semilla, "push", "-q", f"file://{remoto}", "data-combustibles")
    hace_poco = datetime.now(LIMA).replace(tzinfo=None, microsecond=0) - timedelta(minutes=20)
    if hace_poco.hour < 12:
        hace_poco = (hace_poco - timedelta(days=1)).replace(hour=23, minute=40)
    return Red(remoto, excel(tmp_path / "e.xlsx", filas(hace_poco, {"0401": 19})).read_bytes())


AHORA = lima(2027, 3, 6, 0, 20)


def corre(casa, red, ahora=AHORA) -> dict:
    assert svc.cuenta_la_noche(casa, ahora, red.equipo()) is True
    return svc.read_state(casa).get("glp_noche") or {}


# --- cuándo ----------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("ahora, si", [((2027, 3, 6, 0, 4), False), ((2027, 3, 6, 0, 5), True), ((2027, 3, 6, 0, 20), True), ((2027, 3, 6, 11, 59), True),
                                       ((2027, 3, 6, 12, 0), False), ((2027, 3, 6, 21, 0), False), ((2027, 3, 5, 23, 59), False)])
def test_toca_desde_las_0_05_hasta_el_mediodia(ahora, si):
    assert noche.toca({}, lima(*ahora)) is si


@pytest.mark.parametrize("ahora, cual", [((2027, 3, 6, 0, 20), "2027-03-05"), ((2028, 1, 1, 0, 20), "2027-12-31"), ((2028, 3, 1, 9, 0), "2028-02-29")])
def test_la_noche_es_la_que_acaba_de_terminar(ahora, cual):
    assert noche.noche_de(lima(*ahora)) == cual


def test_el_disparo_de_las_0_20_esta_en_la_misma_tarea(monkeypatch):
    puestas = []
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sched, "install_launchd", lambda python, root, times: puestas.extend(times) or "ok")
    sched.install("/x/python")
    assert puestas == [f"{t}" for t in sched.disparos()] and len(puestas) == 7
    assert sched.disparos("21:00", LIMA) == ["21:00", "21:30", "22:00", "22:30", "23:00", "23:30", "00:20"]
    assert sched.disparos("21:00", ZoneInfo("Europe/Madrid"), date(2027, 1, 10))[-1] == "06:20"
    assert sched.disparos("21:50", LIMA).count("00:20") == 1


# --- lo que hace -----------------------------------------------------------------------------------------------------------------

def se_filtro(texto: str) -> list[str]:
    return [ajeno for ajeno in (RUC, RAZON, DIRECCION, GRIFO, CLAVE) if ajeno in texto]


def test_cuenta_sube_solo_numeros_y_no_toca_lo_demas_de_la_rama(casa, red, tmp_path, monkeypatch, capfd):
    monkeypatch.setattr(noche, "_cuenta", con_reloj(date(2027, 3, 6)))
    hecho = corre(casa, red)
    assert hecho["motivo"] is None and "1 noches en data-combustibles" in hecho["dice"], hecho
    assert f"GLP de la noche del 2027-03-05: ok — {hecho['dice']}" in svc.status_text(casa)
    assert red.pedidos == [noche.PAGINA, ARCHIVO]
    texto = git(red.remoto, "show", "data-combustibles:glp-noche.json")
    (una,) = cuentas.abre(texto).values()
    assert sum(una["lugares"]["PE"]) == TOTAL and una["lugares"]["0401"][4] == 19
    assert git(red.remoto, "show", "data-combustibles:precios.json") == "{}"
    assert git(red.remoto, "log", "-1", "--format=%an %ae %cn", "data-combustibles").strip() == f"{noche.QUIEN} {noche.CORREO} {noche.QUIEN}"
    todo = texto + svc.status_text(casa) + json.dumps(svc.read_state(casa)) + "".join(capfd.readouterr())
    assert se_filtro(todo) == []


def con_reloj(dia: date):
    """La cuenta de verdad, en otro proceso, creyendo que el primer día de subida ya pasó."""
    real = noche._cuenta
    programa = ("import sys; from datetime import date; from tools import combustibles_noche as h; "
                f"h.ABRE = date(2026, 1, 1) if date({dia.year}, {dia.month}, {dia.day}) >= h.ABRE else date(2999, 1, 1); sys.exit(h.main())")

    def cuenta(libro: bytes, remoto: str) -> str:
        corre_de_verdad = subprocess.run

        def otra(orden, **kw):
            return corre_de_verdad([orden[0], "-c", programa, *orden[3:]] if orden[1:2] == ["-m"] else orden, **kw)

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(noche.subprocess, "run", otra)
            return real(libro, remoto)
    return cuenta


def test_antes_del_15_de_febrero_cuenta_y_guarda_en_el_equipo_pero_no_sube(casa, red, tmp_path, monkeypatch):
    monkeypatch.setattr(noche, "_cuenta", con_reloj(herramienta.ABRE - timedelta(days=1)))
    assert corre(casa, red)["motivo"] is None
    assert len(list((tmp_path / "espera").glob("*.json"))) == 1
    assert git(red.remoto, "ls-tree", "--name-only", "data-combustibles").split() == ["precios.json"]


def test_el_excel_y_la_clave_se_borran_al_terminar_y_tambien_si_la_cuenta_falla(casa, red, tmp_path, monkeypatch):
    aparte = tmp_path / "temporales"
    aparte.mkdir()
    monkeypatch.setattr(noche.tempfile, "tempdir", str(aparte))
    assert corre(casa, red)["motivo"] is None
    red.sirve[ARCHIVO]["body"] = b"esto no es un Excel"
    hecho = corre(casa, red, AHORA + timedelta(days=1))
    assert hecho["motivo"] == "cuenta" and "GLP:" in hecho["dice"] and list(aparte.iterdir()) == []


def test_una_noche_se_pide_una_sola_vez(casa, red):
    for hora in (AHORA, AHORA + timedelta(hours=6), AHORA + timedelta(hours=20)):
        corre(casa, red, hora)
    assert len(red.pedidos) == 2
    corre(casa, red, AHORA + timedelta(days=1))
    assert len(red.pedidos) == 4


# --- lo que puede salir mal --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("dice", [{"activo": False, "equipo": True}, {"activo": True, "equipo": False}, {"activo": True}, {"activo": 1, "equipo": 1}])
def test_apagada_en_github_no_pide_nada(casa, red, dice):
    red.interruptor = lambda: dice
    assert corre(casa, red)["motivo"] == "apagada" and red.pedidos == []


def test_sin_github_no_pide_nada_y_esa_noche_puede_intentarlo_otra_vez(casa, red):
    def sin_red():
        raise httpx.ConnectError("sin red")
    red.interruptor = sin_red
    assert corre(casa, red)["motivo"] == "github" and red.pedidos == [] and red.esperas == [30, 30]
    red.interruptor = lambda: ENCENDIDA
    assert corre(casa, red, AHORA + timedelta(hours=7))["motivo"] is None


@pytest.mark.parametrize("cual", [noche.PAGINA, ARCHIVO])
@pytest.mark.parametrize("respuesta", [{"status": 403, "body": b"no"}, {"status": 401}, {"status": 429, "body": b""}, {"status": 200, "class": "challenge", "body": b"x"}])
def test_una_negativa_descansa_siete_dias(casa, red, cual, respuesta):
    antes, red.sirve[cual] = red.sirve[cual], respuesta
    assert corre(casa, red)["motivo"] == "negado"
    pedidos = len(red.pedidos)
    red.sirve[cual] = antes
    for dias in range(1, 7):
        assert corre(casa, red, AHORA + timedelta(days=dias))["motivo"] == "negado"
    assert len(red.pedidos) == pedidos
    assert corre(casa, red, AHORA + timedelta(days=7))["motivo"] is None


@pytest.mark.parametrize("respuesta", [{"status": 500, "body": b"error"}, {"status": 404, "body": b"no esta"}, {"status": None, "class": "robots", "body": b""}, {"status": 200, "body": b""}])
def test_un_error_del_servidor_espera_a_la_noche_siguiente(casa, red, respuesta):
    antes, red.sirve[ARCHIVO] = red.sirve[ARCHIVO], respuesta
    assert corre(casa, red)["motivo"] == "red" and len(red.pedidos) == 2
    red.sirve[ARCHIVO] = antes
    assert corre(casa, red, AHORA + timedelta(hours=3))["motivo"] == "red" and len(red.pedidos) == 2
    assert corre(casa, red, AHORA + timedelta(days=1))["motivo"] is None


@pytest.mark.parametrize("href", ["https://otro.example/Ultimos-Precios-Registrados-EVPC.xlsx", "http://www.osinergmin.gob.pe/Ultimos-Precios-Registrados-EVPC.xlsx",
                                  "https://malosinergmin.gob.pe/Ultimos-Precios-Registrados-EVPC.xlsx", "/otro-archivo.xlsx",
                                  "https://osinergmin.gob.pe@otro.example/Ultimos-Precios-Registrados-EVPC.xlsx"])
def test_solo_se_baja_el_excel_que_sigue_en_osinergmin(casa, red, href):
    red.sirve[noche.PAGINA]["body"] = f'<a href="{href}">x</a>'.encode()
    assert corre(casa, red)["motivo"] == "mudado" and red.pedidos == [noche.PAGINA]


def test_el_enlace_puede_venir_entero_o_con_entidades():
    assert noche.enlace(PAGINA) == ARCHIVO
    assert noche.enlace('<A HREF="https://cdn.osinergmin.gob.pe/a?b=1&amp;c=/Ultimos-Precios-Registrados-EVPC.xlsx">') == \
        "https://cdn.osinergmin.gob.pe/a?b=1&c=/Ultimos-Precios-Registrados-EVPC.xlsx"


def test_lo_inesperado_no_lanza_ni_repite_un_texto_con_la_clave(casa, red):
    red.sirve[ARCHIVO] = RuntimeError(f"https://x:{CLAVE}@github.com")
    hecho = corre(casa, red)
    assert hecho["motivo"] == "cuenta" and hecho["dice"] == "RuntimeError"


def test_si_la_corrida_muere_esa_noche_no_se_pide_otra_vez(casa, red):
    red.sirve[ARCHIVO] = SystemExit(9)
    with pytest.raises(SystemExit):
        svc.cuenta_la_noche(casa, AHORA, red.equipo())
    assert svc.read_state(casa)["glp_noche"]["dice"] == "la corrida se interrumpió" and not svc.paths(casa)["lock"].exists()
    corre(casa, red, AHORA + timedelta(hours=1))
    assert len(red.pedidos) == 2


def test_si_el_equipo_se_apaga_no_empieza_la_recoleccion(casa, red, monkeypatch):
    antes = signal.getsignal(signal.SIGTERM)
    monkeypatch.setattr(red, "baja", lambda *a: os.kill(os.getpid(), signal.SIGTERM) or {"status": 200, "body": b"no llega aqui"})
    assert svc.cuenta_la_noche(casa, AHORA, red.equipo()) is False
    assert signal.getsignal(signal.SIGTERM) is antes
    assert en_main(monkeypatch, casa, False, "--programado") == (svc.EXIT_STOPPED, ["noche"])


def test_una_cuenta_colgada_se_corta(casa, red, monkeypatch):
    """launchd no dispara una tarea que sigue corriendo: una descarga eterna dejaría al equipo sin recolectar nunca más."""
    cortes = []

    class Reloj:
        daemon = False

        def __init__(self, segundos, corta):
            cortes.append(segundos)

        def start(self):
            cortes.append("empieza")

        def cancel(self):
            cortes.append("termina")

    monkeypatch.setattr(svc.threading, "Timer", Reloj)
    baja = red.baja
    monkeypatch.setattr(red, "baja", lambda *a: cortes.append("pide") or baja(*a))
    corre(casa, red)
    assert cortes == [30 * 60, "empieza", "pide", "pide", "termina"] and noche.ESPERA_S < 30 * 60


def test_con_otra_corrida_en_curso_no_pide_y_no_gasta_la_noche(casa, red):
    with svc.run_lock(casa):
        assert corre(casa, red) == {} and red.pedidos == []
    assert corre(casa, red)["motivo"] is None


def test_sin_clave_no_pide_nada(casa, red, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", " ")
    assert corre(casa, red) == {} and red.pedidos == []


# --- con lo demás del recolector -------------------------------------------------------------------------------------------------

def en_main(monkeypatch, casa, sigue: bool, *args: str) -> tuple[int, list[str]]:
    hecho = []
    monkeypatch.setenv("ENSO_HOME", str(casa))
    monkeypatch.setattr(svc, "prepare", lambda: {})
    monkeypatch.setattr(svc, "cuenta_la_noche", lambda: hecho.append("noche") or sigue)
    monkeypatch.setattr(svc, "run", lambda **kw: hecho.append("todo") or 0)
    return svc.main(list(args)), hecho


def test_solo_la_tarea_programada_cuenta_y_lo_hace_antes_de_recolectar(casa, monkeypatch):
    assert en_main(monkeypatch, casa, True, "--programado") == (0, ["noche", "todo"])
    assert en_main(monkeypatch, casa, True) == (0, ["todo"])
    assert en_main(monkeypatch, casa, True, "--programado", "--sin-subir") == (0, ["todo"])
    monkeypatch.setenv("ENSO_RELAY_REMOTE", "/x")
    assert en_main(monkeypatch, casa, True, "--programado") == (0, ["todo"])


def test_el_equipo_de_verdad_pide_una_vez_y_lee_el_interruptor_de_main(monkeypatch):
    vistos = []

    def red(pedido: httpx.Request) -> httpx.Response:
        vistos.append((str(pedido.url), pedido.headers.get("user-agent"), pedido.headers.get("authorization")))
        return httpx.Response(404) if pedido.url.path == "/robots.txt" else httpx.Response(503, text="ocupado")

    cliente = httpx.Client
    monkeypatch.setattr(pc.httpx, "Client", lambda **kw: cliente(**{**kw, "transport": httpx.MockTransport(red)}))
    monkeypatch.setattr(pc.time, "sleep", lambda s: None)
    monkeypatch.setattr(pc, "_published", lambda token, ruta, ref: httpx.Response(200, json={"ruta": ruta, "ref": ref}))
    de_verdad = noche.equipo(CLAVE)
    assert de_verdad.interruptor() == {"ruta": "config/glp-noche.json", "ref": "main"}
    assert de_verdad.remoto == f"https://x-access-token:{CLAVE}@github.com/{pc.REPO}.git"
    assert de_verdad.baja(ARCHIVO, 1000)["status"] == 503
    assert [u for u, _, _ in vistos].count(ARCHIVO) == 1
    assert {(quien, clave) for _, quien, clave in vistos} == {(pc.UA, None)}


def test_el_latido_lleva_la_noche_y_el_motivo_pero_ninguna_cuenta(casa, monkeypatch):
    idx = {"entries": [], "summary": "", "collector": {}}
    svc.write_state({"glp_noche": {"noche": "2027-03-05", "en": "x", "motivo": None, "dice": "1095 grifos"}}, casa)
    monkeypatch.setattr(pc, "collect", lambda snap: idx)
    svc.run(root=casa, do_push=False)
    assert idx["collector"]["glp_noche"] == {"noche": "2027-03-05", "motivo": None}


def test_el_kit_trae_lo_que_la_cuenta_necesita(tmp_path, casa):
    """Desde el kit descomprimido, sin el repositorio: cuenta un Excel de verdad."""
    ruta, _ = kit.build(tmp_path / "k")
    with zipfile.ZipFile(ruta) as z:
        z.extractall(tmp_path / "x")
    libro = excel(tmp_path / "e.xlsx", filas(datetime.now(LIMA).replace(tzinfo=None) - timedelta(minutes=20)))
    r = subprocess.run([sys.executable, "-m", "tools.combustibles_noche", str(libro), "--mira"], cwd=tmp_path / "x" / "recolector-peru" / "python",
                       capture_output=True, text=True)
    assert r.returncode == 0 and f"{TOTAL} grifos" in r.stdout, r.stderr


def test_el_interruptor_del_repositorio_se_entiende_y_dice_los_dos():
    ruta = Path(__file__).resolve().parents[2] / "config" / "glp-noche.json"
    assert set(json.loads(ruta.read_text(encoding="utf-8"))) == {"activo", "equipo"}
    assert herramienta.activo(ruta) in (True, False)


@pytest.mark.parametrize("texto", ['{"activo": true, "equipo": 1}', '{"equipo": true}', '{"activo": true, "otro": true}', '["activo"]'])
def test_un_interruptor_que_no_se_entiende_para_la_cuenta(tmp_path, texto):
    (tmp_path / "c.json").write_text(texto, encoding="utf-8")
    with pytest.raises(LecturaCaida):
        herramienta.activo(tmp_path / "c.json")


def test_la_verificacion_dice_tambien_el_disparo_de_las_0_20(casa, monkeypatch):
    try:
        with monkeypatch.context() as mp:
            mp.setenv("TZ", "America/Lima")
            time.tzset()
            dice = chk.check_timezone({})
    finally:
        time.tzset()
    assert dice.level == chk.OK and "23:30, 00:20 y al iniciar sesión" in dice.detail
