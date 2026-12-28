"""El tablero de punta a punta: fixture del SENAMHI, documento externo, ingesta, sesión y pantalla.

Une lo que construyen tres ramas: el programa que lee las fuentes (``enso.tablero.externo``), la API
(``functions/_lib/tablero.js``) y las pantallas. Mientras falte una, se omite; con ``TABLERO_ENSAYO=1`` (el ensayo que
une las tres) falla. El servidor corre a la hora de los fixtures (``js/tablero-reloj.mjs``): así lo vigente sigue vigente
sin importar qué día se corra la prueba.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from test_geo_console import _need_node

from tools import geo_users

pytestmark = pytest.mark.browser

ROOT = Path(__file__).resolve().parents[2]
JS = Path(__file__).parent / "js"
CORTE = "2026-12-24T15:00:00Z"
TOKEN = "token-de-prueba-para-el-robot-0123456789"
CLAVE = "clave-de-prueba-1"
#: Una cuenta con todas las áreas que cargan: aquí se prueba la cadena, no los permisos (eso es del track 2).
AREAS = ["gestion_riesgo", "canales", "mantenimiento", "personas", "seguridad", "seguimiento"]
#: Lo que dicen las respuestas capturadas del SENAMHI: dimensión → (indicador, valor, rango, palabra en la pantalla).
FUENTE = {"lluvia": ("aviso-lluvia:20", 4, 3, "Rojo"), "rios": ("rio-estacion:47E0B1DE", 2, 2, "Naranja")}
CAPTURAS = ROOT / "python/tests/fixtures/tablero/externo"
HACEN_FALTA = [ROOT / "python/enso/tablero/externo.py", ROOT / "functions/_lib/tablero.js", ROOT / "public/tablero/index.html"]


def _faltan() -> list[str]:
    return [str(p.relative_to(ROOT)) for p in HACEN_FALTA if not p.exists()]


@pytest.fixture(scope="module", autouse=True)
def _los_tres_tracks():
    if faltan := _faltan():
        (pytest.fail if os.environ.get("TABLERO_ENSAYO") else pytest.skip)(f"todavía no están las tres partes: falta {', '.join(faltan)}")


def _z(iso: str, **mas) -> str:
    return (datetime.fromisoformat(iso) + timedelta(**mas)).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture(scope="module")
def externo(_los_tres_tracks, tmp_path_factory) -> dict:
    """El documento que arma el programa del track 1 con las respuestas capturadas del SENAMHI."""
    return _arma_externo(CAPTURAS, tmp_path_factory.mktemp("externo") / "externo.json")


def _arma_externo(capturas: Path, salida: Path, *mas: str) -> dict:
    orden = [sys.executable, "-m", "enso.tablero.externo", "--fixtures", str(capturas), "--corte", CORTE, "--out", str(salida), *mas]
    r = subprocess.run(orden, cwd=ROOT / "python", capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    return json.loads(salida.read_text(encoding="utf-8"))


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _espera(puerto: int) -> None:
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", puerto), 0.2).close()
            return
        except OSError:
            time.sleep(0.1)
    pytest.fail("el servidor de prueba no arrancó")


def _con_servidor(reloj: str, modo: str = "real"):
    clave = geo_users.hash_password(CLAVE)
    cuentas = {"jefatura": {"hash": clave, "roles": ["lectura"]}, "areas": {"hash": clave, "roles": AREAS}}
    puerto = _puerto_libre()
    env = {**os.environ, "RELOJ": reloj, "TABLERO_MODO": modo, "TABLERO_INGESTA_TOKEN": TOKEN, "TABLERO_USERS": json.dumps(cuentas)}
    orden = [_need_node(), "--import", (JS / "tablero-reloj.mjs").as_uri(), str(JS / "dev-server.mjs"), "--site", str(ROOT / "public"), "--port", str(puerto)]
    proc = subprocess.Popen(orden, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        _espera(puerto)
        yield f"http://localhost:{puerto}"
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.fixture
def servidor(externo):
    yield from _con_servidor(_z(externo["generadoEn"], minutes=5))


def _pide(url: str, cuerpo: bytes | None = None, cabeceras: dict | None = None) -> tuple[int, str]:
    pedido = urllib.request.Request(url, data=cuerpo, headers=cabeceras or {})
    try:
        with urllib.request.urlopen(pedido, timeout=20) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def _publica(base: str, tipo: str, doc: dict) -> int:
    cuerpo = json.dumps(doc, ensure_ascii=False).encode()
    return _pide(f"{base}/api/tablero/ingesta/{tipo}", cuerpo, {
        "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "X-Tablero-Sha256": hashlib.sha256(cuerpo).hexdigest()})[0]


def _entra(page, base: str) -> None:
    page.goto(f"{base}/tablero/")
    page.fill("#usuario", "jefatura")
    page.fill("#clave", CLAVE)
    page.press("#clave", "Enter")
    page.wait_for_selector("[data-pantalla='1'] .tb-filas", timeout=15000)


def _estado(page) -> dict:
    """Lo que devuelve ``GET estado`` a esta sesión, pedido desde la propia página."""
    return page.evaluate("fetch('/api/tablero/estado').then((r) => r.json())")


def _en_pantalla(page, ident: str, dimension: str) -> tuple[str, str]:
    """(palabra del nivel, texto) del indicador en el detalle de su dimensión."""
    page.click(f"[data-dimension='{dimension}']")
    celdas = page.locator(f"#detalle tr[data-id='{ident}'] > *").all_inner_texts()
    page.keyboard.press("Escape")
    return celdas[0].strip(), celdas[2]


def _indicador(doc: dict, ident: str) -> dict:
    return next(i for i in doc["indicadores"] if i["id"] == ident)


@pytest.fixture
def pagina(browser):
    ctx = browser.new_context(viewport={"width": 1366, "height": 768}, locale="es-PE")
    page = ctx.new_page()
    errores: list[str] = []
    page.on("pageerror", lambda e: errores.append(str(e)))
    yield page
    ctx.close()
    assert errores == []


@pytest.mark.parametrize("dimension", FUENTE)
def test_un_dato_recorre_de_la_fuente_a_la_pantalla(externo, servidor, pagina, dimension):
    ident, valor, rango, palabra = FUENTE[dimension]
    nacional = _indicador(externo, "umbral-lluvia:PE")
    assert _publica(servidor, "externo", externo) == 201
    _entra(pagina, servidor)
    for doc in (externo, _estado(pagina)["externo"]):
        i = _indicador(doc, ident)
        assert (i["valor"], i["nivel"]["rango"]) == (valor, rango)
    visto = _en_pantalla(pagina, ident, dimension)
    assert visto[0] == palabra
    assert i["nivel"]["texto"] in visto[1]
    assert f"{nacional['valor']} de {nacional['denominador']} estaciones" in pagina.locator("[data-dimension='lluvia']").inner_text()


def _sirve_sin_sesion(pagina, base: str) -> str:
    """Todo lo que dibuja un navegador sin sesión y lo que el servidor contesta en cada dirección que pidió."""
    pedidos: list[str] = []
    pagina.on("response", lambda r: pedidos.append(r.url))
    with pagina.expect_response("**/api/tablero/me") as sesion:
        pagina.goto(f"{base}/tablero/")
    assert sesion.value.status == 401
    pagina.wait_for_selector("#ingreso:visible")
    textos = [u for u in pedidos if not u.endswith((".woff2", ".png"))]
    assert len(textos) > 10
    return pagina.content() + "".join(_pide(u)[1] for u in textos)


def test_sin_sesion_no_hay_ningun_valor(externo, servidor, pagina):
    assert _publica(servidor, "externo", externo) == 201
    codigo, cuerpo = _pide(f"{servidor}/api/tablero/estado")
    assert codigo == 401
    visto = cuerpo + _sirve_sin_sesion(pagina, servidor)
    assert pagina.locator("#pantallas").is_hidden()
    propios = [externo["corte"], *(i["id"] for i in externo["indicadores"])]  # «aviso-lluvia:20»: no son palabras del código
    assert [x for x in propios if x in visto] == []


def test_un_documento_mas_viejo_no_pisa_al_nuevo(externo, servidor, pagina):
    viejo = copy.deepcopy(externo)
    viejo["generadoEn"] = _z(externo["generadoEn"], hours=-1)
    rojo = _indicador(viejo, FUENTE["lluvia"][0])
    rojo["nivel"] = {**rojo["nivel"], "rango": 0}
    assert [_publica(servidor, "externo", d) for d in (externo, viejo)] == [201, 409]
    _entra(pagina, servidor)
    assert _en_pantalla(pagina, rojo["id"], "lluvia")[0] == "Rojo"


# --- Puerta B: los tres documentos juntos, con lo de adentro cargado por la consola y una fuente caída ---------------

EJEMPLO = json.loads((ROOT / "docs/tablero/contrato/ejemplos/interno.json").read_text(encoding="utf-8"))


def _de_consola(registro: dict, corte: str) -> dict:
    """Lo que escribe una persona de un registro: sin lo que pone el servidor."""
    return {k: v for k, v in registro.items() if k not in ("tipo", "id", "rev", "autor")} | {"corte": corte}


def _filas(tipo: str, reloj: str) -> list[dict]:
    suyos = [r for r in EJEMPLO["registros"] if r["tipo"] == tipo]
    con_clave = tipo in ("medida", "registro_externo")
    return [{"expectedRev": 0, "registro": _de_consola(r, reloj), **({"clave": f"caso-{k}"} if con_clave else {})} for k, r in enumerate(suyos)]


def _carga(contexto, base: str, reloj: str) -> None:
    """Las áreas cargan los ejemplos del contrato. La agencia DEMO-03 reportó por última vez hace 13 horas (máximo 12)."""
    def envia(ruta: str, cuerpo: dict) -> None:
        r = contexto.request.post(f"{base}/api/tablero/{ruta}", data=cuerpo, headers={"Origin": base})
        assert r.ok, (ruta, cuerpo.get("tipo"), r.status, r.text()[:500])

    envia("login", {"username": "areas", "password": CLAVE})
    for tipo in dict.fromkeys(r["tipo"] for r in EJEMPLO["registros"]):  # las sedes van primero: los demás cuelgan de ellas
        envia("registros/lote", {"tipo": tipo, "demo": True, "filas": _filas(tipo, reloj)})
    vieja = next(r for r in EJEMPLO["registros"] if r["id"] == "continuidad:DEMO-01")
    envia("registros", {"tipo": "continuidad", "demo": True, "expectedRev": 0, "registro": _de_consola(vieja, _z(reloj, hours=-13)) | {"sede": "DEMO-03"}})
    envia("logout", {})


@pytest.fixture(scope="module")
def prospectiva(_los_tres_tracks, tmp_path_factory) -> dict:
    """El documento de este track, con una corrida del ECMWF escrita a mano: 27 % de pasar de 50 mm mañana en Piura."""
    pro = pytest.importorskip("test_tablero_prospectiva", reason="faltan numpy y eccodes (python/requirements-tablero.txt)")
    corrida, (fila, columna) = pro._corrida(), pro.pro_lluvia.celda(*pro.PIURA)
    for umbral, p in ((20, 74), (50, 27)):
        corrida.p[1, pro.pro_ecmwf.UMBRALES.index(umbral), fila, columna] = p
    carpeta = tmp_path_factory.mktemp("ecmwf")
    pro.pro_archivo.guardar(carpeta, corrida)
    return pro.prospectiva.documento(carpeta, datetime.fromisoformat(CORTE), pro._senamhi(), False, [])


@pytest.fixture(scope="module")
def externo_con_caida(_los_tres_tracks, tmp_path_factory) -> dict:
    """Las mismas capturas sin la de quebradas: el programa del track 1 la encuentra caída."""
    carpeta = tmp_path_factory.mktemp("capturas") / "externo"
    shutil.copytree(CAPTURAS, carpeta)
    (carpeta / "quebradas.json.gz").unlink()
    return _arma_externo(carpeta, carpeta.parent / "externo.json")


@pytest.fixture
def tablero_b(externo_con_caida, prospectiva, pagina):
    """Lo interno de ejemplo y lo de los robots de verdad, como está el sitio, y la jefatura mirando."""
    reloj = _z(max(externo_con_caida["generadoEn"], prospectiva["generadoEn"]), minutes=5)
    for base in _con_servidor(reloj, "demo"):
        _carga(pagina.context, base, _z(reloj, minutes=-5))
        assert [_publica(base, t, d) for t, d in (("externo", externo_con_caida), ("prospectiva", prospectiva))] == [201, 201]
        _entra(pagina, base)
        yield pagina


def test_los_tres_documentos_se_contrastan_en_la_pantalla(tablero_b, externo_con_caida):
    page = tablero_b
    provincia = _indicador(externo_con_caida, "aviso-lluvia:2001")["nivel"]
    assert provincia["rango"] >= 2, "la captura ya no sirve para esta prueba: Piura no estaba en naranja ni en rojo"
    # DEMO-01 dice «abierta» y seguridad la encontró aislada: es lo primero que hay que verificar.
    primera = page.locator(".tb-tarjeta").first.inner_text()
    assert [x for x in ("No cuadra", "Agencia de ejemplo 1", "Isla: no se puede llegar", "Abierta", "Confirmar cómo entran y salen") if x not in primera] == []
    # La fuente caída no se ve verde ni desaparece.
    quebradas = page.locator("[data-dimension='quebradas']").inner_text()
    assert "Sin dato" in quebradas and "Sin peligro" not in quebradas
    # El registro de hace 13 horas sigue a la vista, como vencido.
    page.click("[data-bloque='continuidad']")
    assert "DEMO-03: último hace 13 h; el plazo es de 12 h" in page.locator("#detalle").inner_text()


def test_solo_lo_interno_dice_que_es_de_ejemplo(tablero_b):
    page = tablero_b
    assert page.locator(".tb-cab .tb-ejemplo").inner_text() == "Lo interno es de ejemplo"
    marcados = page.locator("[data-pantalla='1'] .tb-panel > header", has=page.locator(".tb-ejemplo")).locator("h2").all_inner_texts()
    assert marcados == ["Adentro"], "«Afuera» es de verdad y no lleva la marca"
    primera = page.locator(".tb-tarjeta", has_text="Agencia de ejemplo 1").first
    assert primera.locator(".tb-ejemplo").inner_text() == "De ejemplo"


def test_lo_que_viene_llega_con_su_corrida_su_ventana_y_su_capacidad(tablero_b):
    page = tablero_b
    page.click("a[href='#/viene']")
    page.wait_for_selector("[data-pantalla='2']:not([hidden]) .tb-lluvia")
    fila = page.locator("[data-pantalla='2'] .tb-lluvia tbody tr").first
    assert fila.locator("th").inner_text() == "Piura"
    manana = fila.locator("td.tb-prob").nth(1)
    assert manana.locator("b").inner_text() == "74 %" and "27 %" in manana.locator("small").inner_text()
    assert manana.get_attribute("title").endswith("del vie 25 a las 07:00 al día siguiente a las 07:00")
    assert "corrida: ayer 19:00" in page.locator("[data-pantalla='2'] .tb-pie").first.inner_text()
    zona = page.locator(".tb-zonas tbody tr", has=page.locator("[data-zona='20']")).inner_text()
    assert "de 709 centros de salud" in zona and "1 de 2 agencias" in zona
