"""Tormentas en la computadora de una persona: se duerme a la mitad de un cálculo, se corta la luz o el internet, y vuelve después de horas
o de semanas. Qué recupera, qué no pierde y cuánto espacio ocupa."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import types
import time
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import pytest

httpx = pytest.importorskip("httpx")
np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("h5py")

from enso import disco  # noqa: E402
from enso.tormentas import archivo, ciclo, comprueba, goes, malla, rasgos, recalibra, reconstruye, vuelta  # noqa: E402
from tests.test_tormentas_comprobacion import AHORA, dias_con, pronostico  # noqa: E402
from tests.test_tormentas_equipo import Mac, Noaa  # noqa: E402
from tools import equipo, tormentas_aguante  # noqa: E402
from tools import tormentas_equipo as te  # noqa: E402

UTC = timezone.utc
SECA = np.zeros((malla.FILAS, malla.COLUMNAS), np.float32)


class Rapida(Noaa):
    """La lista de siempre y las imágenes vacías."""

    def imagen(self, direccion: str) -> bytes:
        if "list-type" in direccion:
            return super().imagen(direccion)
        self.pedidos.append(direccion)
        return b""


def _calcula_poco(imagenes, _ambientes, _m):
    ventanas = [rasgos.limites(imagenes[-1].hora, n) for n in rasgos.VENTANAS]
    return ciclo.Calculo(ventanas, np.zeros((4, 250, 190), np.uint8), [])


@pytest.fixture
def liviana(tmp_path, monkeypatch) -> Mac:
    """La computadora sin las cuentas pesadas, para lo que depende de los días y no de la lluvia: todo seco y siempre el mismo pronóstico."""
    monkeypatch.setattr(goes, "leer", lambda contenido, clave: goes.Imagen(goes._hora_de(clave), SECA))
    monkeypatch.setattr(goes.Memoria, "guarda", lambda self, clave, _: disco.escribe(self._ruta(clave), b"seca"))
    monkeypatch.setattr(goes.Memoria, "abre", lambda self, clave: goes.Imagen(goes._hora_de(clave), SECA) if self._ruta(clave).exists() else None)
    monkeypatch.setattr(ciclo, "calcular", _calcula_poco)
    monkeypatch.setattr(comprueba, "cuenta_dia", lambda _ps, _is: (comprueba.Cuenta(), 0))
    monkeypatch.setattr(vuelta, "revisa", lambda _: None)
    m = Mac(tmp_path)
    m.noaa = Rapida()
    return m


def _prendida(mac: Mac, horas: float, cada: int = 15) -> None:
    for _ in range(int(horas * 60 / cada)):
        assert mac.pasa(cada)["fallas"] == []


def _lineas(carpeta: Path) -> dict[str, tuple[int, int]]:
    lineas = comprueba.leer(carpeta)
    assert len({x["dia"] for x in lineas}) == len(lineas), "un día contado dos veces"
    return {x["dia"]: (x["emitidos"], x["esperados"]) for x in lineas}


# --- Volver después de estar apagada ----------------------------------------------------------------------------------

def test_lo_reconstruido_es_lo_mismo_que_se_habria_calculado_a_esa_hora(tmp_path):
    """Con las cuentas de verdad. La que estuvo prendida calculó con la imagen de las 22:00 cuando era la última; la otra lo rehace dos días
    después, con todas las imágenes de después ya publicadas."""
    a_tiempo, despues = Mac(tmp_path / "a"), Mac(tmp_path / "b")
    hora = datetime(2026, 12, 24, 22, tzinfo=UTC)
    a_tiempo.noaa.ultima, a_tiempo.hora = hora, hora + timedelta(minutes=20)
    a_tiempo.da()
    despues.noaa.ultima += timedelta(days=2)
    reconstruye.una_hora(despues.raiz / "datos", ciclo.Red(despues.noaa.imagen, despues.noaa.modelo), hora, lambda _: None)
    uno, otro = (archivo.abrir(archivo.ruta(c, hora)) for c in (a_tiempo.raiz / "datos", despues.raiz / "datos" / reconstruye.CARPETA))
    assert (uno.cruda == otro.cruda).all() and (uno.publicada == otro.publicada).all() and (uno.ya == otro.ya).all() and (uno.cruda > 0).any()
    usadas = sorted(u.rsplit("_c", 1)[1][:12] for u in despues.noaa.pedidos if u.endswith(".nc"))
    assert usadas[-1] == "202612242200" and len(usadas) == 7


def test_lo_reconstruido_se_corrige_solo_con_los_dias_ya_contados_a_esa_hora(liviana, monkeypatch):
    """El 24 a las 08:00 UTC ya se había contado el 23, que cierra a las 07:00; a las 06:00, no."""
    datos, vistos = liviana.raiz / "datos", []
    lineas = [{**x, "dia": f"2026-12-{d}"} for d, x in zip((22, 23, 24), dias_con(40, 0.2, 3))]
    datos.mkdir()
    (datos / comprueba.NOMBRE).write_text("".join(json.dumps(x) + "\n" for x in lineas))
    monkeypatch.setattr(recalibra, "correccion", lambda ls, _v: vistos.append([x["dia"][-2:] for x in ls]) or {n: (0.0, 1.0) for n in rasgos.VENTANAS})
    for h in (6, 8):
        reconstruye.una_hora(datos, liviana.red(), datetime(2026, 12, 24, h, tzinfo=UTC), lambda _: None)
    assert vistos == [["22"], ["22", "23"]]


def _vuelve(mac: Mac, apagada_h: int) -> tuple[Callable[[date], int], datetime]:
    """Prendida 4 horas y apagada otras tantas. Devuelve (cuántas horas de un día quedaron sin cálculo, cuándo volvió)."""
    _prendida(mac, 4)
    mac.bajadas()
    apago, volvio = mac.hora, mac.hora + timedelta(hours=apagada_h)
    mac.pasa(apagada_h * 60)

    def calladas(d: date) -> int:
        horas = [datetime(d.year, d.month, d.day, h, tzinfo=UTC) for h in range(24)]
        return sum(not (AHORA.replace(minute=0) <= h + timedelta(minutes=21) <= apago or h >= mac_vio) for h in horas)
    mac_vio = mac.noaa.ultima.replace(minute=0)
    return calladas, volvio


def _sigue_prendida(mac: Mac, dias: int) -> Counter:
    """Una vuelta por hora. Cuántas imágenes viejas bajó cada día."""
    por_dia = Counter({f"{mac.hora:%Y-%m-%d}": len(mac.bajadas()) - 7})
    for _ in range(24 * dias):
        assert mac.pasa(60)["fallas"] == []  # llegar al tope no es una falla
        por_dia[f"{mac.hora:%Y-%m-%d}"] += len(mac.bajadas()) - 6  # 6 son las nuevas de esa hora
    return por_dia


def _desde_el_24(hasta: date) -> list[date]:
    return [date(2026, 12, 24) + timedelta(days=n) for n in range((hasta - date(2026, 12, 24)).days)]


def _por_rehacer(dias: list[date], volvio: datetime, calladas: Callable[[date], int]) -> dict[str, tuple[int, int]]:
    return {d.isoformat(): (calladas(d), calladas(d)) for d in dias if (volvio.date() - d).days <= 7}


@pytest.mark.parametrize("apagada_h, sigue, no_alcanzan", [(5, 3, 0), (30, 4, 0), (24 * 9, 9, 2)])
def test_al_volver_calcula_ahora_y_recupera_lo_que_falto(liviana, apagada_h, sigue, no_alcanzan):
    """Lo primero es el pronóstico de ahora. Después, cada día queda contado una sola vez y las horas sin cálculo se rehacen, hasta una
    semana atrás, sin pasar nunca del tope de imágenes por día. Con ese tope sale menos de un día por día: de una semana entera, dos
    pueden pasarse del plazo antes de que les toque."""
    mac, datos = liviana, liviana.raiz / "datos"
    calladas, volvio = _vuelve(mac, apagada_h)
    assert mac.enviados[-1] == mac.estado["imagen"] == f"{mac.noaa.ultima:%Y-%m-%dT%H:%M:%SZ}"  # en la primera vuelta
    por_dia = _sigue_prendida(mac, sigue)
    dias = _desde_el_24(comprueba.abierto(mac.hora))
    assert _lineas(datos).keys() == {d.isoformat() for d in dias}
    hechos, rehace = _lineas(datos / reconstruye.CARPETA), _por_rehacer(dias, volvio, calladas)
    assert hechos.items() <= rehace.items() and len(rehace) - len(hechos) <= no_alcanzan
    assert 80 < max(por_dia.values()) <= 160
    assert archivo.dias(datos / reconstruye.CARPETA) == [] and mac.estado["intentos"] == {}


@pytest.fixture
def ayer(liviana, monkeypatch) -> tuple[Mac, Path]:
    """Ayer hubo un solo cálculo, a las 05:00 UTC. Sin tope de imágenes."""
    monkeypatch.setattr(reconstruye, "TOPE", 10_000)
    archivo.guardar(liviana.raiz / "datos", pronostico(datetime(2026, 12, 23, 5, tzinfo=UTC)))
    return liviana, liviana.raiz / "datos"


def test_reconstruir_no_demora_el_calculo_y_sigue_en_la_vuelta_siguiente(ayer, monkeypatch):
    """Cada hora que se rehace tarda un minuto: van 4 por vuelta."""
    mac, datos = ayer
    sirve = reconstruye.una_hora

    def una_hora(*a):
        sirve(*a)
        mac.hora += timedelta(minutes=1)
    monkeypatch.setattr(reconstruye, "una_hora", una_hora)
    for van in (4, 8, 12):
        mac.pasa(15)
        assert len(archivo.horas(datos / reconstruye.CARPETA, date(2026, 12, 23))) == van
    assert _lineas(datos / reconstruye.CARPETA) == {}


def test_un_satelite_que_estuvo_callado_no_traba_la_reconstruccion(ayer):
    """La NOAA no publicó las imágenes de 10 a 12 UTC de ayer: tres intentos en seis horas, y ese día se cierra con las 21 horas que sí."""
    mac, datos = ayer
    lista = mac.noaa.imagen
    mac.noaa.imagen = lambda u: b"<ListBucketResult></ListBucketResult>" if u.endswith(("2026/12/23/10/", "2026/12/23/11/")) else lista(u)
    for minutos, van in ((15, 1), (179, 1), (1, 2), (179, 2)):
        e = mac.pasa(minutos)["intentos"]["reconstruir 2026-12-23"]
        assert (e["van"], e["motivo"]) == (van, "2 horas no se pudieron calcular") and _lineas(datos / reconstruye.CARPETA) == {}
    mac.pasa(1)
    assert _lineas(datos / reconstruye.CARPETA) == {"2026-12-23": (21, 23)}
    assert mac.estado["reconstruido"] == {"dia": "2026-12-23", "emitidos": 21, "recibidos": 0, "esperados": 23, "sinSaber": 0}


def test_lo_reconstruido_no_entra_en_los_aciertos_que_se_publican(ayer, monkeypatch):
    mac, vistos = ayer[0], []
    monkeypatch.setattr(ciclo, "resumen", lambda lineas, _: vistos.append([(x["dia"][-2:], x["emitidos"]) for x in lineas]))
    for _ in range(3):
        mac.pasa(15)
    assert _lineas(ayer[1] / reconstruye.CARPETA) == {"2026-12-23": (23, 23)} and vistos == [[], [("23", 1)], [("23", 1)]]


# --- Dormirse o cortarse a la mitad -----------------------------------------------------------------------------------

@pytest.mark.parametrize("minutos, repite", [(15, False), (16, True), (600, True)])
def test_si_se_duerme_a_la_mitad_no_da_por_actual_lo_que_empezo_antes(liviana, minutos, repite):
    """Se duerme después de bajar la lista de imágenes y despierta más tarde."""
    mac, sirve = liviana, liviana.noaa.imagen
    durmio = []

    def imagen(direccion):
        if direccion.endswith(".nc") and not durmio:
            durmio.append(1)
            mac.hora += timedelta(minutes=minutos)
            mac.noaa.ultima += timedelta(minutes=minutos // 10 * 10)
        return sirve(direccion)
    mac.noaa.imagen = imagen
    e = mac.da()
    assert e["fallas"] == [] and mac.esperas == ([60] if repite else [])
    ultima = f"{mac.noaa.ultima:%Y-%m-%dT%H:%M:%SZ}"
    assert mac.enviados == [ultima if repite else "2026-12-24T22:10:00Z"]
    assert [f"{h:%H%M}" for h in archivo.horas(mac.raiz / "datos", mac.noaa.ultima.date())] == [mac.enviados[0][11:16].replace(":", "")]


def _una_vuelta_que_se_corta(mac: Mac, en: int, anotados: Path) -> bool:
    """Un proceso aparte da una vuelta y muere con SIGKILL justo antes de su paso número ``en``: bajar una imagen, dar su nombre a un
    archivo o borrarlo. Falso si terminó antes."""
    hijo = os.fork()
    if hijo:
        return os.WIFSIGNALED(os.waitpid(hijo, 0)[1])
    van, borra = iter(range(1, 10_000)), Path.unlink

    def cuenta(sirve):
        def hace(que, *a, **k):
            pedir_la_lista, borrar_una_imagen = "list-type" in str(que), sirve is borra and str(que).endswith(".nc.npz")  # decenas, y todas iguales
            if not (pedir_la_lista or borrar_una_imagen) and next(van) == en:
                os.kill(os.getpid(), signal.SIGKILL)
                time.sleep(9)
            return sirve(que, *a, **k)
        return hace
    try:
        os.replace, Path.unlink, mac.noaa.imagen = cuenta(os.replace), cuenta(Path.unlink), cuenta(mac.noaa.imagen)
        _vuelta_con_estado(mac, anotados)
    finally:
        os._exit(0)


def _vuelta_con_estado(mac: Mac, anotados: Path) -> dict:
    """Como ``una_vuelta``: con el estado leído y guardado en el disco."""
    def envia(cuerpo):
        with anotados.open("a") as f:
            f.write(json.loads(cuerpo)["imagen"]["hora"] + "\n")
    disco.barre(mac.raiz / "datos")
    return vuelta.Vuelta(mac.raiz, mac.red(), envia, te.equipo.lee_estado(mac.raiz), lambda: mac.hora, lambda _: None,
                         lambda e: te.equipo.guarda_estado(mac.raiz, e)).corre()


def _con_de_todo_por_hacer(raiz: Path) -> Mac:
    """Ayer sin contar, con dos horas calladas y tres imágenes sin bajar; un día de hace tres semanas para guardar; el disco externo puesto."""
    mac, datos = Mac(raiz), raiz / "datos"
    mac.noaa = Rapida()
    (datos / "imagenes").mkdir(parents=True)
    for n in range(3, 190):
        mac.red().memoria._ruta(Rapida.clave(datetime(2026, 12, 22, 23, tzinfo=UTC) + n * goes.CADA)).write_bytes(b"seca")
    for hora in [datetime(2026, 12, 23, h, 10, tzinfo=UTC) for h in range(2, 24)] + [datetime(2026, 12, 2, 5, m, tzinfo=UTC) for m in (0, 10)]:
        archivo.guardar(datos, pronostico(hora))
    contados = "".join(json.dumps({**x, "dia": f"2026-12-{d:02d}"}) + "\n" for d, x in zip(range(2, 23), dias_con(0, 0, 21)))
    for carpeta in (datos, datos / reconstruye.CARPETA):
        disco.escribe(carpeta / comprueba.NOMBRE, contados.encode())
    (raiz / "USB").mkdir()
    te.equipo.guarda_estado(raiz, {"disco": disco.elige(raiz / "USB", "Tormentas")})
    return mac


def _como_quedo(mac: Mac, estado: dict) -> dict:
    datos, allá = mac.raiz / "datos", mac.raiz / "USB/Tormentas/2026-12-02.zip"
    with zipfile.ZipFile(allá) as z:
        guardado = sorted(z.namelist())
    return {"fallas": estado["fallas"], "enviado": estado["enviado"], "recibidos": set((mac.raiz / "enviados").read_text().split()),
            "contados": list(_lineas(datos)), "ayer": _lineas(datos)["2026-12-23"], "rehecho": _lineas(datos / reconstruye.CARPETA)["2026-12-23"],
            "copia": (mac.raiz / "USB/Tormentas" / comprueba.NOMBRE).read_bytes() == (datos / comprueba.NOMBRE).read_bytes(), "guardado": guardado, "sueltos": [f"{d}" for d in archivo.dias(datos)], "por pasar": archivo.guardados(datos),
            "a medias": [p.name for p in datos.rglob(f"*{disco.APARTE}")]}


COMO_SI_NADA = {
    "fallas": [], "enviado": "2026-12-24T22:10:00Z", "recibidos": {"2026-12-24T22:10:00Z"}, "contados": [f"2026-12-{d:02d}" for d in range(2, 24)],
    "ayer": (22, 96), "rehecho": (2, 2), "copia": True, "guardado": ["0500.npz", archivo.HUELLAS], "sueltos": ["2026-12-23", "2026-12-24"], "por pasar": [], "a medias": []}


@pytest.mark.skipif(sys.platform != "linux", reason="en macOS un proceso hijo no puede usar las bibliotecas del padre; allá se prueba con el programa instalado")
@pytest.mark.parametrize("parte", range(3))
def test_cortar_la_vuelta_en_cualquier_punto_no_pierde_ni_repite_nada(liviana, tmp_path, monkeypatch, parte):
    """Una vuelta que hace de todo: calcula, envía, cuenta ayer, rehace dos horas, guarda para siempre un día viejo y lo pasa al disco
    externo. Se mata en cada uno de sus pasos, y después de otras dos tiene que quedar todo como si nada."""
    monkeypatch.setattr(reconstruye, "TOPE", 10_000)
    cortes, murio = iter(range(1 + parte, 2000, 3)), True
    while murio:
        en = next(cortes)
        mac = _con_de_todo_por_hacer(tmp_path / str(en))
        murio = _una_vuelta_que_se_corta(mac, en, mac.raiz / "enviados")
        for _ in range(2):
            estado = _vuelta_con_estado(mac, mac.raiz / "enviados")
        assert _como_quedo(mac, estado) == COMO_SI_NADA, f"cortada en el paso {en}"
    assert en > 40


def test_sin_internet_lo_dice_y_al_volver_sigue(tmp_path, monkeypatch, liviana):
    monkeypatch.setattr(vuelta, "ESPERAS_S", (0.01, 0.01))
    monkeypatch.setattr(te, "lee_clave", lambda: "c" * 64)
    hay_red = []

    def pide(_, pedido):
        if not hay_red:
            raise httpx.ConnectError("[Errno 8] nodename nor servname provided", request=pedido)
        return httpx.Response(200, content=noaa.imagen(str(pedido.url))) if pedido.method == "GET" and str(pedido.url).startswith(goes.BASE) else \
            httpx.Response(404) if pedido.method == "GET" else httpx.Response(201, json={"ok": True, "generadoEn": json.loads(pedido.read())["generadoEn"]})
    ahora = datetime.now(UTC) - timedelta(minutes=12)
    noaa = Rapida(ultima=ahora.replace(minute=ahora.minute // 10 * 10, second=0, microsecond=0))
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", pide)
    assert te.una_vuelta(tmp_path) == 1
    (falla,) = te.equipo.lee_estado(tmp_path)["fallas"]
    assert falla.startswith("no se pudo calcular: ") and "nodename" in falla
    hay_red.append(1)
    assert te.una_vuelta(tmp_path) == 0 and te.equipo.lee_estado(tmp_path)["enviado"] == f"{noaa.ultima:%Y-%m-%dT%H:%M:%SZ}"


def test_si_la_vuelta_duro_mas_de_un_cuarto_de_hora_da_otra_enseguida(tmp_path, monkeypatch):
    """Se durmió a la mitad: macOS ya no va a correr la que tocaba."""
    dadas = []
    monkeypatch.setattr(te, "_corre", lambda raiz, _lee: dadas.append(raiz) or {"fallas": []})
    assert te.una_vuelta(tmp_path) == 0 and len(dadas) == 1
    monkeypatch.setattr(te, "CADA_S", 0)
    assert te.una_vuelta(tmp_path) == 0 and len(dadas) == 1 + 3  # y no para siempre


def test_lo_que_un_corte_dejo_a_medio_escribir_se_borra_al_empezar(tmp_path, monkeypatch):
    monkeypatch.setattr(te, "_corre", lambda _raiz, _lee: {"fallas": []})
    disco.escribe(tmp_path / "datos/imagenes/entera.npz", b"x")
    (tmp_path / f"datos/imagenes/media.npz{disco.APARTE}").write_bytes(b"x")
    te.una_vuelta(tmp_path)
    assert [p.name for p in (tmp_path / "datos/imagenes").iterdir()] == ["entera.npz"]


def test_una_vuelta_trabada_se_mata_sola_y_deja_empezar_a_la_siguiente(tmp_path):
    codigo = ("import sys, time; from pathlib import Path; from tools import tormentas_equipo as te\n"
              "te.TRABADA_S = 1; te._corre = lambda raiz, lee: time.sleep(50); te.una_vuelta(Path(sys.argv[1]))")
    r = subprocess.run([sys.executable, "-c", codigo, str(tmp_path)], cwd=te.PYTHON, capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and "Timeout" in r.stderr and "una_vuelta" in r.stderr
    with te.equipo.turno(tmp_path) as es_mio:
        assert es_mio


@pytest.mark.parametrize("trabada", ["from tools import radar_senamhi as p; p._corre = lambda *_: time.sleep(50); p.una_vuelta(raiz)",
                                     "from tools import radar_vivo as p; p.calcula = lambda *_: time.sleep(50); p.una_vuelta(raiz, raiz)"])
def test_las_del_radar_tambien_se_matan_solas(tmp_path, trabada):
    """El 29 de diciembre la que guarda las imágenes estuvo 50 minutos sin dejar empezar a otra."""
    codigo = f"import sys, time; from pathlib import Path; from tools import equipo; equipo.TRABADA_S = 1; raiz = Path(sys.argv[1]); {trabada}"
    r = subprocess.run([sys.executable, "-c", codigo, str(tmp_path)], cwd=te.PYTHON, capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and "Timeout" in r.stderr and "una_vuelta" in r.stderr
    with te.equipo.turno(tmp_path) as es_mio:
        assert es_mio


# --- El espacio -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rompe, dice", [
    (lambda raiz: None, []),
    (lambda raiz: next((raiz / "datos").rglob("*.npz")).write_bytes(b"otro"), ["su huella cambió", "no hay ningún pronóstico"]),
    (lambda raiz: next((raiz / "datos").rglob("*.npz")).unlink(), ["no hay ningún pronóstico"]),
    (lambda raiz: (raiz / f"datos/x.npz{disco.APARTE}").touch(), ["quedó a medias: x.npz"]),
    (lambda raiz: equipo.cambia_estado(raiz, fallas=["no se pudo enviar: x", "HTTP 503 de la NOAA"]), ["HTTP 503 de la NOAA"]),
    (lambda raiz: (raiz / "estado.json").unlink(), ["no dejó estado"])])
def test_la_prueba_de_aguante_ve_lo_que_quedo_mal(tmp_path, rompe, dice):
    archivo.guardar(tmp_path / "datos", pronostico(AHORA))
    equipo.cambia_estado(tmp_path, fallas=["no se pudo enviar: x"])
    rompe(tmp_path)
    vio = tormentas_aguante._sano(tmp_path)
    assert len(vio) == len(dice) and all(d in v for d, v in zip(dice, vio)), vio


@pytest.mark.parametrize("prueba", ["cortes", "sin_internet", "dos_a_la_vez", "congelada"])
@pytest.mark.parametrize("falla, dice", [(None, []), ("se rompió", ["se rompió"]), ("sin estado", ["no dejó estado", "sin estado"])])
def test_la_prueba_de_aguante_oye_lo_que_dice_cada_vuelta(tmp_path, monkeypatch, prueba, falla, dice):
    """Una vuelta que se rompe puede dejar la carpeta sana: revisar solo la carpeta la dejaba pasar por buena."""
    def empieza(raiz, **entorno):
        if falla != "sin estado":
            equipo.cambia_estado(raiz, fallas=["no se pudo leer la NOAA"] if entorno else [])
        return types.SimpleNamespace(pid=0, kill=lambda: None, poll=lambda: None, communicate=lambda timeout=None: (None, f"{falla}\n" if falla else ""))
    monkeypatch.setattr(tormentas_aguante, "_empieza", empieza)
    monkeypatch.setattr(tormentas_aguante.time, "sleep", lambda _: None)
    monkeypatch.setattr(tormentas_aguante.os, "kill", lambda *_: None)
    archivo.guardar(tmp_path / "datos", pronostico(AHORA))
    una = tormentas_aguante.congelada(1) if prueba == "congelada" else getattr(tormentas_aguante, prueba)
    vio = una(tmp_path, 9)
    assert all(d in vio for d in dice) and bool(vio) == bool(dice), vio
    assert "sin internet no dijo nada" in vio if (prueba, falla) == ("sin_internet", "sin estado") else True


def test_un_pronostico_que_cambio_despues_de_guardarse_no_se_cuenta(tmp_path):
    """Un archivo sano, pero con otros números: el npz solo no lo puede notar."""
    bueno, otro = archivo.guardar(tmp_path, pronostico(AHORA)), archivo.guardar(tmp_path / "x", pronostico(AHORA, peldano=9))
    archivo.guardar(tmp_path, pronostico(AHORA + goes.CADA))
    r = subprocess.run(["sha256sum" if sys.platform == "linux" else "shasum", *(() if sys.platform == "linux" else ("-a", "256")), "-c", archivo.HUELLAS],
                       cwd=bueno.parent, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stdout.count(": OK") == 2
    bueno.write_bytes(otro.read_bytes())
    dichos = []
    assert [x.imagen for x in archivo.abrir_dia(tmp_path, AHORA.date(), dichos.append)] == [AHORA + goes.CADA]
    assert "su huella cambió" in dichos[0]


DOS = date(2026, 12, 2)


@pytest.fixture
def dia_viejo(tmp_path) -> dict[str, bytes]:
    """Cinco pronósticos del 2 de diciembre, en tres horas distintas."""
    minutos = ((5, 10), (5, 20), (5, 50), (6, 0), (7, 10))
    return {p.name: p.read_bytes() for p in (archivo.guardar(tmp_path, pronostico(datetime(2026, 12, 2, h, m, tzinfo=UTC))) for h, m in minutos)}


def test_a_los_21_dias_queda_uno_por_hora(tmp_path, dia_viejo):
    archivo.poda(tmp_path, datetime(2026, 12, 24, tzinfo=UTC), {"2026-12-02"})
    with zipfile.ZipFile(archivo.guardados(tmp_path)[0]) as z:
        quedo = {n: z.read(n) for n in z.namelist()}
    assert len(quedo.pop(archivo.HUELLAS).splitlines()) == 5  # la huella de los que se borraron también queda
    assert quedo == {n: dia_viejo[n] for n in ("0510.npz", "0600.npz", "0710.npz")}
    assert not (tmp_path / "pronosticos/2026/12/02").exists()


@pytest.mark.parametrize("ahora, contados", [(datetime(2026, 12, 23, 23, tzinfo=UTC), {"2026-12-02"}), (datetime(2027, 3, 1, tzinfo=UTC), {"2026-12-03"})])
def test_antes_de_los_21_dias_o_sin_contar_no_se_borra_nada(tmp_path, dia_viejo, ahora, contados):
    archivo.poda(tmp_path, ahora, contados)
    assert {p.name for p in archivo.del_dia(tmp_path, DOS)} == dia_viejo.keys() and archivo.guardados(tmp_path) == []


def _quedan(carpeta: Path) -> tuple[list[str], list[str]]:
    """Las horas de las imágenes y los días guardados."""
    return sorted(f"{goes._hora_de(p.stem):%H}" for p in (carpeta / "imagenes").iterdir()), [p.stem[-2:] for p in archivo.guardados(carpeta)]


def test_si_el_tope_se_pasa_se_borran_las_imagenes_y_los_dias_guardados_mas_viejos_y_nada_mas(tmp_path):
    archivo.guardar(tmp_path, pronostico(AHORA))
    disco.escribe(tmp_path / comprueba.NOMBRE, b"{}\n")
    for d in (3, 1, 2):
        disco.escribe(tmp_path / f"dias/2026-12-0{d}.zip", bytes(1000))
    for h in (13, 11, 12):
        disco.escribe(goes.Memoria(tmp_path / "imagenes")._ruta(Rapida.clave(AHORA.replace(hour=h))), bytes(1000))
    todo = archivo.ocupa(tmp_path)
    for tope, borra, quedan in ((todo, (0, 0), (["11", "12", "13"], ["01", "02", "03"])), (todo - 1001, (2, 0), (["13"], ["01", "02", "03"])),
                                (todo - 4001, (1, 2), ([], ["03"]))):
        assert archivo.hace_lugar(tmp_path, tope) == borra and _quedan(tmp_path) == quedan
    with pytest.raises(OSError, match="no es por lo que guarda este programa"):  # borrar el último no alcanza: se queda
        archivo.hace_lugar(tmp_path, 0)
    assert _quedan(tmp_path) == ([], ["03"]) and archivo.dias(tmp_path) == [AHORA.date()] and (tmp_path / comprueba.NOMBRE).exists()


def test_las_imagenes_se_borran_apenas_su_dia_esta_contado_y_reconstruido(liviana):
    mac = liviana
    _prendida(mac, 34)
    abierto = comprueba.abierto(mac.hora)
    guardadas = sorted(goes._hora_de(p.stem) for p in (mac.raiz / "datos/imagenes").glob("*.npz"))
    assert abierto == date(2026, 12, 26) and guardadas[0] == datetime(2026, 12, 25, 23, tzinfo=UTC) and guardadas[-1] == mac.noaa.ultima
