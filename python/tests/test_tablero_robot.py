"""El robot de cada hora: envío a la ingesta, flujo de GitHub Actions y vigilancia de las 3 horas."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import httpx
import pytest
import yaml

from enso import senamhi_idesep
from enso.news import FEEDS
from enso.senamhi_idesep import SHORT_TERM
from enso.tablero import ext_envio, ext_lento, externo
from enso.tablero.ext_envio import NoGuardado, destino, envia
from tests.test_tablero_externo import CORTE, FIXTURES

ROOT = Path(__file__).resolve().parents[2]
URL = "https://tablero.test/api/tablero/ingesta/externo"
HORA = "2026-12-24T15:00:00Z"
CUERPO = json.dumps({"schema": "tablero-externo/1", "generadoEn": HORA}).encode()
TOKEN = "t" * 40


class Ingesta:
    """Responde en orden lo que se le da: (código, cuerpo) o un error de red. El último se repite."""

    def __init__(self, *respuestas):
        self.respuestas, self.pedidos = list(respuestas), []

    def __call__(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        r = self.respuestas.pop(0) if len(self.respuestas) > 1 else self.respuestas[0]
        if isinstance(r, Exception):
            raise r
        return httpx.Response(r[0], json=r[1]) if isinstance(r[1], dict) else httpx.Response(r[0], text=r[1])


def manda(*respuestas):
    ingesta, esperas = Ingesta(*respuestas), []
    with httpx.Client(transport=httpx.MockTransport(ingesta)) as cliente:
        return envia(CUERPO, URL, TOKEN, cliente, esperas.append), ingesta.pedidos, esperas


BIEN = {"ok": True, "generadoEn": HORA}


def test_el_envio_lleva_el_token_y_la_huella_del_cuerpo():
    dicho, pedidos, _ = manda((201, BIEN))
    assert dicho == "guardado"
    assert pedidos[0].headers["Authorization"] == f"Bearer {TOKEN}"
    assert pedidos[0].headers["X-Tablero-Sha256"] == hashlib.sha256(pedidos[0].content).hexdigest()
    assert pedidos[0].content == CUERPO


def test_una_falla_pasajera_se_repite_y_un_repetido_esta_bien():
    dicho, pedidos, esperas = manda(httpx.ConnectError("x"), (502, "<html>"), (200, {**BIEN, "repetido": True}))
    assert (dicho, len(pedidos), esperas) == ("ya estaba guardado", 3, [2, 8])


@pytest.mark.parametrize("base, anota, dice", [
    ({"baseMB": 351.2}, "base_mb=351.2\n", "base del tablero: 351.2 MB de 500"),
    ({"baseMB": None}, "", "no dijo cuánto ocupa"),
    ({}, "", "no dijo cuánto ocupa"),
    ({"baseMB": "351\nsalida=0"}, "", "no dijo cuánto ocupa"),  # lo que llega de afuera no escribe otra salida del flujo
])
def test_lo_que_ocupa_la_base_llega_a_la_vigilancia_y_un_hueco_no_es_cero(tmp_path, monkeypatch, capsys, base, anota, dice):
    salida = tmp_path / "salida"
    salida.touch()
    monkeypatch.setenv("GITHUB_OUTPUT", str(salida))
    assert manda((201, {**BIEN, **base}))[0] == "guardado"
    assert (salida.read_text(encoding="utf-8"), dice in capsys.readouterr().out) == (anota, True)


@pytest.mark.parametrize("respuesta, porque, veces", [
    ((409, {"error": "Ya hay un documento igual de nuevo o más nuevo."}), "HTTP 409: Ya hay un documento", 1),
    ((401, {"error": "No autorizado."}), "HTTP 401", 1),
    ((503, {"error": "La ingesta no está configurada (TABLERO_INGESTA_TOKEN)."}), "no está configurada", 1),
    ((200, "<html>Cloudflare</html>"), "no es de la ingesta", 1),
    ((200, {"ok": True, "generadoEn": "2026-12-24T14:00:00Z"}), "HTTP 200", 1),
    ((201, {"generadoEn": HORA}), "HTTP 201", 1),
    ((302, "ingrese"), "HTTP 302", 1),
    ((500, "x"), "no respondió en 3 intentos", 3)])
def test_lo_que_no_quedo_guardado_se_dice(respuesta, porque, veces):
    ingesta = Ingesta(respuesta)
    with httpx.Client(transport=httpx.MockTransport(ingesta)) as c, pytest.raises(NoGuardado, match=re.escape(porque)) as e:
        envia(CUERPO, URL, TOKEN, c, lambda s: None)
    assert len(ingesta.pedidos) == veces and e.value.guardado == ""


@pytest.mark.parametrize("codigo, guardado", [(409, "2026-12-24T14:00:00Z"), (400, "")])
def test_si_el_tablero_ya_tiene_uno_mas_nuevo_dice_cual(codigo, guardado):
    """Solo con un 409: en otra respuesta esa hora no quiere decir que haya uno más nuevo."""
    ingesta = Ingesta((codigo, {"error": "no", "generadoEn": "2026-12-24T14:00:00Z"}))
    with httpx.Client(transport=httpx.MockTransport(ingesta)) as c, pytest.raises(NoGuardado) as e:
        envia(CUERPO, URL, TOKEN, c, lambda s: None)
    assert e.value.guardado == guardado


@pytest.mark.parametrize("falla", ["externo", "publico"])
def test_se_envian_el_documento_y_su_parte_publica_y_uno_no_frena_al_otro(falla, capsys):
    doc = json.dumps({"schema": "tablero-externo/1", "demo": False, "generadoEn": HORA, "corte": HORA, "fuentes": [], "indicadores": []}).encode()
    vistos = []

    def tablero(pedido):
        tipo = pedido.url.path.rsplit("/", 1)[1]
        vistos.append((tipo, json.loads(pedido.content)["schema"]))
        return httpx.Response(400, json={"error": "no"}) if tipo == falla else httpx.Response(201, json=BIEN)

    with httpx.Client(transport=httpx.MockTransport(tablero)) as c:
        assert ext_envio.envia_todo(doc, URL, TOKEN, c) == 1
    assert vistos == [("externo", "tablero-externo/1"), ("publico", "tablero-publico/1")]
    assert f"no guardó el documento {falla}: HTTP 400" in capsys.readouterr().out


def test_el_token_no_viaja_sin_cifrar():
    with pytest.raises(ValueError, match="https"):
        destino("http://enso-peru.pages.dev/")
    assert destino("https://enso-peru.pages.dev/") == "https://enso-peru.pages.dev/api/tablero/ingesta/externo"
    assert destino("http://127.0.0.1:8788") == "http://127.0.0.1:8788/api/tablero/ingesta/externo"


def test_sin_token_no_se_envia_y_no_es_una_falla(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv(ext_envio.TOKEN, raising=False)
    assert ext_envio.main(["--doc", str(tmp_path / "no-existe"), "--url", "https://x.test"]) == 0
    assert "no se envía" in capsys.readouterr().out


def test_un_error_no_imprime_el_token(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(ext_envio.TOKEN, TOKEN)
    assert ext_envio.main(["--doc", str(tmp_path / "no-existe"), "--url", "https://x.test"]) == 2
    dicho = capsys.readouterr()
    assert TOKEN not in dicho.out + dicho.err


@pytest.mark.parametrize("modo, demo", [("demo", True), ("real", False)])
def test_el_documento_dice_en_que_modo_se_hizo(tmp_path, modo, demo):
    out = tmp_path / "d.json"
    assert externo.main(["--fixtures", str(FIXTURES), "--corte", CORTE, "--out", str(out), "--modo", modo]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["demo"] is demo


# --- El flujo -------------------------------------------------------------------------------------------------------------

def _flujo(nombre: str) -> dict:
    return yaml.safe_load((ROOT / ".github/workflows" / nombre).read_text(encoding="utf-8"))


def _paso(pasos: list[dict], texto: str) -> int:
    return next(i for i, p in enumerate(pasos) if texto in json.dumps(p))


def test_varios_turnos_por_hora_fuera_del_minuto_cero_y_con_limite():
    f = _flujo("tablero.yml")
    minutos, hora = f[True]["schedule"][0]["cron"].split()[:2]
    assert "0" not in minutos.split(",") and len(minutos.split(",")) == 4 and hora == "*"
    assert f["jobs"]["externo"]["timeout-minutes"] <= 10
    assert f["concurrency"]["cancel-in-progress"] is False


def _opciones(flujo: str, modulo: str) -> list[str]:
    """Las opciones con que el flujo corre el módulo, que debe aparecer una sola vez."""
    pasos = [p.get("run", "") for t in _flujo(flujo)["jobs"].values() for p in t["steps"]]
    (orden,) = [r for r in pasos if f"-m {modulo} " in r]
    return orden.split(f"-m {modulo} ")[1].split("|")[0].split()


@pytest.mark.parametrize("flujo, modulo, modo", [
    ("tablero.yml", "enso.tablero.externo", ["--modo", "real"]),  # escrito, por si cambia el valor por omisión
    ("tablero-prospectiva.yml", "enso.tablero.prospectiva", [])])
def test_lo_de_afuera_se_envia_como_dato_real_aunque_lo_interno_sea_de_ejemplo(flujo, modulo, modo):
    opciones = _opciones(flujo, modulo)
    assert "demo" not in " ".join(opciones)
    assert [o for o in opciones if o in ("--modo", "real")] == modo
    assert "TABLERO_MODO" not in (ROOT / ".github/workflows" / flujo).read_text(encoding="utf-8")


def test_el_turno_que_sobra_no_lee_y_uno_que_falla_no_frena_el_envio():
    trabajos = _flujo("tablero.yml")["jobs"]
    turno, externo_ = trabajos["turno"], trabajos["externo"]
    assert "tablero-turno.cjs" in json.dumps(turno["steps"]) and turno["outputs"]["toca"] == "${{ steps.turno.outputs.toca }}"
    assert externo_["needs"] == "turno"
    # con !cancelled() y != 'false', un turno que falla (sin salida) deja pasar la lectura
    assert externo_["if"] == "${{ !cancelled() && needs.turno.outputs.toca != 'false' }}"


def test_pedir_una_publicacion_va_en_su_propio_trabajo_solo_en_main_y_sin_esperar_al_turno():
    f = _flujo("tablero.yml")
    pide = f["jobs"]["pronostico"]
    assert "pronostico-turno.cjs" in json.dumps(pide["steps"]) and pide["if"] == "github.ref == 'refs/heads/main'" and "needs" not in pide
    # el permiso de pedir corridas es solo suyo: el trabajo que lee archivos de internet no lo tiene
    assert [k for k, t in f["jobs"].items() if t.get("permissions", {}).get("actions") == "write"] == ["pronostico"] and f["permissions"] == {"contents": "read"}
    assert "secrets." not in json.dumps(pide)


def test_las_capas_que_se_comparan_son_las_que_lee_el_sitio():
    texto = (ROOT / ".github/scripts/pronostico-turno.cjs").read_text(encoding="utf-8")
    capas = dict(re.findall(r"'(news-senamhi-[a-z]+)': '([a-z0-9_]+:[a-z0-9_]+)'", texto))
    assert capas.keys() == {fuente for _, fuente in SHORT_TERM}
    leidas = {f"news-{f.id}": f.url for f in FEEDS}
    assert all(f"typeName={capa}&" in leidas[fuente] for fuente, capa in capas.items())


FALTAN = ".github/scripts/avisos-faltan.cjs"


def test_los_avisos_que_se_comparan_son_los_que_lee_el_sitio():
    """La misma capa y el mismo filtro: con otros, la revisión diría «no falta nada» de unos avisos que el sitio no usa."""
    texto = (ROOT / FALTAN).read_text(encoding="utf-8")
    rios = next(f.url for f in FEEDS if f.id == "senamhi-hidrologicos") + "&"
    suya = senamhi_idesep.map_url(548, 2026, 1, geometry=False)
    partes = {rios: ["typeName=g_dbphisis:aviso_hidro_pub&"],
              suya: ["typeName=g_aviso:view_aviso&", "viewparams=qry:", "cql_filter=cod_even%3C%3E13"]}
    assert [p for url, suyas in partes.items() for p in suyas if p not in url or p not in texto] == []
    assert "'news-senamhi-hidrologicos'" in texto


def test_un_aviso_cerrado_y_uno_naranja_son_los_mismos_en_las_dos_revisiones():
    texto = (ROOT / FALTAN).read_text(encoding="utf-8")
    assert set(re.search(r"CERRADOS = new Set\(\['(\d)', '(\d)'\]\)", texto).groups()) == set(senamhi_idesep.CLOSED)
    # «aviso hidrológico N° 2067 (nivel naranja)» llega con 2; «Nivel 3» en los meteorológicos es naranja (docs/niveles-de-aviso.md)
    assert "NARANJA_RIOS = 2, NARANJA = 3;" in texto


def test_la_publicacion_que_se_pide_lleva_su_motivo_en_el_titulo():
    """``pronostico-turno.cjs`` cuenta los intentos por aviso leyendo ese título: sin él repetiría la misma publicación todo el día."""
    f = _flujo("observatory.yml")
    motivo = f[True]["workflow_dispatch"]["inputs"]["motivo"]  # YAML lee «on» como True
    assert motivo["default"] == "" and not motivo.get("required")
    assert "inputs.motivo" in f["run-name"] and "Falta en el sitio: " in f["run-name"]
    assert "inputs.motivo" not in json.dumps(f["jobs"]), "el texto no llega a ningún comando"


def test_se_comprueba_el_contrato_antes_de_enviar_y_se_falla_despues():
    pasos = _flujo("tablero.yml")["jobs"]["externo"]["steps"]
    orden = [_paso(pasos, t) for t in ("enso.tablero.externo", "validar.py externo", "ext_envio", "exit 1", "tablero-vigila")]
    assert orden == sorted(orden)
    assert "always()" not in pasos[orden[2]]["if"]  # con el contrato roto no se envía
    assert "always()" in pasos[orden[4]]["if"]


def test_las_fuentes_atrasadas_se_avisan_con_lo_que_dejo_el_lector():
    pasos = _flujo("tablero.yml")["jobs"]["externo"]["steps"]
    lee, avisa = pasos[_paso(pasos, "enso.tablero.externo")], pasos[_paso(pasos, "tablero-fuentes")]
    assert '--reporte "$RUNNER_TEMP/tablero-reporte.json"' in lee["run"]
    assert "always()" in avisa["if"] and "refs/heads/main" in avisa["if"], "también cuando ninguna fuente respondió"
    assert avisa["continue-on-error"] is True, "un tropiezo de la incidencia no frena el envío"


def test_solo_main_envia_y_solo_ese_paso_ve_el_token():
    pasos = _flujo("tablero.yml")["jobs"]["externo"]["steps"]
    con_token = [p for p in pasos if "secrets.TABLERO_INGESTA_TOKEN" in json.dumps(p)]
    assert [p["name"] for p in con_token] == ["Send the document"]
    # con «revisa» Google está al día: se lee para probar el respaldo y no se envía (tablero-turno.cjs)
    assert con_token[0]["if"] == "github.ref == 'refs/heads/main' && needs.turno.outputs.toca != 'revisa'"


def test_la_lectura_acaba_antes_que_su_paso_y_su_trabajo():
    """Si GitHub corta el paso a medias no se envía nada: ni lo que sí se leyó."""
    trabajo = _flujo("tablero.yml")["jobs"]["externo"]
    lee = trabajo["steps"][_paso(trabajo["steps"], "enso.tablero.externo")]
    assert externo.PRESUPUESTO_S + 60 <= lee["timeout-minutes"] * 60
    otros = sum(p.get("timeout-minutes", 0) for p in trabajo["steps"] if p is not lee)
    assert lee["timeout-minutes"] + otros + 2 <= trabajo["timeout-minutes"]


def test_los_boletines_lentos_van_aparte_y_la_hora_lee_su_cache():
    lento = _flujo("tablero-lento.yml")
    trabajo, texto = lento["jobs"]["boletines"], json.dumps(lento)
    assert ext_lento.PRESUPUESTO_S < trabajo["timeout-minutes"] * 60
    assert "secrets." not in texto and "ext_envio" not in texto
    assert lento["concurrency"]["group"] != _flujo("tablero.yml")["concurrency"]["group"], "la hora no espera"
    guarda = trabajo["steps"][_paso(trabajo["steps"], "cache/save")]["with"]
    lee = _flujo("tablero.yml")["jobs"]["externo"]["steps"]
    restaura = lee[_paso(lee, "tablero-lento.json")]["with"]
    assert guarda["path"] == restaura["path"] and guarda["key"].startswith(restaura["restore-keys"])
    # el lector de la edición va con tee: sin pipefail, su fallo no se vería
    assert trabajo["steps"][_paso(trabajo["steps"], "enso.tablero.ext_lento")]["shell"] == "bash"


def test_el_vigilante_de_cada_seis_horas_tambien_mira_el_tablero():
    pasos = _flujo("watchdog.yml")["jobs"]["check"]["steps"]
    p = pasos[_paso(pasos, "tablero-vigila")]
    assert p["if"] == "always()"
    assert "SITE_URL" in p["env"]


@pytest.mark.parametrize("cual", ["tablero-vigila", "tablero-turno", "tablero-fuentes", "pronostico-turno", "avisos-faltan"])
def test_vigilancia_y_turno_con_node(cual):
    node = shutil.which("node")
    if not node:
        if os.environ.get("CI"):
            pytest.fail("la prueba de la vigilancia necesita Node")
        pytest.skip("requiere Node")
    r = subprocess.run([node, "--test", "--test-reporter=tap", str(Path(__file__).parent / f"js/{cual}.test.mjs")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout[-4000:]
    assert "# fail 0" in r.stdout


def test_cada_codigo_de_evento_esta_explicado():
    codigos = {c for f in (ROOT / "python/enso/tablero").glob("ext*.py")
               for c in re.findall(r'"(tablero-[a-z-]+)"', f.read_text(encoding="utf-8"))}
    filas = set(re.findall(r"^\| `(tablero-[a-z-]+)` \|", (ROOT / "docs/tablero/externo.md").read_text(encoding="utf-8"), re.M))
    assert len(codigos) >= 6
    assert codigos == filas
