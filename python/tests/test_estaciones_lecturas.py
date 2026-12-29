"""Leer al SENAMHI mientras rehace sus archivos (`revisa.lee_quietas`).

El servidor de aquí cambia las capas de ayer por las de hoy mientras se le pregunta, con un reloj de mentira: contestar tarda
0,2 s y esperar tarda lo que se pida. Lo que se exige no depende de cuándo empieza el cambio ni de su orden: nunca salen
juntas capas de antes y de después.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from typing import Any

import httpx
import pytest

pytest.importorskip("numpy")
pytest.importorskip("h5py")
from enso.estaciones import lluvia, revisa  # noqa: E402

DIARIAS, SUMAS = ([m.format(i=i) for i in range(1, n + 1)] for m, n in
                  ((lluvia.CAPA_DIA, lluvia.DIAS), (lluvia.CAPA_SUMA, lluvia.SUMAS)))
TODAS = DIARIAS + SUMAS


class Servidor:
    """`dice(capa, segundo)` da lo que contesta; `None` es un archivo que en ese momento no existe."""

    def __init__(self, dice: Callable[[str, float], Any], tarda: float = 0.2):
        self.dice, self.tarda, self.segundo, self.pedidos, self.turno = dice, tarda, 0.0, 0, threading.Lock()

    def trae(self, url: str) -> bytes | None:
        with self.turno:
            self.segundo += self.tarda
            self.pedidos += 1
            valor = self.dice(url.removeprefix(revisa.WFS), self.segundo)
        return b"<ServiceException>\nno existe" if valor is None else json.dumps({"features": valor}).encode()

    def espera(self, segundos: float) -> None:
        self.segundo += segundos

    def lee(self) -> tuple[dict[str, Any], list[str]]:
        capas, avisos = revisa.lee_quietas(self.trae, self.espera, lambda: self.segundo)
        return {m.format(i=i): r[0]["properties"] for (m, i), r in capas.items()}, avisos


def _fila(dato: Any, **mas: Any) -> list[dict[str, Any]]:
    return [{"geometry": {"coordinates": [-75.0, -10.0]}, "properties": dato, **mas}]


@pytest.fixture(autouse=True)
def _con_una_estacion_basta(monkeypatch):
    monkeypatch.setattr(revisa, "MIN_ESTACIONES", 1)


def _cambiando(desde: float, paso: float, orden: list[str]) -> Servidor:
    """A partir del segundo `desde`, cada `paso` segundos la capa siguiente pasa de ayer a hoy."""
    return Servidor(lambda capa, s: _fila("hoy" if s >= desde + paso * orden.index(capa) else "ayer"))


ORDENES = {"del 1 al 16": TODAS, "al revés": TODAS[::-1], "las sumas primero": SUMAS + DIARIAS}


@pytest.mark.parametrize("orden", ORDENES.values(), ids=ORDENES)
@pytest.mark.parametrize("paso", [0, 0.05, 0.2, 1, 10])
def test_un_cambio_en_cualquier_momento_no_mezcla_dos_dias_ni_cuesta_la_noche(paso, orden):
    """En cada una de las 31 respuestas de la primera lectura, en la espera y en la segunda."""
    for k in [*range(33), 100, 300, *range(330, 365)]:
        capas, avisos = _cambiando(k * 0.2, paso, orden).lee()
        assert set(capas) == set(TODAS) and avisos == [] and len(set(capas.values())) == 1, (k, capas)


@pytest.mark.parametrize("paso", [15, 30, 50])
def test_un_cambio_de_mas_de_siete_minutos_cuesta_la_noche_pero_no_mezcla_dos_dias(paso):
    """Entre dos capas pasa menos que entre dos lecturas: siempre se ve alguna a mitad de camino."""
    for k in range(0, 33, 4):
        with pytest.raises(revisa.SinDatos, match="^capas_en_movimiento: tras "):
            _cambiando(k * 0.2, paso, TODAS).lee()


def test_los_archivos_que_faltaron_un_momento_el_28_de_diciembre_vuelven_a_estar():
    """Visto a las 10:56 de Lima: 17 de las 31 capas no existían en una lectura y 13 segundos después estaban iguales. La
    suma 1 faltaba desde antes y siguió faltando."""
    falta_un_momento = {DIARIAS[2], *SUMAS}
    s = Servidor(lambda capa, s: None if capa == SUMAS[0] or s < 13 and capa in falta_un_momento else _fila(capa))
    capas, avisos = s.lee()
    assert capas == {c: c for c in TODAS if c != SUMAS[0]}
    assert [a.split(" no es ")[0] for a in avisos] == [f"capa_ilegible: {SUMAS[0]}"]
    assert s.pedidos == 4 * len(TODAS), "la que falta desde antes no se pide ocho veces"


@pytest.mark.parametrize("vuelve", range(1, 8))
def test_la_capa_que_vuelve_se_usa_si_no_falto_tres_veces_seguidas(vuelve):
    """Una que se está rehaciendo vuelve en segundos. Si las otras 30 están quietas dos minutos, a esa no se la espera más."""
    s = Servidor(lambda capa, seg: None if capa == DIARIAS[4] and s.pedidos <= vuelve * len(TODAS) else _fila(capa))
    capas, avisos = s.lee()
    falto = vuelve >= 3
    assert (DIARIAS[4] not in capas) == falto == bool(avisos)
    assert s.pedidos == (3 if falto else vuelve + 2) * len(TODAS)


def test_si_otra_capa_cambia_mientras_falta_una_se_vuelve_a_contar_desde_ahi():
    """Lo que falta solo se da por perdido si nada se movió en tres lecturas seguidas."""
    s = Servidor(lambda capa, seg: None if capa == SUMAS[0] else _fila("ayer" if capa == DIARIAS[0] and s.pedidos <= len(TODAS) else "hoy"))
    capas, _ = s.lee()
    assert set(capas.values()) == {"hoy"} and s.pedidos == 4 * len(TODAS)


@pytest.mark.parametrize("vez", range(4))
def test_si_en_una_lectura_no_habia_ningun_archivo_se_espera_a_que_vuelvan(vez):
    """Los rehace casi todos a la vez: que falten todos un momento no es un servidor caído."""
    s = Servidor(lambda capa, seg: None if (s.pedidos - 1) // len(TODAS) == vez else _fila(capa))
    assert s.lee() == ({c: c for c in TODAS}, [])


def _que_nace_al_final() -> Servidor:
    """Una capa solo llega en la última lectura. Las otras faltan por turnos, así que nunca son las mismas tres veces seguidas."""
    def dice(capa: str, seg: float) -> Any:
        vez = (s.pedidos - 1) // len(TODAS)
        return None if vez < revisa.LECTURAS - 1 and capa in (DIARIAS[4], SUMAS[vez]) else _fila(capa)
    s = Servidor(dice)
    return s


def test_la_capa_que_solo_llego_en_la_ultima_lectura_no_se_usa_y_se_dice():
    s = _que_nace_al_final()
    capas, avisos = s.lee()
    assert set(TODAS) - set(capas) == {DIARIAS[4], SUMAS[revisa.LECTURAS - 2]}
    assert set(avisos) == {f"capa_sin_respuesta: {c} llegó una sola vez" for c in set(TODAS) - set(capas)}


def test_la_copia_de_la_noche_da_las_mismas_capas_que_se_usaron(tmp_path, monkeypatch):
    """La que llegó una sola vez quedaba en la copia sin marca: al leerla otra noche entraba, y puede ser de otro día."""
    usadas, _ = _que_nace_al_final().lee()
    monkeypatch.setattr(revisa.time, "sleep", lambda s: None)
    monkeypatch.setattr(revisa, "red", lambda cliente, s=_que_nace_al_final(): s.trae)
    assert revisa.main(["--archivo", str(tmp_path / "a"), "--salida", str(tmp_path / "p.json"), "--crudo", str(tmp_path / "crudo")]) == 2
    copia = revisa.de_copia(tmp_path / "crudo")
    assert {c for c in TODAS if copia(revisa.WFS + c)} == set(usadas) < set(TODAS)


def test_si_no_paran_de_cambiar_no_sale_nada_y_dice_cuales():
    s = Servidor(lambda capa, seg: _fila(s.pedidos if capa in DIARIAS[:2] else capa))
    with pytest.raises(revisa.SinDatos, match=rf"tras {revisa.LECTURAS} lecturas, 2 capas .*: {DIARIAS[0]}, {DIARIAS[1]}\. "):
        s.lee()


def test_una_estacion_que_cambia_de_lugar_entre_dos_lecturas_es_un_cambio():
    s = Servidor(lambda capa, seg: [{"geometry": s.pedidos, "properties": capa}])
    with pytest.raises(revisa.SinDatos, match="31 capas todavía cambian"):
        s.lee()


def test_que_el_servidor_numere_u_ordene_distinto_las_filas_no_es_un_cambio():
    s = Servidor(lambda capa, seg: (_fila("a", id=s.pedidos) + _fila("b", id=-s.pedidos))[::1 if s.pedidos > len(TODAS) else -1])
    assert len(s.lee()[0]) == len(TODAS) and s.pedidos == 2 * len(TODAS)


def test_un_servidor_caido_o_lento_no_se_come_el_tiempo_de_la_corrida():
    caido = Servidor(lambda capa, s: None)
    assert caido.lee()[0] == {} and caido.pedidos == 2 * len(TODAS)
    lento = Servidor(lambda capa, s: None if capa in SUMAS else _fila(capa), tarda=12)      # más de seis minutos por lectura
    assert set(lento.lee()[0]) == set(DIARIAS) and lento.pedidos == 2 * len(TODAS)
    cambia = Servidor(lambda capa, s: _fila(cambia.pedidos), tarda=12)
    with pytest.raises(revisa.SinDatos, match="tras 2 lecturas"):
        cambia.lee()


def test_en_cada_lectura_se_vuelve_a_preguntar_a_un_servidor_que_fallo():
    """Sin el descanso, seis fallas seguidas en la primera lectura dejaban sin preguntar en todas las demás."""
    hora, pedidos = [0.0], []

    def responde(r: httpx.Request) -> httpx.Response:
        pedidos.append(r.url)
        return httpx.Response(403 if hora[0] < 30 else 200, content=b"cuerpo")
    trae = revisa.red(httpx.Client(transport=httpx.MockTransport(responde)), reloj=lambda: hora[0])
    assert {trae(f"https://s.test/{k}") for k in range(20)} == {None} and len(pedidos) == revisa.MAX_FALLAS
    hora[0] = revisa.ENTRE_LECTURAS_S
    assert {trae(f"https://s.test/{k}") for k in range(20)} == {b"cuerpo"}


def test_pasado_el_descanso_una_sola_falla_mas_lo_hace_descansar_otra_vez():
    hora, pedidos = [0.0], []
    trae = revisa.red(httpx.Client(transport=httpx.MockTransport(lambda r: pedidos.append(r.url) or httpx.Response(403))),
                      reloj=lambda: hora[0])
    for hora[0] in (0.0, 60.0, 120.0):
        assert {trae(f"https://s.test/{k}") for k in range(20)} == {None}
    assert len(pedidos) == revisa.MAX_FALLAS + 2


def test_la_copia_cruda_no_mezcla_dos_lecturas(tmp_path):
    cuerpos = iter([b"de la primera", None])
    trae = revisa.con_copia(lambda url: next(cuerpos), tmp_path)
    trae("x:capa")
    assert len(list(tmp_path.iterdir())) == 1
    trae("x:capa")
    assert list(tmp_path.iterdir()) == []


def test_la_copia_de_una_noche_en_que_no_paraban_de_cambiar_no_se_puede_leer(tmp_path, monkeypatch, capsys):
    """Una copia leída dos veces sale igual, así que pasaba la prueba que la noche de verdad no había pasado."""
    vez, crudo = iter(range(10**6)), tmp_path / "crudo"
    monkeypatch.setattr(revisa.time, "sleep", lambda s: None)
    monkeypatch.setattr(revisa, "red", lambda cliente: lambda url: json.dumps({"features": _fila(next(vez))}).encode())
    argv = ["--archivo", str(tmp_path / "a"), "--salida", str(tmp_path / "p.json")]
    assert revisa.main([*argv, "--crudo", str(crudo)]) == 2 and "capas_en_movimiento: tras 8" in capsys.readouterr().err
    assert revisa.main([*argv, "--capas", str(crudo)]) == 2
    dicho = capsys.readouterr().err
    assert "la copia crudo no se puede usar" in dicho and "31 capas todavía cambian" in dicho and not (tmp_path / "a").exists()
    assert revisa.main([*argv, "--capas", str(crudo), "--crudo", str(tmp_path / "otra")]) == 2, "terminaba en 1: «el documento salió»"
    capsys.readouterr()
    monkeypatch.setattr(revisa, "red", lambda cliente: lambda url: json.dumps({"features": _fila("x")}).encode())
    revisa.main([*argv, "--crudo", str(crudo)])
    revisa.main([*argv, "--capas", str(crudo)])
    assert "no se puede usar" not in capsys.readouterr().err, "la marca es de aquella noche, no de la carpeta"


@pytest.mark.parametrize("vacia", [None, 7, {}, {"geometry": None, "properties": {"prec": 1}}, {"geometry": {"coordinates": [0, 0]}}])
def test_una_fila_vacia_cuesta_esa_fila_y_se_dice_en_que_capa(vacia):
    """Por una estación sin lugar se perdía la noche de las otras 900, y no se decía qué capa la traía."""
    s = Servidor(lambda capa, seg: ([vacia] if capa == SUMAS[2] else []) + _fila(capa))
    capas, avisos = s.lee()
    assert capas == {c: c for c in TODAS} and avisos == [f"filas_vacias: {SUMAS[2]} trae 1 de 2 filas sin datos o sin lugar"]


def test_las_filas_vacias_no_cuentan_para_el_minimo_de_estaciones():
    avisos: list[str] = []
    cuerpo = json.dumps({"features": _fila("x") + [None]}).encode()
    assert revisa._capa("x", lambda url: cuerpo, avisos, 2) is None
    assert [a.split(":")[0] for a in avisos] == ["filas_vacias", "capa_corta"]


def test_la_fila_que_solo_viene_vacia_en_una_lectura_es_un_cambio_y_se_vuelve_a_leer():
    s = Servidor(lambda capa, seg: _fila(capa) + ([None] if s.pedidos <= len(TODAS) else _fila("otra")))
    assert s.lee()[1] == [] and s.pedidos == 3 * len(TODAS)


@pytest.mark.parametrize("cuerpo", [b'{"features": null}', b'{"features": 7}', b"[]", b"7", b"{}"])
def test_una_capa_sin_filas_que_contar_es_una_capa_ilegible(cuerpo):
    avisos: list[str] = []
    assert revisa._capa("x", lambda url: cuerpo, avisos, 1) is None
    assert avisos == [f"capa_ilegible: x no es GeoJSON; empieza con {cuerpo!r}"]


def test_el_comando_espera_entre_lecturas_al_servidor_pero_no_a_una_copia(tmp_path, monkeypatch):
    esperas: list[float] = []
    monkeypatch.setattr(revisa.time, "sleep", esperas.append)
    monkeypatch.setattr(revisa, "red", lambda cliente: lambda url: json.dumps({"features": _fila("x")}).encode())
    argv = ["--archivo", str(tmp_path / "a"), "--salida", str(tmp_path / "p.json")]
    assert revisa.main([*argv, "--crudo", str(tmp_path / "crudo")]) == 2 and esperas == [revisa.ENTRE_LECTURAS_S]
    assert revisa.main([*argv, "--capas", str(tmp_path / "crudo")]) == 2 and len(esperas) == 1
