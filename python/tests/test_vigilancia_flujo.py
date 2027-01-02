"""La ronda de la vigilancia por la red (con un servidor de mentira), la carpeta que deja y su flujo, vigilancia-fuentes.yml.

Los pasos que abren y guardan la rama se corren de verdad, contra un repositorio de mentira en el disco.
"""

from __future__ import annotations

import gzip
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
import yaml

from enso import vigilancia as V
from enso.nombre import UA
from enso.reach import Robots
from tools import vigila_fuentes as T

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads(T.CONFIG.read_text(encoding="utf-8"))
AHORA = datetime(2026, 12, 24, 15, 0, tzinfo=timezone.utc)
CAPA = {"totalFeatures": 1, "features": [{"properties": {"fecha": "2026-12-24Z"}, "geometry": {"type": "Point", "coordinates": [-77, -12]}}]}
SIN_REGLAS = httpx.Response(404)


@pytest.fixture(autouse=True)
def sin_pausas(monkeypatch):
    esperas = []
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr("enso.reach.time.sleep", esperas.append)
    return esperas


def pidiendo(url: str, contesta, robots_txt=SIN_REGLAS, cabeceras=None):
    """Lo que devuelve ``pide`` y las direcciones que llegaron al servidor."""
    vistas = []

    def servidor(request):
        vistas.append(request)
        return robots_txt if request.url.path == "/robots.txt" else contesta(request)
    with httpx.Client(transport=T.ConTope(httpx.MockTransport(servidor)), headers={"User-Agent": UA}) as c:
        return T.pide(c, Robots(c), url, cabeceras or {}), [r for r in vistas if r.url.path != "/robots.txt"]


# --- Un pedido ----------------------------------------------------------------------------------------------------------------

def test_pide_una_vez_con_el_nombre_del_observatorio_y_la_marca_de_lo_que_ya_tiene():
    r, vistas = pidiendo("https://a.org/x", lambda q: httpx.Response(200, json=CAPA, headers={"ETag": "z"}), cabeceras={"If-None-Match": "y"})
    assert (r.estado, json.loads(r.cuerpo), r.negada, r.error) == (200, CAPA, "", "") and V.header(r.cabeceras, "etag") == "z"
    assert [(v.headers["user-agent"], v.headers["if-none-match"]) for v in vistas] == [(UA, "y")]


def test_un_fallo_no_se_reintenta():
    r, vistas = pidiendo("https://a.org/x", lambda q: httpx.Response(503))
    assert r.estado == 503 and len(vistas) == 1

    def corta(q):
        raise httpx.ConnectError("sin ruta")
    r, vistas = pidiendo("https://a.org/x", corta)
    assert (r.estado, r.error, r.negada) == (None, "ConnectError: sin ruta", "") and len(vistas) == 1


def test_lo_que_robots_txt_prohibe_no_se_pide_y_cuenta_como_un_no():
    r, vistas = pidiendo("https://a.org/x", lambda q: httpx.Response(200), httpx.Response(200, text="User-agent: *\nDisallow: /x"))
    assert r.negada == T.PROHIBIDO and vistas == []


def test_un_robots_txt_caido_no_es_un_no_y_esa_ronda_no_se_pide():
    r, vistas = pidiendo("https://a.org/x", lambda q: httpx.Response(200), httpx.Response(503))
    assert (r.negada, r.error) == ("", T.SIN_ROBOTS) and vistas == []


def test_una_verificacion_en_lugar_de_robots_txt_es_un_no_tambien_en_el_senamhi():
    reto = httpx.Response(403, headers={"cf-mitigated": "challenge"}, text="<html>Just a moment...</html>")
    r, vistas = pidiendo("https://idesep.senamhi.gob.pe/x", lambda q: httpx.Response(200), reto)
    assert "antirobots" in r.negada and vistas == []


def test_una_redireccion_prohibida_no_se_sigue():
    def contesta(q):
        return httpx.Response(302, headers={"location": "https://a.org/no"}) if q.url.path == "/x" else httpx.Response(200)
    r, vistas = pidiendo("https://a.org/x", contesta, httpx.Response(200, text="User-agent: *\nDisallow: /no"))
    assert r.negada == T.PROHIBIDO and [v.url.path for v in vistas] == ["/x"]


def test_al_senamhi_se_le_deja_un_segundo_entre_pedidos(sin_pausas):
    with httpx.Client(transport=httpx.MockTransport(lambda q: httpx.Response(404))) as c:
        robots = Robots(c)
        for _ in range(3):
            T.pide(c, robots, "https://idesep.senamhi.gob.pe/x", {})
    assert len(sin_pausas) == 2 and all(0.9 < s <= 2 for s in sin_pausas)


@pytest.mark.parametrize("sobra, pasa", [(0, True), (1, False)])
def test_una_respuesta_enorme_se_corta_contada_ya_descomprimida(monkeypatch, sobra, pasa):
    monkeypatch.setattr(T, "MAX_BYTES", 1000)
    cuerpo = gzip.compress(b"a" * (1000 + sobra))
    r, _ = pidiendo("https://a.org/x", lambda q: httpx.Response(200, headers={"content-encoding": "gzip"}, content=cuerpo))
    assert (r.cuerpo == b"a" * 1000, r.error) == ((True, "") if pasa else (False, "Pesado: pesa más de 1000 bytes"))


# --- La carpeta ------------------------------------------------------------------------------------------------------------------

def capa_o_nada(url, cabeceras):
    return V.Respuesta(200, json.dumps(CAPA).encode(), {"content-type": "application/json"}, ms=5) if "geoserver" in url else V.Respuesta(500)


def test_una_ronda_por_hora_y_un_archivo_por_dia(tmp_path):
    assert len(T.corre_ronda(tmp_path, CONFIG, AHORA, capa_o_nada)) == 14
    assert T.corre_ronda(tmp_path, CONFIG, AHORA + timedelta(minutes=30), capa_o_nada) is None      # el otro reloj de la misma hora
    assert len(T.corre_ronda(tmp_path, CONFIG, AHORA + timedelta(hours=10), capa_o_nada)) == 14      # ya es el día siguiente en UTC
    assert sorted(p.name for p in (tmp_path / "rondas").iterdir()) == ["2026-12-24.jsonl", "2026-12-25.jsonl"]
    T.corre_ronda(tmp_path, CONFIG, AHORA + timedelta(hours=11), capa_o_nada)
    filas = T.lee_filas(tmp_path)
    assert len(filas) == 42 and filas[0]["hora"] == "2026-12-24T15:00:00Z"


def test_cada_ronda_deja_el_resumen_y_las_muestras(tmp_path):
    for h in (0, 10):
        T.corre_ronda(tmp_path, CONFIG, AHORA + timedelta(hours=h), capa_o_nada)
    r = json.loads((tmp_path / "resumen.json").read_text(encoding="utf-8"))
    assert (r["inicio"], r["fin"], r["ultima_ronda"], len(r["fuentes"])) == ("2026-12-24T15:00:00Z", "2027-01-07T15:00:00Z", "2026-12-25T01", 10)
    assert "| Rayos observados por el satélite GOES-19 | 2 | 0.0 | faltan datos |" in (tmp_path / "resumen.md").read_text(encoding="utf-8")
    assert json.loads((tmp_path / "muestras/vias-vecinales.json").read_text(encoding="utf-8")) == V.muestra(json.dumps(CAPA).encode())


def test_despues_de_14_dias_no_se_pide_nada_y_la_carpeta_no_cambia(tmp_path):
    T.corre_ronda(tmp_path, CONFIG, AHORA, capa_o_nada)
    antes = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    def nunca(url, cabeceras):
        raise AssertionError(url)
    assert T.corre_ronda(tmp_path, CONFIG, AHORA + timedelta(days=14), nunca) is None
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == antes


def test_un_texto_que_utf8_no_puede_escribir_no_pierde_la_ronda(tmp_path):
    raro = V.Respuesta(200, b'{"features": [{"properties": {"a\\ud800": 1}, "geometry": null}]}', {"content-type": "application/json"})
    T.corre_ronda(tmp_path, CONFIG, AHORA, lambda u, c: raro)
    assert len(T.corre_ronda(tmp_path, CONFIG, AHORA + timedelta(hours=1), lambda u, c: raro)) == 14
    assert "a\ud800" in json.loads((tmp_path / "estado.json").read_text(encoding="utf-8"))["fuentes"]["vias-vecinales"]["campos"]


def test_un_json_con_miles_de_niveles_no_pierde_la_ronda(tmp_path):
    """Lo puede notar quien juzga la respuesta («empty») o quien la lee («ilegible»): de las dos maneras, esa fuente no contestó bien."""
    hondo = V.Respuesta(200, b"[" * 200_000, {"content-type": "application/json"})
    linea = V.Respuesta(200, b"latitude,longitude\n" + b"1" * 200_000, {"content-type": "text/csv"})      # una celda de más de 131.072 letras
    filas = T.corre_ronda(tmp_path, CONFIG, AHORA, lambda u, c: hondo if "geoserver" in u else linea if "firms" in u else V.Respuesta(500))
    clases = {f["id"]: f["clase"] for f in filas if f["estado"] == 200}
    assert len(filas) == 14 and not any(f["contesta"] for f in filas) and set(clases.values()) <= {"empty", "ilegible"}
    assert clases["fuego-noaa20"] == clases["fuego-noaa21"] == "ilegible"


def test_si_quien_lee_se_queda_sin_pila_esa_fuente_es_ilegible_y_la_ronda_sigue(tmp_path, monkeypatch):
    def sin_pila(cuerpo, ahora):
        raise RecursionError("demasiados niveles")
    monkeypatch.setitem(V.LECTORES, "capa", (sin_pila, "json"))
    filas = T.corre_ronda(tmp_path, CONFIG, AHORA, capa_o_nada)
    assert len(filas) == 14 and {f["clase"] for f in filas if f["estado"] == 200} == {"ilegible"}


def test_con_rondas_y_sin_su_estado_no_se_empieza_otra_vigilancia(tmp_path):
    T.corre_ronda(tmp_path, CONFIG, AHORA, capa_o_nada)
    (tmp_path / "estado.json").unlink()
    with pytest.raises(SystemExit, match="falta estado.json"):
        T.corre_ronda(tmp_path, CONFIG, AHORA + timedelta(hours=1), capa_o_nada)
    assert len(T.lee_filas(tmp_path)) == 14


def test_si_una_fuente_dice_que_no_la_corrida_sale_mal_ese_dia(tmp_path, capsys):
    assert T.avisa(tmp_path, CONFIG, AHORA) == 0                                    # todavía no empieza
    T.corre_ronda(tmp_path, CONFIG, AHORA, lambda u, c: V.Respuesta(403) if "vial_nacional" in u else V.Respuesta(500))
    assert T.avisa(tmp_path, CONFIG, AHORA + timedelta(hours=1)) == 1
    assert capsys.readouterr().out == (
        "::error::Una fuente dijo que no: quebradas-via-nacional, falta probar desde el Perú: HTTP 403 desde la nube. Se quedan sin comparación: "
        "vias-departamentales, vias-vecinales, pueblos-expuestos, colegios-expuestos\n")
    assert T.avisa(tmp_path, CONFIG, AHORA + timedelta(days=1)) == 0
    pasos = [p.get("name") for p in FLUJO["jobs"]["ronda"]["steps"]]
    assert pasos[-3:] == ["Las rondas", "Guardar el archivo", "Avisar si una fuente dijo que no"]


def test_lo_que_escribe_la_fuente_no_es_una_orden_para_github():
    fila = {"id": "x", "contesta": False, "estado": 200, "clase": "ilegible", "bytes": 1, "filas": None, "fecha": None, "motivo": "a\n::error::b"}
    assert "\n" not in T.en_linea(fila)


def test_main_resumen_rehace_el_resumen_sin_red(tmp_path):
    T.corre_ronda(tmp_path, CONFIG, AHORA, capa_o_nada)
    (tmp_path / "resumen.md").unlink()
    assert T.main(["resumen", "--archivo", str(tmp_path)]) == 0
    assert (tmp_path / "resumen.md").read_text(encoding="utf-8").startswith("# Vigilancia de fuentes")


# --- El flujo ----------------------------------------------------------------------------------------------------------------------

FLUJO = yaml.safe_load((ROOT / ".github/workflows/vigilancia-fuentes.yml").read_text(encoding="utf-8"))


def _paso(nombre: str) -> dict:
    return next(p for p in FLUJO["jobs"]["ronda"]["steps"] if p.get("name") == nombre)


def test_en_un_pr_no_se_pide_nada_a_ninguna_fuente_y_en_main_no_se_corta_una_ronda():
    ronda, pruebas = FLUJO["jobs"]["ronda"], FLUJO["jobs"]["pruebas"]
    assert ronda["if"] == "github.event_name != 'pull_request' && github.ref == 'refs/heads/main'"
    assert "vigila_fuentes" not in json.dumps(pruebas)
    assert ronda["concurrency"] == {"group": "vigilancia-fuentes", "cancel-in-progress": False}
    # La espera más larga y dos rondas en que ninguna fuente contesta caben en el plazo.
    assert "--turnos 2 " in _paso("Las rondas")["run"]
    assert ronda["timeout-minutes"] * 60 > T.ESPERA_MAX_S + 2 * len(CONFIG["fuentes"]) * T.PLAZO_S


def _flujos_con_horario() -> set[str]:
    flujos = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in (ROOT / ".github/workflows").glob("*.yml")]
    return {f["name"] for f in flujos if "schedule" in f[True]}


def test_la_mueve_el_final_de_las_corridas_que_el_proyecto_ya_hace_en_main():
    """Con el tablero solo no alcanza: desde que Google Cloud hace sus lecturas, en GitHub corre de 4 a 7 veces al día."""
    mueve = dict(FLUJO[True]["workflow_run"])
    quienes = set(mueve.pop("workflows"))
    assert mueve == {"types": ["completed"], "branches": ["main"]}
    assert {"tablero", "tablero-prospectiva", "observatory"} <= quienes
    assert FLUJO["name"] not in quienes, "se llamaría a sí misma sin parar"
    # GitHub no avisa si un nombre no existe: la ronda dejaría de correr sin decir nada. Y un flujo sin horario no da horas fijas.
    assert quienes <= _flujos_con_horario()


class Reloj:
    """Un reloj que solo avanza cuando se espera."""

    def __init__(self, ahora: datetime):
        self.ahora, self.esperas = ahora, []

    def __call__(self) -> datetime:
        return self.ahora

    def espera(self, s: float) -> None:
        self.esperas.append(s)
        self.ahora += timedelta(seconds=s)


@pytest.mark.parametrize("empieza, espera_s", [((15, 45), 960), ((15, 30), 1860), ((15, 59), 120)])
def test_en_la_segunda_media_hora_mide_tambien_la_siguiente(tmp_path, empieza, espera_s):
    reloj = Reloj(AHORA.replace(hour=empieza[0], minute=empieza[1]))
    T.turnos(2, tmp_path, lambda a: T.corre_ronda(tmp_path, CONFIG, a, capa_o_nada), reloj, reloj.espera)
    assert reloj.esperas == [espera_s]
    assert {f["hora"][11:16] for f in T.lee_filas(tmp_path)} == {f"15:{empieza[1]:02}", "16:01"}


@pytest.mark.parametrize("minuto", [0, 29])
def test_en_la_primera_media_hora_no_ocupa_una_maquina_esperando(tmp_path, minuto):
    """La hora siguiente le toca a la corrida que viene, que llega antes de que termine."""
    reloj = Reloj(AHORA.replace(minute=minuto))
    T.turnos(2, tmp_path, lambda a: T.corre_ronda(tmp_path, CONFIG, a, capa_o_nada), reloj, reloj.espera)
    assert reloj.esperas == [] and len({f["hora"] for f in T.lee_filas(tmp_path)}) == 1


def test_terminados_los_14_dias_no_se_espera_a_la_hora_siguiente(tmp_path, capsys):
    empieza = AHORA + timedelta(minutes=45)      # en la segunda media hora, cuando sí esperaría
    T.corre_ronda(tmp_path, CONFIG, empieza, capa_o_nada)
    reloj = Reloj(empieza + timedelta(days=14))
    T.turnos(2, tmp_path, lambda a: T.corre_ronda(tmp_path, CONFIG, a, capa_o_nada), reloj, reloj.espera)
    assert reloj.esperas == [] and capsys.readouterr().out == "Esta hora ya se midió, o los 14 días terminaron.\n"


def test_la_llave_de_escritura_solo_existe_al_guardar():
    assert FLUJO["permissions"] == {"contents": "read"}
    assert FLUJO["jobs"]["ronda"]["permissions"] == {"contents": "write"} and "permissions" not in FLUJO["jobs"]["pruebas"]
    assert _paso("Guardar el archivo")["if"] == "always()"      # lo que midió la primera ronda no se pierde si falla la segunda


def test_ningun_otro_paso_tiene_una_llave_a_mano():
    pasos = [p for t in FLUJO["jobs"].values() for p in t["steps"]]
    assert [p["with"]["persist-credentials"] for p in pasos if "actions/checkout" in p.get("uses", "")] == [False, False]
    assert [p.get("name") for p in pasos if re.search(r"github\.token|secrets\.", json.dumps(p))] == ["Guardar el archivo"]


def _git(donde: Path, *orden: str) -> str:
    return subprocess.run(["git", "-c", "init.defaultBranch=main", "-c", "user.name=p", "-c", "user.email=p@p.test", *orden],
                          cwd=donde, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def remoto(tmp_path):
    origen, semilla = tmp_path / "origen.git", tmp_path / "semilla"
    _git(tmp_path, "init", "-q", "--bare", str(origen))
    _git(tmp_path, "init", "-q", str(semilla))
    (semilla / "README.md").write_text("código", encoding="utf-8")
    _git(semilla, "add", "-A")
    _git(semilla, "commit", "-qm", "inicio")
    _git(semilla, "push", "-q", str(origen), "HEAD:main")
    return origen


def _corre_paso(nombre: str, temporal: Path, donde: Path) -> subprocess.CompletedProcess:
    entorno = {**os.environ, "RUNNER_TEMP": str(temporal), "TOKEN": "llave", "GIT_CONFIG_GLOBAL": "/dev/null"}
    orden = re.sub(r"sleep \$\(.*?\)\)", "sleep 0", _paso(nombre)["run"])
    return subprocess.run(["bash", "-e", "-c", orden], cwd=donde, env=entorno, capture_output=True, text=True, timeout=60)


def _hora(remoto: Path, base: Path, ahora: datetime) -> subprocess.CompletedProcess:
    """Una corrida del flujo: copia limpia del código, abre la rama, una ronda y guarda."""
    base.mkdir()
    copia = base / "copia"
    _git(base, "clone", "-q", "--depth=1", f"file://{remoto}", str(copia))
    abre = _corre_paso("Abrir el archivo", base, copia)
    assert abre.returncode == 0, abre.stderr
    T.corre_ronda(base / "vigilancia", CONFIG, ahora, capa_o_nada)
    return _corre_paso("Guardar el archivo", base, base / "vigilancia")


def test_la_primera_hora_crea_la_rama_la_segunda_sigue_su_cuenta_y_la_repetida_no_agrega_nada(remoto, tmp_path):
    for n, minutos in enumerate((0, 60, 90)):
        assert _hora(remoto, tmp_path / f"h{n}", AHORA + timedelta(minutes=minutos)).returncode == 0
    assert _git(remoto, "ls-tree", "--name-only", "data-vigilancia").split() == ["estado.json", "muestras", "resumen.json", "resumen.md", "rondas"]
    assert _git(remoto, "rev-list", "--count", "data-vigilancia") == "2"
    assert json.loads(_git(remoto, "show", "data-vigilancia:estado.json"))["inicio"] == "2026-12-24T15:00:00Z"
    assert _git(remoto, "log", "-1", "--format=%an", "main") == "p"


def test_si_no_se_puede_subir_la_corrida_falla_y_lo_dice(remoto, tmp_path):
    gancho = remoto / "hooks" / "pre-receive"
    gancho.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    gancho.chmod(0o755)
    r = _hora(remoto, tmp_path / "h", AHORA)
    assert r.returncode == 1 and "::error::No se pudo subir a data-vigilancia" in r.stdout and "llave" not in r.stdout + r.stderr


@pytest.mark.parametrize("en_github, lugar", [("true", "la nube"), ("", "otra computadora")])
def test_cada_medicion_dice_desde_donde_y_con_que_nombre_se_pidio(tmp_path, monkeypatch, en_github, lugar):
    monkeypatch.setenv("GITHUB_ACTIONS", en_github)
    T.corre_ronda(tmp_path, CONFIG, AHORA, lambda u, c: V.Respuesta(403) if "vial_nacional" in u else V.Respuesta(500))
    assert {(f["lugar"], f["nombre"]) for f in T.lee_filas(tmp_path)} == {(lugar, UA)}
    guardado = json.loads((tmp_path / "resumen.json").read_text(encoding="utf-8"))["por_probar"]["quebradas-via-nacional"]
    assert (guardado["lugar"], guardado["nombre"]) == (lugar, UA)
