"""Del PNG que guarda la computadora al documento que recibe el tablero: qué imágenes usa, qué calla y qué hace cuando algo falta."""
from __future__ import annotations

import json
import os
import plistlib
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")

from tests.radar_de_mentira import HORA, Mancha, lluvia, png  # noqa: E402
from tests.test_geo_console import _need_node  # noqa: E402
from tools import equipo, radar_archivo, radar_dibujo as dibujo, radar_estudio, radar_plan as plan, radar_vivo as rv  # noqa: E402

PIURA = [Mancha(60, 0, -30, 0, 20, 9)]


def deja(raiz, clave: str, manchas, minutos=(-40, -30, -20, -10, 0), hora: datetime = HORA, **con) -> None:
    for m in minutos:
        h = hora + timedelta(minutes=m)
        equipo.escribe(raiz / "imagenes" / clave / f"{h:%Y-%m-%d}" / f"{h:%H%M}.png", png(clave, lluvia(clave, manchas, m), **con))


class Tablero(list):
    def __call__(self, cuerpo: bytes) -> str:
        self.append(json.loads(cuerpo))
        return "guardado"


@pytest.fixture
def corre(tmp_path, monkeypatch):
    """corre(minutos después de la imagen) → lo que se envió en esa vuelta, con los dos radares comprobados."""
    from enso.radar import documento

    monkeypatch.setattr(documento, "SIN_COMPROBAR", ())
    tablero = Tablero()

    def _corre(despues: float = 9, envia=tablero):
        antes = len(tablero)
        _corre.codigo = rv.una_vuelta(tmp_path / "vivo", tmp_path / "radar", envia, lambda: HORA + timedelta(minutes=despues))
        _corre.estado = equipo.lee_estado(tmp_path / "vivo")
        return tablero[antes:]
    _corre.raiz = tmp_path / "radar"
    return _corre


def test_de_las_imagenes_sale_a_que_hora_llega(corre):
    deja(corre.raiz, "PIU", PIURA)
    [doc] = corre()
    [piura] = doc["radares"]
    llega = datetime.strptime(piura["ciudad"]["fuerte"]["hora"] + "+0000", "%Y-%m-%dT%H:%M:%SZ%z") - HORA
    assert abs(llega - timedelta(minutes=70)) <= timedelta(minutes=12) and doc["demo"] is False and corre.codigo == 0
    assert piura["manchas"][0]["rumbo"] == "oeste" and piura["manchas"][0]["velocidadKmH"] == pytest.approx(30, abs=5)


def test_el_png_de_prueba_se_lee_como_la_lluvia_que_dibuja():
    """Si el dibujo de mentira estuviera mal hecho, las demás pruebas no dirían nada."""
    campo = np.zeros((270, 268), np.float32)
    campo[100:110, 50:60] = 12.5
    c = np.frombuffer(radar_estudio.casillas("PIU", png("PIU", campo)), np.uint8).reshape(-1, plan.RADARES["PIU"].ancho_mapa)
    assert (c[400:440, 200:240] == 5).all() and (c > 0).sum() == 1600


def test_no_envia_dos_veces_lo_mismo_y_si_cuando_llega_una_nueva(corre):
    deja(corre.raiz, "PIU", PIURA)
    assert len(corre(9)) == 1 and corre(14) == []
    deja(corre.raiz, "PIU", PIURA, minutos=(10,))
    [doc] = corre(19)
    assert doc["radares"][0]["imagen"] == "2026-12-28T20:10:00Z"


def test_un_radar_apagado_no_calla_al_otro(corre):
    deja(corre.raiz, "PIU", PIURA)
    deja(corre.raiz, "LIM", [], hora=HORA - timedelta(minutes=200))
    [doc] = corre()
    assert [r["clave"] for r in doc["radares"]] == ["PIU"]
    deja(corre.raiz, "LIM", [], hora=HORA - timedelta(minutes=22))
    [doc] = corre(12)
    assert {r["clave"]: r["imagen"][11:16] for r in doc["radares"]} == {"PIU": "20:00", "LIM": "19:38"}


def test_sin_imagenes_o_todas_viejas_no_envia_nada_y_no_falla(corre):
    assert corre() == [] and corre.codigo == 0
    deja(corre.raiz, "PIU", PIURA)
    assert corre(136) == [] and corre.codigo == 0


def test_lo_que_no_se_pudo_enviar_sale_en_la_vuelta_siguiente(corre):
    deja(corre.raiz, "PIU", PIURA)

    def cae(_cuerpo):
        raise OSError("sin internet")
    assert corre(9, cae) == [] and corre.codigo == 1 and "sin internet" in corre.estado["fallas"][0]
    assert len(corre(14)) == 1 and corre.estado["fallas"] == []


def test_una_imagen_danada_o_de_otro_dibujo_se_salta_y_se_dice(corre):
    deja(corre.raiz, "PIU", PIURA)
    dia = corre.raiz / "imagenes" / "PIU" / "2026-12-28"
    (dia / "1950.png").write_bytes((dia / "1950.png").read_bytes()[:900])
    (dia / "2000.png").write_bytes(png("PIU", lluvia("PIU", PIURA, 0)).replace(b"IDAT", b"IDAX", 1))
    [doc] = corre()
    assert doc["radares"][0]["imagen"] == "2026-12-28T19:40:00Z" and len(corre.estado["avisos"]) == 2 and "Piura" in corre.estado["avisos"][0]


def test_si_falla_la_cuenta_de_un_radar_el_otro_sale(corre, monkeypatch):
    from enso.radar import documento

    bien = documento.de_un_radar
    monkeypatch.setattr(documento, "de_un_radar", lambda clave, *x: bien(clave, *x) if clave == "PIU" else 1 / 0)
    deja(corre.raiz, "PIU", PIURA)
    deja(corre.raiz, "LIM", [])
    [doc] = corre()
    assert [r["clave"] for r in doc["radares"]] == ["PIU"] and corre.codigo == 1 and corre.estado["fallas"] == ["Lima: ZeroDivisionError: division by zero"]


def test_la_prueba_antes_de_instalar_termina_mal_si_uno_de_los_dos_falla(corre, monkeypatch, capsys):
    from enso.radar import documento

    hace_poco = datetime.now(rv.UTC).replace(second=0, microsecond=0) - timedelta(minutes=9)
    deja(corre.raiz, "PIU", PIURA, hora=hace_poco)
    deja(corre.raiz, "LIM", [], hora=hace_poco)
    assert rv.prueba(corre.raiz) == 0
    bien = documento.de_un_radar
    monkeypatch.setattr(documento, "de_un_radar", lambda clave, *x: bien(clave, *x) if clave == "PIU" else 1 / 0)
    assert rv.prueba(corre.raiz) == 1 and "Lima: ZeroDivisionError" in capsys.readouterr().out


def test_una_imagen_nueva_que_no_se_lee_no_borra_un_pronostico_que_todavia_vale(corre):
    deja(corre.raiz, "PIU", PIURA)
    deja(corre.raiz, "LIM", [])
    assert len(corre(9)[0]["radares"]) == 2
    equipo.escribe(corre.raiz / "imagenes" / "PIU" / "2026-12-28" / "2050.png", b"cambio el dibujo")
    deja(corre.raiz, "LIM", [], minutos=(40, 50))
    [doc] = corre(59)
    assert {r["clave"]: (r["imagen"][11:16], r["imagenes"]) for r in doc["radares"]} == {"PIU": ("20:00", 5), "LIM": ("20:50", 2)}


def test_si_uno_no_cumple_el_contrato_el_otro_sale(corre, monkeypatch):
    from enso.radar import documento

    bien = documento.de_un_radar
    monkeypatch.setattr(documento, "de_un_radar", lambda clave, *x: bien(clave, *x) | ({"distritosVistos": 0} if clave == "PIU" else {}))
    deja(corre.raiz, "PIU", PIURA)
    deja(corre.raiz, "LIM", [])
    [doc] = corre()
    assert [r["clave"] for r in doc["radares"]] == ["LIM"] and corre.codigo == 1 and corre.estado["fallas"][0].startswith("Piura: ValueError: el documento no cumple")


def test_del_examen_se_publica_solo_lo_que_pide_el_contrato(corre, monkeypatch, tmp_path):
    """``ajuste.json`` con las cuentas como salen de ``radar_examen``."""
    from enso.radar import documento
    from tools import radar_examen as ex

    cuenta = ex.cuenta_llegadas(np.array([[1, 40, 45], [2, 60, -1]]), 20)
    (tmp_path / "ajuste.json").write_text(json.dumps({"PIU": {"habla": {"lluvia": 0, "fuerte": 0}, "pesos": {}, "aciertos": cuenta}}))
    monkeypatch.setattr(documento, "AJUSTE", tmp_path / "ajuste.json")
    documento.ajustes.cache_clear()
    deja(corre.raiz, "PIU", PIURA)
    try:
        [doc] = corre()
    finally:
        documento.ajustes.cache_clear()
    assert doc["radares"][0]["aciertos"] == {"dias": 2, "diasConLlegadas": 1, "dijo": 2, "dijoYLlego": 1, "llegaron": 1, "minutosDeError": [5, 5]}


def test_si_un_radar_se_calla_el_documento_dice_desde_cuando(corre):
    deja(corre.raiz, "PIU", PIURA)
    assert corre(9)[0]["ultimas"] == {"PIU": "2026-12-28T20:00:00Z", "LIM": "2026-12-28T20:09:00Z"}, "de Lima nunca hubo: desde cuándo se intenta"
    deja(corre.raiz, "LIM", [], minutos=(5, 10))
    corre(19)
    deja(corre.raiz, "PIU", PIURA, minutos=(200,))
    [doc] = corre(209)
    assert [r["clave"] for r in doc["radares"]] == ["PIU"] and doc["ultimas"] == {"PIU": "2026-12-28T23:20:00Z", "LIM": "2026-12-28T20:10:00Z"}


@pytest.fixture
def lima_sin_comprobar(corre, monkeypatch):
    from enso.radar import documento

    monkeypatch.setattr(documento, "SIN_COMPROBAR", ("LIM",))
    return corre


def test_de_un_radar_sin_comprobar_sale_la_hora_de_su_imagen_y_nada_de_lo_que_marca(lima_sin_comprobar):
    corre = lima_sin_comprobar
    deja(corre.raiz, "PIU", PIURA)
    deja(corre.raiz, "LIM", [Mancha(24, 5, -14, -2, 6, 4)], hora=HORA - timedelta(minutes=12))
    [doc] = corre()
    assert [r["clave"] for r in doc["radares"]] == ["PIU"] and doc["sinComprobar"] == ["LIM"] and doc["ultimas"]["LIM"] == "2026-12-28T19:48:00Z"
    assert corre(14) == [], "nada nuevo"
    deja(corre.raiz, "LIM", [], minutos=(5,))
    [doc] = corre(19)
    assert doc["ultimas"]["LIM"] == "2026-12-28T20:05:00Z", "una nueva de Lima también se cuenta: si no, parecería que se calló"


def test_con_piura_callada_el_documento_sale_igual_sin_ningun_pronostico(lima_sin_comprobar):
    corre = lima_sin_comprobar
    deja(corre.raiz, "LIM", [])
    [doc] = corre()
    assert doc["radares"] == [] and doc["ultimas"] == {"PIU": "2026-12-28T20:09:00Z", "LIM": "2026-12-28T20:00:00Z"} and corre.codigo == 0
    assert corre(24 * 60 + 5) == [] and corre.codigo == 0


def lo_que_dice_el_servidor(doc: dict):
    """La puerta de entrada de verdad (``functions/_lib/tablero-forma.js``): qué le falta al documento, o None si lo recibe."""
    puerta = (Path(__file__).resolve().parents[2] / "functions" / "_lib" / "tablero-forma.js").as_uri()
    programa = f"import {{ fallaDeForma }} from '{puerta}'; let t = ''; for await (const x of process.stdin) t += x; console.log(JSON.stringify(fallaDeForma('radar', JSON.parse(t))));"
    r = subprocess.run([_need_node(), "--input-type=module", "-e", programa], input=json.dumps(doc), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_el_servidor_recibe_lo_que_esta_computadora_envia_aunque_uno_de_los_dos_calle(lima_sin_comprobar):
    corre = lima_sin_comprobar
    deja(corre.raiz, "LIM", [])
    [solo_lima] = corre()
    deja(corre.raiz, "PIU", PIURA, minutos=(-10, 0, 10))
    [los_dos] = corre(19)
    assert (len(solo_lima["radares"]), len(los_dos["radares"])) == (0, 1)
    assert [lo_que_dice_el_servidor(d) for d in (solo_lima, los_dos)] == [None, None]
    assert "está vacía" in lo_que_dice_el_servidor({**solo_lima, "sinComprobar": []})


def test_la_prueba_antes_de_instalar_dice_que_no_hay_ninguna_imagen_de_lima_y_da_la_de_piura(lima_sin_comprobar, capsys):
    deja(lima_sin_comprobar.raiz, "PIU", PIURA, hora=datetime.now(rv.UTC).replace(second=0, microsecond=0) - timedelta(minutes=9))
    assert rv.prueba(lima_sin_comprobar.raiz) == 0
    dicho = capsys.readouterr().out
    assert "Lima: ninguna imagen del último día, sin pronóstico" in dicho and "Piura: imagen de las" in dicho


def test_un_radar_sin_comprobar_tambien_delata_la_hora_atrasada(lima_sin_comprobar):
    corre = lima_sin_comprobar
    deja(corre.raiz, "LIM", [])
    assert corre(-24 * 60) == [] and corre.codigo == 1 and corre.estado["fallas"][0].startswith("Lima: ValueError: hay imágenes de más adelante")


def test_lima_no_da_pronostico_hasta_que_pase_la_cuenta_con_el_satelite():
    """El 29 de diciembre de 2026 no la pasó. Quien la quite de aquí tiene que traer el filtro con que la pasó (docs/tormentas.md, D11)."""
    from enso.radar import documento

    assert documento.SIN_COMPROBAR == ("LIM",) and not documento.AJUSTE.exists()


def test_con_la_hora_atrasada_lo_dice_y_no_da_todo_por_bueno(corre, tmp_path):
    deja(corre.raiz, "PIU", PIURA)
    deja(corre.raiz, "LIM", [])
    corre(9)
    assert corre(-24 * 60) == [] and corre.codigo == 1 and "la hora de esta computadora está atrasada" in corre.estado["fallas"][0]
    lineas, todo = rv.informe(tmp_path / "vivo", HORA - timedelta(days=1))
    assert not todo and sum("FALTA" in x for x in lineas) == 2


def test_un_documento_que_no_cumple_el_contrato_no_se_envia(corre, monkeypatch):
    from enso.radar import documento

    bien = documento.de_un_radar
    monkeypatch.setattr(documento, "de_un_radar", lambda *x: bien(*x) | {"distritosVistos": 0})
    deja(corre.raiz, "PIU", PIURA)
    assert corre() == [] and corre.codigo == 1 and "no cumple el contrato" in corre.estado["fallas"][0] and "enviadas" not in corre.estado


@pytest.mark.parametrize("despues, bien", [(9, True), (69, True), (75, False), (3 * 24 * 60, False)])
def test_estado_dice_falta_si_hace_rato_que_no_sale_nada(corre, tmp_path, despues, bien):
    """Sin imágenes nuevas no hay ninguna falla que contar: lo único que lo delata es la hora de la última."""
    deja(corre.raiz, "PIU", PIURA)
    deja(corre.raiz, "LIM", [])
    corre(9)
    lineas, todo = rv.informe(tmp_path / "vivo", HORA + timedelta(minutes=despues))
    assert todo is bien and sum("FALTA" in x for x in lineas) == (0 if bien else 2)


def test_estado_dice_falta_si_un_radar_no_salio_nunca(corre, tmp_path):
    deja(corre.raiz, "PIU", PIURA)
    corre(9)
    lineas, todo = rv.informe(tmp_path / "vivo", HORA + timedelta(minutes=9))
    assert not todo and [x[:5] for x in lineas[1:]] == ["bien ", "FALTA"]


@pytest.fixture
def mac(tmp_path, monkeypatch):
    """Una Mac con el cálculo de tormentas y el que guarda las imágenes ya instalados. Lo que recibe launchctl queda en ``mac.tareas``."""
    import types

    from tools import radar_senamhi, tormentas_equipo as te

    for cual in ("tormentas", "radar", "radar_vivo"):
        monkeypatch.setenv(f"ENSO_{cual.upper()}", str(tmp_path / cual))
    equipo.escribe(tmp_path / "tormentas/venv/bin/python", b"")
    monkeypatch.setattr(te, "PARTES", ("python/enso/radar", *(x for x in te.PARTES if x.endswith(".py"))))  # el resto pesa y se copia igual
    te.copia_programa(te.PYTHON.parent, tmp_path / "tormentas/programa")
    for parte in radar_senamhi.PARTES:
        equipo.escribe(tmp_path / "radar/programa" / parte, (te.PYTHON / parte).read_bytes())
    m = types.SimpleNamespace(raiz=tmp_path, tareas=[])
    monkeypatch.setattr(te, "asegura_clave", lambda: "x")
    monkeypatch.setattr(equipo, "ruta_plist", lambda etiqueta: tmp_path / "LaunchAgents" / f"{etiqueta}.plist")
    monkeypatch.setattr(equipo, "_launchctl", lambda *a: m.tareas.append((a, (tmp_path / "radar_vivo").is_dir())) or types.SimpleNamespace(returncode=0, stderr="", stdout=""))
    return m


def test_al_instalar_avisa_al_que_baja_y_corre_dos_minutos_despues_que_el(mac):
    rv.instala(mac.raiz / "radar_vivo")
    tarea = plistlib.loads((mac.raiz / "LaunchAgents" / f"{rv.ETIQUETA}.plist").read_bytes())
    assert [x["Minute"] for x in tarea["StartCalendarInterval"]] == list(range(2, 60, 5))
    assert equipo.lee_estado(mac.raiz / "radar")["vivo"] is True
    assert mac.tareas and all(hay for _, hay in mac.tareas), "la carpeta de launchd.log tiene que estar antes de cargar la tarea"


def _ahora(monkeypatch, cuando: datetime) -> None:
    class Reloj(datetime):
        @classmethod
        def now(cls, tz=None):
            return cuando.astimezone(tz)
    monkeypatch.setattr(rv, "datetime", Reloj)


@pytest.fixture
def por_dos_semanas(mac, monkeypatch):
    """Instalada hasta dos semanas después. ``por_dos_semanas(minutos después de esa hora)`` → lo que se envió en esa vuelta."""
    mac.fin, tablero = HORA + timedelta(days=14), Tablero()
    monkeypatch.setattr(rv, "una_vuelta", lambda raiz, imagenes, vuelta=rv.una_vuelta: vuelta(raiz, imagenes, tablero, lambda: rv.datetime.now(rv.UTC)))
    _ahora(monkeypatch, HORA)
    assert rv.main(["--instalar", "--hasta", mac.fin.astimezone().strftime("%Y-%m-%dT%H:%M")]) == 0

    def _corre(minutos: float) -> list:
        """Como la corre macOS: con lo que dice el archivo de la tarea."""
        for nombre, valor in plistlib.loads(_corre.archivo.read_bytes())["EnvironmentVariables"].items():
            monkeypatch.setenv(nombre, valor)
        antes, cuando = len(tablero), mac.fin + timedelta(minutes=minutos)
        _ahora(monkeypatch, cuando)
        deja(mac.raiz / "radar", "PIU", PIURA, hora=cuando.replace(minute=0) - timedelta(minutes=0 if cuando.minute else 60))
        assert rv.main([]) == 0
        return tablero[antes:]
    _corre.mac, _corre.archivo = mac, mac.raiz / "LaunchAgents" / f"{rv.ETIQUETA}.plist"
    return _corre


@pytest.fixture
def en_mac(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")


def test_hasta_la_hora_pedida_envia_y_sigue_instalada(en_mac, por_dos_semanas, capsys):
    assert len(por_dos_semanas(-5)) == 1 and por_dos_semanas.archivo.exists()
    rv.main(["--estado"])
    assert f"se quita sola el {por_dos_semanas.mac.fin.astimezone():%Y-%m-%d a las %H:%M}" in capsys.readouterr().out


@pytest.mark.parametrize("tarde", [0, 4, 9 * 60, 3 * 24 * 60])
def test_pasada_la_hora_no_envia_nada_mas_y_se_quita_aunque_haya_estado_apagada(en_mac, por_dos_semanas, capsys, tarde):
    mac = por_dos_semanas.mac
    mac.tareas.clear()
    assert por_dos_semanas(tarde) == []
    assert not por_dos_semanas.archivo.exists(), "al iniciar sesión macOS carga lo que haya en esa carpeta"
    assert equipo.lee_estado(mac.raiz / "radar")["vivo"] is False
    assert [a for a, _ in mac.tareas] == [("bootout", f"gui/{os.getuid()}/{rv.ETIQUETA}")], "solo la suya, y al final"
    assert rv.main(["--estado"]) == 0 and "terminó, como se pidió" in capsys.readouterr().out


def test_si_macos_la_corta_al_quitarse_ya_no_queda_nada_por_hacer(en_mac, por_dos_semanas, monkeypatch):
    """macOS termina al programa que pide sacar su propia tarea: todo lo demás tiene que estar hecho antes."""
    mac = por_dos_semanas.mac

    def corta(*a):
        assert not por_dos_semanas.archivo.exists() and equipo.lee_estado(mac.raiz / "radar")["vivo"] is False
        raise SystemExit(-15)
    monkeypatch.setattr(equipo, "_launchctl", corta)
    with pytest.raises(SystemExit):
        por_dos_semanas(1)


DE_VERDAD = """
import sys
from pathlib import Path
from tools import equipo
aqui = Path(sys.argv[1])
equipo.ruta_plist = lambda _: aqui / "tarea.plist"
with (aqui / "vueltas").open("a") as f:
    f.write("una ")
if (aqui / "ya es la hora").exists():
    equipo.se_quita_sola(sys.argv[2])
"""


def _espera(que, segundos: int = 60) -> bool:
    limite = time.monotonic() + segundos
    while not (paso := que()) and time.monotonic() < limite:
        time.sleep(0.5)
    return bool(paso)


@pytest.mark.skipif(sys.platform != "darwin" or not os.environ.get("GITHUB_ACTIONS"), reason="carga una tarea de verdad en macOS: solo en las máquinas de GitHub")
def test_en_macos_de_verdad_vuelve_al_iniciar_sesion_y_despues_de_quitarse_no(tmp_path, monkeypatch):
    """Iniciar sesión es cargar los archivos de LaunchAgents: se saca la tarea sin tocar su archivo, como al apagar, y se carga otra vez."""
    etiqueta, archivo = f"io.github.pillb.observatorio-enso.prueba-{os.getpid()}", tmp_path / "tarea.plist"
    lugar, vueltas = f"gui/{os.getuid()}/{etiqueta}", tmp_path / "vueltas"
    monkeypatch.setattr(equipo, "ruta_plist", lambda _: archivo)
    orden = [sys.executable, "-c", DE_VERDAD, str(tmp_path), etiqueta]
    equipo.programa_tarea(etiqueta, equipo.plist(etiqueta, orden, 300, tmp_path / "raiz", {"PYTHONPATH": str(rv.AQUI)}))
    try:
        assert _espera(lambda: vueltas.exists() and vueltas.read_text() == "una ")
        assert equipo._launchctl("bootout", lugar).returncode == 0 and equipo._launchctl("print", lugar).returncode
        assert _espera(lambda: equipo._launchctl("bootstrap", f"gui/{os.getuid()}", str(archivo)).returncode == 0)
        assert _espera(lambda: vueltas.read_text() == "una una "), "al volver a iniciar sesión corre sola"
        (tmp_path / "ya es la hora").touch()
        equipo._launchctl("kickstart", lugar)
        assert _espera(lambda: equipo._launchctl("print", lugar).returncode), "la tarea ya no está cargada"
        assert not archivo.exists() and vueltas.read_text() == "una una una "
    finally:
        equipo._launchctl("bootout", lugar)


def test_con_el_estado_danado_la_fecha_no_se_olvida(en_mac, por_dos_semanas):
    (por_dos_semanas.mac.raiz / "radar_vivo/estado.json").write_text("{")
    assert por_dos_semanas(1) == [] and not por_dos_semanas.archivo.exists()


def test_despues_de_terminar_se_puede_instalar_otra_vez_sin_fecha(en_mac, por_dos_semanas, monkeypatch, capsys):
    por_dos_semanas(1)
    monkeypatch.delenv(rv.HASTA)
    rv.instala(por_dos_semanas.mac.raiz / "radar_vivo")
    assert len(por_dos_semanas(60)) == 1 and por_dos_semanas.archivo.exists()
    rv.main(["--estado"])
    assert "terminó" not in capsys.readouterr().out


@pytest.mark.parametrize("orden", [["--instalar", "--hasta", "2020-01-01T10:00"], ["--estado", "--hasta", "2099-01-01T10:00"], ["--instalar", "--hasta", "enero"]])
def test_una_fecha_que_no_sirve_no_toca_nada(en_mac, mac, orden):
    with pytest.raises(SystemExit):
        rv.main(orden)
    assert mac.tareas == [] and not (mac.raiz / "radar_vivo").exists()


def test_cada_envio_queda_anotado_con_su_hora(corre, tmp_path):
    """Para contar después qué se vio en la página y desde cuándo, sin suponer que salió apenas llegó la imagen."""
    deja(corre.raiz, "PIU", PIURA)
    corre(9)
    corre(14)
    [linea] = [json.loads(x) for p in (tmp_path / "vivo/registro").glob("*.jsonl") for x in p.read_text().splitlines()]
    assert linea == {"cuando": f"{HORA + timedelta(minutes=9):%Y-%m-%dT%H:%M:%SZ}", "envio": {"PIU": f"{HORA:%Y-%m-%dT%H:%M:%SZ}"}}


@pytest.mark.parametrize("vieja, cual", [("radar/programa/tools/radar_senamhi.py", "radar_senamhi.py"), ("radar/programa/enso/disco.py", "radar_senamhi.py"),
                                         ("tormentas/programa/python/tools/radar_vivo.py", "tormentas_equipo.py"), ("tormentas/programa/python/enso/radar/tapado.json", "tormentas_equipo.py")])
def test_no_se_instala_si_alguno_de_los_otros_dos_es_de_otra_version(mac, vieja, cual):
    (mac.raiz / vieja).write_bytes(b"de antes")
    with pytest.raises(RuntimeError, match=f"esta misma versión de {cual}"):
        rv.instala(mac.raiz / "radar_vivo")
    assert mac.tareas == [] and "vivo" not in equipo.lee_estado(mac.raiz / "radar")


def test_lo_que_deja_el_finder_en_una_carpeta_no_es_otra_version(tmp_path):
    for donde in ("aqui", "copia"):
        equipo.escribe(tmp_path / donde / "enso/radar/a.py", b"1")
    equipo.escribe(tmp_path / "aqui/enso/radar/.DS_Store", b"x")
    assert rv._misma_version(tmp_path / "aqui", tmp_path / "copia", ["enso"])
    equipo.escribe(tmp_path / "aqui/enso/radar/b.py", b"1")
    assert not rv._misma_version(tmp_path / "aqui", tmp_path / "copia", ["enso"])


def test_los_cerros_que_aprendio_el_que_guarda_no_salen_como_lluvia(corre):
    cerro = (slice(700, 760), slice(700, 760))
    deja(corre.raiz, "PIU", [], cerros=[cerro])
    [doc] = corre()
    assert doc["radares"][0]["manchasVistas"] == 1, "sin haber aprendido el cerro, parece lluvia"
    fijos = np.zeros((1080, plan.RADARES["PIU"].ancho_mapa), np.uint8)
    fijos[cerro] = 255
    equipo.escribe(corre.raiz / "fijos-PIU.z", dibujo.guarda_fijos(fijos.tobytes()))
    deja(corre.raiz, "PIU", [], minutos=(10,), cerros=[cerro])
    [doc] = corre(19)
    assert doc["radares"][0]["manchasVistas"] == 0 and doc["radares"][0]["distritos"] == []


def test_no_envia_la_imagen_ni_nada_que_diga_de_quien_es_la_computadora(corre):
    deja(corre.raiz, "PIU", PIURA)
    [doc] = corre()
    texto = json.dumps(doc)
    assert str(corre.raiz) not in texto and "png" not in texto.lower() and len(texto) < 120_000


# --- La que baja las imágenes, cuando alguien espera el pronóstico ----------------------------------------------------

def test_viva_pide_la_ultima_cada_10_minutos_aunque_no_llueva_y_apagada_una_por_media_hora():
    def pedidas(viva: bool) -> list[datetime]:
        visto, salen = plan.Visto({}, 40), []
        for minuto in range(0, 180, 5):
            ahora = HORA + timedelta(minutes=minuto)
            publicadas = [HORA + timedelta(minutes=m) for m in range(-60, minuto - 6, 5)]
            while plan.conviene_lista(visto, ahora, viva) and (h := plan.de_la_lista(visto, publicadas, ahora, True, viva)):
                visto.anota(h, 0)
                salen.append((ahora, h))
        return [(a, h) for a, h in salen if a > HORA + timedelta(minutes=30)]
    con, sin = pedidas(True), pedidas(False)
    assert max((b - a).total_seconds() for (_, a), (_, b) in zip(con, con[1:])) <= 900 and len(con) >= 2.5 * len(sin)
    assert all(a - h <= timedelta(minutes=12) for a, h in con), "la que se pide es la última"
    assert len({plan.media_hora(h) for _, h in sin}) == len(sin)


def test_un_dia_seco_con_el_pronostico_prendido_no_pasa_del_tope_diario():
    """Dos radares cada 10 minutos y el tercero cada media hora, con el peso que tienen de verdad (0,7 MB como mucho)."""
    from tools import radar_senamhi as rs
    assert (2 * 144 + 48) * 0.7e6 < rs.TOPE_DIA and radar_archivo.TOPE_BYTES >= 5e9


def test_la_copia_que_se_instala_con_las_tormentas_se_basta_sola(tmp_path):
    """Corre desde otra carpeta, sin alcanzar a ver el repositorio: lo que ``PARTES`` olvide falta aquí y no en la Mac."""
    import os
    import subprocess
    import sys

    from tools import tormentas_equipo as te

    te.copia_programa(te.PYTHON.parent, tmp_path / "programa")
    lee = ("import sys; sys.path.insert(0, 'programa/python'); from tools import radar_vivo, radar_estudio; from enso.radar import documento; "
           "print(radar_vivo.__file__, radar_estudio.__file__, documento.ajustes())")
    entorno = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    r = subprocess.run([sys.executable, "-c", lee], cwd=tmp_path, env=entorno, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and str(te.PYTHON) not in r.stdout, r.stdout + r.stderr
