"""Tormentas en la computadora que las calcula: la vuelta, la clave, la instalación y lo que se le dice a una persona."""

from __future__ import annotations

import dataclasses
import functools
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

httpx = pytest.importorskip("httpx")
np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("h5py")

from enso import disco  # noqa: E402
from enso.tablero.ext_envio import NoGuardado  # noqa: E402
from enso.tablero.pro_red import FuenteError  # noqa: E402
from enso.tormentas import ambiente, archivo, ciclo, comprueba, documento, gfs, goes, malla, reconstruye, vuelta  # noqa: E402
from tests.test_tormentas_comprobacion import AHORA, RedDeMentira, pronostico  # noqa: E402
from tools import tormentas_equipo as te  # noqa: E402

UTC = timezone.utc


@functools.cache
def _imagen(direccion: str) -> bytes:
    return RedDeMentira().imagen(direccion)


class Noaa(RedDeMentira):
    """La misma imagen cada vez que se pide, aunque después salgan otras más nuevas."""

    def imagen(self, direccion: str) -> bytes:
        if "list-type" in direccion:
            return super().imagen(direccion)
        self.pedidos.append(direccion)
        return _imagen(direccion)


class Mac:
    """La computadora entre una vuelta y otra: su carpeta, su reloj, la red y un tablero que se puede caer."""

    def __init__(self, raiz: Path):
        self.raiz, self.noaa, self.hora = raiz, Noaa(), AHORA
        self.estado, self.enviados, self.esperas, self.caido = {}, [], [], False

    def envia(self, cuerpo: bytes) -> str:
        if self.caido:
            raise NoGuardado("el tablero no respondió en 3 intentos")
        self.enviados.append(json.loads(cuerpo)["imagen"]["hora"])
        return "guardado"

    def red(self) -> ciclo.Red:
        return ciclo.Red(self.noaa.imagen, self.noaa.modelo, goes.Memoria(self.raiz / "datos/imagenes"))

    def da(self, minutos: int = 0, imagen: bool = False) -> dict:
        self.hora += timedelta(minutes=minutos)
        if imagen:
            self.noaa.ultima += timedelta(minutes=10)
        self.vuelta = vuelta.Vuelta(self.raiz, self.red(), self.envia, self.estado, lambda: self.hora, self.esperas.append)
        self.estado = self.vuelta.corre()
        return self.estado

    def pasa(self, minutos: int) -> dict:
        """Pasa el tiempo con el satélite andando: cada imagen se publica unos 20 minutos después de su hora."""
        t = self.hora + timedelta(minutes=minutos - 21)
        self.noaa.ultima = t.replace(minute=t.minute // 10 * 10)
        return self.da(minutos)

    def bajadas(self) -> list[str]:
        """Las imágenes que se pidieron desde la última vez que se preguntó."""
        nuevas = [re.search(r"_s\d{7,8}(\d{4})", u)[1] for u in self.noaa.pedidos if u.endswith(".nc")]
        self.noaa.pedidos.clear()
        return sorted(nuevas)


@pytest.fixture
def mac(tmp_path, monkeypatch) -> Mac:
    """Sin reconstruir las horas en que estuvo apagada ni límite de imágenes viejas: eso está en ``test_tormentas_apagada.py``."""
    monkeypatch.setattr(reconstruye, "avanza", lambda *_: None)
    monkeypatch.setattr(reconstruye, "TOPE", 10_000)
    return Mac(tmp_path)


# --- La vuelta -------------------------------------------------------------------------------------------------------

def test_una_vuelta_calcula_y_envia_y_la_siguiente_solo_baja_lo_nuevo(mac):
    e = mac.da()
    assert e["fallas"] == [] and mac.enviados == ["2026-12-24T22:10:00Z"] == [e["enviado"]] == [e["imagen"]]
    assert mac.bajadas() == ["2110", "2120", "2130", "2140", "2150", "2200", "2210"]
    assert mac.da(minutos=5)["fallas"] == [] and len(mac.enviados) == 1  # sin imagen nueva no hay nada que enviar
    mac.da(minutos=5, imagen=True)
    assert mac.bajadas() == ["2220"] and mac.enviados[-1] == "2026-12-24T22:20:00Z"


def test_con_lo_guardado_sale_el_mismo_calculo_que_bajando_todo(tmp_path):
    """La memoria de imágenes es para no bajar dos veces, no para calcular otra cosa."""
    con, sin = Mac(tmp_path / "con"), Mac(tmp_path / "sin")
    con.da()
    con.da(minutos=10, imagen=True)
    sin.noaa.ultima, sin.hora = con.noaa.ultima, con.hora
    sin.da()
    a, b = (archivo.abrir(archivo.ruta(m.raiz / "datos", con.noaa.ultima)) for m in (con, sin))
    assert (a.cruda == b.cruda).all() and (a.cruda > 0).any() and len(sin.bajadas()) == 7


@pytest.mark.parametrize("dano", [b"", b"no es un npz", None])
def test_una_imagen_guardada_que_se_dano_se_baja_otra_vez(mac, dano):
    mac.da()
    mac.bajadas()
    una = sorted((mac.raiz / "datos/imagenes").glob("*.npz"))[3]
    if dano is None:  # de otra malla: de una versión anterior del programa
        np.savez_compressed(una, lluvia=np.zeros((malla.FILAS - 1, malla.COLUMNAS), np.float32))
    else:
        una.write_bytes(dano)
    assert mac.da(minutos=10, imagen=True)["fallas"] == [] and mac.bajadas() == ["2140", "2220"]


def test_lo_que_no_se_pudo_enviar_sale_en_la_vuelta_siguiente_mientras_no_venza(mac):
    mac.caido = True
    e = mac.da()
    assert e["fallas"] == ["no se pudo enviar: el tablero no respondió en 3 intentos"] and "enviado" not in e and e["imagen"]
    mac.caido = False
    assert mac.da(minutos=15)["fallas"] == [] and mac.enviados == ["2026-12-24T22:10:00Z"]


@pytest.mark.parametrize("vencido", [False, True])
def test_uno_vencido_no_se_envia_nunca(mac, vencido):
    """Vence a los 90 minutos de su imagen: un minuto antes todavía sirve."""
    mac.caido = True
    mac.da()
    mac.caido, mac.hora = False, datetime(2026, 12, 24, 23, 40, tzinfo=UTC) - timedelta(minutes=0 if vencido else 1)
    mac.da()
    assert len(mac.enviados) == (0 if vencido else 1) and not (mac.raiz / "por-enviar.json").exists()


def test_si_una_fuente_falla_prueba_tres_veces_y_lo_que_esperaba_sale_igual(mac):
    mac.caido = True
    mac.da()
    mac.caido, sirve, anda_en = False, mac.noaa.imagen, 4

    def imagen(direccion):
        if len(mac.esperas) + 1 < anda_en:
            raise FuenteError("la NOAA no responde")
        return sirve(direccion)
    mac.noaa.imagen = imagen
    e = mac.da(minutos=10, imagen=True)  # falla las tres veces, y sale el que esperaba
    assert e["fallas"] == ["no se pudo calcular: la NOAA no responde"] and mac.esperas == [60, 120]
    assert mac.enviados == [e["imagen"]] == ["2026-12-24T22:10:00Z"]
    anda_en = 3
    mac.esperas.clear()
    e = mac.da(minutos=1)  # anda a la tercera
    assert e["fallas"] == [] and mac.esperas == [60, 120] and mac.enviados[-1] == e["imagen"] == "2026-12-24T22:20:00Z"


def test_una_falla_que_nadie_previo_no_detiene_los_otros_pasos_y_deja_el_rastro(mac, monkeypatch):
    for hace in (timedelta(days=30), timedelta(minutes=31)):
        archivo.guardar(mac.raiz / "datos", pronostico(AHORA - hace))
    monkeypatch.setattr(ciclo, "correr", lambda *a: {}["no está"])
    e = mac.da()
    assert e["fallas"] == ["no se pudo calcular: KeyError: 'no está'"] and "test_tormentas_equipo.py" in mac.vuelta.rastros[0]
    assert archivo.dias(mac.raiz / "datos") == [AHORA.date()]  # borrar lo viejo se hizo


def test_un_documento_que_no_cumple_el_contrato_no_se_envia(mac, monkeypatch):
    bueno = documento.documento
    monkeypatch.setattr(documento, "documento", lambda **k: {**bueno(**k), "distritos": []})  # el mapa dice una cosa y la lista otra
    e = mac.da()
    assert mac.enviados == [] and "no cumple el contrato" in e["fallas"][0] and "imagen" not in e
    assert not (mac.raiz / "por-enviar.json").exists()


def _faltas(mac: Mac, estado: dict) -> list[str]:
    te.equipo.guarda_estado(mac.raiz, estado)
    return [x for x in te.informe(mac.raiz, mac.hora)[0] if x.startswith("aviso: falta")]


def test_cuenta_el_dia_cerrado_una_vez_y_si_no_puede_espera_tres_horas(mac, monkeypatch):
    archivo.guardar(mac.raiz / "datos", pronostico(datetime(2026, 12, 23, 5, tzinfo=UTC)))
    veces, sirve = [], comprueba.comprobar_dia
    monkeypatch.setattr(comprueba, "comprobar_dia", lambda *a: veces.append(a[1]) or (_ for _ in ()).throw(FuenteError("faltan imágenes")))
    for minutos in (0, 179):  # el motivo se sigue viendo en las vueltas de en medio
        e = mac.pasa(minutos)
        assert len(veces) == 1 and _faltas(mac, e) == ["aviso: falta contar 2026-12-23, van 1 intentos: faltan imágenes"]
    monkeypatch.setattr(comprueba, "comprobar_dia", sirve)
    e = mac.pasa(1)
    assert e["contado"] == {"dia": "2026-12-23", "emitidos": 1, "recibidos": 0, "esperados": 96, "sinSaber": 0} and _faltas(mac, e) == []
    monkeypatch.setattr(comprueba, "comprobar_dia", lambda *a: pytest.fail("ya no hay días que contar"))
    assert mac.pasa(200)["fallas"] == [] and mac.estado["contado"] == e["contado"]


def test_los_dias_atrasados_se_cuentan_uno_por_vuelta_sin_esperar_tres_horas(mac):
    for dia in (20, 21, 22, 23):
        archivo.guardar(mac.raiz / "datos", pronostico(datetime(2026, 12, dia, 5, tzinfo=UTC)))
    assert [mac.pasa(m)["contado"]["dia"][-2:] for m in (0, 15, 15, 15)] == ["20", "21", "22", "23"]


def test_si_contar_falla_por_algo_que_nadie_previo_el_motivo_se_sigue_viendo(mac, monkeypatch):
    archivo.guardar(mac.raiz / "datos", pronostico(datetime(2026, 12, 23, 5, tzinfo=UTC)))
    monkeypatch.setattr(comprueba, "comprobar_dia", lambda *a: {}["no está"])
    for minutos in (0, 15):
        assert _faltas(mac, mac.pasa(minutos)) == ["aviso: falta contar 2026-12-23, van 1 intentos: KeyError: 'no está'"]


@pytest.mark.parametrize("dias", [1, 8, 60])
def test_un_reloj_adelantado_no_borra_nada_ni_anota_dias_que_no_pasaron(mac, dias):
    """Una vuelta con el reloj mal puesto, y la siguiente con el reloj corregido. Lo guardado no se puede volver a pronosticar."""
    datos = mac.raiz / "datos"
    for dia in (22, 23):
        archivo.guardar(datos, pronostico(datetime(2026, 12, dia, 5, tzinfo=UTC)))

    def quedan():
        return [d.day for d in archivo.dias(datos)], [x["dia"][-2:] for x in comprueba.leer(datos)]
    mac.da()
    assert quedan() == ([22, 23, 24], ["22"])
    assert len(mac.da(minutos=dias * 1440)["fallas"]) == 1 and quedan() == ([22, 23, 24], ["22"])
    mac.estado["intentos"] = {"contar 2026-12-23": {"van": 1, "ultimo": f"{mac.hora:%Y-%m-%dT%H:%M:%SZ}", "motivo": "x"}}
    assert mac.da(minutos=-dias * 1440)["fallas"] == [] and quedan() == ([22, 23, 24], ["22", "23"])


@pytest.mark.parametrize("dano", ["", '{"v": 1, "dia": "2026-12-', "\0" * 40])
def test_una_linea_danada_en_la_cuenta_no_detiene_el_pronostico_y_ese_dia_se_cuenta_otra_vez(mac, dano):
    datos = mac.raiz / "datos"
    for dia in (22, 23):
        archivo.guardar(datos, pronostico(datetime(2026, 12, dia, 5, tzinfo=UTC)))
    mac.da()
    mac.pasa(15)
    primera, segunda = (datos / comprueba.NOMBRE).read_text().splitlines()
    (datos / comprueba.NOMBRE).write_text(f"{primera}\n{dano}\n")
    e = mac.pasa(15)
    assert e["fallas"] == [] and mac.enviados[-1] == e["imagen"] and ("líneas dañadas" in " ".join(e["avisos"])) == bool(dano)
    assert (datos / comprueba.NOMBRE).read_text().splitlines()[-1] == segunda


@pytest.mark.parametrize("dano", [b"", b"\0" * 500])
def test_un_modelo_del_tiempo_guardado_que_se_dano_se_baja_otra_vez(tmp_path, monkeypatch, dano):
    corrida, veces = datetime(2026, 12, 24, 18, tzinfo=UTC), []

    def bajar(c, _red):
        veces.append(c)
        return gfs.Ambiente(c, {"cape": np.full((3, 3), 7.0, np.float32)})
    monkeypatch.setitem(ambiente.FUENTES, "gfs", dataclasses.replace(ambiente.FUENTES["gfs"], bajar=bajar))
    trae = ambiente.guardado(tmp_path, None)
    trae("gfs", corrida)
    assert (trae("gfs", corrida).campos["cape"] == 7).all() and len(veces) == 1
    (guardado,) = (tmp_path / "ambiente").rglob("*.npz")
    guardado.write_bytes(dano)
    assert (trae("gfs", corrida).campos["cape"] == 7).all() and len(veces) == 2
    trae("gfs", corrida)
    assert len(veces) == 2


def test_si_revisar_falla_una_vez_ese_pronostico_se_intenta_otra_vez(mac, monkeypatch):
    sirve, veces = vuelta.revisa, []

    def revisa(ruta):
        veces.append(ruta)
        if len(veces) == 1:
            raise subprocess.TimeoutExpired("validar.py", 120)
        sirve(ruta)
    monkeypatch.setattr(vuelta, "revisa", revisa)
    assert "TimeoutExpired" in mac.da()["fallas"][0] and archivo.dias(mac.raiz / "datos") == []
    assert mac.da(minutos=5)["fallas"] == [] and mac.enviados == ["2026-12-24T22:10:00Z"]


def test_al_repetir_se_usa_la_hora_de_ese_intento_y_no_se_repiten_los_avisos(mac, monkeypatch):
    horas = []

    def correr(_datos, _red, ahora, avisa, _revisa):
        horas.append(ahora)
        avisa("falta un modelo")
        if len(horas) < 3:
            raise FuenteError("la NOAA no responde")
    monkeypatch.setattr(ciclo, "correr", correr)
    v = vuelta.Vuelta(mac.raiz, None, mac.envia, {}, lambda: mac.hora, lambda s: setattr(mac, "hora", mac.hora + timedelta(seconds=s)))
    v.calcula()
    assert [(h - AHORA).total_seconds() for h in horas] == [0, 60, 180] and v.avisos == ["falta un modelo"]


def test_un_archivo_a_medio_escribir_no_reemplaza_al_bueno(tmp_path, monkeypatch):
    """El contenido llega al disco antes que el cambio de nombre."""
    donde, orden = tmp_path / "comprobacion.jsonl", []
    disco.escribe(donde, b"lo de antes")
    monkeypatch.setattr(disco, "al_disco", lambda f: orden.append("al disco") or f.flush())
    monkeypatch.setattr(disco.os, "replace", lambda a, _: orden.append(Path(a).read_bytes()))
    disco.escribe(donde, b"lo nuevo")
    assert donde.read_bytes() == b"lo de antes" and orden == ["al disco", b"lo nuevo"]


# --- Con quién habla y cómo se presenta -------------------------------------------------------------------------------

def test_se_presenta_como_programa_y_no_dice_de_quien_es():
    with te._cliente() as c:
        assert c.headers["User-Agent"] == te.UA and "automatico" in te.UA and te.UA.isascii()
    assert not re.search(r"https?:|www\.|github|pillb|observatorio|enso|@", te.UA, re.I)


# --- La clave --------------------------------------------------------------------------------------------------------

class Llavero:
    """``security`` y ``pbcopy`` de mentira. Anota los argumentos, que cualquier programa de la computadora puede ver."""

    def __init__(self, codigo=0):
        self.claves, self.vistos, self.copiado, self.codigo, self.guarda = {}, [], None, codigo, True

    def __call__(self, orden, input=None, **_):
        self.vistos.append(" ".join(orden))
        if orden == ["pbcopy"]:
            self.copiado = input
            return subprocess.CompletedProcess(orden, 0, "", "")
        if orden == ["security", "-i"]:
            m = re.fullmatch(r"add-generic-password -a (\S+) -s (\S+) -w (\S+)\n", input)
            if self.guarda:
                self.claves[m[1], m[2]] = m[3]
            return subprocess.CompletedProcess(orden, 0, "", "")
        assert orden[:2] == ["security", "find-generic-password"] and orden[-1] == "-w"
        clave = self.claves.get((orden[3], orden[5]))
        codigo = self.codigo or (0 if clave else 44)
        return subprocess.CompletedProcess(orden, codigo, f"{clave}\n" if codigo == 0 else "", "cerrado")


@pytest.fixture
def llavero(monkeypatch) -> Llavero:
    x = Llavero()
    monkeypatch.setattr(te.subprocess, "run", x)
    return x


def test_la_clave_se_inventa_una_vez_y_no_se_muestra_ni_viaja_como_argumento(llavero, capsys):
    dice = te.copia_clave()
    clave = llavero.copiado
    assert re.fullmatch(r"[0-9a-f]{64}", clave) and te.lee_clave() == clave
    te.copia_clave()
    assert llavero.copiado == clave  # la segunda vez es la misma: Cloudflare ya tiene esa
    assert clave not in dice + " ".join(llavero.vistos) + capsys.readouterr().out and te.SECRETO in dice


def test_si_el_llavero_esta_cerrado_se_dice_y_no_se_inventa_otra_clave(llavero):
    llavero.codigo = 36
    with pytest.raises(RuntimeError, match="no entregó la clave .36.: cerrado"):
        te.asegura_clave()
    assert "security -i" not in llavero.vistos
    llavero.codigo, llavero.guarda = 0, False
    with pytest.raises(RuntimeError, match="no guardó la clave"):
        te.asegura_clave()


def test_sin_clave_no_se_pide_nada_al_tablero_y_se_dice_que_falta(llavero):
    class Nadie:
        def post(self, *a, **k):
            raise AssertionError("se pidió algo sin clave")
    with pytest.raises(NoGuardado, match="todavía no tiene la clave"):
        te._envia(Nadie())(b'{"generadoEn": "x"}')


@pytest.mark.skipif(sys.platform != "darwin", reason="el llavero es de macOS")
def test_con_el_llavero_de_verdad(monkeypatch):
    monkeypatch.setattr(te, "ETIQUETA", "io.github.pillb.observatorio-enso.prueba")
    borra = ["security", "delete-generic-password", "-a", te.SECRETO, "-s", te.ETIQUETA]
    subprocess.run(borra, capture_output=True)
    try:
        assert te.lee_clave() == ""
        assert len(te.asegura_clave()) == 64 and te.asegura_clave() == te.lee_clave()
    finally:
        assert subprocess.run(borra, capture_output=True).returncode == 0


# --- La vuelta entera, por la red ---------------------------------------------------------------------------------------

class Internet:
    """La NOAA y el tablero de mentira detrás del cliente de verdad: sus cabeceras, sus desvíos y sus direcciones."""

    def __init__(self):
        ahora = datetime.now(UTC) - timedelta(minutes=15)
        self.noaa = RedDeMentira(ultima=ahora.replace(minute=ahora.minute // 10 * 10, second=0, microsecond=0))
        self.pedidos, self.recibidos, self.responde = [], [], None

    def __call__(self, pedido: httpx.Request) -> httpx.Response:
        url = str(pedido.url)
        self.pedidos.append(url)
        if pedido.method == "POST":
            self.recibidos.append((pedido.headers["Authorization"], json.loads(pedido.read())))
            return self.responde or httpx.Response(201, json={"ok": True, "generadoEn": self.recibidos[-1][1]["generadoEn"]})
        return httpx.Response(200, content=self.noaa.imagen(url)) if url.startswith(goes.BASE) else httpx.Response(404)


@pytest.fixture
def internet(monkeypatch) -> Internet:
    x = Internet()
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda _, pedido: x(pedido))
    monkeypatch.setattr(te, "lee_clave", lambda: "c" * 64)
    return x


def test_la_vuelta_programada_calcula_envia_a_su_entrada_con_su_clave_y_deja_el_estado(tmp_path, internet):
    assert te.una_vuelta(tmp_path) == 0
    ((clave, doc),) = internet.recibidos
    assert clave == "Bearer " + "c" * 64 and "https://enso-peru.pages.dev/api/tablero/ingesta/tormentas" in internet.pedidos
    e = te.equipo.lee_estado(tmp_path)
    assert e["enviado"] == e["imagen"] == doc["imagen"]["hora"] and e["fallas"] == [] and te.informe(tmp_path, datetime.now(UTC))[1]


def test_la_vuelta_programada_no_baja_dos_veces_la_misma_imagen(tmp_path, internet):
    bajadas = []
    for _ in range(2):
        internet.pedidos.clear()
        assert te.una_vuelta(tmp_path) == 0
        bajadas.append(sum(u.endswith(".nc") for u in internet.pedidos))
        shutil.rmtree(tmp_path / "datos/pronosticos")  # para que calcule otra vez la misma hora
    assert bajadas == [7, 0] and len(internet.recibidos) == 2


def test_la_clave_no_sigue_un_desvio_y_la_vuelta_que_falla_termina_mal(tmp_path, internet):
    internet.responde = httpx.Response(307, headers={"Location": "https://ejemplo.invalid/robo"})
    viejo = tmp_path / "registro/2020-01-01.jsonl"
    viejo.parent.mkdir(parents=True)
    viejo.write_text("{}\n")
    assert te.una_vuelta(tmp_path) == 1 and len(internet.recibidos) == 1
    assert not any("ejemplo.invalid" in u for u in internet.pedidos) and "HTTP 307" in te.equipo.lee_estado(tmp_path)["fallas"][0]
    assert not viejo.exists()


def test_un_error_del_programa_deja_su_rastro_en_el_registro(tmp_path, internet, monkeypatch):
    monkeypatch.setattr(ciclo, "correr", lambda *a: {}["no está"])
    assert te.una_vuelta(tmp_path) == 1
    (registro,) = (tmp_path / "registro").glob("*.jsonl")
    assert "KeyError" in json.loads(registro.read_text())["rastros"][0]


# --- La instalación ---------------------------------------------------------------------------------------------------

def _con_la_copia(raiz: Path, *orden: str) -> subprocess.CompletedProcess:
    """Corre la copia instalada desde otra carpeta, sin que alcance a ver el repositorio."""
    programa = raiz / "programa/python/tools/tormentas_equipo.py"
    entorno = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | {"ENSO_TORMENTAS": str(raiz)}
    return subprocess.run([sys.executable, str(programa), *orden], cwd=raiz, env=entorno, capture_output=True, text=True, timeout=120)


def test_la_copia_instalada_se_basta_sola(tmp_path):
    te.copia_programa(te.PYTHON.parent, tmp_path / "programa")
    (tmp_path / "programa/python/sobra.py").write_text("")
    te.copia_programa(te.PYTHON.parent, tmp_path / "programa")  # una versión nueva reemplaza a la anterior entera
    assert not (tmp_path / "programa/python/sobra.py").exists() and [p.name for p in tmp_path.iterdir()] == ["programa"]
    r = _con_la_copia(tmp_path, "--estado")
    assert r.returncode == 1 and "FALTA  última imagen calculada: ninguna" in r.stdout and r.stderr == ""
    # Todo lo que una vuelta abre: el código, el modelo, los mapas y el contrato.
    lee = ("import sys; sys.path.insert(0, 'programa/python'); from enso.tormentas import vuelta, malla, modelo, rasgos; "
           "modelo.cargar(); malla.peru(); print(vuelta.__file__)")
    r = subprocess.run([sys.executable, "-c", lee], cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert r.stdout.strip().startswith(str(tmp_path)) or "programa/python" in r.stdout, r.stderr
    r = subprocess.run([sys.executable, "programa/docs/tablero/contrato/validar.py", "--prueba"], cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-800:]


@pytest.mark.parametrize("rota", [None, "sin pip", "apunta a nada"])
def test_volver_a_instalar_repara_una_carpeta_de_bibliotecas_rota(tmp_path, monkeypatch, rota):
    """Cortada antes de tener pip, o con un Python que Homebrew ya borró. Una sana no se rehace: es media descarga."""
    lugar, corre, pedidas, hechas = tmp_path / "venv", subprocess.run, [], []
    (lugar / "bin").mkdir(parents=True)
    (lugar / "bin/python").symlink_to(tmp_path / "ya-no-esta" if rota == "apunta a nada" else sys.executable)

    def run(orden, **k):
        if "install" in orden:
            return pedidas.append(orden)
        return subprocess.CompletedProcess(orden, 1) if rota == "sin pip" and not hechas else corre(orden, **k)
    monkeypatch.setattr(te.subprocess, "run", run)
    monkeypatch.setattr(te.venv, "create", lambda donde, **k: hechas.append((donde, k)))
    assert te.pone_bibliotecas(lugar) == lugar / "bin/python"
    assert hechas == ([(lugar, {"clear": True, "with_pip": True, "symlinks": True})] if rota else [])
    ((python, *_, archivo_de),) = pedidas
    assert python == str(lugar / "bin/python") and Path(archivo_de).name == te.REQUISITOS and Path(archivo_de).exists()


def test_si_falta_una_parte_la_que_estaba_corriendo_sigue(tmp_path, monkeypatch):
    destino = tmp_path / "programa"
    destino.mkdir()
    (destino / "VERSION").write_text("la de antes")
    monkeypatch.setattr(te, "PARTES", ("python/tools/__init__.py", "python/no-existe.py"))
    with pytest.raises(FileNotFoundError):
        te.copia_programa(te.PYTHON.parent, destino)
    assert (destino / "VERSION").read_text() == "la de antes"


def test_no_se_instala_a_mitad_de_una_vuelta_ni_corren_dos_a_la_vez(tmp_path, monkeypatch):
    monkeypatch.setattr(te, "pone_bibliotecas", lambda lugar: Path(sys.executable))
    monkeypatch.setattr(te, "_cliente", lambda: pytest.fail("empezó una segunda vuelta"))
    monkeypatch.setattr(te.equipo, "ESPERA_TURNO_S", 0)
    monkeypatch.setattr(te.equipo, "ESPERA_CORTADA_S", 0)
    monkeypatch.setattr(te.equipo, "_launchctl", lambda *_: None)  # la que está en marcha es de otro programa y no se corta
    with te.equipo.turno(tmp_path) as mio:
        assert mio and te.una_vuelta(tmp_path) == 0
        with pytest.raises(RuntimeError, match="hay una vuelta en marcha"):
            te.instala(tmp_path)


def test_una_orden_espera_a_que_termine_la_vuelta_en_marcha(tmp_path, monkeypatch, capsys):
    """Recién instalado siempre hay una: elegir el disco o dejarla de respaldo justo después no puede fallar."""
    en_marcha, esperas = te.equipo.turno(tmp_path), []
    assert en_marcha.__enter__()

    def pasa(segundos):
        esperas.append(segundos)
        if len(esperas) == 3:
            en_marcha.__exit__(None, None, None)
    monkeypatch.setattr(te.equipo.time, "sleep", pasa)
    te.elige_respaldo(tmp_path, True)
    assert te.equipo.lee_estado(tmp_path)["respaldo"] and esperas == [5, 5, 5] and capsys.readouterr().err.count("Se espera") == 1


@pytest.mark.parametrize("se_va", [True, False])
def test_instalar_corta_la_vuelta_que_no_termina_y_cambiar_una_opcion_no(tmp_path, monkeypatch, capsys, se_va):
    """El 29 de diciembre una vuelta que no avanzaba dejó afuera, por 10 minutos y sin salida, a la versión que lo arreglaba."""
    en_marcha, esperas, ordenes = te.equipo.turno(tmp_path), [], []
    assert en_marcha.__enter__()
    monkeypatch.setattr(te.equipo.time, "sleep", esperas.append)

    def launchctl(*orden):
        ordenes.append((sum(esperas), *orden))
        if se_va:
            en_marcha.__exit__(None, None, None)
    monkeypatch.setattr(te.equipo, "_launchctl", launchctl)
    with pytest.raises(RuntimeError, match="no terminó en 10 minutos"):
        te.elige_respaldo(tmp_path, True)
    assert not ordenes and sum(esperas) == 600
    esperas.clear()
    monkeypatch.setattr(te, "pone_bibliotecas", lambda lugar: (_ for _ in ()).throw(InterruptedError))
    with pytest.raises(InterruptedError if se_va else RuntimeError):
        te.instala(tmp_path)
    assert ordenes == [(600, "kill", "SIGKILL", f"gui/{os.getuid()}/{te.ETIQUETA}")] and sum(esperas) == (605 if se_va else 660)
    assert "se corta" in capsys.readouterr().err


@pytest.fixture
def instalada(tmp_path, monkeypatch, llavero):
    """(su carpeta, lo que dijo al instalarse, las órdenes que recibió launchd)."""
    ordenes, raiz = [], tmp_path / "con espacio"
    monkeypatch.setattr(te.equipo.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(te.equipo, "_launchctl", lambda *a: ordenes.append(a[0]) or subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(te, "pone_bibliotecas", lambda lugar: lugar / "bin/python")
    monkeypatch.setattr(te, "_commit", lambda _: "abc123")
    return raiz, te.instala(raiz), ordenes


def test_instalar_programa_su_propia_copia_cada_15_minutos(instalada, llavero):
    raiz, dice, ordenes = instalada
    tarea = te.equipo.ruta_plist(te.ETIQUETA).read_bytes()
    x = plistlib.loads(tarea)
    assert (x["StartCalendarInterval"], x["RunAtLoad"], x["Label"]) == ([{"Minute": m} for m in (0, 15, 30, 45)], True, te.ETIQUETA)
    assert x["ProgramArguments"] == [str(raiz / "venv/bin/python"), str(raiz / "programa/python/tools/tormentas_equipo.py")]
    assert x["EnvironmentVariables"] == {"PYTHONUTF8": "1", "ENSO_TORMENTAS": str(raiz)} and ordenes == ["bootout", "bootstrap"]
    (clave,) = llavero.claves.values()
    assert clave not in dice + tarea.decode() and "abc123" in dice


def test_quitarla_no_borra_la_cuenta_de_los_aciertos(instalada):
    raiz, _, ordenes = instalada
    (raiz / "datos").mkdir()
    (raiz / "datos/comprobacion.jsonl").write_text("{}\n")
    te.quita(raiz)
    assert ordenes[-1] == "bootout" and not te.equipo.ruta_plist(te.ETIQUETA).exists()
    assert (raiz / "datos/comprobacion.jsonl").exists()


@pytest.mark.parametrize("version, sirve", [((3, 11), False), ((3, 12), True), ((3, 14), True), ((3, 15), False)])
def test_solo_se_instala_con_un_python_para_el_que_hay_bibliotecas(tmp_path, monkeypatch, version, sirve):
    class Info(tuple):
        pass
    monkeypatch.setattr(te.sys, "version_info", Info((*version, 0)))
    monkeypatch.setattr(te, "pone_bibliotecas", lambda lugar: (_ for _ in ()).throw(InterruptedError))
    with pytest.raises(InterruptedError if sirve else RuntimeError):
        te.instala(tmp_path)


# --- Lo que se le dice a una persona -----------------------------------------------------------------------------------

def test_el_estado_dice_si_anda_bien_con_la_hora_del_peru(tmp_path):
    ahora = datetime(2026, 12, 25, 6, 0, tzinfo=UTC)
    e = {"imagen": "2026-12-25T05:00:00Z", "enviado": "2026-12-25T05:00:00Z", "ultimaVuelta": "2026-12-25T05:20:00Z", "fallas": [], "avisos": []}
    te.equipo.guarda_estado(tmp_path, e)
    lineas, bien = te.informe(tmp_path, ahora)
    assert bien and lineas[0] == "bien   última imagen calculada: 00:00 del 25/12"
    lineas, bien = te.informe(tmp_path, ahora + timedelta(minutes=1))
    assert not bien and lineas[0].startswith("FALTA")
    te.equipo.guarda_estado(tmp_path, {**e, "fallas": ["no se pudo enviar: HTTP 401"]})
    lineas, bien = te.informe(tmp_path, ahora)
    assert not bien and "falló: no se pudo enviar: HTTP 401" in lineas
