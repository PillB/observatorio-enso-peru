"""Tormentas en la computadora que las calcula: la vuelta, la clave, la instalación y lo que se le dice a una persona."""

from __future__ import annotations

import functools
import json
import os
import plistlib
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("h5py")

from enso.tablero.ext_envio import NoGuardado  # noqa: E402
from enso.tablero.pro_red import FuenteError  # noqa: E402
from enso.tormentas import archivo, ciclo, comprueba, goes, malla, vuelta  # noqa: E402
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

    def da(self, minutos: int = 0, imagen: bool = False) -> dict:
        self.hora += timedelta(minutes=minutos)
        if imagen:
            self.noaa.ultima += timedelta(minutes=10)
        red = ciclo.Red(self.noaa.imagen, self.noaa.modelo, goes.Memoria(self.raiz / "datos/imagenes"))
        self.vuelta = vuelta.Vuelta(self.raiz, red, self.envia, self.estado, lambda: self.hora, self.esperas.append)
        self.estado = self.vuelta.corre()
        return self.estado

    def bajadas(self) -> list[str]:
        """Las imágenes que se pidieron desde la última vez que se preguntó."""
        nuevas = [re.search(r"_s\d{7,8}(\d{4})", u)[1] for u in self.noaa.pedidos if u.endswith(".nc")]
        self.noaa.pedidos.clear()
        return sorted(nuevas)


@pytest.fixture
def mac(tmp_path) -> Mac:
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
    archivo.guardar(mac.raiz / "datos", pronostico(AHORA - timedelta(days=30)))
    monkeypatch.setattr(ciclo, "correr", lambda *a: {}["no está"])
    e = mac.da()
    assert e["fallas"] == ["no se pudo calcular: KeyError: 'no está'"] and "test_tormentas_equipo.py" in mac.vuelta.rastros[0]
    assert archivo.dias(mac.raiz / "datos") == []  # borrar lo viejo se hizo


def test_un_documento_que_no_cumple_el_contrato_no_se_envia(mac, monkeypatch):
    bueno = ciclo.correr
    monkeypatch.setattr(ciclo, "correr", lambda *a: {**bueno(*a), "distritos": []})  # el mapa dice una cosa y la lista otra
    e = mac.da()
    assert mac.enviados == [] and "no cumple el contrato" in e["fallas"][0] and "imagen" not in e
    assert not (mac.raiz / "por-enviar.json").exists()


def test_cuenta_el_dia_cerrado_una_vez_y_si_no_puede_espera_tres_horas(mac, monkeypatch):
    archivo.guardar(mac.raiz / "datos", pronostico(datetime(2026, 12, 23, 5, tzinfo=UTC)))
    veces, sirve = [], comprueba.comprobar_dia
    monkeypatch.setattr(comprueba, "comprobar_dia", lambda *a: veces.append(a[1]) or (_ for _ in ()).throw(FuenteError("faltan imágenes")))
    assert "no se pudo comprobar el 2026-12-23: faltan imágenes" in mac.da()["avisos"] and len(veces) == 1
    mac.da(minutos=179)
    assert len(veces) == 1
    monkeypatch.setattr(comprueba, "comprobar_dia", sirve)
    e = mac.da(minutos=1)
    assert e["contado"] == {"dia": "2026-12-23", "emitidos": 1, "esperados": 96, "sinSaber": 0}
    antes = e["intentoDeContar"]
    assert mac.da(minutos=200)["intentoDeContar"] == antes and mac.estado["contado"] == e["contado"]  # ya no hay días que contar


def test_borra_los_pronosticos_de_mas_de_21_dias_y_nunca_la_cuenta(mac):
    datos = mac.raiz / "datos"
    for dias in (21, 22):
        archivo.guardar(datos, pronostico(AHORA - timedelta(days=dias)))
    (datos / comprueba.NOMBRE).write_text("")
    memoria = goes.Memoria(datos / "imagenes")
    for horas in (9 * 24, 9 * 24 + 1):  # un día se puede contar hasta una semana después
        memoria.guarda(RedDeMentira.clave(AHORA.replace(minute=0) - timedelta(hours=horas - 1)), goes.Imagen(AHORA, np.zeros((malla.FILAS, malla.COLUMNAS), np.float32)))
    mac.da()
    assert archivo.dias(datos) == [(AHORA - timedelta(days=21)).date(), AHORA.date()] and (datos / comprueba.NOMBRE).exists()
    assert not (datos / f"pronosticos/{AHORA - timedelta(days=22):%Y/%m/%d}").exists()
    assert sum("_s202612" in p.name and p.stem < "RRQPEF_v3r0_g19_s2026122400" for p in (datos / "imagenes").glob("*.npz")) == 1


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
    with te.equipo.turno(tmp_path) as mio:
        assert mio and te.una_vuelta(tmp_path) == 0
        with pytest.raises(RuntimeError, match="hay una vuelta en marcha"):
            te.instala(tmp_path)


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
    assert (x["StartInterval"], x["RunAtLoad"], x["Label"]) == (900, True, te.ETIQUETA) and te.ETIQUETA != te.equipo.ETIQUETA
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


def test_el_registro_guarda_90_dias(tmp_path):
    ahora = datetime(2026, 12, 25, 6, 0, tzinfo=UTC)
    for dias in (90, 91):
        te.equipo.anota(tmp_path, ahora - timedelta(days=dias))
    te._poda_registro(tmp_path, ahora)
    assert [f.stem for f in (tmp_path / "registro").iterdir()] == ["2026-09-26"]
