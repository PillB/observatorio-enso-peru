"""El respaldo al lado de n8n (``tools/tormentas_servidor.py``): qué contesta y qué le pasa cuando una vuelta se corta. El contenedor entero, con
un n8n de verdad que lo enciende, corre en ``nube/tormentas/prueba-n8n.sh``."""

from __future__ import annotations

import json
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

httpx = pytest.importorskip("httpx")
for _biblioteca in ("numpy", "h5py", "cv2"):
    pytest.importorskip(_biblioteca)

from tools import equipo, tormentas_equipo as te, tormentas_nube as tn, tormentas_servidor as ts  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
SIEMPRE = "9999-01-01T00:00:00Z"  # una vuelta que empezó después de cualquier pedido
QUEDO = {"ultimaVuelta": SIEMPRE, "hizo": "callo", "imagen": "2026-12-29T02:10:00Z", "enviado": "2026-12-28T20:00:00Z", "titular": "2026-12-29T02:00:00Z", "fallas": [], "avisos": []}


@pytest.fixture
def sitio(tmp_path, monkeypatch):
    """El servidor de verdad en un puerto libre. ``deja`` es lo que la vuelta anota y ``sale`` cómo termina su proceso."""
    s = SimpleNamespace(raiz=tmp_path, deja=dict(QUEDO), sale=0, espera=None, pidio=[])

    def corre(orden, timeout):
        s.pidio.append((orden, timeout))
        if s.espera:
            s.espera.wait(10)
        if isinstance(s.sale, Exception):
            raise s.sale
        if s.deja:
            equipo.guarda_estado(tmp_path, s.deja)
        return SimpleNamespace(returncode=s.sale)
    monkeypatch.setattr(ts.subprocess, "run", corre)
    with ts.Servidor(tmp_path, 0) as servidor, httpx.Client(base_url=f"http://127.0.0.1:{servidor.server_port}", trust_env=False, timeout=10) as c:
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        s.pide = lambda: c.post("/vuelta")
        s.cliente = c
        yield s
        servidor.shutdown()


def test_contesta_lo_que_hizo_la_vuelta(sitio, capsys):
    r = sitio.pide()
    assert r.status_code == 200 and r.json() == {"resultado": "callo", "hizo": "callo", **{k: QUEDO[k] for k in ("imagen", "enviado", "titular")}, "segundos": 0, "fallas": [], "avisos": []}
    assert sitio.pidio == [([sys.executable, ts.__file__, "--vuelta"], ts.TOPE_S)] and json.loads(capsys.readouterr().out) == r.json()


@pytest.mark.parametrize("sale, deja, fallas", [
    (0, {**QUEDO, "fallas": ["no se pudo ordenar lo guardado: OSError"]}, ["no se pudo ordenar lo guardado: OSError"]),
    (-9, None, ["la vuelta se cortó: casi siempre es que faltó memoria"]),
    (1, None, ["la vuelta terminó con 1: el motivo está en «docker logs tormentas»"]),
    (subprocess.TimeoutExpired("x", 1), None, [f"la vuelta no terminó en {ts.TOPE_S} segundos"]),
    (0, None, ["la vuelta no dejó dicho cómo le fue"])])
def test_lo_que_falla_se_dice_y_no_pasa_por_bueno_lo_de_la_vuelta_anterior(sitio, sale, deja, fallas):
    """Una vuelta anterior dejó dicho que andaba bien. Después de la falla, el servidor sigue contestando."""
    equipo.guarda_estado(sitio.raiz, {**QUEDO, "ultimaVuelta": "2026-12-28T00:00:00Z"})
    sitio.sale, sitio.deja = sale, deja
    r = sitio.pide()
    assert (r.status_code, r.json()["resultado"], r.json()["fallas"]) == (500, "falla", fallas) and set(r.json()) == set(ts.CAMPOS)
    sitio.sale, sitio.deja = 0, QUEDO
    assert sitio.pide().status_code == 200


@pytest.mark.parametrize("hizo, fallas, resultado", [("envio", [], "envio"), ("envio", ["algo"], "falla"), (None, [], "nada nuevo"), (None, ["algo"], "falla")])
def test_una_falla_no_tapa_que_es_el_respaldo_quien_esta_enviando(sitio, hizo, fallas, resultado):
    sitio.deja = {**{k: v for k, v in QUEDO.items() if k != "hizo"}, **({"hizo": hizo} if hizo else {}), "fallas": fallas}
    dice = sitio.pide().json()
    assert (dice["resultado"], dice["hizo"]) == (resultado, hizo)


def test_dos_pedidos_a_la_vez_no_calculan_dos_veces(sitio):
    sitio.espera, respuestas = threading.Event(), []
    primero = threading.Thread(target=lambda: respuestas.append(sitio.pide()))
    primero.start()
    while not sitio.pidio:
        pass
    r = sitio.pide()
    sitio.espera.set()
    primero.join()
    assert (r.status_code, r.json()["resultado"], set(r.json())) == (409, "ocupado", set(ts.CAMPOS))
    assert respuestas[0].status_code == 200 and sitio.pide().status_code == 200 and len(sitio.pidio) == 2


def test_solo_atiende_ese_pedido(sitio):
    assert sitio.cliente.post("/otra").status_code == 404 and sitio.cliente.get("/vuelta").status_code == 501 and sitio.pidio == []


@pytest.mark.parametrize("guardado", [{}, {"respaldo": False}])
def test_siempre_es_respaldo_y_usa_la_clave_del_entorno(tmp_path, monkeypatch, guardado):
    """Diga lo que diga lo guardado, y aunque alguien lo borre: si no, enviaría cada vez, encima de la nube."""
    from enso.tormentas import vuelta
    visto = {}
    equipo.guarda_estado(tmp_path, guardado)

    def corre(self):
        visto.update(respaldo=self.estado["respaldo"])
        return {"fallas": []}
    monkeypatch.setattr(vuelta.Vuelta, "corre", corre)
    monkeypatch.setattr(te, "_envia", lambda _cliente, lee: visto.update(clave=lee()))
    monkeypatch.setenv(te.SECRETO, "la clave\n")
    assert ts.da_una(tmp_path) == 0 and visto == {"respaldo": True, "clave": "la clave"}


@pytest.mark.parametrize("espera, sale, dice", [("", 0, ""), ("time.sleep(30)", 1, "la vuelta llevaba 1 segundos")])
def test_la_vuelta_no_espera_a_una_descarga_que_no_contesta(tmp_path, espera, sale, dice):
    """Un hilo trabado tendría ocupado el turno hasta que n8n se canse: ni si la vuelta terminó igual, ni si por él se le acabó el tiempo."""
    guion = f"""if True:
        import runpy, sys, threading, time
        from tools import tormentas_equipo as te, tormentas_nube as tn
        def una_vuelta(raiz, lee, trabada_s, respaldo):
            threading.Thread(target=threading.Event().wait, args=(40,)).start()
            {espera}
        te.una_vuelta, tn.BASTA_S, sys.argv = una_vuelta, 1, ["x", "--vuelta"]
        runpy.run_path("tools/tormentas_servidor.py", run_name="__main__")"""
    r = subprocess.run([sys.executable, "-c", guion], cwd=RAIZ / "python", timeout=20, capture_output=True, text=True, env={**te.os.environ, "ENSO_TORMENTAS": str(tmp_path)})
    assert r.returncode == sale and dice in r.stderr


def test_n8n_espera_mas_que_la_vuelta_mas_larga():
    """Primero se suelta la vuelta, después se mata, después contesta el servidor, y recién ahí se cansaría n8n. Y todo antes de la siguiente."""
    flujo = json.loads((RAIZ / "n8n/tormentas-respaldo/enso-n8n-tormentas-respaldo.json").read_text(encoding="utf-8"))
    n8n_s = next(n for n in flujo["nodes"] if n["name"] == "Calcular y enviar si hace falta")["parameters"]["options"]["timeout"] / 1000
    assert tn.BASTA_S < tn.TRABADA_S < ts.TOPE_S < n8n_s < te.CADA_S


def test_n8n_se_prueba_con_lo_mismo_que_contesta_el_programa():
    """Los ejemplos con que se prueba el flujo salieron de este programa: si cambia lo que contesta, hay que cambiarlos."""
    ejemplos = json.loads((RAIZ / "n8n/test/fixtures/tormentas-respaldo.json").read_text(encoding="utf-8"))
    assert {k: x["statusCode"] for k, x in ejemplos.items()} == {"callo": 200, "ensayo": 200, "envio": 200, "falla": 500, "ocupado": 409}
    assert all(set(x["dice"]) == set(ts.CAMPOS) and x["dice"]["resultado"] == k for k, x in ejemplos.items())


def test_el_contenedor_no_abre_ningun_puerto_del_servidor():
    """Solo llega a él lo que está en la red de n8n. La clave y la red las pone quien instala: sin ellas no arranca."""
    import yaml
    compose = yaml.safe_load((RAIZ / "nube/tormentas/compose.yml").read_text(encoding="utf-8"))
    (nombre, s), = compose["services"].items()
    assert nombre == s["container_name"] == "tormentas" and s["networks"] == ["n8n"] and compose["networks"]["n8n"]["external"] is True
    assert not {"ports", "expose", "network_mode", "privileged", "env_file"} & set(s) and s["volumes"] == ["datos:/datos"] and s["environment"]["ENSO_TORMENTAS"] == "/datos"
    assert all(":?" in x for x in (s["environment"][te.SECRETO], compose["networks"]["n8n"]["name"]))
