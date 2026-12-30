"""El programa que guarda las imágenes de radar del SENAMHI: qué pide, cuándo se detiene, cómo se pone al día y qué le dice a una
persona. El servidor de mentira está en ``radar_mentira.py``."""
from __future__ import annotations

import ast
import http.server
import json
import plistlib
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import threading
import zlib
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso import disco
from tests import radar_mentira as mentira
from tests.radar_mentira import AHORA, Senamhi, deja, entrada, guardadas, lista, medias, minutos, pedidas
from tools import equipo, radar_plan as plan, radar_senamhi as rs

UTC = timezone.utc


def fuerte(_radar: str, hora: datetime) -> list:
    """100 puntos de 5 mm/h que cambian de lugar cada 5 minutos: lo que se queda quieto es un cerro."""
    k = int(hora.timestamp()) // 300
    return [(2 + k * 7 % 14, k * 11 % 38, 10, 4)]


@pytest.fixture(autouse=True)
def chico(monkeypatch):
    mentira.achica(monkeypatch)
    monkeypatch.setattr(rs.shutil, "disk_usage", lambda _: rs.shutil._ntuple_diskusage(5e11, 1e11, 4e11))
    monkeypatch.setattr(equipo, "avisa_en_pantalla", lambda texto: pytest.fail(f"aviso inesperado: {texto}"))


def estado(raiz: Path) -> dict:
    return json.loads((raiz / "estado.json").read_text(encoding="utf-8"))


def registro(raiz: Path) -> list[dict]:
    return [json.loads(x) for f in sorted((raiz / "registro").glob("*.jsonl")) for x in f.read_text(encoding="utf-8").splitlines()]


def dice(raiz: Path, s: Senamhi) -> str:
    """Lo que contesta ``--estado``."""
    return "\n".join(rs.informe(raiz, s.ahora)[0])


def entre(desde: datetime, horas: float, radar: str = "PIU"):
    """Lluvia fuerte en ese radar durante esas horas."""
    return lambda r, h: fuerte(r, h) if r == radar and desde <= h < desde + timedelta(hours=horas) else ()


def cada_5(desde: datetime, horas: float) -> set[datetime]:
    return {desde + timedelta(minutes=5 * k) for k in range(int(horas * 12))}


# --- Qué se pide ------------------------------------------------------------------------------------------------------

def test_un_dia_seco_es_una_imagen_por_media_hora_y_nada_se_pide_dos_veces(tmp_path):
    s = Senamhi(guarda=0)
    s.pasan(tmp_path, 4)
    pedidos = s.pasan(tmp_path, 24)
    for radar in plan.RADARES:
        assert len(pedidas(pedidos, radar)) in (48, 49) and set(pedidas(pedidos, radar).values()) == {1}
        assert set(Counter(map(plan.media_hora, guardadas(tmp_path, radar))).values()) == {1}
    assert sum("station=" in u for u in pedidos) <= 3 * 48 * 1.5, "sin nada que esperar no se pide la lista"
    assert not any(v["fallas"] or v["avisos"] for v in registro(tmp_path))


def test_de_una_tormenta_quedan_todas_y_la_media_hora_en_que_llego(tmp_path):
    empieza = datetime(2026, 12, 25, 9, 10, tzinfo=UTC)
    s = Senamhi(guarda=0, llueve=entre(empieza, 2))
    s.pasan(tmp_path, 10)
    tiene = {h for h in guardadas(tmp_path, "PIU") if h > AHORA}
    entera = cada_5(empieza - timedelta(minutes=40), 3)  # de las 08:30 a las 11:30
    assert entera <= tiene and minutos(tiene - entera) == {0}
    assert minutos(h for h in guardadas(tmp_path, "ICA") if h > AHORA) == {0}


def test_mientras_llueve_la_ultima_imagen_llega_en_la_vuelta_siguiente(tmp_path):
    s = Senamhi(guarda=0, llueve=entre(AHORA, 6))
    s.pasan(tmp_path, 3)
    for _ in range(12):
        s.vuelta(tmp_path)
        assert guardadas(tmp_path, "PIU")[-1] == s.horas("PIU")[-1]
        s.ahora += timedelta(minutes=5)


def test_pide_de_a_uno_con_pausa_y_termina_antes_de_que_toque_la_siguiente(tmp_path):
    s = Senamhi(llueve=fuerte)
    rapida, antes = s.pide, s.ahora

    def lenta(url, maximo, metodo="GET"):
        s.ahora += timedelta(seconds=19)
        return rapida(url, maximo, metodo)
    s.vuelta(tmp_path)
    assert s.siestas == [rs.PAUSA_S] * (len(s.pedidos) - 1) and rs.PAUSA_S >= 1
    s.pide, s.ahora = lenta, s.ahora + timedelta(minutes=5)
    antes = s.ahora
    s.vuelta(tmp_path)
    assert rs.DURA_S <= (s.ahora - antes).total_seconds() < rs.CADA_S


# --- Ponerse al día ---------------------------------------------------------------------------------------------------

TORMENTA = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
DIA = datetime(2026, 12, 22, tzinfo=UTC)  # uno que ya reposó: lo de entonces se empaca en la primera vuelta


@pytest.fixture
def noche(tmp_path, monkeypatch):
    """La misma noche, de diez horas y con una tormenta en medio, con la computadora apagada y con la computadora encendida."""
    monkeypatch.setattr(rs, "RECUPERA", 1)
    for donde in ("apagada", "encendida"):
        s = Senamhi(llueve=entre(TORMENTA, 1))
        s.pasan(tmp_path / donde, 1)
        if donde == "apagada":
            s.ahora += timedelta(hours=10)
        s.pasan(tmp_path / donde, 6 if donde == "apagada" else 16)
    return tmp_path


@pytest.mark.parametrize("radar", plan.RADARES)
def test_despues_de_una_noche_apagada_tiene_lo_mismo_que_si_no_se_hubiera_apagado(noche, radar):
    """Lo que falta se pide por su nombre, y también en Lima, donde hay que adivinar el minuto."""
    desde, hasta = AHORA + timedelta(hours=1), AHORA + timedelta(hours=12)
    apagada, encendida = (medias(guardadas(noche / donde, radar), desde, hasta) for donde in ("apagada", "encendida"))
    assert apagada == encendida and len(apagada) == 22
    assert radar != "PIU" or cada_5(TORMENTA - timedelta(minutes=30), 1.5) <= set(guardadas(noche / "apagada", "PIU"))


def test_mas_atras_de_un_dia_una_por_hora_y_las_tormentas_enteras(tmp_path):
    """Recién instalado: baja lo de los últimos días, de lo más nuevo a lo más viejo, y solo hasta donde el SENAMHI guarda."""
    tormenta = datetime(2026, 12, 22, 21, 0, tzinfo=UTC)
    s = Senamhi(llueve=entre(tormenta, 3))
    s.guarda = {"PIU": 6, "ICA": 0, "LIM": 2}
    s.pasan(tmp_path, 26)
    tiene, entera = set(guardadas(tmp_path, "PIU")), cada_5(tormenta - timedelta(minutes=30), 4)
    viejas = {h for h in tiene - entera if h < AHORA - timedelta(days=1)}
    assert cada_5(tormenta - timedelta(minutes=30), 3.5) <= tiene and {h.minute for h in viejas} == {0}
    assert [min(guardadas(tmp_path, r)).day for r in ("PIU", "LIM")] == [25 - 6, 25 - 2]


def test_en_lima_no_se_prueban_los_minutos_pegados_a_una_imagen_que_ya_esta():
    t = AHORA.replace(hour=0, minute=0)
    visto, pedidos = plan.Visto({t + timedelta(minutes=6): (True, 5000)}, 1), []
    while (hora := plan.por_nombre(visto, 1, t + timedelta(hours=3, minutes=30), 1)) >= t:
        pedidos.append(hora.minute)
        visto.no.add(hora)
    assert pedidos == [0, 1, 2, *range(10, 30)], "llovía: se prueban todos los minutos menos los que están a 3 o menos de las 00:06"


def test_el_registro_cuenta_cada_imagen_una_vez(tmp_path):
    s = Senamhi(guarda=1, llueve=entre(AHORA, 1))
    s.pasan(tmp_path, 5)
    vueltas, hay = registro(tmp_path), sum(len(guardadas(tmp_path, r)) for r in plan.RADARES)
    assert sum(v["nuevas"] for v in vueltas) + sum(v["recuperadas"] for v in vueltas) == hay > 100


def test_lo_que_el_senamhi_no_tiene_se_pregunta_una_vez_y_queda_anotado(tmp_path):
    """El radar de Piura estuvo apagado todo el día anterior."""
    s = Senamhi(guarda=2)
    s.apagados = {("PIU", h) for h in cada_5(datetime(2026, 12, 24, 0, 0, tzinfo=UTC), 24)}
    veces = pedidas(s.pasan(tmp_path, 12), "PIU/R05m/PPI/00p5/RadarPIU_20261224")
    assert set(veces.values()) == {1} and len(veces) <= 2 * 48
    assert medias(guardadas(tmp_path, "PIU"), datetime(2026, 12, 24, tzinfo=UTC), datetime(2026, 12, 25, tzinfo=UTC)) == set()
    assert estado(tmp_path)["fallas"] == [] and min(guardadas(tmp_path, "PIU")).day == 23


@pytest.mark.parametrize("recupera, lluvia, dia, medias_horas", [(30, 60, 90, 5), (0, 0, 60, 11)])
def test_en_24_horas_no_se_baja_mas_del_tope_y_lo_primero_que_se_deja_es_recuperar(tmp_path, monkeypatch, recupera, lluvia, dia, medias_horas):
    """Con lluvia en los tres radares todo el tiempo. Los topes, en imágenes: todas pesan casi lo mismo."""
    s = Senamhi(llueve=fuerte)
    s.pesa = 1_000_000
    for nombre, n in (("TOPE_RECUPERA", recupera), ("TOPE_LLUVIA", lluvia), ("TOPE_DIA", dia), ("MAXIMO_IMAGEN", 1.01)):
        monkeypatch.setattr(rs, nombre, n * s.pesa)
    s.pasan(tmp_path, 6)
    assert dia * 0.9 * s.pesa < s.en_un_dia() <= dia * s.pesa
    assert sum(v["recuperadas"] for v in registro(tmp_path)) <= recupera
    assert len(medias(guardadas(tmp_path, "PIU"), AHORA, AHORA + timedelta(hours=9))) >= medias_horas


# --- Cuánto guarda el SENAMHI --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("hasta", [0, 1, 2, 7, 29, 30, 31, 45, 399, 400, 5000])
@pytest.mark.parametrize("pista", [0, 1, 30, 31, 400])
def test_encuentra_el_dia_mas_viejo_con_pocas_preguntas(hasta, pista):
    preguntas = []
    assert plan.mas_vieja(lambda n: preguntas.append(n) or n <= hasta, pista) == min(hasta, 400)
    assert len(preguntas) == len(set(preguntas)) <= (2 if pista in (hasta, hasta + 1) else 18)


@pytest.mark.parametrize("apagado", [range(8, 9), range(6, 21), [8, 25]])
def test_unos_dias_con_el_radar_apagado_no_son_el_final_de_lo_que_guarda(tmp_path, monkeypatch, apagado):
    """El 28 de diciembre de 2026 dijo «Lima, 7 días» después de preguntar por un solo día más. Era cierto, pero no se podía saber."""
    monkeypatch.setattr(rs, "RECUPERA", 1)
    s = Senamhi()
    s.guarda = {"PIU": 30, "ICA": 41, "LIM": 40}
    preguntas = _con_head(s, lambda url: rs.Respuesta(404, b"") if "/LIM/" in url and _hace(url) in apagado else None)
    por_vuelta = []
    for _ in range(36):
        antes = len(preguntas)
        s.pasan(tmp_path, 1 / 12)
        por_vuelta.append(len(preguntas) - antes)
    a = rs.radar_archivo.Archivo(tmp_path)
    assert {r: a.retencion(r, s.ahora)[-1][1] for r in plan.RADARES} == s.guarda
    a.cierra()
    assert por_vuelta[-1] == 0 and len(preguntas) == len(set(preguntas)), "al final del día ya no pregunta, y nada dos veces"


def test_con_el_servidor_lento_lo_de_mas_atras_sigue_donde_quedo(tmp_path, monkeypatch):
    monkeypatch.setattr(rs, "RECUPERA", 1)
    s = Senamhi(solo="LIM")
    s.guarda = {"LIM": 40}
    sirve = s.pide

    def lenta(url, maximo, metodo="GET"):
        s.ahora += timedelta(seconds=8 if metodo == "HEAD" else 0)
        return rs.Respuesta(404, b"") if metodo == "HEAD" and _hace(url) == 8 else sirve(url, maximo, metodo)
    s.pide = lenta
    s.pasan(tmp_path, 3)
    a = rs.radar_archivo.Archivo(tmp_path)
    assert a.retencion("LIM", s.ahora)[-1][1] == 40
    a.cierra()


def test_si_preguntar_mas_atras_falla_no_insiste_y_vale_lo_medido(tmp_path, monkeypatch):
    monkeypatch.setattr(rs, "RECUPERA", 1)
    s = Senamhi()
    s.guarda = {"PIU": 30, "ICA": 41, "LIM": 8}
    preguntas = _con_head(s, lambda url: rs.Respuesta(500, b"") if "/LIM/" in url and _hace(url) > 10 else None)
    s.pasan(tmp_path, 4)
    a = rs.radar_archivo.Archivo(tmp_path)
    assert a.retencion("LIM", s.ahora)[-1][1] == 8
    a.cierra()
    assert [_hace(u) for u in preguntas if "/LIM/" in u and _hace(u) > 10] == [12, 16, 24], "una vez cada día, y el de 10 ya se sabía"


def test_mira_una_vez_al_dia_sin_bajar_nada_y_aprende_si_cambia(tmp_path, monkeypatch):
    monkeypatch.setattr(rs, "RECUPERA", 1)
    s = Senamhi()
    s.guarda = {"PIU": 30, "ICA": 41, "LIM": 3}
    preguntas = [u for u in s.pasan(tmp_path, 24 * 1.5) if u.startswith("HEAD")]
    assert 0 < len(preguntas) < 280  # unas 125 por día entre los tres radares; ninguna baja nada
    s.guarda["PIU"] = 12
    s.pasan(tmp_path, 24)
    a = rs.radar_archivo.Archivo(tmp_path)
    assert {r: [n for _, n in a.retencion(r, s.ahora)] for r in plan.RADARES} == {"PIU": [30, 30, 12], "ICA": [41] * 3, "LIM": [3] * 3}
    a.cierra()
    assert "Piura" in (linea := rs.informe(tmp_path, s.ahora)[0][0]) and "tiene imágenes desde el 2026-12-15; antes tenía desde el 2026-11-25" in linea


@pytest.mark.parametrize("medido, dice", [
    ([("2026-12-29", 7)], "el SENAMHI tiene imágenes desde el 2026-12-22"),
    ([("2026-12-29", 7), ("2026-12-30", 8)], "el SENAMHI tiene imágenes desde el 2026-12-22; es lo más viejo que se vio en 2 días de mirar"),
    ([("2026-12-28", 3), ("2026-12-29", 58), ("2026-12-30", 59)], "el SENAMHI tiene imágenes desde el 2026-11-01; es lo más viejo que se vio en 3 días de mirar"),
    ([("2026-12-29", 7), ("2026-12-30", 7)], "el SENAMHI tiene imágenes desde el 2026-12-23; antes tenía desde el 2026-12-22"),
    ([("2026-12-29", 7), ("2026-12-30", 7), ("2026-12-31", 10)], "el SENAMHI tiene imágenes desde el 2026-12-21; es lo más viejo que se vio en 3 días de mirar")])
def test_guardar_un_dia_mas_cada_dia_es_no_borrar_y_no_un_limite(medido, dice):
    """El 29 de diciembre de 2026 decía «guarda 7 días» de Lima, y al día siguiente «8»: las más viejas eran las mismas, del 22."""
    assert plan.dias_de_mirar(medido) == dice


def _hace(url: str) -> int:
    return (AHORA.date() - datetime.strptime(re.search(r"_(\d{8})-", url)[1], "%Y%m%d").date()).days


def _con_head(s: Senamhi, responde) -> list[str]:
    """``responde(url)`` da la respuesta a un HEAD, o nada si es la de siempre. Devuelve la lista donde quedan los preguntados."""
    sirve, preguntas = s.pide, []

    def pide(url, maximo, metodo="GET"):
        if metodo == "HEAD":
            preguntas.append(url)
            otra = responde(url)
            if otra is not None:
                return otra
        return sirve(url, maximo, metodo)
    s.pide = pide
    return preguntas


def test_si_no_puede_averiguar_en_un_radar_no_insiste_y_los_otros_no_se_enteran(tmp_path, monkeypatch):
    monkeypatch.setattr(rs, "RECUPERA", 1)
    s = Senamhi()
    preguntas = _con_head(s, lambda url: rs.Respuesta(500, b"") if "/LIM/" in url else None)
    s.pasan(tmp_path, 4)
    a = rs.radar_archivo.Archivo(tmp_path)
    assert {r: [n for _, n in a.retencion(r, s.ahora)] for r in plan.RADARES} == {"PIU": [30], "ICA": [30], "LIM": []}
    a.cierra()
    assert sum("/LIM/" in u for u in preguntas) == 1 and len(preguntas) < 60


def test_sin_poder_averiguar_cuanto_guarda_recupera_una_semana(tmp_path):
    s = Senamhi(guarda=9, solo="PIU")
    _con_head(s, lambda _: rs.Respuesta(405, b""))
    s.pasan(tmp_path, 3)
    vieja = min(guardadas(tmp_path, "PIU"))
    assert timedelta(days=6) < AHORA - vieja <= timedelta(days=7)


def test_con_el_servidor_lento_la_vuelta_no_se_alarga_y_termina_de_averiguar_en_otra(tmp_path):
    s = Senamhi(guarda=20)
    sirve, dura = s.pide, []

    def lenta(url, maximo, metodo="GET"):
        s.ahora += timedelta(seconds=6)
        return sirve(url, maximo, metodo)
    s.pide = lenta
    for _ in range(12):
        antes = s.ahora
        s.vuelta(tmp_path)
        dura.append((s.ahora - antes).total_seconds())
        s.ahora = max(s.ahora, antes + timedelta(minutes=5))
    a = rs.radar_archivo.Archivo(tmp_path)
    assert max(dura) < rs.CADA_S and [[n for _, n in a.retencion(r, s.ahora)] for r in plan.RADARES] == [[20]] * 3
    a.cierra()


@pytest.mark.parametrize("respuesta, frena", [
    (rs.Respuesta(500, b""), False), (OSError("sin red"), False), (rs.Respuesta(302, b""), False),
    (rs.Respuesta(403, b""), True), (rs.Respuesta(200, b"", tipo="text/html"), True)])
def test_una_respuesta_rara_no_se_toma_como_que_ya_no_guarda(tmp_path, respuesta, frena):
    s = Senamhi()
    sirve = s.pide
    s.pide = lambda url, maximo, metodo="GET": sirve(url, maximo) if metodo == "GET" else _da(respuesta)
    assert s.vuelta(tmp_path) == 1
    a = rs.radar_archivo.Archivo(tmp_path)
    assert a.retencion("PIU", s.ahora) == [] and rs.en_pausa(estado(tmp_path), s.ahora) == frena
    a.cierra()


def _da(r):
    if isinstance(r, Exception):
        raise r
    return r


# --- El servidor dice que no ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("codigo", [401, 403, 418, 429, 451])
def test_un_no_frena_todo_y_no_se_insiste_hasta_que_pase_la_pausa(tmp_path, codigo):
    s = Senamhi()
    s.cambia = {"station=PIU": rs.Respuesta(codigo, b"no")}
    esperas = []
    for _ in range(4):
        assert s.vuelta(tmp_path) == 1
        assert len(s.pedidos) == 1, "después del no, ni un pedido más a ese servidor"
        hasta = rs._hora(estado(tmp_path)["pausaHasta"])
        esperas.append((hasta - s.ahora).total_seconds() / 3600)
        s.ahora = hasta - timedelta(seconds=1)
        assert s.vuelta(tmp_path) == 0 and s.pedidos == []
        s.ahora = hasta
    assert [round(h) for h in esperas] == [1, 4, 16, 24]


def test_se_respeta_lo_que_el_servidor_pide_esperar(tmp_path):
    s = Senamhi()
    s.cambia = {"station=ICA": rs.Respuesta(429, b"", 7200)}
    s.vuelta(tmp_path)
    assert (rs._hora(estado(tmp_path)["pausaHasta"]) - AHORA).total_seconds() == pytest.approx(7200, abs=5)


def test_el_no_queda_anotado_aunque_despues_se_corte_la_vuelta(tmp_path, monkeypatch):
    s = Senamhi()
    s.cambia = {"station=PIU": rs.Respuesta(403, b"no")}
    monkeypatch.setattr(rs, "ordena", lambda *_: (_ for _ in ()).throw(KeyboardInterrupt))  # como si se apagara ahí mismo
    with pytest.raises(KeyboardInterrupt):
        s.vuelta(tmp_path)
    monkeypatch.undo()
    mentira.achica(monkeypatch)
    s.ahora += timedelta(minutes=5)
    s.vuelta(tmp_path)
    assert s.pedidos == [] and rs.en_pausa(estado(tmp_path), s.ahora)


def test_si_el_servidor_esta_ocupado_se_espera_lo_que_pide_y_nada_mas(tmp_path):
    s = Senamhi()
    s.cambia = {"station=PIU": rs.Respuesta(503, b"", 1200)}
    for _ in range(3):
        s.vuelta(tmp_path)
        assert len(s.pedidos) == 1 and (rs._hora(estado(tmp_path)["pausaHasta"]) - s.ahora).total_seconds() == pytest.approx(1200, abs=5)
        s.ahora = rs._hora(estado(tmp_path)["pausaHasta"])
    s.cambia = {"station=PIU": rs.Respuesta(503, b"")}
    s.vuelta(tmp_path)
    assert estado(tmp_path)["pausaHasta"] is None and guardadas(tmp_path, "ICA"), "sin decir cuánto, es una falla de ese radar"


def test_ninguna_espera_que_pida_el_servidor_pasa_de_una_semana(tmp_path):
    s = Senamhi()
    s.cambia = {"station=PIU": rs.Respuesta(429, b"", 10 ** 9)}
    s.vuelta(tmp_path)
    assert rs._hora(estado(tmp_path)["pausaHasta"]) - s.ahora <= timedelta(days=7)


@pytest.mark.parametrize("texto, espera", [(None, 0), ("120", 120), ("Wed, 21 Oct 2026 07:28:00 GMT", 600), ("Wed, 21 Oct 2026 07:17:00 GMT", 0), ("pronto", 0)])
def test_la_espera_puede_venir_como_fecha(monkeypatch, texto, espera):
    monkeypatch.setattr(rs.time, "time", lambda: datetime(2026, 10, 21, 7, 18, tzinfo=UTC).timestamp())
    assert rs._segundos(texto) == espera


def test_una_pagina_en_vez_de_los_datos_es_un_no_aunque_diga_200(tmp_path):
    """Así responden las verificaciones contra robots. No se resuelven ni se reintentan: se deja de pedir."""
    s = Senamhi()
    s.cambia = {".png": rs.Respuesta(200, b"\n<!DOCTYPE html><title>Just a moment...</title>")}
    assert s.vuelta(tmp_path) == 1 and len(s.bajadas()) == 1
    assert "una página en vez de una imagen de" in estado(tmp_path)["motivo"]


def test_despues_de_una_pausa_la_cuenta_vuelve_a_cero_solo_si_llego_algo(tmp_path):
    s = Senamhi()
    s.cambia = {".png": rs.Respuesta(403, b"")}
    s.vuelta(tmp_path)
    assert estado(tmp_path)["rechazos"] == 1
    assert rs.reanuda(tmp_path) and estado(tmp_path)["rechazos"] == 0
    s.vuelta(tmp_path)
    s.ahora, s.cambia = s.ahora + timedelta(hours=2), {}
    s.vuelta(tmp_path)
    assert estado(tmp_path)["rechazos"] == 0 and estado(tmp_path)["pausaHasta"] is None


# --- El servidor falla o no hay internet ------------------------------------------------------------------------------

def test_sin_respuesta_se_espacia_hasta_media_hora_y_no_se_da_nada_por_perdido(tmp_path):
    s = Senamhi()
    s.vuelta(tmp_path)
    inicio = s.ahora = s.ahora.replace(second=0) + timedelta(minutes=60)
    s.cambia = {"senamhi": OSError("sin red")}
    corridas = []
    for minuto in range(0, 240, 5):
        s.ahora = inicio + timedelta(minutes=minuto)
        s.vuelta(tmp_path)
        if s.pedidos:
            corridas.append(minuto)
            assert len(s.pedidos) <= 3
    assert corridas[:6] == [0, 5, 10, 20, 40, 70] and {b - a for a, b in zip(corridas[5:], corridas[6:])} == {30}
    a = rs.radar_archivo.Archivo(tmp_path)
    assert all(esta for r in plan.RADARES for esta, _ in a.conocidas(r, inicio - timedelta(hours=2), s.ahora).values())
    a.cierra()


def test_un_corte_mientras_recupera_no_da_por_perdida_ninguna_imagen(tmp_path):
    s = Senamhi(guarda=5)
    s.pasan(tmp_path, 0.5)
    s.cambia, en_el_corte = {"senamhi": OSError("sin red")}, set()
    while s.ahora < AHORA + timedelta(hours=2):
        s.vuelta(tmp_path)
        en_el_corte |= {(u[5:8].upper(), plan.media_hora(rs.radar_archivo.momento(u.split("_")[1]))) for u in s.bajadas()}
        s.ahora += timedelta(minutes=5)
    assert len(en_el_corte) > rs.INTENTOS
    s.cambia = {}
    s.pasan(tmp_path, 4)
    assert en_el_corte <= {(r, plan.media_hora(h)) for r in plan.RADARES for h in guardadas(tmp_path, r)}


def test_lo_que_falla_en_un_radar_no_frena_a_los_otros(tmp_path):
    s = Senamhi()
    s.cambia = {"station=PIU": rs.Respuesta(500, b"error"), "station=ICA": lista(None, 404)}
    assert s.vuelta(tmp_path) == 1
    assert [bool(guardadas(tmp_path, r)) for r in ("PIU", "ICA", "LIM")] == [False, False, True]
    assert estado(tmp_path)["fallas"] == [f"{rs.SERVIDOR} respondió 500 a la lista de Piura"]
    assert estado(tmp_path)["avisos"] == ["Ica: el SENAMHI no ofrece imágenes ahora"], "un radar apagado no es una falla"


# --- Lo que el servidor manda mal, o tarda en mandar --------------------------------------------------------------------

def test_lo_que_llega_y_no_sirve_tambien_cuenta_para_el_tope_del_dia(tmp_path, monkeypatch):
    """El SENAMHI pasa a otro formato de imagen: 700 KB que este programa no sabe leer, todo un día y con lluvia."""
    for tope in ("TOPE_RECUPERA", "TOPE_LLUVIA", "TOPE_DIA"):
        monkeypatch.setattr(rs, tope, 60_000_000)
    s = Senamhi(guarda=0, llueve=fuerte)
    s.cambia = {".png": rs.Respuesta(200, b"RIFF" + bytes(700_000))}
    s.pasan(tmp_path, 24)
    assert 30_000_000 < s.en_un_dia() <= 60_000_000
    assert sum(v["nuevas"] + v["recuperadas"] for v in registro(tmp_path)) == 0 == len(guardadas(tmp_path, "PIU"))
    dicho = re.search(r"bajado en 24 horas: (\d+) MB", dice(tmp_path, s))
    assert abs(int(dicho[1]) - sum(n for t, n in s.mandado if t > s.ahora - timedelta(days=1)) / 1e6) < 1.5


@pytest.mark.parametrize("ya, baja", [(494_900_000, True), (495_100_000, False)])
def test_nunca_pasa_de_500_mb_en_24_horas(tmp_path, ya, baja):
    """Lo aprobado son 500 MB. Una imagen puede pesar hasta 5, así que se deja de pedir en 495."""
    a = rs.radar_archivo.Archivo(tmp_path)
    a.llego(AHORA - timedelta(hours=23), ya)
    a.llego(AHORA - timedelta(hours=25), 400_000_000)
    a.llego(AHORA + timedelta(days=40), 400_000_000)  # de cuando el reloj estaba adelantado
    a.cierra()
    s = Senamhi()
    s.vuelta(tmp_path)
    assert bool(s.pedidos) == baja == bool(s.bajadas())


def test_una_imagen_demasiado_grande_cuenta_y_no_se_guarda(tmp_path):
    s = Senamhi(guarda=0)
    s.cambia = {"RadarPIU": rs.Respuesta(200, bytes(rs.MAXIMO_IMAGEN + 1))}
    assert s.vuelta(tmp_path) == 1 and guardadas(tmp_path, "PIU") == []
    assert estado(tmp_path)["nuevas"] == len(guardadas(tmp_path, "ICA")) + len(guardadas(tmp_path, "LIM")) > 0
    assert "bajado en 24 horas: 5 MB" in dice(tmp_path, s) and "pesa más de 5 MB" in estado(tmp_path)["fallas"][0]


def _falla_hasta(s: Senamhi, hasta: datetime, parte: str, respuesta) -> None:
    sirve = s.pide

    def pide(url, maximo, metodo="GET"):
        s.cambia = {parte: respuesta} if s.ahora < hasta else {}
        return sirve(url, maximo, metodo)
    s.pide = pide


@pytest.mark.parametrize("parte, horas, respuesta", [
    ("RadarPIU", 8, rs.Respuesta(500, b"")), ("RadarPIU", 8, OSError("timed out")), ("station=PIU", 5, rs.Respuesta(502, b"")), ("senamhi", 3, rs.Respuesta(502, b""))])
def test_horas_de_fallas_del_servidor_no_pierden_ninguna_imagen_de_la_tormenta(tmp_path, monkeypatch, parte, horas, respuesta):
    """Falla justo durante la tormenta de Piura; Ica, mientras tanto, sigue al día si no es cosa de todo el servidor."""
    monkeypatch.setattr(rs, "RECUPERA", 1)
    empieza = AHORA.replace(minute=0) + timedelta(hours=1)
    s = Senamhi(guarda=2, llueve=lambda r, h: fuerte(r, h) if empieza <= h < empieza + timedelta(hours=horas) and r == "PIU" else ())
    s.pasan(tmp_path, 0.5)
    _falla_hasta(s, empieza + timedelta(hours=horas), parte, respuesta)
    pedidos = s.pasan(tmp_path, horas)
    assert sum(parte in u for u in pedidos) <= (2 * horas + 5) * (3 if parte == "senamhi" else 1), "tampoco se insiste cada 5 minutos"
    s.pasan(tmp_path, 0.5)
    if parte != "senamhi":
        assert len(medias(guardadas(tmp_path, "ICA"), empieza - timedelta(minutes=1), s.ahora - timedelta(minutes=40))) == 2 * horas
    s.pasan(tmp_path, 7)
    assert cada_5(empieza, horas) <= set(guardadas(tmp_path, "PIU"))
    a = rs.radar_archivo.Archivo(tmp_path)
    assert [a.fallas(que) for que in ("PIU", "lista PIU")] == [0, 0], "la próxima falla cuenta desde cero"
    a.cierra()


def test_si_la_lista_deja_de_servir_las_imagenes_siguen_llegando_por_su_nombre(tmp_path):
    s = Senamhi(guarda=1)
    s.vuelta(tmp_path)
    s.cambia = {"station=PIU": rs.Respuesta(200, b'{"items": []}')}
    pedidos = s.pasan(tmp_path, 9)
    assert len(medias(guardadas(tmp_path, "PIU"), AHORA, s.ahora - timedelta(hours=4))) >= 9
    assert sum("station=PIU" in u for u in pedidos) <= 24 and "Piura" in dice(tmp_path, s), "se prueba cada media hora"


def test_una_imagen_que_siempre_falla_no_deja_sin_imagenes_a_su_radar(tmp_path):
    s = Senamhi(guarda=0)
    s.cambia = {"RadarPIU_20261225-0400": rs.Respuesta(500, b"")}
    s.pasan(tmp_path, 3)
    assert len(medias(guardadas(tmp_path, "PIU"), AHORA, s.ahora - timedelta(minutes=40))) == 5


def test_una_imagen_que_tarda_en_aparecer_no_se_pierde(tmp_path):
    """La lista la ofrece antes de que el servidor la tenga: 404 la primera vez y después está."""
    s = Senamhi(guarda=0, llueve=entre(AHORA, 3))
    sirve, vistas = s.pide, set()

    def pide(url, maximo, metodo="GET"):
        r = sirve(url, maximo, metodo)
        nueva = url.endswith(".png") and url not in vistas
        vistas.add(url)
        return rs.Respuesta(404, mentira.NO_ESTA, tipo="text/html") if nueva else r
    s.pide = pide
    s.pasan(tmp_path, 5)
    assert cada_5(AHORA.replace(minute=0) + timedelta(minutes=30), 2.5) <= set(guardadas(tmp_path, "PIU"))


def test_una_imagen_que_se_lista_y_nunca_aparece_se_pregunta_tres_veces_en_dos_horas(tmp_path):
    s = Senamhi(guarda=1, solo="PIU", llueve=entre(AHORA - timedelta(hours=1), 2))
    s.cambia = {"RadarPIU_20261225-0400": rs.Respuesta(404, mentira.NO_ESTA, tipo="text/html")}
    pedidas_a = []
    while s.ahora < AHORA + timedelta(hours=6):
        s.pasan(tmp_path, 1 / 12)
        pedidas_a += [s.ahora] * any("RadarPIU_20261225-0400" in u for u in s.bajadas())
    assert len(pedidas_a) == 3 and all(b - a >= timedelta(minutes=55) for a, b in zip(pedidas_a, pedidas_a[1:]))
    assert any("lista la imagen de las 04:00 UTC y todavía no la tiene" in a for v in registro(tmp_path) for a in v["avisos"])


def test_una_que_salio_de_la_lista_sin_aparecer_se_sigue_buscando(tmp_path):
    """Las 02:00 están al final de la lista de las 04:22. Una hora después ya no se lista, y a la hora y media aparece."""
    s = Senamhi(guarda=1, solo="PIU", llueve=entre(AHORA - timedelta(hours=3), 1))
    _falla_hasta(s, AHORA + timedelta(hours=1.5), "RadarPIU_20261225-0200", rs.Respuesta(404, mentira.NO_ESTA, tipo="text/html"))
    s.pasan(tmp_path, 1.4)
    assert AHORA.replace(hour=2, minute=0) not in guardadas(tmp_path, "PIU")
    s.pasan(tmp_path, 1)
    assert AHORA.replace(hour=2, minute=0) in guardadas(tmp_path, "PIU")


def test_que_no_tenga_ninguna_de_las_viejas_no_es_que_no_haya_internet(tmp_path):
    """Hay vueltas en que solo se piden viejas, y todas dan 404: el servidor contesta y no hay que espaciar nada."""
    s = Senamhi()
    s.pasan(tmp_path, 0.25)
    s.cambia = {f"_202612{dia}-": rs.Respuesta(404, mentira.NO_ESTA, tipo="text/html") for dia in range(10, 25)}
    s.pasan(tmp_path, 3)
    vueltas = registro(tmp_path)
    assert all(v["pedidos"] for v in vueltas) and any(not v["nuevas"] and not v["recuperadas"] for v in vueltas)


ENTERA = mentira.imagen("PIU")


@pytest.mark.parametrize("respuesta, dice", [
    (rs.Respuesta(200, ENTERA[:-30]), "cortado"), (rs.Respuesta(200, b"GIF89a"), "no es un PNG"), (rs.Respuesta(200, b""), "no es un PNG"),
    (rs.Respuesta(200, ENTERA.replace(b"IDAT", b"IDAX")), "dañado"), (rs.Respuesta(500, b""), "respondió 500"), (rs.Respuesta(410, b""), "respondió 410")])
def test_una_imagen_mala_se_pide_cada_vez_mas_espaciado_no_frena_a_las_demas_y_no_se_da_por_perdida(tmp_path, monkeypatch, respuesta, dice):
    monkeypatch.setattr(rs, "RECUPERA", 1)
    inicio, mala, pedida_a = AHORA.replace(minute=8), "RadarPIU_20261225-0400", []
    s = Senamhi(inicio, solo="PIU", llueve=entre(inicio - timedelta(hours=1), 3))
    s.cambia, sirve = {mala: respuesta}, s.pide

    def pide(url, maximo, metodo="GET"):
        pedida_a.extend([round((s.ahora - inicio).total_seconds() / 3600)] * (mala in url and metodo == "GET"))
        return sirve(url, maximo, metodo)
    s.pide = pide
    s.pasan(tmp_path, 4)
    fallas = " | ".join(f for v in registro(tmp_path) for f in v["fallas"])
    assert pedida_a == [0, 1, 3] and (fallas.count(dice), fallas.count(" | ")) == (3, 2)
    esperadas = cada_5(AHORA.replace(minute=0), 1.5)
    assert esperadas - set(guardadas(tmp_path, "PIU")) == {AHORA.replace(minute=0)}
    s.cambia = {}
    s.pasan(tmp_path, 4)
    assert pedida_a == [0, 1, 3, 7] and AHORA.replace(minute=0) in guardadas(tmp_path, "PIU")


# --- La fuente cambia -------------------------------------------------------------------------------------------------

BUENA = entrada("PIU", AHORA - timedelta(minutes=7))
DERIVAS = {
    "otra raíz": (b'{"items": []}', "cambió de forma"),
    "data ya no es una lista": (json.dumps({"data": {"0": BUENA}}).encode(), "cambió de forma"),
    "sin validAt": (json.dumps({"data": [{k: v for k, v in BUENA.items() if k != "validAt"}]}).encode(), "cambió de forma"),
    "la hora con otro formato": (json.dumps({"data": [{**BUENA, "validAt": "25/12/2026 04:15"}]}).encode(), "cambió de forma"),
    "la hora pasa a ser la del Perú": (json.dumps({"data": [{**BUENA, "validAt": "2026-12-24T23:15:00Z"}]}).encode(), "no dice la misma hora"),
    "la imagen en otro servidor": (json.dumps({"data": [{**BUENA, "url": BUENA["url"].replace(rs.SERVIDOR, "ejemplo.org")}]}).encode(), "en otro lugar"),
    "sin https": (json.dumps({"data": [{**BUENA, "url": BUENA["url"].replace("https", "http")}]}).encode(), "en otro lugar"),
    "otro nombre de archivo": (json.dumps({"data": [{**BUENA, "url": BUENA["url"].replace("RadarPIU_", "../../PIU-")}]}).encode(), "no dice la misma hora"),
    "horas que no llegan": (json.dumps({"data": [entrada("PIU", AHORA + timedelta(hours=5))]}).encode(), "todavía no llega"),
    "no es JSON": (b"Service temporarily down", "cambió de forma"),
}


@pytest.mark.parametrize("nombre", DERIVAS)
def test_si_la_lista_cambia_se_dice_que_cambio_y_no_se_baja_nada_de_ese_radar(tmp_path, nombre):
    cuerpo, dice = DERIVAS[nombre]
    s = Senamhi()
    s.cambia = {"station=PIU": rs.Respuesta(200, cuerpo)}
    assert s.vuelta(tmp_path) == 1
    assert len(estado(tmp_path)["fallas"]) == 1 and dice in estado(tmp_path)["fallas"][0]
    assert guardadas(tmp_path, "PIU") == [] and guardadas(tmp_path, "ICA")


def test_si_cambia_el_dibujo_la_imagen_se_guarda_se_avisa_y_desde_ahi_se_guardan_todas(tmp_path):
    """Sin poder leer la lluvia no se sabe cuáles importan."""
    otra = ("ffffff", *rs.dibujo.MM_H.colores[1:])
    s = Senamhi(guarda=0)
    s.cambia = {"RadarPIU": rs.Respuesta(200, mentira.imagen("PIU", barra=otra))}
    s.pasan(tmp_path, 2)
    assert any("Piura: se guardó una imagen que no se pudo leer: cambió la barra de colores" in a for v in registro(tmp_path) for a in v["avisos"])
    assert cada_5(AHORA.replace(minute=0), 2) <= set(guardadas(tmp_path, "PIU"))
    s.cambia = {"RadarICA": rs.Respuesta(200, mentira.imagen("ICA", ancho=80))}
    s.vuelta(tmp_path)
    s.ahora += timedelta(minutes=30)
    s.vuelta(tmp_path)
    assert "Ica: la imagen mide 80×30 y antes 64×30: cambió el dibujo" in estado(tmp_path)["avisos"]


def test_si_cambia_la_direccion_de_las_imagenes_las_viejas_se_piden_con_la_nueva(tmp_path):
    s = Senamhi()
    s.vuelta(tmp_path)
    a = rs.radar_archivo.Archivo(tmp_path)
    v = rs.Vuelta(a, {**estado(tmp_path), "moldes": {"PIU": estado(tmp_path)["moldes"]["PIU"].replace("QPE01", "QPE02")}})
    assert v.url("PIU", datetime(2026, 12, 1, 5, 0, tzinfo=UTC)).endswith("/PIU/R05m/PPI/00p5/RadarPIU_20261201-0500_R05m_E00p5_QC_QPE02.png")
    a.cierra()


# --- Imágenes raras, cosas ajenas y un índice dañado ----------------------------------------------------------------------

def _comprimido_mal(imagen: bytes) -> bytes:
    """Cada parte trae bien su suma, pero lo de adentro no se puede descomprimir."""
    basura = b"IDAT" + b"\x78\x9c" + bytes(50)
    return imagen[:33] + struct.pack(">I", len(basura) - 4) + basura + struct.pack(">I", zlib.crc32(basura)) + imagen[-12:]


RARAS = {"con menos filas que la barra": mentira.imagen("PIU", alto=20), "comprimida mal": _comprimido_mal(ENTERA),
         "con un filtro que no existe": mentira.png([b"\7" + b"\1\2\3\4" * mentira.ANCHO] * mentira.ALTO, mentira.ANCHO),
         "con una cabecera corta": rs.dibujo.FIRMA + mentira._parte(b"IHDR", b"\0\0\0\1\0\0\0\1") + mentira._parte(b"IEND", b"")}


@pytest.mark.parametrize("rara", RARAS)
def test_una_imagen_que_no_se_puede_leer_no_detiene_el_programa(tmp_path, rara):
    s = Senamhi(guarda=0)
    s.cambia = {"RadarPIU": rs.Respuesta(200, RARAS[rara])}
    s.pasan(tmp_path, 1)
    vueltas = registro(tmp_path)
    assert len(vueltas) == 12 and not any(v["fallas"] or v["rastros"] for v in vueltas)
    assert any("Piura: se guardó una imagen que no se pudo leer" in a for v in vueltas for a in v["avisos"])
    assert cada_5(AHORA.replace(minute=5), 0.75) <= set(guardadas(tmp_path, "PIU")) and guardadas(tmp_path, "ICA")[-1] >= AHORA.replace(minute=30)


def test_lo_ajeno_en_la_carpeta_no_se_toca_ni_molesta(tmp_path):
    ajenas = ["imagenes/PIU/2026-12-25 copia/0400.png", "imagenes/PIU/2026-12-25/9999.png", "imagenes/PIU/2026-1-2/0400.png",
              "paquetes/PIU/2026-12-20_00 copia.xz", "paquetes/mias/x.xz"]
    for a in ajenas:
        equipo.escribe(tmp_path / a, ENTERA)
    s = Senamhi(guarda=0)
    assert s.vuelta(tmp_path) == 0 and estado(tmp_path)["avisos"] == [] and s.vuelta(tmp_path) == 0
    assert all((tmp_path / a).read_bytes() == ENTERA for a in ajenas)


@pytest.mark.parametrize("como", ["basura", "a medias", "borrado"])
def test_con_el_indice_danado_se_rehace_solo_y_no_se_baja_todo_de_nuevo(tmp_path, como):
    deja(tmp_path, "PIU", cada_30(DIA, 12))
    s, indice = Senamhi(), tmp_path / "indice.sqlite"
    s.guarda = {"PIU": 4, "ICA": 0, "LIM": 0}
    s.vuelta(tmp_path)
    habia, cuerpo = _todas(tmp_path), indice.read_bytes()
    assert (tmp_path / "paquetes/PIU/2026-12-22_06.xz").exists() and len(cuerpo) > 3 * 4096
    {"borrado": indice.unlink, "basura": lambda: indice.write_bytes(b"basura" * 5000),
     "a medias": lambda: indice.write_bytes(cuerpo[:4096] + b"\xff" * 8192 + cuerpo[12288:])}[como]()
    danado = como != "borrado"
    assert ("no se puede leer el índice" in dice(tmp_path, s)) == danado
    assert s.vuelta(tmp_path) == 0 and habia <= _todas(tmp_path)
    assert (any("el índice estaba dañado" in a for a in estado(tmp_path)["avisos"]), (tmp_path / "danado-indice.sqlite").exists()) == (danado, danado)
    pedidos = "\n".join(s.pasan(tmp_path, 1.5))
    assert not re.search(r"^https.*RadarPIU_20261222-(0|1[01])", pedidos, re.M), "el paquete dice qué horas hay, y eran secas"
    assert "RadarPIU_20261222-1" in pedidos, "a las que faltaban sí llegó"


def _todas(raiz: Path) -> set[tuple[str, datetime]]:
    return {(r, h) for r in plan.RADARES for h in guardadas(raiz, r)}


def test_lo_que_nadie_previo_queda_anotado_con_su_rastro_y_lo_demas_se_hace(tmp_path, monkeypatch):
    monkeypatch.setattr(equipo, "avisa_en_pantalla", lambda _: None)
    raiz, s = tmp_path / "radar", Senamhi(guarda=0)
    (tmp_path / "DISCO").mkdir()
    rs.elige_disco(raiz, str(tmp_path / "DISCO"))
    deja(raiz, "PIU", cada_5(DIA, 1))
    s.vuelta(raiz)
    monkeypatch.setattr(rs.radar_archivo.Archivo, "empaca", lambda *_: (_ for _ in ()).throw(ZeroDivisionError("no previsto")))
    monkeypatch.setattr(rs.radar_archivo, "TOPE_BYTES", 1000)
    assert s.vuelta(raiz) == 1
    ultima = registro(raiz)[-1]
    assert ultima["fallas"] == ["ZeroDivisionError: no previsto"] and "in _empaca" in ultima["rastros"][0]
    assert ultima["alDisco"] == 1 and ultima["borradas"] > 0 and estado(raiz)["moldes"], "se mudó, se hizo lugar y se guardó el estado"


def test_si_no_se_puede_ni_empezar_el_estado_lo_dice(tmp_path, monkeypatch):
    s = Senamhi(guarda=0)
    s.vuelta(tmp_path)
    monkeypatch.setattr(rs.radar_archivo, "Archivo", lambda _: (_ for _ in ()).throw(sqlite3.OperationalError("database is locked")))
    assert s.vuelta(tmp_path) == 1
    monkeypatch.undo()
    assert "falló: OperationalError: database is locked" in rs.informe(tmp_path, s.ahora)[0] and not (tmp_path / "danado-indice.sqlite").exists()


def test_una_imagen_guardada_que_se_dana_se_vuelve_a_pedir_y_se_dice(tmp_path, monkeypatch):
    """Se nota al empacar, dos días después, y el SENAMHI todavía la tiene."""
    monkeypatch.setattr(rs, "RECUPERA", 3)
    s, hace_dos_dias = Senamhi(), AHORA.replace(hour=0, minute=0) - timedelta(days=2)
    s.guarda = {"PIU": 3, "ICA": 0, "LIM": 0}
    deja(tmp_path, "PIU", cada_5(hace_dos_dias, 6), manchas=[(5, 5, 8, 4)])
    s.vuelta(tmp_path)
    rota = tmp_path / "imagenes/PIU/2026-12-23/0435.png"
    rota.write_bytes(rota.read_bytes()[:-1] + b"x")
    s.pasan(tmp_path, 3)
    a = rs.radar_archivo.Archivo(tmp_path)
    assert (tmp_path / "paquetes/PIU/2026-12-23_00.xz").exists() and cada_5(hace_dos_dias, 6) <= {h for h, _ in a.saca("PIU", "2026-12-23")}
    a.cierra()
    assert sum("la imagen PIU 20261223-0435 estaba dañada" in a for v in registro(tmp_path) for a in v["avisos"]) == 1


def test_un_paquete_que_se_dana_se_vuelve_a_pedir_mientras_el_senamhi_lo_tiene(tmp_path, monkeypatch):
    """El índice está bien y el archivo está en su lugar: solo se nota leyéndolo."""
    monkeypatch.setattr(rs, "RECUPERA", 4)
    s, hace_tres_dias = Senamhi(), AHORA.replace(hour=0, minute=0) - timedelta(days=3)
    s.guarda = {"PIU": 4, "ICA": 0, "LIM": 0}
    deja(tmp_path, "PIU", cada_30(hace_tres_dias, 12))
    s.vuelta(tmp_path)
    paquete = tmp_path / f"paquetes/PIU/{hace_tres_dias:%Y-%m-%d}_00.xz"
    paquete.write_bytes(paquete.read_bytes()[:-30])
    s.pasan(tmp_path, 3)
    a = rs.radar_archivo.Archivo(tmp_path)
    assert {hace_tres_dias + timedelta(hours=k) for k in range(12)} <= {h for h, _ in a.saca("PIU", f"{hace_tres_dias:%Y-%m-%d}")}, "más atrás de un día, una por hora"
    a.cierra()
    assert sum(f"{paquete.name} está dañado" in x for v in registro(tmp_path) for x in v["avisos"]) == 1


def test_una_imagen_que_la_persona_devuelve_a_la_carpeta_no_se_borra(tmp_path, monkeypatch):
    s = Senamhi(guarda=0)
    s.vuelta(tmp_path)
    primera = min((tmp_path / "imagenes/PIU").rglob("*.png"))
    cuerpo = primera.read_bytes()
    monkeypatch.setattr(rs.radar_archivo, "TOPE_BYTES", 1)
    monkeypatch.setattr(rs, "AVISA_DESDE", 1e9)
    s.vuelta(tmp_path)
    assert not primera.exists()
    monkeypatch.setattr(rs.radar_archivo, "TOPE_BYTES", 10 ** 9)
    equipo.escribe(primera, cuerpo)
    s.vuelta(tmp_path)
    assert primera.read_bytes() == cuerpo


# --- El reloj de la computadora adelantado --------------------------------------------------------------------------------

@pytest.mark.parametrize("adelanto", [timedelta(hours=5), timedelta(days=40)])
def test_despues_de_corregir_un_reloj_adelantado_todo_sigue_como_antes(tmp_path, monkeypatch, adelanto):
    monkeypatch.setattr(rs, "RECUPERA", 2)
    s = Senamhi(solo="PIU", llueve=entre(AHORA, 6))
    s.pasan(tmp_path, 1)
    sirve = s.pide

    def a_su_hora(url, maximo, metodo="GET"):
        s.ahora -= adelanto  # el servidor no tiene la culpa
        try:
            return sirve(url, maximo, metodo)
        finally:
            s.ahora += adelanto
    s.pide, s.ahora = a_su_hora, s.ahora + adelanto
    s.pasan(tmp_path, 0.25)
    s.cambia = {"RadarPIU": rs.Respuesta(500, b"")}
    s.pasan(tmp_path, 0.5)
    s.cambia = {"station=": rs.Respuesta(429, b""), "RadarPIU": rs.Respuesta(429, b"")}
    s.pasan(tmp_path, 0.5)
    assert rs.en_pausa(estado(tmp_path), s.ahora)
    s.pide, s.cambia, s.ahora = sirve, {}, s.ahora - adelanto
    s.pasan(tmp_path, 0.5)
    assert guardadas(tmp_path, "PIU")[-1] > s.ahora - timedelta(minutes=20)
    s.pasan(tmp_path, 5)
    assert cada_5(AHORA.replace(minute=30), 5) <= set(guardadas(tmp_path, "PIU"))
    assert "el SENAMHI tiene imágenes desde el " in rs.informe(tmp_path, s.ahora)[0][0]
    assert min(guardadas(tmp_path, "PIU")) < AHORA - timedelta(days=1), "recuperó: lo que midió con el reloj mal no cuenta"


# --- La lluvia y los cerros, en la vuelta ---------------------------------------------------------------------------------

def test_los_cerros_se_aprenden_en_un_dia_y_una_tormenta_quieta_se_guarda_entera(tmp_path):
    """Un cerro de 100 puntos que marca siempre. El segundo día se queda quieta encima de otro lado una tormenta de tres horas."""
    cerro, quieta = (2, 2, 10, 4), (14, 30, 10, 4)
    empieza = AHORA.replace(minute=0) + timedelta(hours=31)
    s = Senamhi(guarda=0, solo="PIU", llueve=lambda r, h: (cerro, quieta) if empieza <= h < empieza + timedelta(hours=3) else (cerro,))
    s.pasan(tmp_path, 35)
    tiene = guardadas(tmp_path, "PIU")
    calma = [h for h in tiene if AHORA + timedelta(hours=26) < h < empieza - timedelta(hours=1)]
    assert minutos(calma) == {0} and len(calma) >= 6
    assert cada_5(empieza - timedelta(minutes=30), 3.5) <= set(tiene)


def test_la_tormenta_que_ya_estaba_al_instalarlo_no_se_toma_por_un_cerro(tmp_path):
    s = Senamhi(guarda=0, llueve=lambda r, h: [(5, 5, 20, 4)] if r == "PIU" else ())
    s.pasan(tmp_path, 6)
    assert cada_5(AHORA.replace(minute=30), 5) <= set(guardadas(tmp_path, "PIU"))


@pytest.mark.parametrize("lado, entera", [(6, False), (7, True)])
def test_unos_puntos_sueltos_no_son_una_tormenta(tmp_path, lado, entera):
    """En la prueba el mínimo son 40 puntos: 36 no llegan y 49 sí."""
    s = Senamhi(guarda=0, llueve=lambda r, h: [(2, h.minute // 5 * 4, lado, 4)])
    s.pasan(tmp_path, 2)
    assert (max(Counter(map(plan.media_hora, guardadas(tmp_path, "PIU"))).values()) > 1) == entera


# --- Cuánto pide de una vez -------------------------------------------------------------------------------------------------

def test_recien_instalado_no_pide_todo_de_golpe_ni_pasa_de_30_dias(tmp_path, monkeypatch):
    s = Senamhi()
    s.guarda = {"PIU": 45, "ICA": 0, "LIM": 0}
    s.vuelta(tmp_path)
    assert estado(tmp_path)["recuperadas"] == 12 and len(s.bajadas()) == 24
    monkeypatch.setattr(rs, "POR_VUELTA", 100)
    monkeypatch.setattr(rs, "PAUSA_S", 0)
    s.pasan(tmp_path, 3)
    assert timedelta(days=29) < s.ahora - min(guardadas(tmp_path, "PIU")) <= timedelta(days=30, hours=3)


# --- El archivo, dentro de la vuelta ------------------------------------------------------------------------------------

def test_las_que_guardo_la_version_anterior_se_anotan_y_no_se_piden_otra_vez(tmp_path):
    for h in cada_5(AHORA.replace(hour=1, minute=30), 2.5):
        equipo.escribe(tmp_path / f"imagenes/PIU/{h:%Y-%m-%d}/{h:%H%M}.png", mentira.imagen("PIU"))
    s = Senamhi(guarda=0)
    pedidos = s.pasan(tmp_path, 1)
    assert not [u for u in pedidos if "RadarPIU" in u and u.startswith("https") and "_20261225-04" not in u and "_20261225-05" not in u]
    assert cada_5(AHORA.replace(hour=1, minute=30), 2.5) <= set(guardadas(tmp_path, "PIU"))


@pytest.fixture
def con_muchas_de_antes(tmp_path, monkeypatch):
    """Lo que se vio el 28 de diciembre al cambiar de versión: miles de imágenes sin anotar, y leer cada una tarda 3 segundos. Aquí, 12 horas de los
    tres radares hasta una hora antes de ahora."""
    s, pone = Senamhi(), rs.radar_archivo.Archivo.pone
    cada_minuto = [AHORA - timedelta(hours=1, minutes=m) for m in range(720)]
    viejas = {clave: [h for h in cada_minuto if s.existe(clave, h)] for clave in rs.RADARES}
    assert all(len(horas) > 100 for horas in viejas.values())
    for clave, horas in viejas.items():
        mentira.deja(tmp_path, clave, horas)

    def despacio(self, *con):
        s.ahora += timedelta(seconds=3)
        return pone(self, *con)
    monkeypatch.setattr(rs.radar_archivo.Archivo, "pone", despacio)
    return s, {f"{clave}_{h:%Y%m%d-%H%M}" for clave, horas in viejas.items() for h in horas}


def _nombres(pedidos: list[str]) -> set[str]:
    """«PIU_20261225-0400» de cada imagen que se bajó."""
    return {f"{u.split(rs.RUTA_IMAGEN)[1][:3]}_{u.rsplit('/', 1)[-1].split('_')[1]}" for u in pedidos if u.startswith("https") and u.endswith(".png")}


def test_las_nuevas_no_esperan_a_que_se_lean_las_miles_que_ya_estaban(tmp_path, con_muchas_de_antes):
    s, viejas = con_muchas_de_antes
    s.vuelta(tmp_path)
    primera = _nombres(s.pedidos)
    assert min(max(guardadas(tmp_path, clave)) for clave in rs.RADARES) >= AHORA - timedelta(minutes=30), "seco, una por media hora"
    assert (s.ahora - AHORA).total_seconds() < rs.CADA_S, "una vuelta no pisa a la siguiente"
    assert "leyendo lo que ya estaba guardado, faltan" in " ".join(rs.informe(tmp_path, s.ahora)[0])
    despues = _nombres(s.pasan(tmp_path, 1))
    assert not rs.equipo.lee_estado(tmp_path)["avisos"], "en una hora terminó de leer"
    assert primera and not (primera | despues) & viejas, "ninguna que ya estuviera en la carpeta"
    a = rs.radar_archivo.Archivo(tmp_path)
    assert list(a.sueltas_sin_anotar()) == [] and a.cuantas() >= len(viejas)
    a.cierra()


def test_una_guardada_que_no_se_deja_leer_no_frena_a_las_demas(tmp_path):
    (tmp_path / "imagenes/LIM/2026-12-25/0402.png").mkdir(parents=True)
    Senamhi().vuelta(tmp_path)
    assert guardadas(tmp_path, "PIU")[-1] == guardadas(tmp_path, "ICA")[-1] == AHORA.replace(minute=0)
    assert rs.equipo.lee_estado(tmp_path)["fallas"], "y se dice"


def test_mientras_lee_lo_guardado_no_recupera_y_lo_que_falta_leer_cuenta_para_el_tope(tmp_path, con_muchas_de_antes, monkeypatch):
    s, _ = con_muchas_de_antes
    s.vuelta(tmp_path)
    assert rs.equipo.lee_estado(tmp_path)["recuperadas"] == 0
    sin_leer = tmp_path / "otra"
    mentira.deja(sin_leer, "PIU", cada_5(s.ahora - timedelta(hours=10), 9))
    pesan = sum(p.stat().st_size for p in sin_leer.rglob("*.png"))
    for tope in ("TOPE_RECUPERA", "TOPE_LLUVIA", "TOPE_DIA"):
        monkeypatch.setattr(rs, tope, pesan)
    monkeypatch.setattr(rs, "MAXIMO_IMAGEN", 1)
    monkeypatch.setattr(rs, "REVISA_S", 10)
    s.vuelta(sin_leer)
    assert not s.pedidos and any("que es el tope" in a for a in rs.equipo.lee_estado(sin_leer)["avisos"])


@pytest.fixture
def con_disco(tmp_path, monkeypatch):
    """Tres días andando con un disco elegido que no estaba conectado: (la carpeta, el SENAMHI, conecta el disco, lo avisado)."""
    dichos, raiz, volumen, s = [], tmp_path / "radar", tmp_path / "DISCO", Senamhi(guarda=0, solo="PIU")
    monkeypatch.setattr(equipo, "avisa_en_pantalla", dichos.append)
    volumen.mkdir()
    assert "macOS pide permiso" in rs.elige_disco(raiz, str(volumen))
    volumen.rename(tmp_path / "lejos")
    s.pasan(raiz, 66)
    return raiz, s, lambda: (tmp_path / "lejos").rename(volumen), dichos


def _paquetes(raiz: Path) -> tuple[int, int]:
    a = rs.radar_archivo.Archivo(raiz)
    cuantos = len(a.paquetes("aquí", "copiado")), len(a.paquetes("disco"))
    a.cierra()
    return cuantos


def test_a_los_dos_dias_se_empaca_y_con_el_disco_puesto_se_muda_y_se_avisa(con_disco):
    raiz, s, conecta, dichos = con_disco
    aqui, alla = _paquetes(raiz)
    assert aqui >= 2 and (alla, dichos) == (0, [])
    assert f"sin conectar: {aqui} por pasar" in dice(raiz, s)
    conecta()
    s.vuelta(raiz)
    assert (_paquetes(raiz)[1], dichos) == (0, []), "todavía hay que volver a leer las copias"
    s.vuelta(raiz)
    por_pasar, alla = _paquetes(raiz)
    assert por_pasar == 0 and alla >= aqui and f"conectado: {alla} paquetes allá y 0 por pasar" in dice(raiz, s)
    assert dichos == ["Las imágenes de radar ya están en el disco externo. Se puede expulsar."]


def test_se_pueden_sacar_las_imagenes_de_un_dia_que_esta_en_el_disco(con_disco):
    raiz, s, conecta, _ = con_disco
    conecta()
    s.vuelta(raiz)
    s.vuelta(raiz)
    del_dia = [h for h in guardadas(raiz, "PIU") if h.date() == AHORA.date()]
    assert rs.saca(raiz, "PIU", "2026-12-25").startswith(f"{len(del_dia)} imágenes en") and rs.saca(raiz, "PIU", "2026-12-01").startswith("no hay")
    sacada = (raiz / "sacadas/PIU/2026-12-25/1200.png").read_bytes()
    assert mentira.dibujo.abre(sacada) == mentira.dibujo.abre(mentira.imagen("PIU"))


@pytest.fixture
def mudanza(tmp_path, monkeypatch):
    """Una computadora con cuatro paquetes de Piura por pasar y un disco conectado: (su carpeta, el SENAMHI, la carpeta en el disco, lo avisado)."""
    dichos, raiz = [], tmp_path / "radar"
    monkeypatch.setattr(equipo, "avisa_en_pantalla", dichos.append)
    (tmp_path / "DISCO").mkdir()
    deja(raiz, "PIU", cada_30(DIA, 24))
    s = Senamhi(guarda=0)
    s.vuelta(raiz), s.vuelta(raiz)
    rs.elige_disco(raiz, str(tmp_path / "DISCO"))
    assert _paquetes(raiz) == (4, 0)
    return raiz, s, tmp_path / "DISCO/Radar SENAMHI", dichos


def cada_30(desde: datetime, horas: float) -> set[datetime]:
    return {desde + timedelta(minutes=30 * k) for k in range(int(horas * 2))}


def sacadas(raiz: Path, dia: str = "2026-12-22") -> int:
    return int(rs.saca(raiz, "PIU", dia).split()[0])


@pytest.mark.parametrize("quien", ["otra computadora", "la misma, sin su índice"])
def test_lo_que_ya_esta_en_el_disco_no_se_pisa(mudanza, tmp_path, quien):
    raiz, s, alla, _ = mudanza
    s.vuelta(raiz), s.vuelta(raiz)
    antes = _en_el_disco(alla)
    assert len(antes) == 4
    if quien == "otra computadora":
        raiz = tmp_path / "otra"
        rs.elige_disco(raiz, str(tmp_path / "DISCO"))
    else:
        (raiz / "indice.sqlite").unlink()
    deja(raiz, "PIU", [DIA + timedelta(hours=1), DIA + timedelta(hours=2)], manchas=[(5, 5, 8, 4)])
    for _ in range(3):
        s.vuelta(raiz)
    ahora = _en_el_disco(alla)
    assert antes.items() <= ahora.items() and ahora.keys() - antes.keys() == {"2026-12-22_00-2.xz"}
    assert _paquetes(raiz) == (0, 1) and sacadas(raiz) == 2


def _en_el_disco(alla: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in alla.rglob("*.xz")}


DANOS = {"nada": lambda _: None, "se borra": Path.unlink, "se daña": lambda p: p.write_bytes(p.read_bytes()[:-9] + bytes(9)),
         "queda sin su nombre": lambda p: p.rename(p.with_name(p.name + disco.APARTE))}


@pytest.mark.parametrize("que_pasa", DANOS)
def test_lo_de_aqui_se_borra_recien_cuando_otra_vuelta_vuelve_a_leer_la_copia(mudanza, que_pasa):
    raiz, s, alla, dichos = mudanza
    s.vuelta(raiz)
    aqui, copia = raiz / "paquetes/PIU/2026-12-22_06.xz", alla / "PIU/2026-12-22_06.xz"
    assert copia.read_bytes() == aqui.read_bytes()
    assert (dichos, "4 por pasar" in dice(raiz, s)) == ([], True)
    DANOS[que_pasa](copia)
    s.vuelta(raiz)
    mal = "la copia de PIU/2026-12-22_06.xz no quedó bien" in "".join(estado(raiz)["avisos"])
    assert (len(list(aqui.parent.glob("2026-12-22_06*.xz"))), mal, len(dichos)) == ((0, False, 1) if que_pasa == "nada" else (1, True, 0))
    s.vuelta(raiz)
    assert (_paquetes(raiz), sacadas(raiz), list((raiz / "paquetes").rglob("*.xz"))) == ((0, 4), 48, [])
    assert dichos == ["Las imágenes de radar ya están en el disco externo. Se puede expulsar."]


def test_si_se_desconecta_a_la_mitad_no_se_pierde_nada_y_despues_sigue(mudanza, tmp_path, monkeypatch):
    raiz, s, _, dichos = mudanza
    sirve, copias = disco.copia, []

    def copia(origen, destino, suma):
        sirve(origen, destino, suma)
        copias.append(origen)
        if len(copias) == 2:
            (tmp_path / "DISCO").rename(tmp_path / "lejos")
    monkeypatch.setattr(disco, "copia", copia)
    assert (s.vuelta(raiz), _paquetes(raiz), sacadas(raiz)) == (0, (4, 0), 48)
    assert s.vuelta(raiz) == 0 and "sin conectar: 4 por pasar" in dice(raiz, s)
    (tmp_path / "lejos").rename(tmp_path / "DISCO")
    s.vuelta(raiz)
    assert (_paquetes(raiz), dichos) == ((2, 2), []), "todavía no se puede expulsar"
    s.vuelta(raiz)
    assert (_paquetes(raiz), sacadas(raiz), len(dichos)) == ((0, 4), 48, 1)


def test_un_paquete_malo_se_aparta_y_los_demas_siguen(mudanza):
    """Uno falta, otro se dañó, y en la carpeta apareció uno que no se puede abrir. Lo que el SENAMHI todavía tiene se vuelve a bajar."""
    raiz, s, _, _ = mudanza
    s.guarda = {"PIU": 5, "ICA": 0, "LIM": 0}
    paquetes = raiz / "paquetes/PIU"
    (paquetes / "2026-12-22_00.xz").unlink()
    (paquetes / "2026-12-22_06.xz").write_bytes(b"no es un paquete")
    (paquetes / "2026-12-21_00.xz").write_bytes(b"tampoco")
    s.vuelta(raiz), s.vuelta(raiz)
    assert _paquetes(raiz) == (0, 2)
    dicho = "\n".join(a for v in registro(raiz) for a in v["avisos"])
    assert all(dicho.count(f"PIU/2026-12-{n}.xz está dañado") == 1 for n in ("22_00", "22_06", "21_00"))
    s.ahora += timedelta(days=1)
    s.pasan(raiz, 3)
    assert {h for h in cada_30(DIA, 12) if h.minute == 0} <= set(guardadas(raiz, "PIU"))


@pytest.mark.parametrize("falla", [OSError(28, "No space left on device"), PermissionError(1, "Operation not permitted")])
def test_si_el_disco_externo_falla_se_dice_y_el_tope_se_cumple_igual(mudanza, monkeypatch, falla):
    raiz, s, alla, _ = mudanza
    lee = Path.read_text

    def con_falla(*_, **__):
        raise falla
    if falla.errno == 28:
        monkeypatch.setattr(disco, "copia", con_falla)
    else:
        monkeypatch.setattr(Path, "read_text", lambda p, *a, **k: con_falla() if p.name == disco.MARCA else lee(p, *a, **k))
    tope = sum(p.stat().st_size for p in raiz.rglob("*") if p.suffix in (".xz", ".png")) - 1
    monkeypatch.setattr(rs.radar_archivo, "TOPE_BYTES", tope)
    assert s.vuelta(raiz) == 1 and str(falla.args[1]) in estado(raiz)["fallas"][0]
    assert not (raiz / "paquetes/PIU/2026-12-22_00.xz").exists() and estado(raiz)["borradas"] == 12
    assert "sin conectar" not in dice(raiz, s) and ("Ajustes del Sistema" in dice(raiz, s)) == (falla.errno == 1)


def test_con_dos_discos_dice_cual_hay_que_conectar(mudanza, tmp_path, capsys, monkeypatch):
    raiz, s, _, _ = mudanza
    monkeypatch.setenv("ENSO_RADAR", str(raiz))
    s.vuelta(raiz), s.vuelta(raiz)
    (tmp_path / "OTRO").mkdir()
    rs.elige_disco(raiz, str(tmp_path / "OTRO"))
    deja(raiz, "PIU", cada_30(DIA - timedelta(days=1), 6))
    for _ in range(3):
        s.vuelta(raiz)
    assert "conectado: 1 paquetes allá y 0 por pasar" in dice(raiz, s) and f"en otro disco externo, {tmp_path / 'DISCO/Radar SENAMHI'}: 4 paquetes" in dice(raiz, s)
    assert sacadas(raiz) == 48, "si los dos están conectados, saca de los dos"
    (tmp_path / "DISCO").rename(tmp_path / "lejos")
    assert rs.main(["--sacar", "PIU", "2026-12-22"]) == 1 and f"{tmp_path / 'DISCO/Radar SENAMHI'}: hay que conectarlo" in capsys.readouterr().err
    assert rs.main(["--sacar", "PIU", "2026-12-21"]) == 0


def test_si_falta_un_paquete_en_el_disco_se_dice(mudanza, capsys, monkeypatch):
    raiz, s, alla, _ = mudanza
    monkeypatch.setenv("ENSO_RADAR", str(raiz))
    s.vuelta(raiz), s.vuelta(raiz)
    assert "FALTA" not in "\n".join(rs.informe(raiz, s.ahora)[0][3:])
    (alla / "PIU/2026-12-22_18.xz").unlink()
    lineas, bien = rs.informe(raiz, s.ahora)
    assert not bien and any(x.startswith("FALTA  1 paquetes que ya no están en") and "PIU/2026-12-22_18.xz" in x for x in lineas)
    assert rs.main(["--sacar", "PIU", "2026-12-22"]) == 1 and "2026-12-22_18.xz tendría que estar en el disco externo" in capsys.readouterr().err


@pytest.mark.parametrize("modulo, lenta", [(rs.dibujo, "empaca"), (rs.dibujo, "desempaca"), (disco, "copia")])
def test_lo_que_no_entra_en_una_vuelta_sigue_en_la_otra(tmp_path, monkeypatch, modulo, lenta):
    """Ocho paquetes y una computadora que tarda minuto y medio en cada uno."""
    monkeypatch.setattr(equipo, "avisa_en_pantalla", lambda _: None)
    raiz, s, sirve = tmp_path / "radar", Senamhi(guarda=0, solo="PIU"), getattr(modulo, lenta)
    deja(raiz, "PIU", cada_30(DIA - timedelta(days=1), 48))
    if lenta != "empaca":
        s.vuelta(raiz)
    if lenta == "desempaca":
        (raiz / "indice.sqlite").unlink()
    (tmp_path / "DISCO").mkdir()
    rs.elige_disco(raiz, str(tmp_path / "DISCO"))

    def despacio(*cosas):
        s.ahora += timedelta(seconds=90)
        return sirve(*cosas)
    monkeypatch.setattr(modulo, lenta, despacio)
    for _ in range(8):
        antes = s.ahora
        s.vuelta(raiz)
        assert s.ahora - antes < timedelta(seconds=rs.CADA_S)
        s.ahora = antes + timedelta(seconds=rs.CADA_S)
    por_pasar, alla = _paquetes(raiz)
    assert por_pasar == 0 and alla >= 8 and sacadas(raiz) + sacadas(raiz, "2026-12-21") == 96


def _de_a_una(s: Senamhi, imagenes, segundos: int):
    """Una computadora que tarda tanto en comprimir cada una."""
    for i in imagenes:
        s.ahora += timedelta(seconds=segundos)
        yield i


def test_comprimir_no_deja_esperando_a_las_nuevas(tmp_path, monkeypatch):
    """Seis horas de lluvia, una imagen cada 5 minutos, y una computadora que tarda 13 segundos en comprimir cada una: 16 minutos seguidos, como pasó en la Mac."""
    raiz, s, sirve = tmp_path / "radar", Senamhi(guarda=0, solo="PIU"), rs.dibujo.empaca
    deja(raiz, "PIU", [DIA + timedelta(minutes=5 * k) for k in range(72)])
    monkeypatch.setattr(rs.dibujo, "empaca", lambda destino, imagenes: sirve(destino, _de_a_una(s, imagenes, 13)))
    vueltas = 0
    while _paquetes(raiz)[0] == 0 or list((raiz / "imagenes/PIU" / str(DIA.date())).glob("*.png")):
        antes, vueltas = s.ahora, vueltas + 1
        s.vuelta(raiz)
        assert s.ahora - antes < timedelta(seconds=rs.CADA_S), "la vuelta siguiente no empieza hasta que termina esta"
        s.ahora = antes + timedelta(seconds=rs.CADA_S)
        assert vueltas < 12
    assert sacadas(raiz) == 72 and _paquetes(raiz)[0] <= 6, "de a pocas comprime mal"


def test_aunque_los_pedidos_se_lleven_casi_toda_la_vuelta_algo_se_empaca(tmp_path, monkeypatch):
    """Mientras se recuperan los días que faltan, a cada vuelta le sobra poco. Si nunca empacara, lo guardado llegaría al tope y se borraría."""
    raiz, s, corre, sirve = tmp_path / "radar", Senamhi(guarda=0, solo="PIU"), rs.Vuelta.corre, rs.dibujo.empaca
    deja(raiz, "PIU", [DIA + timedelta(minutes=5 * k) for k in range(24)])

    def tarda(vuelta):
        corre(vuelta)
        s.ahora += timedelta(seconds=rs.DURA_S - 1 - (vuelta.reloj() - vuelta.empezo))
    monkeypatch.setattr(rs.Vuelta, "corre", tarda)
    monkeypatch.setattr(rs.dibujo, "empaca", lambda destino, imagenes: sirve(destino, _de_a_una(s, imagenes, 13)))
    antes = s.ahora
    s.vuelta(raiz)
    assert s.ahora - antes < timedelta(seconds=rs.CADA_S)
    assert _paquetes(raiz)[0] == 1 and sacadas(raiz) == 24 and len(list((raiz / "imagenes/PIU" / str(DIA.date())).glob("*.png"))) == 18


@pytest.mark.parametrize("pesa, borra", [(4_990_000_000, False), (5_010_000_000, True)])
def test_no_pasa_de_5_gb_en_la_computadora(tmp_path, monkeypatch, pesa, borra):
    """Lo aprobado son 5 GB. El archivo grande está hueco: dice que pesa eso y no ocupa nada."""
    monkeypatch.setattr(equipo, "avisa_en_pantalla", lambda _: None)
    s = Senamhi(guarda=0)
    s.vuelta(tmp_path), s.vuelta(tmp_path)
    vieja = min((tmp_path / "imagenes").rglob("*.png"), key=lambda p: (p.name, p.parts))
    with vieja.open("r+b") as f:
        f.truncate(pesa)
    s.vuelta(tmp_path)
    assert vieja.exists() != borra and borra <= estado(tmp_path)["borradas"] <= 3 * borra, "las de ese minuto y ninguna más nueva"


@pytest.mark.parametrize("parte, avisos", [(0.79, 0), (0.81, 1)])
def test_avisa_una_vez_por_semana_que_el_espacio_se_acaba(tmp_path, monkeypatch, parte, avisos):
    dichos = []
    monkeypatch.setattr(equipo, "avisa_en_pantalla", dichos.append)
    monkeypatch.setattr(rs.radar_archivo.Archivo, "ocupa", lambda _: parte * rs.radar_archivo.TOPE_BYTES)
    s = Senamhi(guarda=0)
    for _ in range(3):
        s.vuelta(tmp_path)
    assert len(dichos) == avisos and all("Pronto se borrarán" in d for d in dichos)
    s.ahora += timedelta(days=7)
    s.vuelta(tmp_path)
    assert len(dichos) == 2 * avisos


def test_lo_que_quedo_a_medias_se_borra_y_en_el_disco_externo_no_se_toca_nada_ajeno(mudanza):
    raiz, s, carpeta, _ = mudanza
    medios = [raiz / "imagenes/PIU/2026-12-25/.0415.png.parcial", raiz / "paquetes/PIU/.2026-12-22_00.xz.parcial"]
    ajeno = carpeta / "PIU/novela.parcial"
    for p in [*medios, ajeno]:
        equipo.escribe(p, b"la mitad")
    s.vuelta(raiz)
    assert [p.exists() for p in [*medios, ajeno]] == [False, False, True]


@pytest.mark.parametrize("libre, baja", [(15_000_000_000 - 1, False), (15_000_000_000, True)])
def test_con_el_disco_casi_lleno_no_baja_nada_y_lo_dice(tmp_path, monkeypatch, libre, baja):
    monkeypatch.setattr(rs.shutil, "disk_usage", lambda _: rs.shutil._ntuple_diskusage(5e11, 5e11 - libre, libre))
    s = Senamhi(guarda=0)
    assert s.vuelta(tmp_path) == int(not baja)
    assert bool(s.pedidos) == baja and ("GB libres" in " ".join(estado(tmp_path)["fallas"])) != baja


def test_dos_vueltas_a_la_vez_no_piden_lo_mismo(tmp_path, monkeypatch):
    monkeypatch.setattr(equipo, "ESPERA_TURNO_S", 0)
    s = Senamhi()
    with equipo.turno(tmp_path) as mio:
        assert mio and s.vuelta(tmp_path) == 0 and s.pedidos == []
        with pytest.raises(RuntimeError, match="hay una vuelta en marcha"):
            rs.reanuda(tmp_path)
    s.vuelta(tmp_path)
    assert s.pedidos


@pytest.mark.parametrize("texto", ["", "{", "[]", '{"pausaHasta": "mañana", "rechazos": 2}'])
def test_un_estado_ilegible_no_lo_detiene(tmp_path, texto):
    (tmp_path / "estado.json").write_text(texto)
    s = Senamhi(guarda=0)
    assert s.vuelta(tmp_path) == 0 and len(s.bajadas()) >= 3


# --- Lo que se le dice a una persona ----------------------------------------------------------------------------------

def test_el_estado_dice_si_un_radar_se_quedo_atras_y_termina_mal(tmp_path):
    s = Senamhi(guarda=0)
    s.vuelta(tmp_path)
    ultima = min(guardadas(tmp_path, r)[-1] for r in plan.RADARES)
    assert ultima == datetime(2026, 12, 25, 4, 0, tzinfo=UTC)
    assert rs.informe(tmp_path, ultima + rs.VIEJO)[1] is True
    lineas, bien = rs.informe(tmp_path, ultima + rs.VIEJO + timedelta(minutes=1))
    assert bien is False and lineas[0].startswith("FALTA  Piura: última imagen hace 71 min")
    vacio, bien = rs.informe(tmp_path / "nada", AHORA)
    assert bien is False and vacio[2] == "FALTA  Lima: ninguna imagen; todavía no se midió cuánto guarda el SENAMHI"


def test_el_estado_dice_la_pausa_en_hora_del_peru(tmp_path):
    s = Senamhi()
    s.cambia = {"station=PIU": rs.Respuesta(403, b"")}
    s.vuelta(tmp_path)
    texto = "\n".join(rs.informe(tmp_path, AHORA)[0])
    assert "EN PAUSA hasta 25/12 00:22 (hora del Perú)" in texto and "respondió 403" in texto


# --- La red de verdad, contra un servidor de esta máquina ---------------------------------------------------------------

class _Local(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.server.agentes.append(self.headers["User-Agent"])
        self.server.metodos.append(self.command)
        if self.path == "/desvia":
            self.send_response(302)
            self.send_header("Location", "http://ejemplo.invalid/x")
            self.end_headers()
        elif self.path == "/trozos":  # manda uno de mil y se va sin decir que terminó
            self.send_response(200)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write(b"3e8\r\n" + b"x" * 1000 + b"\r\n")
        elif self.path == "/no":
            self.send_response(429)
            self.send_header("Retry-After", "90")
            self.end_headers()
        else:
            cuerpo = b"x" * (70_000 if self.path == "/grande" else 1000)
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", "5000" if self.path == "/corta" else str(len(cuerpo)))
            self.end_headers()
            if self.command == "GET":
                self.wfile.write(cuerpo)

    do_HEAD = do_GET


@pytest.fixture
def local():
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Local)
    servidor.agentes, servidor.metodos = [], []
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}", servidor
    servidor.shutdown()
    servidor.server_close()


def test_la_red_respeta_el_tope_el_desvio_y_la_espera_y_dice_quien_pide(local):
    url, servidor = local
    assert rs.pide(f"{url}/bien", 1000) == rs.Respuesta(200, b"x" * 1000, tipo="image/png")
    assert rs.pide(f"{url}/bien", 0, "HEAD") == rs.Respuesta(200, b"", tipo="image/png") and servidor.metodos[-1] == "HEAD"
    with pytest.raises(rs.Cambio, match="una imagen pesa más de 0.000799 MB"):
        rs._acepta(rs.pide(f"{url}/bien", 799), "una imagen", 799)
    with pytest.raises(rs.Cambio, match="desvía a otro servidor"):
        rs.pide(f"{url}/desvia", 1000)
    assert (no := rs.pide(f"{url}/no", 1000)).codigo == 429 and no.espera_s == 90
    assert set(servidor.agentes) == {rs.UA}


@pytest.mark.parametrize("ruta, maximo, llega, corte", [
    ("corta", 9000, 1000, "faltaron 4000 bytes"), ("trozos", 9000, 1000, "IncompleteRead"),
    ("bien", 799, 800, "faltaron 200 bytes"), ("grande", 1 << 16, (1 << 16) + 1, "faltaron 4463 bytes")])  # uno más del máximo: es larga
def test_de_lo_que_llega_cortado_o_demasiado_largo_se_sabe_cuanto_llego(local, ruta, maximo, llega, corte):
    """Cuenta para el tope del día, y no se guarda."""
    r = rs.pide(f"{local[0]}/{ruta}", maximo)
    assert (len(r.cuerpo), r.corte) == (llega, corte)
    with pytest.raises((OSError, rs.Cambio)):
        rs._acepta(r, "una imagen", maximo)


def test_se_presenta_como_programa_y_no_dice_de_quien_es():
    """Corre en la computadora de una persona: ni su nombre, ni su cuenta, ni una dirección que lleve a ellos."""
    assert "automatico" in rs.UA and rs.UA.isascii()
    assert not re.search(r"https?:|www\.|github|pillb|observatorio|enso|@", rs.UA, re.I)


# --- La instalación ---------------------------------------------------------------------------------------------------

@pytest.fixture
def mac(tmp_path, monkeypatch):
    """(su carpeta, las órdenes que recibió launchd)."""
    dichos = []
    monkeypatch.setattr(equipo.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(equipo, "_launchctl", lambda *a: dichos.append(a[0]) or subprocess.CompletedProcess(a, 0, "", ""))
    return tmp_path / "con espacio" / "radar", dichos


def test_instalar_programa_la_copia_cada_5_minutos_y_quitar_deja_las_imagenes(mac):
    raiz, dichos = mac
    equipo.escribe(raiz / "programa/radar_senamhi.py", b"la version anterior, de un solo archivo")
    equipo.escribe(raiz / "imagenes/PIU/2026-12-25/0415.png", b"x")
    rs.instala(raiz)
    x = plistlib.loads(equipo.ruta_plist(rs.ETIQUETA).read_bytes())
    assert x["ProgramArguments"] == [sys.executable, str(raiz / "programa/tools/radar_senamhi.py")] and dichos == ["bootout", "bootstrap"]
    assert x["StartCalendarInterval"] == [{"Minute": m} for m in range(0, 60, 5)] and x["EnvironmentVariables"]["ENSO_RADAR"] == str(raiz)
    assert x["Label"] != "io.github.pillb.observatorio-enso.recolector" and not (raiz / "programa/radar_senamhi.py").exists()
    rs.quita(raiz)
    assert not equipo.ruta_plist(rs.ETIQUETA).exists() and (raiz / "imagenes/PIU/2026-12-25/0415.png").exists()


def test_no_se_presenta_como_algo_que_puede_esperar(mac):
    """«Background» deja la tarea para cuando a la Mac le sobre procesador. Que así no espere se prueba en una de verdad: ``launchd_ocupada.py``."""
    rs.instala(mac[0])
    x = plistlib.loads(equipo.ruta_plist(rs.ETIQUETA).read_bytes())
    assert x["ProcessType"] != "Background" and not {"LowPriorityIO", "LowPriorityBackgroundIO", "Nice"} & set(x)


def test_la_copia_instalada_se_basta_sola(mac):
    raiz, _ = mac
    rs.instala(raiz)
    orden = [sys.executable, "-S", str(raiz / "programa/tools/radar_senamhi.py"), "--estado"]  # -S: sin las bibliotecas instaladas aquí
    r = subprocess.run(orden, cwd=raiz, env={"ENSO_RADAR": str(raiz)}, capture_output=True, text=True, timeout=60)
    assert r.returncode == 1 and "FALTA  Piura: ninguna imagen" in r.stdout and r.stderr == ""


@pytest.mark.parametrize("fallan, carga", [(4, True), (5, False)])
def test_si_la_tarea_anterior_todavia_no_termino_se_insiste_y_si_no_carga_se_dice(tmp_path, monkeypatch, fallan, carga):
    veces, esperas = [], []

    def launchctl(que, *_):
        veces.append(que)
        mal = que == "bootstrap" and veces.count("bootstrap") <= fallan
        return subprocess.CompletedProcess(que, 5 if mal else 0, "", "Bootstrap failed: 5: Input/output error" if mal else "")
    monkeypatch.setattr(equipo.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(equipo, "_launchctl", launchctl)
    monkeypatch.setattr(equipo.time, "sleep", esperas.append)
    tarea = equipo.plist("x.prueba", ["programa"], 300, tmp_path / "datos", {})
    if carga:
        equipo.programa_tarea("x.prueba", tarea)
    else:
        with pytest.raises(RuntimeError, match="no cargó la tarea: Bootstrap failed: 5"):
            equipo.programa_tarea("x.prueba", tarea)
    assert esperas == [1, 2, 4, 8] and veces[0] == "bootout"
    assert Path(plistlib.loads(tarea)["StandardErrorPath"]).parent.is_dir(), "sin esa carpeta macOS no llega a empezar el programa"


PROPIAS = {parte[:-3].replace("/", ".") for parte in rs.PARTES}


def _importa(arbol: ast.AST) -> set[str]:
    """``tools.x`` y ``enso.x`` para lo del repositorio; el módulo principal para lo demás."""
    salen = set()
    for x in ast.walk(arbol):
        if isinstance(x, ast.Import):
            salen |= {n.name.split(".")[0] for n in x.names}
        elif isinstance(x, ast.ImportFrom):
            salen |= {f"{x.module}.{n.name}" for n in x.names} if x.module in ("tools", "enso") else {x.module if x.module in PROPIAS else x.module.split(".")[0]}
    return salen


@pytest.mark.parametrize("parte", rs.PARTES)
def test_no_necesita_instalar_nada_y_corre_con_el_python_del_sistema(parte):
    """macOS trae Python 3.9: ni bibliotecas de afuera (certifi es opcional) ni sintaxis más nueva. Y todo lo que usa se instala."""
    importa = _importa(ast.parse((Path(rs.__file__).parents[1] / parte).read_text(encoding="utf-8"), feature_version=(3, 9)))
    assert importa - set(sys.stdlib_module_names) - PROPIAS <= {"certifi"}


def test_el_registro_guarda_90_dias(tmp_path):
    for dias in (91, 90, 0):
        equipo.anota(tmp_path, AHORA - timedelta(days=dias))
    assert [f.stem for f in sorted((tmp_path / "registro").iterdir())] == ["2026-09-26", "2026-12-25"]


def test_estado_dice_si_ya_se_recupero_todo_lo_viejo(tmp_path, monkeypatch):
    monkeypatch.setattr(rs, "RECUPERA", 1)
    s = Senamhi(guarda=1)
    s.pasan(tmp_path, 0.2)
    assert "todavía se está recuperando" in dice(tmp_path, s)
    s.pasan(tmp_path, 3)
    assert "el SENAMHI todavía tiene" in dice(tmp_path, s) and "salvo" not in dice(tmp_path, s)


def test_estado_no_da_por_recuperado_un_radar_que_nunca_ofrecio_nada(tmp_path):
    s = Senamhi(guarda=1)
    s.horas = lambda radar: []
    s.pasan(tmp_path, 0.2)
    assert "todavía se está recuperando" in dice(tmp_path, s)
    del s.horas
    todas = s.horas
    s.horas = lambda radar: [] if radar == "LIM" else todas(radar)
    s.pasan(tmp_path, 6)
    assert "todavía tiene, salvo de Lima, que no ofreció ninguna imagen" in dice(tmp_path, s)


@pytest.mark.parametrize("bajado, vivo, espera", [(300, False, True), (150, False, False), (300, True, False)])
def test_estado_dice_si_conviene_esperar_para_prender_el_pronostico(bajado, vivo, espera):
    """Lo recién recuperado cuenta para el tope: prendido enseguida, a las 10 horas quedaría con una imagen por media hora."""
    dicho = rs._de_lo_viejo({"completo": True, "moldes": dict.fromkeys(rs.RADARES, "x"), "vivo": vivo}, bajado * 1_000_000)
    assert ("conviene esperar un día" in dicho) == espera


def test_con_la_hora_atrasada_estado_no_dice_que_todo_va_bien(tmp_path):
    s = Senamhi(guarda=1)
    s.pasan(tmp_path, 1)
    assert rs.informe(tmp_path, s.ahora)[1] is True
    lineas, bien = rs.informe(tmp_path, s.ahora - timedelta(days=1))
    assert not bien and sum(x.startswith("FALTA") for x in lineas) == 3
